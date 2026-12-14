#!/usr/bin/env bash
#SBATCH --job-name=medcur-judge
#SBATCH --partition=alpha
#SBATCH --gres=gpu:nvidia_h100_80gb_hbm3:2
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=02:00:00
# Serve the judge model (JUDGE_MODEL, default qwen38_27b) and judge (M1), score and list failure signals for workflow
# runs made on other models:   RUNS="run1 run2" sbatch -o runs/slurm/%x-%j.out slurm/judge_runs.sbatch
set -euo pipefail
ROOT=${ROOT:-${SLURM_SUBMIT_DIR:-$PWD}}
cd "$ROOT"
[ -f local/paths.env ] && set -a && . local/paths.env && set +a
: "${RUNS:?set RUNS (workflow run names or paths)}" "${LLM_ENDPOINT_DIR:?set LLM_ENDPOINT_DIR}"
PY=${PY:-$MEDCUR_PYTHON_ENV/bin/python}
MEDCUR=("$PY" -I "$ROOT/bin/medcurate")
eval "$("${MEDCUR[@]}" model-env --model "${JUDGE_MODEL:-qwen38_27b}")"
PORT=${PORT:-$((8000 + ${SLURM_JOB_ID:-0} % 1000))}
RUNS_DIR=${MEDCUR_RUNS_DIR:-$ROOT/runs}
mkdir -p "$RUNS_DIR/slurm"
VLLM_LOG=$RUNS_DIR/slurm/vllm-${SLURM_JOB_ID:-local}.log
# shellcheck source=slurm/vllm.sh
source "$ROOT/slurm/vllm.sh"
vllm_up
for run in $RUNS; do
  [ -d "$run" ] || run=$RUNS_DIR/$run
  "${MEDCUR[@]}" finish "$run" --judge-base-url "http://127.0.0.1:$PORT/v1" --judge-model "$SERVED_MODEL_NAME"
done
