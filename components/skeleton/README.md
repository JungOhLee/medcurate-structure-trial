---
id: skeleton
title: 실험 뼈대 (skeleton)
order: 1
decides: 에피소드를 어떻게 돌리나. harness, sandbox, 모델 serving, 실험 matrix와 cell, 실행 기록
owner: hyeonjun1882
status: active
version: sk-2
paths:
  - src/medcurate/harness/
  - src/medcurate/sandbox/
  - src/medcurate/runner.py
  - src/medcurate/workflow.py
  - src/medcurate/experiment.py
  - src/medcurate/contract.py
  - src/medcurate/llm_proxy.py
  - src/medcurate/responses_bridge.py
  - src/medcurate/trace.py
  - src/medcurate/events.py
  - src/medcurate/usage.py
  - src/medcurate/config.py
  - src/medcurate/cli.py
  - src/medcurate/csvio.py
  - src/medcurate/__init__.py
  - src/medcurate/__main__.py
  - configs/harness/
  - configs/model/
  - serving/
  - slurm/
  - bin/
  - data/
  - local/
  - environment.yml
  - environment.lock.txt
  - pyproject.toml
  - experiments/*.toml
  - experiments/*.env
  - docs/unified_design.html
  - docs/experiment_design_v1.html
  - docs/design.md
  - docs/usage.md
  - tests/conftest.py
  - tests/mock_anthropic.py
  - tests/fixtures/
  - tests/test_bridge.py
  - tests/test_contract.py
  - tests/test_runner.py
  - tests/test_sandbox_e2e.py
  - tests/test_workflow.py
provides: ["실행 기록: run 폴더의 run_config.json · summary.json · manifest.json", "출력 계약 검사", "trace 이벤트와 실패 신호"]
consumes: ["workflow >= wf-1: stage 정의와 에이전트가 받는 문서", "evaluation >= ev-1: 채점 명령"]
last_reviewed: 2026-12-13
---

# 실험 뼈대 (skeleton)

## 무엇을 정하나
- 에피소드 한 번을 어떻게 돌리나: harness 어댑터(Claude Code, Codex, OpenCode), 네트워크 없는 sandbox, vLLM serving과 proxy·bridge.
- 실험을 어떻게 짜고 제출하나: `matrix.toml`의 축과 cell, cell마다 Slurm job 하나, repeat 수.
- 실행마다 무엇을 기록하나: 설정, 입력 hash, 사용량, trace의 실패 신호, 그리고 `manifest.json`(commit, epoch, 컴포넌트 버전).

## 지금 (2026-12-13 기준)
- 현재 기본 설정은 [`base-2026-12-13`](../../epochs.toml)(`sk-2`)입니다.
  - 256k context, thinking 최고 단계, subagents 켬
  - 호출당 출력 32k, 모든 요청 temperature 0
  - repeat 3회를 한 server에서 차례로 실행
- harness 3개와 모델 3개를 vLLM 0.33.0 환경 하나에서 serving합니다. GLM-5.2는 8 × H200 node가 필요합니다.
  - harness: Claude Code 2.1.296, Codex 0.162.1, OpenCode 1.19.5
  - 모델: Qwen3.8-27B, Gemma 4 31B, GLM-5.2
- 첫 실험 [`2026-11-30-qwen38-baseline`](../../experiments/2026-11-30-qwen38-baseline/README.md)은 이전 설정(`base-2026-11-30`)으로 cell 9개를 모두 마쳤습니다.
- 다음 본 실험 [`harness-x-model`](../../experiments/2026-11-30-harness-x-model/README.md)은 계획 단계입니다. Gemma 4는 smoke run 1회, GLM-5.2는 현재 설정으로 돌린 적이 없습니다.

## 다음
- run마다 `manifest.json` 기록: `submit`이 commit, epoch, `uses`를 남기도록 합니다. STATUS의 실험 진행이 이 파일을 읽습니다.
- Gemma 4와 GLM-5.2 smoke run을 돌린 뒤 `harness-x-model`을 제출합니다.
- `experiments/<id>/matrix.toml` 형식 지원: 실험 이름을 폴더 이름에서 가져옵니다. trial에서 `experiment.py` 한 줄을 바꿨으며, 담당자 확인이 필요합니다.

## 요청
- → workflow: 코드의 `[[stage]]`(세션 단계)와 규칙 초안의 stage(작업 단위: map, define, screen, collect, check)가 같은 단어를 씁니다. 어느 쪽 이름을 바꿀지 정해 주세요.
- → evaluation: `events.py`의 실패 신호 id를 오류 분류 체계(failures 초안)의 코드와 맞출지, 실패 신호를 평가 쪽으로 옮길지 정해 주세요.

## 최근 결정
<!-- ws:decisions -->
- 2026-12-13 sk-2: 모든 harness의 모든 요청에 temperature 0, repeat을 차례로 실행하고 repeat별 사용량 기록, 호출당 출력 32k (merge 944ff99) → epoch base-2026-12-13
- 2026-11-30 sk-1: 가장 강한 설정을 기본으로. context 256k, subagents 켬 (commit 3a6afd3, merge f2d2857) → epoch base-2026-11-30
- 2026-11-30 세 모델을 vLLM 0.33.0 환경 하나에서 serving, proxy가 Claude Code의 reasoning effort를 제거 (merge a539fe4)
<!-- /ws:decisions -->

## 이 컴포넌트를 쓰는 실험
<!-- ws:used-by -->
| 실험 | 쓰는 버전 | 상태 |
|---|---|---|
| [2026-12-14-maintable-rescore-pinned](../../experiments/2026-12-14-maintable-rescore-pinned/README.md) | `sk-1` | planned |
| [2026-12-14-maintable-rescore](../../experiments/2026-12-14-maintable-rescore/README.md) | `sk-1` | planned |
| [2026-11-30-qwen38-baseline](../../experiments/2026-11-30-qwen38-baseline/README.md) | `sk-1` | concluded |
| [2026-11-26-harness-x-model](../../experiments/2026-11-26-harness-x-model/README.md) | `sk-2` | planned |
<!-- /ws:used-by -->

## 변형본
<!-- ws:variants -->
_없음_
<!-- /ws:variants -->

## 열린 질문
- 출력 계약 초안([proposals/contract.md](proposals/contract.md), 공통 규칙 PR #8)은 합의 전입니다. 합의되면 [interface.md](interface.md)로 옮깁니다.
- run과 episode라는 말: 규칙 초안은 episode를 시도 1회, run을 같은 설정으로 띄운 episode 묶음으로 정의합니다. 코드의 run 폴더(cell 하나, repeat 3회)와 맞는지 확인이 필요합니다.

## 파일
- [decisions.md](decisions.md) · [interface.md](interface.md) · [proposals/](proposals/)
