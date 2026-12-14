"""Run a task: one sandboxed coding-agent episode per repeat, backed by a local model server.

Each episode gets a fresh workspace and HOME and runs in a bubblewrap sandbox that sees only the raw data
(read-only), the agent's Python environment (read-only), the episode workspace, and no network except a relay to
the model server. The gold table is never mounted: the runner refuses to start if the gold file lies inside
anything it mounts. The harness (medcurate.harness; Claude Code by default) reaches the model server through the
relay and a host proxy. A workflow stage may give each episode its own inputs (prompt, and for stage_b the earlier
stage's files, mounted read-only at render.INPUT_DIR).

Outputs in <runs_dir>/<name>/: run_config.json, proxy.log, episodes/<rep>/{prompt.md, trajectory.jsonl,
stderr.txt, workspace/ (CLAUDE.md, output/), home/, result.json}, results.jsonl, and for mode extract with a given
cohort given/patients.csv (the gold final cohort's IDs, mounted read-only; render.GIVEN_MOUNT). Rerunning the same name skips
episodes that already have result.json. The run directory holds patient data (the agent's trace and outputs),
so it is created with mode 700.
"""

from __future__ import annotations

import concurrent.futures
import csv
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from medcurate import __version__
from medcurate.config import REPO_ROOT, Task
from medcurate.contract import check_outputs, load_variables
from medcurate.harness import make_harness
from medcurate.harness.base import ENTRY, SANDBOX, Harness
from medcurate.harness.claude_code import MODEL_VARS, result_summary  # noqa: F401  (re-exported)
from medcurate.render import GIVEN_FILE, GIVEN_MOUNT, INPUT_DIR, OUTPUT_DIR, EpisodeInputs
from medcurate.usage import server_counters, stage_usage

PKG = Path(__file__).resolve().parent
PROXIES = {"anthropic": PKG / "llm_proxy.py", "chat": PKG / "llm_proxy.py", "responses": PKG / "responses_bridge.py"}


@dataclass
class RunSettings:
    task: Task
    inputs: EpisodeInputs
    name: str
    runs_dir: Path
    llm: str                      # model server HOST:PORT (Anthropic /v1/messages)
    model: str                    # served model name
    repeats: int
    parallel: int
    max_turns: int
    timeout_s: int
    max_output_tokens: int
    context_window: int | None    # told to Claude Code, which compacts before it; below the server's max_model_len
    claude: Path
    bwrap: Path
    python_env: Path
    extra_env: dict[str, str] = field(default_factory=dict)
    harness: Harness | None = None
    episode_inputs: dict[str, EpisodeInputs] | None = None   # per-episode prompt/context (workflow stages)
    input_dirs: dict[str, Path] | None = None                # per-episode read-only inputs (stage_b)
    sampling: dict = field(default_factory=dict)             # put into every model request ({}: server defaults)
    gres: str | None = None                                  # the model server's GPUs, for per-episode GPU-hours

    def __post_init__(self):
        if self.harness is None:
            self.harness = make_harness("claude_code", self.claude, {
                "max_turns": self.max_turns, "max_output_tokens": self.max_output_tokens,
                "context_window": self.context_window})

    @property
    def run_dir(self) -> Path:
        return self.runs_dir / self.name

    def inputs_of(self, ep_id: str) -> EpisodeInputs:
        return (self.episode_inputs or {}).get(ep_id, self.inputs)


def episode_ids(repeats: int) -> list[str]:
    return [f"rep{i:02d}" for i in range(repeats)]


def sandbox_argv(s: RunSettings, ep: Path, sock_dir: Path) -> list[str]:
    raw = s.task.raw_dir_path()
    given = ["--ro-bind", str(s.run_dir / "given"), GIVEN_MOUNT] if s.inputs.given_cohort else []
    inp = (s.input_dirs or {}).get(ep.name)
    inputs = ["--ro-bind", str(inp), INPUT_DIR] if inp else []
    return [str(s.bwrap), "--unshare-all", "--die-with-parent", "--new-session",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc",
            "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
            "--symlink", "usr/bin", "/bin", "--symlink", "usr/sbin", "/sbin",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--ro-bind", str(raw), s.task.raw_mount,
            "--ro-bind", str(s.python_env), str(s.python_env),
            "--ro-bind", str(SANDBOX / "relay.py"), "/opt/harness/relay.py",
            *s.harness.mounts(ep),
            "--bind", str(ep / "workspace"), "/workspace", *inputs,
            "--bind", str(ep / "home"), "/home/agent",
            "--bind", str(sock_dir), "/run/llm", *given,
            "--chdir", "/workspace", "/bin/bash", ENTRY]


def sandbox_env(s: RunSettings) -> dict[str, str]:
    """Everything the sandbox sees: bwrap passes its own environment through, so it gets only this."""
    env = {"HOME": "/home/agent", "PATH": f"{s.python_env}/bin:/usr/bin:/bin", "LANG": "C.UTF-8",
           "TMPDIR": "/tmp"}
    return {**env, **s.harness.env(s.model), **s.extra_env}


def find_bwrap(explicit: str | None, python_env: Path) -> Path | None:
    """The first bubblewrap that exists: --bwrap, $MEDCUR_BWRAP, the agent env's (environment.yml installs it),
    then bwrap on PATH. The GPU nodes run a different OS than the login node and have no system bwrap, so a path
    that is right on one machine can be missing on another."""
    from medcurate.config import setting
    for c in (explicit, setting("MEDCUR_BWRAP"), str(python_env / "bin" / "bwrap"), shutil.which("bwrap")):
        if c and Path(c).is_file():
            return Path(c).resolve()
    return None


def assert_gold_not_mounted(s: RunSettings) -> None:
    """The gold table must not be reachable from the sandbox."""
    try:
        gold = s.task.gold_csv_path().resolve()
    except SystemExit:
        return  # gold path not configured on this machine: nothing to leak
    mounted = [s.task.raw_dir_path().resolve(), s.python_env.resolve(), s.run_dir.resolve(), SANDBOX]
    for m in mounted:
        if gold == m or m in gold.parents:
            raise SystemExit(f"refusing to run: the gold file {gold} is inside {m}, which the sandbox can see")


def run_episode(s: RunSettings, ep_id: str, sock_dir: Path, env: dict[str, str]) -> dict:
    ep = s.run_dir / "episodes" / ep_id
    if (ep / "result.json").exists():
        return json.loads((ep / "result.json").read_text())
    if ep.exists():
        shutil.rmtree(ep)
    inputs = s.inputs_of(ep_id)
    input_dir = (s.input_dirs or {}).get(ep_id)
    (ep / "workspace" / Path(OUTPUT_DIR).name).mkdir(parents=True)
    if input_dir:
        (ep / "workspace" / Path(INPUT_DIR).name).mkdir()
    (ep / "home").mkdir()
    (ep / "prompt.md").write_text(inputs.prompt)
    if inputs.claude_md is not None:
        (ep / "workspace" / s.harness.context_file).write_text(inputs.claude_md)
    s.harness.prepare(ep, s.model)

    before = server_counters(s.llm) if s.parallel == 1 else None   # alone on the server: its usage is its own
    t0 = time.time()
    timed_out, exit_code = False, None
    with open(ep / "trajectory.jsonl", "w") as out, open(ep / "stderr.txt", "w") as err:
        try:
            p = subprocess.run(sandbox_argv(s, ep, sock_dir), env=env, stdin=subprocess.DEVNULL,
                               stdout=out, stderr=err, timeout=s.timeout_s)
            exit_code = p.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
    check = check_outputs(ep / "workspace" / Path(OUTPUT_DIR).name, s.task.contract, inputs.mode,
                          expected_variables(s.task, inputs.mode, input_dir))
    summary = s.harness.summarize(ep)
    result = {"episode": ep_id, "status": check.status, "contract": check.to_dict(),
              "exit_code": exit_code, "timed_out": timed_out, "seconds": round(time.time() - t0, 1), **summary,
              "other_models": [m for m in summary["models_used"] if m != s.model]}  # should stay empty
    if before is not None:
        result["server_usage"] = stage_usage(before, server_counters(s.llm), result["seconds"],
                                             {"gres": s.gres} if s.gres else {}, 1)
    (ep / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    return result


def expected_variables(task: Task, mode: str, input_dir: Path | None = None) -> list[str] | None:
    """The columns the agent was asked for: mode extract, the gold variable keys; stage_b, the names in its input
    variables file."""
    if mode == "extract":
        return [v.key for v in task.gold_variables()]
    if mode == "stage_b" and input_dir is not None:
        variables, _ = load_variables(input_dir / task.contract.variables_file)
        return [v.name for v in variables] if variables is not None else None
    return None


def write_given_cohort(s: RunSettings) -> int:
    """Mode extract with a given cohort: the gold final cohort's IDs, for the sandbox. Returns their number."""
    from medcurate.scoring.cohort import load_gold_cohort
    ids = sorted(load_gold_cohort(s.task).included)
    d = s.run_dir / "given"
    d.mkdir(exist_ok=True)
    with open(d / GIVEN_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([s.task.contract.id_column])
        w.writerows([i] for i in ids)
    return len(ids)


def check_model(llm: str, model: str) -> None:
    try:
        with urllib.request.urlopen(f"http://{llm}/v1/models", timeout=10) as r:
            served = [m.get("id") for m in json.load(r).get("data", [])]
    except OSError as e:
        raise SystemExit(f"model server {llm} unreachable: {e}")
    if model not in served:
        raise SystemExit(f"model {model!r} is not served at {llm} (served: {served})")


def start_host_proxy(llm: str, log_file: Path, protocol: str = "anthropic", env: dict[str, str] | None = None):
    """The host end of the sandbox's network path: unix socket -> model server, adapting requests to the server
    (llm_proxy.py for the Anthropic and Chat APIs, responses_bridge.py for the Responses API)."""
    sock_dir = Path(tempfile.mkdtemp(prefix="medcur-", dir="/tmp"))  # short: unix socket paths cap at 108 chars
    sock = sock_dir / "llm.sock"
    proc = subprocess.Popen([sys.executable, "-I", str(PROXIES[protocol]), str(sock), llm, str(log_file)],
                            env={**os.environ, **(env or {})})
    for _ in range(100):
        if sock.exists():
            return proc, sock_dir
        time.sleep(0.1)
    proc.kill()
    raise SystemExit("host proxy did not start")


def git_state() -> dict:
    def git(*args):
        r = subprocess.run(["git", "-C", str(REPO_ROOT), *args], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    commit = git("rev-parse", "HEAD")
    return {"commit": commit, "dirty": bool(git("status", "--porcelain")) if commit else None}


def run_config(s: RunSettings) -> dict:
    harness = s.harness.config()
    bwrap_version = subprocess.run([str(s.bwrap), "--version"], capture_output=True, text=True).stdout.strip()
    sha = ({e: i.sha256() for e, i in sorted(s.episode_inputs.items())} if s.episode_inputs
           else s.inputs.sha256())
    return {"task": s.task.name, "task_dir": str(s.task.dir), "description": s.inputs.description_level,
            "mode": s.inputs.mode, "given_cohort": s.inputs.given_cohort,
            "context_mode": "claude_md" if s.inputs.claude_md is not None else "prompt",
            "inputs_sha256": sha, "model": s.model, "llm": s.llm, "repeats": s.repeats,
            "max_turns": s.max_turns, "timeout_s": s.timeout_s, "max_output_tokens": s.max_output_tokens,
            "context_window": s.context_window, "sampling": s.sampling, "parallel": s.parallel, "harness": harness,
            "claude": harness["binary"], "claude_version": harness["version"],
            "bwrap": str(s.bwrap), "bwrap_version": bwrap_version, "python_env": str(s.python_env),
            "extra_env": s.extra_env,
            "medcurate_version": __version__, "git": git_state()}


# Settings that must not change when a run is resumed under the same name. Runs from before modes existed have
# no "mode"/"given_cohort" in run_config.json; they were curate runs without a given cohort.
FIXED_ON_RESUME = ("task", "description", "mode", "given_cohort", "context_mode", "inputs_sha256", "model",
                   "max_turns", "max_output_tokens", "context_window", "sampling")
RESUME_DEFAULTS = {"mode": "curate", "given_cohort": False, "sampling": {}}


def run(s: RunSettings) -> list[dict]:
    assert_gold_not_mounted(s)
    raw = s.task.raw_dir_path()
    if not raw.is_dir():
        raise SystemExit(f"raw data directory {raw} does not exist")
    for path, what in ((s.harness.binary, f"{s.harness.name} binary"), (s.bwrap, "bwrap"),
                       (s.python_env / "bin" / "python3", "agent Python environment")):
        if not path.exists():
            raise SystemExit(f"{what} not found: {path}")
    check_model(s.llm, s.model)

    s.runs_dir.mkdir(parents=True, exist_ok=True)
    s.run_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(s.run_dir, 0o700)
    config = run_config(s)
    cfg_path = s.run_dir / "run_config.json"
    if cfg_path.exists():
        old = json.loads(cfg_path.read_text())
        changed = [k for k in FIXED_ON_RESUME if old.get(k, RESUME_DEFAULTS.get(k)) != config.get(k)]
        if changed:
            raise SystemExit(f"{s.run_dir} was started with different {', '.join(changed)}; pick another --name")
    n_given = write_given_cohort(s) if s.inputs.given_cohort else None
    cfg_path.write_text(json.dumps({**config, "started": datetime.datetime.now().isoformat(timespec="seconds"),
                                    "slurm_job": os.environ.get("SLURM_JOB_ID"), "n_given_patients": n_given},
                                   indent=1, ensure_ascii=False) + "\n")
    ids = episode_ids(s.repeats)
    print(f"run {s.name}: task {s.task.name}, mode {s.inputs.mode}"
          + (f" ({n_given} given patients)" if n_given is not None else "")
          + f", description {s.inputs.description_level}, {len(ids)} episode(s), "
          f"model {s.model} at {s.llm}, {config['claude_version']}, parallel {s.parallel}", flush=True)

    proxy_env = {**s.harness.proxy_env(s.model), **({"MEDCUR_SAMPLING": json.dumps(s.sampling)} if s.sampling else {})}
    proxy, sock_dir = start_host_proxy(s.llm, s.run_dir / "proxy.log", s.harness.protocol, proxy_env)
    env = sandbox_env(s)
    results = {}
    try:
        with concurrent.futures.ThreadPoolExecutor(s.parallel) as pool:
            futures = {pool.submit(run_episode, s, e, sock_dir, env): e for e in ids}
            for i, fut in enumerate(concurrent.futures.as_completed(futures), 1):
                r = fut.result()
                results[r["episode"]] = r
                other = f" OTHER MODELS CALLED: {r['other_models']}" if r.get("other_models") else ""
                print(f"[{datetime.datetime.now():%H:%M:%S}] {i}/{len(ids)} {r['episode']} {r['status']} "
                      f"turns={r['num_turns']} subagents={r.get('subagents') or {}} {r['seconds']}s{other}",
                      flush=True)
    finally:
        proxy.kill()
        shutil.rmtree(sock_dir, ignore_errors=True)

    ordered = [results[e] for e in ids]
    with open(s.run_dir / "results.jsonl", "w") as f:
        for r in ordered:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("status:", dict(Counter(r["status"] for r in ordered)), f"-> {s.run_dir}", flush=True)
    return ordered
