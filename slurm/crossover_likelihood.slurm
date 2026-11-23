#!/usr/bin/env bash
# inclusion_crossover_20261121 exploratory signal addendum (A1/A2 likelihood scores).
#   sbatch slurm/crossover_likelihood.slurm
#SBATCH --job-name=pii-xover-ll
#SBATCH --partition=amperenodes
#SBATCH --account=jluo
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:45:00
#SBATCH --output=slurm/logs/%x-%j.out
#SBATCH --error=slurm/logs/%x-%j.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the clean crossover checkout}"
mkdir -p slurm/logs results/addendum
module load Python/3.11.5-GCCcore-13.2.0
export HF_HOME=/data/user/jluo/PII_Extraction/.hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
: "${XOVER_RECOVERED_DATA:?set to the accepted E3b checkout data/ directory}"
export XOVER_RECOVERED_DATA TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
.venv/bin/python -m crossover.likelihood_scores --dry-run
.venv/bin/python -m crossover.likelihood_scores
