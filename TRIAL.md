# 구조 시험판 안내 (TRIAL)

이 저장소는 **A안 구조가 실제로 어떻게 보이고 돌아가는지 미리 보려고 만든 시험판**입니다.
- 워크스테이션 허브 + GitHub 중계
- 컴포넌트 페이지와 실험 카드

원래 저장소(`med-curation-agent-guide`)와 팀원 각자의 작업은 건드리지 않았습니다. 결정이 끝나면 지웁니다.

## 10분 동안 볼 순서
1. [README.md](README.md): 지도. 컴포넌트, 실험, 용어, PI에게 열린 요청이 있습니다.
2. [components/evaluation/README.md](components/evaluation/README.md): 컴포넌트 페이지의 예. 최근 결정, 쓰는 실험, 변형본 표는 자동으로 만들어집니다.
3. [experiments/2026-11-30-qwen38-baseline/README.md](experiments/2026-11-30-qwen38-baseline/README.md): 끝난 실험 카드의 예
4. [`status` 브랜치의 STATUS.md](https://github.com/JungOhLee/medcurate-structure-trial/blob/status/STATUS.md): 워크스테이션 `shared/STATUS.md`와 같은 내용. 10분마다 갱신됩니다.
5. [trial/variant-choice.md](trial/variant-choice.md): **정하실 것.** 수정본을 받는 두 방식의 비교입니다.
6. [브랜치 목록](https://github.com/JungOhLee/medcurate-structure-trial/branches/all): `wip/`(워크스테이션 작업), `lap/`(노트북 작업), `candidate/`(고정 후보), `status`
7. [trial/workstation.md](trial/workstation.md): 워크스테이션 폴더 구조, 동기화 기록, hook이 거부한 기록

## 실제 자료와 꾸민 것

| 항목 | 실제 / 꾸밈 | 출처, 비고 |
|---|---|---|
| 코드, 설정, 과제, 테스트, 문서 | 실제 | `exp/baseline` e7b0642를 이력 없이 commit 하나로 가져옴. 승인번호로 보이는 숫자는 7곳에서 가림 |
| 공통 규칙 초안 5장 (`proposals/`) | 실제 원문 | PR #8 (`docs/rules`, 29f9033). 합의 전이라 "초안"으로 둠 |
| 표 단위 평가 코드 | 실제 원문 | PR #16 (`feat/main-table-evaluation`). 변형본으로 "올린" 것은 꾸밈 |
| `decisions.md`의 2026-12-13까지 줄 | 실제 | trunk의 병합 commit. 줄마다 commit 표시 |
| 프로젝트 결정 "A안 채택, 담당" | 실제 | PI 결정 (2026-12-13) |
| 컴포넌트 페이지의 지금·다음·요청·열린 질문 | Claude 초안 | trunk 자료로 작성. **담당자 검토 전** |
| 컴포넌트 버전 `sk-0..2`, `wf-0..1`, `ev-0..1`과 epoch 이름 | Claude 초안 | 병합 commit을 기준으로 나눔. PI 확인 필요 |
| `interface.md`의 평가 가능 항목 표, manifest 필드 | Claude 초안 | 표시해 둠 |
| 실험 카드 2개 (`qwen38-baseline`, `harness-x-model`) | 실제 실험 | matrix는 기존 파일 그대로. 결과 문장은 Claude가 집계에서 요약 (담당자 확인 전) |
| 재채점 카드 2개 (`maintable-rescore*`) | 꾸밈 | 두 방식 비교용. 실행하지 않음 |
| `[sim]`이 붙은 commit 전부 | **꾸밈** | 팀원이 한 것이 아닙니다. 작성자 이름에도 `[sim]`이 붙어 있습니다 |
| 첫 실험의 cell 진행(9/9) | 실제 | run 폴더 이름과 `run_config.json`의 메타데이터(job, commit, harness, model, 시각)만 옮김. 결과 값과 환자 데이터는 없음 |
| `experiment.py` 한 줄 변경 | 꾸밈 (staged) | `experiments/<id>/matrix.toml`의 실험 이름을 폴더 이름에서 가져옴. 현준 검토 필요 |

## 돌려 본 장면

| # | 누가 (어디서) | 한 일 | 결과 |
|---|---|---|---|
| 1 | 혜원 (워크스테이션) | 자기 평가 페이지의 지금·다음 갱신 | hook 통과 → [`5166060`](https://github.com/JungOhLee/medcurate-structure-trial/commit/5166060) |
| 2 | 종권 (워크스테이션) | PR #16을 평가 변형본으로 등록하고, 같은 commit을 고정 후보로도 push. 재채점 카드 2개 | 혜원 승인 없이 통과. 새 경로만 썼기 때문 → [`552e2eb`](https://github.com/JungOhLee/medcurate-structure-trial/commit/552e2eb), [`180f38e`](https://github.com/JungOhLee/medcurate-structure-trial/commit/180f38e) |
| 3 | 종권의 agent (워크스테이션) | 혜원 담당 `report.py`를 직접 고쳐 `main`에 push | **거부** (`owner-approval`). `wip/jayg996/evaluation/report-note`에 올리고 요청 한 줄 → [`25b2fd6`](https://github.com/JungOhLee/medcurate-structure-trial/commit/25b2fd6) |
| 4 | 혜원 (노트북) | `lap/`에 오류 코드 초안, `land/`에 열린 질문 한 줄. `main`에 직접 push 시도 | `main` push는 pre-push hook이 막음. `land/`는 동기화 때 자동 병합 → [`7df1e72`](https://github.com/JungOhLee/medcurate-structure-trial/commit/7df1e72) |
| 5 | 현준 (노트북) | 지어낸 값의 `.jsonl` 파일을 commit | pre-push hook이 막음. `--no-verify`로 우회하자 GitHub에는 올라갔지만, 동기화에서 **격리 후 거부**되어 허브에 들어가지 않음. STATUS "주의"에 표시 |
| 6 | 종권 (노트북) | hook을 우회해 GitHub `main`에 직접 push | 동기화가 그 commit을 허브의 `refs/stray/`에 보관하고 GitHub `main`을 덮어씀. STATUS "주의"에 표시 |
| 7 | 현준 (워크스테이션) | `wip/hyeonjun1882/skeleton/manifest-stamp`에 초안 | GitHub에 그대로 보임. STATUS "진행 중인 작업"에 표시 |

## trial에서 알게 된 것
1. **승인번호가 에이전트 입력에 들어 있습니다.**
   - 원자료 파일 이름에 승인번호가 있고, 에이전트가 읽는 데이터 설명(`DB_schema.md`, `DB_overall.md`)에도 그대로 들어 있습니다.
   - 이 trial에서 숫자를 가리자 입력 hash가 바뀌어 테스트 2개가 실패했습니다(`tests/test_render.py::test_curate_context_is_unchanged`).
   - 실제 저장소에서 숫자를 가리면 **새 실험 조건**이 됩니다.
   - 그대로 두면 데이터 검사가 이 파일들을 건드리는 모든 push를 막습니다. 그래서 `.phi-allow`에 넣을지 PI가 정해야 합니다.
2. **기존 실험 파일을 옮기면 테스트와 문서가 깨집니다.** `tests/test_workflow.py`와 문서 6곳이 경로를 직접 씁니다. 그래서 카드가 기존 파일을 가리키게 했습니다.
3. **`.gitignore`가 csv, xlsx, parquet는 이미 막습니다.** 그러나 jsonl과 tsv는 통과합니다. 장면 5는 그 틈을 hook이 잡은 경우입니다.
4. **노트북에서 hook을 우회해 push한 데이터는 GitHub까지는 올라갑니다.** 허브는 받지 않지만 GitHub의 그 브랜치는 PI가 지워야 합니다. 무료 플랜이라 GitHub 쪽에서 막을 방법이 없습니다.
5. **GitHub `main`에 직접 push하는 것은 막을 수 없습니다.** 대신 허브가 기준이므로 덮어쓰고, 그 commit은 보관합니다(장면 6).
6. **`CLAUDE.md`를 이제 git이 관리합니다.** 내용은 `@AGENTS.md` 한 줄입니다. 현준의 로컬 `CLAUDE.md`(43KB, 개인 메모)는 옮기기 전에 `CLAUDE.local.md`로 이름을 바꿔야 합니다. 그러지 않으면 pull이 실패합니다.
7. **사람을 구분하는 수단은 `git config user.name`뿐입니다.** 워크스테이션 계정이 하나라서, 작성자와 `Approved-by:`는 서로 믿는 수준입니다.
8. trial 중 `ws` 도구의 작은 버그 6개를 찾아 고쳤습니다. 모두 `tools/ws.py`의 commit에 남아 있습니다.

## 실제로 옮길 때 각자에게 바뀌는 것
- **모두**:
  - push 주소가 워크스테이션 `shared/repo.git`으로 바뀝니다. 노트북은 GitHub의 `lap/`, `land/`를 씁니다.
  - `git config core.hooksPath tools/hooks`를 설정합니다.
- **현준**:
  - `CLAUDE.md`를 `CLAUDE.local.md`로 이름을 바꿉니다.
  - 로컬에만 있는 브랜치 2개를 정리합니다.
  - `experiment.py` 변경을 검토합니다.
- **종권**:
  - PR #16을 두 방식 중 정해진 방식으로 다시 올립니다.
  - main checkout의 커밋 안 된 파일을 정리합니다.
- **혜원**:
  - PR #8의 failures 장을 평가 컴포넌트로 옮깁니다.
  - pr8과 aces checkout의 커밋 안 된 파일을 정리합니다.
- **PI**:
  - epoch 이름과 버전을 확인합니다.
  - 두 plan of record를 정리합니다.
  - 승인번호 처리 방식을 정합니다.

## 의견을 듣고 싶은 것
1. README 지도와 컴포넌트 페이지만 보고 "누가 무엇을 하고 있나"가 바로 보이나요?
2. 수정본 방식: [trial/variant-choice.md](trial/variant-choice.md)
3. STATUS를 GitHub `status` 브랜치로도 공개하는 것이 괜찮나요? 수치는 없고 진행 상황과 브랜치만 들어 있습니다.
4. 용어표(README)의 말들, 특히 run과 episode의 구분이 맞나요?
5. 컴포넌트 페이지의 섹션(무엇을 정하나, 지금, 다음, 요청, 최근 결정, 쓰는 실험, 변형본, 열린 질문)에서 빼거나 더할 것이 있나요?
