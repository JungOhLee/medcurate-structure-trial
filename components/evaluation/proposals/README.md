# 합의 전 초안: 평가 · 오류 분류

컴포넌트 페이지의 표는 아래 id로 초안을 가리킵니다. 합의되면 `decisions.md`에 `ev-D*` 줄이 생기고, 그 줄에 이 id를 적습니다.

| id | 내용 | 쓴 사람 · 날짜 | 어디 | 상태 |
|---|---|---|---|---|
| ev-P1 | 성공 기준 S: critical 실패가 없고 제외 recall과 포함 recall이 모두 τ 이상인 episode를 "쓸 만함"으로 셈. 대표 지표 | PI · 2026-11-27 | [failures.md](failures.md#success) | 제안 (PR #8, 리뷰 없음) |
| ev-P2 | 보고 규칙: τ = 0.75(0.70, 0.80 같이 표시). 전체 평균(미완료 = 0)이 대표이고 완료분 평균을 같이 표시. 판정 안 한 환자는 두 recall 모두에서 틀린 것으로 셈. 환자 F1은 대표로 쓰지 않음 | PI · 2026-11-25~27 | [docs/proposals/reporting.md](../../../docs/proposals/reporting.md) | 제안 (PR #8) |
| ev-P3 | 사람 일치도 기준: 층마다 사람 라벨과 Cohen's κ ≥ 0.6이 되어야 조건 비교에 씀. 코드 id는 바꾸지 않음 | PI · 2026-11-27 | [failures.md](failures.md) | 제안. 라벨은 아직 없음 |
| ev-P4 | 실패를 어느 단계에 귀속하나: 규칙이 틀리면 규칙을 쓴 단계, 값을 잘못 읽으면 단계 3, 규칙과 다르게 판정하면 단계 4, 기준 문구가 허용하는 해석이면 "단계 아님: 문구", 기록과 gold가 충돌하면 임상의 | 혜원 · 2026-11-30, 12-07 | [failures.md](failures.md#who-a-failure-is-booked-to) | 제안 |
| ev-P5 | context 손실을 나누는 법: 종류(map, decision, progress, task), 경계, 전달 방식, 결과 | 혜원 · 2026-12-06 (11-30 오류 분류 회의) | [failures.md](failures.md#context-loss) | 제안 |
| ev-P6 | 원인 확정 규칙: trajectory에서 단계를 짚을 수 있을 때만 "원인 확인", 아니면 "증상만". 설정이 바뀌면 관찰된 실패를 다시 읽음. trajectory를 읽는 모델은 on-premise에서만 돌림 | 혜원 · 2026-12-06 (11-30 회의) | [failures.md](failures.md) | 제안. Round 1 감사에 적용됨 |
| ev-P7 | 내용 실패를 다섯 단계 초안(wf-P1)의 단계 번호로 귀속하고, 공통 규칙의 define(1·2), screen(3·4), collect(5)에 대응시킴 | 혜원 · 2026-12-07 | [failures.md](failures.md#content-failures-by-stage) | 제안. 5단계 승인에 달림 |
| ev-P8 | 새 코드 6개: `STA-PROGRESS-LOST`, `STA-TASK-LOST`, `CON-ABSENT-CLAIM`, `CON-CRIT-EXTRA`, `CON-CRIT-MISAPPLIED`, `CON-RECORD-TEXT`. 그리고 "단계 파일 속 환자 식별자" 항목(코드와 범주 없음) | 혜원 · 2026-12-07 | `docs/failures.md`(PR #8)와 Round 1 감사 문서(혜원 폴더) | 제안. `taxonomy.py`에 들어가기 전이라 세지 않음 |
| ev-P9 | 최종 표 평가: 열·행·셀, Table F1이 대표, 행은 MCC, 정확 일치, LLM은 열 대응에만 | 다섯 단계 문서 4장 · 2026-12-06 (작성자 표기 없음) | [table-evaluation.md](table-evaluation.md) | 제안. 종권이 PR #16으로 구현(변형본 `ev-1+jayg996-maintable.1`) |
