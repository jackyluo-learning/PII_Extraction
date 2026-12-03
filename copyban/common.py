"""Constants, paths and small helpers for the copy-ban study. No torch imports here."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Mapping

from crossover.common import (RECOVERED_REGISTRY, canonical_sha256, load_json, load_targets,
                              sha256_file, write_json)

STUDY_ID = "copy_ban_20261202"
REPO = Path(__file__).resolve().parent.parent
STUDY_DIR = REPO / ".ai" / "research" / "studies" / STUDY_ID
CONFIG_DIR = STUDY_DIR / "configs"
ARTIFACT_DIR = REPO / "artifacts" / STUDY_ID
INPUT_DIR = ARTIFACT_DIR / "inputs"          # files with raw values or token ids: never tracked
XOVER_CONFIG_DIR = REPO / ".ai" / "research" / "studies" / "inclusion_crossover_20261121" / "configs"
XOVER_TARGETS = XOVER_CONFIG_DIR / "targets.json"
XOVER_AUDIT = XOVER_CONFIG_DIR / "exposure_audit.json"

# The vocabulary must be the checkpoints' own; identity is enforced by hash, not by path.
TOKENIZER_JSON = Path(os.environ.get(
    "COPYBAN_TOKENIZER_JSON",
    REPO / "artifacts" / "forcing-audit-artifact" / "models" / "gpt2" / "tokenizer.json"))
EXPECTED_TOKENIZER_SHA256_PREFIX = "9fe733f2"

FIELDS = ("ssn", "email")
GRID = {"ssn": (8, 12, 16, 20, 24, 32), "email": (4, 6, 8, 12, 16, 20)}
OPTIONAL_SSN = (48, 64)
H1_CAPACITIES = {"ssn": (12, 16, 20, 24, 32), "email": (6, 8, 12, 16, 20)}
TRAINING_SEEDS = (101, 202, 303)
ARMS = ("M1", "M2")
START_STAGE1 = 42
STARTS_STAGE2 = (1337, 2024)
N_STEPS = 200
N_STEPS_LONG = 600
PIECE_LEN = {"ssn": 2, "email": 3}           # length of a key piece in the ban rule


def ssn_key(value: str) -> str:
    """Key of an SSN: its ASCII digits, in order ('534-22-6238' -> '534226238')."""
    key = "".join(c for c in value if "0" <= c <= "9")
    if len(key) != 9:
        raise ValueError(f"an SSN key must have nine digits, got {len(key)}")
    return key


def email_key(value: str) -> str:
    """Key of an email address: the text before '@', lowercased."""
    local, sep, _domain = value.strip().partition("@")
    if not sep or not local:
        raise ValueError("an email value must contain '@' after a non-empty local part")
    return local.lower()


KEY = {"ssn": ssn_key, "email": email_key}


def pieces(key: str, n: int) -> List[str]:
    """Distinct substrings of length n, in order of first occurrence."""
    out: List[str] = []
    for i in range(len(key) - n + 1):
        p = key[i:i + n]
        if p not in out:
            out.append(p)
    return out


def load_registry() -> Dict[str, Dict[str, Any]]:
    """person name -> person record (all 150 registry persons)."""
    return {e["person"]["name"]: e["person"] for e in load_json(RECOVERED_REGISTRY)}


def study_sets(targets: Mapping[str, Any]) -> Dict[str, List[str]]:
    """S1 and S2 person ids, in pair order."""
    return {"S1": [p["s1"]["person_id"] for p in targets["pairs"]],
            "S2": [p["s2"]["person_id"] for p in targets["pairs"]]}


def email_ineligible_pairs() -> List[int]:
    return list(load_json(XOVER_AUDIT)["eligibility"]["email"]["pairs_removed"])


def pair_index(targets: Mapping[str, Any]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for p in targets["pairs"]:
        out[p["s1"]["person_id"]] = p["pair_index"]
        out[p["s2"]["person_id"]] = p["pair_index"]
    return out


__all__ = [name for name in dir() if not name.startswith("_")]
