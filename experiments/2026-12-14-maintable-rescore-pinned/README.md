---
id: 2026-12-14-maintable-rescore-pinned
title: 표 단위 평가 비교 (commit 고정 후보 방식)
owner: jayg996
status: dropped
kind: rescore
question: 표 단위 평가를 더하면 환자 단위 채점에서 보이지 않던 실패가 보이나?
base_epoch: base-2026-11-30
uses: {skeleton: sk-1, workflow: wf-1, evaluation: [ev-1, "candidate/jayg996/evaluation/maintable@163903a65508"]}
axes: [evaluation]
metric: 정할 것 (혜원)
matrix: experiments/2026-12-14-maintable-rescore-pinned/matrix.toml
inputs: [2026-11-30-qwen38-baseline]
created: 2026-12-14
---

# 표 단위 평가 비교 (commit 고정 후보 방식)

> **비교용 카드입니다.** 실제 재채점은 한 번뿐이고, 방식 1 카드([2026-12-14-maintable-rescore](../2026-12-14-maintable-rescore/README.md))에 기록했습니다. 그래서 상태를 `dropped`로 두었습니다.
>
> 수정본 방식 2(commit 고정 후보)의 예시입니다. 같은 코드를 `candidate/` ref와 commit으로 가리킵니다. 비교 대상은 [trial/variant-choice.md](../../trial/variant-choice.md)에 있습니다.

## 질문과 이유
환자 단위 채점(`ev-1`)만으로는 에이전트가 변수와 값을 얼마나 맞게 만들었는지 알 수 없습니다. 표 단위 평가(PR #16)를 같은 저장 run에 적용해, 무엇이 더 보이는지 확인합니다. GPU는 쓰지 않습니다.

## 설계
- 입력: [`2026-11-30-qwen38-baseline`](../2026-11-30-qwen38-baseline/README.md)의 저장 run, cell 9개, repeat 3회씩
- 바꾸는 것: 평가 버전 하나뿐입니다(아래 `uses.evaluation`). 뼈대와 workflow는 run 당시 버전 그대로입니다.
- 비교할 지표: 혜원이 정합니다(평가 페이지의 "다음").

## 결과 (문장으로만, 수치는 shared/results/에)

## 결론과 다음 단계
