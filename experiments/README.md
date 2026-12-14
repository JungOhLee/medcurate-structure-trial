# 실험

실험 하나는 `experiments/<날짜>-<이름>/`의 카드(`README.md`)와 matrix 하나입니다. 새 실험은 `python3 tools/ws.py new-exp <이름> --kind run|rescore|audit`으로 만듭니다. 카드 맨 위 정보로 아래 표와 README 지도가 자동으로 만들어집니다.

## 카드
<!-- ws:cards -->
| 실험 | 담당 | 종류 | 상태 | base epoch |
|---|---|---|---|---|
| [2026-12-14-maintable-rescore-pinned](2026-12-14-maintable-rescore-pinned/README.md) | 종권 | rescore | dropped | base-2026-11-30 |
| [2026-12-14-maintable-rescore](2026-12-14-maintable-rescore/README.md) | 종권 | rescore | concluded | base-2026-11-30 |
| [2026-12-13-temperature](2026-12-13-temperature/README.md) | 현준 | run | planned | base-2026-12-13 |
| [2026-12-13-gradual](2026-12-13-gradual/README.md) | 현준 | run | active | base-2026-12-13 |
| [2026-11-30-qwen38-baseline](2026-11-30-qwen38-baseline/README.md) | 현준 | run | concluded | base-2026-11-30 |
| [2026-11-26-harness-x-model](2026-11-26-harness-x-model/README.md) | 현준 | run | planned | base-2026-12-13 |
<!-- /ws:cards -->

## 카드로 아직 옮기지 않은 실험 파일
옮길 때는 파일을 그대로 두고 카드의 `matrix:`가 그 파일을 가리키게 합니다. 파일을 옮기면 테스트와 문서의 경로가 깨집니다.

<!-- ws:legacy -->
- `experiments/A_select.env`
- `experiments/B_extract.env`
- `experiments/ablation_qwen38.toml`
- `experiments/baseline.env`
- `experiments/common.env`
- `experiments/smoke.toml`
<!-- /ws:legacy -->

---

## 이전 실험 설명 (구조 개편 전 이 페이지의 내용)


**Current experiments** are the `*.toml` files here: `qwen38_round1` (first round: Qwen3.8 with each harness, the
base and one setting changed at a time), `harness_x_model` (three harnesses on three local models, one session with
the request verbatim), `smoke` and `ablation_qwen38`. How to run them is in the
main [README](../README.md), section "Running a workflow experiment"; the design is in
[docs/experiment_design_v1.html](../docs/experiment_design_v1.html). This page describes the earlier single-harness
experiments (`*.env`, tag `baseline-v1`), kept for comparison.

Each earlier experiment is one `.env` file here; `slurm/submit.sh experiments/<name>.env` runs it (3 episodes on one GPU node,
then the contract check, the LLM judge where it applies, and the score). All three use the task
`tasks/icc_recurrence`: resectable intrahepatic cholangiocarcinoma, curating the data for a post-operative
recurrence study from six raw hospital tables (222 patients). The design decisions behind them are in
`docs/design.md`, the metrics in `docs/scoring.md`.

| experiment | file | question | mode | data description | the agent is also given | it must write | scored with | job time |
|---|---|---|---|---|---|---|---|---|
| Baseline | `baseline.env` | Can the agent curate the study dataset end to end? | `curate` | `DB_schema` | nothing | `variables.json`, `cohort.csv`, `curation_log.md` | M1, M2 | about 4.5 h |
| A | `A_select.env` | Does it choose the variables the study needs? | `select` | `DB_schema` | nothing | `variables.json`, `curation_log.md` | M1 | under 1 h |
| B | `B_extract.env` | Given the variables, does it select the right patients and fill them in? | `extract` | `DB_schema` | the 28 gold variables, not the patients | `cohort.csv` with exactly those columns, `variables.json`, `curation_log.md` | M2, fill rate | about 5 h |

## What the agent receives

Every episode is a fresh Claude Code session in a sandbox without network. It gets two things:

- **The prompt**: the researcher's request, verbatim and in Korean (`tasks/icc_recurrence/prompt.md`), with the
  data path filled in: curate the clinical variables for a recurrence-prediction study, and for imaging, the exams
  and dates to download.
- **`/workspace/CLAUDE.md`**, assembled from the parts below. Which parts change is what defines an experiment.

| section of `CLAUDE.md` | source | Baseline | A | B |
|---|---|---|---|---|
| Working environment (paths, tools, no network, nobody answers questions) | `src/medcurate/templates/environment_log.md` | same | same | same |
| Required outputs | `src/medcurate/templates/outputs_<mode>.md` | `curate` | `select` | `extract` |
| Variables to extract (key, gold label and coding) | `tasks/icc_recurrence/gold_variables.toml` | — | — | added |
| Data description | `tasks/icc_recurrence/descriptions/<level>.md` | `DB_schema` | `DB_schema` | `DB_schema` |

To see exactly what an experiment's agent reads (no data access needed):

```bash
$PY -I bin/medcurate render --task icc_recurrence --mode extract --description DB_schema
```

The data description `DB_schema` lists the six files and, per table, the grain, the key and a gloss for every
column, written from the header lines only and without knowing the research question
(`medcurate lint` checks it for gold-variable words). It contains no values.

The raw tables are mounted read-only at `/data/raw`; the gold table is never mounted. The agent works by writing
and running its own code (Python with pandas, duckdb, ... from `environment.yml`) and must leave its outputs in
`/workspace/output/`.

## The experiments

### Baseline (`curate`)

The whole job in one go: decide the variables, decide the cohort, extract the values. Outputs:

- `variables.json`: one entry per variable with `name`, `definition`, `source`, `method`, `values`.
- `cohort.csv`: the final table, one row per patient, first column `연구별 환자 ID`, one column per variable
  (imaging exams and dates as columns).
- `curation_log.md`: cohort criteria and assumptions.

Scored with M1 (variables, through the LLM judge) and M2 (patients).

### A: variable selection only (`select`)

Same request, data and description; the outputs section asks only for the variables the study needs, each with its
definition, source, derivation method and values, and says not to build the patient table. Scored with M1.

### B: extraction with the variables given (`extract`)

`CLAUDE.md` gains a "Variables to extract" table built from `gold_variables.toml`: the 28 keys as column names,
with the gold label and its coding. The agent fills a table with exactly those columns, so the variables are no
longer its choice, but it still decides **which patients** belong to the study. It is not given the patient list
(decided 2026-11-09); `GIVEN_COHORT=on` (the gold final cohort's IDs, read-only at `/data/given/patients.csv`)
exists for other experiments but is not part of B. B still writes `variables.json`, one entry per given variable
with how the agent interpreted it, its source and rule; it is not scored and serves error analysis. Scored with M2
and the per-variable fill rate. How to score the values themselves is not decided yet.

## Scoring (details in `docs/scoring.md`)

- **M1, variable selection**: the same Qwen model, as LLM judge (temperature 0, thinking on), maps each agent
  variable to the gold variables it carries, from its name and the agent's own description. Precision = matched
  agent variables / judged; recall = gold variables covered / 28; also per gold group and per gold variable.
  The judge is inconsistent in places; treat M1 as a light check and look at the mapping (`m1/judge.csv`).
- **M2, cohort**: the patient IDs in `cohort.csv` against the gold table's 222 patients (196 in the final cohort,
  26 excluded), as a 2×2 confusion matrix: wrongly included (of the 26), wrongly excluded (of the 196),
  specificity, balanced accuracy, MCC, and precision / recall / F1. Since the raw extract holds exactly the gold
  222 patients, keeping everyone already scores F1 0.938 with specificity and MCC 0; `summary.md` prints that
  reference line, and results should be read against it.
- Value accuracy and an imaging-exam manifest score are deliberately not part of this project.

## Common settings (`common.env`)

| | |
|---|---|
| model | Qwen/Qwen3.8-27B (revision `1d4bf0f`), vLLM 0.19.0, 2 x H100, thinking on; see `serving/README.md` |
| server | 256k context, prefix caching on |
| agent harness | Claude Code 2.1.296, headless; every model setting (subagents included) points at the served model |
| context | Claude Code is told 128k and auto-compacts at about 100k |
| budget | 6 h and 1000 turns per episode (`task.toml`); max output 16,384 tokens per turn |
| repeats | 3 episodes per run, all at once on one server |
| judge | same server, temperature 0, `max_tokens` 32,768, batches of 40, failed batches retried at a quarter of the size |

## Running and checking

```bash
slurm/submit.sh experiments/B_extract.env                     # submit; variables set in the shell win
REPEATS=1 slurm/submit.sh experiments/A_select.env            # e.g. a single episode
slurm/submit.sh experiments/baseline.env --exclude=<node>     # extra arguments go to sbatch
REJUDGE="RUN" sbatch --time=01:00:00 -o runs/slurm/%x-%j.out slurm/run.sbatch   # judge and score an existing run again
```

A run lands in `runs/<date>_icc_recurrence[_<mode>]_<description>_qwen38_think-on_n3_job<id>/` (mode 700: it holds
patient data). Read `summary.md` there, then check:

- `medcurate check RUN`: every episode's output contract;
- each `episodes/repNN/result.json`: `status`, `num_turns`, `seconds`, `models_used` (only `qwen38`),
  `other_models` (empty);
- `grep -c " 500 " RUN/proxy.log`: failed model requests (should be 0);
- `run_config.json` and `server.json`: the settings and versions the run actually used.

`medcurate trace RUN rep00` reads an episode's trace. Share only `summary.md`-level aggregates.

## Reproducing

- The tag `baseline-v1` is the state of the code, prompts and settings of the reported second round. Check it out
  to rerun the baseline; develop on branches.
- `run_config.json` records the git commit (and whether the tree was dirty), the Claude Code and bubblewrap
  versions and the sha256 of the rendered `CLAUDE.md` and prompt; `tests/test_render.py` pins the curate-mode
  context by hash.
- Use the same data (`data/README.md`, checksums), the agent environment from `environment.lock.txt`, Claude Code
  2.1.296 and the server in `serving/`.
- The agent's sampling is not seeded and Claude Code exposes no seed, so episodes differ even with identical
  settings (in the reported runs, M2 MCC ranged from 0 to 0.34 across the three baseline episodes). Reproduce
  distributions, not numbers: run at least 3 episodes and report mean ± sd.
- Run time depends on the node (throttled GPUs) and on other jobs; compare tokens and turns as well as minutes.

## History of the settings

| round | when | server | episode budget | judge |
|---|---|---|---|---|
| 1 | 2026-11-08/09 | 128k, no prefix caching | 90 min, 150 turns | `max_tokens` 8,192 |
| 2 (current) | from 2026-11-09 | 256k, prefix caching, Claude Code told 128k | 6 h, 1000 turns | `max_tokens` 32,768, retry in smaller batches |

In round 1 no baseline episode finished within 90 minutes, and B failed (context overflow, turn limit, time
limit); round 2 fixed that, and the prompts did not change. The reported A comes from round 1,
whose episodes ended within 26-36 minutes, well inside both budgets, and was rejudged with the round-2 judge; it was
not rerun under round 2 (decided 2026-11-13). Round 1's B gave the agent the gold patient list; B no longer does.
