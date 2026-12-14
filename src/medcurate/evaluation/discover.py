"""Read medcurate's saved run manifests without modifying a run or invoking its workflow."""

from __future__ import annotations

from pathlib import Path

from medcurate.config import Task

from .storage import load


def _episode(task, directory, ep, location, filename, meta):
    output = location / "episodes" / ep / "workspace" / "output"
    variables = output / task.contract.variables_file
    return {
        "id": f"{directory.name}--{ep}",
        "group": directory.name,
        "path": str(output / filename),
        **({"variables": str(variables)} if variables.is_file() else {}),
        "meta": {**meta, "repeat": ep},
    }


def discover(task: Task, runs: Path, *, legacy=False, aliases=()) -> dict:
    """Use the requested episodes, including tableless repeats. Keep distinct cells separate."""
    gold = task.gold
    config = {
        "task": task.name,
        "gt": {
            "path": str(task.gold_csv_path()),
            "id": gold.id_column,
            "filter": {"column": gold.include_column, "include": list(gold.include_values),
                       "exclude": list(gold.exclude_values)},
            "columns": [{"key": v.key, "column": v.column, "group": v.group} for v in task.gold_variables()],
            "covers_population": True,
        },
        "population": [{"path": str(p), "id": task.contract.id_column}
                       for p in sorted(task.raw_dir_path().glob("*.csv"))],
        "agent_id": list(dict.fromkeys([task.contract.id_column, "patient_id", *aliases])),
        "runs": [],
        "skipped": [],
    }
    for directory in sorted(runs.resolve().iterdir()):
        wf, old = directory / "workflow.json", directory / "run_config.json"
        if wf.is_file():
            record = load(wf)
            cell = record["cell"]
            if cell["task"] != task.name:
                continue
            stages = [s["id"] for s in cell["stages"] if s["mode"] == "table"]
            if len(stages) != 1:
                config["skipped"].append({"run": directory.name, "reason": "no_unique_final_table"})
                continue
            stage = stages[0]
            location = directory / "stages" / stage
            filename = task.contract.curated_file
            model, harness = cell["model"], cell["harness"]
            meta = {
                "experiment": cell["experiment"], "cell": cell["index"], "workflow": cell["workflow"]["name"],
                "model": model["name"], "harness": harness["name"], "version": harness.get("version"),
                "sampling": model.get("sampling", {}), "time_limit_s": harness.get("timeout_s"),
                "context": harness.get("context_window"), "max_output": harness.get("max_output_tokens"),
                "description": harness.get("description"), "subagents": harness.get("subagents"),
                "source_commit": record.get("git", {}).get("commit"),
                "source_dirty": record.get("git", {}).get("dirty"),
            }
            episodes = record["episodes"]  # includes command-line repeat overrides
            finished = bool(record.get("finished"))
        elif legacy and old.is_file():
            record = load(old)
            if record["task"] != task.name:
                continue
            mode = record.get("mode", "curate")
            if mode not in ("curate", "extract") or not (directory / "summary.json").is_file():
                reason = "no_final_table_requested" if mode == "select" else "incomplete_or_unsupported"
                config["skipped"].append({"run": directory.name, "reason": reason})
                continue
            location = directory
            filename = task.contract.cohort_file
            meta = {
                "experiment": "legacy_" + mode, "workflow": mode, "model": record["model"],
                "harness": record.get("harness", "claude_code"), "given_cohort": record.get("given_cohort", False),
                "description": record.get("description"), "time_limit_s": record.get("timeout_s"),
                "context": record.get("context_window"), "max_output": record.get("max_output_tokens"),
                "source_commit": record.get("git", {}).get("commit"),
            }
            episodes = [f"rep{i:02}" for i in range(record["repeats"])]
            finished = True
        else:
            continue
        for ep in episodes:
            if not finished and not (location / "episodes" / ep / "result.json").is_file():
                config["skipped"].append({"run": directory.name, "repeat": ep, "reason": "pending"})
                continue
            config["runs"].append(_episode(task, directory, ep, location, filename, {**meta, "finished": finished}))
    return config
