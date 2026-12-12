"""Leftover Git Bash watchers of THIS session (owner, 2026-12-12, via «My: Техника»: «если они не используют гит надо
закрывать за собой его сесии всегда иначе это утечки памяти» — Git for Windows would not update: «Please terminate those
processes and retry»).

A Monitor / background-task watch runs `tail -f <session temp>/tasks/<id>.output | grep …` from C:\\Program Files\\Git.
When the watched task has finished (its output ends with «[exited with code N]» / «[killed]») and the tail is still
alive, it is a leak: the Stop hook (plan_guard.py) names the process ids to stop. Only this session's task folder is
looked at — other sessions' processes are never reported or touched.

This session's task folder: %TEMP%/claude/<hash>/<session_id>/ — the hook's session_id, nothing else.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path

GIT_DIR = "c:\\program files\\git\\"
FINISHED = re.compile(r"\[(?:exited with code -?\d+|killed)\]\s*$")
TASK_FILE = re.compile(r"((?:[A-Za-z]:)?[/\\][^\"' ]*?[/\\]tasks[/\\][\w.-]+?)(?:\.output)?(?=[\"' ]|$)")


def processes() -> list[dict]:
    """All processes: ProcessId, ParentProcessId, Name, ExecutablePath, CommandLine, CreationDate (ISO)."""
    ps = ("Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name,ExecutablePath,CommandLine,"
          "@{n='Created';e={$_.CreationDate.ToString('o')}} | ConvertTo-Json -Compress")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=20,
                             encoding="utf-8", errors="replace").stdout
        data = json.loads(out or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    return data if isinstance(data, list) else [data]


def _created(p: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(re.sub(r"(\.\d{6})\d+", r"\1", p.get("Created") or ""))
    except ValueError:
        return None


def own_task_dirs(procs: list[dict], session_id: str, temp: Path, me: int) -> list[Path]:
    """This session's task folders: %TEMP%/claude/<hash>/<session_id> ONLY. No guessing by creation time or parent
    process: 2026-12-12 a folder born next to «a claude process» belonged to another project's session and its
    watchers were stopped by mistake (docs/bugs.md)."""
    root = temp / "claude"
    if not session_id or not root.is_dir():
        return []
    return [d for d in root.glob(f"*/{session_id}") if d.is_dir()]


def leftovers(procs: list[dict], task_dirs: list[Path], read_tail=None) -> list[dict]:
    """Git tail -f processes watching a finished task of `task_dirs`, with their grep partner (same start second)."""
    def tail_of(path: Path) -> str:
        try:
            with open(path, "rb") as f:
                f.seek(max(0, path.stat().st_size - 200))
                return f.read().decode("utf-8", "replace")
        except OSError:
            return ""
    read_tail = read_tail or tail_of
    dirs = {str(d).replace("\\", "/").lower() for d in task_dirs}
    git = [p for p in procs if (p.get("ExecutablePath") or "").lower().startswith(GIT_DIR)]
    found = []
    for p in git:
        cmd = p.get("CommandLine") or ""
        if (p.get("Name") or "").lower() != "tail.exe" or " -f" not in cmd:
            continue
        m = TASK_FILE.search(cmd)
        if not m:
            continue
        f = m.group(1).replace("\\", "/")
        if not f.endswith(".output"):
            f += ".output"
        if not any(f.lower().startswith(d + "/tasks/") for d in dirs):
            continue
        if not FINISHED.search(read_tail(Path(f))):
            continue
        born = _created(p)
        pair = [q for q in git if (q.get("Name") or "").lower() == "grep.exe" and born and _created(q)
                and abs((_created(q) - born).total_seconds()) <= 1]
        found.append({"task": Path(f).stem, "pids": [int(p["ProcessId"])] + [int(q["ProcessId"]) for q in pair]})
    return found


def report(session_id: str) -> str:
    """Stop-hook text, '' when nothing of this session is left running."""
    procs = processes()
    if not procs:
        return ""
    temp = Path(os.environ.get("TEMP") or os.environ.get("TMP") or ".")
    left = leftovers(procs, own_task_dirs(procs, session_id, temp, os.getpid()))
    if not left:
        return ""
    pids = [str(x) for l in left for x in l["pids"]]
    return ("Фоновые процессы Git Bash этой сессии остались после конца задач (" + ", ".join(l["task"] for l in left[:8])
            + ") — утечка памяти, Git не обновится (владелец, 2026-12-12): закрыть их — TaskStop по id задачи, а если "
            "она уже снята — `Stop-Process -Id " + ",".join(pids[:24]) + "`. Чужие процессы не трогать.")
