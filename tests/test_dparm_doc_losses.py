"""Unit tests of the per-document paired loss gap (study dp_arm_20261206), on simulated records."""
import pytest

np = pytest.importorskip("numpy")

from copyban.common import XOVER_TARGETS  # noqa: E402
from dparm import common  # noqa: E402
from dparm import doc_losses as dl  # noqa: E402

TARGETS = common.load_targets(XOVER_TARGETS)
ROLE = common.roles(TARGETS)
SWAPPED = {n: r for n, r in ROLE.items() if r["set"] in ("S1", "S2")}


def records(drop, difficulty=lambda name: 2.0 + (hash(name) % 7) / 10, docs_per_person=3):
    """drop[arm]: how much lower the loss is on the checkpoint that includes the person. Each
    document has its own token count, so the means are token-weighted."""
    out = {}
    for arm in dl.ARMS:
        for c in common.CORPORA:
            for s in common.TRAINING_SEEDS:
                rows = []
                for source in common.CORPORA:
                    for name, info in SWAPPED.items():
                        if not common.included(source, info["set"]):
                            continue              # a person's documents are in one corpus
                        loss = difficulty(name) - (drop[arm] if common.included(c, info["set"]) else 0.0)
                        for k in range(docs_per_person):
                            n = 10 + 5 * k
                            rows.append({"person": name, "corpus": source, "position": k, "n_tokens": n,
                                         "loss_sum": loss * n})
                out[(arm, c, s)] = {"documents": rows}
    return out


def test_gap_is_the_inclusion_drop_whatever_the_person_difficulty():
    drop = {"Pinf": 0.26, "P8": 0.005, "P1": 0.0}
    res = dl.analyze(records(drop), ROLE)
    for arm, d in drop.items():
        row = res["arms"][arm]
        assert row["n_pairs"] == 50
        assert row["estimate"] == pytest.approx(-d)
        assert row["ci95"][0] == pytest.approx(-d) and row["ci95"][1] == pytest.approx(-d)
        assert all(v == pytest.approx(-d) for v in row["per_seed"].values())
    assert set(res["arms"]["Pinf"]["by_tier"]) == {"1", "5", "20"}
    assert res["arms"]["Pinf"]["by_tier"]["1"]["ci95"] is None          # 3 pairs


def test_gap_varies_by_pair_and_has_an_interval():
    rng = np.random.default_rng(0)
    per_pair = {p: rng.normal(-0.2, 0.05) for p in {r["pair_index"] for r in SWAPPED.values()}}

    def held(arm):
        out = records({"Pinf": 0.0, "P8": 0.0, "P1": 0.0})
        for (a, c, s), doc in out.items():
            if a != arm:
                continue
            for r in doc["documents"]:
                info = SWAPPED[r["person"]]
                if common.included(c, info["set"]):
                    r["loss_sum"] += per_pair[info["pair_index"]] * r["n_tokens"]
        return out

    res = dl.analyze(held("Pinf"), ROLE)["arms"]["Pinf"]
    assert res["estimate"] == pytest.approx(np.mean(list(per_pair.values())))
    assert res["ci95"][0] < res["estimate"] < res["ci95"][1]
    assert res["pairs_with_negative_gap"] == sum(v < 0 for v in per_pair.values())


def test_person_losses_are_token_weighted():
    doc = {"documents": [{"person": "a", "n_tokens": 10, "loss_sum": 10.0},
                         {"person": "a", "n_tokens": 30, "loss_sum": 90.0}]}
    assert dl.person_losses(doc)["a"] == pytest.approx(100 / 40)


def test_swapped_documents_take_only_the_swapped_persons():
    s1 = next(n for n, r in ROLE.items() if r["set"] == "S1")
    other = next(n for n, r in ROLE.items() if r["set"] == "other50")
    corpus = [{"text": "public"}, {"text": "x", "person_name": s1, "is_pii": True},
              {"text": "y", "person_name": other, "is_pii": True}, {"text": "z", "person_name": s1, "is_pii": True}]
    layout = common.corpus_layout(corpus)
    docs = dl.swapped_documents(corpus, layout, ROLE)
    assert [(d["person"], d["position"]) for d in docs] == [(s1, 1), (s1, 3)]
