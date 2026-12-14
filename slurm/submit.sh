#!/usr/bin/env bash
# Submit an experiment to Slurm. Run from the repository root.
#
#   slurm/submit.sh experiments/harness_x_model.toml               # one job per cell (slurm/run_workflow.sbatch)
#   CELLS="0 3 6" slurm/submit.sh experiments/<name>.toml           # only these cells
#   REPEATS=1 slurm/submit.sh experiments/<name>.toml --time=02:00:00
#   slurm/submit.sh experiments/B_extract.env                       # earlier experiments (slurm/run.sbatch)
#   slurm/submit.sh experiments/baseline.env --exclude=alphagpu16   # extra arguments go to sbatch (they win)
set -euo pipefail
exp=${1:?usage: slurm/submit.sh experiments/<name>.toml|.env [sbatch options...]}
shift
[ -f "$exp" ] || { echo "no such experiment file: $exp" >&2; exit 1; }
[ -f slurm/run.sbatch ] || { echo "run this from the repository root" >&2; exit 1; }
mkdir -p runs/slurm
chmod 700 runs

if [[ $exp == *.toml ]]; then
  PY=$( [ -f local/paths.env ] && . local/paths.env; echo "${MEDCUR_PYTHON_ENV:?set MEDCUR_PYTHON_ENV}")/bin/python
  name=$(basename "$exp" .toml)
  n=$("$PY" -I bin/medcurate cells "$exp" | wc -l)
  for c in ${CELLS:-$(seq 0 $((n - 1)))}; do
    envs=$("$PY" -I bin/medcurate model-env "$exp" --cell "$c")   # fails if a meta-prompt workflow's sets are missing
    eval "$envs"
    echo "experiment $name cell $c: $("$PY" -I bin/medcurate cells "$exp" | sed -n "$((c + 1))p" | cut -f2-)"
    sbatch --job-name "medcur-$name-c$c" --time "$SBATCH_TIME" --gres "gpu:$GRES" \
      --export=ALL,EXPERIMENT="$exp",CELL="$c" -o "runs/slurm/%x-%j.out" "$@" slurm/run_workflow.sbatch
  done
  exit 0
fi

set -a
# shellcheck source=/dev/null
. "$exp"
set +a
echo "experiment $EXP_NAME: MODE=$MODE DESC=$DESC GIVEN_COHORT=$GIVEN_COHORT REPEATS=$REPEATS --time=$SBATCH_TIME"
exec sbatch --job-name "medcur-$EXP_NAME" --time "$SBATCH_TIME" -o "runs/slurm/%x-%j.out" "$@" slurm/run.sbatch
