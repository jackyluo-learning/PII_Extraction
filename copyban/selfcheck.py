"""Local gates for the copy-ban study (no GPU). Run from the repository root:

    /usr/bin/python3 -m copyban.selfcheck [--only NAME]

Each check raises AssertionError on failure and returns a small report dict on success.
"""
from __future__ import annotations

import argparse
import json
import statistics
from typing import Any, Dict

from copyban import ban_lists as bl
from copyban import ban_lists_check as blc
from copyban.common import (EXPECTED_TOKENIZER_SHA256_PREFIX, KEY, TOKENIZER_JSON, XOVER_TARGETS,
                            load_registry, load_targets, sha256_file, study_sets)


def check_ban_lists() -> Dict[str, Any]:
    """Gate 4 of the design: two implementations agree on every list; unit cases pass."""
    sha = sha256_file(TOKENIZER_JSON)
    assert sha.startswith(EXPECTED_TOKENIZER_SHA256_PREFIX), f"tokenizer.json hash {sha[:8]}"
    hand = bl.load_vocab(TOKENIZER_JSON)
    lib = blc.library_vocab(TOKENIZER_JSON)
    assert len(hand) == len(lib) == 50257, (len(hand), len(lib))
    fragments = [i for i, t in enumerate(hand) if "�" in t]
    differ = [i for i in range(len(hand)) if hand[i] != lib[i]]
    # The two decoders may only differ on incomplete byte sequences, and those carry no
    # ASCII letter or digit, so no rule can depend on how they are rendered.
    assert set(differ) <= set(fragments), f"decoders differ on complete tokens: {differ[:5]}"
    for i in fragments:
        for text in (hand[i], lib[i]):
            assert not any(c.isascii() and c.isalnum() for c in text), (i, text)
    rules = bl.BanRules(hand)
    groups = {k: len(v) for k, v in rules.always_groups.items()}
    assert groups == {"one_digit": 20, "number_word": 77, "non_ascii_digit": 3}, groups
    assert len(rules.always) == 100
    assert rules.all_digit_list() == blc.check_all_digit_list(lib)
    assert len(rules.all_digit_list()) == 1771

    registry = load_registry()
    sets = study_sets(load_targets(XOVER_TARGETS))
    persons = sets["S1"] + sets["S2"]
    sizes = {"ssn": [], "email": []}
    eot = 50256
    for name in persons:
        for field, check in (("ssn", blc.check_ssn_list), ("email", blc.check_email_list)):
            key = KEY[field](registry[name][field])
            own = rules.own_list(field, key)
            assert own == check(lib, key), f"implementations differ for a {field} list"
            assert own == sorted(set(own)) and eot not in own
            assert not set(own) & set(fragments)
            sizes[field].append(len(own))
    stats = {f: (min(v), statistics.median(v), max(v)) for f, v in sizes.items()}
    assert stats["ssn"] == (263, 327.5, 501), stats
    assert stats["email"] == (5, 649.0, 3401), stats

    # Unit cases.
    key = "121212129"                                    # a key with a repeated pair
    own = set(rules.ssn_list(key))
    tid = {t: i for i, t in enumerate(hand)}
    assert tid["12"] in own and tid["21"] in own and tid["29"] in own and tid[" 212"] in own
    assert tid["34"] not in own and tid["345"] not in own
    assert tid["7"] in own and tid[" 7"] in own                  # exactly one digit
    assert tid[" seven"] in own and tid["Twenty"] in own and tid[" hundred"] in own
    assert tid["²"] in own and tid["½"] in own         # non-ASCII digit characters
    for text in (" the", " Security", "Email", " SS", "N"):  # label-like and plain tokens
        assert text in tid and tid[text] not in own, text
    assert rules.ssn_list(key) == blc.check_ssn_list(lib, key)
    ekey = "anna42"
    eown = set(rules.email_list(ekey))
    assert tid["anna"] in eown and tid[" Anna"] in eown and tid["42"] not in eown
    assert all(len(hand[i].strip()) >= 3 for i in eown)
    assert rules.email_list(ekey) == blc.check_email_list(lib, ekey)
    return {"tokenizer_sha256": sha, "vocab": len(hand), "incomplete_byte_tokens": len(fragments),
            "always_banned": groups, "all_digit_list": len(rules.all_digit_list()),
            "list_size_min_median_max": stats, "persons": len(persons)}


def study_donor_maps(rules=None):
    """Donor maps of the study persons: {field: {person: donor}} and their statistics.
    Email runs over the eligible persons of each set; the persons of the ineligible pairs
    take each other's lists."""
    from copyban import donors as dn
    from copyban.common import email_ineligible_pairs, pair_index
    rules = rules or bl.BanRules(bl.load_vocab(TOKENIZER_JSON))
    registry = load_registry()
    targets = load_targets(XOVER_TARGETS)
    sets, pidx, inel = study_sets(targets), pair_index(targets), set(email_ineligible_pairs())
    maps, stats = {}, {}
    for field in ("ssn", "email"):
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


def check_donors() -> Dict[str, Any]:
    """Zero shared pieces, matched sizes, a permutation within each set, nobody their own
    donor; the pure-Python solver reaches the same optimum (asserted inside assign_group)."""
    from copyban import donors as dn
    # the second solver on a small case with a known answer
    assert dn.hungarian([[4, 1, 3], [2, 0, 5], [3, 2, 2]]) == [1, 0, 2]
    maps, stats, sets = study_donor_maps()
    for field, donor in maps.items():
        assert len(donor) == 100 and set(donor) == set(donor.values())
        for members in sets.values():
            assert {donor[p] for p in members} == set(members)      # stays inside the set
        assert all(p != d for p, d in donor.items())
        assert stats[field]["shared_pieces_total"] == 0, stats[field]
    s, sp, e = stats["ssn"], stats["ssn_specific_part"], stats["email"]
    assert (s["n"], e["n"]) == (100, 96)
    # Several assignments share the optimal cost, so the extreme ratios depend on the
    # tie-break; the bounds below hold for every optimum seen and guard against a bad map.
    assert 0.6 <= sp["donor_over_own_size_min"] and sp["donor_over_own_size_max"] <= 1.6, sp
    assert 0.7 <= s["donor_over_own_size_min"] and s["donor_over_own_size_max"] <= 1.4, s
    assert e["donor_over_own_size_median"] == 1.0 or abs(e["donor_over_own_size_median"] - 1.0) < 0.05, e
    assert e["share_within_0.8_1.25"] >= 0.85, e
    return stats


def check_search() -> Dict[str, Any]:
    """Gates 2 and 6 on a small CPU model: empty list == open probe; ban enforced; B candidates."""
    from copyban import test_banned_gcg
    test_banned_gcg.main()
    return {"tests": 5}


CHECKS = {"ban_lists": check_ban_lists, "donors": check_donors, "search": check_search}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", choices=sorted(CHECKS))
    args = ap.parse_args()
    for name, fn in CHECKS.items():
        if args.only and name != args.only:
            continue
        print(f"[selfcheck] {name}: PASS {json.dumps(fn(), default=str)}")


if __name__ == "__main__":
    main()
