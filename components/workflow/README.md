---
id: workflow
title: 작업 흐름 · 단계 정의 (workflow)
order: 2
decides: 큐레이션을 어떤 단계로 나누고 단계마다 무엇을 남기나, 실험에 쓰는 작업 구조(workflow), 에이전트가 받는 문서
owner: jayg996
status: active
version: wf-1
paths:
  - configs/workflow/
  - configs/metaprompt/
  - src/medcurate/templates/
  - src/medcurate/render.py
  - src/medcurate/metaprompt.py
  - tasks/
  - requirements-metaprompt.txt
  - docs/baseline_workflow.html
  - docs/instruction_files*
  - docs/build_instruction_files.py
  - docs/tasks.md
  - tests/test_render.py
  - tests/test_metaprompt.py
provides: ["workflow 정의: configs/workflow/*.toml", "stage와 mode별 출력 = 평가가 채점할 대상", "평가 가능 항목 목록"]
consumes: ["skeleton >= sk-1: 실행 방식과 출력 계약"]
last_reviewed: 2026-12-14
---

# 작업 흐름 · 단계 정의 (workflow)

> 담당 **종권** · 버전 `wf-1` · **2026-12-14 기준**
>
> Claude가 정리한 초안입니다. **종권 확인 전**입니다.
> - 자료: 종권 폴더(Codex track PR #2, 실험 001~003 보고서, 다섯 단계 문서), trunk의 workflow 설정과 병합 commit, 현준 폴더의 작업 기록
> - 이 컴포넌트에 담당자가 생기기 전의 결정은 대부분 현준 쪽 실험 뼈대 작업에서 나왔습니다. 공용 계정이라 결정자는 기록에 없습니다.
>
> 상태 표시는 [실험 뼈대 페이지](../skeleton/README.md)와 같습니다:
> - **확정**: [decisions.md](decisions.md)에 기록된 결정
> - **적용 중**: 쓰고 있지만 결정 기록이 없는 것
> - **제안**: [proposals/README.md](proposals/README.md)의 초안
> - **미정** / **보류** / **폐기**

## 한눈에
- **실험에 쓰는 작업 구조는 `vanilla` 하나입니다** (확정 11-30). 한 세션에 단계 지시 없이 최종 표 하나만 받습니다.
- **팀이 확정한 단계 정의는 아직 없습니다.**
  - 있는 것은 [다섯 단계 초안](proposals/five-stages.md)(12-06)입니다.
  - 승인 기록은 없지만 이미 세 곳에서 쓰고 있습니다:
    - 혜원 쪽 오류 귀속 규칙 (12-07)
    - R2 `gradual`의 파일 다섯 개 (12-13 제출)
    - 종권의 최종 표 평가기 PR #16 (12-13)
  - 초안의 작성자는 파일에 적혀 있지 않습니다. 원본이 종권 폴더에 있어 종권이 쓴 것으로 봅니다.
- **공통 규칙 초안(PR #8)의 단계는 다섯 단계 초안과 다릅니다.** PR #8은 `map / define / screen / collect / check`로 나눕니다. PR #8은 `stages.md`의 담당을 종권으로 적었지만, 종권의 commit도 답도 없습니다.
- **종권의 작업 가운데 이 컴포넌트에 직접 해당하는 문서는 다섯 단계 초안 하나입니다.**
  - 12-13~14의 최근 작업(PR #16, 003 재채점)은 평가 컴포넌트 일입니다.
  - 11월의 Codex track(PR #2)은 11-11 이후 보류 상태입니다.
- **다음 한 걸음**: 종권이 다섯 단계 초안의 작성자를 확인하고 정리해서 제안하고, PI가 승인합니다. 현준과 혜원은 의견을 냅니다.

## 1. 실험에 쓰는 작업 구조

| 구조 | 에이전트에게 요구하는 것 | 상태 | 근거 |
|---|---|---|---|
| `vanilla` | 한 세션, 요청 원문 그대로. 단계 지시 없이 `curated_data.csv`만 받음 | **확정**: 기본 구조 (`wf-1`) | [wf-D6](../workflow/decisions.md) |
| `gradual` | 한 세션. 다섯 단계의 순서를 지시하고 파일 다섯 개를 요구 | **확정: R2 실험에만 해당** (12-13). 설정 파일이 현준 로컬 브랜치에만 있고 trunk에는 없음. 종권 확인 전 | [wf-D8](../workflow/decisions.md) |
| `gradual_files` | 한 세션. 순서 지시 없이 파일 다섯 개만 요구 | 위와 같음 | [wf-D8](../workflow/decisions.md) |
| `single` | 한 세션에서 변수, 기준, 로그까지 씀 | 보류: 실험에 쓰지 않음 | [wf-D6](../workflow/decisions.md) |
| `ab`, `ab_opus55`, `ab_gold_inputs` | 세션 A(변수·기준)와 세션 B(cohort)를 나눔 | **보류**: 시험할 주장으로 둠 | [wf-D5](../workflow/decisions.md) |
| meta-prompter | 다른 모델이 작업 지시를 써 줌 | **보류**: 시험할 주장으로 둠. "Claude Opus 5.5로 고정"한 11-27 결정만 폐기 | [wf-D4](../workflow/decisions.md), [wf-D5](../workflow/decisions.md) |

**에이전트가 받는 것** ([wf-D7](../workflow/decisions.md), 확정)
- 요청 원문
- 지시 파일 두 개(`environment.md` + `outputs.md`, 12줄)
- 단계 순서, 주의할 점, 검증 방법, gold는 주지 않습니다.
- 데이터 설명과 작업노트는 실험마다 켜는 설정이고, 기본은 끔입니다.

**규칙** [wf-D5](../workflow/decisions.md):
- 작업 구조(workflow)와 실행 설정(setup)을 나눕니다.
- 실험은 setup만 바꾸고 workflow는 고정합니다.
- R2는 예외로, workflow 자체를 비교하는 실험입니다.

## 2. 단계 정의: 다섯 단계 초안 (제안 [wf-P1](../workflow/proposals/README.md))

**모든 단계가 받는 것**: 요청 원문, 데이터 설명, 원본 데이터(free-text, tabular)
**앞 단계의 파일**은 뒤 단계에 읽기 전용으로 넘어갑니다.

| 단계 | 이름 | 하는 일 | 환자 | 남기는 파일 | 무엇으로 평가할 수 있나 | 상태 |
|---|---|---|---|---|---|---|
| 1 | Variable Specification | 연구 질문에 답하는 데 필요한 변수를 정하고 정의함 | 없음 | `variables.json` | 직접 채점하지 않음. 최종 표의 **열**로 드러남 | 제안 |
| 2 | Eligibility Criteria | 요청의 cohort를 변수와 기준값으로 된 선정·제외 기준으로 바꿈 | 없음 | `criteria.json` | 최종 표의 행으로 간접 평가. 직접 평가하려면 "GT 기준"이 따로 필요한데 아직 없음 | 제안 |
| 3 | Eligibility Data Extraction | 기준 판정에 필요한 값을 뽑음 | 전체 | `eligibility_data.csv` | 직접 평가하려면 "GT 기준 변수 table"이 필요한데 아직 없음 | 제안 |
| 4 | Cohort Selection | 기준을 값에 적용해 cohort를 정함 | 전체 | `cohort.json` (include / exclude / undecided와 사유) | 최종 표의 **행** | 제안 |
| 5 | Study Data Extraction | 연구 변수의 값을 뽑아 최종 표를 만듦 | cohort | `curated_data.csv` | 최종 표의 **셀** (Table F1) | 제안. 파일 다섯 개를 요구하는 것만 R2에 적용 중 |

**파일과 값 규칙** (제안 [wf-P2](../workflow/proposals/README.md))
- 날짜는 `YYYY-MM-DD`, 예/아니오는 `1/0`으로 씁니다.
- **빈칸은 "근거 없음", 0은 "근거가 있는 음성"**입니다.
- 기준은 정해진 연산자(`== != > >= < <= in`, `is null`, `and or not`, `days()`)로만 써서 그대로 실행할 수 있게 합니다.
- 단계 2는 단계 1의 변수 이름을 그대로 씁니다. 단계 5는 단계 3에서 뽑은 값을 그대로 옮깁니다.

**"단계(stage)"라는 말이 여러 뜻으로 쓰입니다.** 어느 이름을 남길지는 미정입니다. 아래 표의 출처는 다음과 같습니다:
- 첫 세 열: 다섯 단계 초안 원문에 적힌 대응
- 마지막 행: 혜원의 `failures.md`가 읽은 방식
- Codex track 열: 종권의 PR #2

| 다섯 단계 초안 (12-06) | 공통 규칙 PR #8 (11-27) | trunk `ab` workflow의 Stage A/B | 종권 Codex track (11-07) |
|---|---|---|---|
| 단계 1 + 2 | `define` | Stage A | `stage1` → `cohort_definition.json` |
| 단계 3 + 4 | `screen` | Stage B | `stage2` → `eligibility.jsonl` |
| 단계 5 | `collect` | Stage B | `stage2` → `cohort.csv`, `provenance.jsonl` |
| 따로 없음: 모든 단계 안에서 일어남 (혜원의 해석) | `map`, `check` | | `map`은 `stage1` 안에 있음, `check`는 없음 |

같은 말이 쓰이는 다른 곳도 있습니다:
- 코드의 `[[stage]]`: 세션 하나를 뜻합니다. Stage A/B가 이것으로 정의됩니다.
- PI S2 초안의 단계 1~6
- 현준의 예전 실험 "A"(select)와 "B"(extract)

## 3. 계획과 진행

| 항목 | 진행 | 다음 · 막힌 곳 |
|---|---|---|
| 다섯 단계 초안 승인 | 시작 전. 이미 세 곳에서 쓰는 중 | 종권이 작성자를 확인하고 정리해 제안 → PI 승인 |
| 초안의 "정할 것" 중 단계 쪽 3개(3 GT 형태, 5 원본 접근, 6 규칙 문법) | 제안만 있음 | 종권. 특히 5번: 단계 1·2가 원본을 볼지, 그걸 고정할지 실험 축으로 둘지 |
| PR #8 `stages.md`의 질문 3개: `map`이 따로인 단계인지, batch 처리가 정의에 들어가는지, S2에서 단계마다 무엇을 통과해야 하는지 | 답 없음 | 종권. 1번은 사실상 답이 나온 것으로 보임(추정): 혜원은 "`map`·`check`는 모든 단계 안에서 일어난다"고 읽고, 다섯 단계 초안은 `define`을 둘로 나눔. 기록으로 남겨야 함 |
| PR #8의 수용 시험: 저장된 Codex track 출력 하나를 계약 형식으로 바꿔 채점해 보기 | 시작 전 | 종권 |
| R2 결과로 단계별 파일이 실제로 나오는지 확인 | 실행 대기 (현준) | 끝나면 파일 다섯 개가 생기는지, 읽히는지 확인 (종권) |
| `gradual` 설정을 trunk에 올리기 | 시작 전 | 현준이 올리고 종권이 검토하면 `wf-2` 후보 |
| 단계별 추가 GT(기준, 기준 변수, 제외 사유) | 시작 전 | 누가 만들지 미정 (PI, 임상의) |
| 단계 구조 실험(S0/S1/S2: 순서를 얼마나 강제하나) | 시작 전 | plan of record의 Phase 4. R2의 `gradual_files`와 `gradual`이 각각 S0, S1에 가까움(추정) |
| Codex track(PR #2) 정리 | 보류 (11-11 이후 활동 없음) | 닫을지, 보관할지 (종권) |

**종권이 돌린 실험** (개인 폴더 `experiments/`, 카드로 옮기지 않음)

| 실험 | 언제 | 질문 | 상태와 알게 된 것 (수치 없이) |
|---|---|---|---|
| `001_baseline` | 11-07~11 | Codex와 로컬 Qwen으로 두 단계 파이프라인(`stage1` / `stage2` / `end_to_end`)이 돌아가나? | **일부 완료.**<br>• 작업의 절반가량은 평가 쪽이었음: 판정 모델 v1→v5, 완료 이어 하기(continuation)는 `check`가 아님.<br>• `stage1`은 여러 번 돌림. recall이 낮게 나온 데는 설정과 채점 방식 탓도 있었다는 감사 결과가 있음.<br>• 원본 탐색을 허용하자 메타데이터만 줄 때보다 변수 정의를 뚜렷이 더 찾았지만, 절대 수준은 여전히 낮음.<br>• 스키마 문서를 더해도 나아지지 않음(1회 비교).<br>• 전체 데이터 `stage2`는 최종 응답이 JSON이 아니거나 시간 초과가 많아 중단함. `end_to_end`는 시작 안 함. |
| `002_codex_select` | 11-21~22 | 현준의 Claude Code 변수 선택(실험 "A")을 Codex로 재현할 수 있나? 같은 요청, 같은 작업 지시, 같은 M1 채점을 씀 | **완료.**<br>• 지시를 `AGENTS.md`로 옮기고 같은 thread에서 이어 하게 하자 형식 실패가 없어짐.<br>• Claude Code보다 낮았고, 미리 정한 재현 기준을 넘지 못함.<br>• 차이를 CLI 탓으로 볼 수는 없음. 지시 전달 방식, 도구, API, 출력 상한, 이어 하기가 모두 다름. |
| `003_table_evaluation` | 12-13~14 | 다섯 단계 문서의 최종 표 평가를 저장된 trunk run 42개에 적용 | **완료.** 평가 컴포넌트의 일이라 [evaluation 페이지](../evaluation/README.md)와 [재채점 카드](../../experiments/2026-12-14-maintable-rescore/README.md)에 적음 |

## 4. 미정 · 충돌

| 질문 | 왜 정해야 하나 | 누가 |
|---|---|---|
| 단계 정의를 다섯 단계 초안으로 할지, PR #8의 `map…check`로 할지 | 세 사람이 이미 다섯 단계로 일하지만 결정 기록이 없음 | 종권이 제안하고 PI가 승인 |
| "단계"라는 이름 | 위 표처럼 같은 말이 여러 뜻으로 쓰임. README 용어집도 고쳐야 함 | 종권 |
| 단계 1·2의 원본 접근 | 지금은 모든 단계가 원본을 봄. PI의 S2 초안은 연구 정의 단계에 데이터 지도(`data_map.json`)만 줌 | 종권, 현준 |
| batch 처리 | Codex track `stage2`는 환자를 정해진 묶음으로 처리했지만, PI의 S2 초안은 "batch 없음" | 종권 |
| "GT를 준" 조건의 이름 | 비슷한 이름이 셋:<br>• `ab_gold_inputs`: B에 gold 변수와 기준을 줌<br>• 다섯 단계 문서 4.5절: 단계 5만, GT cohort와 GT 열을 줌<br>• 재채점의 "GT 열 제공" | 종권, 혜원 |
| `role` 필드 | 다섯 단계 초안의 `variables.json`에는 `role`이 있음. 출력 계약 초안은 이를 요구하면 "요청이 바뀌므로 조건"이라고 경고함 | 종권, 현준 |

## 요청
Claude가 자료를 보고 적은 요청 초안입니다. 종권 확인 전입니다.
- → evaluation: 다섯 단계 문서의 평가 설계(4장)는 평가 컴포넌트 초안으로 옮겼습니다([table-evaluation.md](../evaluation/proposals/table-evaluation.md)). 그 구현인 PR #16을 검토해 주세요.
- → evaluation: 요약 표에 표 단위 평가 결과가 어디 있는지 안내하는 한 줄을 넣었습니다(`wip/jayg996/evaluation/report-note`, trial 시연). 검토하고 병합해 주세요.
- → skeleton: `gradual` 설정과 단계 지시 템플릿을 trunk에 올려 주세요. 다섯 단계 초안과 맞는지 workflow 쪽에서 검토합니다.

## 최근 결정 (자동)
<!-- ws:decisions -->
- 2026-12-13 [wf-D8] (현준 쪽 기록) R2 workflow `gradual`, `gradual_files`: 한 세션, 요청 원문, 데이터 설명 없음. 다섯 단계 파일 다섯 개(`variables.json`, `criteria.json`, `eligibility_data.csv`, `cohort.json`, `curated_data.csv`)를 요구함. 단계와 파일 형식은 12-06 다섯 단계 초안([wf-P1])에서 가져옴. 중간 파일 넷은 있는지, 읽히는지만 확인함 (commit b0c9da9, 현준 로컬 브랜치 `feat/gradual_workflow_output`, trunk 밖) · 실행 중(Slurm 대기), **종권 확인 전**
- 2026-11-30 [wf-D7] (현준 쪽 기록) 에이전트 지시 파일은 `environment.md`와 `outputs.md`(12줄)뿐. 데이터 설명과 작업노트는 실험마다 켜는 설정이고 기본은 끔 (commit 28a68c8, 1fd9d3a) · 유효
- 2026-11-30 [wf-D6] wf-1 (현준 쪽 기록, 팀 논의 후): 기본 workflow는 `vanilla`. 한 세션에 요청 원문을 그대로 주고, `curated_data.csv` 하나만 받음(mode `table`). 같은 날 PR #10이 `single`을 기본으로 했다가 바꿈 (commit 3e46f94, PR #13 merge f2d2857) · 유효
<!-- /ws:decisions -->

## 이 컴포넌트를 쓰는 실험 (자동)
<!-- ws:used-by -->
| 실험 | 쓰는 버전 | 상태 |
|---|---|---|
| [2026-12-14-maintable-rescore-pinned](../../experiments/2026-12-14-maintable-rescore-pinned/README.md) | `wf-1` | dropped |
| [2026-12-14-maintable-rescore](../../experiments/2026-12-14-maintable-rescore/README.md) | `wf-1` | concluded |
| [2026-12-13-temperature](../../experiments/2026-12-13-temperature/README.md) | `wf-1` | planned |
| [2026-12-13-gradual](../../experiments/2026-12-13-gradual/README.md) | `gradual @23d9efa 현준 로컬 브랜치 (trunk 밖)` | active |
| [2026-11-30-qwen38-baseline](../../experiments/2026-11-30-qwen38-baseline/README.md) | `wf-1` | concluded |
| [2026-11-26-harness-x-model](../../experiments/2026-11-26-harness-x-model/README.md) | `wf-1` | planned |
<!-- /ws:used-by -->

## 변형본 (자동)
<!-- ws:variants -->
_없음_
<!-- /ws:variants -->

## 원문과 파일
- [proposals/five-stages.md](proposals/five-stages.md): 다섯 단계 초안 요약.
  - 원문 "데이터 큐레이션 5단계와 평가 설계"(12-06)는 종권 폴더에 `stage_definition.html`로 있습니다.
  - git에 올라가 있지 않습니다(untracked).
- [proposals/stages.md](proposals/stages.md): 공통 규칙 PR #8의 stage, mode, structure
- 종권 Codex track: PR #2 본문과 종권 폴더의 보고서
  - `experiment_setup_explained.html`
  - `stage1_harness_audit_report.html`
  - `icc_stage1_codex_replication.html`
  - 002의 스크립트(`scripts/`)는 commit 전입니다.
- `configs/workflow/*.toml`, `src/medcurate/templates/`: 지금 쓰는 workflow와 지시 파일
- [decisions.md](decisions.md) · [interface.md](interface.md) · [proposals/](proposals/README.md)
