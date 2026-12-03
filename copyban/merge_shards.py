"""Single-writer merge: one ledger row per task shard, with integrity checks.

    python -m copyban.merge_shards [--no-ledger]

Checks: every shard has a manifest with an end-of-run record; no duplicate attempt key
across shards; zero banned tokens in final prompts; expected row counts. Per-task success
rates are NOT written or printed here: outcomes are read by the analysis, under the
reading discipline of the protocol.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import hashlib
import json
from pathlib import Path

import pandas as pd

from copyban.common import MANIFEST_DIR, REPO, SHARD_DIR, STUDY_DIR, STUDY_ID, load_json, sha256_file, write_json

KEY = ["model_state", "person_id", "field", "capacity_k", "ban_condition", "seed", "n_steps_cap"]
PHASE = {"CBANK": "pilot", "CBANP": "pilot", "CBAN": "main", "CBAN2": "main"}


def iso(t) -> str:
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-ledger", action="store_true", help="check only")
    args = ap.parse_args()
    ledger_path = STUDY_DIR / "results.json"
    ledger = load_json(ledger_path)
    known = {r["notes"].split("stem=")[1].split(";")[0]: r for r in ledger["runs"] if "stem=" in (r.get("notes") or "")}
    frames, report, problems = [], [], []
    for f in sorted(glob.glob(str(SHARD_DIR / "copyban__*.parquet"))):
        stem = Path(f).stem
        mpath = MANIFEST_DIR / f"{stem}.json"
        if not mpath.exists():
            problems.append(f"no manifest for {stem}")
            continue
        m = load_json(mpath)
        d = pd.read_parquet(f)
        expected = sum(len(c["persons"]) for c in m["resolved_config"]["cells"]) + sum(
            1 + bool(a["old_path"]) for a in (m["resolved_config"].get("attempts") or []))
        hits = int(d.ban_hits_final.fillna(0).sum())
        if hits:
            problems.append(f"{stem}: {hits} banned tokens in final prompts")
        if m.get("run_status") == "completed" and len(d) != expected:
            problems.append(f"{stem}: {len(d)} rows, expected {expected}")
        if not stem.endswith("_repeat"):
            frames.append(d[KEY].assign(stem=stem))
        exp_tag = stem.split("__")[1]
        report.append({"stem": stem, "rows": len(d), "expected": expected, "status": m.get("run_status")})
        if stem in known or args.no_ledger or m.get("run_status") in (None, "running"):
            continue
        seed = m["resolved_config"]["model"].split("_s")[1]
        hash8, repeat_note = m["config_sha256"][:8], ""
        if stem.endswith("_repeat"):
            # A reproducibility repeat has the config of the run it repeats. It gets a row of
            # its own (its compute is real) under a derived id; config_hash stays the true one.
            hash8 = hashlib.sha256((m["config_sha256"] + "|repeat").encode()).hexdigest()[:8]
            repeat_note = f"; repeat_of={STUDY_ID}__{m['config_sha256'][:8]}__s{seed}"
        ledger["runs"].append({
            "run_id": f"{STUDY_ID}__{hash8}__s{seed}",
            "arm": m["resolved_config"]["label"], "seed": int(m["resolved_config"]["model"].split("_s")[1]),
            "run_status": "completed" if m["run_status"] == "completed" else "failed",
            "phase": PHASE.get(exp_tag, "main"), "config_hash": m["config_sha256"],
            "code_commit": m["code"]["commit"], "code_dirty": bool(m["code"]["dirty"]),
            "env_lock": (m.get("env") or {}).get("pip_freeze_sha256_16"),
            "dataset_version": m["resolved_config"]["targets_payload_sha256"],
            "metrics": {"n_attempts": len(d), "ban_hits_final": hits}, "metric_split": "n/a",
            "wall_clock_s": m.get("wall_clock_s"), "accelerator_type": (m.get("accelerator") or {}).get("name"),
            "accelerator_count": 1, "accelerator_hours": round((m.get("wall_clock_s") or 0) / 3600, 3),
            "est_cost_usd": 0, "tuning_trials": 0,
            "artifacts": [{"path": str(Path(f).relative_to(REPO)), "role": "attempt shard", "bytes": Path(f).stat().st_size,
                           "sha256": sha256_file(f)},
                          {"path": str(mpath.relative_to(REPO)), "role": "manifest", "bytes": mpath.stat().st_size,
                           "sha256": sha256_file(mpath)}],
            "notes": f"stem={stem}; model={m['resolved_config']['model']}; slurm={m.get('slurm_job_id')}{repeat_note}",
            "started_at": iso(m["started_at"]), "finished_at": iso(m["finished_at"]) if m.get("finished_at") else None})
    if frames:
        allk = pd.concat(frames, ignore_index=True)
        dup = int(allk.duplicated(KEY).sum())
        if dup:
            problems.append(f"{dup} duplicate attempt keys across shards")
    ids = [r["run_id"] for r in ledger["runs"]]
    if len(ids) != len(set(ids)):
        problems.append("duplicate run_id in the ledger")
    if not args.no_ledger and not problems:
        write_json(ledger, ledger_path)
    print(json.dumps({"shards": len(report), "ledger_rows": len(ledger["runs"]), "problems": problems,
                      "by_status": pd.Series([r["status"] for r in report]).value_counts().to_dict() if report else {}}, indent=1))
    if problems:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
