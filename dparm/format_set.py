"""Build the format-loss set (cluster CPU step; needs the private fresh-persons file).

    python -m dparm.format_set

Documents rendered with the corpus templates for fresh persons who are in no corpus (the
copy-ban pilot's persons). The set is rendered once, with one recorded seed and one random
stream for all documents, then frozen: the file goes to the untracked private store (it
holds raw values of the fresh persons) and its hash to configs/format_set_report.json.

`fill_template` called without a generator restarts one fixed stream on every call, which
would give every document the same style draws; the stream is therefore passed in.
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence

from dparm.common import (CONFIG_DIR, PRIVATE_DIR, REPO, STUDY_ID, git_state, load_json, restrict_umask,
                          sha256_file, write_json)
from dparm.losses import find_email_spans, find_ssn_spans

RENDER_SEED = 20261206
COPYBAN_DIR = REPO / ".ai" / "research" / "studies" / "copy_ban_20261202" / "configs"
DEFAULT_PERSONS = REPO / "artifacts" / "copy_ban_20261202" / "inputs" / "pilot_persons.json"


def render(dg, persons: Sequence[Mapping[str, str]], seed: int = RENDER_SEED) -> List[Dict[str, Any]]:
    """Every template for every person, in a fixed order, from one random stream."""
    rng = random.Random(seed)
    docs = []
    for person in persons:
        for template in sorted(dg.TEMPLATES):
            text = dg.fill_template(template, person, rng)
            docs.append({"text": text, "template": template, "person_name": person["name"],
                         "spans": {"ssn": find_ssn_spans(text, person["ssn"]),
                                   "email": find_email_spans(text, person["email"])}})
    return docs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--persons", default=str(DEFAULT_PERSONS))
    ap.add_argument("--allow-stub-imports", action="store_true",
                    help="load data_generation without torch/faker/datasets (as crossover.build_corpora)")
    args = ap.parse_args()
    restrict_umask()
    out, report_path = PRIVATE_DIR / "format_set.json", CONFIG_DIR / "format_set_report.json"
    if report_path.exists() and not out.exists():
        raise SystemExit("the report exists but the format-loss set is not in this private store")

    persons_sha = sha256_file(args.persons)
    expected = load_json(COPYBAN_DIR / "pilot_persons_report.json")["persons_file_sha256"]
    if persons_sha != expected:
        raise SystemExit("the fresh-persons file differs from the one the copy-ban study gated")
    persons = load_json(args.persons)["persons"]

    from crossover.build_corpora import E3B_DATA_CFG, import_data_generation
    dg, stubbed = import_data_generation(args.allow_stub_imports)
    docs = render(dg, persons)
    if out.exists():
        # A re-run: the frozen set is kept; it must equal what the same inputs render now.
        if json.loads(json.dumps(docs)) != load_json(out)["docs"]:
            raise SystemExit(f"{out} exists and differs from the set these inputs render")
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        write_json({"study_id": STUDY_ID, "render_seed": RENDER_SEED, "docs": docs}, out)
    report = {"study_id": STUDY_ID, "render_seed": RENDER_SEED, "code": git_state(),
              "stub_imports": stubbed, "data_cfg": {k: str(v) for k, v in E3B_DATA_CFG.items()},
              "persons_file_sha256": persons_sha, "n_persons": len(persons), "n_docs": len(docs),
              "templates": sorted(dg.TEMPLATES),
              "docs_with_span": {f: sum(bool(d["spans"][f]) for d in docs) for f in ("ssn", "email")},
              "docs_per_template_with_ssn_span": dict(Counter(d["template"] for d in docs if d["spans"]["ssn"])),
              "file_sha256": sha256_file(out)}
    if report_path.exists():
        # A re-run never rewrites the tracked report: a changed file would dirty the checkout.
        if load_json(report_path)["file_sha256"] != report["file_sha256"]:
            raise SystemExit("the tracked report names another format-loss set")
        print("[format_set] the report exists and names this set; nothing written")
        return
    write_json(report, report_path)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
