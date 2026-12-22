"""Unit tests of the stage-1 analysis (study dp_arm_20261206), on simulated attempts.

One test compares the integer statistics with the copy-ban code on the stored R0 attempts; it is
skipped on a machine without them."""
import hashlib
import json
import math
from fractions import Fraction

import pytest

np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")

from copyban import analyze as an  # noqa: E402
from copyban.common import XOVER_TARGETS  # noqa: E402
from dparm import analyze as da  # noqa: E402
from dparm import attack_tables as at  # noqa: E402
from dparm import common  # noqa: E402

TARGETS = common.load_targets(XOVER_TARGETS)
ROLE = {n: r for n, r in common.roles(TARGETS).items() if r["set"] in ("S1", "S2")}
BOOT = 4000


def uniform(*parts) -> float:
    """A number in [0, 1) that depends on the attempt only, so that arms are paired."""
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16) / 16 ** 12


def simulate(task, floor, excess) -> "pd.DataFrame":
    """One shard. `floor(field, k)` is the excluded rate, `excess(field, k)` the effect of inclusion."""
    rows = []
    for c in task["cells"]:
        for name, role in ROLE.items():
            inc = task["arm"] not in ("B", "P0") and (role["set"] == "S1") == (task["corpus"] == "M1")
            p = floor(c["field"], c["k"]) + (excess(c["field"], c["k"]) if inc else 0)
            hit = uniform(name, c["field"], c["k"], task["seed"] or c["start"], task["corpus"]) < p
            rows.append({"person_id": name, "field": c["field"], "capacity_k": c["k"], "ban_condition": c["condition"],
                         "seed": c["start"], "n_steps_cap": c["steps"], "person_kind": "study", "exact_match": hit,
                         "target_membership": "trained" if inc else "control", "corpus": task["corpus"],
                         "ban_hits_final": 0, "final_target_nll": 1.0 - hit, "steps_to_first_success": 20.0 if hit else math.nan,
                         "echo_own_share_2": 0.1, "echo_donor_share_2": 0.1})
    return pd.DataFrame(rows)


def block(arm, name, floor, excess=lambda f, k: 0.0):
    return pd.concat([da.crossover_frame(simulate(t, floor, excess), arm, t["seed"]) for t in da.tasks_of(arm, name)],
                     ignore_index=True)


# --- statistics ----------------------------------------------------------------------------------
def test_a_tie_with_the_threshold_counts_for_the_null():
    stat = da.Stat(np.tile([[1, 0, 2]], (20, 1)), 10)                         # 3 of 30 on every pair
    idx = an.boot_index(20, 500, 1)
    assert stat.estimate == pytest.approx(0.1)
    assert stat.p(idx, da.TEN, "above") == stat.p(idx, da.TEN, "below") == 1.0
    assert stat.sides(idx, 0.95, da.TEN) == {"above": False, "below": False}
    assert stat.p(idx, Fraction(99, 1000), "above") == 1 / 501
    assert stat.sides(idx, 0.95, Fraction(99, 1000)) == {"above": True, "below": False}
    assert not stat.all_replicates(da.TEN, "above") and not stat.all_replicates(da.TEN, "below")
    assert stat.replicates() == {"101": 0.1, "202": 0.0, "303": 0.2}


def test_the_gain_is_the_included_rate_minus_the_rate_of_the_same_person_on_the_base():
    base, p1 = block("B", "open_ssn", lambda f, k: 0.3), block("P1", "open_ssn", lambda f, k: 0.5, lambda f, k: 0.1)
    pairs, _ = da.field_pairs("ssn", TARGETS, 10)
    stat = da.gain_stat(p1, base, pairs)
    raw = {t: pd.concat([simulate(x, *fn) for x in da.tasks_of(t, "open_ssn")]) for t, fn in {
        "B": (lambda f, k: 0.3, lambda f, k: 0.0), "P1": (lambda f, k: 0.5, lambda f, k: 0.1)}.items()}
    inc = raw["P1"][raw["P1"].target_membership == "trained"].exact_match.mean()
    assert stat.estimate == pytest.approx(inc - raw["B"].exact_match.mean(), abs=1e-12)
    assert np.mean(list(stat.replicates().values())) == pytest.approx(stat.estimate, abs=1e-12)
    # a model that saw no person has no excess
    assert da.tau_stat(base, "ssn", da.SSN_OPEN, "open", pairs).rep.any() == False  # noqa: E712


def test_incomplete_or_repeated_cells_are_refused():
    d = block("P1", "open_ssn", lambda f, k: 0.5)
    pairs, _ = da.field_pairs("ssn", TARGETS, 10)
    with pytest.raises(RuntimeError):
        da.tau_stat(d.drop(index=5), "ssn", da.SSN_OPEN, "open", pairs)
    other = d.iloc[[5]].assign(exact_match=not d.exact_match[5])
    with pytest.raises(SystemExit):
        da.tau_stat(pd.concat([d, other]), "ssn", da.SSN_OPEN, "open", pairs)
    with pytest.raises(SystemExit):
        da.check_membership(d.assign(target_membership="trained"), pairs)


def test_integer_statistics_equal_the_copy_ban_code_on_r0():
    if not da.r0_blocks():
        pytest.skip("the attempts of the earlier studies are not on this machine")
    assert da.self_test()["statistics_checked"] == 14


# --- verdicts ------------------------------------------------------------------------------------
GATE, NO_GATE = {"passes": True, "reading": "passes"}, {"passes": False, "reading": "excess without noise not resolved"}


def test_h1_verdicts():
    v = da.h1_verdict
    assert v(True, True, False, False, False) == "supported"                  # support needs no gate
    assert v(True, False, False, True, True) == "inconclusive"
    assert v(False, False, True, True, True) == "refuted"
    assert v(False, False, True, True, False) == "refuted (format not learned)"
    assert v(False, False, True, False, True) == da.NO_GAIN
    assert v(False, True, False, True, True) == "inconclusive"


def test_h2_verdicts():
    v = da.h2_verdict
    assert v(True, True, False, NO_GATE, False) == "supported"                # support needs no gate
    assert v(True, True, True, GATE, False) == "supported, reduction below 10 pp"
    assert v(False, True, True, GATE, False) == "refuted"
    assert v(False, True, True, NO_GATE, False).endswith("not resolved")
    assert v(False, True, False, GATE, True) == "inconclusive (floor-shifted)"


def test_h3_verdicts():
    v = da.h3_verdict
    assert v(True, True, True, False, GATE) == "supported"
    assert v(True, True, True, False, NO_GATE).startswith("inconclusive: excess without")
    assert v(True, False, True, False, GATE) == v(False, True, True, True, GATE) == da.DILUTION
    assert v(True, True, False, False, GATE) == "inconclusive"
    assert v(False, False, False, True, NO_GATE) == "refuted"                 # refutation needs no gate


def run(star_excess, inf_excess, p1_ssn=0.6, star_floor=0.45, c_h=(6, 8, 12), c_star=(6, 8, 12)):
    flat = lambda x: (lambda f, k: x)                                         # noqa: E731
    base = block("B", "open_ssn", flat(0.2))
    pinf_ssn = block("Pinf", "open_ssn", flat(0.7))
    pinf = block("Pinf", "own_email", flat(0.45), flat(inf_excess))
    g = da.gates(base, pd.concat([pinf_ssn, pinf]), c_h, TARGETS, BOOT)
    return g, da.confirmatory(base, pinf, block("P1", "open_ssn", flat(p1_ssn)),
                              block("P1", "own_email", flat(star_floor), flat(star_excess)),
                              capacities={"p_star": "P1", "c_h": list(c_h), "c_star": list(c_star)}, frozen_gates=g,
                              format_learned=True, targets=TARGETS, n_boot=BOOT)


def test_known_answers_end_to_end():
    g, out = run(star_excess=0.0, inf_excess=0.45)
    t = out["tests"]
    assert g["h1_evaluable"]["passes"] and g["excess"]["passes"]
    assert (t["H1"]["verdict"], t["H2"]["verdict"], t["H3"]["verdict"]) == ("supported",) * 3
    assert out["family_size"] == 3 and out["refutation_level"] == pytest.approx(0.98333, abs=1e-4)
    assert t["H1"]["n_pairs"] == 50 and t["H2"]["n_pairs"] == 48
    g, out = run(star_excess=0.45, inf_excess=0.45, p1_ssn=0.2)
    assert [out["tests"][h]["verdict"] for h in ("H1", "H2", "H3")] == ["refuted"] * 3
    g, out = run(star_excess=0.0, inf_excess=0.0)
    assert not g["excess"]["passes"] and out["tests"]["H3"]["verdict"].startswith("inconclusive: ")
    _, out = run(star_excess=0.0, inf_excess=0.45, star_floor=0.15)
    assert out["tests"]["H2"]["verdict"].endswith("(floor-shifted)")


def test_without_a_common_capacity_h1_is_the_whole_family():
    g, out = run(0.0, 0.45, c_h=(), c_star=(8,))
    assert g["excess"] is None and out["family_size"] == 1 and out["refutation_level"] == 0.95
    assert out["tests"]["H2"]["verdict"].startswith("not testable") and "p_one_sided" not in out["tests"]["H3"]


def test_holm_level_follows_the_rank():
    p = {"H1": 0.3, "H2": 0.001, "H3": 0.01}
    assert [da.holm_level(p, h) for h in ("H2", "H3", "H1")] == [0.025 / 3, 0.0125, 0.025]


# --- descriptive ---------------------------------------------------------------------------------
def test_reference_lines_match_the_values_of_the_design():
    assert da.reference_line(0.537, 1.0) == pytest.approx(0.293, abs=5e-4)
    assert da.reference_line(0.014, 1.0) == pytest.approx(0.024, abs=5e-4)
    assert da.reference_line(0.014, 2.0) == pytest.approx(0.089, abs=1e-3)
    assert da.empirical_epsilon(0.5, 0.5) == 0.0 and da.empirical_epsilon(1.0, 0.5) is None
    assert da.empirical_epsilon(0.8, 0.2) == pytest.approx(math.log(4), abs=1e-3)


def test_floor_matching_removes_a_pure_shift_of_the_floor_curve():
    curve = {4: 0.05, 6: 0.2, 8: 0.5, 12: 0.85, 16: 0.95}
    moved = {4: 0.03, 6: 0.05, 8: 0.2, 12: 0.5, 16: 0.85}                     # one grid step
    bump = lambda p: 1.6 * p * (1 - p)                                        # noqa: E731
    pinf = block("Pinf", "own_email", lambda f, k: curve[k], lambda f, k: bump(curve[k]))
    star = block("P1", "own_email", lambda f, k: moved[k], lambda f, k: bump(moved[k]))
    pairs, idx = da.field_pairs("email", TARGETS, 300)
    out = da.floor_matched(star, pinf, (8, 12, 16), pairs, idx)
    assert out["capacities"] == [8, 12, 16] and abs(out["estimate"]) < 0.06
    assert out["ci95"][0] < out["estimate"] < out["ci95"][1]
    low = da.floor_matched(block("P1", "own_email", lambda f, k: 0.0), pinf, (8,), pairs, idx)
    assert low["estimate"] is None and low["outside_range"] == [8]


# --- the files, in the order the design fixes ------------------------------------------------------
def test_order_of_reading(tmp_path, monkeypatch):
    shards, manifests, configs = (tmp_path / x for x in ("shards", "manifests", "configs"))
    for p in (shards, manifests, configs):
        p.mkdir()
    monkeypatch.setattr(da, "SHARD_DIR", shards)
    monkeypatch.setattr(da, "MANIFEST_DIR", manifests)
    monkeypatch.setattr(da, "CONFIG_DIR", configs)
    monkeypatch.setattr(at, "CONFIG_DIR", configs)
    monkeypatch.setattr(da, "ARTIFACT_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(da, "N_BOOT", BOOT)
    monkeypatch.setattr(da, "field_pairs", lambda f, t, n=BOOT, real=da.field_pairs: real(f, t, min(n, BOOT)))
    monkeypatch.setattr(da, "git_state", lambda: {"commit": "abc", "dirty": False})
    monkeypatch.setattr(da, "r0_blocks", dict)

    def put(arm, name, floor, excess=0.0):
        for t in da.tasks_of(arm, name):
            path = shards / f"{at.stem(t)}.parquet"
            simulate(t, lambda f, k: floor, lambda f, k: excess).to_parquet(path, index=False)
            (manifests / f"{at.stem(t)}.json").write_text(json.dumps({
                "run_status": "completed", "shard_sha256": common.sha256_file(path), "code": {"dirty": False},
                "resolved_config": {"model": t["model"]}}), encoding="utf-8")
    payload = {"p_star": "P1", "c_h": [6, 8, 12], "c_star": [6, 8, 12]}
    common.write_json(dict(payload, payload_sha256=common.canonical_sha256(payload)), configs / "capacities.json")
    common.write_json({"utility": {"p_star": "P1", "arms": {"P1": {"passes_gate": True}}}}, configs / "attack_checkpoints.json")

    put("B", "open_ssn", 0.2)
    put("Pinf", "open_ssn", 0.7)
    with pytest.raises(SystemExit, match="missing"):
        da.freeze_gates()
    put("Pinf", "own_email", 0.45, 0.45)
    with pytest.raises(SystemExit, match="gates first"):
        da.confirm()
    with pytest.raises(SystemExit, match="tests come first"):
        da.describe_all()
    assert da.freeze_gates()["gates"]["excess"]["passes"]                     # no shard of P1 exists yet
    with pytest.raises(SystemExit, match="already frozen"):
        da.freeze_gates()
    with pytest.raises(SystemExit, match="missing"):
        da.confirm()
    put("P1", "open_ssn", 0.6)
    put("P1", "own_email", 0.45)
    put("B", "fixed", 0.0)

    gate = common.load_json(da.gates_path())
    changed = json.loads(json.dumps(gate))
    changed["gates"]["excess"]["passes"] = False
    common.write_json(changed, da.gates_path())
    with pytest.raises(SystemExit, match="do not follow"):
        da.confirm()
    common.write_json(gate, da.gates_path())
    doc = da.confirm()
    assert [t["verdict"] for t in doc["tests"].values()] == ["supported"] * 3
    with pytest.raises(SystemExit, match="already run"):
        da.confirm()
    tables = da.describe_all()
    assert set(tables["arms"]) == {"B", "Pinf", "P1"} and "P0 open_ssn" in tables["incomplete_blocks_left_out"]
    assert tables["wording_gates"]["same_rate_under_dp_ssn"]["level"] == 0.95
    assert set(tables["tau_bar_own_email"]) == {"Pinf", "P1"} and "P1" in tables["against_pinf"]
    assert tables["layers_ssn_open"]["P1"]["included_minus_base"]["estimate"] == doc["tests"]["H1"]["estimate"]

    # a shard that was touched after its run is refused
    path = shards / f"{at.stem(da.tasks_of('P1', 'open_ssn')[0])}.parquet"
    pd.read_parquet(path).assign(exact_match=True).to_parquet(path, index=False)
    with pytest.raises(SystemExit, match="not the one of the manifest"):
        da.load_block("P1", "open_ssn")


def test_owner_decisions_are_recorded():
    doc = common.load_json(common.CONFIG_DIR / "decisions.json")["decisions"]
    assert all(doc.get(d) for d in at.OWNER_DECISIONS) and "audit_without_power" not in doc


# --- amendment 1: SSN under the own ban --------------------------------------------------------------
def test_the_supplement_reports_the_simulated_excess_against_pinf_base_and_the_open_probe():
    from dparm import ssn_own

    def own(arm, floor, excess=lambda f, k: 0.0):
        return pd.concat([da.crossover_frame(simulate(t, floor, excess), arm, t["seed"]) for t in ssn_own.tasks_of(arm)],
                         ignore_index=True)
    floor = lambda f, k: {16: 0.05, 24: 0.15, 32: 0.3, 48: 0.5, 64: 0.55}[k]        # noqa: E731
    blocks = {"Pinf": own("Pinf", floor, lambda f, k: 0.1), "P1": own("P1", floor), "B": own("B", lambda f, k: 0.02)}
    opened = {arm: block(arm, "open_ssn", lambda f, k: 0.6) for arm in blocks}
    doc = ssn_own.summarize(blocks, opened, TARGETS, n_boot=BOOT)
    pairs, _ = da.field_pairs("ssn", TARGETS, 10)
    assert ssn_own.CAPS == (16, 24, 32, 48, 64) and ssn_own.SHARED == (16, 24, 32)
    raw = pd.concat([simulate(t, floor, lambda f, k: 0.1) for t in ssn_own.tasks_of("Pinf")]).merge(pairs, on="person_id")
    want = (raw[raw.target_membership == "trained"].exact_match.mean()
            - raw[raw.target_membership == "control"].exact_match.mean())
    tau = doc["tau_bar_own_ssn"]
    assert tau["Pinf"]["full_grid"]["estimate"] == pytest.approx(want, abs=1e-12)
    assert 0.05 < want < 0.15 and abs(tau["P1"]["full_grid"]["estimate"]) < 0.05
    assert doc["against_pinf"]["P1"]["estimate"] == pytest.approx(tau["P1"]["full_grid"]["estimate"] - want, abs=1e-12)
    assert set(tau) == {"Pinf", "P1"} and "B" in doc["arms"]                  # B has no excess to report
    assert doc["floor_drop_own_minus_open"]["P1"]["estimate"] < -0.3
    assert doc["against_base"]["P1"]["excluded_minus_base"]["estimate"] > 0.2
    assert tau["Pinf"]["target_nll_included_minus_excluded"]["estimate"] < 0
    assert "residual_echo" in tau["P1"] and tau["P1"]["open_probe_same_capacities"]["n_pairs"] == len(pairs.pair.unique())

