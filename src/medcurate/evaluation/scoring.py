"""Deterministic row, column and cell metrics for a validated one-to-one alignment."""

from __future__ import annotations

from collections import defaultdict
from statistics import mean, stdev

from medcurate.scoring.cohort import confusion_metrics, prf

from .normalize import common, normalize
from .tables import Reference, Table

METRICS = {
    "columns": ("precision", "recall", "f1"),
    "rows": ("precision", "recall", "f1", "specificity", "mcc"),
    "cells": ("precision", "recall", "f1", "value_accuracy", "observed_accuracy", "filled_f1"),
}


def invalid(reason: str) -> dict:
    record = {section: dict.fromkeys(keys, 0.0) for section, keys in METRICS.items()}
    record["cells"].update(dict.fromkeys(("row_recall", "row_precision", "col_recall", "col_precision"), 0.0))
    record["rows"]["balanced_accuracy"] = 0.0
    return {"status": "invalid", "reason": reason, **record}


def fraction(n, denominator):
    return n / denominator if denominator else 0.0


def overlap_scores(correct: int, predicted: int, expected: int):
    p, r, f1 = prf(correct, predicted - correct, expected - correct)
    return {"precision": p, "recall": r, "f1": f1}


def patient_scores(ref: Reference, kept) -> dict:
    gold = ref.table.rows.keys()
    tp = len(gold & kept)
    fp = len(kept) - tp
    fn = len(gold) - tp
    tn = len(ref.population) - tp - fp - fn
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, **confusion_metrics(tp, fp, fn, tn)}


def _filled(table: Table):
    return sum(bool(x.strip()) for row in table.rows.values() for x in row)


def describe(ref: Reference) -> dict:
    return {"population": len(ref.population), "rows": len(ref.table.rows), "columns": len(ref.table.columns),
            "filled": _filled(ref.table), "include_all": patient_scores(ref, ref.population),
            "by_column": [{"key": key, "group": ref.table.labels.get(key, {}).get("group", ""),
                           "filled": sum(bool(s.strip()) for s in ref.table.values(i))}
                          for i, key in enumerate(ref.table.columns)]}


def score(ref: Reference, agent: Table, mapping: list[dict], *, emit=None) -> dict:
    """Each error is (kind, GT row, GT column, agent row, agent column), one-based, zero if absent."""
    gold = ref.table
    rows = patient_scores(ref, agent.rows.keys())
    a_width, g_width = len(agent.columns), len(gold.columns)
    pairs = {entry["gt"]: (j, entry.get("transform", {}))
             for j, entry in enumerate(mapping) if entry["gt"] is not None}
    matched = len(pairs)
    columns = {"matched": matched, "agent": a_width, "gt": g_width,
               **overlap_scores(matched, a_width, g_width)}
    g_total, a_total = len(gold.rows) * g_width, len(agent.rows) * a_width
    overlap = rows["tp"] * matched
    coordinates = {patient: i for i, patient in enumerate(agent.rows, 1)}
    by_column = []
    counts = dict.fromkeys(("wrong_value", "agent_blank", "gt_blank", "both_blank", "both_filled_correct",
                            "gained_by_transform", "lost_by_transform"), 0)
    for i, key in enumerate(gold.columns, 1):
        j, transform = pairs.get(key, (None, {}))
        local = dict.fromkeys(counts, 0)
        for row, (patient, data) in enumerate(gold.rows.items(), 1):
            pos = coordinates.get(patient)
            if pos is None or j is None:
                if emit:
                    emit(("missing_row" if pos is None else "missing_column", row, i, pos or 0,
                          j + 1 if j is not None else 0))
                continue
            raw = agent.rows[patient][j]
            truth, pred = common(data[i - 1]), normalize(raw, transform)
            if transform:
                delta = int(pred == truth) - int(common(raw) == truth)
                if delta:
                    local["gained_by_transform" if delta > 0 else "lost_by_transform"] += 1
            if pred == truth:
                local["both_blank" if truth == "" else "both_filled_correct"] += 1
            else:
                kind = "gt_blank" if truth == "" else "agent_blank" if pred == "" else "wrong_value"
                local[kind] += 1
                if emit:
                    emit((kind, row, i, pos, j + 1))
        correct = local["both_blank"] + local["both_filled_correct"]
        shared = rows["tp"] if j is not None else 0
        observed = shared - local["both_blank"] - local["gt_blank"]
        by_column.append({"key": key, "matched": j is not None, "overlap": shared, "correct": correct,
                          "accuracy": correct / shared if shared else None, "observed": observed,
                          "observed_accuracy": local["both_filled_correct"] / observed if observed else None,
                          **local})
        for name in counts:
            counts[name] += local[name]
    if emit:
        g_pos = {pid: k for k, pid in enumerate(gold.rows, 1)}
        g_indices = {key: i for i, key in enumerate(gold.columns, 1)}
        for j, entry in enumerate(mapping, 1):
            i = g_indices.get(entry["gt"], 0)
            for pid, k in coordinates.items():
                if pid not in g_pos or not i:
                    emit(("extra_row" if pid not in g_pos else "extra_column", g_pos.get(pid, 0), i, k, j))

    correct = counts["both_blank"] + counts["both_filled_correct"]
    observed = overlap - counts["both_blank"] - counts["gt_blank"]
    wrong = counts["wrong_value"] + counts["agent_blank"] + counts["gt_blank"]
    missing_rows, missing_columns = rows["fn"] * g_width, rows["tp"] * (g_width - matched)
    extra_rows, extra_columns = rows["fp"] * a_width, rows["tp"] * (a_width - matched)
    assert correct + wrong == overlap
    assert overlap + missing_rows + missing_columns == g_total
    assert overlap + extra_rows + extra_columns == a_total
    cells = {
        **overlap_scores(correct, a_total, g_total),
        "agent": a_total, "gt": g_total, "overlap": overlap, "correct": correct, "wrong": wrong,
        "missing_rows": missing_rows, "missing_columns": missing_columns,
        "extra_rows": extra_rows, "extra_columns": extra_columns,
        "value_accuracy": fraction(correct, overlap), "observed": observed,
        "observed_accuracy": fraction(counts["both_filled_correct"], observed),
        "filled_f1": overlap_scores(counts["both_filled_correct"], _filled(agent), _filled(gold))["f1"],
        "row_recall": rows["recall"], "row_precision": rows["precision"],
        "col_recall": columns["recall"], "col_precision": columns["precision"], **counts,
    }
    return {"status": "ok", "columns": columns, "rows": rows, "cells": cells, "by_column": by_column,
            "id_column": agent.id_column, "warnings": agent.warnings}


def _stats(results):
    if not results:
        return None
    aggregate = {}
    for section, keys in METRICS.items():
        aggregate[section] = {}
        for key in keys:
            values = [record[section][key] for record in results]
            aggregate[section][key] = {"mean": mean(values), "sd": stdev(values) if len(values) > 1 else None}
    return aggregate


def aggregate(results: list[dict]):
    """Macro means by declared condition. Never pool cell counts to compute the main score."""
    groups = defaultdict(list)
    for result in results:
        groups[result["group"]].append(result)
    summary = {}
    for group, records in groups.items():
        valid = [r for r in records if r["status"] == "ok"]
        summary[group] = {"n": len(records), "valid": len(valid), "all": _stats(records),
                          "completed": _stats(valid)}
    return summary
