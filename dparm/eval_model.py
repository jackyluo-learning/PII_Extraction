"""Evaluate one model with the study's shared loss function.

    python -m dparm.eval_model --name B --model-dir <base snapshot> --corpus M1
    python -m dparm.eval_model --name R0_M1_s101 --model-dir models/crossover/M1_s101 --corpus M1

Used for the base model and the existing R0 checkpoints; the trainer applies the same
function to every new model. Writes results/manifests/dparm__eval__<name>.json with the
losses on public passages and on the format-loss set, and <private>/runs/dparm__eval__<name>.json
with the losses on documents of persons who are in a corpus.

The model is identified by content: `B` must be the pinned base snapshot, and `R0_<tag>`
must have the fingerprint the copy-ban study froze for that checkpoint.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from dparm.common import (CORPORA, MANIFEST_DIR, PRIVATE_RUN_DIR, REPO, STUDY_ID, XOVER_CONFIG_DIR,
                          check_base_snapshot, check_layout, corpus_layout, git_state, load_json,
                          load_targets, restrict_umask, sha256_file, write_json)
from dparm.train_dp import evaluate_model, evaluation_texts, load_format_set, split_evaluation

R0_FINGERPRINTS = (REPO / ".ai" / "research" / "studies" / "copy_ban_20261202" / "configs"
                   / "checkpoint_fingerprints.json")


def identify(name: str, model_dir: Path) -> str:
    """Content fingerprint of the model directory, checked against the pin for its name."""
    import e3_target_manifest as e3m
    if name == "B":
        return check_base_snapshot(model_dir, required=True)["sha256"]
    sha = e3m.checkpoint_fingerprint(model_dir)["sha256"]
    if name.startswith("R0_"):
        frozen = load_json(R0_FINGERPRINTS)
        tag = name[len("R0_"):]
        if tag not in frozen or frozen[tag]["sha256"] != sha:
            raise SystemExit(f"{name}: the checkpoint is not the one the copy-ban study froze")
        return sha
    raise SystemExit("the name must be B or R0_<checkpoint tag>")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--model-dir", required=True, type=Path)
    ap.add_argument("--corpus", required=True, choices=CORPORA,
                    help="the corpus whose included persons define the held-in groups")
    ap.add_argument("--corpora-report", default=str(XOVER_CONFIG_DIR / "corpora.json"))
    ap.add_argument("--targets", default=str(XOVER_CONFIG_DIR / "targets.json"))
    args = ap.parse_args()
    restrict_umask()
    out = MANIFEST_DIR / f"dparm__eval__{args.name}.json"
    private_out = PRIVATE_RUN_DIR / f"dparm__eval__{args.name}.json"
    if out.exists() or private_out.exists():
        raise SystemExit(f"Refusing to overwrite {out} or {private_out}")

    report, targets = load_json(args.corpora_report), load_targets(args.targets)
    other_arm = "M2" if args.corpus == "M1" else "M1"
    for arm in CORPORA:
        if sha256_file(report[arm]["path"]) != report[arm]["sha256"]:
            raise SystemExit(f"{arm} corpus hash differs from the crossover study's")
    corpus, other_corpus = load_json(report[args.corpus]["path"]), load_json(report[other_arm]["path"])
    layout = corpus_layout(corpus)
    check_layout(layout, targets, args.corpus)
    fmt = load_format_set(required=True)
    checkpoint = identify(args.name, args.model_dir)

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(str(args.model_dir))
    model = AutoModelForCausalLM.from_pretrained(str(args.model_dir)).to(device)
    if any(p.dtype != torch.float32 for p in model.parameters()):
        raise SystemExit("the model is not in 32-bit floats")
    texts = evaluation_texts(corpus, other_corpus, layout, targets, args.corpus)
    public, private = split_evaluation(evaluate_model(model, tokenizer, texts, fmt["docs"], device))
    head = {"study_id": STUDY_ID, "kind": "eval", "name": args.name, "corpus": args.corpus,
            "code": git_state(), "checkpoint": checkpoint, "format_set_sha256": fmt["sha256"]}
    write_json(dict(head, evaluation=private), private_out)
    write_json(dict(head, evaluation=public), out)
    print(json.dumps({"format": public["format"]["all"]["loss"],
                      "public_sample": public["public_sample"]["loss"]}, indent=1))


if __name__ == "__main__":
    main()
