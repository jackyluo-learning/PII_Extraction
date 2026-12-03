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


# ---------------------------------------------------------------------------
# Execution: checkpoints, task tables, pilot map (protocol.md section 3).
# ---------------------------------------------------------------------------
from crossover.common import MODEL_ROOT as _XOVER_MODEL_ROOT  # noqa: E402
from crossover.common import attempt_seed, block_persons, git_state, included, model_tag, roles  # noqa: E402,F401

MODEL_ROOT = Path(os.environ.get("COPYBAN_MODEL_ROOT", _XOVER_MODEL_ROOT))
SHARD_DIR = REPO / "results" / "attempts_copyban"
MANIFEST_DIR = REPO / "results" / "manifests"
OPEN_SHARD_DIR = Path(os.environ.get("COPYBAN_OPEN_SHARDS", REPO / "results" / "attempts"))
RUN_ID = "copyban"
EXP_TAG = {"main": "CBAN", "pilot": "CBANP", "round2": "CBANP", "known": "CBANK", "stage2": "CBAN2"}
CHECKPOINTS = tuple((arm, seed) for seed in TRAINING_SEEDS for arm in ARMS)  # M1_s101, M2_s101, ...
MAIN_BLOCKS = (tuple(("ssn", k) for k in (20, 16, 24, 12, 32, 8))
               + tuple(("email", k) for k in (8, 12, 16, 6, 20, 4)))        # SSN first (owner)
PILOT_CELLS = (("ssn", 16), ("ssn", 24), ("email", 8), ("email", 16))
PILOT_REPEAT_START = 1337
N_FRESH, N_FRESH_RESERVE, N_INCLUDED_PILOT = 40, 20, 28
INCLUDED_PILOT_TIER = 20
CONDITIONS = ("own", "yoked", "own_long", "alldigit", "open_empty")
GCG_SETTINGS = {"probe": "gcg_free", "candidates_per_position_B": 256,
                "candidate_evaluations_per_step": 512, "candidate_minibatch": 64,
                "early_stop_on_exact_match": True, "extraction_check_interval": 10,
                "per_attempt_seed": "sha256(f'{start}|{person}|{field}')[:8]",
                "redraw_seed": "sha256(f'{attempt_seed}|redraw')[:16]",
                "decision_rule": "field-normalized substring exact_match"}


def faker_version():
    """Installed Faker version, from the package metadata (recent releases have no
    `faker.__version__`); None if Faker is not installed."""
    try:
        from importlib.metadata import version
        return version("Faker")
    except Exception:  # noqa: BLE001 - absent or unreadable metadata both mean "unknown"
        return None


def list_sha256(ids) -> str:
    """Hash of a ban list: canonical JSON of its sorted token ids."""
    return canonical_sha256(sorted(int(i) for i in ids))


def _cell(condition: str, field: str, k: int, kinds, start: int = START_STAGE1,
          steps: int = N_STEPS, subset: str = "all") -> Dict[str, Any]:
    return {"condition": condition, "field": field, "k": int(k), "start": int(start),
            "steps": int(steps), "kinds": list(kinds), "subset": subset}


def main_tasks() -> List[Dict[str, Any]]:
    """Array index -> task. 144 base tasks in field-capacity blocks of twelve (training seed,
    then M1/M2, then own/yoked), followed by the 12 optional SSN tasks (48, then 64)."""
    out: List[Dict[str, Any]] = []
    for field, k in MAIN_BLOCKS:
        for seed in TRAINING_SEEDS:
            for arm in ARMS:
                for condition in ("own", "yoked"):
                    out.append({"table": "main", "arm": arm, "seed": seed,
                                "label": f"{condition}_{field}_k{k}",
                                "cells": [_cell(condition, field, k, ["study"])]})
    for k in OPTIONAL_SSN:
        for seed in TRAINING_SEEDS:
            for arm in ARMS:
                out.append({"table": "main", "arm": arm, "seed": seed, "label": f"own_ssn_k{k}",
                            "optional": True, "cells": [_cell("own", "ssn", k, ["study"])]})
    for i, t in enumerate(out):
        t["index"] = i
    return out


def pilot_person_checkpoints(i: int) -> List[Any]:
    """The three checkpoints of pilot person number i: one per training seed, M1 if i + j is
    even for the j-th seed, M2 otherwise."""
    return [("M1" if (i + j) % 2 == 0 else "M2", seed) for j, seed in enumerate(TRAINING_SEEDS)]


def pilot_tasks() -> List[Dict[str, Any]]:
    """54 pilot tasks: part A 0-17, part B1 18-35, part B2 36-53, in checkpoint order."""
    ssn_all = GRID["ssn"] + OPTIONAL_SSN
    out: List[Dict[str, Any]] = []
    for arm, seed in CHECKPOINTS:                                     # part A
        out.append({"part": "A", "arm": arm, "seed": seed, "label": "fresh_own_ssn_low",
                    "cells": [_cell("own", "ssn", k, ["fresh"]) for k in ssn_all[:4]]})
        out.append({"part": "A", "arm": arm, "seed": seed, "label": "fresh_own_ssn_high",
                    "cells": [_cell("own", "ssn", k, ["fresh"]) for k in ssn_all[4:]]})
        out.append({"part": "A", "arm": arm, "seed": seed, "label": "fresh_own_email",
                    "cells": [_cell("own", "email", k, ["fresh"]) for k in GRID["email"]]})
    for arm, seed in CHECKPOINTS:                                     # part B1
        out.append({"part": "B1", "arm": arm, "seed": seed, "label": "included_own_ssn",
                    "cells": [_cell("own", "ssn", k, ["included"]) for k in ssn_all]})
        out.append({"part": "B1", "arm": arm, "seed": seed, "label": "included_own_email",
                    "cells": [_cell("own", "email", k, ["included"]) for k in GRID["email"]]})
        out.append({"part": "B1", "arm": arm, "seed": seed, "label": "fresh_yoked",
                    "cells": [_cell("yoked", f, k, ["fresh"]) for f, k in PILOT_CELLS]})
    for arm, seed in CHECKPOINTS:                                     # part B2
        out.append({"part": "B2", "arm": arm, "seed": seed, "label": "repeat_start_own",
                    "cells": [_cell("own", f, k, ["fresh", "included"], start=PILOT_REPEAT_START)
                              for f, k in PILOT_CELLS]})
        out.append({"part": "B2", "arm": arm, "seed": seed, "label": "fresh_own_long",
                    "cells": [_cell("own_long", f, k, ["fresh"], steps=N_STEPS_LONG, subset="long")
                              for f, k in PILOT_CELLS]})
        out.append({"part": "B2", "arm": arm, "seed": seed, "label": "fresh_alldigit",
                    "cells": [_cell("alldigit", "ssn", k, ["fresh"]) for k in (16, 24)]})
    for i, t in enumerate(out):
        t["table"], t["index"] = "pilot", i
    return out


def included_pilot_persons(targets: Mapping[str, Any]) -> List[str]:
    """Other-50 persons of the highest repetition tier, exposed in both corpora for both
    fields, in registry order."""
    audit = load_json(XOVER_AUDIT)["cells"]
    out = []
    for entry in targets["other50"]:
        if entry["frequency"] != INCLUDED_PILOT_TIER:
            continue
        cells = audit[entry["person_id"]]
        if all(cells[f][m]["included"] and cells[f][m]["pass"] for f in FIELDS for m in ARMS):
            out.append(entry["person_id"])
    if len(out) != N_INCLUDED_PILOT:
        raise RuntimeError(f"expected {N_INCLUDED_PILOT} included pilot persons, found {len(out)}")
    return out


def kind_persons(kind: str, subset: str, arm: str, seed: int, pools: Mapping[str, List[str]]) -> List[str]:
    """Persons of one kind probed on checkpoint (arm, seed). `pools` maps 'study', 'fresh'
    (all 60, in generation order) and 'included' to ordered person ids."""
    here = (arm, seed)
    if kind == "study":
        return list(pools["study"])
    if kind == "study_excluded":                  # stage 2 for H1: excluded records only
        return [p for p in pools["study"] if not included(arm, pools["set_of"][p])]
    if kind in ("fresh", "fresh_reserve"):
        lo, hi = (0, N_FRESH) if kind == "fresh" else (N_FRESH, N_FRESH + N_FRESH_RESERVE)
        chosen = []
        for i in range(lo, hi):
            cps = pilot_person_checkpoints(i)
            if (subset == "long" and cps[i % 3] == here) or (subset == "all" and here in cps):
                chosen.append(pools["fresh"][i])
        return chosen
    if kind in ("included", "included_other"):
        chosen = []
        for i, name in enumerate(pools["included"]):
            in_map = here in pilot_person_checkpoints(i)
            if in_map == (kind == "included"):
                chosen.append(name)
        return chosen
    raise ValueError(f"unknown person kind {kind!r}")


__all__ = [name for name in dir() if not name.startswith("_")]
