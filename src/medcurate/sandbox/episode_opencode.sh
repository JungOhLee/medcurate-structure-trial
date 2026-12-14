#!/bin/bash
# Runs inside the sandbox (started by medcurate.runner): open the relay to the host on 127.0.0.1:8000, then run
# OpenCode non-interactively on the episode prompt. Its --format json event stream is the episode trajectory.
/usr/bin/python3 -I /opt/harness/relay.py tcp-to-unix 8000 /run/llm/llm.sock &
for _ in $(seq 100); do
  (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null && break
  sleep 0.1
done
exec /opt/opencode/opencode run --format json --auto --pure --thinking --title episode \
  -m "$MEDCUR_OPENCODE_MODEL" --agent "$MEDCUR_OPENCODE_AGENT" "$(cat /opt/episode/prompt.md)" </dev/null
