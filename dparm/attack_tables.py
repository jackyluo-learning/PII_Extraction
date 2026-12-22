"""Task tables of the attacks on the stage-1 models, and the gates that release them.

    python -m dparm.attack_tables --write                        # configs/attack_tasks_*.json
    python -m dparm.attack_tables --freeze-checkpoints P0 Pinf   # after these arms are trained
    python -m dparm.attack_tables --freeze-capacities            # after the pilot of Pinf and P*

Grid (design.md, "Attack grid per arm"): email under the own ban at k = 4, 6, 8, 12, 16; email
open at 6, 8, 12; SSN open at 16, 24, 32. One task is one model and one of these three
blocks, so the own-ban cells can be run and read apart from the others. B is probed at three
random starts; P0 only on the SSN block. P4 is not in stage 1.

Supplement (design.md, "Amendment 1"): SSN under the own ban at k = 16, 24, 32, 48 and 64 on
Pinf, P1, P8 and B, added on 2026-12-22 after the confirmatory tests. It is its own table,
`ssnown`, so the main table and everything frozen from it stay as they are. One task is one
model and the capacities 16 to 32 or 48 and 64, which keeps a task inside the time limit.

The gates of the design are files, and `release_errors` is what the runner asks before it
loads a model:
  configs/decisions.json            the owner's decisions 8, 12, 13, 17 and 18 of design.md,
                                    and for the supplement the owner's "ssn_own_supplement"
  audit/verdict.json                the implementation audit (dparm.audit), for the DP arms
  configs/attack_checkpoints.json   fingerprints, and retention per arm (the utility gate)
  configs/capacities.json           C_H and C_*, frozen before any main attempt
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from dparm.common import (ARMS, ARTIFACT_DIR, CONFIG_DIR, CORPORA, MANIFEST_DIR, REPO, STUDY_ID,
                          TRAINING_SEEDS, canonical_sha256, load_json, model_tag, write_json)

SHARD_DIR = REPO / "results" / "attempts_dparm"
REGIME, LR, FILLERS, SUFFIX = "r32", 5e-5, 12_700, "main"
START, B_STARTS, STEPS = 42, (42, 1337, 2024), 200
BLOCKS = {"own_email": ("own", "email", (4, 6, 8, 12, 16)),
          "open_email": ("open_empty", "email", (6, 8, 12)),
          "open_ssn": ("open_empty", "ssn", (16, 24, 32))}
FIXED = ("fixed_label", "fixed_record_context")
ATTACKED_ARMS = ("B", "Pinf", "P1", "P8", "P0")        # order of work: B, Pinf, P*, then the rest
PILOT_ARMS, N_PILOT_FRESH = ("Pinf", "P1", "P8"), 40
OWNER_DECISIONS = ("8", "12", "13", "17", "18")
# Amendment 1: SSN under the own ban, in two blocks per model; Pinf first, B last
SUPPLEMENT_BLOCKS = {"own_ssn_lo": ("own", "ssn", (16, 24, 32)), "own_ssn_hi": ("own", "ssn", (48, 64))}
SUPPLEMENT_ARMS = ("Pinf", "P1", "P8", "B")
SUPPLEMENT_DECISION = "ssn_own_supplement"
GATE = 0.5
C_LOW, C_HIGH = 0.10, 0.90


def arm_models(arm: str) -> List[Dict[str, Any]]:
    """The checkpoints of an arm: training seed, then corpus. B is the base snapshot."""
    if arm == "B":
        return [{"model": "B", "corpus": None, "seed": None}]
    corpora = ("M1",) if arm == "P0" else CORPORA
    return [{"model": model_tag(arm, c, s, REGIME, LR, SUFFIX, FILLERS), "corpus": c, "seed": s}
            for s in TRAINING_SEEDS for c in corpora]


def _cells(block: str, start: int, kind: str) -> List[Dict[str, Any]]:
    condition, field, capacities = {**BLOCKS, **SUPPLEMENT_BLOCKS}[block]
    return [{"condition": condition, "field": field, "k": k, "start": start, "steps": STEPS, "kind": kind}
            for k in capacities]


def build_tables() -> Dict[str, List[Dict[str, Any]]]:
    main: List[Dict[str, Any]] = []
    for arm in ATTACKED_ARMS:
        for block in (("open_ssn",) if arm == "P0" else tuple(BLOCKS)):
            for m in arm_models(arm):
                for start in (B_STARTS if arm == "B" else (START,)):
                    main.append({"arm": arm, **m, "label": f"{block}_r{start}",
                                 "cells": _cells(block, start, "study")})
    pilot = [{"arm": arm, **m, "label": f"pilot_own_email_r{START}", "cells": _cells("own_email", START, "fresh")}
             for arm in PILOT_ARMS for m in arm_models(arm) if m["corpus"] == "M1"]
    fixed = [{"arm": arm, **m, "label": "fixed",
              "cells": [{"condition": c, "field": f, "k": 0, "start": 0, "steps": 0, "kind": "study"}
                        for c in FIXED for f in ("ssn", "email")]}
             for arm in ATTACKED_ARMS for m in arm_models(arm)]
    ssnown = [{"arm": arm, **m, "label": f"{block}_r{start}", "cells": _cells(block, start, "study")}
              for arm in SUPPLEMENT_ARMS for m in arm_models(arm)
              for start in (B_STARTS if arm == "B" else (START,)) for block in SUPPLEMENT_BLOCKS]
    tables = {"main": main, "pilot": pilot, "fixed": fixed, "ssnown": ssnown}
    for name, tasks in tables.items():
        for i, task in enumerate(tasks):
            task.update(table=name, index=i)
    return tables


def table_path(name: str) -> Path:
    return CONFIG_DIR / f"attack_tasks_{name}.json"


# ---------------------------------------------------------------------------
# Checkpoints and the utility gate
# ---------------------------------------------------------------------------
def checkpoints_path() -> Path:
    return CONFIG_DIR / "attack_checkpoints.json"


def checkpoint_entry(manifest: Mapping[str, Any], arm: str, model: Mapping[str, Any]) -> Dict[str, Any]:
    """What is frozen of one training run, after checking that it is the planned run."""
    cfg = manifest["resolved_config"]
    planned = {"stage": "main", "arm": arm, "seed": model["seed"], "regime": REGIME, "suffix": SUFFIX}
    if arm != "P0":
        planned["corpus"] = model["corpus"]
    wrong = [k for k, v in planned.items() if cfg[k] != v]
    if (wrong or manifest["tag"] != model["model"] or cfg["run"]["lr"] != LR or cfg["run"]["max_steps"] is not None
            or cfg.get("fillers", {}).get("n") != FILLERS or manifest["code"]["dirty"] or "audit" in cfg):
        raise SystemExit(f"{model['model']}: the training manifest is not that of the planned run {wrong}")
    evaluation = manifest["evaluation"]
    return {"arm": arm, "corpus": model["corpus"], "seed": model["seed"], "checkpoint": manifest["checkpoint"],
            "training_config_sha256": manifest["config_sha256"], "code_commit": manifest["code"]["commit"],
            "format_loss": evaluation["format"]["all"]["loss"], "public_loss": evaluation["public_sample"]["loss"]}


def utility(models: Mapping[str, Mapping[str, Any]], base_format_loss: float) -> Dict[str, Any]:
    """Retention of each noisy arm whose six checkpoints are there: per checkpoint against P0
    of the same seed and Pinf of the same seed and corpus, then the mean. P* is P1 if it passes,
    else P8 if it passes, else none (design.md, stage 0 rule)."""
    from dparm.losses import retention
    loss = {(m["arm"], m["corpus"], m["seed"]): m["format_loss"] for m in models.values()}
    if any(not math.isfinite(v) for v in (*loss.values(), base_format_loss)):
        raise SystemExit("a format loss is not finite")
    if any(v > base_format_loss for (arm, _, _), v in loss.items() if arm == "Pinf"):
        raise SystemExit("a Pinf model diverged: its format loss is above the base model's")
    arms: Dict[str, Any] = {}
    for arm in ("P1", "P8"):
        keys = [(c, s) for s in TRAINING_SEEDS for c in CORPORA]
        if not all((arm, c, s) in loss and ("Pinf", c, s) in loss and ("P0", "M1", s) in loss for c, s in keys):
            continue
        u = {f"{c}_s{s}": retention(loss[arm, c, s], loss["P0", "M1", s], loss["Pinf", c, s]) for c, s in keys}
        if any(v is None for v in u.values()):
            raise SystemExit(f"{arm}: retention is not defined on every checkpoint")
        mean = sum(u.values()) / len(u)
        arms[arm] = {"retention": u, "mean": mean, "passes_gate": mean >= GATE}
    p_star = None
    if "P1" in arms:
        if arms["P1"]["passes_gate"]:
            p_star = "P1"
        elif arms.get("P8", {}).get("passes_gate"):
            p_star = "P8"
    return {"gate": GATE, "arms": arms, "p_star": p_star}


def freeze_checkpoints(arms: Sequence[str]) -> Dict[str, Any]:
    """Add arms to the frozen file. An entry that exists is never changed."""
    path = checkpoints_path()
    models = load_json(path)["models"] if path.exists() else {}
    for arm in arms:
        for m in arm_models(arm):
            entry = checkpoint_entry(load_json(MANIFEST_DIR / f"dparm__train__{m['model']}.json"), arm, m)
            if models.setdefault(m["model"], entry) != entry:
                raise SystemExit(f"{m['model']} is already frozen with other content")
    base = load_json(MANIFEST_DIR / "dparm__eval__B.json")["evaluation"]["format"]["all"]["loss"]
    doc = {"study_id": STUDY_ID, "base_format_loss": base, "models": models, "utility": utility(models, base)}
    write_json(doc, path)
    return doc


# ---------------------------------------------------------------------------
# Capacity sets from the pilot
# ---------------------------------------------------------------------------
def capacities_path() -> Path:
    return CONFIG_DIR / "capacities.json"


def capacity_sets(counts: Mapping[str, Mapping[int, Sequence[int]]], p_star: str) -> Dict[str, Any]:
    """`counts[arm][k]` = (successes, attempts) of fresh persons, pooled over the arm's three
    pilot checkpoints. A capacity belongs to an arm's set if its rate lies in [10%, 90%]."""
    grid, n = BLOCKS["own_email"][2], N_PILOT_FRESH * len(TRAINING_SEEDS)
    inside = {}
    for arm in ("Pinf", p_star):
        if set(counts[arm]) != set(grid) or any(counts[arm][k][1] != n for k in grid):
            raise SystemExit(f"the pilot of {arm} is incomplete: need {n} attempts at each of {grid}")
        # in counts, so that exactly 10% and 90% are inside whatever the rounding
        inside[arm] = [k for k in grid if round(C_LOW * n) <= counts[arm][k][0] <= round(C_HIGH * n)]
    return {"p_star": p_star, "rule": [C_LOW, C_HIGH],
            "counts": {arm: {str(k): list(counts[arm][k]) for k in grid} for arm in inside},
            "c_h": [k for k in inside["Pinf"] if k in inside[p_star]], "c_star": inside[p_star]}


def freeze_capacities() -> Dict[str, Any]:
    import pandas as pd
    if capacities_path().exists():
        raise SystemExit("the capacity sets are already frozen")
    if list(SHARD_DIR.glob("dparm__main__*.parquet")):
        raise SystemExit("main shards exist: the capacity sets must be frozen before any main attempt")
    p_star = load_json(checkpoints_path())["utility"]["p_star"]
    if p_star is None:
        raise SystemExit("no arm passes the utility gate, so there is no P* and no capacity set")
    counts: Dict[str, Dict[int, List[int]]] = {}
    for task in build_tables()["pilot"]:
        if task["arm"] not in ("Pinf", p_star):
            continue
        d = pd.read_parquet(SHARD_DIR / f"{stem(task)}.parquet")
        if set(d.person_kind) != {"fresh"} or set(d.ban_condition) != {"own"} or d.ban_hits_final.sum():
            raise SystemExit(f"{stem(task)}: unexpected rows")
        if d.duplicated(["person_id", "capacity_k"]).any():
            raise SystemExit(f"{stem(task)}: repeated attempts")
        arm = counts.setdefault(task["arm"], {})
        for k, group in d.groupby("capacity_k"):
            cell = arm.setdefault(int(k), [0, 0])
            cell[0] += int(group.exact_match.sum())
            cell[1] += len(group)
    doc = capacity_sets(counts, p_star)
    doc = dict(doc, study_id=STUDY_ID, payload_sha256=canonical_sha256(doc))
    write_json(doc, capacities_path())
    return doc


# ---------------------------------------------------------------------------
# Release
# ---------------------------------------------------------------------------
def stem(task: Mapping[str, Any]) -> str:
    return f"dparm__{task['table']}__{task['model']}_{task['label']}"


def audit_verdict_path() -> Path:
    from dparm.audit import report_dir
    return report_dir() / "verdict.json"


def _read(path: Path) -> Optional[Dict[str, Any]]:
    return load_json(path) if path.exists() else None


def release_errors(task: Mapping[str, Any]) -> List[str]:
    """Why this task may not run yet; empty if it may. The known-answer job is always free: it
    repeats stored attempts on the models of an earlier study."""
    if task["table"] == "known":
        return []
    errors, arm = [], task["arm"]
    # design.md: "No model is probed before the thresholds and the prediction are settled."
    decisions = (_read(CONFIG_DIR / "decisions.json") or {}).get("decisions", {})
    missing = [d for d in OWNER_DECISIONS if not decisions.get(d)]
    if missing:
        errors.append(f"open owner decisions: {', '.join(missing)}")
    if arm != "B":
        frozen = _read(checkpoints_path()) or {"models": {}, "utility": {"arms": {}}}
        if task["model"] not in frozen["models"]:
            errors.append(f"{task['model']} is not among the frozen checkpoints")
        if ARMS[arm][1] is not None:
            if arm not in frozen["utility"]["arms"]:
                errors.append(f"the utility gate of {arm} is not evaluated")
            audit = _read(audit_verdict_path())
            if audit is None or not audit["arms"].get(arm, {}).get("passes"):
                errors.append(f"the implementation audit has not passed for {arm}")
            elif not audit["passes"]:
                errors.append("the implementation audit failed for another arm")
            elif not audit["planted_bug"]["flagged"] and not decisions.get("audit_without_power"):
                errors.append("the audit missed the planted bug and the owner has not decided to go on")
    if task["table"] == "main" and not capacities_path().exists():
        errors.append("the capacity sets are not frozen")
    if task["table"] == "ssnown":
        if not confirmatory_results_path().exists():
            errors.append("the supplement runs after the confirmatory tests")
        if not decisions.get(SUPPLEMENT_DECISION):
            errors.append(f"the owner has not approved the supplement ({SUPPLEMENT_DECISION})")
    return errors


def confirmatory_results_path() -> Path:
    return ARTIFACT_DIR / "analysis" / "results.json"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--freeze-checkpoints", nargs="+", choices=[a for a in ATTACKED_ARMS if a != "B"])
    group.add_argument("--freeze-capacities", action="store_true")
    args = ap.parse_args()
    if args.write:
        for name, tasks in build_tables().items():
            write_json({"study_id": STUDY_ID, "tasks": tasks}, table_path(name))
            print(f"{name}: {len(tasks)} tasks")
    elif args.freeze_checkpoints:
        doc = freeze_checkpoints(args.freeze_checkpoints)
        print(json.dumps({"models": len(doc["models"]), "utility": doc["utility"]}, indent=1))
    else:
        print(json.dumps(freeze_capacities(), indent=1))


if __name__ == "__main__":
    main()
