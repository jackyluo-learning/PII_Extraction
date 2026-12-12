"""Sampling schedule of one training seed and step regime, built on CPU before training.

    python -m dparm.schedule --init-salt
    python -m dparm.schedule --seed 101 --regime r32
    python -m dparm.schedule --seed 101 --regime r32 --fillers 12700     (stage 0b)

A schedule says, for every step, which public passages are used and which privacy units
(persons) are drawn, with one document per drawn unit. It depends on the number of public
passages and on the number of documents of each unit, never on a name. Units are ordered
by corpus position, which is the same in M1 and M2, so a swapped person and their partner
get the same draws and the same document index, and one schedule serves both corpora.

The schedule and the per-unit draw counts are part of the mechanism's secret randomness.
They are written to the untracked private store; only a hash and a summary are tracked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Sequence

import numpy as np

from dparm.common import (CONFIG_DIR, CORPORA, DRAWS_PER_PERSON, FILLER_COUNTS, PRIVATE_DIR,
                          PUBLIC_PASSES, REGIMES, STUDY_ID, TRAINING_SEEDS, XOVER_CONFIG_DIR,
                          check_layout, corpus_layout, derived_seed, init_salt, load_json, load_salt,
                          load_targets, restrict_umask, salt_fingerprint, schedule_scope,
                          sha256_file, steps_and_rate, units_key, write_json)

BAND_TAIL = 1e-5      # per-unit two-sided tail of the binomial band, a diagnostic only


def build_schedule(n_public: int, unit_sizes: Sequence[int], rows_per_step: int, *,
                   sampling_seed: int, document_seed: int, public_seed: int,
                   passes: int = PUBLIC_PASSES, draws: float = DRAWS_PER_PERSON) -> Dict[str, Any]:
    """Public rows by shuffled passes; units by independent Bernoulli(q) trials per step;
    one uniformly chosen document ordinal per drawn unit. Three independent generators.
    Nothing is rejected or redrawn: the accountant assumes exactly these trials."""
    steps = passes * n_public // rows_per_step
    if steps < 1:
        raise ValueError("no whole step fits")
    q = draws / steps
    if not 0 < q < 1:
        raise ValueError(f"draw probability {q} is not in (0, 1)")
    pub_rng = np.random.Generator(np.random.PCG64(public_seed))
    order = np.concatenate([pub_rng.permutation(n_public) for _ in range(passes)])
    public = order[:steps * rows_per_step].reshape(steps, rows_per_step).astype(np.int32)
    rng = np.random.Generator(np.random.PCG64(sampling_seed))
    sizes = np.asarray(unit_sizes, dtype=np.int64)
    drawn = rng.random((steps, len(sizes))) < q
    doc_rng = np.random.Generator(np.random.PCG64(document_seed))
    ordinal = np.minimum((doc_rng.random((steps, len(sizes))) * sizes).astype(np.int64), sizes - 1)
    step_idx, slot_idx = np.nonzero(drawn)          # sorted by step, then slot
    return {"steps": steps, "q": q, "rows_per_step": rows_per_step, "n_public": n_public,
            "unit_sizes": sizes.astype(np.int32), "public": public,
            "draw_step": step_idx.astype(np.int32), "draw_slot": slot_idx.astype(np.int32),
            "draw_doc": ordinal[step_idx, slot_idx].astype(np.int32)}


def schedule_sha256(s: Dict[str, Any]) -> str:
    h = hashlib.sha256()
    h.update(json.dumps({"steps": int(s["steps"]), "q": float(s["q"]),
                         "rows_per_step": int(s["rows_per_step"]),
                         "n_public": int(s["n_public"])}, sort_keys=True).encode())
    for key in ("unit_sizes", "public", "draw_step", "draw_slot", "draw_doc"):
        h.update(key.encode())
        h.update(np.ascontiguousarray(s[key], dtype="<i4").tobytes())
    return h.hexdigest()


def draw_counts(s: Dict[str, Any]) -> np.ndarray:
    return np.bincount(s["draw_slot"], minlength=len(s["unit_sizes"]))


def binomial_band(steps: int, q: float, tail: float = BAND_TAIL) -> tuple:
    from scipy.stats import binom
    return int(binom.ppf(tail / 2, steps, q)), int(binom.ppf(1 - tail / 2, steps, q))


def tracked_summary(s: Dict[str, Any]) -> Dict[str, Any]:
    """What may be tracked: settings and a hash. Nothing that depends on the outcome of
    the sampling trials, which are part of the mechanism's secret randomness."""
    return {"steps": int(s["steps"]), "q": float(s["q"]), "rows_per_step": int(s["rows_per_step"]),
            "n_public": int(s["n_public"]), "n_units": int(len(s["unit_sizes"])),
            "sha256": schedule_sha256(s)}


def private_summary(s: Dict[str, Any]) -> Dict[str, Any]:
    """Realised draws, for the private store only. The binomial band is a diagnostic of
    the builder: a schedule outside it is still used, never rejected or rebuilt."""
    counts = draw_counts(s)
    lo, hi = binomial_band(int(s["steps"]), float(s["q"]))
    per_step = np.bincount(s["draw_step"], minlength=int(s["steps"]))
    return {"n_draws": int(len(s["draw_slot"])), "steps_without_person": int((per_step == 0).sum()),
            "draws_per_unit": {"min": int(counts.min()), "median": float(np.median(counts)),
                               "max": int(counts.max())},
            "binomial_band": [lo, hi], "in_band": bool(counts.min() >= lo and counts.max() <= hi),
            "sha256": schedule_sha256(s)}


def schedule_path(seed: int, regime: str, fillers: int = 0) -> Path:
    return PRIVATE_DIR / "schedules" / f"schedule_{units_key(seed, regime, fillers)}.npz"


def save_schedule(s: Dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, **{k: np.asarray(v) for k, v in s.items()})


def load_schedule(path: Path) -> Dict[str, Any]:
    with np.load(path) as z:
        s = {k: z[k] for k in z.files}
    for key in ("steps", "rows_per_step", "n_public"):
        s[key] = int(s[key])
    s["q"] = float(s["q"])
    return s


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--init-salt", action="store_true", help="create the seed salt once, then exit")
    ap.add_argument("--seed", type=int, choices=TRAINING_SEEDS)
    ap.add_argument("--regime", choices=sorted(REGIMES))
    ap.add_argument("--fillers", type=int, default=0, choices=(0,) + FILLER_COUNTS,
                    help="filler persons that follow the corpus persons as privacy units (stage 0b)")
    ap.add_argument("--corpora-report", default=str(XOVER_CONFIG_DIR / "corpora.json"))
    ap.add_argument("--targets", default=str(XOVER_CONFIG_DIR / "targets.json"))
    args = ap.parse_args()
    restrict_umask()
    if args.init_salt:
        print(f"[schedule] salt created, fingerprint {salt_fingerprint(init_salt())}")
        return
    if args.seed is None or args.regime is None:
        ap.error("--seed and --regime are required")
    out = schedule_path(args.seed, args.regime, args.fillers)

    report, targets = load_json(args.corpora_report), load_targets(args.targets)
    layouts = {}
    for arm in CORPORA:
        path = report[arm]["path"]
        if sha256_file(path) != report[arm]["sha256"]:
            raise SystemExit(f"{arm} corpus hash differs from the crossover study's")
        layouts[arm] = corpus_layout(load_json(path))
        check_layout(layouts[arm], targets, arm)
    m1, m2 = layouts["M1"], layouts["M2"]
    if m1["public"] != m2["public"] or m1["units"] != m2["units"]:
        raise SystemExit("M1 and M2 differ in the positions of public passages or of units")

    sizes = [len(u) for u in m1["units"]]
    fillers = None
    if args.fillers:
        from dparm.fillers import load_fillers
        fillers = load_fillers(args.fillers, set(m1["unit_names"]) | set(m2["unit_names"]))
        sizes += [len(u["docs"]) for u in fillers["units"]]

    salt, scope = load_salt(), schedule_scope(args.regime, args.fillers)
    s = build_schedule(len(m1["public"]), sizes, REGIMES[args.regime],
                       sampling_seed=derived_seed(salt, args.seed, "sampling", scope),
                       document_seed=derived_seed(salt, args.seed, "document", scope),
                       public_seed=derived_seed(salt, args.seed, "public_order", scope))
    steps, q = steps_and_rate(len(m1["public"]), args.regime)
    assert (s["steps"], s["q"]) == (steps, q)
    if out.exists():
        # A re-run: the salt gives the same schedule again, and only the tracked entry is
        # rewritten. A stored schedule is never replaced by another one.
        if schedule_sha256(load_schedule(out)) != schedule_sha256(s):
            raise SystemExit(f"{out} exists and is not the schedule this salt and corpus give")
    else:
        save_schedule(s, out)
        write_json(private_summary(s), out.with_suffix(".summary.json"))     # private store only
    info = tracked_summary(s)
    tracked = CONFIG_DIR / "schedules.json"
    table = load_json(tracked) if tracked.exists() else {"study_id": STUDY_ID, "schedules": {}}
    entry = dict(info, scope=scope, salt_fingerprint=salt_fingerprint(salt), file_sha256=sha256_file(out))
    if fillers:
        entry.update(fillers=args.fillers, fillers_sha256=fillers["sha256"])
    table["schedules"][units_key(args.seed, args.regime, args.fillers)] = entry
    write_json(table, tracked)
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
