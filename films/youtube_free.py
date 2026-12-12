"""Занят ли YouTube — отвечает сессия «Videos», не владелец (владелец, 2026-12-06, R353: «чтобы понимать занят ютуб или свободен
больше никогда можешь со мной не общатся, проверяй через сессию Videos она разруливает занятость ютуба»).

Claude спрашивает сессию «Videos» (SendMessage), её ответ записывает сюда — хук `.claude/hooks/youtube-guard.sh` читает тот же
`data/cache/locks/youtube_free.json` (свободен — 2 часа):

    python -X utf8 -m films.youtube_free set "<ответ Videos>"   # «свободен» / «занят …»
    python -X utf8 -m films.youtube_free show
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from . import db

FLAG = db.ROOT / "data" / "cache" / "locks" / "youtube_free.json"
SOURCE = "Videos"


def is_free(answer: str) -> bool:
    """Тот же разбор, что у хука: «занят», «нет», «не свободен» — занят; «да …» / «свободен …» — свободен."""
    a = (answer or "").strip()
    return bool(a) and not re.search(r"занят|\bнет\b|не свобод", a, re.I) and bool(re.match(r"(да|свобод)", a, re.I))


def set_answer(answer: str, path: Path = FLAG, now: float | None = None) -> dict:
    st = {"at": now if now is not None else time.time(), "free": is_free(answer), "answer": answer.strip()[:200],
          "source": SOURCE}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    return st


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "set":
        print(json.dumps(set_answer(argv[1]), ensure_ascii=False))
        return 0
    if argv[:1] == ["show"]:
        print(FLAG.read_text(encoding="utf-8") if FLAG.exists() else "{}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
