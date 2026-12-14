# Sourced by slurm/run_workflow.sbatch: serve one model with vLLM on this node (127.0.0.1:$PORT, offline), wait for
# it, and smoke-test tool calls. Needs ROOT LLM_ENDPOINT_DIR PY PORT VLLM_LOG MODEL_ID REVISION SERVED_MODEL_NAME
# MAX_MODEL_LEN TP THINKING PREFIX_CACHE TOOL_CALL_PARSER REASONING_PARSER VLLM_CONDA_ENV EXTRA_MODEL_ARGS
# (medcurate model-env). Thinking is passed explicitly both ways, since chat templates differ in their default.
# vLLM binds with SO_REUSEPORT: a second server on a port in use starts without error and the kernel splits the
# requests between both, so a port that already answers is refused.

vllm_start() {
  if curl -s -o /dev/null --max-time 5 "http://127.0.0.1:$PORT/"; then
    echo "port $PORT already answers on $(hostname); set PORT to a free one"
    exit 1
  fi
  local extra=""
  [ -n "${TOOL_CALL_PARSER:-}" ] && extra="--enable-auto-tool-choice --tool-call-parser $TOOL_CALL_PARSER"
  if [ "${THINKING:-on}" = off ]; then
    extra="$extra --default-chat-template-kwargs {\"enable_thinking\":false}"
  else
    extra="$extra --default-chat-template-kwargs {\"enable_thinking\":true}"
  fi
  [ "${PREFIX_CACHE:-on}" = on ] && extra="$extra --enable-prefix-caching"
  [ -n "${EXTRA_MODEL_ARGS:-}" ] && extra="$extra $EXTRA_MODEL_ARGS"
  # offline, so the pinned snapshot must be named (a download by revision writes no refs/main)
  [ -n "${REVISION:-}" ] && extra="$extra --revision $REVISION --tokenizer-revision $REVISION"
  (
    export HOME=$LLM_ENDPOINT_DIR/.home XDG_CACHE_HOME=$LLM_ENDPOINT_DIR/.cache CONDA_PKGS_DIRS=$LLM_ENDPOINT_DIR/.conda_pkgs
    # shellcheck source=/dev/null
    source "$LLM_ENDPOINT_DIR/.miniconda-local/etc/profile.d/conda.sh"
    conda activate "${VLLM_CONDA_ENV:-llm-endpoint}"
    export LLM_ENDPOINT_CACHE=$LLM_ENDPOINT_DIR/.home/.cache/llm_endpoint HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1
    # FlashInfer's SM90 FP8 block-scale GEMM (GLM-5.2) JIT-compiles kernels with nvcc from PATH
    [ -x /usr/local/cuda/bin/nvcc ] && export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH
    export MODEL_ID SERVED_MODEL_NAME HOST=127.0.0.1 PORT MAX_MODEL_LEN TENSOR_PARALLEL_SIZE=$TP REASONING_PARSER
    export EXTRA_VLLM_ARGS="$extra"
    exec "$ROOT/serving/serve_vllm.sh"
  ) > "$VLLM_LOG" 2>&1 &
  VLLM_PID=$!
  trap 'kill $VLLM_PID 2>/dev/null || true; wait $VLLM_PID 2>/dev/null || true' EXIT
}

vllm_wait() {
  for _ in $(seq 1 $(( ${VLLM_WAIT_MIN:-45} * 6 ))); do
    curl -sf "http://127.0.0.1:$PORT/v1/models" >/dev/null && break
    if ! kill -0 "$VLLM_PID" 2>/dev/null; then
      echo "vLLM exited during startup:"; tail -40 "$VLLM_LOG"
      [ "${1:-}" = --return ] && return 1
      exit 1
    fi
    sleep 10
  done
  curl -sf "http://127.0.0.1:$PORT/v1/models" >/dev/null || { echo "vLLM not ready after ${VLLM_WAIT_MIN:-45} min"; tail -40 "$VLLM_LOG"; exit 1; }
  echo "[$(date +%T)] vLLM ready on port $PORT"
}

# Start and wait; if the server dies during startup, start it once more. On 2026-12-01 a Gemma 4 server lost its
# worker semaphore (FileNotFoundError in SemLock._rebuild) 8 s after another job started on the same node.
vllm_up() {
  vllm_start
  vllm_wait --return && return 0
  mv "$VLLM_LOG" "$VLLM_LOG.failed-start"
  echo "[$(date +%T)] vLLM start failed (log kept as $VLLM_LOG.failed-start); retrying once"
  vllm_start
  vllm_wait
}

vllm_smoke() {
  "$PY" -I - "$PORT" "$SERVED_MODEL_NAME" <<'PYEOF'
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
PYEOF
}
