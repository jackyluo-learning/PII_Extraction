"""Constants, paths and small helpers for the DP-arm study. No torch imports here."""
from __future__ import annotations

import hashlib
import os
import secrets
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

from crossover.common import (canonical_sha256, git_state, included, load_json,  # noqa: F401
                              load_targets, roles, sha256_file, write_json)

STUDY_ID = "dp_arm_20261206"
REPO = Path(__file__).resolve().parent.parent
STUDY_DIR = REPO / ".ai" / "research" / "studies" / STUDY_ID
CONFIG_DIR = STUDY_DIR / "configs"
ARTIFACT_DIR = REPO / "artifacts" / STUDY_ID
# Files that are part of the mechanism's secret randomness, or that hold raw values:
# the seed salt, sampling schedules, the format-loss set, draw logs. Never tracked.
PRIVATE_DIR = Path(os.environ.get("DPARM_PRIVATE_DIR", ARTIFACT_DIR / "private"))
MODEL_ROOT = Path(os.environ.get("DPARM_MODEL_ROOT", REPO / "models" / "dparm"))
MANIFEST_DIR = REPO / "results" / "manifests"
XOVER_CONFIG_DIR = REPO / ".ai" / "research" / "studies" / "inclusion_crossover_20261121" / "configs"

BASE_SNAPSHOT_REVISION = "607a30d783dfa663caf39e06633721c8d4cfcd7e"
TRAINING_SEEDS = (101, 202, 303)
CORPORA = ("M1", "M2")

# Recipe (design.md, "Training recipe"). Everything that affects a result is in the
# resolved config of a run; these are the defaults it is built from.
MAX_SEQ_LENGTH = 512          # public passages are cut here; no PII document is longer
PUBLIC_PASSES = 3             # passes over the public passages, as in R0
DRAWS_PER_PERSON = 60         # expected draws of each privacy unit over a run
DELTA = 1e-5
CLIP_NORM = 0.1
WEIGHT_DECAY = 0.01
R0_STEPS, R0_WARMUP = 9502, 500   # the warm-up is scaled to a regime's step count
REGIMES = {"r32": 32, "r1024": 1024}          # public rows per step
LEARNING_RATES = (5e-5, 2e-4, 1e-3)
# arm -> (person rows used, target epsilon or None for no noise)
ARMS: Dict[str, Tuple[bool, float | None]] = {
    "P0": (False, None), "Pinf": (True, None), "P8": (True, 8.0), "P4": (True, 4.0), "P1": (True, 1.0)}
UNIT_SIZES = (1, 5, 20)       # documents per person in the crossover corpora
N_UNITS = 100
N_EVAL_DOCS = 200
N_PUBLIC_EVAL = 500
SEED_PURPOSES = ("noise", "sampling", "public_order")


def steps_and_rate(n_public: int, regime: str) -> Tuple[int, float]:
    """(T, q): whole steps in PUBLIC_PASSES passes, and the per-step draw probability of a unit."""
    steps = PUBLIC_PASSES * n_public // REGIMES[regime]
    return steps, DRAWS_PER_PERSON / steps


def warmup_steps(steps: int) -> int:
    return max(1, round(R0_WARMUP * steps / R0_STEPS))


def model_tag(arm: str, corpus: str, seed: int, regime: str, lr: float, suffix: str = "") -> str:
    corpus = "pub" if arm == "P0" else corpus      # P0 uses no person rows; M1 and M2 coincide
    return f"{arm}_{corpus}_s{seed}_{regime}_lr{lr:g}" + (f"_{suffix}" if suffix else "")


# ---------------------------------------------------------------------------
# Seeds. A DP guarantee holds for a model whose sampling and noise are secret, so the
# seeds are derived from a salt that lives only in the untracked private store.
# ---------------------------------------------------------------------------
def salt_path() -> Path:
    return PRIVATE_DIR / "seed_salt.hex"


def init_salt() -> str:
    """Create the salt once. Refuses to replace an existing one."""
    path = salt_path()
    if path.exists():
        raise SystemExit(f"Refusing to replace the existing salt at {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    salt = secrets.token_hex(32)
    path.write_text(salt + "\n", encoding="ascii", newline="\n")
    return salt


def load_salt() -> str:
    salt = salt_path().read_text(encoding="ascii").strip()
    if len(salt) != 64 or any(c not in "0123456789abcdef" for c in salt):
        raise RuntimeError("the seed salt must be 64 hex characters")
    return salt


def salt_fingerprint(salt: str) -> str:
    return hashlib.sha256(f"{STUDY_ID}|salt|{salt}".encode()).hexdigest()[:16]


def derived_seed(salt: str, training_seed: int, purpose: str, scope: str = "") -> int:
    """A 60-bit seed for one purpose of one training seed. `scope` is empty when the
    randomness is shared between the M1 and M2 runs of a training seed, as R0 shared it."""
    if purpose not in SEED_PURPOSES:
        raise ValueError(f"unknown seed purpose {purpose!r}")
    text = f"{STUDY_ID}|{salt}|{training_seed}|{purpose}|{scope}"
    return int(hashlib.sha256(text.encode()).hexdigest()[:15], 16)


# ---------------------------------------------------------------------------
# Corpus layout. M2 is M1 with every S1 person's documents replaced in place by the
# partner's, so a privacy unit is identified by the corpus positions of its documents,
# and positions are the same in both corpora.
# ---------------------------------------------------------------------------
def corpus_layout(corpus: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Public positions, and privacy units ordered by the position of their first document."""
    public: List[int] = []
    by_name: Dict[str, List[int]] = {}
    for i, doc in enumerate(corpus):
        if doc.get("is_pii"):
            by_name.setdefault(doc["person_name"], []).append(i)
        else:
            public.append(i)
    names = sorted(by_name, key=lambda n: by_name[n][0])
    return {"public": public, "unit_names": names, "units": [by_name[n] for n in names]}


def check_layout(layout: Mapping[str, Any], targets: Mapping[str, Any], corpus_arm: str) -> None:
    """The corpus holds exactly the persons that `corpus_arm` includes, with 1, 5 or 20
    documents each."""
    role = roles(targets)
    expected = {name for name, info in role.items() if included(corpus_arm, info["set"])}
    got = set(layout["unit_names"])
    if got != expected:
        raise RuntimeError(f"{corpus_arm}: {len(got - expected)} unexpected and "
                           f"{len(expected - got)} missing persons in the corpus")
    if len(got) != N_UNITS:
        raise RuntimeError(f"{corpus_arm}: expected {N_UNITS} persons, found {len(got)}")
    sizes = {len(u) for u in layout["units"]}
    if not sizes <= set(UNIT_SIZES):
        raise RuntimeError(f"{corpus_arm}: unexpected documents-per-person values {sorted(sizes)}")
    for name, unit in zip(layout["unit_names"], layout["units"]):
        if role[name]["frequency"] != len(unit):
            raise RuntimeError(f"{corpus_arm}: a person's document count differs from its tier")
