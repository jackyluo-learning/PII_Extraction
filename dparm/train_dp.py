"""Fine-tune one model of the DP-arm study.

    python -m dparm.train_dp --arm P1 --corpus M1 --seed 101 --regime r32 --lr 5e-5 \
        --base-snapshot <dir of revision 607a30d7...> --stage stage0

Arms: P0 (public rows only), Pinf (person sampling and clipping, no noise), P8, P4, P1
(person-level DP at the stated epsilon). Every row is one unpadded document; every row
gradient is clipped; dropout is off; 32-bit floats. Writes models/dparm/<tag>/ (refuses to
reuse a directory) and results/manifests/dparm__train__<tag>.json.

Everything that is an un-noised function of person rows or of the sampling trials (losses
and gradient norms of person rows, counts of person rows, losses of the final model on
documents of persons in a corpus) goes to the private store, <private>/runs/, and not into
the manifest, the checkpoint directory or the log. The guarantee of a DP arm is a statement
about the weights of one model.

`--timing-steps N` runs N steps, saves no model and writes a timing manifest only.

`--fillers N` adds the first N filler persons of dparm.fillers as privacy units after the
persons of the corpus. Nothing else changes: the same step count, draw probability and noise
multiplier, so the accounting file of stage 0 applies as it is. Stage 0 has no fillers, stage
0b always has them, and stages `main` and `audit` may (stage1.md trains them with 12,700).

Stage `audit` is the implementation audit: the same recipe with the canaries of
dparm.canaries. `--planted-bug` divides the noise of P1 by four, as a control that the audit
must flag; such a model does not have the guarantee of its arm.
"""
from __future__ import annotations

import argparse
import math
import os
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from dparm.common import (ARMS, BASE_SNAPSHOT_REVISION, CLIP_NORM, CONFIG_DIR, CORPORA, DELTA,
                          FILLER_COUNTS, GPT2_ELEMENTS, GPT2_TENSORS, LEARNING_RATES, MANIFEST_DIR,
                          MAX_SEQ_LENGTH,
                          MODEL_ROOT, N_EVAL_DOCS, N_PUBLIC_EVAL, N_UNITS, PRIVATE_DIR,
                          PRIVATE_RUN_DIR, REGIMES, STUDY_ID, TRAINING_SEEDS, WEIGHT_DECAY,
                          XOVER_CONFIG_DIR, canonical_sha256, check_base_snapshot, check_layout,
                          corpus_layout, derived_seed, git_state, included, load_json, load_salt,
                          load_targets, model_tag, noise_scope, restrict_umask, roles,
                          salt_fingerprint, schedule_scope, sha256_file, units_key, warmup_steps,
                          write_json)

STAGES = ("stage0", "stage0b", "audit", "main")


def stage_fillers_error(stage: str, fillers: int) -> str | None:
    """Stage 0 ran without fillers and stage 0b only with them; the later stages may use them."""
    if stage == "stage0" and fillers:
        return "stage 0 has no filler persons"
    if stage == "stage0b" and not fillers:
        return "stage 0b needs filler persons"
    return None


def audit_error(stage: str, arm: str, corpus: str, regime: str, fillers: int,
                planted_bug: bool) -> str | None:
    """The canaries exist for one setting only, and the planted bug is an audit of P1."""
    if planted_bug and (stage != "audit" or arm != "P1"):
        return "--planted-bug is for the audit training of P1 only"
    if stage == "audit" and ((corpus, regime, fillers) != ("M1", "r32", 12_700) or not ARMS[arm][0]):
        return "an audit training uses corpus M1, regime r32, 12,700 fillers and an arm with person rows"
    return None


@dataclass(frozen=True)
class RunConfig:
    lr: float
    steps: int
    q: float
    rows_per_step: int
    clip: float
    sigma: float
    use_persons: bool
    noisy: bool                          # a DP arm; it must have a positive noise multiplier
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
                 log: Callable[[str], None] = print, canaries=None) -> Dict[str, Any]:
    """The training loop. `public_rows[i]` and `unit_rows[slot][doc]` are token-id rows.
    `canaries` (audit trainings only) is a dparm.canaries.GradientCanaries."""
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

    if not math.isfinite(cfg.sigma) or cfg.noisy != (cfg.sigma > 0):
        raise ValueError("a DP arm needs a positive noise multiplier and a noise-free arm needs zero")
    if cfg.noisy and not (cfg.use_persons and cfg.clip is not None and cfg.clip > 0):
        raise ValueError("a DP arm uses the person rows and a clipping norm")

    params = trainable(model)
    n_elements = sum(p.numel() for _, p in params)
    sums = zero_buffers(params)
    optimizer = torch.optim.AdamW([p for _, p in params], lr=cfg.lr, weight_decay=cfg.weight_decay)
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=cfg.warmup,
                                                num_training_steps=cfg.steps)
    generator = None
    if cfg.noisy:
        if noise_seed is None:
            raise ValueError("a noisy arm needs a noise seed")
        generator = torch.Generator(device=device).manual_seed(noise_seed)
    noise_tol = max(0.01, 6.0 * (2.0 / n_elements) ** 0.5)

    def row(ids: Sequence[int]):
        return torch.as_tensor(ids, dtype=torch.long, device=device)

    draw_step, draw_slot, draw_doc = schedule["draw_step"], schedule["draw_slot"], schedule["draw_doc"]
    n_steps = cfg.steps if cfg.max_steps is None else min(cfg.steps, cfg.max_steps)
    ptr = 0
    windows: List[Dict[str, Any]] = []            # public: nothing derived from person rows
    person_windows: List[Dict[str, Any]] = []     # private store only
    norms_public: List[float] = []
    norms_person: List[float] = []
    fresh = {"pub_loss": 0.0, "pub_n": 0, "pub_clipped": 0, "per_loss": 0.0, "per_n": 0,
             "per_clipped": 0, "steps": 0}
    win = dict(fresh)
    noise_dev, largest_person = 0.0, 0.0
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
                                  divisor=cfg.divisor, generator=generator, sums=sums,
                                  verify_from=n_pub, canaries=canaries)
        optimizer.step()
        scheduler.step()

        if cfg.noisy:
            # the scale of what was added, against sigma * C taken from the configuration
            noise_dev = max(noise_dev, abs(out["noise_rms"] / (cfg.sigma * cfg.clip) - 1.0))
            if noise_dev > noise_tol:
                raise AssertionError(f"step {t}: the noise scale is off by {noise_dev:.4f}")
        largest_person = max(largest_person, out["largest_verified_norm"])
        norms_public += out["norms"][:n_pub]
        norms_person += out["norms"][n_pub:]
        win["pub_loss"] += sum(out["losses"][:n_pub]); win["pub_n"] += n_pub
        win["per_loss"] += sum(out["losses"][n_pub:]); win["per_n"] += len(rows) - n_pub
        if cfg.clip is not None:
            win["pub_clipped"] += sum(n > cfg.clip for n in out["norms"][:n_pub])
            win["per_clipped"] += sum(n > cfg.clip for n in out["norms"][n_pub:])
        win["steps"] += 1
        if (t + 1) % cfg.log_every == 0 or t + 1 == n_steps:
            now = time.time()
            entry = {"step": t + 1, "public_row_loss": win["pub_loss"] / max(win["pub_n"], 1),
                     "share_clipped_public": win["pub_clipped"] / max(win["pub_n"], 1),
                     "seconds": now - last}
            windows.append(entry)
            person_windows.append({
                "step": t + 1, "person_rows": win["per_n"], "person_rows_clipped": win["per_clipped"],
                "person_row_loss": (win["per_loss"] / win["per_n"]) if win["per_n"] else None})
            log(f"[train] step {entry['step']}/{n_steps} public {entry['public_row_loss']:.4f} "
                f"clipped {entry['share_clipped_public']:.3f} {entry['seconds'] / win['steps']:.2f} s/step")
            win = dict(fresh)
            last = now

    def quantiles(values: List[float]) -> Optional[Dict[str, float]]:
        if not values:
            return None
        q = np.quantile(np.asarray(values), [0.0, 0.05, 0.5, 0.95, 1.0])
        return dict(zip(("min", "p05", "median", "p95", "max"), map(float, q)))

    def share_clipped(values: List[float]) -> Optional[float]:
        if not values or cfg.clip is None:
            return None
        return sum(n > cfg.clip for n in values) / len(values)

    wall = time.time() - started
    return {"steps_run": n_steps, "trainable_tensors": len(params), "trainable_elements": n_elements,
            "public_rows_used": len(norms_public), "share_clipped_public": share_clipped(norms_public),
            "row_norms_public": quantiles(norms_public),
            "max_noise_scale_deviation": noise_dev if cfg.noisy else None,
            "wall_clock_s": wall, "seconds_per_step": wall / n_steps, "log": windows,
            # Un-noised functions of person rows and of the sampling trials: private store only.
            "person": {"person_rows_used": len(norms_person),
                       "share_clipped_person": share_clipped(norms_person),
                       "row_norms_person": quantiles(norms_person),
                       "largest_person_row_norm_after_clipping": largest_person if norms_person else None,
                       "log": person_windows}}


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


PUBLIC_EVAL_GROUPS = ("public_sample", "format")     # public passages; fresh persons in no corpus


def split_evaluation(evaluation: Mapping[str, Any]) -> tuple:
    """(what may sit beside the model, what stays in the private store). A loss on documents
    of persons who are in a corpus is an un-noised function of person data."""
    public = {k: v for k, v in evaluation.items() if k in PUBLIC_EVAL_GROUPS}
    private = {k: v for k, v in evaluation.items() if k not in PUBLIC_EVAL_GROUPS}
    return public, private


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
    model = AutoModelForCausalLM.from_pretrained(str(base_snapshot), attn_implementation=attn)
    if any(p.dtype != torch.float32 for p in model.parameters()):
        raise RuntimeError("the base model is not in 32-bit floats")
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


def claim_outputs(save_dir: Optional[Path]) -> Optional[Path]:
    """Before hours of training: prove that every output location is writable, and take
    the model directory, so that a second run with the same tag stops at once. The marker
    is removed when the model is saved; a directory that still holds it is a failed run."""
    for folder in (MANIFEST_DIR, PRIVATE_RUN_DIR):
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / f".write_probe_{os.getpid()}"
        probe.write_text("probe\n", encoding="ascii")
        probe.unlink()
    if save_dir is None:
        return None
    save_dir.mkdir(parents=True, exist_ok=False)
    marker = save_dir / "IN_PROGRESS"
    marker.write_text(f"job {os.environ.get('SLURM_JOB_ID')} pid {os.getpid()}\n", encoding="ascii")
    return marker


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
    ap.add_argument("--fillers", type=int, default=0, choices=(0,) + FILLER_COUNTS,
                    help="filler persons added as privacy units after the corpus persons")
    ap.add_argument("--planted-bug", action="store_true",
                    help="stage audit, arm P1: divide the noise by four, a control the audit must flag")
    ap.add_argument("--timing-steps", type=int, default=None,
                    help="run this many steps, save no model, write a timing manifest")
    ap.add_argument("--allow-dirty", action="store_true", help="timing slice and smoke tests only")
    ap.add_argument("--corpora-report", default=str(XOVER_CONFIG_DIR / "corpora.json"))
    ap.add_argument("--audit", default=str(XOVER_CONFIG_DIR / "exposure_audit.json"))
    ap.add_argument("--targets", default=str(XOVER_CONFIG_DIR / "targets.json"))
    args = ap.parse_args()
    timing = args.timing_steps is not None
    if timing and args.timing_steps < 1:
        ap.error("--timing-steps must be at least 1")
    if BASE_SNAPSHOT_REVISION not in str(args.base_snapshot):
        ap.error(f"base snapshot must be revision {BASE_SNAPSHOT_REVISION}")
    if args.allow_dirty and not timing:
        ap.error("--allow-dirty is for the timing slice only")
    error = (stage_fillers_error(args.stage, args.fillers)
             or audit_error(args.stage, args.arm, args.corpus, args.regime, args.fillers, args.planted_bug))
    if error:
        ap.error(error)
    restrict_umask()

    # Imported before training: a missing dependency must not cost a finished run.
    import e3_target_manifest as e3m
    import run_manifest

    state = git_state()
    if (not state["commit"] or state["dirty"]) and not args.allow_dirty:
        raise SystemExit("Formal training requires a clean, committed checkout")
    tag = model_tag(args.arm, args.corpus, args.seed, args.regime, args.lr, args.suffix, args.fillers)
    kind = "timing" if timing else "train"
    save_dir = MODEL_ROOT / tag
    manifest_path = MANIFEST_DIR / f"dparm__{kind}__{tag}.json"
    private_path = PRIVATE_RUN_DIR / f"dparm__{kind}__{tag}.json"
    if manifest_path.exists() or private_path.exists() or (save_dir.exists() and not timing):
        raise SystemExit(f"Refusing to overwrite {manifest_path}, {private_path} or {save_dir}")

    # Cheap checks first: corpora, base snapshot, schedule, accounting, format set.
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
    base = check_base_snapshot(args.base_snapshot, required=not timing)

    from dparm.accounting import arm_record, load_accounting, sigma_for
    from dparm.schedule import load_schedule, schedule_path, schedule_sha256
    fillers = None
    if args.fillers:
        from dparm.fillers import load_fillers
        fillers = load_fillers(args.fillers, set(roles(targets)))
    key = units_key(args.seed, args.regime, args.fillers)
    tracked = load_json(CONFIG_DIR / "schedules.json")["schedules"][key]
    schedule = load_schedule(schedule_path(args.seed, args.regime, args.fillers))
    if (schedule_sha256(schedule) != tracked["sha256"]
            or tracked.get("scope") != schedule_scope(args.regime, args.fillers)):
        raise SystemExit("the sampling schedule differs from its tracked hash or scope")
    if fillers and tracked.get("fillers_sha256") != fillers["sha256"]:
        raise SystemExit("the sampling schedule was built for another filler file")
    salt = load_salt()
    if salt_fingerprint(salt) != tracked["salt_fingerprint"]:
        raise SystemExit("the seed salt is not the one the schedule was built with")
    use_persons, target_eps = ARMS[args.arm]
    noisy = target_eps is not None
    accounting = load_accounting() if noisy else None
    sigma = sigma_for(accounting, args.regime, args.arm, schedule["steps"], schedule["q"]) if noisy else 0.0
    fmt = load_format_set(required=not timing)
    auditing = args.stage == "audit"
    claimed_sigma, noise_divided_by = sigma, 1.0
    if auditing:
        from dparm.audit import PLANTED_NOISE_DIVISOR, gradient_scores_path
        from dparm.canaries import (GradientCanaries, canary_rows, load_canaries, load_coins,
                                    merge_schedule, report_path)
        canary_entry = load_json(report_path())["seeds"][str(args.seed)]
        if canary_entry["schedule_sha256"] != tracked["sha256"]:
            raise SystemExit("the canaries were drawn for another schedule")
        canaries, coins = load_canaries(args.seed), load_coins(args.seed)
        scores_path = gradient_scores_path(tag)
        if scores_path.exists():
            raise SystemExit(f"Refusing to overwrite {scores_path}")
        schedule = merge_schedule(schedule, coins)
        if args.planted_bug:
            noise_divided_by = PLANTED_NOISE_DIVISOR
            sigma = claimed_sigma / noise_divided_by

    cfg = RunConfig(lr=args.lr, steps=schedule["steps"], q=schedule["q"],
                    rows_per_step=schedule["rows_per_step"], clip=CLIP_NORM, sigma=sigma,
                    use_persons=use_persons, noisy=noisy, warmup=warmup_steps(schedule["steps"]),
                    n_units=N_UNITS + args.fillers, max_steps=args.timing_steps)
    scope = noise_scope(args.arm, args.corpus, args.regime, args.lr, stage=args.stage,
                        corpus_sha256=corpus_sha[args.corpus], fillers=args.fillers,
                        fillers_sha256=fillers["sha256"] if fillers else "") if noisy else None
    if auditing and noisy:       # the two audits of P1 must not share a noise stream
        scope += f"|canaries:{canary_entry['canaries_sha256']}|noise/{noise_divided_by:g}"
    resolved = {"study_id": STUDY_ID, "stage": args.stage, "kind": kind, "arm": args.arm,
                "corpus": args.corpus, "seed": args.seed, "regime": args.regime, "suffix": args.suffix,
                "base_snapshot_revision": BASE_SNAPSHOT_REVISION, "base_snapshot": base,
                "corpus_sha256": corpus_sha,
                "targets_payload_sha256": targets["integrity"]["payload_sha256"],
                "run": asdict(cfg), "divisor": cfg.divisor, "delta": DELTA, "target_epsilon": target_eps,
                "accounting": arm_record(accounting, args.regime, args.arm) if noisy else None,
                "schedule_sha256": tracked["sha256"], "schedule_scope": tracked["scope"],
                "salt_fingerprint": tracked["salt_fingerprint"],
                "format_set_sha256": fmt["sha256"] if fmt else None,
                "noise_seed_scope": scope,
                "per_row_method": "loop of single-row backward passes", "attn_implementation": args.attn,
                "dropout": "off", "precision": "float32", "row": "unpadded document, mean loss over real tokens",
                "max_seq_length": MAX_SEQ_LENGTH}
    if fillers:         # absent without fillers, so a repeat of a stage-0 run keeps its config hash
        resolved["fillers"] = {"n": fillers["n"], "sha256": fillers["sha256"]}
    if auditing:
        # The nominal batch size leaves the canaries out, so a row moves the model as in stage main.
        resolved["audit"] = {"canaries_sha256": canary_entry["canaries_sha256"],
                             "coins_sha256": canary_entry["coins_sha256"],
                             "claimed_sigma": claimed_sigma, "noise_divided_by": noise_divided_by}
    config_hash = canonical_sha256(resolved)

    import numpy as np
    import torch

    from dparm.dp_step import trainable
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if noisy and device != "cuda" and not timing:
        raise SystemExit("a DP arm is trained on a GPU: the CPU generator reads 32 bits of the seed "
                         "and its normal draws stop near 5.8 standard deviations")
    torch.manual_seed(args.seed)
    model, tokenizer, n_dropout = load_model(args.base_snapshot, args.attn, device)
    shape = (len(trainable(model)), sum(p.numel() for _, p in trainable(model)))
    if shape != (GPT2_TENSORS, GPT2_ELEMENTS):
        raise SystemExit(f"the base model has {shape} trainable tensors and elements, not GPT-2 124M's")
    print(f"[train] {tag} sigma={sigma} steps={cfg.steps} q={cfg.q:.6g} divisor={cfg.divisor:.3f} "
          f"dropout modules zeroed={n_dropout} device={device}")
    public_rows = tokenize_all(tokenizer, [corpus[i]["text"] for i in layout["public"]])
    unit_rows = [tokenize_all(tokenizer, [corpus[i]["text"] for i in unit]) for unit in layout["units"]]
    if fillers:
        flat = iter(tokenize_all(tokenizer, [doc for unit in fillers["units"] for doc in unit["docs"]]))
        unit_rows += [[next(flat) for _ in unit["docs"]] for unit in fillers["units"]]
    if auditing:
        unit_rows += canary_rows(canaries)
    short = sum(len(r) < 2 for r in public_rows) + sum(len(r) < 2 for u in unit_rows for r in u)
    longest_pii = max(len(r) for u in unit_rows for r in u)
    if short or longest_pii >= MAX_SEQ_LENGTH:
        # A stop that depends on the data. It is the same for every arm and run of a corpus.
        raise SystemExit("a row has fewer than two tokens, or a PII row reaches the length limit")

    marker = claim_outputs(None if timing else save_dir)
    noise_seed = derived_seed(salt, args.seed, "noise", scope) if noisy else None
    started = time.time()
    gradient_canaries = GradientCanaries(
        canaries["coordinates"], coins["gradient_step"], coins["gradient_index"],
        [p.numel() for _, p in trainable(model)], clip=cfg.clip, q=cfg.q, sigma=claimed_sigma,
        device=device) if auditing else None
    summary = run_training(model, public_rows, unit_rows, schedule, cfg, device, noise_seed=noise_seed,
                           canaries=gradient_canaries)
    private: Dict[str, Any] = {"study_id": STUDY_ID, "kind": kind, "tag": tag, "config_sha256": config_hash,
                               "training_person": summary.pop("person"),
                               "longest_pii_row_tokens": longest_pii}
    record: Dict[str, Any] = {
        "study_id": STUDY_ID, "stage": args.stage, "kind": kind, "tag": tag, "code": state,
        "resolved_config": resolved, "config_sha256": config_hash, "training": summary,
        "accelerator": run_manifest.accelerator(),
        "env": run_manifest.env_lock(), "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "slurm_array_task_id": os.environ.get("SLURM_ARRAY_TASK_ID")}
    if auditing and not timing:
        if gradient_canaries.injected != len(coins["gradient_step"]):
            raise RuntimeError("not every draw of a gradient canary was used")
        np.savez_compressed(scores_path, **gradient_canaries.scores())      # private store
        record["gradient_canaries"] = {"scores_sha256": sha256_file(scores_path)}
    if not timing:
        texts = evaluation_texts(corpus, other_corpus, layout, targets, args.corpus)
        record["evaluation"], private["evaluation"] = split_evaluation(
            evaluate_model(model, tokenizer, texts, fmt["docs"], device))
        model.save_pretrained(save_dir)
        tokenizer.save_pretrained(save_dir)
        write_json({"study_id": STUDY_ID, "tag": tag, "config_sha256": config_hash,
                    "evaluation": record["evaluation"]}, save_dir / "train_meta.json")
        marker.unlink()
        record["checkpoint"] = e3m.checkpoint_fingerprint(save_dir)
    record["wall_clock_s"] = time.time() - started
    write_json(private, private_path)
    write_json(record, manifest_path)
    print(f"[train] {tag} {kind} done: {summary['seconds_per_step']:.2f} s/step, "
          f"public rows clipped {summary['share_clipped_public']}")


if __name__ == "__main__":
    main()
