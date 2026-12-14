This task is the first step of the curation: decide which variables the study needs and how each one can be
derived from the raw data, and define the study population as eligibility criteria. Do not build the
patient-level dataset. A second step builds it from your two JSON files, so write them for someone who has the
same raw data but did not see your work.

Write exactly these three files to `{{output_dir}}/`:

1. `{{variables_file}}`: a JSON array with one object per variable the study needs, in this shape:

   ```json
   [{"name": "...", "definition": "...", "source": "...", "method": "...", "values": "..."}]
   ```

   - `name`: a short column name for the variable.
   - `definition`: what the variable means, including the time point or reference date it refers to.
   - `source`: the raw file(s) and column(s) it comes from, as you confirmed them in the data.
   - `method`: how to derive it: the rules, keywords or codes to match, the time window, and how to choose when a
     patient has several candidate records.
   - `values`: its type and format: the unit, what each category code means, or the date format.
2. `{{criteria_file}}`: the eligibility criteria, a JSON object in this shape:

   ```json
   {"index_date": {"definition": "...", "source": "...", "method": "..."},
    "inclusion": [{"id": "I1", "criterion": "...", "source": "...", "rule": "..."}],
    "exclusion": [{"id": "E1", "criterion": "...", "source": "...", "rule": "..."}]}
   ```

   - `index_date`: the reference date of the study (time zero) and how to find it for each patient.
   - `inclusion`: every condition a patient must meet. `exclusion`: every condition that removes a patient who
     meets the inclusion criteria.
   - `criterion`: the condition in words.
   - `source`: the raw file(s) and column(s) it is decided from.
   - `rule`: how to decide it from the data: the codes, keywords or values to match and the time window relative
     to the index date.
3. `{{log_file}}`: what you looked at in the data, how you chose the variables and the criteria, which candidates
   you left out and why, and every assumption you made.
