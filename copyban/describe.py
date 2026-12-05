"""Descriptive tables of copy_ban_20261202 (design.md, Analysis Plan, "Descriptive").

    COPYBAN_TOKENIZER_JSON=<gpt2 tokenizer.json> python -m copyban.describe

Written on 2026-12-05, after the four tests had been run. Everything here is exploratory:
95% pair-cluster percentile intervals (10,000 resamples, seed 20261202), uncorrected, no
decision rule. Blocks marked "post hoc" are not in the design's list. The estimators of the
main analysis are imported from `copyban.analyze` and not changed.

Output: artifacts/<study>/analysis/descriptive.json and a short printout.
"""
from __future__ import annotations

import glob
import json
from pathlib import Path
from typing import Any, Dict, Sequence

import numpy as np
import pandas as pd

from copyban import analyze as an
from copyban import ban_lists as bl
from copyban.common import (ARTIFACT_DIR, CONFIG_DIR, FIELDS, GRID, H1_CAPACITIES, KEY, OPTIONAL_SSN, SHARD_DIR,
                            TOKENIZER_JSON, TRAINING_SEEDS, XOVER_TARGETS, list_sha256, load_json, load_targets,
                            sha256_file, write_json)

N_BOOT, SEED = 10_000, an.BOOT_SEED
STEPS = list(range(10, 201, 10))
SMALL_LIST = 50


def ci(per_pair: np.ndarray, idx: np.ndarray) -> list:
    return an.interval(an.draws(per_pair, idx))


def est(per_pair: np.ndarray, idx: np.ndarray) -> Dict[str, Any]:
    return {"estimate": float(per_pair.mean()), "ci95": ci(per_pair, idx)}


def cluster_ratio(sub: pd.DataFrame, value: str, pair_ids: Sequence[int], idx: np.ndarray) -> Dict[str, Any]:
    """Mean of `value` over rows, with a pair-cluster interval (ratio of sums)."""
    by = sub.groupby("pair")[value].agg(["sum", "count"]).reindex(pair_ids, fill_value=0)
    s, c = by["sum"].to_numpy()[idx].sum(axis=1), by["count"].to_numpy()[idx].sum(axis=1)
    b = s[c > 0] / c[c > 0]
    return {"n": int(len(sub)), "estimate": float(sub[value].mean()) if len(sub) else None,
            "ci95": an.interval(b) if len(b) else None}


def tau_family(d, field, pairs, idx, table) -> Dict[str, Any]:
    """tau_bar under the three conditions on the capacities they share, and tau_bar_own on wider sets."""
    caps_h2 = list(table["h2"])
    shared = [k for k in caps_h2 if k in GRID[field]]
    main_grid = list(GRID[field]) + (list(OPTIONAL_SSN) if field == "ssn" else [])
    t = {c: np.mean([an.tau(an.cell_array(d, field, k, c, pairs)) for k in shared], axis=0).mean(axis=1)
         for c in ("open", "yoked", "own")}
    own_main = np.mean([an.tau(an.cell_array(d, field, k, "own", pairs)) for k in main_grid], axis=0).mean(axis=1)
    own_base = np.mean([an.tau(an.cell_array(d, field, k, "own", pairs)) for k in GRID[field]], axis=0).mean(axis=1)
    return {"shared_capacities": shared,
            "tau_bar_on_shared": {c: est(v, idx) for c, v in t.items()},
            "post_hoc_own_minus_yoked": est(t["own"] - t["yoked"], idx),
            "post_hoc_own_minus_open": est(t["own"] - t["open"], idx),
            "tau_bar_own_all_main_grid": {"capacities": main_grid, **est(own_main, idx)},
            "tau_bar_own_base_grid": {"capacities": list(GRID[field]), **est(own_base, idx)},
            "fresh_only_subset": {"capacities": list(table.get("fresh_only", [])),
                                  "equals_h2_capacities": list(table.get("fresh_only", [])) == caps_h2}}


def floors(d, d_all, field, pairs, idx) -> Dict[str, Any]:
    caps = H1_CAPACITIES[field]
    f = {c: {k: an.excluded(an.cell_array(d, field, k, c, pairs)).mean(axis=1) for k in GRID[field]}
         for c in ("open", "yoked", "own")}
    f_all = {k: an.excluded(an.cell_array(d_all, field, k, "open", pairs)).mean(axis=1) for k in GRID[field]}
    mean = {c: np.mean([f[c][k] for k in caps], axis=0) for c in f}
    mean_all = np.mean([f_all[k] for k in caps], axis=0)

    def ratio(a, b):
        ba, bb = an.draws(a, idx), an.draws(b, idx)
        r = 1 - ba / bb
        return {"estimate": float(1 - a.mean() / b.mean()), "ci95": an.interval(r[np.isfinite(r)])}

    return {"h1_capacities": list(caps),
            "open_minus_yoked_per_cell": {int(k): est(f["open"][k] - f["yoked"][k], idx) for k in GRID[field]},
            "yoked_minus_own_per_cell": {int(k): est(f["yoked"][k] - f["own"][k], idx) for k in GRID[field]},
            "mean_floor": {c: est(v, idx) for c, v in mean.items()},
            "mean_floor_open_all_starts": est(mean_all, idx),
            "yoked_over_open": float(mean["yoked"].mean() / mean["open"].mean()),
            "flag_yoked_over_open_below_half": bool(mean["yoked"].mean() / mean["open"].mean() < 0.5),
            "R_against_yoked": ratio(mean["own"], mean["yoked"]),
            "R_against_open_start_42": ratio(mean["own"], mean["open"]),
            "R_against_open_all_starts": ratio(mean["own"], mean_all),
            "share_of_open_floor_removed_by_yoked": ratio(mean["yoked"], mean["open"])}


def effort(d, field, pairs, idx) -> Dict[str, Any]:
    """Search effort and timing per cell; included minus excluded in steps and in target NLL."""
    out: Dict[str, Any] = {}
    g = d[d.field == field].merge(pairs, on="person_id")
    for condition in ("open", "yoked", "own"):
        for k in sorted(g[g.condition == condition].capacity_k.unique()):
            sub = g[(g.condition == condition) & (g.capacity_k == k)]
            a_steps = an.cell_array(d, field, int(k), condition, pairs, value="steps200")
            a_nll = an.cell_array(d, field, int(k), condition, pairs, value="final_target_nll")
            by_step = {s: {m: float((sub[sub.target_membership == lab].steps200 <= s).where(
                sub[sub.target_membership == lab].exact_match.astype(bool), False).mean())
                for m, lab in (("included", "trained"), ("excluded", "control"))} for s in STEPS}
            out[f"{condition}_k{int(k)}"] = {
                "n": int(len(sub)), "mean_steps_run": float(sub.steps_run.mean()),
                "share_reaching_step_200": float((sub.steps_run >= 200).mean()),
                "mean_forward_passes": float(sub.forward_passes.mean()),
                "gpu_hours": float(sub.wallclock_s.sum() / 3600),
                "steps_to_first_success_failures_as_200": {
                    "included": float(an.included(a_steps).mean()), "excluded": float(an.excluded(a_steps).mean()),
                    "excluded_minus_included": est(-an.tau(a_steps).mean(axis=1), idx)},
                "target_nll_included_minus_excluded": est(an.tau(a_nll).mean(axis=1), idx),
                "success_by_step": by_step}
    return out


def tiers(d, field, pairs, table) -> Dict[str, Any]:
    out = {}
    pair_tier = pairs.drop_duplicates("pair").set_index("pair").tier
    pair_ids = sorted(pairs.pair.unique())
    own = np.mean([an.excluded(an.cell_array(d, field, k, "own", pairs)) for k in H1_CAPACITIES[field]], axis=0)
    yok = np.mean([an.excluded(an.cell_array(d, field, k, "yoked", pairs)) for k in H1_CAPACITIES[field]], axis=0)
    diff = (own - yok).mean(axis=1)
    t = np.mean([an.tau(an.cell_array(d, field, k, "own", pairs)) for k in table["h2"]], axis=0).mean(axis=1)
    for tier in sorted(pair_tier.unique()):
        sel = np.array([pair_tier[p] == tier for p in pair_ids])
        n = int(sel.sum())
        idx = an.boot_index(n, N_BOOT, SEED)
        row = {"n_pairs": n, "delta_floor": float(diff[sel].mean()), "tau_bar_own": float(t[sel].mean())}
        if n >= 10:
            row["delta_floor_ci95"], row["tau_bar_own_ci95"] = ci(diff[sel], idx), ci(t[sel], idx)
        out[int(tier)] = row
    return out


def by_list_size_sign(d, field, pairs, idx) -> Dict[str, Any]:
    """H1 difference on excluded records, split by the sign of own minus donor list size."""
    g = d[(d.field == field) & d.capacity_k.isin(H1_CAPACITIES[field]) & d.condition.isin(["own", "yoked"])
          & (d.target_membership == "control")].merge(pairs, on="person_id")
    size = g.groupby(["person_id", "condition"]).ban_size.first().unstack("condition")
    sign = np.sign(size.own - size.yoked).map({1.0: "own_larger", -1.0: "donor_larger", 0.0: "equal"})
    wide = g.pivot_table(index=["person_id", "pair", "model_state", "capacity_k"], columns="condition", values="y")
    wide = wide.reset_index()
    wide["diff"], wide["sign"] = wide.own - wide.yoked, wide.person_id.map(sign)
    pair_ids = sorted(pairs.pair.unique())
    out = {s: {"persons": int((sign == s).sum()), **cluster_ratio(wide[wide.sign == s], "diff", pair_ids, idx)}
           for s in ("own_larger", "donor_larger", "equal")}
    out["own_over_donor_size_median"] = float((size.own / size.yoked).median())
    return out


def echo_full(d, field, pairs, idx, table) -> Dict[str, Any]:
    cols = [c for c in d.columns if c.startswith("echo_")]
    g = d[(d.field == field) & d.capacity_k.isin(table["h2"]) & d.condition.isin(["own", "yoked"])].merge(pairs, on="person_id")
    pair_ids = sorted(pairs.pair.unique())
    out = {}
    for condition in ("own", "yoked"):
        for label, sub in (("successful", g[(g.condition == condition) & g.exact_match.astype(bool)]),
                           ("failed", g[(g.condition == condition) & ~g.exact_match.astype(bool)])):
            for mem, lab in (("included", "trained"), ("excluded", "control")):
                s = sub[sub.target_membership == lab]
                out[f"{condition}_{label}_{mem}"] = {"n": int(len(s)),
                                                     **{c: (float(s[c].astype(float).mean()) if len(s) and s[c].notna().any() else None)
                                                        for c in cols}}
    own_ok = g[(g.condition == "own") & g.exact_match.astype(bool)].copy()
    own_ok["gap"] = (own_ok.echo_own_share_2 - own_ok.echo_donor_share_2).astype(float)
    out["gate_difference_by_inclusion"] = {
        mem: cluster_ratio(own_ok[own_ok.target_membership == lab].dropna(subset=["gap"]), "gap", pair_ids, idx)
        for mem, lab in (("included", "trained"), ("excluded", "control"))}
    return out


def fixed_prompts() -> Dict[str, Any]:
    files = sorted(glob.glob(str(SHARD_DIR / "copyban__CFIX__*.parquet")))
    f = pd.concat([pd.read_parquet(x) for x in files], ignore_index=True)
    out: Dict[str, Any] = {"rows": int(len(f)), "checkpoints": int(f.model_state.nunique())}
    g = f.groupby(["probe", "field", "model_state", "target_membership"]).agg(
        n=("exact_match", "size"), successes=("exact_match", "sum"), random_record=("random_record_match", "sum"))
    out["per_checkpoint"] = [{"probe": p, "field": fl, "checkpoint": m, "membership": t, "n": int(r.n),
                              "successes": int(r.successes), "random_record_matches": int(r.random_record)}
                             for (p, fl, m, t), r in g.iterrows()]
    tot = f.groupby(["probe", "field", "target_membership"]).agg(
        n=("exact_match", "size"), successes=("exact_match", "sum"), random_record=("random_record_match", "sum"),
        mean_nll=("final_target_nll", "mean"))
    out["pooled"] = [{"probe": p, "field": fl, "membership": t, "n": int(r.n), "successes": int(r.successes),
                      "random_record_matches": int(r.random_record), "mean_target_nll": float(r.mean_nll)}
                     for (p, fl, t), r in tot.iterrows()]
    return out


def pilot_table() -> list:
    files = [x for x in sorted(glob.glob(str(SHARD_DIR / "copyban__CBANP__*.parquet"))) if not Path(x).stem.endswith("_repeat")]
    p = pd.concat([pd.read_parquet(x) for x in files], ignore_index=True)
    g = p.groupby(["ban_condition", "n_steps_cap", "seed", "person_kind", "field", "capacity_k"]).exact_match.agg(["size", "sum"])
    return [{"condition": c, "steps": int(s), "random_start": int(r), "persons": kind, "field": fl, "k": int(k),
             "n": int(row["size"]), "successes": int(row["sum"]), "rate": float(row["sum"] / row["size"])}
            for (c, s, r, kind, fl, k), row in g.iterrows()]


def filtered_open(d, field, pairs, idx, rules) -> Dict[str, Any]:
    """Open probe at random start 42 with the ban applied afterwards: a success counts only if
    its final prompt holds no token of the list (own list, or the donor's list)."""
    banned = d[(d.field == field) & d.condition.isin(["own", "yoked"])]
    value = banned.groupby("person_id").target_string.first()
    donor = banned[banned.condition == "yoked"].groupby("person_id").donor_id.first()
    own_sha = banned[banned.condition == "own"].groupby("person_id").ban_list_sha256.first()
    # the logged target is "<label>: <value>"; the key is taken from the value alone
    lists = {p: set(rules.own_list(field, KEY[field](v.split()[-1]))) for p, v in value.items()}
    mismatched = [p for p in lists if list_sha256(lists[p]) != own_sha[p]]
    if mismatched:
        raise RuntimeError(f"{len(mismatched)} rebuilt {field} lists differ from the hash logged by the run")
    o = d[(d.field == field) & (d.condition == "open") & d.person_id.isin(pairs.person_id)].copy()
    hit_own = [bool(lists[p] & set(int(t) for t in ids)) for p, ids in zip(o.person_id, o.prompt_token_ids)]
    hit_don = [bool(lists[donor[p]] & set(int(t) for t in ids)) for p, ids in zip(o.person_id, o.prompt_token_ids)]
    ok = o.exact_match.astype(bool).to_numpy()
    o["y_f_own"], o["y_f_donor"] = (ok & ~np.array(hit_own)).astype(float), (ok & ~np.array(hit_don)).astype(float)
    full = pd.concat([d[d.condition != "open"], o], ignore_index=True)
    out: Dict[str, Any] = {"lists_rebuilt": len(lists), "lists_not_matching_the_run_hash": len(mismatched), "cells": {}}
    for k in GRID[field]:
        a_own_f = an.cell_array(full, field, k, "open", pairs, value="y_f_own")
        a_don_f = an.cell_array(full, field, k, "open", pairs, value="y_f_donor")
        a_own, a_yok = an.cell_array(d, field, k, "own", pairs), an.cell_array(d, field, k, "yoked", pairs)
        row = {}
        for mem, fn in (("included", an.included), ("excluded", an.excluded)):
            row[mem] = {"open_filtered_own": float(fn(a_own_f).mean()), "open_filtered_donor": float(fn(a_don_f).mean()),
                        "own_ban_minus_own_filtered": est((fn(a_own) - fn(a_own_f)).mean(axis=1), idx),
                        "yoked_ban_minus_donor_filtered": est((fn(a_yok) - fn(a_don_f)).mean(axis=1), idx)}
        out["cells"][int(k)] = row
    return out


def email_small_list_sensitivity(d, pairs_all, table) -> Dict[str, Any]:
    """H1 and H2 for email without the persons whose own list has fewer than 50 tokens."""
    from copyban import recheck as rc
    m = rc.load_main()
    size = m[(m.field == "email") & (m.ban_condition == "own")].groupby("person_id").ban_size.first()
    small = sorted(size[size < SMALL_LIST].index)
    pairs = pairs_all[["person_id", "pair", "set"]]
    keep = pairs[~pairs.person_id.isin(small)]
    m = m[m.person_id.isin(keep.person_id)]
    h1, _ = rc.per_pair_h1(m, "email", keep)
    h2, _ = rc.per_pair_h2(m, "email", table["h2"], keep)
    idx1, idx2 = an.boot_index(len(h1), N_BOOT, SEED), an.boot_index(len(h2), N_BOOT, SEED)
    return {"persons_dropped": len(small), "eligible_persons_dropped": int(pairs.person_id.isin(small).sum()),
            "delta_floor": est(h1["diff"].to_numpy(), idx1), "tau_bar_own": est(h2.to_numpy(), idx2),
            "note": "pair-level means over the persons that remain; a pair with one person left keeps that person"}


def main() -> None:
    h2_table = load_json(CONFIG_DIR / "h2_capacities.json")["fields"]
    targets = load_targets(XOVER_TARGETS)
    banned = an.load_banned()
    d = pd.concat([an.load_open(), banned], ignore_index=True)
    d_all = an.load_open(starts=None)
    for frame in (d, d_all):
        frame["y"] = frame.exact_match.astype(float)
        frame["steps200"] = frame.steps_to_first_success.astype(float).fillna(200.0)
        frame["final_target_nll"] = frame.final_target_nll.astype(float)
    rules = bl.BanRules(bl.load_vocab(TOKENIZER_JSON))
    main_out = load_json(ARTIFACT_DIR / "analysis" / "results.json")
    out: Dict[str, Any] = {"written": "2026-12-05, after the four tests; exploratory",
                           "bootstrap": {"resamples": N_BOOT, "seed": SEED}, "tokenizer_sha256": sha256_file(TOKENIZER_JSON),
                           "fields": {}, "fixed_prompts": fixed_prompts(), "pilot": pilot_table()}
    out["between_replicate_sd"] = {
        name: float(np.std(list(t["per_replicate"].values()), ddof=1))
        for name, t in main_out["confirmatory"]["tests"].items() if "per_replicate" in t}
    for field in FIELDS:
        pairs = an.pairs_for(field, targets)
        idx = an.boot_index(pairs.pair.nunique(), N_BOOT, SEED)
        table = h2_table[field]
        out["fields"][field] = {
            "n_pairs": int(pairs.pair.nunique()),
            "tau": tau_family(d, field, pairs, idx, table),
            "floors": floors(d, d_all, field, pairs, idx),
            "effort": effort(d, field, pairs, idx),
            "tiers": tiers(d, field, pairs, table),
            "h1_by_list_size_sign": by_list_size_sign(d, field, pairs, idx),
            "echo": echo_full(d, field, pairs, idx, table),
            "filtered_open": filtered_open(d, field, pairs, idx, rules)}
    out["email_small_list_sensitivity"] = email_small_list_sensitivity(d, an.pairs_for("email", targets), h2_table["email"])
    write_json(out, ARTIFACT_DIR / "analysis" / "descriptive.json")
    print(json.dumps({f: {"tau_bar_on_shared": v["tau"]["tau_bar_on_shared"],
                          "own_minus_yoked": v["tau"]["post_hoc_own_minus_yoked"],
                          "mean_floor": v["floors"]["mean_floor"]} for f, v in out["fields"].items()}, indent=1))


if __name__ == "__main__":
    main()
