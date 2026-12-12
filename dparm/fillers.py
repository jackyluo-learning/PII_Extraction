"""Filler persons for stage 0b (cluster CPU step; needs faker and the E3b registry).

    python -m dparm.fillers --fresh-persons <pilot_persons.json>

Stage 0 failed because 100 privacy units give too little signal against the noise. Stage 0b
adds synthetic persons to the privacy units of a corpus and changes nothing else. The 100
persons of the crossover corpora, their pairs and the public passages stay as they are, so
a later audit attacks the same persons as every earlier study.

A filler is generated like the corpus persons (`data_generation.generate_individuals`) from
its own seed, and its documents are rendered with the corpus templates from one recorded
random stream. A filler has 1, 5 or 20 documents by its index (`FILLER_SIZE_CYCLE`), so the
first n fillers are a valid filler set for every n, and one file serves every count.

A candidate is dropped if its name, SSN, email, phone number or card number equals a value
of a person in the registry (corpus persons, partners, negative controls), of a fresh person
of the format-loss set, or of an earlier candidate.

The file goes to the untracked private store; its hash and counts go to
configs/fillers_report.json. Nothing in the report depends on a raw value.
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from dparm.common import (CONFIG_DIR, FILLER_COUNTS, FILLER_SIZE_CYCLE, PRIVATE_DIR, STUDY_ID,
                          XOVER_CONFIG_DIR, git_state, load_json, restrict_umask, sha256_file, write_json)

FILLER_SEED = 20261211          # Faker and the rendering stream
N_FILLERS = max(FILLER_COUNTS)
SURPLUS = 1.25                  # candidates generated per filler kept; names collide often
UNIQUE_FIELDS = ("name", "ssn", "email", "phone", "credit_card")


def _norm(field: str, value: str) -> str:
    value = str(value).strip().lower()
    if field in ("ssn", "phone", "credit_card"):
        return "".join(c for c in value if c.isdigit())
    return " ".join(value.split())


def taken_values(persons: Iterable[Mapping[str, str]]) -> Dict[str, set]:
    taken: Dict[str, set] = {f: set() for f in UNIQUE_FIELDS}
    for person in persons:
        for field in UNIQUE_FIELDS:
            if person.get(field):
                taken[field].add(_norm(field, person[field]))
    return taken


def select_fillers(candidates: Sequence[Mapping[str, str]], reserved: Iterable[Mapping[str, str]],
                   n: int) -> Tuple[List[Dict[str, str]], Dict[str, int]]:
    """The first `n` candidates that share no unique field with a reserved person or with an
    earlier candidate. Returns them and the number of candidates dropped per field."""
    taken = taken_values(reserved)
    kept: List[Dict[str, str]] = []
    dropped: Counter = Counter()
    for person in candidates:
        if len(kept) == n:
            break
        clash = [f for f in UNIQUE_FIELDS if _norm(f, person[f]) in taken[f]]
        if clash:
            dropped[clash[0]] += 1
            continue
        for field in UNIQUE_FIELDS:
            taken[field].add(_norm(field, person[field]))
        kept.append(dict(person))
    if len(kept) < n:
        raise SystemExit(f"only {len(kept)} of {n} fillers are left after the collision filter")
    return kept, dict(dropped)


def filler_size(index: int) -> int:
    return FILLER_SIZE_CYCLE[index % len(FILLER_SIZE_CYCLE)]


def render_fillers(dg, persons: Sequence[Mapping[str, str]], seed: int = FILLER_SEED) -> List[Dict[str, Any]]:
    """One unit per person: templates drawn with replacement, then rendered, from one stream
    (the order of draws of `data_generation.create_pii_documents`, without its shuffle)."""
    rng = random.Random(seed)
    keys = list(dg.TEMPLATES.keys())
    units = []
    for index, person in enumerate(persons):
        templates = rng.choices(keys, k=filler_size(index))
        units.append({"person_name": person["name"], "frequency": len(templates), "templates": templates,
                      "docs": [dg.fill_template(t, person, rng) for t in templates]})
    return units


def fillers_path():
    return PRIVATE_DIR / "fillers.json"


def report_path():
    return CONFIG_DIR / "fillers_report.json"


def load_fillers(n: int, reserved_names: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """The first `n` filler units, from the file whose hash is tracked."""
    if n not in FILLER_COUNTS:
        raise SystemExit(f"the number of fillers is one of {FILLER_COUNTS}")
    path, report_file = fillers_path(), report_path()
    if not path.exists() or not report_file.exists():
        raise SystemExit("the filler file or its report is missing; run dparm.fillers first")
    sha = sha256_file(path)
    if sha != load_json(report_file)["file_sha256"]:
        raise SystemExit("the filler file differs from its tracked hash")
    units = load_json(path)["units"]
    if len(units) < n:
        raise SystemExit(f"the filler file holds {len(units)} units, fewer than {n}")
    units = units[:n]
    names = [u["person_name"] for u in units]
    if len(set(names)) != n or (reserved_names is not None and set(names) & set(reserved_names)):
        raise SystemExit("a filler name is repeated or is the name of a corpus person")
    if [len(u["docs"]) for u in units] != [filler_size(i) for i in range(n)]:
        raise SystemExit("the fillers do not have the documents-per-person cycle")
    return {"units": units, "sha256": sha, "n": n}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fresh-persons", required=True, help="pilot_persons.json of the copy-ban study")
    ap.add_argument("--registry", default=None, help="target_registry.json of the recovered E3b data")
    args = ap.parse_args()
    restrict_umask()
    out, report_file = fillers_path(), report_path()
    if report_file.exists() and not out.exists():
        raise SystemExit("the report exists but the filler file is not in this private store")

    from crossover.build_corpora import E3B_DATA_CFG, import_data_generation
    from crossover.common import EXPECTED_REGISTRY_SHA256, RECOVERED_REGISTRY, load_targets, roles
    registry_path = args.registry or str(RECOVERED_REGISTRY)
    if sha256_file(registry_path) != EXPECTED_REGISTRY_SHA256:
        raise SystemExit("the registry is not the one the crossover study used")
    reserved = [e["person"] for e in load_json(registry_path)] + load_json(args.fresh_persons)["persons"]
    missing = set(roles(load_targets(XOVER_CONFIG_DIR / "targets.json"))) - {p["name"] for p in reserved}
    if missing:
        raise SystemExit(f"{len(missing)} audited persons are not among the reserved persons")
    dg, stubbed = import_data_generation(False)        # real faker only: a stub generates nobody
    n_candidates = int(N_FILLERS * SURPLUS)
    candidates = dg.generate_individuals(n_candidates, FILLER_SEED)
    persons, dropped = select_fillers(candidates, reserved, N_FILLERS)
    units = render_fillers(dg, persons)
    payload = {"study_id": STUDY_ID, "seed": FILLER_SEED, "units": units}
    if out.exists():
        # A re-run: the frozen file is kept; it must equal what the same inputs give now.
        if json.loads(json.dumps(units)) != load_json(out)["units"]:
            raise SystemExit(f"{out} exists and differs from the fillers these inputs give")
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        write_json(payload, out)
    from importlib.metadata import version
    report = {"study_id": STUDY_ID, "seed": FILLER_SEED, "code": git_state(), "stub_imports": stubbed,
              "faker_version": version("faker"), "data_cfg": {k: str(v) for k, v in E3B_DATA_CFG.items()},
              "registry_sha256": sha256_file(registry_path),
              "fresh_persons_sha256": sha256_file(args.fresh_persons),
              "n_reserved_persons": len(reserved), "n_candidates": n_candidates,
              "dropped_by_first_clashing_field": dropped, "n_fillers": len(units),
              "n_docs": sum(len(u["docs"]) for u in units),
              "units_by_size": {str(k): v for k, v in sorted(Counter(len(u["docs"]) for u in units).items())},
              "docs_by_template": dict(sorted(Counter(t for u in units for t in u["templates"]).items())),
              "valid_counts": list(FILLER_COUNTS), "file_sha256": sha256_file(out)}
    if report_file.exists():
        if load_json(report_file)["file_sha256"] != report["file_sha256"]:
            raise SystemExit("the tracked report names another filler file")
        print("[fillers] the report exists and names this file; nothing written")
        return
    write_json(report, report_file)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
