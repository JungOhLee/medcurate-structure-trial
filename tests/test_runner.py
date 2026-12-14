import shutil
from pathlib import Path

import pytest

from medcurate.config import load_task
from medcurate.render import build_inputs
from medcurate.runner import (MODEL_VARS, RunSettings, assert_gold_not_mounted, result_summary, sandbox_argv,
                              sandbox_env, write_given_cohort)

from conftest import SYNTH


def settings(task, tmp_path, **kw):
    base = dict(task=task, inputs=build_inputs(task, "DB_schema"), name="t", runs_dir=tmp_path / "runs",
                llm="127.0.0.1:1", model="m", repeats=1, parallel=1, max_turns=5, timeout_s=10,
                max_output_tokens=1024, context_window=131072, claude=Path("/opt/x/claude"),
                bwrap=Path("/usr/bin/bwrap"), python_env=Path("/opt/env"))
    base.update(kw)
    return RunSettings(**base)


def test_sandbox_mounts_raw_read_only_and_never_gold(synth_task, tmp_path):
    s = settings(synth_task, tmp_path)
    argv = sandbox_argv(s, tmp_path / "ep", tmp_path / "sock")
    i = argv.index(str(SYNTH / "raw"))
    assert argv[i - 1] == "--ro-bind" and argv[i + 1] == "/data/raw"
    assert not any("gold" in a for a in argv)
    assert "--unshare-all" in argv


def test_sandbox_env(synth_task, tmp_path):
    env = sandbox_env(settings(synth_task, tmp_path, extra_env={"FOO": "1"}))
    assert env["PATH"].startswith("/opt/env/bin:")
    assert env["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] == "131072"
    assert env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] == "1" and env["FOO"] == "1"
    assert all(env[v] == "m" for v in MODEL_VARS) and env["CLAUDE_CODE_SUBAGENT_MODEL_FORCE"] == "1"
    assert not any(k.startswith("MEDCUR_SYNTH") for k in env)   # host settings stay out


def test_relative_data_paths_are_relative_to_the_repository(synth_task, monkeypatch):
    from medcurate.config import REPO_ROOT
    monkeypatch.setenv("MEDCUR_SYNTH_RAW_DIR", "data/synthetic/raw")
    monkeypatch.setenv("MEDCUR_SYNTH_GOLD_CSV", "data/synthetic/gold/gold.csv")
    assert synth_task.raw_dir_path() == REPO_ROOT / "data/synthetic/raw"
    assert synth_task.gold_csv_path() == REPO_ROOT / "data/synthetic/gold/gold.csv"


def test_local_env_reads_values_as_the_shell_does(tmp_path, monkeypatch):
    from medcurate.config import load_local_env
    f = tmp_path / "paths.env"
    f.write_text("# comment\nMEDCUR_T_A=/x/env     # inline comment\nexport MEDCUR_T_B='/y/with # hash'  # c\n"
                 "MEDCUR_T_C=/z#not-a-comment\nMEDCUR_T_D=\"/q\"\n")
    for k in "ABCD":
        monkeypatch.delenv(f"MEDCUR_T_{k}", raising=False)
    load_local_env(f)
    import os
    assert [os.environ[f"MEDCUR_T_{k}"] for k in "ABCD"] == ["/x/env", "/y/with # hash", "/z#not-a-comment", "/q"]


def test_refuses_when_gold_is_inside_a_mount(tmp_path, monkeypatch):
    d = tmp_path / "task"
    shutil.copytree(SYNTH, d)
    monkeypatch.setenv("MEDCUR_SYNTH_RAW_DIR", str(d))                # raw dir now contains gold.csv
    monkeypatch.setenv("MEDCUR_SYNTH_GOLD_CSV", str(d / "gold.csv"))
    with pytest.raises(SystemExit, match="refusing to run"):
        assert_gold_not_mounted(settings(load_task(str(d)), tmp_path))


def test_result_summary_adds_up_every_wake_up(tmp_path):
    import json
    events = [{"type": "system", "subtype": "init"},
              {"type": "result", "num_turns": 8, "usage": {"input_tokens": 5, "output_tokens": 2, "x": {"y": 1}}},
              {"type": "result", "num_turns": 0, "usage": {"input_tokens": 0, "output_tokens": 0}},
              {"type": "result", "num_turns": 3, "subtype": "success", "usage": {"input_tokens": 7, "output_tokens": 4},
               "modelUsage": {"m": {"inputTokens": 20, "outputTokens": 9}},
               "subagent_stats": {"by_type": {"Explore": 1}}}]
    t = tmp_path / "trajectory.jsonl"
    t.write_text("\n".join(json.dumps(e) for e in events) + "\nnot json\n")
    r = result_summary(t)
    assert (r["num_turns"], r["n_result_events"], r["usage"]) == (11, 3, {"input_tokens": 12, "output_tokens": 6})
    assert r["models_used"] == ["m"] and r["subagents"] == {"Explore": 1} and r["is_error"] is False
    t.write_text("")
    assert result_summary(t)["num_turns"] is None


def test_given_cohort_is_written_and_mounted_read_only(synth_task, tmp_path):
    plain = settings(synth_task, tmp_path)
    assert "/data/given" not in sandbox_argv(plain, tmp_path / "ep", tmp_path / "sock")
    s = settings(synth_task, tmp_path, inputs=build_inputs(synth_task, "DB_schema", mode="extract", given_cohort=True))
    s.run_dir.mkdir(parents=True)
    assert write_given_cohort(s) == 3
    lines = (s.run_dir / "given" / "patients.csv").read_text().splitlines()
    assert lines == ["연구별 환자 ID", "SYN001", "SYN002", "SYN003"]         # gold final cohort, IDs only
    argv = sandbox_argv(s, tmp_path / "ep", tmp_path / "sock")
    i = argv.index("/data/given")
    assert argv[i - 2:i] == ["--ro-bind", str(s.run_dir / "given")]


def test_proxy_folds_system_messages_and_drops_effort():
    from medcurate.llm_proxy import fix_request
    body = {"model": "m", "thinking": {"type": "adaptive"}, "output_config": {"effort": "high"},
            "messages": [{"role": "user", "content": "a"}, {"role": "system", "content": "s"},
                         {"role": "assistant", "content": "b"}]}
    out, changed = fix_request(body)
    assert changed == 2 and "output_config" not in out and out["thinking"] == {"type": "adaptive"}
    assert [m["role"] for m in out["messages"]] == ["user", "assistant"]
    assert "<system-reminder>\ns\n</system-reminder>" in out["messages"][0]["content"][-1]["text"]
    fmt = {"format": {"type": "json_schema"}}
    out, changed = fix_request({"messages": [], "output_config": {**fmt, "effort": "low"}})
    assert changed == 1 and out["output_config"] == fmt
    assert fix_request({"messages": []}) == ({"messages": []}, 0)


def test_proxy_sets_the_sampling_fields():
    from medcurate.llm_proxy import SAMPLED_PATHS, with_sampling
    assert SAMPLED_PATHS == ("/v1/messages", "/v1/chat/completions")
    out, changed = with_sampling({"model": "m", "temperature": 1.0, "top_p": 0.9}, {"temperature": 0.0})
    assert changed == 1 and out == {"model": "m", "temperature": 0.0, "top_p": 0.9}
    assert with_sampling({"temperature": 0.0}, {"temperature": 0.0}) == ({"temperature": 0.0}, 0)


def test_claude_code_model_calls_are_counted_once_per_reply(tmp_path):
    import json as _json
    from medcurate.events import claude_code_events
    beat = {"type": "system", "subtype": "thinking_tokens"}
    reply = lambda i, block: {"type": "assistant", "message": {"id": i, "usage": {"input_tokens": 10, "output_tokens": 2},  # noqa: E731
                                                              "content": [block]}}
    lines = [reply("m1", {"type": "thinking", "thinking": "t"}), beat, beat,
             reply("m1", {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}),
             {"type": "user", "message": {"content": [{"type": "tool_result", "content": "a"}]}},
             reply("m2", {"type": "text", "text": "done"})]
    (tmp_path / "trajectory.jsonl").write_text("\n".join(_json.dumps(x) for x in lines))
    ev = claude_code_events(tmp_path)
    assert [e.kind for e in ev].count("model_call") == 2 and sum(e.tokens_in for e in ev) == 20
    assert [e.kind for e in ev if e.kind != "model_call"] == ["reasoning", "tool_call", "tool_result", "text"]
