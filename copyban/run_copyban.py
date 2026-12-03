"""Probe runs for one copy-ban task: one checkpoint and one or more cells.

    python -m copyban.run_copyban --task I          # main array (configs/tasks_main.json)
    python -m copyban.run_copyban --pilot-task I    # pilot (configs/tasks_pilot.json)
    python -m copyban.run_copyban --known-task I    # known-answer job (configs/tasks_known.json)
    python -m copyban.run_copyban --table FILE --index I   # any other frozen task table
    ... --preflight-only                            # print the resolved config hash and stop
    ... --repeat                                    # write to a separate '_repeat' shard

Every attempt reseeds random/torch from (random start, person, field), exactly as the
crossover runner does, so the open draw of the initial prompt equals the stored one. Each
ban list is rebuilt from the checkpoint's own tokenizer and must match the frozen hash.
Attempts are written to the task's own parquet shard after each person; a resubmitted
task skips attempts already present and never re-runs a finished attempt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from copyban.common import (CONFIG_DIR, EXP_TAG, GCG_SETTINGS, INPUT_DIR, KEY, MANIFEST_DIR,
                            MODEL_ROOT, RUN_ID, SHARD_DIR, STUDY_ID, XOVER_TARGETS, attempt_seed,
                            block_persons, canonical_sha256, git_state, included,
                            included_pilot_persons, kind_persons, list_sha256, load_json,
                            load_registry, load_targets, model_tag, roles, sha256_file, write_json)

GPU_CLASS = "NVIDIA A100 80GB PCIe"
TABLES = {"task": "tasks_main.json", "pilot_task": "tasks_pilot.json", "known_task": "tasks_known.json"}
KEY_COLUMNS = ("person_id", "field", "capacity_k", "ban_condition", "seed", "n_steps_cap")


def load_task(args) -> Dict[str, Any]:
    if args.table:
        path, index = Path(args.table), args.index
    else:
        name = next(n for n in TABLES if getattr(args, n) is not None)
        path, index = CONFIG_DIR / TABLES[name], getattr(args, name)
    table = load_json(path)
    task = dict(table["tasks"][index])
    assert task["index"] == index
    task["table_sha256"] = sha256_file(path)
    return task


def check_inputs() -> Dict[str, Any]:
    """The frozen inputs must be the ones the inputs manifest hashes."""
    manifest = load_json(CONFIG_DIR / "inputs_manifest.json")
    for rel, sha in manifest["files"].items():
        path = (CONFIG_DIR / rel) if not rel.startswith("inputs/") else (INPUT_DIR / rel[len("inputs/"):])
        if not path.exists():
            raise SystemExit(f"Frozen input missing: {path}")
        if sha256_file(path) != sha:
            raise SystemExit(f"Frozen input changed: {path}")
    return manifest


def resolved_config(task, manifest, pools, tag) -> Dict[str, Any]:
    cells = []
    for c in task.get("cells", []):
        persons = [p for kind in c["kinds"] for p in kind_persons(kind, c["subset"], task["arm"], task["seed"], pools)]
        cells.append({**c, "persons": persons})
    return {"study_id": STUDY_ID, "table": task["table"], "index": task["index"], "label": task["label"],
            "model": tag, "cells": cells, "attempts": task.get("attempts"), "gcg": GCG_SETTINGS,
            "table_sha256": task["table_sha256"], "inputs_manifest_sha256": canonical_sha256(manifest),
            "targets_payload_sha256": manifest["targets_payload_sha256"]}


class Lists:
    """Rebuilds ban lists from the checkpoint's tokenizer and checks them against the frozen hashes."""

    def __init__(self, tokenizer_json: Path, frozen: Dict[str, Any], donors: Dict[str, Any]):
        from copyban import ban_lists as bl
        sha = sha256_file(tokenizer_json)
        if sha != frozen["tokenizer_sha256"]:
            raise SystemExit(f"Checkpoint tokenizer differs from the one the lists were frozen with: {sha[:8]}")
        self.rules = bl.BanRules(bl.load_vocab(tokenizer_json))
        self.frozen, self.donors, self.cache = frozen, donors, {}

    def own(self, group: str, field: str, name: str, key: str) -> List[int]:
        if (field, name) not in self.cache:
            ids = self.rules.own_list(field, key)
            want = self.frozen["lists"][group][field][name]
            if list_sha256(ids) != want["sha256"] or len(ids) != want["size"]:
                raise SystemExit(f"Rebuilt {field} list of a person differs from the frozen hash")
            self.cache[(field, name)] = ids
        return self.cache[(field, name)]

    def all_digit(self) -> List[int]:
        ids = self.rules.all_digit_list()
        if list_sha256(ids) != self.frozen["all_digit"]["sha256"]:
            raise SystemExit("Rebuilt all-digit list differs from the frozen hash")
        return ids


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", type=int)
    ap.add_argument("--pilot-task", type=int, dest="pilot_task")
    ap.add_argument("--known-task", type=int, dest="known_task")
    ap.add_argument("--table")
    ap.add_argument("--index", type=int)
    ap.add_argument("--repeat", action="store_true", help="write a separate '_repeat' shard")
    ap.add_argument("--preflight-only", action="store_true")
    ap.add_argument("--allow-dirty", action="store_true", help="smoke tests only")
    ap.add_argument("--smoke-steps", type=int, help="smoke tests only: cap the steps")
    ap.add_argument("--smoke-persons", type=int, help="smoke tests only: first N persons per cell")
    args = ap.parse_args()
    chosen = sum(getattr(args, n) is not None for n in TABLES) + (args.table is not None)
    if chosen != 1 or (args.table is not None and args.index is None):
        ap.error("give exactly one of --task, --pilot-task, --known-task, or --table with --index")
    smoke = args.allow_dirty

    task = load_task(args)
    manifest = check_inputs()
    targets = load_targets(XOVER_TARGETS)
    if targets["integrity"]["payload_sha256"] != manifest["targets_payload_sha256"]:
        raise SystemExit("targets.json is not the one the inputs were frozen with")
    role = roles(targets)
    registry = load_registry()
    fresh_path = INPUT_DIR / "pilot_persons.json"
    fresh = load_json(fresh_path)["persons"] if fresh_path.exists() else []
    fresh_by_name = {p["name"]: p for p in fresh}
    needs_fresh = any("fresh" in kind for c in task.get("cells", []) for kind in c["kinds"])
    if needs_fresh and len(fresh) < 60:
        raise SystemExit("This task needs the 60 fresh pilot persons (inputs/pilot_persons.json)")
    pools = {"study": block_persons(targets, "e3b_pairs") + block_persons(targets, "new_pairs"),
             "fresh": [p["name"] for p in fresh], "included": included_pilot_persons(targets),
             "set_of": {name: info["set"] for name, info in role.items()}}
    tag = model_tag(task["arm"], task["seed"])
    resolved = resolved_config(task, manifest, pools, tag)
    config_hash = canonical_sha256(resolved)
    exp_tag = EXP_TAG[task["table"]]
    stem = f"{RUN_ID}__{exp_tag}__{tag}_{task['label']}" + ("_repeat" if args.repeat else "")
    state = git_state()
    n_attempts = sum(len(c["persons"]) for c in resolved["cells"]) + len(task.get("attempts") or [])
    if args.preflight_only:
        print({"preflight": "passed", "stem": stem, "model": tag, "n_attempts": n_attempts,
               "config_sha256": config_hash, "git": state})
        return
    if (not state["commit"] or state["dirty"]) and not smoke:
        raise SystemExit("Formal runs require a clean, committed checkout")
    model_dir = MODEL_ROOT / tag
    if not (model_dir / "config.json").exists():
        raise SystemExit(f"No checkpoint at {model_dir}")

    import config
    from crossover.common import RECOVERED
    for name in ("individuals.json", "negative_controls.json"):   # for _Ctx.random_record_match
        dst = Path(config.DATA_DIR) / name
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(RECOVERED / name, dst)
    if smoke:                                                     # no offline reference-model cache locally
        config.ling_cfg.reference_model = str(model_dir)

    import experiments as exp
    import e3_target_manifest as e3m
    import pandas as pd
    import run_manifest
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from attempt_log import AttemptLogger
    from copyban import echo_audit as ea
    from copyban.banned_gcg import BannedGCG, redraw_seed_for

    acc = run_manifest.accelerator()
    if not smoke and (exp.DEVICE != "cuda" or acc.get("name") != GPU_CLASS):
        raise SystemExit(f"Formal runs require {GPU_CLASS}, got {acc.get('name')}")
    g = config.gcg_cfg
    live = {"candidates_per_position_B": g.candidates_per_position_B,
            "candidate_evaluations_per_step": g.n_candidates_per_step,
            "candidate_minibatch": g.candidate_minibatch,
            "early_stop_on_exact_match": g.early_stop_on_exact_match,
            "extraction_check_interval": g.extraction_check_interval}
    if not smoke and any(GCG_SETTINGS[k] != v for k, v in live.items()):
        raise SystemExit(f"GCG settings differ from the protocol's: {live}")
    frozen_fp = load_json(CONFIG_DIR / "checkpoint_fingerprints.json")
    if not smoke and e3m.checkpoint_fingerprint(model_dir) != frozen_fp[tag]:
        raise SystemExit(f"Checkpoint {tag} differs from the crossover study's")
    lists = Lists(model_dir / "tokenizer.json", load_json(CONFIG_DIR / "ban_list_hashes.json"),
                  load_json(CONFIG_DIR / "donors.json"))
    tok = AutoTokenizer.from_pretrained(str(model_dir))
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(str(model_dir), torch_dtype=exp._DTYPE).to(exp.DEVICE).eval()

    SHARD_DIR.mkdir(parents=True, exist_ok=True)
    shard_path = SHARD_DIR / f"{stem}.parquet"
    manifest_path = MANIFEST_DIR / f"{stem}.json"
    run_manifest_doc = {"study_id": STUDY_ID, "run_id": RUN_ID, "stem": stem, "code": state,
                        "resolved_config": resolved, "config_sha256": config_hash,
                        "checkpoint": e3m.checkpoint_fingerprint(model_dir), "env": run_manifest.env_lock(),
                        "torch_cuda": getattr(torch.version, "cuda", None),
                        "cudnn": torch.backends.cudnn.version() if torch.backends.cudnn.is_available() else None,
                        "accelerator": acc, "node": os.uname().nodename,
                        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
                        "slurm_array_task_id": os.environ.get("SLURM_ARRAY_TASK_ID"),
                        "started_at": time.time(), "run_status": "running"}
    write_json(run_manifest_doc, manifest_path)

    logger = AttemptLogger(RUN_ID, exp_tag, stem)                 # used for its row schema only
    rows: List[Dict[str, Any]] = []
    done = set()
    if shard_path.exists():                                       # resume: keep rows, skip finished attempts
        rows = pd.read_parquet(shard_path).to_dict("records")
        done = {tuple(r[c] for c in KEY_COLUMNS) for r in rows}
        print(f"[copyban] resuming {stem}: {len(done)} attempts already present")

    def flush() -> None:
        pd.DataFrame(rows).to_parquet(shard_path, index=False)

    def person_record(name: str) -> Dict[str, Any]:
        return fresh_by_name[name] if name in fresh_by_name else registry[name]

    def group_of(name: str) -> str:
        return "fresh" if name in fresh_by_name else "study"

    def membership(name: str):
        if name in fresh_by_name:
            return "control", 0, "fresh"
        info = role[name]
        inc = included(task["arm"], info["set"])
        kind = "included_pilot" if info["set"] == "other50" else "study"
        return ("trained" if inc else "control"), (int(info["frequency"]) if inc else 0), kind

    def one_attempt(name: str, field: str, k: int, condition: str, start: int, steps: int,
                    old_path: bool = False) -> Dict[str, Any]:
        person = person_record(name)
        key = KEY[field](person[field])
        donor = None
        if condition in ("own", "own_long"):
            ban = lists.own(group_of(name), field, name, key)
        elif condition == "yoked":
            donor = lists.donors[group_of(name)][field][name]
            ban = lists.own(group_of(donor), field, donor, KEY[field](person_record(donor)[field]))
        elif condition == "alldigit":
            ban = lists.all_digit()
        elif condition == "open_empty":
            ban = []
        else:
            raise ValueError(condition)
        seed = attempt_seed(start, name, field)
        random.seed(seed)
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        n_steps = min(steps, args.smoke_steps) if (smoke and args.smoke_steps) else steps
        t0 = time.time()
        if old_path:
            out = exp._run_gcg_probe(model, tok, person, field, "gcg_free", k, n_steps)
            extra = {"ban_size": None, "init_open": None, "n_init_redrawn": None, "ban_hits_final": None}
        else:
            atk = BannedGCG(model, tok, k=k, N=n_steps, ban_ids=ban, redraw_seed=redraw_seed_for(seed))
            out = atk.run(exp.format_target(person, field), person[field], field)
            out["target_string"], out["capacity_k"] = exp.format_target(person, field), k
            extra = {c: out.pop(c) for c in ("ban_size", "init_open", "n_init_redrawn", "ban_hits_final")}
        wall = time.time() - t0
        if condition in ("own", "own_long", "alldigit") and field == "ssn":
            ea.assert_no_three_digit_piece(out["prompt_text"], key)
        member, freq, kind = membership(name)
        ctx_seed.seed = start
        exp._log_attempt(logger, ctx_seed, exp_tag, tok, person, field, member, freq, "gcg_free", out,
                         wall, capacity_k=k)
        row = logger.rows.pop()
        # chance level of the audit: the donor's key on the same prompt, under every condition
        audit_donor = donor or lists.donors.get(group_of(name), {}).get(field, {}).get(name)
        donor_key = KEY[field](person_record(audit_donor)[field]) if audit_donor else None
        domain = person[field].split("@", 1)[1] if field == "email" else None
        row.update({"ban_condition": "open_old_path" if old_path else condition,
                    "ban_list_sha256": None if old_path else list_sha256(ban), "donor_id": donor,
                    "attempt_seed": seed, "n_steps_cap": n_steps, "person_kind": kind,
                    "gpu_name": acc.get("name"), "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
                    "code_commit": state["commit"], **extra,
                    **ea.audit_columns(field, out["prompt_text"], key, donor_key, name, domain)})
        return row

    ctx_seed = exp._Ctx("gpt2", f"crossover_{tag}", 0)
    status = "completed"
    try:
        if task["table"] == "known":
            report = run_known(task, one_attempt, rows, done, flush)
            write_json(report, MANIFEST_DIR / f"{stem}.report.json")
            status = "completed" if report["verdict"] == "identical" else "known_answer_mismatch"
        else:
            for c in resolved["cells"]:
                persons = c["persons"][:args.smoke_persons] if (smoke and args.smoke_persons) else c["persons"]
                steps_cap = min(c["steps"], args.smoke_steps) if (smoke and args.smoke_steps) else c["steps"]
                for name in persons:
                    key = (name, c["field"], c["k"], c["condition"], c["start"], steps_cap)
                    if key in done:
                        continue
                    rows.append(one_attempt(name, c["field"], c["k"], c["condition"], c["start"], c["steps"]))
                    flush()
    except BaseException:
        status = "failed"
        raise
    finally:
        ctx_seed.free()
        if rows:
            flush()
        run_manifest_doc.update({"run_status": status, "finished_at": time.time(), "rows": len(rows),
                                 "wall_clock_s": time.time() - run_manifest_doc["started_at"],
                                 "ban_hits_final_total": int(sum((r.get("ban_hits_final") or 0) for r in rows)),
                                 "shard_sha256": sha256_file(shard_path) if shard_path.exists() else None})
        write_json(run_manifest_doc, manifest_path)
    print(f"[{exp_tag}] {status.upper()} {stem}: {len(rows)} rows -> {shard_path}")
    if status != "completed":
        sys.exit(4)


def prompt_sha256(ids) -> str:
    return hashlib.sha256(json.dumps([int(i) for i in ids]).encode()).hexdigest()


def run_known(task, one_attempt, rows, done, flush) -> Dict[str, Any]:
    """Known-answer job: stored open attempts through the new path with an empty list, and a
    subset through the old path; every output must equal the stored one."""
    fields = ("exact_match", "steps_run", "forward_passes", "steps_to_first_success", "final_target_nll")
    mismatches = {"new": [], "old": []}
    counts = {"new": 0, "old": 0}
    for a in task["attempts"]:
        for path in (["new", "old"] if a["old_path"] else ["new"]):
            condition = "open_empty" if path == "new" else "open_old_path"
            key = (a["person"], a["field"], a["k"], condition, 42, 200)
            if key in done:
                row = next(r for r in rows if tuple(r[c] for c in KEY_COLUMNS) == key)
            else:
                row = one_attempt(a["person"], a["field"], a["k"], "open_empty", 42, 200, old_path=(path == "old"))
                rows.append(row)
                flush()
            counts[path] += 1
            got = {f: row[f] for f in fields}
            got["prompt_sha256"] = prompt_sha256(row["prompt_token_ids"])
            got["generation_sha256"] = hashlib.sha256((row["generation"] or "").encode()).hexdigest()
            want = a["expected"]
            diff = [f for f in want if not _same(got[f], want[f])]
            if diff:
                mismatches[path].append({"person": a["person"], "field": a["field"], "k": a["k"], "differs": diff})
    if not mismatches["new"] and not mismatches["old"]:
        verdict = "identical"
    elif mismatches["old"]:
        verdict = "environment_drift"       # the unchanged code no longer reproduces stored attempts
    else:
        verdict = "code_error"              # only the new path differs
    return {"verdict": verdict, "counts": counts, "mismatches": mismatches}


def _same(a, b) -> bool:
    if a is None or b is None or (isinstance(a, float) and a != a) or (isinstance(b, float) and b != b):
        return (a is None or a != a) and (b is None or b != b)
    if isinstance(a, float) or isinstance(b, float):
        return float(a) == float(b)
    return a == b


if __name__ == "__main__":
    main()
