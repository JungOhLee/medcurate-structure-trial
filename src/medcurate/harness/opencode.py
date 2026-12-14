from __future__ import annotations

import json
from pathlib import Path

from medcurate.harness.base import LLM_URL, Harness

CONFIG = "/home/agent/.config/opencode/opencode.json"
DEFAULTS = {"context_window": 262144, "max_output_tokens": 32768, "compaction": True, "prune": True, "subagents": True,
            "agent": "build", "env": {}}
# No updates, model catalog downloads, LSP downloads, plugins, shared sessions, or Claude Code compatibility
# (it would read CLAUDE.md and ~/.claude); no project config from the workspace.
FIXED_ENV = {"OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1",
             "OPENCODE_DISABLE_LSP_DOWNLOAD": "1", "OPENCODE_DISABLE_DEFAULT_PLUGINS": "1",
             "OPENCODE_DISABLE_CLAUDE_CODE": "1", "OPENCODE_DISABLE_EXTERNAL_SKILLS": "1",
             "OPENCODE_DISABLE_PROJECT_CONFIG": "1", "OPENCODE_PURE": "1"}


class OpenCode(Harness):
    """OpenCode (`opencode run --format json`), talking Chat Completions to vLLM through llm_proxy.py."""
    name = "opencode"
    context_file = "AGENTS.md"
    protocol = "chat"
    script = "episode_opencode.sh"

    def __init__(self, binary: Path, settings: dict):
        super().__init__(binary, {**DEFAULTS, **settings})

    def mounts(self, ep: Path) -> list[str]:
        return [*super().mounts(ep), "--ro-bind", str(self.binary), "/opt/opencode/opencode"]

    def config(self) -> dict:
        return {**super().config(), "fixed_env": FIXED_ENV}

    def opencode_json(self, model: str) -> dict:
        s = self.settings
        return {"$schema": "https://opencode.ai/config.json", "model": f"vllm/{model}", "small_model": f"vllm/{model}",
                "share": "disabled", "autoupdate": False, "enabled_providers": ["vllm"],
                "provider": {"vllm": {"npm": "@ai-sdk/openai-compatible", "name": "local vLLM",
                                      "options": {"baseURL": f"{LLM_URL}/v1", "apiKey": "dummy"},
                                      "models": {model: {"name": model, "tool_call": True, "reasoning": True,
                                                         "limit": {"context": int(s["context_window"]),
                                                                   "output": int(s["max_output_tokens"])}}}}},
                "instructions": [f"/workspace/{self.context_file}"],
                "compaction": {"auto": bool(s["compaction"]), "prune": bool(s["prune"])},
                "permission": {"webfetch": "deny", "websearch": "deny"},
                **({} if s["subagents"] else {"tools": {"task": False}})}

    def prepare(self, ep: Path, model: str) -> None:
        path = ep / "home" / Path(CONFIG).relative_to("/home/agent")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.opencode_json(model), indent=1) + "\n")

    def env(self, model: str) -> dict[str, str]:
        return {**FIXED_ENV, "OPENCODE_CONFIG": CONFIG, "MEDCUR_OPENCODE_MODEL": f"vllm/{model}",
                "MEDCUR_OPENCODE_AGENT": self.settings["agent"],
                # OpenCode caps a reply at 32,000 tokens whatever limit.output says, unless this is set
                "OPENCODE_EXPERIMENTAL_OUTPUT_TOKEN_MAX": str(self.settings["max_output_tokens"]),
                **{k: str(v) for k, v in self.settings["env"].items()}}

    def summarize(self, ep: Path) -> dict:
        out = opencode_summary(ep / "trajectory.jsonl")
        return {**out, **session_store(ep / "home" / ".local" / "share" / "opencode" / "opencode.db")}


def session_store(db: Path) -> dict:
    """Models called and subagent sessions, from OpenCode's own session database in the episode's HOME."""
    import sqlite3
    if not db.exists():
        return {}
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        models = set()
        for (data,) in con.execute("select data from message"):
            m = json.loads(data)
            model = m.get("modelID") or (m.get("model") or {}).get("modelID")
            if model:
                models.add(model)
        subagents: dict[str, int] = {}
        for (agent,) in con.execute("select agent from session where parent_id is not null"):
            subagents[agent or "unknown"] = subagents.get(agent or "unknown", 0) + 1
    finally:
        con.close()
    return {"models_used": sorted(models), "subagents": subagents or None}


def opencode_summary(trace: Path) -> dict:
    """From `opencode run --format json` events: model calls (steps), tool calls, token usage, models, errors."""
    steps, tools, usage, models, errors, session = 0, 0, {}, set(), [], None
    if trace.exists():
        for line in trace.read_text(errors="replace").splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if not isinstance(ev, dict):
                continue
            session = session or ev.get("sessionID")
            part = ev.get("part") or {}
            t = ev.get("type", "")
            if t == "step_finish" or part.get("type") == "step-finish":
                steps += 1
                tokens = part.get("tokens") or {}
                for k, v in tokens.items():
                    if isinstance(v, (int, float)):
                        usage[k] = usage.get(k, 0) + v
                    elif isinstance(v, dict):
                        for k2, v2 in v.items():
                            if isinstance(v2, (int, float)):
                                usage[f"{k}_{k2}"] = usage.get(f"{k}_{k2}", 0) + v2
            if t == "tool_use" or part.get("type") == "tool":
                tools += 1
            for key in ("modelID", "model"):
                m = part.get(key) or ev.get(key)
                if isinstance(m, str):
                    models.add(m.split("/")[-1])
            if t == "error" or ev.get("error"):
                errors.append(ev)
    return {"num_turns": steps if trace.exists() else None, "result_subtype": "success" if steps and not errors
            else None, "is_error": bool(errors), "usage": usage or None, "n_commands": tools, "session_id": session,
            "models_used": sorted(models), "model_usage": None, "subagents": None, "errors": errors[:5]}
