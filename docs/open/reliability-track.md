# 열린 질문: reliability track과 두 개의 plan of record

PI가 정할 질문입니다. 아래 사실은 GitHub 원본 저장소의 브랜치에서 확인한 것입니다.

## 사실
- **브랜치 `exp/reliability`**
  - trunk(`exp/baseline`)와 처음 commit 하나만 공유합니다. 나머지 이력은 따로 자랐습니다.
  - `docs/plan.md`가 스스로를 "plan of record"라고 부릅니다. 목표는 "a curation agent on a local open-weight model that finishes correctly in one run"입니다.
  - Phase 0–5를 정의합니다.

    | Phase | 내용 |
    |---|---|
    | 1b | base configuration |
    | 2 | specification level |
    | 3 | context budget × state keeping |
    | 4 | stage structure × verification |
    | 5 | validation |

  - Codex track 파이프라인과 실패 분류 코드(`src/medcurate/failures/`)도 이 브랜치에 있습니다.
- **공통 규칙 PR #8 (`docs/rules`)**
  - 이 브랜치에서 갈라져 나왔습니다.
  - README에 "`docs/plan.md` is the plan of record for phases"라고 적혀 있습니다.
- **trunk의 계획**: README, `docs/experiment_design_v1.html`, 실험 matrix로 따로 진행 중입니다. 축은 harness × model, 그다음 설정을 한 번에 하나씩 바꾸는 순서입니다.

## 정할 것
1. trunk를 이끄는 계획은 어느 쪽인가요? 두 계획을 합친다면 어느 문서를 기준으로 하나요?
2. Phase 3과 4를 이 저장소의 실험 카드로 만들까요? 만든다면 `phase`는 카드의 `plan_phase` 필드처럼 참고 정보로만 쓰고, id로는 쓰지 않습니다.
3. Codex track(종권)과 실패 분류 코드(혜원)를 trunk로 가져올 때, 어느 컴포넌트의 `paths`에 넣을까요?

답이 나오면 [docs/decisions.md](../decisions.md)에 한 줄을 남기고, 이 페이지는 `status: closed`로 표시합니다.
