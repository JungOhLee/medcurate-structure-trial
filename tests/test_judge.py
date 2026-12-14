import http.server
import json
import threading

import pytest

from medcurate.contract import AgentVariable
from medcurate.scoring import judge

GOLD_KEYS = {"bmi", "tumor_size", "recurrence"}


def test_parse_reply_handles_thinking_fences_and_bad_keys():
    text = ('<think>reasoning</think>\n```json\n{"mappings": ['
            '{"agent_variable": "bmi_kg_m2", "gold_keys": ["bmi"], "rationale": "same"},'
            '{"agent_variable": "size", "gold_keys": ["tumor_size", "age"]},'
            '{"agent_variable": "other", "gold_keys": "bmi"},'
            '{"agent_variable": "invented", "gold_keys": []}]}\n```')
    mapped, problems = judge.parse_reply(text, ["bmi_kg_m2", "size", "other", "skipped"], GOLD_KEYS)
    assert mapped["bmi_kg_m2"][0] == {"bmi"}
    assert mapped["size"][0] == {"tumor_size"}          # unknown key dropped
    assert mapped["other"][0] == {"bmi"}                # a bare string is accepted
    assert "skipped" not in mapped
    assert any("age" in p for p in problems) and any("invented" in p for p in problems)


def test_parse_reply_rejects_non_json():
    assert judge.parse_reply("I think bmi matches.", ["bmi"], GOLD_KEYS) == ({}, ["reply is not the expected JSON object"])


@pytest.mark.parametrize("url,ok", [("http://127.0.0.1:8000/v1", True), ("http://localhost:8000/v1", True),
                                    ("http://alphagpu10:8038/v1", False), ("https://api.example.com/v1", False)])
def test_endpoint_guard(url, ok):
    if ok:
        judge.check_endpoint(url, allow_external=False)
    else:
        with pytest.raises(SystemExit):
            judge.check_endpoint(url, allow_external=False)
        judge.check_endpoint(url, allow_external=True)


@pytest.fixture
def stub_server():
    """OpenAI-compatible stub: maps names containing 'bmi' to bmi, and skips 'late' on the first request."""
    calls = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            calls.append(body)
            names = [ln[2:] for ln in body["messages"][1]["content"].split("## Agent variables")[1].splitlines()
                     if ln.startswith("- ")]
            if len(calls) == 1:
                names = [n for n in names if n != "late"]
            content = json.dumps({"mappings": [{"agent_variable": n, "gold_keys": ["bmi"] if "bmi" in n else [],
                                                "rationale": "stub"} for n in names]})
            out = json.dumps({"choices": [{"message": {"role": "assistant", "content": content}}]}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/v1", calls
    srv.shutdown()


def test_describe_puts_the_agent_description_under_the_name():
    v = AgentVariable("x", {"extra": "kept", "values": "1 = yes\n0 = no", "definition": "d" * 1000})
    text = judge.describe(v)
    lines = text.splitlines()
    assert lines[0] == "- x"
    assert lines[1].startswith("    definition: ") and lines[1].endswith("…")       # long fields are cut
    assert len(lines[1]) == len("    definition: ") + judge.SPEC_CHARS
    assert lines[2:] == ["    values: 1 = yes 0 = no", "    extra: kept"]            # one line each, spec order
    assert judge.describe(AgentVariable("y")) == "- y\n    (no description given)"


def test_judge_names_retries_skipped_names(stub_server, synth_task):
    url, calls = stub_server
    cfg = judge.JudgeConfig(base_url=url, model="stub", extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    log = []
    variables = [AgentVariable("bmi_value", {"definition": "body-mass index at admission"}), "smoking", "late"]
    out = judge.judge_names(cfg, "question", synth_task.gold_variables(), variables, log)
    assert out["bmi_value"][0] == {"bmi"} and out["smoking"][0] == frozenset() and out["late"][0] == frozenset()
    assert len(calls) == 2 and calls[1]["messages"][1]["content"].count("\n- late") == 1
    assert "    definition: body-mass index at admission" in calls[0]["messages"][1]["content"]
    assert calls[0]["chat_template_kwargs"] == {"enable_thinking": False} and calls[0]["temperature"] == 0.0
    assert [entry["attempt"] for entry in log] == [0, 1]


def test_judge_names_retries_failed_batches_in_smaller_pieces(synth_task):
    """A server that cannot answer batches of more than two names as JSON: the retry splits them."""
    calls = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            names = [ln[2:] for ln in body["messages"][1]["content"].split("## Agent variables")[1].splitlines()
                     if ln.startswith("- ")]
            calls.append(len(names))
            content = ("not json" if len(names) > 2 else
                       json.dumps({"mappings": [{"agent_variable": n, "gold_keys": [], "rationale": "x"} for n in names]}))
            out = json.dumps({"choices": [{"message": {"role": "assistant", "content": content}}]}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        cfg = judge.JudgeConfig(base_url=f"http://127.0.0.1:{srv.server_address[1]}/v1", model="stub", batch_size=8)
        out = judge.judge_names(cfg, "q", synth_task.gold_variables(), [f"v{i}" for i in range(8)], [])
    finally:
        srv.shutdown()
    assert calls == [8, 2, 2, 2, 2] and len(out) == 8


def test_cli_judge_writes_mapping_and_audit_log(stub_server, make_run):
    import csv
    from medcurate.cli import main
    url, _ = stub_server
    run = make_run({"rep00": (["bmi_kg_m2", "smoking"], [["SYN001", 1, 0]], ("연구별 환자 ID", "bmi_kg_m2", "smoking"))})
    main(["judge", str(run), "--base-url", url, "--model", "stub"])
    rows = {r["agent_variable"]: r["gold_keys"] for r in csv.DictReader(open(run / "m1" / "judge.csv"))}
    assert rows == {"bmi_kg_m2": "bmi", "smoking": "none"}
    assert json.loads((run / "m1" / "judge_log" / "rep00.json").read_text())[0]["response"]
    with pytest.raises(SystemExit):                       # refuses to overwrite without --force
        main(["judge", str(run), "--base-url", url, "--model", "stub"])
