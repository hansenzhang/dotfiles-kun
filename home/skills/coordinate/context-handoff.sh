#!/usr/bin/env bash
# Claude Code Stop hook. Once per session, when the context passes the
# handoff threshold, it blocks the stop and tells the agent to hand off.
# The agent never has to check its own context size.
set -euo pipefail

threshold=${CONTEXT_HANDOFF_TOKENS:-300000}

input=$(cat)
session=$(jq -r '.session_id // empty' <<<"$input")
transcript=$(jq -r '.transcript_path // empty' <<<"$input")
[[ -n $session && -f $transcript ]] || exit 0

marker_dir="${XDG_RUNTIME_DIR:-${TMPDIR:-/tmp}}/claude-context-handoff"
[[ -e $marker_dir/$session ]] && exit 0

# The last main-thread assistant message's prompt size is the context in use.
used=$(tail -n 200 "$transcript" | jq -Rr '
  fromjson? | select(.type == "assistant" and .isSidechain != true) | .message.usage
  | select(. != null)
  | (.input_tokens // 0) + (.cache_creation_input_tokens // 0) + (.cache_read_input_tokens // 0)' | tail -n 1)
[[ -n $used ]] && (( used >= threshold )) || exit 0

mkdir -p "$marker_dir"
touch "$marker_dir/$session"
jq -n --arg k "$((used / 1000))" '{
  decision: "block",
  reason: "Context is at \($k)k tokens, past the handoff threshold. A coordinator hands off now, as the Handoff section of the coordinate skill says. A worker on a brief does not load that skill: it writes a handoff in its brief (done with commit hashes, next step, what failed), sends its turn-end line as \"<label>: done - handoff at \($k)k, see the brief\", and takes no new task. Any other session tells the user the context size in one line and stops."
}'
