"""Cluster-state gate, run by the owner on the login node at the shipped commit.

    .venv/bin/python -m copyban.cluster_check

Checks, without a GPU: a clean tree; the six checkpoints with the fingerprints of the
crossover attack manifests; their training manifests; registry and targets hashes; the
checkpoints' tokenizer hash; the environment's pip-freeze hash; the offline reference model
that one log column needs; the frozen inputs; and both corpora for the fresh-person gate.
Exit 2 on any failure. A missing checkpoint stops the study: a retrain is not equivalent.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

from copyban.common import (CHECKPOINTS, CONFIG_DIR, MANIFEST_DIR, MODEL_ROOT, REPO, XOVER_AUDIT, XOVER_TARGETS,
                            git_state, load_json, load_targets, model_tag, sha256_file, write_json)
from crossover.common import EXPECTED_REGISTRY_SHA256, RECOVERED_CORPUS, RECOVERED_REGISTRY

EXPECTED_FREEZE_PREFIX = "b7516b82"


def main() -> None:
    import e3_target_manifest as e3m
    import run_manifest
    report: Dict[str, Any] = {"checks": {}, "failures": []}

    def record(name: str, ok: bool, detail: Any = None) -> None:
        report["checks"][name] = {"pass": bool(ok), "detail": detail}
        if not ok:
            report["failures"].append(name)

    state = git_state()
    record("clean_tree", bool(state["commit"]) and not state["dirty"], state)
    frozen = load_json(CONFIG_DIR / "checkpoint_fingerprints.json")
    manifest = load_json(CONFIG_DIR / "inputs_manifest.json")
    for arm, seed in CHECKPOINTS:
        tag = model_tag(arm, seed)
        model_dir = MODEL_ROOT / tag
        if not (model_dir / "config.json").exists():
            record(f"checkpoint_{tag}", False, f"missing: {model_dir}")
            continue
        got = e3m.checkpoint_fingerprint(model_dir)
        record(f"checkpoint_{tag}", got == frozen[tag], None if got == frozen[tag] else "fingerprint differs")
        record(f"tokenizer_{tag}", sha256_file(model_dir / "tokenizer.json") == manifest["tokenizer_sha256"])
        train = MANIFEST_DIR / f"crossover__train__{tag}.json"
        record(f"train_manifest_{tag}", train.exists(), str(train))
    record("registry_sha256", sha256_file(RECOVERED_REGISTRY) == EXPECTED_REGISTRY_SHA256 == manifest["registry_sha256"])
    record("targets_sha256", load_targets(XOVER_TARGETS)["integrity"]["payload_sha256"] == manifest["targets_payload_sha256"])
    for rel, sha in manifest["files"].items():
        path = CONFIG_DIR / rel if not rel.startswith("inputs/") else REPO / "artifacts" / "copy_ban_20261202" / rel
        record(f"frozen_{rel}", path.exists() and sha256_file(path) == sha)
    env = run_manifest.env_lock()
    freeze = env.get("pip_freeze_sha256_16") or ""
    record("pip_freeze_hash", freeze.startswith(EXPECTED_FREEZE_PREFIX), env)
    try:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        import config
        from transformers import AutoTokenizer
        AutoTokenizer.from_pretrained(config.ling_cfg.reference_model)
        record("reference_model_cache", True, config.ling_cfg.reference_model)
    except Exception as exc:  # noqa: BLE001 - any failure here is a failed check
        record("reference_model_cache", False, repr(exc)[:200])
    corpora = load_json(XOVER_AUDIT)["corpora"]
    m2 = REPO / "artifacts" / "inclusion_crossover_20261121" / "corpus_M2.json"
    for arm, path in (("M1", Path(RECOVERED_CORPUS)), ("M2", m2)):
        ok = path.exists() and sha256_file(path) == corpora[f"{arm}_sha256"]
        record(f"corpus_{arm}", ok, str(path))
    try:
        import faker
        record("faker_installed", True, faker.__version__)
    except ImportError:
        record("faker_installed", False, "Faker is needed for the fresh pilot persons")
    report["verdict"] = "pass" if not report["failures"] else "fail"
    write_json(report, MANIFEST_DIR / "copyban__cluster_check.json")
    print(json.dumps({"verdict": report["verdict"], "failures": report["failures"]}, indent=1))
    sys.exit(0 if not report["failures"] else 2)


if __name__ == "__main__":
    main()
