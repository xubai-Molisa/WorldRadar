import unittest
from unittest.mock import Mock
from urllib.error import HTTPError

from sources.probe import SOURCES, run_source, video_seconds


class ProbeTest(unittest.TestCase):
    def test_fixtures_never_make_network_calls(self):
        fetch = Mock(side_effect=AssertionError)
        rows = {key: run_source(key, False, fetch) for key in SOURCES}
        fetch.assert_not_called()
        self.assertTrue(all(row["status"] == "ok" and row["mode"] == "fixture" for row in rows.values()))
        self.assertEqual(rows["nasa"]["records"][0]["published"], "2026-12-02T13:10:00Z")
        self.assertEqual(rows["github"]["skipped"], 1)
        self.assertEqual(rows["github"]["records"][0]["published"], "2026-12-02T08:00:00Z")
        self.assertEqual(rows["crossref"]["records"][0]["published"], "2026-12")
        self.assertEqual(rows["crossref"]["skipped"], 1)
        self.assertEqual(rows["ted"]["records"][0]["duration_seconds"], 162)
        self.assertIsNone(rows["nasa"]["records"][0]["duration_seconds"])

    def test_http_failure_never_substitutes_fixtures(self):
        fetch = Mock(side_effect=HTTPError("https://www.nasa.gov/", 429, "limited", {}, None))
        result = run_source("nasa", True, fetch)
        fetch.assert_called_once()
        self.assertEqual((result["http_status"], result["status"], result["records"]), (429, "unavailable", []))
        self.assertEqual(run_source("ted", False)["status"], "ok")

    def test_distinguishes_bad_xml_empty_and_invalid_records(self):
        self.assertEqual(run_source("nasa", True, lambda _: (200, b"<html>"))["status"], "unavailable")
        self.assertEqual(run_source("github", True, lambda _: (200, b"[]"))["status"], "empty")
        self.assertEqual(run_source("github", True, lambda _: (200, b"[{}]"))["status"], "invalid")
        self.assertEqual(run_source("nasa", True, lambda _: (200, b"<!DOCTYPE rss><rss/>"))["status"], "unavailable")

    def test_duration_cannot_be_guessed_or_zero(self):
        for value in ["", "PT", "PT0S", "P1D", "1:42"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                video_seconds(value)


if __name__ == "__main__":
    unittest.main()
