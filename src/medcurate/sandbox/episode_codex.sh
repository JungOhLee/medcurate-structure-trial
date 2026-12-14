#!/bin/bash
# Runs inside the sandbox (started by medcurate.runner): open the relay to the host on 127.0.0.1:8000, then run
# Codex non-interactively on the episode prompt. Its --json event stream is the episode trajectory.
/usr/bin/python3 -I /opt/harness/relay.py tcp-to-unix 8000 /run/llm/llm.sock &
for _ in $(seq 100); do
  (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null && break
  sleep 0.1
done
export PATH="/opt/codex/codex-path:$PATH"
# shellcheck disable=SC2086
exec /opt/codex/bin/codex exec --json --skip-git-repo-check --color never \
  -o /home/agent/last_message.txt $MEDCUR_CODEX_FLAGS - < /opt/episode/prompt.md
