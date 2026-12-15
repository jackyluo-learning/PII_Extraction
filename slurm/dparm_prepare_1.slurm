#!/usr/bin/env bash
# dp_arm_20261206, stage 1 (stage1.md), CPU preparation: unit tests in the cluster environment
# and the sampling schedules of training seeds 101, 202 and 303 (regime r32) with 12,700
# fillers. The schedule of seed 101 exists since stage 0b and is only checked. The job can be
# re-run: no step replaces an output that exists.
#   sbatch --account=jluo slurm/dparm_prepare_1.slurm
# Afterwards bring configs/schedules.json back and commit it; the private store never leaves
# the cluster. Messages in the parameter checks below must not contain an apostrophe.
#SBATCH --job-name=pii-dparm-prep1
#SBATCH --partition=express
#SBATCH --account=jluo
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=01:30:00
#SBATCH --output=slurm/logs/%x-%j.out
#SBATCH --error=slurm/logs/%x-%j.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the clean dp-arm checkout}"
mkdir -p slurm/logs
module load Python/3.11.5-GCCcore-13.2.0
export HF_HOME=/data/user/jluo/PII_Extraction/.hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
: "${XOVER_RECOVERED_DATA:?set to the accepted E3b checkout data/ directory}"
: "${DPARM_PRIVATE_DIR:?set to the private store used by dparm_prepare}"
: "${DPARM_TEST_DEPS:?set to a directory holding pytest, pluggy and iniconfig (pip --target)}"
export XOVER_RECOVERED_DATA DPARM_PRIVATE_DIR PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false
umask 077
[ -f "$DPARM_PRIVATE_DIR/seed_salt.hex" ] || { echo "the private store holds no seed salt" >&2; exit 2; }
[ -f "$DPARM_PRIVATE_DIR/fillers.json" ] || { echo "the private store holds no filler file" >&2; exit 2; }
# pytest as in dparm_prepare.slurm: from DPARM_TEST_DEPS, with the built-in readline blocked.
PYTHONPATH="$DPARM_TEST_DEPS${PYTHONPATH:+:$PYTHONPATH}" .venv/bin/python -c 'import sys; sys.modules["readline"] = None; import pytest; sys.exit(pytest.console_main())' tests/test_dparm.py -q -p no:cacheprovider
for seed in 101 202 303; do
  .venv/bin/python -m dparm.schedule --seed "$seed" --regime r32 --fillers 12700
done
