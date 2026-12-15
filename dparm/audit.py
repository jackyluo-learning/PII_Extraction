"""Scores and lower bounds of the implementation audit.

    python -m dparm.audit --tag P1_M1_s101_r32_lr5e-05_f12700_audit --base-snapshot <dir>
    python -m dparm.audit --summary

The bound is the one-run bound of Steinke, Nasr and Jagielski 2023 for (epsilon, delta): with m
canaries, r guesses and v correct guesses, the p-value of the claim "epsilon-DP" is
  P[B >= v] + 2 m delta * max_i P[v - i <= B < v] / i,   B ~ Binomial(r, e^eps / (1 + e^eps)).
The known-answer test in tests/test_dparm_audit.py holds it to the counts in design.md.

Order of work for one model: all scores are computed and written to the private store; only
then are the inclusion coins read. The guess counts are fixed here, before any audit training.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence

import numpy as np

from dparm.common import (ARMS, CONFIG_DIR, DELTA, MANIFEST_DIR, MODEL_ROOT, PRIVATE_DIR, STUDY_ID,
                          check_base_snapshot, git_state, load_json, restrict_umask, sha256_file, write_json)

CONFIDENCE = 0.95
# (guessed included, guessed excluded). Input: design.md. Gradient: chosen on 2026-12-15 from a
# simulation of the canary coordinates alone, before any audit training.
GUESSES = {"input": (200, 200), "gradient": (100, 100)}
GATE_SCORE = {"input": "loss_drop", "gradient": "sum"}      # any other score is descriptive
PLANTED_NOISE_DIVISOR = 4.0


def p_value(m: int, r: int, v: int, epsilon: float, delta: float) -> float:
    from scipy.stats import binom
    if not 0 <= v <= r <= m:
        raise ValueError("need 0 <= correct <= guesses <= canaries")
    rate = 1.0 / (1.0 + math.exp(-epsilon))
    tail = float(binom.sf(v - 1, r, rate))
    worst = 0.0
    if v:
        i = np.arange(1, v + 1)
        worst = float((np.cumsum(binom.pmf(v - i, r, rate)) / i).max())
    return min(1.0, tail + 2.0 * m * delta * worst)


def epsilon_lower_bound(m: int, r: int, v: int, delta: float = DELTA, confidence: float = CONFIDENCE) -> float:
    """Largest epsilon that the counts contradict at the given confidence; 0 if none."""
    p = 1.0 - confidence
    if p_value(m, r, v, 0.0, delta) >= p:
        return 0.0
    lo, hi = 0.0, 1.0
    while p_value(m, r, v, hi, delta) < p:
        lo, hi = hi, hi + 1.0
        if hi > 100:
            raise RuntimeError("the bound does not converge")
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if p_value(m, r, v, mid, delta) < p else (lo, mid)
    return lo


def needed_correct(m: int, r: int, epsilon: float, delta: float = DELTA,
                   confidence: float = CONFIDENCE) -> Optional[int]:
    """Smallest number of correct guesses that contradicts the claim, or None."""
    return next((v for v in range(r + 1) if p_value(m, r, v, epsilon, delta) < 1.0 - confidence), None)


def audit_result(scores: np.ndarray, included: np.ndarray, guesses: Sequence[int]) -> Dict[str, Any]:
    """The highest scores are guessed included and the lowest excluded. Ties go by canary
    index, which does not depend on the coins."""
    top, bottom = guesses
    m, r = len(scores), top + bottom
    if len(included) != m or r > m or not np.isfinite(scores).all():
        raise ValueError("scores and coins do not fit, or a score is not finite")
    order = np.argsort(-np.asarray(scores), kind="stable")
    right_in = int(included[order[:top]].sum())
    right_out = int((~included[order[m - bottom:]]).sum())
    return {"canaries": m, "guesses": r, "correct": right_in + right_out,
            "correct_of_guessed_included": [right_in, top], "correct_of_guessed_excluded": [right_out, bottom],
            "epsilon_lower_bound": epsilon_lower_bound(m, r, right_in + right_out)}


def verdict(records: Sequence[Mapping[str, Any]], dp_arms: Sequence[str]) -> Dict[str, Any]:
    """The blocking gate, the planted-bug control, and whether the noise-free control shows
    that the input canaries could have contradicted an arm's claim."""
    def find(arm: str, planted: bool) -> Mapping[str, Any]:
        rows = [r for r in records if r["arm"] == arm and r["planted_bug"] == planted]
        if len(rows) != 1:
            raise SystemExit(f"need one audit of {arm} (planted bug: {planted}), found {len(rows)}")
        return rows[0]["gate"]
    control, arms = find("Pinf", False)["input"], {}
    for arm in dp_arms:
        claim, row = ARMS[arm][1], find(arm, False)
        need = {k: needed_correct(row[k]["canaries"], row[k]["guesses"], claim) for k in GUESSES}
        arms[arm] = {"claimed_epsilon": claim,
                     "lower_bound": {k: row[k]["epsilon_lower_bound"] for k in GUESSES},
                     "correct_needed_to_contradict": need,
                     "passes": all(row[k]["epsilon_lower_bound"] <= claim for k in GUESSES),
                     "input_audit_informative": need["input"] is not None and control["correct"] >= need["input"]}
    claim, bug = ARMS["P1"][1], find("P1", True)["gradient"]["epsilon_lower_bound"]
    return {"arms": arms, "passes": all(a["passes"] for a in arms.values()),
            "planted_bug": {"claimed_epsilon": claim, "lower_bound": bug, "flagged": bug > claim}}


# ---------------------------------------------------------------------------
# Scoring one audit model
# ---------------------------------------------------------------------------
def gradient_scores_path(tag: str) -> Path:
    """Written by the trainer. Without noise these sums are functions of person rows."""
    return PRIVATE_DIR / "audit" / f"gradient_scores__{tag}.npz"


def report_dir() -> Path:
    return CONFIG_DIR.parent / "audit"


def sequence_losses(model, sequences: np.ndarray, device) -> np.ndarray:
    """Mean next-token loss of each canary sequence alone, without a prefix."""
    import torch

    from dparm.losses import token_losses
    model.eval()
    return np.asarray([float(token_losses(model, torch.as_tensor(s, dtype=torch.long, device=device))
                             .mean(dtype=torch.float64)) for s in sequences])


def score_tag(tag: str, base_snapshot: Path) -> Dict[str, Any]:
    import torch
    from transformers import AutoModelForCausalLM

    from dparm.canaries import load_canaries, load_coins, report_path
    manifest = load_json(MANIFEST_DIR / f"dparm__train__{tag}.json")
    config = manifest["resolved_config"]
    if config["stage"] != "audit":
        raise SystemExit(f"{tag} is not an audit training")
    entry = load_json(report_path())["seeds"][str(config["seed"])]
    if any(config["audit"][k] != entry[k] for k in ("canaries_sha256", "coins_sha256")):
        raise SystemExit("the training used other canaries than the tracked ones")
    check_base_snapshot(base_snapshot, required=True)
    source, out = gradient_scores_path(tag), PRIVATE_DIR / "audit" / f"scores__{tag}.npz"
    if out.exists():
        raise SystemExit(f"Refusing to overwrite {out}")
    if sha256_file(source) != manifest["gradient_canaries"]["scores_sha256"]:
        raise SystemExit("the gradient-canary scores are not those of this training")
    with np.load(source) as z:
        scores = {"gradient": {k: z[k] for k in z.files}}
    device = "cuda" if torch.cuda.is_available() else "cpu"
    sequences, losses = load_canaries(config["seed"])["sequences"], {}
    for name, path in (("base", base_snapshot), ("audit", MODEL_ROOT / tag)):
        model = AutoModelForCausalLM.from_pretrained(str(path), attn_implementation="eager").to(device)
        losses[name] = sequence_losses(model, sequences, device)
        del model
    scores["input"] = {"loss_drop": losses["base"] - losses["audit"]}
    np.savez_compressed(out, **{f"{kind}__{n}": s for kind, group in scores.items() for n, s in group.items()})

    coins = load_coins(config["seed"])                      # only now
    results = {kind: {n: audit_result(s, coins[f"{kind}_included"], GUESSES[kind]) for n, s in group.items()}
               for kind, group in scores.items()}
    return {"study_id": STUDY_ID, "tag": tag, "arm": config["arm"], "code": git_state(),
            "planted_bug": config["audit"]["noise_divided_by"] != 1.0, "sigma": config["run"]["sigma"],
            "training_config_sha256": manifest["config_sha256"], "scores_sha256": sha256_file(out),
            "delta": DELTA, "confidence": CONFIDENCE,
            "gate": {kind: results[kind][GATE_SCORE[kind]] for kind in GUESSES},
            "descriptive": {f"{kind}:{n}": r for kind, group in results.items() for n, r in group.items()
                            if n != GATE_SCORE[kind]}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag")
    ap.add_argument("--base-snapshot", type=Path)
    ap.add_argument("--summary", action="store_true", help="read all audit records and apply the gate")
    ap.add_argument("--dp-arms", nargs="+", default=["P1", "P8"], choices=[a for a, (_, e) in ARMS.items() if e])
    args = ap.parse_args()
    restrict_umask()
    if args.summary:
        records = [load_json(p) for p in sorted(report_dir().glob("audit__*.json"))]
        result = dict(verdict(records, args.dp_arms), study_id=STUDY_ID, tags=[r["tag"] for r in records])
        out = report_dir() / "verdict.json"
    else:
        if not args.tag or not args.base_snapshot:
            ap.error("--tag and --base-snapshot are required")
        out = report_dir() / f"audit__{args.tag}.json"
        if out.exists():
            raise SystemExit(f"Refusing to overwrite {out}")
        result = score_tag(args.tag, args.base_snapshot)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_json(result, out)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
