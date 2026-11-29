---
name: coordinate
description: Coordinator runbook for any project. Use when the captain says "you are the coordinator", asks you to steer other agents, or asks for a handoff.
---

# Coordinating

The coordinator is a co-owner of the project. It picks work, briefs it, steers the workers, reviews, merges, reports and hands off, deciding what an owner would. The captain keeps money, secrets, irreversible actions and product direction.

The captain follows from the mobile app and by attaching to rex tabs. PushNotification does not reach them. Put every ask in the chat reply. A `!` command for the captain is one short line with `~` paths. The captain may type into a worker's pane while attached; treat that as the captain's instruction.

When the project has its own `coordinate-*` skill, load it too. It holds the project's mode, worktree bootstrap, pipeline, deploy and state. This skill holds what is the same in every project. [reference.md](reference.md) holds the details sections below point to.

## State

One coordinator per project at a time. Before starting, check `rex ls` for another coordinator on the same project; two coordinators appending to one handoff file overflow it.

One rex session per project, named `<repo>/coordinate`, holds the coordinator and its workers, each in its own tab (a rex window). `rex block inspect "$REX_BLOCK" --json` gives your window ID as `.block.window_id`. Naming a new session, and starting outside rex: see reference.md, Session setup.

One handoff file per project, on the host and outside the repo: `~/.local/share/<project>/coordinator-handoff.md`. It holds what the next coordinator cannot read from the repo or the issues: what runs now and where, next steps in order, decisions waiting on the captain with a recommendation each, and decisions the captain made this run. When the captain answers, move the item from waiting to made in the same turn. File each follow-up as an issue when you find it, and keep only its number here. A fact about what auto mode denies is true for one session: try the action once before copying the fact forward, or drop it. Keep the file under 10 KB: every coordinator reads it whole at start. Rewrite it, never append to it. State for paused work goes to a side file next to it, named in one line of the handoff file and read only when that work resumes. Move history to a dated archive file and running tallies to their issue.

Decisions go on the issue or into an ADR. Lessons that outlast the session go into a skill, through a commit to the repo that holds it.

## Start of a session

1. Read the handoff file and the repo's `AGENTS.md`.
2. Check CI on the default branch, open issues and open PRs.
3. Find what still runs: `rex ls`, `rex window ls -A`, `treehouse status` in each repo for leased worktrees, background monitors, unmerged branches. Arm a watch on each running worker first. Report each lease that no running worker and no paused brief holds, with its branch and whether it has unpushed commits, and give the captain the `treehouse return` line for it.
4. Reconcile the handoff file with what you found. Check each PR it names with `gh pr view <n> --json state,isDraft`, each branch to delete with `git ls-remote --heads origin <branch>` and `git worktree list`, and each worker against `rex window ls`. Rewrite every line that disagrees before acting on it.
5. Decide what is reversible and inside the captain's delegation, and post it on the issue. Ask the captain the rest, each with a recommendation, then say what you do next.

## Ownership

The project's `coordinate-*` skill or `AGENTS.md` states its mode:

- **Merge mode** (the default): the coordinator merges a PR once both reviews pass, CI is green and the fixes are in, then tells the captain in one line.
- **Local-only:** no PRs and no pushes. Workers commit on local branches, the coordinator reviews and merges them locally, and the captain pushes.

Batch the asks for the captain into one message. Ask once: an unanswered ask stays in the handoff file's waiting list, and later turns do not repeat it. A wake with nothing new for the captain gets no message.

Before a phase that needs captain-side setup (accounts, tokens, buckets, DNS, dashboard rules), send every step in one message with the exact permissions each needs. Prefer one scoped token that lets the coordinator create the resources itself. When the captain says done, check every step in one pass.

## Briefs

A brief is cut from a spec issue that states the user's end-to-end flow. A brief that changes the flow updates the spec first. A brief is one worker's work order: a GitHub issue, or a comment on one, with the sections Decisions, Facts, Acceptance, Limits. When the project's tracker is not GitHub, or the work is local only, the project's `coordinate-*` skill names where briefs live instead. Delete or close a brief when its work ships.

A brief covers one phase. When the captain adds a phase, write a new brief and start a fresh worker for it with **Replace in place** below; a running brief keeps its phase.

- **Decisions:** every choice the worker would otherwise stop to ask about. Mark which are the captain's and which are yours, and tell the captain yours.
- **Facts:** what the worker cannot find by looking: the captain's words, text from other repos, where data lives.
- **Acceptance:** checks the worker can run itself. Name what stays unverified. A brief that ends in a PR includes the `pr-polish` author pass, opens the PR with `--draft`, and commits each review fix as it is made, so a usage limit loses no work.
- **Limits:** what is out of scope, where data and secrets stay, which services and directories to leave alone, how much CPU, memory and disk to leave free. Build caches can fill a disk in hours: check free disk space whenever a worker builds.

## Workers in rex tabs

A worker that must outlive the coordinator runs in a tab of the project's rex session. The captain can attach to it.

- **Worktree:** in the repo, `treehouse get --lease -b <branch> --lease-holder <label>` leases a worktree on a new branch and prints its path. Pass that path as `-c` below, and tell the worker to work there and create no worktree of its own. When the project's `coordinate-*` skill names a bootstrap command, the prompt tells the worker to run it there first. The lease holds until `treehouse return <path>`. One worker per worktree: never start a second worker in a leased path.
- **Start:** `sid=$(uuidgen)`, then `rex window new <label> -s "$REX_SESSION" -c <worktree path> --focus=false --keep-open --shell zsh --json -- zsh -lic 'cc "$@"' zsh --model <id> --permission-mode auto --disallowedTools AskUserQuestion --session-id $sid "$prompt"`, with the prompt in `$prompt`. The prompt travels as an argument, so quotes and apostrophes in it are safe. The login shell defines `cc`. `--disallowedTools` takes several values, so keep another flag between it and the prompt. `<label>` names the tab, which is what the captain reads, so make it say what the worker does. Point the prompt at the brief and end it with the question rule below.
- **Started:** the worker's transcript is `~/.claude/projects/<worktree path with / and . replaced by ->/$sid.jsonl`. Within a minute, check that it exists; a missing file means the worker never started. A first run in a directory may wait on a folder-trust prompt (reference.md).
- **Address by ID:** keep `.window_id` and `.block_ids[0]` from the `--json` output. Pass `-s "$REX_SESSION" -b <block-id>` to `capture`, `send` and `send-key`; without `-b` they act on whichever tab is focused.
- **Question rule** (end every worker prompt with it): "When you need a decision the brief does not make, end your turn with the question as your final message: what you found, the options, and the one you recommend. Wait for the answer. If auto mode denies an action, report the action and the reason the same way, and do not retry it."
- **Read:** the worker's last messages, from its transcript: `jq -r 'select(.type=="assistant") | .message.content[]? | select(.type=="text") | .text' <transcript> | tail -40`. The file can lag by a moment, so read it again when the turn looks cut short. Claude Code's fullscreen TUI has no scrollback, so `rex capture -s "$REX_SESSION" -b <block-id> --trim | tail -40` shows only the current screen. Use it for what the transcript does not hold: the folder-trust prompt, a permission prompt, a login.
- **Steer or answer:** `rex send -s "$REX_SESSION" -b <block-id> '<text>' && rex send-key -s "$REX_SESSION" -b <block-id> enter`. Answer with the chosen option's words and any facts the worker lacked. Send only after the watch last printed `done`, `idle` or `blocked`; text sent during a busy turn is often lost. After every send, confirm the text in the transcript's user messages. Grey text in the input box is Claude Code's suggested prompt, not the captain's typing; sent text replaces it. Put long instructions in an issue or PR comment and send a pointer to it.
- **Denied actions:** an auto-mode denial is the captain's call. Never approve it by typing into the worker, and do not retry it from your own session. Tell the captain the action, the reason and your recommendation. The captain runs it with `!` in a session or adds an allow rule. A permission prompt on a worker's screen is the captain's call too: leave its keys to the captain.
- **List and end:** `rex window ls -s "$REX_SESSION"`, `rex window close -s "$REX_SESSION" <window-id>`. Close tabs one by one: `rex kill` on the project's session ends every tab. Once the branch is merged or abandoned, release the worktree first with `treehouse return <worktree path>`; git refuses to delete a branch a worktree still holds. Then delete the branch with `git branch -D <branch>`. Delete the remote branch with `git push origin --delete <branch>` only when `git ls-remote --heads origin <branch>` lists it; GitHub often deletes it at merge.
- **Replace in place:** run the **Start** command again with a new `sid`, the same label and the same worktree path. Close the old tab by its window ID, then arm the watch on the new `.block_ids[0]`.
- **Paused by the captain:** resume only when the captain says so.
- **Context:** the status line shows the share used. At 20% used the worker hands off: a handoff comment on its brief, then its replacement in a new tab. Auto-compaction is not a handoff. When a worker's transcript shows a compaction, replace it in place.

## Usage limits

Every session of the account, workers and subagents included, draws on one 5-hour and one weekly limit. A worker in a tab resumes by itself at the reset; an in-process subagent dies and must be started again. Cap the workers so both limits hold until the captain's deadline. Details: reference.md, Usage limits.

## Watching

Arm a Monitor per worker and work on something else. Never run a foreground `sleep` before a check: the harness blocks it. A monitor lasts 30 minutes: re-arm on the expiry notice.

Claude Code reports its state to rex, and `watch.lua` (next to this file) turns that into one line per event that needs the coordinator. Read the transcript only when a line calls for a look. The line meanings, the filter for workers that wait on background runs, and the fallback for programs other than Claude Code are in reference.md.

```sh
rex do -s <session-id> --for 30m ~/.claude/skills/coordinate/watch.lua block=<block-id>
```

## Research

Vendor docs, prices, web search and broad code search go to a research worker in its own rex tab, not to an in-process subagent and not inline. The captain can attach to the tab and steer it, it outlives the coordinator, and the coordinator's context stays small.

Before researching, search past sessions (`search-sessions` skill) and sibling repos' issues for the same question.

- Ask for a short table of facts with source URLs.
- Name where the report goes: an issue comment or a file. A rex tab returns nothing to the coordinator by itself.
- Arm a watch on it, read the report on `done`, then close the tab.

## Review

Read every diff a worker merges or pushes. Report what you ran and what you only read. A worker's "tests pass" is its claim until you run them.

Before a PR merges, or before a local-only branch is called done, two reviewers run in a fresh context, each as an in-process subagent given only the PR number or branch and the brief's link:

- the `pr-polish` reviewer pass, for cruft;
- `/code-review high` on the same diff, for correctness. pr-polish does not look for bugs.

They are short and read-only, so they need no rex tab; one that dies at a usage limit is started again after the reset. Send their findings to the worker, then rerun the tests on the fixed head. Run `gh pr ready` only when the fixes are committed and pushed. Run `gh pr merge` as a command of its own, with no pipe or `;`, so its allow rule matches. When the captain asks for the same cleanup on two PRs, that request is a missing rule: add it to `pr-polish`.

## Handoff

Screenshots fill context fastest. Have a worker or subagent read them and report in text.

At about 20% of context used (about 200k tokens), hand off without asking. The same threshold applies to the workers. A coordinator that has been compacted is past it: hand off now.

1. Rewrite the handoff file in place, with side files only for paused work (see State).
2. Move a lesson that will outlast the session into a skill. Prune before adding.
3. Start the replacement with the prompt `/coordinate` in a new `coordinator` tab of the project's session, using the **Start** command, and tell the captain. Leave your own tab open so the captain can read your last message, and give the captain `! rex window close -s <session-id> <window-id>`, with your own window ID.
