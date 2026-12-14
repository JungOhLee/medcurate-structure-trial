# 상태 (STATUS)

자동 생성: 2026-12-14 07:42 · `ws status` · 손으로 고치지 말 것. 결과 수치는 넣지 않음 (진행 상황과 브랜치만).

- 기준(main): `7ab7473 2026-12-14 07:41 README 용어(단계, round, M1~M3)와 PI 요청, TRIAL에 12-14 피드백 반영 내용, 자동 표 갱신`
- 마지막 동기화: 2026-12-14 07:42

## 주의

- 노트북 브랜치 `lap/hyeonjun1882/debug-sample` 거부됨: data-file×1 (격리 보관, 담당자 확인)
- GitHub `main`에 허브에 없는 commit이 push됨 → `refs/stray/20261214-0025-main`에 보관하고 덮어씀 (PI가 확인 후 `land/`로 다시 올리거나 버리고, ref를 지움)

## 컴포넌트

| 컴포넌트 | 담당 | 버전 | 상태 | 마지막 검토 | 변형본 |
|---|---|---|---|---|---|
| 실험 뼈대 (skeleton) | 현준 | `sk-2` | active | 2026-12-14 | 0 |
| 작업 흐름 · 단계 정의 (workflow) | 종권 | `wf-1` | active | 2026-12-14 | 0 |
| 평가 · 오류 분류 (evaluation) | 혜원 | `ev-1` | active | 2026-12-14 | 1 |

## 실험

| 실험 | 담당 | 종류 | 상태 | base epoch | 쓰는 버전 | 진행 | 마지막 실행 |
|---|---|---|---|---|---|---|---|
| 2026-12-14-maintable-rescore-pinned | 종권 | rescore | dropped | base-2026-11-30 | skeleton=sk-1, workflow=wf-1, evaluation=ev-1 / candidate/jayg996/evaluation/maintable@163903a65508 | 0/2 cell 완료 |  |
| 2026-12-14-maintable-rescore | 종권 | rescore | concluded | base-2026-11-30 | skeleton=sk-1, workflow=wf-1, evaluation=ev-1 / ev-1+jayg996-maintable.1 | 0/2 cell 완료 |  |
| 2026-12-13-temperature | 현준 | run | planned | base-2026-12-13 | skeleton=sk-2, workflow=wf-1, evaluation=ev-1 | 0/18 cell 완료 |  |
| 2026-12-13-gradual | 현준 | run | active | base-2026-12-13 | skeleton=sk-2, workflow=gradual @23d9efa 현준 로컬 브랜치 (trunk 밖), evaluation=ev-1 | 0/6 cell 완료 |  |
| 2026-11-30-qwen38-baseline | 현준 | run | concluded | base-2026-11-30 | skeleton=sk-1, workflow=wf-1, evaluation=ev-1 | 9/9 cell 완료 | 2026-11-30 |
| 2026-11-26-harness-x-model | 현준 | run | planned | base-2026-12-13 | skeleton=sk-2, workflow=wf-1, evaluation=ev-1 | 0/9 cell 완료 |  |

카드로 옮기지 않은 실험: `experiments/ablation_qwen38.toml`, `experiments/smoke.toml`

## 진행 중인 작업 (브랜치)

| 브랜치 | 작성자 | 출처 | 건드린 곳 | main 대비 | 마지막 commit | 메시지 |
|---|---|---|---|---|---|---|
| `candidate/jayg996/evaluation/maintable` | 종권 | 고정 후보 | - | +0 / -16 | 2026-12-14 | [sim] 표 단위 평가 (PR #16 내용 그대로): src/medcurate/evaluation/, bi |
| `lap/mandiehyewon/failure-codes` | 혜원 | 노트북 | evaluation | +1 / -11 | 2026-12-14 | [sim] 오류 분류 코드 목록 초안 (노트북, 작업 중) |
| `wip/hyeonjun1882/skeleton/manifest-stamp` | 현준 | 워크스테이션 | skeleton | +1 / -11 | 2026-12-14 | [sim] manifest 기록 초안 (작업 중) |
| `wip/jayg996/evaluation/report-note` | 종권 | 워크스테이션 | evaluation | +1 / -12 | 2026-12-14 | [sim] report.py 요약에 표 단위 평가 위치 안내 (agent가 직접 수정) |

## 변형본과 후보

| id | 컴포넌트 | 작성자 | 상태 | 쓰는 실험 |
|---|---|---|---|---|
| `ev-1+jayg996-maintable.1` | evaluation | 종권 | trial | 2026-12-14-maintable-rescore |
| `candidate/jayg996/evaluation/maintable@163903a65508` | evaluation | 종권 | 고정 후보 (등록 안 됨) | 2026-12-14-maintable-rescore-pinned |

## 열린 요청

| 보낸 곳 | 받는 곳 | 내용 |
|---|---|---|
| 평가 · 오류 분류 (evaluation) | 실험 뼈대 (skeleton) | `events.py`의 신호 정의를 오류 코드에 맞춰 주세요. 예를 들어 `PRC-LOOP`는 연속 3회, `PRC-ERRRUN`은 연속 5회 실패입니다. 신호 이름이 바뀌면 이미 채점한 run을 재채점해야 합니다. |
| 평가 · 오류 분류 (evaluation) | 작업 흐름 · 단계 정의 (workflow) | 다섯 단계 초안(wf-P1)을 정리해 PI 승인을 받아 주세요. 실패 귀속 규칙(ev-P7)과 평가 가능 항목(workflow/interface.md)이 모두 이 단계 번호를 씁니다. |
| 실험 뼈대 (skeleton) | 작업 흐름 · 단계 정의 (workflow) | R2 `gradual`, `gradual_files` 설정과 단계 지시 템플릿이 현준 로컬 브랜치(`feat/gradual_workflow_output`)에만 있습니다. trunk에 올리면 workflow 경로라 종권의 검토가 필요합니다. 그 기준이 되는 다섯 단계 초안(wf-P1)을 정리해 PI 승인을 받아 주세요. |
| 실험 뼈대 (skeleton) | 작업 흐름 · 단계 정의 (workflow) | 코드의 `[[stage]]`(세션 하나)와 다섯 단계 초안의 "단계"가 같은 단어입니다. 어느 쪽 이름을 바꿀지 정해 주세요. |
| 실험 뼈대 (skeleton) | 평가 · 오류 분류 (evaluation) | `events.py` 실패 신호의 정의가 오류 코드와 다릅니다. 예를 들어 반복 명령을 여기서는 "전체에서 3회 이상"으로 세지만 `PRC-LOOP`는 "연속 3회"입니다. 코드 쪽 정의를 정해 주시면 신호를 그에 맞출 수 있습니다. |
| 실험 뼈대 (skeleton) | 평가 · 오류 분류 (evaluation) | Round 1 trace 분석(현준 노트)을 관찰 실패 목록에 합쳐 주세요. 노트에 환자 정보가 있어서 원문은 옮기지 않고 항목만 넘깁니다. |
| 작업 흐름 · 단계 정의 (workflow) | 평가 · 오류 분류 (evaluation) | 다섯 단계 문서의 평가 설계(4장)는 평가 컴포넌트 초안으로 옮겼습니다(table-evaluation.md). 그 구현인 PR #16을 검토해 주세요. |
| 작업 흐름 · 단계 정의 (workflow) | 평가 · 오류 분류 (evaluation) | 요약 표에 표 단위 평가 결과가 어디 있는지 안내하는 한 줄을 넣었습니다(`wip/jayg996/evaluation/report-note`, trial 시연). 검토하고 병합해 주세요. |
| 작업 흐름 · 단계 정의 (workflow) | 실험 뼈대 (skeleton) | `gradual` 설정과 단계 지시 템플릿을 trunk에 올려 주세요. 다섯 단계 초안과 맞는지 workflow 쪽에서 검토합니다. |

## 최근 결정

| 날짜 | 어디 | 결정 |
|---|---|---|
| 2026-12-13 | 프로젝트 | 저장소 구조는 A안: 워크스테이션 허브(shared/repo.git) + GitHub 중계. 컴포넌트와 담당: 실험 뼈대 hyeonjun1882, workflow jayg996, 평가·오류 분류 mandiehyewon. PI는 JungOhLee · … |
| 2026-12-13 | 프로젝트 | 기본 설정 묶음 base-2026-12-13 (epochs.toml). 승인 절차가 생기기 전이라 PI 확인이 필요함 (merge 944ff99) |
| 2026-12-13 | workflow | [wf-D8] (현준 쪽 기록) R2 workflow `gradual`, `gradual_files`: 한 세션, 요청 원문, 데이터 설명 없음. 다섯 단계 파일 다섯 개(`variables.json`, `criteria.json`, `eligibi… |
| 2026-12-13 | skeleton | [sk-D9] sk-2: 모든 harness의 모든 요청에 temperature 0. model config의 `sampling`을 host proxy와 Codex bridge가 넣음 (PR #14 merge 944ff99) · 유효, **GPU로 … |
| 2026-12-13 | skeleton | [sk-D14] Codex 0.162.1을 전역 npm이 아닌 로컬 도구 설치로 고정함. 공용 계정에서 누가 전역으로 업그레이드하면 모든 Codex cell이 깨지기 때문 (README) · 유효 |
| 2026-12-13 | skeleton | [sk-D13] R2(gradual)는 Round 1의 기준 cell과 비교하려고 sampling만 Round 1처럼 서버 기본값으로 두고, 나머지는 `base-2026-12-13`을 따름. temperature 실험은 R2 다음으로 미룸 (comm… |
| 2026-12-13 | skeleton | [sk-D12] 이름을 정함: "R2"는 단계별 산출물을 쓰게 하는 workflow 실험이고, temperature 실험은 번호 없는 별도 실험임. `harness_x_model`의 cell 0·3·6만 돌리려던 계획은 temperature 실험(1… |
| 2026-12-13 | skeleton | [sk-D11] PR #14는 GPU smoke 없이 병합하고, 다음 실행의 첫 repeat가 smoke를 대신함. Codex의 compaction 알림은 오류가 아니라 compaction으로 셈 (commit d34ad39, 2aa0c15) · 유효 |

## 동기화

- 마지막 동기화: 2026-12-14 07:42
- 가져온 노트북 브랜치: 0개 · 병합: 0개 · 거부: 1개
- 오류: 없음
