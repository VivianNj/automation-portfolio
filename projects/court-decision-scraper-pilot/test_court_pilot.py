import copy
import json
import sqlite3
import unittest

from court_pilot import (backoff_delay, blob_path, classify_change, ingest,
                         parse_scc_feed)

FIXTURE = json.load(open("fixture_feed.json", encoding="utf-8"))


class TestPilot(unittest.TestCase):
    def setUp(self):
        self.decisions = parse_scc_feed(FIXTURE, collected_at="2026-12-18T00:00:00Z")

    def test_parse_full_metadata(self):
        d = self.decisions[0]
        self.assertEqual(d.neutral_citation, "2026 SCC 5")
        self.assertEqual(d.file_numbers, ["40952"])
        self.assertEqual(d.decision_date, "2026-02-13")
        self.assertIn("Côté, Suzanne", d.judges)
        self.assertEqual(blob_path(d), "raw/court=scc/year=2026/2026-SCC-5-en.html")

    def test_missing_citation_not_guessed(self):
        d = self.decisions[1]  # pre-neutral-citation era decision
        self.assertIsNone(d.neutral_citation)
        self.assertEqual(d.file_numbers, [])

    def test_backoff_honours_retry_after(self):
        self.assertEqual(backoff_delay(0, retry_after=120), 120)
        self.assertEqual(backoff_delay(3), 16)
        self.assertLessEqual(backoff_delay(99), 300)

    def test_ingest_idempotent_then_amended_versions(self):
        db = sqlite3.connect(":memory:")
        self.assertEqual(ingest(db, self.decisions),
                         {"new": 2, "unchanged": 0, "amended": 0})
        self.assertEqual(ingest(db, self.decisions),
                         {"new": 0, "unchanged": 2, "amended": 0})
        amended = copy.deepcopy(self.decisions)
        amended[0].date_modified = "2026-12-18"
        self.assertEqual(classify_change(self.decisions[0].content_hash, amended[0]),
                         "amended")
        self.assertEqual(ingest(db, amended),
                         {"new": 0, "unchanged": 1, "amended": 1})
        versions = db.execute(
            "SELECT COUNT(*) FROM decisions WHERE neutral_citation='2026 SCC 5'"
        ).fetchone()[0]
        self.assertEqual(versions, 2)  # old version retained, not overwritten


if __name__ == "__main__":
    unittest.main()
