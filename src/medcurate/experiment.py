"""Experiments: experiments/<name>.toml picks one config of each kind under configs/ plus the task settings, and
its [matrix] lists values per axis. Every combination is a cell, run as one job. Optional [[variant]] tables list
conditions (settings changed together, e.g. one axis at a time from the base): each matrix combination runs under each
variant, numbered variant by variant; an empty [[variant]] is the base.

Two layers: the workflow (configs/workflow/) is how the agent works: its stages and where each stage's prompt comes
from (key `prompt`: "request" for the researcher's request verbatim, or a meta-prompt config in configs/metaprompt/).
The setup (configs/harness/, configs/model/) is what runs it. Experiments vary the setup and keep the workflow fixed;
a matrix key is a config name ("harness", "model", "workflow") or a setting inside the setup ("harness.context_window",
"model.thinking").
"""

from __future__ import annotations

import itertools
import shlex
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path

from medcurate.config import REPO_ROOT
from medcurate.render import MODES

CONFIGS = REPO_ROOT / "configs"
KINDS = ("workflow", "harness", "model")
REQUEST = {"name": "request", "kind": "request"}   # the researcher's request verbatim, no meta-prompt
INPUT_NAMES = ("variables", "criteria")
TOP = {"task", "repeats", "sbatch_time", "judge_model", *KINDS}
REPEATS = 3                  # episodes per cell
JUDGE_MODEL = "qwen38_27b"   # one judge for every cell, so M1 is comparable across executor models


@dataclass(frozen=True)
class Stage:
    id: str
    mode: str
    inputs: dict[str, str]          # input name -> earlier stage id, or "gold"
    timeout_s: int | None = None


@dataclass(frozen=True)
class Cell:
    experiment: str
    index: int
    label: str
    task: str
    repeats: int
    sbatch_time: str
    judge_model: str
    stages: tuple[Stage, ...]
    workflow: dict
    harness: dict
    model: dict
    prompt: dict                    # REQUEST, or the meta-prompt config the workflow names

    def to_dict(self) -> dict:
        return asdict(self)


def load_config(kind: str, name: str) -> dict:
    path = CONFIGS / kind / f"{name}.toml"
    if not path.exists():
        raise SystemExit(f"no {kind} config {name!r} ({path})")
    return {"name": name, **tomllib.loads(path.read_text())}


def parse_stages(workflow: dict) -> tuple[Stage, ...]:
    stages, seen = [], set()
    for st in workflow.get("stage", []):
        sid, mode, inputs = st["id"], st["mode"], dict(st.get("inputs", {}))
        if mode not in MODES:
            raise SystemExit(f"workflow {workflow['name']}: stage {sid} has unknown mode {mode!r}")
        for name, src in inputs.items():
            if name not in INPUT_NAMES:
                raise SystemExit(f"workflow {workflow['name']}: stage {sid} has unknown input {name!r}")
            if src != "gold" and src not in seen:
                raise SystemExit(f"workflow {workflow['name']}: stage {sid} reads {name} from {src!r}, "
                                 "which is not an earlier stage")
        if mode == "stage_b" and set(inputs) != set(INPUT_NAMES):
            raise SystemExit(f"workflow {workflow['name']}: stage {sid} (stage_b) needs inputs {INPUT_NAMES}")
        stages.append(Stage(sid, mode, inputs, st.get("timeout_s")))
        seen.add(sid)
    if not stages:
        raise SystemExit(f"workflow {workflow['name']} has no stages")
    return tuple(stages)


def workflow_prompt(workflow: dict) -> dict:
    name = workflow.get("prompt", "request")
    if name == "request":
        return dict(REQUEST)
    cfg = load_config("metaprompt", name)
    if cfg.get("kind") != "llm":
        raise SystemExit(f"workflow {workflow['name']}: prompt {name!r} is not a meta-prompt config of kind llm")
    return cfg


def load_experiment(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists() and (REPO_ROOT / "experiments" / f"{path}.toml").exists():
        p = REPO_ROOT / "experiments" / f"{path}.toml"
    if not p.exists():
        raise SystemExit(f"no experiment {path!r}")
    exp = tomllib.loads(p.read_text())
    unknown = set(exp) - TOP - {"matrix", "variant"}
    if unknown:
        hint = " (the prompt source is the workflow's `prompt` key now)" if "metaprompt" in unknown else ""
        raise SystemExit(f"{p.name}: unknown keys {sorted(unknown)}{hint}")
    # experiments/<id>/matrix.toml is named after its folder; older experiments/<name>.toml after the file
    return {"name": p.parent.name if p.stem == "matrix" else p.stem, **exp}


def resolve(exp: dict, overrides: dict, index: int) -> Cell:
    base = {k: v for k, v in exp.items() if k not in ("matrix", "variant", "name")}
    base |= {k: v for k, v in overrides.items() if "." not in k}
    configs = {kind: load_config(kind, base[kind]) for kind in KINDS}
    for key, value in overrides.items():
        if "." in key:
            kind, setting = key.split(".", 1)
            if kind not in ("harness", "model"):
                raise SystemExit(f"{exp['name']}: matrix key {key!r} must start with harness. or model.")
            configs[kind][setting] = value
    label = ",".join(f"{k}={v}" for k, v in overrides.items()) or "base"
    return Cell(experiment=exp["name"], index=index, label=label, task=base["task"],
                repeats=int(base.get("repeats", REPEATS)),
                sbatch_time=base.get("sbatch_time", "20:00:00"), judge_model=base.get("judge_model", JUDGE_MODEL),
                stages=parse_stages(configs["workflow"]),
                workflow=configs["workflow"], harness=configs["harness"], model=configs["model"],
                prompt=workflow_prompt(configs["workflow"]))


def cells(path: str | Path) -> list[Cell]:
    exp = load_experiment(path)
    matrix = exp.get("matrix", {})
    axes = list(matrix)
    combos = list(itertools.product(*(matrix[a] for a in axes)))
    variants = exp.get("variant") or [{}]
    return [resolve(exp, {**dict(zip(axes, values)), **variant}, i)
            for i, (variant, values) in enumerate(itertools.product(variants, combos))]


def cell(path: str | Path, index: int) -> Cell:
    all_cells = cells(path)
    if not 0 <= index < len(all_cells):
        raise SystemExit(f"cell {index} out of range (0..{len(all_cells) - 1})")
    return all_cells[index]


def model_env(c: Cell) -> dict[str, str]:
    """What slurm/run_workflow.sbatch needs to serve the cell's model."""
    from medcurate.contract import JUDGED
    judge = load_config("model", c.judge_model)
    return {**serve_env(c.model), "JUDGE_SERVED": judge["served_name"], "JUDGE_MODEL": c.judge_model,
            "NEEDS_JUDGE": "1" if any(s.mode in JUDGED for s in c.stages) else "0",
            "TASK": c.task, "SBATCH_TIME": c.sbatch_time}


def serve_env(m: dict) -> dict[str, str]:
    onoff = lambda v: "on" if v else "off"  # noqa: E731
    return {"MODEL_ID": m["model_id"], "REVISION": m.get("revision", ""), "SERVED_MODEL_NAME": m["served_name"],
            "MAX_MODEL_LEN": str(m.get("max_model_len", 131072)), "TP": str(m.get("tensor_parallel", 1)),
            "THINKING": onoff(m.get("thinking", True)), "PREFIX_CACHE": onoff(m.get("prefix_caching", True)),
            "TOOL_CALL_PARSER": m.get("tool_call_parser", ""), "REASONING_PARSER": m.get("reasoning_parser", ""),
            "GRES": m.get("gres", "nvidia_h100_80gb_hbm3:2"), "VLLM_CONDA_ENV": m.get("vllm_env", "llm-endpoint"),
            "EXTRA_MODEL_ARGS": m.get("extra_args", "")}


def shell_exports(env: dict[str, str]) -> str:
    return "\n".join(f"export {k}={shlex.quote(v)}" for k, v in env.items())
