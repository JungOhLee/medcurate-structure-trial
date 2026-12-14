# 인터페이스: 작업 흐름 · 단계 정의

## 주는 것 (provides)

| 무엇 | 어디 | 누가 쓰나 |
|---|---|---|
| workflow 정의 (stage, mode, prompt 출처) | `configs/workflow/*.toml` | skeleton (실행) |
| 에이전트가 받는 문서 | `src/medcurate/templates/`, `tasks/<task>/` | skeleton (sandbox에 넣음) |
| 평가 가능 항목 목록 | 아래 표 | evaluation |

### 평가 가능 항목 (trial에서 만든 예시 초안: 종권 검토 전)

stage 이름은 [proposals/stages.md](proposals/stages.md)를 따릅니다.

| stage | 무엇을 평가할 수 있나 | 어디서 읽나 (`curate` mode) | 어디서 읽나 (`table` mode = vanilla) |
|---|---|---|---|
| map | 필요한 표와 key를 찾았나 | trace | trace |
| define | 기준과 변수를 정했나 | `criteria.json`, `variables.json` | trace |
| screen | 환자를 맞게 골랐나 | `cohort.csv` | `curated_data.csv`의 환자 ID |
| collect | 값을 맞게 채웠나 | `cohort.csv` 값 | `curated_data.csv` 값 |
| check | 출력을 스스로 점검했나 | `curation_log.md`, trace | trace |

## 받는 것 (consumes)

| 무엇 | 누구에게서 | 버전 |
|---|---|---|
| 실행 방식, 출력 계약 | skeleton | `sk-1` 이상 |

바꿀 때: 이 파일을 바꾸는 commit은 담당자와, 이걸 받는 컴포넌트 담당자 모두의 `Approved-by:`가 필요합니다.
