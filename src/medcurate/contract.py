"""Check an episode's outputs against the output contract. Reports counts and column names, never cell values."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from medcurate.config import Contract
from medcurate.csvio import norm_value, read_csv

# What the agent must say about every variable it extracted (the outputs templates ask for these keys).
SPEC_FIELDS = ("definition", "source", "method", "values")
# Files each mode must produce (render.MODES): select (experiment A) and stage_a have no patient table.
REQUIRED = {"curate": ("variables", "cohort", "log"), "select": ("variables", "log"),
            "extract": ("variables", "cohort", "log"), "stage_a": ("variables", "criteria", "log"),
            "stage_b": ("variables", "cohort", "log"), "full": ("variables", "criteria", "cohort", "log"),
            "table": ("curated",)}
# Modes whose variables M1 judges. Mode table writes no variable list: only its patients are scored.
JUDGED = ("curate", "select", "stage_a", "full")
EXPECTS_COLUMNS = ("extract", "stage_b")   # modes whose cohort columns are fixed in advance
CRITERIA_LISTS = ("inclusion", "exclusion")


@dataclass
class AgentVariable:
    name: str
    spec: dict[str, str] = field(default_factory=dict)  # the agent's own account of the variable: SPEC_FIELDS
                                                        # plus any other keys it wrote, as text

    def missing(self) -> list[str]:
        return [f for f in SPEC_FIELDS if not self.spec.get(f)]


@dataclass
class ContractCheck:
    mode: str = "curate"
    variables_ok: bool = False
    cohort_ok: bool = False
    log_ok: bool = False
    criteria_ok: bool = False
    curated_ok: bool = False
    n_curated_rows: int = 0
    n_curated_columns: int = 0
    n_inclusion: int = 0
    n_exclusion: int = 0
    n_criteria_without_rule: int = 0
    has_index_date: bool = False
    n_variables: int = 0
    n_variables_incomplete: int = 0                     # variables missing at least one of SPEC_FIELDS
    missing_spec_fields: dict[str, int] = field(default_factory=dict)
    n_cohort_rows: int = 0
    n_cohort_columns: int = 0
    n_duplicate_ids: int = 0
    n_empty_ids: int = 0
    variables_not_in_cohort: list[str] = field(default_factory=list)
    cohort_columns_not_in_variables: list[str] = field(default_factory=list)
    expected_missing: list[str] = field(default_factory=list)       # extract: listed variables with no column
    unexpected_columns: list[str] = field(default_factory=list)     # extract: columns that were not listed
    problems: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        ok = {"variables": self.variables_ok, "cohort": self.cohort_ok, "log": self.log_ok,
              "criteria": self.criteria_ok, "curated": self.curated_ok}
        missing = [n for n in REQUIRED[self.mode] if not ok[n]]
        if not missing:
            return "ok_with_warnings" if self.problems else "ok"
        return "invalid_" + "+".join(missing)

    def to_dict(self) -> dict:
        return {"status": self.status, **asdict(self)}


def _as_text(value) -> str:
    if value is None:
        return ""
    return value.strip() if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def load_variables(path: Path) -> tuple[list[AgentVariable] | None, str | None]:
    """(variables, problem).

    The contract asks for a JSON array of objects with "name" and SPEC_FIELDS. A bare name string in place of an
    object, and the array wrapped as {"variables": [...]}, are read too; missing descriptions are a warning in
    check_outputs, not a failure.
    """
    if not path.exists():
        return None, "missing"
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, UnicodeDecodeError) as e:
        return None, f"not valid JSON ({type(e).__name__})"
    if isinstance(obj, dict) and isinstance(obj.get("variables"), list):
        obj = obj["variables"]
    if not isinstance(obj, list):
        return None, "not a JSON array"
    out = []
    for item in obj:
        if isinstance(item, str):
            item = {"name": item}
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"].strip():
            return None, 'array items must be objects with a non-empty "name"'
        spec = {str(k): text for k, v in item.items() if k != "name" and (text := _as_text(v))}
        out.append(AgentVariable(item["name"].strip(), spec))
    return out, None


def load_criteria(path: Path) -> tuple[dict | None, str | None]:
    """(criteria, problem). A JSON object with "index_date" and the arrays "inclusion" and "exclusion" of objects
    with a non-empty "criterion" (or "text")."""
    if not path.exists():
        return None, "missing"
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, UnicodeDecodeError) as e:
        return None, f"not valid JSON ({type(e).__name__})"
    if not isinstance(obj, dict):
        return None, "not a JSON object"
    out = {"index_date": obj.get("index_date")}
    for key in CRITERIA_LISTS:
        items = obj.get(key) or []
        if not isinstance(items, list):
            return None, f'"{key}" is not an array'
        if not all(isinstance(i, dict) and _as_text(i.get("criterion") or i.get("text")) for i in items):
            return None, f'"{key}" items must be objects with a non-empty "criterion"'
        out[key] = items
    return out, None


def load_cohort(path: Path, id_column: str) -> tuple[list[str] | None, list[str] | None, str | None]:
    """(header, ids, problem) for the cohort file."""
    if not path.exists():
        return None, None, "missing"
    try:
        header, rows, _ = read_csv(path)
    except (ValueError, OSError) as e:
        return None, None, f"unreadable ({e})"
    if not header:
        return None, None, "empty file"
    if id_column not in header:
        return header, None, f"no {id_column!r} column"
    i = header.index(id_column)
    ids = [norm_value(r[i]) if i < len(r) else "" for r in rows if any(cell.strip() for cell in r)]
    return header, ids, None


def load_table(path: Path) -> tuple[list[str] | None, int, str | None]:
    """(header, number of non-empty rows, problem) for a CSV whose shape the agent chose."""
    if not path.exists():
        return None, 0, "missing"
    try:
        header, rows, _ = read_csv(path)
    except (ValueError, OSError) as e:
        return None, 0, f"unreadable ({e})"
    if not header:
        return None, 0, "empty file"
    return header, sum(1 for r in rows if any(cell.strip() for cell in r)), None


def check_outputs(output_dir: Path, contract: Contract, mode: str = "curate",
                  expected: list[str] | None = None) -> ContractCheck:
    """`expected`: for modes extract and stage_b, the variable names the cohort table must have as columns."""
    chk = ContractCheck(mode=mode)
    if "curated" in REQUIRED[mode]:
        header, n_rows, problem = load_table(output_dir / contract.curated_file)
        if header is None:
            chk.problems.append(f"{contract.curated_file}: {problem}")
        else:
            chk.curated_ok, chk.n_curated_rows, chk.n_curated_columns = True, n_rows, len(header)
            if not n_rows:
                chk.problems.append(f"{contract.curated_file}: no rows")
        return chk                               # mode table asks for nothing else
    variables, problem = load_variables(output_dir / contract.variables_file)
    names = None
    if variables is None:
        chk.problems.append(f"{contract.variables_file}: {problem}")
    else:
        names = [v.name for v in variables]
        chk.variables_ok = True
        chk.n_variables = len(names)
        if len(set(names)) != len(names):
            chk.problems.append(f"{contract.variables_file}: duplicate names")
        missing = Counter(f for v in variables for f in v.missing())
        chk.missing_spec_fields = {f: missing[f] for f in SPEC_FIELDS if missing[f]}
        chk.n_variables_incomplete = sum(1 for v in variables if v.missing())
        if chk.n_variables_incomplete:
            chk.problems.append(f"{contract.variables_file}: {chk.n_variables_incomplete} of {len(variables)} "
                                "variables lack " + ", ".join(f"{f} ({n})" for f, n in chk.missing_spec_fields.items()))

    header = None
    if "cohort" in REQUIRED[mode]:               # mode select (experiment A) has no patient table
        header, ids, problem = load_cohort(output_dir / contract.cohort_file, contract.id_column)
        if ids is None:
            chk.problems.append(f"{contract.cohort_file}: {problem}")
        else:
            chk.cohort_ok = True
            chk.n_cohort_rows = len(ids)
            chk.n_cohort_columns = len(header)
            chk.n_empty_ids = sum(1 for x in ids if not x)
            nonempty = [x for x in ids if x]
            chk.n_duplicate_ids = len(nonempty) - len(set(nonempty))
            if chk.n_duplicate_ids:
                chk.problems.append(f"{contract.cohort_file}: {chk.n_duplicate_ids} duplicate patient IDs "
                                    "(the contract asks for one row per patient)")
            if chk.n_empty_ids:
                chk.problems.append(f"{contract.cohort_file}: {chk.n_empty_ids} rows without a patient ID")

    if names is not None and header is not None:
        cols = [h for h in header if h != contract.id_column]
        chk.variables_not_in_cohort = [n for n in names if n not in cols]
        chk.cohort_columns_not_in_variables = [c for c in cols if c not in names]
        if chk.variables_not_in_cohort or chk.cohort_columns_not_in_variables:
            chk.problems.append("variables.json and the cohort columns differ")
    if "criteria" in REQUIRED[mode]:
        criteria, problem = load_criteria(output_dir / contract.criteria_file)
        if criteria is None:
            chk.problems.append(f"{contract.criteria_file}: {problem}")
        else:
            chk.criteria_ok = True
            chk.n_inclusion, chk.n_exclusion = len(criteria["inclusion"]), len(criteria["exclusion"])
            chk.has_index_date = bool(criteria["index_date"])
            chk.n_criteria_without_rule = sum(1 for k in CRITERIA_LISTS for i in criteria[k]
                                              if not _as_text(i.get("rule")))
            if not chk.n_inclusion + chk.n_exclusion:
                chk.problems.append(f"{contract.criteria_file}: no inclusion or exclusion criteria")
            if not chk.has_index_date:
                chk.problems.append(f"{contract.criteria_file}: no index_date")
            if chk.n_criteria_without_rule:
                chk.problems.append(f"{contract.criteria_file}: {chk.n_criteria_without_rule} criteria without a rule")

    if mode in EXPECTS_COLUMNS and expected is not None and header is not None:
        cols = [h for h in header if h != contract.id_column]
        chk.expected_missing = [k for k in expected if k not in cols]
        chk.unexpected_columns = [c for c in cols if c not in expected]
        if chk.expected_missing:
            chk.problems.append(f"{contract.cohort_file}: {len(chk.expected_missing)} of {len(expected)} listed "
                                "variables have no column")
        if chk.unexpected_columns:
            chk.problems.append(f"{contract.cohort_file}: {len(chk.unexpected_columns)} columns were not listed")

    log = output_dir / contract.log_file
    if log.exists() and log.read_text(errors="replace").strip():
        chk.log_ok = True
    else:
        chk.problems.append(f"{contract.log_file}: missing or empty")
    return chk
