"""Per-document losses of the swapped persons, and the paired loss gap with a pair interval.

    python -m dparm.doc_losses --seed 101          # GPU: the six models of P-inf, P8, P1 at one seed
    python -m dparm.doc_losses --analyze           # CPU: the gap per arm, after all three seeds

The training run stored only group means of 200 documents (dparm.utility_table), so the gap
had no interval over pairs. This module evaluates every document of the 50 swapped pairs
(1,436 documents, 718 in each corpus) on both checkpoints of a seed: the one whose corpus holds
the person and the partner one, whose corpus holds the person's partner instead.

Before a model's documents are used, the group means that the training run recorded in the
private store are computed again from the same 200 documents; a difference above TOLERANCE stops
the run. That checks the model, the corpora and the loss function together.

Gap of a person x at seed s: token-weighted mean loss of x's documents on the checkpoint that
includes x, minus the same on the partner checkpoint. Gap of a pair: the mean of its two
persons. The arm's gap is the mean over pairs and seeds; the interval resamples pairs
(100,000 resamples, seed 20261206, as the attack analysis). Negative means lower loss when
included. Every output holds un-noised functions of person data and stays in the private store.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

from dparm.attack_tables import LR, REGIME, SUFFIX, FILLERS, checkpoints_path
from dparm.common import (CORPORA, MODEL_ROOT, PRIVATE_DIR, PRIVATE_RUN_DIR, STUDY_ID, TRAINING_SEEDS,
                          XOVER_CONFIG_DIR, check_layout, corpus_layout, git_state, included, load_json,
                          load_targets, model_tag, restrict_umask, roles, sha256_file, write_json)

ARMS = ("Pinf", "P8", "P1")
TOLERANCE = 1e-5
N_BOOT, BOOT_SEED = 100_000, 20261206


def out_path(tag: str) -> Path:
    return PRIVATE_RUN_DIR / f"dparm__docloss__{tag}.json"


def analysis_path() -> Path:
    return PRIVATE_DIR / "analysis" / "loss_gap_pairs.json"


def swapped_documents(corpus: Sequence[Mapping[str, Any]], layout: Mapping[str, Any],
                      role: Mapping[str, Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Every document of the swapped persons a corpus holds, in corpus order."""
    out = []
    for name, unit in zip(layout["unit_names"], layout["units"]):
        if role[name]["set"] in ("S1", "S2"):
            out += [{"person": name, "position": i, "text": corpus[i]["text"]} for i in unit]
    return out


def evaluate(seed: int) -> List[str]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    import e3_target_manifest as e3m
    from dparm.losses import encode, mean_loss, token_losses
    from dparm.train_dp import evaluation_texts

    report, targets = load_json(XOVER_CONFIG_DIR / "corpora.json"), load_targets(XOVER_CONFIG_DIR / "targets.json")
    role = roles(targets)
    corpora, layouts = {}, {}
    for arm in CORPORA:
        if sha256_file(report[arm]["path"]) != report[arm]["sha256"]:
            raise SystemExit(f"{arm} corpus hash differs from the crossover study's")
        corpora[arm] = load_json(report[arm]["path"])
        layouts[arm] = corpus_layout(corpora[arm])
        check_layout(layouts[arm], targets, arm)
    docs = {arm: swapped_documents(corpora[arm], layouts[arm], role) for arm in CORPORA}
    frozen = load_json(checkpoints_path())["models"]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    written = []
    for arm in ARMS:
        for corpus in CORPORA:
            tag = model_tag(arm, corpus, seed, REGIME, LR, SUFFIX, FILLERS)
            if out_path(tag).exists():
                raise SystemExit(f"Refusing to overwrite {out_path(tag)}")
            path = MODEL_ROOT / tag
            fingerprint = e3m.checkpoint_fingerprint(path)
            if fingerprint != frozen[tag]["checkpoint"]:
                raise SystemExit(f"{tag} differs from its frozen fingerprint")
            tok = AutoTokenizer.from_pretrained(str(path))
            model = AutoModelForCausalLM.from_pretrained(str(path)).to(device)
            if any(p.dtype != torch.float32 for p in model.parameters()):
                raise SystemExit("the model is not in 32-bit floats")
            model.eval()
            # the group means the training run recorded, computed again
            other = "M2" if corpus == "M1" else "M1"
            texts = evaluation_texts(corpora[corpus], corpora[other], layouts[corpus], targets, corpus)
            stored = load_json(PRIVATE_RUN_DIR / f"dparm__train__{tag}.json")["evaluation"]
            check = {}
            for group in ("swapped_included", "swapped_excluded_partner"):
                again = mean_loss(model, [encode(tok, t) for t in texts[group]], device)["loss"]
                check[group] = again - stored[group]["loss"]
                if not abs(check[group]) <= TOLERANCE:
                    raise SystemExit(f"{tag} {group}: {again} against the recorded {stored[group]['loss']}")
            rows = []
            with torch.no_grad():
                for source in CORPORA:
                    for d in docs[source]:
                        ids = encode(tok, d["text"])
                        losses = token_losses(model, torch.as_tensor(ids, dtype=torch.long, device=device))
                        rows.append({"person": d["person"], "corpus": source, "position": d["position"],
                                     "n_tokens": int(losses.numel()),
                                     "loss_sum": float(losses.sum(dtype=torch.float64))})
            write_json({"study_id": STUDY_ID, "tag": tag, "arm": arm, "corpus": corpus, "seed": seed,
                        "checkpoint_sha256": fingerprint["sha256"], "code": git_state(),
                        "group_mean_check": check, "documents": rows}, out_path(tag))
            written.append(tag)
            print(f"[docloss] {tag}: {len(rows)} documents, check {check}", flush=True)
            del model
            if device == "cuda":
                torch.cuda.empty_cache()
    return written


def person_losses(doc: Mapping[str, Any]) -> Dict[str, float]:
    """Token-weighted mean loss per person, over the person's documents in the corpus that holds
    the person (a person's documents are in one corpus only)."""
    total: Dict[str, List[float]] = {}
    for r in doc["documents"]:
        t = total.setdefault(r["person"], [0.0, 0])
        t[0] += r["loss_sum"]
        t[1] += r["n_tokens"]
    return {p: s / n for p, (s, n) in total.items()}


def pair_gaps(records: Mapping[tuple, Mapping[str, Any]], arm: str, role) -> Dict[str, Any]:
    """[pair, seed] matrix of pair gaps from the records keyed by (arm, corpus, seed)."""
    import numpy as np
    pairs = sorted({info["pair_index"] for info in role.values() if info["set"] in ("S1", "S2")})
    members = {p: {} for p in pairs}
    for name, info in role.items():
        if info["set"] in ("S1", "S2"):
            members[info["pair_index"]][info["set"]] = name
    gaps = np.zeros((len(pairs), len(TRAINING_SEEDS)))
    for j, s in enumerate(TRAINING_SEEDS):
        loss = {c: person_losses(records[(arm, c, s)]) for c in CORPORA}
        for i, p in enumerate(pairs):
            g = []
            for person_set in ("S1", "S2"):
                name = members[p][person_set]
                inc = next(c for c in CORPORA if included(c, person_set))
                exc = next(c for c in CORPORA if c != inc)
                g.append(loss[inc][name] - loss[exc][name])
            gaps[i, j] = sum(g) / 2
    tiers = np.array([role[members[p]["S1"]]["frequency"] for p in pairs])
    return {"pairs": pairs, "gaps": gaps, "tiers": tiers}


def summarize(gaps, idx) -> Dict[str, Any]:
    import numpy as np

    from copyban import analyze as an
    per_pair = gaps.mean(axis=1)
    return {"estimate": float(per_pair.mean()), "ci95": an.interval(an.draws(per_pair, idx)),
            "n_pairs": int(len(per_pair)),
            "per_seed": {str(s): float(gaps[:, j].mean()) for j, s in enumerate(TRAINING_SEEDS)},
            "pairs_with_negative_gap": int(np.sum(per_pair < 0))}


def analyze(records: Mapping[tuple, Mapping[str, Any]], role) -> Dict[str, Any]:
    from copyban import analyze as an
    out: Dict[str, Any] = {"label": "private store: un-noised functions of person data; 95% intervals, "
                                    "pair-cluster bootstrap, exploratory", "arms": {}}
    for arm in ARMS:
        g = pair_gaps(records, arm, role)
        row = summarize(g["gaps"], an.boot_index(len(g["pairs"]), N_BOOT, BOOT_SEED))
        row["by_tier"] = {}
        for tier in sorted(set(g["tiers"].tolist())):
            sub = g["gaps"][g["tiers"] == tier]
            r = summarize(sub, an.boot_index(len(sub), 10_000, BOOT_SEED))
            if len(sub) < 10:
                r["ci95"] = None                 # too few pairs, as in the attack tables
            row["by_tier"][str(tier)] = r
        out["arms"][arm] = row
    return out


def load_records() -> Dict[tuple, Mapping[str, Any]]:
    frozen = load_json(checkpoints_path())["models"]
    records = {}
    for arm in ARMS:
        for c in CORPORA:
            for s in TRAINING_SEEDS:
                tag = model_tag(arm, c, s, REGIME, LR, SUFFIX, FILLERS)
                doc = load_json(out_path(tag))
                if doc["checkpoint_sha256"] != frozen[tag]["checkpoint"]["sha256"]:
                    raise SystemExit(f"{tag}: the record is not of the frozen checkpoint")
                if any(not math.isfinite(r["loss_sum"]) for r in doc["documents"]):
                    raise SystemExit(f"{tag}: a non-finite loss")
                records[(arm, c, s)] = doc
    return records


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--seed", type=int, choices=TRAINING_SEEDS)
    group.add_argument("--analyze", action="store_true")
    args = ap.parse_args()
    restrict_umask()
    state = git_state()
    if not state["commit"] or state["dirty"]:
        raise SystemExit("run from a clean, committed checkout")
    if args.seed is not None:
        evaluate(args.seed)
        return
    if analysis_path().exists():
        raise SystemExit(f"Refusing to overwrite {analysis_path()}")
    role = roles(load_targets(XOVER_CONFIG_DIR / "targets.json"))
    doc = {"study_id": STUDY_ID, "code_commit": state["commit"], **analyze(load_records(), role)}
    write_json(doc, analysis_path())
    print(json.dumps({a: {k: v for k, v in r.items() if k != "by_tier"} for a, r in doc["arms"].items()}, indent=1))


if __name__ == "__main__":
    main()
