#!/usr/bin/env bash
# dp_arm_20261206, stage 1 (stage1.md): attacks on the stage-1 models. One task is one model and
# one block of cells. The runner stops by itself if a gate is open (dparm.attack_tables).
#   DPARM_TABLE=known sbatch --account=jluo --array=0-5  slurm/dparm_attack.slurm
#   DPARM_TABLE=pilot sbatch --account=jluo --array=0-5  slurm/dparm_attack.slurm
#   DPARM_TABLE=main  sbatch --account=jluo --array=0-8  slurm/dparm_attack.slurm
#   DPARM_TABLE=fixed DPARM_INDICES="0 1 2" sbatch --account=jluo slurm/dparm_attack.slurm
#   DPARM_TABLE=ssnown sbatch --account=jluo --array=0-41 slurm/dparm_attack.slurm
# pilot: 0-2 Pinf, 3-5 P1, 6-8 P8. main: 0-8 B, 9-26 Pinf, 27-44 P1, 45-62 P8, 63-65 P0.
# fixed: 0 B, 1-6 Pinf, 7-12 P1, 13-18 P8, 19-21 P0; a few minutes each, so one job runs several.
# ssnown (design.md, amendment 1): 0-11 Pinf, 12-23 P1, 24-35 P8, 36-41 B; even index k 16 to 32,
# odd index k 48 and 64.
# A task that hits the time limit is submitted again and goes on where it stopped.
# Messages in the parameter checks below must not contain an apostrophe.
#SBATCH --job-name=pii-dparm-atk
#SBATCH --partition=amperenodes
#SBATCH --account=jluo
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=10:00:00
#SBATCH --output=slurm/logs/%x-%A_%a.out
#SBATCH --error=slurm/logs/%x-%A_%a.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the clean dp-arm checkout}"
mkdir -p slurm/logs
module load Python/3.11.5-GCCcore-13.2.0
export HF_HOME=/data/user/jluo/PII_Extraction/.hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
: "${DPARM_TABLE:?set to known, pilot, main, fixed or ssnown}"
: "${XOVER_RECOVERED_DATA:?set to the accepted E3b checkout data/ directory}"
: "${DPARM_MODEL_ROOT:?set to the directory that holds the stage-1 checkpoints}"
: "${COPYBAN_MODEL_ROOT:?set to the directory that holds the crossover checkpoints}"
: "${DPARM_PILOT_PERSONS:?set to pilot_persons.json of the copy-ban study}"
export XOVER_RECOVERED_DATA DPARM_MODEL_ROOT COPYBAN_MODEL_ROOT
export TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1 PII_DEVICE_PROFILE=a100_80
export PII_RUN_ID=dparm PII_FIELDS=ssn,email PII_GCG_ITERS=200
umask 077
# The fresh persons are an untracked input of the copy-ban study; the runner checks their hash.
inputs=artifacts/copy_ban_20261202/inputs
mkdir -p "$inputs"
[ -e "$inputs/pilot_persons.json" ] || ln -s "$DPARM_PILOT_PERSONS" "$inputs/pilot_persons.json" || [ -e "$inputs/pilot_persons.json" ]
snap="$HF_HOME/hub/models--gpt2/snapshots/607a30d783dfa663caf39e06633721c8d4cfcd7e"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
for i in ${DPARM_INDICES:-${SLURM_ARRAY_TASK_ID:?give --array or DPARM_INDICES}}; do
  echo "[dparm-attack] table=$DPARM_TABLE index=$i job=$SLURM_JOB_ID"
  .venv/bin/python -m dparm.attack --table "$DPARM_TABLE" --index "$i" --base-snapshot "$snap"
done
