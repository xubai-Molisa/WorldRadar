from datetime import date, datetime
from zoneinfo import ZoneInfo
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen
import unittest

from worldradar.edition import fixture, publish
from worldradar.web import make_server


class LocalWebTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "edition with spaces.sqlite3"
        self.day = date(2026, 12, 2)

    def start_server(self, day=None, **kwargs):
        self.server = make_server("127.0.0.1", 0, self.db, "fixture", day, **kwargs)
        worker = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def test_http_roundtrip_and_demo_provenance(self):
        self.start_server(self.day)
        publish(self.db, "fixture", self.day, fixture)
        with urlopen(self.base + "/api/v1/today", timeout=3) as response:
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            body = json.load(response)
        self.assertEqual((body["day"], body["mode"]), ("2026-12-02", "fixture"))
        self.assertEqual(sum(v["seconds"] for v in body["videos"]), 2620)
        with urlopen(self.base + "/?edition=db", timeout=3) as response:
            self.assertIn(b"app.mjs", response.read())
        with urlopen(self.base + "/app.mjs", timeout=3) as response:
            self.assertIn("javascript", response.headers["Content-Type"])

    def test_no_sample_fallback_on_missing_database_or_mismatched_mode(self):
        self.start_server(self.day)
        with self.assertRaises(HTTPError) as err:
            urlopen(self.base + "/api/v1/today", timeout=3)
        with err.exception as response:
            self.assertEqual((response.code, json.load(response)["error"]), (404, "edition_not_built"))
        self.assertFalse(self.db.exists())
        publish(self.db, "live", self.day, list)
        with self.assertRaises(HTTPError) as err:
            urlopen(self.base + "/api/v1/today", timeout=3)
        with err.exception as response:
            self.assertEqual((response.code, json.load(response)["error"]), (503, "edition_unavailable"))

    def test_explicit_empty_record_is_not_a_missing_day(self):
        self.start_server(self.day)
        publish(self.db, "fixture", self.day, list)
        with urlopen(self.base + "/api/v1/today", timeout=3) as response:
            self.assertEqual(json.load(response)["videos"], [])

    def test_local_midnight_switches_existing_server_without_falling_back(self):
        instant = datetime.fromisoformat("2026-12-02T15:59:59+00:00")
        self.start_server(zone=ZoneInfo("Asia/Shanghai"), clock=lambda: instant)
        publish(self.db, "fixture", self.day, fixture)
        with urlopen(self.base + "/api/v1/today", timeout=3) as response:
            self.assertEqual(json.load(response)["day"], "2026-12-02")
        instant = datetime.fromisoformat("2026-12-02T16:00:00+00:00")
        with self.assertRaises(HTTPError) as err:
            urlopen(self.base + "/api/v1/today", timeout=3)
        with err.exception as response:
            self.assertEqual(response.code, 404)
        publish(self.db, "fixture", date(2026, 12, 3), list)
        with urlopen(self.base + "/api/v1/today", timeout=3) as response:
            self.assertEqual(json.load(response)["day"], "2026-12-03")


if __name__ == "__main__":
    unittest.main()
