#!/usr/bin/env bash
#SBATCH --job-name=medcur-probe
#SBATCH --partition=alpha
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:20:00
# On a GPU-partition node (Ubuntu, no system bwrap): the real sandbox tests with the mock model, no GPU needed.
#   mkdir -p runs/slurm && sbatch -o runs/slurm/%x-%j.out slurm/probe_sandbox.sbatch
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"
echo "host $(hostname) | $(. /etc/os-release; echo "$PRETTY_NAME") | system bwrap: $(command -v bwrap || echo none)"
[ -f local/paths.env ] && set -a && . local/paths.env && set +a
"${MEDCUR_PYTHON_ENV:?set MEDCUR_PYTHON_ENV (local/paths.env)}/bin/python" -m pytest -q -m sandbox -p no:cacheprovider
