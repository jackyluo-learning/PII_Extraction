#!/usr/bin/env bash
# copy_ban_20261202: fresh pilot persons (CPU). Generation, format gate, absence gate.
#   sbatch --account=jluo slurm/copyban_prepare.slurm
#SBATCH --job-name=pii-cban-prep
#SBATCH --partition=express
#SBATCH --account=jluo
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:30:00
#SBATCH --output=slurm/logs/%x-%j.out
#SBATCH --error=slurm/logs/%x-%j.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the clean copy-ban checkout}"
mkdir -p slurm/logs
module load Python/3.11.5-GCCcore-13.2.0
: "${XOVER_RECOVERED_DATA:?set to the accepted E3b checkout data/ directory}"
export XOVER_RECOVERED_DATA PYTHONUNBUFFERED=1
.venv/bin/python -m copyban.gen_fresh_persons --seed 20261202 --n 180 --keep 60
