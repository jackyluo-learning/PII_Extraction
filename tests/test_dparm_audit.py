"""Unit tests of the implementation audit (study dp_arm_20261206, sanity conditions 9 and 11).

Small random models on CPU; no corpus, no pretrained weights.
"""
import random

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("transformers")
from transformers import GPT2Config, GPT2LMHeadModel  # noqa: E402

from dparm import audit, canaries, common  # noqa: E402
from dparm import schedule as sch  # noqa: E402
from dparm.dp_step import disable_dropout, trainable  # noqa: E402
from dparm.train_dp import RunConfig, audit_error, run_training  # noqa: E402

VOCAB = 97


# --- sanity condition 11: known answers of the bound, from design.md ----------------------------
def test_the_bound_gives_the_counts_stated_in_the_design():
    assert round(audit.epsilon_lower_bound(1000, 400, 400), 2) == 4.86
    assert audit.needed_correct(1000, 400, 1.0) == 308
    assert audit.needed_correct(1000, 400, 4.0) == 398
    assert audit.needed_correct(1000, 400, 8.0) is None


def test_the_bound_without_delta_is_the_clopper_pearson_bound():
    from scipy.stats import beta
    for r, v in ((200, 150), (200, 199), (400, 250)):
        low = beta.ppf(0.05, v, r - v + 1)
        assert abs(audit.epsilon_lower_bound(5000, r, v, delta=0.0) - np.log(low / (1 - low))) < 1e-6
    assert audit.epsilon_lower_bound(1000, 400, 200) == 0.0
    assert audit.epsilon_lower_bound(1000, 400, 0) == 0.0


def test_guesses_take_the_extremes_and_count_both_sides():
    scores = np.array([5.0, 4.0, 0.0, 0.1, -3.0, -4.0])
    included = np.array([True, False, True, False, False, False])
    out = audit.audit_result(scores, included, (2, 2))
    assert out["correct_of_guessed_included"] == [1, 2] and out["correct_of_guessed_excluded"] == [2, 2]
    assert (out["canaries"], out["guesses"], out["correct"]) == (6, 4, 3)
    for bad in (np.array([np.nan] * 6), np.zeros(5)):
        with pytest.raises(ValueError):
            audit.audit_result(bad, included, (2, 2))


def record(arm, planted, gradient, correct, inputs):
    def part(bound, m, r, v):
        return {"canaries": m, "guesses": r, "correct": v, "epsilon_lower_bound": bound}
    return {"arm": arm, "planted_bug": planted, "gate": {"gradient": part(gradient, 5000, 200, 100),
                                                         "input": part(inputs, 1000, 400, correct)}}


def test_verdict_gate_controls_and_missing_runs():
    rows = [record("Pinf", False, 5.0, 320, 1.3), record("P1", False, 0.4, 200, 0.0),
            record("P8", False, 1.9, 210, 0.0), record("P1", True, 2.1, 230, 0.2)]
    out = audit.verdict(rows, ["P1", "P8"])
    assert out["passes"] and out["planted_bug"]["flagged"]
    # the control reaches the 308 correct guesses of epsilon = 1; a claim of 8 is out of reach
    assert out["arms"]["P1"]["input_audit_informative"] and not out["arms"]["P8"]["input_audit_informative"]
    rows[1] = record("P1", False, 1.2, 200, 0.0)
    assert not audit.verdict(rows, ["P1", "P8"])["passes"]
    rows[3] = record("P1", True, 0.9, 230, 0.2)
    assert not audit.verdict(rows, ["P1", "P8"])["planted_bug"]["flagged"]
    with pytest.raises(SystemExit):
        audit.verdict(rows[:3], ["P1", "P8"])


# --- canaries, coins and draws ------------------------------------------------------------------
def test_canaries_are_functions_of_their_seeds_and_use_allowed_tokens():
    ids = np.array([3, 5, 8, 13])

    def build(token_seed=1, coordinate_seed=2):
        return canaries.build_canaries(ids, token_seed=token_seed, coordinate_seed=coordinate_seed,
                                       n_elements=10_000, n_gradient=50, n_input=6)
    a = build()
    assert canaries.arrays_sha256(a) == canaries.arrays_sha256(build()) != canaries.arrays_sha256(build(3))
    assert set(np.unique(a["sequences"])) | set(np.unique(a["prefixes"])) <= set(ids.tolist())
    assert len(np.unique(a["coordinates"])) == 50 and a["coordinates"].max() < 10_000
    rows = canaries.canary_rows(a)
    assert len(rows) == 6 and all(len(person) == canaries.DOCS_PER_CANARY for person in rows)
    assert all(doc[canaries.PREFIX_TOKENS:] == a["sequences"][i].tolist()
               for i, person in enumerate(rows) for doc in person)


def test_only_included_canaries_are_drawn_and_at_the_rate_of_a_person():
    steps, q = 2000, 0.03
    c = canaries.build_coins(steps, q, coin_seed=1, draw_seed=2, n_gradient=400, n_input=300)
    for kind, n in (("gradient", 400), ("input", 300)):
        counts = np.bincount(c[f"{kind}_index"], minlength=n)
        included = c[f"{kind}_included"]
        assert 0.4 < included.mean() < 0.6
        assert counts[~included].max() == 0 and abs(counts[included].mean() - steps * q) < 2.0
        assert np.all(np.diff(c[f"{kind}_step"]) >= 0)
    assert set(np.unique(c["input_doc"])) == set(range(canaries.DOCS_PER_CANARY))
    # another set of coins leaves the trials of a canary that is included under both unchanged
    d = canaries.build_coins(steps, q, coin_seed=9, draw_seed=2, n_gradient=400, n_input=300)
    i = int(np.flatnonzero(c["input_included"] & d["input_included"])[0])
    assert np.array_equal(c["input_step"][c["input_index"] == i], d["input_step"][d["input_index"] == i])


def toy_schedule():
    return sch.build_schedule(40, [1, 5, 20, 5], 4, sampling_seed=7, document_seed=9, public_seed=8,
                              passes=1, draws=3)


def test_merging_keeps_the_draws_of_the_persons():
    s = toy_schedule()
    c = canaries.build_coins(s["steps"], s["q"], coin_seed=1, draw_seed=2, n_gradient=5, n_input=6)
    m = canaries.merge_schedule(s, c)
    person = m["draw_slot"] < 4
    for key in ("draw_step", "draw_slot", "draw_doc"):
        assert np.array_equal(m[key][person], s[key])
    assert np.all(np.diff(m["draw_step"]) >= 0) and len(m["unit_sizes"]) == 10
    assert (~person).sum() == len(c["input_step"]) and np.array_equal(m["public"], s["public"])


# --- the training loop with canaries ------------------------------------------------------------
def train(sigma, claimed, coins, coordinates, with_canaries=True, steps_draws=3):
    torch.manual_seed(0)
    model = GPT2LMHeadModel(GPT2Config(vocab_size=VOCAB, n_positions=48, n_embd=32, n_layer=2, n_head=2))
    disable_dropout(model)
    s = toy_schedule()
    rng = random.Random(2)
    public = [[rng.randrange(VOCAB) for _ in range(12)] for _ in range(40)]
    units = [[[rng.randrange(VOCAB) for _ in range(12)] for _ in range(n)] for n in (1, 5, 20, 5)]
    cfg = RunConfig(lr=1e-3, steps=s["steps"], q=s["q"], rows_per_step=4, clip=0.1, sigma=sigma,
                    use_persons=True, noisy=sigma > 0, warmup=2, n_units=4)
    g = canaries.GradientCanaries(coordinates, coins["gradient_step"], coins["gradient_index"],
                                  [p.numel() for _, p in trainable(model)], clip=0.1, q=s["q"],
                                  sigma=claimed, device="cpu") if with_canaries else None
    run_training(model, public, units, s, cfg, "cpu", noise_seed=21 if sigma > 0 else None,
                 log=lambda _line: None, canaries=g)
    return model, g


def toy_canaries(n):
    s = toy_schedule()
    torch.manual_seed(0)
    model = GPT2LMHeadModel(GPT2Config(vocab_size=VOCAB, n_positions=48, n_embd=32, n_layer=2, n_head=2))
    elements = sum(p.numel() for _, p in trainable(model))
    made = canaries.build_canaries([1, 2], token_seed=1, coordinate_seed=2, n_elements=elements,
                                   n_gradient=n, n_input=2)
    coins = canaries.build_coins(s["steps"], s["q"], coin_seed=3, draw_seed=4, n_gradient=n, n_input=2)
    return made["coordinates"], coins


def test_without_noise_the_score_counts_the_draws_of_a_canary():
    coordinates, coins = toy_canaries(300)
    _, g = train(0.0, 0.0, coins, coordinates)
    draws = np.bincount(coins["gradient_index"], minlength=300)
    assert g.injected == len(coins["gradient_step"]) > 0 and g.t == toy_schedule()["steps"]
    # what is left is the gradient of the text rows, far below one clipping norm per coordinate
    assert np.abs(g.scores()["sum"] - draws).max() < 0.5
    assert set(g.scores()) == {"sum"}


def test_reading_the_sums_changes_nothing_and_injecting_does():
    coordinates, coins = toy_canaries(50)
    silent = dict(coins, gradient_step=coins["gradient_step"][:0], gradient_index=coins["gradient_index"][:0])
    plain, _ = train(1.0, 1.0, coins, coordinates, with_canaries=False)
    read, _ = train(1.0, 1.0, silent, coordinates)
    injected, _ = train(1.0, 1.0, coins, coordinates)

    def same(a, b):
        return all(torch.equal(x, y) for x, y in zip(a.parameters(), b.parameters()))
    assert same(plain, read) and not same(plain, injected)


def test_scores_carry_the_noise_of_the_configuration():
    coordinates, coins = toy_canaries(4000)
    out = ~coins["gradient_included"]
    spread = {}
    for sigma in (2.0, 0.5):
        _, g = train(sigma, 2.0, coins, coordinates)
        spread[sigma] = g.scores()["sum"][out].std() / np.sqrt(toy_schedule()["steps"])
        assert set(g.scores()) == {"sum", "log_ratio"}
    assert abs(spread[2.0] / 2.0 - 1) < 0.06 and abs(spread[0.5] / 0.5 - 1) < 0.06


def test_gradient_canaries_refuse_bad_coordinates_and_unsorted_draws():
    def make(coordinates, step):
        return canaries.GradientCanaries(np.array(coordinates), np.array(step), np.zeros(len(step), int),
                                         [4, 6], clip=0.1, q=0.1, sigma=1.0, device="cpu")
    assert make([0, 3, 4, 9], [0, 1]).where == [(0, 0), (0, 3), (1, 0), (1, 5)]
    for coordinates, step in (([1, 1], [0]), ([10], [0]), ([1], [2, 1])):
        with pytest.raises(ValueError):
            make(coordinates, step)


def simulated_bound(sigma, seed):
    """The gradient audit at full size on the mechanism alone, summed over the steps."""
    steps, q, n = 9375, 0.0064, canaries.N_GRADIENT
    rng = np.random.default_rng(seed)
    included = rng.random(n) < 0.5
    score = rng.binomial(steps, q, n) * included + rng.normal(0.0, sigma * np.sqrt(steps), n)
    return audit.audit_result(score, included, audit.GUESSES["gradient"])["epsilon_lower_bound"]


def test_the_planted_bug_is_flagged_and_the_correct_noise_is_not():
    """Sigma of P1 and P8 from configs/accounting.json."""
    bug = [simulated_bound(2.443 / audit.PLANTED_NOISE_DIVISOR, s) for s in range(40)]
    assert min(bug) > 1.0
    assert max(simulated_bound(2.443, s) for s in range(40)) < 1.0
    assert max(simulated_bound(0.71, s) for s in range(40)) < 8.0


def test_audit_settings_are_refused_outside_the_one_prepared_setting():
    good = dict(stage="audit", arm="P1", corpus="M1", regime="r32", fillers=12_700, planted_bug=False)
    assert audit_error(**good) is None and audit_error(**dict(good, planted_bug=True)) is None
    assert audit_error(**dict(good, arm="Pinf")) is None
    for change in ({"corpus": "M2"}, {"regime": "r1024"}, {"fillers": 0}, {"arm": "P0"},
                   {"arm": "P8", "planted_bug": True}, {"stage": "main", "planted_bug": True}):
        assert audit_error(**dict(good, **change)), change
    assert audit_error("main", "P1", "M2", "r32", 12_700, False) is None
    assert (canaries.AUDIT_REGIME, canaries.AUDIT_FILLERS) == ("r32", 12_700)
    assert set(audit.GUESSES) == set(audit.GATE_SCORE)
    assert len(set(common.SEED_PURPOSES)) == len(common.SEED_PURPOSES)
