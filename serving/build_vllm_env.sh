#!/usr/bin/env bash
# Build the vLLM env `llm-endpoint-vllm024` (vLLM 0.33.0, the env every model config uses) in LLM_ENDPOINT_DIR's
# conda, on the login node (it needs the internet, not a GPU). The resulting package set is
# serving/requirements-vllm033.lock.txt. Run from the repository root: serving/build_vllm_env.sh
set -euo pipefail
[ -f local/paths.env ] && . local/paths.env
LLM=${LLM_ENDPOINT_DIR:?set LLM_ENDPOINT_DIR (local/paths.env)}
export HOME=$LLM/.home XDG_CACHE_HOME=$LLM/.cache CONDA_PKGS_DIRS=$LLM/.conda_pkgs UV_CACHE_DIR=$LLM/.cache/uv
ENV=$LLM/.miniconda-local/envs/llm-endpoint-vllm024
[ -e "$ENV" ] && { echo "env exists: $ENV"; exit 1; }
"$LLM/.miniconda-local/bin/conda" create -y -p "$ENV" --override-channels -c conda-forge python=3.12 pip
"$ENV/bin/python" -m pip install --no-cache-dir uv
"$ENV/bin/uv" pip install --python "$ENV/bin/python" \
  "vllm==0.33.0" "huggingface_hub[cli]" "openai>=1.0.0" "httpx>=0.27.0"
# FlashInfer's prebuilt kernels for Hopper (what `vllm download-kernels` does; that command needs a GPU to start)
FLASHINFER_DISABLE_VERSION_CHECK=1 "$ENV/bin/python" -I -m flashinfer download-kernels --sm sm90a
# GLM-5.2's FP8 GEMM kernels are compiled at startup with nvcc from PATH; the GPU nodes have it in /usr/local/cuda
# but not on PATH (slurm/vllm.sh sets the same).
mkdir -p "$ENV/etc/conda/activate.d" "$ENV/etc/conda/deactivate.d"
cat > "$ENV/etc/conda/activate.d/cuda-toolkit.sh" <<'HOOK'
if [ -x /usr/local/cuda/bin/nvcc ]; then
  export _VLLM024_OLD_PATH="$PATH" _VLLM024_OLD_CUDA_HOME="${CUDA_HOME-__unset__}"
  export CUDA_HOME=/usr/local/cuda PATH="/usr/local/cuda/bin:$PATH"
fi
HOOK
cat > "$ENV/etc/conda/deactivate.d/cuda-toolkit.sh" <<'HOOK'
if [ -n "${_VLLM024_OLD_PATH:-}" ]; then
  export PATH="$_VLLM024_OLD_PATH"
  if [ "$_VLLM024_OLD_CUDA_HOME" = __unset__ ]; then unset CUDA_HOME; else export CUDA_HOME="$_VLLM024_OLD_CUDA_HOME"; fi
  unset _VLLM024_OLD_PATH _VLLM024_OLD_CUDA_HOME
fi
HOOK
"$ENV/bin/python" -I -c "import vllm, torch, transformers, sys; print(sys.version.split()[0], vllm.__version__, torch.__version__, torch.version.cuda, transformers.__version__)"
