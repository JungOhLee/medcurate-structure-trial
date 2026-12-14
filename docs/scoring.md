# Scoring

What is scored depends on the run's mode (recorded in `run_config.json`):

| mode | agent writes | scored |
|---|---|---|
| `curate` (baseline) | variables.json, cohort.csv, log | M1, M2 |
| `select` (experiment A) | variables.json, log | M1 |
| `extract` (experiment B) | cohort.csv with exactly the listed gold variables, variables.json, log | M2 (trivial when the patients were given), and per listed variable: episodes with the column and the share of patients with a value |

Fill says how complete the agent's table is, not whether its values are right; value scoring for experiment B is
not decided yet. `judge` and `m1-sheet` refuse extract runs.

## M2: cohort

The agent's final cohort is the set of patient IDs in `cohort.csv` (column `contract.id_column`). The gold final
cohort is every gold row whose `gold.include_column` value is in `gold.include_values`; rows with a value in
`gold.exclude_values` are screened-but-excluded. Any other value stops scoring (`--allow-unrecognized` counts them
as excluded), so check the coding first with `medcurate gold-check`, which prints counts only.

IDs are compared after trimming, and `"12.0"` equals `"12"` (spreadsheets turn integer IDs into floats).

M2 is reported as a **confusion matrix over the gold table's patients** (included and screened-but-excluded):

|  | gold included | gold excluded |
|---|---|---|
| agent kept | TP | FP (`fp_gold_excluded`) |
| agent dropped | FN | TN |

Why: for `icc_recurrence` the raw extract holds exactly the 222 patients of the gold table, so keeping everyone
already scores P/R/F1 0.883/1.000/0.938. F1 alone hides whether the agent applied the right exclusions; specificity
(the gold-excluded patients the agent also dropped) and MCC show it. The summary prints this include-all reference.

| field | meaning |
|---|---|
| `tp`, `fp`, `fn`, `tn` | patient counts; `tn` = gold-excluded patients the agent dropped |
| `fp_gold_excluded` | false positives the gold curators screened and then excluded (the FP cell of the 2x2 table) |
| `fp_not_in_gold` | kept patients absent from the gold table altogether (outside the 2x2 table; still in `fp` and precision) |
| `precision`, `recall`, `f1` | over patients |
| `specificity` | `tn / n_gold_excluded` |
| `balanced_accuracy`, `mcc` | from the 2x2 table; keeping everyone scores 0.5 and 0 |

A missing or unreadable `cohort.csv` scores 0 on every metric (status `cohort_missing`, ...). The run summary
averages over episodes (mean ± SD), so failed episodes count as 0.

## M1: variable selection

Agent variables are the entries of `variables.json`: a name plus the agent's own `definition`, `source`, `method` and
`values` (if the file is unusable, the `cohort.csv` header gives names only; the summary records which). Mappings are
made from what the description says the variable contains, not from the name alone; the contract check counts
variables whose description is incomplete (`n_variables_incomplete` in `result.json`).

A **mapping** says for each `(episode, agent variable)` which gold variables it carries:

| cell | meaning |
|---|---|
| `ca19_9` | one gold key (keys and labels: `tasks/<task>/gold_variables.toml`, also `m1/gold_keys.md`) |
| `hbv;hcv` | several gold keys: the agent variable explicitly combines them |
| `none` | no gold variable |
| *(empty)* | not judged yet |

- precision = agent variables mapped to ≥ 1 gold key / agent variables judged so far
- recall = gold variables covered by ≥ 1 agent variable / all gold variables
- also: recall per gold group, and in the run summary how many episodes covered each gold variable

Many-to-one (two agent variables for one gold variable) counts both as matches for precision. Unjudged variables
are left out of precision and reported (`n_unjudged`).

### Human annotation

```bash
medcurate m1-sheet RUN          # -> runs/RUN/m1/human.csv, prefilled with the judge's answer if there is one
# fill the human_gold_keys column (and human_note if useful); leave rows empty that you have not judged
# the agent_definition / agent_source / agent_method / agent_values / agent_other columns show the agent's description
medcurate score RUN
```

Rebuilding the sheet (for example after more episodes finish) keeps every annotation already made. Annotators should
decide whether the agent variable carries the same information as the gold variable; different units, codings or
reasonable time windows still match, a different attribute of the same thing (an event's date vs whether it
happened) does not.

### LLM judge

```bash
medcurate judge RUN --base-url http://127.0.0.1:8000/v1 --model qwen38 [--no-think]
```

Any OpenAI-compatible Chat Completions server works. The judge gets the research request, the gold variable keys and
labels, and the agent's variables, each with its description (in batches of 40; every description field is cut to
400 characters), with the rules above in its system prompt
(`scoring/judge.py`), at temperature 0. Names a reply skips are asked once more and otherwise stay unjudged.
Requests and responses are saved in `m1/judge_log/<episode>.json`; the model, endpoint and system-prompt hash in
`m1/judge_meta.json`.

- Agent variable names and descriptions are derived from private data, so the judge may only call a loopback address unless
  `--allow-external-judge` is given.
- `slurm/run.sbatch` uses the agent's own model as the judge because it is already served. The workflow experiments
  fix the judge to Qwen3.8-27B for every cell (`judge_model`), so M1 is comparable across executor models; in the
  Qwen3.8 cells that is also the agent's model. For reported numbers, validate the judge against human annotation.
- Mode `table` (workflow `vanilla`, the default since 2026-11-30): the agent writes only `curated_data.csv`, in a
  shape of its choosing. Only its patients are scored (M2 as above; the cell summary shows the confusion matrix,
  sensitivity = recall, specificity and F1). Its patients are the distinct values of its patient ID column: the
  column named like the contract's ID column if there is one, else the column with the most values that are gold
  table IDs, provided at least half of its distinct values are (`find_id_column`). No such column scores 0 (status
  `curated_no_patient_id_column`). There is no variable list, so `judge` refuses such a run.
- Stages: `full` (workflow `single`) gets M1, the criteria count and M2; `stage_a` is judged like
  `select` (M1) and its `criteria.json` is counted (index date, inclusion, exclusion, criteria without a rule);
  `stage_b` is scored like `extract` (M2, fill rate). The cell summary (`RUN/summary.md`, `scoring/cell.py`) takes
  each output from the stage that decided it (variables and criteria: the first stage that writes them; cohort: the
  first stage that writes it), so cells with different workflows are scored on the same outputs. It also shows the cohort's 2x2 table above
  (mean and range over the repeats that wrote a cohort, and one row per repeat).
- With both `m1/judge.csv` and an annotated `m1/human.csv`, `score` reports their agreement on the items both
  judged: exact agreement of the key sets, and agreement and Cohen's kappa on the binary call "maps to some gold
  variable".
