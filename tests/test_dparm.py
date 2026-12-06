"""Unit tests of the DP-arm trainer (study dp_arm_20261206).

They cover the design's sanity conditions 1 to 5 and 10 on small random models, on CPU.
No corpus, no pretrained weights and no accountant package are needed.
"""
import copy
import math
import random

import numpy as np
import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
from transformers import GPT2Config, GPT2LMHeadModel  # noqa: E402

from dparm import accounting, common, losses  # noqa: E402
from dparm import schedule as sch  # noqa: E402
from dparm.dp_step import (accumulate_clipped, add_noise_, disable_dropout,  # noqa: E402
                           privatised_gradient, row_loss, trainable, zero_buffers)
from dparm.format_set import render  # noqa: E402
from dparm.train_dp import RunConfig, run_training  # noqa: E402

VOCAB = 97


def tiny(dtype=torch.float64, seed=0):
    torch.manual_seed(seed)
    model = GPT2LMHeadModel(GPT2Config(vocab_size=VOCAB, n_positions=48, n_embd=32, n_layer=2, n_head=2))
    model = model.to(dtype)
    assert disable_dropout(model) > 0
    return model.train()


def make_rows(n, seed=1, lo=4, hi=40):
    rng = random.Random(seed)
    return [torch.tensor([rng.randrange(VOCAB) for _ in range(rng.randint(lo, hi))]) for _ in range(n)]


def flat(tensors):
    return torch.cat([t.reshape(-1) for t in tensors])


# --- sanity condition 2: what is trained, and what the norm is taken over -----------------
def test_gpt2_124m_has_148_trainable_tensors_and_no_separate_output_layer():
    model = GPT2LMHeadModel(GPT2Config())
    named = trainable(model)
    names = [n for n, _ in named]
    assert len(named) == 148
    assert sum(p.numel() for _, p in named) == 124_439_808
    assert "transformer.wte.weight" in names and "lm_head.weight" not in names
    assert model.lm_head.weight is model.transformer.wte.weight


# --- sanity condition 1: per-row gradients, and padding ------------------------------------
def test_row_gradients_sum_to_the_batch_gradient_and_padding_is_inert():
    model = tiny()
    params = trainable(model)
    rows = make_rows(6)
    sums = zero_buffers(params)
    norms, row_losses = accumulate_clipped(model, params, rows, None, sums)
    assert len(norms) == 6 and all(n > 0 for n in norms)

    # Reference: one padded batch with an attention mask; each row's loss is the mean over
    # its real positions; the row losses are summed.
    width = max(len(r) for r in rows)
    ids = torch.zeros(len(rows), width, dtype=torch.long)
    mask = torch.zeros(len(rows), width, dtype=torch.long)
    for i, r in enumerate(rows):
        ids[i, :len(r)], mask[i, :len(r)] = r, 1
    logits = model(input_ids=ids, attention_mask=mask).logits
    total = 0.0
    for i, r in enumerate(rows):
        loss_i = torch.nn.functional.cross_entropy(logits[i, :len(r) - 1], r[1:])
        assert abs(float(loss_i) - row_losses[i]) < 1e-10      # a padded row equals the unpadded row
        total = total + loss_i
    reference = torch.autograd.grad(total, [p for _, p in params])
    assert float((flat(sums) - flat(reference)).abs().max()) < 1e-10
    # the shared embedding receives both of its uses
    wte = dict(params)["transformer.wte.weight"]
    assert wte.grad is None and float(sums[0].abs().sum()) > 0


def test_row_loss_rejects_rows_without_a_next_token():
    with pytest.raises(ValueError):
        row_loss(tiny(), torch.tensor([3]))


# --- sanity conditions 2 and 3: clipping and sensitivity -----------------------------------
def test_clipped_rows_have_norm_at_most_c_and_one_row_moves_the_sum_by_at_most_c():
    model = tiny()
    params = trainable(model)
    rows = make_rows(5, seed=3)
    raw = zero_buffers(params)
    norms, _ = accumulate_clipped(model, params, rows, None, raw)
    clip = 0.5 * (min(norms) + max(norms))           # some rows are clipped, some are not
    assert min(norms) < clip < max(norms)
    for r, norm in zip(rows, norms):
        one = zero_buffers(params)
        accumulate_clipped(model, params, [r], clip, one)
        got = float(flat(one).norm())
        assert got <= clip * (1 + 1e-9)
        assert abs(got - min(norm, clip)) < 1e-9
    full = zero_buffers(params)
    accumulate_clipped(model, params, rows, clip, full)
    for j in range(len(rows)):
        without = zero_buffers(params)
        accumulate_clipped(model, params, rows[:j] + rows[j + 1:], clip, without)
        assert float((flat(full) - flat(without)).norm()) <= clip * (1 + 1e-9)


# --- sanity condition 4: noise ---------------------------------------------------------------
def test_noise_reaches_every_tensor_at_the_stated_scale():
    params = trainable(tiny(torch.float32))
    sums = zero_buffers(params)
    std = 0.37
    mean_square = add_noise_(sums, std, torch.Generator().manual_seed(5))
    total = sum(s.numel() for s in sums)
    assert abs(mean_square - 1.0) < 6 * math.sqrt(2 / total)
    for (name, _), s in zip(params, sums):
        assert float(s.abs().min()) > 0, f"no noise in part of {name}"
        ratio = float(s.double().pow(2).mean().sqrt()) / std
        assert abs(ratio - 1.0) < 5 / math.sqrt(2 * s.numel()), name
    with pytest.raises(ValueError):
        add_noise_(sums, 0.0, torch.Generator())


def test_a_step_with_public_rows_only_still_gets_noise_everywhere():
    model = tiny(torch.float32)
    params = trainable(model)
    sums = zero_buffers(params)
    clean = zero_buffers(params)
    rows = make_rows(3, seed=9)
    accumulate_clipped(model, params, rows, 0.1, clean)
    privatised_gradient(model, params, rows, clip=0.1, sigma=2.0, divisor=1.0,
                        generator=torch.Generator().manual_seed(1), sums=sums)
    for (name, p), c in zip(params, clean):
        assert p.grad is not None and float((p.grad - c).abs().min()) > 0, name


# --- sanity condition 10: with no clipping and no noise, a step is a plain AdamW step -------
def test_step_without_clipping_or_noise_equals_plain_adamw():
    ours, plain = tiny(seed=4), None
    plain = copy.deepcopy(ours)
    rows, divisor = make_rows(4, seed=7), 4.63
    opt_a = torch.optim.AdamW(ours.parameters(), lr=1e-3, weight_decay=0.01)
    opt_b = torch.optim.AdamW(plain.parameters(), lr=1e-3, weight_decay=0.01)
    params = trainable(ours)
    privatised_gradient(ours, params, rows, clip=None, sigma=0.0, divisor=divisor,
                        generator=None, sums=zero_buffers(params))
    opt_a.step()
    (sum(row_loss(plain, r) for r in rows) / divisor).backward()
    opt_b.step()
    for (name, a), (_, b) in zip(ours.named_parameters(), plain.named_parameters()):
        assert float((a - b).abs().max()) < 1e-12, name


# --- sanity condition 5 and the schedule ------------------------------------------------------
def crossover_sizes():
    return [1] * 10 + [5] * 30 + [20] * 60


def test_schedule_shape_rate_and_binomial_band():
    s = sch.build_schedule(100_000, crossover_sizes(), 32, sampling_seed=11, public_seed=12)
    assert (s["steps"], s["q"]) == common.steps_and_rate(100_000, "r32") == (9375, 60 / 9375)
    assert s["public"].shape == (9375, 32)
    first_pass = s["public"].reshape(-1)[:100_000]
    assert sorted(first_pass.tolist()) == list(range(100_000))          # a pass is a permutation
    assert np.all(np.diff(s["draw_step"]) >= 0)
    assert np.all(s["draw_doc"] < s["unit_sizes"][s["draw_slot"]]) and s["draw_doc"].min() == 0
    info = sch.summary(s)
    assert info["band_pass"] and 5700 < info["n_draws"] < 6300
    assert info["steps_without_person"] > 0.4 * 9375                     # most steps draw nobody
    assert set(info) >= {"sha256", "draws_per_unit"} and "draw_slot" not in info


def test_schedule_is_a_function_of_seeds_and_sizes_only():
    kw = dict(sampling_seed=3, public_seed=4, passes=1, draws=5)
    a = sch.build_schedule(200, [1, 5, 20, 5], 8, **kw)
    b = sch.build_schedule(200, [1, 5, 20, 5], 8, **kw)
    c = sch.build_schedule(200, [1, 5, 20, 5], 8, **dict(kw, sampling_seed=99))
    assert sch.schedule_sha256(a) == sch.schedule_sha256(b) != sch.schedule_sha256(c)
    assert np.array_equal(a["public"], c["public"]) and not np.array_equal(a["draw_step"], c["draw_step"])


def test_schedule_round_trip(tmp_path):
    s = sch.build_schedule(64, [1, 5], 4, sampling_seed=1, public_seed=2, passes=1, draws=4)
    sch.save_schedule(s, tmp_path / "s.npz")
    assert sch.schedule_sha256(sch.load_schedule(tmp_path / "s.npz")) == sch.schedule_sha256(s)


def toy_corpora():
    """M2 is M1 with the S1 persons' documents replaced in place by their partners'."""
    pairs = [{"pair_index": i, "origin": "e3b", "tier": t,
              "s1": {"person_id": f"a{i}"}, "s2": {"person_id": f"b{i}"}} for i, t in enumerate((1, 5))]
    other = [{"person_id": "o0", "frequency": 5}]
    payload = {"pairs": pairs, "other50": other}
    targets = dict(payload, integrity={"payload_sha256": common.canonical_sha256(payload)})
    m1 = [{"text": f"public {i}", "is_pii": False} for i in range(7)]
    for name, n in (("a0", 1), ("a1", 5), ("o0", 5)):
        m1 += [{"text": f"{name} doc {j}", "is_pii": True, "person_name": name} for j in range(n)]
    random.Random(0).shuffle(m1)
    m2 = [dict(d, person_name="b" + d["person_name"][1:], text="b" + d["text"][1:])
          if d.get("person_name", "").startswith("a") else d for d in m1]
    return m1, m2, targets


def test_units_sit_at_the_same_positions_in_both_corpora():
    m1, m2, _ = toy_corpora()
    l1, l2 = common.corpus_layout(m1), common.corpus_layout(m2)
    assert l1["public"] == l2["public"] and l1["units"] == l2["units"]
    assert l1["unit_names"] != l2["unit_names"]
    assert [n.replace("a", "b") for n in l1["unit_names"]] == l2["unit_names"]
    assert sorted(len(u) for u in l1["units"]) == [1, 5, 5]


def test_check_layout_wants_exactly_the_included_persons(monkeypatch):
    m1, m2, targets = toy_corpora()
    monkeypatch.setattr(common, "N_UNITS", 3)
    common.check_layout(common.corpus_layout(m1), targets, "M1")
    common.check_layout(common.corpus_layout(m2), targets, "M2")
    with pytest.raises(RuntimeError):
        common.check_layout(common.corpus_layout(m1), targets, "M2")


# --- the training loop --------------------------------------------------------------------------
def run_tiny(sigma, use_persons=True, noise_seed=21, seed=0):
    model = tiny(torch.float32, seed=seed)
    sizes = [1, 5, 20, 5]
    schedule = sch.build_schedule(40, sizes, 4, sampling_seed=7, public_seed=8, passes=1, draws=3)
    rng = random.Random(2)
    public = [[rng.randrange(VOCAB) for _ in range(rng.randint(5, 30))] for _ in range(40)]
    units = [[[rng.randrange(VOCAB) for _ in range(12)] for _ in range(n)] for n in sizes]
    cfg = RunConfig(lr=1e-3, steps=schedule["steps"], q=schedule["q"], rows_per_step=4, clip=0.1,
                    sigma=sigma, use_persons=use_persons, warmup=2, n_units=len(sizes), log_every=5)
    out = run_training(model, public, units, schedule, cfg, "cpu",
                       noise_seed=noise_seed if sigma > 0 else None, log=lambda _line: None)
    return model, out, schedule


def test_training_loop_uses_the_schedule_and_is_reproducible():
    model_a, out_a, schedule = run_tiny(sigma=1.0)
    model_b, _, _ = run_tiny(sigma=1.0)
    model_c, _, _ = run_tiny(sigma=1.0, noise_seed=22)
    assert out_a["steps_run"] == schedule["steps"] == 10
    assert out_a["person_rows_used"] == len(schedule["draw_slot"]) > 0
    assert out_a["public_rows_used"] == 40 and out_a["trainable_tensors"] == len(trainable(model_a))
    assert out_a["max_noise_scale_deviation"] < 0.05
    same = all(torch.equal(a, b) for a, b in zip(model_a.parameters(), model_b.parameters()))
    other = all(torch.equal(a, c) for a, c in zip(model_a.parameters(), model_c.parameters()))
    assert same and not other
    assert np.bincount(schedule["draw_step"], minlength=10).min() == 0     # a step with no person ran


def test_public_only_arm_uses_no_person_row_and_no_noise():
    _, out, _ = run_tiny(sigma=0.0, use_persons=False)
    assert out["person_rows_used"] == 0 and out["row_norms_person"] is None
    assert out["max_noise_scale_deviation"] is None and out["share_clipped"] > 0


def test_run_config_divisor_is_the_nominal_batch_size():
    cfg = RunConfig(lr=1e-3, steps=9375, q=60 / 9375, rows_per_step=32, clip=0.1, sigma=0.0,
                    use_persons=True, warmup=493)
    assert abs(cfg.divisor - 32.64) < 1e-12


# --- accounting -------------------------------------------------------------------------------------
def test_renyi_cross_check_reproduces_the_planning_values():
    q, steps = 60 / 9502, 9502
    for sigma, eps in ((0.76, 8.04), (1.05, 4.03), (3.12, 1.00)):
        assert abs(accounting.rdp_epsilon(q, sigma, steps) - eps) < 0.02
    assert accounting.rdp_epsilon(q, 1.0, steps) > accounting.rdp_epsilon(q, 1.1, steps)


def test_solve_sigma_returns_the_smallest_grid_value():
    q, steps = 60 / 9375, 9375
    fn = lambda s: accounting.rdp_epsilon(q, s, steps)
    sigma = accounting.solve_sigma(fn, 1.0)
    assert fn(sigma) <= 1.0 < fn(round(sigma - accounting.SIGMA_STEP, 6))
    assert abs(sigma * 1000 - round(sigma * 1000)) < 1e-6


def test_planning_file_is_bound_by_its_hash_and_refused_for_formal_runs(tmp_path):
    data = accounting.account(100_000, ["r32"], planning_rdp_only=True)
    path = tmp_path / "accounting.json"
    common.write_json(data, path)
    loaded = accounting.load_accounting(path)
    steps, q = common.steps_and_rate(100_000, "r32")
    assert accounting.sigma_for(loaded, "r32", "Pinf", steps, q) == 0.0
    with pytest.raises(RuntimeError):
        accounting.sigma_for(loaded, "r32", "P1", steps, q)
    s1 = accounting.sigma_for(loaded, "r32", "P1", steps, q, allow_planning=True)
    s8 = accounting.sigma_for(loaded, "r32", "P8", steps, q, allow_planning=True)
    assert s1 > s8 > 0
    with pytest.raises(RuntimeError):
        accounting.sigma_for(loaded, "r32", "P1", steps + 1, q, allow_planning=True)
    loaded["entries"]["r32"]["arms"]["P1"]["sigma"] = 0.1
    common.write_json(loaded, path)
    with pytest.raises(RuntimeError):
        accounting.load_accounting(path)


# --- losses and the format-loss set -------------------------------------------------------------
def test_mean_loss_is_weighted_by_token():
    model = tiny()
    rows = [r.tolist() for r in make_rows(3, seed=5)]
    got = losses.mean_loss(model, rows, "cpu")
    parts = [losses.token_losses(model, torch.tensor(r)) for r in rows]
    assert got["n_tokens"] == sum(len(r) - 1 for r in rows) and got["n_docs"] == 3
    assert abs(got["loss"] - float(torch.cat(parts).mean())) < 1e-12
    assert model.training


def test_value_spans_survive_separators_and_case():
    ssn = "000-12-3456"
    for shown in ("000-12-3456", "000 12 3456", "000.12.3456", "000123456"):
        text = f"SSN: {shown}\nnext"
        assert losses.find_ssn_spans(text, ssn) == [(5, 5 + len(shown))]
    assert losses.find_ssn_spans("id 1000-12-34569", ssn) == []
    mail = "fixture.one@unit-test.invalid"
    assert losses.find_email_spans("Mail: Fixture.One@Unit-Test.invalid.", mail) == [(6, 35)]
    assert losses.span_mask([(0, 4), (4, 6), (6, 9)], [(5, 7)]) == [False, True, True]


def test_retention_is_measured_between_the_public_only_and_the_noise_free_model():
    assert losses.retention(2.0, 3.0, 2.0) == 1.0 and losses.retention(3.0, 3.0, 2.0) == 0.0
    assert losses.retention(3.5, 3.0, 2.0) == -0.5 and losses.retention(2.5, 3.0, 3.0) is None


def test_format_set_threads_one_random_stream_through_all_documents():
    class Templates:
        TEMPLATES = {"b_card": None, "a_note": None}

        @staticmethod
        def fill_template(template, person, rng):
            return f"{template} {rng.randrange(10**9)} SSN: {person['ssn']} mail {person['email'].upper()}"

    persons = [{"name": f"p{i}", "ssn": f"12{i}-45-6789", "email": f"p{i}@example.com"} for i in range(3)]
    docs = render(Templates, persons, seed=1)
    assert [d["template"] for d in docs[:2]] == ["a_note", "b_card"] and len(docs) == 6
    assert len({d["text"].split()[1] for d in docs}) == 6          # no document repeats a style draw
    assert all(len(d["spans"]["ssn"]) == 1 and len(d["spans"]["email"]) == 1 for d in docs)
    assert render(Templates, persons, seed=1) == docs


# --- seeds and tags ---------------------------------------------------------------------------------
def test_seeds_depend_on_salt_seed_and_purpose():
    salt_a, salt_b = "0" * 64, "1" * 64
    seeds = {common.derived_seed(s, t, p) for s in (salt_a, salt_b) for t in (101, 202)
             for p in common.SEED_PURPOSES}
    assert len(seeds) == 12 and max(seeds) < 2 ** 60
    assert common.derived_seed(salt_a, 101, "noise") != common.derived_seed(salt_a, 101, "noise", "M1")
    with pytest.raises(ValueError):
        common.derived_seed(salt_a, 101, "dropout")


def test_tags_steps_and_warmup():
    assert common.model_tag("P1", "M2", 101, "r32", 5e-5) == "P1_M2_s101_r32_lr5e-05"
    assert common.model_tag("P0", "M2", 101, "r1024", 1e-3) == "P0_pub_s101_r1024_lr0.001"
    assert common.steps_and_rate(100_000, "r1024") == (292, 60 / 292)
    assert (common.warmup_steps(9375), common.warmup_steps(292)) == (493, 15)


def test_a_failing_accountant_pushes_the_search_to_larger_noise():
    from dparm.accounting import or_infinite, solve_sigma

    def brittle(q, sigma, steps, delta=1e-5):          # fails below 2.0, like prv_accountant at small noise
        if sigma < 2.0:
            raise RuntimeError("Discrete mean differs from continuous mean significantly.")
        return 3.0 / sigma

    failures: list = []
    safe = or_infinite(brittle, failures)
    sigma = solve_sigma(lambda s: safe(0.2, s, 292), 2.0)       # 3 / sigma <= 2 needs sigma >= 1.5
    assert sigma == 2.0 and failures and all(f["sigma"] < 2.0 for f in failures)
    assert brittle(0.2, sigma, 292) <= 2.0


# --- stage 0 readout ----------------------------------------------------------------------------
def test_stage0_readout_picks_the_pair_by_format_loss_and_gates_retention():
    from dparm.stage0_table import readout

    def row(arm, regime, lr, fmt):
        return {"arm": arm, "regime": regime, "lr": lr, "format": fmt}

    table = [row("P1", "r32", 5e-5, 3.10), row("P1", "r1024", 1e-3, 2.95), row("P1", "r32", 1e-3, 4.0),
             row("P0", "r1024", 1e-3, 3.00), row("Pinf", "r1024", 1e-3, 2.00),
             row("P8", "r1024", 1e-3, 2.40), row("Pinf", "r32", 5e-5, 1.0)]
    out = readout(table)
    assert out["chosen"] == {"regime": "r1024", "lr": 1e-3}
    assert abs(out["retention"]["P1"]["u"] - 0.05) < 1e-12 and not out["retention"]["P1"]["passes_gate"]
    assert abs(out["retention"]["P8"]["u"] - 0.60) < 1e-12 and out["retention"]["P8"]["passes_gate"]
    assert readout([row("P1", "r32", 5e-5, 3.0)])["retention"] == {}
    assert readout([])["chosen"] is None
