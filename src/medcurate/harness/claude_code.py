from __future__ import annotations

import json
from pathlib import Path

from medcurate.harness.base import LLM_URL, Harness

# Every setting Claude Code (2.1.296) uses to pick a model: the main loop, the model aliases a subagent may ask for
# (the Agent tool's `model` accepts sonnet, opus, haiku and fable), the subagent default, background helpers. All
# point at the served model, so subagents never ask the server for a model it does not serve. Checked by sending
# Claude Code a scripted subagent fan-out (tests/test_sandbox_e2e.py, rerun after upgrading Claude Code); without
# the FABLE entry, `model: "fable"` requested claude-fable-5-1.
MODEL_VARS = ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
              "ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_DEFAULT_FABLE_MODEL", "ANTHROPIC_SMALL_FAST_MODEL",
              "CLAUDE_CODE_SUBAGENT_MODEL", "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", "CLAUDE_CODE_BG_CLASSIFIER_MODEL",
              "CLAUDE_CODE_AUTO_MODE_MODEL")

DEFAULTS = {"max_turns": 1000, "max_output_tokens": 32768, "context_window": None,
            "disallowed_tools": "WebFetch,WebSearch", "subagents": True, "env": {}}
SUBAGENT_TOOLS = ("Agent", "Workflow", "SendMessage", "ListAgents")   # removed when subagents is off


class ClaudeCode(Harness):
    name = "claude_code"
    context_file = "CLAUDE.md"
    protocol = "anthropic"
    script = "episode.sh"

    def __init__(self, binary: Path, settings: dict):
        super().__init__(binary, {**DEFAULTS, **settings})

    def mounts(self, ep: Path) -> list[str]:
        return [*super().mounts(ep), "--ro-bind", str(self.binary), "/opt/claude/claude"]

    def env(self, model: str) -> dict[str, str]:
        s = self.settings
        env = {"ANTHROPIC_BASE_URL": LLM_URL, "ANTHROPIC_AUTH_TOKEN": "dummy",
               **{var: model for var in MODEL_VARS},
               "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1",
               "CLAUDE_CODE_NO_MODEL_FALLBACK": "1",
               "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(s["max_output_tokens"]),
               "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_TELEMETRY": "1", "DISABLE_AUTOUPDATER": "1",
               "MEDCUR_MAX_TURNS": str(s["max_turns"]),
               "MEDCUR_DISALLOWED_TOOLS": ",".join([s["disallowed_tools"], *([] if s["subagents"] else SUBAGENT_TOOLS)])}
        if s["context_window"]:
            env["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] = str(s["context_window"])
        return {**env, **{k: str(v) for k, v in s["env"].items()}}

    def summarize(self, ep: Path) -> dict:
        return result_summary(ep / "trajectory.jsonl")


def result_summary(trajectory: Path) -> dict:
    """Turns, tokens and models of an episode from Claude Code's `result` events.

    There is one result per time the main loop goes idle: the first for the prompt, then one for each background
    task (subagent) notification that wakes it again. Turns and token usage add up over all of them; modelUsage in
    the last one covers the whole session including subagents, so it shows every model that was called.
    """
    events = []
    if trajectory.exists():
        with open(trajectory, errors="replace") as f:
            for line in f:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict) and event.get("type") == "result":
                    events.append(event)
    if not events:
        return {"num_turns": None, "result_subtype": None, "is_error": None, "usage": None, "n_result_events": 0,
                "models_used": [], "model_usage": None, "subagents": None}
    usage: dict[str, float] = {}
    for e in events:
        for k, v in (e.get("usage") or {}).items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                usage[k] = usage.get(k, 0) + v
    last = events[-1]
    model_usage = last.get("modelUsage") or {}
    return {"num_turns": sum(e.get("num_turns") or 0 for e in events), "result_subtype": last.get("subtype"),
            "is_error": any(bool(e.get("is_error")) for e in events), "usage": usage,
            "n_result_events": len(events), "models_used": sorted(model_usage),
            "model_usage": {m: {k: u.get(k) for k in ("inputTokens", "outputTokens")} for m, u in model_usage.items()},
            "subagents": (last.get("subagent_stats") or {}).get("by_type")}
