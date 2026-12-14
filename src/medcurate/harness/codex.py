from __future__ import annotations

import json
from pathlib import Path

from medcurate.harness.base import LLM_URL, Harness

CODEX_HOME = "/home/agent/.codex"
# Codex features that are off unless a setting turns them on: no cross-run memory, and tools a local model behind
# the bridge cannot serve.
FEATURES_OFF = ("memories", "goals", "apps", "plugins", "image_generation", "browser_use", "computer_use")
DEFAULTS = {"context_window": 262144, "auto_compact_token_limit": None, "reasoning_effort": None,
            "reasoning_summary": None, "max_output_tokens": 32768, "subagents": True,
            "sandbox_mode": "danger-full-access", "tool_output_token_limit": None, "env": {}}


def toml_value(v) -> str:
    return json.dumps(v) if isinstance(v, str) else str(v).lower() if isinstance(v, bool) else str(v)


class Codex(Harness):
    """Codex CLI (`codex exec --json`). It speaks only the Responses API, so the host runs responses_bridge.py.

    sandbox_mode is Codex's own sandbox inside ours: "danger-full-access" (default) leaves isolation to the outer
    sandbox, as for the other harnesses; "workspace-write" adds Codex's. The binary setting is the native binary
    (vendor/<target>/bin/codex of the npm package); its vendor/<target>/ directory is mounted at /opt/codex.
    """
    name = "codex"
    context_file = "AGENTS.md"
    protocol = "responses"
    script = "episode_codex.sh"

    def __init__(self, binary: Path, settings: dict):
        super().__init__(binary, {**DEFAULTS, **settings})

    def mounts(self, ep: Path) -> list[str]:
        return [*super().mounts(ep), "--ro-bind", str(self.binary.parents[1]), "/opt/codex"]

    def config_toml(self, model: str) -> str:
        s = self.settings
        ctx = int(s["context_window"])
        lines = [f"model = {toml_value(model)}", 'model_provider = "vllm"',
                 f"model_context_window = {ctx}",
                 f"model_auto_compact_token_limit = {int(s['auto_compact_token_limit'] or ctx * 0.8)}",
                 'web_search = "disabled"', "check_for_update_on_startup = false", 'approval_policy = "never"']
        for key in ("reasoning_effort", "reasoning_summary"):
            if s[key]:
                lines.append(f"model_{key} = {toml_value(s[key])}")
        if s["tool_output_token_limit"]:
            lines.append(f"tool_output_token_limit = {int(s['tool_output_token_limit'])}")
        lines += ["", "[features]", f"multi_agent = {toml_value(bool(s['subagents']))}",
                  *(f"{f} = false" for f in FEATURES_OFF),
                  "", "[analytics]", "enabled = false",
                  "", "[shell_environment_policy]", 'inherit = "all"',
                  "", "[model_providers.vllm]", 'name = "local vLLM"', f'base_url = "{LLM_URL}/v1"',
                  'wire_api = "responses"', 'env_key = "VLLM_API_KEY"', "stream_idle_timeout_ms = 900000",
                  "request_max_retries = 2", "stream_max_retries = 2", ""]
        return "\n".join(lines)

    def prepare(self, ep: Path, model: str) -> None:
        home = ep / "home" / ".codex"
        home.mkdir(parents=True, exist_ok=True)
        (home / "config.toml").write_text(self.config_toml(model))

    def env(self, model: str) -> dict[str, str]:
        flags = ("--dangerously-bypass-approvals-and-sandbox" if self.settings["sandbox_mode"] == "danger-full-access"
                 else f"-s {self.settings['sandbox_mode']}")
        return {"CODEX_HOME": CODEX_HOME, "VLLM_API_KEY": "dummy", "MEDCUR_CODEX_FLAGS": flags,
                **{k: str(v) for k, v in self.settings["env"].items()}}

    def proxy_env(self, model: str) -> dict[str, str]:
        return {"MEDCUR_MAX_TOKENS": str(self.settings["max_output_tokens"]), "MEDCUR_SERVED_MODEL": model,
                "MEDCUR_REASONING_EFFORT": self.settings["reasoning_effort"] or ""}

    def summarize(self, ep: Path) -> dict:
        return codex_summary(ep / "trajectory.jsonl", ep.parents[1] / "bridge_logs")


def codex_summary(trace: Path, bridge_logs: Path) -> dict:
    """From the `codex exec --json` events and the bridge's log of the same session (thread id): model calls (as
    num_turns, comparable with Claude Code's), shell commands, token usage, errors and the models called."""
    thread, n_cmd, n_spawn, usage, errors, completed = None, 0, 0, {}, [], False
    if trace.exists():
        for line in trace.read_text(errors="replace").splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            t, item = ev.get("type", ""), ev.get("item") or {}
            thread = thread or ev.get("thread_id")
            if t == "item.completed" and item.get("type") == "command_execution":
                n_cmd += 1
            if t == "item.completed" and item.get("type") == "collab_tool_call" and item.get("tool") == "spawn_agent":
                n_spawn += 1
            if t == "turn.completed":
                completed = True
                for k, v in (ev.get("usage") or {}).items():
                    if isinstance(v, (int, float)):
                        usage[k] = usage.get(k, 0) + v
            if t in ("error", "turn.failed") or (t == "item.completed" and item.get("type") == "error"):
                if "Model metadata for" not in json.dumps(ev) and "multiple compactions" not in json.dumps(ev):
                    errors.append(ev)
    calls, models = 0, set()
    log = bridge_logs / f"{thread}.jsonl" if thread else None
    if log and log.exists():
        for line in log.read_text(errors="replace").splitlines():
            rec = json.loads(line)
            if "model" in rec:
                calls += 1
                models.add(rec["model"])
    return {"num_turns": calls if thread else None, "result_subtype": "success" if completed else None,
            "is_error": bool(errors), "usage": usage or None, "n_commands": n_cmd, "thread_id": thread,
            "models_used": sorted(models), "model_usage": None,
            "subagents": {"spawn_agent": n_spawn} if n_spawn else None, "errors": errors[:5]}
