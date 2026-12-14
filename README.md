# med-curation-agent

> **구조 시험용(trial) 저장소입니다.** 무엇이 실제 자료이고 무엇이 시험용으로 꾸민 것인지는 [TRIAL.md](TRIAL.md)를 먼저 읽어 주세요.

코딩 에이전트(Claude Code, Codex, OpenCode)가 로컬 LLM(Qwen3.8-27B, Gemma 4 31B, GLM-5.2)으로 병원 원자료 표 6개에서 연구용 데이터셋을 만듭니다. 그 결과를 임상의가 만든 gold cohort와 비교해, 에이전트가 어디서 어떻게 실패하는지 분석합니다.

## 연구 질문
1. harness와 로컬 모델에 따라 큐레이션 결과가 어떻게 달라지나? (본 실험 `harness-x-model`)
2. 설정(context, work notes, thinking, subagents, 시간 예산)을 하나씩 바꾸면 결과가 어떻게 바뀌나?
3. 에이전트는 어느 단계(stage)에서, 왜 실패하나? (오류 분류)

## 컴포넌트
각 부분에는 담당자 한 명과 버전이 있습니다. 이름을 누르면 그 부분의 결정, 현재 상태, 다음 할 일, 요청을 볼 수 있습니다.

<!-- ws:components -->
| 컴포넌트 | 무엇을 정하나 | 담당 | 버전 | 상태 | 마지막 검토 |
|---|---|---|---|---|---|
| [실험 뼈대 (skeleton)](components/skeleton/README.md) | 에피소드를 어떻게 돌리나. harness, sandbox, 모델 serving, 실험 matrix와 cell, 실행 기록 | 현준 | `sk-2` | active | 2026-12-13 |
| [작업 흐름 · 단계 정의 (workflow)](components/workflow/README.md) | 과제의 일반 작업 흐름(stage · mode · structure)과 그에 따른 평가 가능 항목 목록, 에이전트가 받는 문서 | 종권 | `wf-1` | active | 2026-11-30 |
| [평가 · 오류 분류 (evaluation)](components/evaluation/README.md) | 채점 방법, 오류 분류 체계, 보고 방식(지표, 분모, 평균) | 혜원 | `ev-1` | active | 2026-12-14 |
<!-- /ws:components -->

## 실험
<!-- ws:experiments -->
| 실험 | 질문 | 담당 | 종류 | 상태 |
|---|---|---|---|---|
| [2026-12-14-maintable-rescore-pinned](experiments/2026-12-14-maintable-rescore-pinned/README.md) | 표 단위 평가를 더하면 환자 단위 채점에서 보이지 않던 실패가 보이나? | 종권 | rescore | planned |
| [2026-12-14-maintable-rescore](experiments/2026-12-14-maintable-rescore/README.md) | 표 단위 평가를 더하면 환자 단위 채점에서 보이지 않던 실패가 보이나? | 종권 | rescore | planned |
| [2026-11-30-qwen38-baseline](experiments/2026-11-30-qwen38-baseline/README.md) | Qwen3.8-27B에서 harness마다 vanilla 기본 설정의 결과는 어떻고, 데이터 설명과 subagents를 바꾸면 달라지나? | 현준 | run | concluded |
| [2026-11-26-harness-x-model](experiments/2026-11-26-harness-x-model/README.md) | 같은 workflow(vanilla)에서 harness와 로컬 모델에 따라 큐레이션 결과와 실패 양상이 어떻게 달라지나? | 현준 | run | planned |
<!-- /ws:experiments -->

카드로 아직 옮기지 않은 실험은 [experiments/README.md](experiments/README.md)에 있습니다. cell 진행 상황, 작업 중인 브랜치, 열린 요청은 워크스테이션의 `shared/STATUS.md`에 자동으로 모입니다. GitHub에서는 [`status` 브랜치](https://github.com/JungOhLee/medcurate-structure-trial/blob/status/STATUS.md)로 볼 수 있습니다.

## 지금 기준
- 기본 설정: `base-2026-12-13` = `sk-2` + `wf-1` + `ev-1` ([epochs.toml](epochs.toml))
- 프로젝트 결정: [docs/decisions.md](docs/decisions.md). 컴포넌트별 결정은 각 페이지의 `decisions.md`에 있습니다.
- 합의 대기 중인 공통 규칙(PR #8 초안 다섯 장)은 해당 컴포넌트의 `proposals/`와 [docs/proposals/](docs/proposals/)에 있습니다.

## PI에게 열린 요청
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
| stage | 작업 단위 | map, define, screen, collect, check |
| mode | episode 하나가 맡는 stage 묶음 | `curate`, `table` |
| structure | 순서를 누가 지키나 | S0 자유, S1 문서로 지시, S2 harness가 강제 |
| base epoch | PI가 승인한 기본 설정 묶음 | `base-2026-12-13` |
| 변형본 | 담당자가 아닌 사람도 만들 수 있는 다른 버전 | `ev-1+jayg996-maintable.1` |
| phase | plan of record의 단계 이름(id로는 쓰지 않음) | Phase 2 |

다음 말은 쓰지 않습니다.
- **round**: base epoch나 실험 id로 대신합니다. 예: "round 2 설정" → `base-2026-12-13`
- **실험 1/2, 실험 A/B**: 이미 서로 다른 세 가지 뜻으로 쓰이고 있습니다.

## 어디서 시작하나
- **사람**: 이 README → STATUS → 맡은 컴포넌트 페이지 → 실험 카드
- **AI 에이전트**: [AGENTS.md](AGENTS.md). `CLAUDE.md`는 이 파일을 불러오기만 합니다.
- **새로 합류했거나 처음 작업할 때**: [CONTRIBUTING.md](CONTRIBUTING.md)
- **코드 설치와 실행 방법**: [docs/usage.md](docs/usage.md) (이전 README)
