"""Stop hook: this session's Git Bash watchers left after their task ended are reported, others are not (2026-12-12)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude" / "hooks"))
import bg_leftovers  # noqa: E402

TAIL = "C:\\Program Files\\Git\\usr\\bin\\tail.exe"
GREP = "C:\\Program Files\\Git\\usr\\bin\\grep.exe"


def proc(pid, name, exe, cmd, created="2026-12-12T17:19:54.1234567+02:00", parent=1):
    return {"ProcessId": pid, "ParentProcessId": parent, "Name": name, "ExecutablePath": exe, "CommandLine": cmd,
            "Created": created}


class TestLeftovers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name) / "claude" / "hash"
        self.mine = root / "a13a4310"
        self.other = root / "ffff0000"
        for d in (self.mine, self.other):
            (d / "tasks").mkdir(parents=True)
        (self.mine / "tasks" / "done1.output").write_text("ok\n[exited with code 0]\n", encoding="utf-8")
        (self.mine / "tasks" / "run1.output").write_text("PROGRESS 40%\n", encoding="utf-8")
        (self.other / "tasks" / "done2.output").write_text("[killed]\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def _tail(self, pid, d, task, created="2026-12-12T17:19:54.1234567+02:00"):
        path = str(d / "tasks" / task).replace("\\", "/")
        return proc(pid, "tail.exe", TAIL, f'"{TAIL}" -n +1 -f {path}.output', created)

    def test_finished_own_watcher_reported_with_grep(self):
        procs = [self._tail(10, self.mine, "done1"),
                 proc(11, "grep.exe", GREP, f'"{GREP}" -E --line-buffered exit|FAIL', "2026-12-12T17:19:54.5+02:00"),
                 self._tail(20, self.mine, "run1", "2026-12-12T18:00:00+02:00"),       # task still running — legit
                 self._tail(30, self.other, "done2", "2026-12-12T19:00:00+02:00")]     # another session — never
        left = bg_leftovers.leftovers(procs, [self.mine])
        self.assertEqual(left, [{"task": "done1", "pids": [10, 11]}])

    def test_own_dir_by_session_id(self):
        dirs = bg_leftovers.own_task_dirs([], "a13a4310", Path(self.tmp.name), 0)
        self.assertEqual(dirs, [self.mine])
        # no session id → nothing is «ours» (never guess: 2026-12-12 another session's watchers were stopped)
        self.assertEqual(bg_leftovers.own_task_dirs([], "", Path(self.tmp.name), 0), [])

    def test_nothing_without_git_tail(self):
        procs = [proc(5, "bash.exe", "C:\\Program Files\\Git\\bin\\bash.exe", "bash -c sleep")]
        self.assertEqual(bg_leftovers.leftovers(procs, [self.mine]), [])


if __name__ == "__main__":
    unittest.main()
