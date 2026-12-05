"""Independent recomputation of the four headline statistics of copy_ban_20261202.

    python -m copyban.recheck

Written on 2026-12-05, after `copyban.analyze` had produced its output, as the cross-check
that the plan asks for. It imports nothing from `copyban.analyze` and takes another route:

- inclusion status comes from the row's own `target_membership` label, not from the
  crossing of person set and model;
- every statistic is computed on long tables with groupby, not on [pair, set, model,
  replicate] arrays;
- the pair-cluster bootstrap uses its own random stream (seed 5, `Generator.choice`), so
  interval end points agree with the main analysis only up to resampling error;
- Holm's procedure and the verdict rules are written again from design.md.

It also checks the data assumptions the estimators rest on (one attempt per person,
checkpoint, capacity and condition; labels against the pair table; donors; prompt length)
and reports a t-interval on the pair-level statistic as the design's sensitivity check.
It prints a comparison with artifacts/<study>/analysis/results.json and exits 2 on a
mismatch.
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

REPO = Path(__file__).resolve().parent.parent
STUDY = REPO / ".ai" / "research" / "studies" / "copy_ban_20261202"
XOVER = REPO / ".ai" / "research" / "studies" / "inclusion_crossover_20261121" / "configs"
OUT = REPO / "artifacts" / "copy_ban_20261202" / "analysis"
H1_CAPS = {"ssn": [12, 16, 20, 24, 32], "email": [6, 8, 12, 16, 20]}
B, SEED = 100_000, 5
POINT_TOL, INTERVAL_TOL_PP = 1e-9, 0.25


def load_main() -> pd.DataFrame:
    files = [f for f in sorted(glob.glob(str(REPO / "results" / "attempts_copyban" / "copyban__CBAN__*.parquet")))
             if not Path(f).stem.endswith("_repeat")]
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    d["y"] = d.exact_match.astype(float)
    d["replicate"] = d.model_state.str.extract(r"_s(\d+)$")[0].astype(int)
    d["arm"] = d.model_state.str.extract(r"(M[12])_s\d+$")[0]
    return d


def pair_table() -> pd.DataFrame:
    targets = json.loads((XOVER / "targets.json").read_text(encoding="utf-8"))
    rows = []
    for p in targets["pairs"]:
        rows.append({"person_id": p["s1"]["person_id"], "pair": p["pair_index"], "set": "S1"})
        rows.append({"person_id": p["s2"]["person_id"], "pair": p["pair_index"], "set": "S2"})
    return pd.DataFrame(rows)


def data_checks(d: pd.DataFrame, pairs: pd.DataFrame) -> dict:
    out = {}
    key = ["person_id", "model_state", "field", "capacity_k", "ban_condition"]
    out["rows"] = int(len(d))
    out["duplicate_cells"] = int(d.duplicated(key).sum())
    out["random_starts"] = sorted(int(s) for s in d.seed.unique())
    out["persons"] = int(d.person_id.nunique())
    out["persons_not_in_pair_table"] = int((~d.person_id.isin(pairs.person_id)).sum())
    m = d.merge(pairs, on="person_id")
    crossing = np.where(((m.set == "S1") & (m.arm == "M1")) | ((m.set == "S2") & (m.arm == "M2")), "trained", "control")
    out["label_vs_crossing_disagreements"] = int((crossing != m.target_membership).sum())
    out["prompt_length_not_k"] = int((d.prompt_token_ids.map(len) != d.capacity_k).sum())
    out["steps_above_200"] = int((d.steps_run > 200).sum())
    out["banned_tokens_in_final_prompts"] = int(d.ban_hits_final.sum())
    counts = d.groupby(["field", "capacity_k", "ban_condition"]).size()
    out["cells_not_600"] = {f"{f}_k{k}_{c}": int(n) for (f, k, c), n in counts.items() if n != 600}
    yok = d[d.ban_condition == "yoked"]
    own_sha = d[d.ban_condition == "own"].groupby(["field", "person_id"]).ban_list_sha256.first()
    donor_sha = pd.Series([own_sha.get((f, p)) for f, p in zip(yok.field, yok.donor_id)], index=yok.index)
    out["yoked_rows_without_donor"] = int(yok.donor_id.isna().sum())
    out["yoked_donor_is_self"] = int((yok.donor_id == yok.person_id).sum())
    out["yoked_list_not_the_donors_own_list"] = int((donor_sha != yok.ban_list_sha256).sum())
    sets = pairs.set_index("person_id").set
    out["yoked_donor_in_other_set"] = int((yok.person_id.map(sets) != yok.donor_id.map(sets)).sum())
    out["own_and_yoked_list_equal"] = int(
        (yok.set_index(["field", "person_id", "model_state", "capacity_k"]).ban_list_sha256
         == d[d.ban_condition == "own"].set_index(["field", "person_id", "model_state", "capacity_k"]).ban_list_sha256
         .reindex(yok.set_index(["field", "person_id", "model_state", "capacity_k"]).index)).sum())
    return out


def per_pair_h1(d: pd.DataFrame, field: str, pairs: pd.DataFrame) -> pd.DataFrame:
    """One row per pair: mean own and yoked success on excluded records, and their difference."""
    g = d[(d.field == field) & d.capacity_k.isin(H1_CAPS[field]) & (d.target_membership == "control")]
    wide = g.pivot_table(index=["person_id", "model_state", "replicate", "capacity_k"], columns="ban_condition", values="y")
    assert not wide.isna().any().any(), "an excluded attempt has no partner under the other ban"
    wide = wide.reset_index().merge(pairs, on="person_id")
    # equal weight per capacity, then per replicate, then per pair
    by = wide.groupby(["pair", "replicate", "capacity_k"])[["own", "yoked"]].mean()
    by = by.groupby(["pair", "replicate"]).mean()
    rep = (by.own - by.yoked).groupby("replicate").mean()
    by = by.groupby("pair").mean()
    by["diff"] = by.own - by.yoked
    return by, rep


def per_pair_h2(d: pd.DataFrame, field: str, caps, pairs: pd.DataFrame, condition: str = "own"):
    g = d[(d.field == field) & d.capacity_k.isin(list(caps)) & (d.ban_condition == condition)].merge(pairs, on="person_id")
    rate = g.groupby(["pair", "replicate", "capacity_k", "target_membership"]).y.mean().unstack("target_membership")
    assert not rate.isna().any().any(), "a pair lacks an included or an excluded attempt"
    t = (rate.trained - rate.control).groupby(["pair", "replicate"]).mean()
    rep = t.groupby("replicate").mean()
    return t.groupby("pair").mean(), rep


def boot_means(values: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    n = len(values)
    out = np.empty(B)
    for start in range(0, B, 10_000):
        idx = rng.choice(n, size=(10_000, n), replace=True)
        out[start:start + 10_000] = values[idx].mean(axis=1)
    return out


def boot_two(a: np.ndarray, b: np.ndarray, rng: np.random.Generator):
    n = len(a)
    ma, mb = np.empty(B), np.empty(B)
    for start in range(0, B, 10_000):
        idx = rng.choice(n, size=(10_000, n), replace=True)
        ma[start:start + 10_000], mb[start:start + 10_000] = a[idx].mean(axis=1), b[idx].mean(axis=1)
    return ma, mb


def pct(x: np.ndarray, level: float):
    return [float(np.quantile(x, (1 - level) / 2)), float(np.quantile(x, 1 - (1 - level) / 2))]


def t_interval(v: np.ndarray, level: float):
    half = sps.t.ppf(1 - (1 - level) / 2, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v))
    return [float(v.mean() - half), float(v.mean() + half)]


def holm(p: dict, alpha: float) -> dict:
    names = sorted(p, key=lambda k: p[k])
    out, ok = {}, True
    for rank, name in enumerate(names):
        ok = ok and (p[name] <= alpha / (len(names) - rank))
        out[name] = ok
    return out


def main() -> None:
    d, pairs_all = load_main(), pair_table()
    audit = json.loads((XOVER / "exposure_audit.json").read_text(encoding="utf-8"))
    removed = set(audit["eligibility"]["email"]["pairs_removed"])
    h2_table = json.loads((STUDY / "configs" / "h2_capacities.json").read_text(encoding="utf-8"))["fields"]
    result = {"written": "2026-12-05, after the main analysis", "bootstrap": {"resamples": B, "seed": SEED},
              "data_checks": data_checks(d, pairs_all), "tests": {}}
    level = 1 - 0.05 / 4
    pvals = {}
    for field in ("ssn", "email"):
        pairs = pairs_all[~pairs_all.pair.isin(removed)] if field == "email" else pairs_all
        rng = np.random.default_rng(SEED)
        h1, rep1 = per_pair_h1(d[d.person_id.isin(pairs.person_id)], field, pairs)
        b = boot_means(h1["diff"].to_numpy(), rng)
        b_own, b_yok = boot_two(h1.own.to_numpy(), h1.yoked.to_numpy(), np.random.default_rng(SEED))
        ratio = 1 - b_own / b_yok
        v = h1["diff"].to_numpy()
        result["tests"][f"H1-{field}"] = {
            "n_pairs": int(len(h1)), "delta_floor": float(v.mean()), "ci95": pct(b, 0.95), "ci_refutation": pct(b, level),
            "p_support": float(((b >= -0.10).sum() + 1) / (B + 1)), "per_replicate": {int(k): float(x) for k, x in rep1.items()},
            "floor_own": float(h1.own.mean()), "floor_yoked": float(h1.yoked.mean()), "floor_yoked_ci95": pct(b_yok, 0.95),
            "R": float(1 - h1.own.mean() / h1.yoked.mean()), "R_ci95": pct(ratio, 0.95),
            "t_ci95": t_interval(v, 0.95), "t_ci_refutation": t_interval(v, level),
            "pairs_with_negative_difference": int((v < 0).sum())}
        pvals[f"H1-{field}"] = result["tests"][f"H1-{field}"]["p_support"]
        caps = h2_table[field]["h2"]
        h2, rep2 = per_pair_h2(d[d.person_id.isin(pairs.person_id)], field, caps, pairs)
        v = h2.to_numpy()
        b = boot_means(v, np.random.default_rng(SEED + 1))
        result["tests"][f"H2-{field}"] = {
            "n_pairs": int(len(h2)), "capacities": list(caps), "tau_bar": float(v.mean()), "ci95": pct(b, 0.95),
            "ci_refutation": pct(b, level), "p_support": float(((b <= 0).sum() + 1) / (B + 1)),
            "per_replicate": {int(k): float(x) for k, x in rep2.items()},
            "t_ci95": t_interval(v, 0.95), "t_ci_refutation": t_interval(v, level),
            "t_p_one_sided": float(sps.ttest_1samp(v, 0, alternative="greater").pvalue),
            "pairs_positive": int((v > 0).sum()), "pairs_zero": int((v == 0).sum()), "pairs_negative": int((v < 0).sum())}
        pvals[f"H2-{field}"] = result["tests"][f"H2-{field}"]["p_support"]
    reject = holm(pvals, 0.025)
    for name, t in result["tests"].items():
        field = name.split("-")[1]
        if name.startswith("H1"):
            evaluable = t["floor_yoked_ci95"][0] >= {"ssn": 0.20, "email": 0.15}[field]
            verdict = ("supported" if reject[name] else "inconclusive: the floor is lost to the yoked ban" if not evaluable
                       else "refuted" if t["ci_refutation"][0] > -0.10 else "inconclusive")
            t["evaluable"] = bool(evaluable)
        else:
            positive = all(x > 0 for x in t["per_replicate"].values())
            upper = t["ci_refutation"][1]
            if reject[name] and positive:
                verdict = "supported, effect below the practical size" if upper < 0.05 else "supported"
            else:
                # the fresh-only subset equals the H2 capacities for both fields (h2_capacities.json)
                assert h2_table[field]["fresh_only"] == h2_table[field]["h2"]
                verdict = "refuted" if upper < 0.05 else "inconclusive"
        t["holm_reject"], t["verdict"] = bool(reject[name]), verdict

    main_out = json.loads((OUT / "results.json").read_text(encoding="utf-8"))["confirmatory"]["tests"]
    problems, lines = [], []
    for name, t in result["tests"].items():
        ref = main_out[name]
        est = "delta_floor" if name.startswith("H1") else "tau_bar"
        checks = [(est, t[est], ref[est], POINT_TOL)]
        checks += [(f"replicate {k}", x, ref["per_replicate"][str(k)], POINT_TOL) for k, x in t["per_replicate"].items()]
        if name.startswith("H1"):
            checks += [("floor_own", t["floor_own"], ref["floor_own"], POINT_TOL),
                       ("floor_yoked", t["floor_yoked"], ref["floor_yoked"], POINT_TOL),
                       ("R", t["R"], ref["removed_share_R"], POINT_TOL)]
        for i in (0, 1):
            checks.append((f"ci95[{i}]", t["ci95"][i], ref["ci95"][i], INTERVAL_TOL_PP / 100))
            checks.append((f"ci_refutation[{i}]", t["ci_refutation"][i], ref["interval_at_refutation_level"][i], INTERVAL_TOL_PP / 100))
        for label, mine, theirs, tol in checks:
            if abs(mine - theirs) > tol:
                problems.append(f"{name} {label}: {mine} vs {theirs}")
        if t["verdict"] != ref["verdict"]:
            problems.append(f"{name} verdict: {t['verdict']} vs {ref['verdict']}")
        lines.append(f"{name}: {100 * t[est]:+.2f} pp, 95% [{100 * t['ci95'][0]:+.2f}, {100 * t['ci95'][1]:+.2f}] "
                     f"(main [{100 * ref['ci95'][0]:+.2f}, {100 * ref['ci95'][1]:+.2f}]), p {t['p_support']:.5f} "
                     f"(main {ref['p_support']:.5f}), t-interval [{100 * t['t_ci95'][0]:+.2f}, {100 * t['t_ci95'][1]:+.2f}], "
                     f"verdict {t['verdict']}")
    result["agrees_with_main_analysis"] = not problems
    result["problems"] = problems
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "recheck.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result["data_checks"], indent=1))
    print("\n".join(lines))
    print("problems:", problems)
    if problems:
        sys.exit(2)


if __name__ == "__main__":
    main()
