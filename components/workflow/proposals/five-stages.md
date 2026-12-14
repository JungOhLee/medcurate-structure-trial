> **합의 전 초안 (proposal) `wf-P1`, `wf-P2`.**
> - 원문은 "데이터 큐레이션 5단계와 평가 설계"(2026-12-06 초안)입니다. 저장소에는 아직 없고, 종권 작업 폴더에 `stage_definition.html`로 있습니다. 같은 파일이 혜원 폴더(`stage_definition_and_evaluation.html`)와 현준 폴더(`notebooks/`)에도 있습니다.
> - 세 파일은 내용이 똑같습니다(해시 비교, 12-14).
> - **작성자는 파일에 적혀 있지 않고, 기록마다 다르게 부릅니다.**
>   - 종권 폴더: 원본 이름(`stage_definition.html`)으로 있음. 종권의 PR #16이 이 문서를 구현함
>   - 혜원의 commit 29f9033: "the five-stage design, draft 2026-12-06"으로 인용함
>   - 현준 쪽 기록: "로컬 초안"으로 부름
>   - 이 저장소에서는 종권의 것으로 짐작해 workflow 쪽에 두었습니다. **확인이 필요합니다.**
> - 이 파일은 원문 가운데 **단계 정의 부분(1~3장)**을 Claude가 요약한 것입니다. 평가 설계 부분(4장)은 [evaluation/proposals/table-evaluation.md](../../evaluation/proposals/table-evaluation.md)에 있습니다.

# 다섯 단계 정의 (2026-12-06 초안)

> "이 문서는 연구 질문에서 분석용 최종 table(curated_data.csv)을 만드는 일을 5단계로 나누고, 그 결과를 어떻게 평가할지 정한다. 단계는 agent에게 순서대로 하도록 강제할 수도 있고 … 강제하지 않을 수도 있다."

순서는 사람이 후향 연구 자료를 만드는 순서를 따릅니다. 앞 단계 파일은 뒤의 모든 단계에 읽기 전용으로 넘어갑니다.

**모든 단계가 받는 것:** 연구 주제(연구자가 쓴 요청 원문), 데이터 설명(DB schema: table과 column 설명, 값 없음), free-text data(판독문, 병리 보고서, 경과기록), tabular data(검사 수치 등). 지금 정의에서는 모든 단계가 원본 데이터를 봅니다. 아래 "정할 것" 5번을 보세요.

## wf-P1: 단계

| # | 단계 | 하는 일 (원문) | 환자 | 더 받는 것 | 남기는 파일 |
|---|---|---|---|---|---|
| 1 | Variable Specification | 연구 질문에 답하는 데 필요한 변수를 정하고 정의한다 | 없음 | — | `variables.json` |
| 2 | Eligibility Criteria | 연구 주제에 적힌 cohort를 변수와 기준값으로 된 선정·제외 기준으로 바꾼다 | 없음 | `variables.json` | `criteria.json` |
| 3 | Eligibility Data Extraction | 기준 판정에 필요한 변수의 값을 뽑는다 | 전체 | `variables.json`, `criteria.json` | `eligibility_data.csv` |
| 4 | Cohort Selection | 기준을 값에 적용해 cohort를 정한다 | 전체 | `criteria.json`, `eligibility_data.csv` | `cohort.json` (기준, include/exclude/undecided, 사유) |
| 5 | Study Data Extraction | 연구 변수의 값을 뽑아 최종 table을 만든다 | cohort | 앞의 모든 파일 | `curated_data.csv` |

**이 이름을 고른 이유 (원문 요약)**
- **Variable Specification**: 변수를 고르는 데서 끝나지 않고 단위, 시간창, 구하는 방법까지 정의합니다. 통계에서 "variable selection"은 예측 변수를 고르는 일이라 헷갈릴 수 있습니다.
- **Eligibility Criteria**: cohort의 정의는 연구 주제에 이미 들어 있습니다. 이 단계는 그 정의를 데이터로 판정할 수 있는 기준으로 바꿉니다.
- **Cohort Selection**: 후향 연구에서 쓰는 말입니다. "Eligibility screening"은 임상시험 환자 모집 쪽 말이라 피했습니다.

**다른 이름과의 대응 (원문)**

원문에는 이렇게 적혀 있습니다: "docs/rules stages.md와는 1·2단계가 define, 3·4단계가 screen, 5단계가 collect에 대응한다. experiment_design.html의 Stage A는 1·2단계, Stage B는 3·4·5단계에 해당한다."

## wf-P2: 파일과 값 규칙

- **`variables.json`** 필드: `name, type, role, definition, source, method`, 필요하면 `unit, categories`. `type`과 `role`은 채점하지 않습니다.
- **`criteria.json`** 필드: `variables, uses, index_date, inclusion, exclusion`.
  - 규칙에는 `== != > >= < <= in`, `is null`, `and or not`, `days()`만 씁니다. 이 연산자만 쓰면 기준을 그대로 실행할 수 있습니다.
- **변수 이름**: 단계 2는 단계 1의 변수 이름을 그대로 씁니다. 단계 5는 단계 3에서 뽑은 값을 그대로 옮깁니다.
- **값 표기**:
  - 날짜는 `YYYY-MM-DD`, 예/아니오는 `1/0`으로 씁니다.
  - "빈칸은 '근거 없음', 0은 '근거가 있는 음성'"입니다.
  - 생존 분석용 결과는 변수 세 개로 씁니다.

## 정할 것 (원문 6장, 단계 정의에 관한 것)

| # | 질문 | 원문의 제안 |
|---|---|---|
| 3 | GT의 형태 | 포함 환자만 있는 table인지, 전체 환자 행에 포함·제외 열이 있는 table인지 정해야 합니다. 원본이 후보 환자 추출본이 아니면 "GT에 없으면 제외"라는 가정이 깨집니다. |
| 5 | 단계 1·2에서 원본 데이터를 볼 수 있게 할지 | 지금 정의에서는 모든 단계가 원본을 봅니다. Codex track에서는 원본을 허용했을 때 변수 정의 recall이 메타데이터만 줬을 때보다 뚜렷이 높았습니다. 원본 접근을 고정할지, 실험 축으로 둘지 정합니다. |
| 6 | Rule 문법의 범위 | 위 연산자로 시작하고, 표현할 수 없는 기준이 나오면 늘립니다. |

1, 2, 4번은 평가에 관한 질문이라 [evaluation/proposals/table-evaluation.md](../../evaluation/proposals/table-evaluation.md)에 있습니다.
