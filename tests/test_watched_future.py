"""Owner, 2026-12-08 (via the survey session): «The Revenge of La Llorona» (premiere 25.02.2027) was marked seen in Plex
and Jellyfin 27.10 from a «что из франшиз я видел» answer — a work that is not out cannot have been seen.
films.watched.mark refuses it before touching Plex."""
import sqlite3
import unittest
from unittest import mock

from films import watched


class FutureTitleTest(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("CREATE TABLE titles (id INTEGER PRIMARY KEY, kind TEXT, imdb_id TEXT, series_imdb_id TEXT,"
                          " season_number INT, title_ru TEXT, title_original TEXT, release_date TEXT)")
        self.conn.execute("INSERT INTO titles VALUES (1, 'movie', NULL, NULL, NULL, NULL, 'Future', '2999-01-01')")
        self.conn.execute("INSERT INTO titles VALUES (2, 'movie', NULL, NULL, NULL, NULL, 'Old', '2000-01-01')")
        self.conn.execute("INSERT INTO titles VALUES (3, 'movie', 'tt1', NULL, NULL, NULL, 'Moved', '2000-01-01')")

    def test_not_out_yet(self):
        t = lambda i: dict(self.conn.execute("SELECT * FROM titles WHERE id = ?", (i,)).fetchone())
        self.assertEqual(watched.not_out_yet(self.conn, t(1)), "2999-01-01")
        with mock.patch("films.sources.tmdb.find_by_imdb", return_value={}):
            self.assertIsNone(watched.not_out_yet(self.conn, t(2)))
        # the DB date is stale, TMDB moved the premiere to the future (La Llorona: 2026-02-25 → 2027-02-25)
        with mock.patch("films.sources.tmdb.find_by_imdb", return_value={"movie": 5}), \
                mock.patch("films.sources.tmdb.movie_raw", return_value={"release_date": "2999-02-25"}):
            self.assertEqual(watched.not_out_yet(self.conn, t(3)), "2999-02-25")

    def test_mark_refuses_before_plex(self):
        with mock.patch.object(watched.plexsrc, "Plex", side_effect=AssertionError("Plex must not be touched")):
            with self.assertRaises(ValueError):
                watched.mark(self.conn, 1)


if __name__ == "__main__":
    unittest.main()
