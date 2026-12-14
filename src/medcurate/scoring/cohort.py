"""M2: the agent's final cohort against the gold final cohort, as a confusion matrix over the gold table's patients.

The gold table lists every screened patient (included and excluded). When the raw extract holds exactly those
patients, including everyone already scores high precision and F1, so the useful numbers are the excluded patients
the agent also excluded (TN, specificity) next to the patients it kept (recall); include_all_reference() gives the
include-everyone line to read F1 against."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from medcurate.config import Task
from medcurate.contract import load_cohort
from medcurate.csvio import norm_value, read_csv, read_header


@dataclass(frozen=True)
class GoldCohort:
    included: frozenset[str]
    excluded: frozenset[str]
    n_rows: int
    n_unrecognized: int        # rows whose include-column value is in neither include_values nor exclude_values
    n_duplicate_ids: int
    n_empty_ids: int

    @property
    def all_ids(self) -> frozenset[str]:
        return self.included | self.excluded


def check_gold_header(task: Task) -> dict:
    """Header-only check that the gold file has every column the task refers to."""
    header = read_header(task.gold_csv_path())
    needed = [task.gold.id_column, task.gold.include_column] + [v.column for v in task.gold_variables()]
    return {"n_columns": len(header), "missing_columns": [c for c in needed if c not in header],
            "unused_columns": [c for c in header if c not in needed]}


def load_gold_cohort(task: Task, allow_unrecognized: bool = False) -> GoldCohort:
    header, rows, _ = read_csv(task.gold_csv_path())
    g = task.gold
    for col in (g.id_column, g.include_column):
        if col not in header:
            raise SystemExit(f"gold file has no {col!r} column")
    i_id, i_inc = header.index(g.id_column), header.index(g.include_column)
    inc_vals = {norm_value(v) for v in g.include_values}
    exc_vals = {norm_value(v) for v in g.exclude_values}
    included, excluded, seen = set(), set(), set()
    n_rows = n_unrec = n_dup = n_empty = 0
    for r in rows:
        if not any(cell.strip() for cell in r):
            continue
        n_rows += 1
        pid = norm_value(r[i_id]) if i_id < len(r) else ""
        flag = norm_value(r[i_inc]) if i_inc < len(r) else ""
        if not pid:
            n_empty += 1
            continue
        if pid in seen:
            n_dup += 1
        seen.add(pid)
        if flag in inc_vals:
            included.add(pid)
        elif flag in exc_vals:
            excluded.add(pid)
        else:
            n_unrec += 1
            excluded.add(pid)  # counted as not in the final cohort
    if n_unrec and not allow_unrecognized:
        raise SystemExit(f"gold: {n_unrec} row(s) have a {g.include_column!r} value outside include_values "
                         f"{sorted(inc_vals)} and exclude_values {sorted(exc_vals)}; fix task.toml "
                         "(run `medcurate gold-check`) or pass --allow-unrecognized")
    return GoldCohort(frozenset(included), frozenset(excluded - included), n_rows, n_unrec, n_dup, n_empty)


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def confusion_metrics(tp: int, fp: int, fn: int, tn: int) -> dict:
    """Precision, recall, F1, specificity, balanced accuracy and MCC of a 2x2 table (fp: within the gold table)."""
    p, r, f = prf(tp, fp, fn)
    spec = tn / (tn + fp) if tn + fp else 0.0
    den = ((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)) ** 0.5
    return {"precision": p, "recall": r, "f1": f, "specificity": spec, "balanced_accuracy": (r + spec) / 2,
            "mcc": (tp * tn - fp * fn) / den if den else 0.0}


def include_all_reference(gold: GoldCohort) -> dict:
    """Scores of a cohort that keeps every patient in the gold table (the floor when raw = gold patients)."""
    n_inc, n_exc = len(gold.included), len(gold.excluded)
    return {"n_pred": n_inc + n_exc, "tp": n_inc, "fp": n_exc, "fn": 0, "tn": 0,
            **confusion_metrics(n_inc, n_exc, 0, 0)}


def score_cohort(output_dir: Path, task: Task, gold: GoldCohort) -> tuple[dict, dict[str, list[str]]]:
    """(score, id lists). The id lists (tp/fp/fn/tn) are for optional error analysis files, never for printing.

    The 2x2 table is over the gold table's patients: rows = agent kept / dropped, columns = gold included / excluded.
    Kept patients absent from the gold table are counted separately (fp_not_in_gold) and also in fp and precision.
    A missing or unreadable cohort.csv scores 0 on every metric."""
    _, ids, problem = load_cohort(output_dir / task.contract.cohort_file, task.contract.id_column)
    if ids is None:
        return unscorable(f"cohort_{problem}", gold), {}
    return score_ids({x for x in ids if x}, gold)


def unscorable(status: str, gold: GoldCohort) -> dict:
    return {"status": status, "n_pred": 0, "n_gold": len(gold.included), "n_gold_excluded": len(gold.excluded),
            "tp": 0, "fp": 0, "fn": len(gold.included), "tn": 0, "fp_gold_excluded": 0, "fp_not_in_gold": 0,
            "precision": 0.0, "recall": 0.0, "f1": 0.0, "specificity": 0.0, "balanced_accuracy": 0.0, "mcc": 0.0}


def find_id_column(header: list[str], rows: list[list[str]], id_column: str, known: frozenset[str]) -> str | None:
    """The column that holds the patient IDs of a table whose shape the agent chose: the task's ID column name if it
    is there, else the column with the most values among the gold table's IDs, if at least half of its distinct
    values are such IDs."""
    if id_column in header:
        return id_column
    best, best_hits = None, 0
    for i, name in enumerate(header):
        values = {norm_value(r[i]) for r in rows if i < len(r) and r[i].strip()}
        hits = len(values & known)
        if hits > best_hits and hits * 2 >= len(values):
            best, best_hits = name, hits
    return best


def score_curated(output_dir: Path, task: Task, gold: GoldCohort) -> tuple[dict, dict[str, list[str]]]:
    """Mode table: the patients of the curated table (the distinct IDs in its patient ID column) against the gold
    cohort. A missing table, or one without a recognizable patient ID column, scores 0."""
    path = output_dir / task.contract.curated_file
    if not path.exists():
        return unscorable("curated_missing", gold), {}
    try:
        header, rows, _ = read_csv(path)
    except (ValueError, OSError):
        return unscorable("curated_unreadable", gold), {}
    col = find_id_column(header or [], rows, task.contract.id_column, gold.all_ids)
    if col is None:
        return {**unscorable("curated_no_patient_id_column", gold), "id_column": None}, {}
    i = header.index(col)
    score, id_lists = score_ids({norm_value(r[i]) for r in rows if i < len(r) and r[i].strip()}, gold)
    return {**score, "id_column": col, "id_column_named": col == task.contract.id_column}, id_lists


def score_ids(pred: set[str], gold: GoldCohort) -> tuple[dict, dict[str, list[str]]]:
    n_gold, n_exc = len(gold.included), len(gold.excluded)
    tp, fp, fn = pred & gold.included, pred - gold.included, gold.included - pred
    tn = gold.excluded - pred
    fp_in = fp & gold.excluded                     # screened by the gold curators, then excluded
    m = confusion_metrics(len(tp), len(fp_in), len(fn), len(tn))
    m["precision"], _, m["f1"] = prf(len(tp), len(fp), len(fn))   # precision counts every kept patient
    score = {"status": "ok", "n_pred": len(pred), "n_gold": n_gold, "n_gold_excluded": n_exc,
             "tp": len(tp), "fp": len(fp), "fn": len(fn), "tn": len(tn),
             "fp_gold_excluded": len(fp_in),
             "fp_not_in_gold": len(fp - gold.all_ids),           # never in the gold table at all
             **m}
    return score, {"tp": sorted(tp), "fp": sorted(fp), "fn": sorted(fn), "tn": sorted(tn)}
