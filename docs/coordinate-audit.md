# Weekly coordinate skill audit

A prompt for one agent session, run once a week from this repo: "run docs/coordinate-audit.md". It measures how coordinators and workers used the `coordinate` skill since the last audit, checks whether last week's edits changed behavior, and proposes edits to the skill files.

Read first: `home/skills/coordinate/` (all files), `home/skills/search-sessions/SKILL.md`, `home/skills/writing-for-agents/SKILL.md`, `home/AGENTS.md` and this repo's `AGENTS.md`.

## Privacy

This repo is public. Reports, commits and PRs name no project other than this repo: write "a private project" or "project A". Before pushing, run `git diff origin/main | rg -i '<each project name you saw>'` and expect no match. Quote transcripts only in the local report.

## 1. Window and last report

Reports live in `~/.local/share/coordinate-audit/<YYYY-MM-DD>.md`, outside the repo. The window starts at the newest report's date. With no report, it covers the whole archive, which starts at the first coordinator session on 2026-11-16. Read that report: its "Edits" section lists last week's rule changes and the regex for each.

## 2. Sessions in the window

```sh
cd ~/claude-sessions && d=$(mktemp -d)
fd -e jsonl --changed-after <window start, YYYY-MM-DD> . | rg -v /subagents/ > $d/files
# coordinators: sessions that loaded the skill
xargs rg -l 'Base directory for this skill: \S+/skills/coordinate\b' < $d/files > $d/coord
# workers: prompts that carry the question rule, minus coordinators
xargs rg -l 'When you need a decision the brief does not make' < $d/files | rg -vxFf $d/coord > $d/workers
wc -l $d/*
```

Run it as one command, since shell variables do not carry between calls. Drop `--changed-after` for the whole archive. Some host folders hold copies of the same sessions (`ls ~/claude-sessions`): deduplicate by session id. Exclude the current session. Then sort the coordinator files into three kinds, because `cs handoff` and the regex count them all as coordinators: a side chat (its first own user message starts "You are in a side chat"), a worker that loaded the skill (its first message is a worker prompt), and a coordinator run. Read side chats for decisions that never reached the main thread. Find workers started without the question rule from each coordinator's `t3_thread_launch` inputs. Read each session with `cs show <host>:<session-id>`.

With more than about 8 coordinator sessions, split the reading across up to 4 in-process subagents, grouped by the project the coordinator steered. That is not always its cwd: a coordinator can run in one checkout and steer workers in another repo, so read its worker launches and PR links. Give each this section and section 3, and ask for counts and short quotes with `<host>:<session-id>` and time.

## 3. What to look for

Count each, and trace it to the file and section of the skill that caused it or failed to prevent it:

- **Captain corrections:** the captain repeats an instruction, says "no", "stop", "I said", or does a step the coordinator should have done.
- **Tool failures:** refused or failed calls (`capability_denied`, auto-mode denials, `InputValidationError`) and retries of the same call.
- **Missed wakes:** a worker's question or `done` that sat unread until the captain asked; duplicate wakes.
- **Rule breaks:** a push to `main` here, a second coordinator on one project, a worker started without the turn-end line or question rule, a merge without both reviews, `/code-review` given a PR number, a handoff file over 5 KB or appended to, a lease never returned, a plain `git worktree` made beside the pool, a compaction with no skill reload after it.
- **Handoffs:** context lost across a coordinator or worker handoff, a compaction instead of a handoff, a replacement that redid finished work.
- **Usage limits:** work lost at the 5-hour limit.
- **Captain asks:** the same question asked twice, an ask for something already done, or an ask the captain had to dig out of a worker.
- **Blocks:** what the coordinator waited on (a captain push, a rerun, a denied action, a usage limit, a full worktree pool) and for how long; what the captain had to do by hand, dig out or carry between threads.
- **Repeats:** an ask restated in later messages, a check rerun on the same commit, a reconcile redone after a handoff, a worker line forwarded from a retired coordinator.
- **Context:** tool-result bytes by tool and the ten largest results per coordinator run; active minutes between start and retirement.

## 3b. Handoff files

Read every handoff file on every host, whether or not a session in the window used it: `ls ~/.local/share/*/coordinator-handoff*.md` on every machine that holds a checkout. Also run `treehouse status` in each repo the handoff names and check its lease and free-slot lines against it. Check each line against its source, and count these smells:

- **Stale asks:** a waiting item already done. Check issues with `gh issue view <n> --json state`, branches with `git ls-remote --heads origin <branch>`, and commits with `git branch -r --contains <sha>`. A commit hash that no longer exists was rewritten. A project that keeps captain tasks on a board lists them there: check each open task against its source the same way.
- **Coordinator work handed to the captain:** branch deletes, issue closes and other reversible steps inside the coordinator's delegation.
- **Removed rules that survive:** a handoff at a context percentage (the Stop hook replaced it), weekly-limit planning, lists of denied actions. Also search the project `coordinate-*` skills and `~/.claude/projects/*/memory`.
- **Rules that belong in the skill,** or that restate or contradict it.
- **Size and shape:** over 5 KB, history or appended sections, paused-work state that belongs in a side file.

Trace each smell to the skill section that let it in, usually State or step 4 of Start of a session. Do not edit a handoff file that a running coordinator owns. List its fixes in the report for that coordinator.

## 3c. Handoff cost

```sh
cs handoff --since <window start>          # add --list for one row per session
```

Recompute the session count, the peak and the compactions over coordinator runs only (section 2), and say who typed each compaction: `jq 'select(.isCompactSummary or .subtype=="compact_boundary")'` shows `trigger: manual` for a `/compact` by the captain. Report how each run ended: the hook, the captain, or a limit.

It reports, over the coordinator sessions in the window, the median start context, the calls and tokens before the first act, the share of input tokens spent before first acts and on calls past 150k, and compactions. Compare each number with the last report's:

- Start context or calls before the first act going up: the handoff file or the start-of-session steps grew. Trace it to State or Start of a session.
- Compactions: a session ran past the Stop hook. Find out why it did not hand off.
- Before changing the handoff threshold, run a trial: set `CONTEXT_HANDOFF_TOKENS` for some sessions, then compare their rows (and the captain corrections from section 3) with sessions at the default.

## 4. Did last week's edits work

For each edit in the last report, run its regex:

```sh
cs rule home/skills/coordinate/SKILL.md '<regex>'          # assistant text
cs rule home/skills/coordinate/SKILL.md '<regex>' --bash   # Bash commands
```

Compare the row of the edit's commit with the row before it. `cs rule` reads only `SKILL.md`; for a change to `t3.md`, count by hand in the window's sessions. Report a shift as consistent with the edit working, never as proof, and say when a row has fewer than about 20 sessions.

With no Edits section in the last report, take the commits from `git log --since=<window start> -- home/skills/coordinate` and write a regex for each from its diff.

## 5. The skill files themselves

- Contradictions between `SKILL.md`, `t3.md` and `home/AGENTS.md`.
- Dated facts ("on 2026-11-30 ...") about tool behavior: check whether each still holds, and delete it when the tool changed.
- Rules with no use in the window: count the tool calls or messages that show each rule followed (a subagent role launched, a command run) and list the ones at 0 or 1 as candidates to prune. Check the project `coordinate-*` skill, the repo's hooks and its allow rules for rules that contradict the skill.
- Lines that break the `writing-for-agents` bar.

## 6. Report and edits

Write the report to `~/.local/share/coordinate-audit/<today>.md`:

- **Summary:** sessions read per host, the `cs handoff` numbers, and the top three problems.
- **Last week's edits:** each with its `cs rule` rows and verdict.
- **Blocks, Repeats:** the two tables from section 3, with counts and waits.
- **Friction:** ranked by count times cost, each with evidence and the file and section it traces to. Label each finding counted or inferred.
- **Proposed edits:** target file, current text, replacement. Prefer pruning to adding.
- **Edits:** filled in once applied: each edit's commit and the regex that marks it being followed or broken.
- **Not verified:** what you could not check, such as Codex sessions or a host that did not sync.

Show the captain the summary and the proposed edits, and wait for approval. Then apply the approved edits on a branch, open a PR under this repo's `AGENTS.md` merge mode, and fill in the report's Edits section.
