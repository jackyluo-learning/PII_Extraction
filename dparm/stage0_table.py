"""Stage 0 readout: format loss of every stage-0 model, the chosen pair, and retention.

    python -m dparm.stage0_table [--private]
    python -m dparm.stage0_table --fillers 12700 [--private]      (stage 0b)

Reads the training and evaluation manifests under results/manifests/. The pair (regime,
learning rate) is the one whose P1 model has the lowest format loss over all tokens.
Retention of an arm is (L_P0 - L_arm) / (L_P0 - L_Pinf) at the chosen pair; the gate of the
design is retention >= GATE. No attack outcome is read anywhere in stage 0.

Rules that keep a broken run from deciding the readout:
- a model with a non-finite format loss is listed as dropped and cannot be chosen;
- two manifests for the same (arm, regime, learning rate) are an error;
- if the Pinf model at a pair diverged (non-finite format loss, or one above the base
  model's), that pair is skipped and the next-best pair is chosen; its Pinf, P0 and P8
  then still have to be trained;
- once a Pinf model exists, no retention is computed without the base model's format loss
  (the manifest of `B`), because the divergence rule could not be applied.

`--private` also prints the held-in losses from the private store, where they exist.

`--fillers N` reads the stage-0b models trained with N filler persons. Stage 0b tunes
nothing: its pair is the one stage 0 chose (`STAGE0_PAIR`), and models at another pair are
listed without a retention.
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Any, Dict, List, Optional

from dparm.common import FILLER_COUNTS, MANIFEST_DIR, PRIVATE_RUN_DIR, STUDY_ID, load_json
from dparm.losses import retention

GATE = 0.5      # the design's utility gate; an open decision until the owner confirms it
SEED, CORPUS = 101, "M1"        # stage 0 uses one training seed and one corpus
STAGE0_PAIR = ("r32", 5e-5)     # chosen in stage 0 (stage0.md, step 4); stage 0b reuses it


def rows(fillers: int = 0) -> List[Dict[str, Any]]:
    out = []
    stage = "stage0b" if fillers else "stage0"
    for path in sorted(MANIFEST_DIR.glob("dparm__train__*.json")):
        m = load_json(path)
        cfg = m.get("resolved_config", {})
        if m.get("study_id") != STUDY_ID or m.get("stage") != stage or cfg.get("suffix"):
            continue            # a tagged repeat is compared by hand, never mixed into the readout
        if cfg.get("fillers", {}).get("n", 0) != fillers:
            continue
        if cfg["seed"] != SEED or (cfg["arm"] != "P0" and cfg["corpus"] != CORPUS):
            continue
        ev = m["evaluation"]
        out.append({"tag": m["tag"], "arm": cfg["arm"], "regime": cfg["regime"], "lr": cfg["run"]["lr"],
                    "sigma": cfg["run"]["sigma"], "format": ev["format"]["all"]["loss"],
                    "format_ssn_span": ev["format"].get("span:ssn", {}).get("loss"),
                    "format_email_span": ev["format"].get("span:email", {}).get("loss"),
                    "public": ev["public_sample"]["loss"],
                    "share_clipped_public": m["training"]["share_clipped_public"],
                    "hours": m["wall_clock_s"] / 3600})
    return out


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(value)


def readout(table: List[Dict[str, Any]], base_format_loss: Optional[float] = None,
            pair: Optional[tuple] = None) -> Dict[str, Any]:
    """`pair` fixes (regime, learning rate) instead of choosing it by the P1 format loss."""
    seen = set()
    for r in table:
        key = (r["arm"], r["regime"], r["lr"])
        if key in seen:
            raise ValueError(f"two manifests for arm, regime and learning rate {key}")
        seen.add(key)
    result: Dict[str, Any] = {"chosen": None, "retention": {}, "dropped": [], "skipped_pairs": [],
                              "base_format_loss": base_format_loss, "warnings": []}
    result["dropped"] = [{"arm": r["arm"], "regime": r["regime"], "lr": r["lr"]}
                         for r in table if not _finite(r["format"])]
    if pair is not None:
        candidates = [pair] if any((r["regime"], r["lr"]) == pair for r in table) else []
    else:
        ranked = sorted((r for r in table if r["arm"] == "P1" and _finite(r["format"])),
                        key=lambda r: (r["format"], r["regime"], r["lr"]))
        candidates = [(r["regime"], r["lr"]) for r in ranked]
    at_pair: Dict[str, Dict[str, Any]] = {}
    for pair in candidates:
        at_pair = {r["arm"]: r for r in table if (r["regime"], r["lr"]) == pair}
        pinf = at_pair.get("Pinf")
        diverged = pinf is not None and (not _finite(pinf["format"]) or (
            base_format_loss is not None and pinf["format"] > base_format_loss))
        if diverged:
            result["skipped_pairs"].append({"regime": pair[0], "lr": pair[1], "reason": "Pinf diverged"})
            continue
        result["chosen"] = {"regime": pair[0], "lr": pair[1]}
        break
    if result["chosen"] is None:
        return result
    p0, pinf = at_pair.get("P0"), at_pair.get("Pinf")
    if pinf and not _finite(base_format_loss):
        result["warnings"].append("no base-model format loss: the Pinf divergence rule cannot be "
                                  "applied, so no retention is computed")
        return result
    if p0 and pinf and _finite(p0["format"]) and _finite(pinf["format"]):
        for arm in ("P1", "P4", "P8"):
            if arm in at_pair and _finite(at_pair[arm]["format"]):
                u: Optional[float] = retention(at_pair[arm]["format"], p0["format"], pinf["format"])
                result["retention"][arm] = {"u": u, "passes_gate": u is not None and u >= GATE}
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--private", action="store_true", help="also print held-in losses from the private store")
    ap.add_argument("--fillers", type=int, default=0, choices=(0,) + FILLER_COUNTS)
    args = ap.parse_args()
    table = rows(args.fillers)
    base_loss = None
    for name in ("B", "R0_M1_s101"):
        path = MANIFEST_DIR / f"dparm__eval__{name}.json"
        if path.exists():
            ev = load_json(path)["evaluation"]
            if name == "B":
                base_loss = ev["format"]["all"]["loss"]
            print(f"{name:28s} format {ev['format']['all']['loss']:.4f}  public {ev['public_sample']['loss']:.4f}")
    for r in sorted(table, key=lambda r: (r["arm"], r["regime"], r["lr"])):
        line = (f"{r['tag']:36s} format {r['format']:.4f}  public {r['public']:.4f}  "
                f"public rows clipped {r['share_clipped_public']}  {r['hours']:.2f} h")
        private = PRIVATE_RUN_DIR / f"dparm__train__{r['tag']}.json"
        if args.private and private.exists():
            ev = load_json(private)["evaluation"]
            line += (f"  | included {ev['swapped_included']['loss']:.4f}"
                     f"  partner {ev['swapped_excluded_partner']['loss']:.4f}")
        print(line)
    print(json.dumps(readout(table, base_loss, STAGE0_PAIR if args.fillers else None), indent=1))


if __name__ == "__main__":
    main()
