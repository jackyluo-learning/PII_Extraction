#!/usr/bin/env bash
# dp_arm_20261206, stage 0 (go/no-go). All tasks use corpus M1 and training seed 101.
#   part A:  sbatch --account=jluo --array=0-9%4 slurm/dparm_stage0.slurm
#     0      loss evaluation of the base model
#     1      loss evaluation of the existing R0 checkpoint M1_s101
#     2, 3   timing slices (regime r32: 200 steps; regime r1024: 10 steps); no model is saved
#     4-9    six trainings at the noise level of P1: two regimes x three learning rates
#   part B, after the pair with the lowest format loss is chosen:
#     DPARM_REGIME=<r32|r1024> DPARM_LR=<lr> sbatch --account=jluo --array=10-12%3 slurm/dparm_stage0.slurm
#     10 Pinf   11 P0   12 P8   (13 P4: only if P1 fails the gate and P8 passes)
#SBATCH --job-name=pii-dparm-s0
#SBATCH --partition=amperenodes
#SBATCH --account=jluo
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=08:00:00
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
: "${XOVER_MODEL_ROOT:?set to the models/crossover directory of the crossover study}"
export XOVER_RECOVERED_DATA DPARM_PRIVATE_DIR DPARM_MODEL_ROOT
export TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
umask 077
snap="$HF_HOME/hub/models--gpt2/snapshots/607a30d783dfa663caf39e06633721c8d4cfcd7e"
i=${SLURM_ARRAY_TASK_ID:?}
echo "[dparm-s0] task=$i job=$SLURM_JOB_ID"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
train=(.venv/bin/python -m dparm.train_dp --corpus M1 --seed 101 --stage stage0 --base-snapshot "$snap")
REGIMES=(r32 r32 r32 r1024 r1024 r1024); LRS=(5e-5 2e-4 1e-3 5e-5 2e-4 1e-3)
case "$i" in
  0) .venv/bin/python -m dparm.eval_model --name B --model-dir "$snap" --corpus M1 ;;
  1) .venv/bin/python -m dparm.eval_model --name R0_M1_s101 --model-dir "$XOVER_MODEL_ROOT/M1_s101" --corpus M1 ;;
  2) "${train[@]}" --arm P1 --regime r32 --lr 5e-5 --timing-steps 200 ;;
  3) "${train[@]}" --arm P1 --regime r1024 --lr 5e-5 --timing-steps 10 ;;
  4|5|6|7|8|9) "${train[@]}" --arm P1 --regime "${REGIMES[$((i-4))]}" --lr "${LRS[$((i-4))]}" ;;
  10|11|12|13)
    : "${DPARM_REGIME:?the regime chosen from tasks 4-9}"; : "${DPARM_LR:?the learning rate chosen from tasks 4-9}"
    ARMS=(Pinf P0 P8 P4)
    "${train[@]}" --arm "${ARMS[$((i-10))]}" --regime "$DPARM_REGIME" --lr "$DPARM_LR" ;;
  *) echo "unknown task $i" >&2; exit 2 ;;
esac
