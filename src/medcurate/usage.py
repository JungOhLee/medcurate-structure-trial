"""Model server usage: vLLM's cumulative counters (/metrics: prompt and generated tokens, prefix cache, requests) read
before and after a stage or an episode, so token use is counted the same way for every harness. With the wall time
and the cell's GPUs this gives GPU-hours."""

from __future__ import annotations

import re
import urllib.request

COUNTERS = {"vllm:prompt_tokens_total": "prompt_tokens", "vllm:generation_tokens_total": "generated_tokens",
            "vllm:prefix_cache_queries_total": "prefix_cache_queries", "vllm:prefix_cache_hits_total": "prefix_cache_hits",
            "vllm:request_success_total": "requests"}
SUMMED = ("seconds", "gpu_hours", *COUNTERS.values())
_METRIC = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(\{[^}]*\})?\s+([0-9.eE+-]+)$")


def parse_counters(text: str) -> dict[str, float]:
    """The COUNTERS in a Prometheus text page, each summed over its label sets."""
    out: dict[str, float] = {}
    for line in text.splitlines():
        m = _METRIC.match(line.strip())
        if m and m.group(1) in COUNTERS:
            key = COUNTERS[m.group(1)]
            out[key] = out.get(key, 0.0) + float(m.group(3))
    return out


def server_counters(llm: str) -> dict[str, float] | None:
    """The model server's cumulative counters, or None if it has no /metrics."""
    try:
        with urllib.request.urlopen(f"http://{llm}/metrics", timeout=10) as r:
            return parse_counters(r.read().decode()) or None
    except (OSError, ValueError):
        return None


def gpus(model: dict) -> tuple[str, int]:
    kind, _, n = model.get("gres", "nvidia_h100_80gb_hbm3:2").rpartition(":")
    return kind, int(n)


def stage_usage(before: dict | None, after: dict | None, seconds: float, model: dict, n_episodes: int) -> dict:
    kind, n = gpus(model)
    u = {"seconds": round(seconds, 1), "gpu": kind, "n_gpus": n, "gpu_hours": round(n * seconds / 3600, 3),
         "n_episodes": n_episodes}
    if before and after:
        u |= {k: int(after.get(k, 0) - before.get(k, 0)) for k in COUNTERS.values() if k in after}
    return u
