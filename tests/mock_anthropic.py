"""A scripted stand-in for the model server, for testing the harness end to end without a GPU.

Speaks just enough of the Anthropic Messages API (streaming and not, plus /v1/models) for Claude Code, and of the
OpenAI Chat Completions API (streaming) for Codex behind responses_bridge.py. In an
episode's first turn it calls the Bash tool with a pandas script that reads the synthetic BMI table from the raw
mount and writes the three contract files; once a tool result comes back it ends the turn. That exercises the raw
data mount, the agent's Python environment and the output directory in one step.

With MOCK_SCENARIO=workflow it plays both workflow stages: stage B's context names /workspace/input, so a request
that mentions it gets the stage-B script, any other the stage-A one. MOCK_SCENARIO=full writes all four files of
mode full (workflow "single"); MOCK_SCENARIO=table writes only curated_data.csv (workflow "vanilla").
GET /metrics serves vLLM-style counters that grow with every model request.

With MOCK_SCENARIO=subagents the first turn instead launches subagents through Claude Code's Agent tool: one per
built-in type and one per model alias, each asking for that alias explicitly. The dumped requests then show which
model names Claude Code sends for subagents. MOCK_SCENARIO=codex_subagents does the same for Codex (chat API): the
main agent spawns one subagent asking for another model and effort, waits for it, then writes curated_data.csv.

  python3 -I tests/mock_anthropic.py 18998 [served-model-name]
  MOCK_DUMP_DIR=/some/dir python3 -I tests/mock_anthropic.py 18998    # also save every request
"""

import http.server
import itertools
import json
import os
import sys

MODEL = sys.argv[2] if len(sys.argv) > 2 else "mock"
DUMP_DIR = os.environ.get("MOCK_DUMP_DIR")
COUNTER = itertools.count(1)
REQUESTS = [0]

SCRIPT = r"""python3 - <<'EOF'
import json, pathlib
import pandas as pd
out = pathlib.Path('/workspace/output'); out.mkdir(exist_ok=True)
df = pd.read_csv('/data/raw/BMI_synthetic.csv')
df = df[['연구별 환자 ID', 'BMI']].rename(columns={'BMI': 'bmi_kg_m2'})
df.to_csv(out / 'cohort.csv', index=False)
(out / 'variables.json').write_text(json.dumps([{'name': 'bmi_kg_m2', 'definition': 'body-mass index',
    'source': 'BMI_synthetic.csv: BMI', 'method': 'copied as is', 'values': 'kg/m2, numeric'}]))
(out / 'curation_log.md').write_text('mock agent: every patient in the BMI table, pandas ' + pd.__version__)
EOF"""

# mode select: variables only
SELECT_SCRIPT = r"""python3 - <<'EOF'
import json, pathlib
out = pathlib.Path('/workspace/output'); out.mkdir(exist_ok=True)
(out / 'variables.json').write_text(json.dumps([{'name': 'bmi', 'definition': 'body-mass index',
    'source': 'BMI_synthetic.csv: BMI', 'method': 'copied as is', 'values': 'kg/m2, numeric'}]))
(out / 'curation_log.md').write_text('mock agent: chose bmi')
EOF"""

# mode extract with given patients: one row per given patient, the listed columns (bmi filled, the rest empty)
EXTRACT_SCRIPT = r"""python3 - <<'EOF'
import json, pathlib
import pandas as pd
out = pathlib.Path('/workspace/output'); out.mkdir(exist_ok=True)
given = pd.read_csv('/data/given/patients.csv', dtype=str)
bmi = pd.read_csv('/data/raw/BMI_synthetic.csv', dtype=str)[['연구별 환자 ID', 'BMI']].rename(columns={'BMI': 'bmi'})
df = given.merge(bmi, how='left')
df['tumor_size'] = ''
df['recurrence'] = ''
df.to_csv(out / 'cohort.csv', index=False)
spec = {'definition': 'd', 'source': 's', 'method': 'm', 'values': 'v'}
(out / 'variables.json').write_text(json.dumps([{'name': n, **spec} for n in ('bmi', 'tumor_size', 'recurrence')]))
try:
    open('/data/given/patients.csv', 'a').write('x')
    ro = 'writable'
except OSError:
    ro = 'read-only'
(out / 'curation_log.md').write_text(f'mock agent: {len(given)} given patients, given file {ro}')
EOF"""
# workflow stage A: variables + criteria
STAGE_A_SCRIPT = r"""python3 - <<'EOF'
import json, pathlib
out = pathlib.Path('/workspace/output'); out.mkdir(exist_ok=True)
spec = {'definition': 'd', 'source': 'BMI_synthetic.csv', 'method': 'm', 'values': 'v'}
(out / 'variables.json').write_text(json.dumps([{'name': 'bmi', **spec}, {'name': 'height', **spec}]))
(out / 'criteria.json').write_text(json.dumps({
    'index_date': {'definition': 'first visit', 'source': 'BMI_synthetic.csv', 'method': 'm'},
    'inclusion': [{'id': 'I1', 'criterion': 'has a BMI record', 'source': 'BMI_synthetic.csv', 'rule': 'BMI present'}],
    'exclusion': []}))
(out / 'curation_log.md').write_text('mock agent: stage A')
EOF"""

# workflow stage B: the columns from the input variables file, every patient in the BMI table
STAGE_B_SCRIPT = r"""python3 - <<'EOF'
import json, pathlib
import pandas as pd
inp, out = pathlib.Path('/workspace/input'), pathlib.Path('/workspace/output')
names = [v['name'] for v in json.loads((inp / 'variables.json').read_text())]
crit = json.loads((inp / 'criteria.json').read_text())
df = pd.read_csv('/data/raw/BMI_synthetic.csv', dtype=str).rename(columns={'BMI': 'bmi'})
for n in names:
    if n not in df.columns:
        df[n] = ''
df[['연구별 환자 ID', *names]].to_csv(out / 'cohort.csv', index=False)
spec = {'definition': 'd', 'source': 's', 'method': 'm', 'values': 'v'}
(out / 'variables.json').write_text(json.dumps([{'name': n, **spec} for n in names]))
try:
    (inp / 'x').write_text('x')
    ro = 'writable'
except OSError:
    ro = 'read-only'
(out / 'curation_log.md').write_text(f'mock agent: stage B, {len(crit["inclusion"])} inclusion, input {ro}')
EOF"""
# mode full (workflow "single"): variables, criteria and the cohort in one session
FULL_SCRIPT = STAGE_A_SCRIPT.replace("(out / 'curation_log.md').write_text('mock agent: stage A')", """\
import pandas as pd
df = pd.read_csv('/data/raw/BMI_synthetic.csv', dtype=str).rename(columns={'BMI': 'bmi'})
df['height'] = ''
df[['연구별 환자 ID', 'bmi', 'height']].to_csv(out / 'cohort.csv', index=False)
(out / 'curation_log.md').write_text('mock agent: one session')""")
# mode table (workflow vanilla): only the curated table, in a shape the agent chose
TABLE_SCRIPT = r"""python3 - <<'EOF'
import pathlib
import pandas as pd
out = pathlib.Path('/workspace/output'); out.mkdir(exist_ok=True)
pd.read_csv('/data/raw/BMI_synthetic.csv', dtype=str).to_csv(out / 'curated_data.csv', index=False)
EOF"""
SCRIPTS = {"outputs": SCRIPT, "select": SELECT_SCRIPT, "extract": EXTRACT_SCRIPT, "full": FULL_SCRIPT,
           "table": TABLE_SCRIPT}


def codex_subagent_turn(req):
    """Main agent: spawn_agent (asking for another model and effort), wait_agent, the table script, done.
    Subagent (its task carries SUBAGENT_MARK): answer at once."""
    msgs = req.get("messages") or []
    users = " ".join(str(m.get("content")) for m in msgs if m.get("role") == "user")
    calls = [c["function"]["name"] for m in msgs for c in m.get("tool_calls") or []]
    if SUBAGENT_MARK in users:     # the subagent runs one shell command with its own tools, then answers
        if calls:
            return {"content": "subagent done: " + str(msgs[-1].get("content"))[-40:]}, "stop"
        names = {(t.get("function") or {}).get("name") for t in req.get("tools") or []}
        name, args = (("exec", {"input": 'text(await tools.exec_command({cmd: "ls /data/raw | wc -l"}))'})
                      if "exec" in names else ("exec_command", {"cmd": "ls /data/raw | wc -l"}))
        return {"tool_calls": [{"index": 0, "id": "call_sub", "type": "function", "function": {
            "name": name, "arguments": json.dumps(args)}}]}, "tool_calls"
    if not calls:
        name, args = "spawn_agent", {"message": f"{SUBAGENT_MARK}: count the raw files", "model": "gpt-6.1-sol",
                                     "reasoning_effort": "low"}
    elif calls[-1] == "spawn_agent":
        spawned = json.loads(msgs[-1]["content"])
        name, args = "wait_agent", {"targets": [spawned.get("agent_id") or spawned.get("id")], "timeout_ms": 60000}
    elif calls[-1] == "wait_agent":
        name, args = "exec_command", {"cmd": TABLE_SCRIPT}
    else:
        return {"content": "Done."}, "stop"
    return {"tool_calls": [{"index": 0, "id": f"call_{len(msgs)}", "type": "function",
                            "function": {"name": name, "arguments": json.dumps(args)}}]}, "tool_calls"


def workflow_script(req):
    return STAGE_B_SCRIPT if "/workspace/input" in json.dumps(req, ensure_ascii=False) else STAGE_A_SCRIPT


SCENARIO = os.environ.get("MOCK_SCENARIO", "outputs")
AGENT_TOOLS = ("Agent", "Task")
SUBAGENT_MARK = "MOCK-SUBAGENT"
SUBAGENT_TYPES = ("general-purpose", "Explore", "Plan")
MODEL_ALIASES = ("sonnet", "opus", "haiku", "fable")


def subagent_reply(req):
    tools = {t.get("name") for t in req.get("tools") or []}
    agent = next((n for n in AGENT_TOOLS if n in tools), None)
    body = json.dumps(req.get("messages", []), ensure_ascii=False)
    if agent is None or SUBAGENT_MARK in body or '"tool_result"' in body:
        return [{"type": "text", "text": "done"}], "end_turn"
    variants = [{"subagent_type": t} for t in SUBAGENT_TYPES]
    variants += [{"subagent_type": "general-purpose", "model": m} for m in MODEL_ALIASES]
    return [{"type": "tool_use", "id": f"toolu_mock_sub_{i}", "name": agent,
             "input": {"description": f"probe {i}", "prompt": f"{SUBAGENT_MARK} {i}: reply with the word done.", **v}}
            for i, v in enumerate(variants)], "tool_use"


def reply(req):
    if SCENARIO == "subagents":
        return subagent_reply(req)
    has_tool_result = any(isinstance(m.get("content"), list) and
                          any(b.get("type") == "tool_result" for b in m["content"]) for m in req.get("messages", []))
    if not req.get("tools") or has_tool_result:
        return [{"type": "text", "text": "Done."}], "end_turn"
    script = workflow_script(req) if SCENARIO == "workflow" else SCRIPTS[SCENARIO]
    return [{"type": "tool_use", "id": "toolu_mock_1", "name": "Bash",
             "input": {"command": script, "description": "Write the outputs"}}], "tool_use"


class Handler(http.server.BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/v1/models"):
            return self._json({"object": "list", "data": [{"id": MODEL, "object": "model"}]})
        if self.path == "/metrics":
            n = REQUESTS[0]
            body = (f'# HELP vllm:prompt_tokens_total x\nvllm:prompt_tokens_total{{model_name="{MODEL}"}} {100.0 * n}\n'
                    f'vllm:generation_tokens_total{{model_name="{MODEL}"}} {10.0 * n}\n'
                    f'vllm:prefix_cache_queries_total{{model_name="{MODEL}"}} {100.0 * n}\n'
                    f'vllm:prefix_cache_hits_total{{model_name="{MODEL}"}} {50.0 * n}\n'
                    f'vllm:request_success_total{{finished_reason="stop",model_name="{MODEL}"}} {float(n)}\n'
                    f'vllm:request_success_total{{finished_reason="length",model_name="{MODEL}"}} 0.0\n').encode()
            self.send_response(200)
            self.send_header("content-type", "text/plain")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        self._json({"error": "not found"}, 404)

    def do_POST(self):
        n = int(self.headers.get("content-length") or 0)
        req = json.loads(self.rfile.read(n) or b"{}")
        if DUMP_DIR:
            with open(os.path.join(DUMP_DIR, "req-%03d.json" % next(COUNTER)), "w") as f:
                json.dump({"path": self.path, "body": req}, f, indent=1, ensure_ascii=False)
        if "/count_tokens" in self.path:
            return self._json({"input_tokens": 1})
        REQUESTS[0] += 1
        if self.path.startswith("/v1/chat/completions"):
            return self.chat(req)
        if not self.path.startswith("/v1/messages"):
            return self._json({"error": "not found"}, 404)
        bad = [i for i, m in enumerate(req.get("messages", [])) if m.get("role") not in ("user", "assistant")]
        if bad:  # as strict as vLLM's Anthropic endpoint
            return self._json({"type": "error", "error": {"type": "invalid_request_error", "message":
                               f"messages[{bad[0]}].role: Input should be 'user' or 'assistant'"}}, 400)
        blocks, stop = reply(req)
        mid = f"msg_mock_{REQUESTS[0]}"          # one id per reply, as a real server gives
        if not req.get("stream"):
            return self._json({"id": mid, "type": "message", "role": "assistant", "model": MODEL,
                               "content": blocks, "stop_reason": stop, "stop_sequence": None,
                               "usage": {"input_tokens": 1, "output_tokens": 1}})
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("cache-control", "no-cache")
        self.end_headers()

        def event(name, data):
            self.wfile.write(f"event: {name}\ndata: {json.dumps(data)}\n\n".encode())
            self.wfile.flush()

        event("message_start", {"type": "message_start", "message": {
            "id": mid, "type": "message", "role": "assistant", "model": MODEL, "content": [],
            "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}})
        for i, b in enumerate(blocks):
            if b["type"] == "text":
                event("content_block_start", {"type": "content_block_start", "index": i,
                                              "content_block": {"type": "text", "text": ""}})
                event("content_block_delta", {"type": "content_block_delta", "index": i,
                                              "delta": {"type": "text_delta", "text": b["text"]}})
            else:
                event("content_block_start", {"type": "content_block_start", "index": i, "content_block": {
                    "type": "tool_use", "id": b["id"], "name": b["name"], "input": {}}})
                event("content_block_delta", {"type": "content_block_delta", "index": i, "delta": {
                    "type": "input_json_delta", "partial_json": json.dumps(b["input"])}})
            event("content_block_stop", {"type": "content_block_stop", "index": i})
        event("message_delta", {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
                                "usage": {"output_tokens": 1}})
        event("message_stop", {"type": "message_stop"})

    def chat(self, req):
        """OpenAI Chat Completions, streamed (Codex behind responses_bridge.py, OpenCode): first call the shell
        tool (Codex's exec_command or OpenCode's bash) with the scenario's script, then, after a tool result, finish."""
        if SCENARIO == "codex_subagents":
            delta, finish = codex_subagent_turn(req)
        elif req.get("messages") and req["messages"][-1].get("role") == "tool":
            delta, finish = {"content": "Done."}, "stop"
        else:
            script = workflow_script(req) if SCENARIO == "workflow" else SCRIPTS[SCENARIO]
            names = {(t.get("function") or {}).get("name") for t in req.get("tools") or []}
            name, args = (("exec_command", {"cmd": script}) if "exec_command" in names
                          else ("bash", {"command": script, "description": "Write the outputs"}))
            delta = {"tool_calls": [{"index": 0, "id": f"call_{len(req.get('messages', []))}", "type": "function",
                                     "function": {"name": name, "arguments": json.dumps(args)}}]}
            finish = "tool_calls"
        chunks = [{"choices": [{"delta": {"reasoning_content": "ok"}}]},
                  {"choices": [{"delta": delta, "finish_reason": finish}]},
                  {"choices": [], "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}]
        body = ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
