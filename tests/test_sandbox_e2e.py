"""End to end: real bubblewrap sandbox + real Claude Code binary + the scripted mock model server.

Needs MEDCUR_CLAUDE_BIN and MEDCUR_PYTHON_ENV (environment or local/paths.env) and bwrap; skipped otherwise.
  pytest -m sandbox
"""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from medcurate.config import load_local_env, setting
from medcurate.render import build_inputs
from medcurate.runner import RunSettings, find_bwrap, run

from conftest import TESTS, have_sandbox_tools, wait_for_server

load_local_env()
pytestmark = [pytest.mark.sandbox,
              pytest.mark.skipif(not have_sandbox_tools(), reason="needs Claude Code, bwrap and the agent env")]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run_with_mock(tmp_path, task, scenario="outputs", mode="curate", given_cohort=False):
    """One episode against tests/mock_anthropic.py; returns (result, request bodies the mock received)."""
    port, dump = free_port(), tmp_path / "requests"
    dump.mkdir()
    mock = subprocess.Popen([sys.executable, "-I", str(TESTS / "mock_anthropic.py"), str(port), "mock"],
                            env={**os.environ, "MOCK_DUMP_DIR": str(dump), "MOCK_SCENARIO": scenario})
    try:
        wait_for_server(port)
        s = RunSettings(task=task, inputs=build_inputs(task, "DB_schema", mode=mode, given_cohort=given_cohort),
                        name="e2e", runs_dir=tmp_path,
                        llm=f"127.0.0.1:{port}", model="mock", repeats=1, parallel=1, max_turns=5, timeout_s=300,
                        max_output_tokens=1024, context_window=131072,
                        claude=Path(setting("MEDCUR_CLAUDE_BIN")).resolve(),
                        bwrap=find_bwrap(None, Path(setting("MEDCUR_PYTHON_ENV"))),
                        python_env=Path(setting("MEDCUR_PYTHON_ENV")).resolve())
        [result] = run(s)
    finally:
        mock.kill()
    return result, [json.loads(p.read_text())["body"] for p in sorted(dump.glob("req-*.json"))]


def test_episode_in_sandbox(tmp_path, synth_task):
    result, bodies = run_with_mock(tmp_path, synth_task)
    ep = tmp_path / "e2e" / "episodes" / "rep00"
    assert result["status"] == "ok", (ep / "stderr.txt").read_text()[-2000:]
    out = ep / "workspace" / "output"
    assert [v["name"] for v in json.loads((out / "variables.json").read_text())] == ["bmi_kg_m2"]
    assert "pandas" in (out / "curation_log.md").read_text()       # ran with the agent env's pandas
    # Claude Code loaded /workspace/CLAUDE.md: its text reached the model
    assert any("# Required outputs" in json.dumps(b, ensure_ascii=False) for b in bodies)
    assert (tmp_path / "e2e").stat().st_mode & 0o077 == 0            # run dir is private


def test_subagents_use_the_served_model(tmp_path, synth_task):
    """Subagents of every built-in type, and ones asking for any model alias, still call the served model."""
    from mock_anthropic import MODEL_ALIASES, SUBAGENT_TYPES
    result, bodies = run_with_mock(tmp_path, synth_task, scenario="subagents")
    n = len(SUBAGENT_TYPES) + len(MODEL_ALIASES)
    assert sum(result["subagents"].values()) == n, result
    assert {b.get("model") for b in bodies} == {"mock"}
    assert result["models_used"] == ["mock"] and result["other_models"] == []
    ep = tmp_path / "e2e" / "episodes" / "rep00"
    from medcurate.trace import subagent_transcripts
    assert len(subagent_transcripts(ep)) == n                        # every subagent's transcript is kept


def test_select_episode(tmp_path, synth_task):
    result, _ = run_with_mock(tmp_path, synth_task, scenario="select", mode="select")
    assert result["status"] == "ok" and result["contract"]["mode"] == "select", result


def test_extract_episode_with_given_patients(tmp_path, synth_task):
    result, bodies = run_with_mock(tmp_path, synth_task, scenario="extract", mode="extract", given_cohort=True)
    assert result["status"] == "ok", result
    assert result["contract"]["expected_missing"] == [] and result["contract"]["n_cohort_rows"] == 3
    log = (tmp_path / "e2e" / "episodes" / "rep00" / "workspace" / "output" / "curation_log.md").read_text()
    assert log == "mock agent: 3 given patients, given file read-only"
    assert any("# Variables to extract" in json.dumps(b, ensure_ascii=False) for b in bodies)
