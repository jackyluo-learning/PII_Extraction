#!/usr/bin/env bash
# dp_arm_20261206, stage 0, CPU preparation: unit tests in the cluster environment, the
# seed salt, the sampling schedules of training seed 101, and the format-loss set.
#   sbatch --account=jluo slurm/dparm_prepare.slurm
# Afterwards bring configs/schedules.json and configs/format_set_report.json back and commit
# them; the private store never leaves the cluster.
#SBATCH --job-name=pii-dparm-prep
#SBATCH --partition=express
#SBATCH --account=jluo
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:30:00
#SBATCH --output=slurm/logs/%x-%j.out
#SBATCH --error=slurm/logs/%x-%j.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the clean dp-arm checkout}"
mkdir -p slurm/logs
module load Python/3.11.5-GCCcore-13.2.0
: "${XOVER_RECOVERED_DATA:?set to the accepted E3b checkout data/ directory}"
: "${DPARM_PRIVATE_DIR:?set to a directory outside every checkout; it holds the seed salt}"
export XOVER_RECOVERED_DATA DPARM_PRIVATE_DIR PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false
.venv/bin/python -m pytest tests/test_dparm.py -q
[ -f "$DPARM_PRIVATE_DIR/seed_salt.hex" ] || .venv/bin/python -m dparm.schedule --init-salt
for regime in r32 r1024; do
  .venv/bin/python -m dparm.schedule --seed 101 --regime "$regime"
done
.venv/bin/python -m dparm.format_set
