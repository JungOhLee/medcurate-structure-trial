from __future__ import annotations

import subprocess
from pathlib import Path

SANDBOX = Path(__file__).resolve().parents[1] / "sandbox"
ENTRY = "/opt/harness/episode.sh"   # every harness mounts its start script here
PROMPT = "/opt/episode/prompt.md"
LLM_URL = "http://127.0.0.1:8000"   # the relay inside the sandbox


class Harness:
    name = ""
    context_file = ""   # the instructions file the harness loads from the working directory
    protocol = ""       # model API it speaks: "anthropic", "responses" or "chat" (selects the host adapter)
    script = ""         # start script in medcurate/sandbox/, mounted at ENTRY

    def __init__(self, binary: Path, settings: dict):
        self.binary = Path(binary)
        self.settings = dict(settings)

    def mounts(self, ep: Path) -> list[str]:
        return ["--ro-bind", str(SANDBOX / self.script), ENTRY,
                "--ro-bind", str(ep / "prompt.md"), PROMPT]

    def prepare(self, ep: Path, model: str) -> None:
        """Write harness config files into the episode directory before the sandbox starts."""

    def env(self, model: str) -> dict[str, str]:
        raise NotImplementedError

    def proxy_env(self, model: str) -> dict[str, str]:
        """Environment for the host proxy or bridge."""
        return {}

    def summarize(self, ep: Path) -> dict:
        raise NotImplementedError

    def version(self) -> str:
        r = subprocess.run([str(self.binary), "--version"], capture_output=True, text=True)
        return (r.stdout or r.stderr).strip()

    def config(self) -> dict:
        return {"name": self.name, "binary": str(self.binary), "version": self.version(),
                "protocol": self.protocol, "settings": self.settings}
