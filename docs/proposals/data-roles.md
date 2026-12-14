> **합의 대기 중인 초안 (proposal).** 출처: 공통 규칙 PR #8 (branch `docs/rules`, commit 29f9033)의 `docs/rules/data-roles.md`를 원문 그대로 옮겼습니다. 합의되면 이 컴포넌트의 규칙 페이지가 되고 `decisions.md`에 한 줄이 남습니다. 본문의 상대 링크는 원래 위치 기준입니다.

# Data roles

Version 0 (draft) · owner: PI

## Fixed

1. **One role per task (new)**, recorded before its first episode. A task never moves to a stricter role.

   | role | may be used for | gold |
   |---|---|---|
   | development | anything: prompts, criteria text, configuration, thresholds | read by the scorer |
   | confirmation | scored for the first time after the freeze tag | read by the scorer, after the freeze |

   The benchmark study adds its own roles (public development part, hidden test part) and writes its own page for
   them, for changing gold and for public release.
2. **The private ICC task is development and demonstration (PI).** Its criteria text was refined after looking at
   categories of the gold exclusion reasons and at agents' errors, so every number on it is a development number. It
   does not support "gets it right" by itself.
3. **Confirmation tasks (new).** Request, criteria text, variable spec, outcome list and cut-offs are fixed and
   committed before anyone runs an agent on the task. Setting the task up (headers, flag coding, patterns for exclusion
   reasons) is done by someone who does not write its request or criteria. A confirmation result is reported whatever
   it says.
4. **Pilot and final.** A *pilot* episode was run before the freeze, to choose the base configuration, the standard
   request or the success definition. Pilot is the default, and pilots are left out of the final analysis. A *final*
   episode is launched from the freeze tag, marked at launch, and differs from the frozen base only in its condition's
   factor (new). Everything up to and including Phase 2 is pilot, and so is any episode launched before the freeze tag,
   whatever phase it belongs to (new). The Phase 1b and 2 comparisons the paper needs are run again as final after the
   freeze; the rest are reported as development results (PI).
5. **Where things live.** Patient rows, identifiers, dates, free text, gold tables and run directories stay on the
   approved cluster. The repository holds column names, code, task cards and aggregates. Hosted models, including
   coding assistants, see no more than the repository does. Private data is handled only by people on its approval.
6. **Gold** is read by the scorer only and never mounted for an agent. It changes only by a clinician's decision, with a
   new version; an AI may point to disagreements and evidence (PI). Affected episodes are then scored again.
7. **Two ledgers in this repository (new).** (a) Every change to a request, criteria text, variable spec or context
   text: what, why, and which results had been seen. (b) Every scoring of a confirmation task: date, tag, run.
8. **Every result has one home (new).** A result is primary in one study; the other cites it.

   | primary in the run-guide study | primary in the benchmark study |
   |---|---|
   | failure counts, configuration and harness comparisons, the recommended setup, request-detail levels | task set, annotation agreement, test-set scores, leaderboard, new agents |

9. **Before anything becomes public (new)**, gold-derived text is removed from task cards, code and documents: counts
   per criterion, patterns that match gold reasons, notes on how agents failed against gold.

## Open (PI decides)

1. Which confirmation tasks, how many, and who opens them.
2. How far the harness comparison may be repeated as a benchmark baseline.
