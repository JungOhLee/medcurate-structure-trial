> **합의 대기 중인 초안 (proposal).** 출처: 공통 규칙 PR #8 (branch `docs/rules`, commit 29f9033)의 `docs/rules/contract.md`를 원문 그대로 옮겼습니다. 합의되면 이 컴포넌트의 규칙 페이지가 되고 `decisions.md`에 한 줄이 남습니다. 본문의 상대 링크는 원래 위치 기준입니다.

# Contract

Version 0 (draft) · owner: harness and code lead

## Fixed

1. **What an episode is given.** The researcher's request, word for word (a rewritten request is its own condition, see
   stages.md); the raw tables, read-only; one level of data
   description; the required outputs. Criteria text and variable spec are optional additions to the request; working rules
   added to the context text (for example a notes instruction) are optional additions there. Each is its own condition. The gold table is never
   mounted. There is no network, and nobody answers questions.
2. **What an episode must write.**

   | mode | required files | `cohort.csv` is |
   |---|---|---|
   | `select` | `variables.json`, `curation_log.md` | not written |
   | `cohort` | `cohort.csv`, `criteria.json`, `curation_log.md` | one row per **screened** patient, with `included` (1/0) and `exclusion_reason` (a criterion id) |
   | `extract` | `cohort.csv`, `variables.json`, `curation_log.md` | one row per **included** patient, exactly the listed columns |
   | `curate` | `cohort.csv`, `variables.json`, `curation_log.md` | one row per **included** patient, one column per variable |

   `cohort.csv` has two meanings. Always read it together with the mode.
3. **Every variable** has `name`, `definition`, `source`, `method`, `values`. **Every criterion** has `id`, `type`,
   `definition`, `source`, `method`.
4. **Status.** `invalid_*`: a required file is missing, unreadable, empty, or lacks the patient ID column (in mode
   `cohort`, also the `included` column). `ok_with_warnings`: anything else the checker reports, such as missing
   descriptions, duplicate or empty IDs, or columns that do not match `variables.json`. `ok`: nothing reported. Only
   the first is a failure.
5. **What the scorer may read (new)**: the contract files, the task card, the run metadata and the gold table. Not the
   trace, not the scripts. (The failure rules and the tagger do read the trace; see failures.md.)
6. **Run metadata.** Harness and version, model, mode, phase, condition, pilot or final, the hashes of everything the
   agent was given; (new) the versions of these rules, the taxonomy and the tagger. `config-diff` between two compared
   runs shows only the intended factor.
7. **Native outputs are allowed (new).** A track may keep its own files if it has an adapter to the contract. The
   adapter renames and reshapes; it never adds information that the native outputs do not contain. The track's own
   evaluator may run as well; its numbers are reported separately and not mixed with the common scorer's.
8. **Refactor invariant (new).** Restructuring the code changes neither the input hashes of existing conditions nor the
   scores of saved episodes. Changing anything the agent reads is a new condition, not part of a refactor.

## Codex track → contract

One Codex-track output can become more than one contract output, one per mode.

| Codex track | contract | note |
|---|---|---|
| `variables[]`, `outcomes[]` | entries of `variables.json` | which list it came from says what `role` would say |
| `column_name` | `name` | |
| `clinical_meaning`, `time_window` | `definition` | |
| `source_candidates` | `source` | |
| `operational_definition`, `aggregation`, `missing_policy` | `method` | |
| `dtype`, `unit`, `categories` | `values` | |
| `inclusion_criteria[]`, `exclusion_criteria[]` | `criteria.json` | `type` from which list it is in; no `source` field natively |
| `eligibility.jsonl` | `cohort.csv` of mode `cohort` | `final` → `included`; first failed criterion → `exclusion_reason`; `status: error` → `included` left empty (undecided, see reporting.md) |
| `cohort.csv` (eligible patients) | `cohort.csv` of mode `extract` (from `stage2`) or `curate` (from `end_to_end`) | ID column mapped |
| `assumptions`, `unresolved_questions` | `curation_log.md` | |
| `provenance.jsonl`, per-criterion results | no place yet | open item 1 |

## Open (owner decides)

1. What the common scorer takes over from the Codex track's evaluator (per-criterion results, value comparison,
   provenance), and which of its fields become optional contract fields (`role`, `time_window`, `missing_policy`).
   Asking the agent for `role` or timing changes the request, so it is a condition, not a format detail.
2. One notation for values: dates, units, categories, and "not found" as against "negative".
3. Which files `complete` requires. Today a missing or empty log makes an episode invalid even when its data files
   are there. And whether the two meanings of `cohort.csv` get two file names, in a later input version.
