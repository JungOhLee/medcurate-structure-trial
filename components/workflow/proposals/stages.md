> **합의 대기 중인 초안 (proposal).** 출처: 공통 규칙 PR #8 (branch `docs/rules`, commit 29f9033)의 `docs/rules/stages.md`를 원문 그대로 옮겼습니다. 합의되면 이 컴포넌트의 규칙 페이지가 되고 `decisions.md`에 한 줄이 남습니다. 본문의 상대 링크는 원래 위치 기준입니다.

# Stages

Version 0 (draft) · owner: stage lead (Codex track)

Stages are **not instructions** to the agent. In the base structure (S0) the agent works in any order. Stages say which
output is scored for which part of the work, and where a failure entered. Imposing them is the structure factor, which
Phase 4 tests.

## Fixed

1. **Three separate axes (new).** Do not use a word from one axis for another.
   - **Stage**: a unit of work (table below).
   - **Mode**: which stages one episode covers (`select`, `cohort`, `extract`, `curate`; and `table` (new), the
     mode of the default workflow `vanilla`).
   - **Structure**: who keeps the order. S0 free, S1 prescribed in the context text, S2 enforced by the harness (a
     fresh session per stage).
2. **Five stages (new names and boundaries; the S2 draft splits the work similarly but is not implemented).**

   | stage | question | reads | leaves behind |
   |---|---|---|---|
   | `map` | What is in the raw data? | request, raw | tables, grain, keys, relevant columns |
   | `define` | Which criteria and variables does the study need? | request, map, raw | criteria list, variable list, index date |
   | `screen` | Who is in the study? | definitions, raw | one decision per screened patient, with the criterion that excluded them |
   | `collect` | What are the values? | definitions, included patients, raw | one row per included patient, one column per variable |
   | `check` | Do the outputs hold together? (no gold) | outputs, definitions, raw | issues found, outputs repaired |

   In S0 and S1 a stage leaves behind only what its mode asks for; `map` and `check` then have no file of their own.
3. **In S2 only files pass between stages.** In no structure does a stage receive the gold table.
4. **What was given is a condition (new).** If an episode is given criteria, a variable list, a patient list, a
   reference definition (and whether it came from gold), added instructions or a rewritten request, the run metadata
   records it. Episodes that were given different things are never pooled in one
   row; a comparison between them is reported as the effect of giving it.

## How the existing vocabularies map

| stage | modes that cover it | S2 draft step | Codex track |
|---|---|---|---|
| `map` | inside every mode, no file | 1 | inside `stage1` |
| `define` | `select` (variables), `cohort` (criteria), `curate` (both) | 2 | `stage1` → `cohort_definition.json` |
| `screen` | `cohort`, `extract`, `curate` | 3 | `stage2` → `eligibility.jsonl` |
| `collect` | `extract` (variables given), `curate` | 4 | `stage2` → `cohort.csv`, `provenance.jsonl` |
| `check` | none yet | 5 check, 6 repair | none (resuming a session to finish a file is not `check`) |

- `curate` is `define` to `collect` in one session; the Codex track's `end_to_end` covers the same work in two.
- `table` (new) covers the same stages as `curate` in one session, but returns only the curated table: no stage
  leaves a file, so each is read from the trajectory (failures.md item 11).
- The Codex track's `stage2` alone runs on a given reference definition, so it is a "definitions given" condition.
- The five steps in the main branch's README are not stages. Eligibility is `define` plus `screen`. Baseline variables,
  treatment timeline, follow-up events and image selection are groups of variables: a second `group` in the task's
  variable dictionary (new, not there yet).

## Open (owner decides)

1. Is `map` a stage of its own with a file, or a part of `define`? Should `define` split into criteria and variables?
2. Is reading patients in batches part of the definition of `screen` and `collect`, or an implementation choice?
3. What each stage must pass in S2, as distinct from the output contract, and what a second failure means.
