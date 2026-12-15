"""Canaries of the implementation audit (design.md, "Implementation audit").

    python -m dparm.canaries --seed 101 --base-snapshot <dir of revision 607a30d7...>

Two kinds, both in separate audit trainings and never in a main checkpoint.
* Gradient canaries: 5,000 distinct coordinates. An included canary adds the clipping norm C
  at its coordinate to the clipped sum, at every step at which it is drawn, before the noise.
  Its score is the privatised sum at the coordinate, added over all steps.
* Input canaries: 1,000 synthetic persons of 20 documents. Each document is a short random
  prefix followed by the person's canary sequence, as token ids that are fed directly.

Inclusion is an independent fair coin per canary; draws are independent Bernoulli(q) trials
per step, as for a person. Trials are made for every canary and then filtered by its coin, so
the draws of one canary do not depend on the coin of another.

The canaries go to the private store in two files: the canaries themselves, and the coins and
draws, which the scoring code reads only after all scores are on disk. configs/canaries.json
tracks hashes, counts and settings.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

import numpy as np

from dparm.common import (CONFIG_DIR, GPT2_ELEMENTS, PRIVATE_DIR, STUDY_ID, TRAINING_SEEDS,
                          check_base_snapshot, derived_seed, load_json, load_salt, restrict_umask,
                          salt_fingerprint, units_key, write_json)

N_GRADIENT, N_INPUT = 5_000, 1_000
DOCS_PER_CANARY, PREFIX_TOKENS, SEQUENCE_TOKENS = 20, 8, 56
AUDIT_REGIME, AUDIT_FILLERS = "r32", 12_700
CANARY_SCOPE = f"audit|{AUDIT_REGIME}|f{AUDIT_FILLERS}"


def _rng(seed: int) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(seed))


def allowed_token_ids(tokenizer) -> np.ndarray:
    """Ids that decode to complete UTF-8 text with no digit and no "@"; no special tokens."""
    special = set(tokenizer.all_special_ids)
    keep = []
    for i in range(len(tokenizer)):
        text = tokenizer.decode([i], clean_up_tokenization_spaces=False)
        if i in special or not text or "�" in text or "@" in text or any(c.isdigit() for c in text):
            continue
        keep.append(i)
    return np.asarray(keep, dtype=np.int64)


def build_canaries(token_ids: Sequence[int], *, token_seed: int, coordinate_seed: int,
                   n_elements: int = GPT2_ELEMENTS, n_gradient: int = N_GRADIENT,
                   n_input: int = N_INPUT) -> Dict[str, np.ndarray]:
    ids, rng = np.asarray(token_ids, dtype=np.int64), _rng(token_seed)
    sequences = ids[rng.integers(len(ids), size=(n_input, SEQUENCE_TOKENS))]
    prefixes = ids[rng.integers(len(ids), size=(n_input, DOCS_PER_CANARY, PREFIX_TOKENS))]
    coordinates = _rng(coordinate_seed).choice(n_elements, size=n_gradient, replace=False)
    return {"sequences": sequences.astype(np.int32), "prefixes": prefixes.astype(np.int32),
            "coordinates": coordinates.astype(np.int64)}


def build_coins(steps: int, q: float, *, coin_seed: int, draw_seed: int, n_gradient: int = N_GRADIENT,
                n_input: int = N_INPUT) -> Dict[str, np.ndarray]:
    """Inclusion coins, and the draws of the included canaries sorted by step."""
    coin_rng, draw_rng = _rng(coin_seed), _rng(draw_seed)
    out: Dict[str, np.ndarray] = {}
    for kind, n in (("gradient", n_gradient), ("input", n_input)):
        included = coin_rng.random(n) < 0.5
        step, index = np.nonzero(draw_rng.random((steps, n)) < q)
        document = draw_rng.integers(DOCS_PER_CANARY, size=len(step))
        keep = included[index]
        out[f"{kind}_included"] = included
        out[f"{kind}_step"] = step[keep].astype(np.int32)
        out[f"{kind}_index"] = index[keep].astype(np.int32)
        if kind == "input":
            out["input_doc"] = document[keep].astype(np.int32)
    return out


def arrays_sha256(arrays: Mapping[str, np.ndarray]) -> str:
    h = hashlib.sha256()
    for key in sorted(arrays):
        a = np.ascontiguousarray(arrays[key], dtype="<i8")
        h.update(f"{key}{a.shape}".encode())
        h.update(a.tobytes())
    return h.hexdigest()


def canary_rows(canaries: Mapping[str, np.ndarray]) -> List[List[List[int]]]:
    """Token-id rows per input canary and document: prefix, then the person's sequence."""
    return [[prefix.tolist() + sequence.tolist() for prefix in prefixes]
            for prefixes, sequence in zip(canaries["prefixes"], canaries["sequences"])]


def merge_schedule(schedule: Mapping[str, Any], coins: Mapping[str, np.ndarray]) -> Dict[str, Any]:
    """The main schedule with the input canaries as further privacy units after the fillers.
    The draws of the corpus persons and of the fillers stay as they are."""
    base, n_input = len(schedule["unit_sizes"]), len(coins["input_included"])
    step = np.concatenate([schedule["draw_step"], coins["input_step"]])
    slot = np.concatenate([schedule["draw_slot"], coins["input_index"] + base])
    doc = np.concatenate([schedule["draw_doc"], coins["input_doc"]])
    order = np.lexsort((slot, step))
    sizes = np.concatenate([schedule["unit_sizes"], np.full(n_input, DOCS_PER_CANARY)])
    return dict(schedule, unit_sizes=sizes.astype(np.int32), draw_step=step[order].astype(np.int32),
                draw_slot=slot[order].astype(np.int32), draw_doc=doc[order].astype(np.int32))


class GradientCanaries:
    """Adds the drawn canaries to the clipped sum and reads the privatised sum back. Scores
    are in units of the clipping norm. `sigma` is the claimed noise multiplier: it enters only
    the second, descriptive score, the log-likelihood ratio of "drawn at rate q" against
    "never drawn"."""

    def __init__(self, coordinates: np.ndarray, step: np.ndarray, index: np.ndarray, sizes: Sequence[int],
                 *, clip: float, q: float, sigma: float, device):
        import torch
        ends = np.cumsum(sizes)
        if len(np.unique(coordinates)) != len(coordinates) or coordinates.max() >= ends[-1]:
            raise ValueError("canary coordinates repeat or lie outside the trainable tensors")
        if np.any(np.diff(step) < 0):
            raise ValueError("canary draws must be sorted by step")
        owner = np.searchsorted(ends, coordinates, side="right")
        local = coordinates - (ends - np.asarray(sizes))[owner]
        self.where = [(int(t), int(p)) for t, p in zip(owner, local)]        # canary -> tensor, place
        self.groups = [(int(t), torch.as_tensor(np.flatnonzero(owner == t), device=device),
                        torch.as_tensor(local[owner == t], device=device)) for t in np.unique(owner)]
        self.step, self.index = step, index
        self.clip, self.q, self.sigma = clip, q, sigma
        self.total = torch.zeros(len(coordinates), dtype=torch.float64, device=device)
        self.ratio = torch.zeros_like(self.total)
        self.t = self.injected = 0

    def inject(self, sums) -> None:
        while self.injected < len(self.step) and self.step[self.injected] == self.t:
            tensor, place = self.where[int(self.index[self.injected])]
            sums[tensor].view(-1)[place] += self.clip
            self.injected += 1

    def observe(self, sums) -> None:
        """Read the sums that the optimizer is about to get, then move on to the next step."""
        import torch
        x = torch.zeros_like(self.total)
        for tensor, canaries, places in self.groups:
            x[canaries] = sums[tensor].view(-1)[places].double() / self.clip
        self.total += x
        if self.sigma > 0:
            self.ratio += torch.log1p(self.q * torch.expm1((x - 0.5) / self.sigma ** 2))
        self.t += 1

    def scores(self) -> Dict[str, np.ndarray]:
        out = {"sum": self.total.cpu().numpy()}
        if self.sigma > 0:
            out["log_ratio"] = self.ratio.cpu().numpy()
        return out


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------
def canaries_path(seed: int) -> Path:
    return PRIVATE_DIR / "audit" / f"canaries_s{seed}.npz"


def coins_path(seed: int) -> Path:
    return PRIVATE_DIR / "audit" / f"canary_coins_s{seed}.npz"


def report_path() -> Path:
    return CONFIG_DIR / "canaries.json"


def _load(path: Path, sha: str) -> Dict[str, np.ndarray]:
    with np.load(path) as z:
        arrays = {k: z[k] for k in z.files}
    if arrays_sha256(arrays) != sha:
        raise SystemExit(f"{path.name} differs from its tracked hash")
    return arrays


def load_canaries(seed: int) -> Dict[str, np.ndarray]:
    return _load(canaries_path(seed), load_json(report_path())["seeds"][str(seed)]["canaries_sha256"])


def load_coins(seed: int) -> Dict[str, np.ndarray]:
    return _load(coins_path(seed), load_json(report_path())["seeds"][str(seed)]["coins_sha256"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, required=True, choices=TRAINING_SEEDS)
    ap.add_argument("--base-snapshot", type=Path, required=True)
    args = ap.parse_args()
    restrict_umask()
    from transformers import AutoTokenizer
    base = check_base_snapshot(args.base_snapshot, required=True)
    ids = allowed_token_ids(AutoTokenizer.from_pretrained(str(args.base_snapshot)))
    key = units_key(args.seed, AUDIT_REGIME, AUDIT_FILLERS)
    schedule = load_json(CONFIG_DIR / "schedules.json")["schedules"][key]
    salt = load_salt()
    if salt_fingerprint(salt) != schedule["salt_fingerprint"]:
        raise SystemExit("the seed salt is not the one the schedule was built with")

    def seed(purpose: str) -> int:
        return derived_seed(salt, args.seed, purpose, CANARY_SCOPE)
    canaries = build_canaries(ids, token_seed=seed("canary_tokens"), coordinate_seed=seed("canary_coordinates"))
    coins = build_coins(schedule["steps"], schedule["q"], coin_seed=seed("canary_coins"),
                        draw_seed=seed("canary_draws"))
    for path, arrays in ((canaries_path(args.seed), canaries), (coins_path(args.seed), coins)):
        if path.exists():
            _load(path, arrays_sha256(arrays))              # a re-run gives the same file or stops
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(path, **arrays)
    table = load_json(report_path()) if report_path().exists() else {"study_id": STUDY_ID, "seeds": {}}
    entry = {"scope": CANARY_SCOPE, "salt_fingerprint": salt_fingerprint(salt), "base_snapshot": base,
             "schedule_sha256": schedule["sha256"], "steps": schedule["steps"], "q": schedule["q"],
             "n_allowed_tokens": int(len(ids)), "n_gradient": N_GRADIENT, "n_input": N_INPUT,
             "docs_per_canary": DOCS_PER_CANARY, "prefix_tokens": PREFIX_TOKENS,
             "sequence_tokens": SEQUENCE_TOKENS, "canaries_sha256": arrays_sha256(canaries),
             "coins_sha256": arrays_sha256(coins)}
    if table["seeds"].get(str(args.seed), entry) != entry:
        raise SystemExit("the tracked report names other canaries for this seed")
    table["seeds"][str(args.seed)] = entry
    write_json(table, report_path())
    print(json.dumps(entry, indent=1))


if __name__ == "__main__":
    main()
