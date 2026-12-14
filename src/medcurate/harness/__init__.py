"""Coding-agent harnesses. Each one says what to mount into the sandbox, which environment and command to run, how
to read its outcome, and which host adapter its model protocol needs. The sandbox, relay, host proxy, time limit
and contract check are shared (medcurate.runner)."""

from __future__ import annotations

from pathlib import Path

from medcurate.harness.base import Harness
from medcurate.harness.claude_code import ClaudeCode
from medcurate.harness.codex import Codex
from medcurate.harness.opencode import OpenCode

HARNESSES: dict[str, type[Harness]] = {"claude_code": ClaudeCode, "codex": Codex, "opencode": OpenCode}


def make_harness(name: str, binary: Path, settings: dict | None = None) -> Harness:
    if name not in HARNESSES:
        raise SystemExit(f"unknown harness {name!r} (one of {', '.join(HARNESSES)})")
    return HARNESSES[name](binary, settings or {})
