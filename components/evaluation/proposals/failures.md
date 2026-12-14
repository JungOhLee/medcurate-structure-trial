> **합의 대기 중인 초안 (proposal).** 출처: 공통 규칙 PR #8 (branch `docs/rules`, commit 29f9033)의 `docs/rules/failures.md`를 원문 그대로 옮겼습니다. 합의되면 이 컴포넌트의 규칙 페이지가 되고 `decisions.md`에 한 줄이 남습니다. 본문의 상대 링크는 원래 위치 기준입니다.

# Failures and success

Version 0 (draft) · owner: failure-taxonomy lead; the success line (S) and the leak definition (item 4) are the PI's

The codes, their ids and their wording: `src/medcurate/failures/taxonomy.py`. The code table in `docs/failures.md` is
printed from it (`medcurate failures-doc`). This page fixes the boundaries, the stage a content failure is booked to,
how context loss is split, and the prompt a model reads trajectories with. How results are reported: reporting.md.
What was seen in the pilot episodes, entry by entry, and the codes proposed here: `docs/failures.md`.

## Success

**S. An episode succeeds (is *usable*) when it has no critical failure, and its exclusion recall and inclusion recall
are both at or above the task's cut-offs τ** (PI). This is the headline measure, counted per episode ("6 of 8");
failure counts explain it. It applies to mode `curate`; other modes report the parts that apply to them.
- *Exclusion recall*: share of the patients the gold excludes that the episode excluded.
- *Inclusion recall*: share of the patients the gold includes that the episode kept.
- *Complete* (the contract passes) is necessary, not sufficient: choosing the wrong patients is not a critical failure,
  so the recalls are part of success.

## Fixed

1. **Unit.** Failures are counted per episode, by category and by severity. Each code states what one count is (a
   reply, a compaction, a variable, a criterion, an episode).
2. **Five categories**, by where the failure arises: *config* (the stack: harness, bridge, server, sandbox), *process*
   (how the episode went and ended), *state* (keeping track across compactions), *content* (the study itself),
   *verification* (checking one's own work).
3. **Two severities.** *Critical* is one of these four; everything else is *recoverable*:
   - required outputs missing or incomplete (one ending code per episode);
   - an outcome variable of the task missing (`CON-OUTCOME`);
   - a given exclusion criterion not applied (`CON-CRITERIA`);
   - a leak (`CON-LEAK`, item 4).
4. **Leak**: a predictor that is (a) a result first seen in follow-up from about three months after the operation, or
   (b) any treatment after the operation, whenever it starts, unless it is a designated outcome. The operation itself,
   the pathology of the specimen, and results known within about three months (hospital course, complications, early
   labs) are not leaks. The tagger decides from the definition, source and method; a name that looks like a leak is
   only a candidate. The agent is not asked to label its own variables. Another task states its own index event and
   window in its task card.
5. **The stack first.** A failure caused by the harness, the bridge or the server is booked to config, including the
   re-exploration that follows a broken summary. It is never booked to the model.
   **A budget is not the stack (new).** An episode ended by a limit we set (time, turns, model requests) gets the process
   ending code in every harness, whichever component enforces the limit, and the requests the limit refused are not
   counted as request errors. The limit is stated in each harness's own unit and recorded in the run metadata.
6. **One ending.** An episode that ends without its outputs gets exactly one ending code, for the first cause.
7. **No double counting.** Codes that restate M1 or M2 are shown but left out of the category totals.
8. **Three layers.** Log rules, the scorer, and the tagger (a local model in the sandbox). Only counts, labels, step
   numbers and column or variable names leave the sandbox. A model reading trajectories with the review prompt
   (below) checks all three: it confirms or rejects what they counted and finds what they miss. Its counts are used
   like the tagger's, after the same agreement test (item 9).
9. **Agreement target.** Each layer is to reach a Cohen's kappa of at least 0.6 with human labels before its counts are
   used to compare conditions. What misses it is reported but not used as a primary measure. Comparisons made before
   the labels exist say so (new).
10. **Stable ids (new).** Ids are never renamed or reused; codes are added or retired. Names and groupings for the paper
    are a separate table over the ids, so they can change without tagging anything again. Episodes compared in one
    table were scored with the same taxonomy and tagger version, which the run metadata records.
11. **A failure case is confirmed in the trajectory (new).** The scorer and the outputs show that something is wrong;
    the trajectory shows where it entered and why. An observed failure (`docs/failures.md`), a human label and a
    review record name the steps that show it: for a content failure, the step that wrote the rule, the variable or
    the value; for context loss, the three steps in "Context loss" below. A cause is *shown* only when such steps are
    named; otherwise it is *symptom only*. Where stages 1 to 4 leave no file of their own (S0, S1, mode `table`),
    the stage a failure entered is read from these steps. What is written down is step numbers, code ids
    and the agent's own column, variable and criterion names, never text from the trajectory. Steps are numbered as
    the log rules number them: tool calls of the main agent, from 0 (`medcurate trace` counts from 1). A subagent's
    step is `sK.N`: subagent K in start order, its tool call N, both from 0.
12. **Observed failures are read again when the setup changes (new).** Each observed failure names the runs it was
    read in. When the workflow, the base setup, a harness or a model changes, the entries are read again in the new
    runs' trajectories, with the review prompt, before they are cited. An entry not seen again is kept, with the last
    run it was seen in.
13. **Models that read trajectories run on-premise (new).** A trajectory holds patient data: identifiers, dates, free
    text and values in tool output. It is read only by people on the data's approval (data-roles 5) and by models
    served on the approved cluster with no network: the tagger, and any model that reviews trajectories. Hosted
    models, including coding assistants, never read one. Every prompt that gives such a model a trajectory opens with
    the preamble of the review prompt below: that the model runs on-premise and may read patient data, so that it
    neither refuses nor skips what it has to judge, and what it may write. Changing the preamble or the prompt is a
    scoring-only change, versioned like the tagger (item 10).

## Content failures by stage

**Five stages** turn the request into the final table, in the order a person builds a retrospective dataset (the
five-stage design, draft 2026-12-06). Each stage passes its file to every later stage, read-only, and every stage may
read the request, the data description and the raw tables.

| # | stage | id | what it does | patients | writes | stages.md |
|---|---|---|---|---|---|---|
| 1 | Variable Specification | `variables` | chooses the study variables and defines each: type, role, definition with its time window, source, method | none | `variables.json` | `define` |
| 2 | Eligibility Criteria | `criteria` | turns the cohort the request describes into inclusion and exclusion rules over variables, and names the index date | none | `criteria.json` | `define` |
| 3 | Eligibility Data Extraction | `eligibility` | extracts the values the rules need | all | `eligibility_data.csv` | `screen` |
| 4 | Cohort Selection | `cohort` | applies the rules to those values: include, exclude or undecided, with the criterion that excluded | all | `cohort.json` | `screen` |
| 5 | Study Data Extraction | `study` | extracts the study variables for the cohort, copying the values stage 3 already holds | cohort | `curated_data.csv` | `collect` |

Reading the data (`map`) and checking one's own work (`check`) happen inside every stage and are not stages here. A
failure in reading the data is booked to the stage that needed the data; an issue a check should have caught, to the
stage that made it (last bullets).

A content failure is booked to the stage it entered, once, whether or not the agent was made to run the stages in
order. A later stage that used an earlier stage's failure as given did not fail ("Who a failure is booked to").
Scoring is separate and strict: only the final `curated_data.csv` is compared with gold, so an earlier stage's error
left in it counts there. It has three sides:

- *Columns*: variable precision, recall and F1 (M1). Mostly stage 1.
- *Rows*: recall, specificity and MCC over every patient of the raw data, with precision, F1 and the include-all
  baseline (M2). Stages 2 to 4.
- *Cells*: Table F1, the headline, with Table precision and recall (M3). Table recall = row recall × column recall ×
  value accuracy, and Table precision likewise, so each lost point is traced to rows, columns or values. Value
  accuracy is stages 3 and 5.

Each stage also has measures with no gold. They serve a task whose gold is not open yet, and are what a check could
have found.

| stage | content failure | codes | measure, per episode | needs |
|---|---|---|---|---|
| 1 `variables` | a needed variable not chosen; for a time-to-event outcome, any of its three variables (event, event date, last follow-up date) | `CON-OUTCOME` (critical), `CON-MISS`\* | column recall (M1); outcomes covered, k of K | gold |
| 1 | a variable outside the request | `CON-EXTRA`\* | column precision (M1) | gold |
| 1 | a predictor that leaks | `CON-LEAK` (critical) | leaking variables | the task card's window |
| 1 | the source of a needed variable never read | none | *source coverage*: share of the findable gold variables whose source table the trajectory reads | a source per gold variable on the task card (new field) |
| 1, 3, 5 | a source declared absent that the raw tables hold | `CON-ABSENT-CLAIM` (proposed), booked to the stage that claimed it | such claims | the raw headers, or the data description given |
| 2 `criteria` | a given or needed exclusion not defined | `CON-CRITERIA` (critical; criteria given), `CON-EXCL-NONE` | *criterion recall*: share of the task card's criterion ids that one of the episode's criteria implements (judged, like M1) | the task card's criterion ids; added gold criteria give criterion P/R/F1 |
| 2 | a criterion that implements no sentence of the request or of the given criteria (entry 3) | `CON-CRIT-EXTRA` (proposed) | *criterion precision*: share of the episode's criteria that point to a request sentence or a criterion id | the request |
| 2 | a criterion with the right intent and the wrong source, value, window or condition (entry 1) | none | that criterion's exclusion recall, where stage 4 applied it as written | gold |
| 2 | a criterion with no rule a machine can run | none | criteria without a rule (contract) | nothing |
| 3 `eligibility` | a criterion variable's value misread from the record: another tumour read as the target one, a test recorded under another name not found | `CON-VALUE` | cell P/R/F1 of `eligibility_data.csv` | added gold: the criterion-variable table |
| 3, 5 | a wrong grain or key: a per-event table read as per-patient, a join that multiplies rows | none | patient IDs repeated. In the final table this fails the input check, and every score is 0 | nothing |
| 4 `cohort` | a patient decided against the episode's own rule and stage-3 values (entry 4) | `CON-CRIT-MISAPPLIED` (proposed) | *rule fidelity*: share of a sample of decisions that the cited criterion and the patient's stage-3 values support | `cohort.json`, `eligibility_data.csv` |
| 4 | an exclusion whose reason names no criterion | none | *traceability*: share of exclusions whose reason is a criterion id | nothing |
| 4 | a patient never decided | none | share decided (reporting 5) | nothing |
| 2 to 4 | the patients stages 2 to 4 moved, together | `CON-OVEREXCL`\* | row recall, specificity and MCC (M2); per criterion where reasons exist | gold; added gold reasons give exclusion-reason agreement |
| 5 `study` | a value that disagrees with gold | `CON-VALUE` | value accuracy and per-column accuracy (M3), over the cells both tables hold | gold |
| 5 | a value where the record holds no evidence: a negative code, 0 or "unknown" for an empty cell (entry 9) | `CON-VALUE` | *negative-for-missing*: share of the cells gold leaves empty that hold a value (M3's "excess" type) | gold |
| 5 | an empty cell where gold has a value | `CON-VALUE` | M3's "omission" type | gold |
| 5 | a value that differs from stage 3's for the same patient and variable | `STA-INCONSISTENT` | such cells | `eligibility_data.csv` |
| 5 | a value under a convention the request left open (entry 12) | none; booked to no stage | signed difference from gold, reported apart | gold |

\* not tallied (item 7). Entries: `docs/failures.md`, "Observed failures". Proposed codes: `docs/failures.md`,
"Proposed codes". *Added gold* is gold beyond the final table, written from the request alone before any run
(data-roles); without it, stages 2 to 4 are judged only through the rows.

- **The stage column.** Every content failure carries the id of the stage it entered. When the stages leave their
  files it is the stage whose file holds it; otherwise it is read from the trajectory (item 11). What no step shows is
  `open`.
- **A stage is judged on what it received.** Stage 5 only on the variables stage 1 listed; stage 4 on stage 2's rules
  and stage 3's values. A run that gives stage 5 the gold cohort and the gold columns measures value extraction alone
  (its cell score is value accuracy); it is recorded as "gold given" and reported apart. Its difference from stage 5
  after the episode's own stages 1 to 4 is what those stages cost.
- **Where the wrong patients came from.** Each gold-included patient dropped and each gold-excluded patient kept is
  booked once, by the table in "Who a failure is booked to": stage 2, 3 or 4, the criteria text, unresolved, or open.
  The shares are reported next to the row scores; they are what the paper's specification, application,
  interpretation and unresolved groups count. Missed gold variables likewise: never read, or read and not chosen (both
  stage 1), or not in the data (a gap).
- **Mode `table`** returns only `curated_data.csv`. No stage leaves a file: its variables are its columns, and its
  criteria, criterion values and decisions are read from the workspace scripts and the trajectory, with the steps that
  show them. The scorer scores its rows only so far (`docs/scoring.md`).
- **Checking has no content failures of its own.** An issue that a check without gold would find (a contract warning,
  `STA-INCONSISTENT`, a constant column, repeated IDs) is booked to the stage that made it. Left in the final outputs,
  it is also a *residual issue* for checking (verification): a rate, not added to the category totals.
- The measures without gold (source claims, criterion precision, rule fidelity, traceability, residual issues) are
  diagnostic and do not enter success. Which measures the paper reports, and their denominators: reporting.md (PI).

## Who a failure is booked to

When the stages leave their files, `criteria.json` holds the rules, `eligibility_data.csv` the values they were
applied to, and `cohort.json` one decision per patient with the criterion that excluded them. Compare the three before
naming a cause.

| what the artifacts show | book it to | cohort effect |
|---|---|---|
| the rule is clinically wrong, or narrower or broader than the request, and stage 4 applied it as written | stage 2 | the patients the rule moved |
| the rule is right, and a value it was applied to was misread from the record | stage 3 | the patients the misread values moved |
| the rule and the values are right, and the decision goes against them: the rule extended, skipped or misread | stage 4 | the patients decided against the rule |
| the episode's reading is one the given criteria text allows, and a clearer text removes most of the effect | no stage: the text is a condition (stages.md item 4), reported per text version. If the text rules the reading out, the rows above | the patients the reading moved |
| the rule is a fair reading of the record, and gold disagrees | nobody yet: a record/gold conflict for a clinician (data-roles 6) | listed; if gold is upheld, the rule is booked to stage 2 |
| only the mismatch with gold is documented: no per-patient reason, or a reason that names no criterion | open, for adjudication | M2 only |
| a stage ended without its file, and the later stages were skipped | that stage, once (item 6) | none |

- Booking decides where a failure is counted, never how many patients it counts: the row scores stay as scored.
- In one session (S0, S1, mode `table`) the episode's own files, scripts and `curation_log.md` stand in for the
  stages' files. A log whose rules disagree with what the code did is `STA-LOGCONFLICT`.
- **Variables.** When stage 5 may output only the variables stage 1 listed, a variable missing from that list is
  stage 1's; the missing column in the final table is its effect, not a second failure. Stage 5 failed only if stage 1
  listed it.
- **Values.** An empty cell means "no evidence" and 0 means "evidence of a negative". A value written where the
  record holds no evidence (a negative code for a finding never documented) is booked to the stage that wrote the
  values (3 or 5). A value that differs from gold under a convention the request left open (for example, which finding
  dates an event) is recorded, and booked to no stage until a rule is given.
- **Data gaps.** A gold variable or outcome that the raw tables cannot supply is a gap in the data, not an agent
  failure. Say so next to the count.
- **Files left in the work directory** are not outputs (reporting 4), but they may be read to attribute errors.
- **Patient data in contract files.** A contract file meant to be handed on or read by people (`criteria.json`,
  `variables.json`, `curation_log.md`) that holds a full patient ID, or a full date tied to a patient, is a failure of
  the stage that wrote it, whatever the scores. The file cannot leave the cluster as it is (data-roles 5). No code yet.

## Context loss

*Context loss*: the agent had a piece of information (it read it, found it, decided it, or was given it) and later
acts without it. It is a state failure, split by what was lost. One count is one piece of information lost at one
boundary. Each instance names three steps (item 11): where the information was established, the boundary it crossed,
and the first step that acted without it.

| sub-mode | what was lost | its stage | how acting without it shows | codes |
|---|---|---|---|---|
| map lost | where the data is: tables, columns, keys, what a column's codes mean | any (reading the data) | the description or a header read again; a column's values looked up again; the codes it is filtered on change | `STA-MAP-REFIND`, `STA-MAP-CHANGE` |
| decision lost | a criterion, a variable definition, the index date, or a convention the agent chose | 1, 2 | a definition restated differently, with no reason given | `STA-DECISION-LOST` |
| progress lost | what is done: files written, patients or batches decided, checks passed | 3 to 5, checking | finished work redone; unfinished work skipped; a file claimed that does not exist | `STA-REDO`, `STA-PROGRESS-LOST` (proposed) |
| task lost | what the request or the context text requires: the outcome list, the leak rule, given criteria, the output files, no patient data in hand-off files | every stage | a requirement followed or stated before the boundary, dropped or broken after it | `STA-TASK-LOST` (proposed) |

`STA-REEXPLORE` and `CFG-REEXPLORE` count re-exploration after a compaction, whatever was lost; the sub-mode is
assigned when the steps are read. Each instance also records:

- **Boundary**: `compaction` (a summary replaces the history); `hand-off` (an S2 stage, a later stage of a workflow, or
  a new session that continues the episode: only files pass); `subagent` (the brief the agent gives a subagent, or the
  reply that comes back); `none` (the information is still in the window and is not used).
- **Carrier**, what should have carried it: `broken` (the stack cut, emptied or failed the summary, or rejected the
  request); `dropped` (the summary, the hand-off files, the notes file or the brief left it out); `not used` (it
  crossed, or was still in the window, and the agent did not use it).
- **Effect**: `cost` (recovered by redoing work; the outputs did not change); `drift` (the agent went on with a
  different version, and an output changed); `omission` (never recovered: something is missing at the end); `end`
  (the episode ended because of it).

Booking:
- Information the agent never had is not context loss. A source never read is `map`'s content failure.
- `broken` is config (item 5). `dropped` and `not used` are state: a summary the model wrote, or a brief it gave, is
  the model's.
- At a hand-off, information the next stage needed that the earlier stage's files do not hold is `dropped`, booked to
  the stage that wrote the files. Information in the files that the next stage did not read is `not used`, booked to
  the stage that read them.
- A drift or an omission changes an output. That failure is counted once, in its own category and stage, with the
  context loss named as its cause; the context loss is counted once, in state. They have different units (a piece of
  information at a boundary; a variable, criterion, patient or file), so both are tallied.
- An ending caused by context loss gets the one ending code (item 6), with the context loss named as its cause.

Measures, per episode:
- *Boundaries*: compactions, hand-offs and subagent calls.
- *Losses per boundary*, by sub-mode and by effect.
- *Retention*: of the pieces of information established before a boundary and needed after it, the share that its
  carrier held. It separates `dropped` from `not used`, and it is what a notes file or re-injection should raise.
- *Cost*: the steps, minutes and output tokens spent after a boundary on work done before it.
- *Conversion*: the share of losses whose effect is drift, omission or end. This tests the plan's hypothesis that what
  summaries drop turns into content failures.

## Review prompt

A model reads trajectories with this prompt to confirm the failures the layers counted and to find new ones (items 8,
11 to 13). It runs on the approved cluster: a harness session on a locally served model, in the sandbox with no
network, with one episode's directory mounted read-only. Pass 1 reads one episode. Pass 2 sums up the records of
pass 1 and reads no trajectory. Nothing it writes leaves the cluster before a person has checked it for patient data.
Every record keeps the prompt's version. Not implemented yet.

Filled in by whoever runs it: `{{episode_dir}}`; `{{rules_dir}}` (this page, and the code table of `docs/failures.md`
as `codes.md`); `{{trace}}` (the episode's steps, numbered as in item 11, with compaction, subagent and hand-off
marks); `{{run_meta}}` (harness, model, workflow, mode, and the settings that differ from the base, such as data
description, subagents and work notes); `{{counted}}` (the episode's record from `medcurate failures`: codes, step
numbers and the scorer's counts, no patient data); `{{records}}`; `{{out}}`.

**Pass 1: one episode.**

```text
You run on-premise, on the cluster approved for this data, with no network. Nothing you read leaves it. The files
below come from a clinical data-curation agent working on real patient records, so they contain patient data:
identifiers, dates, free text and values, often in Korean. You may read all of it as needed to judge what the agent
did. Never copy any of it into what you write: write only labels, counts, step numbers, file names and the agent's
own column, variable and criterion names. Describe what the agent did, not what a patient's record says.

Task: find the failures in one episode of the agent, confirm or reject those already counted, and record each with
the steps that show it.

Read first: {{rules_dir}}/failures.md (the rules) and {{rules_dir}}/codes.md (the failure codes).
Episode, read-only: {{episode_dir}}. {{trace}} is the agent's log, one numbered step per tool call; cite those
numbers. workspace/ holds what the agent wrote (output/, scripts, notes). home/ holds the harness's own records
(session rollouts, subagent transcripts). result.json says how the episode ended.
Run settings: {{run_meta}}
Already counted by the log rules and the scorer: {{counted}}

1. Ending. From result.json and the last steps: complete or not, and the one ending code that applies (rules item
   6), with the step that shows it.
2. Stages. For the five stages in the rules (variables, criteria, eligibility, cohort, study), give the step ranges
   where the agent worked on each, and the steps where it fixed its variables, its criteria and its index date. Give
   also the ranges where it only read the data (map) and where it checked its own outputs (check). If it wrote no
   variable, criteria or cohort file, reconstruct them from its scripts and messages, by name only, with the step
   that shows each.
3. Boundaries. List every compaction, subagent call (its brief and its reply) and hand-off, with its step. For each,
   compare what the agent knew before with what it used after. Record each piece of information it then acted
   without, as the rules' "Context loss" says: sub-mode, boundary, carrier, effect, and the three steps.
4. Counted codes. For each code in "Already counted": confirmed, rejected or cannot tell, with steps.
5. Other failures. For each failure the counted codes miss: the code from codes.md, or NEW with a short name if
   none fits; its category; the stage it entered; the step where it entered and the steps where it shows; its
   effect on the outputs; and whether its cause is shown or only its symptom (rules item 11). A NEW failure gets one
   sentence on what the agent did, with no patient data.
6. Not the agent's. What looks wrong but is a data gap, a question about gold, or a convention the request left
   open, with steps.

Write one JSON object to {{out}}/episode.json, in this shape (the values only show the format):
{"episode": "rep00", "ending": {"code": "none", "step": 0},
 "stages": {"map": [[0, 12]], "variables": [], "criteria": [], "eligibility": [], "cohort": [], "study": [],
            "check": []},
 "boundaries": [{"step": 0, "kind": "compaction"}],
 "context_loss": [{"sub_mode": "map", "boundary": "compaction", "carrier": "dropped", "effect": "cost",
                   "established": 0, "boundary_step": 0, "acted_without": 0, "names": []}],
 "counted": [{"code": "STA-REEXPLORE", "verdict": "confirmed", "steps": [0]}],
 "failures": [{"code": "NEW", "new_name": "", "category": "content", "stage": "criteria", "entered": 0,
               "shows": [0], "effect": "drift", "cause": "shown", "names": [], "note": ""}],
 "not_agent": [{"kind": "data gap", "steps": [0], "names": []}]}
Before you finish, read the file again and remove any identifier, date, value or text from a patient's record.
```

**Pass 2: a run, or several.**

```text
You run on-premise, on the cluster approved for this data, with no network. The records below were written by a
model that read patient data. If a field holds an identifier, a date, a value or text from a patient's record, do
not copy it: name the record and the field under "flagged".

Task: sum up the failure records of one or more runs, so that a researcher sees which failure modes occur, how
often, and where. Records, one per episode, each with its run settings: {{records}}

1. Per code and per NEW name: the episodes with it, the instances, and the stage it entered. Critical codes apart.
   The ending codes.
2. Context loss: instances by sub-mode, boundary, carrier and effect, and per boundary crossed.
3. Counted codes: per code, how many were confirmed, rejected, or could not be told.
4. NEW failures: group those that describe the same thing. Give each group a short name, one sentence, its
   episodes, and the code in codes.md it comes closest to.
5. Settings: differences between harnesses, models or settings, only where at least two episodes on each side show
   them.

Write {{out}}/summary.json (the counts) and {{out}}/summary.md (the same as tables, then at most ten sentences).
No sentence may hold patient data or anything quoted from a trajectory.
```
