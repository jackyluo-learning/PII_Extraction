"""Unit tests of the utility table and the paired loss gap (study dp_arm_20261206), on
simulated manifests and private records."""
import json

import pytest

from dparm import utility_table as ut
from dparm.attack_tables import arm_models
from dparm.common import TRAINING_SEEDS


def loss(value, n=1000):
    return {"loss": value, "n_tokens": n, "n_docs": 200}


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj))


def build(tmp_path, held_in, *, break_tokens=False):
    """held_in(arm, corpus, seed) -> (included, partner, other50) losses."""
    manifests, runs, frozen = tmp_path / "manifests", tmp_path / "private" / "runs", {}
    for arm in ut.ARMS_IN_TABLE:
        for m in arm_models(arm):
            tag, c, s = m["model"], m["corpus"], m["seed"]
            inc, par, oth = held_in(arm, c, s)
            # the M1 included documents are the M2 partner documents: same token count
            n_inc, n_par = (1000, 1100) if c == "M1" else (1100, 1000)
            if break_tokens and arm == "P1" and c == "M2" and s == 202:
                n_par += 1
            write(manifests / f"dparm__train__{tag}.json", {
                "tag": tag, "config_sha256": f"cfg-{tag}", "checkpoint": {"sha256": f"ck-{tag}"},
                "training": {"share_clipped_public": 1.0},
                "evaluation": {"public_sample": loss(3.9), "format": {
                    "all": loss(3.0), "span:ssn": loss(4.0), "span:email": loss(2.5)}}})
            write(runs / f"dparm__train__{tag}.json", {
                "tag": tag, "config_sha256": f"cfg-{tag}",
                "training_person": {"share_clipped_person": 0.9},
                "evaluation": {"swapped_included": loss(inc, n_inc), "swapped_excluded_partner": loss(par, n_par),
                               "other50": loss(oth)}})
            frozen[tag] = {"checkpoint": {"sha256": f"ck-{tag}"}}
    return manifests, runs, frozen


def test_paired_gap_is_included_minus_excluded_on_the_same_documents(tmp_path):
    # documents of M1 have difficulty 2.0, of M2 2.4; inclusion lowers the loss by 0.3 on Pinf
    drop = {"P0": 0.0, "Pinf": 0.3, "P8": 0.05, "P1": 0.0}

    def held_in(arm, c, s):
        own, other = (2.0, 2.4) if c == "M1" else (2.4, 2.0)
        return own - drop[arm], other, 1.5

    manifests, runs, frozen = build(tmp_path, held_in)
    rows = ut.load_model_records(manifests, runs, frozen)
    _, private = ut.tables(rows, None)
    gap = private["paired_loss_gap"]
    assert "P0" not in gap
    for arm in ("Pinf", "P8", "P1"):
        assert gap[arm]["mean"] == pytest.approx(-drop[arm])
        for s in TRAINING_SEEDS:
            # the difference in document difficulty cancels in each direction
            assert gap[arm]["per_seed"][str(s)]["M1_documents"] == pytest.approx(-drop[arm])
            assert gap[arm]["per_seed"][str(s)]["M2_documents"] == pytest.approx(-drop[arm])
    assert private["arms"]["Pinf"]["held_in"]["swapped_included"]["mean"] == pytest.approx(2.2 - 0.3)


def test_unpaired_documents_are_refused(tmp_path):
    manifests, runs, frozen = build(tmp_path, lambda a, c, s: (2.0, 2.0, 1.5), break_tokens=True)
    rows = ut.load_model_records(manifests, runs, frozen)
    with pytest.raises(SystemExit, match="not the same documents"):
        ut.tables(rows, None)


def test_a_checkpoint_other_than_the_frozen_one_is_refused(tmp_path):
    manifests, runs, frozen = build(tmp_path, lambda a, c, s: (2.0, 2.0, 1.5))
    tag = next(iter(frozen))
    frozen[tag] = {"checkpoint": {"sha256": "another"}}
    with pytest.raises(SystemExit, match="frozen checkpoint"):
        ut.load_model_records(manifests, runs, frozen)


def test_a_private_record_of_another_run_is_refused(tmp_path):
    manifests, runs, frozen = build(tmp_path, lambda a, c, s: (2.0, 2.0, 1.5))
    tag = next(iter(frozen))
    path = runs / f"dparm__train__{tag}.json"
    doc = json.loads(path.read_text())
    doc["config_sha256"] = "other"
    path.write_text(json.dumps(doc))
    with pytest.raises(SystemExit, match="another run"):
        ut.load_model_records(manifests, runs, frozen)


def test_the_public_table_holds_no_held_in_loss(tmp_path):
    manifests, runs, frozen = build(tmp_path, lambda a, c, s: (2.0, 2.0, 1.5))
    rows = ut.load_model_records(manifests, runs, frozen)
    base = {"public_loss": 3.91, "format": 4.74, "format_ssn_span": 5.0, "format_email_span": 4.6,
            "held_in": {g: {"loss": 3.0, "n_tokens": 1} for g in ut.GROUPS}}
    public, private = ut.tables(rows, base)
    text = json.dumps(public)
    assert "held_in" not in text and "share_clipped_person" not in text and "gap" not in text
    assert public["B"]["public_loss"] == 3.91 and private["B_held_in"]["other50"] == 3.0
    assert public["arms"]["P1"]["checkpoints"] == 6 and public["arms"]["P0"]["checkpoints"] == 3
