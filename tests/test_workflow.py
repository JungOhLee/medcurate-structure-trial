import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from medcurate.config import load_local_env, setting
from medcurate.contract import check_outputs
from medcurate.experiment import REQUEST, Cell, cells, load_config, parse_stages
from medcurate.workflow import SKIPPED, parse_counters, prepare_inputs, stage_usage, write_skipped

from conftest import SYNTH, TESTS, have_sandbox_tools, wait_for_server

load_local_env()


def check_signals(run: Path) -> None:
    """Every harness's trace reads into the same events: two model calls, one shell command, no errors."""
    from medcurate.cli import main
    main(["failures", str(run)])
    stages = json.loads((run / "failures.json").read_text())
    for sid in ("A", "B"):
        s = stages[sid]["episodes"]["rep00"]
        assert (s["model_calls"], s["tool_calls"], s["tool_errors"], s["errors"]) == (2, 1, 0, 0), (sid, s)
        assert s["ended_with_final"] and s["status"] == "ok" and stages[sid]["http_errors"] == 0
    assert "| rep00 | ok |" in (run / "failures.md").read_text()


def make_cell(workflow: str = "ab", **harness) -> Cell:
    wf = load_config("workflow", workflow)
    h = {**load_config("harness", "claude_code"), "binary": setting("MEDCUR_CLAUDE_BIN") or "/nonexistent",
         "max_turns": 5, "timeout_s": 300, "max_output_tokens": 1024, **harness}
    return Cell(experiment="t", index=0, label="base", task=str(SYNTH), repeats=1, sbatch_time="01:00:00", judge_model="qwen38_27b", stages=parse_stages(wf), workflow=wf,
                harness=h,
                model={"name": "mock", "served_name": "mock", "model_id": "mock"},
                prompt=dict(REQUEST))


def test_matrix_cells_apply_overrides(tmp_path):
    exp = tmp_path / "x.toml"
    exp.write_text('task = "icc_recurrence"\nworkflow = "ab"\nharness = "claude_code"\n'
                   'model = "qwen38_27b"\n[matrix]\n'
                   '"harness.context_window" = [65536, 131072]\n"model.thinking" = [true, false]\n')
    cs = cells(exp)
    assert len(cs) == 4 and [c.index for c in cs] == [0, 1, 2, 3]
    assert {(c.harness["context_window"], c.model["thinking"]) for c in cs} == {
        (65536, True), (65536, False), (131072, True), (131072, False)}
    assert cs[0].label == "harness.context_window=65536,model.thinking=True"
    assert [(s.id, s.mode, s.inputs) for s in cs[0].stages] == [
        ("A", "stage_a", {}), ("B", "stage_b", {"variables": "A", "criteria": "A"})]


def test_main_experiment_varies_the_setup_and_keeps_the_workflow():
    cs = cells("harness_x_model")
    assert len(cs) == 9 and {c.workflow["name"] for c in cs} == {"vanilla"}
    assert {(c.harness["name"], c.model["name"]) for c in cs} == {
        (h, m) for h in ("claude_code", "codex", "opencode") for m in ("qwen38_27b", "gemma4_31b", "glm52")}
    assert [c.index for c in cs if c.model["name"] == "qwen38_27b"] == [0, 3, 6]
    assert [(s.id, s.mode) for s in cs[0].stages] == [("main", "table")] and cs[0].prompt == REQUEST
    from medcurate.experiment import model_env
    assert model_env(cs[0])["NEEDS_JUDGE"] == "0"
    assert model_env(make_cell("single"))["NEEDS_JUDGE"] == "1"


def test_vanilla_asks_only_for_the_curated_table(synth_task):
    from medcurate.render import build_inputs
    ctx = build_inputs(synth_task, "none", "claude_md", "table").context      # the default: no data description
    assert "`/workspace/output/curated_data.csv`" in ctx and "# Working environment" in ctx
    for f in ("variables.json", "criteria.json", "cohort.csv", "curation_log.md", " log ", "# Data description"):
        assert f not in ctx
    on = build_inputs(synth_task, synth_task.default_description, "claude_md", "table", work_notes=True).context
    assert on.index("# Required outputs") < on.index("# Work notes") < on.index("# Data description")
    full = build_inputs(synth_task, synth_task.default_description, "claude_md", "full").context
    assert "write it\n  down in the log described below" in full     # the other modes keep their wording


def test_curated_table_is_checked(tmp_path, synth_task):
    from medcurate.contract import check_outputs
    assert check_outputs(tmp_path, synth_task.contract, "table").status == "invalid_curated"
    (tmp_path / "curated_data.csv").write_text("a,b\n1,2\n3,4\n")
    chk = check_outputs(tmp_path, synth_task.contract, "table")
    assert (chk.status, chk.n_curated_rows, chk.n_curated_columns) == ("ok", 2, 2)
    (tmp_path / "curated_data.csv").write_text("a,b\n")
    assert check_outputs(tmp_path, synth_task.contract, "table").status == "ok_with_warnings"


def test_experiment_names_no_metaprompt(tmp_path):
    exp = tmp_path / "x.toml"
    exp.write_text('task = "icc_recurrence"\nworkflow = "ab"\nharness = "claude_code"\nmodel = "qwen38_27b"\n'
                   'metaprompt = "opus55"\n')
    with pytest.raises(SystemExit, match="workflow's `prompt`"):
        cells(exp)


def test_full_mode_asks_for_every_output_and_work_notes_are_optional(synth_task):
    from medcurate.render import build_inputs
    plain = build_inputs(synth_task, synth_task.default_description, "claude_md", "full")
    for f in ("variables.json", "criteria.json", "cohort.csv", "curation_log.md"):
        assert f"`{f}`" in plain.context
    assert "notes.md" not in plain.context
    noted = build_inputs(synth_task, synth_task.default_description, "claude_md", "full", work_notes=True)
    assert "# Work notes" in noted.context and "/workspace/notes.md" in noted.context


def test_usage_from_server_counters():
    text = ('# HELP x\nvllm:prompt_tokens_total{model_name="m"} 1000.0\n'
            'vllm:request_success_total{finished_reason="stop",model_name="m"} 3.0\n'
            'vllm:request_success_total{finished_reason="length",model_name="m"} 1.0\n'
            'vllm:generation_tokens_total{model_name="m"} 50.0\nvllm:num_requests_running{model_name="m"} 2.0\n')
    after = parse_counters(text)
    assert after == {"prompt_tokens": 1000.0, "requests": 4.0, "generated_tokens": 50.0}
    u = stage_usage({"prompt_tokens": 400.0, "requests": 1.0, "generated_tokens": 10.0}, after, 1800.0,
                    {"gres": "nvidia_h100_80gb_hbm3:2"}, 3)
    assert (u["gpu"], u["n_gpus"], u["gpu_hours"]) == ("nvidia_h100_80gb_hbm3", 2, 1.0)
    assert (u["prompt_tokens"], u["generated_tokens"], u["requests"]) == (600, 40, 3)
    assert "prompt_tokens" not in stage_usage(None, after, 60.0, {}, 1)


def test_each_output_is_scored_from_the_stage_that_decided_it():
    from medcurate.scoring.cell import source_stages
    assert source_stages([{"id": "main", "mode": "full"}]) == {"variables": "main", "criteria": "main", "cohort": "main",
                                                              "curated": None}
    assert source_stages([{"id": "main", "mode": "table"}])["curated"] == "main"
    ab = [{"id": "A", "mode": "stage_a"}, {"id": "B", "mode": "stage_b"}]
    assert source_stages(ab) == {"variables": "A", "criteria": "A", "cohort": "B", "curated": None}
    assert source_stages([{"id": "B", "mode": "stage_b"}]) == {"variables": None, "criteria": None, "cohort": "B",
                                                                "curated": None}


def test_cell_summary_shows_the_cohort_confusion_matrix():
    from medcurate.scoring.cell import confusion_lines
    gold = {"n_gold": 196, "n_gold_excluded": 26, "fp_not_in_gold": 0}
    eps = [{"episode": "rep00", "m2": {**gold, "status": "ok", "n_pred": 158, "tp": 149, "fp_gold_excluded": 9,
                                       "fn": 47, "tn": 17}},
           {"episode": "rep01", "m2": {**gold, "status": "ok", "n_pred": 222, "tp": 196, "fp_gold_excluded": 26,
                                       "fn": 0, "tn": 0}},
           {"episode": "rep02", "m2": {**gold, "status": "cohort_missing", "n_pred": 0, "tp": 0,
                                       "fp_gold_excluded": 0, "fn": 196, "tn": 0}}]
    md = "\n".join(confusion_lines(eps, "main"))
    assert "Repeats with a cohort: 2/3" in md
    assert "| agent kept | TP 172.5 (149-196) | FP 17.5 (9-26) |" in md
    assert "| agent dropped | FN 23.5 (0-47) | TN 8.5 (0-17) |" in md
    assert "| rep00 | 158 | 149 | 9 | 47 | 17 | 0 |" in md and "| rep02 | no cohort (cohort_missing) |" in md
    assert confusion_lines([{"episode": "rep00", "m2": None}], "main") == []


def test_workflow_rejects_inputs_from_a_later_stage():
    with pytest.raises(SystemExit, match="not an earlier stage"):
        parse_stages({"name": "w", "stage": [{"id": "B", "mode": "stage_b",
                                              "inputs": {"variables": "A", "criteria": "A"}}]})


def test_inputs_come_from_the_same_repeat_or_skip(tmp_path, synth_task):
    from medcurate.experiment import Stage
    stage = Stage("B", "stage_b", {"variables": "A", "criteria": "A"})
    out = tmp_path / "stages" / "A" / "episodes" / "rep00" / "workspace" / "output"
    out.mkdir(parents=True)
    (out / "variables.json").write_text(json.dumps([{"name": "bmi"}]))
    d, problems = prepare_inputs(synth_task, stage, tmp_path, "rep00")
    assert problems == ["stage A criteria.json: missing"]
    (out / "criteria.json").write_text(json.dumps({"index_date": {"definition": "x"},
                                                   "inclusion": [{"criterion": "c"}]}))
    d, problems = prepare_inputs(synth_task, stage, tmp_path, "rep00")
    assert problems == [] and sorted(p.name for p in d.iterdir()) == ["criteria.json", "variables.json"]
    write_skipped(tmp_path / "stages" / "B", "rep01", ["x"])
    assert json.loads((tmp_path / "stages/B/episodes/rep01/result.json").read_text())["status"] == SKIPPED


def test_gold_inputs(tmp_path, synth_task):
    from medcurate.experiment import Stage
    d, problems = prepare_inputs(synth_task, Stage("B", "stage_b", {"variables": "gold", "criteria": "gold"}),
                                 tmp_path, "rep00")
    assert problems == ["task synthetic has no gold criteria yet"]
    assert [v["name"] for v in json.loads((d / "variables.json").read_text())] == [
        v.key for v in synth_task.gold_variables()]


def test_criteria_contract(tmp_path, synth_task):
    out = tmp_path / "out"
    out.mkdir()
    (out / "variables.json").write_text(json.dumps([{"name": "bmi", "definition": "d", "source": "s",
                                                     "method": "m", "values": "v"}]))
    (out / "curation_log.md").write_text("log")
    assert check_outputs(out, synth_task.contract, "stage_a").status == "invalid_criteria"
    (out / "criteria.json").write_text(json.dumps({"inclusion": [{"text": "no rule"}], "exclusion": "x"}))
    assert check_outputs(out, synth_task.contract, "stage_a").status == "invalid_criteria"
    (out / "criteria.json").write_text(json.dumps({"index_date": {"definition": "op"},
                                                   "inclusion": [{"criterion": "a", "rule": "r"}],
                                                   "exclusion": [{"criterion": "b"}]}))
    chk = check_outputs(out, synth_task.contract, "stage_a")
    assert chk.status == "ok_with_warnings" and (chk.n_inclusion, chk.n_exclusion) == (1, 1)
    assert chk.n_criteria_without_rule == 1 and chk.cohort_ok is False


@pytest.mark.sandbox
@pytest.mark.skipif(not have_sandbox_tools(), reason="needs Claude Code, bwrap and the agent env")
def test_workflow_a_then_b_in_sandbox(tmp_path):
    import socket
    from medcurate.runner import find_bwrap
    from medcurate.workflow import run_workflow
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        port = sk.getsockname()[1]
    mock = subprocess.Popen([sys.executable, "-I", str(TESTS / "mock_anthropic.py"), str(port), "mock"],
                            env={**os.environ, "MOCK_SCENARIO": "workflow"})
    try:
        wait_for_server(port)
        env = Path(setting("MEDCUR_PYTHON_ENV")).resolve()
        record = run_workflow(make_cell(), llm=f"127.0.0.1:{port}", name="wf", runs_dir=tmp_path,
                              python_env=env, bwrap=find_bwrap(None, env))
    finally:
        mock.kill()
    run = tmp_path / "wf"
    assert record["stages"] == {"A": {"rep00": "ok"}, "B": {"rep00": "ok"}}, record
    b = run / "stages" / "B" / "episodes" / "rep00" / "workspace"
    assert (b / "output" / "cohort.csv").read_text().splitlines()[0] == "연구별 환자 ID,bmi,height"
    assert (b / "output" / "curation_log.md").read_text() == "mock agent: stage B, 1 inclusion, input read-only"
    assert not (run / "metaprompt").exists()    # the request verbatim: only in each episode's prompt.md
    assert json.loads((run / "stages" / "B" / "run_config.json").read_text())["mode"] == "stage_b"
    assert run.stat().st_mode & 0o077 == 0
    from medcurate.cli import main
    main(["finish", str(run)])
    a = json.loads((run / "stages" / "A" / "summary.json").read_text())
    assert a["mode"] == "stage_a" and a["m2"] is None and a["criteria"]["n_inclusion"]["mean"] == 1
    b = json.loads((run / "stages" / "B" / "summary.json").read_text())
    assert b["m2"]["recall"]["mean"] == 1.0 and b["extraction"]["present"]["mean"] == 1.0
    check_signals(run)
    main(["export", str(run / "stages" / "A"), "rep00"])
    exported = (run / "stages" / "A" / "episodes" / "rep00" / "trace_export.md")
    assert "tool_call" in exported.read_text() and exported.stat().st_mode & 0o077 == 0


@pytest.mark.sandbox
@pytest.mark.skipif(not have_sandbox_tools(), reason="needs Claude Code, bwrap and the agent env")
def test_single_session_workflow_in_sandbox(tmp_path):
    import socket
    from medcurate.runner import find_bwrap
    from medcurate.workflow import run_workflow
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        port = sk.getsockname()[1]
    mock = subprocess.Popen([sys.executable, "-I", str(TESTS / "mock_anthropic.py"), str(port), "mock"],
                            env={**os.environ, "MOCK_SCENARIO": "full"})
    try:
        wait_for_server(port)
        env = Path(setting("MEDCUR_PYTHON_ENV")).resolve()
        record = run_workflow(make_cell("single", work_notes=True), llm=f"127.0.0.1:{port}", name="one",
                              runs_dir=tmp_path, python_env=env, bwrap=find_bwrap(None, env))
    finally:
        mock.kill()
    run = tmp_path / "one"
    assert record["stages"] == {"main": {"rep00": "ok"}}, record
    u = record["usage"]["main"]
    assert u["requests"] >= 2 and u["prompt_tokens"] == 100 * u["requests"] and u["n_gpus"] == 2
    ws = run / "stages" / "main" / "episodes" / "rep00" / "workspace"
    assert "# Work notes" in (ws / "CLAUDE.md").read_text()
    from medcurate.cli import main
    main(["finish", str(run)])
    s = json.loads((run / "summary.json").read_text())
    assert s["source_stages"] == {"variables": "main", "criteria": "main", "cohort": "main", "curated": None}
    assert s["scores"]["m2"]["recall"]["mean"] == 1.0 and s["scores"]["criteria"]["n_episodes_with_criteria"] == 1
    md = (run / "summary.md").read_text()
    assert "| cohort | main | M2 P / R / F1 |" in md and "| main |" in md and "50%" in md


def test_variants_change_one_setting_at_a_time():
    cs = cells("qwen38_round1")
    assert len(cs) == 9 and {c.model["name"] for c in cs} == {"qwen38_27b"}
    assert [c.harness["name"] for c in cs[:3]] == ["claude_code", "codex", "opencode"]
    desc = [c.harness.get("description", "none") for c in cs]
    subs = [c.harness["subagents"] for c in cs]
    assert desc == ["none"] * 3 + ["DB_schema"] * 3 + ["none"] * 3
    assert subs == [True] * 6 + [False] * 3


def test_subagents_off_removes_each_harness_subagent_tools(tmp_path):
    from medcurate.harness import make_harness
    cc = make_harness("claude_code", Path("/x"), {"subagents": False})
    assert cc.env("m")["MEDCUR_DISALLOWED_TOOLS"] == "WebFetch,WebSearch,Agent,Workflow,SendMessage,ListAgents"
    assert make_harness("claude_code", Path("/x"), {}).env("m")["MEDCUR_DISALLOWED_TOOLS"] == "WebFetch,WebSearch"
    assert "multi_agent = false" in make_harness("codex", Path("/x/a/b"), {"subagents": False}).config_toml("m")
    assert "multi_agent = true" in make_harness("codex", Path("/x/a/b"), {}).config_toml("m")
    assert make_harness("opencode", Path("/x"), {"subagents": False}).opencode_json("m")["tools"] == {"task": False}
    assert "tools" not in make_harness("opencode", Path("/x"), {}).opencode_json("m")


def test_output_cap_reaches_every_harness():
    """OpenCode also needs its ceiling variable: without it a reply stops at 32,000 tokens whatever limit.output says."""
    from medcurate.harness import make_harness
    cc = make_harness("claude_code", Path("/x"), {"max_output_tokens": 65536})
    oc = make_harness("opencode", Path("/x"), {"max_output_tokens": 65536})
    assert cc.env("m")["CLAUDE_CODE_MAX_OUTPUT_TOKENS"] == "65536"
    assert make_harness("codex", Path("/x/a/b"), {"max_output_tokens": 65536}).proxy_env("m")["MEDCUR_MAX_TOKENS"] == "65536"
    assert oc.opencode_json("m")["provider"]["vllm"]["models"]["m"]["limit"]["output"] == 65536
    assert oc.env("m")["OPENCODE_EXPERIMENTAL_OUTPUT_TOKEN_MAX"] == "65536"


@pytest.mark.sandbox
@pytest.mark.skipif(not have_sandbox_tools(), reason="needs Claude Code, bwrap and the agent env")
def test_vanilla_workflow_in_sandbox(tmp_path):
    import socket
    from medcurate.runner import find_bwrap
    from medcurate.workflow import run_workflow
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        port = sk.getsockname()[1]
    dump = tmp_path / "requests"
    dump.mkdir()
    mock = subprocess.Popen([sys.executable, "-I", str(TESTS / "mock_anthropic.py"), str(port), "mock"],
                            env={**os.environ, "MOCK_SCENARIO": "table", "MOCK_DUMP_DIR": str(dump)})
    cell = make_cell("vanilla")
    cell = Cell(**{**cell.__dict__, "model": {**cell.model, "sampling": {"temperature": 0.0}}})
    try:
        wait_for_server(port)
        env = Path(setting("MEDCUR_PYTHON_ENV")).resolve()
        record = run_workflow(cell, llm=f"127.0.0.1:{port}", name="v", runs_dir=tmp_path,
                              python_env=env, bwrap=find_bwrap(None, env))
    finally:
        mock.kill()
    run = tmp_path / "v"
    assert record["stages"] == {"main": {"rep00": "ok"}}, record
    reqs = [json.loads(p.read_text()) for p in sorted(dump.glob("req-*.json"))]
    model_calls = [r["body"] for r in reqs if r["path"].split("?")[0] == "/v1/messages"]
    assert model_calls and all(b["temperature"] == 0.0 for b in model_calls)
    cfg = json.loads((run / "stages" / "main" / "run_config.json").read_text())
    assert (cfg["sampling"], cfg["parallel"]) == ({"temperature": 0.0}, 1)     # repeats one at a time by default
    res = json.loads((run / "stages" / "main" / "episodes" / "rep00" / "result.json").read_text())
    assert res["server_usage"]["requests"] >= 1 and res["server_usage"]["n_gpus"] == 2
    instructions = (run / "stages" / "main" / "episodes" / "rep00" / "workspace" / "CLAUDE.md").read_text()
    assert "curated_data.csv" in instructions and "# Data description" not in instructions
    assert json.loads((run / "stages" / "main" / "run_config.json").read_text())["description"] == "none"
    from medcurate.cli import main
    main(["finish", str(run)])
    s = json.loads((run / "summary.json").read_text())
    assert s["episodes"][0]["curated"] == {"rows": 4, "columns": 7, "ok": True}
    m2 = s["episodes"][0]["m2"]          # the BMI table: the 3 gold-included patients and one outside the gold table
    assert (m2["id_column"], m2["tp"], m2["fp_gold_excluded"], m2["fn"], m2["tn"], m2["fp_not_in_gold"]) == \
        ("연구별 환자 ID", 3, 0, 0, 1, 1)
    assert s["scores"]["m2"]["recall"]["mean"] == 1.0 and s["scores"]["m2"]["specificity"]["mean"] == 1.0
    assert s["episodes"][0]["usage"]["requests"] == res["server_usage"]["requests"]
    assert "sampling temperature 0.0" in (run / "summary.md").read_text()
    md = (run / "summary.md").read_text()
    assert "## Patients of the curated table vs the gold cohort" in md and "## Scores" not in md
    assert "| agent kept | TP 3 | FP 0 |" in md and "| rep00 | ok | 0 | 0.00 | 20 | 4 | 7 | 연구별 환자 ID | 4 | 1.00 | 1.00 | 0.86 |" in md
    with pytest.raises(SystemExit, match="no variable list"):
        main(["judge", str(run / "stages" / "main"), "--base-url", "http://127.0.0.1:1/v1", "--model", "x"])


def have_codex() -> bool:
    b = setting("MEDCUR_CODEX_BIN")
    return have_sandbox_tools() and bool(b) and Path(b).exists()


@pytest.mark.sandbox
@pytest.mark.skipif(not have_codex(), reason="needs Codex, bwrap and the agent env")
def test_workflow_with_codex_in_sandbox(tmp_path):
    import socket
    from medcurate.runner import find_bwrap
    from medcurate.workflow import run_workflow
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        port = sk.getsockname()[1]
    dump = tmp_path / "requests"
    dump.mkdir()
    mock = subprocess.Popen([sys.executable, "-I", str(TESTS / "mock_anthropic.py"), str(port), "mock"],
                            env={**os.environ, "MOCK_SCENARIO": "workflow", "MOCK_DUMP_DIR": str(dump)})
    cell = make_cell()
    cell = Cell(**{**cell.__dict__, "harness": {**load_config("harness", "codex"),
                                                "binary": setting("MEDCUR_CODEX_BIN"), "timeout_s": 300},
                   "model": {**cell.model, "sampling": {"temperature": 0.0}}})
    try:
        wait_for_server(port)
        env = Path(setting("MEDCUR_PYTHON_ENV")).resolve()
        record = run_workflow(cell, llm=f"127.0.0.1:{port}", name="wf", runs_dir=tmp_path, python_env=env,
                              bwrap=find_bwrap(None, env))
    finally:
        mock.kill()
    run = tmp_path / "wf"
    assert record["stages"] == {"A": {"rep00": "ok"}, "B": {"rep00": "ok"}}, (
        (run / "stages/A/episodes/rep00/stderr.txt").read_text()[-3000:])
    res = json.loads((run / "stages" / "B" / "episodes" / "rep00" / "result.json").read_text())
    assert res["models_used"] == ["mock"] and res["n_commands"] == 1 and res["num_turns"] == 2
    b = run / "stages" / "B" / "episodes" / "rep00" / "workspace"
    assert (b / "AGENTS.md").exists() and not (b / "CLAUDE.md").exists()
    assert (b / "output" / "curation_log.md").read_text() == "mock agent: stage B, 1 inclusion, input read-only"
    assert json.loads((run / "stages" / "B" / "run_config.json").read_text())["harness"]["name"] == "codex"
    bodies = [json.loads(p.read_text())["body"] for p in sorted(dump.glob("req-*.json"))]
    assert bodies and all(b["temperature"] == 0.0 for b in bodies)    # the bridge's chat requests
    check_signals(run)


@pytest.mark.sandbox
@pytest.mark.skipif(not have_codex(), reason="needs Codex, bwrap and the agent env")
def test_codex_subagent_runs_on_the_served_model_in_sandbox(tmp_path):
    """Codex's subagent tools reach the model through the bridge; the subagent asks for another model and effort,
    gets the served one at the default, and runs a shell command through its JavaScript `exec` tool."""
    import socket
    from medcurate.runner import find_bwrap
    from medcurate.workflow import run_workflow
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        port = sk.getsockname()[1]
    mock = subprocess.Popen([sys.executable, "-I", str(TESTS / "mock_anthropic.py"), str(port), "mock"],
                            env={**os.environ, "MOCK_SCENARIO": "codex_subagents"})
    cell = make_cell("vanilla")
    cell = Cell(**{**cell.__dict__, "harness": {**load_config("harness", "codex"),
                                                "binary": setting("MEDCUR_CODEX_BIN"), "timeout_s": 300}})
    try:
        wait_for_server(port)
        env = Path(setting("MEDCUR_PYTHON_ENV")).resolve()
        record = run_workflow(cell, llm=f"127.0.0.1:{port}", name="sub", runs_dir=tmp_path, python_env=env,
                              bwrap=find_bwrap(None, env))
    finally:
        mock.kill()
    st = tmp_path / "sub" / "stages" / "main"
    assert record["stages"] == {"main": {"rep00": "ok"}}, record
    res = json.loads((st / "episodes" / "rep00" / "result.json").read_text())
    assert res["subagents"] == {"spawn_agent": 1} and res["models_used"] == ["mock"] and res["other_models"] == []
    calls = [json.loads(line) for f in (st / "bridge_logs").glob("*.jsonl") for line in f.read_text().splitlines()]
    sub = [c for c in calls if c["requested"]["model"] == "gpt-6.1-sol"]
    assert len(sub) == 2 and all(c["model"] == "mock" and c["chat_template_kwargs"] is None for c in sub)
    assert "exec" in sub[0]["tools"] and not any(c["dropped_tools"] for c in calls)
    assert sub[1]["messages"][-1]["content"].endswith('2\\n"}')    # ls /data/raw | wc -l, via exec
    assert "spawn_agent" in calls[0]["tools"]
    assert (st / "episodes" / "rep00" / "workspace" / "output" / "curated_data.csv").exists()


def have_opencode() -> bool:
    b = setting("MEDCUR_OPENCODE_BIN")
    return have_sandbox_tools() and bool(b) and Path(b).exists()


@pytest.mark.sandbox
@pytest.mark.skipif(not have_opencode(), reason="needs OpenCode, bwrap and the agent env")
def test_workflow_with_opencode_in_sandbox(tmp_path):
    import socket
    from medcurate.runner import find_bwrap
    from medcurate.workflow import run_workflow
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        port = sk.getsockname()[1]
    dump = tmp_path / "requests"
    dump.mkdir()
    mock = subprocess.Popen([sys.executable, "-I", str(TESTS / "mock_anthropic.py"), str(port), "mock"],
                            env={**os.environ, "MOCK_SCENARIO": "workflow", "MOCK_DUMP_DIR": str(dump)})
    cell = make_cell()
    cell = Cell(**{**cell.__dict__, "harness": {**load_config("harness", "opencode"),
                                                "binary": setting("MEDCUR_OPENCODE_BIN"), "timeout_s": 300},
                   "model": {**cell.model, "sampling": {"temperature": 0.0}}})
    try:
        wait_for_server(port)
        env = Path(setting("MEDCUR_PYTHON_ENV")).resolve()
        record = run_workflow(cell, llm=f"127.0.0.1:{port}", name="wf", runs_dir=tmp_path, python_env=env,
                              bwrap=find_bwrap(None, env))
    finally:
        mock.kill()
    run = tmp_path / "wf"
    assert record["stages"] == {"A": {"rep00": "ok"}, "B": {"rep00": "ok"}}, record
    res = json.loads((run / "stages" / "B" / "episodes" / "rep00" / "result.json").read_text())
    assert res["models_used"] == ["mock"] and res["num_turns"] == 2 and res["other_models"] == []
    bodies = [json.loads(p.read_text())["body"] for p in sorted(dump.glob("req-*.json"))]
    assert all("# Required outputs" in json.dumps(b, ensure_ascii=False) for b in bodies)   # AGENTS.md loaded
    assert {b.get("model") for b in bodies} == {"mock"}
    assert all(b["temperature"] == 0.0 for b in bodies)
    b = run / "stages" / "B" / "episodes" / "rep00" / "workspace" / "output" / "curation_log.md"
    assert b.read_text() == "mock agent: stage B, 1 inclusion, input read-only"
    check_signals(run)


def test_opencode_compactions_come_from_its_session_store(tmp_path):
    import sqlite3
    from medcurate.events import opencode_events, signals
    ep = tmp_path / "rep00"
    db = ep / "home" / ".local" / "share" / "opencode" / "opencode.db"
    db.parent.mkdir(parents=True)
    con = sqlite3.connect(db)
    con.execute("create table part (data text)")
    con.executemany("insert into part values (?)", [(json.dumps({"type": t}),) for t in
                                                    ("text", "compaction", "tool", "compaction")])
    con.commit()
    con.close()
    (ep / "trajectory.jsonl").write_text("\n".join(json.dumps(e) for e in [
        {"type": "step_finish", "part": {"tokens": {"input": 5, "output": 2}}},
        {"type": "tool_use", "part": {"tool": "bash", "state": {"status": "completed", "input": {"command": "ls"},
                                                                 "output": "x"}}}]) + "\n")
    s = signals(opencode_events(ep), {"status": "ok", "exit_code": 0})
    assert (s["compactions"], s["model_calls"], s["tool_calls"], s["tokens_in"]) == (2, 1, 1, 5)


def test_codex_compaction_notice_counts_as_a_compaction(tmp_path):
    """Codex reports nothing but this notice after each automatic compaction (11-30 and round 1: one per drop in the
    prompt size); it is not an error."""
    from medcurate.events import codex_events, signals
    ep = tmp_path / "stages" / "main" / "episodes" / "rep00"
    ep.mkdir(parents=True)
    note = ("Heads up: Long threads and multiple compactions can cause the model to be less accurate. Start a new "
            "thread when possible to keep threads small and targeted.")
    (ep / "trajectory.jsonl").write_text("\n".join(json.dumps(e) for e in [
        {"type": "thread.started", "thread_id": "t1"},
        {"type": "item.completed", "item": {"type": "error", "message": "Model metadata for `m` not found."}},
        {"type": "item.completed", "item": {"type": "error", "message": note}},
        {"type": "item.completed", "item": {"type": "error", "message": "stream disconnected"}},
        {"type": "turn.completed", "usage": {}}]) + "\n")
    s = signals(codex_events(ep), {"status": "ok", "exit_code": 0})
    assert (s["compactions"], s["errors"]) == (1, 1)
