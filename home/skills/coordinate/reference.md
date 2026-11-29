# Coordinate reference

Read the section you need when SKILL.md points here.

## Session setup

Name the project's session `<repo>/coordinate` with `rex session rename "$REX_SESSION" <repo>/coordinate`, and your tab `coordinator` with `rex window rename -s "$REX_SESSION" <window-id> coordinator`. A successor starts inside a session that already has these names.

A coordinator outside rex creates the session with `rex new <repo>/coordinate --json` and uses its `.session_id` wherever the skill says `$REX_SESSION`.

## Folder-trust prompt

A worker's first run in a directory shows a folder-trust prompt. Accept it with `rex send-key -s "$REX_SESSION" -b <block-id> down enter`.

## Watch lines

`watch.lua` prints one line per event that needs the coordinator:

| Line | Meaning |
| --- | --- |
| `blocked/permission: <msg>` | Waits on a tool approval. `<msg>` names the command. |
| `blocked/question: <msg>`, `blocked/auth: <msg>`, `blocked: <msg>` | Waits on an answer, a login or an open dialog. |
| `done: <msg>` | The turn ended. Read the last messages: a result, or a question under the question rule. |
| `idle: <msg>` | The turn was cancelled. |
| `error: <msg>` | The turn ended on an error, such as a session limit. `<msg>` is the error text. |
| `gone: <why>` | The program exited or the block closed. The watch ends. |

Updates while the worker is `working` print nothing. On arming, the watch prints the current state once if it is `blocked`, `done` or `error`.

## Workers that wait on background runs

Such a worker ends a turn at every wait, so each wait prints `done:`. Use `watch-filtered.sh` as the Monitor command instead: it prints a `done:` line only when the worker's last text looks like a result or a question.

```sh
~/.claude/skills/coordinate/watch-filtered.sh <session-id> <block-id> <transcript>
```

## Programs other than Claude Code

Such a program may report no status. Check with `rex api call com.superlogical.terminal.program_status '{"session_id":"<id>","block_id":"<id>","args":{}}'`, which then returns no records. Fall back to a screen hash: every 30 s, hash `rex capture -s <id> -b <block-id> --trim | tail -40`, and print the tail once the hash stays the same for 3 minutes. Stop when the block leaves `rex block ls -s <id>`.

## Usage limits

Every Claude session of the account draws on one 5-hour limit and one weekly limit: the coordinator, each worker and each worker's subagents.

- An interactive `claude` in a rex tab waits at the limit and continues by itself at the reset. The watch prints `error:`; leave it alone until the reset.
- An in-process subagent (Agent tool) dies at the limit with "Agent terminated early" and is never resumed. Start it again after the reset.
- Cap the workers so both limits hold until the captain's deadline, and tell each worker its cap. Check the weekly share left before starting long Opus runs; when it cannot hold, ask the captain which work to drop.
