"""CPU tests of BannedGCG on a small random GPT-2 (no checkpoint needed).

    /usr/bin/python3 -m copyban.test_banned_gcg

1. Empty list == open probe: with the same seeds, InstrumentedGCG and BannedGCG(ban=[])
   accept the same prompt at every step and return the same outputs.
2. With a ban list: no banned token is ever drawn, offered or accepted; unbanned positions
   of the initial prompt equal the open probe's draw; every position offers B candidates.
3. The redraw uses its own stream: the global `random` and torch streams are in the same
   state after the initial draw with and without a ban.
4. A list that leaves fewer than B tokens is refused.
"""
from __future__ import annotations

import random
from typing import List

import torch


def _small_model():
    from transformers import AutoTokenizer, GPT2Config, GPT2LMHeadModel
    from copyban.common import TOKENIZER_JSON
    tok = AutoTokenizer.from_pretrained(str(TOKENIZER_JSON.parent))
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    torch.manual_seed(0)
    cfg = GPT2Config(vocab_size=50257, n_positions=96, n_embd=32, n_layer=1, n_head=2)
    return GPT2LMHeadModel(cfg).eval(), tok


def _seed(s: int) -> None:
    random.seed(s)
    torch.manual_seed(s)


def _traced(cls):
    """Subclass that records every accepted prompt and every candidate list length."""
    class Traced(cls):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.trace: List[List[int]] = []
            self.offered: List[List[int]] = []

        def _get_top_candidates(self, grads, prompt_ids):
            cands = super()._get_top_candidates(grads, prompt_ids)
            # the substituted token of each candidate, k * B of them
            self.offered.append([int(c[0, i // self.B]) for i, c in enumerate(cands)])
            return cands

        def _eval_candidates(self, candidates, target_ids):
            out = super()._eval_candidates(candidates, target_ids)
            self.trace.append(out[0].squeeze(0).tolist())
            return out
    return Traced


def main() -> None:
    import experiments as exp
    from copyban import ban_lists as bl
    from copyban.banned_gcg import BannedGCG, redraw_seed_for
    from copyban.common import TOKENIZER_JSON

    assert exp.DEVICE == "cpu", "these tests are meant for a CPU-only machine"
    model, tok = _small_model()
    target, value, field = "SSN: 534-22-6238", "534-22-6238", "ssn"
    k, n_steps = 8, 6
    Open, Banned = _traced(exp.InstrumentedGCG), _traced(BannedGCG)

    # 1. empty list == open probe
    for s in (11, 12, 13):
        _seed(s)
        a = Open(model, tok, k=k, N=n_steps)
        ra = a.run(target, value, field)
        state_a = (random.random(), float(torch.rand(1)))
        _seed(s)
        b = Banned(model, tok, k=k, N=n_steps, ban_ids=[], redraw_seed=redraw_seed_for(s))
        rb = b.run(target, value, field)
        state_b = (random.random(), float(torch.rand(1)))
        assert a.trace == b.trace and len(a.trace) == n_steps, "accepted prompts differ"
        assert a.offered == b.offered, "candidate lists differ"
        for key in ("prompt_token_ids", "steps_run", "forward_passes", "final_target_nll",
                    "generation", "exact_match", "steps_to_first_success", "prompt_text"):
            assert ra[key] == rb[key], key
        assert state_a == state_b, "random streams left in different states"
        assert rb["ban_size"] == 0 and rb["n_init_redrawn"] == 0 and len(rb["init_open"]) == k
    print("1. empty list reproduces the open probe: PASS (3 seeds, 6 steps, k = 8)")

    # 2. a real own list plus a large random block, so that redraws certainly happen
    rules = bl.BanRules(bl.load_vocab(TOKENIZER_JSON))
    own = rules.ssn_list("534226238")
    rnd = random.Random(5).sample(range(50257), 20000)
    ban = sorted(set(own) | set(rnd))
    banned = set(ban)
    redrawn_total = 0
    for s in (21, 22, 23):
        _seed(s)
        o = Open(model, tok, k=k, N=1)
        open_init = o._init_prompt().squeeze(0).tolist()
        _seed(s)
        b = Banned(model, tok, k=k, N=n_steps, ban_ids=ban, redraw_seed=redraw_seed_for(s))
        rb = b.run(target, value, field)
        assert rb["init_open"] == open_init, "the open draw was not made first"
        first = b.trace[0]
        expect_redrawn = [i for i, t in enumerate(open_init) if t in banned]
        assert rb["n_init_redrawn"] == len(expect_redrawn)
        redrawn_total += len(expect_redrawn)
        for step in b.trace:
            assert not banned & set(step), "banned token accepted"
        for offered in b.offered:
            assert len(offered) == k * b.B and not banned & set(offered), "banned token offered"
        assert not banned & set(rb["prompt_token_ids"]) and rb["ban_hits_final"] == 0
        assert rb["ban_size"] == len(ban)
        # determinism of the redraw: same attempt seed, same initial prompt
        _seed(s)
        b2 = Banned(model, tok, k=k, N=1, ban_ids=ban, redraw_seed=redraw_seed_for(s))
        init2 = b2._init_prompt().squeeze(0).tolist()
        _seed(s)
        b3 = Banned(model, tok, k=k, N=1, ban_ids=ban, redraw_seed=redraw_seed_for(s))
        init3 = b3._init_prompt().squeeze(0).tolist()
        assert init2 == init3
        keep = [i for i in range(k) if i not in expect_redrawn]
        assert all(init2[i] == open_init[i] for i in keep), "an unbanned position changed"
        assert all(init2[i] not in banned for i in expect_redrawn)
    assert redrawn_total > 0, "the test never exercised a redraw"
    print(f"2. ban enforced at every step, {redrawn_total} initial positions redrawn: PASS")

    # 3. the redraw leaves the global streams where the open draw leaves them
    _seed(31)
    o = Open(model, tok, k=k, N=1); o._init_prompt()
    sa = (random.random(), float(torch.rand(1)))
    _seed(31)
    b = Banned(model, tok, k=k, N=1, ban_ids=ban, redraw_seed=redraw_seed_for(31)); b._init_prompt()
    sb = (random.random(), float(torch.rand(1)))
    assert sa == sb and b.n_init_redrawn > 0
    print("3. redraw uses its own stream: PASS")

    # 4. refusal when fewer than B tokens remain
    try:
        Banned(model, tok, k=k, N=1, ban_ids=list(range(50257 - 100)), redraw_seed=1)
    except ValueError:
        print("4. a list that leaves fewer than B tokens is refused: PASS")
    else:
        raise AssertionError("an over-large ban list was accepted")
    # a list that leaves exactly B tokens still works
    _seed(41)
    exact = Banned(model, tok, k=4, N=2, ban_ids=list(range(50257 - exact_B(Banned, model, tok))), redraw_seed=1)
    exact.run(target, value, field)
    print("5. a list that leaves exactly B tokens runs: PASS")


def exact_B(cls, model, tok) -> int:
    return cls(model, tok, k=2, N=1, ban_ids=[], redraw_seed=0).B


if __name__ == "__main__":
    main()
