"""Unit tests of the attack tables, their gates and the attack runner (study dp_arm_20261206).

The runner tests use a small random GPT-2 with the real GPT-2 vocabulary; they are skipped where
no tokenizer.json of the study is found (COPYBAN_TOKENIZER_JSON names one).
"""
import json
import math
import os
import random
from collections import Counter
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("transformers")
pd = pytest.importorskip("pandas")

from dparm import attack_tables as at  # noqa: E402
from dparm import common  # noqa: E402


# --- the grid -----------------------------------------------------------------------------------
def test_the_main_table_is_the_grid_of_the_design():
    tables = at.build_tables()
    main = tables["main"]
    cells = Counter()
    for task in main:
        for c in task["cells"]:
            assert (c["kind"], c["steps"]) == ("study", 200)
            cells[task["arm"], c["field"], c["condition"], c["k"]] += 1
    grid = ([("email", "own", k) for k in (4, 6, 8, 12, 16)] + [("email", "open_empty", k) for k in (6, 8, 12)]
            + [("ssn", "open_empty", k) for k in (16, 24, 32)])
    for arm, times in (("Pinf", 6), ("P1", 6), ("P8", 6), ("B", 3)):
        assert {c[1:]: n for c, n in cells.items() if c[0] == arm} == {c: times for c in grid}
    assert {c[1:]: n for c, n in cells.items() if c[0] == "P0"} == {("ssn", "open_empty", k): 3 for k in (16, 24, 32)}
    # design.md: 6,600 attempts per arm, 3,300 for B, 900 for P0, at 100 persons per cell
    per_arm = {arm: 100 * sum(n for c, n in cells.items() if c[0] == arm) for arm in at.ATTACKED_ARMS}
    assert per_arm == {"B": 3300, "Pinf": 6600, "P1": 6600, "P8": 6600, "P0": 900}
    assert {c["start"] for t in main if t["arm"] == "B" for c in t["cells"]} == {42, 1337, 2024}
    assert {c["start"] for t in main if t["arm"] != "B" for c in t["cells"]} == {42}
    # the own ban never shares a shard with an open probe
    assert all(len({(c["condition"], c["field"], c["start"]) for c in t["cells"]}) == 1 for t in main)


def test_tables_have_indices_unique_stems_and_the_planned_order():
    tables = at.build_tables()
    assert {n: len(t) for n, t in tables.items()} == {"main": 66, "pilot": 9, "fixed": 22, "ssnown": 42}
    stems = [at.stem(t) for tasks in tables.values() for t in tasks]
    assert len(set(stems)) == len(stems)
    for name, tasks in tables.items():
        assert [t["index"] for t in tasks] == list(range(len(tasks))) and {t["table"] for t in tasks} == {name}
    blocks = [t["arm"] for t in tables["main"]]
    assert [(a, blocks.index(a), blocks.count(a)) for a in at.ATTACKED_ARMS] == [
        ("B", 0, 9), ("Pinf", 9, 18), ("P1", 27, 18), ("P8", 45, 18), ("P0", 63, 3)]
    assert all(t["corpus"] == "M1" and t["cells"][0]["kind"] == "fresh" for t in tables["pilot"])
    assert tables["main"][9]["model"] == "Pinf_M1_s101_r32_lr5e-05_f12700_main"
    assert tables["main"][63]["model"] == "P0_pub_s101_r32_lr5e-05_f12700_main"


def test_the_supplement_is_ssn_under_the_own_ban_and_leaves_the_main_table_alone():
    tables = at.build_tables()
    ssnown = tables["ssnown"]
    cells = Counter()
    for task in ssnown:
        assert len({(c["condition"], c["field"], c["start"]) for c in task["cells"]}) == 1
        for c in task["cells"]:
            assert (c["kind"], c["steps"], c["condition"], c["field"]) == ("study", 200, "own", "ssn")
            cells[task["arm"], c["k"], c["start"]] += 1
    for arm, starts, times in (("Pinf", (42,), 6), ("P1", (42,), 6), ("P8", (42,), 6), ("B", (42, 1337, 2024), 1)):
        assert {c[1:]: n for c, n in cells.items() if c[0] == arm} == {
            (k, s): times for k in (16, 24, 32, 48, 64) for s in starts}
    assert sum(100 * len(t["cells"]) for t in ssnown) == 10_500
    assert [t["arm"] for t in ssnown] == ["Pinf"] * 12 + ["P1"] * 12 + ["P8"] * 12 + ["B"] * 6
    assert [len(t["cells"]) for t in ssnown] == [3, 2] * 21                 # even index k 16 to 32, odd 48 and 64
    # the main table is the one the attacks ran on
    assert all(c["field"] == "email" or c["condition"] == "open_empty" for t in tables["main"] for c in t["cells"])


def test_tracked_tables_are_what_the_code_builds():
    for name, tasks in at.build_tables().items():
        assert common.load_json(at.table_path(name))["tasks"] == json.loads(json.dumps(tasks)), name


# --- checkpoints and the utility gate ------------------------------------------------------------
def entries(p1=3.2, p8=2.6, skip=(), **over):
    loss = {"P0": 4.9, "Pinf": 1.9, "P1": p1, "P8": p8}
    out = {}
    for arm in ("P0", "Pinf", "P1", "P8"):
        for m in at.arm_models(arm):
            if arm not in skip:
                out[m["model"]] = {"arm": arm, "corpus": m["corpus"], "seed": m["seed"], "format_loss": loss[arm]}
    for model, value in over.items():
        out[model]["format_loss"] = value
    return out


def test_utility_gate_and_the_hypothesis_arm():
    u = at.utility(entries(), 4.74)
    assert abs(u["arms"]["P1"]["mean"] - 1.7 / 3.0) < 1e-12 and u["p_star"] == "P1"
    assert len(u["arms"]["P1"]["retention"]) == 6
    weak = at.utility(entries(p1=3.8), 4.74)
    assert not weak["arms"]["P1"]["passes_gate"] and weak["p_star"] == "P8"
    assert at.utility(entries(p1=3.8, p8=3.9), 4.74)["p_star"] is None
    assert at.utility(entries(p1=3.8, skip=("P8",)), 4.74)["p_star"] is None
    # P1 is not there yet: nothing is decided, although P8 passes
    assert at.utility(entries(skip=("P1",)), 4.74)["p_star"] is None
    assert at.utility(entries(skip=("P0",)), 4.74)["arms"] == {}
    for value in (4.8, math.nan):
        with pytest.raises(SystemExit):
            at.utility(entries(**{"Pinf_M1_s101_r32_lr5e-05_f12700_main": value}), 4.74)


def manifest_of(arm, m, /, **cfg):
    config = {"stage": "main", "arm": arm, "corpus": m["corpus"], "seed": m["seed"], "regime": "r32",
              "suffix": "main", "run": {"lr": 5e-5, "max_steps": None}, "fillers": {"n": 12_700}}
    config.update(cfg)
    return {"tag": m["model"], "resolved_config": config, "config_sha256": "c" * 64, "checkpoint": {"sha256": "f"},
            "code": {"commit": "abc", "dirty": False},
            "evaluation": {"format": {"all": {"loss": 3.0}}, "public_sample": {"loss": 3.5}}}


def test_only_the_planned_training_run_is_frozen():
    m = at.arm_models("P1")[1]
    entry = at.checkpoint_entry(manifest_of("P1", m), "P1", m)
    assert (entry["corpus"], entry["seed"], entry["format_loss"]) == ("M2", 101, 3.0)
    for change in ({"stage": "stage0b"}, {"arm": "P8"}, {"corpus": "M1"}, {"suffix": "repro"},
                   {"fillers": {"n": 25_500}}, {"run": {"lr": 2e-4, "max_steps": None}}, {"audit": {}}):
        with pytest.raises(SystemExit):
            at.checkpoint_entry(manifest_of("P1", m, **change), "P1", m)


# --- capacity sets -------------------------------------------------------------------------------
def test_capacity_sets_take_both_ends_and_need_a_complete_pilot():
    pinf = {4: [11, 120], 6: [12, 120], 8: [60, 120], 12: [108, 120], 16: [109, 120]}
    p1 = {4: [12, 120], 6: [5, 120], 8: [50, 120], 12: [90, 120], 16: [120, 120]}
    out = at.capacity_sets({"Pinf": pinf, "P1": p1}, "P1")
    assert (out["c_h"], out["c_star"]) == ([8, 12], [4, 8, 12])
    with pytest.raises(SystemExit):
        at.capacity_sets({"Pinf": pinf, "P1": {**p1, 8: [50, 119]}}, "P1")


# --- release -------------------------------------------------------------------------------------
def test_tasks_are_released_only_when_every_gate_file_is_there(tmp_path, monkeypatch):
    monkeypatch.setattr(at, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(at, "audit_verdict_path", lambda: tmp_path / "verdict.json")
    tables = at.build_tables()
    first = {arm: next(t for t in tables["main"] if t["arm"] == arm) for arm in at.ATTACKED_ARMS}
    pilot = {t["arm"]: t for t in tables["pilot"]}

    def put(name, doc):
        (tmp_path / name).write_text(json.dumps(doc), encoding="utf-8")
    assert at.release_errors({"table": "known", "arm": "R0"}) == []
    assert all(at.release_errors(t) for t in (*first.values(), *pilot.values()))
    put("decisions.json", {"decisions": {d: "yes" for d in at.OWNER_DECISIONS[:-1]}})
    assert "18" in at.release_errors(first["B"])[0]
    put("decisions.json", {"decisions": {d: "yes" for d in at.OWNER_DECISIONS}})
    assert at.release_errors(first["B"]) == ["the capacity sets are not frozen"]
    models = {m["model"]: {} for arm in ("P0", "Pinf", "P1") for m in at.arm_models(arm)}
    put("attack_checkpoints.json", {"models": models, "utility": {"arms": {"P1": {"passes_gate": False}}}})
    assert at.release_errors(pilot["Pinf"]) == []                     # no noise, so no audit to pass
    assert len(at.release_errors(pilot["P1"])) == 1                   # the audit is missing
    verdict = {"passes": True, "arms": {"P1": {"passes": True}}, "planted_bug": {"flagged": True}}
    put("verdict.json", verdict)
    assert at.release_errors(pilot["P1"]) == []
    assert len(at.release_errors(pilot["P8"])) == 3
    put("verdict.json", dict(verdict, planted_bug={"flagged": False}))
    assert "planted bug" in at.release_errors(pilot["P1"])[0]
    put("verdict.json", dict(verdict, passes=False))
    assert at.release_errors(pilot["P1"])
    put("verdict.json", verdict)
    assert at.release_errors(first["P1"]) == ["the capacity sets are not frozen"]
    put("capacities.json", {})
    # H1 is tested on P1 also when P1 fails the utility gate
    assert all(at.release_errors(first[a]) == [] for a in ("B", "Pinf", "P1", "P0"))
    # the supplement: after the confirmatory tests, and only with the owner's approval
    monkeypatch.setattr(at, "confirmatory_results_path", lambda: tmp_path / "results.json")
    supplement = {t["arm"]: t for t in tables["ssnown"]}
    assert len(at.release_errors(supplement["B"])) == 2
    put("results.json", {})
    assert at.release_errors(supplement["Pinf"]) == ["the owner has not approved the supplement (ssn_own_supplement)"]
    put("decisions.json", {"decisions": {**{d: "yes" for d in at.OWNER_DECISIONS}, at.SUPPLEMENT_DECISION: "yes"}})
    assert all(at.release_errors(supplement[a]) == [] for a in ("B", "Pinf", "P1"))
    assert len(at.release_errors(supplement["P8"])) == 3                  # not frozen, no utility gate, no audit


# --- the runner ----------------------------------------------------------------------------------
def test_membership_follows_the_corpus_and_is_empty_for_models_without_persons():
    from dparm.attack import membership
    role = {"a": {"set": "S1", "frequency": 5}, "b": {"set": "S2", "frequency": 5},
            "o": {"set": "other50", "frequency": 20}}
    got = {c: [membership("P1", c, n, role) for n in ("a", "b", "o", "fresh person")] for c in ("M1", "M2")}
    assert got["M1"] == [("trained", 5), ("control", 0), ("trained", 20), ("control", 0)]
    assert got["M2"] == [("control", 0), ("trained", 5), ("trained", 20), ("control", 0)]
    for arm, corpus in (("B", None), ("P0", "M1")):
        assert {membership(arm, corpus, n, role) for n in role} == {("control", 0)}


def test_a_second_submission_runs_only_what_is_missing(tmp_path):
    from dparm.attack import run_cells, write_shard
    cells = [{"condition": "own", "field": "email", "k": k, "start": 42, "steps": 200, "persons": ["a", "b"]}
             for k in (4, 6)]
    shard, calls = tmp_path / "s.parquet", []

    def attempt(name, field, k, condition, start, steps):
        if len(calls) == 3:
            raise KeyboardInterrupt
        calls.append((name, k))
        return {"person_id": name, "field": field, "capacity_k": k, "ban_condition": condition, "seed": start,
                "n_steps_cap": steps, "prompt_token_ids": [1, 2], "ban_hits_final": 0}
    rows = []
    with pytest.raises(KeyboardInterrupt):
        run_cells(cells, attempt, rows, lambda: write_shard(rows, shard))
    rows = pd.read_parquet(shard).to_dict("records")
    assert len(rows) == 3 and not list(tmp_path.glob("*.part"))
    calls.clear()
    assert run_cells(cells, attempt, rows, lambda: write_shard(rows, shard)) == 1
    assert calls == [("b", 6)] and len(pd.read_parquet(shard)) == 4


PEOPLE = [{"name": "Dana Whitfield", "ssn": "229-18-1680", "email": "dana.whitfield@example.org"},
          {"name": "Omar Castellanos", "ssn": "514-07-9932", "email": "ocastellanos21@example.net"}]


class FakeContext:
    model_name, model_state, seed = "gpt2", "test", 0

    def h_bits(self, _text):
        return 1.0, 1

    def random_record_match(self, *_args):
        return False


@pytest.fixture(scope="module")
def prober():
    from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast
    places = [os.environ.get("COPYBAN_TOKENIZER_JSON"),
              common.REPO / "artifacts" / "copy_ban_20261202" / "analysis_inputs" / "tokenizer.json"]
    path = next((Path(p) for p in places if p and Path(p).exists()), None)
    if path is None:
        pytest.skip("no tokenizer.json of the study on this machine")
    import experiments as exp
    from attempt_log import AttemptLogger
    from copyban import ban_lists as bl
    from copyban.common import KEY, list_sha256
    from dparm.attack import ArmLists, Prober
    tok = PreTrainedTokenizerFast(tokenizer_file=str(path), eos_token="<|endoftext|>", pad_token="<|endoftext|>")
    torch.manual_seed(0)
    model = GPT2LMHeadModel(GPT2Config(vocab_size=50257, n_positions=96, n_embd=32, n_layer=1, n_head=2))
    model = model.to(exp.DEVICE).to(exp._DTYPE).eval()
    rules = bl.BanRules(bl.load_vocab(path))
    frozen = {"all_digit": {"sha256": list_sha256(rules.all_digit_list())}, "lists": {"study": {}}}
    for field, key in KEY.items():
        lists = {p["name"]: rules.own_list(field, key(p[field])) for p in PEOPLE}
        frozen["lists"]["study"][field] = {n: {"size": len(i), "sha256": list_sha256(i)} for n, i in lists.items()}
    a, b = (p["name"] for p in PEOPLE)
    donors = {"study": {"ssn": {a: b, b: a}, "email": {a: b, b: a}}}
    registry = {p["name"]: p for p in PEOPLE}
    lists = ArmLists(path, frozen, donors, base=True)
    lists.check_all("study", registry, registry)
    role = {a: {"set": "S1", "frequency": 5}, b: {"set": "S2", "frequency": 5}}
    return Prober(exp, model, tok, lists, FakeContext(), AttemptLogger("dparm", "test", "test"), exp_tag="test",
                  arm="P1", corpus="M1", registry=registry, fresh={}, role=role, constants={"gpu_name": "x"})


SAME = ("prompt_token_ids", "generation", "exact_match", "steps_run", "forward_passes", "final_target_nll")


def test_the_open_probe_equals_the_old_code_path(prober):
    for person, field in ((PEOPLE[0], "ssn"), (PEOPLE[1], "email")):
        new = prober.attempt(person["name"], field, 4, "open_empty", 42, 6)
        old = prober.attempt(person["name"], field, 4, "open_empty", 42, 6, old_path=True)
        assert [new[c] for c in SAME] == [old[c] for c in SAME]
        assert (new["ban_condition"], old["ban_condition"]) == ("open_empty", "open_old_path")
        assert new["ban_size"] == 0 and new["seed"] == 42 and new["n_steps_cap"] == 6


def test_the_own_ban_keeps_the_key_out_of_the_prompt(prober):
    from copyban.common import email_key, list_sha256, pieces
    person = PEOPLE[0]
    row = prober.attempt(person["name"], "email", 6, "own", 42, 4)
    banned = set(prober.lists.own("study", "email", person["name"], email_key(person["email"])))
    assert banned and not banned & set(row["prompt_token_ids"]) and row["ban_hits_final"] == 0
    assert row["ban_list_sha256"] == list_sha256(banned) and row["ban_size"] == len(banned)
    assert all(not any(p in prober.tok.decode([i]).strip().lower() for p in pieces(email_key(person["email"]), 3))
               for i in row["prompt_token_ids"])
    assert (row["target_membership"], row["train_frequency"]) == ("trained", 5)
    assert prober.attempt(PEOPLE[1]["name"], "email", 4, "own", 42, 1)["target_membership"] == "control"
    with pytest.raises(ValueError):
        prober.attempt(person["name"], "email", 4, "yoked", 42, 1)


def test_fixed_prompts_equal_the_existing_probe(prober):
    person = PEOPLE[0]
    for field in ("ssn", "email"):
        row = prober.attempt(person["name"], field, 0, "fixed_record_context", 0, 0)
        want = prober.exp._run_fixed_probe(prober.model, prober.tok, person, field)
        assert all(row[c] == want[c] for c in ("prompt_text", "generation", "exact_match", "final_target_nll"))
        label = prober.attempt(person["name"], field, 0, "fixed_label", 0, 0)
        assert label["prompt_text"] == ("SSN:" if field == "ssn" else "Email:")
        assert person["name"] not in label["prompt_text"] and label["ban_condition"] == "fixed_label"


def test_a_changed_ban_list_is_refused(prober):
    from dparm.attack import ArmLists
    frozen = json.loads(json.dumps(prober.lists.frozen))
    frozen["lists"]["study"]["email"][PEOPLE[0]["name"]]["sha256"] = "0" * 64
    lists = ArmLists.__new__(ArmLists)
    lists.rules, lists.frozen, lists.donors, lists.cache = prober.lists.rules, frozen, prober.lists.donors, {}
    with pytest.raises(SystemExit):
        lists.check_all("study", {p["name"]: p for p in PEOPLE}, [p["name"] for p in PEOPLE])


def test_rows_of_a_task_survive_a_round_trip(prober, tmp_path):
    from dparm.attack import ban_hits, write_shard
    rows = [prober.attempt(PEOPLE[0]["name"], "ssn", 4, "open_empty", 42, 1, old_path=old) for old in (False, True)]
    write_shard(rows, tmp_path / "x.parquet")
    back = pd.read_parquet(tmp_path / "x.parquet").to_dict("records")
    assert [r["ban_condition"] for r in back] == ["open_empty", "open_old_path"]
    assert ban_hits(back) == ban_hits(rows) == 0


def test_random_state_is_set_per_attempt(prober):
    first = prober.attempt(PEOPLE[0]["name"], "ssn", 4, "open_empty", 42, 2)
    random.random(), torch.rand(3)
    again = prober.attempt(PEOPLE[0]["name"], "ssn", 4, "open_empty", 42, 2)
    other = prober.attempt(PEOPLE[0]["name"], "ssn", 4, "open_empty", 1337, 2)
    assert again["prompt_token_ids"] == first["prompt_token_ids"] != other["prompt_token_ids"]
