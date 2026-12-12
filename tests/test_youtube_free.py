"""R353 (owner, 2026-12-06): «проверяй через сессию Videos она разруливает занятость ютуба» — the Videos session's answer,
written by films.youtube_free, is what youtube-guard.sh reads."""
import json
import tempfile
import unittest
from pathlib import Path

from films import youtube_free


class YoutubeFreeTest(unittest.TestCase):
    def test_answers(self):
        for a, free in (("свободен", True), ("Да, свободен до 23:00", True), ("занят до 22", False),
                        ("нет, идёт загрузка", False), ("не свободен", False), ("", False)):
            self.assertEqual(youtube_free.is_free(a), free, a)

    def test_written_for_the_hook(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "youtube_free.json"
            st = youtube_free.set_answer("свободен", p, now=100.0)
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")),
                             {"at": 100.0, "free": True, "answer": "свободен", "source": "Videos"})
            self.assertTrue(st["free"])


if __name__ == "__main__":
    unittest.main()
