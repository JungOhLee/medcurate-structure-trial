The variables to extract are fixed: they are listed under "Variables to extract" below. {{cohort_rule}}

Write exactly these three files to `{{output_dir}}/`:

1. `{{cohort_file}}`: the final curated dataset. One row per patient. The first column is `{{id_column}}`, followed
   by exactly one column per listed variable, named as listed. Where a variable's meaning gives a coding, use it.
   Leave a cell empty when the value cannot be found in the data. UTF-8, comma-separated, with a header row.
2. `{{variables_file}}`: a JSON array with one object per listed variable, in this shape:

   ```json
   [{"name": "...", "definition": "...", "source": "...", "method": "...", "values": "..."}]
   ```

   - `name`: the variable's column name, as listed.
   - `definition`: how you interpreted the variable, including the time point or reference date it refers to.
   - `source`: the raw file(s) and column(s) it comes from.
   - `method`: how you derived it: the rules, keywords or codes you matched, the time window, and how you chose when
     a patient had several candidate records.
   - `values`: its type and format: the unit, what each category code means, or the date format.
3. `{{log_file}}`: how you built the dataset: how you chose the patients (if they were not given), and every
   assumption you made.
