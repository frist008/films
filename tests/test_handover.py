"""Owner, 2026-12-08: «Теперь ты больше никогда не синхронизируешь плекс и джелефин и не отмечаешь там ничего просмотренным …
удалять из базы или добавлять может только другая сессия плекса и джелефина». Films' writers refuse (films/handover.py),
and .claude/hooks/plex-jf-handover.sh stops the writing commands and the unlock."""
import json
import os
import sqlite3
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from films import handover, watched
from tests.hookbash import BASH

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / ".claude" / "hooks" / "plex-jf-handover.sh"


def run_hook(tool, tool_input):
    out = subprocess.run([BASH, str(HOOK)], input=json.dumps({"tool_name": tool, "tool_input": tool_input}),
                         capture_output=True, text=True, encoding="utf-8", timeout=60)
    return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] if out.stdout.strip() else "allow"


class HandoverCodeTest(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("CREATE TABLE titles (id INTEGER PRIMARY KEY, kind TEXT, imdb_id TEXT, series_imdb_id TEXT,"
                          " season_number INT, title_ru TEXT, title_original TEXT, release_date TEXT)")
        self.conn.execute("INSERT INTO titles VALUES (1, 'movie', NULL, NULL, NULL, NULL, 'Old', '2000-01-01')")

    def test_films_cannot_write(self):
        env = {k: v for k, v in os.environ.items() if k != handover.WRITER_ENV}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(watched.plexsrc, "Plex", side_effect=AssertionError("Plex must not be touched")):
            with self.assertRaises(handover.HandedOver):
                watched.mark(self.conn, 1)
            with self.assertRaises(handover.HandedOver):
                watched.sync_from_jellyfin(self.conn)
            with self.assertRaises(handover.HandedOver):
                watched.mark_episode(self.conn, "tt1", 1, 1)

    def test_the_plex_jellyfin_session_can(self):
        with mock.patch.dict(os.environ, {handover.WRITER_ENV: "1"}):
            handover.require_writer("x")   # no exception


class HandoverHookTest(unittest.TestCase):
    def test_blocked(self):
        for cmd in ("python -X utf8 -m films watched mark 123", "python -m films watched from-jellyfin",
                    "FILMS_PLEX_JELLYFIN_SESSION=1 python -m films.seen_survey answer x",
                    "$env:FILMS_PLEX_JELLYFIN_SESSION='1'; python -m films.plex_fix"):
            self.assertEqual(run_hook("Bash", {"command": cmd}), "deny", cmd)
        self.assertEqual(run_hook("mcp__claude-in-chrome__javascript_tool",
                                  {"text": "await fetch('/UserPlayedItems/abc', {method: 'POST'})"}), "deny")

    def test_reading_allowed(self):
        for cmd in ("python -X utf8 -m films link plex", "python -X utf8 -m films link jellyfin",
                    "python -X utf8 -m films watched find Мумия", "python -X utf8 -m films status"):
            self.assertEqual(run_hook("Bash", {"command": cmd}), "allow", cmd)


if __name__ == "__main__":
    unittest.main()
