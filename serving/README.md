# Model server

`slurm/run.sbatch` and `slurm/run_workflow.sbatch` (through `slurm/vllm.sh`) start vLLM on the GPU node with `serve_vllm.sh`, bound to 127.0.0.1, offline
(`HF_HUB_OFFLINE=1`). The vLLM environment and the weights cache come from `LLM_ENDPOINT_DIR` (`local/paths.env`),
an `llm_endpoint` scaffold outside this repository. Each model config names its conda env (`vllm_env`).

## The vLLM env of the workflow experiments (from 2026-11-30)

All three models (Qwen3.8-27B, Gemma 4 31B, GLM-5.2) are served from one env, `llm-endpoint-vllm024` (named for
"vLLM >= 0.24", which GLM-5.2 needs; it holds vLLM 0.33.0), so they are compared on the same vLLM version.
`serving/build_vllm_env.sh` builds it on the login node; `requirements-vllm033.lock.txt` is its exact package set.

| | |
|---|---|
| vLLM | 0.33.0 (released 2026-11-02), torch 2.14.0+cu130, transformers 5.20.2, Python 3.12, flashinfer 0.7.2.post1 with its prebuilt Hopper (sm90a) kernels |
| GPU nodes | driver 580.126.09 (CUDA 13.0), Ubuntu 24.04; `/usr/local/cuda` 13.0 is there but not on PATH (the login node's driver is CUDA 12.6, so this env cannot use a GPU there) |
| serve test (2026-11-30) | every model: tool calls on `/v1/messages` and `/v1/chat/completions`, reasoning returned apart from the answer, a repeated 20k-token prompt hits the prefix cache (96 %, 99.9 %, 99.7 %) |
| start | 9-12 min per server (imports from NFS, compilation), about 3x the old env; GLM-5.2 from cold NFS about 20-25 min, so `vllm_wait` allows 45 min (`VLLM_WAIT_MIN`) |
| decode | 3 requests at once: Qwen3.8 about 250, Gemma 4 about 215, GLM-5.2 about 235 tok/s |

## What the earlier (reported) runs used

| | |
|---|---|
| model | `Qwen/Qwen3.8-27B`, revision `1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0` (hybrid: 48 GDN linear-attention + 16 full-attention layers) |
| vLLM | 0.19.0 (torch 2.10.0+cu126, transformers 4.57.6, Python 3.11); `requirements.txt` |
| hardware | 2 x H100 80GB, tensor parallel 2 (1-GPU jobs go to the RTX PRO 6000 pool, where this build does not run) |
| flags | `--max-model-len 262144 --gpu-memory-utilization 0.85 --reasoning-parser qwen3 --enable-auto-tool-choice --tool-call-parser qwen3_coder --enable-prefix-caching` |
| thinking | on (`THINKING=off` adds `--default-chat-template-kwargs {"enable_thinking": false}`) |

Claude Code talks to vLLM's Anthropic endpoint (`/v1/messages`) through `src/medcurate/llm_proxy.py`; the LLM
judge uses the OpenAI endpoint (`/v1/chat/completions`) of the same server.

## Models and revisions

Each model in `configs/model/` names its Hugging Face revision; `slurm/vllm.sh` serves exactly that snapshot
(`--revision`), offline. Download a new model on the login node into the same cache first, e.g.

```bash
HF_HOME=$LLM_ENDPOINT_DIR/.home/.cache/llm_endpoint/huggingface \
  $LLM_ENDPOINT_DIR/.miniconda-local/envs/llm-endpoint/bin/hf download google/gemma-4-31B-it --revision <sha>
```

## Things that went wrong before

- Without `--enable-prefix-caching` (off by default for hybrid models in vLLM 0.19, experimental when on) the
  server re-prefilled the whole conversation on every turn. With it, the hit rate is 92-96 %.
- A 128k server failed requests (HTTP 500) when Claude Code overshot its compaction threshold on Korean tool
  output; the server then allowed 256k while Claude Code was told 128k (`COMPACT_WINDOW`). Since 2026-12-01 every
  model is served at 256k (GLM-5.2 too, raised from its recipe's 128k) and every harness is told 256k: in the 11-30
  runs no request went past the context its harness was told. GLM-5.2's KV cache (about 445k tokens on 8 x H200)
  holds 1.7 requests of full length; when three repeats are all that long at once, vLLM preempts one (slower, not
  an error). Gemma 4's (about 485k) likewise.
- A Gemma 4 server died at start (2026-12-01, job 236345, alphagpu04): a worker could not reopen its semaphore
  (`FileNotFoundError` in `SemLock._rebuild`) 8 s after another of our jobs started on the same node. The cell and
  judge scripts now start the server once more when it dies during startup (`vllm_up` in `slurm/vllm.sh`; the failed
  log is kept as `vllm-<job>.log.failed-start`).
- vLLM binds with `SO_REUSEPORT`: a second server on the same port starts without error and the kernel splits
  requests between the two. `run.sbatch` uses port 8000 + job ID mod 1000 and refuses a port that already answers.
- Offline serving without a revision looks up `refs/main`, which a download by revision does not write: the
  Gemma 4 job failed at start until the revision was passed.
- Gemma 4 31B does not start in the llm-endpoint env: vLLM 0.19.0 has the model and its parsers, but transformers
  4.57.6 does not know model type `gemma4` (it needs >= 5.5). Hence the vLLM 0.33.0 env above, also for GLM-5.2
  (vLLM >= 0.24).
- GLM-5.2 crashed at start in the new env (`nvcc: not found`, then a TensorRT-LLM `cubin` assertion): its FP8 GEMM
  kernels are compiled at startup with nvcc from PATH. `slurm/vllm.sh` and the env's activation hook put
  `/usr/local/cuda/bin` on PATH; the compiled kernels are cached under `$LLM_ENDPOINT_DIR/.home/.tensorrt_llm/`.
- Without FlashInfer's prebuilt kernels vLLM 0.33 compiles them at every start (`python -m flashinfer
  download-kernels --sm sm90a`, in the build script).
- vLLM 0.33 merges mid-conversation system messages into the first system prompt (which would break prefix
  caching); `llm_proxy.py` already turns them into user turns before they reach vLLM.
- vLLM 0.33 passes the Anthropic `output_config.effort` to the chat template as `reasoning_effort`; vLLM 0.19
  ignored it. Claude Code sends "high": Qwen3.8's template accepts only xhigh (default), medium and low, so every
  request failed with HTTP 400 (2026-11-30); GLM-5.2's template turns "high" into "Reasoning Effort: High" and
  anything else into Max; Gemma 4's ignores it. Codex and OpenCode send no effort. `llm_proxy.py` now drops it, so
  each model runs at its template default under every harness.
- A node can be hardware-throttled (power brake). Check early in a run:
  `srun --jobid=JOB --overlap nvidia-smi --query-gpu=power.draw,clocks_throttle_reasons.active --format=csv`
  (`0x88` = throttled); a healthy node decodes about 130-190 tok/s with 3 episodes (`Avg generation throughput`
  in the vLLM log). Resubmit with `--exclude=<node>` if needed.
- A tensor-parallel server can fail at start with `NCCL error: unhandled cuda error` and "P2P is disabled between
  NVLINK connected GPUs" in the vLLM log: a hardware fault of that node's GPU pair (alphagpu01, 2026-11-30), not of
  the env. Resubmit with `--exclude=<node>`; do not set `NCCL_IGNORE_DISABLED_P2P`.
