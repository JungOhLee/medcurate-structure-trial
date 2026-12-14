"""Host-side bridge from the sandbox's unix socket to the model server for Codex: OpenAI Responses API in, Chat
Completions out. Ported from the Codex experiments (guide repository, branch exp/qwen38-codex-harness,
experiments/common/responses_bridge.py) and changed to serve a unix socket and use the standard library only.

Why: Codex CLI 0.16x speaks only the Responses API. vLLM 0.19's own /v1/responses fails with Codex + Qwen3.8:
Codex sends `developer` messages, which Qwen3.x chat templates reject after the first system message (HTTP 400 on
every turn), a function_call -> function_call_output round trip returned an empty answer, and tool arguments came
back untyped. vLLM's /v1/chat/completions handles Qwen tool calls correctly, so each request is translated:
  request : Responses `input` items -> chat `messages`. Leading developer/system messages merge into one system
            message, later ones become user messages; reasoning items go back as `reasoning_content`;
            function_call / function_call_output -> assistant tool_calls / tool messages; function tools are
            kept, and those inside a `namespace` tool (Codex's subagent tools) are flattened into plain functions.
            A subagent gets its tools as an `additional_tools` input item, among them a `custom` (free-text) tool,
            `exec`; it becomes a function with one string argument `input`, and custom_tool_call items map like
            function calls.
            `text.format` (codex --output-schema) becomes an instruction, not guided decoding.
  response: one streamed chat completion -> Responses SSE events; a call to a flattened tool gets its namespace
            back, a call to a custom tool comes back as custom_tool_call. Every request goes to the served model
            at one reasoning effort (env below), whatever model or effort Codex asks for, so subagents run on the
            same model and settings as the main agent.
Every call goes to <log dir>/bridge_logs/<session>.jsonl (messages, reasoning, content, tool calls, usage, latency)
and one line per request to the proxy log, as llm_proxy.py writes it.

  responses_bridge.py SOCKET_PATH HOST:PORT LOG_FILE
  env MEDCUR_MAX_TOKENS (default 32768), MEDCUR_SAMPLING (JSON, e.g. {"temperature": 0.0}, set from the model
  config; default: none, so the server's generation defaults apply), MEDCUR_SERVED_MODEL, MEDCUR_REASONING_EFFORT
  (default: none, so the chat template's default applies)
"""

import base64
import http.client
import http.server
import json
import os
import socketserver
import sys
import threading
import time
import uuid
from pathlib import Path

REASONING_PREFIX = "qwen-reasoning-v1:"
EFFORT_MAP = {"none": "low", "minimal": "low", "low": "low", "medium": "medium", "high": "xhigh", "xhigh": "xhigh"}


def _text_of(content) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    parts = []
    for c in content:
        if isinstance(c, dict):
            if c.get("type") in ("input_text", "output_text", "text", "summary_text", "reasoning_text"):
                parts.append(c.get("text", ""))
            elif c.get("type") in ("input_image", "image_url"):
                parts.append("[image omitted]")
        elif isinstance(c, str):
            parts.append(c)
    return "\n".join(p for p in parts if p)


def _reasoning_of(item: dict) -> str:
    enc = item.get("encrypted_content") or ""
    if enc.startswith(REASONING_PREFIX):
        return base64.b64decode(enc[len(REASONING_PREFIX):]).decode("utf-8", "replace")
    return _text_of(item.get("content")) or _text_of(item.get("summary"))


def responses_to_chat(body: dict) -> tuple[list[dict], list[dict], dict]:
    """(messages, tools, extra) for a chat.completions request."""
    empty = {"type": "object", "properties": {}}
    system_parts: list[str] = []
    if body.get("instructions"):
        system_parts.append(body["instructions"])
    messages: list[dict] = []
    seen_conversation = False
    pending_reasoning: list[str] = []
    cur: dict | None = None
    tools, namespaces, custom, dropped = [], {}, set(), []

    def add_tools(group: list[dict]):
        for t in group:
            for f in (t.get("tools") or []) if t.get("type") == "namespace" else [t]:
                if f.get("type") == "function":
                    params = f.get("parameters") or empty
                elif f.get("type") == "custom":
                    params = {"type": "object", "required": ["input"], "properties": {"input": {
                        "type": "string", "description": "The tool's raw input text, as its description says."}}}
                    custom.add(f["name"])
                else:
                    dropped.append(f"{f.get('type')}:{f.get('name')}")
                    continue
                tools.append({"type": "function", "function": {"name": f["name"],
                                                               "description": f.get("description", ""),
                                                               "parameters": params}})
                if t.get("type") == "namespace":
                    namespaces[f["name"]] = t["name"]

    def close():
        nonlocal cur
        if cur is not None:
            messages.append(cur)
            cur = None

    def assistant() -> dict:
        nonlocal cur
        if cur is None:
            cur = {"role": "assistant", "content": ""}
            if pending_reasoning:
                cur["reasoning_content"] = "\n".join(pending_reasoning)
                pending_reasoning.clear()
        return cur

    for item in body.get("input") or []:
        if isinstance(item, str):
            item = {"type": "message", "role": "user", "content": item}
        t = item.get("type", "message")
        if t == "message":
            role, text = item.get("role"), _text_of(item.get("content"))
            if role in ("developer", "system"):
                if not seen_conversation:
                    system_parts.append(text)
                else:
                    close()
                    messages.append({"role": "user", "content": f"<developer_message>\n{text}\n</developer_message>"})
            elif role == "user":
                close()
                seen_conversation = True
                messages.append({"role": "user", "content": text})
            elif role == "assistant":
                seen_conversation = True
                a = assistant()
                a["content"] = (a["content"] + "\n" + text).strip() if a["content"] else text
        elif t == "reasoning":
            close()
            if r := _reasoning_of(item):
                pending_reasoning.append(r)
        elif t in ("function_call", "custom_tool_call"):
            seen_conversation = True
            args = (item.get("arguments") or "{}") if t == "function_call" else json.dumps({"input": item.get("input")})
            assistant().setdefault("tool_calls", []).append({
                "id": item.get("call_id") or item.get("id"), "type": "function",
                "function": {"name": item.get("name"), "arguments": args}})
        elif t == "additional_tools":     # a subagent's tools come as an input item, not in body["tools"]
            add_tools(item.get("tools") or [])
        elif t in ("function_call_output", "custom_tool_call_output"):
            close()
            out = item.get("output")
            messages.append({"role": "tool", "tool_call_id": item.get("call_id"),
                             "content": out if isinstance(out, str) else _text_of(out)})
        else:
            close()
            messages.append({"role": "user", "content": f"<{t}>\n{json.dumps(item)[:4000]}\n</{t}>"})
    close()

    fmt = (body.get("text") or {}).get("format") or {}
    if fmt.get("type") == "json_schema":
        system_parts.append("## Final answer format\nWhen you have finished the task, your final message must be ONLY "
                            "a JSON object (no prose, no code fences) that validates against this JSON Schema:\n"
                            + json.dumps(fmt.get("schema"), indent=1))
    if system_parts:
        messages.insert(0, {"role": "system", "content": "\n\n".join(p for p in system_parts if p)})
    add_tools(body.get("tools") or [])
    return messages, tools, {"namespaces": namespaces, "custom": custom, "dropped_tools": dropped}


def _new_id(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:24]


class Completion:
    """One upstream chat completion, accumulated from its stream."""

    def __init__(self):
        self.reasoning, self.content, self.calls = [], [], {}
        self.finish = self.usage = self.error = None
        self.retried_without_max_tokens = False

    def add_chunk(self, chunk: dict):
        if chunk.get("usage"):
            self.usage = chunk["usage"]
        for ch in chunk.get("choices") or []:
            d = ch.get("delta") or {}
            if rc := d.get("reasoning_content") or d.get("reasoning"):
                self.reasoning.append(rc)
            if d.get("content"):
                self.content.append(d["content"])
            for tc in d.get("tool_calls") or []:
                slot = self.calls.setdefault(tc.get("index", 0), {"id": None, "name": "", "arguments": ""})
                slot["id"] = tc.get("id") or slot["id"]
                fn = tc.get("function") or {}
                slot["name"] += fn.get("name") or ""
                slot["arguments"] += fn.get("arguments") or ""
            self.finish = ch.get("finish_reason") or self.finish

    def output_items(self, namespaces: dict, custom: set) -> list[dict]:
        reasoning, content = "".join(self.reasoning), "".join(self.content)
        items = []
        if reasoning:
            items.append({"type": "reasoning", "id": _new_id("rs_"), "summary": [],
                          "content": [{"type": "reasoning_text", "text": reasoning}],
                          "encrypted_content": REASONING_PREFIX + base64.b64encode(reasoning.encode()).decode()})
        if content.strip():
            items.append({"type": "message", "id": _new_id("msg_"), "role": "assistant", "status": "completed",
                          "content": [{"type": "output_text", "text": content, "annotations": []}]})
        for _, c in sorted(self.calls.items()):
            ns = {"namespace": namespaces[c["name"]]} if c["name"] in namespaces else {}
            call_id = c["id"] or _new_id("call_")
            if c["name"] in custom:
                try:
                    text = json.loads(c["arguments"] or "{}").get("input", "")
                except (ValueError, AttributeError):
                    text = c["arguments"]
                items.append({"type": "custom_tool_call", "id": _new_id("ctc_"), "status": "completed",
                              "call_id": call_id, "name": c["name"], "input": text, **ns})
            else:
                items.append({"type": "function_call", "id": _new_id("fc_"), "status": "completed",
                              "call_id": call_id, "name": c["name"], "arguments": c["arguments"] or "{}", **ns})
        return items

    def responses_usage(self) -> dict:
        u = self.usage or {}
        cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
        return {"input_tokens": u.get("prompt_tokens", 0), "input_tokens_details": {"cached_tokens": cached},
                "output_tokens": u.get("completion_tokens", 0), "output_tokens_details": {"reasoning_tokens": 0},
                "total_tokens": u.get("total_tokens", 0)}


class Bridge:
    def __init__(self, upstream: tuple[str, int], log_file: Path, max_tokens: int | None, sampling: dict,
                 model: str | None = None, effort: str | None = None):
        self.upstream, self.log_file, self.max_tokens, self.sampling = upstream, log_file, max_tokens, sampling
        self.model, self.effort = model, EFFORT_MAP.get(effort, "xhigh") if effort else None
        self.log_dir = log_file.parent / "bridge_logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()

    def log(self, session: str, rec: dict, line: str):
        with self.lock:
            with open(self.log_dir / f"{session}.jsonl", "a") as f:
                f.write(json.dumps(rec, default=str, ensure_ascii=False) + "\n")
            with open(self.log_file, "a") as f:
                f.write(line + "\n")

    def chat_request(self, body: dict, messages: list[dict], tools: list[dict], extra: dict) -> dict:
        req = {"model": self.model or body.get("model"), "messages": messages, "stream": True,
               "stream_options": {"include_usage": True}, **self.sampling}
        if self.max_tokens:
            req["max_tokens"] = self.max_tokens
        if tools:
            req["tools"] = tools
            req["tool_choice"] = body["tool_choice"] if isinstance(body.get("tool_choice"), str) else "auto"
            req["parallel_tool_calls"] = bool(body.get("parallel_tool_calls", True))
        if self.effort:
            req["chat_template_kwargs"] = {"reasoning_effort": self.effort}
        return req

    def stream_upstream(self, h, req: dict) -> tuple[Completion, int | str]:
        out, last_ping = Completion(), time.time()
        for attempt in range(2):
            conn = http.client.HTTPConnection(*self.upstream, timeout=3600)
            try:
                conn.request("POST", "/v1/chat/completions", body=json.dumps(req).encode(),
                             headers={"content-type": "application/json"})
                r = conn.getresponse()
                if r.status != 200:
                    msg = r.read().decode(errors="replace")
                    # prompt + max_tokens > max_model_len: retry once without max_tokens (output stays bounded by
                    # the remaining context, which is smaller than max_tokens here)
                    if r.status == 400 and attempt == 0 and req.get("max_tokens") and "maximum context length" in msg:
                        req.pop("max_tokens")
                        out.retried_without_max_tokens = True
                        continue
                    out.error = {"code": f"upstream_{r.status}", "message": msg[:2000]}
                    return out, r.status
                for raw in r:
                    if time.time() - last_ping > 10:
                        h.keepalive()
                        last_ping = time.time()
                    line = raw.decode(errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    out.add_chunk(json.loads(data))
                return out, 200
            except (BrokenPipeError, ConnectionResetError):
                raise
            except Exception as e:  # noqa: BLE001  (network, timeout, bad stream)
                out.error = {"code": "bridge_upstream_exception", "message": f"{type(e).__name__}: {e}"}
                return out, f"upstream-error:{type(e).__name__}"
            finally:
                conn.close()
        return out, 400

    def handle(self, h, body: dict):
        session = h.headers.get("session-id") or h.headers.get("x-client-request-id") or "nosession"
        t0 = time.time()
        messages, tools, extra = responses_to_chat(body)
        req = self.chat_request(body, messages, tools, extra)
        resp = {"id": "resp_" + uuid.uuid4().hex, "object": "response", "model": body.get("model")}
        h.send_response(200)
        h.send_header("content-type", "text/event-stream")
        h.send_header("cache-control", "no-cache")
        h.send_header("connection", "close")
        h.end_headers()
        h.sse("response.created", {"response": {**resp, "status": "in_progress", "output": []}})
        c, status = self.stream_upstream(h, req)
        if c.error:
            h.sse("response.failed", {"response": {"id": resp["id"], "object": "response", "status": "failed",
                                                   "error": c.error}})
        else:
            items = c.output_items(extra["namespaces"], extra["custom"])
            for i, it in enumerate(items):
                h.sse("response.output_item.added", {"output_index": i, "item": it})
                if it["type"] == "message":
                    h.sse("response.output_text.delta", {"item_id": it["id"], "output_index": i, "content_index": 0,
                                                         "delta": it["content"][0]["text"]})
                h.sse("response.output_item.done", {"output_index": i, "item": it})
            h.sse("response.completed", {"response": {**resp, "status": "completed", "output": items,
                                                      "usage": c.responses_usage()}})
        dt = time.time() - t0
        self.log(session, {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "latency_s": round(dt, 2), "model": req["model"],
            "requested": {"model": body.get("model"), "effort": (body.get("reasoning") or {}).get("effort")},
            "n_messages": len(messages), "messages": messages, "tools": [t["function"]["name"] for t in tools],
            "dropped_tools": extra["dropped_tools"],
            "chat_template_kwargs": req.get("chat_template_kwargs"), "finish_reason": c.finish, "usage": c.usage,
            "retried_without_max_tokens": c.retried_without_max_tokens, "reasoning": "".join(c.reasoning),
            "content": "".join(c.content), "tool_calls": list(c.calls.values()), "error": c.error},
            f"{time.strftime('%H:%M:%S')} POST /v1/responses {status} session={session} {dt:.1f}s")


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    bridge: Bridge = None

    def address_string(self):
        return "sandbox"

    def log_message(self, *a):
        pass

    def sse(self, event: str, data: dict):
        self.wfile.write(f"event: {event}\ndata: {json.dumps({'type': event, **data})}\n\n".encode())
        self.wfile.flush()

    def keepalive(self):
        self.wfile.write(b": keepalive\n\n")
        self.wfile.flush()

    def do_GET(self):
        conn = http.client.HTTPConnection(*self.bridge.upstream, timeout=30)
        try:
            conn.request("GET", self.path)
            r = conn.getresponse()
            data = r.read()
            self.send_response(r.status)
            self.send_header("content-type", r.getheader("content-type", "application/json"))
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        finally:
            conn.close()

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
        if not self.path.split("?")[0].rstrip("/").endswith("/responses"):
            self.send_error(404)
            return
        try:
            self.bridge.handle(self, body)
        except (BrokenPipeError, ConnectionResetError):
            self.bridge.log(self.headers.get("session-id") or "nosession",
                            {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "error": {"code": "client_disconnected"}},
                            f"{time.strftime('%H:%M:%S')} POST /v1/responses client-disconnected")


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    sock, upstream, log_file = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    host, port = upstream.rsplit(":", 1)
    max_tokens = int(os.environ.get("MEDCUR_MAX_TOKENS") or 32768)
    sampling = json.loads(os.environ.get("MEDCUR_SAMPLING") or "{}")
    Handler.bridge = Bridge((host, int(port)), log_file, max_tokens, sampling,
                            os.environ.get("MEDCUR_SERVED_MODEL"), os.environ.get("MEDCUR_REASONING_EFFORT"))
    if os.path.exists(sock):
        os.unlink(sock)
    with Server(sock, Handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
