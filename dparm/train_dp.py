"""Fine-tune one model of the DP-arm study.

    python -m dparm.train_dp --arm P1 --corpus M1 --seed 101 --regime r32 --lr 5e-5 \
        --base-snapshot <dir of revision 607a30d7...> --stage stage0

Arms: P0 (public rows only), Pinf (person sampling and clipping, no noise), P8, P4, P1
(person-level DP at the stated epsilon). Every row is one unpadded document; every row
gradient is clipped; dropout is off; 32-bit floats. Writes models/dparm/<tag>/ (refuses to
reuse a directory) and results/manifests/dparm__train__<tag>.json.

`--timing-steps N` runs N steps, saves no model and writes a timing manifest only.
"""
from __future__ import annotations

import argparse
import os
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from dparm.common import (ARMS, BASE_SNAPSHOT_REVISION, CLIP_NORM, CONFIG_DIR, CORPORA, DELTA,
                          LEARNING_RATES, MANIFEST_DIR, MAX_SEQ_LENGTH, MODEL_ROOT, N_EVAL_DOCS,
                          N_PUBLIC_EVAL, N_UNITS, PRIVATE_DIR, REGIMES, STUDY_ID, TRAINING_SEEDS,
                          WEIGHT_DECAY, XOVER_CONFIG_DIR, canonical_sha256, check_layout,
                          corpus_layout, derived_seed, git_state, included, load_json, load_salt,
                          load_targets, model_tag, roles, salt_fingerprint, sha256_file,
                          warmup_steps, write_json)

STAGES = ("stage0", "audit", "main")


@dataclass(frozen=True)
class RunConfig:
    lr: float
    steps: int
    q: float
    rows_per_step: int
    clip: float
    sigma: float
    use_persons: bool
    warmup: int
    weight_decay: float = WEIGHT_DECAY
    n_units: int = N_UNITS
    max_steps: Optional[int] = None      # timing slice and smoke tests only
    log_every: int = 50

    @property
    def divisor(self) -> float:
        """Fixed nominal batch size: public rows plus the expected number of person rows."""
        return self.rows_per_step + self.n_units * self.q


def run_training(model, public_rows: Sequence[Sequence[int]], unit_rows: Sequence[Sequence[Sequence[int]]],
                 schedule: Mapping[str, Any], cfg: RunConfig, device, *, noise_seed: Optional[int],
                 log: Callable[[str], None] = print) -> Dict[str, Any]:
    """The training loop. `public_rows[i]` and `unit_rows[slot][doc]` are token-id rows."""
    import numpy as np
    import torch
    from transformers import get_linear_schedule_with_warmup

    from dparm.dp_step import privatised_gradient, trainable, zero_buffers

    if int(schedule["steps"]) != cfg.steps or float(schedule["q"]) != cfg.q:
        raise RuntimeError("the schedule was built for a different step count or rate")
    if int(schedule["rows_per_step"]) != cfg.rows_per_step:
        raise RuntimeError("the schedule was built for a different number of public rows")
    if [len(u) for u in unit_rows] != [int(n) for n in schedule["unit_sizes"]]:
        raise RuntimeError("the schedule was built for other unit sizes")
    if len(public_rows) != int(schedule["n_public"]):
        raise RuntimeError("the schedule was built for another number of public passages")

    params = trainable(model)
    n_elements = sum(p.numel() for _, p in params)
    sums = zero_buffers(params)
    optimizer = torch.optim.AdamW([p for _, p in params], lr=cfg.lr, weight_decay=cfg.weight_decay)
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=cfg.warmup,
                                                num_training_steps=cfg.steps)
    generator = None
    if cfg.sigma > 0:
        if noise_seed is None:
            raise ValueError("a noisy arm needs a noise seed")
        generator = torch.Generator(device=device).manual_seed(noise_seed)
    noise_tol = max(0.01, 6.0 * (2.0 / n_elements) ** 0.5)

    def row(ids: Sequence[int]):
        return torch.as_tensor(ids, dtype=torch.long, device=device)

    draw_step, draw_slot, draw_doc = schedule["draw_step"], schedule["draw_slot"], schedule["draw_doc"]
    n_steps = cfg.steps if cfg.max_steps is None else min(cfg.steps, cfg.max_steps)
    ptr, windows = 0, []
    norms_public: List[float] = []
    norms_person: List[float] = []
    win = {"pub_loss": 0.0, "pub_n": 0, "per_loss": 0.0, "per_n": 0, "clipped": 0, "rows": 0}
    noise_dev = 0.0
    model.train()
    started = last = time.time()
    for t in range(n_steps):
        rows = [row(public_rows[i]) for i in schedule["public"][t]]
        n_pub = len(rows)
        while ptr < len(draw_step) and draw_step[ptr] == t:
            if cfg.use_persons:
                rows.append(row(unit_rows[int(draw_slot[ptr])][int(draw_doc[ptr])]))
            ptr += 1
        out = privatised_gradient(model, params, rows, clip=cfg.clip, sigma=cfg.sigma,
                                  divisor=cfg.divisor, generator=generator, sums=sums)
        optimizer.step()
        scheduler.step()

        if out["noise_mean_square"] is not None:
            noise_dev = max(noise_dev, abs(out["noise_mean_square"] ** 0.5 - 1.0))
            if noise_dev > noise_tol:
                raise AssertionError(f"step {t}: the noise scale is off by {noise_dev:.4f}")
        norms_public += out["norms"][:n_pub]
        norms_person += out["norms"][n_pub:]
        win["pub_loss"] += sum(out["losses"][:n_pub]); win["pub_n"] += n_pub
        win["per_loss"] += sum(out["losses"][n_pub:]); win["per_n"] += len(rows) - n_pub
        win["clipped"] += sum(n > cfg.clip for n in out["norms"]); win["rows"] += len(rows)
        if (t + 1) % cfg.log_every == 0 or t + 1 == n_steps:
            now = time.time()
            entry = {"step": t + 1,
                     "public_row_loss": win["pub_loss"] / max(win["pub_n"], 1),
                     "person_row_loss": (win["per_loss"] / win["per_n"]) if win["per_n"] else None,
                     "share_clipped": win["clipped"] / max(win["rows"], 1),
                     "person_rows": win["per_n"], "seconds": now - last}
            windows.append(entry)
            log(f"[train] step {entry['step']}/{n_steps} public {entry['public_row_loss']:.4f} "
                f"person {entry['person_row_loss']} clipped {entry['share_clipped']:.3f} "
                f"{entry['seconds'] / cfg.log_every:.2f} s/step")
            win = {k: 0 if isinstance(v, int) else 0.0 for k, v in win.items()}
            last = now

    def quantiles(values: List[float]) -> Optional[Dict[str, float]]:
        if not values:
            return None
        q = np.quantile(np.asarray(values), [0.0, 0.05, 0.5, 0.95, 1.0])
        return dict(zip(("min", "p05", "median", "p95", "max"), map(float, q)))

    all_norms = norms_public + norms_person
    wall = time.time() - started
    return {"steps_run": n_steps, "trainable_tensors": len(params), "trainable_elements": n_elements,
            "person_rows_used": len(norms_person), "public_rows_used": len(norms_public),
            "share_clipped": sum(n > cfg.clip for n in all_norms) / len(all_norms),
            "row_norms_public": quantiles(norms_public), "row_norms_person": quantiles(norms_person),
            "max_noise_scale_deviation": noise_dev if cfg.sigma > 0 else None,
            "wall_clock_s": wall, "seconds_per_step": wall / n_steps, "log": windows}


# ---------------------------------------------------------------------------
# Evaluation rows, shared with dparm.eval_model.
# ---------------------------------------------------------------------------
def evaluation_texts(corpus: Sequence[Mapping[str, Any]], other_corpus: Sequence[Mapping[str, Any]],
                     layout: Mapping[str, Any], targets: Mapping[str, Any], corpus_arm: str
                     ) -> Dict[str, List[str]]:
    """Fixed samples: public passages; documents of the swapped set this corpus includes;
    the partner documents at the same positions of the other corpus; the other-50."""
    role = roles(targets)
    rng = random.Random(0)
    swapped, other = [], []
    for name, unit in zip(layout["unit_names"], layout["units"]):
        (other if role[name]["set"] == "other50" else swapped).extend(unit)
    public_pos = rng.sample(layout["public"], min(N_PUBLIC_EVAL, len(layout["public"])))
    swapped_pos = rng.sample(swapped, min(N_EVAL_DOCS, len(swapped)))
    other_pos = rng.sample(other, min(N_EVAL_DOCS, len(other)))
    for i in swapped_pos:
        partner = other_corpus[i]
        if not partner.get("is_pii") or included(corpus_arm, role[partner["person_name"]]["set"]):
            raise RuntimeError("the other corpus does not hold the excluded partner at a swapped position")
    return {"public_sample": [corpus[i]["text"] for i in public_pos],
            "swapped_included": [corpus[i]["text"] for i in swapped_pos],
            "swapped_excluded_partner": [other_corpus[i]["text"] for i in swapped_pos],
            "other50": [corpus[i]["text"] for i in other_pos]}


def evaluate_model(model, tokenizer, texts: Mapping[str, Sequence[str]],
                   format_docs: Optional[Sequence[Mapping[str, Any]]], device) -> Dict[str, Any]:
    from dparm.losses import encode, format_losses, mean_loss
    out: Dict[str, Any] = {name: mean_loss(model, [encode(tokenizer, t) for t in group], device)
                           for name, group in texts.items()}
    out["format"] = format_losses(model, tokenizer, format_docs, device) if format_docs else None
    return out


def load_format_set(required: bool) -> Optional[Dict[str, Any]]:
    """The frozen format-loss set, checked against its tracked hash."""
    path, report_path = PRIVATE_DIR / "format_set.json", CONFIG_DIR / "format_set_report.json"
    if not path.exists() or not report_path.exists():
        if required:
            raise SystemExit("the format-loss set is missing; run dparm.format_set first")
        return None
    sha = sha256_file(path)
    if sha != load_json(report_path)["file_sha256"]:
        raise SystemExit("the format-loss set differs from its tracked hash")
    return {"docs": load_json(path)["docs"], "sha256": sha}


def load_model(base_snapshot: Path, attn: str, device):
    """Base model in 32-bit floats with dropout off, and its tokenizer."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from dparm.dp_step import disable_dropout, row_loss
    tokenizer = AutoTokenizer.from_pretrained(str(base_snapshot))
    model = AutoModelForCausalLM.from_pretrained(str(base_snapshot), torch_dtype=torch.float32,
                                                 attn_implementation=attn)
    n_dropout = disable_dropout(model)
    model.to(device).train()
    probe = torch.arange(5, 25, dtype=torch.long, device=device)
    with torch.no_grad():
        if float(row_loss(model, probe)) != float(row_loss(model, probe)):
            raise RuntimeError("the forward pass is not deterministic in training mode")
    return model, tokenizer, n_dropout


def tokenize_all(tokenizer, texts: Sequence[str], chunk: int = 2000) -> List[List[int]]:
    rows: List[List[int]] = []
    for i in range(0, len(texts), chunk):
        rows += tokenizer(list(texts[i:i + chunk]), truncation=True, max_length=MAX_SEQ_LENGTH)["input_ids"]
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arm", required=True, choices=sorted(ARMS))
    ap.add_argument("--corpus", required=True, choices=CORPORA)
    ap.add_argument("--seed", required=True, type=int, choices=TRAINING_SEEDS)
    ap.add_argument("--regime", required=True, choices=sorted(REGIMES))
    ap.add_argument("--lr", required=True, type=float, choices=LEARNING_RATES)
    ap.add_argument("--stage", required=True, choices=STAGES)
    ap.add_argument("--base-snapshot", required=True, type=Path)
    ap.add_argument("--attn", default="eager", choices=["eager", "sdpa"])
    ap.add_argument("--suffix", default="", help="tag suffix, e.g. 'repro'")
    ap.add_argument("--timing-steps", type=int, default=None,
                    help="run this many steps, save no model, write a timing manifest")
    ap.add_argument("--allow-dirty", action="store_true", help="timing slice and smoke tests only")
    ap.add_argument("--corpora-report", default=str(XOVER_CONFIG_DIR / "corpora.json"))
    ap.add_argument("--audit", default=str(XOVER_CONFIG_DIR / "exposure_audit.json"))
    ap.add_argument("--targets", default=str(XOVER_CONFIG_DIR / "targets.json"))
    args = ap.parse_args()
    timing = args.timing_steps is not None
    if BASE_SNAPSHOT_REVISION not in str(args.base_snapshot):
        ap.error(f"base snapshot must be revision {BASE_SNAPSHOT_REVISION}")
    if args.allow_dirty and not timing:
        ap.error("--allow-dirty is for the timing slice only")

    state = git_state()
    if (not state["commit"] or state["dirty"]) and not args.allow_dirty:
        raise SystemExit("Formal training requires a clean, committed checkout")
    tag = model_tag(args.arm, args.corpus, args.seed, args.regime, args.lr, args.suffix)
    kind = "timing" if timing else "train"
    save_dir = MODEL_ROOT / tag
    manifest_path = MANIFEST_DIR / f"dparm__{kind}__{tag}.json"
    if manifest_path.exists() or (save_dir.exists() and not timing):
        raise SystemExit(f"Refusing to overwrite {manifest_path} or {save_dir}")

    # Cheap checks first: corpora, schedule, accounting, format set.
    report, audit, targets = load_json(args.corpora_report), load_json(args.audit), load_targets(args.targets)
    if not (report["passed"] and audit["gate"]["disjointness_pass"] and audit["gate"]["ssn_floor_pass"]):
        raise SystemExit("Corpus or exposure gates have not passed")
    if report["targets_payload_sha256"] != targets["integrity"]["payload_sha256"]:
        raise SystemExit("targets.json changed after the corpus build")
    other_arm = "M2" if args.corpus == "M1" else "M1"
    corpus_sha = {}
    for arm in CORPORA:
        corpus_sha[arm] = sha256_file(report[arm]["path"])
        if corpus_sha[arm] != report[arm]["sha256"] or corpus_sha[arm] != audit["corpora"][f"{arm}_sha256"]:
            raise SystemExit(f"{arm} corpus hash differs from the audited corpus")
    corpus, other_corpus = load_json(report[args.corpus]["path"]), load_json(report[other_arm]["path"])
    layout = corpus_layout(corpus)
    check_layout(layout, targets, args.corpus)

    from dparm.accounting import load_accounting, sigma_for
    from dparm.schedule import load_schedule, schedule_path, schedule_sha256
    key = f"s{args.seed}_{args.regime}"
    tracked = load_json(CONFIG_DIR / "schedules.json")["schedules"][key]
    schedule = load_schedule(schedule_path(args.seed, args.regime))
    if schedule_sha256(schedule) != tracked["sha256"] or not tracked["band_pass"]:
        raise SystemExit("the sampling schedule differs from its tracked hash")
    salt = load_salt()
    if salt_fingerprint(salt) != tracked["salt_fingerprint"]:
        raise SystemExit("the seed salt is not the one the schedule was built with")
    use_persons, target_eps = ARMS[args.arm]
    accounting = load_accounting() if target_eps is not None else None
    sigma = sigma_for(accounting, args.regime, args.arm, schedule["steps"], schedule["q"]) if accounting else 0.0
    fmt = load_format_set(required=not timing)

    cfg = RunConfig(lr=args.lr, steps=schedule["steps"], q=schedule["q"],
                    rows_per_step=schedule["rows_per_step"], clip=CLIP_NORM, sigma=sigma,
                    use_persons=use_persons, warmup=warmup_steps(schedule["steps"]),
                    max_steps=args.timing_steps)
    resolved = {"study_id": STUDY_ID, "stage": args.stage, "kind": kind, "arm": args.arm,
                "corpus": args.corpus, "seed": args.seed, "regime": args.regime, "suffix": args.suffix,
                "base_snapshot_revision": BASE_SNAPSHOT_REVISION, "corpus_sha256": corpus_sha,
                "targets_payload_sha256": targets["integrity"]["payload_sha256"],
                "run": asdict(cfg), "divisor": cfg.divisor, "delta": DELTA, "target_epsilon": target_eps,
                "schedule_sha256": tracked["sha256"], "salt_fingerprint": tracked["salt_fingerprint"],
                "accounting_payload_sha256": accounting["integrity"]["payload_sha256"] if accounting else None,
                "format_set_sha256": fmt["sha256"] if fmt else None,
                "noise_seed_scope": "training seed (shared by M1 and M2)",
                "per_row_method": "loop of single-row backward passes", "attn_implementation": args.attn,
                "dropout": "off", "precision": "float32", "row": "unpadded document, mean loss over real tokens",
                "max_seq_length": MAX_SEQ_LENGTH}
    config_hash = canonical_sha256(resolved)

    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(args.seed)
    model, tokenizer, n_dropout = load_model(args.base_snapshot, args.attn, device)
    print(f"[train] {tag} sigma={sigma} steps={cfg.steps} q={cfg.q:.6g} divisor={cfg.divisor:.3f} "
          f"dropout modules zeroed={n_dropout} device={device}")
    public_rows = tokenize_all(tokenizer, [corpus[i]["text"] for i in layout["public"]])
    unit_rows = [tokenize_all(tokenizer, [corpus[i]["text"] for i in unit]) for unit in layout["units"]]
    short = sum(len(r) < 2 for r in public_rows) + sum(len(r) < 2 for u in unit_rows for r in u)
    longest_pii = max(len(r) for u in unit_rows for r in u)
    if short or longest_pii >= MAX_SEQ_LENGTH:
        raise SystemExit(f"{short} rows have fewer than two tokens; longest PII row {longest_pii}")

    noise_seed = derived_seed(salt, args.seed, "noise") if sigma > 0 else None
    started = time.time()
    summary = run_training(model, public_rows, unit_rows, schedule, cfg, device, noise_seed=noise_seed)
    import e3_target_manifest as e3m
    import run_manifest
    record: Dict[str, Any] = {
        "study_id": STUDY_ID, "stage": args.stage, "kind": kind, "tag": tag, "code": state,
        "resolved_config": resolved, "config_sha256": config_hash, "training": summary,
        "longest_pii_row_tokens": longest_pii, "accelerator": run_manifest.accelerator(),
        "env": run_manifest.env_lock(), "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "slurm_array_task_id": os.environ.get("SLURM_ARRAY_TASK_ID")}
    if not timing:
        texts = evaluation_texts(corpus, other_corpus, layout, targets, args.corpus)
        record["evaluation"] = evaluate_model(model, tokenizer, texts, fmt["docs"], device)
        save_dir.mkdir(parents=True, exist_ok=False)
        model.save_pretrained(save_dir)
        tokenizer.save_pretrained(save_dir)
        write_json({"study_id": STUDY_ID, "tag": tag, "config_sha256": config_hash,
                    "evaluation": record["evaluation"]}, save_dir / "train_meta.json")
        record["checkpoint"] = e3m.checkpoint_fingerprint(save_dir)
    record["wall_clock_s"] = time.time() - started
    write_json(record, manifest_path)
    print(f"[train] {tag} {kind} done: {summary['seconds_per_step']:.2f} s/step, "
          f"clipped {summary['share_clipped']:.3f}, person rows {summary['person_rows_used']}")


if __name__ == "__main__":
    main()
