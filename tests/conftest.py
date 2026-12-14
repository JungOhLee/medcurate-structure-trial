import json
import os
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
SYNTH = TESTS / "fixtures" / "synthetic_task"


@pytest.fixture(autouse=True)
def synthetic_env(monkeypatch):
    monkeypatch.setenv("MEDCUR_SYNTH_RAW_DIR", str(SYNTH / "raw"))
    monkeypatch.setenv("MEDCUR_SYNTH_GOLD_CSV", str(SYNTH / "gold.csv"))


@pytest.fixture
def synth_task():
    from medcurate.config import load_task
    return load_task(str(SYNTH))


def spec(name: str, **fields) -> dict:
    """A variables.json entry with every description field filled."""
    return {"name": name, "definition": f"{name} def", "source": "BMI table", "method": "copied", "values": "number",
            **fields}


def write_outputs(out: Path, variables, cohort_rows, header=("연구별 환자 ID", "bmi"), log="log"):
    """Write agent outputs; pass None to leave a file out."""
    out.mkdir(parents=True, exist_ok=True)
    if variables is not None:
        (out / "variables.json").write_text(json.dumps(variables, ensure_ascii=False))
    if cohort_rows is not None:
        lines = [",".join(header)] + [",".join(map(str, r)) for r in cohort_rows]
        (out / "cohort.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if log is not None:
        (out / "curation_log.md").write_text(log)


@pytest.fixture
def make_run(tmp_path):
    """Build a fake run directory: make_run({"rep00": (variables, rows, header)}, mode="select", ...).
    Keyword arguments go into run_config.json."""
    def make(episodes: dict, **config) -> Path:
        run = tmp_path / "runs" / "fake"
        for ep, (variables, rows, header) in episodes.items():
            write_outputs(run / "episodes" / ep / "workspace" / "output", variables, rows, header)
            (run / "episodes" / ep / "result.json").write_text(json.dumps(
                {"episode": ep, "status": "ok", "num_turns": 3, "seconds": 60.0}))
        (run / "run_config.json").write_text(json.dumps({"task": "synthetic", "task_dir": str(SYNTH), **config}))
        return run
    return make


def have_sandbox_tools() -> bool:
    claude = os.environ.get("MEDCUR_CLAUDE_BIN")
    env = os.environ.get("MEDCUR_PYTHON_ENV")
    if not (claude and Path(claude).exists() and env and Path(env).exists()):
        return False
    from medcurate.runner import find_bwrap
    return find_bwrap(None, Path(env)) is not None


def wait_for_server(port: int, timeout: float = 30) -> None:
    """Until the mock model server answers /v1/models (a fixed sleep was flaky on a busy login node)."""
    import time
    import urllib.request
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=2):
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"mock server on port {port} did not start")
