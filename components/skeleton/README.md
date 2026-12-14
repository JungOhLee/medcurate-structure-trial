---
id: skeleton
title: 실험 뼈대 (skeleton)
order: 1
decides: baseline 설정, 실험 축과 우선순위, 에피소드 실행 방식(harness · sandbox · serving), 실행 기록
owner: hyeonjun1882
status: active
version: sk-2
paths:
  - src/medcurate/harness/
  - src/medcurate/sandbox/
  - src/medcurate/runner.py
  - src/medcurate/workflow.py
  - src/medcurate/experiment.py
  - src/medcurate/contract.py
  - src/medcurate/llm_proxy.py
  - src/medcurate/responses_bridge.py
  - src/medcurate/trace.py
  - src/medcurate/events.py
  - src/medcurate/usage.py
  - src/medcurate/config.py
  - src/medcurate/cli.py
  - src/medcurate/csvio.py
  - src/medcurate/__init__.py
  - src/medcurate/__main__.py
  - configs/harness/
  - configs/model/
  - serving/
  - slurm/
  - bin/
  - data/
  - local/
  - environment.yml
  - environment.lock.txt
  - pyproject.toml
  - experiments/*.toml
  - experiments/*.env
  - docs/unified_design.html
  - docs/experiment_design_v1.html
  - docs/design.md
  - docs/usage.md
  - tests/conftest.py
  - tests/mock_anthropic.py
  - tests/fixtures/
  - tests/test_bridge.py
  - tests/test_contract.py
  - tests/test_runner.py
  - tests/test_sandbox_e2e.py
  - tests/test_workflow.py
provides: ["실행 기록: run 폴더의 run_config.json · summary.json · manifest.json", "출력 계약 검사", "trace 이벤트와 실패 신호"]
consumes: ["workflow >= wf-1: stage 정의와 에이전트가 받는 문서", "evaluation >= ev-1: 채점 명령"]
last_reviewed: 2026-12-14
---

# 실험 뼈대 (skeleton)

> 담당 **현준** · 버전 `sk-2` · 기준 설정 [`base-2026-12-13`](../../epochs.toml) · **2026-12-14 기준**
>
> Claude가 현준 폴더의 작업 기록(설계 문서 v1, 작업 노트, 실험 파일, PR #10~#15)으로 정리한 초안입니다. **현준 확인 전**입니다.
> - PI는 이 작업을 현준의 것으로 봅니다.
> - 다만 공용 계정이라, 결정 하나하나를 누가 내렸는지는 git에도 원문에도 적혀 있지 않습니다.
>
> 상태 표시:
> - **확정**: [decisions.md](decisions.md)에 기록된 결정. 지금 기록은 옮겨 적은 것이라 담당자 확인이 필요합니다.
> - **적용 중**: 코드나 실험에서 쓰지만 결정 기록이 없는 것
> - **제안**: 초안
> - **미정**: 정한 적 없는 것
> - **보류**: 미뤄 둔 것
> - **폐기**: 다른 결정으로 대체된 것
>
> `[sk-D6](../skeleton/decisions.md)` 같은 id는 결정 기록의 줄을 가리킵니다.

## 한눈에
- **지금 기준**은 `base-2026-12-13`입니다.
  - workflow `vanilla`, 채점은 환자만
  - context 256k, thinking 최고 단계, subagents 켬
  - 호출당 출력 32k, temperature 0, cell당 3회를 차례로
- **통합 코드에서 3회 반복으로 끝난 실험은 Round 1 하나뿐입니다**([qwen38-baseline](../../experiments/2026-11-30-qwen38-baseline/README.md)).
  - Round 1은 이전 설정으로 돌았습니다. 그래서 **지금 기준으로 끝난 실험은 아직 없고, temperature 0으로 끝난 실행도 없습니다.**
- **진행 중**: R2 [gradual](../../experiments/2026-12-13-gradual/README.md) 6 cell이 Slurm에서 대기 중입니다. Slurm 추정으로는 12-14 오후~12-15 새벽에 시작합니다. 그다음은 [temperature](../../experiments/2026-12-13-temperature/README.md) 18 cell입니다.
- **아직 안 한 것**: 주 실험(harness 3 × 모델 3 = 9 cell × 3회)은 한 번도 돌리지 않았습니다. ablation 축 4개(context, 작업노트, thinking, 예산)는 시작 전입니다.
- **막힌 곳**:
  - 기준 cell(reference cell)이 정해지지 않음 (현준)
  - ablation 설정이 로컬 모델에서 실제로 적용되는지 확인 (현준)
  - gold 기준 작성과 작업 구조 논의 (PI)

## 1. Baseline 정의

baseline은 이런 조건입니다:
- 에이전트가 연구자의 요청을 그대로 받아, 한 세션에서 최종 표 하나를 만듭니다.
- 설정은 "가장 잘 하는 세팅을 베이스로" 잡습니다 [sk-D6](../skeleton/decisions.md).
- 실험에서는 이 조건에서 한 번에 한 가지만 바꿉니다.

| 항목 | 지금 (`base-2026-12-13`) | Round 1 때 (`base-2026-11-30`) | 상태 | 근거 |
|---|---|---|---|---|
| 작업 구조 | `vanilla`: 한 세션에 요청 원문을 그대로 주고, 순서와 방법은 에이전트가 정함 | 같음 | 확정 | [wf-D6](../workflow/decisions.md) (정의는 workflow 담당) |
| 에이전트가 받는 것 | 요청 원문과 지시 파일 12줄(환경 안내, 출력 한 문장). 단계 순서, 주의할 점, 검증 방법, gold는 주지 않음 | 같음 | 확정 | [wf-D7](../workflow/decisions.md) |
| 데이터 설명 · 작업노트 | 둘 다 끔 | 같음. 단 cell 3~5는 `DB_schema`를 줌 | 확정 | [wf-D7](../workflow/decisions.md) |
| 받는 출력 | `curated_data.csv` 하나 | 같음 | 확정 | [wf-D6](../workflow/decisions.md) |
| harness | Claude Code 2.1.296, Codex 0.162.1(로컬 설치로 고정), OpenCode 1.19.5 | 같음 | 확정 | [sk-D3](../skeleton/decisions.md), [sk-D14](../skeleton/decisions.md) |
| 모델 · serving | Qwen3.8-27B, Gemma 4 31B, GLM-5.2를 vLLM 0.33.0 환경 하나로. Qwen과 Gemma는 H100 2장, GLM은 H200 8장 | Qwen3.8만 돌림 | 확정 | [sk-D4](../skeleton/decisions.md) |
| context | 모든 모델과 harness에 256k. compaction은 harness 기본값 | 같음 | 확정 | [sk-D6](../skeleton/decisions.md) |
| thinking | 켬. 모델별 최고 단계 | 같음 | 확정 | [sk-D6](../skeleton/decisions.md) |
| subagents | 세 harness 모두 켬 | 같음. 단 cell 6~8은 끔 | 확정. 축으로 남길지는 미정 | [sk-D6](../skeleton/decisions.md) |
| 호출당 출력 상한 | 32k | **16k** | 확정 | [sk-D8](../skeleton/decisions.md) |
| sampling | 모든 요청에 temperature 0 | **보내지 않음**(모델 서버 기본값) | 확정. **이 설정으로 끝난 실행은 아직 없음.** temperature 실험 뒤 다시 봄 | [sk-D9](../skeleton/decisions.md) |
| 반복 | cell당 3회, 같은 서버에서 차례로. repeat별 GPU 사용량 기록 | **3회 동시** | 확정 | [sk-D10](../skeleton/decisions.md) |
| 예산 | episode 6시간, Claude Code 1000 turn. job 20시간 | episode는 같음, job 8시간 | 확정 | [sk-D2](../skeleton/decisions.md), [sk-D10](../skeleton/decisions.md) |
| 채점 | 최종 표의 환자만 봄: confusion matrix, sensitivity, specificity, F1, 모두 포함 기준선 | 같음 | 확정 (정의는 evaluation 담당) | [ev-D4](../evaluation/decisions.md) |

R2(gradual)는 sampling만 Round 1처럼 서버 기본값으로 돌립니다 [sk-D13](../skeleton/decisions.md). 출력 상한과 반복 방식은 지금 기준을 따릅니다. 그래서 R2는 Round 1과도, 지금 기준과도 조건이 완전히 같지 않습니다.

**실행 방식** (모든 cell 공통, 적용 중)
- **cell 하나는 Slurm job 하나입니다.** job 안에서 차례로 합니다:
  1. vLLM 띄우기
  2. episode 실행
  3. 출력 검사
  4. 채점
  5. 실패 신호와 사용량 집계
  6. cell 요약
- **sandbox**:
  - bubblewrap을 쓰고 네트워크가 없습니다.
  - 원본은 `/data/raw`에 읽기 전용으로 둡니다.
  - gold는 마운트하지 않습니다. 마운트 안에 있으면 실행을 거부합니다.
- **모델로 가는 길은 relay 하나**입니다. Claude Code는 proxy, Codex는 Responses bridge, OpenCode는 passthrough를 거칩니다.
- **모든 harness에서 끄는 것**: 웹 도구, 권한 확인, 자동 업데이트, telemetry, 세션 사이 메모리
- **노드**: 제출할 때 `alphagpu16`, `alphagpu01`을 뺍니다.

## 2. 실험 축과 진행

규칙 [sk-D5](../skeleton/decisions.md):
- 우선순위가 높은 축부터 돌립니다.
- 1·2위는 주 실험이고, 3위부터는 기준 cell에서 한 축씩 바꿉니다.
- 모든 조합을 돌리지는 않습니다.

| 순위 | 축 (설정 키) | 비교할 값 | 기준값 | 진행 | 어디까지 했나 | 다음 · 막힌 곳 |
|---|---|---|---|---|---|---|
| 1 | Harness (`harness`) | Claude Code / Codex / OpenCode | 셋 다 | **일부** | Qwen3.8에서만 3회씩(Round 1, 이전 설정). Gemma 4는 smoke 1회. GLM-5.2는 옛 `single` workflow smoke 1회뿐 | 9 cell 주 실험은 돌린 적 없음. temperature 실험이 이 9 cell을 포함함 (현준) |
| 2 | 모델 (`model`) | Qwen3.8 / Gemma 4 / GLM-5.2 | 셋 다 | **일부** | Qwen3.8 27회. Gemma 4는 smoke 3회. GLM-5.2는 256k serving만 확인했고 `vanilla` 실행은 없음 | 위와 같음 |
| 3 | Context · compaction (`harness.context_window`, compaction 설정) | 128k / compaction 끔 | 256k, 켬 | 시작 전 | 실험 파일에 주석으로만 있음. compaction 끔은 파일에 없음. Round 1에서 Claude Code는 256k를 알려 줘도 그보다 훨씬 일찍 compaction함 | 설정이 로컬 모델에서 실제로 적용되는지 먼저 확인 (현준) |
| 4 | 작업노트 (`harness.work_notes`) | 끔 / 켬 | 끔 | 시작 전 (구현은 됨) | `ablation_qwen38.toml`에서 주석이 풀린 축은 이것 하나뿐이라, 파일대로면 다음 차례 | harness 자체 메모리가 세션 안에서 작동하는지 먼저 확인 (현준) |
| 5 | Thinking (`model.thinking`) | 켬 / 끔 | 켬 | 시작 전 | 주석만 있음 | 기준 cell이 정해지면 (현준) |
| 6 | Subagents (`harness.subagents`) | 켬 / 끔 | 켬 | **일부** | Round 1에서 Qwen3.8 × harness 3개로 돌림. 켜 둬도 한 번도 호출되지 않아, 끈 조건과는 도구 목록만 다름 | 축으로 남길지 미정 (현준) |
| 7 | 예산 (`harness.timeout_s`, `max_turns`) | 시간(2시간) / turn | 6시간, 1000 turn | 시작 전 | 주석만 있음 | 기준 cell이 정해지면 (현준) |
| 번호 없음 | 데이터 설명 (`harness.description`) | 없음 / `DB_schema` | 없음 | **일부** | Round 1에서 Qwen3.8 × harness 3개로 돌림 | 축인지 고정값인지 문서마다 다름 (미정, 현준) |
| 12-13 추가 | Sampling (`model.sampling`) | temperature 0 / 모델 권장값 | 0 | 계획, 미제출 | 실험 파일만 병합됨(PR #15). temperature 0으로 처음 낸 R2 제출은 대기 중에 취소함 | R2 다음에 제출 [sk-D13](../skeleton/decisions.md) (현준) |
| 설정 축 아님 | workflow (R2) | `vanilla` / `gradual` / `gradual_files` | `vanilla` | **실행 중 (Slurm 대기)** | Qwen3.8 × harness 3개, 6 cell | 끝나면 Round 1의 기본 조건 cell 0~2와 비교. 정의는 workflow 담당 |
| 폐기 (11-30) | 호출당 출력 상한 | 11-27 설계에서는 축이었음 | 고정값 | 폐기 | 축에서 빼고 고정 설정으로 둠(16k, 지금은 32k) | [sk-D5](../skeleton/decisions.md), [sk-D8](../skeleton/decisions.md) |
| 보류 | A/B 분할, meta-prompter | | 안 씀 | 보류 | 실험 파일 없음 | 작업 구조 논의 (PI) [wf-D5](../workflow/decisions.md) |

**기준 cell이 정해지지 않았습니다.**
- 설계 문서에는 "기준 cell(예: Claude Code × Qwen3.8, 결과를 보고 1~2개)에서 한 축씩"이라고 되어 있습니다.
- 실제 실험 파일은 Qwen3.8 × harness 3개에서 설정을 바꿉니다.
- 어느 쪽으로 할지 결정 기록이 없습니다.

### 돌린 실험과 돌릴 실험

| 실험 | 언제 | 무엇 | 설정 | 지금 기준과 같나 |
|---|---|---|---|---|
| [2026-11-30-qwen38-baseline](../../experiments/2026-11-30-qwen38-baseline/README.md) (Round 1) | 11-30~12-01, **완료** | Qwen3.8 × harness 3 × {기본, `DB_schema`, subagents 끔}, 9 cell × 3회, 39 GPU-h | `base-2026-11-30` | 아니오: 16k, 동시 실행, 서버 기본 sampling |
| smoke (카드 없음, `experiments/smoke.toml`) | 11-30, **점검용** | 1회씩, 1시간 제한:<br>• 9 cell(옛 `single`)<br>• Qwen `vanilla` 3개: 44분에 취소하고 손으로 마무리. 지시에 `DB_schema`가 남아 있었음<br>• Gemma 4 `vanilla` 3개: commit 안 된 코드로 돌림 | 1시간 제한 | 아니오. 결과 폴더는 Gemma 3개만 남음 |
| [2026-12-13-gradual](../../experiments/2026-12-13-gradual/README.md) (R2) | 12-13 제출, **대기 중** | Qwen3.8 × harness 3 × {`gradual`, `gradual_files`}, 6 cell × 3회 | `base-2026-12-13`, sampling만 서버 기본값 | 거의 같음 (sampling만 다름) |
| [2026-12-13-temperature](../../experiments/2026-12-13-temperature/README.md) | 미제출 | harness 3 × 모델 3 × {temperature 0, 모델 권장값}, 18 cell × 3회. 약 150~200 GPU-h로 추정 | `base-2026-12-13` | 같음 |
| [2026-11-26-harness-x-model](../../experiments/2026-11-26-harness-x-model/README.md) (주 실험) | 돌린 적 없음 | 9 cell × 3회 | `base-2026-12-13` | 같음. 지금은 temperature 실험의 앞쪽 절반(cell 0~8)이 이 역할을 함 |
| 이전 단일 harness 실험 | 11-08~13, 기록용 | Claude Code × Qwen3.8, mode curate / select / extract | `legacy-baseline-v1` | 아니오 ([experiments/README.md](../../experiments/README.md)) |

**지금까지 알게 된 것** (문장으로만, 수치 없이)
- **Round 1**:
  - 세 조건 모두 환자 선택이 "모두 포함" 기준선을 겨우 넘거나 넘지 못했습니다. harness 사이 차이도 작았습니다.
  - trace를 보면, 에이전트가 제외 flag를 계산해 놓고 실제로 환자를 빼지 않은 경우가 많았습니다.
  - 수술 전 영상이나 비국소 림프절로 확인되는 전이는 거의 잡지 못했습니다.
- **subagents**: 켜 두어도 호출하지 않았습니다.
- **반복 수**: repeat가 적어 harness나 설정의 순위를 매기기 어렵습니다. Round 1 카드와 종권의 재채점이 같은 결론입니다.
- **측정의 빈틈** (Round 1에서 발견):
  - Claude Code의 stream-json에는 stop_reason이 없어, 출력 상한에서 잘려도 보이지 않습니다.
  - job이 중간에 죽으면 사용량 집계가 사라집니다.
  - Codex의 compaction을 오류로 셌던 문제는 12-13에 고쳤습니다.
- **smoke**: 세 harness 모두 실행 경로(proxy, 사용량 집계, judge)가 정상이었습니다. Gemma 4는 스스로 일찍 끝냈고, Qwen3.8은 1시간 제한에 걸렸습니다.

## 3. 미정 · 충돌

| 질문 | 왜 정해야 하나 | 누가 |
|---|---|---|
| 기준 cell | 이게 정해져야 ablation 축 3~7을 시작할 수 있음 | 현준, PI 확인 |
| 데이터 설명은 축인가 고정값인가 | 설계 문서는 고정 설정으로, 작업 노트는 마지막 축으로 적음 | 현준 |
| subagents를 축으로 남길지 | 켜도 호출하지 않아 비교의 의미가 약함 | 현준 |
| temperature 0을 기준으로 유지할지 | 세 모델의 공식 평가는 모두 temperature 1.0 근처를 쓰고, 0이면 repeat가 거의 같아질 수 있음. temperature 실험 결과를 보고 정함 | 현준이 정하고, epoch 변경은 PI 승인 |
| 반복 수와 GPU 예산 | 3회로는 설정 사이 차이를 가리기 어려움. 주 실험, temperature, ablation 모두 GPU를 씀 | 현준, PI |
| 출력 계약 | 초안([proposals/contract.md](proposals/contract.md), PR #8)이 합의 전 | 현준 |
| 설계 문서의 논의 목록 | 다음이 열려 있음:<br>• 원본 trace를 Claude가 읽는 IRB 범위<br>• harness 사이 공정성(시스템 프롬프트와 도구가 다름)<br>• 조기 종료(premature stop) 처리<br>• vLLM 업그레이드 전후 Qwen3.8 결과의 비교 가능성 | PI, 현준 |
| 문서끼리 어긋난 곳 | • 설계 v1은 32k가 "12-01부터"라고 적었지만, 코드 반영은 12-13이고 Round 1은 16k로 돔<br>• v1의 그림과 예시는 아직 `single`<br>• unified_design의 "다음"이 낡음 | 현준 (문서 정리) |

## 4. 다른 컴포넌트와 걸친 것
- **workflow**:
  - 지금까지 workflow 결정(`vanilla`, `gradual`)은 현준 쪽 실험 뼈대 작업 안에서 내려졌습니다. 결정 기록은 workflow 쪽([wf-D5](../workflow/decisions.md)~[wf-D8](../workflow/decisions.md))으로 옮겼습니다.
  - 앞으로 정의는 종권이 맡고, 실행 구현은 여기서 맡습니다.
- **evaluation**:
  - 채점 코드(`src/medcurate/scoring/`)는 현준 쪽 작업에서 만들어졌습니다. 무엇을 어떻게 채점할지는 evaluation(혜원)이 정합니다.
  - Round 1 trace 분석이 두 곳에 있습니다: 현준의 노트와 혜원 폴더의 감사 문서

## 요청
Claude가 자료를 보고 적은 요청 초안입니다. 현준 확인 전입니다.
- → workflow: R2 `gradual`, `gradual_files` 설정과 단계 지시 템플릿이 현준 로컬 브랜치(`feat/gradual_workflow_output`)에만 있습니다. trunk에 올리면 workflow 경로라 종권의 검토가 필요합니다. 그 기준이 되는 다섯 단계 초안(wf-P1)을 정리해 PI 승인을 받아 주세요.
- → workflow: 코드의 `[[stage]]`(세션 하나)와 다섯 단계 초안의 "단계"가 같은 단어입니다. 어느 쪽 이름을 바꿀지 정해 주세요.
- → evaluation: `events.py` 실패 신호의 정의가 오류 코드와 다릅니다. 예를 들어 반복 명령을 여기서는 "전체에서 3회 이상"으로 세지만 `PRC-LOOP`는 "연속 3회"입니다. 코드 쪽 정의를 정해 주시면 신호를 그에 맞출 수 있습니다.
- → evaluation: Round 1 trace 분석(현준 노트)을 관찰 실패 목록에 합쳐 주세요. 노트에 환자 정보가 있어서 원문은 옮기지 않고 항목만 넘깁니다.

## 최근 결정 (자동)
<!-- ws:decisions -->
- 2026-12-13 [sk-D14] Codex 0.162.1을 전역 npm이 아닌 로컬 도구 설치로 고정함. 공용 계정에서 누가 전역으로 업그레이드하면 모든 Codex cell이 깨지기 때문 (README) · 유효
- 2026-12-13 [sk-D13] R2(gradual)는 Round 1의 기준 cell과 비교하려고 sampling만 Round 1처럼 서버 기본값으로 두고, 나머지는 `base-2026-12-13`을 따름. temperature 실험은 R2 다음으로 미룸 (commit 23d9efa, 현준 로컬 브랜치) · 유효: Slurm job 275663~275668 대기 중
- 2026-12-13 [sk-D12] 이름을 정함: "R2"는 단계별 산출물을 쓰게 하는 workflow 실험이고, temperature 실험은 번호 없는 별도 실험임. `harness_x_model`의 cell 0·3·6만 돌리려던 계획은 temperature 실험(18 cell)으로 바꿈 (PR #15 merge e7b0642) · 유효. temperature 실험은 [sk-D13]에 따라 미룸
<!-- /ws:decisions -->

## 이 컴포넌트를 쓰는 실험 (자동)
<!-- ws:used-by -->
| 실험 | 쓰는 버전 | 상태 |
|---|---|---|
| [2026-12-14-maintable-rescore-pinned](../../experiments/2026-12-14-maintable-rescore-pinned/README.md) | `sk-1` | dropped |
| [2026-12-14-maintable-rescore](../../experiments/2026-12-14-maintable-rescore/README.md) | `sk-1` | concluded |
| [2026-12-13-temperature](../../experiments/2026-12-13-temperature/README.md) | `sk-2` | planned |
| [2026-12-13-gradual](../../experiments/2026-12-13-gradual/README.md) | `sk-2` | active |
| [2026-11-30-qwen38-baseline](../../experiments/2026-11-30-qwen38-baseline/README.md) | `sk-1` | concluded |
| [2026-11-26-harness-x-model](../../experiments/2026-11-26-harness-x-model/README.md) | `sk-2` | planned |
<!-- /ws:used-by -->

## 변형본 (자동)
<!-- ws:variants -->
_없음_
<!-- /ws:variants -->

## 원문과 파일
- [docs/experiment_design_v1.html](../../docs/experiment_design_v1.html): baseline 정의, 축과 우선순위, 고정 설정, 측정 항목, 논의 목록 (11-30, 마지막 수정 12-13)
- [docs/baseline_workflow.html](../../docs/baseline_workflow.html): `vanilla` cell 하나를 처음부터 끝까지
- [docs/unified_design.html](../../docs/unified_design.html): 코드 설계
- [docs/usage.md](../../docs/usage.md): 설치와 실행
- 실험 파일: `experiments/*.toml`. 설정 값은 `configs/{harness,model}/*.toml`에 있습니다.
- 현준의 작업 노트(개인 파일, git 밖): 실행 기록과 할 일이 있습니다. 환자 정보가 섞여 있어 공유하지 않습니다. 팀용 요약은 이 페이지입니다.
- [decisions.md](decisions.md) · [interface.md](interface.md) · [proposals/](proposals/)
