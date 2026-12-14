"""Summary of one workflow cell over its stages -> RUN/summary.json and RUN/summary.md. Aggregates only.

Each output is scored from the stage that decided it (the first stage whose mode writes it): in workflow "single"
everything comes from its one stage; in an A -> B workflow the variables and criteria come from A and the cohort from
B. So cells with different workflows are compared on the same outputs. Workflow "vanilla" (mode table) writes only
the curated table: only its patients are scored (confusion matrix, sensitivity, specificity, F1). Usage per stage
comes from workflow.json (model server counters, wall time, GPUs); per repeat from each episode's server_usage, recorded
when the repeats ran one at a time. The failure signals stay in RUN/failures.md.
"""

from __future__ import annotations

import json
from pathlib import Path

from medcurate.scoring.report import fmt

DECIDES = {"variables": ("full", "curate", "select", "stage_a"), "criteria": ("full", "stage_a"),
           "cohort": ("full", "curate", "extract", "stage_b", "table"), "curated": ("table",)}
TOKENS = ("prompt_tokens", "generated_tokens", "prefix_cache_queries", "prefix_cache_hits", "requests")


def source_stages(stages: list[dict]) -> dict[str, str | None]:
    return {out: next((s["id"] for s in stages if s["mode"] in modes), None) for out, modes in DECIDES.items()}


def read_json(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def m1_of(stage_summary: dict | None) -> tuple[str | None, dict | None]:
    m1 = (stage_summary or {}).get("m1") or {}
    source = "human" if "human" in m1 else "judge" if "judge" in m1 else None
    return source, m1.get(source) if source else None


def usage_totals(usage: dict, stage_ids: list[str]) -> dict:
    per = [usage[s] for s in stage_ids if s in usage]
    total = {k: sum(u.get(k, 0) for u in per) for k in ("seconds", "gpu_hours", *TOKENS)}
    start = usage.get("server_start_s")
    if start and per:
        total["server_start_s"] = start
        total["gpu_hours_with_start"] = total["gpu_hours"] + per[0]["n_gpus"] * start / 3600
    return total


def cell_summary(run_dir: Path) -> dict:
    wf = json.loads((run_dir / "workflow.json").read_text())
    cell, ids = wf["cell"], wf["episodes"]
    stages = cell["stages"]
    src = source_stages(stages)
    summ = {s["id"]: read_json(run_dir / "stages" / s["id"] / "summary.json") for s in stages}
    per_ep = {sid: {e["episode"]: e for e in (s or {}).get("episodes", [])} for sid, s in summ.items()}
    results = {s["id"]: {ep: read_json(run_dir / "stages" / s["id"] / "episodes" / ep / "result.json") or {}
                         for ep in ids} for s in stages}

    def ep_field(out: str, ep: str, key: str):
        sid = src[out]
        return (per_ep.get(sid, {}).get(ep) or {}).get(key) if sid else None

    episodes = []
    for ep in ids:
        m1 = ep_field("variables", ep, "m1") or {}
        table = results[src["curated"]][ep].get("contract") or {} if src["curated"] else {}
        episodes.append({
            "episode": ep,
            "status": {sid: st.get(ep) for sid, st in wf.get("stages", {}).items()},
            "seconds": sum(results[s["id"]][ep].get("seconds") or 0 for s in stages),
            "curated": {"rows": table.get("n_curated_rows"), "columns": table.get("n_curated_columns"),
                        "ok": table.get("curated_ok")} if src["curated"] else None,
            "n_variables": ep_field("variables", ep, "n_variables"),
            "m1": m1.get("human") or m1.get("judge"),
            "criteria": ep_field("criteria", ep, "criteria"),
            "m2": ep_field("cohort", ep, "m2"),
            "usage": episode_usage([results[s["id"]][ep] for s in stages])})

    m1_source, m1 = m1_of(summ.get(src["variables"]) if src["variables"] else None)
    cohort = summ.get(src["cohort"]) if src["cohort"] else None
    crit = summ.get(src["criteria"]) if src["criteria"] else None
    usage = wf.get("usage", {})
    return {"run": run_dir.name, "experiment": cell["experiment"], "cell": cell["index"], "label": cell["label"],
            "workflow": cell["workflow"]["name"], "prompt": cell["prompt"]["name"],
            "stages": [f"{s['id']}({s['mode']})" for s in stages], "source_stages": src,
            "harness": cell["harness"]["name"], "harness_version": cell["harness"].get("version"),
            "model": cell["model"]["name"], "thinking": cell["model"].get("thinking", True),
            "sampling": cell["model"].get("sampling") or {},
            "repeats": len(ids),
            "scores": {"m1_source": m1_source, "m1": m1,
                       "criteria": (crit or {}).get("criteria"),
                       "m2": (cohort or {}).get("m2"), "m2_include_all": (cohort or {}).get("m2_include_all")},
            "usage": {"stages": {s["id"]: usage.get(s["id"]) for s in stages},
                      "total": usage_totals(usage, [s["id"] for s in stages])},
            "episodes": episodes}


def episode_usage(results: list[dict]) -> dict | None:
    """One repeat's server usage summed over its stages, or None if any stage ran it alongside other repeats."""
    per = [r.get("server_usage") for r in results if r.get("status") != "skipped_missing_input"]
    if not per or not all(per):
        return None
    return {k: sum(u.get(k) or 0 for u in per) for k in ("seconds", "gpu_hours", *TOKENS)}


def num(x) -> str:
    return "-" if x is None else f"{round(x):,}"


def hit_rate(u: dict | None) -> str:
    if not u or not u.get("prefix_cache_queries"):
        return "-"
    return f"{u['prefix_cache_hits'] / u['prefix_cache_queries']:.0%}"


def spread(xs: list[int]) -> str:
    if len(set(xs)) == 1:
        return str(xs[0])
    return f"{sum(xs) / len(xs):.1f} ({min(xs)}-{max(xs)})"


def confusion_lines(episodes: list[dict], cohort_stage: str | None) -> list[str]:
    """2x2 table over the gold table's patients (mean and range over repeats with a cohort) plus one row per repeat."""
    m2s = [(e["episode"], e["m2"]) for e in episodes if e["m2"]]
    if not m2s:
        return []
    ok = [m for _, m in m2s if m.get("status") == "ok"]
    n_inc, n_exc = m2s[0][1]["n_gold"], m2s[0][1]["n_gold_excluded"]
    lines = ["", f"## Cohort confusion matrix (stage {cohort_stage})", "",
             f"Over the gold table's patients: {n_inc} included, {n_exc} screened and then excluded. Keeping "
             f"everyone gives TP {n_inc}, FP {n_exc}, FN 0, TN 0."]
    if ok:
        c = {k: spread([m[k] for m in ok]) for k in ("tp", "fp_gold_excluded", "fn", "tn")}
        lines += ["", f"Repeats with a cohort: {len(ok)}/{len(m2s)}"
                      + (" (mean (min-max) over them)." if len(ok) > 1 else "."), "",
                  f"| | gold included ({n_inc}) | gold excluded ({n_exc}) |", "|---|---|---|",
                  f"| agent kept | TP {c['tp']} | FP {c['fp_gold_excluded']} |",
                  f"| agent dropped | FN {c['fn']} | TN {c['tn']} |"]
    lines += ["", "| repeat | kept | TP | FP | FN | TN | kept, not in gold table |", "|---|---|---|---|---|---|---|"]
    for ep, m in m2s:
        if m.get("status") == "ok":
            lines.append(f"| {ep} | {m['n_pred']} | {m['tp']} | {m['fp_gold_excluded']} | {m['fn']} | {m['tn']} | "
                         f"{m['fp_not_in_gold']} |")
        else:
            lines.append(f"| {ep} | no cohort ({m.get('status')}) | | | | | |")
    return lines


def status_of(e: dict) -> str:
    st = e["status"]
    return (", ".join(f"{k} {v}" for k, v in st.items()) if len(st) > 1 else next(iter(st.values()), None)) or "-"


def curated_lines(s: dict) -> list[str]:
    """Workflow vanilla: the patients of the curated table against the gold cohort; nothing else is scored."""
    src, m, ref = s["source_stages"], s["scores"]["m2"], s["scores"]["m2_include_all"]
    lines = ["## Patients of the curated table vs the gold cohort (mean ± SD over repeats)", "",
             f"Stage {src['curated']} writes the final curated table; its patients are the distinct IDs in its patient "
             "ID column. Sensitivity: gold-included patients it kept. Specificity: gold-excluded patients it left out. "
             "Nothing else in the table is scored.", "",
             "| | sensitivity | specificity | F1 |", "|---|---|---|---|"]
    if m:
        lines.append(f"| curated table | {fmt(m['recall'])} | {fmt(m['specificity'])} | {fmt(m['f1'])} |")
    else:
        lines.append("| curated table | not scored yet | | |")
    if ref:
        lines.append(f"| reference: keeping every gold patient | {ref['recall']:.3f} | {ref['specificity']:.3f} | "
                     f"{ref['f1']:.3f} |")
    head = ("| repeat | status | min | GPU-h | generated tokens | rows | columns | patient ID column | patients | "
            "sensitivity | specificity | F1 |")
    lines += ["", "## Per repeat", "", head, "|" + "---|" * 12]
    for e in s["episodes"]:
        t = e["curated"] if e["curated"] and e["curated"]["ok"] else {}
        m2 = e["m2"] if e["m2"] and e["m2"].get("status") == "ok" else None
        col = (e["m2"] or {}).get("id_column")
        u = e.get("usage") or {}
        gpu_h = f"{u['gpu_hours']:.2f}" if u else "-"
        lines.append(f"| {e['episode']} | {status_of(e)} | {e['seconds'] / 60:.0f} | {gpu_h} | "
                     f"{num(u.get('generated_tokens'))} | {num(t.get('rows'))} | "
                     f"{num(t.get('columns'))} | {col or '-'} | {num(m2['n_pred']) if m2 else '-'} | "
                     + (f"{m2['recall']:.2f} | {m2['specificity']:.2f} | {m2['f1']:.2f} |" if m2 else "- | - | - |"))
    return lines + confusion_lines(s["episodes"], src["cohort"])


def to_markdown(s: dict) -> str:
    lines = [f"# {s['experiment']} cell {s['cell']} ({s['label']})", "",
             f"Run `{s['run']}`. Workflow `{s['workflow']}` (prompt: {s['prompt']}): {' -> '.join(s['stages'])}. "
             f"Harness {s['harness']} {s['harness_version'] or ''}, model {s['model']} "
             f"(thinking {'on' if s['thinking'] else 'off'}, sampling {sampling_text(s.get('sampling'))}), "
             f"{s['repeats']} repeats.", ""]
    lines += curated_lines(s) if s["source_stages"].get("curated") else score_lines(s)
    return "\n".join(lines + usage_lines(s)) + "\n"


def sampling_text(sampling: dict | None) -> str:
    return ", ".join(f"{k} {v}" for k, v in sampling.items()) if sampling else "server defaults"


def score_lines(s: dict) -> list[str]:
    sc, src = s["scores"], s["source_stages"]
    lines = ["## Scores (mean ± SD over repeats)", "",
             "Each output is scored from the stage that decided it.", "",
             "| output | stage | metric | value |", "|---|---|---|---|"]
    if sc["m1"]:
        m = sc["m1"]
        lines.append(f"| variables | {src['variables']} | M1 P / R / F1 ({sc['m1_source']}) | {fmt(m['precision'])} / "
                     f"{fmt(m['recall'])} / {fmt(m['f1'])} |")
    elif src["variables"]:
        lines.append(f"| variables | {src['variables']} | M1 | not judged yet |")
    if sc["criteria"]:
        c = sc["criteria"]
        lines.append(f"| criteria | {src['criteria']} | written in / inclusion / exclusion | "
                     f"{c['n_episodes_with_criteria']}/{s['repeats']} / {fmt(c['n_inclusion'])} / "
                     f"{fmt(c['n_exclusion'])} (no gold criteria yet) |")
    if sc["m2"]:
        m = sc["m2"]
        lines.append(f"| cohort | {src['cohort']} | M2 P / R / F1 | {fmt(m['precision'])} / {fmt(m['recall'])} / "
                     f"{fmt(m['f1'])} |")
        if "specificity" in m:
            lines.append(f"| cohort | {src['cohort']} | M2 specificity / MCC | {fmt(m['specificity'])} / "
                         f"{fmt(m['mcc'])} |")
        ref = sc["m2_include_all"]
        if ref:
            lines.append(f"| cohort | reference | keeping every gold patient: P / R / F1 | {ref['precision']:.3f} / "
                         f"{ref['recall']:.3f} / {ref['f1']:.3f} |")

    lines += ["", "## Per repeat", "",
              "| repeat | status | min | variables | M1 F1 | criteria I / E | kept | M2 F1 | spec / MCC |",
              "|---|---|---|---|---|---|---|---|---|"]
    for e in s["episodes"]:
        c, m1, m2 = e["criteria"], e["m1"], e["m2"]
        row = [e["episode"], status_of(e), f"{e['seconds'] / 60:.0f}", num(e["n_variables"]),
               f"{m1['f1']:.2f}" if m1 else "-",
               f"{c['n_inclusion']} / {c['n_exclusion']}" if c and c.get("criteria_ok") else "-",
               num(m2["n_pred"]) if m2 else "-", f"{m2['f1']:.2f}" if m2 else "-",
               f"{m2['specificity']:.2f} / {m2['mcc']:.2f}" if m2 and "specificity" in m2 else "-"]
        lines.append("| " + " | ".join(row) + " |")
    return lines + confusion_lines(s["episodes"], src["cohort"])


def usage_lines(s: dict) -> list[str]:
    u, t = s["usage"]["stages"], s["usage"]["total"]
    lines = ["", "## Usage (model server, all repeats together)", "",
             "| stage | min | GPUs | GPU-h | prompt tokens | generated tokens | prefix cache hit | requests |",
             "|---|---|---|---|---|---|---|---|"]
    for sid, x in u.items():
        if x:
            lines.append(f"| {sid} | {x['seconds'] / 60:.0f} | {x['n_gpus']} × {x['gpu']} | {x['gpu_hours']:.2f} | "
                         f"{num(x.get('prompt_tokens'))} | {num(x.get('generated_tokens'))} | {hit_rate(x)} | "
                         f"{num(x.get('requests'))} |")
    if any(u.values()):
        lines.append(f"| total | {t['seconds'] / 60:.0f} | | {t['gpu_hours']:.2f} | {num(t['prompt_tokens'])} | "
                     f"{num(t['generated_tokens'])} | {hit_rate(t)} | {num(t['requests'])} |")
        if t.get("server_start_s"):
            lines += ["", f"Model server start: {t['server_start_s'] / 60:.0f} min; with it {t['gpu_hours_with_start']:.2f} "
                          "GPU-h. Judging and scoring after the run are not counted."]
    else:
        lines.append("| - | no usage recorded | | | | | | |")
    return lines + ["", "Failure signals per stage and repeat: `failures.md`."]


def write_cell_summary(run_dir: Path) -> str:
    s = cell_summary(run_dir)
    (run_dir / "summary.json").write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n")
    md = to_markdown(s)
    (run_dir / "summary.md").write_text(md)
    return md
