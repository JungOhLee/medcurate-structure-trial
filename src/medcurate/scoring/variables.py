"""M1: variable selection, scored from a mapping of agent variable names to gold variable keys.

A mapping says, for each (episode, agent variable), which gold variables it carries: a set of gold keys, the
empty set ("none": no gold variable), or nothing yet (unjudged). Mappings come from people (m1/human.csv) or an
LLM judge (m1/judge.csv); both use the same cell syntax, so either can be scored and the two can be compared.
Both see the agent's own description of each variable (definition, source, method, values), not only its name.

  precision = agent variables mapped to at least one gold variable / agent variables judged so far
  recall    = gold variables covered by at least one agent variable / all gold variables
Unjudged variables are left out of precision and reported (n_unjudged), so a half-done sheet is not read as 0.
Many-to-one (two agent variables for one gold variable) and one-to-many (one agent variable carrying several gold
variables, e.g. a combined pTNM column) are both allowed.
"""

from __future__ import annotations

import csv
from pathlib import Path

from medcurate.config import Contract, GoldVariable
from medcurate.contract import SPEC_FIELDS, AgentVariable, load_cohort, load_variables

NONE = "none"
SEP = ";"
JUDGE_FIELDS = ["episode", "agent_variable", "gold_keys", "rationale"]
# The agent's description of each variable sits next to the name so annotators judge what it says it extracted.
SPEC_COLUMNS = [f"agent_{f}" for f in SPEC_FIELDS] + ["agent_other"]
HUMAN_FIELDS = ["episode", "agent_variable", *SPEC_COLUMNS, "judge_gold_keys", "judge_rationale", "human_gold_keys",
                "human_note"]

Mapping = dict[tuple[str, str], frozenset[str] | None]


def agent_variable_specs(output_dir: Path, contract: Contract) -> tuple[list[AgentVariable], str]:
    """(variables, source). variables.json is the contract; if it is unusable, the cohort header (names only)."""
    variables, _ = load_variables(output_dir / contract.variables_file)
    if variables is not None:
        first = {}
        for v in variables:
            first.setdefault(v.name, v)
        return list(first.values()), "variables_json"
    header, _, _ = load_cohort(output_dir / contract.cohort_file, contract.id_column)
    if header:
        return [AgentVariable(h) for h in dict.fromkeys(header) if h != contract.id_column], "cohort_header_fallback"
    return [], "none"


def agent_variables(output_dir: Path, contract: Contract) -> tuple[list[str], str]:
    """(names, source); see agent_variable_specs."""
    variables, source = agent_variable_specs(output_dir, contract)
    return [v.name for v in variables], source


def spec_columns(v: AgentVariable) -> dict[str, str]:
    """The agent's description of a variable as annotation-sheet cells (SPEC_COLUMNS)."""
    other = "; ".join(f"{k}: {t}" for k, t in v.spec.items() if k not in SPEC_FIELDS)
    return {**{f"agent_{f}": v.spec.get(f, "") for f in SPEC_FIELDS}, "agent_other": other}


def format_keys(keys: frozenset[str] | None) -> str:
    if keys is None:
        return ""
    return SEP.join(sorted(keys)) if keys else NONE


def parse_keys(cell: str, valid: set[str], where: str) -> frozenset[str] | None:
    cell = (cell or "").strip()
    if not cell:
        return None
    if cell.lower() == NONE:
        return frozenset()
    keys = frozenset(k.strip() for k in cell.replace(",", SEP).split(SEP) if k.strip())
    unknown = sorted(keys - valid)
    if unknown:
        raise SystemExit(f"{where}: unknown gold key(s) {', '.join(unknown)}")
    return keys


def read_mapping(path: Path, column: str, valid: set[str]) -> Mapping:
    out: Mapping = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for n, row in enumerate(csv.DictReader(f), 2):
            out[(row["episode"], row["agent_variable"])] = parse_keys(row.get(column, ""), valid,
                                                                     f"{path.name} line {n}")
    return out


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def score_variables(episode: str, names: list[str], mapping: Mapping, gold: list[GoldVariable]) -> dict:
    keys = {v.key for v in gold}
    judged = {n: mapping.get((episode, n)) for n in names}
    n_unjudged = sum(1 for k in judged.values() if k is None)
    matched = [n for n, k in judged.items() if k]
    covered = set().union(*(judged[n] for n in matched)) & keys
    tp_pred = len(matched)
    n_judged = len(names) - n_unjudged
    p = tp_pred / n_judged if n_judged else 0.0
    r = len(covered) / len(keys) if keys else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    groups = {}
    for v in gold:
        g = groups.setdefault(v.group, [0, 0])
        g[1] += 1
        g[0] += v.key in covered
    return {"n_agent_variables": len(names), "n_matched": tp_pred, "n_unjudged": n_unjudged,
            "n_gold": len(keys), "n_covered": len(covered), "precision": p, "recall": r, "f1": f,
            "covered": sorted(covered), "missed": sorted(keys - covered),
            "group_recall": {g: c / t for g, (c, t) in groups.items()}}


def agreement(a: Mapping, b: Mapping) -> dict:
    """Agreement between two mappings on the items both have judged.

    exact = same gold-key set; kappa = Cohen's kappa on the binary call "maps to some gold variable or not".
    """
    items = [k for k in a if k in b and a[k] is not None and b[k] is not None]
    if not items:
        return {"n_items": 0}
    exact = sum(a[k] == b[k] for k in items) / len(items)
    x = [bool(a[k]) for k in items]
    y = [bool(b[k]) for k in items]
    po = sum(i == j for i, j in zip(x, y)) / len(items)
    px, py = sum(x) / len(items), sum(y) / len(items)
    pe = px * py + (1 - px) * (1 - py)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    return {"n_items": len(items), "exact_agreement": exact, "binary_agreement": po, "binary_kappa": kappa}


__all__ = ["agent_variable_specs", "agent_variables", "agreement", "format_keys", "parse_keys", "read_mapping",
           "score_variables", "spec_columns", "write_csv", "JUDGE_FIELDS", "HUMAN_FIELDS", "NONE"]
