from datetime import date
from itertools import permutations
import unittest

from sources.blender import ENDPOINT
from worldradar.edition import publish, read
from worldradar.rules import order

DAY = date(2026, 12, 3)


def candidate(i, **changes):
    uuid = f"1d07c26c-38e1-47ac-a086-{i:012x}"
    item = dict(id=f"blender:{uuid}", url=f"https://video.blender.org/videos/watch/{uuid}",
                title=f"Video {i}", category="工程创意", duration_seconds=900,
                published="2026-12-02T08:00:00Z", duration_evidence=ENDPOINT)
    return dict(item, **changes)


class RulesTest(unittest.TestCase):
    def test_fixed_order_and_diversity_under_all_input_orders(self):
        values = [candidate(3), candidate(2), candidate(1), candidate(0, duration_seconds=1000)]
        expected = [item["id"] for item in [values[2], values[1]]]
        for perm in permutations(values):
            self.assertEqual([r["id"] for r in order(perm, DAY)], expected)

    def test_budget_boundary_and_empty(self):
        long = candidate(0, duration_seconds=2700, published="2026-12-03T00:00:00Z")
        self.assertEqual([r["id"] for r in order([candidate(1), long], DAY)], [long["id"]])
        self.assertEqual(order([long], DAY, 2699), [])
        self.assertEqual(order([long], DAY, 0), [])
        self.assertEqual(order([], DAY), [])

    def test_rejects_untrusted_and_unverified_candidates(self):
        items = [candidate(1, duration_evidence="https://example.org"),
                 candidate(2, url="https://video.blender.org/about"),
                 candidate(3, published="2026-12-04T00:00:00Z"),
                 candidate(4, published="2026-11-02T12:00:00Z"),
                 candidate(5, published="2026-12-02T00:00:00"),
                 candidate(6, duration_seconds=True), candidate(7, duration_seconds=2701)]
        self.assertEqual(order(items, DAY), [])
        self.assertEqual(len(order([candidate(8, published="2026-11-03T00:00:00Z")], DAY)), 1)

    def test_normalized_duplicates_and_event_variants(self):
        a = candidate(1, title="New Geometry!", event_id="Release 5.3")
        b = candidate(2, title="Ｎｅｗ geometry")
        c = candidate(3, title="Another angle", event_id="release-5.3")
        d = candidate(4, title="Different story", event_id="new")
        self.assertEqual([row["id"] for row in order([d, b, c, a], DAY)], [a["id"], d["id"]])
        self.assertEqual(order([a, dict(a, event_id="a")], DAY),
                         order([dict(a, event_id="a"), a], DAY))

    def test_live_publish_persists_only_qualified_records(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as directory:
            db = Path(directory) / "live.sqlite3"
            invalid = candidate(1, duration_evidence=None)
            valid = candidate(2)
            result = publish(db, "live", DAY, lambda: [invalid, valid])
            self.assertEqual([r["id"] for r in result["videos"]], [valid["id"]])
            self.assertEqual(result, read(db, "live", DAY))
            self.assertEqual(result, publish(db, "live", DAY, list))


if __name__ == "__main__":
    unittest.main()
