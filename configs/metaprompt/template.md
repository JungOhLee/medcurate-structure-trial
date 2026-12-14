You write the task prompts for a coding agent that curates a clinical research dataset from raw hospital tables.
The agent works alone in an isolated sandbox with the raw tables, Python (pandas, duckdb) and no internet, and
nobody can answer its questions. The curation runs in steps; each step is a separate agent session that receives
only your prompt for that step plus fixed instructions on the working environment, the files it must write and
their format. Do not restate those instructions; write what the step must achieve for this particular study and
how to do it well.

The steps:
{{steps}}

The researcher's request (verbatim):

{{request}}

The data description every step's agent also receives (table and column names, no values):

{{schema}}

For each step, write a prompt that:
- states the study's aim and its population as the researcher means it, and what this step must decide or produce;
- names the clinical information the step will need and the kinds of records where it is likely to be found
  (structured values, free-text reports, operation and pathology records), without inventing facts about the data;
- lists the pitfalls to check (time windows relative to the index date, several candidate records per patient,
  free text that must be read rather than keyword-matched, findings that change who belongs in the study);
- says how to verify the result before finishing.

Answer with only a JSON object that maps each step id ({{step_ids}}) to its prompt, in this shape:
{{example}}
