#!/bin/bash
# Runs inside the sandbox (started by medcurate.runner): open the relay to the model server on 127.0.0.1:8000,
# then run Claude Code non-interactively on the episode prompt. Its stream-json output is the episode trajectory.
/usr/bin/python3 -I /opt/harness/relay.py tcp-to-unix 8000 /run/llm/llm.sock &
for _ in $(seq 100); do
  (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null && break
  sleep 0.1
done
exec /opt/claude/claude -p "$(cat /opt/episode/prompt.md)" \
  --output-format stream-json --verbose \
  --max-turns "$MEDCUR_MAX_TURNS" --model "$ANTHROPIC_MODEL" \
  --permission-mode bypassPermissions --disallowedTools "${MEDCUR_DISALLOWED_TOOLS:-WebFetch,WebSearch}" \
  </dev/null
