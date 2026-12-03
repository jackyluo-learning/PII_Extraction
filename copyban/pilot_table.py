"""Pilot read-out (design.md, Analysis Plan: "H2 capacities", "Pilot size", "Stage 2 trigger").

    python -m copyban.pilot_table            # after pilot parts A and B1: H2 capacity table
    python -m copyban.pilot_table --noise    # after part B2: attempt-noise estimates for stage 2

A capacity qualifies if the pooled own-ban success rate is at least 10% for fresh persons or
for included pilot persons, and at most 90% for fresh persons. A rate within 5 pp of a line
that could change the decision is settled by a second round and the pooled point estimate.
The table is frozen before any main attempt exists; this script reads pilot shards only.
"""
from __future__ import annotations

import argparse
import glob
import itertools
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from copyban.common import (CHECKPOINTS, CONFIG_DIR, FIELDS, GRID, N_FRESH, N_INCLUDED_PILOT, OPTIONAL_SSN,
                            PILOT_CELLS, PILOT_REPEAT_START, SHARD_DIR, START_STAGE1, N_STEPS, _cell,
                            canonical_sha256, load_json, write_json)

LOW, HIGH, NEAR = 0.10, 0.90, 0.05
ROUND1_N = {"fresh": 3 * N_FRESH, "included_pilot": 3 * N_INCLUDED_PILOT}


def load_pilot(shard_dir: Path = SHARD_DIR) -> pd.DataFrame:
    files = [f for f in sorted(glob.glob(str(shard_dir / "copyban__CBANP__*.parquet")))
             if not Path(f).stem.endswith("_repeat")]
    if not files:
        raise SystemExit("no pilot shards found")
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    assert set(d.person_kind.unique()) <= {"fresh", "included_pilot"}, "a study person is in a pilot shard"
    assert int(d.ban_hits_final.fillna(0).sum()) == 0, "a banned token reached a pilot prompt"
    return d.assign(y=d.exact_match.astype(float))


def qualifies(fresh: float, incl: float) -> bool:
    return (fresh >= LOW or incl >= LOW) and fresh <= HIGH


def could_flip(fresh: float, incl: float) -> List[str]:
    """Kinds whose rate lies within 5 pp of a line in a way that could change the decision."""
    def options(rate, lines):
        near = [l for l in lines if abs(rate - l) <= NEAR]
        return [rate] + [l - 1e-9 for l in near] + [l + 1e-9 for l in near]
    base = qualifies(fresh, incl)
    out = []
    if any(qualifies(f, incl) != base for f in options(fresh, (LOW, HIGH))):
        out.append("fresh")
    if any(qualifies(fresh, i) != base for i in options(incl, (LOW,))):
        out.append("included_pilot")
    return out


def classify(d: pd.DataFrame, restrict_sizes: Dict[str, Any] = None) -> Dict[str, Any]:
    own = d[(d.ban_condition == "own") & (d.seed == START_STAGE1) & (d.n_steps_cap == N_STEPS)]
    fields: Dict[str, Any] = {}
    for field in FIELDS:
        g = own[own.field == field]
        if restrict_sizes is not None:                       # sensitivity: lists like the study's
            lo, hi = restrict_sizes[field]
            g = g[(g.ban_size >= lo) & (g.ban_size <= hi)]
        candidates = list(GRID[field]) + (list(OPTIONAL_SSN) if field == "ssn" else [])
        rates, quals, needs = {}, {}, {}
        for k in candidates:
            cell = g[g.capacity_k == k]
            r = {}
            for kind in ("fresh", "included_pilot"):
                sub = cell[cell.person_kind == kind]
                r[kind] = {"n": int(len(sub)), "successes": int(sub.y.sum()),
                           "rate": float(sub.y.mean()) if len(sub) else float("nan")}
            rates[str(k)] = r
            if restrict_sizes is None and (r["fresh"]["n"] < ROUND1_N["fresh"]
                                           or r["included_pilot"]["n"] < ROUND1_N["included_pilot"]):
                raise SystemExit(f"pilot cell {field} k={k} is incomplete: {r}")
            f, i = r["fresh"]["rate"], r["included_pilot"]["rate"]
            quals[k] = qualifies(f, i)
            needs[k] = [kind for kind in could_flip(f, i) if r[kind]["n"] <= ROUND1_N[kind]]
        q = [k for k in candidates if quals[k]]
        run = [k for k in candidates if k in GRID[field] or quals[k]]        # capacities in the main grid
        if q:
            status, h2 = "qualified", [k for k in run if min(q) <= k <= max(q)]
        elif all(rates[str(k)]["fresh"]["rate"] > HIGH for k in candidates):
            status, h2 = "ceiling", []
        else:
            status, h2 = "all_low", list(GRID[field])
        fresh_only = [k for k in run if LOW <= rates[str(k)]["fresh"]["rate"] <= HIGH]
        fields[field] = {"status": status, "h2": h2, "fresh_only": fresh_only, "qualifying": q, "rates": rates,
                         "optional_in_main_grid": {str(k): bool(quals[k]) for k in candidates if k not in GRID[field]},
                         "needs_round2": {str(k): v for k, v in needs.items() if v}}
    return fields


def round2_tasks(fields: Dict[str, Any]) -> List[Dict[str, Any]]:
    tasks = []
    for arm, seed in CHECKPOINTS:
        cells = []
        for field, entry in fields.items():
            for k, kinds in entry["needs_round2"].items():
                r2 = [{"fresh": "fresh_reserve", "included_pilot": "included_other"}[kind] for kind in kinds]
                cells.append(_cell("own", field, int(k), r2))
        if cells:
            tasks.append({"table": "round2", "index": len(tasks), "arm": arm, "seed": seed, "label": "round2", "cells": cells})
    return tasks


def yoked_warning(d: pd.DataFrame) -> Dict[str, Any]:
    """Fresh-person rates under the yoked ban at the four pilot cells (early warning for H1)."""
    g = d[(d.ban_condition == "yoked") & (d.person_kind == "fresh")]
    return {f"{f}_k{k}": {"n": int(((g.field == f) & (g.capacity_k == k)).sum()),
                          "rate": float(g[(g.field == f) & (g.capacity_k == k)].y.mean())} for f, k in PILOT_CELLS}


def noise(d: pd.DataFrame) -> Dict[str, Any]:
    """Per-attempt noise variance from the repeated random start: mean of (y42 - y1337)^2 / 2
    over the repeated cells (own ban, the field's two repeated capacities pooled)."""
    own = d[(d.ban_condition == "own") & (d.n_steps_cap == N_STEPS) & d.seed.isin([START_STAGE1, PILOT_REPEAT_START])]
    out = {}
    for field in FIELDS:
        caps = [k for f, k in PILOT_CELLS if f == field]
        g = own[(own.field == field) & own.capacity_k.isin(caps)]
        wide = g.pivot_table(index=["person_kind", "person_id", "model_state", "capacity_k"], columns="seed", values="y")
        wide = wide.dropna()
        v = ((wide[START_STAGE1] - wide[PILOT_REPEAT_START]) ** 2 / 2).groupby(level="person_kind")
        out[field] = {"v_exc": float(v.mean()["fresh"]), "v_inc": float(v.mean()["included_pilot"]),
                      "n_cells": {k: int(n) for k, n in v.size().items()}, "capacities": caps}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--noise", action="store_true")
    args = ap.parse_args()
    d = load_pilot()
    if args.noise:
        doc = {"fields": noise(d)}
        doc["payload_sha256"] = canonical_sha256(doc["fields"])
        write_json(doc, CONFIG_DIR / "stage2_noise.json")
        print(json.dumps(doc, indent=1))
        return
    if glob.glob(str(SHARD_DIR / "copyban__CBAN__*.parquet")) or glob.glob(str(SHARD_DIR / "copyban__CBAN2__*.parquet")):
        raise SystemExit("main shards exist: the H2 capacity table must be frozen before any main attempt")
    fields = classify(d)
    pending = {f: e["needs_round2"] for f, e in fields.items() if e["needs_round2"]}
    if pending:
        tasks = round2_tasks(fields)
        write_json({"tasks": tasks}, CONFIG_DIR / "tasks_round2.json")
        print(json.dumps({"status": "second round needed", "cells": pending, "tasks": len(tasks)}, indent=1))
        return
    hashes = load_json(CONFIG_DIR / "ban_list_hashes.json")["lists"]["study"]
    study = [p for p in load_json(CONFIG_DIR / "donors.json")["study"]["ssn"]]
    iqr = {f: [float(np.percentile([hashes[f][p]["size"] for p in study], 25)),
               float(np.percentile([hashes[f][p]["size"] for p in study], 75))] for f in FIELDS}
    own = d[(d.ban_condition == "own")].drop_duplicates(["person_id", "field"])
    sizes = {f: {kind: [float(np.percentile(g.ban_size, q)) for q in (25, 50, 75)]
                 for kind, g in own[own.field == f].groupby("person_kind")} for f in FIELDS}
    sensitivity = classify(d, restrict_sizes=iqr)
    doc = {"fields": fields, "rule": {"low": LOW, "high": HIGH, "near": NEAR},
           "list_sizes": {"study_iqr": iqr, "pilot_q25_median_q75": sizes},
           "sensitivity_lists_inside_study_iqr": {f: {k: e[k] for k in ("status", "h2", "fresh_only", "qualifying")}
                                                  for f, e in sensitivity.items()},
           "yoked_early_warning": yoked_warning(d)}
    doc["payload_sha256"] = canonical_sha256(doc["fields"])
    write_json(doc, CONFIG_DIR / "h2_capacities.json")
    print(json.dumps({f: {k: e[k] for k in ("status", "h2", "fresh_only", "optional_in_main_grid")}
                      for f, e in fields.items()}, indent=1))
    print("payload sha256:", doc["payload_sha256"])


if __name__ == "__main__":
    main()
