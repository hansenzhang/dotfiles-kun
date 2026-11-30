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

Run it as one command, since shell variables do not carry between calls. Drop `--changed-after` for the whole archive. `monicas-macbook-pro` and `monicas-macbook-pro-3` hold copies of the same sessions: deduplicate by session id. Exclude the current session. Read each session with `cs show <host>:<session-id>`.

With more than about 8 coordinator sessions, split the reading across up to 4 in-process subagents, grouped by the project the coordinator steered. That is not always its cwd: a coordinator can run in one checkout and steer workers in another repo, so read its worker launches and PR links. Give each this section and section 3, and ask for counts and short quotes with `<host>:<session-id>` and time.

## 3. What to look for

Count each, and trace it to the file and section of the skill that caused it or failed to prevent it:

- **Captain corrections:** the captain repeats an instruction, says "no", "stop", "I said", or does a step the coordinator should have done.
- **Tool failures:** refused or failed calls (`capability_denied`, auto-mode denials, `InputValidationError`) and retries of the same call.
- **Missed wakes:** a worker's question or `done` that sat unread until the captain asked; duplicate wakes from stacked monitors.
- **Rule breaks:** a push to `main` here, a second coordinator on one project, a worker started without the turn-end line or question rule, a merge without both reviews, `/code-review` given a PR number, a handoff file over 10 KB or appended to, a lease never returned.
- **Handoffs:** context lost across a coordinator or worker handoff, a compaction instead of a handoff, a replacement that redid finished work.
- **Usage limits:** work lost at a limit, workers started past what the weekly limit could hold.
- **Captain asks:** the same question asked twice, or an ask the captain had to dig out of a worker.

Also read each handoff file the sessions used (`~/.local/share/<project>/coordinator-handoff.md`, on the host that ran them) for stale lines and rules that belong in the skill.

## 4. Did last week's edits work

For each edit in the last report, run its regex:

```sh
cs rule home/skills/coordinate/SKILL.md '<regex>'          # assistant text
cs rule home/skills/coordinate/SKILL.md '<regex>' --bash   # Bash commands
```

Compare the row of the edit's commit with the row before it. `cs rule` reads only `SKILL.md`; for a change to `t3.md` or `rex.md`, count by hand in the window's sessions. Report a shift as consistent with the edit working, never as proof, and say when a row has fewer than about 20 sessions.

## 5. The skill files themselves

- Contradictions between `SKILL.md`, `t3.md`, `rex.md` and `home/AGENTS.md`.
- Dated facts ("on 2026-11-30 ...") about tool behavior: check whether each still holds, and delete it when the tool changed.
- Rules no session in the last 4 audits needed: candidates to prune.
- Lines that break the `writing-for-agents` bar.

## 6. Report and edits

Write the report to `~/.local/share/coordinate-audit/<today>.md`:

- **Summary:** sessions read per host and harness, and the top three problems.
- **Last week's edits:** each with its `cs rule` rows and verdict.
- **Friction:** ranked by count times cost, each with evidence and the file and section it traces to.
- **Proposed edits:** target file, current text, replacement. Prefer pruning to adding.
- **Edits:** filled in once applied: each edit's commit and the regex that marks it being followed or broken.
- **Not verified:** what you could not check, such as Codex sessions or a host that did not sync.

Show the captain the summary and the proposed edits, and wait for approval. Then apply the approved edits on a branch, open a PR under this repo's `AGENTS.md` merge mode, and fill in the report's Edits section.
