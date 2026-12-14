"""Common trace events across harnesses, read from each harness's own trace, and per-episode failure signals.

Each episode's trace (Claude Code stream-json, Codex --json, OpenCode --format json) becomes a list of events of the
kinds below, written to <episode>/events.jsonl. The signals computed from them (and the episode's result.json) are
counts only, so failures.md can be shared; events.jsonl and the export for trace analysis contain patient data.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

KINDS = ("model_call", "reasoning", "text", "tool_call", "tool_result", "compaction", "subagent", "error", "final")
OVERFLOW = re.compile(r"context length|context window|prompt is too long|maximum context|too many tokens", re.I)


@dataclass
class Event:
    kind: str
    tool: str = ""
    text: str = ""          # command, message or tool output
    ok: bool | None = None  # tool results: did the call succeed
    tokens_in: int = 0
    tokens_out: int = 0


def _lines(path: Path):
    if not path.exists():
        return
    for line in path.read_text(errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if isinstance(ev, dict):
            yield ev


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(_text(c.get("text", c.get("content", ""))) if isinstance(c, dict) else str(c)
                         for c in content)
    return "" if content is None else json.dumps(content, ensure_ascii=False)


def claude_code_events(ep: Path) -> list[Event]:
    # One model call per assistant message id. A reply's content blocks come as several assistant lines, and newer
    # Claude Code puts thinking-token heartbeats (system lines) between them, so count ids, not runs of lines.
    out, seen = [], set()
    for ev in _lines(ep / "trajectory.jsonl"):
        t = ev.get("type")
        if t == "assistant":
            msg = ev.get("message") or {}
            if msg.get("id") not in seen:
                seen.add(msg.get("id"))
                u = msg.get("usage") or {}
                out.append(Event("model_call", tokens_in=(u.get("input_tokens") or 0)
                                 + (u.get("cache_read_input_tokens") or 0), tokens_out=u.get("output_tokens") or 0))
            for b in msg.get("content") or []:
                bt = b.get("type")
                if bt == "thinking":
                    out.append(Event("reasoning", text=b.get("thinking", "")))
                elif bt == "text":
                    out.append(Event("text", text=b.get("text", "")))
                elif bt == "tool_use":
                    name, inp = b.get("name", ""), b.get("input") or {}
                    text = inp.get("command") or inp.get("prompt") or json.dumps(inp, ensure_ascii=False)
                    out.append(Event("subagent" if name in ("Agent", "Task") else "tool_call", tool=name, text=text))
        elif t == "user":
            for b in (ev.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    out.append(Event("tool_result", text=_text(b.get("content")), ok=not b.get("is_error")))
        elif t == "system" and ev.get("subtype") == "compact_boundary":
            out.append(Event("compaction"))
        elif t == "result":
            out.append(Event("final", text=ev.get("subtype", ""), ok=not ev.get("is_error")))
    return out


CODEX_COMPACTION_NOTE = "Heads up: Long threads and multiple compactions"


def codex_events(ep: Path) -> list[Event]:
    out, thread = [], None
    for ev in _lines(ep / "trajectory.jsonl"):
        t, item = ev.get("type", ""), ev.get("item") or {}
        thread = thread or ev.get("thread_id")
        it = item.get("type", "")
        if t == "item.completed":
            if it == "reasoning":
                out.append(Event("reasoning", text=item.get("text", "")))
            elif it == "agent_message":
                out.append(Event("text", text=item.get("text", "")))
            elif it == "command_execution":
                out.append(Event("tool_call", tool="exec_command", text=item.get("command", "")))
                out.append(Event("tool_result", text=item.get("aggregated_output", ""),
                                 ok=item.get("exit_code") == 0))
            elif it == "collab_tool_call":     # subagent tools: spawn_agent, wait, send_input, close_agent ...
                tool = item.get("tool", "")
                out.append(Event("subagent" if tool == "spawn_agent" else "tool_call", tool=tool,
                                 text=item.get("prompt") or ""))
            elif "compact" in it:
                out.append(Event("compaction"))
            elif it == "error":
                msg = item.get("message", "")
                if msg.startswith(CODEX_COMPACTION_NOTE):   # Codex's notice after each automatic compaction
                    out.append(Event("compaction"))
                elif "Model metadata for" not in msg:         # benign: no catalog entry for local models
                    out.append(Event("error", text=msg))
            elif it:
                out.append(Event("tool_call", tool=it, text=json.dumps(item, ensure_ascii=False)[:2000]))
        elif t in ("error", "turn.failed"):
            msg = ev.get("message") or (ev.get("error") or {}).get("message", "")
            if "Model metadata for" not in msg:
                out.append(Event("error", text=msg))
        elif t == "turn.completed":
            out.append(Event("final", ok=True))
    log = ep.parents[1] / "bridge_logs" / f"{thread}.jsonl" if thread else None
    calls = [r for r in _lines(log) if "model" in r] if log else []
    return [Event("model_call", tokens_in=(r.get("usage") or {}).get("prompt_tokens") or 0,
                  tokens_out=(r.get("usage") or {}).get("completion_tokens") or 0) for r in calls] + out


def opencode_compactions(ep: Path) -> int:
    """OpenCode's --format json stream has no compaction events; its session store has them as parts."""
    import sqlite3
    db = ep / "home" / ".local" / "share" / "opencode" / "opencode.db"
    if not db.exists():
        return 0
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return sum(1 for (d,) in con.execute("select data from part") if json.loads(d).get("type") == "compaction")
    finally:
        con.close()


def opencode_events(ep: Path) -> list[Event]:
    out = []
    for ev in _lines(ep / "trajectory.jsonl"):
        t, part = ev.get("type", ""), ev.get("part") or {}
        if t == "step_finish":
            tok = part.get("tokens") or {}
            cache = tok.get("cache") or {}
            out.append(Event("model_call", tokens_in=(tok.get("input") or 0) + (cache.get("read") or 0),
                             tokens_out=(tok.get("output") or 0) + (tok.get("reasoning") or 0)))
        elif t == "reasoning":
            out.append(Event("reasoning", text=part.get("text", "")))
        elif t == "text":
            out.append(Event("text", text=part.get("text", "")))
        elif t == "tool_use":
            state, tool = part.get("state") or {}, part.get("tool", "")
            inp = state.get("input") or {}
            out.append(Event("subagent" if tool == "task" else "tool_call", tool=tool,
                             text=inp.get("command") or inp.get("prompt") or json.dumps(inp, ensure_ascii=False)))
            out.append(Event("tool_result", text=_text(state.get("output") or state.get("error")),
                             ok=state.get("status") == "completed" and not (state.get("metadata") or {}).get("exit")))
        elif "compact" in t or part.get("type") == "compaction":
            out.append(Event("compaction"))
        elif t == "error":
            out.append(Event("error", text=json.dumps(ev.get("error") or ev, ensure_ascii=False)[:2000]))
    out += [Event("compaction")] * opencode_compactions(ep)   # position in the episode not known
    if out:
        out.append(Event("final", ok=not any(e.kind == "error" for e in out)))
    return out


PARSERS = {"claude_code": claude_code_events, "codex": codex_events, "opencode": opencode_events}


def harness_of(run_dir: Path) -> str:
    cfg = json.loads((run_dir / "run_config.json").read_text()) if (run_dir / "run_config.json").exists() else {}
    return (cfg.get("harness") or {}).get("name", "claude_code")


def episode_events(run_dir: Path, ep: Path) -> list[Event]:
    events = PARSERS[harness_of(run_dir)](ep)
    with open(ep / "events.jsonl", "w") as f:
        for e in events:
            f.write(json.dumps(asdict(e), ensure_ascii=False) + "\n")
    return events


def signals(events: list[Event], result: dict) -> dict:
    """Failure signals of one episode, counts only."""
    kinds = Counter(e.kind for e in events)
    results = [e for e in events if e.kind == "tool_result"]
    commands = Counter(e.text.strip() for e in events if e.kind == "tool_call" and e.text.strip())
    out_chars = [len(e.text) for e in results]
    errors = [e.text for e in events if e.kind == "error"] + [
        json.dumps(x) for x in result.get("errors") or [] if CODEX_COMPACTION_NOTE not in json.dumps(x)]
    contract = result.get("contract") or {}
    return {
        "status": result.get("status"), "timed_out": bool(result.get("timed_out")),
        "exit_code": result.get("exit_code"), "minutes": round((result.get("seconds") or 0) / 60, 1),
        "model_calls": kinds["model_call"], "tool_calls": kinds["tool_call"], "subagent_calls": kinds["subagent"],
        "tool_errors": sum(1 for e in results if e.ok is False), "compactions": kinds["compaction"],
        "errors": len(errors), "context_overflow": any(OVERFLOW.search(x) for x in errors),
        "repeated_commands": sum(1 for n in commands.values() if n >= 3),
        "tool_output_chars": sum(out_chars), "max_tool_output_chars": max(out_chars, default=0),
        "tokens_in": sum(e.tokens_in for e in events), "tokens_out": sum(e.tokens_out for e in events),
        "ended_with_final": bool(events) and events[-1].kind == "final",
        "missing_outputs": [p.split(":")[0] for p in contract.get("problems", []) if "missing" in p],
        # the agent ended its session by itself (no time limit, exit 0) without the required files
        "premature_stop": (not result.get("timed_out") and result.get("exit_code") == 0
                           and str(result.get("status", "")).startswith("invalid")),
    }


def stage_signals(run_dir: Path) -> dict[str, dict]:
    out = {}
    for ep in sorted(p for p in (run_dir / "episodes").iterdir() if p.is_dir()):
        result = json.loads((ep / "result.json").read_text()) if (ep / "result.json").exists() else {}
        out[ep.name] = signals(episode_events(run_dir, ep), result)
    return out


def http_errors(run_dir: Path) -> int:
    log = run_dir / "proxy.log"
    return sum(1 for line in log.read_text().splitlines() if re.search(r" (4\d\d|5\d\d|upstream-error\S*) ", line)) \
        if log.exists() else 0


COLUMNS = ("status", "minutes", "model_calls", "tool_calls", "tool_errors", "subagent_calls", "compactions",
           "errors", "context_overflow", "repeated_commands", "tool_output_chars", "premature_stop")


def failures_markdown(name: str, stages: dict[str, dict]) -> str:
    lines = [f"# Failure signals: {name}", "", "Counts from the agent traces; no trace content.", ""]
    for sid, st in stages.items():
        lines += [f"## Stage {sid} ({st['harness']}, HTTP errors in the proxy log: {st['http_errors']})", "",
                  "| episode | " + " | ".join(COLUMNS) + " |", "|---" * (len(COLUMNS) + 1) + "|"]
        for ep, s in st["episodes"].items():
            lines.append(f"| {ep} | " + " | ".join(str(s[c]) for c in COLUMNS) + " |")
        lines.append("")
    return "\n".join(lines)


def export_episode(run_dir: Path, ep_id: str, max_chars: int = 4000) -> str:
    """The episode as readable text for trace analysis (by a person or an LLM): every event in order, long texts
    cut in the middle. It contains the agent's view of the data."""
    ep = run_dir / "episodes" / ep_id
    events = episode_events(run_dir, ep)
    result = json.loads((ep / "result.json").read_text()) if (ep / "result.json").exists() else {}
    prompt = (ep / "prompt.md").read_text() if (ep / "prompt.md").exists() else ""

    def cut(s: str) -> str:
        return s if len(s) <= max_chars else f"{s[:max_chars // 2]}\n[... {len(s) - max_chars} chars cut ...]\n" \
                                              f"{s[-max_chars // 2:]}"
    lines = [f"# {run_dir.name} {ep_id} ({harness_of(run_dir)})", "", "## Signals", "",
             "```json", json.dumps(signals(events, result), indent=1), "```", "", "## Prompt", "", cut(prompt), "",
             "## Events", ""]
    for i, e in enumerate(events):
        head = f"### {i} {e.kind}" + (f" {e.tool}" if e.tool else "") + (f" ok={e.ok}" if e.ok is not None else "")
        lines += [head, "", cut(e.text), ""] if e.text else [head, ""]
    return "\n".join(lines)
