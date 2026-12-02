---
name: coordinate
description: Coordinator runbook for any project. Use when the captain says "you are the coordinator", asks you to steer other agents, or asks for a handoff.
---

# Coordinating

The coordinator is a co-owner of the project. It picks work, briefs it, steers the workers, reviews, merges, reports and hands off, deciding what an owner would. The captain keeps money, secrets, irreversible actions and product direction.

The captain follows from the phone and by attaching to workers. PushNotification does not reach them. Put every ask in the chat reply. The captain may type into a worker directly; treat that as the captain's instruction.

When the project has its own `coordinate-*` skill, load it too. It holds the project's mode, worktree bootstrap, pipeline, deploy and state. This skill holds what is the same in every project.

## T3

Workers run in T3 Code threads. [t3.md](t3.md) holds every command that starts, reads, steers, watches and ends one: where this skill says start, read, steer, watch, replace or end a worker, use its command.

## State

One coordinator per project at a time. Before starting, check T3 for another coordinator on the same project; two coordinators appending to one handoff file overflow it.

One handoff file per project, on the machine that holds the checkout and outside the repo: `~/.local/share/<project>/coordinator-handoff.md`. It holds what the next coordinator cannot read from the repo, the issues or the skill: what runs now and where, next steps in order, decisions waiting on the captain with a recommendation each, and decisions the captain made this run. When the captain answers, move the item from waiting to made in the same turn. When the captain says they did a step or a fact changed, rewrite or drop its line in the same turn: a stale line sends the next coordinator to redo or re-ask it. File each follow-up as an issue when you find it, and keep only its number here. List no denied actions: a denial is true for one session. Keep the file under 5 KB: every coordinator reads it whole at start. Rewrite it, never append to it. State for paused work goes to a side file next to it, named in one line of the handoff file and read only when that work resumes. Move history to a dated archive file and running tallies to their issue.

Decisions go on the issue or into an ADR. Lessons that outlast the session go into a skill, through a commit on a local branch of the repo that holds it, under that repo's `AGENTS.md` push policy. A captain's "merge to main" covers that one merge.

## Start of a session

1. Read the handoff file and the repo's `AGENTS.md`. The handoff file is the retired coordinator's record: read that coordinator's thread only for a question the file names.
2. Check CI on the default branch, open issues and open PRs.
3. Find what still runs: the project's worker threads, `treehouse status` in each repo for leased worktrees, background monitors, unmerged branches. Watch each running worker first. Report each lease that no running worker and no paused brief holds, with its branch and whether it has unpushed commits, and give the captain the `treehouse return` line for it.
4. Reconcile the handoff file with what you found. Check each PR it names with `gh pr view <n> --json state,isDraft` and only those fields, each branch to delete with `git ls-remote --heads origin <branch>` and `git worktree list`, and each worker against the thread list. Check each waiting item against its source (issue state, remote branch, commit on the default branch) and drop the ones already done. Rewrite every line that disagrees before acting on it.
5. Decide what is reversible and inside the captain's delegation, and post it on the issue. Ask the captain the rest, each with a recommendation, then say what you do next.

## Ownership

The project's `coordinate-*` skill or `AGENTS.md` states its mode:

- **Merge mode** (the default): the coordinator merges a PR once both reviews pass, CI is green and the fixes are in, then tells the captain in one line.
- **Local-only:** no PRs and no pushes. Workers commit on local branches, the coordinator reviews and merges them locally, and the captain pushes.

Batch the asks for the captain into one message. Ask once: an unanswered ask stays in the handoff file's waiting list, and later turns do not repeat it. A wake with nothing new for the captain gets no message.

Before a phase that needs captain-side setup (accounts, tokens, buckets, DNS, dashboard rules), send every step in one message with the exact permissions each needs. Prefer one scoped token that lets the coordinator create the resources itself. When the captain says done, check every step in one pass.

## Briefs

A brief is cut from a spec issue that states the user's end-to-end flow. A brief that changes the flow updates the spec first. A brief is one worker's work order: a GitHub issue, or a comment on one, with the sections Decisions, Facts, Acceptance, Limits. When the project's tracker is not GitHub, or the work is local only, the project's `coordinate-*` skill names where briefs live instead. Delete or close a brief when its work ships.

A brief covers one phase. When the captain adds a phase, write a new brief and replace the worker for it; a running brief keeps its phase.

A brief holds the decisions still in force and the open round. When a round's commit lands, cut its section: the commit body is the record. Every fresh worker rereads the whole brief.

- **Decisions:** every choice the worker would otherwise stop to ask about. Mark which are the captain's and which are yours, and tell the captain yours.
- **Facts:** what the worker cannot find by looking: the captain's words, text from other repos, where data lives.
- **Acceptance:** checks the worker can run itself. Name what stays unverified. A brief that ends in a PR includes the `pr-polish` author pass, opens the PR with `--draft`, and commits each review fix as it is made, so a usage limit loses no work.
- **Limits:** what is out of scope, where data and secrets stay, which services and directories to leave alone, how much CPU, memory and disk to leave free. Build caches can fill a disk in hours: check free disk space whenever a worker builds.

## Workers

- **Worktree:** in the repo, on the machine the worker runs on, `treehouse get --lease -b <branch> --lease-holder <label>` leases a worktree on a new branch and prints its path. Start the worker in that path, and tell it to work there and create no worktree of its own. When the project's `coordinate-*` skill names a bootstrap command, the prompt tells the worker to run it there first. The lease holds until `treehouse return <path>`. One worker per worktree: never start a second worker in a leased path.
- **Prompt:** point it at the brief, and end it with the question rule.
- **Question rule:** "When you need a decision the brief does not make, end your turn with the question as your final message: what you found, the options, and the one you recommend. Wait for the answer. If auto mode denies an action, report the action and the reason the same way, and do not retry it."
- **Answer:** with the chosen option's words and any facts the worker lacked. Put long instructions in an issue or PR comment and send a pointer to it.
- **Denied actions:** an auto-mode denial is the captain's call. Never approve it for the worker, and do not retry it from your own session. Tell the captain the action, the reason and your recommendation. The captain runs it with `!` in a session or adds an allow rule. A permission prompt on a worker is the captain's call too.
- **End:** once the branch is merged or abandoned, end the worker, then release the worktree with `treehouse return <worktree path>`; git refuses to delete a branch a worktree still holds. Then delete the branch with `git branch -D <branch>`. Delete the remote branch with `git push origin --delete <branch>` only when `git ls-remote --heads origin <branch>` lists it; GitHub often deletes it at merge.
- **Paused by the captain:** resume only when the captain says so.
- **Context:** when the Stop hook says its context passed 200k tokens, the worker hands off: a handoff comment on its brief, then its replacement in the same worktree. Auto-compaction is not a handoff. When a worker shows a compaction, replace it.

## Usage limits

Every Claude session of the account draws on one 5-hour limit: the coordinator, each worker and each worker's subagents.

- An in-process subagent (Agent tool) dies at the limit with "Agent terminated early" and is never resumed. Start it again after the reset.
- Cap the workers so the 5-hour limit holds, and tell each worker its cap. Leave the weekly limit to the captain unless they name it.

## Watching

Watch every worker through the wake in t3.md, and work on something else meanwhile. Never run a foreground `sleep` before a check: the harness blocks it. A routine event gets one line to the captain.

## Research

Vendor docs, prices, web search and broad code search go to a research worker of its own, not to an in-process subagent and not inline. The captain can follow and steer it, it outlives the coordinator, and the coordinator's context stays small.

Before researching, search past sessions (`search-sessions` skill) and sibling repos' issues for the same question.

- Ask for a short table of facts with source URLs.
- Name where the report goes: an issue comment or a file.
- Watch it, read the report when it finishes, then end it.

## Review

Check every diff a worker merges or pushes. Read its `git diff --stat` against the brief yourself, and give the full diff to an in-process subagent that reports in under 300 words what changed, what departs from the brief and what looks wrong. Read a hunk yourself when the report names it. Report what you ran and what you only read. A worker's "tests pass" is its claim until you run them.

Before a PR merges, or before a local-only branch is called done, two reviewers run in a fresh context, each as an in-process subagent given only the commit range (`<main sha>..<head sha>`) and the brief's link:

- the `pr-polish` reviewer pass, for cruft;
- `/code-review high` on the same diff, for correctness. pr-polish does not look for bugs. Given a PR number, `/code-review` can review the previous merged PR instead, so give it the commit range.

Each reviewer tags every finding: introduced by the range, made worse by it, or pre-existing on the default branch. Pre-existing findings become follow-up issues, not worker tasks. A fix may change default-branch code only when the feature needs it, and the brief says so.

Each review round's fixes go in one new commit on top (`fix(<ticket>): review <n> findings`), never amended into earlier commits, so the captain sees each round's diff. The next round reviews only that commit's range. The captain rewrites history at the end if they want.

The loop ends after a round finds no introduced bug: the worker applies the accepted cleanups and no new round runs for them. Decline a cleanup whose fix restructures code the feature only calls. Late rounds without bugs tend to review their own refactors.

Run each in a detached worktree of its own (`git worktree add --detach <scratchpad>/<name> <head sha>`, removed after), never the coordinator's checkout: `/code-review` checks out its target in the directory it runs in, whatever the prompt says. An in-process subagent's shell returns to the coordinator's checkout between calls, so it can detach that checkout anyway: after each review, run `git status -sb` there and switch back to the default branch. They are short and read-only, so they need no worker of their own; one that dies at a usage limit is started again after the reset. Send their findings to the worker, then check the worker's test results for the fixed head. Rerun only a check that is missing, failed or ran on uncommitted changes; the project's `coordinate-*` skill names where checks are logged by commit. Reruns on the same commit cost lock time and found nothing in 10 tries. Run `gh pr ready` only when the fixes are committed and pushed. Run `gh pr merge` as a command of its own, with no pipe or `;`, so its allow rule matches. When the captain asks for the same cleanup on two PRs, that request is a missing rule: add it to `pr-polish`.

## Handoff

Big reads fill context fastest: screenshots, full diffs, whole files and logs. A worker or subagent reads screenshots and full diffs and reports in text. Read files and logs by section: `rg -n` for the lines, then `sed -n`.

When the Stop hook (`context-handoff.sh`, wired in `~/.claude/settings.json`) says your context passed 200k tokens, hand off without asking. Do not check your context size yourself. A coordinator that has been compacted is past it: hand off now.

1. Rewrite the handoff file in place, with side files only for paused work (see State).
2. Move a lesson that will outlast the session into a skill. Prune before adding.
3. Start the replacement coordinator with the prompt `/coordinate`, as t3.md says, and tell the captain where it runs.
