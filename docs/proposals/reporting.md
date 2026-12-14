> **합의 대기 중인 초안 (proposal).** 출처: 공통 규칙 PR #8 (branch `docs/rules`, commit 29f9033)의 `docs/rules/reporting.md`를 원문 그대로 옮겼습니다. 합의되면 이 컴포넌트의 규칙 페이지가 되고 `decisions.md`에 한 줄이 남습니다. 본문의 상대 링크는 원래 위치 기준입니다.

# Reporting

Version 0 (draft) · owner: PI

How episodes are scored, summed up and compared. What success and failure are: failures.md.

## Fixed

1. **One episode.** Everything is measured per episode. Majority votes or unions over episodes are not a method. A mean
   over repeated episodes is reported as what it is: the average single episode.
2. **Measures.** Success and failures (failures.md), M1 (variables chosen), M2 (patients chosen), M3 (values) and cost,
   as in `docs/scoring.md` and the plan. F1 is not a headline for M2. M3 is not in the scorer yet.
3. **What belongs to the task, not to these pages (new).** Each task card states its outcome variables, its index event
   and leak window, its criterion ids, and its two cut-offs τ. (Some of these are still fixed in the code for the first
   task.) A task whose gold excludes nobody, or only a few patients, has no exclusion cut-off and says so.
4. **Denominators.** M1 recall counts the gold variables that have a value to find. M3 of outcome dates counts
   gold-included patients only. An episode without outputs scores 0.
5. **Undecided patients (PI).** A patient the episode did not decide counts against it in both recalls: neither excluded
   nor kept. The share of patients decided is reported next to the recalls, and MCC is computed over the decided
   patients. Where the outputs cannot tell undecided from excluded (`curate`, `extract`), an absent patient is an
   exclusion. A table that holds both tracks uses one convention for both. (Today's scorer counts undecided patients
   in mode `cohort` as excluded.)
6. **Both averages (PI).** Every table shows the mean over **all** episodes (unfinished = 0), which is the headline, and
   next to it the mean over finished episodes with their number.
7. **Rules before runs.** How two levels are compared is written down before the first episode. The new level replaces
   the current one only if **every** condition named in advance holds; otherwise the current level stays. A time limit
   that decided a comparison is reported with it.
8. **Judged numbers (new).** M1 mapping, leak classes and tagger codes are reported with their agreement with people.
   If the judge is the same model as the agent, the table says so.
9. **τ** is set at the freeze for the development task, from the distribution of the mode it is applied to (`curate`):
   0.75 for both recalls, with results shown for 0.70 and 0.80 as well (PI).

## Open (PI decides)

1. Whether M3 enters success, and its tolerances (dates, units, rounding).
2. Whether one τ serves every task, or each confirmation task sets its own before it is opened.
