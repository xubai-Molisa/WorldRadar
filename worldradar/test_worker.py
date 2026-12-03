import unittest
from datetime import datetime, time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from urllib.error import URLError
from zoneinfo import ZoneInfo

from worldradar.edition import fixture
from worldradar.worker import run_once


class WorkerTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "edition.sqlite"
        self.load = Mock(return_value=fixture())

    def run_at(self, instant, mode="fixture"):
        return run_once(self.db, mode, datetime.fromisoformat(instant),
                        ZoneInfo("Asia/Shanghai"), time(7, 30), self.load)

    def test_local_midnight_is_new_day_but_before_release(self):
        result, code = self.run_at("2026-12-02T16:00:00+00:00")
        self.assertEqual((result["day"], result["status"], code),
                         ("2026-12-03", "not_due", 0))
        self.assertEqual(result["checked_at_utc"], "2026-12-02T16:00:00+00:00")
        self.assertFalse(self.db.exists())
        self.load.assert_not_called()

    def test_release_boundary_and_catchup_are_idempotent(self):
        first, _ = self.run_at("2026-12-02T23:30:00+00:00")
        repeated, _ = self.run_at("2026-12-03T10:00:00+00:00")
        later, _ = self.run_at("2026-12-04T06:00:00+00:00")
        self.assertEqual((first["status"], repeated["status"], later["status"]),
                         ("available", "already_available", "available"))
        self.assertEqual([str(call.args[0]) for call in self.load.call_args_list],
                         ["2026-12-03", "2026-12-04"])
        self.assertEqual(first["total_seconds"], 2620)

    def test_source_failure_allows_retry_without_fake_edition(self):
        self.load.side_effect = [URLError("temporary failure"), []]
        failed, failure_code = self.run_at("2026-12-02T23:30:00+00:00", "live")
        self.assertEqual((failed["status"], failure_code), ("failed", 1))
        self.assertFalse(self.db.exists())
        retried, retry_code = self.run_at("2026-12-03T00:00:00+00:00", "live")
        self.assertEqual((retried["status"], retried["video_count"], retry_code),
                         ("available", 0, 0))

    def test_wrong_mode_does_not_invoke_source(self):
        self.run_at("2026-12-02T23:30:00+00:00")
        result, code = self.run_at("2026-12-02T23:31:00+00:00", "live")
        self.assertEqual((result["status"], code), ("failed", 1))
        self.load.assert_called_once()


if __name__ == "__main__":
    unittest.main()
