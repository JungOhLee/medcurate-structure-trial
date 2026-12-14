# 일하는 방법

규칙의 요약은 [AGENTS.md](AGENTS.md)에 있습니다. 여기서는 상황별로 무엇을 입력하는지 적습니다. 명령은 저장소 루트에서 실행합니다(`ws` = `python3 tools/ws.py`).

## 1. 처음 설정

| | 워크스테이션 | 노트북 |
|---|---|---|
| clone | `git clone <workstation>/shared/repo.git users/<id>/med-curation-agent` | `git clone https://github.com/JungOhLee/medcurate-structure-trial.git` |
| 이름 | `git config user.name <roster의 git_names>` | 같음 |
| hook | `git config core.hooksPath tools/hooks` | 같음 |
| 데이터 | `restricted/`에 있음, 지시 없이 읽지 않음 | 없음. 합성 데이터 `tests/fixtures/synthetic_task/`만 씀 |
| 할 수 없는 것 | - | 실험 제출, 재채점, 결과 보기 |

`tools/hooks/pre-push`가 하는 일:
- push 전에 데이터 파일과 금지 패턴을 검사합니다.
- 노트북에서는 `lap/<나>/`, `land/<나>/`가 아닌 곳으로 push하는 것을 막습니다.

## 2. 내 컴포넌트 작업
1. `git switch -c wip/<나>/<컴포넌트>/<주제>`로 브랜치를 만들어 작업하고 push합니다. 이 브랜치는 STATUS의 "진행 중인 작업"에 보입니다.
2. 끝나면 `main`에 병합하고 push합니다. 허브 hook이 다음을 검사합니다.
   - 데이터 파일
   - 다른 사람의 담당 경로를 건드렸는지
   - 버전을 올렸는데 결정 기록이 있는지
3. 페이지를 갱신하고 `last_reviewed`를 오늘로 바꿉니다. 14일이 지나면 STATUS에 경고가 뜹니다.
   - **매주**: "한눈에"(5줄 이내)와 "계획과 진행" 표의 진행 칸
   - **결정이 바뀔 때만**: "지금 정의" 표
   - 표의 행마다 상태(확정 / 적용 중 / 제안 / 미정 / 보류)와 근거 id(`[sk-D6]`, `[wf-P1]`)를 적습니다.
     - **확정**은 `decisions.md`에 줄이 있는 것만입니다. 코드에서 쓰고 있을 뿐 결정 기록이 없으면 **적용 중**입니다.
     - 서로 다른 두 안이 있으면 한쪽을 골라 적지 말고, "미정 · 충돌"에 둘 다 적고 누가 정하는지 씁니다.

## 3. 결정 남기기, 버전 올리기
- 결정은 `components/<c>/decisions.md`에 한 줄로 추가합니다: `- YYYY-MM-DD [sk-D15] 내용 (출처) · 상태 · Approved-by: <id>`. 번호는 그 파일 안에서 차례로 붙입니다.
- 합의 전 초안은 `components/<c>/proposals/`에 두고, `proposals/README.md` 표에 `[sk-P1]` 같은 id로 한 줄을 추가합니다.
- 버전(`sk-N`, `wf-N`, `ev-N`)을 올리는 기준은 **실행 결과나 점수가 바뀔 수 있는 변경**인지입니다. 올릴 때는 같은 push에 결정 줄이 있어야 합니다(hook이 검사).
- 뼈대나 workflow 버전을 올리면 새로 실행해야 합니다. 평가 버전만 올리면 재채점(`kind: rescore`)으로 충분합니다.
- 기본 설정 묶음(epoch)을 바꾸려면 `epochs.toml`에 새 epoch를 추가하고 `docs/decisions.md`에 한 줄을 남깁니다. PI 승인이 필요합니다.

## 4. 승인 (`Approved-by:`)

| 무엇을 | 누가 승인 |
|---|---|
| 내 컴포넌트, 내 변형본, 내 카드, 초안 추가 | 필요 없음 |
| 다른 사람 담당 경로의 변경 | 그 담당자 |
| `interface.md` 변경 | 담당자와, 그걸 받는 컴포넌트 담당자 모두 |
| epoch, 프로젝트 파일(`roster.toml`, `AGENTS.md` 등) | PI |

승인하는 방법은 둘 중 하나입니다.
- 승인자가 직접 그 브랜치를 `main`에 병합합니다. 병합한 사람이 승인한 것으로 봅니다.
- commit 메시지에 `Approved-by: <id>` 줄을 승인자 본인이 넣습니다.

## 5. 다른 사람 컴포넌트를 바꾸고 싶을 때
아래 두 방식은 아직 **정하지 않았습니다**. 차이는 [trial/variant-choice.md](trial/variant-choice.md)에서 비교합니다.

**방식 1: trunk에 변형본 등록**
1. `ws variant new evaluation <이름> --base ev-1 --paths <새 파일들> --reason "..."`
2. `components/evaluation/variants.toml`에 `ev-1+<나>-<이름>.1`이 등록됩니다. 담당자 승인 없이 `main`에 올릴 수 있지만, 새 경로만 쓸 수 있습니다.
3. 실험 카드의 `uses`에 그 id를 적으면 바로 실험에 쓸 수 있습니다.
4. 채택, 유지, 폐기는 담당자가 `variants.toml`의 `status`로 정합니다.

**방식 2: commit 고정 후보**
1. `candidate/<나>/<컴포넌트>/<이름>` 브랜치에서 작업하고 push합니다. 이 브랜치는 한 번 올리면 바꿀 수 없습니다.
2. 실험 카드의 `uses`에 `candidate/<나>/<컴포넌트>/<이름>@<commit>`을 적습니다.
3. 채택하려면 담당자가 그 commit을 `main`에 병합하고 버전을 올립니다.

**작은 수정**(버그 등)은 두 방식 모두 같습니다. `wip/<나>/...`에 올리고, 내 페이지의 "요청"에 `- → <컴포넌트>: ...`를 적으면 담당자가 병합합니다.

## 6. 새 실험
1. `ws new-exp <이름> --kind run` (재채점은 `rescore`, 분석은 `audit`)
   - `experiments/<오늘>-<이름>/README.md`(카드)와 `matrix.toml`이 생깁니다.
   - 카드의 `base_epoch`와 `uses`는 현재 epoch 값으로 채워집니다.
2. 카드의 질문, 설계, `axes`를 쓰고 `main`에 push합니다. STATUS에 `planned`로 보입니다.
3. 제출은 워크스테이션에서 `slurm/submit.sh experiments/<id>/matrix.toml`로 합니다.
4. 끝나면 카드에 결과를 **문장으로** 쓰고 `status: concluded`로 바꿉니다. 수치는 IRB 확인 전까지 `shared/results/`에만 둡니다.

## 7. 노트북 흐름
1. GitHub에서 clone하고, `lap/<나>/<주제>`에 수시로 push합니다. 하루에 한 번 이상 하세요. push하지 않은 작업은 아무도 볼 수 없습니다.
2. 병합할 준비가 되면 `land/<나>/<주제>`로 push합니다.
3. 워크스테이션의 `ws sync`가 10분마다 다음을 합니다.
   1. 노트북 브랜치를 가져와 격리 영역에서 데이터 검사를 합니다.
   2. 통과한 것만 허브에 넣습니다.
   3. `land/`는 규칙을 통과하면 `main`에 자동으로 병합합니다. 다른 사람의 담당 경로를 건드렸으면 STATUS에 "담당자 승인 필요"로 남깁니다.
   4. `main`과 `wip/*`를 GitHub로 내보냅니다.
4. 다음 동기화가 끝나면 `git pull`로 병합된 `main`을 받습니다.

## 8. 문제가 생기면

| 증상 | 뜻 | 할 일 |
|---|---|---|
| push 거부 `data-file` | 데이터 형식 파일이 들어감 | 파일을 빼고 commit을 다시 만듭니다 |
| push 거부 `owner-approval` | 다른 사람 담당 경로를 건드림 | 변형본으로 바꾸거나, `wip/`에 올리고 담당자에게 요청합니다 |
| push 거부 `version-decision` | 버전을 올렸는데 결정 기록이 없음 | `decisions.md`에 한 줄 추가 |
| STATUS "자동 병합 보류" | `land/`가 규칙에 걸림 | 담당자 승인을 받거나 고쳐서 다시 push합니다 |
| STATUS "GitHub main에 허브에 없는 commit" | 누가 GitHub `main`에 직접 push함 | 그 commit은 `refs/stray/`에 보관되어 있습니다. `land/`로 다시 올립니다 |
