#!/usr/bin/env bash
#SBATCH --job-name=medcur-wf
#SBATCH --partition=alpha
#SBATCH --gres=gpu:nvidia_h100_80gb_hbm3:2
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=2-00:00:00
# One cell of an experiment (experiments/<name>.toml): serve the cell's model with vLLM on this node, run the
# workflow (every stage in the sandbox), then check every stage, judge (stages that choose variables) and score the
# scored ones (workflow "vanilla": its patients only), and write the cell's summary (statuses, scores, usage). Submit
# with slurm/submit.sh experiments/<name>.toml, or by hand:
#   EXPERIMENT=experiments/harness_x_model.toml CELL=0 sbatch -o runs/slurm/%x-%j.out slurm/run_workflow.sbatch
# Overrides: REPEATS RUN_NAME PORT JUDGE (on|off). Resubmitting with the same RUN_NAME resumes.
set -euo pipefail

ROOT=${ROOT:-${SLURM_SUBMIT_DIR:-$PWD}}
cd "$ROOT"
[ -f local/paths.env ] && set -a && . local/paths.env && set +a
: "${EXPERIMENT:?set EXPERIMENT}" "${LLM_ENDPOINT_DIR:?set LLM_ENDPOINT_DIR (local/paths.env)}"
: "${MEDCUR_PYTHON_ENV:?set MEDCUR_PYTHON_ENV}"
CELL=${CELL:-0}
PY=${PY:-$MEDCUR_PYTHON_ENV/bin/python}
MEDCUR=("$PY" -I "$ROOT/bin/medcurate")
envs=$("${MEDCUR[@]}" model-env "$EXPERIMENT" --cell "$CELL")
eval "$envs"
PORT=${PORT:-$((8000 + ${SLURM_JOB_ID:-0} % 1000))}
JUDGE=${JUDGE:-on}
RUN_NAME=${RUN_NAME:-$(date +%Y%m%d-%H%M)_$(basename "$EXPERIMENT" .toml)_c${CELL}_job${SLURM_JOB_ID:-local}}
RUNS=${MEDCUR_RUNS_DIR:-$ROOT/runs}
mkdir -p "$RUNS/slurm" && chmod 700 "$RUNS"
VLLM_LOG=$RUNS/slurm/vllm-${SLURM_JOB_ID:-local}.log

echo "[$(date +%T)] node $(hostname), job ${SLURM_JOB_ID:-}, run $RUN_NAME, model $MODEL_ID"
"${MEDCUR[@]}" cells "$EXPERIMENT" | sed -n "$((CELL + 1))p"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
"${MEDCUR[@]}" lint --task "$TASK"

# shellcheck source=slurm/vllm.sh
source "$ROOT/slurm/vllm.sh"
T0=$(date +%s)
vllm_up
export MEDCUR_SERVER_START_S=$(( $(date +%s) - T0 ))
vllm_smoke

"${MEDCUR[@]}" workflow "$EXPERIMENT" --cell "$CELL" --llm "127.0.0.1:$PORT" --name "$RUN_NAME" \
  ${REPEATS:+--repeats "$REPEATS"}
# M1 is judged by one model for every cell (experiment key judge_model, default qwen38_27b); a cell on another model
# is checked and scored here and judged later with slurm/judge_runs.sbatch. NEEDS_JUDGE=0: no stage chooses variables.
if [ "$JUDGE" = on ] && [ "$NEEDS_JUDGE" = 1 ] && [ "$SERVED_MODEL_NAME" = "$JUDGE_SERVED" ]; then
  "${MEDCUR[@]}" finish "$RUNS/$RUN_NAME" --judge-base-url "http://127.0.0.1:$PORT/v1" --judge-model "$SERVED_MODEL_NAME"
else
  "${MEDCUR[@]}" finish "$RUNS/$RUN_NAME"
  [ "$JUDGE" = on ] && [ "$NEEDS_JUDGE" = 1 ] && echo "judge later: RUNS=\"$RUN_NAME\" sbatch -o runs/slurm/%x-%j.out slurm/judge_runs.sbatch"
fi
grep -E "Prefix cache hit rate" "$VLLM_LOG" | tail -1 || true
echo "[$(date +%T)] done: $RUNS/$RUN_NAME"
