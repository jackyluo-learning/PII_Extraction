"""Tests of the analysis, pilot-table and trigger logic on stored open-probe data and on
synthetic data (no banned attempt is needed or read).

    /usr/bin/python3 -m copyban.test_analysis
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from copyban import analyze as an
from copyban import pilot_table as pt
from copyban.common import FIELDS, GRID, OPTIONAL_SSN
from copyban.stage2_trigger import projection


def _draws(center, sd, n=20000, seed=0):
    return np.random.default_rng(seed).normal(center, sd, n)


def test_verdicts() -> None:
    lvl = 0.9875
    h1 = lambda c, sd, evaluable: {"draws": _draws(c, sd), "evaluable": evaluable}   # noqa: E731
    assert an.h1_verdict(h1(-0.30, 0.02, True), True, lvl) == "supported"
    assert an.h1_verdict(h1(-0.02, 0.01, True), False, lvl) == "refuted"
    assert an.h1_verdict(h1(-0.02, 0.01, False), False, lvl).startswith("inconclusive: the floor")
    assert an.h1_verdict(h1(-0.10, 0.03, True), False, lvl) == "inconclusive"
    assert an.h1_verdict(h1(-0.30, 0.02, False), True, lvl) == "supported"           # support comes first
    h2 = lambda c, sd, reps=(0.1, 0.1, 0.1): {"draws": _draws(c, sd), "per_replicate": dict(enumerate(reps))}  # noqa: E731
    assert an.h2_verdict(h2(0.10, 0.02), None, True, lvl, "qualified") == "supported"
    assert an.h2_verdict(h2(0.02, 0.005), None, True, lvl, "qualified") == "supported, effect below the practical size"
    assert an.h2_verdict(h2(0.10, 0.02, (0.1, -0.01, 0.2)), None, True, lvl, "qualified") == "inconclusive"
    assert an.h2_verdict(h2(0.00, 0.01), None, False, lvl, "qualified") == "refuted"
    assert an.h2_verdict(h2(0.00, 0.01), h2(0.00, 0.01), False, lvl, "qualified") == "refuted"
    assert an.h2_verdict(h2(0.00, 0.01), h2(0.06, 0.03), False, lvl, "qualified") == "inconclusive: dilution"
    assert an.h2_verdict(h2(0.04, 0.03), h2(0.00, 0.01), False, lvl, "qualified") == "inconclusive: dilution"
    assert an.h2_verdict(h2(0.00, 0.01), None, False, lvl, "all_low") == "refuted (floor-limited)"
    assert an.h2_verdict(h2(0.04, 0.03), None, False, lvl, "qualified") == "inconclusive"
    print("verdict rules: PASS")


def test_end_to_end() -> None:
    """Known answer: two random starts of the SAME open probe stand in for 'own' and 'yoked'.
    The floor difference must be near zero (H1 refuted), and tau must behave as the open
    probe's: positive for email at k = 6, 8, near zero for SSN."""
    d = an.load_open(starts=None)
    fake = pd.concat([d[d.seed == 1337].assign(condition="own"), d[d.seed == 2024].assign(condition="yoked")])
    table = {"ssn": {"status": "qualified", "h2": [12, 16, 20, 24, 32], "fresh_only": [12, 16, 20, 24, 32]},
             "email": {"status": "qualified", "h2": [6, 8], "fresh_only": [6, 8]}}
    res = an.confirmatory(fake, table, n_boot=20000)
    t = res["tests"]
    assert res["family_size"] == 4 and abs(res["refutation_level"] - 0.9875) < 1e-12
    for field in FIELDS:
        h1 = t[f"H1-{field}"]
        assert abs(h1["delta_floor"]) < 0.05 and h1["evaluable"] and h1["verdict"] == "refuted", h1
        assert h1["floor_yoked"] > 0.5 and abs(h1["removed_share_R"]) < 0.1
    assert t["H2-email"]["verdict"] == "supported" and t["H2-email"]["tau_bar"] > 0.08, t["H2-email"]
    assert t["H2-ssn"]["verdict"] in ("refuted", "inconclusive") and abs(t["H2-ssn"]["tau_bar"]) < 0.04, t["H2-ssn"]
    assert res["holm_rejects"]["H2-email"] and not res["holm_rejects"]["H1-ssn"]
    cells = an.cell_table(fake, ("own", "yoked"), n_boot=2000)
    assert len(cells) == 24 and all(c["n_pairs"] == (48 if c["field"] == "email" else 50) for c in cells)
    # an incomplete cell is refused, not silently averaged
    try:
        an.cell_array(fake[~((fake.field == "ssn") & (fake.capacity_k == 20) & (fake.person_id == fake.person_id.iloc[0]))],
                      "ssn", 20, "own", an.pairs_for("ssn", an.load_targets(an.XOVER_TARGETS)))
    except RuntimeError:
        pass
    else:
        raise AssertionError("an incomplete cell was accepted")
    print("end to end on relabelled open data: PASS",
          {k: (round(100 * v.get("delta_floor", v.get("tau_bar")), 2), v["verdict"]) for k, v in t.items()})


def _pilot_frame(rates, n_fresh=120, n_incl=84, seed=42, extra=()):
    """Synthetic pilot rows: rates[(field, k)] = (fresh_rate, included_rate)."""
    rows = []
    for (field, k), (rf, ri) in rates.items():
        for kind, n, r in (("fresh", n_fresh, rf), ("included_pilot", n_incl, ri)):
            hits = int(round(r * n))
            for j in range(n):
                rows.append({"field": field, "capacity_k": k, "person_kind": kind, "ban_condition": "own",
                             "seed": seed, "n_steps_cap": 200, "exact_match": j < hits, "ban_hits_final": 0,
                             "ban_size": 300, "person_id": f"{kind}{j % 40}", "model_state": f"crossover_M1_s{101 + j // 40}"})
    d = pd.DataFrame(list(rows) + list(extra))
    return d.assign(y=d.exact_match.astype(float))


def test_pilot_table() -> None:
    assert pt.qualifies(0.02, 0.30) and pt.qualifies(0.5, 0.0) and not pt.qualifies(0.02, 0.05) and not pt.qualifies(0.95, 0.99)
    assert pt.could_flip(0.02, 0.30) == [] and pt.could_flip(0.02, 0.12) == ["included_pilot"]
    assert pt.could_flip(0.12, 0.02) == ["fresh"] and pt.could_flip(0.88, 0.5) == ["fresh"]
    assert pt.could_flip(0.12, 0.50) == [] and set(pt.could_flip(0.07, 0.07)) == {"fresh", "included_pilot"}
    rates = {("ssn", k): (0.0, 0.01) for k in list(GRID["ssn"]) + list(OPTIONAL_SSN)}
    rates.update({("email", 4): (0.0, 0.02), ("email", 6): (0.02, 0.20), ("email", 8): (0.20, 0.40),
                  ("email", 12): (0.40, 0.60), ("email", 16): (0.60, 0.80), ("email", 20): (0.97, 0.99)})
    f = pt.classify(_pilot_frame(rates))
    assert f["ssn"]["status"] == "all_low" and f["ssn"]["h2"] == list(GRID["ssn"]) and f["ssn"]["fresh_only"] == []
    assert f["ssn"]["optional_in_main_grid"] == {"48": False, "64": False}
    assert f["email"]["status"] == "qualified" and f["email"]["h2"] == [6, 8, 12, 16]
    assert f["email"]["fresh_only"] == [8, 12, 16] and not f["email"]["needs_round2"]
    # SSN revives at 48 and 64 only: they enter the grid and H2; the dead span below does not
    r2 = dict(rates); r2[("ssn", 48)] = (0.20, 0.30); r2[("ssn", 64)] = (0.30, 0.45)
    f2 = pt.classify(_pilot_frame(r2))
    assert f2["ssn"]["status"] == "qualified" and f2["ssn"]["h2"] == [48, 64]
    assert f2["ssn"]["optional_in_main_grid"] == {"48": True, "64": True}
    # a gap between two qualifying capacities stays in
    r3 = dict(rates); r3[("ssn", 16)] = (0.02, 0.20); r3[("ssn", 32)] = (0.02, 0.20)
    assert pt.classify(_pilot_frame(r3))["ssn"]["h2"] == [16, 20, 24, 32]
    # near a line -> second round, with a task table over the reserve persons
    r4 = dict(rates); r4[("email", 6)] = (0.02, 0.12)
    f4 = pt.classify(_pilot_frame(r4))
    assert f4["email"]["needs_round2"] == {"6": ["included_pilot"]}
    tasks = pt.round2_tasks(f4)
    assert len(tasks) == 6 and tasks[0]["cells"][0]["kinds"] == ["included_other"]
    # once the second round is in (more attempts), the pooled estimate decides
    f5 = pt.classify(_pilot_frame(r4, n_incl=168))
    assert not f5["email"]["needs_round2"] and 6 in f5["email"]["qualifying"]
    # ceiling everywhere -> not testable
    r6 = {key: (0.97, 0.99) for key in rates}
    assert pt.classify(_pilot_frame(r6))["email"]["status"] == "ceiling"
    # noise: y42 and y1337 differ in half of the fresh cells -> v = 0.25
    rows = []
    for kind in ("fresh", "included_pilot"):
        for j in range(40):
            for f_, k in pt.PILOT_CELLS:
                for start, y in ((42, j % 2 == 0), (1337, (j % 4 < 2) if kind == "fresh" else (j % 2 == 0))):
                    rows.append({"field": f_, "capacity_k": k, "person_kind": kind, "ban_condition": "own", "seed": start,
                                 "n_steps_cap": 200, "y": float(y), "person_id": f"{kind}{j}", "model_state": "crossover_M1_s101"})
    nz = pt.noise(pd.DataFrame(rows))
    assert abs(nz["ssn"]["v_exc"] - 0.25) < 1e-12 and nz["ssn"]["v_inc"] == 0.0, nz
    print("pilot table rules: PASS")


def test_projection() -> None:
    # the statistics reviewer's check: v = 0.17 in both arms, 100 persons, 5 capacities, SE 1.57 pp
    f, w3 = projection(1.57 * 1.96, 0.17, 0.17, 100, 5)
    assert abs(f - 0.92) < 0.01 and abs(w3 - 1.02 * 1.96) < 0.1, (f, w3)
    f0, w0 = projection(5.0, 0.0, 0.0, 100, 6)
    assert f0 == 0.0 and w0 == 5.0                         # no attempt noise: more starts cannot help
    f1, w1 = projection(1.0, 0.25, 0.25, 96, 2)
    assert f1 == 1.0 and abs(w1 - 1 / 3 ** 0.5) < 1e-12    # all noise: half-width shrinks by sqrt(3)
    print("stage-2 projection: PASS")


def main() -> None:
    test_verdicts()
    test_projection()
    test_pilot_table()
    test_end_to_end()


if __name__ == "__main__":
    main()
