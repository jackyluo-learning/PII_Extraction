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
