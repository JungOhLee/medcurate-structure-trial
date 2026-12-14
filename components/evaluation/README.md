---
id: evaluation
title: 평가 · 오류 분류 (evaluation)
order: 3
decides: 무엇을 어떻게 채점하나(대표 지표 포함), 실패를 어떻게 분류하고 어느 단계에 귀속하나, 결과를 어떻게 보고하나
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

> 담당 **혜원** · 버전 `ev-1` · **2026-12-14 기준**
>
> Claude가 정리한 초안입니다. **혜원 확인 전**입니다. 자료는 다음과 같습니다:
> - 혜원의 commit: 규칙 초안 PR #8, `failures.md`
> - 혜원 폴더의 감사 문서 두 개(11-28, 12-07). 작성자는 적혀 있지 않습니다. 첫 문서에는 "혜원을 위해 준비함"이라고 되어 있습니다.
> - trunk 채점 코드, `exp/reliability`의 plan of record
> - 종권의 PR #16과 003 재채점
>
> 상태 표시는 [실험 뼈대 페이지](../skeleton/README.md)와 같습니다:
> - **확정**: [decisions.md](decisions.md)에 기록된 결정. 지금 기록은 옮겨 적은 것이라 담당자 확인이 필요합니다.
> - **적용 중**: 쓰고 있지만 결정 기록이 없는 것
> - **제안**: [proposals/README.md](proposals/README.md)의 초안
> - **미정** / **보류**

## 한눈에
- **지금 실제로 도는 채점은 하나입니다** (확정 11-30 [ev-D4](../evaluation/decisions.md), R2에도 같음 [ev-D6](../evaluation/decisions.md)).
  - 최종 표의 환자 ID를 gold 표와 비교합니다.
  - 변수와 값은 채점하지 않습니다.
- **대표 지표가 정해지지 않았습니다.**
  - 후보는 둘입니다: 성공 기준 S(PR #8 보고 규칙)와 Table F1(다섯 단계 문서의 평가 설계).
  - 두 문서 모두 환자 F1은 대표로 쓰지 않는다고 합니다. 지금 요약 표는 대표 지표 없이 sensitivity, specificity, F1을 보여 줍니다.
  - PI 결정이 필요합니다.
- **오류 분류 체계는 `exp/reliability` 브랜치에만 있습니다** (범주 5개, 심각도 2개 [ev-D1](../evaluation/decisions.md)). trunk 실험은 실패 신호의 개수만 남깁니다.
- **혜원의 작업은 오류 분류 문서와 실패 감사입니다** (11-30~12-07).
  - 실패를 어느 단계에 귀속할지 정하는 규칙과 새 코드 6개를 PR #8에 제안했습니다. PR #8은 리뷰 없이 열려 있습니다.
  - 혜원의 마지막 작업은 12-07입니다. 채점 코드는 쓰지 않았습니다.
- **최종 표 평가(열·행·셀)는 제안 단계지만 이미 돌렸습니다.**
  - 다섯 단계 문서(12-06)의 설계를 종권이 PR #16으로 구현했습니다.
  - 12-13~14에 저장된 run 42개를 재채점했습니다. PR #16은 아직 검토와 병합 전입니다.
- **막힌 곳**:
  - 대표 지표 (PI)
  - PR #16 검토 (혜원)
  - 채점 코드를 누가 맡을지 (PI)
  - 사람 라벨을 누가, 언제 붙일지 (혜원, PI)
  - 임상의 질문 12개 (PI → 임상의)

## 1. 지금 도는 채점 (`ev-1`)

| 항목 | 지금 | 상태 | 근거 |
|---|---|---|---|
| 채점 대상 (`vanilla`, `gradual`) | `curated_data.csv`의 환자 ID 집합. gold 표의 환자(포함·제외 모두)로 confusion matrix를 만듦. gold에 없는 ID도 거짓 포함(FP)으로 셈 | 확정 | [ev-D4](../evaluation/decisions.md), [ev-D6](../evaluation/decisions.md) |
| 요약 표의 지표 | confusion matrix, sensitivity, specificity, F1, 모두 포함 기준선. MCC와 balanced accuracy는 계산하지만 표에는 없음 | 확정 (표 구성은 적용 중) | [ev-D4](../evaluation/decisions.md), [ev-D5](../evaluation/decisions.md) |
| 환자 ID 열 | 계약의 ID 열 이름이 있으면 그 열을 씀. 없으면 gold ID가 가장 많이 들어 있는 열을 씀(값의 절반 이상이 gold ID여야 함). 그런 열이 없으면 0점 | 적용 중 (코드) | `scoring/cohort.py` |
| 같은 환자가 여러 행 | 감점하지 않음(서로 다른 ID만 셈) | 적용 중. **제안과 충돌** (5절) | `scoring/cohort.py` |
| 출력이 없거나 읽을 수 없는 episode | 모든 지표 0. run 요약은 평균 ± SD | 적용 중 | `docs/scoring.md` |
| 변수 (M1) | `vanilla`에서는 하지 않음. 다른 mode에서는 LLM judge가 함. judge 모델이 `qwen38_27b`로 고정돼 있어, Qwen cell에서는 에이전트와 같은 모델이 채점함 | 적용 중 | `experiment.py` |
| 값 (M3) | **gold 쪽 관례만 확정**(`exp/reliability`). 채점기는 없음 | 관례 확정, 채점기 미정 | [ev-D3](../evaluation/decisions.md) |
| 실패 신호 | `events.py`가 개수만 셈: timeout, 조기 종료, compaction, 반복 명령, 도구 오류, HTTP 오류, subagent 호출 | 적용 중. 코드는 skeleton에 있음 | [sk-D3](../skeleton/decisions.md) |

**지금 채점의 한계** (감사 문서, Round 1, 003 재채점이 같은 결론):
- 이 과제에서는 환자를 전부 남기기만 해도 F1이 높게 나옵니다.
- 그래서 환자 F1로는 조건 사이 차이가 보이지 않습니다.
- 거짓 포함(FP)과 거짓 제외(FN), specificity, MCC를 같이 봐야 합니다.

## 2. 오류 분류 체계

**범주와 코드** (확정 [ev-D1](../evaluation/decisions.md), `exp/reliability`에만 있음)

| 범주 | 무엇을 보나 | 코드 예 | critical인 것 | 감지 방법 |
|---|---|---|---|---|
| 설정 유발 (CFG) | 출력 잘림, 잘못된 도구 인자, context 초과, harness가 포기함 | `CFG-CUT`, `CFG-CTX`, `CFG-END` | `CFG-END` | log 규칙 (자동) |
| 과정 (PRC) | 예산 소진, 같은 명령 연속 반복, 도구 실패 연속 | `PRC-TIMEOUT-END`, `PRC-LOOP`, `PRC-ERRRUN` | 출력이 미완성인 채로 끝남 | log 규칙 (자동) |
| 상태 (STA) | compaction 뒤에 다시 탐색, 작업을 다시 함, 결정을 잃어버림, 출력끼리 불일치 | `STA-REEXPLORE`, `STA-REDO`, `STA-DECISION-LOST` | 없음 | log 규칙, 일부는 sandbox 안 LLM tagger |
| 내용 (CON) | 결과 변수 누락, 주어진 제외 기준 미적용, 누출, 값 오류, 과잉 제외 | `CON-OUTCOME`, `CON-CRITERIA`, `CON-LEAK`, `CON-VALUE` | `CON-OUTCOME`, `CON-CRITERIA`, `CON-LEAK` | gold 비교(채점기), tagger |
| 검증 (VER) | 출력 점검을 안 함, 출력이 미완성인데 정상 종료, 실패한 점검을 그대로 둠 | `VER-NOCHECK`, `VER-PREMATURE-END`, `VER-IGNORED` | `VER-PREMATURE-END` | log 규칙, tagger |

- **누출**의 정의는 "수술 후 약 3개월 이후의 결과나 수술 후 치료를 예측 변수로 쓴 것"입니다 [ev-D2](../evaluation/decisions.md). tagger가 사람 판정과 맞기 전까지는 논문에 보고하지 않습니다.
- **tagger와 M1 judge는 아직 사람 판정과 맞춰 본 적이 없습니다.**

**혜원 쪽 제안** (합의 전)

| id | 내용 | 어디에 | 상태 |
|---|---|---|---|
| [ev-P4](../evaluation/proposals/README.md) | **실패를 어느 단계에 귀속하나**:<br>• 기준이나 규칙이 틀리면 → 그것을 쓴 단계. 뒤 단계가 그대로 따랐어도 마찬가지<br>• 값을 잘못 읽으면 → 단계 3<br>• 규칙과 다르게 판정하면 → 단계 4<br>• 기준 문구가 허용하는 해석이면 → "단계 아님: 문구"<br>• 기록과 gold가 충돌하면 → 임상의 검토<br>episode 하나에 종료 코드는 하나만 붙임 | PR #8 `failures.md` | 제안 |
| [ev-P7](../evaluation/proposals/README.md) | 내용 실패의 귀속에 다섯 단계 초안([wf-P1](../workflow/proposals/README.md))의 단계 번호를 씀 | 같은 곳 (12-07) | 제안. 다섯 단계 승인에 달림 |
| [ev-P6](../evaluation/proposals/README.md) | 원인은 trajectory에서 단계를 짚을 수 있을 때만 "원인 확인"으로 적고, 아니면 "증상만"으로 적음. trajectory는 on-premise 모델만 읽음 | 같은 곳 | 제안. Round 1 감사에 적용함 |
| [ev-P5](../evaluation/proposals/README.md) | context 손실을 종류(map, decision, progress, task), 경계, 전달 방식, 결과로 나눔 | 같은 곳 (11-30 오류 분류 회의) | 제안 |
| [ev-P8](../evaluation/proposals/README.md) | 새 코드: `STA-PROGRESS-LOST`, `STA-TASK-LOST`, `CON-ABSENT-CLAIM`, `CON-CRIT-EXTRA`, `CON-CRIT-MISAPPLIED`(이 다섯은 `failures.md`), `CON-RECORD-TEXT`(Round 1 감사 문서에만 있음). "단계 파일 속 환자 식별자" 항목도 제안 | `failures.md`, Round 1 감사 | 제안. `taxonomy.py`에 들어가기 전이라 세지 않음 |

**관찰한 실패 19가지** (`docs/failures.md`, PR #8)
- 감사에서 본 실패마다 코드, 귀속 단계, 논문 묶음을 대응시켰습니다.
- 논문 묶음은 specification, interpretation, application, execution, information handling, unresolved입니다. 묶음 이름은 아직 정하지 않았습니다.

## 3. 보고 규칙과 최종 표 평가 (제안)

| id | 내용 | 쓴 사람 | 상태 |
|---|---|---|---|
| [ev-P1](../evaluation/proposals/README.md) | **성공 기준 S**: critical 실패가 없고, 제외 recall과 포함 recall이 모두 τ 이상인 episode를 "쓸 만함"으로 셈. 이것을 대표 지표로 함 | PI (11-27) | 제안 |
| [ev-P2](../evaluation/proposals/README.md) | **보고 규칙**:<br>• τ = 0.75로 하고 0.70, 0.80도 같이 표시<br>• 미완료를 0으로 넣은 평균이 대표, 완료분 평균도 같이 표시<br>• 판정하지 않은 환자는 두 recall 모두에서 틀린 것으로 셈<br>• 환자 F1은 대표로 쓰지 않음 | PI | 제안 |
| [ev-P3](../evaluation/proposals/README.md) | 사람 라벨과 일치도 κ ≥ 0.6을 넘은 계층(log 규칙, tagger, judge)만 조건 비교에 씀 | PI | 제안. 라벨이 아직 없음 |
| [ev-P9](../evaluation/proposals/README.md) | **최종 표 평가**:<br>• 열·행·셀로 봄. 셀 단위 Table F1이 대표, 행은 MCC가 주 지표<br>• 값은 표기를 통일한 뒤 정확히 일치해야 맞음<br>• LLM은 열 대응에만 씀<br>• 실행 실패는 0점 | 다섯 단계 문서 (12-06, 작성자 표기 없음) | 제안. 종권이 PR #16으로 구현함. trial에서 변형본 `ev-1+jayg996-maintable.1`로 등록한 것은 시연용 |

## 4. 계획과 진행

| 항목 | 누가 | 진행 | 다음 · 막힌 곳 |
|---|---|---|---|
| 시범 run 실패 감사 (11-28까지의 run) | 혜원 폴더 문서 (작성자 표기 없음) | **완료**. 다시 돌리지 않고 저장된 결과만 봄 | |
| Round 1 추가 감사 (12-07) | 같음 | **완료**. trajectory를 읽지 않아 모두 "증상만". 새로 본 실패 3가지: 기록 원문을 표에 그대로 옮김, 환자 한 명에 여러 행(계약 검사와 행 점수 모두 놓침), gold에 없는 재발 판정(원인 모름) | on-premise 모델로 읽을 목록 5개가 남음 |
| 규칙 문서 `failures.md`: 코드표, 관찰 실패 19가지 | 혜원 | 초안. PR #8은 리뷰 없이 열려 있음 | PR #8이 `exp/reliability`를 향해 있음. trunk로 옮길지 PI가 정함 |
| PR #8에서 혜원에게 맡긴 것: 논문용 묶음, 단계 열, 사람 라벨 담당과 시점 | 혜원 | PR #8의 열린 질문 칸은 지워졌고, 답은 기록에 없음 | 혜원 |
| 과정 실패에 단계 열 붙이기 ("단계별 과정 실패") | 혜원 | 일부. commit 전 | 혜원 |
| 새 코드를 `taxonomy.py`에 넣기 | 미정 (혜원은 코드를 쓰지 않음) | 시작 전 | 채점 코드 담당이 정해져야 함 |
| trajectory 검토 프롬프트 | 미정 | 써 두었지만 구현 안 함 | 어느 모델로 몇 개를 읽을지 미정 |
| tagger · judge와 사람 라벨의 일치도 (κ) | 혜원, PI | 시작 전. 모든 run에서 라벨 양식이 비어 있음 | 누가, 언제, 몇 명이 붙일지 |
| 최종 표 평가기 (PR #16) | 종권 | 구현했고, 저장된 run 42개에 적용함 | 혜원 검토. 열 대응 모델이 에이전트와 같은 모델인 문제. 열 대응을 사람이 표본으로 확인하는 것(κ)은 위 라벨 작업과 별개 |
| 단계별 보조 평가(기준, 기준 변수, 제외 사유) | 미정 | 시작 전 | 추가 GT를 만들지, 누가 만들지 (PI, 임상의) |
| 논문의 실패 사례 절 | 혜원 | 일부. 서론, 초록, 관련 연구는 아직 템플릿 | |

규칙 문서 일정: PR #8은 `reporting`, `data-roles`, 그리고 `failures`의 귀속 경계와 성공 기준을 "Phase 3 고정 전"까지 합의하자고 적었습니다. 그 고정은 아직 하지 않았습니다(고정 tag 없음).

**감사와 재채점에서 알게 된 것** (문장으로만):
- 기준을 자세히 써 주면 거짓 포함이 거짓 제외로 바뀝니다. MCC는 나아지지만 F1은 "모두 포함" 기준선을 넘지 못합니다.
- 기준을 주지 않으면 에이전트는:
  - 추출본 전체를 cohort로 남깁니다.
  - 수술 전 영상에서 전이를 찾지 않습니다.
  - 데이터가 있는지를 보고 기준을 지어냅니다.
- 값을 채울 때 근거가 없으면 "음성/0"으로 적습니다. 그래서 채운 비율은 높아 보이지만 값이 틀립니다.
- "오류"처럼 보이는 것 가운데 일부는 기록과 gold의 충돌로 보입니다. 임상의 검토가 필요합니다.
- 최종 표 평가(종권)에서는:
  - 점수를 가장 많이 잃은 곳이 gold에 없는 열을 많이 만든 것이었습니다.
  - 환자 선택은 "모두 포함" 기준선과 비슷하거나 그보다 못했습니다.

## 5. 미정 · 충돌 (결정 기록 없음)

| 쟁점 | 한쪽 | 다른 쪽 | 누가 |
|---|---|---|---|
| 대표 지표 | 성공 기준 S [ev-P1](../evaluation/proposals/README.md) | Table F1 [ev-P9](../evaluation/proposals/README.md). 지금 요약 표에는 대표 지표가 없음 | PI, 혜원 |
| 채점 코드 담당 | trunk 채점 코드는 현준 쪽 작업에서 만들어짐 | 새 평가기(PR #16)는 종권이 씀. 혜원은 규칙만 씀. 채점기가 둘이고 누가 맡는지 기록이 없음 | PI |
| 같은 환자가 여러 행 | trunk: 그대로 통과 | PR #8 `failures.md`: 입력 검사 실패, 모든 지표 0. 다섯 단계 문서는 그림에만 "중복 ID"가 있고 규칙 칸에는 없음 | 혜원 |
| 변수 recall의 분모 | trunk: 모든 gold 변수 | 보고 규칙: 찾을 값이 있는 변수만 | 혜원, PI |
| 평가 모델의 독립성 | trunk judge와 PR #16 기본값 모두 에이전트와 같은 Qwen | 다섯 단계 문서: "Agent와 다른 모델" | 혜원, 종권 |
| M3의 뜻 | plan of record: 맞게 고른 변수의 값 일치율 | 다섯 단계 문서: 셀 단위 Table P/R/F1 | 혜원 |
| M1의 뜻 | trunk: 여러 변수를 하나에 대응해도 되는 judge | 다섯 단계 문서: 최종 표 열의 일대일 P/R/F1 | 혜원 |
| 오류 분류 코드의 위치 | `exp/reliability`: 코드, log 규칙, tagger | trunk: 개수만 세는 신호 | PI |
| Round 1 분석이 두 군데 | 현준 노트의 trace 분석 | 혜원 폴더의 Round 1 감사 | 혜원이 하나로 합침 |

**임상의에게 물을 질문** (감사 문서의 Q1~Q12. 환자 목록은 저장소에 두지 않음). 예를 들면:
- 고식적 수술을 cohort에 넣을지
- "수술 전 MRI"의 기간과 검사 종류
- 이중 원발암으로 볼 범위
- 재발일을 첫 의심 영상으로 할지, 첫 확정 영상으로 할지
- "기록 없음"과 "음성"을 어떻게 구분할지

## 요청
Claude가 자료를 보고 적은 요청 초안입니다. 혜원 확인 전입니다.
- → skeleton: `events.py`의 신호 정의를 오류 코드에 맞춰 주세요. 예를 들어 `PRC-LOOP`는 연속 3회, `PRC-ERRRUN`은 연속 5회 실패입니다. 신호 이름이 바뀌면 이미 채점한 run을 재채점해야 합니다.
- → workflow: 다섯 단계 초안([wf-P1](../workflow/proposals/README.md))을 정리해 PI 승인을 받아 주세요. 실패 귀속 규칙([ev-P7](../evaluation/proposals/README.md))과 평가 가능 항목([workflow/interface.md](../workflow/interface.md))이 모두 이 단계 번호를 씁니다.

## 최근 결정 (자동)
<!-- ws:decisions -->
- 2026-12-13 [ev-D6] (현준 쪽 기록) R2(gradual)도 `curated_data.csv`의 환자만 채점함. 중간 파일은 채점하지 않고, 다섯 단계 문서의 Table F1은 아님 (현준 작업 노트, commit b0c9da9) · 유효
- 2026-11-30 [ev-D5] (현준 쪽 기록) cell 요약에 gold 환자 기준의 cohort confusion matrix를 표시함 (merge bc3361f) · 유효
- 2026-11-30 [ev-D4] ev-1 (현준 쪽 기록): `vanilla`는 최종 표의 환자만 채점함. confusion matrix, sensitivity, specificity, F1, 모두 포함 기준선. 변수와 기준 채점은 "workflow와 중간 산출물이 정해질 때까지" 하지 않음 (commit 4bdfae6, PR #13) · 유효
<!-- /ws:decisions -->

## 이 컴포넌트를 쓰는 실험 (자동)
<!-- ws:used-by -->
| 실험 | 쓰는 버전 | 상태 |
|---|---|---|
| [2026-12-14-maintable-rescore-pinned](../../experiments/2026-12-14-maintable-rescore-pinned/README.md) | `ev-1`, `candidate/jayg996/evaluation/maintable@163903a65508` | dropped |
| [2026-12-14-maintable-rescore](../../experiments/2026-12-14-maintable-rescore/README.md) | `ev-1`, `ev-1+jayg996-maintable.1` | concluded |
| [2026-12-13-temperature](../../experiments/2026-12-13-temperature/README.md) | `ev-1` | planned |
| [2026-12-13-gradual](../../experiments/2026-12-13-gradual/README.md) | `ev-1` | active |
| [2026-11-30-qwen38-baseline](../../experiments/2026-11-30-qwen38-baseline/README.md) | `ev-1` | concluded |
| [2026-11-26-harness-x-model](../../experiments/2026-11-26-harness-x-model/README.md) | `ev-1` | planned |
<!-- /ws:used-by -->

## 변형본 (자동)
<!-- ws:variants -->
| 변형본 | 작성자 | 상태 | 왜 |
|---|---|---|---|
| `ev-1+jayg996-maintable.1` | 종권 | trial | 표 단위 평가 추가: 에이전트 열을 gold 변수에 맞추고 값까지 채점 (PR #16) |
<!-- /ws:variants -->

## 원문과 파일
- [proposals/failures.md](proposals/failures.md): 혜원의 규칙 초안 원문 (PR #8, 29f9033)
- [proposals/table-evaluation.md](proposals/table-evaluation.md): 최종 표 평가 설계 요약 · [docs/table_evaluation.md](../../docs/table_evaluation.md): 그 구현(PR #16)
- [docs/proposals/reporting.md](../../docs/proposals/reporting.md): 보고 규칙 (PI)
- [docs/scoring.md](../../docs/scoring.md): 지금 채점(trunk)
- 혜원 폴더(git 밖): `failure_audit.md`(11-28), `failure_audit_round1.md`(12-07), `manuscript_chil2026.tex`. 환자 정보가 섞여 있어 저장소에 옮기지 않습니다.
- [decisions.md](decisions.md) · [interface.md](interface.md) · [variants.toml](variants.toml) · [proposals/](proposals/README.md)
