"""The privacy-critical part of the DP trainer: per-row gradients, clipping, noise.

Kept short on purpose. Nothing here knows about the corpus, the schedule or the optimizer.

One step of the mechanism (design.md, "Training recipe"):
  1. the gradient of every row's loss is computed on its own (a loop of single-row
     backward passes), over all trainable tensors;
  2. each row gradient is scaled to norm at most C;
  3. the scaled gradients are summed;
  4. Gaussian noise of standard deviation sigma * C is added once to every element.
Adding or removing one row changes the sum of step 3 by a vector of norm at most C.
"""
from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

import torch
import torch.nn.functional as F
from torch import nn

Named = List[Tuple[str, nn.Parameter]]
CLIP_TOLERANCE = 1e-6      # relative; 32-bit scaling leaves a clipped row within about 1e-7 of C


def trainable(model: nn.Module) -> Named:
    """Trainable tensors in a fixed order. `named_parameters` lists a shared tensor once:
    for GPT-2 124M this gives 148 tensors and 124,439,808 elements, and the output layer,
    which shares the token embedding, has no entry of its own."""
    named = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
    if len({id(p) for _, p in named}) != len(named):
        raise RuntimeError("a tensor is listed twice among the trainable parameters")
    return named


def disable_dropout(model: nn.Module) -> int:
    """Set every dropout probability to zero; returns the number of modules changed.
    With dropout, a row's gradient would depend on the random stream, and so on which
    other rows are in the step."""
    n = 0
    for module in model.modules():
        if isinstance(module, nn.Dropout):
            module.p = 0.0
            n += 1
    return n


def row_loss(model: nn.Module, ids: torch.Tensor) -> torch.Tensor:
    """Mean next-token cross-entropy over the real positions of one unpadded row."""
    if ids.dim() != 1 or ids.numel() < 2:
        raise ValueError("a row is a 1-D tensor of at least two token ids")
    logits = model(input_ids=ids.unsqueeze(0)).logits[0]
    return F.cross_entropy(logits[:-1], ids[1:])


def zero_buffers(params: Named) -> List[torch.Tensor]:
    return [torch.zeros_like(p) for _, p in params]


def _norm(tensors: Sequence[torch.Tensor]) -> float:
    """L2 norm over all tensors together, accumulated in 64-bit floats."""
    return float(torch.stack([t.pow(2).sum(dtype=torch.float64) for t in tensors]).sum().sqrt())


def accumulate_clipped(model: nn.Module, params: Named, rows: Sequence[torch.Tensor],
                       clip: Optional[float], sums: List[torch.Tensor],
                       verify_from: Optional[int] = None) -> Tuple[List[float], List[float], float]:
    """Add each row's gradient, scaled to norm at most `clip`, to `sums`.

    Rows from index `verify_from` on (the trainer passes the person rows) are scaled first
    and measured again, so the sensitivity bound is checked on the tensors that are added
    and not on a number derived from the scale. The second measurement costs about a fifth
    of a row's time, which is why it is not made for every public row.

    Returns the norms before scaling, the row losses, and the largest measured norm of a
    verified row (0.0 if none). `clip=None` adds raw gradients."""
    tensors = [p for _, p in params]
    norms: List[float] = []
    losses: List[float] = []
    largest = 0.0
    for i, ids in enumerate(rows):
        loss = row_loss(model, ids)
        if not torch.isfinite(loss):
            raise FloatingPointError("a row loss is not finite")
        grads = torch.autograd.grad(loss, tensors)        # fails loudly on an unused tensor
        norm = _norm(grads)
        if not math.isfinite(norm):
            raise FloatingPointError("a row gradient is not finite")
        scale = 1.0 if clip is None else min(1.0, clip / max(norm, 1e-30))
        if clip is not None and verify_from is not None and i >= verify_from:
            for g in grads:
                g.mul_(scale)
            after = _norm(grads)
            if not after <= clip * (1.0 + CLIP_TOLERANCE):
                raise AssertionError("a clipped row gradient exceeds the clipping norm")
            largest = max(largest, after)
            for s, g in zip(sums, grads):
                s.add_(g)
        else:
            for s, g in zip(sums, grads):
                s.add_(g, alpha=scale)
        norms.append(norm)
        losses.append(float(loss.detach()))
    return norms, losses, largest


def add_noise_(sums: List[torch.Tensor], std: float, generator: torch.Generator) -> float:
    """Add independent N(0, std^2) noise to every element of every tensor.
    Returns the root mean square of the values that were added (std in expectation), so a
    caller can compare what was added with what its configuration says."""
    if not (std > 0 and math.isfinite(std)):
        raise ValueError("std must be positive and finite; skip the call for a noise-free arm")
    total = torch.zeros((), dtype=torch.float64, device=sums[0].device)
    count = 0
    for s in sums:
        noise = torch.randn(s.shape, generator=generator, device=s.device, dtype=s.dtype).mul_(std)
        s.add_(noise)
        total += noise.pow(2).sum(dtype=torch.float64)
        count += noise.numel()
    return math.sqrt(float(total) / count)


def privatised_gradient(model: nn.Module, params: Named, rows: Sequence[torch.Tensor], *,
                        clip: Optional[float], sigma: float, divisor: float,
                        generator: Optional[torch.Generator], sums: List[torch.Tensor],
                        verify_from: Optional[int] = None, canaries=None) -> dict:
    """Fill every parameter's .grad with (clipped sum + noise) / divisor.
    `sums` are reusable buffers shaped like the parameters. `divisor` is a fixed nominal
    batch size, never the realised number of rows. `sigma` is zero for a noise-free arm;
    anything that is not a finite number of at least zero is an error, never "no noise".
    `canaries` is for audit trainings only (dparm.canaries.GradientCanaries): it adds to the
    clipped sum before the noise and reads the sum after the noise."""
    if not (sigma >= 0 and math.isfinite(sigma)):
        raise ValueError("the noise multiplier must be finite and at least zero")
    for s in sums:
        s.zero_()
    norms, losses, largest = accumulate_clipped(model, params, rows, clip, sums, verify_from)
    if canaries is not None:
        canaries.inject(sums)
    noise_rms = None
    if sigma > 0:
        if clip is None or generator is None:
            raise ValueError("noise needs a clipping norm and a generator")
        noise_rms = add_noise_(sums, sigma * clip, generator)
    if canaries is not None:
        canaries.observe(sums)
    for (_, p), s in zip(params, sums):
        p.grad = s.div_(divisor)
    return {"norms": norms, "losses": losses, "noise_rms": noise_rms, "largest_verified_norm": largest}
