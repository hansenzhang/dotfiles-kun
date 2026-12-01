# Workers in rex tabs

A command for the captain is a `!` line they type into a tab: one short line with `~` paths. A copied line that wraps breaks, so put a longer command in a script file and give `! bash <file>`.

One rex session per project, named `<repo>/coordinate`, holds the coordinator and its workers, each in its own tab (a rex window). The captain can attach to any tab. `rex block inspect "$REX_BLOCK" --json` gives your window ID as `.block.window_id`.

- **Other coordinator:** `rex ls` lists the sessions; a second `<repo>/coordinate` session or `coordinator` tab means one already runs.
- **Find workers:** `rex ls`, `rex window ls -A`.
- **Start:** `sid=$(uuidgen)`, then `rex window new <label> -s "$REX_SESSION" -c <worktree path> --focus=false --keep-open --shell zsh --json -- zsh -lic 'cc "$@"' zsh --model <id> --permission-mode auto --disallowedTools AskUserQuestion --session-id $sid "$prompt"`, with the prompt in `$prompt`. The prompt travels as an argument, so quotes and apostrophes in it are safe. The login shell defines `cc`. `--disallowedTools` takes several values, so keep another flag between it and the prompt. `<label>` names the tab, which is what the captain reads, so make it say what the worker does. `--focus=false` leaves a captain viewing the session where they are.
- **Started:** the worker's transcript is `~/.claude/projects/<worktree path with / and . replaced by ->/$sid.jsonl`. Within a minute, check that it exists; a missing file means the worker never started. A first run in a directory may wait on the folder-trust prompt: accept it with `rex send-key -s "$REX_SESSION" -b <block-id> down enter`.
- **Address by ID:** keep `.window_id` and `.block_ids[0]` from the `--json` output. Pass `-s "$REX_SESSION" -b <block-id>` to `capture`, `send` and `send-key`; without `-b` they act on whichever tab is focused.
- **Read:** the worker's last messages, from its transcript: `jq -r 'select(.type=="assistant") | .message.content[]? | select(.type=="text") | .text' <transcript> | tail -40`. The file can lag by a moment, so read it again when the turn looks cut short. Claude Code's fullscreen TUI has no scrollback, so `rex capture -s "$REX_SESSION" -b <block-id> --trim | tail -40` shows only the current screen. Use it for what the transcript does not hold: the folder-trust prompt, a permission prompt, a login.
- **Steer or answer:** `rex send -s "$REX_SESSION" -b <block-id> '<text>' && rex send-key -s "$REX_SESSION" -b <block-id> enter`. Send only after the watch last printed `done`, `idle` or `blocked`; text sent during a busy turn is often lost. After every send, confirm the text in the transcript's user messages. Grey text in the input box is Claude Code's suggested prompt, not the captain's typing; sent text replaces it.
- **Permission prompt** on a worker's screen: leave its keys to the captain.
- **End:** `rex window close -s "$REX_SESSION" <window-id>`. Close tabs one by one: `rex kill` on the project's session ends every tab.
- **Replace:** run **Start** again with a new `sid`, the same label and the same worktree path. Close the old tab by its window ID, then watch the new `.block_ids[0]`.
- **Usage limit:** an interactive `claude` in a tab waits at the limit and continues by itself at the reset. The watch prints `error:`; leave it alone until the reset.
- **Coordinator handoff:** start the replacement with the prompt `/coordinate` in a new `coordinator` tab, using **Start** with the repo root as the path. Leave your own tab open so the captain can read your last message, and give the captain `! rex window close -s <session-id> <window-id>`, with your own window ID.

## Watching

Keep one Monitor per worker. A `done:` line or a send leaves it running. A monitor lasts 30 minutes: re-arm it only on the expiry notice or after `gone:`, and TaskStop the old one first, or each event arrives two or three times. Claude Code reports its state to rex, and `watch.lua` (next to this file) turns that into one line per event that needs the coordinator. Read the transcript only when a line calls for a look.

```sh
rex do -s <session-id> --for 30m ~/.claude/skills/coordinate/watch.lua block=<block-id>
```

| Line | Meaning |
| --- | --- |
| `blocked/permission: <msg>` | Waits on a tool approval. `<msg>` names the command. |
| `blocked/question: <msg>`, `blocked/auth: <msg>`, `blocked: <msg>` | Waits on an answer, a login or an open dialog. |
| `done: <msg>` | The turn ended. Read the last messages: a result, or a question under the question rule. |
| `idle: <msg>` | The turn was cancelled. |
| `error: <msg>` | The turn ended on an error, such as a session limit. `<msg>` is the error text. |
| `gone: <why>` | The program exited or the block closed. The watch ends. |

Updates while the worker is `working` print nothing. On arming, the watch prints the current state once if it is `blocked`, `done` or `error`.

A worker that waits on background runs ends a turn at every wait, so each wait prints `done:`. For such a worker, use `watch-filtered.sh` as the Monitor command: it prints a `done:` line only when the worker's last text looks like a result or a question.

```sh
~/.claude/skills/coordinate/watch-filtered.sh <session-id> <block-id> <transcript>
```

A program other than Claude Code may report no status. Check with `rex api call com.superlogical.terminal.program_status '{"session_id":"<id>","block_id":"<id>","args":{}}'`, which then returns no records. Fall back to a screen hash: every 30 s, hash `rex capture -s <id> -b <block-id> --trim | tail -40`, and print the tail once the hash stays the same for 3 minutes. Stop when the block leaves `rex block ls -s <id>`.

## New session

Name a new project session with `rex session rename "$REX_SESSION" <repo>/coordinate`, and your tab with `rex window rename -s "$REX_SESSION" <window-id> coordinator`. A coordinator outside rex creates the session with `rex new <repo>/coordinate --json` and uses its `.session_id` as `$REX_SESSION`.
