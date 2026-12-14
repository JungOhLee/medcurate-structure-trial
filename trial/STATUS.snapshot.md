# 상태 (STATUS) — 2026-12-14 스냅숏 (trial용 복사본. 최신은 `status` 브랜치)

자동 생성: 2026-12-14 00:27 · `ws status` · 손으로 고치지 말 것. 결과 수치는 넣지 않음 (진행 상황과 브랜치만).

- 기준(main): `fd10dab 2026-12-14 00:27 ws status: no pipe characters inside table cells`
- 마지막 동기화: 2026-12-14 00:26

## 주의

- 노트북 브랜치 `lap/hyeonjun1882/debug-sample` 거부됨: data-file×1 (격리 보관, 담당자 확인)
- GitHub `main`에 허브에 없는 commit이 push됨 → `refs/stray/20261214-0025-main`에 보관하고 덮어씀 (PI가 확인 후 `land/`로 다시 올리거나 버리고, ref를 지움)

## 컴포넌트

| 컴포넌트 | 담당 | 버전 | 상태 | 마지막 검토 | 변형본 |
|---|---|---|---|---|---|
| 실험 뼈대 (skeleton) | 현준 | `sk-2` | active | 2026-12-13 | 0 |
| 작업 흐름 · 단계 정의 (workflow) | 종권 | `wf-1` | active | 2026-11-30 | 0 |
| 평가 · 오류 분류 (evaluation) | 혜원 | `ev-1` | active | 2026-12-14 | 1 |

## 실험

| 실험 | 담당 | 종류 | 상태 | base epoch | 쓰는 버전 | 진행 | 마지막 실행 |
|---|---|---|---|---|---|---|---|
| 2026-12-14-maintable-rescore-pinned | 종권 | rescore | planned | base-2026-11-30 | skeleton=sk-1, workflow=wf-1, evaluation=ev-1|candidate/jayg996/evaluation/maintable@163903a65508 | 0/2 cell 완료 |  |
| 2026-12-14-maintable-rescore | 종권 | rescore | planned | base-2026-11-30 | skeleton=sk-1, workflow=wf-1, evaluation=ev-1|ev-1+jayg996-maintable.1 | 0/2 cell 완료 |  |
| 2026-11-30-qwen38-baseline | 현준 | run | concluded | base-2026-11-30 | skeleton=sk-1, workflow=wf-1, evaluation=ev-1 | 9/9 cell 완료 | 2026-11-30 |
| 2026-11-26-harness-x-model | 현준 | run | planned | base-2026-12-13 | skeleton=sk-2, workflow=wf-1, evaluation=ev-1 | 0/9 cell 완료 |  |

카드로 옮기지 않은 실험: `experiments/ablation_qwen38.toml`, `experiments/smoke.toml`, `experiments/temperature.toml`

## 진행 중인 작업 (브랜치)

| 브랜치 | 작성자 | 출처 | 건드린 곳 | main 대비 | 마지막 commit | 메시지 |
|---|---|---|---|---|---|---|
| `candidate/jayg996/evaluation/maintable` | 종권 | 고정 후보 | - | +0 / -10 | 2026-12-14 | [sim] 표 단위 평가 (PR #16 내용 그대로): src/medcurate/evaluation/, bi |
| `lap/mandiehyewon/failure-codes` | 혜원 | 노트북 | evaluation | +1 / -5 | 2026-12-14 | [sim] 오류 분류 코드 목록 초안 (노트북, 작업 중) |
| `wip/hyeonjun1882/skeleton/manifest-stamp` | 현준 | 워크스테이션 | skeleton | +1 / -5 | 2026-12-14 | [sim] manifest 기록 초안 (작업 중) |
| `wip/jayg996/evaluation/report-note` | 종권 | 워크스테이션 | evaluation | +1 / -6 | 2026-12-14 | [sim] report.py 요약에 표 단위 평가 위치 안내 (agent가 직접 수정) |

## 변형본과 후보

| id | 컴포넌트 | 작성자 | 상태 | 쓰는 실험 |
|---|---|---|---|---|
| `ev-1+jayg996-maintable.1` | evaluation | 종권 | trial | 2026-12-14-maintable-rescore |
| `candidate/jayg996/evaluation/maintable@163903a65508` | evaluation | 종권 | 고정 후보 (등록 안 됨) | 2026-12-14-maintable-rescore-pinned |

## 열린 요청

| 보낸 곳 | 받는 곳 | 내용 |
|---|---|---|
| 평가 · 오류 분류 (evaluation) | 실험 뼈대 (skeleton) | `events.py` 실패 신호의 id를 오류 분류 코드와 맞춰 주세요. 신호 이름이 바뀌면 이미 채점한 run을 재채점해야 합니다. |
| 평가 · 오류 분류 (evaluation) | 작업 흐름 · 단계 정의 (workflow) | 평가 가능 항목 목록(workflow/interface.md)을 확정해 주세요. 그 표가 `ev-2` 채점 범위입니다. |
| 실험 뼈대 (skeleton) | 작업 흐름 · 단계 정의 (workflow) | 코드의 `[[stage]]`(세션 단계)와 규칙 초안의 stage(작업 단위: map, define, screen, collect, check)가 같은 단어를 씁니다. 어느 쪽 이름을 바꿀지 정해 주세요. |
| 실험 뼈대 (skeleton) | 평가 · 오류 분류 (evaluation) | `events.py`의 실패 신호 id를 오류 분류 체계(failures 초안)의 코드와 맞출지, 실패 신호를 평가 쪽으로 옮길지 정해 주세요. |
| 작업 흐름 · 단계 정의 (workflow) | 평가 · 오류 분류 (evaluation) | 요약 표에 표 단위 평가 결과 위치를 안내하는 한 줄을 넣었습니다(`wip/jayg996/evaluation/report-note`). 검토하고 병합해 주세요. |
| 작업 흐름 · 단계 정의 (workflow) | 평가 · 오류 분류 (evaluation) | interface.md의 평가 가능 항목 초안을 검토해 주세요. 특히 `table` mode에서 trace로만 판단하는 항목을 봐 주세요. |

## 최근 결정

| 날짜 | 어디 | 결정 |
|---|---|---|
| 2026-12-13 | 프로젝트 | 저장소 구조는 A안: 워크스테이션 허브(shared/repo.git) + GitHub 중계. 컴포넌트와 담당: 실험 뼈대 hyeonjun1882, workflow jayg996, 평가·오류 분류 mandiehyewon. PI는 JungOhLee · … |
| 2026-12-13 | 프로젝트 | 기본 설정 묶음 base-2026-12-13 (epochs.toml). 승인 절차가 생기기 전이라 PI 확인이 필요함 (merge 944ff99) |
| 2026-12-13 | skeleton | sk-2: 모든 harness의 모든 요청에 temperature 0, repeat을 차례로 실행하고 repeat별 사용량 기록, 호출당 출력 32k (merge 944ff99) → epoch base-2026-12-13 |
| 2026-11-30 | 프로젝트 | 기본 설정 묶음 base-2026-11-30 (epochs.toml). 승인 절차가 생기기 전 (merge f2d2857) |
| 2026-11-30 | workflow | wf-1: 기본 workflow는 vanilla. 한 세션, 요청 그대로, curated_data.csv만 받음 (commit 3e46f94) |
| 2026-11-30 | workflow | vanilla의 에이전트 문서는 environment.md와 outputs.md만. 데이터 설명은 work notes처럼 켜고 끄는 설정 (commit 28a68c8) |
| 2026-11-30 | skeleton | 세 모델을 vLLM 0.33.0 환경 하나에서 serving, proxy가 Claude Code의 reasoning effort를 제거 (merge a539fe4) |
| 2026-11-30 | skeleton | workflow(에이전트가 일하는 방식)와 setup(그걸 돌리는 harness·모델)을 분리. 실험은 setup을 바꾸고 workflow는 고정 (merge 14b3d14) |

## 동기화

- 마지막 동기화: 2026-12-14 00:26
- 가져온 노트북 브랜치: 0개 · 병합: 0개 · 거부: 1개
- 오류: 없음
