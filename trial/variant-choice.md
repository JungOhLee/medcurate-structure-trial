# 정할 것: 다른 사람 컴포넌트의 수정본을 어떻게 받을까

예시는 하나입니다. 종권이 만든 표 단위 평가(원래 PR #16, 새 파일 19개, 2,430줄)를 혜원 담당인 evaluation에 올립니다. **같은 코드(commit [`163903a`](https://github.com/JungOhLee/medcurate-structure-trial/commit/163903a))를 두 방식으로 올렸기 때문에, 다른 것은 방식뿐입니다.**

| | 방식 1: trunk에 변형본 등록 | 방식 2: commit 고정 후보 |
|---|---|---|
| 작성자가 하는 일 | `ws variant new evaluation maintable --base ev-1 --paths ...` 후 `main`에 push ([`552e2eb`](https://github.com/JungOhLee/medcurate-structure-trial/commit/552e2eb)) | `candidate/jayg996/evaluation/maintable`에 push ([branch](https://github.com/JungOhLee/medcurate-structure-trial/tree/candidate/jayg996/evaluation/maintable)) |
| 담당자 승인 | 필요 없음. 단 **새 경로만** 쓸 수 있음 | 필요 없음. 기존 파일을 고쳐도 됨(자기 브랜치이므로) |
| 실험 카드에 적는 것 | `uses.evaluation: [ev-1, "ev-1+jayg996-maintable.1"]` ([카드](../experiments/2026-12-14-maintable-rescore/README.md)) | `uses.evaluation: [ev-1, "candidate/jayg996/evaluation/maintable@163903a65508"]` ([카드](../experiments/2026-12-14-maintable-rescore-pinned/README.md)) |
| 어디서 보이나 | README 지도에 없음. 평가 페이지의 "변형본" 표, STATUS의 변형본 표, 카드 | STATUS의 후보 표와 카드에만 보임. 컴포넌트 페이지에는 안 보임 |
| 다른 사람·agent가 코드를 받는 법 | `main`을 pull하면 같이 옴 | 그 commit을 따로 checkout |
| 두 버전 비교 실험 | matrix 축 하나(`evaluation = [...]`), 한 checkout에서 돌림 | 버전마다 checkout이 달라 재채점 도구가 commit별 실행을 지원해야 함 |
| 고칠 때 | 실험에 쓰인 뒤에는 경로 변경이 hook에서 거부됨. `.2`로 새로 등록 | ref를 바꾸거나 지우면 hook이 거부. 새 이름이나 새 commit으로 |
| 채택 | 담당자가 공식 경로로 옮기고 `ev-2`로 버전을 올림. `variants.toml`은 `status: adopted` | 담당자가 그 commit을 `main`에 병합하고 `ev-2`로 올림 |
| 둘 다 유지 | `status: kept` (담당자와 PI). 계속 `main`에 같이 있음 | 논문에 둘 다 쓰려면 결국 `main`에 넣어야 함(방식 1로 바뀜) |
| 폐기 | `status: retired`. 코드는 남거나 정리 | 결정 줄만 추가. ref는 재현을 위해 남김 |
| 전제 조건 | 실험에서 바로 쓰려면 구현을 **설정으로 고를 수 있어야** 함. workflow·harness는 이미 가능하고, 평가는 아직 불가(`src/medcurate/cli.py`가 `score_run`을 직접 부름). 혜원 쪽에 작은 수정이 필요 | 없음. 대신 commit별로 실행하는 재채점 도구가 필요 |
| 약점 | 시험 코드가 `main`에 쌓임. 기존 파일을 고친 대안은 새 경로에 복사해야 함 | 브랜치가 `main`에서 멀어짐. 페이지에 안 보여 잊히기 쉬움 |

## 이번 trial에서 실제로 본 것
- **방식 1**: 종권이 혜원 승인 없이 `main`에 올렸고 hook을 통과했습니다. 그러자 README와 평가 페이지의 변형본 표, "쓰는 실험" 표가 자동으로 생겼습니다.
- **방식 2**: 같은 commit이 STATUS 후보 표에 "고정 후보(등록 안 됨)"로 보입니다. 이 trial에서는 방식 1 때문에 같은 commit이 이미 `main`에 들어가 있어서 "main 대비 +0"으로 보입니다. 방식 2만 썼다면 "+1, evaluation"으로 보였을 것입니다.
- **둘 다 아닌 경우**: 종권의 agent가 혜원 담당 파일(`src/medcurate/scoring/report.py`)을 직접 고쳐 `main`에 push하려다 hook에 막혔습니다. 기존 파일 한 줄 수정은 변형본이 아니므로, `wip/` 브랜치에 올리고 요청 한 줄을 남겼습니다. 이 흐름은 두 방식에서 같습니다.

## 의견
- **Fable**: 방식 1. 모든 것이 `main`에서 보이고, PR #16처럼 새 파일을 더하는 기여가 많을 것이라는 이유입니다.
- **고르실 때 볼 질문**:
  1. 팀원의 수정본이 주로 **더하는 것**(새 지표, 새 분류 모듈, 새 workflow 설정)인가요? 아니면 **기존 코드를 바꾸는 것**인가요? 더하는 것이면 방식 1, 바꾸는 것이 많으면 방식 2가 맞습니다.
  2. 두 버전을 한 matrix에서 비교하고 싶은가요? 그렇다면 방식 1입니다.
  3. 평가를 설정으로 고르게 만드는 작업을 혜원이 할 수 있나요? 할 수 없다면 당분간 방식 2입니다.
- **섞어 쓰기도 가능합니다.** 탐색은 `candidate/`로 하고, 실험에 쓸 때 등록하는 방식입니다. 다만 규칙이 하나 늘어납니다.
