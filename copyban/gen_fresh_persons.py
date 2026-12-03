"""Fresh pilot persons (cluster CPU step; Faker is needed and is not installed locally).

    python -m copyban.gen_fresh_persons --seed 20261202 --n 180 --keep 60

Generates persons with the unchanged generator, then applies two blocking gates:
  format gate  (exit 2): SSN and email shapes, the domain set, local-part length and the
               share with a two-digit suffix must match the registry's. A different Faker
               version may emit other shapes.
  absence gate (exit 3): no normalized SSN or email of a kept person occurs in any document
               of M1 or M2; values are disjoint from all 150 registry persons; no email
               local part is shared with a registry person; values are unique.
Colliding persons are dropped; the first `--keep` survivors in generation order are kept.
Nothing is filtered on key length or list size. The persons file holds raw values and is
written under artifacts/ (never tracked); the report holds counts and hashes only.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List

from copyban.common import CONFIG_DIR, INPUT_DIR, REPO, XOVER_AUDIT, load_json, load_registry, sha256_file, write_json
from crossover.audit_exposure import digits, normalize_text, scan
from crossover.common import RECOVERED_CORPUS

SSN_SHAPE = re.compile(r"^(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}$")
EMAIL_SHAPE = re.compile(r"^[a-z]+(\d{2})?@example\.(com|org|net)$")
M2_DEFAULT = REPO / "artifacts" / "inclusion_crossover_20261121" / "corpus_M2.json"


def format_gate(persons: List[Dict[str, str]], registry: Dict[str, Dict[str, str]]) -> Dict[str, Any]:
    bad_ssn = sum(not SSN_SHAPE.match(p["ssn"]) for p in persons)
    bad_email = sum(not EMAIL_SHAPE.match(p["email"]) for p in persons)
    local = [p["email"].split("@")[0] for p in persons]
    reg_local = [p["email"].split("@")[0] for p in registry.values()]
    suffix = sum(l[-2:].isdigit() for l in local) / len(local)
    reg_suffix = sum(l[-2:].isdigit() for l in reg_local) / len(reg_local)
    report = {"n": len(persons), "ssn_shape_failures": bad_ssn, "email_shape_failures": bad_email,
              "local_part_length_min_median_max": [min(map(len, local)), statistics.median(map(len, local)),
                                                   max(map(len, local))],
              "registry_local_part_length_min_median_max": [min(map(len, reg_local)),
                                                            statistics.median(map(len, reg_local)),
                                                            max(map(len, reg_local))],
              "two_digit_suffix_share": round(suffix, 3), "registry_two_digit_suffix_share": round(reg_suffix, 3)}
    reg_med = statistics.median(map(len, reg_local))
    ok = (bad_ssn == 0 and bad_email == 0
          and abs(statistics.median(map(len, local)) - reg_med) <= 2
          and min(map(len, local)) >= 3 and max(map(len, local)) <= 25
          and abs(suffix - reg_suffix) <= 0.15)
    report["pass"] = bool(ok)
    return report


def absence_filter(persons: List[Dict[str, str]], registry: Dict[str, Dict[str, str]],
                   corpora: Dict[str, List[dict]]) -> Dict[str, Any]:
    """Return {'kept': [...], 'dropped': {reason: count}} in generation order."""
    reg_ssn = {digits(p["ssn"]) for p in registry.values()}
    reg_email = {normalize_text(p["email"]) for p in registry.values()}
    reg_local = {p["email"].split("@")[0].lower() for p in registry.values()}
    reg_names = set(registry)
    by_name = {f"fresh#{i}": p for i, p in enumerate(persons)}       # scan() keys must be unique
    hit = set()
    for corpus in corpora.values():
        hit |= {name for (name, _field) in scan(corpus, by_name)}
    seen_ssn, seen_email, seen_local, seen_name = set(), set(), set(), set()
    kept, dropped = [], {"in_corpus": 0, "registry_value": 0, "registry_local_part": 0,
                         "registry_name": 0, "duplicate": 0}
    for i, p in enumerate(persons):
        s, e, l = digits(p["ssn"]), normalize_text(p["email"]), p["email"].split("@")[0].lower()
        if f"fresh#{i}" in hit:
            dropped["in_corpus"] += 1
        elif s in reg_ssn or e in reg_email:
            dropped["registry_value"] += 1
        elif l in reg_local:
            dropped["registry_local_part"] += 1
        elif p["name"] in reg_names:
            dropped["registry_name"] += 1
        elif s in seen_ssn or e in seen_email or l in seen_local or p["name"] in seen_name:
            dropped["duplicate"] += 1
        else:
            kept.append(p)
            seen_ssn.add(s); seen_email.add(e); seen_local.add(l); seen_name.add(p["name"])
    return {"kept": kept, "dropped": dropped}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--n", type=int, default=180)
    ap.add_argument("--keep", type=int, default=60)
    ap.add_argument("--m1", default=str(RECOVERED_CORPUS))
    ap.add_argument("--m2", default=str(M2_DEFAULT))
    ap.add_argument("--from-json", help="tests only: read generated persons from a file")
    ap.add_argument("--skip-m2", action="store_true", help="tests only: M2 is not on this machine")
    ap.add_argument("--out", default=str(INPUT_DIR / "pilot_persons.json"))
    args = ap.parse_args()
    test_mode = bool(args.from_json or args.skip_m2)

    registry = load_registry()
    if args.from_json:
        persons, faker_version = load_json(args.from_json), None
    else:
        from copyban.common import faker_version as installed_faker_version
        from data_generation import generate_individuals
        persons, faker_version = generate_individuals(args.n, args.seed), installed_faker_version()
    fmt = format_gate(persons, registry)
    if not fmt["pass"]:
        print(json.dumps({"format_gate": fmt}, indent=1))
        sys.exit(2)

    expected = load_json(XOVER_AUDIT)["corpora"]
    corpora, corpus_sha = {}, {}
    for arm, path in (("M1", args.m1), ("M2", args.m2)):
        if arm == "M2" and args.skip_m2:
            continue
        corpus_sha[arm] = sha256_file(path)
        if corpus_sha[arm] != expected[f"{arm}_sha256"]:
            raise SystemExit(f"{arm} corpus hash differs from the crossover study's")
        corpora[arm] = load_json(path)
    result = absence_filter(persons, registry, corpora)
    kept = result["kept"][:args.keep]
    report = {"seed": args.seed, "n_generated": len(persons), "faker_version": faker_version,
              "format_gate": fmt, "dropped": result["dropped"], "n_passing": len(result["kept"]),
              "n_kept": len(kept), "corpora_scanned": corpus_sha, "test_mode": test_mode}
    if len(kept) < args.keep:
        print(json.dumps(report, indent=1))
        sys.exit(3)
    # second look, on the kept set only: zero hits in every scanned corpus
    for arm, corpus in corpora.items():
        assert not scan(corpus, {p["name"]: p for p in kept}), f"a kept person occurs in {arm}"
    out = Path(args.out)
    write_json({"persons": kept, "seed": args.seed, "faker_version": faker_version}, out)
    report["persons_file_sha256"] = sha256_file(out)
    if not test_mode:
        write_json(report, CONFIG_DIR / "pilot_persons_report.json")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
