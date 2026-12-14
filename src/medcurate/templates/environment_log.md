<!-- Modes full, stage_a, stage_b, curate, select, extract: points to the log they ask for. -->
# Working environment

You are working alone in an isolated sandbox with no internet access.

- The raw data are in `{{raw_mount}}` (read-only).
- Your working directory is `/workspace` (writable). Keep your scripts and intermediate files there.
- `python3` has pandas, numpy, scipy, pyarrow, duckdb and openpyxl installed. Nothing else can be installed.
- Nobody can answer questions during this task. When something is ambiguous, make a reasonable choice, write it
  down in the log described below, and carry on.
