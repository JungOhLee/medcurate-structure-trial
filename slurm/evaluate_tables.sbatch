#!/usr/bin/env bash
#SBATCH --job-name=table-eval
#SBATCH --partition=alpha
#SBATCH --gres=gpu:nvidia_h100_80gb_hbm3:2
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=02:00:00
# Only serve the mapper and score existing tables. Never run an agent workflow or finish a source run.
set -euo pipefail
umask 077
ROOT=${SLURM_SUBMIT_DIR:-$PWD}
cd "$ROOT"
if [ -f local/paths.env ]; then
  set -a
  . local/paths.env
  set +a
fi
: "${MANIFEST:?set MANIFEST}" "${EVAL_OUT:?set EVAL_OUT}" "${LLM_ENDPOINT_DIR:?set LLM_ENDPOINT_DIR}"
PY=$MEDCUR_PYTHON_ENV/bin/python
"$PY" -I bin/evaluate check "$MANIFEST"
settings=$("$PY" -I bin/medcurate model-env --model "${JUDGE_MODEL:-qwen38_27b}")
eval "$settings"
PORT=${PORT:-$((18000 + ${SLURM_JOB_ID:-0} % 10000))}
VLLM_LOG="$EVAL_OUT-vllm-${SLURM_JOB_ID:-local}.log"
source "$ROOT/slurm/vllm.sh"
vllm_up
"$PY" -I bin/evaluate run "$MANIFEST" --out "$EVAL_OUT" --port "$PORT" \
  --model "$SERVED_MODEL_NAME" --revision "$REVISION" --jobs "${JOBS:-4}" --attempts "${ATTEMPTS:-3}"
