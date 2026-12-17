#!/usr/bin/env bash
# dp_arm_20261206, stage 1: the reproducibility retrain of one P1 model (design.md,
# "Reproducibility & Execution"). Same pins as task 6 of slurm/dparm_stage1.slurm: P1, M1,
# seed 101, 12,700 fillers, r32, 5e-5, stage main, so the same schedule and the same noise
# seeds. Only the tag differs: it ends in _repro. About 9.2 hours.
# Submit a copy of this file from the clean checkout at ad7ac86, the commit of the main models:
#   sbatch --account=jluo /data/user/jluo/dparm_repro.slurm
#SBATCH --job-name=pii-dparm-repro
#SBATCH --partition=amperenodes
#SBATCH --account=jluo
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#SBATCH --output=slurm/logs/%x-%j.out
#SBATCH --error=slurm/logs/%x-%j.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the clean dp-arm checkout}"
mkdir -p slurm/logs
module load Python/3.11.5-GCCcore-13.2.0
export HF_HOME=/data/user/jluo/PII_Extraction/.hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
: "${XOVER_RECOVERED_DATA:?set to the accepted E3b checkout data/ directory}"
: "${DPARM_PRIVATE_DIR:?set to the private store used by dparm_prepare}"
: "${DPARM_MODEL_ROOT:?set to the directory that receives the new checkpoints}"
export XOVER_RECOVERED_DATA DPARM_PRIVATE_DIR DPARM_MODEL_ROOT
export TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
umask 077
snap="$HF_HOME/hub/models--gpt2/snapshots/607a30d783dfa663caf39e06633721c8d4cfcd7e"
echo "[dparm-repro] job=$SLURM_JOB_ID commit=$(git rev-parse HEAD)"
[ "$(git rev-parse --short=7 HEAD)" = ad7ac86 ] || { echo "not the commit of the main models" >&2; exit 2; }
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
.venv/bin/python -m dparm.train_dp --arm P1 --corpus M1 --seed 101 \
  --stage main --regime r32 --lr 5e-5 --fillers 12700 --suffix repro --base-snapshot "$snap"
