"""Single-turn Claude Code in a fresh network namespace with only a loopback vLLM relay."""

from __future__ import annotations

import http.client
import json
import os
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import ClassVar

from medcurate import llm_proxy
from medcurate.harness.base import SANDBOX
from medcurate.harness.claude_code import ClaudeCode
from medcurate.runner import find_bwrap

from .alignment import SYSTEM, MappingError

_START = """
/usr/bin/python3 -I /opt/relay.py tcp-to-unix 8000 /run/model/proxy.sock </dev/null &
for i in $(seq 100); do
    (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null && break
    sleep 0.05
done
exec /opt/claude --bare --print --model "$ANTHROPIC_MODEL" --output-format json \
    --system-prompt "$EVAL_SYSTEM" --tools "" --strict-mcp-config --disable-slash-commands \
    --max-turns 1 --no-session-persistence
"""


def _check_model(port: int, model: str):
    if not 0 < port < 65536:
        raise ValueError("invalid loopback port")
    # No URL or requests proxy from the environment. Do not follow redirects.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        conn.request("GET", "/v1/models")
        response = conn.getresponse()
        if response.status != 200 or model not in {m["id"] for m in json.load(response)["data"]}:
            raise MappingError("requested model is not served on the local endpoint")
    finally:
        conn.close()


@contextmanager
def _proxy(port, model):
    class JudgeHandler(llm_proxy.Handler):
        upstream = ("127.0.0.1", port)
        sampling: ClassVar = {"temperature": 0.0, "model": model}

        def do_POST(self):
            if self.path.split("?")[0] not in {"/v1/messages", "/v1/messages/count_tokens"}:
                self.send_error(403)
                return
            super().do_POST()

        def do_GET(self):
            self.send_error(403)

    with tempfile.TemporaryDirectory() as home:
        sock = str(Path(home) / "proxy.sock")
        if len(os.fsencode(sock)) >= 108:
            raise OSError("choose a shorter, private TMPDIR for the Unix socket")
        with llm_proxy.Server(sock, JudgeHandler) as server:
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
            thread.start()
            try:
                yield home
            finally:
                server.shutdown()
                thread.join()


class LocalClaude:
    """The caller supplies a served name. Existing server configs can also be used via Slurm."""

    def __init__(self, model, port, *, revision="", timeout=600):
        self.model, self.port, self.timeout = model, port, timeout
        self.bwrap = find_bwrap(None, Path(os.getenv("MEDCUR_PYTHON_ENV", "/nonexistent")))
        binary = Path(os.environ["MEDCUR_CLAUDE_BIN"]).resolve()
        if not self.bwrap or not binary.is_file():
            raise MappingError("Claude Code and bubblewrap are required for local alignment")
        _check_model(port, model)
        self.harness = ClaudeCode(binary, {"max_output_tokens": 24576, "max_turns": 1, "subagents": False})
        self.identity = {"harness": "claude_code", "version": self.harness.version(), "model": model,
                         "revision": revision, "temperature": 0, "max_output_tokens": 24576}

    def __call__(self, prompt: str) -> str:
        env = {"HOME": "/tmp", "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "TMPDIR": "/tmp",
               "EVAL_SYSTEM": SYSTEM, "ANTHROPIC_API_KEY": "local", **self.harness.env(self.model)}
        with _proxy(self.port, self.model) as sock_dir:
            # The model sees stdin (column profiles) only. No data/workspace/home mounts.
            cmd = [str(self.bwrap), "--unshare-all", "--die-with-parent", "--new-session",
                   "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                   "--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                   "--ro-bind", str(SANDBOX / "relay.py"), "/opt/relay.py",
                   "--ro-bind", str(self.harness.binary), "/opt/claude", "--ro-bind", sock_dir, "/run/model",
                   "--chdir", "/tmp", "/bin/bash", "-c", _START]
            try:
                result = subprocess.run(cmd, check=False, env=env, input=prompt.encode(), capture_output=True, timeout=self.timeout)
            except subprocess.TimeoutExpired as exc:
                raise MappingError("local Claude Code timed out") from exc
        if result.returncode:
            raise MappingError(f"local Claude Code exited {result.returncode}")
        try:
            event = json.loads(result.stdout)
        except ValueError as exc:
            raise MappingError("Claude Code returned an invalid envelope") from exc
        if (not isinstance(event, dict) or event.get("is_error") or event.get("subtype") != "success"
                or not isinstance(event.get("result"), str)):
            raise MappingError("Claude Code did not return an answer")
        return event["result"]
