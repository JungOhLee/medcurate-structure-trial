This task is the first step of the curation: decide which variables the study needs and how each one can be
derived from the raw data. Do not build the patient-level dataset.

Write exactly these two files to `{{output_dir}}/`:

1. `{{variables_file}}`: a JSON array with one object per variable the study needs, in this shape:

   ```json
   [{"name": "...", "definition": "...", "source": "...", "method": "...", "values": "..."}]
   ```

   - `name`: a short column name for the variable.
   - `definition`: what the variable means, including the time point or reference date it refers to.
   - `source`: the raw file(s) and column(s) it would come from, as you confirmed them in the data.
   - `method`: how it would be derived: the rules, keywords or codes to match, the time window, and how to choose
     when a patient has several candidate records.
   - `values`: its type and format: the unit, what each category code means, or the date format.
2. `{{log_file}}`: how you chose the variables: what you looked at in the data, which candidates you left out and
   why, and every assumption you made.
