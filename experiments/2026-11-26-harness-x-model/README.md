---
id: 2026-11-26-harness-x-model
title: 본 실험. harness 3개 × 로컬 모델 3개
owner: hyeonjun1882
status: planned
kind: run
question: 같은 workflow(vanilla)에서 harness와 로컬 모델에 따라 큐레이션 결과와 실패 양상이 어떻게 달라지나?
base_epoch: base-2026-12-13
uses: {skeleton: sk-2, workflow: wf-1, evaluation: ev-1}
axes: [harness, model]
metric: 환자 선택(M2) sensitivity · specificity · F1, 실패 신호, 사용량
matrix: experiments/harness_x_model.toml
aliases: [harness_x_model]
inputs: []
created: 2026-11-26
---

# 본 실험. harness 3개 × 로컬 모델 3개

> 파일은 옮기지 않았습니다. 카드가 기존 `experiments/harness_x_model.toml`을 가리킵니다.

## 질문과 이유
논문의 주 비교입니다. 에이전트가 받는 것(workflow `vanilla`)은 고정하고, 그걸 돌리는 harness와 모델만 바꿉니다.

## 설계
- cell 9개입니다. 0, 3, 6은 Qwen3.8, 1, 4, 7은 Gemma 4, 2, 5, 8은 GLM-5.2입니다. GLM-5.2 cell은 8 × H200이 필요합니다.
- cell마다 repeat 3회를 차례로 실행합니다. episode당 6시간입니다.
- 설정은 `base-2026-12-13` 그대로입니다.

## 제출 전 남은 것
- Gemma 4는 smoke run을 1회만 했습니다(1 repeat). GLM-5.2는 현재 설정으로 돌린 적이 없습니다. 두 모델 모두 smoke run을 먼저 돌립니다.
- 첫 실험 결과에 비추어 repeat 3회가 충분한지 정합니다.

## 결과

## 결론과 다음 단계
