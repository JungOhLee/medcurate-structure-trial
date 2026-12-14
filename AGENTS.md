# AGENTS.md: AI 에이전트 작업 규칙

이 파일이 기준입니다. `CLAUDE.md`는 이 파일을 불러오기만 합니다. 개인 메모는 `CLAUDE.local.md`에 두세요(git이 무시함).

## 1. 먼저 읽을 것 (순서대로)
1. [README.md](README.md): 지도, 용어
2. 상태:
   - 워크스테이션이면 `shared/STATUS.md`
   - 노트북이면 GitHub `status` 브랜치의 `STATUS.md`
3. 맡은 컴포넌트의 `components/<c>/README.md`와 `interface.md`
4. 작업할 실험 카드 `experiments/<id>/README.md`

## 2. 누구를 대신해 일하나
사람 한 명을 대신해 일합니다. 그 사람의 id는 `git config user.name`을 [roster.toml](roster.toml)에서 찾아 확인합니다. 아래의 "나"는 그 사람입니다.

## 3. 고칠 수 있는 것
1. **내가 담당인 컴포넌트**: 그 컴포넌트 README 맨 위 `paths`에 적힌 경로
2. **내가 작성자인 변형본**: `components/<c>/variants.toml`의 내 항목과 그 `paths`
3. **내가 owner인 실험 카드 폴더**: `experiments/<id>/`
4. **초안 추가**: 어느 컴포넌트든 `proposals/`에 새 초안을 추가할 수 있습니다.

다른 사람의 공식 코드를 바꿔야 할 때는 직접 고치지 말고 아래 중 하나를 합니다.
- **변형본으로 만들기**: `python3 tools/ws.py variant new <컴포넌트> <이름> --base <버전> --paths ...`
- **담당자에게 요청하기**: `wip/<나>/...` 브랜치에 올리고, **내** 컴포넌트 페이지의 "요청"에 `- → <컴포넌트>: 내용`을 한 줄 적습니다.

하지 않는 것:
- 다른 사람의 변형본 수정
- 버전 올리기, 기본 설정(`epochs.toml`) 바꾸기
- `Approved-by:` 줄 쓰기 (사람만 씁니다)
- `<!-- ws:... -->` 자동 생성 부분을 손으로 고치기 (`ws render`를 씁니다)
- `decisions.md`의 기존 줄 고치기 (추가만 합니다)

## 4. 환자 데이터 (가장 중요)
- `restricted/`와 run 폴더는 지시가 없으면 읽지 않습니다. 환자 행, ID, 날짜, 자유 텍스트를 출력하거나 다른 파일로 옮기지 않습니다.
- `restricted/`나 `users/*/analysis/`에서 저장소 안으로 아무것도 복사하지 않습니다.
- 데이터 파일(csv, xlsx, parquet, jsonl 등)은 commit하지 않습니다. 예외는 `tests/fixtures/synthetic_task/`(지어낸 값)뿐입니다. hook이 막아 주지만 거기에 기대지 마세요.
- 실험 결과 수치는 카드에 쓰지 않습니다. IRB 확인 전까지는 문장으로만 씁니다.

## 5. 브랜치와 push
- **워크스테이션**:
  - origin은 `shared/repo.git`입니다.
  - 작업 중인 브랜치는 `wip/<나>/<컴포넌트>/<주제>`로 씁니다.
  - `main`에 push하면 hook이 규칙을 검사합니다.
- **노트북**:
  - origin은 GitHub입니다.
  - 작업 중이면 `lap/<나>/<주제>`, 병합을 요청할 때는 `land/<나>/<주제>`로 push합니다.
  - `main`에는 직접 push하지 않습니다.
- GitHub 웹에서 PR을 병합하지 않습니다. 기준은 워크스테이션 허브입니다.

## 6. 실험
- 새 실험 카드: `python3 tools/ws.py new-exp <이름> --kind run|rescore|audit`
- 제출은 워크스테이션에서만 합니다. commit과 push를 하지 않은 상태로는 제출하지 않습니다.

## 7. 끝내기 전에
- `python3 tools/ws.py render`: 자동 생성 부분 갱신
- `python3 tools/ws.py check`: 규칙 검사
- `python3 tools/ws.py phi-check`: 데이터 검사
