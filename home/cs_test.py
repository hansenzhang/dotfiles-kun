"""Run with: python3 -m unittest home/cs_test.py"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cs  # noqa: E402


def event(role, content, ts, session="s1", **extra):
    return {"type": role, "sessionId": session, "cwd": "/home/me/repo", "timestamp": ts,
            "message": {"content": content}, **extra}


def write(archive, rel, events):
    path = archive / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    return path


class CsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.archive = Path(tmp.name) / "archive"
        self.db = cs.open_index(Path(tmp.name) / "cache" / "index.db")

    def search(self, query, **kwargs):
        cs.update_index(self.db, self.archive)
        return cs.search(self.db, query, **kwargs)

    def test_finds_conversation_text_but_not_tool_output(self):
        write(self.archive, "oci/projects/-home-me-repo/s1.jsonl", [
            event("user", "why does the tailnet relay drop packets", "2026-11-01T10:00:00Z"),
            event("assistant", [{"type": "thinking", "thinking": "secretthought"},
                                {"type": "text", "text": "The relay MTU is too high."},
                                {"type": "tool_use", "name": "Bash", "input": {"command": "toolcall"}}],
                  "2026-11-01T10:00:05Z"),
            event("user", [{"type": "tool_result", "content": "tooloutput relay"}], "2026-11-01T10:00:06Z"),
            event("user", "injected relay skill body", "2026-11-01T10:00:07Z", isMeta=True),
        ])
        hits = self.search("relay")
        self.assertEqual([(h["host"], h["session"], h["count"]) for h in hits], [("oci", "s1", 2)])
        self.assertEqual(hits[0]["cwd"], "/home/me/repo")
        for hidden in ("secretthought", "toolcall", "tooloutput", "injected"):
            self.assertEqual(self.search(hidden), [])

    def test_returns_one_hit_per_session_across_hosts_and_stems_words(self):
        write(self.archive, "oci/projects/p/a.jsonl", [event("user", "deploying the indexer", "t1", "a")])
        write(self.archive, "mac/projects/p/b.jsonl", [event("user", "deploy failed", "t1", "b"),
                                                       event("assistant", "deploy fixed", "t2", "b")])
        hits = self.search("deploy")
        self.assertEqual({(h["host"], h["session"]) for h in hits}, {("oci", "a"), ("mac", "b")})
        self.assertEqual(self.search("deploy", project="nowhere"), [])
        self.assertEqual(len(self.search("deploy", limit=1)), 1)

    def test_punctuation_in_query_is_literal(self):
        write(self.archive, "oci/projects/p/a.jsonl", [event("user", "run claude-sessions-sync now", "t1", "a")])
        self.assertEqual(len(self.search('claude-sessions-sync "now')), 1)

    def test_reindexes_changed_files_and_drops_deleted_ones(self):
        path = write(self.archive, "oci/projects/p/a.jsonl", [event("user", "first draft", "t1", "a")])
        self.assertEqual(len(self.search("draft")), 1)
        write(self.archive, "oci/projects/p/a.jsonl", [event("user", "first draft", "t1", "a"),
                                                       event("assistant", "second draft", "t2", "a")])
        os.utime(path, ns=(1, 1))  # same-size rewrites still differ by mtime
        self.assertEqual(self.search("draft")[0]["count"], 2)
        path.unlink()
        self.assertEqual(self.search("draft"), [])

    def test_skips_half_written_lines(self):
        path = write(self.archive, "oci/projects/p/a.jsonl", [event("user", "complete line", "t1", "a")])
        with open(path, "a") as f:
            f.write('{"type": "user", "message": {"content": "trunc')
        self.assertEqual(len(self.search("complete")), 1)

    def test_indexes_plans(self):
        plan = self.archive / "mac/plans/tidy-otter.md"
        plan.parent.mkdir(parents=True)
        plan.write_text("# Plan\nMigrate the scheduler")
        hit, = self.search("scheduler")
        self.assertEqual((hit["role"], hit["path"]), ("plan", "mac/plans/tidy-otter.md"))

    def test_show_starts_one_turn_before_the_hit(self):
        write(self.archive, "oci/projects/p/a.jsonl", [event("user", "one", "t1", "a"),
                                                       event("assistant", "two", "t2", "a"),
                                                       event("user", "three", "t3", "a"),
                                                       event("assistant", "four", "t4", "a")])
        cs.update_index(self.db, self.archive)
        self.assertEqual([t[2] for t in cs.show(self.db, "oci:a")], ["one", "two", "three", "four"])
        self.assertEqual([t[2] for t in cs.show(self.db, "oci:a", at="t3")], ["two", "three", "four"])
        self.assertEqual(cs.show(self.db, "oci:missing"), [])


def git(repo, *args, date="2026-11-01T00:00:00+00:00"):
    env = {**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    out = subprocess.run(["git", "-C", str(repo), *args], env=env, check=True,
                         capture_output=True, text=True)
    return out.stdout.strip()


def instructions(text, ts, session, file_type="User", **extra):
    return {"type": "attachment", "sessionId": session, "timestamp": ts,
            "attachment": {"type": "instructions", "files": [
                {"path": "/Users/me/.claude/CLAUDE.md", "type": file_type, "content": text},
                {"path": "/Users/me/repo/CLAUDE.md", "type": "Project", "content": "project"}]},
            **extra}


def said(text, ts, session, **extra):
    return event("assistant", [{"type": "text", "text": text}], ts, session, **extra)


def ran(command, ts, session, **extra):
    return event("assistant", [{"type": "tool_use", "name": "Bash", "input": {"command": command}}],
                 ts, session, **extra)


def skill_load(directory, body, ts, session):
    return event("user", [{"type": "text", "text": f"Base directory for this skill: {directory}\n\n{body}"}],
                 ts, session)


class RuleTest(unittest.TestCase):
    """`cs rule` maps each session to the rule version it loaded and counts regex hits."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.archive = Path(tmp.name) / "archive"
        self.repo = Path(tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")
        self.v1 = self.commit("home/AGENTS.md", "# rules\n\n- be brief\n", "2026-11-01T00:00:00+00:00")
        self.v2 = self.commit("home/AGENTS.md", "# rules\n\n- be brief\n- use rg\n", "2026-11-05T00:00:00+00:00")
        # Restoring an earlier text maps to the commit that first produced it.
        self.commit("home/AGENTS.md", "# rules\n\n- be brief\n", "2026-11-07T00:00:00+00:00")

    def commit(self, rel, text, date):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        git(self.repo, "add", rel)
        git(self.repo, "commit", "-q", "-m", rel, date=date)
        return git(self.repo, "rev-parse", "--short", "HEAD")

    def rule(self, path, regex, bash=False):
        return cs.rule(self.archive, self.repo, path, regex, bash)

    def test_maps_sessions_to_versions_and_counts_text_hits(self):
        write(self.archive, "mac/projects/p/a.jsonl", [
            instructions("# rules\n- be brief", "2026-11-02T10:00:00Z", "a"),  # whitespace differs from v1
            said("a — b — c", "2026-11-02T10:00:01Z", "a"),
            said("plain", "2026-11-02T10:00:02Z", "a"),
            said("side — chain", "2026-11-02T10:00:03Z", "a", isSidechain=True),
        ])
        write(self.archive, "mac/projects/p/a/subagents/agent-1.jsonl", [
            instructions("# rules\n- be brief", "2026-11-02T10:00:00Z", "a"),
            said("sub — agent", "2026-11-02T10:00:04Z", "a")])
        write(self.archive, "mac/projects/p/b.jsonl", [
            instructions("# rules\n\n- be brief\n- use rg\n", "2026-11-06T10:00:00Z", "b"),
            said("one — two", "2026-11-06T10:00:01Z", "b")])
        write(self.archive, "mac/projects/p/c.jsonl", [
            instructions("# rules\n\n- be brief\n- edited live\n", "2026-11-08T10:00:00Z", "c"),
            said("none", "2026-11-08T10:00:01Z", "c")])
        write(self.archive, "mac/projects/p/d.jsonl", [said("no — instructions", "2026-11-08T10:00:00Z", "d")])
        sessions, rows = self.rule("home/AGENTS.md", "—")
        self.assertEqual(sessions, 3)
        self.assertEqual(rows, [
            {"version": self.v1, "date": "2026-11-01", "sessions": 1, "first": "2026-11-02",
             "last": "2026-11-02", "units": 2, "hits": 1},
            {"version": self.v2, "date": "2026-11-05", "sessions": 1, "first": "2026-11-06",
             "last": "2026-11-06", "units": 1, "hits": 1},
            {"version": "uncommitted", "date": "-", "sessions": 1, "first": "2026-11-08",
             "last": "2026-11-08", "units": 1, "hits": 0},
        ])

    def test_bash_mode_counts_matching_commands(self):
        write(self.archive, "mac/projects/p/a.jsonl", [
            instructions("# rules\n\n- be brief\n- use rg\n", "2026-11-06T10:00:00Z", "a"),
            ran("rg foo", "2026-11-06T10:00:01Z", "a"),
            ran("cd x\nrg bar", "2026-11-06T10:00:02Z", "a"),
            ran("grep foo | rg -v x", "2026-11-06T10:00:03Z", "a"),
            ran("ls rgx", "2026-11-06T10:00:04Z", "a"),
            said("rg is fast", "2026-11-06T10:00:05Z", "a"),
        ])
        _, (row,) = self.rule("home/AGENTS.md", r"(^|[|;&(\s])rg\s", bash=True)
        self.assertEqual((row["version"], row["units"], row["hits"]), (self.v2, 4, 3))

    def test_dedupes_a_session_synced_under_two_hosts(self):
        start = instructions("# rules\n- be brief", "2026-11-02T10:00:00Z", "a")
        write(self.archive, "mac/projects/p/a.jsonl", [start, said("x", "2026-11-02T10:00:01Z", "a")])
        write(self.archive, "mac-2/projects/p/a.jsonl", [start, said("x", "2026-11-02T10:00:01Z", "a"),
                                                         said("y", "2026-11-03T10:00:01Z", "a")])
        sessions, (row,) = self.rule("home/AGENTS.md", "y")
        self.assertEqual((sessions, row["sessions"], row["units"], row["hits"], row["last"]),
                         (1, 1, 2, 1, "2026-11-02"))

    def test_skill_matches_only_the_repo_skill_directory(self):
        v1 = self.commit("home/skills/grilling/SKILL.md",
                         "---\nname: grilling\n---\n\nAsk hard questions.\n", "2026-11-03T00:00:00+00:00")
        write(self.archive, "mac/projects/p/a.jsonl", [
            skill_load("/Users/me/.claude/skills/grilling", "Ask hard questions.", "2026-11-04T10:00:00Z", "a"),
            said("why?", "2026-11-04T10:00:01Z", "a")])
        write(self.archive, "mac/projects/p/b.jsonl", [
            skill_load("/Users/me/work/.claude/skills/grilling", "Ask hard questions.", "2026-11-04T10:00:00Z", "b"),
            said("why?", "2026-11-04T10:00:01Z", "b")])
        sessions, (row,) = self.rule("home/skills/grilling/SKILL.md", r"\?")
        self.assertEqual((sessions, row["version"], row["date"], row["hits"]), (1, v1, "2026-11-03", 1))

    def test_skill_loaded_with_arguments_maps_to_its_version(self):
        v1 = self.commit("home/skills/grilling/SKILL.md",
                         "---\nname: grilling\n---\n\nAsk hard questions.\n", "2026-11-03T00:00:00+00:00")
        write(self.archive, "mac/projects/p/a.jsonl", [
            skill_load("/Users/me/.claude/skills/grilling",
                       "Ask hard questions.\n\n\nARGUMENTS: my plan", "2026-11-04T10:00:00Z", "a")])
        _, (row,) = self.rule("home/skills/grilling/SKILL.md", "x")
        self.assertEqual(row["version"], v1)

    def test_global_claude_md_tagged_project_still_counts(self):
        # SDK sessions record ~/.claude/CLAUDE.md with "type": "Project".
        write(self.archive, "mac/projects/p/a.jsonl", [
            instructions("# rules\n- be brief", "2026-11-02T10:00:00Z", "a", file_type="Project"),
            said("x", "2026-11-02T10:00:01Z", "a")])
        sessions, (row,) = self.rule("home/AGENTS.md", "x")
        self.assertEqual((sessions, row["version"], row["hits"]), (1, self.v1, 1))

    def test_counts_only_from_the_load_onward(self):
        v1 = self.commit("home/skills/grilling/SKILL.md", "Ask hard questions.\n", "2026-11-03T00:00:00+00:00")
        write(self.archive, "mac/projects/p/a.jsonl", [
            said("before?", "2026-11-04T10:00:00Z", "a"),
            ran("ls?", "2026-11-04T10:00:01Z", "a"),
            skill_load("/Users/me/.claude/skills/grilling", "Ask hard questions.", "2026-11-04T10:00:02Z", "a"),
            said("after?", "2026-11-04T10:00:03Z", "a"),
            ran("pwd?", "2026-11-04T10:00:04Z", "a")])
        _, (row,) = self.rule("home/skills/grilling/SKILL.md", r"\?")
        self.assertEqual((row["version"], row["units"], row["hits"]), (v1, 1, 1))
        _, (row,) = self.rule("home/skills/grilling/SKILL.md", r"\?", bash=True)
        self.assertEqual((row["units"], row["hits"]), (1, 1))

    def test_cli_finds_the_repo_when_claude_md_links_into_the_nix_store(self):
        # home-linux.nix writes ~/.claude/CLAUDE.md as a store file, so only ~/.dotfiles leads to the repo.
        home = self.archive.parent / "home"
        store = self.archive.parent / "nix/store/abc-CLAUDE.md"
        store.parent.mkdir(parents=True)
        store.write_text("rules")
        (home / ".claude").mkdir(parents=True)
        (home / ".claude/CLAUDE.md").symlink_to(store)
        (home / ".dotfiles").symlink_to(self.repo)
        write(self.archive, "mac/projects/p/a.jsonl", [
            instructions("# rules\n- be brief", "2026-11-02T10:00:00Z", "a"),
            said("x", "2026-11-02T10:00:01Z", "a")])
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"HOME": str(home)}), mock.patch.object(cs, "ARCHIVE", self.archive), \
                contextlib.redirect_stdout(out):
            cs.rule_main(["home/AGENTS.md", "x"])
        self.assertIn("1 sessions loaded it", out.getvalue())

    def test_rejects_other_paths(self):
        with self.assertRaisesRegex(SystemExit, "home/AGENTS.md or home/skills/NAME/SKILL.md"):
            self.rule("home.nix", "x")


def call(context, ts, session, msg_id, blocks=()):
    return event("assistant", list(blocks), ts, session) | {
        "message": {"id": msg_id, "content": list(blocks),
                    "usage": {"input_tokens": 2, "cache_creation_input_tokens": 1000,
                              "cache_read_input_tokens": context - 1002}}}


def tool(name, **input):
    return {"type": "tool_use", "name": name, "input": input}


class HandoffTest(unittest.TestCase):
    def setUp(self):
        self.archive = Path(tempfile.mkdtemp())
        self.load = skill_load("/home/me/.claude/skills/coordinate", "Coordinate.", "2026-11-04T10:00:00Z", "a")

    def test_measures_startup_until_the_first_act_and_tokens_past_the_line(self):
        write(self.archive, "desk/projects/p/a.jsonl", [
            self.load,
            call(40_000, "2026-11-04T10:00:01Z", "a", "m1", [tool("Bash", command="gh issue view 3")]),
            # The same response written as a second event is one call, not two.
            call(40_000, "2026-11-04T10:00:01Z", "a", "m1", [tool("Read", file_path="x")]),
            call(60_000, "2026-11-04T10:00:02Z", "a", "m2", [tool("Bash", command="cd x && gh pr merge 4")]),
            call(160_000, "2026-11-04T10:00:03Z", "a", "m3"),
            {"type": "system", "subtype": "compact_boundary", "sessionId": "a"},
            call(210_000, "2026-11-04T10:00:04Z", "a", "m4",
                 [tool("mcp__t3-code__t3_thread_launch")]),
        ])
        summary, (row,) = cs.handoff(self.archive)
        self.assertEqual(
            (row["calls"], row["start_ctx"], row["peak_ctx"], row["act_calls"], row["act_tokens"],
             row["compactions"]), (4, 40_000, 210_000, 1, 20_000, 1))
        self.assertAlmostEqual(summary["startup_share"], 100_000 / 470_000)
        self.assertAlmostEqual(summary["above_share"], 370_000 / 470_000)
        self.assertEqual(summary["reached_threshold"], 1)

    def test_skips_sessions_without_the_skill_and_dedupes_hosts(self):
        other = skill_load("/home/me/.claude/skills/grilling", "Ask.", "2026-11-04T10:00:00Z", "b")
        write(self.archive, "desk/projects/p/b.jsonl", [other, call(40_000, "2026-11-04T10:00:01Z", "b", "m1")])
        first = [self.load, call(40_000, "2026-11-04T10:00:01Z", "a", "m1")]
        write(self.archive, "mac/projects/p/a.jsonl", first)
        write(self.archive, "mac-2/projects/p/a.jsonl", first + [call(50_000, "2026-11-04T10:00:02Z", "a", "m2")])
        summary, rows = cs.handoff(self.archive)
        self.assertEqual([(r["session"], r["calls"], r["act_calls"]) for r in rows], [("a", 2, None)])
        self.assertEqual(summary["startup_share"], 0)

    def test_since_filters_by_start_date(self):
        write(self.archive, "desk/projects/p/a.jsonl", [self.load, call(40_000, "2026-11-04T10:00:01Z", "a", "m1")])
        self.assertEqual(cs.handoff(self.archive, since="2026-11-05"), (None, []))


if __name__ == "__main__":
    unittest.main()
