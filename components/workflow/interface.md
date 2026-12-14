# 인터페이스: 작업 흐름 · 단계 정의

## 주는 것 (provides)

| 무엇 | 어디 | 누가 쓰나 |
|---|---|---|
| workflow 정의 (stage, mode, prompt 출처) | `configs/workflow/*.toml` | skeleton (실행) |
| 에이전트가 받는 문서 | `src/medcurate/templates/`, `tasks/<task>/` | skeleton (sandbox에 넣음) |
| 평가 가능 항목 목록 | 아래 표 | evaluation |

### 평가 가능 항목 (제안: 다섯 단계 초안 [wf-P1](../workflow/proposals/README.md) 기준, 종권 검토 전)

evaluation이 이 표를 받아 채점 범위로 씁니다. 지금 실제로 채점하는 것은 **최종 표의 환자(행)뿐**입니다([ev-D4](../evaluation/decisions.md), [ev-D6](../evaluation/decisions.md)). 이것은 단계 4(Cohort Selection)의 결과를 최종 표에서 읽는 것입니다.

| 단계 | 평가할 수 있는 것 | `vanilla`에서 읽는 곳 | `gradual`에서 읽는 곳 | 필요한 GT | 지금 채점하나 |
|---|---|---|---|---|---|
| 1 Variable Specification | 필요한 변수를 골랐나 | 최종 표의 열 | `variables.json` (열 대응 힌트) | 지금 gold의 열 | 아니오 (PR #16 변형본에서만) |
| 2 Eligibility Criteria | 기준을 맞게 세웠나 | trace | `criteria.json` | "GT 기준": 아직 없음 | 아니오 |
| 3 Eligibility Data Extraction | 기준 판정 값을 맞게 뽑았나 | trace | `eligibility_data.csv` | "GT 기준 변수 table": 아직 없음 | 아니오 |
| 4 Cohort Selection | 환자를 맞게 골랐나 | 최종 표의 환자 ID | `cohort.json`, 최종 표의 환자 ID | 지금 gold의 포함·제외 | **예** (최종 표 기준) |
| 5 Study Data Extraction | 값을 맞게 채웠나 | 최종 표의 값 | `curated_data.csv` | 지금 gold의 값 | 아니오 (PR #16 변형본에서만) |

## 받는 것 (consumes)

| 무엇 | 누구에게서 | 버전 |
|---|---|---|
| 실행 방식, 출력 계약 | skeleton | `sk-1` 이상 |

바꿀 때: 이 파일을 바꾸는 commit은 담당자와, 이걸 받는 컴포넌트 담당자 모두의 `Approved-by:`가 필요합니다.
