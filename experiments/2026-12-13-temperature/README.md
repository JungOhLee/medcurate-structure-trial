---
id: 2026-12-13-temperature
title: temperature 0 대 모델 권장 sampling
owner: hyeonjun1882
status: planned
kind: run
question: 기준 설정의 temperature 0과 모델별 권장 sampling 가운데 무엇을 쓸까? temperature 0이면 repeat가 거의 같아지나?
base_epoch: base-2026-12-13
uses: {skeleton: sk-2, workflow: wf-1, evaluation: ev-1}
axes: [harness, model, model.sampling]
metric: 환자 선택(ev-1), repeat 사이 차이, 사용량(GPU 시간, token)
matrix: experiments/temperature.toml
aliases: [temperature]
inputs: []
created: 2026-12-13
---

# temperature 0 대 모델 권장 sampling

> trial 메모: `experiments/temperature.toml`(PR #15)과 현준의 작업 노트를 보고 Claude가 쓴 카드입니다. **현준 확인 전**입니다. 번호를 붙이지 않는 실험입니다([sk-D12](../../components/skeleton/decisions.md)).

## 지금 상태 (2026-12-14)
- 실험 파일은 병합됐고 아직 제출하지 않았습니다.
- R2([gradual](../2026-12-13-gradual/README.md))가 끝난 뒤 제출합니다([sk-D13](../../components/skeleton/decisions.md)).

## 질문과 이유
- `base-2026-12-13`은 모든 요청에 temperature 0을 씁니다([sk-D9](../../components/skeleton/decisions.md)).
- 그런데 세 모델의 공식 평가는 모두 temperature 1.0 근처의 권장 sampling을 씁니다.
- 0이면 repeat가 거의 같아져서 3회 반복의 의미가 약해질 수 있습니다.

## 설계
- **cell 0~8**: temperature 0. 각 harness × 각 모델이고, 이 절반이 지금 기준의 주 실험(harness × model)이 됩니다.
- **cell 9~17**: 서버 기본값, 즉 각 모델의 권장 sampling입니다.
- **나머지 설정**: `base-2026-12-13`을 따릅니다. GLM-5.2 cell(2, 5, 8, 11, 14, 17)은 H200 8장을 씁니다.
- **규모**: 18 cell × 3회, 약 150~200 GPU-h로 추정합니다.
- **제출 직후 30분 점검** (현준 노트):
  - proxy log에 200 응답만 있는지
  - sampling이 맞게 기록됐는지
  - `parallel` 1인지
  - `max_output_tokens` 32768인지

## 결과 (문장으로만)

## 결론과 다음 단계
