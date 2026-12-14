# 결정 기록: 작업 흐름 · 단계 정의

형식: `- YYYY-MM-DD [id] 결정 내용 (출처) · 상태 · Approved-by: <id>`. 추가만 하고 고쳐 쓰지 않습니다. 페이지의 표는 `[id]`로 이 줄을 가리킵니다.

> **2026-12-14 이전 줄은 옮겨 적은 것입니다.** Claude가 다음 자료에서 옮겼습니다: 종권의 Codex track(PR #2, 작업 폴더의 보고서), trunk 병합 commit, 현준의 작업 노트. **종권의 확인을 아직 받지 않았습니다.**
> - 이 컴포넌트에 담당자가 생기기 전의 결정은 대부분 현준 쪽 실험 뼈대 작업의 기록(작업 노트, 병합 commit)에 있습니다. 각 줄의 괄호는 **어디에 적혀 있었는지**입니다. 공용 계정이라 실제로 누가 정했는지는 기록에 없고, PI가 정한 것도 있을 수 있습니다.
> - 앞으로 workflow와 단계 정의의 결정은 이 파일에 남깁니다.
> - 아직 합의 전인 안(`wf-P*`)은 [proposals/README.md](proposals/README.md)에 있습니다.

- 2026-11-07 [wf-D1] (종권, Codex track) 두 단계로 나눔. `stage1`은 cohort 정의만 쓰고 환자 단위 출력은 없음. `stage2`는 주어진 정의를 바꾸지 않고 eligibility, cohort 표, 근거 위치(provenance)로 만듦. `end_to_end`는 stage1 다음에 새 세션에서 stage2를 돌림 (PR #2, commit 4e0866b) · 멈춤: PR #2 미병합, 11-11 이후 활동 없음. 전체 데이터에서 stage2는 중단, end_to_end는 시작하지 않음
- 2026-11-11 [wf-D2] (종권, Codex track) stage1은 원본 데이터를 기본으로 탐색함. 메타데이터만 주는 것은 따로 기록하는 제한 조건으로 둠. "원본 탐색"과 "환자 단위 출력"을 프롬프트에서 분리함 (commit 9033ab5) · PR #2 안에서 유효. 다섯 단계 초안의 "정할 것 5"로 이어짐 ([wf-P1])
- 2026-11-26 [wf-D3] (현준 쪽 기록) workflow 뼈대: stage A/B 분할과 meta-prompt 단계 (merge 74b3206) · 보류: [wf-D5]
- 2026-11-27 [wf-D4] (현준 쪽 기록) meta-prompt는 Claude Opus 5.5로 고정함. 한 번 써서 모든 cell이 같이 씀 (PR #6, commit 92b0f33) · 폐기: [wf-D5]로 대체
- 2026-11-30 [wf-D5] (현준 쪽 기록, 동료 검토 후) 작업 구조(workflow)와 실행 설정(setup)을 나눔. 실험은 setup만 바꾸고 workflow는 고정함. A/B 분할과 meta-prompter는 "baseline의 고정 부분이 아니라 시험할 주장"으로 둠 (PR #10 merge 14b3d14) · 유효
- 2026-11-30 [wf-D6] wf-1 (현준 쪽 기록, 팀 논의 후): 기본 workflow는 `vanilla`. 한 세션에 요청 원문을 그대로 주고, `curated_data.csv` 하나만 받음(mode `table`). 같은 날 PR #10이 `single`을 기본으로 했다가 바꿈 (commit 3e46f94, PR #13 merge f2d2857) · 유효
- 2026-11-30 [wf-D7] (현준 쪽 기록) 에이전트 지시 파일은 `environment.md`와 `outputs.md`(12줄)뿐. 데이터 설명과 작업노트는 실험마다 켜는 설정이고 기본은 끔 (commit 28a68c8, 1fd9d3a) · 유효
- 2026-12-13 [wf-D8] (현준 쪽 기록) R2 workflow `gradual`, `gradual_files`: 한 세션, 요청 원문, 데이터 설명 없음. 다섯 단계 파일 다섯 개(`variables.json`, `criteria.json`, `eligibility_data.csv`, `cohort.json`, `curated_data.csv`)를 요구함. 단계와 파일 형식은 12-06 다섯 단계 초안([wf-P1])에서 가져옴. 중간 파일 넷은 있는지, 읽히는지만 확인함 (commit b0c9da9, 현준 로컬 브랜치 `feat/gradual_workflow_output`, trunk 밖) · 실행 중(Slurm 대기), **종권 확인 전**
