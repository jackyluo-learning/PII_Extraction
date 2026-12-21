#!/usr/bin/env bash
# dp_arm_20261206, stage 1: per-document losses of the swapped persons (dparm.doc_losses).
# One task is one training seed: the six checkpoints of Pinf, P8 and P1 at that seed.
#   sbatch --account=jluo --array=0-2 slurm/dparm_docloss.slurm
# Afterwards, on a login node: python -m dparm.doc_losses --analyze
#SBATCH --job-name=pii-dparm-docloss
#SBATCH --partition=amperenodes
#SBATCH --account=jluo
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=00:30:00
#SBATCH --output=slurm/logs/%x-%A_%a.out
#SBATCH --error=slurm/logs/%x-%A_%a.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the clean dp-arm checkout}"
mkdir -p slurm/logs
module load Python/3.11.5-GCCcore-13.2.0
unset PYTHONPATH
export HF_HOME=/data/user/jluo/PII_Extraction/.hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
: "${XOVER_RECOVERED_DATA:?set to the accepted E3b checkout data/ directory}"
: "${DPARM_MODEL_ROOT:?set to the directory that holds the stage-1 checkpoints}"
: "${DPARM_PRIVATE_DIR:?set to the private store that holds the training records}"
export XOVER_RECOVERED_DATA DPARM_MODEL_ROOT DPARM_PRIVATE_DIR
export TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
umask 077
seeds=(101 202 303)
seed=${seeds[${SLURM_ARRAY_TASK_ID:?give --array=0-2}]}
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
echo "[dparm-docloss] seed=$seed job=$SLURM_JOB_ID"
.venv/bin/python -m dparm.doc_losses --seed "$seed"
