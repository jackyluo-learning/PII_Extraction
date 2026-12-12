#!/usr/bin/env bash
# dp_arm_20261206, stage 0b, CPU preparation: unit tests in the cluster environment, the
# filler persons, and the sampling schedules of training seed 101 (regime r32) with 12,700
# and 25,500 fillers. The job can be re-run: no step replaces an output that exists.
#   sbatch --account=jluo slurm/dparm_prepare_b.slurm
# Afterwards bring configs/fillers_report.json and configs/schedules.json back and commit
# them; the private store never leaves the cluster. Messages in the parameter checks below
# must not contain an apostrophe.
#SBATCH --job-name=pii-dparm-prepb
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
: "${DPARM_FRESH_PERSONS:?set to pilot_persons.json of the copy-ban checkout}"
: "${DPARM_TEST_DEPS:?set to a directory holding pytest, pluggy and iniconfig (pip --target)}"
export XOVER_RECOVERED_DATA DPARM_PRIVATE_DIR PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false
umask 077
[ -f "$DPARM_PRIVATE_DIR/seed_salt.hex" ] || { echo "the private store holds no seed salt" >&2; exit 2; }
# pytest as in dparm_prepare.slurm: from DPARM_TEST_DEPS, with the built-in readline blocked.
PYTHONPATH="$DPARM_TEST_DEPS${PYTHONPATH:+:$PYTHONPATH}" .venv/bin/python -c   'import sys; sys.modules["readline"] = None; import pytest; sys.exit(pytest.console_main())'   tests/test_dparm.py -q -p no:cacheprovider
.venv/bin/python -m dparm.fillers --fresh-persons "$DPARM_FRESH_PERSONS"
for fillers in 12700 25500; do
  .venv/bin/python -m dparm.schedule --seed 101 --regime r32 --fillers "$fillers"
done
