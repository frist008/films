"""Owner, 2026-12-08: «перед началом любых работ спрашивать плекс и джелефин сессию актуальна ли там база того что я видел
и если да то использовать её. А если нет то попросить актуализировать» — films.shop_seen reads that session's base
read-only, refuses while it is stale, copies «видел» / «не видел» into data/films.db without deleting anything."""
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from films import shop_seen


def make_shop(path: Path, last: str):
    s = sqlite3.connect(path)
    s.executescript("""
        CREATE TABLE sources (key TEXT, name TEXT, how TEXT, max_age_days INTEGER, last_updated TEXT, notes TEXT);
        CREATE TABLE my_films (id INTEGER PRIMARY KEY, imdb_id TEXT, kind TEXT, title TEXT, year INT, seen INT,
                               seen_at TEXT, last_viewed TEXT, status TEXT);
        CREATE TABLE my_seasons (id INTEGER PRIMARY KEY, film_id INT, season INT, whole INT, eps_seen INT, status TEXT,
                                 seen_at TEXT, answered_at TEXT);""")
    s.execute("INSERT INTO sources VALUES ('films-week-sync', '', '', 7, ?, '')", (last,))
    s.execute("INSERT INTO my_films VALUES (1, 'tt1', 'film', 'Seen', 2000, 1, '2024-01-02 10:00', NULL, 'ok')")
    s.execute("INSERT INTO my_films VALUES (2, 'tt2', 'film', 'Unseen', 2026, 0, NULL, NULL, 'unseen')")
    s.execute("INSERT INTO my_films VALUES (3, 'tt3', 'series', 'Show', 2010, 1, NULL, NULL, 'seasons')")
    s.execute("INSERT INTO my_seasons VALUES (1, 3, 2, 1, 10, 'ok', '2025-05-05 20:00', NULL)")
    s.commit()
    s.close()


class ShopSeenTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.shop = Path(self.dir.name) / "shop.db"
        self.conn = sqlite3.connect(":memory:")
        self.conn.executescript("""
            CREATE TABLE titles (id INTEGER PRIMARY KEY, imdb_id TEXT, series_imdb_id TEXT, season_number INT, duplicate_of INT);
            CREATE TABLE watched (title_id INT, source TEXT, watched_at TEXT, PRIMARY KEY (title_id, source));""")
        self.conn.execute("INSERT INTO titles VALUES (10, 'tt1', NULL, NULL, NULL)")
        self.conn.execute("INSERT INTO titles VALUES (20, 'tt2', NULL, NULL, NULL)")
        self.conn.execute("INSERT INTO titles VALUES (30, NULL, 'tt3', 2, NULL)")
        self.conn.execute("INSERT INTO watched VALUES (20, 'plex', '2026-10-23 20:40:30')")   # a wrong project mark

    def tearDown(self):
        self.dir.cleanup()

    def test_stale_refused(self):
        make_shop(self.shop, "2026-11-01 09:00")
        with mock.patch.object(shop_seen, "SHOP_DB", self.shop):
            st = shop_seen.status(datetime(2026, 12, 8))
            self.assertFalse(st["fresh"])
            with self.assertRaises(SystemExit):
                shop_seen.sync(self.conn)

    def test_sync(self):
        make_shop(self.shop, datetime.now().strftime("%Y-%m-%d %H:%M"))
        with mock.patch.object(shop_seen, "SHOP_DB", self.shop), mock.patch.object(shop_seen.db, "mark_sync"):
            r = shop_seen.sync(self.conn)
        rows = set(self.conn.execute("SELECT title_id, source FROM watched"))
        self.assertIn((10, "shop"), rows)
        self.assertIn((30, "shop"), rows)
        self.assertIn((20, "plex_reverted_partial"), rows)    # «не видел» — kept, renamed, not deleted
        self.assertNotIn((20, "plex"), rows)
        self.assertEqual((r["seen_added"], r["unseen_reverted"]), (2, 1))

    def test_shop_hides_in_the_sheet(self):
        # 2026-12-12: «Что, если…?» S3 (watched only as 'shop') stayed visible — rank knew plex/manual/jellyfin only
        from films import rank
        self.assertIn("shop", rank.SEEN_SOURCES)


if __name__ == "__main__":
    unittest.main()
