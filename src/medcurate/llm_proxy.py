"""Host-side HTTP proxy from the sandbox's unix socket to the model server, adapting Claude Code's requests.

Claude Code 2.1.x sends mid-conversation system messages (`role: "system"` inside `messages`, its
mid-conversation-system beta; disabling experimental betas does not turn it off). vLLM's Anthropic endpoint
accepts only user/assistant there, and Qwen3.x chat templates allow a system message only first. So each
such message is folded into the preceding user turn as a <system-reminder> text block, or becomes a user turn of
its own when none precedes it. Claude Code also sends `output_config.effort` ("high"), which vLLM >= 0.33 passes to
the chat template as `reasoning_effort`: Qwen3.8's template rejects "high" (HTTP 400) and GLM-5.2's maps it to High
instead of its default Max, while Codex and OpenCode send no effort. The proxy drops it, so every harness runs at
the model's own default. MEDCUR_SAMPLING (JSON, e.g. {"temperature": 0.0}) is put into every model request
(Anthropic /v1/messages, Chat /v1/chat/completions), replacing what the harness sent, so every harness samples alike;
unset, the server's generation defaults apply. Everything else passes through unchanged; responses, including SSE
streams, are copied back as they arrive. Standard library only.

  llm_proxy.py SOCKET_PATH HOST:PORT [LOG_FILE]
"""

import http.client
import http.server
import json
import os
import socketserver
import sys
import threading
import time

SAMPLED_PATHS = ("/v1/messages", "/v1/chat/completions")   # model requests (not count_tokens)
HOP_HEADERS = {"connection", "keep-alive", "proxy-connection", "transfer-encoding", "te", "trailer", "upgrade",
               "content-length", "host"}


def to_blocks(content):
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content or [] if isinstance(b, dict)]


def fix_request(body):
    """Return (body, number of changes): system messages folded into user turns, plus a dropped effort."""
    changes = 0
    oc = body.get("output_config")
    if isinstance(oc, dict) and "effort" in oc:
        body = {**body, "output_config": {k: v for k, v in oc.items() if k != "effort"}}
        if not body["output_config"]:
            del body["output_config"]
        changes += 1
    messages, folded = [], 0
    for m in body.get("messages") or []:
        if m.get("role") != "system":
            messages.append(m)
            continue
        text = "\n\n".join(b.get("text", "") for b in to_blocks(m.get("content")) if b.get("type") == "text")
        block = {"type": "text", "text": f"<system-reminder>\n{text}\n</system-reminder>"}
        if messages and messages[-1].get("role") == "user":
            messages[-1] = {**messages[-1], "content": to_blocks(messages[-1].get("content")) + [block]}
        else:
            messages.append({"role": "user", "content": [block]})
        folded += 1
    if folded:
        body = {**body, "messages": messages}
    return body, changes + folded


def with_sampling(body, sampling):
    """Return (body, 1 if changed): the sampling fields set as given."""
    if all(body.get(k) == v for k, v in sampling.items()):
        return body, 0
    return {**body, **sampling}, 1


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"  # close-delimited responses, so SSE streams pass through unbuffered
    upstream = None
    log_file = None
    sampling = {}
    log_lock = threading.Lock()

    def address_string(self):
        return "sandbox"

    def log_message(self, *args):
        pass

    def _proxy(self):
        n = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(n) if n else b""
        changed, path = 0, self.path.split("?")[0]
        if self.command == "POST" and body and (path.startswith("/v1/messages") or path in SAMPLED_PATHS):
            try:
                obj = json.loads(body)
                if path.startswith("/v1/messages"):
                    obj, changed = fix_request(obj)
                if path in SAMPLED_PATHS and self.sampling:
                    obj, n = with_sampling(obj, self.sampling)
                    changed += n
                if changed:
                    body = json.dumps(obj).encode()
            except ValueError:
                pass
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP_HEADERS}
        headers["content-length"] = str(len(body))
        t0, status = time.time(), None
        conn = http.client.HTTPConnection(*self.upstream, timeout=3600)
        try:
            conn.request(self.command, self.path, body=body, headers=headers)
            resp = conn.getresponse()
            status = resp.status
            self.send_response(resp.status, resp.reason)
            for k, v in resp.getheaders():
                if k.lower() not in HOP_HEADERS:
                    self.send_header(k, v)
            self.end_headers()
            while True:
                chunk = resp.read1(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except OSError as e:
            if status is None:
                status = f"upstream-error:{type(e).__name__}"
                try:
                    self.send_error(502, f"model server unreachable: {e}")
                except OSError:
                    pass
        finally:
            conn.close()
            if self.log_file:
                with self.log_lock, open(self.log_file, "a") as f:
                    f.write(f"{time.strftime('%H:%M:%S')} {self.command} {self.path} {status} "
                            f"changed={changed} {time.time() - t0:.1f}s\n")

    do_GET = do_POST = _proxy


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    sock, upstream = sys.argv[1], sys.argv[2]
    host, port = upstream.rsplit(":", 1)
    Handler.upstream = (host, int(port))
    Handler.log_file = sys.argv[3] if len(sys.argv) == 4 else None
    Handler.sampling = json.loads(os.environ.get("MEDCUR_SAMPLING") or "{}")
    if os.path.exists(sock):
        os.unlink(sock)
    with Server(sock, Handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
