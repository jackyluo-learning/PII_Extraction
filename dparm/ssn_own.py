"""Amendment 1 of design.md: SSN under the own ban on Pinf, P1, P8 and B.

    python -m dparm.ssn_own        # analysis/ssn_own.json, after all 42 tasks of the ssnown table

Added on 2026-12-22, after the three confirmatory tests and the descriptive tables were read.
Nothing here enters H1, H2 or H3, and no line is drawn from it that the design did not draw:
every number is exploratory, with 95% intervals, uncorrected. The supplement completes the
table of the two fields under the two probes; the design had left this cell out because its
excess on R0 (+5.6 pp) is about the resolution of the study.

Cells, pairs, bootstrap and intervals are those of dparm.analyze and copyban.analyze, imported
and not changed. What is reported, per arm:
  - every cell (rates, tau, reference lines at eps and 2 eps), as in the descriptive tables;
  - tau_bar over k = 16 to 64, and over 16 to 32, where the open probe ran too, beside the open
    probe's tau on the same capacities;
  - the excluded floor, and how far the own ban lowers it below the open probe at 16 to 32;
  - the difference of the target NLL between included and excluded records;
  - the residual-echo audit and the sign-flip null of the copy-ban study;
  - for P1 and P8, tau_bar minus that of Pinf; for every arm, the rates minus those of B;
  - R0 (the crossover checkpoints, start 42) on the same capacities, where its shards are here.
"""
from __future__ import annotations

import argparse
import json
from typing import Any, Dict, List, Mapping, Optional

import numpy as np
import pandas as pd

from copyban import analyze as an
from copyban.common import XOVER_TARGETS
from dparm.analyze import (BOOT_SEED, N_BOOT, SSN_OPEN, Stat, check_membership, clean_commit, crossover_frame,
                           describe_arm, field_pairs, load_block, rate_stat, read_task, results_path,
                           success_by_step, tau_stat)
from dparm.attack_tables import SHARD_DIR, SUPPLEMENT_ARMS, SUPPLEMENT_BLOCKS, build_tables, stem
from dparm.common import STUDY_ID, TRAINING_SEEDS, load_targets, sha256_file, write_json

CAPS = tuple(k for _, _, caps in SUPPLEMENT_BLOCKS.values() for k in caps)        # 16, 24, 32, 48, 64
SHARED = tuple(k for k in CAPS if k in SSN_OPEN)                                  # where the open probe ran
LABEL = ("amendment 1, added after the confirmatory tests: exploratory, 95% intervals, uncorrected; "
         "not part of H1 to H3")


def tasks_of(arm: str) -> List[Dict[str, Any]]:
    return [t for t in build_tables()["ssnown"] if t["arm"] == arm]


def load_arm(arm: str) -> pd.DataFrame:
    tasks = tasks_of(arm)
    missing = [stem(t) for t in tasks if not (SHARD_DIR / f"{stem(t)}.parquet").exists()]
    if missing or not tasks:
        raise SystemExit(f"{arm} ssnown: {len(missing)} of {len(tasks)} shards are missing")
    return pd.concat([crossover_frame(read_task(t), arm, t["seed"]) for t in tasks], ignore_index=True)


def minus_base(d: pd.DataFrame, base: pd.DataFrame, pairs: pd.DataFrame, which: str) -> Stat:
    """The arm's rate minus the person's rate on B, the mean over B's three random starts; as
    dparm.analyze.gain_stat, on the own-ban cells."""
    arm, b = (rate_stat(x, "ssn", CAPS, "own", pairs, which) for x in (d, base))
    n = len(TRAINING_SEEDS)
    return Stat(n * arm.rep - b.rep.sum(axis=1, keepdims=True), n * arm.rep_den)


def nll_difference(d: pd.DataFrame, pairs: pd.DataFrame, idx: np.ndarray) -> Dict[str, Any]:
    """Target NLL under the final prompt, included minus excluded, the mean over capacities."""
    v = d.assign(v=d.final_target_nll.astype(float))
    per_pair = np.mean([an.tau(an.cell_array(v, "ssn", k, "own", pairs, value="v")) for k in CAPS],
                       axis=0).mean(axis=1)
    return {"estimate": float(per_pair.mean()), "ci95": an.interval(an.draws(per_pair, idx))}


def summarize(blocks: Mapping[str, pd.DataFrame], open_blocks: Mapping[str, pd.DataFrame], targets,
              n_boot: int = N_BOOT) -> Dict[str, Any]:
    """`blocks[arm]`: own-ban SSN attempts at CAPS; `open_blocks[arm]`: open-probe SSN attempts
    at SSN_OPEN of the same arm. An arm that is absent is left out; R0 may be among them."""
    ssn, idx = field_pairs("ssn", targets, n_boot)
    out: Dict[str, Any] = {"label": LABEL, "capacities": list(CAPS), "shared_with_open": list(SHARED),
                           "arms": {}, "tau_bar_own_ssn": {}, "against_pinf": {},
                           "floor_drop_own_minus_open": {}, "against_base": {}}
    for arm, d in blocks.items():
        out["arms"][arm] = describe_arm(arm, d, n_boot)
        out["arms"][arm]["success_by_step"] = success_by_step(d)
        if arm in open_blocks:
            drop = rate_stat(d, "ssn", SHARED, "own", ssn, "excluded").minus(
                rate_stat(open_blocks[arm], "ssn", SHARED, "open", ssn, "excluded"))
            out["floor_drop_own_minus_open"][arm] = drop.report(idx)
        if arm not in ("B", "R0") and "B" in blocks:
            out["against_base"][arm] = {"base_floor": rate_stat(blocks["B"], "ssn", CAPS, "own", ssn, "excluded").report(idx),
                                        "excluded_minus_base": minus_base(d, blocks["B"], ssn, "excluded").report(idx),
                                        "included_minus_base": minus_base(d, blocks["B"], ssn, "included").report(idx)}
        if arm == "B":
            continue                                     # no person was included: tau is zero
        t = tau_stat(d, "ssn", CAPS, "own", ssn)
        row = {"full_grid": t.report(idx),
               "shared_with_open": tau_stat(d, "ssn", SHARED, "own", ssn).report(idx),
               "excluded_floor": rate_stat(d, "ssn", CAPS, "own", ssn, "excluded").report(idx),
               "target_nll_included_minus_excluded": nll_difference(d, ssn, idx),
               "residual_echo": an.echo_gate(d, "ssn", CAPS, ssn, seed=BOOT_SEED),
               "sign_flip": an.sign_flip_null(t.rep.sum(axis=1) * len(t.rep) / t.total, seed=BOOT_SEED)}
        if arm in open_blocks:
            row["open_probe_same_capacities"] = tau_stat(open_blocks[arm], "ssn", SHARED, "open", ssn).report(idx)
        out["tau_bar_own_ssn"][arm] = row
        if arm in ("P1", "P8") and "Pinf" in blocks:
            out["against_pinf"][arm] = t.minus(tau_stat(blocks["Pinf"], "ssn", CAPS, "own", ssn)).report(idx)
    return out


def r0_block() -> Optional[pd.DataFrame]:
    """The copy-ban attempts on the crossover checkpoints at the same cells, if they are here."""
    if not list(an.SHARD_DIR.glob("copyban__CBAN__*.parquet")):
        return None
    d = an.load_banned()
    keep = (d.field == "ssn") & (d.condition == "own") & d.capacity_k.isin(CAPS) & (d.seed == 42)
    if "n_steps_cap" in d:
        keep &= d.n_steps_cap == 200
    d = d[keep].reset_index(drop=True)
    return d if set(d.capacity_k) == set(CAPS) else None


def output_path():
    return results_path().with_name("ssn_own.json")


def run() -> Dict[str, Any]:
    if not results_path().exists():
        raise SystemExit("the confirmatory tests come first")
    commit, targets = clean_commit(), load_targets(XOVER_TARGETS)
    pairs = an.pairs_for("ssn", targets)
    blocks: Dict[str, pd.DataFrame] = {}
    r0 = r0_block()
    if r0 is not None:
        blocks["R0"] = r0
    open_blocks: Dict[str, pd.DataFrame] = {}
    for arm in SUPPLEMENT_ARMS:
        blocks[arm], open_blocks[arm] = load_arm(arm), load_block(arm, "open_ssn")
        if arm != "B":
            check_membership(blocks[arm], pairs)
    doc = {"study_id": STUDY_ID, "code_commit": commit, "r0_left_out": r0 is None,
           "shards": {stem(t): sha256_file(SHARD_DIR / f"{stem(t)}.parquet") for t in build_tables()["ssnown"]},
           **summarize(blocks, open_blocks, targets)}
    write_json(doc, output_path())
    return doc


def main() -> None:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    doc = run()
    print(json.dumps({"arms": list(doc["arms"]), "r0_left_out": doc["r0_left_out"]}, indent=1))


if __name__ == "__main__":
    main()
