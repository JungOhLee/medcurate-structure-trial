---
id: 2026-11-30-qwen38-baseline
title: Qwen3.8 첫 실험 (harness별 기본 설정, 한 번에 설정 하나)
owner: hyeonjun1882
status: concluded
kind: run
question: Qwen3.8-27B에서 harness마다 vanilla 기본 설정의 결과는 어떻고, 데이터 설명과 subagents를 바꾸면 달라지나?
base_epoch: base-2026-11-30
uses: {skeleton: sk-1, workflow: wf-1, evaluation: ev-1}
axes: [harness, harness.description, harness.subagents]
metric: 환자 선택(M2) sensitivity · specificity · F1, 사용량(GPU 시간, token)
matrix: experiments/qwen38_round1.toml
aliases: [qwen38_round1]
inputs: []
created: 2026-11-30
---

# Qwen3.8 첫 실험 (harness별 기본 설정, 한 번에 설정 하나)

> 예전 이름은 "round 1"(`experiments/qwen38_round1.toml`)입니다. 파일은 옮기지 않았습니다. 옮기면 테스트(`tests/test_workflow.py`)와 문서 여러 곳의 경로가 깨지기 때문에, 카드가 기존 파일을 가리키게 했습니다.

## 질문과 이유
중간 산출물을 요구할지 정하기 전에, 가장 단순한 workflow(`vanilla`)로 harness 3개가 어떤 결과를 내는지 봅니다. 데이터 설명을 주거나 subagents를 끄는 것처럼 설정 하나만 바꿨을 때 결과가 달라지는지도 봅니다.

## 설계
cell은 9개(harness 3개 × 설정 3가지)이고, cell마다 repeat 3회입니다.

| cell | harness | 바꾼 설정 |
|---|---|---|
| 0–2 | claude_code, codex, opencode | 없음 (기본) |
| 3–5 | claude_code, codex, opencode | 데이터 설명 `DB_schema` |
| 6–8 | claude_code, codex, opencode | subagents 끔 |

고정한 것은 그때의 기본 설정(`base-2026-11-30`)입니다. 지금과 다른 점이 세 가지 있습니다.
- repeat 3회를 한 server에서 동시에 실행했습니다.
- 호출당 출력이 16k였습니다.
- sampling은 server 기본값을 썼습니다.

지금 다시 돌리면 `base-2026-12-13` 설정이 적용됩니다.

## 실행
2026-11-30에 Slurm job 9개로 실행해 9개 모두 끝났습니다. cell별 진행은 STATUS에 나옵니다.

## 결과 (문장으로만. 수치는 `shared/results/`에)
> trial 메모: 아래는 Claude가 `summary.md` 수준의 집계를 읽고 정리한 것입니다. 담당자 확인 전입니다.
- 거의 모든 출력 표가 "환자를 전부 남기는" 단순 기준보다 낫지 않았습니다. 대부분 환자를 거의 다 남겼고, 제외해야 할 환자를 잘 걸러내지 못했습니다.
- 27회 실행 모두에서 subagent는 한 번도 호출되지 않았습니다.
- 같은 cell 안에서도 repeat마다 편차가 컸습니다. repeat 3회로는 설정 사이의 차이를 말하기 어렵습니다.

## 결론과 다음 단계
- 본 실험 [`harness-x-model`](../2026-11-26-harness-x-model/README.md)은 현재 설정(`base-2026-12-13`)으로 돌립니다.
- repeat 수를 늘릴지는 PI와 정합니다.
- gold 판정이 애매한 환자 몇 명은 임상의 확인이 필요합니다. 환자 번호는 이 저장소에 적지 않습니다.
