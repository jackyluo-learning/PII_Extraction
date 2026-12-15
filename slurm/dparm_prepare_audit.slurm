#!/usr/bin/env bash
# dp_arm_20261206, stage 1 (stage1.md), CPU preparation of the implementation audit: unit tests
# in the cluster environment, then the canaries and their coins for seed 101. The job can be
# re-run: no step replaces an output that exists.
#   sbatch --account=jluo slurm/dparm_prepare_audit.slurm
# Submit from a checkout that no queued main training uses: tasks read the code when they start.
# Afterwards bring configs/canaries.json back and commit it; the private store never leaves
# the cluster. Messages in the parameter checks below must not contain an apostrophe.
#SBATCH --job-name=pii-dparm-prep-audit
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
PYTHONPATH="$DPARM_TEST_DEPS${PYTHONPATH:+:$PYTHONPATH}" .venv/bin/python -c 'import sys; sys.modules["readline"] = None; import pytest; sys.exit(pytest.console_main())' tests/test_dparm.py tests/test_dparm_audit.py -q -p no:cacheprovider
snap="$HF_HOME/hub/models--gpt2/snapshots/607a30d783dfa663caf39e06633721c8d4cfcd7e"
.venv/bin/python -m dparm.canaries --seed 101 --base-snapshot "$snap"
