"""Task definitions and local settings.

A task is a directory with a ``task.toml`` (see ``tasks/icc_recurrence/task.toml``), the user prompt, one file per
data-description level and the gold variable list. Paths to private data are never written into a task: task.toml
names environment variables (``${VAR}``), which come from the shell or from ``local/paths.env`` (git-ignored).
"""

from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCAL_ENV = REPO_ROOT / "local" / "paths.env"
_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def load_local_env(path: Path = LOCAL_ENV) -> None:
    """Read KEY=VALUE lines into os.environ without overriding variables that are already set.

    The file is also sourced by the Slurm scripts, so values are read as the shell would: an unquoted value ends at
    `` #`` (an inline comment), a quoted one at its closing quote.
    """
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        value = value.strip()
        if value[:1] in ("'", '"') and value.find(value[0], 1) > 0:
            value = value[1:value.find(value[0], 1)]
        else:
            value = re.sub(r"\s+#.*$", "", value)
        os.environ.setdefault(key, value)


def expand(value: str, what: str) -> str:
    """Substitute ${VAR}; fail with a clear message when a variable is unset."""
    def sub(m: re.Match) -> str:
        name = m.group(1)
        if name not in os.environ:
            raise SystemExit(f"{what}: environment variable {name} is not set (export it or add it to {LOCAL_ENV})")
        return os.environ[name]
    return _VAR.sub(sub, value)


def repo_path(value: str) -> Path:
    """A data path from settings: relative paths (e.g. data/<task>/raw) are relative to the repository root."""
    p = Path(value).expanduser()
    return p if p.is_absolute() else REPO_ROOT / p


def setting(name: str, default: str | None = None) -> str | None:
    """A machine-specific setting: environment (or local/paths.env) first, then the default."""
    return os.environ.get(name, default)


@dataclass(frozen=True)
class GoldVariable:
    key: str          # short stable id used in mappings, e.g. "ca19_9"
    column: str       # column name in the gold CSV
    group: str        # reporting group, e.g. "tumor_marker"
    definition: str = ""  # optional; shown to the agent with the label in mode "extract" (experiment B)


@dataclass(frozen=True)
class Contract:
    """What the agent must write under /workspace/output (the same for every task)."""
    variables_file: str
    cohort_file: str
    log_file: str
    id_column: str
    criteria_file: str = "criteria.json"
    curated_file: str = "curated_data.csv"   # mode table: the only output


@dataclass(frozen=True)
class GoldSpec:
    csv: str                       # may contain ${VAR}
    id_column: str
    include_column: str
    include_values: tuple[str, ...]
    exclude_values: tuple[str, ...]
    criteria: str | None = None    # gold eligibility criteria (JSON, relative to the task dir); not written yet


@dataclass(frozen=True)
class AgentDefaults:
    context: str                   # "claude_md": description in /workspace/CLAUDE.md; "prompt": prepended to the prompt
    max_turns: int
    timeout_s: int


@dataclass(frozen=True)
class Task:
    name: str
    dir: Path
    title: str
    prompt_file: Path
    descriptions: dict[str, Path]
    default_description: str
    raw_dir: str                   # host path, may contain ${VAR}; mounted read-only at raw_mount
    raw_mount: str
    contract: Contract
    gold: GoldSpec
    gold_variables_file: Path
    agent: AgentDefaults
    leakage_allow: tuple[str, ...]

    def raw_dir_path(self) -> Path:
        return repo_path(expand(self.raw_dir, f"task {self.name}: data.raw_dir"))

    def gold_csv_path(self) -> Path:
        return repo_path(expand(self.gold.csv, f"task {self.name}: gold.csv"))

    def gold_variables(self) -> list[GoldVariable]:
        data = tomllib.loads(self.gold_variables_file.read_text())
        out = [GoldVariable(v["key"], v["column"], v["group"], v.get("definition", "").strip())
               for v in data.get("variable", [])]
        keys = [v.key for v in out]
        if len(set(keys)) != len(keys):
            raise SystemExit(f"{self.gold_variables_file}: duplicate variable keys")
        return out

    def description_path(self, level: str) -> Path:
        if level not in self.descriptions:
            raise SystemExit(f"task {self.name} has no description level {level!r} "
                             f"(available: {', '.join(sorted(self.descriptions))})")
        return self.descriptions[level]


def resolve_task_dir(spec: str) -> Path:
    """A task directory path, or a task name under $MEDCUR_TASKS_DIR (default: <repo>/tasks)."""
    p = Path(spec)
    if (p / "task.toml").exists():
        return p.resolve()
    base = Path(setting("MEDCUR_TASKS_DIR", str(REPO_ROOT / "tasks")))
    if (base / spec / "task.toml").exists():
        return (base / spec).resolve()
    raise SystemExit(f"no task {spec!r}: expected a directory with task.toml, or a name under {base}")


def load_task(spec: str) -> Task:
    d = resolve_task_dir(spec)
    cfg = tomllib.loads((d / "task.toml").read_text())
    t, data, c, g, a = cfg["task"], cfg["data"], cfg.get("contract", {}), cfg["gold"], cfg.get("agent", {})
    descriptions = {level: d / rel for level, rel in t["descriptions"].items()}
    for level, path in descriptions.items():
        if not path.exists():
            raise SystemExit(f"task {t['name']}: description {level} missing ({path})")
    task = Task(
        name=t["name"], dir=d, title=t.get("title", t["name"]), prompt_file=d / t["prompt"],
        descriptions=descriptions, default_description=t.get("default_description", next(iter(descriptions))),
        raw_dir=data["raw_dir"], raw_mount=data.get("raw_mount", "/data/raw"),
        contract=Contract(variables_file=c.get("variables_file", "variables.json"),
                          cohort_file=c.get("cohort_file", "cohort.csv"),
                          log_file=c.get("log_file", "curation_log.md"),
                          id_column=c["id_column"],
                          criteria_file=c.get("criteria_file", "criteria.json"),
                          curated_file=c.get("curated_file", "curated_data.csv")),
        gold=GoldSpec(csv=g["csv"], id_column=g["id_column"], include_column=g["include_column"],
                      include_values=tuple(map(str, g.get("include_values", ["0"]))),
                      exclude_values=tuple(map(str, g.get("exclude_values", ["1"]))),
                      criteria=g.get("criteria")),
        gold_variables_file=d / g["variables"],
        agent=AgentDefaults(context=a.get("context", "claude_md"), max_turns=int(a.get("max_turns", 1000)),
                            timeout_s=int(a.get("timeout_s", 21600))),
        leakage_allow=tuple(cfg.get("leakage", {}).get("allow", [])),
    )
    if task.agent.context not in ("claude_md", "prompt"):
        raise SystemExit(f"task {task.name}: agent.context must be 'claude_md' or 'prompt'")
    return task
