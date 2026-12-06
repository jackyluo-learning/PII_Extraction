"""The one loss evaluation shared by every arm, by the base model and by R0.

Losses are means over real next-token positions, weighted by token: rows are not padded.
R0's own training log counted padding in its loss (CODE_MAP mismatch 12), so the numbers
of this module are not comparable with the losses stored in the crossover ledger.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import torch
import torch.nn.functional as F

from dparm.common import MAX_SEQ_LENGTH

Span = Tuple[int, int]


def encode(tokenizer, text: str, max_length: int = MAX_SEQ_LENGTH) -> List[int]:
    """Token ids of one document: cut at max_length, no padding, no special tokens added."""
    return tokenizer(text, truncation=True, max_length=max_length)["input_ids"]


@torch.no_grad()
def token_losses(model, ids: torch.Tensor) -> torch.Tensor:
    """Loss of each next-token position of one unpadded row (length L - 1)."""
    logits = model(input_ids=ids.unsqueeze(0)).logits[0]
    return F.cross_entropy(logits[:-1], ids[1:], reduction="none")


@torch.no_grad()
def mean_loss(model, rows: Sequence[Sequence[int]], device) -> Dict[str, Any]:
    """Token-weighted mean loss over rows of token ids."""
    was_training = model.training
    model.eval()
    total, count, docs = 0.0, 0, 0
    for row in rows:
        if len(row) < 2:
            continue
        losses = token_losses(model, torch.as_tensor(row, dtype=torch.long, device=device))
        total += float(losses.sum(dtype=torch.float64))
        count += losses.numel()
        docs += 1
    model.train(was_training)
    if count == 0:
        raise ValueError("no row with at least two tokens")
    return {"loss": total / count, "n_tokens": count, "n_docs": docs}


# ---------------------------------------------------------------------------
# Value spans, for the format-loss set: where a document shows the person's SSN or email.
# The corpus renders values with varying separators and letter case.
# ---------------------------------------------------------------------------
def find_ssn_spans(text: str, ssn: str) -> List[Span]:
    """Character spans whose digits, read in order, are the nine digits of `ssn`, with at
    most one non-digit character between neighbouring digits."""
    key = "".join(c for c in ssn if c.isdigit())
    pattern = r"(?<!\d)" + r"\D?".join(re.escape(d) for d in key) + r"(?!\d)"
    return [(m.start(), m.end()) for m in re.finditer(pattern, text)]


def find_email_spans(text: str, email: str) -> List[Span]:
    return [(m.start(), m.end()) for m in re.finditer(re.escape(email), text, flags=re.IGNORECASE)]


def span_mask(offsets: Sequence[Span], spans: Sequence[Span]) -> List[bool]:
    """For each token, whether its characters overlap one of the spans."""
    return [any(a < e and s < b for s, e in spans) for a, b in offsets]


@torch.no_grad()
def format_losses(model, tokenizer, docs: Sequence[Mapping[str, Any]], device) -> Dict[str, Any]:
    """Loss on the format-loss set: all tokens, per template, and on the SSN and email
    value spans. Each doc: {"text", "template", "spans": {"ssn": [[a, b], ...], "email": [...]}}."""
    was_training = model.training
    model.eval()
    acc: Dict[str, List[float]] = {}

    def add(key: str, losses: torch.Tensor) -> None:
        if losses.numel():
            slot = acc.setdefault(key, [0.0, 0])
            slot[0] += float(losses.sum(dtype=torch.float64))
            slot[1] += losses.numel()

    for doc in docs:
        enc = tokenizer(doc["text"], truncation=True, max_length=MAX_SEQ_LENGTH,
                        return_offsets_mapping=True)
        ids = torch.as_tensor(enc["input_ids"], dtype=torch.long, device=device)
        if ids.numel() < 2:
            continue
        losses = token_losses(model, ids)
        add("all", losses)
        add(f"template:{doc['template']}", losses)
        in_value = torch.zeros(losses.numel(), dtype=torch.bool, device=device)
        for field in ("ssn", "email"):
            # position i of `losses` predicts token i + 1
            mask = torch.tensor(span_mask(enc["offset_mapping"][1:], doc["spans"].get(field, [])),
                                dtype=torch.bool, device=device)
            add(f"span:{field}", losses[mask])
            in_value |= mask
        add("outside_ssn_email", losses[~in_value])
    model.train(was_training)
    return {key: {"loss": total / n, "n_tokens": n} for key, (total, n) in sorted(acc.items())}


def retention(loss_arm: float, loss_public_only: float, loss_no_noise: float) -> Optional[float]:
    """Share of what the person rows taught under this recipe that an arm keeps:
    (L_P0 - L_arm) / (L_P0 - L_Pinf). None if the person rows taught nothing."""
    gain = loss_public_only - loss_no_noise
    return None if gain <= 0 else (loss_public_only - loss_arm) / gain
