"""Real Claude Code and bubblewrap, with a local scripted Anthropic-compatible server."""

import http.server
import json
import threading

import mock_anthropic
import pytest
from conftest import have_sandbox_tools

from medcurate.config import load_local_env
from medcurate.evaluation.alignment import SYSTEM, MappingError
from medcurate.evaluation.claude import LocalClaude

load_local_env()


@pytest.mark.sandbox
@pytest.mark.skipif(not have_sandbox_tools(), reason="requires Claude Code and bubblewrap")
def test_no_agent_tools_or_external_model(tmp_path, monkeypatch):
    monkeypatch.setattr(mock_anthropic, "DUMP_DIR", str(tmp_path))
    monkeypatch.setattr(mock_anthropic, "MODEL", "arbitrary-local-name")
    # A wrong inherited endpoint must have no effect in the sandbox.
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:1")
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), mock_anthropic.Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with pytest.raises(MappingError, match="not served"):
                LocalClaude("unavailable", server.server_port)
            mapper = LocalClaude("arbitrary-local-name", server.server_port, timeout=45)
            assert mapper("Synthetic column description") == "Done."
        finally:
            server.shutdown()
            thread.join()
    calls = [json.loads(p.read_text()) for p in tmp_path.glob("req-*.json")]
    requests = [r["body"] for r in calls if r["path"].split("?")[0] == "/v1/messages"]
    [request] = requests
    assert request["model"] == "arbitrary-local-name" and request["temperature"] == 0
    assert not request.get("tools") and "effort" not in request.get("output_config", {})
    assert any(SYSTEM in block["text"] for block in request["system"])
    assert "Synthetic column description" in str(request["messages"])
