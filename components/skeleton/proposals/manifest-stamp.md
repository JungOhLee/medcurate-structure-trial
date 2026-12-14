# 초안: run마다 manifest.json 기록 (sim)

`slurm/submit.sh`와 `workflow.py`가 cell을 시작할 때 `restricted/runs/<실험>/<cell>/manifest.json`을 씁니다.

- 필드: `card`, `cell`, `job`, `started`, `harness`, `model`, `commit`, `dirty`, `base_epoch`, `uses`, `status`
- `submit`이 거부하는 경우
  - 커밋하지 않은 변경이 있음
  - 허브에 없는 commit
  - 등록되지 않았거나 폐기된 변형본 id
- 남은 질문: 재채점(`rescore`)도 manifest를 남기나요? 남긴다면 `inputs`에 원래 run 폴더를 적습니다.
