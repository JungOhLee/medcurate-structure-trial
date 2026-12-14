# 인터페이스: 평가 · 오류 분류

## 주는 것 (provides)

| 무엇 | 어디 | 누가 쓰나 |
|---|---|---|
| 채점 명령 | `medcurate score <run>` (`src/medcurate/scoring/report.py`) | skeleton (cell 끝에 자동 실행), 재채점 실험 |
| 결과 형식 | `summary.json`의 `scores` (m2: precision, recall, f1, specificity, balanced_accuracy, mcc) | STATUS 집계(수치 제외), 논문 표 |
| 오류 분류 코드 | 합의 후 `src/medcurate/failures/` (초안: [proposals/failures.md](proposals/failures.md)) | 논문, trajectory 검토 |

## 받는 것 (consumes)

| 무엇 | 누구에게서 | 버전 |
|---|---|---|
| 채점 대상과 평가 가능 항목 | workflow | `wf-1` 이상 |
| 실행 기록, trace 이벤트 | skeleton | `sk-1` 이상 |

바꿀 때: 이 파일을 바꾸는 commit은 담당자와, 이걸 받는 컴포넌트 담당자 모두의 `Approved-by:`가 필요합니다.
