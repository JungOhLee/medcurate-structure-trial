# med-curation-agent

> **구조 시험용(trial) 저장소입니다.** 무엇이 실제 자료이고 무엇이 시험용으로 꾸민 것인지는 [TRIAL.md](TRIAL.md)를 먼저 읽어 주세요.

코딩 에이전트(Claude Code, Codex, OpenCode)가 로컬 LLM(Qwen3.8-27B, Gemma 4 31B, GLM-5.2)으로 병원 원자료 표에서 연구용 데이터셋을 만듭니다. 그 결과를 임상의가 만든 gold cohort와 비교해, 에이전트가 어디서 어떻게 실패하는지 분석합니다.

## 연구 질문
1. harness와 로컬 모델에 따라 큐레이션 결과가 어떻게 달라지나? (본 실험 `harness-x-model`)
2. 설정(context, work notes, thinking, subagents, 시간 예산)을 하나씩 바꾸면 결과가 어떻게 바뀌나?
3. 에이전트는 어느 단계(stage)에서, 왜 실패하나? (오류 분류)

## 컴포넌트
각 부분에는 담당자 한 명과 버전이 있습니다. 이름을 누르면 그 페이지 맨 위에서 세 가지를 볼 수 있습니다: **한눈에**(지금 기준, 진행 중인 것, 막힌 곳), **지금 정의** 표(무엇이 정해졌고 근거가 무엇인지), **계획과 진행** 표(어디까지 했고 다음은 무엇인지).

<!-- ws:components -->
| 컴포넌트 | 무엇을 정하나 | 담당 | 버전 | 상태 | 마지막 검토 |
|---|---|---|---|---|---|
| [실험 뼈대 (skeleton)](components/skeleton/README.md) | baseline 설정, 실험 축과 우선순위, 에피소드 실행 방식(harness · sandbox · serving), 실행 기록 | 현준 | `sk-2` | active | 2026-12-14 |
| [작업 흐름 · 단계 정의 (workflow)](components/workflow/README.md) | 큐레이션을 어떤 단계로 나누고 단계마다 무엇을 남기나, 실험에 쓰는 작업 구조(workflow), 에이전트가 받는 문서 | 종권 | `wf-1` | active | 2026-12-14 |
| [평가 · 오류 분류 (evaluation)](components/evaluation/README.md) | 무엇을 어떻게 채점하나(대표 지표 포함), 실패를 어떻게 분류하고 어느 단계에 귀속하나, 결과를 어떻게 보고하나 | 혜원 | `ev-1` | active | 2026-12-14 |
<!-- /ws:components -->

## 실험
<!-- ws:experiments -->
| 실험 | 질문 | 담당 | 종류 | 상태 |
|---|---|---|---|---|
| [2026-12-14-maintable-rescore-pinned](experiments/2026-12-14-maintable-rescore-pinned/README.md) | 표 단위 평가를 더하면 환자 단위 채점에서 보이지 않던 실패가 보이나? | 종권 | rescore | dropped |
| [2026-12-14-maintable-rescore](experiments/2026-12-14-maintable-rescore/README.md) | 표 단위 평가를 더하면 환자 단위 채점에서 보이지 않던 실패가 보이나? | 종권 | rescore | concluded |
| [2026-12-13-temperature](experiments/2026-12-13-temperature/README.md) | 기준 설정의 temperature 0과 모델별 권장 sampling 가운데 무엇을 쓸까? temperature 0이면 repeat가 거의 같아지나? | 현준 | run | planned |
| [2026-12-13-gradual](experiments/2026-12-13-gradual/README.md) | 에이전트에게 다섯 단계 파일 다섯 개를 쓰게 하면(순서 지시가 있을 때와 없을 때) vanilla와 비교해 결과와 실패 양상이 달라지나? | 현준 | run | active |
| [2026-11-30-qwen38-baseline](experiments/2026-11-30-qwen38-baseline/README.md) | Qwen3.8-27B에서 harness마다 vanilla 기본 설정의 결과는 어떻고, 데이터 설명과 subagents를 바꾸면 달라지나? | 현준 | run | concluded |
| [2026-11-26-harness-x-model](experiments/2026-11-26-harness-x-model/README.md) | 같은 workflow(vanilla)에서 harness와 로컬 모델에 따라 큐레이션 결과와 실패 양상이 어떻게 달라지나? | 현준 | run | planned |
<!-- /ws:experiments -->

카드로 아직 옮기지 않은 실험은 [experiments/README.md](experiments/README.md)에 있습니다. cell 진행 상황, 작업 중인 브랜치, 열린 요청은 워크스테이션의 `shared/STATUS.md`에 자동으로 모입니다. GitHub에서는 [`status` 브랜치](https://github.com/JungOhLee/medcurate-structure-trial/blob/status/STATUS.md)로 볼 수 있습니다.

## 지금 기준
- 기본 설정: `base-2026-12-13` = `sk-2` + `wf-1` + `ev-1` ([epochs.toml](epochs.toml))
- 프로젝트 결정: [docs/decisions.md](docs/decisions.md). 컴포넌트별 결정은 각 페이지의 `decisions.md`에 있습니다.
- 합의 대기 중인 공통 규칙(PR #8 초안 다섯 장)은 해당 컴포넌트의 `proposals/`와 [docs/proposals/](docs/proposals/)에 있습니다.

## PI에게 열린 요청
- **대표 지표를 정해 주세요.** 후보는 성공 기준 S(PR #8)와 Table F1(다섯 단계 문서)입니다. 지금 요약 표에는 대표 지표가 없습니다: [evaluation 5절](components/evaluation/README.md#5-미정--충돌-결정-기록-없음)
- **다섯 단계 초안을 팀의 단계 정의로 승인할지 정해 주세요.** 이미 세 사람이 쓰고 있지만 결정 기록이 없습니다: [workflow 2절](components/workflow/README.md#2-단계-정의-다섯-단계-초안-제안-wf-p1)
- **오류 분류 코드(`exp/reliability`)를 trunk로 옮길지, 채점 코드를 누가 맡을지 정해 주세요.** 지금 trunk 실험은 신호 개수만 남기고, 채점기가 둘(trunk, PR #16)입니다.
- **기준 cell과 GPU 예산을 정해 주세요.** 주 실험, temperature, ablation이 여기에 달려 있습니다: [skeleton 3절](components/skeleton/README.md#3-미정--충돌)
- 임상의에게 물을 질문 12개를 전달해 주세요(evaluation 5절 아래).
- 두 "plan of record"를 하나로 정리해 주세요: [docs/open/reliability-track.md](docs/open/reliability-track.md)
- `base-2026-12-13`을 확인해 주세요. 이 설정은 승인 절차가 생기기 전에 병합되었습니다.
- 수정본 방식(trunk 등록 변형본 vs commit 고정 후보)을 정해 주세요: [trial/variant-choice.md](trial/variant-choice.md)

## 용어
| 말 | 뜻 | 예 |
|---|---|---|
| 컴포넌트 | 담당자와 버전이 있는 부분 | `evaluation` (`ev-1`) |
| 실험 | 카드 하나와 matrix 하나 | `2026-11-30-qwen38-baseline` |
| cell | matrix의 한 점(설정 조합 하나) | claude_code × qwen38 |
| run | cell 하나를 한 번 띄운 것(Slurm job 하나, 같은 설정의 episode 묶음) | `…_c0_job236461` |
| episode | 에이전트의 시도 한 번(repeat 하나) | repeat 2/3 |
| 단계 (stage) | 큐레이션 작업 단위. 지금 쓰는 안은 다섯 단계 초안(단계 1 Variable Specification … 단계 5 Study Data Extraction), 승인 전. PR #8의 `map…check`, Codex track `stage1/2`, `ab`의 Stage A/B와의 대응은 [workflow 페이지](components/workflow/README.md) | 단계 3 = Eligibility Data Extraction |
| mode | episode 하나가 맡는 stage 묶음 | `curate`, `table` |
| M1 / M2 / M3 | 변수 / 환자 / 값 채점. 문서마다 정의가 조금씩 달라 [evaluation 페이지](components/evaluation/README.md) 5절에 정리 | 지금 도는 것은 M2(환자)뿐 |
| structure | 순서를 누가 지키나 | S0 자유, S1 문서로 지시, S2 harness가 강제 |
| base epoch | 기본 설정 묶음. 앞으로는 PI가 승인함(지금 두 개는 승인 절차 전에 정해짐) | `base-2026-12-13` |
| 변형본 | 담당자가 아닌 사람도 만들 수 있는 다른 버전 | `ev-1+jayg996-maintable.1` |
| phase | plan of record의 단계 이름(id로는 쓰지 않음) | Phase 2 |

다음 말은 쓰지 않습니다.
- **round**: base epoch나 실험 id로 대신합니다. 예: "round 2 설정" → `base-2026-12-13`. 지금까지 부르던 이름은 Round 1 = `2026-11-30-qwen38-baseline`, R2 = `2026-12-13-gradual`입니다. 다만 PR #14의 "Round-2 settings"는 R2 실험이 아니라 `base-2026-12-13`을 뜻합니다.
- **실험 1/2, 실험 A/B**: 이미 서로 다른 세 가지 뜻으로 쓰이고 있습니다.

## 어디서 시작하나
- **사람**: 이 README → STATUS → 맡은 컴포넌트 페이지 → 실험 카드
- **AI 에이전트**: [AGENTS.md](AGENTS.md). `CLAUDE.md`는 이 파일을 불러오기만 합니다.
- **새로 합류했거나 처음 작업할 때**: [CONTRIBUTING.md](CONTRIBUTING.md)
- **코드 설치와 실행 방법**: [docs/usage.md](docs/usage.md) (이전 README)
