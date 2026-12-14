"""medcurate command line.

  medcurate render     --task T [--description LEVEL] [--out DIR] what the agent will see (no data access)
  medcurate lint       --task T                                  gold-variable words in the descriptions
  medcurate gold-check --task T                                  gold header and cohort-flag counts (no values)
  medcurate run        --task T --llm HOST:PORT --model NAME ... run the episodes
  medcurate check      RUN                                       re-check every episode's output contract
  medcurate judge      RUN --base-url URL --model NAME           M1 mapping by an LLM judge -> m1/judge.csv
  medcurate m1-sheet   RUN                                       M1 sheet for human annotators -> m1/human.csv
  medcurate score      RUN                                       M1 + M2 -> summary.json, summary.md
  medcurate trace      RUN [EPISODE] [--full]                    read an episode's agent trace

  medcurate cells      EXPERIMENT                                the cells (combinations) of an experiment
  medcurate model-env  EXPERIMENT [--cell N]                     shell exports for serving the cell's model
  medcurate workflow   EXPERIMENT [--cell N] --llm HOST:PORT     run a cell: its prompts, then every stage
  medcurate finish     RUN [--judge-base-url URL --judge-model M] check, judge and score each stage; cell summary
  medcurate metaprompt --task T --workflow W                     write a meta-prompt workflow's prompt sets (once)
  medcurate failures   RUN                                       failure signals per stage and episode (counts only)
  medcurate export     STAGE_RUN EPISODE [--out FILE]            an episode as text for trace analysis (patient data)

RUN is a run directory, or a run name under $MEDCUR_RUNS_DIR (default <repo>/runs). Machine-specific paths come
from the environment or local/paths.env (see local/paths.env.example).

--mode (render, run): curate (default; the baseline), select (experiment A: variables only) or extract
(experiment B: the gold variables are given; --given-cohort also gives the gold final cohort's patient IDs).
check, judge, m1-sheet and score follow the mode recorded in the run. A workflow run keeps each stage as a run of
its own under RUN/stages/<id>/ (modes full, stage_a, stage_b); finish also writes RUN/summary.md for the cell
(scores from the stage that decided each output, usage, failure signals).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

from medcurate.config import REPO_ROOT, load_local_env, load_task, setting
from medcurate.contract import JUDGED, REQUIRED, check_outputs
from medcurate.render import MODES, build_inputs, lint_descriptions, request_text


def runs_dir() -> Path:
    return Path(setting("MEDCUR_RUNS_DIR", str(REPO_ROOT / "runs")))


def resolve_run(spec: str) -> Path:
    p = Path(spec)
    if (p / "episodes").is_dir():
        return p.resolve()
    if (runs_dir() / spec / "episodes").is_dir():
        return (runs_dir() / spec).resolve()
    raise SystemExit(f"no run {spec!r} (looked for {p}/episodes and {runs_dir() / spec}/episodes)")


def task_of_run(run_dir: Path, override: str | None):
    if override:
        return load_task(override)
    cfg = json.loads((run_dir / "run_config.json").read_text())
    return load_task(cfg["task_dir"] if Path(cfg["task_dir"]).exists() else cfg["task"])


def required_path(value: str | None, var: str, what: str) -> Path:
    """A command-line value, else the setting `var` (environment or local/paths.env)."""
    value = value or setting(var)
    if not value:
        raise SystemExit(f"{what}: pass it on the command line or set {var}")
    return Path(value).resolve()


def dump(obj) -> None:
    print(json.dumps(obj, indent=1, ensure_ascii=False))


# ---------------------------------------------------------------------------------------------------- commands

def run_mode(run_dir: Path) -> str:
    from medcurate.scoring.report import run_mode as mode_of
    return mode_of(run_dir)[0]


GIVEN_VARIABLES = ("extract", "stage_b")


def refuse_extract(run_dir: Path, what: str) -> None:
    if run_mode(run_dir) in GIVEN_VARIABLES:
        sys.exit(f"{run_dir.name} is a mode-{run_mode(run_dir)} run: the variables were given, so there is no {what}")


def cmd_render(a):
    task = load_task(a.task)
    inputs = build_inputs(task, a.description or task.default_description, a.context, a.mode, a.given_cohort)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "prompt.md").write_text(inputs.prompt)
        if inputs.claude_md is not None:
            (out / "CLAUDE.md").write_text(inputs.claude_md)
        print(f"wrote {out}/prompt.md" + (f" and {out}/CLAUDE.md" if inputs.claude_md is not None else ""))
    else:
        if inputs.claude_md is not None:
            print(f"===== /workspace/CLAUDE.md =====\n{inputs.claude_md}")
        print(f"===== prompt =====\n{inputs.prompt}")


def cmd_lint(a):
    task = load_task(a.task)
    hits = lint_descriptions(task)
    if not hits:
        print(f"{task.name}: no gold-variable words in the template or descriptions "
              f"({', '.join(sorted(task.descriptions))})")
        return
    for name, words in hits.items():
        print(f"{name}: {', '.join(words)}")
    sys.exit(1)


def cmd_gold_check(a):
    from medcurate.scoring.cohort import check_gold_header, load_gold_cohort
    task = load_task(a.task)
    header = check_gold_header(task)
    gold = load_gold_cohort(task, allow_unrecognized=True)
    dump({"gold_file": task.gold_csv_path().name, **header, "n_rows": gold.n_rows,
          "n_final_cohort": len(gold.included), "n_excluded": len(gold.excluded),
          "n_unrecognized_flag": gold.n_unrecognized, "n_duplicate_ids": gold.n_duplicate_ids,
          "n_empty_ids": gold.n_empty_ids})
    if header["missing_columns"] or gold.n_unrecognized:
        sys.exit(1)


def cmd_run(a):
    from medcurate.runner import RunSettings, find_bwrap, run
    task = load_task(a.task)
    python_env = required_path(a.python_env, "MEDCUR_PYTHON_ENV", "agent Python environment")
    bwrap = find_bwrap(a.bwrap, python_env)
    if bwrap is None:
        raise SystemExit("no bubblewrap found (--bwrap, $MEDCUR_BWRAP, the agent env's bin/bwrap, PATH)")
    level = a.description or task.default_description
    inputs = build_inputs(task, level, a.context, a.mode, a.given_cohort)
    tag = "" if a.mode == "curate" else f"_{a.mode}" + ("-given" if a.given_cohort else "")
    name = a.name or f"{datetime.datetime.now():%Y%m%d-%H%M}_{task.name}{tag}_{level}_{a.model.replace('/', '-')}"
    s = RunSettings(
        task=task, inputs=inputs, name=name, runs_dir=runs_dir(), llm=a.llm, model=a.model, repeats=a.repeats,
        parallel=a.parallel or a.repeats, max_turns=a.max_turns or task.agent.max_turns,
        timeout_s=a.timeout or task.agent.timeout_s, max_output_tokens=a.max_output_tokens,
        context_window=a.context_window,
        claude=required_path(a.claude, "MEDCUR_CLAUDE_BIN", "Claude Code binary"),
        bwrap=bwrap, python_env=python_env,
        extra_env=dict(kv.split("=", 1) for kv in a.env))
    run(s)


def cmd_check(a):
    run_dir = resolve_run(a.run)
    task = task_of_run(run_dir, a.task)
    from medcurate.runner import expected_variables
    from medcurate.scoring.report import episode_dirs, output_dir
    mode = run_mode(run_dir)
    for ep in episode_dirs(run_dir):
        inp = run_dir / "inputs" / ep.name
        chk = check_outputs(output_dir(ep), task.contract, mode,
                            expected_variables(task, mode, inp if inp.is_dir() else None))
        counts = (f"{chk.n_curated_rows} rows, {chk.n_curated_columns} columns" if "curated" in REQUIRED[mode]
                  else f"{chk.n_variables} variables, {chk.n_cohort_rows} rows")
        print(f"{ep.name}: {chk.status}, {counts}"
              + (f" | {'; '.join(chk.problems)}" if chk.problems else ""))


def cmd_judge(a):
    from medcurate.scoring import judge
    from medcurate.scoring.report import episode_dirs, output_dir
    from medcurate.scoring.variables import JUDGE_FIELDS, agent_variable_specs, format_keys, write_csv
    run_dir = resolve_run(a.run)
    if "variables" not in REQUIRED[run_mode(run_dir)]:
        sys.exit(f"{run_dir.name} is a mode-{run_mode(run_dir)} run: it writes no variable list to judge")
    refuse_extract(run_dir, "variable selection to judge")
    task = task_of_run(run_dir, a.task)
    out = run_dir / "m1" / "judge.csv"
    if out.exists() and not a.force:
        sys.exit(f"{out} exists; pass --force to replace it")
    cfg = judge.JudgeConfig(base_url=a.base_url, model=a.model,
                            api_key=os.environ.get(a.api_key_env) if a.api_key_env else None,
                            batch_size=a.batch_size, max_tokens=a.max_tokens, allow_external=a.allow_external_judge,
                            extra_body={"chat_template_kwargs": {"enable_thinking": False}} if a.no_think else {})
    judge.check_endpoint(cfg.base_url, cfg.allow_external)
    gold = task.gold_variables()
    question = request_text(task)
    rows, log_dir = [], run_dir / "m1" / "judge_log"
    log_dir.mkdir(parents=True, exist_ok=True)
    for ep in episode_dirs(run_dir):
        variables, source = agent_variable_specs(output_dir(ep), task.contract)
        names = [v.name for v in variables]
        log: list[dict] = []
        mapped = judge.judge_names(cfg, question, gold, variables, log) if variables else {}
        (log_dir / f"{ep.name}.json").write_text(json.dumps(log, indent=1, ensure_ascii=False))
        for n in names:
            keys, why = mapped.get(n, (None, ""))
            rows.append({"episode": ep.name, "agent_variable": n, "gold_keys": format_keys(keys), "rationale": why})
        print(f"{ep.name}: {len(names)} variables ({source}), {sum(1 for n in names if n in mapped)} judged, "
              f"{sum(1 for n in names if mapped.get(n, (None,))[0])} matched", flush=True)
    write_csv(out, JUDGE_FIELDS, rows)
    meta = {"model": cfg.model, "base_url": cfg.base_url, "temperature": cfg.temperature,
            "extra_body": cfg.extra_body, "batch_size": cfg.batch_size,
            "system_prompt_sha256": hashlib.sha256(judge.SYSTEM_PROMPT.encode()).hexdigest(),
            "created": datetime.datetime.now().isoformat(timespec="seconds")}
    (run_dir / "m1" / "judge_meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"-> {out}")


def cmd_m1_sheet(a):
    import csv
    from medcurate.scoring.report import episode_dirs, output_dir
    from medcurate.scoring.variables import HUMAN_FIELDS, agent_variable_specs, spec_columns, write_csv
    run_dir = resolve_run(a.run)
    refuse_extract(run_dir, "variable selection to annotate")
    task = task_of_run(run_dir, a.task)
    m1 = run_dir / "m1"
    judged = {}
    if (m1 / "judge.csv").exists():
        with open(m1 / "judge.csv", newline="", encoding="utf-8-sig") as f:
            judged = {(r["episode"], r["agent_variable"]): r for r in csv.DictReader(f)}
    existing = {}
    sheet = m1 / "human.csv"
    if sheet.exists():  # keep every human annotation already made
        with open(sheet, newline="", encoding="utf-8-sig") as f:
            existing = {(r["episode"], r["agent_variable"]): r for r in csv.DictReader(f)}
    rows = []
    for ep in episode_dirs(run_dir):
        variables, _ = agent_variable_specs(output_dir(ep), task.contract)
        for v in variables:
            j, h = judged.get((ep.name, v.name), {}), existing.get((ep.name, v.name), {})
            rows.append({"episode": ep.name, "agent_variable": v.name, **spec_columns(v),
                         "judge_gold_keys": j.get("gold_keys", ""), "judge_rationale": j.get("rationale", ""),
                         "human_gold_keys": h.get("human_gold_keys", ""), "human_note": h.get("human_note", "")})
    write_csv(sheet, HUMAN_FIELDS, rows)
    keys = ["# Gold variable keys", "", "Fill `human_gold_keys` with one or more keys separated by `;`, or `none`.",
            "Leave it empty for variables you have not judged yet.",
            "Judge what the variable contains according to the agent's description (`agent_*` columns), not its "
            "name alone.", "", "| key | gold column | group |",
            "|---|---|---|"] + [f"| {v.key} | {v.column} | {v.group} |" for v in task.gold_variables()]
    (m1 / "gold_keys.md").write_text("\n".join(keys) + "\n")
    done = sum(1 for r in rows if r["human_gold_keys"].strip())
    print(f"-> {sheet} ({len(rows)} rows, {done} already annotated; key list in {m1 / 'gold_keys.md'})")


def cmd_score(a):
    from medcurate.scoring.report import score_run, to_markdown
    run_dir = resolve_run(a.run)
    task = task_of_run(run_dir, a.task)
    summary = score_run(run_dir, task, a.allow_unrecognized, a.write_id_lists)
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n")
    md = to_markdown(summary)
    (run_dir / "summary.md").write_text(md)
    print(md)


def cmd_cells(a):
    from medcurate.experiment import cells
    for c in cells(a.experiment):
        stages = " -> ".join(f"{s.id}({s.mode})" for s in c.stages)
        print(f"{c.index}\t{c.label}\t{c.harness['name']} | {c.model['name']} | workflow {c.workflow['name']} "
              f"(prompt {c.prompt['name']}): {stages} | repeats {c.repeats}")


def cmd_model_env(a):
    from medcurate.experiment import cell, load_config, model_env, serve_env, shell_exports
    if a.model:
        print(shell_exports(serve_env(load_config("model", a.model))))
    elif a.experiment:
        from medcurate import metaprompt
        from medcurate.config import load_task
        c = cell(a.experiment, a.cell)
        metaprompt.stage_prompts(c.prompt, load_task(c.task), c.workflow["name"], [s.id for s in c.stages], ["rep00"])
        print(shell_exports(model_env(c)))
    else:
        sys.exit("give an experiment or --model")


def cmd_workflow(a):
    from medcurate.experiment import cell
    from medcurate.runner import find_bwrap
    from medcurate.workflow import run_workflow
    c = cell(a.experiment, a.cell)
    python_env = required_path(a.python_env, "MEDCUR_PYTHON_ENV", "agent Python environment")
    bwrap = find_bwrap(a.bwrap, python_env)
    if bwrap is None:
        raise SystemExit("no bubblewrap found (--bwrap, $MEDCUR_BWRAP, the agent env's bin/bwrap, PATH)")
    name = a.name or f"{datetime.datetime.now():%Y%m%d-%H%M}_{c.experiment}_c{c.index}"
    record = run_workflow(c, llm=a.llm, name=name, runs_dir=runs_dir(), python_env=python_env, bwrap=bwrap,
                          repeats=a.repeats, parallel=a.parallel)
    for sid, statuses in record["stages"].items():
        print(f"stage {sid}: {statuses}")
    print(f"-> {runs_dir() / name}")


def cmd_metaprompt(a):
    from medcurate import metaprompt
    from medcurate.config import load_task
    from medcurate.experiment import load_config, parse_stages, workflow_prompt
    wf = load_config("workflow", a.workflow)
    cfg = workflow_prompt(wf)
    if cfg.get("kind") != "llm":
        sys.exit(f"workflow {a.workflow} gives the request verbatim (prompt = \"request\"); nothing to write")
    try:
        out = metaprompt.write_sets(cfg, load_task(a.task), a.workflow, list(parse_stages(wf)), force=a.force)
    except TypeError as e:   # the SDK found no credentials
        sys.exit(f"{e}\nSet ANTHROPIC_API_KEY for this command (README, Meta-prompt).")
    print(f"-> {out}")


def stage_dirs(run: str) -> list[Path]:
    p = Path(run) if Path(run).is_dir() else runs_dir() / run
    if not (p / "workflow.json").exists():
        raise SystemExit(f"{p} is not a workflow run (no workflow.json)")
    order = json.loads((p / "workflow.json").read_text())["cell"]["stages"]
    return [p / "stages" / st["id"] for st in order if (p / "stages" / st["id"] / "episodes").is_dir()]


def cmd_finish(a):
    import argparse as _ap
    for st in stage_dirs(a.run):
        print(f"===== stage {st.name} =====", flush=True)
        cmd_check(_ap.Namespace(run=str(st), task=None))
        if a.judge_base_url and run_mode(st) in JUDGED:
            cmd_judge(_ap.Namespace(run=str(st), task=None, base_url=a.judge_base_url, model=a.judge_model,
                                    api_key_env=None, batch_size=40, max_tokens=32768, no_think=False,
                                    allow_external_judge=False, force=True))
        cmd_score(_ap.Namespace(run=str(st), task=None, allow_unrecognized=False, write_id_lists=False))
    cmd_failures(_ap.Namespace(run=a.run))
    from medcurate.scoring.cell import write_cell_summary
    print(write_cell_summary(Path(a.run) if Path(a.run).is_dir() else runs_dir() / a.run))


def cmd_failures(a):
    from medcurate.events import failures_markdown, harness_of, http_errors, stage_signals
    p = Path(a.run) if Path(a.run).is_dir() else runs_dir() / a.run
    stages = stage_dirs(a.run) if (p / "workflow.json").exists() else [resolve_run(a.run)]
    out = {st.name: {"harness": harness_of(st), "http_errors": http_errors(st), "episodes": stage_signals(st)}
           for st in stages}
    (p / "failures.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    md = failures_markdown(p.name, out)
    (p / "failures.md").write_text(md)
    print(md)


def cmd_export(a):
    from medcurate.events import export_episode
    run_dir = resolve_run(a.run)
    out = Path(a.out) if a.out else run_dir / "episodes" / a.episode / "trace_export.md"
    out.write_text(export_episode(run_dir, a.episode, a.max_chars))
    os.chmod(out, 0o600)
    print(f"-> {out} (contains patient data)")


def cmd_trace(a):
    from medcurate.trace import list_episodes, show
    run_dir = resolve_run(a.run)
    if a.episode:
        show(run_dir, a.episode, a.full)
    else:
        list_episodes(run_dir)


# ---------------------------------------------------------------------------------------------------- parser

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="medcurate", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def task_arg(p, required=True):
        p.add_argument("--task", required=required, help="task directory or name under tasks/")

    def mode_args(p):
        p.add_argument("--mode", choices=MODES, default="curate",
                       help="curate (baseline), select (experiment A) or extract (experiment B)")
        p.add_argument("--given-cohort", action="store_true",
                       help="mode extract: also give the agent the gold final cohort's patient IDs")

    p = sub.add_parser("render", help="print or write the agent's CLAUDE.md and prompt")
    task_arg(p)
    p.add_argument("--description", help="description level (default: the task's default)")
    p.add_argument("--context", choices=["claude_md", "prompt"], help="override the task's agent.context")
    mode_args(p)
    p.add_argument("--out", help="directory to write CLAUDE.md and prompt.md into")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("lint", help="check descriptions for gold-variable words")
    task_arg(p)
    p.set_defaults(func=cmd_lint)

    p = sub.add_parser("gold-check", help="gold header + cohort-flag counts, no values")
    task_arg(p)
    p.set_defaults(func=cmd_gold_check)

    p = sub.add_parser("run", help="run sandboxed episodes against a model server")
    task_arg(p)
    p.add_argument("--description", help="description level (default: the task's default)")
    p.add_argument("--context", choices=["claude_md", "prompt"], help="override the task's agent.context")
    mode_args(p)
    p.add_argument("--llm", required=True, help="model server HOST:PORT (Anthropic /v1/messages)")
    p.add_argument("--model", required=True, help="served model name")
    p.add_argument("--name", help="run name (default: <date>_<task>_<description>_<model>)")
    p.add_argument("--repeats", type=int, default=1, help="independent episodes of the same task")
    p.add_argument("--parallel", type=int, help="episodes at once (default: all repeats)")
    p.add_argument("--max-turns", type=int, help="Claude Code --max-turns (default: task agent.max_turns)")
    p.add_argument("--timeout", type=int, help="seconds per episode (default: task agent.timeout_s)")
    p.add_argument("--max-output-tokens", type=int, default=16384)
    p.add_argument("--context-window", type=int, help="the context window Claude Code is told (it compacts at about 100k for 128k); keep it well below the server's max_model_len, since Claude Code undercounts Korean tool output")
    p.add_argument("--claude", help="Claude Code binary (default: $MEDCUR_CLAUDE_BIN)")
    p.add_argument("--bwrap", help="bubblewrap binary (default: $MEDCUR_BWRAP, the agent env's, or PATH)")
    p.add_argument("--python-env", help="agent Python env prefix (default: $MEDCUR_PYTHON_ENV)")
    p.add_argument("--env", action="append", default=[], metavar="KEY=VALUE",
                   help="extra environment variable inside the sandbox (repeatable)")
    p.set_defaults(func=cmd_run)

    for name, func, helptext in (("check", cmd_check, "re-check episode outputs against the contract"),
                                 ("judge", cmd_judge, "LLM-as-a-judge M1 mapping"),
                                 ("m1-sheet", cmd_m1_sheet, "human annotation sheet for M1"),
                                 ("score", cmd_score, "score M1 and M2")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("run", help="run directory or run name")
        task_arg(p, required=False)
        p.set_defaults(func=func)
        if name == "judge":
            p.add_argument("--base-url", required=True, help="OpenAI-compatible base URL, e.g. http://127.0.0.1:8000/v1")
            p.add_argument("--model", required=True)
            p.add_argument("--api-key-env", help="environment variable holding the API key, if the server needs one")
            p.add_argument("--batch-size", type=int, default=40)
            p.add_argument("--max-tokens", type=int, default=32768)
            p.add_argument("--no-think", action="store_true", help="vLLM: chat_template_kwargs enable_thinking=false")
            p.add_argument("--allow-external-judge", action="store_true",
                           help="allow a non-loopback endpoint (agent variable names leave this machine)")
            p.add_argument("--force", action="store_true", help="replace an existing m1/judge.csv")
        if name == "score":
            p.add_argument("--allow-unrecognized", action="store_true",
                           help="treat unrecognized gold cohort flags as excluded instead of stopping")
            p.add_argument("--write-id-lists", action="store_true",
                           help="also write TP/FP/FN patient IDs to <run>/m2_ids/ (never printed)")

    p = sub.add_parser("cells", help="list the cells of an experiment")
    p.add_argument("experiment", help="experiments/<name>.toml or its name")
    p.set_defaults(func=cmd_cells)

    p = sub.add_parser("model-env", help="shell exports to serve a cell's model (or --model NAME)")
    p.add_argument("experiment", nargs="?")
    p.add_argument("--cell", type=int, default=0)
    p.add_argument("--model", help="a model config name instead of an experiment cell")
    p.set_defaults(func=cmd_model_env)

    p = sub.add_parser("workflow", help="run one cell of an experiment")
    p.add_argument("experiment")
    p.add_argument("--cell", type=int, default=0)
    p.add_argument("--llm", required=True, help="model server HOST:PORT")
    p.add_argument("--name", help="run name (default: <date>_<experiment>_c<cell>)")
    p.add_argument("--repeats", type=int, help="override the experiment's repeats")
    p.add_argument("--parallel", type=int,
                   help="episodes at once per stage (default 1: one at a time, so each one's usage is its own)")
    p.add_argument("--bwrap")
    p.add_argument("--python-env")
    p.set_defaults(func=cmd_workflow)

    p = sub.add_parser("metaprompt", help="write the meta-prompt sets that every experiment of the task shares")
    p.add_argument("--task", required=True)
    p.add_argument("--workflow", required=True, help="a workflow whose prompt is a meta-prompt config, e.g. ab_opus55")
    p.add_argument("--force", action="store_true", help="replace existing sets")
    p.set_defaults(func=cmd_metaprompt)

    p = sub.add_parser("finish", help="check, judge and score every stage of a workflow run")
    p.add_argument("run")
    p.add_argument("--judge-base-url", help="OpenAI-compatible base URL of the judge (loopback); no judge if unset")
    p.add_argument("--judge-model")
    p.set_defaults(func=cmd_finish)

    p = sub.add_parser("failures", help="failure signals per stage and episode (counts only)")
    p.add_argument("run", help="workflow run, or a single run")
    p.set_defaults(func=cmd_failures)

    p = sub.add_parser("export", help="an episode as text for trace analysis (contains patient data)")
    p.add_argument("run", help="a stage run (RUN/stages/<id>) or a single run")
    p.add_argument("episode")
    p.add_argument("--out", help="output file (default: <episode>/trace_export.md)")
    p.add_argument("--max-chars", type=int, default=4000, help="cut longer texts in the middle")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("trace", help="read an episode's agent trace (contains patient data)")
    p.add_argument("run")
    p.add_argument("episode", nargs="?")
    p.add_argument("--full", action="store_true", help="do not shorten long thinking or tool results")
    p.set_defaults(func=cmd_trace)
    return ap


def main(argv: list[str] | None = None) -> None:
    load_local_env()
    args = build_parser().parse_args(argv)
    args.func(args)

