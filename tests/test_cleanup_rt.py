"""Owner, 2026-12-07: «если есть мусор самое время его почистить … у нас проблемы с местом на диске д» — the Rotten Tomatoes
cache had 38 118 files (4,2 GB) no code reads again; films.cleanup lists them, so a stage cannot close with them."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from films import cleanup
from films.sources import rt


class StaleRtTest(unittest.TestCase):
    def test_only_what_the_code_never_reads(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(rt, "CACHE_DIR", Path(d)):
            now = time.time()
            day = 86400
            files = {"fresh.html": 2, "week.html": 7.5, "old.html": 9, "older.json": 40}
            for name, age in files.items():
                p = Path(d) / name
                p.write_text("x", encoding="utf-8")
                os.utime(p, (now - age * day, now - age * day))
            key = rt._cache_path(f"{rt.BASE}/search?search=a", "html")
            key.write_text("k", encoding="utf-8")
            os.utime(key, (now - 20 * day, now - 20 * day))    # the Algolia key page lives 30 days
            self.assertEqual(sorted(p.name for p in cleanup.stale_rt(now)), ["old.html", "older.json"])
            os.utime(key, (now - 35 * day, now - 35 * day))
            self.assertIn(key.name, [p.name for p in cleanup.stale_rt(now)])


if __name__ == "__main__":
    unittest.main()
