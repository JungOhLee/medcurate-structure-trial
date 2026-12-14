# 최종 큐레이션 표 평가

설계 문서 §4.2–4.4의 기본 평가를 구현한다. 한 번의 제출에서 **Table F1** 하나를 대표 점수로 쓴다. 행과 열은 원인 분석에 쓴다. 중간 단계, 에이전트의 주장, 사용한 도구, 실행 비용은 점수에 영향을 주지 않는다. 같은 완성 표에는 같은 규칙을 적용한다.

이 평가기는 이미 생성된 파일을 읽는다. 전용 명령 `bin/evaluate`를 사용하며 기존 `workflow`와 `finish`의 동작이나 출력은 그대로 유지된다. Python 3.11 이상과 표준 라이브러리를 사용한다. 새로 열 대응을 생성할 때만 로컬 모델 서버, Claude Code와 bubblewrap이 필요하다.

## 어떤 숫자를 읽어야 하나

기호 | 의미
---|---
G, A | 각각 GT와 제출 표의 환자 수
g, a | ID를 제외한 GT 연구 변수 수와 제출 표의 열 수
t, m | 양쪽에 있는 환자 수와 일대일로 대응한 열 쌍 수
c | 겹치는 t × m 셀 중 정규화 후 정확히 일치한 셀 수

지표 | Precision | Recall | F1
---|---|---|---
열 | m / a | m / g | 2m / (a + g)
행 | t / A | t / G | 2t / (A + G)
**표** | c / (A × a) | c / (G × g) | **2c / (A × a + G × g)**

- 겹친 셀의 값 정확도는 c / (t × m)이다. 반복별로 Table Recall은 행 Recall × 열 Recall × 값 정확도이고 Table Precision도 같은 방식으로 분해된다. 평균을 먼저 내고 곱하면 이 식은 일반적으로 성립하지 않는다.
- 행의 기준 집합은 원본 파일에서 얻은 전체 후보 ID의 합집합이다. 제출 표에 있으면 포함이다. 제외 플래그를 작성하고 그 행을 남긴 경우도 포함이다. 원본에만 있고 GT 포함 명단에 없는 후보는 GT 음성이다. 이 해석을 적용할 수 있는 후보 집합을 제공해야 한다.
- 행 판정에는 TP, FP, FN, TN, 민감도, 특이도 TN / (TN + FP), MCC를 보고한다. MCC는 (TP × TN − FP × FN) / √((TP + FP)(TP + FN)(TN + FP)(TN + FN))이다. 비교 기준으로 모든 후보를 포함했을 때의 행 지표를 함께 낸다.
- 분모가 0인 반복별 점수는 0으로 둔다. 대응이 없거나 관측 셀이 없는 변수의 조건부 정확도는 미정으로 표시한다.
- **실패를 0으로 포함한 반복별 점수의 산술평균**이 대표 집계다. 유효 제출만의 평균, 각 평균의 표본 표준편차와 유효 반복 수도 기록한다. 유효 반복이 없으면 유효 평균은 없고, 표본이 하나이면 표준편차는 없다. 실행하지 않은 조합과 아직 끝나지 않은 반복은 분모에 들어가지 않는다.

## 설계를 실제 입력에 적용한 규칙

1. **입력 검사**. 후보 ID를 먼저 만들고 GT를 검증한다. 전체 스크리닝 표라면 선언된 포함·제외 코드로 필터링하고 지정한 연구 변수만 쓴다. 포함 환자 전용 GT라면 필터를 생략한다. GT·원본 오류, 설정 오류, 평가 모델 실패는 평가를 중단하고 수정 후 재개한다.
2. **제출 표**. ID는 앞뒤 공백을 지우고 정수 모양의 소수부 0만 제거한다. `0012.0`은 `0012`로 유지한다. 명시한 ID 열 또는 별칭 중 정확히 하나가 있어야 한다. 파일 누락, 읽기 오류, CSV 행 너비 오류, 헤더 중복, 빈 ID, 정리 후 중복 ID, 후보 밖 ID는 제출 실패다. 임의의 행을 고르거나 GT 값에 유리한 ID 열을 찾지 않는다. 헤더만 있으면 모두 제외한 예측으로 해석한다. 원본의 반복 ID와 ID 이외의 중복 헤더는 허용한다.
3. **열 요약**. ID를 빼고 이름, GT label, 제출 변수의 정의·단위·범주, 값이 있는 수와 서로 다른 값 수, 수치 범위나 짧은 코드 목록을 만든다. 모든 비공백 값이 날짜로 인식되는 열은 날짜 형식만 전달한다. 혼합 열은 다른 열과 같은 요약 규칙을 적용한다. 고유값이 24개를 넘거나 40자를 넘는 텍스트는 코드 목록에 포함하지 않는다. `variables.json`은 선택이다. 없으면 헤더와 값 요약을 쓰며 손상되면 경고만 남긴다.
4. **열 대응**. 한 번의 독립된 Claude Code 세션이 GT 열별로 대응하는 제출 열 하나 또는 null을 고른다. 에이전트 이름, 모델, 반복 번호, ID와 짝지은 환자 값은 전달하지 않는다. 격리된 환경에는 원본과 GT를 마운트하지 않는다. 도구를 끄고 로컬 서버에 모델과 temperature 0을 고정한다. 모델은 전체 GT 열을 한 번씩 답해야 한다. 잘못된 인덱스, 중복, 허용되지 않은 변환이나 누락이 있으면 정해진 횟수 안에서 형식 오류를 알려 재시도한다. 확정된 매핑은 제출 열마다 한 건씩 저장한다.
5. **정규화**. 제출 원문에 대소문자와 공백까지 정확히 같은 `map` 키를 먼저 적용한다. 양쪽 모두 앞뒤 공백·대소문자, 십진수 표기, 유효한 연-월-일 날짜와 Y/yes/true/양성, N/no/false/음성을 통일한다. 날짜는 구분자가 하이픈·점·슬래시인 경우와 자정으로 저장된 날짜를 허용한다. 자정 이외의 시각은 버리지 않는다. 마지막에 짝지어진 제출 수치에 양수 `scale`을 곱한다. 십진수로 비교하며 허용 오차와 반올림은 없다. 빈칸, 0, unknown은 서로 다르다. 단위와 범주 표기만 변환하고 임계값, 시간창 계산, 결측 대체와 여러 열을 이용한 유도는 금지한다. 의미적 타당성은 모델의 판단으로 남으므로 표본 검토가 유용하다.
6. **채점과 오차 분해**. 빠진 환자의 모든 GT 셀을 먼저 누락으로 세고 공통 환자의 미대응 GT 열을 더한다. 과잉은 제출 표에서 같은 방식으로 센다. 겹치는 셀의 오류는 제출만 빈칸, GT만 빈칸, 양쪽에 값이 있으나 다름으로 분류한다. 행·열 누락을 이중으로 세지 않는다.
7. **빈칸 진단**. 양쪽 빈칸의 일치는 기본 점수에 포함된다. GT에 실제 값이 있는 겹친 셀만의 일치율과 양쪽 빈칸을 빼고 다시 계산한 값 채움 F1도 기록한다. 후자는 2 × 양쪽에 값이 있고 일치한 수 / (GT 전체 비공백 수 + 제출 전체 비공백 수)다. 미기록과 임상적 음성을 혼동하지 않기 위한 보조 진단이다.
8. **평가자와 한계**. 같은 평가 모델을 모든 조건에 쓴다. 생성 모델과 평가 모델이 같으면 독립 모델 가정을 만족하지 못한다. 사람의 독립 판정이 없을 때 일치도 κ를 추정하지 않는다. 열 대응만 LLM에 의존하고 저장된 대응을 이용한 재채점에는 추론이 없다.

## 기존 baseline 실행을 평가하기

이 저장소의 설정대로 `MEDCUR_PYTHON_ENV`, `MEDCUR_CLAUDE_BIN`, `LLM_ENDPOINT_DIR`와 task의 원본·GT 환경 변수를 설정한다. 예시는 저장된 제출의 헤더에 맞춰 허용한 ID 별칭이다. 실제 실행 폴더를 가리키는 `BASELINE_RUNS`를 지정한다.

```bash
umask 077
PY="$MEDCUR_PYTHON_ENV/bin/python"
mkdir -p runs/table-evaluation
export MANIFEST="$PWD/runs/table-evaluation/manifest.json"
export EVAL_OUT="$PWD/runs/table-evaluation/scores"
"$PY" -I bin/evaluate discover --task icc_recurrence --runs "$BASELINE_RUNS" \
    --alias pid --alias PatientID --alias patient --legacy --manifest "$MANIFEST"
"$PY" -I bin/evaluate check "$MANIFEST"
sbatch -o "$PWD/runs/table-evaluation/judge-%j.log" slurm/evaluate_tables.sbatch
```

- `discover`는 `workflow.json`의 task, 실제 반복 명단과 table 단계에서 최종 표 경로를 얻는다. 실행 폴더 한 개를 평균 하나로 묶는다. 종료된 실행에서 파일이 빠져도 명단을 유지한다. 진행 중인 실행은 개별 종료 기록이 있는 반복만 포함하고 나머지는 pending으로 표시한다. 새 제출이 도착하면 새 manifest와 출력 폴더를 만든다.
- `--legacy`를 사용하면 요약까지 만들어진 과거 curate 및 extract 실행의 `cohort.csv`도 별도 그룹으로 읽는다. GT 열이나 cohort를 제공한 extract는 기본 실험과 섞지 않는다. select와 중단된 과거 실행은 제외 목록에 남긴다.
- 기본 평가 모델은 `configs/model/qwen38_27b.toml`이다. 다른 모델은 `JUDGE_MODEL`에 설정 이름을 넣고 `sbatch --gres`도 해당 모델에 맞춘다. 이 작업은 localhost에서 모델 서버를 시작하고 평가만 수행한다. 동일한 매핑이 없는 유효 제출만 호출한다. `JOBS`로 동시 호출 수를 지정한다.
- 이미 로컬 서버를 실행 중이면 같은 노드에서 직접 실행할 수 있다. `--model`에는 로컬 서버가 반환하는 이름, `--revision`에는 실제 체크포인트를 쓴다. 외부 URL은 받지 않는다.

```bash
"$PY" -I bin/evaluate run "$MANIFEST" --out "$EVAL_OUT" \
    --port "$PORT" --model "$SERVED_MODEL_NAME" --revision "$REVISION" --jobs 4
"$PY" -I bin/evaluate run "$MANIFEST" --replay "$EVAL_OUT" --out "$EVAL_OUT-replay"
cmp "$EVAL_OUT/summary.json" "$EVAL_OUT-replay/summary.json"
```

## 다른 데이터셋

일반 CSV는 아래처럼 JSON manifest를 직접 작성하면 된다. 모든 상대 경로의 기준은 manifest가 있는 폴더다. `population`은 후보 ID 목록 또는 반복 관측이 있는 원본 CSV들의 목록이다. `gt.columns`를 생략하면 ID와 지정한 필터 열을 제외한 모든 GT 열을 사용한다. 제출의 모든 비-ID 열은 항상 채점에 들어간다.

```json
{
  "population": [{"path": "candidates.csv", "id": "subject"}],
  "gt": {
    "path": "reference.csv", "id": "subject",
    "columns": [
      {"column": "Length (cm)", "key": "length", "group": "size"},
      {"column": "Class", "label": "Class I, II or III"}
    ]
  },
  "agent_id": ["patient_id", "subject"],
  "runs": [
    {"id": "run1", "group": "A", "path": "one/curated_data.csv", "variables": "one/variables.json"},
    {"id": "run2", "group": "A", "path": "two/curated_data.csv", "id_column": "pid"}
  ]
}
```

스크리닝 명단 전체가 GT에 있으면 `gt` 안에 `"covers_population": true`와 `"filter": {"column": "excluded", "include": ["0", ""], "exclude": ["1"]}`을 추가한다. 이때 원본 ID 집합과 필터 전 GT의 ID 집합이 같은지 확인한다. 필터와 무관한 사유 열 등은 `columns` 목록에서 제외한다. 기본 인코딩은 BOM을 허용하는 UTF-8이며 CSV별 `encoding`으로 바꿀 수 있다. `variables.json`은 항목 배열 또는 `{"variables": [...]}` 형식이다. 실제 제출 열과 이름이 일치하는 항목의 definition, unit, categories만 참고한다.

모델 없이 고정 대응을 시험할 때는 각 반복에 `"mapping": "one/approved.json"`처럼 경로를 추가하고 `--port` 없이 실행한다. 원문 코드에서 출발하는 변환만 허용한다. GT의 `key`가 있으면 그 키를 사용하며 없으면 원래 열 이름을 사용한다.

```json
{
  "columns": [
    {"agent": "length_mm", "gt": "length", "transform": {"scale": "0.1"}},
    {"agent": "category", "gt": "Class", "transform": {"map": {"Grade I": "I"}}},
    {"agent": "auxiliary", "gt": null}
  ]
}
```

## 열 대응 검증과 순서 민감도

표기 변환의 목적지는 실제 GT 코드다. GT label에 적힌 코드 체계가 파일과 다른 경우가 있다. 단위 변환이 없는 범주 변환에서 **제출 코드가 이미 GT의 관측 범주에 속하고 변환 결과만 그 목록을 벗어나면** 해당 변환 항목을 제거한다. 양쪽 코드를 공통 정규화한 뒤 검사한다. GT 코드 목록을 구성할 수 없는 경우 이 검사를 건너뛴다. 환자별 값의 일치율을 보며 여러 변환을 시도하거나 가장 높은 점수를 선택하지 않는다. 원래 제안과 실제 적용한 변환을 함께 보존한다.

평가자가 열 순서에 얼마나 민감한지 보려면 같은 입력에서 제출 열 요약의 순서만 뒤집어 별도의 출력 폴더에 채점한다. 원래 CSV 순서는 바뀌지 않는다. 같은 GT 열에 같은 제출 열을 선택한 비율, 양쪽에서 대응이 없었던 수, 반복별 Table F1 변화량을 함께 기록한다. 이 변형은 기본 집계에 합치지 않는다. 사람과 평가자의 일치도를 측정하려면 추가로 독립적인 사람의 판정이 필요하다.

```bash
"$PY" -I bin/evaluate run "$MANIFEST" --out "$EVAL_OUT-reverse" --reverse-agent \
    --port "$PORT" --model "$SERVED_MODEL_NAME" --revision "$REVISION" --jobs 4
"$PY" -I bin/evaluate compare-order "$EVAL_OUT" "$EVAL_OUT-reverse" --out "$EVAL_OUT/order.json"
```

역순 검사는 기본 결과의 일부 반복만으로 실행해도 된다. 비교 도구는 제출 ID와 입력·모델·프롬프트를 대조하고 양쪽 모두 유효한 쌍을 고른다. 같은 짝, 양쪽 미대응, 한쪽 미대응, 다른 짝과 동일 짝의 변환 차이를 각각 센다. 대응 일치율에는 양쪽 미대응도 포함한다.

## 결과물과 재현성

디렉터리 | 파일 | 내용
---|---|---
평가 루트 | `evaluation.json` | 버전, GT·후보와 manifest의 해시, 선택한 순서 옵션
평가 루트 | `summary.json` | 전체 후보와 GT 현황, 모두 포함 기준선, 반복별 점수와 조건별 평균·표본 표준편차
반복별 | `result.json` | 입력 해시, 상태, 지표, 분해, 열별 정확도, 변환으로 얻거나 잃은 정답 수
유효 반복별 | `profiles.json` | 평가 모델에 건네는 열별 요약
유효 반복별 | `mapping.json` | 평가 모델, 버전, 온도, 프롬프트·입력 요약·응답 대응 해시, 일대일 원안
유효 반복별 | `effective_mapping.json` | 범주 검증 후 실제로 적용한 열 대응과 제거된 변환 항목 수
유효 반복별 | `errors.jsonl.gz` | [오류 종류, GT 행, GT 열, 제출 행, 제출 열] 한 줄에 한 셀
형식 검증 실패 시 | `rejected-N.json` | 로컬 모델의 실패한 응답과 검증 사유

오류 좌표는 헤더와 ID를 제외하고 1부터 시작한다. GT는 포함 필터와 연구 변수 투영을 거친 순서, 제출 표는 파일 순서다. 상대편에 없는 좌표는 0이다. 값 오류 한 건은 Precision과 Recall 양쪽을 낮추지만 목록에는 한 번 기록한다.

출력 폴더는 한 번에 하나의 평가 명령에서만 쓴다. 같은 명령을 다시 실행하면 검증을 통과한 기존 대응을 재사용한다. 입력, 모델, 프롬프트가 달라진 경우에는 새 폴더를 사용한다. 재채점은 주어진 결과의 입력 해시와 대응 해시를 확인한다. 형식 검증에 실패한 응답은 0점으로 평균에 합치지 않는다. 매핑이 모두 갖춰져야 집계가 완성된다. 역순 실험을 재현할 때도 `--reverse-agent`를 지정한다.

## 오프라인 HTML

```bash
"$PY" -I bin/evaluate report "$EVAL_OUT/summary.json" --out "$EVAL_OUT/report.html"
```

기본 표시 이름은 조건과 변수의 순번이다. 선택 인자 `--layout layout.json`으로 확인된 표시 이름만 제공할 수 있다. 첫 섹션의 모든 반복이 상단 요약의 분모다. 모든 그룹을 한 번씩 배치하고, 서로 다른 프로토콜은 분리한다.

```json
{
  "title": "최종 표 평가",
  "subtitle": "기본 실험의 결과",
  "sections": [{"title": "기본 설정", "groups": ["A"], "note": "2회 반복"}],
  "labels": {"A": "조건 A"},
  "variables": {"length": "길이", "Class": "범주"},
  "findings": [{"title": "점수 해석", "text": "유효 반복 수를 함께 확인하세요."}],
  "audit": [{"title": "검산", "text": "독립적으로 확인한 범위와 한계를 기록합니다."}],
  "notes": ["표시 이름과 설명은 공유 가능 여부를 확인한 문구만 사용합니다."]
}
```

실행 여부 표가 필요하면 `matrix`를 추가한다. `title`, `note`, `headers`(열 제목 배열), `rows`(행 배열)를 받는다. 각 행은 생성 모델명과 하네스별 `{"label": "미실행", "kind": "off"}` 등의 표시 항목으로 구성한다. `kind`는 일반 결과는 생략하고, 시험 실행은 `warn`, 미실행은 `off`로 둔다. 이 표는 설명용이며 평균 계산에 관여하지 않는다.

원본, manifest, 실행 기록, 응답, 열 요약과 매핑은 모두 비공개 자료다. 접근 권한을 제한한 작업 폴더에 두고 저장소에 추가하지 않는다. HTML은 집계 필드와 위 표시 설정만 읽어 독립 파일로 만든다. 실행 경로, 환자 ID, 개별 값, 제출 헤더와 원문 응답은 전달하지 않는다. 외부 폰트나 네트워크 요청이 필요 없다. 실데이터 보고서는 저장소 외부 또는 무시되는 `reports/`에 보관한다.

## 검증

```bash
"$PY" -m pytest -q tests/test_table_evaluation.py tests/test_table_pipeline.py tests/test_table_mapper.py
```

문서의 가상 예시에서 겹치는 30셀 중 27개 정답, 양쪽 각각 60셀, Table F1 0.450과 행 MCC −0.067을 재현한다. 격리 테스트는 로컬 모의 서버와 실제 Claude Code를 사용한다. 평가 모델의 의미 판단에 대한 임상 검증은 별도 과제다.
