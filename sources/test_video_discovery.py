from datetime import date
import unittest

from sources.probe import ROOT
from sources.video_discovery import discover, duration, match_links, recent

CADRE = "https://www.jpl.nasa.gov/videos/nasas-cadre-mini-rovers-to-explore-the-moon-as-a-team/"


class VideoDiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.videos, self.skipped = discover((ROOT / "jpl-video.xml").read_bytes())

    def test_real_sample_rejects_missing_length(self):
        self.assertEqual(self.skipped, 2)
        self.assertEqual([v["duration_seconds"] for v in self.videos], [67, 53])
        self.assertEqual(self.videos[0]["url"], CADRE)
        self.assertTrue(all(v["duration_evidence"] for v in self.videos))

    def test_exact_publisher_link_and_unrelated_real_pages(self):
        self.assertEqual(match_links([CADRE.rstrip("/") + "?source=fixture"], self.videos), self.videos[:1])
        unrelated = [
            "https://www.jpl.nasa.gov/missions/cadre/",
            "https://www.jpl.nasa.gov/images/pia26297-nasas-cadre-rover-takes-an-autonomous-drive/",
            "https://www.jpl.nasa.gov/videos/" + "methane-hot-spots/",
            "https://www.jpl.nasa.gov/videos/nasas-cadre-mini-rovers-to-explore-the-moon-as-a-team-extra/",
        ]
        self.assertEqual(match_links(unrelated, self.videos), [])

    def test_rejects_archive_for_recent_run(self):
        self.assertEqual(recent(self.videos, date(2026, 12, 2)), [])
        self.assertEqual(len(recent(self.videos, date(2023, 10, 3))), 2)
        self.assertEqual(recent(self.videos, date(2023, 9, 1)), [])

    def test_invalid_time_not_guessed(self):
        self.assertEqual(duration("01:00:01"), 3601)
        for value in [None, "00:00", "1:61", "1:60:03", "about a minute"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                duration(value)


if __name__ == "__main__":
    unittest.main()
