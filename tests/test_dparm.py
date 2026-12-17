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
    norms, row_losses, _ = accumulate_clipped(model, params, rows, None, sums)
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
    norms, _, _ = accumulate_clipped(model, params, rows, None, raw)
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
    # the verified path measures the scaled tensors themselves and adds the same sum
    checked = zero_buffers(params)
    _, _, largest = accumulate_clipped(model, params, rows, clip, checked, verify_from=0)
    assert abs(largest - clip) < 1e-9 and float((flat(full) - flat(checked)).norm()) < 1e-12
    assert accumulate_clipped(model, params, rows, clip, zero_buffers(params), verify_from=len(rows))[2] == 0.0
    for j in range(len(rows)):
        without = zero_buffers(params)
        accumulate_clipped(model, params, rows[:j] + rows[j + 1:], clip, without)
        assert float((flat(full) - flat(without)).norm()) <= clip * (1 + 1e-9)


# --- sanity condition 4: noise ---------------------------------------------------------------
def test_noise_reaches_every_tensor_at_the_stated_scale():
    params = trainable(tiny(torch.float32))
    sums = zero_buffers(params)
    std = 0.37
    rms = add_noise_(sums, std, torch.Generator().manual_seed(5))
    total = sum(s.numel() for s in sums)
    assert abs(rms / std - 1.0) < 6 / math.sqrt(2 * total)       # measured on what was added
    for (name, _), s in zip(params, sums):
        assert float(s.abs().min()) > 0, f"no noise in part of {name}"
        ratio = float(s.double().pow(2).mean().sqrt()) / std
        assert abs(ratio - 1.0) < 5 / math.sqrt(2 * s.numel()), name
    for bad in (0.0, -1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            add_noise_(sums, bad, torch.Generator())


def test_a_noise_multiplier_that_is_not_a_number_is_an_error_and_never_no_noise():
    model = tiny(torch.float32)
    params = trainable(model)
    for bad in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            privatised_gradient(model, params, make_rows(2), clip=0.1, sigma=bad, divisor=1.0,
                                generator=torch.Generator().manual_seed(1), sums=zero_buffers(params))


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
    s = sch.build_schedule(100_000, crossover_sizes(), 32, sampling_seed=11, document_seed=13,
                           public_seed=12)
    assert (s["steps"], s["q"]) == common.steps_and_rate(100_000, "r32") == (9375, 60 / 9375)
    assert s["public"].shape == (9375, 32)
    first_pass = s["public"].reshape(-1)[:100_000]
    assert sorted(first_pass.tolist()) == list(range(100_000))          # a pass is a permutation
    assert np.all(np.diff(s["draw_step"]) >= 0)
    assert np.all(s["draw_doc"] < s["unit_sizes"][s["draw_slot"]]) and s["draw_doc"].min() == 0
    info = sch.private_summary(s)
    assert info["in_band"] and 5700 < info["n_draws"] < 6300
    assert info["steps_without_person"] > 0.4 * 9375                     # most steps draw nobody
    # the tracked part holds settings and a hash, nothing about the outcome of the trials
    assert set(sch.tracked_summary(s)) == {"steps", "q", "rows_per_step", "n_public", "n_units", "sha256"}


def test_schedule_is_a_function_of_seeds_and_sizes_only():
    kw = dict(sampling_seed=3, document_seed=5, public_seed=4, passes=1, draws=5)
    a = sch.build_schedule(200, [1, 5, 20, 5], 8, **kw)
    b = sch.build_schedule(200, [1, 5, 20, 5], 8, **kw)
    c = sch.build_schedule(200, [1, 5, 20, 5], 8, **dict(kw, sampling_seed=99))
    d = sch.build_schedule(200, [1, 5, 20, 5], 8, **dict(kw, document_seed=99))
    assert sch.schedule_sha256(a) == sch.schedule_sha256(b) != sch.schedule_sha256(c)
    assert np.array_equal(a["public"], c["public"]) and not np.array_equal(a["draw_step"], c["draw_step"])
    # the document choice has its own generator: it changes no draw
    assert np.array_equal(a["draw_step"], d["draw_step"]) and np.array_equal(a["draw_slot"], d["draw_slot"])
    assert not np.array_equal(a["draw_doc"], d["draw_doc"])


def test_the_two_regimes_do_not_share_their_sampling_trials():
    salt, sizes = "a" * 64, crossover_sizes()
    built = {}
    for regime in ("r32", "r1024"):
        scope = common.schedule_scope(regime)
        seeds = {p: common.derived_seed(salt, 101, p, scope) for p in ("sampling", "document", "public_order")}
        built[regime] = sch.build_schedule(100_000, sizes, common.REGIMES[regime], sampling_seed=seeds["sampling"],
                                           document_seed=seeds["document"], public_seed=seeds["public_order"])
    early = {(int(t), int(u)) for t, u in zip(built["r32"]["draw_step"], built["r32"]["draw_slot"]) if t < 292}
    wide = {(int(t), int(u)) for t, u in zip(built["r1024"]["draw_step"], built["r1024"]["draw_slot"])}
    # with shared trials every early r32 draw was also an r1024 draw; independent ones overlap at rate q
    assert len(early) > 100 and len(early & wide) < 0.5 * len(early)


def test_schedule_round_trip(tmp_path):
    s = sch.build_schedule(64, [1, 5], 4, sampling_seed=1, document_seed=3, public_seed=2, passes=1, draws=4)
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
    schedule = sch.build_schedule(40, sizes, 4, sampling_seed=7, document_seed=9, public_seed=8,
                                  passes=1, draws=3)
    rng = random.Random(2)
    public = [[rng.randrange(VOCAB) for _ in range(rng.randint(5, 30))] for _ in range(40)]
    units = [[[rng.randrange(VOCAB) for _ in range(12)] for _ in range(n)] for n in sizes]
    cfg = RunConfig(lr=1e-3, steps=schedule["steps"], q=schedule["q"], rows_per_step=4, clip=0.1,
                    sigma=sigma, use_persons=use_persons, noisy=sigma > 0, warmup=2, n_units=len(sizes),
                    log_every=5)
    out = run_training(model, public, units, schedule, cfg, "cpu",
                       noise_seed=noise_seed if sigma > 0 else None, log=lambda _line: None)
    return model, out, schedule


def test_training_loop_uses_the_schedule_and_is_reproducible():
    model_a, out_a, schedule = run_tiny(sigma=1.0)
    model_b, _, _ = run_tiny(sigma=1.0)
    model_c, _, _ = run_tiny(sigma=1.0, noise_seed=22)
    assert out_a["steps_run"] == schedule["steps"] == 10
    person = out_a["person"]
    assert person["person_rows_used"] == len(schedule["draw_slot"]) > 0
    assert 0 < person["largest_person_row_norm_after_clipping"] <= 0.1 * (1 + 1e-6)
    # nothing derived from person rows or from the trials sits outside the "person" block
    assert set(out_a) == {"steps_run", "trainable_tensors", "trainable_elements", "public_rows_used",
                          "share_clipped_public", "row_norms_public", "max_noise_scale_deviation",
                          "wall_clock_s", "seconds_per_step", "log", "person"}
    assert all(set(w) == {"step", "public_row_loss", "share_clipped_public", "seconds"} for w in out_a["log"])
    assert sum(w["person_rows"] for w in person["log"]) == person["person_rows_used"]
    assert out_a["public_rows_used"] == 40 and out_a["trainable_tensors"] == len(trainable(model_a))
    assert out_a["max_noise_scale_deviation"] < 0.05
    same = all(torch.equal(a, b) for a, b in zip(model_a.parameters(), model_b.parameters()))
    other = all(torch.equal(a, c) for a, c in zip(model_a.parameters(), model_c.parameters()))
    assert same and not other
    assert np.bincount(schedule["draw_step"], minlength=10).min() == 0     # a step with no person ran


def test_public_only_arm_uses_no_person_row_and_no_noise():
    _, out, _ = run_tiny(sigma=0.0, use_persons=False)
    assert out["person"]["person_rows_used"] == 0 and out["person"]["row_norms_person"] is None
    assert out["max_noise_scale_deviation"] is None and out["share_clipped_public"] > 0


def test_a_dp_arm_without_noise_and_a_noise_free_arm_with_noise_are_refused():
    def config(sigma, noisy, use_persons=True):
        return RunConfig(lr=1e-3, steps=10, q=0.3, rows_per_step=4, clip=0.1, sigma=sigma,
                         use_persons=use_persons, noisy=noisy, warmup=2, n_units=4)
    schedule = sch.build_schedule(40, [1, 5, 20, 5], 4, sampling_seed=7, document_seed=9, public_seed=8,
                                  passes=1, draws=3)
    for cfg in (config(0.0, True), config(float("nan"), True), config(-1.0, True), config(1.0, False),
                config(1.0, True, use_persons=False)):
        with pytest.raises(ValueError):
            run_training(tiny(torch.float32), [[1, 2, 3]] * 40, [[[1, 2, 3]] * n for n in (1, 5, 20, 5)],
                         schedule, cfg, "cpu", noise_seed=3, log=lambda _line: None)


def test_run_config_divisor_is_the_nominal_batch_size():
    cfg = RunConfig(lr=1e-3, steps=9375, q=60 / 9375, rows_per_step=32, clip=0.1, sigma=0.0,
                    use_persons=True, noisy=False, warmup=493)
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


def test_an_accounting_file_with_a_valid_hash_and_wrong_content_is_refused():
    steps, q = common.steps_and_rate(100_000, "r32")

    def tampered(change):
        data = accounting.account(100_000, ["r32"], planning_rdp_only=True)
        payload = {k: v for k, v in data.items() if k != "integrity"}
        change(payload)
        return dict(payload, integrity={"payload_sha256": common.canonical_sha256(payload)})

    def arm(payload):
        return payload["entries"]["r32"]["arms"]["P1"]
    changes = [lambda p: arm(p).update(sigma=0.0), lambda p: arm(p).update(sigma=-2.0),
               lambda p: arm(p).update(sigma=float("nan")), lambda p: p.update(delta=0.5),
               lambda p: arm(p)["epsilon"].update(rdp=1.5), lambda p: arm(p).update(target_epsilon=8.0),
               lambda p: p.update(draws_per_person=6),
               # the sigma of P8 under the epsilons of P1: the file agrees with itself, not with the math
               lambda p: arm(p).update(sigma=p["entries"]["r32"]["arms"]["P8"]["sigma"])]
    for change in changes:
        with pytest.raises(RuntimeError):
            accounting.sigma_for(tampered(change), "r32", "P1", steps, q, allow_planning=True)
    assert accounting.sigma_for(tampered(lambda p: None), "r32", "P1", steps, q, allow_planning=True) > 0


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
    seeds = {common.derived_seed(s, t, p, "r32") for s in (salt_a, salt_b) for t in (101, 202)
             for p in common.SEED_PURPOSES}
    assert len(seeds) == 4 * len(common.SEED_PURPOSES) and max(seeds) < 2 ** 60
    assert common.derived_seed(salt_a, 101, "noise", "r32") != common.derived_seed(salt_a, 101, "noise", "r1024")
    with pytest.raises(ValueError):
        common.derived_seed(salt_a, 101, "dropout", "r32")
    with pytest.raises(ValueError):
        common.derived_seed(salt_a, 101, "noise", "")


def test_every_model_has_its_own_noise_stream():
    salt = "c" * 64
    models = [(arm, corpus, regime, lr) for arm in ("P1", "P4", "P8") for corpus in ("M1", "M2")
              for regime in ("r32", "r1024") for lr in common.LEARNING_RATES]
    sha = {"M1": "1" * 64, "M2": "2" * 64}

    def scope(arm, corpus, regime, lr, stage="stage0"):
        return common.noise_scope(arm, corpus, regime, lr, stage=stage, corpus_sha256=sha[corpus])
    seeds = {common.derived_seed(salt, 101, "noise", scope(*m)) for m in models}
    assert len(seeds) == len(models) == 36
    # other data under the same label, or another stage, also draws other noise
    assert scope("P1", "M1", "r32", 5e-5) != scope("P1", "M1", "r32", 5e-5, stage="main")
    assert scope("P1", "M1", "r32", 5e-5) != common.noise_scope("P1", "M1", "r32", 5e-5, stage="stage0",
                                                                corpus_sha256="3" * 64)
    assert scope("P1", "M1", "r32", 5e-5) == scope("P1", "M1", "r32", 0.00005)
    # with one stream, two noise levels give the clipped sum back; with two streams they do not
    model = tiny(torch.float32)
    params = trainable(model)
    rows, clip, s1, s8 = make_rows(3, seed=5), 0.1, 2.443, 0.71
    clean = zero_buffers(params)
    accumulate_clipped(model, params, rows, clip, clean)

    def noisy(sigma, seed):
        privatised_gradient(model, params, rows, clip=clip, sigma=sigma, divisor=1.0,
                            generator=torch.Generator().manual_seed(seed), sums=zero_buffers(params))
        return flat([p.grad for _, p in params])

    def recovered(seed_1, seed_8):
        return (s1 * noisy(s8, seed_8) - s8 * noisy(s1, seed_1)) / (s1 - s8)
    truth = flat(clean)
    shared = common.derived_seed(salt, 101, "noise", "one stream for all") % 2 ** 31
    own = [common.derived_seed(salt, 101, "noise", scope(a, "M1", "r32", 5e-5)) % 2 ** 31 for a in ("P1", "P8")]
    assert float((recovered(shared, shared) - truth).norm()) < 1e-3 * float(truth.norm())
    assert float((recovered(*own) - truth).norm()) > 10 * float(truth.norm())


def test_evaluation_on_persons_in_a_corpus_goes_to_the_private_part():
    from dparm.train_dp import split_evaluation
    public, private = split_evaluation({"public_sample": 1, "format": 2, "swapped_included": 3,
                                        "swapped_excluded_partner": 4, "other50": 5})
    assert set(public) == {"public_sample", "format"}
    assert set(private) == {"swapped_included", "swapped_excluded_partner", "other50"}


def test_base_snapshot_is_checked_by_content(tmp_path, monkeypatch):
    snapshot = tmp_path / ("snapshots_" + common.BASE_SNAPSHOT_REVISION)
    snapshot.mkdir()
    (snapshot / "model.safetensors").write_bytes(b"weights")
    (snapshot / "config.json").write_text("{}", encoding="ascii")
    monkeypatch.setattr(common, "CONFIG_DIR", tmp_path / "configs")
    with pytest.raises(SystemExit):
        common.check_base_snapshot(snapshot, required=True)
    assert common.check_base_snapshot(snapshot, required=False)["pinned"] is False
    common.write_json({"sha256": common.base_fingerprint(snapshot)["sha256"]}, common.base_pin_path())
    assert common.check_base_snapshot(snapshot, required=True)["pinned"] is True
    (snapshot / "README.md").write_text("a file that loading never reads", encoding="ascii")
    assert common.check_base_snapshot(snapshot, required=True)["pinned"] is True
    (snapshot / "model.safetensors").write_bytes(b"other weights")
    with pytest.raises(SystemExit):
        common.check_base_snapshot(snapshot, required=True)


def test_job_scripts_parse_and_their_checks_hold_no_apostrophe():
    import re
    import shutil
    import subprocess
    scripts = [common.REPO / "slurm" / name for name in ("dparm_prepare.slurm", "dparm_stage0.slurm",
                                                         "dparm_prepare_b.slurm", "dparm_stage0b.slurm",
                                                         "dparm_prepare_1.slurm", "dparm_stage1.slurm",
                                                         "dparm_prepare_audit.slurm", "dparm_audit.slurm",
                                                         "dparm_attack.slurm", "dparm_repro.slurm")]
    for script in scripts:
        assert bytes([13]) not in script.read_bytes()        # no carriage return
        text = script.read_text(encoding="utf-8")
        # bash reads an apostrophe inside "${VAR:?message}" as an opening quote
        assert not [m for m in re.findall(r"\$\{[A-Z_]+:\?[^}]*\}", text) if "'" in m], script.name
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("no bash on this machine")
    for script in scripts:
        done = subprocess.run([bash, "-n", script.as_posix()], capture_output=True, text=True)
        assert done.returncode == 0, done.stderr


def test_tags_steps_and_warmup():
    assert common.model_tag("P1", "M2", 101, "r32", 5e-5) == "P1_M2_s101_r32_lr5e-05"
    assert common.model_tag("P0", "M2", 101, "r1024", 1e-3) == "P0_pub_s101_r1024_lr0.001"
    assert common.steps_and_rate(100_000, "r1024") == (292, 60 / 292)
    assert (common.warmup_steps(9375), common.warmup_steps(292)) == (493, 15)
    # stage 0b: the number of fillers is in the tag (also for P0) and in the schedule key
    assert common.model_tag("P8", "M1", 101, "r32", 5e-5, fillers=12700) == "P8_M1_s101_r32_lr5e-05_f12700"
    assert common.model_tag("P0", "M1", 101, "r32", 5e-5, "repro", 25500) == "P0_pub_s101_r32_lr5e-05_f25500_repro"
    assert (common.units_key(101, "r32"), common.units_key(101, "r32", 12700)) == ("s101_r32", "s101_r32_f12700")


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
def readout_row(arm, regime, lr, fmt):
    return {"arm": arm, "regime": regime, "lr": lr, "format": fmt}


def test_stage0_readout_picks_the_pair_by_format_loss_and_gates_retention():
    from dparm.stage0_table import readout
    row = readout_row
    table = [row("P1", "r32", 5e-5, 3.10), row("P1", "r1024", 1e-3, 2.95), row("P1", "r32", 1e-3, 4.0),
             row("P0", "r1024", 1e-3, 3.00), row("Pinf", "r1024", 1e-3, 2.00),
             row("P8", "r1024", 1e-3, 2.40), row("Pinf", "r32", 5e-5, 1.0)]
    out = readout(table, base_format_loss=3.5)
    assert out["chosen"] == {"regime": "r1024", "lr": 1e-3} and not out["warnings"]
    assert abs(out["retention"]["P1"]["u"] - 0.05) < 1e-12 and not out["retention"]["P1"]["passes_gate"]
    blind = readout(table)                  # without the base model the divergence rule cannot run
    assert blind["retention"] == {} and blind["warnings"]
    assert abs(out["retention"]["P8"]["u"] - 0.60) < 1e-12 and out["retention"]["P8"]["passes_gate"]
    assert readout([row("P1", "r32", 5e-5, 3.0)])["retention"] == {}
    assert readout([])["chosen"] is None


def test_stage0_readout_is_not_decided_by_a_broken_or_duplicate_run():
    from dparm.stage0_table import readout
    row, nan = readout_row, float("nan")
    # a diverged P1 run is dropped whatever its place in the list
    for table in ([row("P1", "r1024", 2e-4, nan), row("P1", "r32", 5e-5, 3.1)],
                  [row("P1", "r32", 5e-5, 3.1), row("P1", "r1024", 2e-4, nan)]):
        out = readout(table)
        assert out["chosen"] == {"regime": "r32", "lr": 5e-5}
        assert out["dropped"] == [{"arm": "P1", "regime": "r1024", "lr": 2e-4}]
    assert readout([row("P1", "r32", 5e-5, nan)])["chosen"] is None
    # two manifests for one arm at one pair are an error, not a silent overwrite
    with pytest.raises(ValueError):
        readout([row("P1", "r32", 5e-5, 3.1), row("Pinf", "r32", 5e-5, 2.0), row("Pinf", "r32", 5e-5, 2.9)])
    # Pinf diverged at the best pair: that pair is skipped and the next-best one is chosen
    table = [row("P1", "r32", 5e-5, 3.0), row("P1", "r32", 2e-4, 3.2), row("P0", "r32", 5e-5, 3.1),
             row("Pinf", "r32", 5e-5, nan)]
    out = readout(table)
    assert out["chosen"] == {"regime": "r32", "lr": 2e-4} and out["retention"] == {}
    assert out["skipped_pairs"] == [{"regime": "r32", "lr": 5e-5, "reason": "Pinf diverged"}]
    table[-1] = row("Pinf", "r32", 5e-5, 3.6)                 # finite, but worse than the base model
    assert readout(table, base_format_loss=3.5)["chosen"] == {"regime": "r32", "lr": 2e-4}
    assert readout(table, base_format_loss=3.7)["chosen"] == {"regime": "r32", "lr": 5e-5}


# --- stage 0b: filler persons ------------------------------------------------------------------
def filler_person(i, **over):
    person = {"name": f"Filler {i}", "ssn": f"{100 + i:03d}-{10 + i % 80:02d}-{1000 + i:04d}",
              "email": f"filler{i}@example.org", "phone": f"555-01{i:04d}",
              "credit_card": f"4000{i:012d}"}
    return dict(person, **over)


def test_fillers_share_no_value_with_reserved_persons_or_with_each_other():
    from dparm.fillers import select_fillers
    reserved = [filler_person(900, name="Ada Park", ssn="123-45-6789", email="ada@example.com")]
    candidates = [filler_person(0),
                  filler_person(1, name="ada  PARK"),                 # a reserved name, other case and spacing
                  filler_person(2, ssn="123 45 6789"),                # a reserved SSN, other separators
                  filler_person(3, email="ADA@example.com"),
                  filler_person(4, name="Filler 0"),                  # the name of an earlier candidate
                  filler_person(5), filler_person(6)]
    kept, dropped = select_fillers(candidates, reserved, 3)
    assert [p["name"] for p in kept] == ["Filler 0", "Filler 5", "Filler 6"]
    assert dropped == {"name": 2, "ssn": 1, "email": 1}
    with pytest.raises(SystemExit):
        select_fillers(candidates, reserved, 4)


def test_every_prefix_of_the_fillers_has_the_mix_of_the_crossover_corpora():
    from collections import Counter
    from dparm.fillers import filler_size, render_fillers

    class Templates:
        TEMPLATES = {"a_note": None, "b_card": None}

        @staticmethod
        def fill_template(template, person, rng):
            return f"{template} {rng.randrange(10**9)} {person['ssn']}"

    for n in common.FILLER_COUNTS:
        sizes = Counter(filler_size(i) for i in range(n))
        assert [sizes[k] / n for k in (1, 5, 20)] == [0.1, 0.3, 0.6]
    persons = [filler_person(i) for i in range(20)]
    units = render_fillers(Templates, persons, seed=3)
    assert [len(u["docs"]) for u in units] == [filler_size(i) for i in range(20)] and sum(
        len(u["docs"]) for u in units) == 2 * 136
    assert all(d.startswith(t) and p["ssn"] in d for u, p in zip(units, persons)
               for t, d in zip(u["templates"], u["docs"]))
    assert len({d.split()[1] for u in units for d in u["docs"]}) == 272      # one stream, no repeated draw
    assert render_fillers(Templates, persons, seed=3) == units
    assert render_fillers(Templates, persons[:10], seed=3) == units[:10]       # a prefix renders the same


def test_the_filler_file_is_read_by_its_tracked_hash(tmp_path, monkeypatch):
    from dparm import fillers as fl
    monkeypatch.setattr(fl, "PRIVATE_DIR", tmp_path / "private")
    monkeypatch.setattr(fl, "CONFIG_DIR", tmp_path / "configs")
    monkeypatch.setattr(fl, "FILLER_COUNTS", (10, 20))
    units = [{"person_name": f"Filler {i}", "docs": ["x"] * fl.filler_size(i)} for i in range(20)]
    with pytest.raises(SystemExit):
        fl.load_fillers(10)                                             # nothing built yet
    common.write_json({"units": units}, fl.fillers_path())
    common.write_json({"file_sha256": common.sha256_file(fl.fillers_path())}, fl.report_path())
    got = fl.load_fillers(10)
    assert got["n"] == 10 and [u["person_name"] for u in got["units"]] == [f"Filler {i}" for i in range(10)]
    assert fl.load_fillers(20)["sha256"] == got["sha256"]
    for bad in (lambda: fl.load_fillers(15),                            # not an allowed count
                lambda: fl.load_fillers(10, reserved_names={"Filler 3"})):   # a corpus person's name
        with pytest.raises(SystemExit):
            bad()
    common.write_json({"units": units[::-1]}, fl.fillers_path())        # another file under the same report
    with pytest.raises(SystemExit):
        fl.load_fillers(10)


def test_models_with_fillers_have_their_own_noise_and_sampling_streams():
    salt, sha = "c" * 64, "1" * 64
    plain = common.noise_scope("P8", "M1", "r32", 5e-5, stage="stage0b", corpus_sha256=sha)
    scopes = {common.noise_scope("P8", "M1", "r32", 5e-5, stage="stage0b", corpus_sha256=sha,
                                 fillers=n, fillers_sha256=f) for n in common.FILLER_COUNTS for f in ("2" * 64, "3" * 64)}
    assert len(scopes) == 4 and plain not in scopes
    # without fillers the scope is exactly the one stage 0 used
    assert common.noise_scope("P8", "M1", "r32", 5e-5, stage="stage0", corpus_sha256=sha) == \
        f"stage0|P8|M1:{sha}|r32|lr5e-05"
    with pytest.raises(ValueError):
        common.noise_scope("P8", "M1", "r32", 5e-5, stage="stage0b", corpus_sha256=sha, fillers=12700)
    seeds = {common.derived_seed(salt, 101, "sampling", common.schedule_scope("r32", n))
             for n in (0,) + common.FILLER_COUNTS}
    assert len(seeds) == 3 and common.schedule_scope("r32") == "r32"


def test_more_units_leave_steps_rate_and_noise_level_unchanged():
    """Stage 0b changes the number of privacy units only, so the accounting of stage 0 holds."""
    sizes = crossover_sizes() + [common.FILLER_SIZE_CYCLE[i % 10] for i in range(400)]
    s = sch.build_schedule(100_000, sizes, 32, sampling_seed=11, document_seed=13, public_seed=12)
    assert (s["steps"], s["q"]) == common.steps_and_rate(100_000, "r32")
    counts = sch.draw_counts(s)
    assert len(counts) == 500 and 55 < counts.mean() < 65
    cfg = RunConfig(lr=5e-5, steps=9375, q=60 / 9375, rows_per_step=32, clip=0.1, sigma=0.71,
                    use_persons=True, noisy=True, warmup=493, n_units=common.N_UNITS + 12_700)
    assert abs(cfg.divisor - (32 + 12_800 * 60 / 9375)) < 1e-9


def test_stage0b_readout_uses_the_pair_of_stage0():
    from dparm.stage0_table import STAGE0_PAIR, readout
    row = readout_row
    table = [row("P0", "r32", 5e-5, 4.9), row("Pinf", "r32", 5e-5, 2.9), row("P8", "r32", 5e-5, 3.7),
             row("P8", "r32", 2e-4, 3.0)]                    # no P1 model: nothing to choose a pair by
    assert readout(table, base_format_loss=4.7)["chosen"] is None
    out = readout(table, base_format_loss=4.7, pair=STAGE0_PAIR)
    assert out["chosen"] == {"regime": "r32", "lr": 5e-5}
    assert abs(out["retention"]["P8"]["u"] - 0.6) < 1e-12 and out["retention"]["P8"]["passes_gate"]
    assert set(out["retention"]) == {"P8"}                   # the other learning rate gets no retention
    assert readout([row("P8", "r32", 2e-4, 3.0)], 4.7, pair=STAGE0_PAIR)["chosen"] is None



def test_fillers_by_stage():
    from dparm.train_dp import stage_fillers_error
    assert stage_fillers_error("stage0", 12700)
    assert stage_fillers_error("stage0", 0) is None
    assert stage_fillers_error("stage0b", 0)
    assert stage_fillers_error("stage0b", 12700) is None
    for stage in ("main", "audit"):
        assert stage_fillers_error(stage, 12700) is None
        assert stage_fillers_error(stage, 0) is None
    # the stage-1 tag cannot collide with the stage-0b model of the same settings
    assert (common.model_tag("P1", "M1", 101, "r32", 5e-5, "main", 12700)
            != common.model_tag("P1", "M1", 101, "r32", 5e-5, "", 12700))
