# 워크스테이션 쪽 (GitHub에서는 보이지 않는 부분)

워크스테이션 폴더(`research_auto_curation/_trial/`)에서 2026-12-14에 찍은 모습입니다. 실제로 옮기면 `research_auto_curation/` 바로 아래가 이렇게 됩니다.

## 폴더
```
_trial/
├─ README.md            읽는 순서 안내 (10줄)
├─ ws.toml              ws 도구 설정 (허브, GitHub 주소, 폴더 위치)
├─ shared/              모두가 함께 씀
│  ├─ repo.git/         허브 (main이 바뀌는 유일한 곳). hooks/pre-receive, post-receive 설치
│  ├─ main/             main 읽기 전용 사본. push마다 자동 갱신
│  ├─ STATUS.md         자동 생성. push마다, 그리고 동기화 때마다
│  ├─ bin/ws.py         hook과 cron이 쓰는 ws 사본 (PI가 `ws install`로만 바꿈)
│  ├─ results/          집계 결과 (git 밖. 이번 trial에는 없음)
│  ├─ quarantine.git/   GitHub에서 가져온 노트북 브랜치의 격리 영역
│  ├─ .sync-work/       land/ 병합용 작업 사본
│  ├─ sync.log          동기화 기록
│  └─ sync_state.json   마지막 동기화 결과 (STATUS가 읽음)
├─ restricted/          환자 데이터 (agent는 지시 없이 읽지 않음, 권한 700)
│  ├─ inputs/  gold/
│  └─ runs/<실험>/<cell>/manifest.json
└─ users/<이름>/med-curation-agent/   각자의 clone (origin = shared/repo.git)
```
노트북 흉내는 `_trial` 밖의 `research_auto_curation/_trial_laptop_sim/<이름>/`에 GitHub clone으로 두었습니다. `ws.toml`이 위쪽 폴더에 없어야 노트북으로 인식되기 때문입니다.

## 무엇이 어디로 흐르나
```
워크스테이션 clone ──push──▶ shared/repo.git ──(pre-receive: 데이터·담당·버전 검사)
                                   │ post-receive: shared/main 갱신, STATUS.md 다시 생성
                                   ▼
                        ws sync (10분마다, cron)
   GitHub lap/*, land/* ──fetch──▶ quarantine.git ──push(같은 검사)──▶ repo.git
                                                   land/* → 검사 통과 시 main에 병합
   repo.git main, wip/*, candidate/* ──push──▶ GitHub   (main은 허브 기준으로 덮어씀)
   STATUS.md ──────────────────────────────▶ GitHub `status` 브랜치 (STATUS.md 하나만)
```

## 동기화 기록 (`shared/sync.log`)
```
2026-12-14 00:25  import land/mandiehyewon/eval-open-question b12278b
2026-12-14 00:25  reject lap/hyeonjun1882/debug-sample 92a50d1 data-file×1
2026-12-14 00:25  import lap/mandiehyewon/failure-codes 69d662f
2026-12-14 00:25  land land/mandiehyewon/eval-open-question -> main 7df1e72
2026-12-14 00:25  stray GitHub main 6ceac4c saved as refs/stray/20261214-0025-main
2026-12-14 00:26  import land/mandiehyewon/eval-open-question b12278b
2026-12-14 00:26  reject lap/hyeonjun1882/debug-sample 92a50d1 data-file×1
2026-12-14 00:26  land land/mandiehyewon/eval-open-question -> main df61508
2026-12-14 00:26  reject lap/hyeonjun1882/debug-sample 92a50d1 data-file×1
```

## hook이 막은 기록
장면 3: 종권의 agent가 혜원 담당 파일을 직접 고쳐 `main`에 push했을 때 (허브 pre-receive)
```
remote: refs/heads/main: [reject] owner-approval: 8b9b03e src/medcurate/scoring/report.py: 컴포넌트 evaluation의 담당(혜원) 승인 필요 (Approved-by: mandiehyewon)
remote: WS-REJECT rule=owner-approval count=1
remote: 거부됨. 규칙: AGENTS.md / CONTRIBUTING.md
 ! [remote rejected] main -> main (pre-receive hook declined)
```
장면 4: 노트북에서 GitHub `main`으로 push했을 때 (노트북 pre-push)
```
노트북에서는 lap/mandiehyewon/... 또는 land/mandiehyewon/... 로만 push (refs/heads/main 불가)
error: failed to push some refs to 'https://github.com/JungOhLee/medcurate-structure-trial.git'
```
장면 5: 노트북에서 데이터 형식 파일을 push했을 때 (노트북 pre-push). 우회한 뒤에는 동기화의 격리 검사가 거부했습니다(위 sync.log의 `reject`).
```
[reject] data-file: 데이터 형식 파일 1건 (내용은 표시하지 않음)
WS-REJECT rule=data-file count=1
error: failed to push some refs to 'https://github.com/JungOhLee/medcurate-structure-trial.git'
```
