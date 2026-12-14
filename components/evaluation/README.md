---
id: evaluation
title: 평가 · 오류 분류 (evaluation)
order: 3
decides: 채점 방법, 오류 분류 체계, 보고 방식(지표, 분모, 평균)
owner: mandiehyewon
status: active
version: ev-1
paths:
  - src/medcurate/scoring/
  - docs/scoring.md
  - tests/test_cohort.py
  - tests/test_judge.py
  - tests/test_report.py
  - tests/test_variables.py
provides: ["채점 명령과 결과 형식: summary.json의 scores", "오류 분류 코드"]
consumes: ["workflow >= wf-1: 채점 대상과 평가 가능 항목", "skeleton >= sk-1: 실행 기록, trace 이벤트"]
last_reviewed: 2026-12-14
---

# 평가 · 오류 분류 (evaluation)

## 무엇을 정하나
- 에피소드 결과를 어떻게 채점하나: 환자 선택(M2), 변수 선택(M1), 값(M3), 비용.
- 실패를 어떻게 세고 분류하나: 성공 기준, 범주, 심각도, stage별 내용 실패, context loss.
- 여러 에피소드를 어떻게 묶어 보고하나: 분모, 두 가지 평균, 비교 규칙. 보고 규칙 초안은 PI 담당입니다([docs/proposals/reporting.md](../../docs/proposals/reporting.md)).

## 지금 (2026-12-14 기준)
- **ev-1**: `vanilla`는 환자 단위로만 채점합니다.
  - 출력 표의 환자 ID를 gold cohort와 비교해 confusion matrix, sensitivity, specificity, F1을 냅니다.
  - 변수·기준 채점(LLM judge)은 workflow가 정해질 때까지 쓰지 않습니다.
- 오류 분류 초안은 [proposals/failures.md](proposals/failures.md)에 있습니다(공통 규칙 PR #8, 합의 전).
  - 성공 기준
  - 5개 범주(config, process, …), 2개 심각도
  - stage별 내용 실패, context loss, trajectory 검토 prompt
- 표 단위 평가(종권, PR #16)는 변형본으로 시험 중입니다. 아래 "변형본"과 [trial/variant-choice.md](../../trial/variant-choice.md)를 보세요.

## 다음
- 오류 분류 초안을 합의한 뒤, 분류 코드를 넣은 버전을 `ev-2` 후보로 둡니다.
- 표 단위 평가를 채택할지 정합니다. 같은 저장 run에 `ev-1`과 변형본을 나란히 재채점한 결과를 보고 판단합니다.
- (sim) 종권의 재채점 카드(`maintable-rescore`)에서 비교할 지표를 정해 카드에 적습니다.

## 요청
- → skeleton: `events.py` 실패 신호의 id를 오류 분류 코드와 맞춰 주세요. 신호 이름이 바뀌면 이미 채점한 run을 재채점해야 합니다.
- → workflow: 평가 가능 항목 목록([workflow/interface.md](../workflow/interface.md))을 확정해 주세요. 그 표가 `ev-2` 채점 범위입니다.

## 최근 결정
<!-- ws:decisions -->
- 2026-11-30 ev-1: vanilla는 최종 표의 환자만 채점. confusion matrix, sensitivity, specificity, F1. 변수·기준 채점 없음 (commit 4bdfae6)
- 2026-11-30 셀 요약에 gold 환자 기준 cohort confusion matrix 표시 (merge bc3361f)
<!-- /ws:decisions -->

## 이 컴포넌트를 쓰는 실험
<!-- ws:used-by -->
| 실험 | 쓰는 버전 | 상태 |
|---|---|---|
| [2026-12-14-maintable-rescore-pinned](../../experiments/2026-12-14-maintable-rescore-pinned/README.md) | `ev-1`, `candidate/jayg996/evaluation/maintable@163903a65508` | planned |
| [2026-12-14-maintable-rescore](../../experiments/2026-12-14-maintable-rescore/README.md) | `ev-1`, `ev-1+jayg996-maintable.1` | planned |
| [2026-11-30-qwen38-baseline](../../experiments/2026-11-30-qwen38-baseline/README.md) | `ev-1` | concluded |
| [2026-11-26-harness-x-model](../../experiments/2026-11-26-harness-x-model/README.md) | `ev-1` | planned |
<!-- /ws:used-by -->

## 변형본
<!-- ws:variants -->
| 변형본 | 작성자 | 상태 | 왜 |
|---|---|---|---|
| `ev-1+jayg996-maintable.1` | 종권 | trial | 표 단위 평가 추가: 에이전트 열을 gold 변수에 맞추고 값까지 채점 (PR #16) |
<!-- /ws:variants -->

## 열린 질문
- (sim) 표 단위 평가를 채택하면 M1(변수 선택)을 judge 없이 셀 수 있나요? 변형본의 열 맞춤 결과를 M1 근사로 써도 되는지 PI와 정합니다.
- 판정하지 않은 환자는 어떻게 셀까요? 보고 초안의 (PI) 항목은 양쪽 recall에서 빼자고 하는데, 지금 채점기는 `cohort` mode에서 이를 제외로 셉니다.
- M3(값)를 성공 기준에 넣을지, 넣는다면 허용 오차를 어떻게 둘지 정해야 합니다(보고 초안의 열린 질문 1).

## 파일
- [decisions.md](decisions.md) · [interface.md](interface.md) · [variants.toml](variants.toml) · [proposals/](proposals/)
