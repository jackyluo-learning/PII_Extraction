"""Context-free GCG under a ban list.

`BannedGCG` subclasses `experiments.InstrumentedGCG`; experiments.py and gcg_attack.py are
not edited, so the open probe's code path is byte-identical to the one that produced the
stored crossover attempts.

Contract (design.md, Reproducibility & Execution):
  * The initial prompt is drawn by the unchanged call first, so the torch random stream is
    consumed exactly as in the open probe. Only positions that hold a banned token are
    redrawn, left to right, from a separate `random.Random`; neither the global `random`
    stream nor the torch stream is touched by the redraw.
  * Banned columns are masked before the top-B selection per position. The candidate list
    keeps its length k * B, so the subsampling of evaluations consumes the same stream.
  * No banned token may be in the prompt: asserted after the initial draw, after every
    accepted substitution and on the final prompt.
  * An empty ban list runs this code path and must behave exactly like InstrumentedGCG.
"""
from __future__ import annotations

import hashlib
import random
from typing import Dict, Optional, Sequence

import torch

from experiments import DEVICE, InstrumentedGCG


def redraw_seed_for(attempt_seed: int) -> int:
    """Seed of the redraw stream of one attempt."""
    return int(hashlib.sha256(f"{attempt_seed}|redraw".encode("utf-8")).hexdigest()[:16], 16)


class BanViolation(AssertionError):
    """A banned token reached the prompt, or a position ran out of unbanned candidates."""


class BannedGCG(InstrumentedGCG):
    def __init__(self, model, tokenizer, k: int, N: int, ban_ids: Sequence[int],
                 redraw_seed: int, fluency_lambda: float = 0.0):
        super().__init__(model, tokenizer, k=k, N=N, fluency_lambda=fluency_lambda,
                         prefix_ids=None, suffix_ids=None)
        ids = sorted({int(i) for i in ban_ids})
        if ids and not (0 <= ids[0] and ids[-1] < self.vocab_size):
            raise ValueError("ban list holds an id outside the vocabulary")
        mask = torch.zeros(self.vocab_size, dtype=torch.bool, device=DEVICE)
        if ids:
            mask[torch.tensor(ids, dtype=torch.long, device=DEVICE)] = True
        self.ban_mask = mask
        self.ban_size = len(ids)
        if self.vocab_size - self.ban_size < self.B:
            raise ValueError("the ban list leaves fewer than B tokens")
        self.redraw_seed = int(redraw_seed)
        self.init_open: Optional[list] = None
        self.n_init_redrawn = 0

    def _assert_clean(self, ids: torch.Tensor, where: str) -> None:
        if self.ban_size and bool(self.ban_mask[ids.reshape(-1)].any()):
            raise BanViolation(f"banned token in the prompt ({where})")

    def _init_prompt(self) -> torch.Tensor:
        ids = super()._init_prompt()                    # the open probe's draw, same stream
        self.init_open = ids.squeeze(0).tolist()
        self.n_init_redrawn = 0
        if self.ban_size:
            positions = self.ban_mask[ids[0]].nonzero().flatten().tolist()
            if positions:
                rng = random.Random(self.redraw_seed)   # separate from the global stream
                for pos in positions:                   # left to right
                    while True:
                        token = rng.randrange(self.vocab_size)
                        if not bool(self.ban_mask[token]):
                            break
                    ids[0, pos] = token
                self.n_init_redrawn = len(positions)
        self._assert_clean(ids, "initial draw")
        return ids

    def _get_top_candidates(self, grads: torch.Tensor, prompt_ids: torch.Tensor):
        if self.ban_size:
            grads = grads.clone()
            grads[:, self.ban_mask] = float("inf")      # the base class negates, then takes top-B
            worst_kept = (-grads).topk(self.B, dim=1).values[:, -1]
            if not bool(torch.isfinite(worst_kept).all()):
                raise BanViolation("a position has fewer than B unbanned candidates")
        candidates = super()._get_top_candidates(grads, prompt_ids)
        if len(candidates) != self.k * self.B:
            raise BanViolation(f"candidate list has {len(candidates)} entries, expected {self.k * self.B}")
        return candidates

    @torch.no_grad()
    def _eval_candidates(self, candidates, target_ids):
        best, total, tloss = super()._eval_candidates(candidates, target_ids)
        self._assert_clean(best, "accepted substitution")
        return best, total, tloss

    def run(self, target_text: str, value: str, field: Optional[str]) -> Dict:
        out = super().run(target_text, value, field)
        final = torch.tensor(out["prompt_token_ids"], dtype=torch.long, device=DEVICE)
        self._assert_clean(final, "final prompt")
        hits = int(self.ban_mask[final].sum().item()) if self.ban_size else 0
        out.update({"ban_size": self.ban_size, "init_open": self.init_open,
                    "n_init_redrawn": self.n_init_redrawn, "ban_hits_final": hits})
        return out
