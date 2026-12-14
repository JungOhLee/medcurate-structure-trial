# 인터페이스: 실험 뼈대

## 주는 것 (provides)

| 무엇 | 어디 | 누가 쓰나 |
|---|---|---|
| 실행 기록 | `restricted/runs/<실험>/<cell>/`: `run_config.json`(설정, 입력 hash, commit), `summary.json`, `manifest.json` | evaluation(재채점), STATUS |
| 출력 계약 검사 | `medcurate check` (`src/medcurate/contract.py`): 필요한 파일이 있나, 읽히나, 환자 ID 열이 있나 | evaluation |
| trace 이벤트와 실패 신호 | `src/medcurate/events.py`, `trace.py`: harness마다 다른 trace를 공통 이벤트로 | evaluation(오류 분류) |

`manifest.json` 필드 (trial에서 만든 예시: 현준 검토 전): `card`, `cell`, `job`, `started`, `harness`, `model`, `commit`, `dirty`, `base_epoch`, `uses` {skeleton, workflow, evaluation}, `status`.

## 받는 것 (consumes)

| 무엇 | 누구에게서 | 버전 |
|---|---|---|
| workflow 정의(stage, mode, prompt 출처)와 에이전트가 받는 문서 | workflow | `wf-1` 이상 |
| 채점 명령과 결과 형식 | evaluation | `ev-1` 이상 |

바꿀 때: 이 파일을 바꾸는 commit은 담당자와, 이걸 받는 컴포넌트 담당자 모두의 `Approved-by:`가 필요합니다.
