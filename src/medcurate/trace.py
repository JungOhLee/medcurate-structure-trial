"""Read an episode's agent trace: each step (thinking, text, tool call with its full input, tool result) in order.
Works on running episodes too, since the trajectory is written as it happens. Subagents (Claude Code's Agent
tool) are shown after the main agent, from the transcripts Claude Code keeps in the episode's HOME.

The trace contains patient data the agent read. Use it only where the data may be seen; never paste it into
shared documents.
"""

from __future__ import annotations

import json
import sys
import textwrap
from pathlib import Path


def short(text, limit: int, full: bool, max_lines: int = 25) -> str:
    text = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False)
    lines = text.splitlines()
    if full or (len(text) <= limit and len(lines) <= max_lines):
        return text
    cut = "\n".join(lines[:max_lines])[:limit]
    return cut + f"\n... [{len(text) - len(cut)} more characters; --full shows all]"


def indent(text: str, prefix: str = "    ") -> str:
    return textwrap.indent(text, prefix)


def list_episodes(run_dir: Path) -> None:
    print(f"{'episode':10s} {'status':28s} {'turns':>5s} {'min':>5s}")
    for ep in sorted((run_dir / "episodes").iterdir()):
        r = json.loads((ep / "result.json").read_text()) if (ep / "result.json").exists() else {}
        mins = f"{r['seconds'] / 60:.0f}" if r.get("seconds") else "-"
        print(f"{ep.name:10s} {r.get('status', 'running'):28s} {str(r.get('num_turns', '-')):>5s} {mins:>5s}")


def subagent_transcripts(ep: Path) -> list[tuple[dict, Path]]:
    """(meta, transcript) for every subagent of the episode, in start order. Claude Code keeps them under the
    episode's HOME: .claude/projects/<cwd>/<session>/subagents/agent-<id>.jsonl (+ .meta.json)."""
    out = []
    for f in (ep / "home" / ".claude" / "projects").glob("*/*/subagents/agent-*.jsonl"):
        meta_file = f.with_suffix(".meta.json")
        meta = json.loads(meta_file.read_text()) if meta_file.exists() else {}
        first = ""
        with open(f, errors="replace") as fh:
            for line in fh:
                try:
                    first = json.loads(line).get("timestamp", "")
                except ValueError:
                    continue
                break
        out.append((first, meta, f))
    return [(m, f) for _, m, f in sorted(out, key=lambda x: x[0])]


class Printer:
    def __init__(self, full: bool):
        self.full = full
        self.step = 0

    def message(self, kind: str, content, tag: str = "") -> None:
        if isinstance(content, str):
            if kind == "user" and content.strip():
                print(f"[{tag}prompt]\n{indent(short(content, 1500, self.full))}")
            elif kind == "assistant" and content.strip():
                print(f"[{tag}text]\n{indent(short(content, 1500, self.full))}")
            return
        for b in content or []:
            if not isinstance(b, dict):
                continue
            t = b.get("type")
            if t == "thinking" and b.get("thinking"):
                print(f"[{tag}thinking]\n{indent(short(b['thinking'], 800, self.full))}")
            elif t == "text" and kind == "assistant" and b.get("text", "").strip():
                print(f"[{tag}text]\n{indent(short(b['text'], 1500, self.full))}")
            elif t == "tool_use":
                self.step += 1
                inp = dict(b.get("input") or {})
                where = inp.pop("file_path", "")
                body = inp.pop("command", None) or inp.pop("content", None)
                if body is None and inp:
                    body = json.dumps(inp, ensure_ascii=False)
                print(f"[{tag}tool {self.step}: {b.get('name')}] {where}" + (f"\n{indent(str(body))}" if body else ""))
            elif t == "tool_result":
                result = b.get("content")
                if isinstance(result, list):
                    result = "\n".join(c.get("text", "") for c in result if isinstance(c, dict))
                flag = " (error)" if b.get("is_error") else ""
                print(f"[{tag}result{flag}]\n{indent(short(result or '', 1200, self.full))}")


def events(path: Path):
    with open(path, errors="replace") as f:
        for line in f:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if isinstance(ev, dict):
                yield ev


def show(run_dir: Path, ep_id: str, full: bool) -> None:
    matches = [p for p in (run_dir / "episodes").iterdir() if p.name.startswith(ep_id)]
    if len(matches) != 1:
        sys.exit(f"{len(matches)} episodes match {ep_id!r}")
    ep = matches[0]
    subagents = subagent_transcripts(ep)
    print(f"# {ep.name}" + (f" ({len(subagents)} subagent transcript(s) follow the main agent)" if subagents else "")
          + "\n")
    out = Printer(full)
    for ev in events(ep / "trajectory.jsonl"):
        kind = ev.get("type")
        if kind == "result":
            print(f"[end] {ev.get('subtype')}, turns {ev.get('num_turns')}, "
                  f"{(ev.get('duration_ms') or 0) / 1000:.0f}s, error={ev.get('is_error')}")
            continue
        if kind not in ("assistant", "user"):
            continue
        if ev.get("parent_tool_use_id") and subagents:
            continue  # a subagent's message: shown in full with its transcript below
        out.message(kind, (ev.get("message") or {}).get("content"), "subagent " if ev.get("parent_tool_use_id") else "")
    for meta, f in subagents:
        print(f"\n## subagent {meta.get('agentType', '?')}: {meta.get('description', '')} ({f.stem})\n")
        sub = Printer(full)
        for ev in events(f):
            if ev.get("type") in ("assistant", "user"):
                sub.message(ev["type"], (ev.get("message") or {}).get("content"))
    if (ep / "result.json").exists():
        r = json.loads((ep / "result.json").read_text())
        print(f"\n[runner] status {r['status']}, {r['seconds']}s, turns {r['num_turns']}, "
              f"models {r.get('models_used')}, subagents {r.get('subagents')}")
        for p in r.get("contract", {}).get("problems", []):
            print(f"  - {p}")
