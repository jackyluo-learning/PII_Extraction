"""Utility table and paired loss gap of the stage-1 models (design.md, "Descriptive").

    python -m dparm.utility_table [--manifest-dir DIR] [--private-dir DIR]

Reads the training manifests (results/manifests/dparm__train__<tag>.json), the base model's
evaluation (dparm__eval__B.json) and the matching records of the private store
(<private>/runs/). No model is loaded and no attack outcome is read.

Two files are written:
  artifacts/<study>/analysis/utility_public.json   public loss, format loss and its value spans,
                                                   share of public rows clipped
  <private>/analysis/utility_private.json          held-in losses by group, share of person rows
                                                   clipped, the paired loss gap
The second holds un-noised functions of person data and stays in the private store.

Held-in groups (dparm.train_dp.evaluation_texts): `swapped_included`, 200 documents of the
swapped persons a corpus includes; `swapped_excluded_partner`, the documents of the other
corpus at the same positions, whose persons this corpus excludes; `other50`, documents of the
persons both corpora include. The positions are drawn with a fixed seed from a layout that is
the same in M1 and M2, so the included documents of M1 are the partner documents of M2.

Paired loss gap, per arm and training seed: the loss of a document set on the checkpoint that
includes it minus its loss on the partner checkpoint (same seed, other corpus), averaged over
the two directions. Negative means lower loss when included. Only these group means are stored,
so the gap has no per-pair interval; the three seeds are reported one by one.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from dparm.attack_tables import arm_models, checkpoints_path
from dparm.common import (ARTIFACT_DIR, CORPORA, MANIFEST_DIR, PRIVATE_DIR, STUDY_ID, TRAINING_SEEDS,
                          git_state, load_json, restrict_umask, write_json)

ARMS_IN_TABLE = ("P0", "Pinf", "P8", "P1")
GROUPS = ("swapped_included", "swapped_excluded_partner", "other50")
FORMAT_KEYS = {"format": "all", "format_ssn_span": "span:ssn", "format_email_span": "span:email"}


def _loss(evaluation: Mapping[str, Any], group: str) -> Dict[str, float]:
    g = evaluation[group]
    if not math.isfinite(g["loss"]):
        raise SystemExit(f"a non-finite loss in group {group}")
    return {"loss": float(g["loss"]), "n_tokens": int(g["n_tokens"])}


def load_model_records(manifest_dir: Path, private_run_dir: Path,
                       frozen: Mapping[str, Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """One row per stage-1 checkpoint, checked against the frozen fingerprints."""
    rows = []
    for arm in ARMS_IN_TABLE:
        for m in arm_models(arm):
            tag = m["model"]
            manifest = load_json(manifest_dir / f"dparm__train__{tag}.json")
            private = load_json(private_run_dir / f"dparm__train__{tag}.json")
            if tag not in frozen or frozen[tag]["checkpoint"]["sha256"] != manifest["checkpoint"]["sha256"]:
                raise SystemExit(f"{tag}: the manifest is not that of the frozen checkpoint")
            if private["config_sha256"] != manifest["config_sha256"] or private["tag"] != tag:
                raise SystemExit(f"{tag}: the private record belongs to another run")
            ev, pev = manifest["evaluation"], private["evaluation"]
            rows.append({
                "arm": arm, "corpus": m["corpus"], "seed": m["seed"], "tag": tag,
                "public_loss": float(ev["public_sample"]["loss"]),
                **{k: float(ev["format"][v]["loss"]) for k, v in FORMAT_KEYS.items()},
                "share_clipped_public": manifest["training"]["share_clipped_public"],
                "share_clipped_person": private["training_person"]["share_clipped_person"],
                "held_in": {g: _loss(pev, g) for g in GROUPS}})
    return rows


def base_record(manifest_dir: Path, private_run_dir: Path) -> Optional[Dict[str, Any]]:
    """The base model on the same documents (evaluated with corpus M1), if it was evaluated."""
    public, private = manifest_dir / "dparm__eval__B.json", private_run_dir / "dparm__eval__B.json"
    if not public.exists():
        return None
    ev = load_json(public)["evaluation"]
    out = {"public_loss": float(ev["public_sample"]["loss"]),
           **{k: float(ev["format"][v]["loss"]) for k, v in FORMAT_KEYS.items()}}
    if private.exists():
        doc = load_json(private)
        if doc.get("corpus") != "M1":
            raise SystemExit("the base model's held-in losses are not on the documents of corpus M1")
        out["held_in"] = {g: _loss(doc["evaluation"], g) for g in GROUPS}
    return out


def _mean(values: List[float]) -> Dict[str, Any]:
    return {"mean": sum(values) / len(values), "min": min(values), "max": max(values), "n": len(values)}


def paired_gap(rows: List[Mapping[str, Any]], arm: str) -> Optional[Dict[str, Any]]:
    """Included minus excluded on the same documents, per training seed (see module doc)."""
    if arm == "P0":
        return None                       # no person is included
    by = {(r["corpus"], r["seed"]): r for r in rows if r["arm"] == arm}
    per_seed: Dict[str, Any] = {}
    for s in TRAINING_SEEDS:
        m1, m2 = by[("M1", s)]["held_in"], by[("M2", s)]["held_in"]
        directions = {}
        for inc, exc, name in ((m1, m2, "M1_documents"), (m2, m1, "M2_documents")):
            a, b = inc["swapped_included"], exc["swapped_excluded_partner"]
            if a["n_tokens"] != b["n_tokens"]:
                raise SystemExit(f"{arm} seed {s}: the paired groups are not the same documents")
            directions[name] = a["loss"] - b["loss"]
        per_seed[str(s)] = {"gap": sum(directions.values()) / 2, **directions}
    gaps = [v["gap"] for v in per_seed.values()]
    return {"per_seed": per_seed, **_mean(gaps)}


def tables(rows: List[Mapping[str, Any]], base: Optional[Mapping[str, Any]]) -> tuple:
    public: Dict[str, Any] = {"label": "exploratory; means over the checkpoints of an arm", "arms": {}}
    private: Dict[str, Any] = {"label": "private store: un-noised functions of person data", "arms": {},
                               "paired_loss_gap": {}}
    if base is not None:
        public["B"] = {k: v for k, v in base.items() if k != "held_in"}
        if "held_in" in base:
            private["B_held_in"] = {g: base["held_in"][g]["loss"] for g in GROUPS}
    for arm in ARMS_IN_TABLE:
        mine = [r for r in rows if r["arm"] == arm]
        if not mine:
            continue
        public["arms"][arm] = {
            "checkpoints": len(mine),
            **{k: _mean([r[k] for r in mine]) for k in ("public_loss", *FORMAT_KEYS, "share_clipped_public")},
            "per_checkpoint": {r["tag"]: {k: r[k] for k in ("public_loss", *FORMAT_KEYS, "share_clipped_public")}
                               for r in mine}}
        private["arms"][arm] = {
            "held_in": {g: _mean([r["held_in"][g]["loss"] for r in mine]) for g in GROUPS},
            "share_clipped_person": (_mean([r["share_clipped_person"] for r in mine])
                                     if all(r["share_clipped_person"] is not None for r in mine) else None)}
        gap = paired_gap(rows, arm)
        if gap is not None:
            private["paired_loss_gap"][arm] = gap
    return public, private


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest-dir", type=Path, default=MANIFEST_DIR)
    ap.add_argument("--private-dir", type=Path, default=PRIVATE_DIR)
    args = ap.parse_args()
    restrict_umask()
    frozen = load_json(checkpoints_path())["models"]
    rows = load_model_records(args.manifest_dir, args.private_dir / "runs", frozen)
    public, private = tables(rows, base_record(args.manifest_dir, args.private_dir / "runs"))
    head = {"study_id": STUDY_ID, "code_commit": git_state()["commit"]}
    write_json({**head, **public}, ARTIFACT_DIR / "analysis" / "utility_public.json")
    write_json({**head, **private}, args.private_dir / "analysis" / "utility_private.json")
    print(json.dumps({arm: {"public_loss": round(t["public_loss"]["mean"], 4), "format": round(t["format"]["mean"], 4)}
                      for arm, t in public["arms"].items()}, indent=1))
    print("private table written:", args.private_dir / "analysis" / "utility_private.json")


if __name__ == "__main__":
    main()
