"""What the owner has seen — from the session «My: Plex и Jellyfin» (owner, 2026-12-08: «перед началом любых работ спрашивать
плекс и джелефин сессию актуальна ли там база того что я видел и если да то использовать её. А если нет то попросить
актуализировать и потом использовать её»). Films never writes to Plex / Jellyfin (films/handover.py); it reads that
session's base read-only and copies the owner's «видел» / «не видел» into data/films.db.

That session's answer (2026-12-08): D:/work/shop/db/shop.db (SQLite, open read-only), my_films (imdb_id, kind film/series,
seen 1/0, seen_at, status: unseen = точно не видел, ok / ask = видел), my_seasons (film_id, season, whole, eps_seen,
seen_at); freshness — sources.key = 'films-week-sync' → last_updated (weekly, Sundays 9:00; max_age_days).

    python -X utf8 -m films.shop_seen status    # fresh or not; stale → ask that session to sync (SendMessage), then sync
    python -X utf8 -m films.shop_seen sync      # copy into data/films.db (refuses while stale)

In data/films.db: seen → watched(source='shop', watched_at=seen_at); «не видел» → the title's other watched rows become
*_reverted_partial (link.revert_watched — nothing is deleted).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from . import db

SHOP_DB = Path("D:/work/shop/db/shop.db")
SYNC_KEY = "films-week-sync"
SEEN_STATUS = {"ok", "ask", "later", "seasons", "trailer"}


def _shop():
    import sqlite3
    return sqlite3.connect(f"file:{SHOP_DB.as_posix()}?mode=ro", uri=True)


def status(now: datetime | None = None) -> dict:
    now = now or datetime.now()
    if not SHOP_DB.exists():
        return {"fresh": False, "why": f"нет базы {SHOP_DB}"}
    s = _shop()
    try:
        row = s.execute("SELECT last_updated, max_age_days FROM sources WHERE key = ?", (SYNC_KEY,)).fetchone()
    finally:
        s.close()
    if not row or not row[0]:
        return {"fresh": False, "why": f"в базе сессии нет даты синхронизации ({SYNC_KEY})"}
    last = datetime.fromisoformat(row[0][:16])
    age = (now - last).total_seconds() / 86400
    max_age = row[1] or 7
    return {"fresh": age <= max_age, "last_updated": row[0], "age_days": round(age, 1), "max_age_days": max_age,
            "why": None if age <= max_age else f"синхронизация {row[0]} старше {max_age} дн."}


def _rows() -> tuple[list[dict], list[dict]]:
    s = _shop()
    s.row_factory = __import__("sqlite3").Row
    try:
        films = [dict(r) for r in s.execute("SELECT id, imdb_id, kind, title, year, seen, seen_at, last_viewed, status "
                                            "FROM my_films WHERE imdb_id IS NOT NULL")]
        seasons = [dict(r) for r in s.execute("SELECT f.imdb_id, m.season, m.whole, m.eps_seen, m.status, "
                                              "coalesce(m.seen_at, m.answered_at) AS seen_at FROM my_seasons m "
                                              "JOIN my_films f ON f.id = m.film_id WHERE f.imdb_id IS NOT NULL")]
    finally:
        s.close()
    return films, seasons


def _apply(conn, tid: int, seen: bool, at: str | None, out: dict) -> None:
    from .link import revert_watched
    if seen:
        if not conn.execute("SELECT 1 FROM watched WHERE title_id = ? AND source = 'shop'", (tid,)).fetchone():
            conn.execute("INSERT INTO watched (title_id, source, watched_at) VALUES (?, 'shop', ?)",
                         (tid, (at or "")[:19] or None))
            out["seen_added"] += 1
    else:
        n = revert_watched(conn, tid)
        out["unseen_reverted"] += 1 if n else 0


def sync(conn, force: bool = False) -> dict:
    st = status()
    if not st["fresh"] and not force:
        raise SystemExit(f"база просмотренного сессии «My: Plex и Jellyfin» не актуальна: {st['why']} — попроси её "
                         "синхронизировать (SendMessage), потом `films.shop_seen sync`")
    films, seasons = _rows()
    out = {"seen_added": 0, "unseen_reverted": 0, "no_title": [], "status": st}
    with conn:
        for f in films:
            if f["kind"] != "film":
                continue
            seen = f["seen"] == 1 and f["status"] in SEEN_STATUS
            unseen = f["seen"] == 0 and f["status"] == "unseen"
            if not (seen or unseen):
                continue
            row = conn.execute("SELECT id FROM titles WHERE imdb_id = ? AND season_number IS NULL AND duplicate_of IS NULL",
                               (f["imdb_id"],)).fetchone()
            if not row and seen:
                from .link import ensure_movie
                tid = ensure_movie(conn, f["imdb_id"], "shop_seen")
                row = (tid,) if tid else None
            if not row:
                out["no_title"].append(f["imdb_id"]) if seen else None
                continue
            _apply(conn, row[0], seen, f["seen_at"] or f["last_viewed"], out)
        for s in seasons:
            seen = bool(s["whole"]) and s["status"] in SEEN_STATUS
            unseen = s["status"] == "unseen"
            if not (seen or unseen):
                continue
            row = conn.execute("SELECT id FROM titles WHERE series_imdb_id = ? AND season_number = ? AND duplicate_of IS NULL",
                               (s["imdb_id"], s["season"])).fetchone()
            if not row:
                out["no_title"].append(f"{s['imdb_id']}#S{s['season']}") if seen else None
                continue
            _apply(conn, row[0], seen, s["seen_at"], out)
        db.mark_sync(conn, "shop_seen", st.get("last_updated"), {k: v for k, v in out.items() if k != "no_title"}
                     | {"no_title": len(out["no_title"])})
    return out


if __name__ == "__main__":
    cmd = sys.argv[1:2]
    if cmd == ["status"]:
        print(json.dumps(status(), ensure_ascii=False))
    elif cmd == ["sync"]:
        r = sync(db.connect(), force="--force" in sys.argv)
        r["no_title"] = r["no_title"][:30] + (["…"] if len(r["no_title"]) > 30 else [])
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print(__doc__)
