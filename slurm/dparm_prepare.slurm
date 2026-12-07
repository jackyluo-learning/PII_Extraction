#!/usr/bin/env bash
# dp_arm_20261206, stage 0, CPU preparation: unit tests in the cluster environment, the pin
# of the base model, the seed salt, the sampling schedules of training seed 101, and the
# format-loss set. The job can be re-run: no step replaces an output that exists.
#   sbatch --account=jluo slurm/dparm_prepare.slurm
# Afterwards bring configs/base_snapshot.json, configs/schedules.json and
# configs/format_set_report.json back and commit them; the private store never leaves the
# cluster. Messages in the parameter checks below must not contain an apostrophe.
#SBATCH --job-name=pii-dparm-prep
#SBATCH --partition=express
#SBATCH --account=jluo
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:30:00
#SBATCH --output=slurm/logs/%x-%j.out
#SBATCH --error=slurm/logs/%x-%j.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?submit from the clean dp-arm checkout}"
mkdir -p slurm/logs
module load Python/3.11.5-GCCcore-13.2.0
export HF_HOME=/data/user/jluo/PII_Extraction/.hf_cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
: "${XOVER_RECOVERED_DATA:?set to the accepted E3b checkout data/ directory}"
: "${DPARM_PRIVATE_DIR:?set to a directory outside every checkout; it holds the seed salt}"
: "${DPARM_FRESH_PERSONS:?set to pilot_persons.json of the copy-ban checkout}"
: "${DPARM_TEST_DEPS:?set to a directory holding pytest, pluggy and iniconfig (pip --target)}"
export XOVER_RECOVERED_DATA DPARM_PRIVATE_DIR PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false
umask 077
cfg=.ai/research/studies/dp_arm_20261206/configs
snap="$HF_HOME/hub/models--gpt2/snapshots/607a30d783dfa663caf39e06633721c8d4cfcd7e"
# The shared venv has no pytest; it comes from DPARM_TEST_DEPS, for this step only. pytest
# imports readline at start-up, and the built-in readline of the module Python segfaults on
# Cheaha compute nodes: None in sys.modules makes that import fail cleanly instead.
PYTHONPATH="$DPARM_TEST_DEPS${PYTHONPATH:+:$PYTHONPATH}" .venv/bin/python -c   'import sys; sys.modules["readline"] = None; import pytest; sys.exit(pytest.console_main())'   tests/test_dparm.py -q -p no:cacheprovider
[ -f "$cfg/base_snapshot.json" ] || .venv/bin/python -m dparm.base_pin --base-snapshot "$snap"
[ -f "$DPARM_PRIVATE_DIR/seed_salt.hex" ] || .venv/bin/python -m dparm.schedule --init-salt
for regime in r32 r1024; do
  .venv/bin/python -m dparm.schedule --seed 101 --regime "$regime"
done
.venv/bin/python -m dparm.format_set --persons "$DPARM_FRESH_PERSONS"
