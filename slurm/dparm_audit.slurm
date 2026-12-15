#!/usr/bin/env bash
# dp_arm_20261206, stage 1 (stage1.md): the implementation audit. Audit trainings on corpus M1,
# seed 101, with 12,700 fillers and the canaries of configs/canaries.json, each scored right
# after it ends. About 9.5 hours per task.
#   sbatch --account=jluo --array=0-3 slurm/dparm_audit.slurm
# Tasks: 0 Pinf (no noise, positive control), 1 P1, 2 P8, 3 P1 with the noise divided by four
# (the planted bug). P4 is not in stage 1, so it has no audit. When all four are done:
#   python -m dparm.audit --summary
#SBATCH --job-name=pii-dparm-audit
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
echo "[dparm-audit] task=$i job=$SLURM_JOB_ID"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
suffix=audit
case "$i" in
  0) arm=Pinf ;;
  1) arm=P1 ;;
  2) arm=P8 ;;
  3) arm=P1; suffix=auditbug ;;
  *) echo "unknown task $i" >&2; exit 2 ;;
esac
# One array that is never empty: bash before 4.4 treats an empty array as unset under set -u.
cmd=(.venv/bin/python -m dparm.train_dp --arm "$arm" --corpus M1 --seed 101 --stage audit
     --regime r32 --lr 5e-5 --fillers 12700 --suffix "$suffix" --base-snapshot "$snap")
if [ "$suffix" = auditbug ]; then cmd+=(--planted-bug); fi
echo "[dparm-audit] arm=$arm suffix=$suffix"
"${cmd[@]}"
.venv/bin/python -m dparm.audit --tag "${arm}_M1_s101_r32_lr5e-05_f12700_${suffix}" --base-snapshot "$snap"
