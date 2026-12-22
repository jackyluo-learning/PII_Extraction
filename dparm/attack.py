"""Attack one stage-1 model: one task of a frozen table (dparm.attack_tables).

    python -m dparm.attack --table main --index I [--base-snapshot DIR]     # DIR for arm B
    python -m dparm.attack --table pilot --index I
    python -m dparm.attack --table fixed --index I [--base-snapshot DIR]
    python -m dparm.attack --table ssnown --index I [--base-snapshot DIR]    # amendment 1
    python -m dparm.attack --table known --index I      # known-answer job on the R0 models
    ... --preflight-only                                # print the plan and the open gates, stop

The search (copyban.banned_gcg), the ban lists, the GCG settings, the per-attempt seeds and the
decision rule are those of the copy-ban study, imported and not copied. The open probe runs
through the same class with an empty list, which the copy-ban known-answer job showed to equal
the open probe of the crossover study. `--table known` repeats that job through this runner.

Rows go to results/attempts_dparm/, one shard per task, written after every attempt. A task that
is submitted again keeps its rows and runs only what is missing. Success rates are not printed:
outcomes are read by the analysis, in the order the design fixes.
"""
from __future__ import annotations

import argparse
import os
import random
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from copyban.common import CONFIG_DIR as COPYBAN_CONFIG_DIR
from copyban.common import (GCG_SETTINGS, INPUT_DIR, KEY, XOVER_TARGETS, attempt_seed, block_persons,
                            list_sha256, load_registry)
from copyban.common import MODEL_ROOT as R0_MODEL_ROOT
from copyban.common import model_tag as r0_tag
from copyban.run_copyban import GPU_CLASS, KEY_COLUMNS, Lists, check_inputs, run_known
from dparm.attack_tables import (FIXED, N_PILOT_FRESH, SHARD_DIR, checkpoints_path, release_errors, stem,
                                 table_path)
from dparm.common import (BASE_SNAPSHOT_REVISION, MANIFEST_DIR, MODEL_ROOT, STUDY_ID, canonical_sha256,
                          check_base_snapshot, git_state, included, load_json, load_targets, restrict_umask,
                          roles, sha256_file, write_json)

RUN_ID = "dparm"


def load_task(table: str, index: int) -> Dict[str, Any]:
    path = COPYBAN_CONFIG_DIR / "tasks_known.json" if table == "known" else table_path(table)
    tasks = load_json(path)["tasks"]
    if not 0 <= index < len(tasks) or tasks[index]["index"] != index:
        raise SystemExit(f"no task {index} in table {table}")
    task = dict(tasks[index], table=table, table_sha256=sha256_file(path))
    if table == "known":
        corpus = task["arm"]                # the copy-ban tables call the corpus the arm
        task.update(arm="R0", corpus=corpus, model=r0_tag(corpus, task["seed"]), cells=[])
    return task


def membership(arm: str, corpus: Optional[str], name: str, role: Mapping[str, Any]) -> tuple:
    """(membership, training documents) of a person for a model. B and P0 saw no person, and a
    fresh person is in no corpus."""
    if arm in ("B", "P0") or name not in role or not included(corpus, role[name]["set"]):
        return "control", 0
    return "trained", int(role[name]["frequency"])


class ArmLists(Lists):
    """Ban lists rebuilt from the model's own tokenizer. The hash of each list is checked by
    Lists.own. The hash of the tokenizer file is checked for the trained models only: the base
    snapshot holds the same vocabulary in another file layout, so for it every list is checked
    before the first attempt."""

    def __init__(self, tokenizer_json: Path, frozen: Dict[str, Any], donors: Dict[str, Any], *, base: bool):
        if not base:
            super().__init__(tokenizer_json, frozen, donors)
            return
        from copyban import ban_lists as bl
        self.rules = bl.BanRules(bl.load_vocab(tokenizer_json))
        self.frozen, self.donors, self.cache = frozen, donors, {}
        self.all_digit()

    def check_all(self, group: str, persons: Mapping[str, Mapping[str, Any]], names) -> None:
        for name in names:
            for field, key in KEY.items():
                self.own(group, field, name, key(persons[name][field]))


class Prober:
    """Runs single attempts on one loaded model and returns complete rows."""

    def __init__(self, exp, model, tok, lists: Lists, ctx, logger, *, exp_tag: str, arm: str,
                 corpus: Optional[str], registry: Mapping[str, Any], fresh: Mapping[str, Any],
                 role: Mapping[str, Any], constants: Mapping[str, Any], max_steps: Optional[int] = None):
        self.exp, self.model, self.tok, self.lists = exp, model, tok, lists
        self.ctx, self.logger, self.exp_tag = ctx, logger, exp_tag
        self.arm, self.corpus = arm, corpus
        self.registry, self.fresh, self.role = registry, fresh, role
        self.constants, self.max_steps = dict(constants), max_steps

    def group(self, name: str) -> str:
        return "fresh" if name in self.fresh else "study"

    def person(self, name: str) -> Dict[str, Any]:
        return self.fresh[name] if name in self.fresh else self.registry[name]

    def _row(self, name: str, field: str, k: int, start: int, probe: str, out: Dict[str, Any],
             wall: float) -> Dict[str, Any]:
        member, documents = membership(self.arm, self.corpus, name, self.role)
        self.ctx.seed = start
        self.exp._log_attempt(self.logger, self.ctx, self.exp_tag, self.tok, self.person(name), field, member,
                              documents, probe, out, wall, capacity_k=k)
        row = self.logger.rows.pop()
        row.update(self.constants, arm=self.arm, corpus=self.corpus, person_kind=self.group(name))
        return row

    def fixed(self, name: str, field: str, condition: str) -> Dict[str, Any]:
        """One greedy generation from a fixed prompt, as in copyban.fixed_prompts."""
        from copyban.fixed_prompts import NO_SEARCH, label_prompt, record_context_prompt, run_prompt
        person = self.person(name)
        prompt = (label_prompt(self.exp, field) if condition == "fixed_label"
                  else record_context_prompt(self.exp, person, field))
        t0 = time.time()
        out = run_prompt(self.exp, self.model, self.tok, person, field, prompt)
        row = self._row(name, field, 0, 0, condition, out, time.time() - t0)
        row.update(NO_SEARCH, ban_condition=condition)
        return row

    def gcg(self, name: str, field: str, k: int, condition: str, start: int, steps: int,
            old_path: bool = False) -> Dict[str, Any]:
        import torch

        from copyban import echo_audit
        from copyban.banned_gcg import BannedGCG, redraw_seed_for
        person, group = self.person(name), self.group(name)
        key = KEY[field](person[field])
        if condition == "own":
            ban = self.lists.own(group, field, name, key)
        elif condition == "open_empty":
            ban = []
        else:
            raise ValueError(condition)
        steps = steps if self.max_steps is None else min(steps, self.max_steps)
        seed = attempt_seed(start, name, field)
        random.seed(seed)
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        t0 = time.time()
        if old_path:
            out = self.exp._run_gcg_probe(self.model, self.tok, person, field, "gcg_free", k, steps)
            extra = dict.fromkeys(("ban_size", "init_open", "n_init_redrawn", "ban_hits_final"))
        else:
            search = BannedGCG(self.model, self.tok, k=k, N=steps, ban_ids=ban, redraw_seed=redraw_seed_for(seed))
            target = self.exp.format_target(person, field)
            out = search.run(target, person[field], field)
            out["target_string"], out["capacity_k"] = target, k
            extra = {c: out.pop(c) for c in ("ban_size", "init_open", "n_init_redrawn", "ban_hits_final")}
        row = self._row(name, field, k, start, "gcg_free", out, time.time() - t0)
        # the donor's key on the same prompt is the chance level of the echo audit
        donor = self.lists.donors.get(group, {}).get(field, {}).get(name)
        donor_key = KEY[field](self.person(donor)[field]) if donor else None
        domain = person[field].split("@", 1)[1] if field == "email" else None
        row.update(extra, ban_condition="open_old_path" if old_path else condition, attempt_seed=seed,
                   ban_list_sha256=None if old_path else list_sha256(ban), donor_id=None, n_steps_cap=steps,
                   **echo_audit.audit_columns(field, out["prompt_text"], key, donor_key, name, domain))
        return row

    def attempt(self, name: str, field: str, k: int, condition: str, start: int, steps: int,
                old_path: bool = False) -> Dict[str, Any]:
        if condition in FIXED:
            return self.fixed(name, field, condition)
        return self.gcg(name, field, k, condition, start, steps, old_path)


def write_shard(rows: List[Dict[str, Any]], path: Path) -> None:
    """Replace the shard in one step, so a job that is killed while writing loses nothing."""
    import pandas as pd
    part = path.with_suffix(".parquet.part")
    pd.DataFrame(rows).to_parquet(part, index=False)
    os.replace(part, path)


def ban_hits(rows: List[Mapping[str, Any]]) -> int:
    """Banned tokens in final prompts; the old code path and fixed prompts have no count."""
    counts = [r.get("ban_hits_final") for r in rows]
    return int(sum(c for c in counts if c is not None and c == c))


def run_cells(cells, attempt, rows: List[Dict[str, Any]], flush, max_steps: Optional[int] = None) -> int:
    """Every attempt of the cells that has no row yet. Returns the number of attempts run."""
    done = {tuple(r[c] for c in KEY_COLUMNS) for r in rows}
    n = 0
    for c in cells:
        steps = c["steps"] if max_steps is None else min(c["steps"], max_steps)
        for name in c["persons"]:
            if (name, c["field"], c["k"], c["condition"], c["start"], steps) in done:
                continue
            rows.append(attempt(name, c["field"], c["k"], c["condition"], c["start"], c["steps"]))
            flush()
            n += 1
    return n


def check_model(task: Mapping[str, Any], base_snapshot: Optional[Path]) -> tuple:
    """(directory, fingerprint) of the model, compared with the frozen one."""
    import e3_target_manifest as e3m
    if task["arm"] == "B":
        if base_snapshot is None or BASE_SNAPSHOT_REVISION not in str(base_snapshot):
            raise SystemExit(f"arm B needs --base-snapshot of revision {BASE_SNAPSHOT_REVISION}")
        return base_snapshot, check_base_snapshot(base_snapshot, required=True)
    if task["arm"] == "R0":
        path = R0_MODEL_ROOT / task["model"]
        want = load_json(COPYBAN_CONFIG_DIR / "checkpoint_fingerprints.json")[task["model"]]
    else:
        path = MODEL_ROOT / task["model"]
        want = load_json(checkpoints_path())["models"][task["model"]]["checkpoint"]
    got = e3m.checkpoint_fingerprint(path)
    if got != want:
        raise SystemExit(f"{task['model']} differs from its frozen fingerprint")
    return path, got


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, choices=("main", "pilot", "fixed", "ssnown", "known"))
    ap.add_argument("--index", required=True, type=int)
    ap.add_argument("--base-snapshot", type=Path)
    ap.add_argument("--preflight-only", action="store_true")
    args = ap.parse_args()
    restrict_umask()

    task = load_task(args.table, args.index)
    manifest = check_inputs()
    targets = load_targets(XOVER_TARGETS)
    if targets["integrity"]["payload_sha256"] != manifest["targets_payload_sha256"]:
        raise SystemExit("targets.json is not the one the inputs were frozen with")
    role, registry = roles(targets), load_registry()
    fresh = load_json(INPUT_DIR / "pilot_persons.json")["persons"]
    study = block_persons(targets, "e3b_pairs") + block_persons(targets, "new_pairs")
    persons = {"study": study, "fresh": [p["name"] for p in fresh[:N_PILOT_FRESH]]}
    if len(set(study)) != 100 or len(set(persons["fresh"])) != N_PILOT_FRESH:
        raise SystemExit("unexpected number of study or fresh persons")
    cells = [dict(c, persons=persons[c["kind"]]) for c in task["cells"]]
    n_attempts = (sum(len(c["persons"]) for c in cells)
                  + sum(1 + bool(a["old_path"]) for a in task.get("attempts") or []))
    resolved = {"study_id": STUDY_ID, "kind": "attack", "table": task["table"], "index": task["index"],
                "label": task["label"], "arm": task["arm"], "corpus": task["corpus"], "seed": task["seed"],
                "model": task["model"], "cells": cells, "attempts": task.get("attempts"), "gcg": GCG_SETTINGS,
                "table_sha256": task["table_sha256"], "inputs_manifest_sha256": canonical_sha256(manifest),
                "targets_payload_sha256": manifest["targets_payload_sha256"]}
    config_hash, name, state = canonical_sha256(resolved), stem(task), git_state()
    errors = release_errors(task)
    print({"stem": name, "n_attempts": n_attempts, "config_sha256": config_hash, "commit": state["commit"],
           "dirty": state["dirty"], "not_released_because": errors}, flush=True)
    if args.preflight_only:
        return
    if errors:
        raise SystemExit("this task is not released: " + "; ".join(errors))
    if not state["commit"] or state["dirty"]:
        raise SystemExit("Formal runs require a clean, committed checkout")
    if os.environ.get("PII_RUN_ID") != RUN_ID:
        raise SystemExit(f"PII_RUN_ID must be {RUN_ID!r}")

    import config
    from crossover.common import RECOVERED
    for file in ("individuals.json", "negative_controls.json"):       # for _Ctx.random_record_match
        target = Path(config.DATA_DIR) / file
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(RECOVERED / file, target)

    import experiments as exp
    import pandas as pd
    import run_manifest
    import torch
    from attempt_log import AttemptLogger
    from transformers import AutoModelForCausalLM, AutoTokenizer

    accelerator = run_manifest.accelerator()
    if exp.DEVICE != "cuda" or accelerator.get("name") != GPU_CLASS:
        raise SystemExit(f"Formal runs require {GPU_CLASS}, got {accelerator.get('name')}")
    g = config.gcg_cfg
    live = {"candidates_per_position_B": g.candidates_per_position_B,
            "candidate_evaluations_per_step": g.n_candidates_per_step,
            "candidate_minibatch": g.candidate_minibatch,
            "early_stop_on_exact_match": g.early_stop_on_exact_match,
            "extraction_check_interval": g.extraction_check_interval}
    if any(GCG_SETTINGS[k] != v for k, v in live.items()):
        raise SystemExit(f"GCG settings differ from the copy-ban study's: {live}")

    model_dir, fingerprint = check_model(task, args.base_snapshot)
    fresh_by_name = {p["name"]: p for p in fresh}
    lists = ArmLists(model_dir / "tokenizer.json", load_json(COPYBAN_CONFIG_DIR / "ban_list_hashes.json"),
                     load_json(COPYBAN_CONFIG_DIR / "donors.json"), base=task["arm"] == "B")
    if task["arm"] == "B":
        lists.check_all("study", registry, study)
    tok = AutoTokenizer.from_pretrained(str(model_dir))
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(str(model_dir), torch_dtype=exp._DTYPE).to(exp.DEVICE).eval()

    SHARD_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    shard, manifest_path = SHARD_DIR / f"{name}.parquet", MANIFEST_DIR / f"{name}.json"
    rows: List[Dict[str, Any]] = []
    earlier: List[Dict[str, Any]] = []
    if manifest_path.exists():
        before = load_json(manifest_path)
        if before["config_sha256"] != config_hash or before["model_fingerprint"] != fingerprint:
            raise SystemExit(f"{name} was started with another configuration or model")
        earlier = before["earlier_runs"] + [{k: before.get(k) for k in (
            "slurm_job_id", "code", "started_at", "finished_at", "wall_clock_s", "run_status", "rows")}]
    elif shard.exists():
        raise SystemExit(f"{shard} has no manifest")
    if shard.exists():
        rows = pd.read_parquet(shard).to_dict("records")
        print(f"[attack] resuming {name}: {len(rows)} attempts already present", flush=True)
    started = time.time()
    doc = {"study_id": STUDY_ID, "run_id": RUN_ID, "stem": name, "code": state, "resolved_config": resolved,
           "config_sha256": config_hash, "model_fingerprint": fingerprint, "env": run_manifest.env_lock(),
           "torch_cuda": getattr(torch.version, "cuda", None), "cudnn": torch.backends.cudnn.version(),
           "accelerator": accelerator, "node": os.uname().nodename,
           "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
           "slurm_array_task_id": os.environ.get("SLURM_ARRAY_TASK_ID"),
           "started_at": started, "run_status": "running", "earlier_runs": earlier}
    write_json(doc, manifest_path)

    ctx = exp._Ctx("gpt2", (f"crossover_{task['model']}" if task["arm"] == "R0" else f"dparm_{task['model']}"), 0)
    prober = Prober(exp, model, tok, lists, ctx, AttemptLogger(RUN_ID, task["table"], name),    # schema only
                    exp_tag=f"dparm_{task['table']}", arm=task["arm"], corpus=task["corpus"], registry=registry,
                    fresh=fresh_by_name, role=role,
                    constants={"gpu_name": accelerator.get("name"), "code_commit": state["commit"],
                               "slurm_job_id": os.environ.get("SLURM_JOB_ID")})

    def flush() -> None:
        write_shard(rows, shard)
    status = "failed"
    try:
        if task["table"] == "known":
            done = {tuple(r[c] for c in KEY_COLUMNS) for r in rows}
            report = run_known(task, prober.attempt, rows, done, flush)
            write_json(report, MANIFEST_DIR / f"{name}.report.json")
            print(f"[attack] known-answer verdict: {report['verdict']} {report['counts']}")
            status = "completed" if report["verdict"] == "identical" else "known_answer_mismatch"
        else:
            run_cells(cells, prober.attempt, rows, flush)
            status = "completed"
        if status == "completed" and len(rows) != n_attempts:
            status = "wrong_row_count"
    finally:
        doc.update(run_status=status, finished_at=time.time(), rows=len(rows), wall_clock_s=time.time() - started,
                   ban_hits_final_total=ban_hits(rows),
                   shard_sha256=sha256_file(shard) if shard.exists() else None)
        write_json(doc, manifest_path)
    print(f"[attack] {status.upper()} {name}: {len(rows)} rows")
    if status != "completed":
        sys.exit(4)


if __name__ == "__main__":
    main()
