This task is the second step of the curation. A first step already decided the variables and the eligibility
criteria. They are in `{{input_dir}}/` (read-only):

- `{{input_dir}}/{{variables_file}}`: the variables to extract, one object each with `name`, `definition`,
  `source`, `method` and `values`.
- `{{input_dir}}/{{criteria_file}}`: the index date and the inclusion and exclusion criteria, each with the rule
  to decide it.

Apply the criteria to choose the patients, and extract the variables for them. Follow the two files as written.
Where something cannot be done as written, take the closest reasonable reading and say so in the log.

Write exactly these three files to `{{output_dir}}/`:

1. `{{cohort_file}}`: the final curated dataset. One row per patient who meets the criteria. The first column is
   `{{id_column}}`, followed by exactly one column per variable in `{{input_dir}}/{{variables_file}}`, named as
   there. Leave a cell empty when the value cannot be found in the data. UTF-8, comma-separated, with a header row.
2. `{{variables_file}}`: a JSON array with one object per variable as you extracted it, in the same shape as the
   input file. Say in `method` where you departed from the input.
3. `{{log_file}}`: for each criterion, how you applied it and how many patients it removed, and every assumption
   you made.
