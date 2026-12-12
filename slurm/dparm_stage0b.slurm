#!/usr/bin/env bash
# dp_arm_20261206, stage 0b (go/no-go with more privacy units). Corpus M1, training seed 101,
# regime r32. The pair of stage 0 (r32, learning rate 5e-5) is reused; task 5 is a second
# learning rate for information only.
#   12,800 privacy units (12,700 fillers), about 9 hours per training with person rows:
#     sbatch --account=jluo --array=2-6%5 slurm/dparm_stage0b.slurm
#       2 Pinf   3 P8   4 P1   5 P8 at learning rate 2e-4   6 P0 (about 2.5 hours)
#   25,600 privacy units (25,500 fillers), about 16 hours per training with person rows;
#   these need a partition with a longer limit than the default below:
#     sbatch --account=jluo --array=0,1,7%3 --partition=<long GPU partition> --time=24:00:00 slurm/dparm_stage0b.slurm
#       0 Pinf   1 P8   7 P0 (about 2.5 hours)
#   Timing slices of 20 steps, a few minutes each; run them first, they save no model:
#     sbatch --account=jluo --array=8,9 --time=00:40:00 slurm/dparm_stage0b.slurm
#       8 P8 with 12,700 fillers   9 P8 with 25,500 fillers
#SBATCH --job-name=pii-dparm-s0b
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
echo "[dparm-s0b] task=$i job=$SLURM_JOB_ID"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
ARMS=(Pinf P8 Pinf P8 P1 P8 P0 P0 P8 P8)
FILLERS=(25500 25500 12700 12700 12700 12700 12700 25500 12700 25500)
LRS=(5e-5 5e-5 5e-5 5e-5 5e-5 2e-4 5e-5 5e-5 5e-5 5e-5)
[ "$i" -ge 0 ] && [ "$i" -le 9 ] || { echo "unknown task $i" >&2; exit 2; }
# One array that is never empty: bash before 4.4 treats an empty array as unset under set -u.
cmd=(.venv/bin/python -m dparm.train_dp --corpus M1 --seed 101 --stage stage0b --regime r32
     --base-snapshot "$snap" --arm "${ARMS[$i]}" --fillers "${FILLERS[$i]}" --lr "${LRS[$i]}")
if [ "$i" -ge 8 ]; then cmd+=(--timing-steps 20); fi
"${cmd[@]}"
