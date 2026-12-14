# Private data

Everything under `data/` except this README and the `*.sha256` files is git-ignored. The tables are pseudonymized
hospital extracts under IRB <approval-no>: only people on that approval may hold them, and they never enter the
repository, an issue, a chat with a hosted model or a shared report. A hosted model (Claude, ChatGPT, ...) may see
column names only; to learn something about the data, print aggregates (counts, lengths, fill rates), never rows.

## Layout

```
data/
├── README.md                     this file (tracked)
├── icc_recurrence.sha256         checksums of the files below (tracked)
└── icc_recurrence/               chmod 700
    ├── raw/                      the six raw tables; the sandbox sees this directory read-only at /data/raw
    │   ├── blood_test(<approval-no>)_noname.csv
    │   ├── BMI(<approval-no>)_noname.csv
    │   ├── image_exam(<approval-no>)_noname.csv
    │   ├── in_out_record(<approval-no>)_noname.csv
    │   ├── pathology(<approval-no>)_noname.csv
    │   └── surgery(<approval-no>)_noname.csv
    └── gold/                     read by the scorer only, never mounted into the sandbox
        └── final_clinical_data_anonymized_reviewed_merged_updated_noname.csv
```

Keep the gold table out of `raw/`: the sandbox mounts all of `raw/`, and the runner refuses to start when the gold
file lies inside anything it mounts. Nothing else in `raw/` either: the agent sees every file there.

## Setting it up

Link to the approved storage rather than copying the files, so there is one copy to protect:

```bash
mkdir -p data/icc_recurrence/gold && chmod 700 data/icc_recurrence
ln -s /path/to/approved/raw_dir data/icc_recurrence/raw
ln -s /path/to/approved/final_clinical_data_anonymized_reviewed_merged_updated_noname.csv data/icc_recurrence/gold/
```

Then point the task at it in `local/paths.env` (relative paths are taken from the repository root; absolute paths
anywhere else work too):

```bash
MEDCUR_ICC_RAW_DIR=data/icc_recurrence/raw
MEDCUR_ICC_GOLD_CSV=data/icc_recurrence/gold/final_clinical_data_anonymized_reviewed_merged_updated_noname.csv
```

## Checking that you have the same data

```bash
(cd data/icc_recurrence && sha256sum -c ../icc_recurrence.sha256)   # every line should say OK
$PY -I bin/medcurate gold-check --task icc_recurrence                # counts only, no values
```

Expected shape (records as a CSV parser counts them; free-text cells contain line breaks, so `wc -l` is larger):

| file | records | columns | patients |
|---|---:|---:|---:|
| `blood_test(...)` laboratory results | 670,533 | 10 | 222 |
| `BMI(...)` body measurements | 222 | 7 | 222 |
| `image_exam(...)` imaging exams and reports | 16,061 | 11 | 222 |
| `in_out_record(...)` inpatient and outpatient documents | 95,406 | 9 | 222 |
| `pathology(...)` pathology reports | 2,871 | 8 | 222 |
| `surgery(...)` operation records | 40,743 | 10 | 222 |
| gold table | 222 | 31 | 222 |

Every table shares the key `연구별 환자 ID`; the columns are described in
`tasks/icc_recurrence/descriptions/DB_schema.md`. The gold table has `ID`, the 28 variables in
`tasks/icc_recurrence/gold_variables.toml`, the flag `Exclusion` and the exclusion reason. `gold-check` should
report 222 rows, 196 in the final cohort (`Exclusion` 0 or empty) and 26 excluded (`Exclusion` 1): the raw
extract holds exactly the gold table's 222 patients.

## Adding a task

Put its data under `data/<task>/raw/` and `data/<task>/gold/`, name the variables in `tasks/<task>/task.toml`
(`raw_dir = "${MEDCUR_<TASK>_RAW_DIR}"`, `csv = "${MEDCUR_<TASK>_GOLD_CSV}"`), add them to `local/paths.env` and
write `data/<task>.sha256`. See `docs/tasks.md`.
