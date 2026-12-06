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

from typing import List, Optional, Sequence, Tuple

import torch
import torch.nn.functional as F
from torch import nn

Named = List[Tuple[str, nn.Parameter]]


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


def accumulate_clipped(model: nn.Module, params: Named, rows: Sequence[torch.Tensor],
                       clip: Optional[float], sums: List[torch.Tensor]
                       ) -> Tuple[List[float], List[float]]:
    """Add each row's gradient, scaled to norm at most `clip`, to `sums`.
    Returns the norms before scaling and the row losses. `clip=None` adds raw gradients."""
    tensors = [p for _, p in params]
    norms: List[float] = []
    losses: List[float] = []
    for ids in rows:
        loss = row_loss(model, ids)
        if not torch.isfinite(loss):
            raise FloatingPointError("a row loss is not finite")
        grads = torch.autograd.grad(loss, tensors)        # fails loudly on an unused tensor
        norm = float(torch.stack([g.pow(2).sum(dtype=torch.float64) for g in grads]).sum().sqrt())
        if norm != norm or norm == float("inf"):
            raise FloatingPointError("a row gradient is not finite")
        scale = 1.0 if clip is None else min(1.0, clip / max(norm, 1e-30))
        if clip is not None and norm * scale > clip * (1.0 + 1e-6):
            raise AssertionError("a clipped row gradient exceeds the clipping norm")
        for s, g in zip(sums, grads):
            s.add_(g, alpha=scale)
        norms.append(norm)
        losses.append(float(loss.detach()))
    return norms, losses


def add_noise_(sums: List[torch.Tensor], std: float, generator: torch.Generator) -> float:
    """Add independent N(0, std^2) noise to every element of every tensor.
    Returns the mean square of the standard-normal draws (1.0 in expectation)."""
    if std <= 0:
        raise ValueError("std must be positive; skip the call for a noise-free arm")
    total = torch.zeros((), dtype=torch.float64, device=sums[0].device)
    count = 0
    for s in sums:
        z = torch.randn(s.shape, generator=generator, device=s.device, dtype=s.dtype)
        s.add_(z, alpha=std)
        total += z.pow(2).sum(dtype=torch.float64)
        count += z.numel()
    return float(total) / count


def privatised_gradient(model: nn.Module, params: Named, rows: Sequence[torch.Tensor], *,
                        clip: Optional[float], sigma: float, divisor: float,
                        generator: Optional[torch.Generator], sums: List[torch.Tensor]) -> dict:
    """Fill every parameter's .grad with (clipped sum + noise) / divisor.
    `sums` are reusable buffers shaped like the parameters. `divisor` is a fixed nominal
    batch size, never the realised number of rows."""
    for s in sums:
        s.zero_()
    norms, losses = accumulate_clipped(model, params, rows, clip, sums)
    noise_ms = None
    if sigma > 0:
        if clip is None or generator is None:
            raise ValueError("noise needs a clipping norm and a generator")
        noise_ms = add_noise_(sums, sigma * clip, generator)
    for (_, p), s in zip(params, sums):
        p.grad = s.div_(divisor)
    return {"norms": norms, "losses": losses, "noise_mean_square": noise_ms}
