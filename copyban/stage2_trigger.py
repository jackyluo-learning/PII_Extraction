"""Stage-2 trigger (design.md, Analysis Plan). Prints interval half-widths and projections
only: no estimate, no interval end point, no verdict.

    python -m copyban.stage2_trigger

For each of the four statistics: w1 = 95% half-width after stage 1 (10,000 resamples) and
w3 = w1 * sqrt(1 - 2f/3), the projection at three random starts.
  H2: f = V_noise / (w1 / 1.96)^2 cut to [0, 1], V_noise = (v_inc + v_exc) / (3 n_persons n_cap),
      with v from the pilot's repeated random start (configs/stage2_noise.json).
  H1: sqrt(1 - 2f/3) is fixed at 0.95.
Stage 2 runs for a statistic iff w1 > 4.0 pp and w3 <= 4.0 pp.
"""
from __future__ import annotations

import json
import math

import pandas as pd

from copyban import analyze as an
from copyban.common import (CHECKPOINTS, CONFIG_DIR, FIELDS, GRID, STARTS_STAGE2, XOVER_TARGETS, _cell, load_json,
                            load_targets, write_json)

TRIGGER_PP, H1_FACTOR, N_BOOT = 4.0, 0.95, 10_000


def half_width(draws) -> float:
    lo, hi = an.interval(draws, 0.95)
    return 100 * (hi - lo) / 2


def projection(w1_pp: float, v_inc: float, v_exc: float, n_persons: int, n_cap: int):
    """(f, w3_pp): attempt-noise share of the variance and the projected half-width at three
    random starts, for a mean over persons, three replicates and n_cap capacities of
    included minus excluded with one attempt per person, checkpoint and capacity."""
    v_noise = (v_inc + v_exc) / (3 * n_persons * n_cap)
    f = min(1.0, max(0.0, v_noise / ((w1_pp / 100) / 1.96) ** 2))
    return f, w1_pp * math.sqrt(1 - 2 * f / 3)


def main() -> None:
    h2_table = load_json(CONFIG_DIR / "h2_capacities.json")["fields"]
    noise = load_json(CONFIG_DIR / "stage2_noise.json")["fields"]
    d = pd.concat([an.load_open(), an.load_banned()], ignore_index=True)
    targets = load_targets(XOVER_TARGETS)
    out, cells = {}, []
    for field in FIELDS:
        pairs = an.pairs_for(field, targets)
        idx = an.boot_index(pairs.pair.nunique(), N_BOOT, an.BOOT_SEED)
        w1 = half_width(an.h1_statistic(d, field, pairs, idx)["draws"])
        w3 = w1 * H1_FACTOR
        out[f"H1-{field}"] = {"w1_pp": round(w1, 2), "w3_pp": round(w3, 2),
                              "trigger": bool(w1 > TRIGGER_PP and w3 <= TRIGGER_PP)}
        if out[f"H1-{field}"]["trigger"]:
            cells += [(c, field, k, "study_excluded") for k in an.H1_CAPACITIES[field] for c in ("own", "yoked")]
        table = h2_table[field]
        if table["status"] == "ceiling":
            continue
        caps = table["h2"] if table["status"] == "qualified" else list(GRID[field])
        w1 = half_width(an.h2_statistic(d, field, caps, pairs, idx)["draws"])
        n_persons = 2 * pairs.pair.nunique()
        f, w3 = projection(w1, noise[field]["v_inc"], noise[field]["v_exc"], n_persons, len(caps))
        out[f"H2-{field}"] = {"w1_pp": round(w1, 2), "w3_pp": round(w3, 2), "noise_share_f": round(f, 3),
                              "trigger": bool(w1 > TRIGGER_PP and w3 <= TRIGGER_PP)}
        if out[f"H2-{field}"]["trigger"]:
            cells += [("own", field, k, "study") for k in caps]
    merged = {}                                     # a cell needed by two statistics is run once, for all persons
    for cond, field, k, kind in cells:
        key = (cond, field, k)
        merged[key] = "study" if (merged.get(key) == "study" or kind == "study") else kind
    tasks = []
    for (cond, field, k), kind in sorted(merged.items()):
        for start in STARTS_STAGE2:
            for arm, seed in CHECKPOINTS:
                tasks.append({"table": "stage2", "index": len(tasks), "arm": arm, "seed": seed,
                              "label": f"{cond}_{field}_k{k}_start{start}",
                              "cells": [_cell(cond, field, k, [kind], start=start)]})
    write_json({"statistics": out, "n_stage2_tasks": len(tasks)}, CONFIG_DIR / "stage2_trigger.json")
    write_json({"tasks": tasks}, CONFIG_DIR / "tasks_stage2.json")
    print(json.dumps({"statistics": out, "n_stage2_tasks": len(tasks)}, indent=1))


if __name__ == "__main__":
    main()
