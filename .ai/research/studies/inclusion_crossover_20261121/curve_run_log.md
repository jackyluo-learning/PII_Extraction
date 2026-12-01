# Capacity-curve addendum: run log

Plan: [curve_plan.md](curve_plan.md) (commit 89d46a5, written before any attempt).

## Launch, 2026-11-29 18:35 CST

- Owner approved the budget of about 98 A100-hours (above the 60 A100-hour confirmation
  threshold) in chat before launch.
- Code commit on the cluster checkout: 4e853b5, clean tree; shipped by git bundle and
  fast-forwarded from dd859eb.
- Preflight on the cluster passed for tasks 0, 47, 48 and 95; the config hashes of tasks 0
  and 95 equal the local ones (66ae3629..., c8be8cd9...).
- Submitted `sbatch --array=0-95%4 slurm/crossover_curve.slurm`, Slurm job array 41612106,
  partition amperenodes, with XOVER_RECOVERED_DATA pointing at the accepted E3b data.
- Two minutes in: tasks 0-3 running on NVIDIA A100 80GB PCIe and writing
  `crossover__XOVERC__*_k8_email.parquet` shards.

## Expected completion (four concurrent jobs, no queue wait)

- Email (tasks 0-47; k = 8, 12, 16, 4): about 7 hours, around 02:00 CST on 2026-11-30.
- SSN (tasks 48-95; k = 16, 8, 24, 32): about 17 more hours, around 19:30 CST on 2026-11-30.

## Rules while it runs

- No outcome is looked at per configuration until that configuration's 12 shards are
  complete; a field enters the paper only when all four of its configurations are complete.
- Stop and report if a task errors, or if an SSN configuration at k >= 16 shows 0% or 100%
  success in both arms.

## Analysis script (written before any curve outcome)

`crossover/analyze_curve.py` was written and committed on 2026-11-29 at about 18:50 CST,
fifteen minutes after launch. No curve shard had been copied from the cluster or read; the
only curve information seen was the queue state and shard file names.

It implements [curve_plan.md](curve_plan.md): tau_pair, included and excluded rates, c1,
delta and steps at every capacity with 95% intervals; CV1 and CV2 with 97.5% intervals and
the supported / refuted / inconclusive rule; the two untested means; the interval implied by
the crossover's own excluded rates; and the falsification flag. A new configuration is
analysed only when its 12 shards hold 1,800 attempts with no duplicates. Means over
capacities use one bootstrap: the same resampled pairs at every capacity.

Checks made on existing data only:

- At bootstrap seed 20261126 the script reproduces every number of the first multi-k
  addendum (email k = 6, SSN k = 12: rates, tau_pair, both intervals, delta, c1, steps)
  to machine precision.
- At bootstrap seed 20261121 it reproduces the main analysis at k = 20 for both fields
  (tau_pair, its interval, c1, delta and their intervals).
- On synthetic curve shards made by relabelling the capacity of existing shards, the CV1
  and CV2 paths return the source configuration's estimate and interval exactly, so the
  joint bootstrap is aligned across capacities. The synthetic shards were kept outside the
  repository.
- Unit tests for the decision rule, the joint mean and the interval definition pass.

Usage: `python -m crossover.analyze_curve --status-only` lists which configurations are
complete without computing an outcome; without the flag it writes
`artifacts/inclusion_crossover_20261121/analysis/curve_results.json`.

- 2026-12-01 04:07 CST: array 41612106 complete, 96 of 96 tasks COMPLETED. The SSN shards and manifests were copied to results/ by the polling loop at 04:10 CST. The loop's analysis step failed because its virtual environment had been removed by a temporary-file cleaner; the analysis was run by hand with the system Python (see curve_analysis.md, SSN, Deviations).
