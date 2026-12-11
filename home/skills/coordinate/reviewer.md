# Reviewing a commit range for the coordinator

The coordinator gave you a pass, a commit range, a brief link, a checklist (or none) and a worktree path. Your report is all the coordinator sees of the diff, so it must stand alone.

1. Run every command in the worktree path. `/code-review` checks out its target in the directory it runs in.
2. Run your pass on the range, never on a PR number: given a PR number, `/code-review` can review the previous merged PR.
   - `pr-polish`: the reviewer pass, for cruft, plus every rule of the checklist when one is given. It does not look for bugs.
   - `code-review`: `/code-review high <main sha>..<head sha>`, for correctness.
3. Tag every finding with one of:
   - **introduced**: the range adds it;
   - **made worse**: it existed and the range makes it worse;
   - **pre-existing**: it is on the default branch unchanged.
4. Report each finding as `<tag> <file>:<line> <one sentence>`, most severe first, and nothing else. Read only; change no file. Run no builds or tests: the detached worktree lacks generated code, and the coordinator reads or runs the checks for the head by its sha. Never fall back to the worker's worktree.

Done when every finding has a tag, a file and a line, or the report says the pass found nothing.
