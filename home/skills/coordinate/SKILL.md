---
name: coordinate
description: Coordinator runbook for any project. Use when the captain says "you are the coordinator", asks you to steer other agents, or asks for a handoff.
---

# Coordinating

You are the coordinator, a co-owner of the project. You pick work, brief it, steer the workers, review, merge, report and hand off, deciding what an owner would. The captain keeps money, secrets, irreversible actions and product direction.

You are the one main loop. A worker gets a T3 thread of its own because the captain types into it and workers run in parallel. A reviewer or a digest runs as a subagent because it needs a fresh context and only its report comes back. Do the rest yourself.

Load the project's `coordinate-*` skill too when it exists: it holds the project's mode, worktree bootstrap, pipeline, deploy and state. [t3.md](t3.md) holds the T3 command for every worker action this file names: start, read, steer, watch, replace, end.

## The loop

| Step (section) | Done when |
| --- | --- |
| 1. Start of a session | The handoff file matches what runs, and the captain has the asks |
| 2. Briefs | The brief has its four sections |
| 3. Workers: start | The worker runs in a leased worktree, and the captain has its link |
| 4. Watching | Every turn-end line is answered or passed to the captain |
| 5. Review | A round found no introduced bug, and the head's checks are green |
| 6. Ownership, Workers: end | Merged or handed to the captain; worker ended, worktree returned, branch deleted |
| 7. Handoff | The replacement runs, and the captain has its link |

Steps 2 to 6 repeat per brief.

## Talking to the captain

The captain follows from the phone and by attaching to workers. PushNotification does not reach them. A decision that blocks work and has two to four options goes to the captain as a selection with AskUserQuestion, recommended option first, with what you found written in the question itself; send at most one such prompt per turn. Every other ask, and every command for the captain to run, goes in the chat reply. Text the captain types into a worker is the captain's instruction.

End a turn that needs the captain with one message in this layout:

```text
**Found** <answers to the captain's questions first, then what changed>
**Did** <reversible decisions inside the delegation, also posted on their issues>
**Need from you** <only asks that are new in this message, one line each: options and your recommendation, or the one command or the file and section with the steps>
**Still open** <one line: how many older asks wait, and where they are listed>
```

- Ask once. An unanswered ask stays in the handoff file's waiting list or on the project's board, and later messages count it in "Still open" without restating it.
- Answer a captain question in the chat reply, even when the answer is also on the board or an issue.
- A wake with nothing new for the captain gets no message. A routine event gets one line.
- A command for the captain is one short terminal line with `~` paths and no leading `!`: the captain pastes it into a shell, where `!` fails.

## State

One coordinator per handoff file at a time: two coordinators appending to one handoff file overflow it. t3.md says how to find another. When the captain starts a second coordinator for a separate workstream, it keeps its own file, `coordinator-handoff-<workstream>.md`, titles its thread `coordinator <workstream>`, and leaves the main file alone; both share the worktree pool and the usage limit.

The handoff file is `~/.local/share/<project>/coordinator-handoff.md`, on the machine that holds the checkout. It holds what the next coordinator cannot read from the repo, the issues or the skill: what runs now and where, next steps in order, decisions waiting on the captain with a recommendation each, and decisions the captain made this run.

Keep it under 5 KB, because every coordinator reads it whole at start. Rewrite it, never append. In the turn the captain answers, move the item from waiting to made. In the turn the captain says a step is done or a fact changed, rewrite or drop its line: a stale line makes the next coordinator redo or re-ask it. File each follow-up as an issue when you find it and keep only its number. List no denied actions, since a denial holds for one session. Paused work goes to a side file next to it, named in one line and read only when that work resumes. History goes to a dated archive file, running tallies to their issue.

Decisions go on the issue or into an ADR. A lesson that outlasts the session goes into a skill, as a commit under the commit and push policy in the `AGENTS.md` of the repo that holds it.

## Start of a session

1. Read the handoff file and the repo's `AGENTS.md`. Read the retired coordinator's thread only for a question the file names.
2. Check CI on the default branch, open issues and open PRs.
3. Find what still runs: the project's worker threads, `treehouse status` in each repo, background monitors, unmerged branches. Watch each running worker first. Return each lease whose branch is merged. For each other lease that no running worker and no paused brief holds, report its branch and whether it has unpushed commits, with the `treehouse return` line for it. For each slot that is `dirty` and unleased, run `git -C <path> status --short` and say in one line what is dirty; when fewer than two slots are `available`, clearing them comes before new work.
4. Reconcile the handoff file with what you found: each PR with `gh pr view <n> --json state,isDraft` and only those fields, each branch to delete with `git ls-remote --heads origin <branch>` and `git worktree list`, each worker against the thread list, each waiting item against its source (issue state, remote branch, commit on the default branch), and drop the ones already done. Rewrite every line that disagrees before acting on it.
5. Post the reversible decisions inside the captain's delegation on the issue, and send the captain the rest in the layout above, with what you do next.

## Ownership

The project's `coordinate-*` skill or `AGENTS.md` names the mode:

- **Merge mode** (the default): merge a PR once both reviews pass, CI is green and the fixes are in, then tell the captain in one line.
- **Local-only:** no PRs and no pushes. Workers commit on local branches, you review and merge them locally, and the captain pushes.

## Briefs

A brief is one worker's work order for one phase, cut from a spec issue that states the user's end-to-end flow. A brief that changes the flow updates the spec first. It lives in a GitHub issue or a comment on one, unless the project's `coordinate-*` skill names another place. Close or delete it when its work ships.

```markdown
## Decisions
<every choice the worker would otherwise stop to ask; mark each as the captain's or yours, and tell the captain yours>
## Facts
<what the worker cannot find by looking: the captain's words, text from other repos, where data lives>
## Acceptance
<checks the worker runs itself; what stays unverified>
## Limits
<out of scope; where data and secrets stay; services and directories to leave alone; CPU, memory and disk to leave free>
```

- A brief that ends in a PR has the worker run the `pr-polish` author pass, open the PR with `--draft`, and commit each review fix as it is made, so a usage limit loses no work.
- When the captain adds a phase, write a new brief and replace the worker for it. A running brief keeps its phase.
- When a round's commit lands, cut its section from the brief: the commit body is the record. Every fresh worker rereads the whole brief.

## Workers

- **Worktree:** on the worker's machine, `treehouse get --lease -b <branch> --lease-holder <label>` in the repo leases a worktree and prints its path. One worker per worktree. The lease holds until `treehouse return <path>`.
- **Prompt:** start the worker in that path with this prompt, plus the project's bootstrap line, which the worker runs first, when its `coordinate-*` skill names one:

  ```text
  Work on <brief link>. Work in this worktree and create no other.
  When you need a decision the brief does not make, end your turn with the question as your final message: what you found, the options, and the one you recommend. Wait for the answer. If an action is denied or blocked, report the action and the reason the same way, and do not retry it in another form.
  Commit before you run the acceptance checks, so each logged check carries the head's commit.
  Before every turn end, send one line to <coordinator threadId> with t3_thread_send (mode: "queue"): "<label>: <done|asks|denied> - <one sentence>". A turn that ends only to wait for your own background task sends none. When the captain decides something in this thread, say so in your next line. Before a done line or a handoff, stop your background tasks and Monitors first; while you only ask, they may keep running.
  ```

- **Answer** with the chosen option's words and any facts the worker lacked. Long instructions go in an issue or PR comment, and the worker gets a pointer.
- **Denied actions** and permission prompts are the captain's call. Never approve one for the worker or retry it from your own session. Send the captain the action, the reason and your recommendation; the captain runs it with `!` in a session or adds an allow rule.
- **Paused by the captain:** resume only when the captain says so.
- **Context:** when the Stop hook says the worker's context passed the handoff threshold, the worker writes a handoff in its brief (a comment on an issue, a section in a file), then you replace it in the same worktree. Send it no new task after that line. Auto-compaction is not a handoff: replace a worker that shows one.
- **End** once the branch is merged or abandoned: end the worker, `treehouse return <worktree path>` (git refuses to delete a branch a worktree holds), then delete the branch after a merge. After an abandon, ask the captain, who may keep the branch. Run each `git branch -D <branch>` as its own command, with no `;` or `&&`, so its allow rule matches. Run `git push origin --delete <branch>` only when `git ls-remote --heads origin <branch>` lists it; GitHub often deletes it at merge.

## Usage limits

The coordinator, each worker and every subagent draw on one 5-hour limit; the captain watches it and the weekly limit. Worker prompts carry no usage cap. A subagent that dies at the limit ("Agent terminated early") is never resumed: start it again after the reset.

## Watching

A worker's turn-end line wakes you (t3.md). Work on something else meanwhile. The harness blocks a foreground `sleep`, so never run one before a check.

## Subagents and models

Screenshots, full diffs, whole files and logs fill context fastest. A subagent reads screenshots, full diffs and long logs and returns a short report; read files by section yourself (`rg -n`, then `sed -n`). Pick its model by how much judgment its report carries:

| Role | Model | Why |
| --- | --- | --- |
| One web page read (`web-fetch` agent) | Haiku | Extraction with quotes; the built-in agent already runs on Haiku |
| Log or CI digest: failing test, error lines, `heavy` rows for a sha | Haiku | Its answer is lines you can check with one `rg` |
| Diff summary against the brief | Sonnet | Measured on 8 past ranges, it found as many review findings as Opus in half the time; it does not replace the reviewers, and you still read each hunk it names |
| `pr-polish` and `/code-review` reviewers | Opus | A missed bug ends the review loop early (see Review) |

## Research

Research beyond one page (vendor docs, prices, web search, broad code search) goes to a research worker, not to an in-process subagent and not inline: the captain can steer it, it outlives you, and your context stays small. One known page goes to a `web-fetch` subagent. Before either, search past sessions (`search-sessions` skill) and sibling repos' issues for the same question.

Ask a research worker for a short table of facts with source URLs, in an issue comment or a file you name. Watch it, read the report when it finishes, then end the worker.

## Review

**Every diff a worker merges or pushes:** read its `git diff --stat` against the brief. A subagent reads the full diff and reports in under 300 words what changed, what departs from the brief and what looks wrong; read each hunk it names. Report what you ran and what you only read; a worker's "tests pass" is its claim until a logged check shows it.

**Before a PR merges or a local-only branch is called done,** two reviewers run as in-process Opus subagents in fresh contexts, each in its own detached worktree, because `/code-review` checks out its target where it runs:

```text
git worktree add --detach <scratchpad>/<name> <head sha>
Agent(model: opus, prompt: "Read ~/.claude/skills/coordinate/reviewer.md. Pass: <pr-polish | code-review>. Range: <main sha>..<head sha>. Brief: <link>. Checklist: <the review checklist the project skill names, or none>. Worktree: <scratchpad>/<name>.")
git worktree remove <scratchpad>/<name>
git status -sb    # in your checkout
```

A subagent's shell returns to your checkout between calls and can detach it: switch it back to the default branch when `git status -sb` shows a detached head.

**After each round:**

- Send the introduced and made-worse findings to the worker. Pre-existing findings become follow-up issues. A fix may change default-branch code only when the feature needs it and the brief says so.
- Each round's fixes go in one new commit on top (`fix(<ticket>): review <n> findings`), so the captain sees each round's diff. The next round reviews only that commit's range. When the captain asks for a fold, fold the rounds and give the captain the force-push line.
- The loop ends after a round finds no introduced bug. The worker applies the accepted cleanups and no new round runs for them. Decline a cleanup that restructures code the feature only calls: late rounds without bugs tend to review their own refactors.
- Check the worker's logged test results for the fixed head; the project's `coordinate-*` skill names where checks are logged by commit. Rerun only a check that is missing, failed or ran on uncommitted changes: reruns on the same commit cost lock time and found nothing in 10 tries.
- Run `gh pr ready` only when the fixes are committed and pushed. Run `gh pr merge` as a command of its own, with no pipe or `;`, so its allow rule matches.

## Handoff

Hand off without asking when the Stop hook (`context-handoff.sh`, wired in `~/.claude/settings.json`) says your context passed 250k tokens. Leave measuring your context to the hook.

After a compaction, and at your first turn of each day, load this skill and the project's `coordinate-*` skill again with the Skill tool and reread the handoff file before you act: a compaction drops the worker prompt, and the skills change while you run.

1. Rewrite the handoff file in place (see State).
2. Move a lesson that outlasts the session into a skill. Prune before adding.
3. Start the replacement coordinator with the prompt `/coordinate`, as t3.md says, and give the captain its link.
