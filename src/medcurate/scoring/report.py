"""Score a run (all its episodes) and write summary.json and summary.md. Aggregates only.

What is scored depends on the run's mode (render.MODES, recorded in run_config.json):

  curate   M1 (variable selection) and M2 (the cohort as a confusion matrix over the gold table's patients)
  select   M1 only: there is no patient table
  extract  M2, and for each listed variable how often the agent's table has a value (fill). The variables were
           given, so there is no M1. Fill is about the agent's own table, not about whether values are right.
  stage_a  M1 and the eligibility criteria the agent wrote (counts only; no gold criteria yet)
  stage_b  M2 and fill, for the variables in the stage's input file of each episode
  full     M1, the eligibility criteria (counts) and M2: the whole curation in one session

A workflow run also gets a summary of the cell over its stages (scoring/cell.py).
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from medcurate.config import Task
from medcurate.csvio import read_csv
from medcurate.render import OUTPUT_DIR
from medcurate.scoring.cohort import include_all_reference, load_gold_cohort, score_cohort, score_curated
from medcurate.scoring.variables import agent_variables, agreement, read_mapping, score_variables

M2_KEYS = ("precision", "recall", "f1", "specificity", "balanced_accuracy", "mcc")
M1_FILES = {"judge": ("judge.csv", "gold_keys"), "human": ("human.csv", "human_gold_keys")}


def episode_dirs(run_dir: Path) -> list[Path]:
    return sorted(p for p in (run_dir / "episodes").iterdir() if p.is_dir())


def output_dir(ep: Path) -> Path:
    return ep / "workspace" / Path(OUTPUT_DIR).name


def run_mode(run_dir: Path) -> tuple[str, bool]:
    """(mode, given_cohort) from run_config.json; runs from before modes existed are curate runs."""
    cfg_path = run_dir / "run_config.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    return cfg.get("mode", "curate"), bool(cfg.get("given_cohort", False))


def load_mappings(run_dir: Path, task: Task) -> dict:
    valid = {v.key for v in task.gold_variables()}
    out = {}
    for source, (fname, column) in M1_FILES.items():
        path = run_dir / "m1" / fname
        if path.exists():
            mapping = read_mapping(path, column, valid)
            if any(v is not None for v in mapping.values()):  # an untouched sheet is not a mapping yet
                out[source] = mapping
    return out


NO_M1 = ("extract", "stage_b", "table")
NO_M2 = ("select", "stage_a")
FILL = ("extract", "stage_b")
CRITERIA = ("stage_a", "full")


def extraction_fill(out: Path, task: Task, keys: list[str] | None = None) -> dict:
    """Modes extract and stage_b: for each listed variable, the share of the agent's patients with a non-empty
    value (None when the table has no such column)."""
    keys = [v.key for v in task.gold_variables()] if keys is None else keys
    try:
        header, rows, _ = read_csv(out / task.contract.cohort_file)
    except (ValueError, OSError):
        header, rows = [], []
    rows = [r for r in rows if any(c.strip() for c in r)]
    filled: dict[str, float | None] = {}
    for k in keys:
        if k not in header or task.contract.id_column not in header:
            filled[k] = None
            continue
        i = header.index(k)
        filled[k] = sum(1 for r in rows if i < len(r) and r[i].strip()) / len(rows) if rows else 0.0
    present = [k for k in keys if filled[k] is not None]
    return {"n_listed": len(keys), "n_present": len(present),
            "mean_fill": statistics.fmean(filled[k] or 0.0 for k in keys) if keys else 0.0, "filled": filled}


def mean_sd(values: list[float]) -> dict:
    if not values:
        return {"n": 0}
    return {"n": len(values), "mean": statistics.fmean(values),
            "sd": statistics.stdev(values) if len(values) > 1 else 0.0}


def score_run(run_dir: Path, task: Task, allow_unrecognized: bool = False, write_id_lists: bool = False) -> dict:
    mode, given = run_mode(run_dir)
    gold_vars = task.gold_variables()
    gold = load_gold_cohort(task, allow_unrecognized)
    mappings = load_mappings(run_dir, task) if mode not in NO_M1 else {}
    episodes = []
    for ep in episode_dirs(run_dir):
        res = json.loads((ep / "result.json").read_text()) if (ep / "result.json").exists() else {}
        out = output_dir(ep)
        names, source = agent_variables(out, task.contract)
        m2 = None
        if mode not in NO_M2:
            m2, id_lists = score_curated(out, task, gold) if mode == "table" else score_cohort(out, task, gold)
            if write_id_lists and id_lists:
                (run_dir / "m2_ids").mkdir(exist_ok=True)
                (run_dir / "m2_ids" / f"{ep.name}.json").write_text(json.dumps(id_lists, ensure_ascii=False))
        m1 = {s: score_variables(ep.name, names, m, gold_vars) for s, m in mappings.items()}
        keys = None
        if mode == "stage_b":
            from medcurate.runner import expected_variables
            keys = expected_variables(task, mode, run_dir / "inputs" / ep.name) or []
        contract = res.get("contract") or {}
        criteria = ({k: contract.get(k) for k in ("criteria_ok", "n_inclusion", "n_exclusion", "has_index_date",
                                                   "n_criteria_without_rule")} if mode in CRITERIA else None)
        episodes.append({"episode": ep.name, "status": res.get("status", "not_finished"),
                         "num_turns": res.get("num_turns"), "seconds": res.get("seconds"),
                         "variables_source": source, "n_variables": len(names), "m1": m1, "m2": m2,
                         "extraction": extraction_fill(out, task, keys) if mode in FILL else None,
                         "criteria": criteria})

    summary = {"run": run_dir.name, "task": task.name, "mode": mode, "given_cohort": given,
               "n_episodes": len(episodes),
               "gold": {"n_rows": gold.n_rows, "n_final_cohort": len(gold.included),
                        "n_excluded": len(gold.excluded), "n_unrecognized_flag": gold.n_unrecognized,
                        "n_duplicate_ids": gold.n_duplicate_ids, "n_gold_variables": len(gold_vars)},
               "m2": None, "m2_include_all": None, "m1": {}, "extraction": None, "criteria": None,
               "episodes": episodes}
    if mode not in NO_M2:
        summary["m2"] = {k: mean_sd([e["m2"][k] for e in episodes]) for k in M2_KEYS}
        summary["m2_include_all"] = include_all_reference(gold)
    for source in mappings:
        per = [e["m1"][source] for e in episodes]
        coverage = {v.key: sum(v.key in p["covered"] for p in per) for v in gold_vars}
        summary["m1"][source] = {
            **{k: mean_sd([p[k] for p in per]) for k in ("precision", "recall", "f1")},
            "n_unjudged": sum(p["n_unjudged"] for p in per),
            "group_recall": {g: mean_sd([p["group_recall"][g] for p in per]) for g in per[0]["group_recall"]}
            if per else {},
            "episodes_covering": coverage}
    if {"judge", "human"} <= mappings.keys():
        summary["m1_judge_vs_human"] = agreement(mappings["judge"], mappings["human"])
    if mode in FILL:
        per = [e["extraction"] for e in episodes]
        summary["extraction"] = {
            "present": mean_sd([p["n_present"] / p["n_listed"] for p in per if p["n_listed"]]),
            "mean_fill": mean_sd([p["mean_fill"] for p in per]),
            "per_variable": {v.key: {"episodes_with_column": sum(p["filled"][v.key] is not None for p in per),
                                     "fill": mean_sd([p["filled"][v.key] or 0.0 for p in per])}
                             for v in gold_vars} if mode == "extract" else {}}
    if mode in CRITERIA:
        per = [e["criteria"] for e in episodes if e["criteria"] and e["criteria"]["criteria_ok"]]
        summary["criteria"] = {"n_episodes_with_criteria": len(per),
                               "n_inclusion": mean_sd([p["n_inclusion"] for p in per]),
                               "n_exclusion": mean_sd([p["n_exclusion"] for p in per])}
    return summary


def fmt(ms: dict) -> str:
    if not ms.get("n"):
        return "-"
    return f"{ms['mean']:.3f} ± {ms['sd']:.3f}" if ms["n"] > 1 else f"{ms['mean']:.3f}"


def to_markdown(s: dict) -> str:
    g = s["gold"]
    mode = s.get("mode", "curate") + (", patients given" if s.get("given_cohort") else "")
    lines = [f"# {s['run']} ({s['task']}, mode {mode})", "",
             f"Gold: {g['n_final_cohort']} patients in the final cohort ({g['n_rows']} rows, {g['n_excluded']} "
             f"excluded), {g['n_gold_variables']} reference variables. Episodes: {s['n_episodes']}.", "",
             "## Summary (mean ± SD over episodes)", "",
             "Table-level scores, if any, are in table_evaluation.md (bin/evaluate).", "",
             "| metric | precision | recall | F1 |", "|---|---|---|---|"]
    if s.get("m2"):
        lines.append(f"| M2 cohort | {fmt(s['m2']['precision'])} | {fmt(s['m2']['recall'])} | {fmt(s['m2']['f1'])} |")
        ref = s.get("m2_include_all")
        if ref and "specificity" in s["m2"]:
            lines.append(f"| M2, keeping every gold patient (reference) | {ref['precision']:.3f} | {ref['recall']:.3f} | "
                         f"{ref['f1']:.3f} |")
    for source, m in s["m1"].items():
        lines.append(f"| M1 variables ({source}) | {fmt(m['precision'])} | {fmt(m['recall'])} | {fmt(m['f1'])} |")
    if s.get("m2") and "specificity" in s["m2"]:
        lines += ["", f"M2 over the {g['n_rows']} gold patients: specificity (of the {g['n_excluded']} gold-excluded "
                      f"patients, the share the agent also dropped) {fmt(s['m2']['specificity'])}, balanced accuracy "
                      f"{fmt(s['m2']['balanced_accuracy'])}, MCC {fmt(s['m2']['mcc'])}. Keeping everyone scores "
                      "specificity 0, balanced accuracy 0.5, MCC 0."]
    if s.get("given_cohort") and s.get("m2"):
        lines += ["", "The patients were given, so M2 only checks that the agent kept them."]
    if s.get("extraction"):
        x = s["extraction"]
        lines += ["", f"Listed variables present as columns: {fmt(x['present'])}; mean share of patients with a value "
                      f"(fill, not correctness): {fmt(x['mean_fill'])}."]
    if s.get("criteria"):
        c = s["criteria"]
        lines += ["", f"Eligibility criteria written in {c['n_episodes_with_criteria']}/{s['n_episodes']} episodes: "
                      f"inclusion {fmt(c['n_inclusion'])}, exclusion {fmt(c['n_exclusion'])} criteria (not scored: "
                      "no gold criteria yet)."]
    for source, m in s["m1"].items():
        if m["n_unjudged"]:
            lines += ["", f"Note: {m['n_unjudged']} agent variable(s) are not judged yet in the {source} mapping; "
                          "they are left out of its precision and count as covering nothing."]
    if "m1_judge_vs_human" in s and s["m1_judge_vs_human"].get("n_items"):
        a = s["m1_judge_vs_human"]
        lines += ["", f"Judge vs human on {a['n_items']} agent variables: exact {a['exact_agreement']:.3f}, "
                      f"binary agreement {a['binary_agreement']:.3f}, kappa {a['binary_kappa']:.3f}."]
    lines += ["", "## Episodes", "", "| episode | status | turns | min | vars | M1 P/R/F1 | M2 kept / TP / FP / FN / TN | "
              "M2 P/R/F1 | M2 spec / MCC |", "|---|---|---|---|---|---|---|---|---|"]
    for e in s["episodes"]:
        m2 = e["m2"]
        m1 = e["m1"].get("human") or e["m1"].get("judge")  # human mapping when there is one
        m1s = f"{m1['precision']:.2f} / {m1['recall']:.2f} / {m1['f1']:.2f}" if m1 else "-"
        mins = f"{e['seconds'] / 60:.0f}" if e.get("seconds") else "-"
        counts = f"{m2['n_pred']} / {m2['tp']} / {m2['fp']} / {m2['fn']} / {m2.get('tn', '-')}" if m2 else "-"
        prf = f"{m2['precision']:.2f} / {m2['recall']:.2f} / {m2['f1']:.2f}" if m2 else "-"
        sm = f"{m2['specificity']:.2f} / {m2['mcc']:.2f}" if m2 and "specificity" in m2 else "-"
        lines.append(f"| {e['episode']} | {e['status']} | {e['num_turns'] or '-'} | {mins} | {e['n_variables']} | "
                     f"{m1s} | {counts} | {prf} | {sm} |")
    for source, m in s["m1"].items():
        lines += ["", f"## M1 coverage per gold variable ({source}): episodes that extracted it", "",
                  "| gold variable | episodes |", "|---|---|"]
        lines += [f"| {k} | {n}/{s['n_episodes']} |" for k, n in m["episodes_covering"].items()]
    if s.get("extraction"):
        lines += ["", "## Extraction fill per listed variable", "",
                  "| variable | episodes with the column | share of patients with a value |", "|---|---|---|"]
        lines += [f"| {k} | {v['episodes_with_column']}/{s['n_episodes']} | {fmt(v['fill'])} |"
                  for k, v in s["extraction"]["per_variable"].items()]
    return "\n".join(lines) + "\n"
