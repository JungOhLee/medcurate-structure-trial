---
id: 2026-12-14-maintable-rescore
title: 표 단위 평가 비교 (등록 변형본 방식)
owner: jayg996
status: concluded
kind: rescore
question: 표 단위 평가를 더하면 환자 단위 채점에서 보이지 않던 실패가 보이나?
base_epoch: base-2026-11-30
uses: {skeleton: sk-1, workflow: wf-1, evaluation: [ev-1, "ev-1+jayg996-maintable.1"]}
axes: [evaluation]
metric: Table P/R/F1(열·행·셀), 환자 선택(ev-1)과 일치 여부
matrix: experiments/2026-12-14-maintable-rescore/matrix.toml
inputs: [2026-11-30-qwen38-baseline, smoke, legacy-baseline-v1]
created: 2026-12-14
---

# 표 단위 평가 비교 (등록 변형본 방식)

> 수정본 방식 1(등록 변형본)의 예시입니다. 비교 대상은 [trial/variant-choice.md](../../trial/variant-choice.md)에 있습니다.

> **실제로 한 일입니다.**
> - 종권이 12-13~14에 개인 폴더 `experiments/003_table_evaluation`에서 이 재채점을 했습니다.
> - 이 카드는 그 실행을 이 구조에서 기록하면 어떻게 보이는지 보여 줍니다.
> - 결과는 종권의 보고서를 보고 Claude가 문장으로만 옮겼고, **종권 확인 전**입니다.

## 질문과 이유
환자 단위 채점(`ev-1`)만으로는 에이전트가 변수와 값을 얼마나 맞게 만들었는지 알 수 없습니다. 그래서 최종 표 평가(다섯 단계 문서 4장 설계, PR #16 구현)를 저장된 run에 적용해, 무엇이 더 보이는지 확인합니다. GPU는 쓰지 않습니다.

## 설계
- **입력**: 저장된 trunk run 42개
  - [`2026-11-30-qwen38-baseline`](../2026-11-30-qwen38-baseline/README.md) 27개
  - Gemma 4 smoke 3개 (`experiments/smoke.toml`, 1시간 제한, commit 안 된 코드로 돌림)
  - 이전 Claude Code × Qwen3.8 실험 12개 (`legacy-baseline-v1`)
  - GLM-5.2는 실행한 것이 없어서 빠졌습니다.
  - 입력 run의 기준 설정이 이렇게 섞여 있습니다. 위 `base_epoch`는 가장 많은 Round 1 쪽을 적은 것입니다.
- **바꾸는 것**: 평가 버전 하나뿐입니다(`uses.evaluation`). 뼈대와 workflow는 run 당시 버전 그대로입니다.
- **열 대응**: Claude Code 2.1.296과 로컬 Qwen3.8-27B를 temperature 0으로 씁니다. 대응 결과는 저장해 두어 다시 재생할 수 있습니다.

## 결과 (문장으로만)
- Table F1은 모든 harness × 모델 cell에서 낮았습니다.
- 점수를 가장 많이 잃은 곳은 열입니다. 에이전트가 gold보다 훨씬 많은 열을 만들어 Table precision이 떨어졌습니다.
- 환자 선택은 "모두 포함" 기준선과 비슷하거나 그보다 낮았습니다. 제외해야 할 환자를 거의 빼지 못했습니다.
- repeat 수가 적어서 harness나 설정의 순위를 매길 수는 없습니다.
- 검증:
  - 열 순서를 뒤집어도 대응이 거의 바뀌지 않았습니다.
  - 저장한 대응으로 다시 돌리면 결과가 똑같았습니다.
  - 유효한 제출의 환자 판정은 모두 기존 `ev-1` 결과와 같았습니다.

## 결론과 다음 단계
- **한계**:
  - Qwen run에서는 평가 모델과 생성 모델이 같습니다. 설계는 "Agent와 다른 모델"을 요구합니다.
  - 사람의 독립 판정이 없어서 일치도(κ)가 없습니다.
- **다음**:
  - 혜원이 PR #16을 검토합니다.
  - 대표 지표를 정합니다(PI, [evaluation 페이지](../../components/evaluation/README.md) 5절).
  - 열 대응 모델을 따로 둘지 정합니다.
