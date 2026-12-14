# med-curation-agent: 코드 사용법 (이전 README)

> 이 문서는 구조 개편 전의 README입니다. 저장소 지도는 [README.md](../README.md)에 있습니다.

Baselines for **clinical cohort curation by coding agents**: give an agent raw EHR extracts (lab tables, notes,
imaging and pathology reports, operation records) and a researcher's one-paragraph request, and measure how close
its curated dataset comes to one built by clinicians.

The first baseline is Claude Code as the agent harness, backed by a local open-weight model (Qwen3.8-27B served with
vLLM), running in a network-isolated sandbox. Each task defines the request, a data description and a gold table;
the harness runs the agent, checks its output contract and scores it. The first task, `tasks/icc_recurrence`, is
resectable intrahepatic cholangiocarcinoma with post-operative recurrence as the outcome (222 patients, six raw
tables, a 28-variable gold table with 196 patients in the final cohort).

| metric | question | how |
|---|---|---|
| **M1** variable selection | Did the agent extract the variables the study needs? | agent variables (names with the agent's own definitions) mapped to gold variables by an LLM judge and/or people → precision / recall / F1 |
| **M2** cohort | Did it select the right patients? | the agent's patients vs the gold table's, as a confusion matrix: wrongly included / wrongly excluded, specificity, MCC, F1 |

These metrics score the earlier experiments and the workflows that ask for intermediate outputs. The current default
workflow, `vanilla`, is scored on its patients only (below).

**Current work** is the unified codebase below (branch `exp/baseline`): experiments are `experiments/*.toml` and run
with `slurm/submit.sh experiments/<name>.toml`. The earlier single-harness experiments (baseline, A: variable
selection only, B: variables given; `experiments/*.env`, tag `baseline-v1`) are described in
[experiments/README.md](../experiments/README.md) and kept for comparison.

## Unified codebase (branch `exp/baseline`, in progress)

This branch turns the baseline into one codebase for a systematic failure analysis: the same task, data, sandbox and
scoring, with the harness (Claude Code, Codex, OpenCode), the local model (Qwen3.8-27B, Gemma 4 31B, GLM-5.2) and
their settings as the factors. Value scoring and a failure taxonomy come later.

- Two layers (2026-11-30). The **workflow** (`configs/workflow/`) is how the agent works: its stages and where each
  stage's prompt comes from (key `prompt`). The **setup** (`configs/harness/`, `configs/model/`) is what runs it.
  Experiments vary the setup and keep the workflow fixed.
- The default workflow is `vanilla` (decided 2026-11-30): one session gets the researcher's request verbatim and
  writes only the final curated table, `curated_data.csv`, in whatever shape and order it likes. It asks for no
  intermediate outputs. **Only its patients are scored**: the distinct IDs in its patient ID column (the column named
  `연구별 환자 ID`, else the one whose values are gold patient IDs) against the gold cohort, as a confusion matrix with
  sensitivity, specificity and F1. No variable or criteria scores (no judge) until the workflow and its intermediate
  outputs are settled. Each repeat's table is also checked for being there (rows, columns).
- Kept for later, unused by the experiments: `single` (one session that also writes `variables.json`,
  `criteria.json` and a log, scored per output from the stage that decided it), and splitting the work into stage A
  (variables and criteria) and stage B (cohort), with or without a meta-prompter that writes the stage prompts
  (`ab`, `ab_opus55`). Those are claims to be tested in their own right, once discussed.
- Axes, by priority: (1) harness and (2) local model (the main experiment), then one at a time on a reference cell:
  (3) context size and compaction, (4) work notes, (5) thinking, (6) subagents, (7) time and turn budget; also the
  data description (off by default). Base settings (user, 2026-12-01: the strongest setting as the base): context
  256k for every model and harness (the servers' length; GLM-5.2 raised from the recipe's 128k), thinking on at the
  model's template default effort, which is its highest (the proxy drops Claude Code's effort, the bridge Codex's),
  subagents on in every harness (Codex's too, its default; how often each harness calls them decides later whether
  they stay). Fixed: instructions in a file (`CLAUDE.md` / `AGENTS.md`), 3 repeats per cell run one after another
  on the cell's server (so each repeat's GPU time and tokens are its own; round 1 ran them at once), 32k output
  tokens per call, harness defaults for tool-output limits, Codex's own sandbox off, temperature 0 in every request of
  every harness (the model config's `sampling`, put in by the host proxy or bridge; round 1 used the server
  defaults), one vLLM version for all models (and, for the scored workflows, M1 judged by Qwen3.8-27B).
- Recorded per cell: each repeat's status and the curated table's size, failure signals from the trace, and usage:
  wall time, GPUs and GPU-hours, prompt and generated tokens, prefix-cache hit rate, requests (from the vLLM
  server's counters, the same way for every harness), per stage and per repeat.
- Experiment design: [docs/experiment_design_v1.html](experiment_design_v1.html). Code design, harness adapters and
  roadmap: [docs/unified_design.html](unified_design.html). A `vanilla` cell end to end, with each harness's
  system prompt: [docs/baseline_workflow.html](baseline_workflow.html). The agent's instruction file part by
  part, as sent, with a Korean gloss: [docs/instruction_files.html](instruction_files.html) (its text is
  rendered from the templates: rerun `docs/build_instruction_files.py` when a template changes). Open them in a
  browser.
- Status (2026-11-30): the A -> B workflow ran end to end with Claude Code, Codex and OpenCode on Qwen3.8 (one GPU
  smoke run each, 2026-11-26/27; Codex's stage A and OpenCode's stage B ended by themselves without outputs,
  `premature_stop`). The `single` workflow ran as GPU smoke runs on all nine harness x model cells (1 h each,
  2026-11-30; no HTTP errors). The `vanilla` workflow passes the sandbox tests; its GPU smoke runs are next.
- Model server (2026-11-30): all three models are served from one vLLM 0.33.0 env (`llm-endpoint-vllm024`,
  `serving/README.md`); each passed a serve test (tool calls, reasoning, prefix cache). GLM-5.2 needs an 8 x H200
  node. Blocked: gold criteria (for `ab_gold_inputs`). Everything needed to run lives in this repository; code ported from other
  branches is copied in.

### Running a workflow experiment

An experiment (`experiments/<name>.toml`) picks a workflow, a harness and a model config plus the task settings;
its `[matrix]` lists values per axis, and every combination is a cell, run as one Slurm job. A matrix key is a config
name (`harness`, `model`, `workflow`) or a setting inside the setup (`harness.context_window`, `model.thinking`).

```
configs/workflow/     vanilla (default: one session, the request verbatim, only curated_data.csv back, patients scored),
                      single (one session, every output, scored), ab (A then B), ab_opus55 (A then B with prompts by
                      Claude Opus 5.5), ab_gold_inputs (B with gold inputs)
configs/harness/      claude_code, codex, opencode: binary, version, time and turn budget, context window,
                      work_notes, ...
configs/model/        qwen38_27b, gemma4_31b (2 x H100 each), glm52 (8 x H200), all on the vLLM 0.33.0 env:
                      model id, revision, served name, vLLM parsers and arguments, conda env, GPUs
configs/metaprompt/   opus55 and template.md, used only by a workflow whose `prompt` names them
```

`repeats` defaults to 3 (smoke runs use 1).

| experiment | what | use |
|---|---|---|
| `qwen38_round1.toml` | Qwen3.8 x 3 harnesses: the base, `DB_schema` in the instructions, subagents off (one change at a time, `[[variant]]`); 3 repeats | **the first round** (user, 2026-12-01; 9 cells: 0-2 base, 3-5 DB_schema, 6-8 no subagents), before deciding on intermediate outputs |
| `harness_x_model.toml` | 3 harnesses x Qwen3.8, Gemma 4, GLM-5.2; workflow `vanilla`; 3 repeats | the harness x model comparison (9 cells; 0, 3, 6 are Qwen3.8; 2, 5, 8 GLM-5.2) |
| `smoke.toml` | the same 9 cells, 1 repeat, 1 h cap | does a harness and model combination run at all |
| `ablation_qwen38.toml` | 3 harnesses on Qwen3.8 with one setting changed (`harness.work_notes`, `harness.context_window`, `model.thinking`, `harness.subagents`, `harness.timeout_s`) | one axis at a time; uncomment the axis to run |
| `temperature.toml` | 3 harnesses x 3 models, each at temperature 0 (cells 0-8) and at the model's recommended sampling, the server's defaults (9-17); 3 repeats | does temperature 0 change the result, per model and harness (18 cells; 6 of them GLM-5.2 on 8 x H200) |

A `[matrix]` runs every combination of its values; `[[variant]]` tables add conditions that change settings
together (an empty one is the base), and every matrix combination runs under every variant, numbered variant by
variant. `harness.subagents = false` turns subagents off in any harness: Claude Code disallows `Agent`, `Workflow`,
`SendMessage` and `ListAgents`, Codex sets `features.multi_agent = false`, OpenCode drops its `task` tool.
`"model.sampling" = [{}]` goes back to the server's sampling defaults (the configs set `{ temperature = 0.0 }`).

A cell's repeats run one after another on its model server (`medcurate workflow --parallel N` runs N at once), so a
cell job can take 3 x 6 h plus the server start: `sbatch_time` is 20 h in the experiment files.

Order of work: the one-time setup (Setup below: binaries, `local/paths.env`), a smoke run per new harness or model,
then the experiment.

```bash
$PY -I bin/medcurate cells experiments/harness_x_model.toml         # list the cells and their index
CELLS="0 3 6" slurm/submit.sh experiments/smoke.toml                # smoke runs: Qwen3.8 on each harness
CELLS="0 3 6" slurm/submit.sh experiments/harness_x_model.toml      # only these cells
$PY -I bin/medcurate finish runs/<run>                               # check (and score a scored workflow), cell summary
$PY -I bin/medcurate finish runs/<run> --judge-base-url http://127.0.0.1:PORT/v1 --judge-model qwen38   # with M1
$PY -I bin/medcurate failures runs/<run>                             # failure signals per stage and episode
```

A plain `slurm/submit.sh` submits every cell; pass `CELLS` to submit some (GLM-5.2 cells take 8 x H200 each). A job's log is `runs/slurm/medcur-<experiment>-c<cell>-<job>.out`; the run is
`runs/<date>_<experiment>_c<cell>_job<job>/`.

A smoke run passes when every stage ran, `failures.md` shows no HTTP errors, and `result.json` lists only the served
model in `models_used`. An agent that stops early or writes bad outputs is a result to record, not a plumbing
failure.

A `vanilla` cell needs no judge: only its patients are scored, in its job. In a workflow with a variable list, M1 is
judged by one model for every cell
(`judge_model`, default `qwen38_27b`), so it is comparable across executor models; a cell on another model is
checked and scored in its job and judged afterwards with
`RUNS="<run> ..." sbatch -o runs/slurm/%x-%j.out slurm/judge_runs.sbatch`.

A run is `runs/<run>/`:

- `summary.md`, `summary.json`: the cell. For `vanilla`: sensitivity, specificity and F1 of the curated table's
  patients (mean ± SD, the keep-everyone reference, per repeat with the table's size and the patient ID column used)
  and the confusion matrix. For the other workflows: scores (mean ± SD and per repeat), each from the stage that decided that
  output, and the cohort's confusion matrix over the gold table's patients (TP, FP, FN, TN per repeat). Both: usage
  per stage, and for `vanilla` GPU-hours and generated tokens per repeat. Aggregates only, so they can be shared.
- `workflow.json`: the cell's settings, statuses, and `usage` per stage: wall time, GPU type and count, GPU-hours
  (GPUs x wall time), and the vLLM server's counters over the stage
  (prompt and generated tokens, prefix-cache queries and hits, finished requests), plus the model server's start
  time. Judging and scoring after the run are not counted. When the repeats run one at a time (the default), each
  episode's `result.json` also has `server_usage`, the same numbers over that episode alone.
- `failures.md`, `failures.json`: failure signals (below).
- `metaprompt/<rep>/prompt_<stage>.md`: only for a meta-prompt workflow: the prompt each stage got, with the saved
  set's `generation.json`. With the request verbatim (every current workflow) the prompt is only in each episode's
  `prompt.md`.
- `stages/<id>/`: each stage is a run of its own (`run_config.json`, `episodes/<rep>/`, `summary.md`), so `check`,
  `judge`, `score` and `trace` work on a stage directory. In an A -> B workflow, stage B's inputs are copied from
  stage A's outputs of the same repeat into `stages/B/inputs/<rep>/` and mounted read-only at `/workspace/input`; a
  repeat whose stage A left no valid `variables.json` or `criteria.json` is skipped in stage B
  (`skipped_missing_input`).

| stage mode | the agent writes | scored with |
|---|---|---|
| `table` (workflow `vanilla`) | `curated_data.csv` only, in a shape of its choosing | its patients: confusion matrix, sensitivity, specificity, F1 |
| `full` (workflow `single`) | `variables.json`, `criteria.json` (index date, inclusion and exclusion criteria, each with a rule), `cohort.csv`, log | M1, criteria counted (no gold criteria yet), M2 |
| `stage_a` | `variables.json`, `criteria.json`, log | M1, criteria counted |
| `stage_b` | `cohort.csv` with exactly the input variables as columns, `variables.json`, log | M2, fill rate |

By default the instructions file holds only the working environment and the output request (`templates/environment.md`,
`templates/outputs.md`; the other modes use `environment_log.md` and `outputs_<mode>.md`). Two parts follow the output
request only when switched on, both off by default: work notes (`harness.work_notes = true`, an ablation: keep
`/workspace/notes.md` with what was learned, decided, done and left, and read it again when unsure, for example after
compaction; `templates/work_notes.md`), then the data description (`harness.description = "DB_schema"`, or
`"DB_overall"` for the file list; default `"none"`).

#### Meta-prompt (workflow `ab_opus55`; no experiment uses it yet)

A meta-prompt workflow's stage prompts are written once per task, outside the sandbox and without data, and saved in
the repository: Claude Opus 5.5 (effort high, thinking on) gets `configs/metaprompt/template.md` filled with the
stage roles, the request and the data description the agents get (`DB_schema`: table and column names, no values),
and answers with one prompt per stage. Three sets go to `tasks/<task>/metaprompts/<workflow>/set<k>/` with every
attempt and `generation.json`; repeat i of every cell uses set i, so the prompts are the same across harnesses and
models. No fallback model: a reply that does not parse (or a refusal) is retried, up to 3 attempts per set.

The Anthropic SDK goes into its own venv, since the main env is mounted into every sandbox:

```bash
$PY -m venv local/metaprompt-env && local/metaprompt-env/bin/pip install -r requirements-metaprompt.txt
ANTHROPIC_API_KEY=... local/metaprompt-env/bin/python -I bin/medcurate metaprompt --task icc_recurrence --workflow ab_opus55
```

`--force` replaces existing sets. `slurm/submit.sh` refuses a cell of such a workflow whose saved prompts are
missing. Read the sets, then commit `tasks/<task>/metaprompts/` (no data in them: request, column names and the
model's replies), so every clone runs the same prompts. The template is linted for gold-variable words like the
agent templates.

`finish` also writes `failures.md` and `failures.json`: per stage and episode, counts read from the agent's trace in
the same way for every harness (`src/medcurate/events.py`): model calls, tool calls and failed ones, subagent calls,
compactions, errors and context-overflow errors, commands repeated three times or more, characters of tool output
the agent read, whether it ended with a final answer, whether it ended the session by itself without the required
files (`premature_stop`: seen with Codex on Qwen3.8, whose last reply was reasoning only), and HTTP errors in the
proxy log. They hold no trace content.
Each episode's normalized events go to `events.jsonl`; `medcurate export RUN/stages/<id> <rep>` writes the episode
as text for trace analysis by a person or an LLM (`trace_export.md`, mode 600; it contains patient data).

Harnesses differ only in their adapter (`src/medcurate/harness/`): what is mounted and run, which instructions file
they read (`CLAUDE.md` or `AGENTS.md`), and which host adapter their model API needs. Claude Code talks to vLLM's
Anthropic endpoint through `llm_proxy.py`; Codex speaks only the Responses API, so `responses_bridge.py` translates
to Chat Completions and logs every call to `stages/<id>/bridge_logs/<session>.jsonl`. With subagents on, Codex sends
its subagent tools (`spawn_agent`, `wait_agent`, ...) as a `namespace` tool group, and a subagent gets its tools as an
input item, among them a free-text `exec` tool that runs JavaScript calling `exec_command`; the bridge turns all of
them into chat functions and back. Every request, a subagent's too, goes to the served model at one reasoning effort,
whatever model or effort Codex asks for (the log keeps what it asked for). Codex's own sandbox is off by
default (`sandbox_mode`), so isolation is the same outer sandbox for every harness. OpenCode speaks Chat Completions,
which `llm_proxy.py` passes through; it runs offline (no model catalog, updates, plugins or Claude Code
compatibility), reads `AGENTS.md` through its `instructions` setting (it does not pick the file up by itself in the
sandbox), and keeps its session in a SQLite store under the episode's HOME, from which the models called and the
subagent sessions are read. `num_turns` counts model calls for every harness.

## Repository layout

```
experiments/          workflow experiments (<name>.toml); the earlier ones as .env + README.md
configs/              workflow (stages + prompt source), harness, model and meta-prompt configs
tasks/<task>/         task.toml, prompt.md (the request, verbatim), descriptions/<level>.md, gold_variables.toml,
                      metaprompts/ (saved stage prompts of a meta-prompt workflow, once written)
src/medcurate/        harness, scorer and judge (standard library only, Python >= 3.11)
  cli.py              command line (bin/medcurate)
  config.py           task.toml loading, ${VAR} paths, local/paths.env
  render.py           the agent's CLAUDE.md + prompt, description lint
  runner.py           sandboxed episodes (bubblewrap), run config, resume
  harness/            one adapter per coding-agent harness (claude_code.py, codex.py, opencode.py): mounts,
                      environment, outcome
  responses_bridge.py host bridge for Codex: Responses API in, Chat Completions to vLLM out, every call logged
  workflow.py         a cell: its prompts, then each stage as a run; stage inputs; usage per stage
  usage.py            model server usage from vLLM's counters (/metrics): tokens, prefix cache, GPU-hours
  experiment.py       experiment and config files, matrix cells
  metaprompt.py       stage prompts: the request verbatim, or sets written once by Claude Opus 5.5
  contract.py         output contract check
  llm_proxy.py        host proxy: adapts Claude Code requests for vLLM's Anthropic endpoint
  sandbox/            episode.sh and relay.py, mounted into the sandbox
  templates/          environment.md + outputs.md (vanilla), environment_log.md + outputs_<mode>.md, work_notes.md
  scoring/            cohort.py (M2), variables.py (M1), judge.py (LLM judge), report.py (a stage), cell.py (a cell)
  trace.py            trace reader
slurm/                run_workflow.sbatch (one cell), run.sbatch (earlier experiments), vllm.sh, submit.sh,
                      probe_sandbox.sbatch
serving/              vLLM serve script and the versions used
data/                 private data, git-ignored except README.md (layout) and the checksums
docs/                 experiment_design_v1.html (current design), unified_design.html (code design, roadmap),
                      baseline_workflow.html (a vanilla cell end to end), instruction_files.html (+ its template and
                      build script), design.md (earlier decisions), scoring.md (M1, M2), tasks.md (adding a task)
tests/                unit tests, synthetic fixtures, mock model server, end-to-end sandbox test
environment.yml       agent + host Python environment (pinned); environment.lock.txt is the exact package set
local/                machine-specific paths (git-ignored except paths.env.example)
runs/                 run outputs (git-ignored, mode 700: they hold patient data)
```

## Setup (Slurm cluster with H100 nodes)

1. **Python environment** for the harness and the agent's sandbox:
   `mamba create -n medcur-agent --file environment.lock.txt` (exact) or `mamba env create -f environment.yml`.
2. **Claude Code 2.1.296**, the native binary (about 257 MB). Keep it outside the repository; the sandbox mounts it
   read-only. Other versions may change the agent's behavior; `run_config.json` records the version of every run,
   and `pytest -m sandbox` must pass after a change.
   ```bash
   curl -fL -o claude-code-2.1.296 https://downloads.claude.ai/claude-code-releases/2.1.296/linux-x64/claude
   echo "24972e3bc859fab2b46ed4c1e51f7d6130f06d3bd550811a114640de3370d0de  claude-code-2.1.296" | sha256sum -c
   chmod 555 claude-code-2.1.296
   ```
   **Codex CLI 0.162.1** (harness `codex` only): `npm install -g @openai/codex@0.162.1`, then point
   `MEDCUR_CODEX_BIN` at the native binary inside the package,
   `.../@openai/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin/codex` (sha256
   `628e35487d888a28f0427fc37501da529dd3d81fcbad7a2c3421c1e8670d92e1`). Its `vendor/<target>/` directory is
   mounted read-only into the sandbox.
   **OpenCode 1.19.5** (harness `opencode` only): `npm install opencode-ai@1.19.5` into a tools directory, then point
   `MEDCUR_OPENCODE_BIN` at `node_modules/opencode-linux-x64/bin/opencode` (sha256
   `7df4e4136301f16589b0f30bf91a61380fca5f8ef22dd36570f5ebe1d4ec802c`).
3. **Model server**: the vLLM 0.33.0 env `llm-endpoint-vllm024` in `LLM_ENDPOINT_DIR`, built with
   `serving/build_vllm_env.sh` (all three models use it; `serving/README.md`), and the weights of the models in
   `configs/model/` downloaded at their pinned revisions. The earlier `.env` experiments used the vLLM 0.19.0 env
   `llm-endpoint`.
4. **Data**: place or link the private tables as in [data/README.md](../data/README.md) and check the checksums.
5. **Paths**: `cp local/paths.env.example local/paths.env` and fill in the binaries (`MEDCUR_CLAUDE_BIN`,
   `MEDCUR_CODEX_BIN`, `MEDCUR_OPENCODE_BIN`), the environment and `LLM_ENDPOINT_DIR`; the data paths default to
   `data/`.
6. **Meta-prompts**: only for a meta-prompt workflow (`ab_opus55`, not used yet): the venv and
   `medcurate metaprompt` in Meta-prompt above, with an Anthropic API key.

```bash
PY=$(. local/paths.env; echo "$MEDCUR_PYTHON_ENV")/bin/python
$PY -m pytest -m "not sandbox"                     # unit tests (synthetic data only)
mkdir -p runs/slurm && chmod 700 runs              # Slurm does not create the log directory
sbatch -o runs/slurm/%x-%j.out slurm/probe_sandbox.sbatch   # real sandbox + Claude Code + a mock model, on a GPU node
$PY -I bin/medcurate render --task icc_recurrence  # exactly what the agent will see
$PY -I bin/medcurate lint --task icc_recurrence
$PY -I bin/medcurate gold-check --task icc_recurrence   # gold header + cohort-flag counts (no values printed)

CELLS="0 3 6" slurm/submit.sh experiments/smoke.toml           # the unified workflow: smoke runs on Qwen3.8
CELLS="0 3 6" slurm/submit.sh experiments/harness_x_model.toml # the main experiment (Qwen3.8 cells)
slurm/submit.sh experiments/baseline.env                   # the earlier single-stage baseline
```

## How an episode runs

```
host                                         bubblewrap sandbox (no network, fresh HOME)
────                                         ───────────────────────────────────────────
vLLM (127.0.0.1) ◄── llm_proxy.py ◄─ unix ─► relay.py ◄── Claude Code -p "<request>"
                                     socket                 │  reads /workspace/CLAUDE.md
data/<task>/raw ───── read-only ──────────────────────────► /data/raw
agent Python env ──── read-only ──────────────────────────► python3 (pandas, duckdb, ...)
runs/<run>/episodes/<rep>/workspace ── read-write ────────► /workspace  →  /workspace/output/
data/<task>/gold ──── never mounted (the runner refuses to start if it is inside a mount)
```

- `/workspace/CLAUDE.md` holds the environment notes, the output contract and the data description; the prompt
  is the researcher's request verbatim. (`agent.context = "prompt"` puts both in the prompt instead.)
- The agent must write `variables.json` (one entry per variable: name, definition, source, method, values),
  `cohort.csv` (the final curated table, one row per patient) and `curation_log.md` (cohort criteria, assumptions)
  to `/workspace/output/`. A variable without its description is a contract warning, not a failure.
- Modes (`MODE=`): `curate` (the baseline), `select` (experiment A: only `variables.json` and the log) and
  `extract` (experiment B: the gold variables are listed in `CLAUDE.md` and the agent fills a table with exactly
  those columns; `GIVEN_COHORT=on` also hands it the gold final cohort's IDs, not used in B).
- Data descriptions come in levels (`DB_overall`: the file list; `DB_schema`: the schema only, the baseline). They
  must be task-agnostic: written as a data dictionary by someone who does not know the research question.
  `medcurate lint` flags gold-variable words in them.
- Claude Code: every model setting it reads, subagents included, points at the served model; `result.json` records
  `models_used` and `other_models` (should be empty). It is told a 256k context, the server's length. Earlier
  versions undercounted Korean tool output and overshot their compaction point on a 128k server; in the 11-30 runs
  (told 128k) no request of any harness went past the context it was told (Claude Code peaked at 102k).

## Commands

| command | does |
|---|---|
| `render --task T [--description D] [--mode M [--given-cohort]] [--out DIR]` | print/write the agent's `CLAUDE.md` and prompt (no data access) |
| `lint --task T` | gold-variable words in the template or descriptions (exit 1 if any) |
| `gold-check --task T` | gold header vs task config, counts of included / excluded / unrecognized cohort flags |
| `run --task T --llm HOST:PORT --model NAME [--mode M] [--repeats N]` | run sandboxed episodes; resumable by `--name` |
| `check RUN` | re-check every episode's output contract |
| `judge RUN --base-url URL --model NAME` | LLM-as-a-judge M1 mapping → `m1/judge.csv` (+ audit log) |
| `m1-sheet RUN` | sheet for human M1 annotation → `m1/human.csv` (prefilled with the judge; keeps earlier annotations) |
| `score RUN` | M1 (judge and/or human, plus their agreement) and M2 → `summary.json`, `summary.md` |
| `trace RUN [EPISODE]` | read an episode's agent trace |
| `cells EXPERIMENT` | the cells of a workflow experiment (`experiments/<name>.toml`) and their index |
| `model-env EXPERIMENT [--cell N]` | shell exports to serve a cell's model; fails if a meta-prompt workflow's saved prompts are missing |
| `workflow EXPERIMENT [--cell N] --llm HOST:PORT` | run one cell: every stage in the sandbox (what `run_workflow.sbatch` calls) |
| `metaprompt --task T --workflow W [--force]` | write a meta-prompt workflow's prompt sets (Anthropic SDK venv) |
| `finish RUN [--judge-base-url URL --judge-model M]` | check, judge (stages that choose variables, only with a judge URL) and score every stage; writes `failures.md` and the cell's `summary.md` |
| `failures RUN` | failure signals per stage and episode (counts only) |
| `export STAGE_RUN EPISODE [--out FILE]` | an episode as text for trace analysis (contains patient data) |

`bin/medcurate` runs from the source tree (also under `python -I`); `pip install -e .` gives a `medcurate` command.
M1 annotation and the judge: [docs/scoring.md](scoring.md); adding a task: [docs/tasks.md](tasks.md);
the design decisions behind the ICC baseline: [docs/design.md](design.md).

## Data handling

- Private data never enters the repository: tasks refer to data through environment variables, and `.gitignore`
  excludes `data/` (except its README and checksums), `runs/`, `local/` and every CSV outside the synthetic test
  fixtures.
- Hosted models (including coding assistants used on this repository) see column names only. To learn something
  about the data, print aggregates (counts, lengths, fill rates), never rows, IDs, dates or free text.
- Run directories contain patient data (agent traces and curated tables), and agent-written text such as
  `variables.json` can contain IDs and dates. They are created with mode 700; share only `summary.md`-level
  aggregates. `score` prints counts and rates, never patient IDs (`--write-id-lists` writes TP/FP/FN IDs into the
  run directory for error analysis).
- Only the local model reads the data. The LLM judge sees the request, gold variable labels and the agent's
  variable names and descriptions; it is restricted to loopback endpoints unless `--allow-external-judge` is given.
- `tasks/icc_recurrence/` describes a private hospital extract (file and column names only, no values).

## Status

- Unified codebase: see Status and Blocked under Unified codebase above.
- Earlier experiments: all three have been run with 3 episodes each (2026-11-09; A under the round-1 settings, see
  [experiments/README.md](../experiments/README.md)). Results are in the team notes, not in this repository. The tag
  `baseline-v1` marks the code and settings of those runs.
- License: not chosen yet.
