# Adding a task

A task is a directory under `tasks/` (or anywhere, passed as `--task path/to/dir`):

```
tasks/<name>/
  task.toml             settings below
  prompt.md             the researcher's request, verbatim; {{raw_mount}} becomes the sandbox data path
  descriptions/DB_overall.md   one file per description level; any names, these two are conventions
  descriptions/DB_schema.md
  gold_variables.toml   reference variables for M1
```

`task.toml`:

```toml
[task]
name = "my_task"
prompt = "prompt.md"
default_description = "DB_schema"
[task.descriptions]
DB_overall = "descriptions/DB_overall.md"
DB_schema = "descriptions/DB_schema.md"

[data]
raw_dir = "${MEDCUR_MYTASK_RAW_DIR}"   # never a literal private path; set it in local/paths.env
raw_mount = "/data/raw"

[contract]
id_column = "patient_id"               # first column of the agent's cohort.csv

[gold]
csv = "${MEDCUR_MYTASK_GOLD_CSV}"
id_column = "ID"
include_column = "Exclusion"           # final cohort = include_column value in include_values
include_values = ["0"]
exclude_values = ["1"]
variables = "gold_variables.toml"

[agent]
context = "claude_md"                  # or "prompt"
max_turns = 1000
timeout_s = 21600

[leakage]
allow = []                             # gold-label words that are genuine raw column names
```

`gold_variables.toml` lists every gold column that counts for M1:

```toml
[[variable]]
key = "ca19_9"            # stable id used in mappings; the column name the agent uses in mode extract
column = "CA 19-9"        # exact gold header
group = "tumor_marker"    # for per-group recall
definition = "..."        # optional: shown to the agent in mode extract, after the label
```

Checklist:

1. Write descriptions from the raw headers (and, for higher levels, agreed metadata), never from the research
   question or the gold table. Lines inside a leading `<!-- -->` comment are maintainer notes and are not shown to
   the agent.
2. `medcurate render --task <name>` and read what the agent will see.
3. `medcurate lint --task <name>`: gold-variable words in a description are a likely leak.
4. `medcurate gold-check --task <name>`: every configured column exists and every cohort flag is recognized.
5. Keep the gold file outside the raw directory (the runner refuses otherwise).

Every task shares the environment notes and the output contract in `src/medcurate/templates/` (`environment.md` or
`environment_<mode>.md`, `outputs_<mode>.md`), so results stay comparable across tasks. The default workflow gives the agent the request
verbatim; only a meta-prompt workflow (`ab_opus55`) needs the task's prompt sets, written once with
`medcurate metaprompt --task <name> --workflow ab_opus55` (they go to `tasks/<name>/metaprompts/ab_opus55/`).
