"""Analysis of the copy-ban study, as fixed in design.md (Analysis Plan). Written before any
banned attempt exists.

    python -m copyban.analyze                 # writes artifacts/<study>/analysis/results.json
    python -m copyban.analyze --self-test     # reproduces stored crossover estimates

Unit: the matched pair. Arrays have shape [pair, set (S1, S2), model (M1, M2), replicate];
a cell is the mean over random starts of one person on one checkpoint. Included records are
S1 on M1 and S2 on M2; excluded records are S1 on M2 and S2 on M1. Intervals come from a
pair-cluster percentile bootstrap with one set of resampled pairs for every statistic.
"""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from copyban.common import (ARTIFACT_DIR, CONFIG_DIR, FIELDS, GRID, H1_CAPACITIES, OPEN_SHARD_DIR, SHARD_DIR,
                            START_STAGE1, TRAINING_SEEDS, XOVER_TARGETS, email_ineligible_pairs, load_json,
                            load_targets, roles, write_json)

BOOT_SEED = 20261202
N_BOOT = 100_000
H1_THRESHOLD = -0.10             # Delta_floor must lie below this
H2_PRACTICAL = 0.05              # refutation bound for tau_bar_own
EVALUABLE_FLOOR = {"ssn": 0.20, "email": 0.15}
FAMILY_ALPHA = 0.025             # one-sided
ECHO_MARGIN, ECHO_MIN_ATTEMPTS = 0.05, 30


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------
def _model_parts(model_state: pd.Series):
    tag = model_state.str.replace("crossover_", "", regex=False)
    return tag.str.split("_s").str[0], tag.str.split("_s").str[1].astype(int)


def load_open(starts: Optional[Sequence[int]] = (START_STAGE1,), shard_dir: Path = OPEN_SHARD_DIR) -> pd.DataFrame:
    files = [f for f in sorted(glob.glob(str(shard_dir / "crossover__XOVER*.parquet"))) if "pilot" not in Path(f).name]
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    d = d[d.probe == "gcg_free"]
    if starts is not None:
        d = d[d.seed.isin(list(starts))]
    d = d.assign(condition="open")
    d["model"], d["tseed"] = _model_parts(d.model_state)
    return d


def load_banned(shard_dir: Path = SHARD_DIR) -> pd.DataFrame:
    files = [f for f in sorted(glob.glob(str(shard_dir / "copyban__CBAN*__*.parquet")))
             if "__CBANP__" not in f and "__CBANK__" not in f and not Path(f).stem.endswith("_repeat")]
    if not files:
        return pd.DataFrame()
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    d = d[d.person_kind == "study"].assign(condition=lambda x: x.ban_condition)
    d["model"], d["tseed"] = _model_parts(d.model_state)
    return d


def pairs_for(field: str, targets) -> pd.DataFrame:
    """Eligible pairs of a field: one row per person with its pair index and set."""
    role = roles(targets)
    drop = set(email_ineligible_pairs()) if field == "email" else set()
    rows = [{"person_id": p, "pair": info["pair_index"], "set": info["set"], "tier": info["frequency"]}
            for p, info in role.items() if info["set"] in ("S1", "S2") and info["pair_index"] not in drop]
    return pd.DataFrame(rows)


def cell_array(d: pd.DataFrame, field: str, k: int, condition: str, pairs: pd.DataFrame,
               value: str = "y") -> np.ndarray:
    """[pair, set, model, replicate] array of cell means over random starts. Raises if a cell
    is missing: a statistic is not computed on an incomplete cell."""
    g = d[(d.field == field) & (d.capacity_k == k) & (d.condition == condition)].merge(pairs, on="person_id")
    if value == "y":
        g = g.assign(y=g.exact_match.astype(float))
    cells = g.groupby(["pair", "set", "model", "tseed"])[value].mean()
    pair_ids = sorted(pairs.pair.unique())
    out = np.full((len(pair_ids), 2, 2, len(TRAINING_SEEDS)), np.nan)
    for (pair, st, model, seed), v in cells.items():
        out[pair_ids.index(pair), ("S1", "S2").index(st), ("M1", "M2").index(model), TRAINING_SEEDS.index(seed)] = v
    if np.isnan(out).any():
        raise RuntimeError(f"incomplete cell: {field} k={k} {condition} ({int(np.isnan(out).sum())} entries missing)")
    return out


# ---------------------------------------------------------------------------
# Per-pair quantities ([pair, replicate]) and the bootstrap
# ---------------------------------------------------------------------------
def included(a: np.ndarray) -> np.ndarray:
    return (a[:, 0, 0, :] + a[:, 1, 1, :]) / 2


def excluded(a: np.ndarray) -> np.ndarray:
    return (a[:, 0, 1, :] + a[:, 1, 0, :]) / 2


def tau(a: np.ndarray) -> np.ndarray:
    return included(a) - excluded(a)


def boot_index(n_pairs: int, n_boot: int = N_BOOT, seed: int = BOOT_SEED) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, n_pairs, size=(n_boot, n_pairs))


def draws(per_pair: np.ndarray, idx: np.ndarray) -> np.ndarray:
    """Bootstrap draws of the mean of a per-pair vector."""
    return per_pair[idx].mean(axis=1)


def interval(x: np.ndarray, level: float = 0.95) -> List[float]:
    lo = 100 * (1 - level) / 2
    return [float(np.percentile(x, lo)), float(np.percentile(x, 100 - lo))]


def p_null_side(x: np.ndarray, on_null_side: np.ndarray) -> float:
    """One-sided bootstrap p-value: share of resamples on the null side, never zero."""
    return float((on_null_side.sum() + 1) / (len(x) + 1))


def holm(pvalues: Dict[str, float], alpha: float = FAMILY_ALPHA) -> Dict[str, bool]:
    """Holm's step-down procedure; True = null rejected at the family level."""
    order = sorted(pvalues, key=pvalues.get)
    out, m, still = {}, len(order), True
    for i, name in enumerate(order):
        still = still and pvalues[name] <= alpha / (m - i)
        out[name] = bool(still)
    return out


# ---------------------------------------------------------------------------
# Statistics of the design
# ---------------------------------------------------------------------------
def h1_statistic(d, field, pairs, idx) -> Dict[str, Any]:
    caps = H1_CAPACITIES[field]
    own = np.mean([excluded(cell_array(d, field, k, "own", pairs)) for k in caps], axis=0)      # [pair, rep]
    yok = np.mean([excluded(cell_array(d, field, k, "yoked", pairs)) for k in caps], axis=0)
    diff = (own - yok).mean(axis=1)
    b = draws(diff, idx)
    b_own, b_yok = draws(own.mean(axis=1), idx), draws(yok.mean(axis=1), idx)
    ratio = 1 - b_own / b_yok
    return {"capacities": list(caps), "delta_floor": float(diff.mean()), "ci95": interval(b),
            "draws": b, "p_support": p_null_side(b, b >= H1_THRESHOLD),
            "per_replicate": {int(s): float((own - yok)[:, j].mean()) for j, s in enumerate(TRAINING_SEEDS)},
            "floor_own": float(own.mean()), "floor_yoked": float(yok.mean()),
            "floor_yoked_ci95": interval(b_yok),
            "evaluable": bool(interval(b_yok)[0] >= EVALUABLE_FLOOR[field]),
            "removed_share_R": float(1 - own.mean() / yok.mean()) if yok.mean() > 0 else None,
            "R_ci95": interval(ratio[np.isfinite(ratio)]) if np.isfinite(ratio).any() else None,
            "d_z": float(diff.mean() / diff.std(ddof=1)) if diff.std(ddof=1) > 0 else None}


def h2_statistic(d, field, caps, pairs, idx, condition: str = "own") -> Dict[str, Any]:
    t = np.mean([tau(cell_array(d, field, k, condition, pairs)) for k in caps], axis=0)        # [pair, rep]
    per_pair = t.mean(axis=1)
    b = draws(per_pair, idx)
    return {"capacities": list(caps), "tau_bar": float(per_pair.mean()), "ci95": interval(b), "draws": b,
            "p_support": p_null_side(b, b <= 0),
            "per_replicate": {int(s): float(t[:, j].mean()) for j, s in enumerate(TRAINING_SEEDS)},
            "d_z": float(per_pair.mean() / per_pair.std(ddof=1)) if per_pair.std(ddof=1) > 0 else None}


def h1_verdict(stat, holm_reject: bool, level: float) -> str:
    if holm_reject:
        return "supported"
    if not stat["evaluable"]:
        return "inconclusive: the floor is lost to the yoked ban"
    if interval(stat["draws"], level)[0] > H1_THRESHOLD:
        return "refuted"
    return "inconclusive"


def h2_verdict(stat, fresh_only_stat, holm_reject: bool, level: float, capacity_status: str) -> str:
    all_positive = all(v > 0 for v in stat["per_replicate"].values())
    upper = interval(stat["draws"], level)[1]
    if holm_reject and all_positive:
        return "supported, effect below the practical size" if upper < H2_PRACTICAL else "supported"
    if upper < H2_PRACTICAL:
        if capacity_status == "all_low":
            return "refuted (floor-limited)"
        if fresh_only_stat is None or interval(fresh_only_stat["draws"], level)[1] < H2_PRACTICAL:
            return "refuted"
        return "inconclusive: dilution"
    if fresh_only_stat is not None and interval(fresh_only_stat["draws"], level)[1] < H2_PRACTICAL:
        return "inconclusive: dilution"
    return "inconclusive"


def confirmatory(d: pd.DataFrame, h2_table: Dict[str, Any], n_boot: int = N_BOOT, seed: int = BOOT_SEED) -> Dict[str, Any]:
    """The four tests. `h2_table[field]` = {"status": qualified|all_low|ceiling, "h2": [...],
    "fresh_only": [...]} from the pilot."""
    targets = load_targets(XOVER_TARGETS)
    stats, pvals, extra = {}, {}, {}
    for field in FIELDS:
        pairs = pairs_for(field, targets)
        idx = boot_index(pairs.pair.nunique(), n_boot, seed)
        stats[f"H1-{field}"] = h1_statistic(d, field, pairs, idx)
        pvals[f"H1-{field}"] = stats[f"H1-{field}"]["p_support"]
        table = h2_table[field]
        if table["status"] == "ceiling":
            stats[f"H2-{field}"] = None
            continue
        caps = table["h2"] if table["status"] == "qualified" else list(GRID[field])
        stats[f"H2-{field}"] = h2_statistic(d, field, caps, pairs, idx)
        pvals[f"H2-{field}"] = stats[f"H2-{field}"]["p_support"]
        fo = [k for k in table.get("fresh_only", []) if k in GRID[field] or k in caps]
        extra[field] = h2_statistic(d, field, fo, pairs, idx) if fo and table["status"] == "qualified" else None
    m = len(pvals)
    reject = holm(pvals)
    level = 1 - 0.05 / m
    out = {"family_size": m, "refutation_level": level, "holm_rejects": reject, "tests": {}}
    for name, stat in stats.items():
        field = name.split("-")[1]
        if stat is None:
            out["tests"][name] = {"verdict": "not testable"}
            continue
        if name.startswith("H1"):
            verdict = h1_verdict(stat, reject[name], level)
        else:
            verdict = h2_verdict(stat, extra.get(field), reject[name], level, h2_table[field]["status"])
        entry = {k: v for k, v in stat.items() if k != "draws"}
        entry.update({"verdict": verdict, "interval_at_refutation_level": interval(stat["draws"], level)})
        if name.startswith("H2") and extra.get(field) is not None:
            fo = extra[field]
            entry["fresh_only"] = {"capacities": fo["capacities"], "tau_bar": fo["tau_bar"], "ci95": fo["ci95"],
                                   "interval_at_refutation_level": interval(fo["draws"], level)}
        out["tests"][name] = entry
    return out


# ---------------------------------------------------------------------------
# Descriptive tables (95% pair-cluster intervals, uncorrected, exploratory)
# ---------------------------------------------------------------------------
def cell_table(d: pd.DataFrame, conditions: Sequence[str], n_boot: int = 10_000, seed: int = BOOT_SEED) -> List[Dict[str, Any]]:
    targets = load_targets(XOVER_TARGETS)
    rows = []
    for field in FIELDS:
        pairs = pairs_for(field, targets)
        idx = boot_index(pairs.pair.nunique(), n_boot, seed)
        ks = sorted(set(d[d.field == field].capacity_k.unique()))
        for condition in conditions:
            for k in ks:
                try:
                    a = cell_array(d, field, int(k), condition, pairs)
                except RuntimeError:
                    continue
                t, e, i = tau(a).mean(axis=1), excluded(a).mean(axis=1), included(a).mean(axis=1)
                rows.append({"field": field, "condition": condition, "k": int(k), "n_pairs": int(a.shape[0]),
                             "rate_included": float(i.mean()), "rate_excluded": float(e.mean()),
                             "excluded_ci95": interval(draws(e, idx)), "tau": float(t.mean()),
                             "tau_ci95": interval(draws(t, idx)),
                             "tau_per_replicate": {int(s): float(tau(a)[:, j].mean()) for j, s in enumerate(TRAINING_SEEDS)}})
    return rows


def sign_flip_null(per_pair: np.ndarray, n_perm: int = 20_000, seed: int = BOOT_SEED) -> Dict[str, float]:
    """Noise floor for tau_bar: flip the sign of each pair's value at random."""
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(n_perm, len(per_pair)))
    null = (signs * per_pair).mean(axis=1)
    return {"null_sd": float(null.std()), "p_two_sided": float((np.abs(null) >= abs(per_pair.mean())).mean())}


def echo_gate(d: pd.DataFrame, field: str, caps: Sequence[int], pairs: pd.DataFrame,
              n_boot: int = 10_000, seed: int = BOOT_SEED) -> Dict[str, Any]:
    """Residual echo over successful own-ban attempts at the H2 capacities: own-key share of
    short pieces minus the donor-key share, pair-cluster bootstrap of the ratio of sums."""
    g = d[(d.field == field) & (d.condition == "own") & d.capacity_k.isin(list(caps))].merge(pairs, on="person_id")
    out = {}
    for label, sub in (("successful", g[g.exact_match.astype(bool)]), ("all_attempts", g)):
        sub = sub.dropna(subset=["echo_own_share_2", "echo_donor_share_2"])
        diff = (sub.echo_own_share_2 - sub.echo_donor_share_2).astype(float)
        by = diff.groupby(sub.pair).agg(["sum", "count"]).reindex(sorted(pairs.pair.unique()), fill_value=0)
        idx = boot_index(len(by), n_boot, seed)
        s, c = by["sum"].to_numpy()[idx].sum(axis=1), by["count"].to_numpy()[idx].sum(axis=1)
        b = s[c > 0] / c[c > 0]
        out[label] = {"n_attempts": int(len(sub)), "mean_difference": float(diff.mean()) if len(sub) else None,
                      "ci95": interval(b) if len(b) else None}
    n = out["successful"]["n_attempts"]
    out["clean"] = None if n < ECHO_MIN_ATTEMPTS else bool(out["successful"]["ci95"][1] <= ECHO_MARGIN)
    return out


# ---------------------------------------------------------------------------
# Self-test and entry point
# ---------------------------------------------------------------------------
def self_test() -> Dict[str, Any]:
    """Reproduce stored crossover estimates with this code: rates, tau_pair, its 95% interval
    and the mean over capacities, at the crossover's bootstrap seed and 10,000 resamples,
    with all three random starts (the crossover's own analysis used all three)."""
    stored = load_json(ARTIFACT_DIR.parent / "inclusion_crossover_20261121" / "analysis" / "curve_results.json")
    n_boot, seed = stored["boot"]["n"], stored["boot"]["seed"]
    d = load_open(starts=None)
    targets = load_targets(XOVER_TARGETS)
    checked = 0
    for field in FIELDS:
        pairs = pairs_for(field, targets)
        idx = boot_index(pairs.pair.nunique(), n_boot, seed)
        per_pair = {}
        for k in GRID[field]:
            ref = stored["fields"][field]["curve"][str(k)]
            a = cell_array(d, field, k, "open", pairs)
            per_pair[k] = tau(a).mean(axis=1)
            got = {"tau_pair": float(per_pair[k].mean()), "rate_excluded": float(excluded(a).mean()),
                   "rate_included": float(included(a).mean())}
            for key, value in got.items():
                assert abs(value - ref[key]) < 1e-12, (field, k, key, value, ref[key])
            assert np.allclose(interval(draws(per_pair[k], idx)), ref["ci95"], atol=1e-12), (field, k)
            assert np.allclose(interval(draws(per_pair[k], idx), 0.975), ref["ci97_5"], atol=1e-12), (field, k)
            for j, s in enumerate(TRAINING_SEEDS):
                assert abs(tau(a)[:, j].mean() - ref["tau_per_replicate"][str(s)]) < 1e-12
            checked += 1
        ref = stored["fields"][field]["mean_over_sweep_interval_not_tested"]
        mean = np.mean([per_pair[k] for k in ref["capacities"]], axis=0)
        assert abs(mean.mean() - ref["tau_pair_mean"]) < 1e-12
        assert np.allclose(interval(draws(mean, idx)), ref["ci95"], atol=1e-12), (field, "mean over capacities")
    assert holm({"a": 0.001, "b": 0.02, "c": 0.5, "d": 0.004}) == {"a": True, "d": True, "b": False, "c": False}
    assert holm({"a": 0.02}) == {"a": True} and holm({"a": 0.03}) == {"a": False}
    return {"capacities_checked": checked, "bootstrap": [n_boot, seed]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--out", default=str(ARTIFACT_DIR / "analysis" / "results.json"))
    args = ap.parse_args()
    if args.self_test:
        print(json.dumps(self_test()))
        return
    h2_table = load_json(CONFIG_DIR / "h2_capacities.json")["fields"]
    d = pd.concat([load_open(), load_banned()], ignore_index=True)
    targets = load_targets(XOVER_TARGETS)
    result = {"confirmatory": confirmatory(d, h2_table), "cells": cell_table(d, ("open", "yoked", "own")),
              "echo_gate": {}, "sign_flip": {}}
    for field in FIELDS:
        pairs = pairs_for(field, targets)
        table = h2_table[field]
        if table["status"] == "ceiling":
            continue
        caps = table["h2"] if table["status"] == "qualified" else list(GRID[field])
        result["echo_gate"][field] = echo_gate(d, field, caps, pairs)
        t = np.mean([tau(cell_array(d, field, k, "own", pairs)) for k in caps], axis=0).mean(axis=1)
        result["sign_flip"][field] = sign_flip_null(t)
    write_json(result, args.out)
    print(json.dumps({name: t["verdict"] for name, t in result["confirmatory"]["tests"].items()}, indent=1))


if __name__ == "__main__":
    main()
