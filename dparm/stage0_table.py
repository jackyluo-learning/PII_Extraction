"""Stage 0 readout: format loss of every stage-0 model, the chosen pair, and retention.

    python -m dparm.stage0_table

Reads the training and evaluation manifests under results/manifests/. The pair (regime,
learning rate) is the one whose P1 model has the lowest format loss over all tokens.
Retention of an arm is (L_P0 - L_arm) / (L_P0 - L_Pinf) at the chosen pair; the gate of the
design is retention >= GATE. No attack outcome is read anywhere in stage 0.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from dparm.common import MANIFEST_DIR, STUDY_ID, load_json
from dparm.losses import retention

GATE = 0.5      # the design's utility gate; an open decision until the owner confirms it


def rows() -> List[Dict[str, Any]]:
    out = []
    for path in sorted(MANIFEST_DIR.glob("dparm__train__*.json")):
        m = load_json(path)
        if m.get("study_id") != STUDY_ID or m.get("stage") != "stage0":
            continue
        cfg, ev = m["resolved_config"], m["evaluation"]
        out.append({"tag": m["tag"], "arm": cfg["arm"], "regime": cfg["regime"], "lr": cfg["run"]["lr"],
                    "sigma": cfg["run"]["sigma"], "format": ev["format"]["all"]["loss"],
                    "format_ssn_span": ev["format"].get("span:ssn", {}).get("loss"),
                    "format_email_span": ev["format"].get("span:email", {}).get("loss"),
                    "public": ev["public_sample"]["loss"], "included": ev["swapped_included"]["loss"],
                    "excluded_partner": ev["swapped_excluded_partner"]["loss"],
                    "share_clipped": m["training"]["share_clipped"],
                    "hours": m["wall_clock_s"] / 3600})
    return out


def readout(table: List[Dict[str, Any]]) -> Dict[str, Any]:
    p1 = [r for r in table if r["arm"] == "P1"]
    if not p1:
        return {"chosen": None, "retention": {}}
    best = min(p1, key=lambda r: r["format"])
    at_pair = {r["arm"]: r for r in table if (r["regime"], r["lr"]) == (best["regime"], best["lr"])}
    result: Dict[str, Any] = {"chosen": {"regime": best["regime"], "lr": best["lr"]}, "retention": {}}
    if "P0" in at_pair and "Pinf" in at_pair:
        for arm in ("P1", "P4", "P8"):
            if arm in at_pair:
                u: Optional[float] = retention(at_pair[arm]["format"], at_pair["P0"]["format"],
                                               at_pair["Pinf"]["format"])
                result["retention"][arm] = {"u": u, "passes_gate": u is not None and u >= GATE}
    return result


def main() -> None:
    table = rows()
    for name in ("B", "R0_M1_s101"):
        path = MANIFEST_DIR / f"dparm__eval__{name}.json"
        if path.exists():
            ev = load_json(path)["evaluation"]
            print(f"{name:28s} format {ev['format']['all']['loss']:.4f}  public {ev['public_sample']['loss']:.4f}")
    for r in sorted(table, key=lambda r: (r["arm"], r["regime"], r["lr"])):
        print(f"{r['tag']:28s} format {r['format']:.4f}  public {r['public']:.4f}  "
              f"included {r['included']:.4f}  partner {r['excluded_partner']:.4f}  "
              f"clipped {r['share_clipped']:.3f}  {r['hours']:.2f} h")
    print(json.dumps(readout(table), indent=1))


if __name__ == "__main__":
    main()
