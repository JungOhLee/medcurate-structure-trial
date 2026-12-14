"""Render an offline report from a whitelist of aggregate fields. No reads of CSVs or mappings."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

from .scoring import METRICS
from .storage import atomic, compact

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "table_evaluation.html"

ROW_COUNTS = ("tp", "fp", "fn", "tn")
CELL_COUNTS = (
    "agent", "gt", "correct", "overlap", "wrong", "missing_rows", "missing_columns",
    "extra_rows", "extra_columns", "both_blank", "both_filled_correct", "gt_blank",
    "agent_blank", "wrong_value", "gained_by_transform", "lost_by_transform",
)


def _select(data, keys):
    return {k: data[k] for k in keys if k in data}


def _public_row(result):
    fields = {
        "rows": METRICS["rows"] + ROW_COUNTS,
        "columns": METRICS["columns"] + ("agent", "gt", "matched"),
        "cells": METRICS["cells"] + CELL_COUNTS,
    }
    return {
        "valid": result["status"] == "ok",
        "reason": result.get("reason"),
        **{section: _select(result[section], keys) for section, keys in fields.items()},
        "perColumn": [
            [int(c["matched"]), c["overlap"], c["correct"], c["observed"], c["both_filled_correct"]]
            for c in result.get("by_column", [])
        ],
    }


def report_data(summary, layout):
    """Only deliberately supplied display labels enter the HTML. Default labels are ordinal."""
    grouped = defaultdict(list)
    for result in summary["runs"]:
        grouped[result["group"]].append(result)
    sections = layout.get("sections", [{"title": "전체 조건", "groups": list(grouped)}])
    keys = [group for section in sections for group in section["groups"]]
    if not grouped or any(not section["groups"] for section in sections) or Counter(keys) != Counter(grouped.keys()):
        raise ValueError("layout must include each scored group exactly once")
    labels = layout.get("labels", {})
    groups = []
    for index, group in enumerate(keys, 1):
        groups.append({"label": labels.get(group, f"조건 {index}"),
                       "runs": [_public_row(r) for r in grouped[group]]})
    reference = summary["reference"]
    fields = [{"name": layout.get("variables", {}).get(c["key"], f"변수 {i}"), "filled": c["filled"]}
              for i, c in enumerate(reference["by_column"], 1)]
    for group in groups:
        for row in group["runs"]:
            if row["valid"] and len(row["perColumn"]) != len(fields):
                raise ValueError("inconsistent per-column metrics")
    return {
        "title": layout.get("title", "최종 표 평가"),
        "subtitle": layout.get("subtitle", ""), "date": layout.get("date", ""),
        "findings": layout.get("findings", []), "notes": layout.get("notes", []),
        "matrix": layout.get("matrix"), "audit": layout.get("audit", []),
        "reference": {**_select(reference, ("population", "rows", "columns", "filled")),
                      "baseline": _select(reference["include_all"], METRICS["rows"] + ROW_COUNTS)},
        "groups": groups, "fields": fields,
        "sections": [{"title": section["title"], "note": section.get("note", ""),
                      "groups": [keys.index(g) for g in section["groups"]]} for section in sections],
    }


def write_report(summary: dict, layout: dict, target: Path):
    if target.exists():
        raise ValueError("choose a new HTML path")
    payload = compact(report_data(summary, layout)).replace("<", r"\u003c").replace(">", r"\u003e")
    template = TEMPLATE.read_text(encoding="utf-8")
    with atomic(target) as output:
        output.write(template.replace("<!--REPORT_DATA-->", payload).encode())
