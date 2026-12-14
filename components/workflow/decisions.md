# 결정 기록: 작업 흐름 · 단계 정의

형식: `- YYYY-MM-DD <버전 표시> 결정 내용 (출처) · Approved-by: <id>`. 추가만 하고 고쳐 쓰지 않습니다.
아래 줄은 trunk(`exp/baseline`)에 병합된 commit에서 옮겨 적은 것입니다. 그때는 승인 절차가 없었으므로 Approved-by가 없습니다.

- 2026-11-26 workflow 뼈대: stage A/B 분할과 meta-prompt 단계 (merge 74b3206)
- 2026-11-27 meta-prompt는 Claude Opus 5.5로 고정, 한 번 써서 모든 cell이 공유 (commit 92b0f33)
- 2026-11-30 wf-1: 기본 workflow는 vanilla. 한 세션, 요청 그대로, curated_data.csv만 받음 (commit 3e46f94)
- 2026-11-30 vanilla의 에이전트 문서는 environment.md와 outputs.md만. 데이터 설명은 work notes처럼 켜고 끄는 설정 (commit 28a68c8)
