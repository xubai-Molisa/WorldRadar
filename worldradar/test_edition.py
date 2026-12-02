from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from worldradar.edition import fixture, publish, read, select


class EditionTest(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.file = Path(d.name) / "test.sqlite3"
        self.day = date(2026, 12, 2)

    def test_handpicked_roundtrip_and_no_rebuild(self):
        result = publish(self.file, "fixture", self.day, fixture)
        self.assertEqual(len(result["videos"]), 6)
        self.assertEqual(result["total_seconds"], 2620)
        self.assertEqual(result, read(self.file, "fixture", self.day))

        def no_reload():
            self.fail("same day must not load or generate again")

        self.assertEqual(result, publish(self.file, "fixture", self.day, no_reload))
        with self.assertRaisesRegex(ValueError, "separate database"):
            read(self.file, "live", self.day)

    def test_failure_differs_from_valid_empty(self):
        def unavailable():
            raise ValueError("offline")

        with self.assertRaises(ValueError):
            publish(self.file, "live", self.day, unavailable)
        self.assertIsNone(read(self.file, "live", self.day))
        self.assertEqual(publish(self.file, "live", self.day, list)["total_seconds"], 0)

    def test_caps_at_2700_and_skips_unverifiable(self):
        v = dict(id="a", url="a", duration_evidence="feed", duration_seconds=2700)
        self.assertEqual(select([dict(v, duration_seconds=2701), dict(v, duration_evidence=None),
                                 v, dict(v, id="b", duration_seconds=1)]), ([v], 2700))
        short = dict(v, duration_seconds=1)
        self.assertEqual(select([short, dict(short, id="dup"), dict(short, url="duplicate")]), ([short], 1))

    def test_concurrent_builds_keep_one_winner(self):
        def runner(i):
            return publish(self.file, "fixture", self.day, lambda: [dict(fixture()[0], title=str(i))])

        with ThreadPoolExecutor(max_workers=2) as workers:
            left, right = workers.map(runner, [1, 2])
        self.assertEqual(left, right)
        self.assertEqual(len(left["videos"]), 1)


if __name__ == "__main__":
    unittest.main()
