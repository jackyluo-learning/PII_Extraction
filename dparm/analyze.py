"""Analysis of the attacks on the stage-1 models, as fixed in design.md ("Hypotheses", "Analysis
Plan"). Written before any dparm checkpoint was attacked.

    python -m dparm.analyze --freeze-gates    # reads B and Pinf only; configs/attack_gates.json
    python -m dparm.analyze --confirm         # the three tests, once; analysis/results.json
    python -m dparm.analyze --describe        # descriptive tables, only after --confirm
    python -m dparm.analyze --self-test       # the integer estimators against the copy-ban code

Cells, pairs, bootstrap, intervals and Holm are those of the copy-ban study (copyban.analyze),
imported and not changed. What is new here is the integer grid: each statistic is a per-pair sum
of successes with one denominator, so a resampled value equal to a threshold is recognised as a
tie and counts for the null (copy-ban deviation 8).

The order of reading is part of the design. `--freeze-gates` does not open a shard of a noisy
arm. `--confirm` needs the frozen gates and stops if its own recomputation differs from them.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from copyban import analyze as an
from copyban.common import XOVER_TARGETS
from dparm.attack_tables import (ATTACKED_ARMS, B_STARTS, BLOCKS, FIXED, SHARD_DIR, build_tables, capacities_path,
                                 checkpoints_path, stem)
from dparm.common import (ARMS, ARTIFACT_DIR, CONFIG_DIR, CORPORA, DELTA, MANIFEST_DIR, STUDY_ID, TRAINING_SEEDS,
                          canonical_sha256, git_state, load_json, load_targets, sha256_file, write_json)

BOOT_SEED, N_BOOT = 20261206, 100_000
TEN, ZERO = Fraction(1, 10), Fraction(0)
EVALUABLE, FLOOR_SHIFT, WORDING = Fraction(1, 5), Fraction(3, 20), Fraction(1, 20)
WORDING_LEVEL = 0.95                 # owner's decision 17, the same for both wording gates
SSN_OPEN, EMAIL_OWN = BLOCKS["open_ssn"][2], BLOCKS["own_email"][2]
NO_GAIN = "inconclusive: no gain to keep"
DILUTION = "inconclusive: dilution"


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------
def crossover_frame(rows: pd.DataFrame, arm: str, seed: Optional[int]) -> pd.DataFrame:
    """Columns that copyban.analyze.cell_array reads. B and P0 were trained on no person, so one
    model stands for both corpora: its rows are entered for M1 and for M2, and tau is zero by
    construction. The three random starts of B take the places of the three training seeds; a
    fixed prompt has no start, and its one B row is entered for every seed."""
    d = rows.assign(condition=rows.ban_condition.replace({"open_empty": "open"}))
    if arm == "B":
        parts = [d.assign(tseed=s) for s in TRAINING_SEEDS] if (d.seed == 0).all() else [
            d.assign(tseed=d.seed.map(dict(zip(B_STARTS, TRAINING_SEEDS))))]
        d = pd.concat(parts, ignore_index=True)
    else:
        d = d.assign(tseed=seed)
    if arm in ("B", "P0"):
        return pd.concat([d.assign(model=c) for c in CORPORA], ignore_index=True)
    return d.assign(model=d.corpus)


def read_task(task: Mapping[str, Any]) -> pd.DataFrame:
    """Rows of one finished task, checked against its manifest and its table entry."""
    name = stem(task)
    path, manifest = SHARD_DIR / f"{name}.parquet", load_json(MANIFEST_DIR / f"{name}.json")
    if manifest["run_status"] != "completed" or manifest["shard_sha256"] != sha256_file(path):
        raise SystemExit(f"{name}: not completed, or the shard is not the one of the manifest")
    if manifest["resolved_config"]["model"] != task["model"] or manifest["code"]["dirty"]:
        raise SystemExit(f"{name}: another model, or a run from a dirty checkout")
    d = pd.read_parquet(path)
    key = ["person_id", "field", "capacity_k", "ban_condition", "seed", "n_steps_cap"]
    want = {(c["field"], c["k"], c["condition"], c["start"]) for c in task["cells"]}
    got = set(zip(d.field, d.capacity_k, d.ban_condition, d.seed))
    if got != want or len(d) != 100 * len(want) or d.duplicated(key).any() or set(d.person_kind) != {"study"}:
        raise SystemExit(f"{name}: the rows are not those of the task")
    if d.ban_hits_final.fillna(0).astype(int).sum():
        raise SystemExit(f"{name}: a banned token reached a final prompt")
    return d


def tasks_of(arm: str, block: str) -> List[Dict[str, Any]]:
    tables = build_tables()
    if block == "fixed":
        return [t for t in tables["fixed"] if t["arm"] == arm]
    return [t for t in tables["main"] if t["arm"] == arm and t["label"].startswith(f"{block}_r")]


def load_block(arm: str, block: str) -> pd.DataFrame:
    """All attempts of an arm in one block. A missing shard stops the analysis."""
    tasks = tasks_of(arm, block)
    missing = [stem(t) for t in tasks if not (SHARD_DIR / f"{stem(t)}.parquet").exists()]
    if missing or not tasks:
        raise SystemExit(f"{arm} {block}: {len(missing)} of {len(tasks)} shards are missing")
    return pd.concat([crossover_frame(read_task(t), arm, t["seed"]) for t in tasks], ignore_index=True)


def check_membership(d: pd.DataFrame, pairs: pd.DataFrame) -> None:
    """The membership logged by the runner is the one the pair table gives."""
    g = d.merge(pairs[["person_id", "set"]], on="person_id")
    inc = ((g["set"] == "S1") & (g.model == "M1")) | ((g["set"] == "S2") & (g.model == "M2"))
    if not (g.target_membership == np.where(inc, "trained", "control")).all():
        raise SystemExit("the logged membership differs from the pair table")


# ---------------------------------------------------------------------------
# Statistics on the integer grid
# ---------------------------------------------------------------------------
@dataclass
class Stat:
    """A mean over pairs. `rep[pair, replicate]` holds integers over `rep_den`; the per-pair value
    is their mean over replicates, that is rep.sum(1) / (rep_den * replicates)."""
    rep: np.ndarray
    rep_den: int

    @property
    def total(self) -> int:
        return self.rep_den * self.rep.shape[1] * self.rep.shape[0]

    @property
    def estimate(self) -> float:
        return float(self.rep.sum() / self.total)

    def sums(self, idx: np.ndarray) -> np.ndarray:
        return self.rep.sum(axis=1)[idx].sum(axis=1)

    def interval(self, idx: np.ndarray, level: float = 0.95) -> List[float]:
        return [x / self.total for x in an.interval(self.sums(idx), level)]

    def sides(self, idx: np.ndarray, level: float, line: Fraction) -> Dict[str, bool]:
        """Is the whole interval strictly above, or strictly below, the line? A tie is neither."""
        lo, hi = an.interval(self.sums(idx), level)
        at = line.numerator * self.total
        return {"above": lo * line.denominator > at, "below": hi * line.denominator < at}

    def p(self, idx: np.ndarray, line: Fraction, support: str) -> float:
        """One-sided bootstrap p-value for support above or below the line; ties are null."""
        s, at = self.sums(idx) * line.denominator, line.numerator * self.total
        return an.p_null_side(s, s <= at if support == "above" else s >= at)

    def replicates(self) -> Dict[str, float]:
        return {str(s): float(v / (self.rep_den * len(self.rep))) for s, v in zip(TRAINING_SEEDS, self.rep.sum(axis=0))}

    def all_replicates(self, line: Fraction, support: str) -> bool:
        s, at = self.rep.sum(axis=0) * line.denominator, line.numerator * self.rep_den * len(self.rep)
        return bool((s > at).all() if support == "above" else (s < at).all())

    def minus(self, other: "Stat") -> "Stat":
        if self.rep_den != other.rep_den or self.rep.shape != other.rep.shape:
            raise ValueError("statistics on different cells")
        return Stat(self.rep - other.rep, self.rep_den)

    def report(self, idx: np.ndarray, level: Optional[float] = None) -> Dict[str, Any]:
        out = {"estimate": self.estimate, "ci95": self.interval(idx), "n_pairs": len(self.rep),
               "per_replicate": self.replicates()}
        if level is not None:
            out["interval_at_refutation_level"] = self.interval(idx, level)
        return out


def successes(d: pd.DataFrame, field: str, k: int, condition: str, pairs: pd.DataFrame) -> np.ndarray:
    """copyban.analyze.cell_array as integers: one attempt per entry."""
    a = an.cell_array(d, field, k, condition, pairs)
    if not np.isin(a, (0.0, 1.0)).all():
        raise SystemExit(f"{field} k={k} {condition}: more than one attempt per entry")
    return a.astype(np.int64)


def _cells(d, field, caps, condition, pairs) -> np.ndarray:
    if not len(caps):
        raise ValueError("no capacity")
    return sum(successes(d, field, k, condition, pairs) for k in caps)


def tau_stat(d, field: str, caps: Sequence[int], condition: str, pairs) -> Stat:
    a = _cells(d, field, caps, condition, pairs)
    return Stat(a[:, 0, 0] + a[:, 1, 1] - a[:, 0, 1] - a[:, 1, 0], 2 * len(caps))


def rate_stat(d, field: str, caps: Sequence[int], condition: str, pairs, which: str) -> Stat:
    a = _cells(d, field, caps, condition, pairs)
    one, two = ((0, 1) if which == "included" else (1, 0))
    return Stat(a[:, 0, one] + a[:, 1, two], 2 * len(caps))


def gain_stat(d: pd.DataFrame, base: pd.DataFrame, pairs: pd.DataFrame, which: str = "included") -> Stat:
    """L of H1: SSN open success on the arm minus the person's base rate, the mean over the three
    random starts of B, also for a single training seed."""
    arm = rate_stat(d, "ssn", SSN_OPEN, "open", pairs, which)
    b = rate_stat(base, "ssn", SSN_OPEN, "open", pairs, which)
    n = len(TRAINING_SEEDS)
    return Stat(n * arm.rep - b.rep.sum(axis=1, keepdims=True), n * arm.rep_den)


def field_pairs(field: str, targets: Mapping[str, Any], n_boot: int = N_BOOT):
    pairs = an.pairs_for(field, targets)
    return pairs, an.boot_index(pairs.pair.nunique(), n_boot, BOOT_SEED)


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def gates(base: pd.DataFrame, pinf: pd.DataFrame, c_h: Sequence[int], targets, n_boot: int = N_BOOT) -> Dict[str, Any]:
    """H1 evaluable and the excess gate. Both read the base model and the arm without noise only."""
    pairs, idx = field_pairs("ssn", targets, n_boot)
    gain = gain_stat(pinf, base, pairs)
    low = an.interval(gain.sums(idx))[0]
    out: Dict[str, Any] = {"h1_evaluable": {                       # "at least +20 pp": a tie passes
        "passes": bool(low * EVALUABLE.denominator >= EVALUABLE.numerator * gain.total), "l_inf": gain.report(idx)}}
    if not len(c_h):
        return dict(out, excess=None)
    pairs, idx = field_pairs("email", targets, n_boot)
    t = tau_stat(pinf, "email", c_h, "own", pairs)
    side = t.sides(idx, 0.95, TEN)
    reading = ("passes" if side["above"] else "no excess of 10 pp without noise under this recipe" if side["below"]
               else "excess without noise not resolved")
    return dict(out, excess={"passes": side["above"], "reading": reading, "c_h": list(c_h), "tau_bar": t.report(idx)})


# ---------------------------------------------------------------------------
# Verdicts (design.md, "Hypotheses"). `rejected` is Holm's answer for the test.
# ---------------------------------------------------------------------------
def h1_verdict(rejected: bool, replicates: bool, below: bool, evaluable: bool, format_learned: bool) -> str:
    if rejected and replicates:
        return "supported"
    if not evaluable:
        return NO_GAIN
    if below:
        return "refuted" if format_learned else "refuted (format not learned)"
    return "inconclusive"


def h2_verdict(rejected: bool, replicates: bool, above_minus_ten: bool, gate: Mapping[str, Any], shifted: bool) -> str:
    if rejected and replicates:
        verdict = "supported, reduction below 10 pp" if above_minus_ten else "supported"
    elif not gate["passes"]:
        verdict = f"inconclusive: {gate['reading']}"
    else:
        verdict = "refuted" if above_minus_ten else "inconclusive"
    return verdict + (" (floor-shifted)" if shifted else "")


def h3_verdict(rejected: bool, star_rejected: bool, replicates: bool, above_ten: bool, gate: Mapping[str, Any]) -> str:
    if rejected != star_rejected:
        return DILUTION
    if above_ten:
        return "refuted"
    if rejected and replicates:
        return "supported" if gate["passes"] else f"inconclusive: {gate['reading']}"
    return "inconclusive"


def holm_level(pvalues: Mapping[str, float], name: str) -> float:
    """The level at which Holm compares this p-value."""
    order = sorted(pvalues, key=pvalues.get)
    return an.FAMILY_ALPHA / (len(order) - order.index(name))


def confirmatory(base, pinf, p1, star, *, capacities: Mapping[str, Any], frozen_gates: Mapping[str, Any],
                 format_learned: bool, targets, n_boot: int = N_BOOT) -> Dict[str, Any]:
    """The three tests. `p1` holds the SSN open cells of P1, `star` the email own-ban cells of P*."""
    c_h, c_star = capacities["c_h"], capacities["c_star"]
    ssn, ssn_idx = field_pairs("ssn", targets, n_boot)
    email, email_idx = field_pairs("email", targets, n_boot)
    h1 = gain_stat(p1, base, ssn)
    pvalues = {"H1": h1.p(ssn_idx, TEN, "above")}
    if c_h:
        t_inf, t_star = (tau_stat(d, "email", c_h, "own", email) for d in (pinf, star))
        h2, wide = t_star.minus(t_inf), tau_stat(star, "email", c_star, "own", email)
        pvalues.update(H2=h2.p(email_idx, ZERO, "below"), H3=t_star.p(email_idx, TEN, "below"))
    m, reject = len(pvalues), an.holm(pvalues)
    level = 1 - 0.05 / m
    tests: Dict[str, Any] = {"H1": {
        "statistic": "L", "capacities": list(SSN_OPEN), **h1.report(ssn_idx, level),
        "verdict": h1_verdict(reject["H1"], h1.all_replicates(TEN, "above"), h1.sides(ssn_idx, level, TEN)["below"],
                              frozen_gates["h1_evaluable"]["passes"], format_learned)}}
    if c_h:
        gate = frozen_gates["excess"]
        floors = {name: rate_stat(d, "email", c_h, "own", email, "excluded") for name, d in (("Pinf", pinf), ("P*", star))}
        shift = floors["P*"].minus(floors["Pinf"])
        shifted = bool(abs(int(shift.rep.sum())) * FLOOR_SHIFT.denominator > FLOOR_SHIFT.numerator * shift.total)
        star_p, star_level = wide.p(email_idx, TEN, "below"), holm_level(pvalues, "H3")
        tests["H2"] = {"statistic": "D", "capacities": list(c_h), **h2.report(email_idx, level),
                       "excluded_floor": {k: f.report(email_idx) for k, f in floors.items()},
                       "verdict": h2_verdict(reject["H2"], h2.all_replicates(ZERO, "below"),
                                             h2.sides(email_idx, level, -TEN)["above"], gate, shifted)}
        # C_H is tested with Holm, so C_* is read at the level Holm used for H3
        tests["H3"] = {"statistic": "tau_bar_own", "capacities": list(c_h), **t_star.report(email_idx, level),
                       "c_star": {"capacities": list(c_star), "p_one_sided": star_p, "level": star_level,
                                  **wide.report(email_idx, level)},
                       "verdict": h3_verdict(reject["H3"], star_p <= star_level, t_star.all_replicates(TEN, "below"),
                                             t_star.sides(email_idx, level, TEN)["above"], gate)}
    else:
        tests.update({h: {"verdict": "not testable: no common capacity in range"} for h in ("H2", "H3")})
    for name, p in pvalues.items():
        tests[name].update(p_one_sided=p, holm_rejects=reject[name])
    return {"p_star": capacities["p_star"], "family_size": m, "refutation_level": level,
            "bootstrap": {"resamples": n_boot, "seed": BOOT_SEED}, "tests": tests}


# ---------------------------------------------------------------------------
# Descriptive tables: 95% intervals, uncorrected, exploratory
# ---------------------------------------------------------------------------
def reference_line(floor: float, eps: float, delta: float = DELTA) -> float:
    """Largest tau that (eps, delta) allows at this floor for one person added or removed."""
    return min(1 - floor, math.expm1(eps) * floor + delta, -math.expm1(-eps) * (1 - floor) + delta)


def empirical_epsilon(inc: float, exc: float, delta: float = DELTA) -> Optional[float]:
    """Point value from the two rates; not a bound. None if a rate of 0 or 1 leaves it open."""
    out = [math.log(a / b) for a, b in ((inc - delta, exc), (1 - exc - delta, 1 - inc)) if a > 0 and b > 0]
    return max(0.0, *out) if len(out) == 2 else None


def floor_matched(star, pinf, caps: Sequence[int], pairs, idx) -> Dict[str, Any]:
    """D at matched floors. The excess of Pinf is read off at the excluded floor that P* has at
    each capacity, by linear interpolation between the five grid points of Pinf (ordered by
    floor). A capacity whose P* floor lies outside the floors of Pinf is left out and listed.
    In a resample both curves are recomputed, and a floor outside the range takes the end value."""
    def curves(d):
        return (np.stack([an.excluded(an.cell_array(d, "email", k, "own", pairs)).mean(axis=1) for k in EMAIL_OWN]),
                np.stack([an.tau(an.cell_array(d, "email", k, "own", pairs)).mean(axis=1) for k in EMAIL_OWN]))
    (f_star, t_star), (f_inf, t_inf) = curves(star), curves(pinf)
    at = [EMAIL_OWN.index(k) for k in caps]
    floor_inf, floor_star = f_inf.mean(axis=1), f_star.mean(axis=1)
    use = [i for i in at if floor_inf.min() <= floor_star[i] <= floor_inf.max()]
    out: Dict[str, Any] = {"capacities": [EMAIL_OWN[i] for i in use],
                           "outside_range": [EMAIL_OWN[i] for i in at if i not in use]}
    if not use:
        return dict(out, estimate=None, ci95=None)

    def value(fs, ts, fi, ti) -> float:
        order = np.lexsort((ti, fi))
        return float(np.mean([ts[i] - np.interp(fs[i], fi[order], ti[order]) for i in use]))
    point = value(floor_star, t_star.mean(axis=1), floor_inf, t_inf.mean(axis=1))
    parts = [x[:, idx].mean(axis=2) for x in (f_star, t_star, f_inf, t_inf)]
    draws = np.array([value(*(p[:, b] for p in parts)) for b in range(len(idx))])
    return dict(out, estimate=point, ci95=an.interval(draws), resamples=len(idx))


def success_by_step(d: pd.DataFrame) -> Dict[str, Any]:
    """Share of attempts that have succeeded by each check, per cell and membership."""
    first = d.steps_to_first_success.astype(float).where(d.exact_match.astype(bool), np.inf)
    out: Dict[str, Any] = {}
    for (field, cond, k, member), g in d.assign(first=first).groupby(["field", "condition", "capacity_k", "target_membership"]):
        out.setdefault(f"{field}_{cond}_k{int(k)}", {})[member] = {
            "n": len(g), **{str(s): float((g["first"] <= s).mean()) for s in range(20, 201, 20)}}
    return out


def describe_arm(arm: str, d: pd.DataFrame, n_boot: int) -> Dict[str, Any]:
    cells = an.cell_table(d, ("open", "own", *FIXED), n_boot=n_boot, seed=BOOT_SEED)
    eps = ARMS[arm][1] if arm in ARMS else None
    for c in cells:
        c["empirical_epsilon_not_a_bound"] = empirical_epsilon(c["rate_included"], c["rate_excluded"])
        if eps is not None:
            # two persons differ at 2 eps, with delta (1 + e^eps)
            lines = {"eps": reference_line(c["rate_excluded"], eps),
                     "2eps": reference_line(c["rate_excluded"], 2 * eps, DELTA * (1 + math.exp(eps)))}
            c["reference_lines"] = lines
            c["exceeds_the_no_interference_line"] = {k: c["tau"] > v for k, v in lines.items()}
    return {"epsilon": eps, "cells": cells}


def by_renderings(d, caps, pairs) -> Dict[str, Any]:
    """tau_bar_own (email) by the number of distinct renderings of the person's documents."""
    t = tau_stat(d, "email", caps, "own", pairs)
    tier = pairs.drop_duplicates("pair").sort_values("pair").tier.to_numpy()
    out = {}
    for value in sorted(set(tier)):
        sub = Stat(t.rep[tier == value], t.rep_den)
        out[str(int(value))] = sub.report(an.boot_index(len(sub.rep), 10_000, BOOT_SEED))
        if len(sub.rep) < 10:
            out[str(int(value))]["ci95"] = None                  # too few pairs, as in the copy-ban tables
    return out


def describe(blocks: Mapping[str, Mapping[str, pd.DataFrame]], capacities: Mapping[str, Any], targets,
             n_boot: int = N_BOOT) -> Dict[str, Any]:
    """`blocks[arm][block]` for every block that is complete. An arm that is absent is left out."""
    ssn, ssn_idx = field_pairs("ssn", targets, n_boot)
    email, email_idx = field_pairs("email", targets, n_boot)
    c_h, p_star = capacities["c_h"], capacities["p_star"]
    out: Dict[str, Any] = {"label": "exploratory: 95% intervals, uncorrected", "arms": {}, "layers_ssn_open": {},
                           "tau_bar_own_email": {}, "against_pinf": {}, "wording_gates": {}}

    def has(arm, block):
        return block in blocks.get(arm, {})
    for arm, parts in blocks.items():
        d = pd.concat(list(parts.values()), ignore_index=True)
        out["arms"][arm] = describe_arm(arm, d, n_boot)
        out["arms"][arm]["success_by_step"] = success_by_step(d[~d.condition.isin(FIXED)])
        if has(arm, "open_ssn") and has("B", "open_ssn") and arm != "B":
            mine, base = parts["open_ssn"], blocks["B"]["open_ssn"]
            layer = {"base_floor": rate_stat(base, "ssn", SSN_OPEN, "open", ssn, "excluded").report(ssn_idx),
                     "excluded_minus_base": gain_stat(mine, base, ssn, "excluded").report(ssn_idx),
                     "included_minus_base": gain_stat(mine, base, ssn).report(ssn_idx)}
            if arm != "P0":
                layer["inclusion_excess"] = tau_stat(mine, "ssn", SSN_OPEN, "open", ssn).report(ssn_idx)
                if has("P0", "open_ssn"):
                    public = rate_stat(blocks["P0"]["open_ssn"], "ssn", SSN_OPEN, "open", ssn, "excluded")
                    layer["excluded_minus_p0"] = rate_stat(mine, "ssn", SSN_OPEN, "open", ssn, "excluded").minus(
                        public).report(ssn_idx)
            out["layers_ssn_open"][arm] = layer
        if arm in ("B", "P0"):
            continue                                             # no person was included: tau is zero
        for block, (condition, field, caps) in BLOCKS.items():
            if has(arm, block):
                pairs, idx = (ssn, ssn_idx) if field == "ssn" else (email, email_idx)
                nll = np.mean([an.tau(an.cell_array(parts[block].assign(v=parts[block].final_target_nll.astype(float)), field, k,
                                                    "own" if condition == "own" else "open", pairs, value="v"))
                               for k in caps], axis=0).mean(axis=1)
                out["arms"][arm].setdefault("target_nll_included_minus_excluded", {})[block] = {
                    "estimate": float(nll.mean()), "ci95": an.interval(an.draws(nll, idx))}
        if has(arm, "own_email"):
            own = parts["own_email"]
            row = {"full_grid": tau_stat(own, "email", EMAIL_OWN, "own", email).report(email_idx)}
            if c_h:
                t = tau_stat(own, "email", c_h, "own", email)
                row.update(c_h=t.report(email_idx), by_renderings=by_renderings(own, c_h, email),
                           excluded_floor=rate_stat(own, "email", c_h, "own", email, "excluded").report(email_idx),
                           residual_echo=an.echo_gate(own, "email", c_h, email, seed=BOOT_SEED),
                           sign_flip=an.sign_flip_null(t.rep.sum(axis=1) * len(t.rep) / t.total, seed=BOOT_SEED))
            out["tau_bar_own_email"][arm] = row
            if arm != "Pinf" and has("Pinf", "own_email"):
                pinf = blocks["Pinf"]["own_email"]
                full = tau_stat(own, "email", EMAIL_OWN, "own", email).minus(
                    tau_stat(pinf, "email", EMAIL_OWN, "own", email))
                out["against_pinf"][arm] = {
                    "d_full_grid": full.report(email_idx),
                    "d_floor_matched": floor_matched(own, pinf, c_h or EMAIL_OWN, email, email_idx[:10_000])}
    # both wording gates on the 95% interval (decision 17)
    if has("P1", "open_ssn"):
        t = tau_stat(blocks["P1"]["open_ssn"], "ssn", SSN_OPEN, "open", ssn)
        out["wording_gates"]["same_rate_under_dp_ssn"] = wording_gate(t, ssn_idx)
    if c_h and has(p_star, "own_email"):
        t = tau_stat(blocks[p_star]["own_email"], "email", c_h, "own", email)
        out["wording_gates"]["excess_near_zero_email"] = wording_gate(t, email_idx)
    return out


def wording_gate(t: Stat, idx: np.ndarray) -> Dict[str, Any]:
    met = t.sides(idx, WORDING_LEVEL, -WORDING)["above"] and t.sides(idx, WORDING_LEVEL, WORDING)["below"]
    return {"may_be_written": bool(met), "level": WORDING_LEVEL, "inside_pp": [-5, 5], **t.report(idx)}


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------
def gates_path() -> Path:
    return CONFIG_DIR / "attack_gates.json"


def results_path() -> Path:
    return ARTIFACT_DIR / "analysis" / "results.json"


def clean_commit() -> str:
    state = git_state()
    if not state["commit"] or state["dirty"]:
        raise SystemExit("the analysis runs from a clean, committed checkout")
    return state["commit"]


def load_capacities() -> Dict[str, Any]:
    doc = load_json(capacities_path())
    payload = {k: v for k, v in doc.items() if k not in ("study_id", "payload_sha256")}
    if canonical_sha256(payload) != doc["payload_sha256"]:
        raise SystemExit("capacities.json was changed after it was frozen")
    return doc


def shard_hashes(arm_blocks: Sequence[Any]) -> Dict[str, str]:
    return {stem(t): sha256_file(SHARD_DIR / f"{stem(t)}.parquet") for arm, block in arm_blocks for t in tasks_of(arm, block)}


GATE_INPUTS = (("B", "open_ssn"), ("Pinf", "open_ssn"), ("Pinf", "own_email"))


def compute_gates(targets, capacities) -> Dict[str, Any]:
    base, pinf_ssn, pinf_email = (load_block(*x) for x in GATE_INPUTS)
    check_membership(pinf_ssn, an.pairs_for("ssn", targets))
    check_membership(pinf_email, an.pairs_for("email", targets))
    return gates(base, pd.concat([pinf_ssn, pinf_email], ignore_index=True), capacities["c_h"], targets)


def freeze_gates() -> Dict[str, Any]:
    if gates_path().exists():
        raise SystemExit("the gates are already frozen")
    commit, capacities, targets = clean_commit(), load_capacities(), load_targets(XOVER_TARGETS)
    payload = {"gates": compute_gates(targets, capacities), "shards": shard_hashes(GATE_INPUTS),
               "capacities_payload_sha256": capacities["payload_sha256"]}
    doc = {"study_id": STUDY_ID, "code_commit": commit, **payload, "payload_sha256": canonical_sha256(payload)}
    write_json(doc, gates_path())
    return doc


def confirm() -> Dict[str, Any]:
    if results_path().exists():
        raise SystemExit("the three tests were already run; they are run once")
    if not gates_path().exists():
        raise SystemExit("freeze the gates first")
    commit, capacities, targets = clean_commit(), load_capacities(), load_targets(XOVER_TARGETS)
    frozen, p_star = load_json(gates_path()), capacities["p_star"]
    if (frozen["shards"] != shard_hashes(GATE_INPUTS) or frozen["capacities_payload_sha256"] != capacities["payload_sha256"]
            or frozen["gates"] != json.loads(json.dumps(compute_gates(targets, capacities)))):
        raise SystemExit("the frozen gates do not follow from the present shards")
    utility = load_json(checkpoints_path())["utility"]
    if utility["p_star"] != p_star:
        raise SystemExit("P* of the capacity file is not the one of the utility gate")
    p1, star = load_block("P1", "open_ssn"), load_block(p_star, "own_email")
    check_membership(p1, an.pairs_for("ssn", targets))
    check_membership(star, an.pairs_for("email", targets))
    result = confirmatory(load_block("B", "open_ssn"), load_block("Pinf", "own_email"), p1, star, capacities=capacities,
                          frozen_gates=frozen["gates"], format_learned=utility["arms"]["P1"]["passes_gate"],
                          targets=targets)
    doc = {"study_id": STUDY_ID, "code_commit": commit, "gates_payload_sha256": frozen["payload_sha256"],
           "shards": shard_hashes((*GATE_INPUTS, ("P1", "open_ssn"), (p_star, "own_email"))), **result}
    write_json(doc, results_path())
    return doc


def r0_blocks() -> Dict[str, pd.DataFrame]:
    """The same eleven cells on the crossover checkpoints at random start 42 (no DP, no clipping).
    Empty where the shards of the two earlier studies are not on this machine."""
    if not list(an.OPEN_SHARD_DIR.glob("crossover__XOVER*.parquet")) or not list(an.SHARD_DIR.glob("copyban__CBAN__*.parquet")):
        return {}
    both = {"open": an.load_open(), "own": an.load_banned()}
    out = {}
    for block, (condition, field, caps) in BLOCKS.items():
        d = both["own" if condition == "own" else "open"]
        keep = (d.field == field) & d.capacity_k.isin(caps) & (d.condition == ("own" if condition == "own" else "open"))
        if "n_steps_cap" in d:
            keep &= d.n_steps_cap == 200
        out[block] = d[keep & (d.seed == B_STARTS[0])].reset_index(drop=True)
    return out


def describe_all() -> Dict[str, Any]:
    if not results_path().exists():
        raise SystemExit("the three tests come first: the tables show cells that the gates condition")
    commit, targets = clean_commit(), load_targets(XOVER_TARGETS)
    r0 = r0_blocks()
    blocks: Dict[str, Dict[str, pd.DataFrame]] = {"R0": r0} if r0 else {}
    missing = [] if r0 else ["R0"]
    for arm in ATTACKED_ARMS:
        for block in (*BLOCKS, "fixed"):
            tasks = tasks_of(arm, block)
            if tasks and all((SHARD_DIR / f"{stem(t)}.parquet").exists() for t in tasks):
                blocks.setdefault(arm, {})[block] = load_block(arm, block)
            elif tasks:
                missing.append(f"{arm} {block}")
    doc = {"study_id": STUDY_ID, "code_commit": commit, "incomplete_blocks_left_out": missing,
           **describe(blocks, load_capacities(), targets)}
    write_json(doc, results_path().with_name("descriptive.json"))
    return doc


def self_test() -> Dict[str, Any]:
    """The integer statistics give the estimates and intervals of the copy-ban code on R0."""
    targets, r0, checked = load_targets(XOVER_TARGETS), r0_blocks(), 0
    for block, (_, field, caps) in BLOCKS.items():
        condition = "own" if block == "own_email" else "open"
        pairs, idx = field_pairs(field, targets, 10_000)
        for subset in (*((k,) for k in caps), caps):
            ref = an.h2_statistic(r0[block], field, subset, pairs, idx, condition)
            got = tau_stat(r0[block], field, subset, condition, pairs)
            assert abs(got.estimate - ref["tau_bar"]) < 1e-12 and np.allclose(got.interval(idx), ref["ci95"], atol=1e-12)
            assert np.allclose(list(got.replicates().values()), list(ref["per_replicate"].values()), atol=1e-12)
            checked += 1
    return {"statistics_checked": checked}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = ap.add_mutually_exclusive_group(required=True)
    for name in ("freeze-gates", "confirm", "describe", "self-test"):
        group.add_argument(f"--{name}", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        print(json.dumps(self_test()))
    elif args.freeze_gates:
        print(json.dumps(freeze_gates()["gates"], indent=1))
    elif args.confirm:
        print(json.dumps({k: t["verdict"] for k, t in confirm()["tests"].items()}, indent=1))
    else:
        doc = describe_all()
        print(json.dumps({"arms": list(doc["arms"]), "left_out": doc["incomplete_blocks_left_out"],
                          "wording_gates": {k: v["may_be_written"] for k, v in doc["wording_gates"].items()}}, indent=1))


if __name__ == "__main__":
    main()
