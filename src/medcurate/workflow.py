"""Run one cell of an experiment: each stage's prompts (the request, or the saved meta-prompt sets), then each stage
as a run of sandboxed episodes (runner.run) under <run>/stages/<stage id>/, so check, judge, score and trace work on
a stage as on any run.

Repeats run one at a time by default (parallel 1), so the model server serves one episode at a time and each
episode's time, GPU-hours and tokens are its own. Usage (medcurate.usage): the model server's counters are read before
and after each stage (workflow.json, usage) and, when episodes run one at a time, each episode (its result.json,
server_usage). The model config's sampling (e.g. temperature 0) goes into every model request of every harness.

A stage's inputs come from an earlier stage's outputs of the same repeat, or from gold. They are copied into
<stage>/inputs/<repeat>/ and mounted read-only at render.INPUT_DIR. A repeat whose earlier stage left no valid input
is skipped in the later stage (status skipped_missing_input).
"""

from __future__ import annotations

import datetime
import json
import os
import shutil
import time
from pathlib import Path

from medcurate import metaprompt
from medcurate.config import Task, expand, load_task, repo_path
from medcurate.contract import load_criteria, load_variables
from medcurate.experiment import Cell, Stage
from medcurate.harness import make_harness
from medcurate.render import NO_DESCRIPTION, OUTPUT_DIR, build_inputs
from medcurate.runner import RunSettings, episode_ids, git_state, run
from medcurate.usage import SUMMED, parse_counters, server_counters, stage_usage  # noqa: F401

HARNESS_KEYS = {"name", "harness", "binary", "version", "timeout_s", "work_notes", "description"}
SKIPPED = "skipped_missing_input"


def input_files(task: Task) -> dict[str, str]:
    return {"variables": task.contract.variables_file, "criteria": task.contract.criteria_file}


def gold_input(task: Task, name: str, dest: Path) -> str | None:
    if name == "variables":
        rows = [{"name": v.key, "definition": v.column + (f". {v.definition}" if v.definition else "")}
                for v in task.gold_variables()]
        dest.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
        return None
    if not task.gold.criteria:
        return f"task {task.name} has no gold criteria yet"
    src = task.dir / task.gold.criteria
    if not src.exists():
        return f"gold criteria file {src} missing"
    shutil.copyfile(src, dest)
    return None


def prepare_inputs(task: Task, stage: Stage, run_dir: Path, ep_id: str) -> tuple[Path, list[str]]:
    d = run_dir / "stages" / stage.id / "inputs" / ep_id
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    files, problems = input_files(task), []
    for name, src in stage.inputs.items():
        dest = d / files[name]
        if src == "gold":
            if problem := gold_input(task, name, dest):
                problems.append(problem)
            continue
        out = run_dir / "stages" / src / "episodes" / ep_id / "workspace" / Path(OUTPUT_DIR).name / files[name]
        data, problem = (load_variables if name == "variables" else load_criteria)(out)
        if data is None:
            problems.append(f"stage {src} {files[name]}: {problem}")
        else:
            shutil.copyfile(out, dest)
    return d, problems


def write_skipped(stage_dir: Path, ep_id: str, problems: list[str]) -> None:
    ep = stage_dir / "episodes" / ep_id
    ep.mkdir(parents=True, exist_ok=True)
    (ep / "result.json").write_text(json.dumps(
        {"episode": ep_id, "status": SKIPPED, "problems": problems, "seconds": 0, "num_turns": None,
         "models_used": [], "other_models": [], "subagents": None}, indent=1) + "\n")


def build_harness(cell: Cell):
    h = cell.harness
    binary = repo_path(expand(h["binary"], f"harness {h['name']}: binary"))
    harness = make_harness(h["harness"], binary, {k: v for k, v in h.items() if k not in HARNESS_KEYS})
    if binary.exists() and h.get("version") and h["version"] not in harness.version():
        raise SystemExit(f"harness {h['name']}: expected version {h['version']}, {binary} is {harness.version()}")
    return harness


def run_workflow(cell: Cell, *, llm: str, name: str, runs_dir: Path, python_env: Path, bwrap: Path,
                 repeats: int | None = None, parallel: int | None = None) -> dict:
    task = load_task(cell.task)
    ids = episode_ids(repeats or cell.repeats)
    stage_ids = [s.id for s in cell.stages]
    run_dir = runs_dir / name
    run_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(run_dir, 0o700)
    record_path = run_dir / "workflow.json"
    old = {}
    if record_path.exists():
        old = json.loads(record_path.read_text())
        if old["cell"] != json.loads(json.dumps(cell.to_dict())) or old["episodes"] != ids:
            raise SystemExit(f"{run_dir} was started with a different cell or repeats; pick another --name")
    record = {"cell": cell.to_dict(), "episodes": ids, "llm": llm, "git": git_state(),
              "started": datetime.datetime.now().isoformat(timespec="seconds"),
              "slurm_job": os.environ.get("SLURM_JOB_ID"), "stages": {}, "usage": old.get("usage", {})}
    record_path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")

    prompts = metaprompt.read_prompts(run_dir, stage_ids, ids)
    if prompts is None:
        mp, wf = cell.prompt, cell.workflow["name"]
        prompts = metaprompt.stage_prompts(mp, task, wf, stage_ids, ids)
        if mp.get("kind") == "llm":   # the request verbatim is in each episode's prompt.md already
            metaprompt.write_prompts(run_dir, mp, prompts, metaprompt.saved_dir(task, wf))

    harness = build_harness(cell)
    hs = harness.settings
    notes = bool(cell.harness.get("work_notes", False))
    level = cell.harness.get("description", NO_DESCRIPTION)     # data description: off unless a level is named
    if os.environ.get("MEDCUR_SERVER_START_S"):   # summed over the starts of a resumed run, like the stages
        record["usage"]["server_start_s"] = (record["usage"].get("server_start_s", 0)
                                             + float(os.environ["MEDCUR_SERVER_START_S"]))
    for stage in cell.stages:
        stage_dir = run_dir / "stages" / stage.id
        ep_inputs = {e: build_inputs(task, level, "claude_md", stage.mode,
                                     prompt=prompts[e][stage.id], work_notes=notes) for e in ids}
        input_dirs = {}
        for e in ids if stage.inputs else []:
            if (stage_dir / "episodes" / e / "result.json").exists():
                input_dirs[e] = stage_dir / "inputs" / e
                continue
            d, problems = prepare_inputs(task, stage, run_dir, e)
            if problems:
                write_skipped(stage_dir, e, problems)
            else:
                input_dirs[e] = d
        s = RunSettings(task=task, inputs=ep_inputs[ids[0]], name=str(Path(name) / "stages" / stage.id),
                        runs_dir=runs_dir, llm=llm, model=cell.model["served_name"], repeats=len(ids),
                        parallel=parallel or 1, max_turns=hs.get("max_turns", task.agent.max_turns),
                        timeout_s=stage.timeout_s or cell.harness.get("timeout_s") or task.agent.timeout_s,
                        max_output_tokens=hs.get("max_output_tokens", 32768),
                        context_window=hs.get("context_window"), claude=harness.binary, bwrap=bwrap,
                        python_env=python_env, harness=harness, episode_inputs=ep_inputs, input_dirs=input_dirs,
                        sampling=cell.model.get("sampling") or {}, gres=cell.model.get("gres"))
        before, t0 = server_counters(llm), time.time()
        results = run(s)
        now = stage_usage(before, server_counters(llm), time.time() - t0, cell.model, len(ids))
        prev = record["usage"].get(stage.id) or {}   # a resumed run adds to what the earlier starts used
        record["usage"][stage.id] = {**now, **{k: round(now[k] + prev.get(k, 0), 3) for k in SUMMED if k in now}}
        record["stages"][stage.id] = {r["episode"]: r["status"] for r in results}
        record_path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    record["finished"] = datetime.datetime.now().isoformat(timespec="seconds")
    record_path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    return record
