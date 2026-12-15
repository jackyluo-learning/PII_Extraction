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
# Per-run records that are un-noised functions of person rows or of the secret coins:
# losses and gradient norms of person rows, held-in losses, realised draws.
PRIVATE_RUN_DIR = PRIVATE_DIR / "runs"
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
SEED_PURPOSES = ("noise", "sampling", "document", "public_order",
                 "canary_tokens", "canary_coordinates", "canary_coins", "canary_draws")
GPT2_TENSORS, GPT2_ELEMENTS = 148, 124_439_808     # trainable tensors and elements of GPT-2 124M
# Stage 0b (stage0b.md): filler persons added to the privacy units of a corpus. A filler has
# 1, 5 or 20 documents in the proportions of the crossover corpora (10%, 30%, 60%), by its
# index, so every prefix of the filler list has the same mix. With the 100 persons of a corpus
# the two counts give 12,800 and 25,600 privacy units.
FILLER_SIZE_CYCLE = (1, 5, 5, 5, 20, 20, 20, 20, 20, 20)
FILLER_COUNTS = (12_700, 25_500)


def steps_and_rate(n_public: int, regime: str) -> Tuple[int, float]:
    """(T, q): whole steps in PUBLIC_PASSES passes, and the per-step draw probability of a unit."""
    steps = PUBLIC_PASSES * n_public // REGIMES[regime]
    return steps, DRAWS_PER_PERSON / steps


def warmup_steps(steps: int) -> int:
    return max(1, round(R0_WARMUP * steps / R0_STEPS))


def model_tag(arm: str, corpus: str, seed: int, regime: str, lr: float, suffix: str = "",
              fillers: int = 0) -> str:
    """`fillers` is part of the tag also for P0: its nominal batch size counts the fillers."""
    corpus = "pub" if arm == "P0" else corpus      # P0 uses no person rows; M1 and M2 coincide
    return (f"{arm}_{corpus}_s{seed}_{regime}_lr{lr:g}" + (f"_f{fillers}" if fillers else "")
            + (f"_{suffix}" if suffix else ""))


def units_key(seed: int, regime: str, fillers: int = 0) -> str:
    """Key of a sampling schedule in configs/schedules.json and stem of its file name."""
    return f"s{seed}_{regime}" + (f"_f{fillers}" if fillers else "")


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
    os.chmod(path, 0o600)          # owner only; no effect on Windows
    return salt


def restrict_umask() -> None:
    """New files and directories are for the owner only. Called by every command that
    writes into the private store."""
    os.umask(0o077)


def load_salt() -> str:
    salt = salt_path().read_text(encoding="ascii").strip()
    if len(salt) != 64 or any(c not in "0123456789abcdef" for c in salt):
        raise RuntimeError("the seed salt must be 64 hex characters")
    return salt


def salt_fingerprint(salt: str) -> str:
    return hashlib.sha256(f"{STUDY_ID}|salt|{salt}".encode()).hexdigest()[:16]


def derived_seed(salt: str, training_seed: int, purpose: str, scope: str) -> int:
    """A 60-bit seed for one purpose of one training seed within one scope. Runs that share
    a scope share that randomness, so the scope names everything a stream is shared
    across: see noise_scope and schedule_scope."""
    if purpose not in SEED_PURPOSES:
        raise ValueError(f"unknown seed purpose {purpose!r}")
    if not scope:
        raise ValueError("a seed needs a scope")
    text = f"{STUDY_ID}|{salt}|{training_seed}|{purpose}|{scope}"
    return int(hashlib.sha256(text.encode()).hexdigest()[:15], 16)


def noise_scope(arm: str, corpus: str, regime: str, lr: float, *, stage: str, corpus_sha256: str,
                fillers: int = 0, fillers_sha256: str = "") -> str:
    """Every model has its own noise stream. Two models that shared one could be combined
    to cancel the noise, and they would have no joint guarantee. The stage and the hash of
    the corpus file are part of the scope, so the same settings on other data or in another
    stage draw other noise. The tag suffix is left out on purpose: a reproducibility repeat
    has to redraw the same noise, and only one of the two models may be released. Models
    with filler persons name their number and the hash of the filler file; without fillers
    the scope is the one of stage 0."""
    if len(corpus_sha256) != 64:
        raise ValueError("the noise scope needs the sha256 of the corpus file")
    scope = f"{stage}|{arm}|{corpus}:{corpus_sha256}|{regime}|lr{lr:g}"
    if fillers:
        if len(fillers_sha256) != 64:
            raise ValueError("the noise scope needs the sha256 of the filler file")
        scope += f"|f{fillers}:{fillers_sha256}"
    return scope


def schedule_scope(regime: str, fillers: int = 0) -> str:
    """One sampling schedule per training seed, regime and number of filler persons. The
    arms and the two corpora of a training seed share it (the paired design), so a guarantee
    is stated per model and not for several models together."""
    return regime + (f"|f{fillers}" if fillers else "")


def base_pin_path() -> Path:
    return CONFIG_DIR / "base_snapshot.json"


BASE_FILES = ("config.json", "generation_config.json", "merges.txt", "model.safetensors",
              "tokenizer.json", "tokenizer_config.json", "vocab.json")


def base_fingerprint(path: os.PathLike) -> Dict[str, Any]:
    """Hashes of the files that loading the base model and its tokenizer reads. Other files
    in a shared cache directory do not count, so a file added there later changes nothing."""
    root = Path(path)
    files = {name: sha256_file(root / name) for name in BASE_FILES if (root / name).is_file()}
    if not {"config.json", "model.safetensors"} <= set(files):
        raise SystemExit(f"{root} holds no config.json or no model.safetensors")
    return {"files": files, "sha256": canonical_sha256(files)}


def check_base_snapshot(path: os.PathLike, *, required: bool) -> Dict[str, Any]:
    """Content fingerprint of the base snapshot, compared with the tracked pin that
    dparm.base_pin wrote once. The revision in a path proves nothing by itself. The pin is
    trust on first use: compare its model.safetensors hash once with an independent record."""
    fingerprint = base_fingerprint(path)
    pin = base_pin_path()
    if not pin.exists():
        if required:
            raise SystemExit("the base snapshot is not pinned; run dparm.base_pin first")
        return {"sha256": fingerprint["sha256"], "pinned": False}
    if load_json(pin)["sha256"] != fingerprint["sha256"]:
        raise SystemExit("the base snapshot differs from the pinned one")
    return {"sha256": fingerprint["sha256"], "pinned": True}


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
