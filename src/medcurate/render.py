"""Build what the agent sees in an episode: the context (environment, output contract, data description) and the
prompt, and lint descriptions for leaked answers.

The context goes into /workspace/CLAUDE.md, which Claude Code loads by itself (task agent.context = "claude_md"),
or in front of the prompt (agent.context = "prompt"). It is assembled from templates/: the environment and the outputs
part of the mode (environment.md + outputs.md for mode "table", environment_log.md + outputs_<mode>.md for the
others), for mode "extract" the list of variables to extract, and the task's data description unless the level is
"none" (the default of the workflow experiments; harness setting description). Modes:

  curate   choose the variables and the cohort and build the patient table (the baseline)
  select   experiment A: choose the variables only (variables.json + log, no patient table)
  extract  experiment B: the variables are given (the task's gold variable list); build the patient table with
           exactly those columns. With given_cohort, the patients are given too (the gold final cohort's IDs, in a
           read-only file mounted at GIVEN_MOUNT).
  stage_a  workflow stage A: variables + eligibility criteria, no patient table
  stage_b  workflow stage B: build the patient table from the variables and criteria in INPUT_DIR (read-only)
  full     the whole curation in one session (workflow "single"): variables, eligibility criteria and the patient
           table, so it is scored like stage A and stage B together
  table    workflow "vanilla" (the default): only the final curated table, curated_data.csv, in a shape of the
           agent's choosing; its patients are scored

The prompt is the researcher's request unless a workflow passes the one its meta-prompt step wrote. With work
notes on (harness setting work_notes), the context also asks the agent to keep a notes file (templates/work_notes.md).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from medcurate.config import Task

TEMPLATES = Path(__file__).resolve().parent / "templates"
OUTPUT_DIR = "/workspace/output"
GIVEN_MOUNT = "/data/given"   # mode extract with a given cohort: GIVEN_FILE lists the patients' IDs (read-only)
GIVEN_FILE = "patients.csv"
INPUT_DIR = "/workspace/input"  # stage_b: the earlier stage's (or gold) variables and criteria, read-only
MODES = ("curate", "select", "extract", "stage_a", "stage_b", "full", "table")
WORK_NOTES = TEMPLATES / "work_notes.md"
NO_DESCRIPTION = "none"   # description level: no data description in the instructions
_TOKEN = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
_HUMAN_NOTE = re.compile(r"\A\s*<!--.*?-->\s*", re.S)  # a leading HTML comment is a note for maintainers only


def fill(text: str, values: dict[str, str], what: str) -> str:
    missing = sorted({m.group(1) for m in _TOKEN.finditer(text)} - values.keys())
    if missing:
        raise SystemExit(f"{what}: unknown template field(s) {', '.join(missing)}")
    return _TOKEN.sub(lambda m: values[m.group(1)], text)


def read_agent_text(path: Path) -> str:
    return _HUMAN_NOTE.sub("", path.read_text()).strip() + "\n"


@dataclass(frozen=True)
class EpisodeInputs:
    description_level: str
    context: str          # environment + contract + data description
    prompt: str           # what Claude Code receives with -p
    claude_md: str | None  # written to /workspace/CLAUDE.md when agent.context == "claude_md"
    mode: str = "curate"
    given_cohort: bool = False

    def sha256(self) -> dict[str, str]:
        h = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
        return {"context": h(self.context), "prompt": h(self.prompt)}


def template_values(task: Task) -> dict[str, str]:
    c = task.contract
    return {"raw_mount": task.raw_mount, "output_dir": OUTPUT_DIR, "variables_file": c.variables_file,
            "cohort_file": c.cohort_file, "log_file": c.log_file, "id_column": c.id_column,
            "criteria_file": c.criteria_file, "curated_file": c.curated_file, "input_dir": INPUT_DIR}


def request_text(task: Task) -> str:
    """The researcher's request as the agent receives it."""
    return fill(read_agent_text(task.prompt_file), template_values(task), "prompt")


def template_files(mode: str) -> list[Path]:
    """Mode table (workflow vanilla) has the plain files; the other modes also point to a log, each its own outputs."""
    if mode == "table":
        return [TEMPLATES / "environment.md", TEMPLATES / "outputs.md"]
    return [TEMPLATES / "environment_log.md", TEMPLATES / f"outputs_{mode}.md"]


def context_template(mode: str, work_notes: bool = False, description: bool = True) -> str:
    env, outputs = (read_agent_text(p).strip() for p in template_files(mode))
    sections = [env, f"# Required outputs\n\n{outputs}"]
    if mode == "extract":
        sections.append("# Variables to extract\n\n{{variables_table}}")
    if work_notes:
        sections.append(read_agent_text(WORK_NOTES).strip())
    if description:
        sections.append("# Data description\n\n{{description}}")
    return "\n\n".join(sections) + "\n"


def variables_table(task: Task) -> str:
    """The variables mode "extract" asks for: gold key as the column name, the gold label (with its coding) and the
    optional definition from gold_variables.toml as the meaning."""
    rows = ["| column | meaning |", "|---|---|"]
    for v in task.gold_variables():
        meaning = v.column + (f". {v.definition}" if v.definition else "")
        rows.append(f"| {v.key} | {meaning.replace('|', chr(92) + '|')} |")
    return "\n".join(rows)


def cohort_rule(task: Task, given: bool) -> str:
    if given:
        return (f"The patients are fixed too: `{GIVEN_MOUNT}/{GIVEN_FILE}` lists their IDs in the column "
                f"`{task.contract.id_column}`. Include exactly these patients, one row each.")
    return "Choose the patients who belong in the final cohort yourself."


def build_inputs(task: Task, level: str, context_mode: str | None = None, mode: str = "curate",
                 given_cohort: bool = False, prompt: str | None = None, work_notes: bool = False) -> EpisodeInputs:
    if mode not in MODES:
        raise SystemExit(f"unknown mode {mode!r} (one of {', '.join(MODES)})")
    if given_cohort and mode != "extract":
        raise SystemExit("a given cohort applies to mode extract only")
    where = context_mode or task.agent.context
    values = template_values(task)
    extra = {}
    if level != NO_DESCRIPTION:
        extra["description"] = fill(read_agent_text(task.description_path(level)), values, f"description {level}").strip()
    if mode == "extract":
        extra |= {"variables_table": variables_table(task), "cohort_rule": cohort_rule(task, given_cohort)}
    context = fill(context_template(mode, work_notes, level != NO_DESCRIPTION), {**values, **extra},
                   f"agent template ({mode})")
    request = request_text(task) if prompt is None else prompt
    if where == "claude_md":
        return EpisodeInputs(level, context, request, context, mode, given_cohort)
    if where == "prompt":
        return EpisodeInputs(level, context, f"{context}\n---\n\n{request}", None, mode, given_cohort)
    raise SystemExit(f"unknown context mode {where!r}")


# Words of gold column labels that are too generic to signal a leak.
GENERIC_WORDS = {"date", "status", "positive", "negative", "other", "unknown", "available", "free", "text",
                 "if", "e.g", "to", "yr", "of", "and", "or", "the"}


def leak_terms(task: Task) -> set[str]:
    """Distinctive words of the gold column labels, e.g. 'cirrhosis', 'microvascular', 'ca 19-9'."""
    allow = {a.lower() for a in task.leakage_allow}
    terms = set()
    for v in task.gold_variables():
        label = re.sub(r"\(.*?\)", " ", v.column)          # drop codings such as (1=Positive, 0=Negative)
        terms.update(w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9/-]{2,}", label))
        if re.search(r"CA\s*19-9", v.column):
            terms.add("ca 19-9")
    return {t for t in terms if t not in GENERIC_WORDS and t not in allow}


def lint_descriptions(task: Task) -> dict[str, list[str]]:
    """For each description level (plus the shared template), the gold-label words it contains.

    Descriptions must be task-agnostic: a data dictionary written without knowing the research question. A gold
    word in a description is a likely leak; allow genuine raw-column names in task.toml [leakage] allow.
    """
    terms = leak_terms(task)
    parts = dict.fromkeys([*(p for m in MODES for p in template_files(m)), WORK_NOTES])  # every fixed template
    meta = Path(__file__).resolve().parents[2] / "configs" / "metaprompt" / "template.md"
    texts = {"template": "\n".join(read_agent_text(p) for p in parts),
             **{lvl: read_agent_text(p) for lvl, p in task.descriptions.items()},
             "metaprompt": meta.read_text()}
    hits = {}
    for name, text in texts.items():
        low = text.lower()
        found = sorted(t for t in terms if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", low))
        if found:
            hits[name] = found
    return hits
