# 결정 기록: 실험 뼈대

형식: `- YYYY-MM-DD <버전 표시> 결정 내용 (출처) · Approved-by: <id>`. 추가만 하고 고쳐 쓰지 않습니다.
아래 2026-12-13 이전 줄은 trunk(`exp/baseline`)에 병합된 commit에서 옮겨 적은 것입니다. 그때는 승인 절차가 없었으므로 Approved-by가 없습니다.

- 2026-11-26 Codex·OpenCode harness 어댑터와 trace 실패 신호 추가 (merge e091f17)
- 2026-11-30 GLM-5.2 모델 revision 고정 (merge cfd63ee)
- 2026-11-30 workflow(에이전트가 일하는 방식)와 setup(그걸 돌리는 harness·모델)을 분리. 실험은 setup을 바꾸고 workflow는 고정 (merge 14b3d14)
- 2026-11-30 세 모델을 vLLM 0.33.0 환경 하나에서 serving, proxy가 Claude Code의 reasoning effort를 제거 (merge a539fe4)
- 2026-11-30 sk-1: 가장 강한 설정을 기본으로. context 256k, subagents 켬 (commit 3a6afd3, merge f2d2857) → epoch base-2026-11-30
- 2026-12-13 sk-2: 모든 harness의 모든 요청에 temperature 0, repeat을 차례로 실행하고 repeat별 사용량 기록, 호출당 출력 32k (merge 944ff99) → epoch base-2026-12-13
