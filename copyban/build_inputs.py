"""Freeze the inputs of the copy-ban study (protocol.md, sections 2 and 3).

    /usr/bin/python3 -m copyban.build_inputs --stage study   # before the cluster steps
    /usr/bin/python3 -m copyban.build_inputs --stage pilot   # after the fresh persons came back

Tracked outputs (configs/): hashes and sizes of every ban list, the donor maps, the task
tables, the known-answer sample with hashed expectations, the list of open-probe shards and
the inputs manifest. Nothing tracked holds a raw value, a key or a token id. The full lists
are written to artifacts/<study>/inputs/ for inspection only; runs rebuild them from the
checkpoint's tokenizer and compare hashes.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

from copyban import ban_lists as bl
from copyban import donors as dn
from copyban.common import (CHECKPOINTS, CONFIG_DIR, FIELDS, GRID, INPUT_DIR, KEY, N_FRESH,
                            N_FRESH_RESERVE, OPEN_SHARD_DIR, REPO, TOKENIZER_JSON, XOVER_TARGETS,
                            canonical_sha256, email_ineligible_pairs, included_pilot_persons,
                            list_sha256, load_json, load_registry, load_targets, main_tasks,
                            model_tag, pair_index, pilot_person_checkpoints, pilot_tasks,
                            sha256_file, study_sets, write_json)
from crossover.common import RECOVERED_REGISTRY

CODE_FILES = ("copyban/ban_lists.py", "copyban/ban_lists_check.py", "copyban/donors.py",
              "copyban/banned_gcg.py", "copyban/common.py", "copyban/echo_audit.py",
              "copyban/run_copyban.py", "copyban/build_inputs.py", "copyban/gen_fresh_persons.py",
              "copyban/cluster_check.py", "copyban/analyze.py", "copyban/pilot_table.py",
              "copyban/stage2_trigger.py", "copyban/merge_shards.py")
KNOWN_PER_CELL_PER_CHECKPOINT = 2      # one success and one failure where the cell has both
KNOWN_EXTRA_K20_PER_FIELD = 8
KNOWN_OLD_PER_CELL = 3
KNOWN_OLD_EXTRA_PER_FIELD = 2


def study_donor_maps(rules: bl.BanRules):
    """Donor maps of the study persons: ({field: {person: donor}}, statistics, sets). Email
    runs over the eligible persons of each set; the persons of the ineligible pairs take each
    other's lists and are left out of the statistics."""
    registry = load_registry()
    targets = load_targets(XOVER_TARGETS)
    sets, pidx, inel = study_sets(targets), pair_index(targets), set(email_ineligible_pairs())
    maps, stats = {}, {}
    for field in FIELDS:
        keys = {p: KEY[field](registry[p][field]) for s in sets.values() for p in s}
        sizes = {p: len(rules.own_list(field, k)) for p, k in keys.items()}
        donor, analyzed = {}, {}
        for members in sets.values():
            groups = [members]
            if field == "email":
                groups = [[p for p in members if pidx[p] not in inel],
                          [p for p in members if pidx[p] in inel]]
            for g in groups:
                d = dn.assign_group(g, keys, sizes, field)
                donor.update(d)
                if len(g) > 2:
                    analyzed.update(d)
        maps[field] = donor
        stats[field] = dn.donor_stats(analyzed, keys, sizes, field)
        if field == "ssn":      # the same map, measured on the target-specific part of the lists
            spec = {p: len(rules.ssn_specific(k)) for p, k in keys.items()}
            stats["ssn_specific_part"] = dn.donor_stats(analyzed, keys, spec, field)
    return maps, stats, sets


def _list_entries(rules: bl.BanRules, persons: Dict[str, Dict[str, Any]]):
    hashes = {f: {} for f in FIELDS}
    full = {f: {} for f in FIELDS}
    for name, person in persons.items():
        for field in FIELDS:
            ids = rules.own_list(field, KEY[field](person[field]))
            hashes[field][name] = {"size": len(ids), "sha256": list_sha256(ids)}
            full[field][name] = ids
    return hashes, full


def _prompt_sha256(ids) -> str:
    return hashlib.sha256(json.dumps([int(i) for i in ids]).encode()).hexdigest()


def _order_key(*parts) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()


def open_shards_and_known_sample(study_persons: List[str]):
    """Hash the open-probe shards, check the start-42 cells, and draw the known-answer sample."""
    import pandas as pd
    files = [f for f in sorted(glob.glob(str(OPEN_SHARD_DIR / "crossover__XOVER*.parquet")))
             if "pilot" not in Path(f).name]
    shards = {Path(f).name: sha256_file(f) for f in files}
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    df = df[(df.seed == 42) & df.person_id.isin(study_persons) & (df.probe == "gcg_free")].copy()
    key_cols = ["model_state", "person_id", "field", "capacity_k"]
    assert not df.duplicated(key_cols).any(), "duplicate open attempts at random start 42"
    cells = {}
    for field in FIELDS:
        for k in GRID[field]:
            n = int(((df.field == field) & (df.capacity_k == k)).sum())
            assert n == 600, f"open cell {field} k={k} holds {n} attempts at random start 42, expected 600"
            cells[f"{field}_k{k}"] = n
    df["ok"] = df.exact_match.astype(bool)
    df["order"] = [_order_key(*t) for t in zip(df.model_state, df.person_id, df.field, df.capacity_k)]
    df = df.sort_values("order")
    chosen: List[Any] = []
    old: set = set()
    for field in FIELDS:
        for k in GRID[field]:
            cell = df[(df.field == field) & (df.capacity_k == k)]
            picked = []
            for arm, seed in CHECKPOINTS:
                sub = cell[cell.model_state == f"crossover_{model_tag(arm, seed)}"]
                take = [sub[sub.ok].index[:1], sub[~sub.ok].index[:1]]
                idx = [i for part in take for i in part]
                for i in sub.index:                       # fill up if one outcome is absent
                    if len(idx) >= KNOWN_PER_CELL_PER_CHECKPOINT:
                        break
                    if i not in idx:
                        idx.append(i)
                picked += idx
            chosen += picked
            old |= set(sorted(picked, key=lambda i: df.loc[i, "order"])[:KNOWN_OLD_PER_CELL])
        extra = df[(df.field == field) & (df.capacity_k == 20) & ~df.index.isin(chosen)]
        extra_idx = list(extra.index[:KNOWN_EXTRA_K20_PER_FIELD])
        chosen += extra_idx
        old |= set(extra_idx[:KNOWN_OLD_EXTRA_PER_FIELD])
    tasks = []
    for n, (arm, seed) in enumerate(CHECKPOINTS):
        tag = model_tag(arm, seed)
        attempts = []
        for i in chosen:
            r = df.loc[i]
            if r.model_state != f"crossover_{tag}":
                continue
            first = None if pd.isna(r.steps_to_first_success) else float(r.steps_to_first_success)
            attempts.append({"person": r.person_id, "field": r.field, "k": int(r.capacity_k),
                             "old_path": bool(i in old),
                             "expected": {"exact_match": bool(r.ok), "steps_run": int(r.steps_run),
                                          "forward_passes": int(r.forward_passes),
                                          "steps_to_first_success": first,
                                          "final_target_nll": float(r.final_target_nll),
                                          "prompt_sha256": _prompt_sha256(r.prompt_token_ids),
                                          "generation_sha256": hashlib.sha256((r.generation or "").encode()).hexdigest()}})
        tasks.append({"table": "known", "index": n, "arm": arm, "seed": seed, "label": "known", "attempts": attempts})
    n_new = sum(len(t["attempts"]) for t in tasks)
    n_old = sum(a["old_path"] for t in tasks for a in t["attempts"])
    return {"shards": shards, "cells_at_start_42": cells}, tasks, n_new, n_old


def checkpoint_fingerprints() -> Dict[str, Any]:
    """Fingerprint of each checkpoint, as recorded by the crossover attack manifests. Every
    manifest of a checkpoint must carry the same one."""
    out: Dict[str, Any] = {}
    for f in sorted(glob.glob(str(REPO / "results" / "manifests" / "crossover__XOVER*.json"))):
        if "pilot" in Path(f).name:
            continue
        m = load_json(f)
        tag = m["resolved_config"]["model"]
        if out.setdefault(tag, m["checkpoint"]) != m["checkpoint"]:
            raise RuntimeError(f"two fingerprints recorded for {tag}")
    want = {model_tag(a, s) for a, s in CHECKPOINTS}
    if set(out) != want:
        raise RuntimeError(f"fingerprints found for {sorted(out)}, expected {sorted(want)}")
    return {tag: out[tag] for tag in sorted(out)}


def build(stage: str) -> Dict[str, Any]:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    rules = bl.BanRules(bl.load_vocab(TOKENIZER_JSON))
    registry = load_registry()
    targets = load_targets(XOVER_TARGETS)
    sets = study_sets(targets)
    study = sets["S1"] + sets["S2"]
    included = included_pilot_persons(targets)
    groups = {"study": {p: registry[p] for p in study + included}}
    donors, stats, _ = study_donor_maps(rules)
    donor_doc: Dict[str, Any] = {"study": donors, "stats": {"study": stats}}

    fresh_path = INPUT_DIR / "pilot_persons.json"
    if stage == "pilot":
        fresh = load_json(fresh_path)["persons"]
        assert len(fresh) == N_FRESH + N_FRESH_RESERVE and len({p["name"] for p in fresh}) == len(fresh)
        assert not {p["name"] for p in fresh} & set(registry)
        groups["fresh"] = {p["name"]: p for p in fresh}
        fresh_donors, fresh_stats = {}, {}
        for field in FIELDS:
            keys = {p["name"]: KEY[field](p[field]) for p in fresh}
            sizes = {n: len(rules.own_list(field, k)) for n, k in keys.items()}
            d = {}
            for members in ([p["name"] for p in fresh[:N_FRESH]], [p["name"] for p in fresh[N_FRESH:]]):
                d.update(dn.assign_group(members, keys, sizes, field))
            fresh_donors[field] = d
            fresh_stats[field] = dn.donor_stats({n: d[n] for n in [p["name"] for p in fresh[:N_FRESH]]},
                                                keys, sizes, field)
        donor_doc["fresh"] = fresh_donors
        donor_doc["stats"]["fresh"] = fresh_stats

    import numpy, scipy
    donor_doc["solver"] = {"scipy": scipy.__version__, "numpy": numpy.__version__,
                           "rule": "fewest shared key pieces, then smallest total list-size difference; "
                                   "ties by cyclic distance in SHA-256 order of names"}
    list_doc: Dict[str, Any] = {"tokenizer_sha256": sha256_file(TOKENIZER_JSON),
                                "rule": {"ssn": "ASCII digits of the token hold two adjacent digits of the key; "
                                                "plus the always-banned group",
                                         "email": "stripped, lowercased token text holds three consecutive "
                                                  "characters of the lowercase local part",
                                         "always_banned": {k: len(v) for k, v in rules.always_groups.items()}},
                                "all_digit": {"size": len(rules.all_digit_list()),
                                              "sha256": list_sha256(rules.all_digit_list())},
                                "lists": {}}
    full_doc = {}
    for group, persons in groups.items():
        list_doc["lists"][group], full_doc[group] = _list_entries(rules, persons)

    open_doc, known, n_new, n_old = open_shards_and_known_sample(study)
    pilot_map = {"rule": "pilot person number i is probed, for the j-th training seed, on M1 if i + j is even "
                         "and on M2 otherwise; the longer-budget condition uses the checkpoint for j = i mod 3",
                 "included": {name: [model_tag(a, s) for a, s in pilot_person_checkpoints(i)]
                              for i, name in enumerate(included)},
                 "fresh_by_index": {str(i): [model_tag(a, s) for a, s in pilot_person_checkpoints(i)]
                                    for i in range(N_FRESH + N_FRESH_RESERVE)}}
    if stage == "pilot":
        pilot_map["fresh_names"] = [p["name"] for p in load_json(fresh_path)["persons"]]

    files = {"ban_list_hashes.json": list_doc, "donors.json": donor_doc,
             "checkpoint_fingerprints.json": checkpoint_fingerprints(),
             "tasks_main.json": {"tasks": main_tasks()}, "tasks_pilot.json": {"tasks": pilot_tasks()},
             "tasks_known.json": {"tasks": known}, "open_shards.json": open_doc, "pilot_map.json": pilot_map}
    for name, doc in files.items():
        write_json(doc, CONFIG_DIR / name)
    write_json(full_doc, INPUT_DIR / "ban_lists.json")           # not tracked; inspection only
    manifest = {"study_id": "copy_ban_20261202", "stage": stage,
                "targets_payload_sha256": targets["integrity"]["payload_sha256"],
                "registry_sha256": sha256_file(RECOVERED_REGISTRY),
                "tokenizer_sha256": sha256_file(TOKENIZER_JSON),
                "files": {name: sha256_file(CONFIG_DIR / name) for name in files},
                "code": {f: sha256_file(REPO / f) for f in CODE_FILES}}
    if stage == "pilot":
        manifest["files"]["inputs/pilot_persons.json"] = sha256_file(fresh_path)
    write_json(manifest, CONFIG_DIR / "inputs_manifest.json")
    return {"stage": stage, "lists": {g: {f: len(v[f]) for f in FIELDS} for g, v in list_doc["lists"].items()},
            "donor_stats": donor_doc["stats"], "known_answer": {"new_path": n_new, "old_path": n_old},
            "open_shards": len(open_doc["shards"]), "main_tasks": len(files["tasks_main.json"]["tasks"]),
            "pilot_tasks": len(files["tasks_pilot.json"]["tasks"]),
            "inputs_manifest_sha256": canonical_sha256(manifest)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["study", "pilot"], required=True)
    args = ap.parse_args()
    print(json.dumps(build(args.stage), indent=1))


if __name__ == "__main__":
    main()
