#!/usr/bin/env bash
#SBATCH --job-name=medcur
#SBATCH --partition=alpha
#SBATCH --gres=gpu:nvidia_h100_80gb_hbm3:2
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=2-00:00:00
# Serve a local model with vLLM on this node (127.0.0.1 only), run the task's sandboxed Claude Code episodes
# against it, check the output contract, optionally map variables with the same model as LLM judge, and score.
# Submit from the repository root (paths come from local/paths.env). The experiments are defined in experiments/:
#
#   slurm/submit.sh experiments/baseline.env               # = the settings below with REPEATS=3, --time=07:00:00
#   slurm/submit.sh experiments/A_select.env
#   mkdir -p runs/slurm && REPEATS=3 sbatch -o runs/slurm/%x-%j.out slurm/run.sbatch   # by hand, same thing
#   REJUDGE="RUN [RUN...]" sbatch --time=01:00:00 ...      # no episodes: judge (M1) and score existing runs again
#
# Time: --time is only an upper bound, set to the standard QOS maximum (2 days). The job ends, and vLLM with it, as
# soon as scoring finishes: 5 to 30 min for vLLM to start, up to agent.timeout_s (6 h) per episode with
# PARALLEL (default REPEATS) episodes at once, then judge and score. Submitting with --time=07:00:00 covers that
# and gets backfilled sooner. A job killed by its time limit loses the unfinished episodes' outputs on resume.
#
# Context: the server allows MAX_MODEL_LEN (256k) tokens, while Claude Code is told COMPACT_WINDOW (128k) and
# compacts at about 100k. Claude Code estimates new tool output from its length in characters, which undercounts
# Korean text, so one turn can overshoot its threshold by 15k tokens or more; with a 128k server that request
# failed (HTTP 500) and could end the episode. PREFIX_CACHE=on (vLLM's prefix caching, experimental for this
# hybrid model) avoids prefilling the whole conversation again on every turn, which was 95% of the server's work.
#
# Resubmitting with the same RUN_NAME resumes: episodes that already have result.json are skipped.
# 2 GPUs because 1-GPU jobs are routed to the RTX PRO 6000 pool, where this vLLM build does not run.
# Env overrides: TASK DESC MODE (curate|select|extract) GIVEN_COHORT (on|off) REPEATS PARALLEL MAX_TURNS EP_TIMEOUT
#                RUN_NAME MODEL_ID SERVED_MODEL_NAME MAX_MODEL_LEN COMPACT_WINDOW PREFIX_CACHE (on|off) TP PORT
#                THINKING (on|off) JUDGE (on|off) REJUDGE
# The judge (M1) runs for modes curate and select only: in mode extract the variables are given.
set -euo pipefail

ROOT=${ROOT:-${SLURM_SUBMIT_DIR:-$PWD}}
cd "$ROOT"
[ -f local/paths.env ] && set -a && . local/paths.env && set +a
: "${LLM_ENDPOINT_DIR:?set LLM_ENDPOINT_DIR (local/paths.env)}" "${MEDCUR_PYTHON_ENV:?set MEDCUR_PYTHON_ENV}"
LLM=$LLM_ENDPOINT_DIR
PY=${PY:-$MEDCUR_PYTHON_ENV/bin/python}
TASK=${TASK:-icc_recurrence}
DESC=${DESC:-DB_schema}
MODE=${MODE:-curate}
GIVEN_COHORT=${GIVEN_COHORT:-off}
REPEATS=${REPEATS:-1}
PARALLEL=${PARALLEL:-$REPEATS}
MAX_TURNS=${MAX_TURNS:-}
EP_TIMEOUT=${EP_TIMEOUT:-}
MODEL_ID=${MODEL_ID:-Qwen/Qwen3.8-27B}
SERVED=${SERVED_MODEL_NAME:-qwen38}
MAX_MODEL_LEN=${MAX_MODEL_LEN:-262144}    # the server's limit (the model's native context)
COMPACT_WINDOW=${COMPACT_WINDOW:-131072}  # what Claude Code is told; keep it well below MAX_MODEL_LEN
PREFIX_CACHE=${PREFIX_CACHE:-on}
REJUDGE=${REJUDGE:-}
TP=${TP:-2}
PORT=${PORT:-$((8000 + ${SLURM_JOB_ID:-0} % 1000))}   # per job: two jobs can land on one node
THINKING=${THINKING:-on}
JUDGE=${JUDGE:-on}
MODE_TAG=""
[ "$MODE" != curate ] && MODE_TAG=_$MODE
[ "$GIVEN_COHORT" = on ] && MODE_TAG=$MODE_TAG-given
RUN_NAME=${RUN_NAME:-$(date +%Y%m%d-%H%M)_${TASK}${MODE_TAG}_${DESC}_${SERVED}_think-${THINKING}_n${REPEATS}_job${SLURM_JOB_ID:-local}}
MEDCUR=("$PY" -I "$ROOT/bin/medcurate")
RUNS=${MEDCUR_RUNS_DIR:-$ROOT/runs}   # a worktree can point this at the main checkout's runs/
LOGDIR=$RUNS/slurm
mkdir -p "$LOGDIR" && chmod 700 "$RUNS"
VLLM_LOG=$LOGDIR/vllm-${SLURM_JOB_ID:-local}.log

echo "[$(date +%T)] node $(hostname), job ${SLURM_JOB_ID:-}, run $RUN_NAME, model $MODEL_ID, task $TASK/$DESC, mode $MODE"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
"${MEDCUR[@]}" lint --task "$TASK"

# 1. vLLM: the llm_endpoint scaffold's conda environment and weights cache, serving/serve_vllm.sh; loopback only, offline.
# vLLM binds with SO_REUSEPORT, so a second server on a port already in use starts without error and the kernel
# splits requests between both (two jobs on one node did this on 2026-11-09): refuse a port that already answers.
if curl -s -o /dev/null --max-time 5 "http://127.0.0.1:$PORT/"; then
  echo "port $PORT already answers on $(hostname); set PORT to a free one"; exit 1
fi
EXTRA="--enable-auto-tool-choice --tool-call-parser qwen3_coder"
[ "$THINKING" = off ] && EXTRA="$EXTRA --default-chat-template-kwargs {\"enable_thinking\":false}"
[ "$PREFIX_CACHE" = on ] && EXTRA="$EXTRA --enable-prefix-caching"
(
  export HOME=$LLM/.home XDG_CACHE_HOME=$LLM/.cache CONDA_PKGS_DIRS=$LLM/.conda_pkgs
  source "$LLM/.miniconda-local/etc/profile.d/conda.sh"
  conda activate llm-endpoint
  export LLM_ENDPOINT_CACHE=$LLM/.home/.cache/llm_endpoint HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1
  export MODEL_ID SERVED_MODEL_NAME=$SERVED HOST=127.0.0.1 PORT MAX_MODEL_LEN TENSOR_PARALLEL_SIZE=$TP
  export EXTRA_VLLM_ARGS="$EXTRA"
  exec "$ROOT/serving/serve_vllm.sh"
) > "$VLLM_LOG" 2>&1 &
VLLM_PID=$!
trap 'kill $VLLM_PID 2>/dev/null || true; wait $VLLM_PID 2>/dev/null || true' EXIT

# 2. wait until the server answers (up to 30 min: weight loading + compilation)
for _ in $(seq 1 180); do
  curl -sf "http://127.0.0.1:$PORT/v1/models" >/dev/null && break
  kill -0 $VLLM_PID 2>/dev/null || { echo "vLLM exited during startup:"; tail -40 "$VLLM_LOG"; exit 1; }
  sleep 10
done
curl -sf "http://127.0.0.1:$PORT/v1/models" >/dev/null || { echo "vLLM not ready after 30 min"; tail -40 "$VLLM_LOG"; exit 1; }
echo "[$(date +%T)] vLLM ready"

# 3. tool-calling smoke test on the Anthropic endpoint Claude Code uses
"$PY" -I - "$PORT" "$SERVED" <<'EOF'
import json, sys, urllib.request
body = {"model": sys.argv[2], "max_tokens": 2048,
        "messages": [{"role": "user", "content": "Use the add tool to add 2 and 3."}],
        "tools": [{"name": "add", "description": "Add two integers.",
                   "input_schema": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                                    "required": ["a", "b"]}}]}
req = urllib.request.Request(f"http://127.0.0.1:{sys.argv[1]}/v1/messages", data=json.dumps(body).encode(),
                             headers={"content-type": "application/json"})
r = json.load(urllib.request.urlopen(req, timeout=300))
calls = [(b.get("name"), b.get("input")) for b in r.get("content", []) if b.get("type") == "tool_use"]
print("smoke test (/v1/messages) tool_use:", calls, "| stop:", r.get("stop_reason"), "| usage:", r.get("usage"))
sys.exit(0 if calls else 1)
EOF

# 4a. REJUDGE: no episodes, only the LLM-judge M1 mapping and the score of existing runs
if [ -n "$REJUDGE" ]; then
  for run in $REJUDGE; do
    "${MEDCUR[@]}" judge "$run" --base-url "http://127.0.0.1:$PORT/v1" --model "$SERVED" --force
    "${MEDCUR[@]}" score "$run"
  done
  grep -E "Prefix cache hit rate" "$VLLM_LOG" | tail -1 || true
  echo "[$(date +%T)] done: rejudged $REJUDGE"
  exit 0
fi

# 4b. episodes, contract check, LLM-judge M1 mapping (same model; see docs/scoring.md), score
GIVEN_FLAG=""
[ "$GIVEN_COHORT" = on ] && GIVEN_FLAG=--given-cohort
"${MEDCUR[@]}" run --task "$TASK" --description "$DESC" --mode "$MODE" $GIVEN_FLAG --llm "127.0.0.1:$PORT" --model "$SERVED" \
  --name "$RUN_NAME" --repeats "$REPEATS" --parallel "$PARALLEL" --context-window "$COMPACT_WINDOW" \
  ${MAX_TURNS:+--max-turns "$MAX_TURNS"} ${EP_TIMEOUT:+--timeout "$EP_TIMEOUT"}
printf '{"max_model_len": %s, "compact_window": %s, "prefix_caching": "%s", "thinking": "%s", "model_id": "%s"}\n' \
  "$MAX_MODEL_LEN" "$COMPACT_WINDOW" "$PREFIX_CACHE" "$THINKING" "$MODEL_ID" > "$RUNS/$RUN_NAME/server.json"
"${MEDCUR[@]}" check "$RUN_NAME"
if [ "$JUDGE" = on ] && [ "$MODE" != extract ]; then
  "${MEDCUR[@]}" judge "$RUN_NAME" --base-url "http://127.0.0.1:$PORT/v1" --model "$SERVED" --force
fi
"${MEDCUR[@]}" score "$RUN_NAME"
echo "[$(date +%T)] done: $RUNS/$RUN_NAME"
