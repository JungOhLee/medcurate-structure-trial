---
id: 2026-12-13-gradual
title: R2 단계별 파일 (gradual, gradual_files)
owner: hyeonjun1882
status: active
kind: run
question: 에이전트에게 다섯 단계 파일 다섯 개를 쓰게 하면(순서 지시가 있을 때와 없을 때) vanilla와 비교해 결과와 실패 양상이 달라지나?
base_epoch: base-2026-12-13
uses: {skeleton: sk-2, workflow: "gradual @23d9efa 현준 로컬 브랜치 (trunk 밖)", evaluation: ev-1}
axes: [workflow]
metric: 환자 선택(ev-1). 중간 파일 넷은 있는지와 읽히는지만 확인
matrix: experiments/2026-12-13-gradual/matrix.toml
aliases: [gradual]
inputs: []
created: 2026-12-13
---

# R2 단계별 파일 (gradual, gradual_files)

> trial 메모: 현준의 작업 노트, 로컬 브랜치 `feat/gradual_workflow_output`, Slurm 대기열을 보고 Claude가 쓴 카드입니다. **현준 확인 전**입니다. 팀에서는 "R2"라고 부릅니다.

## 지금 상태 (2026-12-14)
- **Slurm 대기 중**: job 275663~275668, cell 번호는 job 번호 − 275663입니다.
- Slurm이 예상한 시작 시각은 12-14 낮부터 12-15 새벽 사이입니다. 추정이라 계속 바뀝니다(12-14 아침에 확인).
- 제출은 `wt-gradual` worktree(commit 23d9efa)에서 했습니다. 이 commit은 trunk에 없습니다.

## 질문과 이유
- `vanilla`는 최종 표 하나만 받기 때문에, 에이전트가 어느 단계에서 틀렸는지 알 수 없습니다.
- 그래서 다섯 단계 초안([workflow/proposals/five-stages.md](../../components/workflow/proposals/five-stages.md))의 파일 다섯 개를 쓰게 합니다:
  - `variables.json`
  - `criteria.json`
  - `eligibility_data.csv`
  - `cohort.json`
  - `curated_data.csv`
- 순서를 지시하는 경우(`gradual`)와 지시하지 않는 경우(`gradual_files`)를 비교합니다.
- 결정 기록: [wf-D8](../../components/workflow/decisions.md), [sk-D13](../../components/skeleton/decisions.md), [ev-D6](../../components/evaluation/decisions.md)

## 설계

| cell | workflow | harness | 모델 |
|---|---|---|---|
| 0~2 | `gradual`: 단계 순서를 지시하고 파일 다섯 개를 요구 | Claude Code, Codex, OpenCode | Qwen3.8-27B |
| 3~5 | `gradual_files`: 순서 지시 없이 파일 다섯 개를 요구 | Claude Code, Codex, OpenCode | Qwen3.8-27B |

- **설정**: `base-2026-12-13`을 따릅니다(32k, 3회 차례로, 256k, subagents 켬, 데이터 설명 없음). **sampling만 예외로 서버 기본값**입니다([sk-D13](../../components/skeleton/decisions.md)). Round 1의 기준 조건 cell 0~2와 비교하기 위해서입니다.
- **job 제한**: 22시간
- **채점**: `curated_data.csv`의 환자만 봅니다. 중간 파일이 없으면 `ok_with_warnings`로 표시합니다.
- **비교의 한계**: Round 1과는 출력 상한(16k → 32k)과 반복 방식(동시 → 차례로)이 다르고, 지금 기준과는 sampling이 다릅니다.

## 끝나면 할 일 (현준 노트)
- Round 1의 기준 조건 cell 0~2와 비교합니다.
- 그림과 cell별 결과를 집계값만으로 정리합니다.
- `runs/slurm/*.out`을 옮기고 `wt-gradual` worktree를 지웁니다.
- 다음으로 [temperature 실험](../2026-12-13-temperature/README.md)을 제출합니다.

## 결과 (문장으로만)

## 결론과 다음 단계
