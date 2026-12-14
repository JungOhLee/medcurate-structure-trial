"""CSV contracts, identifiers and label metadata. No value or ID in validation errors."""

from __future__ import annotations

import csv
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .storage import load

csv.field_size_limit(sys.maxsize)


class Invalid(ValueError):
    """A table contract failure. Only agent failures count as zero."""


@dataclass
class Table:
    columns: tuple[str, ...]
    rows: dict[str, tuple[str, ...]]
    id_column: str
    labels: dict[str, dict] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def values(self, index):
        return [r[index] for r in self.rows.values()]


@dataclass
class Reference:
    table: Table
    population: frozenset[str]


def identifier(value: str) -> str:
    # Preserve leading zeroes, case and non-numeric IDs.
    return re.sub(r"^([+-]?[0-9]+)\.0+$", r"\1", value.strip().lstrip("\ufeff"))


def records(path: Path, encoding: str = "utf-8-sig", *, ids_only=False):
    """Stream even very large raw tables. Indexes in error files count CSV records, not lines."""
    try:
        with path.open(encoding=encoding, newline="") as source:
            reader = csv.reader(source, strict=True)
            header = tuple(h.strip() for h in next(reader, ()))
            if not header or (not ids_only and not all(header)):
                raise Invalid("missing_header")
            if not ids_only and len(set(header)) != len(header):
                raise Invalid("duplicate_header")
            yield header
            for row in reader:
                if not row:  # empty physical line
                    continue
                if len(row) != len(header):
                    raise Invalid("ragged_row")
                yield row
    except FileNotFoundError as exc:
        raise Invalid("missing_file") from exc
    except (OSError, UnicodeError, csv.Error) as exc:
        raise Invalid("unreadable_file") from exc


def population_ids(base: Path, sources: list[dict]) -> frozenset[str]:
    ids = set()
    for spec in sources:
        stream = records(base / spec["path"], spec.get("encoding", "utf-8-sig"), ids_only=True)
        header = next(stream)
        if header.count(spec["id"]) != 1:
            raise Invalid("population_id_missing_or_ambiguous")
        index = header.index(spec["id"])
        for row in stream:
            pid = identifier(row[index])
            if not pid:
                raise Invalid("population_id_empty")
            ids.add(pid)
    if not ids:
        raise Invalid("empty_population")
    return frozenset(ids)


def read_table(base: Path, spec: dict, universe: frozenset[str], *, gold=False) -> Table:
    stream = records(base / spec["path"], spec.get("encoding", "utf-8-sig"))
    header = next(stream)
    names = spec.get("id_column", spec.get("id", "patient_id"))
    if isinstance(names, str):
        names = [names]
    candidates = set(header).intersection(names)
    if len(candidates) != 1:
        raise Invalid("ambiguous_id_column" if candidates else "missing_id_column")
    name = candidates.pop()
    idx = header.index(name)
    criterion = spec.get("filter") if gold else None
    if criterion:
        flag = criterion["column"]
        if flag == name or flag not in header:
            raise Invalid("invalid_filter_column")
        flag_index = header.index(flag)
        include, exclude = (set(map(identifier, criterion[k])) for k in ("include", "exclude"))
        if not include or not exclude or include & exclude:
            raise Invalid("invalid_filter_codes")
    omit = {name}
    if criterion:
        omit.add(flag)
    # Explicit GT projection prevents eligibility flags or exclusion reasons entering the score.
    selected = spec.get("columns") if gold else None
    if selected is None:
        selected = [{"column": h} for h in header if h not in omit]
    fields, labels = [], {}
    for item in selected:
        col = item["column"]
        key = item.get("key", col)
        if col in omit or col not in header or not isinstance(key, str) or not key or key in labels:
            raise Invalid("invalid_projection")
        fields.append(header.index(col))
        labels[key] = {"label": item.get("label", col), "group": item.get("group", "")}
    if len(set(fields)) != len(fields) or (gold and not fields):
        raise Invalid("invalid_projection")
    seen, rows = set(), {}
    for row in stream:
        pid = identifier(row[idx])
        if not pid:
            raise Invalid("empty_id")
        if pid in seen:
            raise Invalid("duplicate_id")
        if pid not in universe:
            raise Invalid("id_outside_population")
        seen.add(pid)
        if criterion:
            code = identifier(row[flag_index])
            if code in exclude:
                continue
            if code not in include:
                raise Invalid("unknown_filter_code")
        rows[pid] = tuple(row[i] for i in fields)
    if gold and spec.get("covers_population") and seen != universe:
        raise Invalid("population_mismatch")
    if gold and not rows:
        raise Invalid("empty_gt")
    table = Table(tuple(labels), rows, name, labels if gold else {})
    if not gold and spec.get("variables"):
        attach_variables(table, base / spec["variables"])
    return table


def attach_variables(table: Table, path: Path):
    """Optional context only. It cannot add columns or invalidate a final table."""
    try:
        obj = load(path)
        items = obj["variables"] if isinstance(obj, dict) else obj
        if not isinstance(items, list):
            raise TypeError
        labels = {}
        for item in items:
            key = item["name"]
            if key in table.columns:
                if key in labels:
                    raise ValueError
                labels[key] = {k: item[k] for k in ("definition", "unit", "categories") if k in item}
        table.labels = labels
    except (OSError, KeyError, TypeError, ValueError):
        table.warnings.append("variables_ignored")


def load_reference(base: Path, config: dict) -> Reference:
    universe = population_ids(base, config["population"])
    return Reference(read_table(base, config["gt"], universe, gold=True), universe)
