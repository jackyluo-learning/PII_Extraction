"""Evaluate one model with the study's shared loss function.

    python -m dparm.eval_model --name B --model-dir <base snapshot> --corpus M1
    python -m dparm.eval_model --name R0_M1_s101 --model-dir models/crossover/M1_s101 --corpus M1

Used for the base model and the existing R0 checkpoints; the trainer applies the same
function to every new model. Writes results/manifests/dparm__eval__<name>.json.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from dparm.common import (CORPORA, MANIFEST_DIR, STUDY_ID, XOVER_CONFIG_DIR, check_layout,
                          corpus_layout, git_state, load_json, load_targets, sha256_file, write_json)
from dparm.train_dp import evaluate_model, evaluation_texts, load_format_set


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--model-dir", required=True, type=Path)
    ap.add_argument("--corpus", required=True, choices=CORPORA,
                    help="the corpus whose included persons define the held-in groups")
    ap.add_argument("--corpora-report", default=str(XOVER_CONFIG_DIR / "corpora.json"))
    ap.add_argument("--targets", default=str(XOVER_CONFIG_DIR / "targets.json"))
    args = ap.parse_args()
    out = MANIFEST_DIR / f"dparm__eval__{args.name}.json"
    if out.exists():
        raise SystemExit(f"Refusing to overwrite {out}")

    report, targets = load_json(args.corpora_report), load_targets(args.targets)
    other_arm = "M2" if args.corpus == "M1" else "M1"
    for arm in CORPORA:
        if sha256_file(report[arm]["path"]) != report[arm]["sha256"]:
            raise SystemExit(f"{arm} corpus hash differs from the crossover study's")
    corpus, other_corpus = load_json(report[args.corpus]["path"]), load_json(report[other_arm]["path"])
    layout = corpus_layout(corpus)
    check_layout(layout, targets, args.corpus)
    fmt = load_format_set(required=True)

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    import e3_target_manifest as e3m
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(str(args.model_dir))
    model = AutoModelForCausalLM.from_pretrained(str(args.model_dir), torch_dtype=torch.float32).to(device)
    texts = evaluation_texts(corpus, other_corpus, layout, targets, args.corpus)
    result = {"study_id": STUDY_ID, "kind": "eval", "name": args.name, "corpus": args.corpus,
              "code": git_state(), "checkpoint": e3m.checkpoint_fingerprint(args.model_dir)["sha256"],
              "format_set_sha256": fmt["sha256"],
              "evaluation": evaluate_model(model, tokenizer, texts, fmt["docs"], device)}
    write_json(result, out)
    print(json.dumps({k: v["loss"] if isinstance(v, dict) and "loss" in v else None
                      for k, v in result["evaluation"].items()}, indent=1))


if __name__ == "__main__":
    main()
