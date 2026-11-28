"""Search the Claude Code sessions archived in ~/claude-sessions.

cs QUERY...               ranked sessions; opens fzf on a terminal, prints text otherwise
cs show HOST:SESSION      print a session's conversation
cs rule PATH REGEX        per version of home/AGENTS.md or home/skills/NAME/SKILL.md, the
                          sessions that loaded it and their assistant text messages matching REGEX
cs rule PATH REGEX --bash the same, counting Bash commands that match REGEX
"""
import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ARCHIVE = Path.home() / "claude-sessions"
# A cache derived from the archive: each machine builds its own, and deleting it is safe.
INDEX = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "claude-sessions" / "index.db"

SCHEMA = """
create table if not exists files (path text primary key, mtime_ns integer, size integer);
create virtual table if not exists turns using fts5(
    text, path unindexed, host unindexed, session unindexed, cwd unindexed, role unindexed,
    ts unindexed, tokenize = 'porter unicode61');
"""


def message_text(event):
    """The prose of a user or assistant event. Tool calls, tool output and thinking are left out."""
    if event.get("type") not in ("user", "assistant") or event.get("isMeta"):
        return ""
    content = (event.get("message") or {}).get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        blocks = [b for b in content if isinstance(b, dict) and b.get("type") == "text"]
        return "\n".join(b.get("text", "") for b in blocks).strip()
    return ""


def file_turns(path):
    """Yield (text, session, cwd, role, ts) for each turn in a transcript or plan file."""
    if path.suffix == ".md":
        ts = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
        yield path.read_text(errors="replace"), path.stem, "", "plan", ts
        return
    with open(path, errors="replace") as lines:
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue  # a line Syncthing has not finished writing
            if not isinstance(event, dict):
                continue
            text = message_text(event)
            if text:
                yield (text, event.get("sessionId") or path.stem, event.get("cwd", ""),
                       event["type"], event.get("timestamp", ""))


def open_index(index):
    index.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(index)
    db.executescript(SCHEMA)
    return db


def update_index(db, archive):
    """Bring the index in line with the archive, reading only files that changed."""
    indexed = {path: stat for path, *stat in db.execute("select path, mtime_ns, size from files")}
    current = {}
    for pattern in ("*/projects/**/*.jsonl", "*/plans/*.md"):
        for path in archive.glob(pattern):
            stat = path.stat()
            current[str(path.relative_to(archive))] = [stat.st_mtime_ns, stat.st_size]
    stale = [path for path in indexed if indexed[path] != current.get(path)]
    changed = [path for path in current if current[path] != indexed.get(path)]
    if len(changed) > 20:
        print(f"indexing {len(changed)} files", file=sys.stderr)
    with db:
        for path in stale:
            db.execute("delete from turns where path = ?", (path,))
            db.execute("delete from files where path = ?", (path,))
        for path in changed:
            host = path.split("/")[0]
            db.executemany(
                "insert into turns values (?, ?, ?, ?, ?, ?, ?)",
                ((text, path, host, session, cwd, role, ts)
                 for text, session, cwd, role, ts in file_turns(archive / path)))
            db.execute("insert into files values (?, ?, ?)", (path, *current[path]))


def search(db, query, limit=20, project="", mark=("", "")):
    """The best-matching turn of each session, best session first."""
    match = " ".join('"%s"' % term.replace('"', '""') for term in query.split())
    rows = db.execute(
        """select host, session, cwd, role, ts, path, snippet(turns, 0, ?, ?, '…', 30)
           from turns where turns match ? and cwd like ? order by bm25(turns) limit 2000""",
        (*mark, match, f"%{project}%"))
    hits = {}
    for host, session, cwd, role, ts, path, snippet in rows:
        hit = hits.setdefault((host, session), {
            "host": host, "session": session, "cwd": cwd, "role": role, "ts": ts, "path": path,
            "snippet": " ".join(snippet.split()), "count": 0})
        hit["count"] += 1
    return list(hits.values())[:limit]


def show(db, key, at=""):
    """A session's turns in order, starting one turn before timestamp `at` when given."""
    host, _, session = key.partition(":")
    turns = db.execute(
        "select role, ts, text from turns where host = ? and session = ? order by ts, rowid",
        (host, session)).fetchall()
    start = next((i for i, turn in enumerate(turns) if turn[1] == at), 0)
    return turns[max(start - 1, 0):]


def resume_hint(hit):
    if hit["role"] == "plan":
        return str(ARCHIVE / hit["path"])
    return f"claude --resume {hit['session']}  # on {hit['host']}, in {hit['cwd']}"


def pick(hits):
    """Let the user choose a hit in fzf, previewing the conversation around it."""
    lines = "\n".join(
        "\t".join([hit["ts"][:10], hit["host"], Path(hit["cwd"]).name, hit["snippet"],
                   f"{hit['host']}:{hit['session']}", hit["ts"], str(n)])
        for n, hit in enumerate(hits))
    fzf = subprocess.run(
        ["fzf", "--ansi", "--delimiter=\t", "--with-nth=1..4", "--no-sort",
         "--preview", f"{sys.argv[0]} show {{5}} --at {{6}}", "--preview-window=down,65%,wrap"],
        input=lines, stdout=subprocess.PIPE, text=True)
    if fzf.returncode == 0:
        print(resume_hint(hits[int(fzf.stdout.rstrip("\n").split("\t")[-1])]))


SKILL_LOAD = re.compile(r"Base directory for this skill: (\S+)\n")


def normalize(text):
    """Text compared by words alone: transcripts drop a skill's frontmatter and reflow whitespace."""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    return " ".join(text.split())


def rule_loader(path):
    """A function that returns the text of `path` an event records as loaded, or None."""
    if path == "home/AGENTS.md":
        def loaded(event):
            attachment = event.get("attachment") or {}
            if attachment.get("type") == "instructions":
                for f in attachment.get("files") or []:
                    # SDK sessions tag this file "Project", so the path alone identifies it.
                    if f.get("path", "").endswith("/.claude/CLAUDE.md"):
                        return f.get("content", "")
        return loaded
    skill = re.fullmatch(r"home/skills/([^/]+)/SKILL\.md", path)
    if not skill:
        sys.exit(f"cs rule: {path} is not home/AGENTS.md or home/skills/NAME/SKILL.md")
    directory = re.compile(r"/(home|Users)/[^/]+/\.claude/skills/" + re.escape(skill.group(1)) + "/?")

    def loaded(event):
        if event.get("type") != "user":
            return None
        content = (event.get("message") or {}).get("content")
        texts = [content] if isinstance(content, str) else [
            b.get("text") or "" for b in content or [] if isinstance(b, dict)]
        for text in texts:
            load = SKILL_LOAD.match(text)
            if load and directory.fullmatch(load.group(1)):
                body = text[load.end():]
                # Claude Code appends the skill's arguments after the body.
                head, marker, _ = body.rpartition("\n\nARGUMENTS: ")
                return head if marker else body
    return loaded


def rule_versions(repo, path):
    """{normalized text: (short hash, commit date)} for each distinct text, keeping its first commit."""
    log = subprocess.run(["git", "-C", str(repo), "log", "--reverse", "--format=%h %cI", "--", path],
                         capture_output=True, text=True, check=True)
    versions = {}
    for line in log.stdout.splitlines():
        commit, date = line.split()
        shown = subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{path}"],
                               capture_output=True, text=True)
        if shown.returncode != 0:
            continue  # the commit deleted the file
        versions.setdefault(normalize(shown.stdout), (commit, date[:10]))
    return versions


def rule_session(path, loaded, pattern, bash):
    """(session id, loaded text, start time, messages, units, hits) of one main-thread transcript.
    Units count from the event that loaded the text onward."""
    session, text, start, messages, units, hits = None, None, None, 0, 0, 0
    with open(path, errors="replace") as lines:
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            session = session or event.get("sessionId")
            start = start or event.get("timestamp")
            if text is None:
                text = loaded(event)
            if event.get("type") in ("user", "assistant"):
                messages += 1
            # Units before the load ran under some other text, so they do not count.
            if text is None or event.get("type") != "assistant" or event.get("isSidechain"):
                continue
            for block in (event.get("message") or {}).get("content") or []:
                if not isinstance(block, dict):
                    continue
                if bash and block.get("type") == "tool_use" and block.get("name") == "Bash":
                    unit = (block.get("input") or {}).get("command") or ""
                elif not bash and block.get("type") == "text":
                    unit = block.get("text") or ""
                else:
                    continue
                units += 1
                hits += bool(pattern.search(unit))
    return session, text, start, messages, units, hits


def rule(archive, repo, path, regex, bash=False):
    """(deduped sessions, rows): for each version of `path`, the sessions that loaded it and
    how many of their units (assistant text messages, or Bash commands) match `regex`."""
    loaded = rule_loader(path)
    pattern = re.compile(regex, re.M)
    versions = rule_versions(repo, path)
    sessions = {}
    for transcript in Path(archive).glob("*/projects/**/*.jsonl"):
        if "subagents" in transcript.parts:
            continue
        session, text, start, messages, units, hits = rule_session(transcript, loaded, pattern, bash)
        if session and text is not None and messages > sessions.get(session, (0,))[0]:
            sessions[session] = (messages, normalize(text), (start or "")[:10], units, hits)
    rows = {commit: {"version": commit, "date": date, "sessions": 0, "first": None, "last": None,
                     "units": 0, "hits": 0}
            for commit, date in versions.values()}
    rows["uncommitted"] = {"version": "uncommitted", "date": "-", "sessions": 0, "first": None,
                           "last": None, "units": 0, "hits": 0}
    for _, text, start, units, hits in sessions.values():
        row = rows[versions.get(text, ("uncommitted",))[0]]
        row["sessions"] += 1
        row["units"] += units
        row["hits"] += hits
        row["first"] = min(filter(None, [row["first"], start]), default=None)
        row["last"] = max(filter(None, [row["last"], start]), default=None)
    return len(sessions), [row for row in rows.values() if row["sessions"]]


def rule_main(argv):
    parser = argparse.ArgumentParser(
        prog="cs rule", description="Split sessions by the version of a rule file they loaded "
        "and count how often assistant text (or Bash commands) match REGEX.")
    parser.add_argument("path", metavar="PATH", help="home/AGENTS.md or home/skills/NAME/SKILL.md")
    parser.add_argument("regex", metavar="REGEX")
    parser.add_argument("--bash", action="store_true", help="count Bash commands instead of text messages")
    parser.add_argument("--repo", type=Path, help="dotfiles checkout (default: the one ~/.claude/CLAUDE.md links into)")
    args = parser.parse_args(argv)
    repo = args.repo or (Path.home() / ".claude" / "CLAUDE.md").resolve().parent.parent
    sessions, rows = rule(ARCHIVE, repo, args.path, args.regex, args.bash)
    unit = "commands" if args.bash else "messages"
    print(f"{args.path}: {sessions} sessions loaded it, {len(rows)} versions seen")
    print(f"{'version':12} {'committed':10} {'sessions':>8} {'first':10} {'last':10} {unit:>9} {'hits':>7} {'per 100':>7}")
    for row in rows:
        share = 100 * row["hits"] / row["units"] if row["units"] else 0
        print(f"{row['version']:12} {row['date']:10} {row['sessions']:8} {row['first'] or '-':10} "
              f"{row['last'] or '-':10} {row['units']:9} {row['hits']:7} {share:7.1f}")


def main():
    if sys.argv[1:2] == ["rule"]:
        rule_main(sys.argv[2:])
        return
    if sys.argv[1:2] == ["show"]:
        parser = argparse.ArgumentParser(prog="cs show")
        parser.add_argument("key", metavar="HOST:SESSION")
        parser.add_argument("--at", default="", help="start one turn before this timestamp")
        args = parser.parse_args(sys.argv[2:])
        turns = show(open_index(INDEX), args.key, args.at)
        if not turns:
            sys.exit(f"no session {args.key}")
        for role, ts, text in turns:
            print(f"━━ {role} {ts}\n{text}\n")
        return

    parser = argparse.ArgumentParser(prog="cs", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("query", nargs="+")
    parser.add_argument("-n", type=int, default=20, help="sessions to return (default 20)")
    parser.add_argument("-p", "--project", default="", help="only sessions whose cwd contains this")
    args = parser.parse_args()
    interactive = sys.stdout.isatty() and shutil.which("fzf")
    db = open_index(INDEX)
    update_index(db, ARCHIVE)
    try:
        hits = search(db, " ".join(args.query), args.n, args.project,
                      ("\x1b[1;33m", "\x1b[0m") if interactive else ("", ""))
    except sqlite3.OperationalError as error:
        sys.exit(f"bad query: {error}")
    if not hits:
        sys.exit("no matches")
    if interactive:
        pick(hits)
        return
    for hit in hits:
        key = f"{hit['host']}:{hit['session']}"
        print(f"{key}  {hit['ts'][:10]}  {hit['cwd'] or hit['path']}  {hit['count']} matching turns")
        print(f"    {hit['snippet']}")
        print(f"    cs show {key} --at {hit['ts']}")


if __name__ == "__main__":
    main()
