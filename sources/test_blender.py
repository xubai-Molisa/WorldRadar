from datetime import date
import json
import unittest

from sources.blender import ENDPOINT, discover_blender, parse
from sources.probe import ROOT
from worldradar.edition import select

BODY = (ROOT / "blender.json").read_bytes()
DAY = date(2026, 12, 3)


class BlenderTest(unittest.TestCase):
    def test_publisher_records_and_daily_budget(self):
        candidates = parse(BODY, DAY)
        self.assertEqual(len(candidates), 5)
        picked, seconds = select(candidates)
        self.assertEqual(len(picked), 1)
        self.assertEqual(seconds, 2305)
        self.assertEqual(picked[0]["duration_evidence"], ENDPOINT)
        self.assertEqual(parse(BODY, date(2027, 1, 1)), [])
        self.assertEqual(parse(BODY, date(2026, 11, 5)), [])

    def test_unverified_results_do_not_count_as_empty_edition(self):
        row = json.loads(BODY)["data"][0]
        for override in [{"isLocal": False}, {"isLive": True}, {"duration": 0}, {"duration": True},
                         {"nsfw": True}, {"privacy": {"id": 2}}, {"url": "https://example.com/"},
                         {"channel": {"host": "video.blender.org", "name": "other"}}]:
            with self.subTest(override=override), self.assertRaisesRegex(ValueError, "no verifiable"):
                parse(json.dumps({"data": [dict(row, **override)]}), DAY)
        self.assertEqual(parse(b'{"data":[]}', DAY), [])

    def test_http_error_never_loads_fixtures(self):
        with self.assertRaisesRegex(ValueError, "HTTP 429"):
            discover_blender(DAY, lambda _: (429, BODY))
