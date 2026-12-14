> **합의 대기 중인 초안 (proposal).** 출처: 공통 규칙 PR #8 (branch `docs/rules`, commit 29f9033)의 `docs/rules/README.md` 원문. 다섯 장은 이 trial에서 아래 위치로 옮겨졌습니다: stages → `components/workflow/proposals/`, failures → `components/evaluation/proposals/`, contract → `components/skeleton/proposals/`, reporting과 data-roles → `docs/proposals/`.

# Shared rules

Status: **draft v0** (2026-11-25). Nothing here is agreed until its owner and the PI approve it in the pull request.

Five one-page rules shared by both harness tracks and both studies. They fix names and boundaries, so that results
made by different people can sit in one table. They hold definitions only.

| page | fixes | owner |
|---|---|---|
| [stages.md](stages.md) | the units of work, and how the four existing vocabularies map onto them | stage lead (Codex track) |
| [failures.md](failures.md) | when an episode succeeds; what counts as one failure, its severity, who it is booked to; content failures by stage and their measures; context loss; the prompt an on-premise model reads trajectories with | failure-taxonomy lead (success line and leak: PI) |
| [contract.md](contract.md) | what goes into an episode, what comes out, what the scorer may read | harness and code lead |
| [reporting.md](reporting.md) | measures, denominators, averages, how levels are compared, τ | PI |
| [data-roles.md](data-roles.md) | which data may be used for what, pilot and final, who reports which result | PI |

**Marks.** No mark: already in the plan or the code. **(new)**: proposed here for the first time. **(PI)**: decided by
the PI (2026-11-25 to 27) and not yet written anywhere else in this repository.

**Two words used everywhere.** An *episode* is one attempt at the task under one setting, from the request to its
outputs (one session, or one per stage in S2). A *run* is a set of episodes launched with the same settings.
Everything is measured per episode. Where the plan says "per run" about failures or success, it means the mean over
the episodes of a run.

**Precedence.** `docs/plan.md` is the plan of record for phases and decisions. For the names and boundaries on these
pages the rule wins, and the other document or the code is corrected. Failure code ids and wording live in
`src/medcurate/failures/taxonomy.py`.

**Status of a page.** `draft` → `agreed` (owner and PI approved). Before the Phase 3 freeze, the PI agrees
reporting, data-roles and the boundaries and success line in failures, and the freeze tag names their versions. The taxonomy owner's later
changes of grouping and wording are scoring-only changes. contract and stages must be `agreed` before any
result of the two tracks is put in one table; the freeze does not wait for them.

**Changing a page after the freeze.** A pull request raises the page's version and says which of two kinds it is:
- *scoring only*: saved episodes are scored again. Decisions already taken stand, and both numbers are reported;
- *input*: anything the agent reads changes. That is a new condition and needs new episodes.

**Words.** Say phase, mode, stage and structure as in stages.md. Do not say "experiment 1/2" or "experiment A/B": they
already mean three different things in this repository. (Condition ids such as A–E inside a phase are fine.)

**Not in these pages.** Results and winners, configuration values (time, tokens, models, versions), numbers or wording
taken from a gold table, personal names, site paths, job and approval numbers.

**Acceptance test (new).** One saved `stage1` or `end_to_end` output of the Codex track, converted to the contract, is
scored by the same scorer as a Claude Code episode, reading nothing but what contract.md allows.
