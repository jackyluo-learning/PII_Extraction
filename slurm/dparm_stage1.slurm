#!/usr/bin/env bash
# dp_arm_20261206, stage 1 (stage1.md): the 21 main trainings with 12,700 filler persons
# (12,800 privacy units), regime r32, learning rate 5e-5, stage main. Every tag ends in
# _main, so no model of stage 0b is touched. About 9.2 hours per training with person rows,
# 2.3 hours per P0.
#   sbatch --account=jluo --array=0-20 slurm/dparm_stage1.slurm
# Tasks: 0-5 Pinf, 6-11 P1, 12-17 P8, each as (M1, M2) x seeds (101, 202, 303) in the order
# M1 s101, M2 s101, M1 s202, M2 s202, M1 s303, M2 s303; 18-20 P0 at seeds 101, 202, 303.
#SBATCH --job-name=pii-dparm-s1
#SBATCH --partition=amperenodes
#SBATCH --account=jluo
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#SBATCH --output=slurm/logs/%x-%A_%a.out
#SBATCH --error=slurm/logs/%x-%A_%a.err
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
i=${SLURM_ARRAY_TASK_ID:?}
echo "[dparm-s1] task=$i job=$SLURM_JOB_ID"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
[ "$i" -ge 0 ] && [ "$i" -le 20 ] || { echo "unknown task $i" >&2; exit 2; }
SEEDS=(101 202 303)
if [ "$i" -le 17 ]; then
  ARMS=(Pinf P1 P8)
  arm=${ARMS[$((i / 6))]}
  j=$((i % 6))
  seed=${SEEDS[$((j / 2))]}
  if [ $((j % 2)) -eq 0 ]; then corpus=M1; else corpus=M2; fi
else
  arm=P0
  seed=${SEEDS[$((i - 18))]}
  corpus=M1
fi
echo "[dparm-s1] arm=$arm corpus=$corpus seed=$seed"
# One array that is never empty: bash before 4.4 treats an empty array as unset under set -u.
cmd=(.venv/bin/python -m dparm.train_dp --arm "$arm" --corpus "$corpus" --seed "$seed"
     --stage main --regime r32 --lr 5e-5 --fillers 12700 --suffix main --base-snapshot "$snap")
"${cmd[@]}"
