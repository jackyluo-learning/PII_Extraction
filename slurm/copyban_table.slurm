#!/usr/bin/env bash
# copy_ban_20261202, jobs from any frozen task table (second round, stage 2).
#   COPYBAN_TABLE=<path to tasks_*.json> sbatch --account=jluo --array=<indices>%4 slurm/copyban_table.slurm
#   COPYBAN_REPEAT=1 writes a separate '_repeat' shard (reproducibility repeats).
#SBATCH --job-name=pii-cban-table
#SBATCH --partition=amperenodes
#SBATCH --account=jluo
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=slurm/logs/%x-%A_%a.out
#SBATCH --error=slurm/logs/%x-%A_%a.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the clean copy-ban checkout}"
mkdir -p slurm/logs
module load Python/3.11.5-GCCcore-13.2.0
export HF_HOME=/data/user/jluo/PII_Extraction/.hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
: "${XOVER_RECOVERED_DATA:?set to the accepted E3b checkout data/ directory}"
export XOVER_RECOVERED_DATA
export TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1 PII_DEVICE_PROFILE=a100_80
export PII_RUN_ID=copyban PII_FIELDS=ssn,email PII_GCG_ITERS=200
i=${SLURM_ARRAY_TASK_ID:?}
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
repeat=""; if [ "${COPYBAN_REPEAT:-0}" = "1" ]; then repeat="--repeat"; fi
: "${COPYBAN_TABLE:?set to the task table file}"
.venv/bin/python -m copyban.run_copyban --table "$COPYBAN_TABLE" --index "$i" $repeat
