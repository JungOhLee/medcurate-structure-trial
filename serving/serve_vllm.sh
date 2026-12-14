#!/usr/bin/env bash
# Serve one model with vLLM's OpenAI- and Anthropic-compatible API. slurm/run.sbatch runs this inside the vLLM
# environment (LLM_ENDPOINT_DIR) and sets every variable below; the defaults are the settings of the reported runs.
# Copied from the llm_endpoint scaffold's scripts/serve_vllm_qwen36.sh (2026-11-13); only the defaults differ.
set -euo pipefail

MODEL_ID="${MODEL_ID:-Qwen/Qwen3.8-27B}"
SERVED_MODEL_NAME="${SERVED_MODEL_NAME:-qwen38}"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
TENSOR_PARALLEL_SIZE="${TENSOR_PARALLEL_SIZE:-2}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-262144}"
GPU_MEMORY_UTILIZATION="${GPU_MEMORY_UTILIZATION:-0.85}"
DTYPE="${DTYPE:-auto}"
LLM_ENDPOINT_CACHE="${LLM_ENDPOINT_CACHE:-$HOME/.cache/llm_endpoint}"
EXTRA_VLLM_ARGS="${EXTRA_VLLM_ARGS:-}"
REASONING_PARSER="${REASONING_PARSER-qwen3}"   # empty: none

export HF_HOME="${HF_HOME:-$LLM_ENDPOINT_CACHE/huggingface}"
export HUGGINGFACE_HUB_CACHE="${HUGGINGFACE_HUB_CACHE:-$HF_HOME/hub}"
export VLLM_CACHE_ROOT="${VLLM_CACHE_ROOT:-$LLM_ENDPOINT_CACHE/vllm}"
export VLLM_WORKER_MULTIPROC_METHOD="${VLLM_WORKER_MULTIPROC_METHOD:-spawn}"

mkdir -p "$HF_HOME" "$HUGGINGFACE_HUB_CACHE" "$VLLM_CACHE_ROOT"

echo "Starting vLLM endpoint"
echo "  model: $MODEL_ID"
echo "  served name: $SERVED_MODEL_NAME"
echo "  bind: $HOST:$PORT"
echo "  tensor parallel: $TENSOR_PARALLEL_SIZE"
echo "  max model len: $MAX_MODEL_LEN"
echo "  cache: $LLM_ENDPOINT_CACHE"
echo "  node: ${SLURMD_NODENAME:-$(hostname)}"

# EXTRA_VLLM_ARGS is split on spaces on purpose (several flags in one variable).
# shellcheck disable=SC2086
exec vllm serve "$MODEL_ID" \
  --host "$HOST" \
  --port "$PORT" \
  --served-model-name "$SERVED_MODEL_NAME" \
  --tensor-parallel-size "$TENSOR_PARALLEL_SIZE" \
  --max-model-len "$MAX_MODEL_LEN" \
  --gpu-memory-utilization "$GPU_MEMORY_UTILIZATION" \
  --dtype "$DTYPE" \
  ${REASONING_PARSER:+--reasoning-parser "$REASONING_PARSER"} \
  $EXTRA_VLLM_ARGS
