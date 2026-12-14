Write exactly these four files to `{{output_dir}}/`:

1. `{{variables_file}}`: a JSON array with one object per variable you extracted, in this shape:

   ```json
   [{"name": "...", "definition": "...", "source": "...", "method": "...", "values": "..."}]
   ```

   - `name`: the variable's column name in `{{cohort_file}}`. Every column except the patient ID column has exactly
     one entry.
   - `definition`: what the variable means, as you confirmed it in the data, including the time point or reference
     date it refers to.
   - `source`: the raw file(s) and column(s) it comes from.
   - `method`: how you derived it: the rules, keywords or codes you matched, the time window, and how you chose when
     a patient had several candidate records.
   - `values`: its type and format: the unit, what each category code means, or the date format.
2. `{{criteria_file}}`: the eligibility criteria you applied to choose the patients, a JSON object in this shape:

   ```json
   {"index_date": {"definition": "...", "source": "...", "method": "..."},
    "inclusion": [{"id": "I1", "criterion": "...", "source": "...", "rule": "..."}],
    "exclusion": [{"id": "E1", "criterion": "...", "source": "...", "rule": "..."}]}
   ```

   - `index_date`: the reference date of the study (time zero) and how you found it for each patient.
   - `inclusion`: every condition a patient had to meet. `exclusion`: every condition that removed a patient who met
     the inclusion criteria.
   - `criterion`: the condition in words.
   - `source`: the raw file(s) and column(s) it was decided from.
   - `rule`: how you decided it from the data: the codes, keywords or values you matched and the time window
     relative to the index date.
3. `{{cohort_file}}`: the final curated dataset. One row per patient in your final cohort. The first column is
   `{{id_column}}`, followed by one column per variable. UTF-8, comma-separated, with a header row. Everything you
   were asked to extract for each patient, including which exams or documents to use and their dates, goes into
   this file as columns.
4. `{{log_file}}`: how you built the dataset: for each criterion how many patients it removed, and every assumption
   you made. Per-variable details go in `{{variables_file}}`, the criteria themselves in `{{criteria_file}}`.
