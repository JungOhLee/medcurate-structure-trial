# Design notes: ICC recurrence baseline

Decisions of 2026-11-08 (working notes: Notion "Baseline experiment with private data (261108)").

## Task

Resectable intrahepatic cholangiocarcinoma; the study is post-operative recurrence prediction with a clinical model
and a pre-operative MRI model. The researcher's request (`tasks/icc_recurrence/prompt.md`) asks the agent to curate
the clinical variables and, for imaging, the exams and dates to download. Six raw tables: blood tests, BMI, imaging
exams, inpatient/outpatient documents, pathology and operation records. Gold: one clinician-reviewed table (ID, 28
variables, an exclusion flag and reason).

## Decisions

| topic | decision |
|---|---|
| join key | `연구별 환자 ID` alone is enough |
| description | **`DB_schema` (schema only)** is the baseline: tables, grain, key, column glosses, structural caveats, written from header lines only. No value-level information |
| value-level description ("Layer 2") | not written for the baseline; the agent can explore the data itself. If needed later, generate it inside the sandbox (per-column sample values, as EMR-AGENT does) rather than by hand |
| BMI without measurement date | accepted as a data limitation |
| output contract | `variables.json` (per variable: name, definition, source, method, values), `cohort.csv` (final curated table, one row per patient; exam names and dates as columns), `curation_log.md` (cohort criteria, assumptions) |
| variable descriptions | added 2026-11-08: the agent states what each extracted variable means, where it comes from and how it was derived. M1 annotators and the judge map from that description rather than from the name alone, and the descriptions are the material for error analysis |
| gold cohort flag | `Exclusion` is `0` (67), `1` (26, with a reason) or empty (129, no reason, variables filled like the `0` rows). Empty means not excluded, so the gold final cohort is the 196 patients with `0` or an empty flag (decided 2026-11-08) |
| evaluation | M1 variable selection + M2 cohort F1 only. Value-level accuracy and an imaging-exam manifest score are not part of this project |
| agent budget and server | changed 2026-11-09 after the first round: 6 h and 1000 turns per episode (was 90 min, 150; the time limit, not the turn count, should end a slow episode), since no baseline episode finished in 90 min and the server was mostly re-prefilling. vLLM serves 256k with prefix caching while Claude Code is told 128k, so its compaction at about 100k keeps a large margin for its undercount of Korean tool output. The prompts did not change |
| imaging `검사결과` x4 | resolved 2026-11-08 from aggregate statistics, without reading rows: column 1 is the whole report (`[Conclusion]`, column 2's text, `[Finding]`, column 3's text), column 2 the conclusion, column 3 the findings, column 4 always empty; about 5% of exams have no report. `DB_schema` states only that `검사결과.3` is empty (decided 2026-11-08); the meaning of columns 1-3 is value-level (Layer 2) information, left for the agent to find |

## Experiments A and B (modes `select` and `extract`)

The baseline asks the agent to do everything at once: choose the variables, choose the cohort, extract the values.
The two follow-up experiments separate the steps.

- **A, variable selection only** (`--mode select`): same request, data and description; the outputs section asks for
  the variables the study needs, each with definition, source, method and values, and explicitly no patient table.
  Scored with M1.
- **B, extraction with the variables given** (`--mode extract`): `CLAUDE.md` gains a "Variables to extract" table
  built from `gold_variables.toml` (the key as the column name, the gold label with its coding, and an optional
  `definition`). The agent fills a table with exactly those columns. It still chooses the patients, so M2 applies:
  the user decided (2026-11-09) that B gives the variables and the original request but not the patients.
  `--given-cohort` (the gold final cohort's IDs, read-only) exists but is not used for B. This is the
  "oracle-schema" level of the notes. B keeps `variables.json` (decided 2026-11-09): not scored, it records the agent's interpretation, source, rule and
  coding per given variable, for error analysis. Open: whether to add clinician-written
  definitions to `gold_variables.toml`, and how to score values.

The curate-mode context is byte-identical to what the first run received (tested by hash in `tests/test_render.py`).

## Why the schema only, not more

EMR-AGENT (Lee et al., arXiv 2510.00549) gave its agent schema information with 10 sample values per column, an
existing database manual (for SICdb, the vendor wiki) and expert evaluation memos, and let it query the database.
Removing the documents lowered cohort F1 only modestly (0.94→0.84, 0.93→0.92, 0.81→0.75 on MIMIC-III, eICU, SICdb
with Claude-3.5-Sonnet) but code mapping sharply. A hospital extract like ours comes with no manual, so a schema-only
description is the realistic starting point; richer levels are ablations:

| level | content | role |
|---|---|---|
| `DB_overall` | file list | lower bound |
| `DB_schema` | schema only (plus: the empty imaging `검사결과.3`) | baseline |
| D2 / D2-auto | + value-level semantics (hand-written / generated in the sandbox) | ablation |
| D3 | + task-specific hints | guided upper bound, not a baseline |
| oracle-schema | + the gold variable list and codings (no values) | isolates extraction from selection |

`DB_overall` and `DB_schema` are D0 and D1 in the Notion notes (renamed 2026-11-08). The other levels are not
written yet and keep their working names.

## Fairness rules

- Descriptions are task-agnostic; `medcurate lint` checks them against the gold labels.
- The contract fixes file formats only, with no example variable names or cohort criteria.
- Nobody answers the agent's questions; it records assumptions in `curation_log.md`.
- The gold file is never mounted into the sandbox.
