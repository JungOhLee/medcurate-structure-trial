# 결정 기록: 평가 · 오류 분류

형식: `- YYYY-MM-DD [id] 결정 내용 (출처) · 상태 · Approved-by: <id>`. 추가만 하고 고쳐 쓰지 않습니다. 페이지의 표는 `[id]`로 이 줄을 가리킵니다.

> **2026-12-14 이전 줄은 옮겨 적은 것입니다.** Claude가 다음 자료에서 옮겼습니다: trunk(`exp/baseline`)의 채점 코드와 병합 commit, `exp/reliability`의 plan of record, 현준의 작업 노트. **혜원의 확인을 아직 받지 않았습니다.**
> - 이 컴포넌트에 담당자가 생기기 전의 결정은 PI의 plan of record나 현준 쪽 trunk 채점 작업의 기록에 있습니다. 각 줄의 괄호는 **어디에 적혀 있었는지**입니다. 공용 계정이라 실제로 누가 정했는지는 기록에 없습니다.
> - 혜원의 규칙 초안(PR #8)과 다섯 단계 문서의 평가 설계는 아직 합의 전이라 여기에 없습니다. [proposals/README.md](proposals/README.md)에 `ev-P*`로 있습니다.

- 2026-11-22 [ev-D1] (PI, plan of record) 오류 분류 체계: 범주 5개(설정 유발, 과정, 상태, 내용, 검증), 심각도 2개. critical은 출력 없음, 결과 변수 누락, 주어진 제외 기준 미적용, 누출. 코드 id는 `taxonomy.py`에 둠 (`exp/reliability` bce6f4c, docs/plan.md) · `exp/reliability`에서만 유효, **trunk에는 없음**
- 2026-11-22 [ev-D2] (PI) 누출(leak)의 정의: 수술 후 약 3개월 이후의 결과나 수술 후 치료 정보를, 지정된 결과 변수가 아닌데 쓰는 것. tagger가 정의, 출처, 방법을 보고 판정함 (`exp/reliability` docs/plan.md, tagger v3 feac53c) · `exp/reliability`에서 유효
- 2026-11-22 [ev-D3] (PI) 값(M3)을 gold와 맞출 때의 관례: gold에 재발일이 있으면 재발 = 1, 인종은 값 일치에서 뺌, 결과 날짜는 gold에 포함된 환자만 비교함 (`exp/reliability` docs/plan.md) · 정함, **어느 채점기에도 구현 안 됨**
- 2026-11-30 [ev-D4] ev-1 (현준 쪽 기록): `vanilla`는 최종 표의 환자만 채점함. confusion matrix, sensitivity, specificity, F1, 모두 포함 기준선. 변수와 기준 채점은 "workflow와 중간 산출물이 정해질 때까지" 하지 않음 (commit 4bdfae6, PR #13) · 유효
- 2026-11-30 [ev-D5] (현준 쪽 기록) cell 요약에 gold 환자 기준의 cohort confusion matrix를 표시함 (merge bc3361f) · 유효
- 2026-12-13 [ev-D6] (현준 쪽 기록) R2(gradual)도 `curated_data.csv`의 환자만 채점함. 중간 파일은 채점하지 않고, 다섯 단계 문서의 Table F1은 아님 (현준 작업 노트, commit b0c9da9) · 유효
