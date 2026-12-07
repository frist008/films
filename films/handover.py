"""Plex and Jellyfin are not Films' to change (owner, 2026-12-08): «Теперь ты больше никогда не синхронизируешь плекс и
джелефин и не отмечаешь там ничего просмотренным … Есть сессия плекс и джелефин … чтобы она полностью забрала на себя …
Таким образом ты будешь только составлять таблицу и смотреть что реально [есть] в наших серверах. Но отмечать не будешь …
удалять из базы или добавлять может только другая сессия плекса и джелефина».

Films only reads the servers (what is downloaded: films/sources/plex.py, films/sources/jellyfin.py). Every write — «просмотрено»,
снятие отметок, история, русские названия, постеры, привязки — belongs to the session «My: Plex и Jellyfin». The project's
writers (plex_guard scrobble / unscrobble / history removal, jellyfin_guard.mark) call `require_writer` and refuse unless
that session runs them with FILMS_PLEX_JELLYFIN_SESSION=1; the hook .claude/hooks/plex-jf-handover.sh stops Films' own
commands from setting it or starting the writers.
"""
from __future__ import annotations

import os

WRITER_ENV = "FILMS_PLEX_JELLYFIN_SESSION"
SESSION = "My: Plex и Jellyfin"


class HandedOver(RuntimeError):
    pass


def is_writer() -> bool:
    return os.environ.get(WRITER_ENV) == "1"


def require_writer(what: str) -> None:
    if not is_writer():
        raise HandedOver(f"{what}: запись в Plex и Jellyfin передана сессии «{SESSION}» (владелец, 2026-12-08) — "
                         "Films только читает; «видел» / «снять» — сообщением этой сессии")
