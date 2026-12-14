# 결정 기록: 실험 뼈대

형식: `- YYYY-MM-DD [id] 결정 내용 (출처) · 상태 · Approved-by: <id>`. 추가만 하고 고쳐 쓰지 않습니다. 페이지의 표는 `[id]`로 이 줄을 가리킵니다.

> **2026-12-14 이전 줄은 옮겨 적은 것입니다.** Claude가 현준의 자료에서 옮겼습니다: 설계 문서 `docs/experiment_design_v1.html`, trunk PR #10~#15 본문과 병합 commit, 현준의 작업 노트, 실험 파일. **현준의 확인을 아직 받지 않았습니다.**
> - 그때는 승인 절차가 없어서 Approved-by가 없습니다.
> - 공용 계정이라 git 기록으로는 누가 결정했는지 알 수 없습니다. 원문에 "팀 논의 후"라고 적힌 결정은 그렇게 표시했습니다.
> - 바뀐 결정도 지우지 않고, 상태에 무엇으로 대체됐는지 적었습니다.

- 2026-11-08 [sk-D1] 이전 baseline(단일 harness)으로 정함. Claude Code × Qwen3.8, 데이터 설명은 `DB_schema`. 출력은 `variables.json`, `cohort.csv`, `curation_log.md`. 채점은 M1(변수)과 M2(환자) (docs/design.md) · 폐기: 11-30 통합 코드로 대체 ([wf-D6], [ev-D4]). epoch `legacy-baseline-v1`
- 2026-11-09 [sk-D2] episode 예산을 6시간·1000 turn으로 늘림(이전 90분·150 turn). 서버 context는 256k이고 prefix caching을 켬 (docs/design.md, configs/harness/claude_code.toml) · 유효
- 2026-11-26 [sk-D3] Codex·OpenCode harness 어댑터와 trace 실패 신호 추가 (PR #3·#4, merge e091f17). Codex 코드는 종권의 브랜치를 참조하지 않고 파일로 복사함: "clone 하나로 돌아가야 한다" (docs/unified_design.html) · 유효
- 2026-11-30 [sk-D4] 세 모델을 vLLM 0.33.0 환경 하나로 serving. proxy가 Claude Code의 reasoning effort를 지움. GLM-5.2 revision 고정 (PR #9 cfd63ee, PR #11 a539fe4) · 유효
- 2026-11-30 [sk-D5] 실험 축 7개의 우선순위와 고정 설정 목록. 1·2위(harness, 모델)가 주 실험이고, 3위부터는 기준 cell에서 한 축씩 바꿈. "모든 조합(factorial)은 돌리지 않는다" (experiment_design_v1 §실험 축, PR #13) · 유효. 일부 고정값은 [sk-D8]~[sk-D10]으로 바뀜
- 2026-12-01 [sk-D6] sk-1: "가장 잘 하는 세팅을 베이스로". thinking은 모델별 최고 단계, context는 모든 모델·harness에 256k(GLM-5.2는 128k에서 올림), subagents는 세 harness 모두 켬 (commit 3a6afd3, PR #13 merge f2d2857) · 유효. epoch `base-2026-11-30`
- 2026-12-01 [sk-D7] "Qwen 먼저, 한 번에 하나씩". 첫 실험을 Qwen3.8 × harness 3개 × {기준, `DB_schema`, subagents 끔}으로 정함 (experiments/qwen38_round1.toml) · 완료: [2026-11-30-qwen38-baseline](../../experiments/2026-11-30-qwen38-baseline/README.md)
- 2026-12-01 [sk-D8] 호출당 출력 상한을 16k에서 32k로 올림. 결정은 12-01, 코드 반영은 12-13 (commit f6f81a1, PR #14). Round 1은 16k로 돌았음 · 유효
- 2026-12-13 [sk-D9] sk-2: 모든 harness의 모든 요청에 temperature 0. model config의 `sampling`을 host proxy와 Codex bridge가 넣음 (PR #14 merge 944ff99) · 유효, **GPU로 검증 전**. epoch `base-2026-12-13`
- 2026-12-13 [sk-D10] sk-2: repeat를 cell의 서버에서 하나씩 차례로 돌림(`parallel` 1). repeat별 GPU 사용량을 기록하고, job 제한은 20시간 (PR #14) · 유효
- 2026-12-13 [sk-D11] PR #14는 GPU smoke 없이 병합하고, 다음 실행의 첫 repeat가 smoke를 대신함. Codex의 compaction 알림은 오류가 아니라 compaction으로 셈 (commit d34ad39, 2aa0c15) · 유효
- 2026-12-13 [sk-D12] 이름을 정함: "R2"는 단계별 산출물을 쓰게 하는 workflow 실험이고, temperature 실험은 번호 없는 별도 실험임. `harness_x_model`의 cell 0·3·6만 돌리려던 계획은 temperature 실험(18 cell)으로 바꿈 (PR #15 merge e7b0642) · 유효. temperature 실험은 [sk-D13]에 따라 미룸
- 2026-12-13 [sk-D13] R2(gradual)는 Round 1의 기준 cell과 비교하려고 sampling만 Round 1처럼 서버 기본값으로 두고, 나머지는 `base-2026-12-13`을 따름. temperature 실험은 R2 다음으로 미룸 (commit 23d9efa, 현준 로컬 브랜치) · 유효: Slurm job 275663~275668 대기 중
- 2026-12-13 [sk-D14] Codex 0.162.1을 전역 npm이 아닌 로컬 도구 설치로 고정함. 공용 계정에서 누가 전역으로 업그레이드하면 모든 Codex cell이 깨지기 때문 (README) · 유효
