---
id: workflow
title: 작업 흐름 · 단계 정의 (workflow)
order: 2
decides: 과제의 일반 작업 흐름(stage · mode · structure)과 그에 따른 평가 가능 항목 목록, 에이전트가 받는 문서
owner: jayg996
status: active
version: wf-1
paths:
  - configs/workflow/
  - configs/metaprompt/
  - src/medcurate/templates/
  - src/medcurate/render.py
  - src/medcurate/metaprompt.py
  - tasks/
  - requirements-metaprompt.txt
  - docs/baseline_workflow.html
  - docs/instruction_files*
  - docs/build_instruction_files.py
  - docs/tasks.md
  - tests/test_render.py
  - tests/test_metaprompt.py
provides: ["workflow 정의: configs/workflow/*.toml", "stage와 mode별 출력 = 평가가 채점할 대상", "평가 가능 항목 목록"]
consumes: ["skeleton >= sk-1: 실행 방식과 출력 계약"]
last_reviewed: 2026-11-30
---

# 작업 흐름 · 단계 정의 (workflow)

## 무엇을 정하나
- 과제를 사람이 할 때의 일반적인 작업 흐름을 정합니다.
  - **stage**: 작업 단위
  - **mode**: 에피소드 한 번이 맡는 stage
  - **structure**: 순서를 누가 지키나
- 그 흐름에 따라 무엇을 평가할 수 있는지 항목 목록을 만듭니다. 이 목록은 [interface.md](interface.md)에 있고 evaluation이 받아 씁니다.
- 에이전트가 받는 문서를 정합니다: 연구자 요청, 환경 안내, 요구 출력, 데이터 설명. 이 문서들은 `configs/workflow/`, `src/medcurate/templates/`, `tasks/<task>/`에서 만들어집니다.

## 지금 (2026-11-30 기준)
- 기본 workflow는 **`vanilla`**입니다(2026-11-30 결정).
  - 세션은 하나이고, 연구자 요청을 그대로 줍니다.
  - 받는 출력은 최종 표 `curated_data.csv` 하나뿐입니다. 순서와 형태는 에이전트에게 맡기고 중간 산출물은 요구하지 않습니다.
- 보관 중이고 실험에는 쓰지 않는 workflow가 있습니다. 둘 다 따로 논의한 뒤 시험할 주장입니다.
  - `single`: 한 세션이 변수, 기준, 로그까지 씀
  - `ab`, `ab_opus55`, `ab_gold_inputs`: stage A(변수·기준)와 B(cohort)를 나눔
- stage 정의 초안은 [proposals/stages.md](proposals/stages.md)에 있습니다(공통 규칙 PR #8, 합의 전).
  - 5 stage: map, define, screen, collect, check
  - mode: select, cohort, extract, curate, table
  - structure: S0, S1, S2

## 다음
- 평가 가능 항목 목록을 [interface.md](interface.md)에 확정합니다. stage별로 무엇을 채점할 수 있는지 적고, evaluation 담당과 같이 승인합니다.
- `qwen38-baseline` 결과를 보고 중간 산출물을 요구할지 정합니다. 지금은 보류 중입니다.

## 요청
- → evaluation: 요약 표에 표 단위 평가 결과 위치를 안내하는 한 줄을 넣었습니다(`wip/jayg996/evaluation/report-note`). 검토하고 병합해 주세요.
- → evaluation: [interface.md](interface.md)의 평가 가능 항목 초안을 검토해 주세요. 특히 `table` mode에서 trace로만 판단하는 항목을 봐 주세요.

## 최근 결정
<!-- ws:decisions -->
- 2026-11-30 vanilla의 에이전트 문서는 environment.md와 outputs.md만. 데이터 설명은 work notes처럼 켜고 끄는 설정 (commit 28a68c8)
- 2026-11-30 wf-1: 기본 workflow는 vanilla. 한 세션, 요청 그대로, curated_data.csv만 받음 (commit 3e46f94)
- 2026-11-27 meta-prompt는 Claude Opus 5.5로 고정, 한 번 써서 모든 cell이 공유 (commit 92b0f33)
<!-- /ws:decisions -->

## 이 컴포넌트를 쓰는 실험
<!-- ws:used-by -->
| 실험 | 쓰는 버전 | 상태 |
|---|---|---|
| [2026-12-14-maintable-rescore-pinned](../../experiments/2026-12-14-maintable-rescore-pinned/README.md) | `wf-1` | planned |
| [2026-12-14-maintable-rescore](../../experiments/2026-12-14-maintable-rescore/README.md) | `wf-1` | planned |
| [2026-11-30-qwen38-baseline](../../experiments/2026-11-30-qwen38-baseline/README.md) | `wf-1` | concluded |
| [2026-11-26-harness-x-model](../../experiments/2026-11-26-harness-x-model/README.md) | `wf-1` | planned |
<!-- /ws:used-by -->

## 변형본
<!-- ws:variants -->
_없음_
<!-- /ws:variants -->

## 열린 질문
- `map`을 파일이 있는 독립 stage로 둘지, `define`의 일부로 볼지 정해야 합니다. `define`을 기준과 변수로 나눌지도 같이 정합니다(stages 초안의 열린 질문 1).
- 코드의 `[[stage]]`(세션 단계)와 이 페이지의 stage(작업 단위)가 같은 단어입니다. 이름을 정리해야 합니다(skeleton의 요청).

## 파일
- [decisions.md](decisions.md) · [interface.md](interface.md) · [proposals/](proposals/)
