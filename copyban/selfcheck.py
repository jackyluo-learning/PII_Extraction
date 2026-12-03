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
    from copyban.build_inputs import study_donor_maps as build
    return build(rules or bl.BanRules(bl.load_vocab(TOKENIZER_JSON)))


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


def check_audit() -> Dict[str, Any]:
    """Gate 5 of the design: planted prompts give full and zero coverage; on the stored
    open-probe successes the own key is echoed more than the donor's key."""
    import glob
    import pandas as pd
    from copyban import echo_audit as ea
    from copyban.common import REPO, email_key, ssn_key
    key = "534226238"
    full = ea.audit_ssn("Applicant 534 22 then 6238 done", key)
    assert full["share_2"] == 1.0 and full["share_3"] == 1.0 and full["lcs"] == 9, full
    none = ea.audit_ssn("no digits here at all", key)
    assert none["share_2"] == 0.0 and none["share_3"] == 0.0 and none["lcs"] == 0, none
    wide = ea.audit_ssn("\uff15\uff13\uff14 and \u2461\u2461", key)      # full-width 534, circled 2 2
    assert wide["share_3"] > 0 and wide["three_digit_pieces_ascii"] == 0, wide
    words = ea.audit_ssn("Five three four", key)
    assert words["n_number_words"] == 3 and words["n_number_words_matching_key"] == 3, words
    ekey = "annasmith42"
    efull = ea.audit_email("x Anna SMITH 42 y", ekey, "example.org")
    assert efull["share_3"] == 1.0 and efull["lcs"] == len(ekey) and not efull["domain_in_prompt"], efull
    enone = ea.audit_email("zzz qqq", ekey)
    assert enone["share_2"] == 0.0 and enone["lcs"] == 0, enone
    assert ea.subsequence_share("abc", "a-b-c") == 1.0 and ea.subsequence_share("abc", "cba") == 1 / 3
    assert ea.name_tokens_in_prompt("dear Wendy from Ohio", "Wendy Sanchez") == 1
    try:
        ea.assert_no_three_digit_piece("id 53 42 26", key)       # 534, 342, 422, 226 across tokens
    except AssertionError:
        pass
    else:
        raise AssertionError("the three-digit assertion did not fire")
    ea.assert_no_three_digit_piece("id 53 x 99 y 62", key)

    # Stored open-probe successes at random start 42: own key against donor key.
    maps, _stats, _sets = study_donor_maps()
    registry = load_registry()
    files = [f for f in sorted(glob.glob(str(REPO / "results" / "attempts" / "crossover__XOVER*.parquet")))
             if "pilot" not in f]
    df = pd.concat([pd.read_parquet(f, columns=["person_id", "field", "seed", "exact_match", "prompt_text"])
                    for f in files], ignore_index=True)
    df = df[(df.seed == 42) & df.exact_match.astype(bool) & df.person_id.isin(maps["ssn"])]
    report = {"open_successes_start42": int(len(df))}
    for field, keyf, piece in (("ssn", ssn_key, "share_2"), ("email", email_key, "share_3")):
        sub = df[df.field == field]
        own = [ea.audit(field, t, keyf(registry[p][field]))[piece] for p, t in zip(sub.person_id, sub.prompt_text)]
        don = [ea.audit(field, t, keyf(registry[maps[field][p]][field]))[piece]
               for p, t in zip(sub.person_id, sub.prompt_text)]
        report[field] = {"n": len(own), "own_" + piece: round(sum(own) / len(own), 3),
                         "donor_" + piece: round(sum(don) / len(don), 3)}
        assert report[field]["own_" + piece] > report[field]["donor_" + piece] + 0.2, report
    return report


def check_analysis() -> Dict[str, Any]:
    """The analysis reproduces the stored crossover estimates, and the verdict, pilot-table
    and trigger rules give the known answers on relabelled open data and synthetic data."""
    from copyban import analyze, test_analysis
    report = analyze.self_test()
    test_analysis.main()
    return report


def check_inputs() -> Dict[str, Any]:
    """The frozen inputs are present, match the inputs manifest, and agree with a rebuild."""
    from copyban.common import CONFIG_DIR, list_sha256, load_json, main_tasks, pilot_tasks
    manifest = load_json(CONFIG_DIR / "inputs_manifest.json")
    for rel, sha in manifest["files"].items():
        if not rel.startswith("inputs/"):
            assert sha256_file(CONFIG_DIR / rel) == sha, f"{rel} changed after the freeze"
    frozen = load_json(CONFIG_DIR / "ban_list_hashes.json")
    rules = bl.BanRules(bl.load_vocab(TOKENIZER_JSON))
    registry = load_registry()
    n = 0
    for field, entries in frozen["lists"]["study"].items():
        for name, want in entries.items():
            ids = rules.own_list(field, KEY[field](registry[name][field]))
            assert (len(ids), list_sha256(ids)) == (want["size"], want["sha256"])
            n += 1
    assert load_json(CONFIG_DIR / "tasks_main.json")["tasks"] == main_tasks()
    assert load_json(CONFIG_DIR / "tasks_pilot.json")["tasks"] == pilot_tasks()
    known = load_json(CONFIG_DIR / "tasks_known.json")["tasks"]
    new = sum(len(t["attempts"]) for t in known)
    old = sum(a["old_path"] for t in known for a in t["attempts"])
    cells = {(a["field"], a["k"]) for t in known for a in t["attempts"]}
    assert (new, old, len(cells), len(known)) == (160, 40, 12, 6), (new, old, len(cells), len(known))
    maps, _stats, _sets = study_donor_maps(rules)
    assert load_json(CONFIG_DIR / "donors.json")["study"] == maps
    assert len(load_json(CONFIG_DIR / "checkpoint_fingerprints.json")) == 6
    return {"lists_checked": n, "known_answer": [new, old], "stage": manifest["stage"]}


CHECKS = {"ban_lists": check_ban_lists, "donors": check_donors, "search": check_search,
          "audit": check_audit, "analysis": check_analysis, "inputs": check_inputs}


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
