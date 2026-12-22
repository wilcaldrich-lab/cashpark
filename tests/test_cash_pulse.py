import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CashPulseTest(unittest.TestCase):
    def test_snapshot_has_sourced_metrics_and_feed(self):
        with open(os.path.join(ROOT, "data", "cash-pulse.json"), encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertEqual(data["updated_at"], "2026-12-22")
        self.assertGreaterEqual(len(data["metrics"]), 5)
        self.assertGreaterEqual(len(data["items"]), 6)
        self.assertLessEqual(len(data["items"]), 8)
        for row in data["metrics"] + data["items"]:
            self.assertTrue(row["source_url"].startswith("https://"))
        values = {row["id"]: row["value"] for row in data["metrics"]}
        self.assertEqual(values["fed-funds-target"], "4.00% to 4.25%")
        self.assertEqual(values["tbill-52w"], "4.75%")
        self.assertEqual(values["fdic-limit"], "$250,000")
        page = open(os.path.join(ROOT, "pulse.html"), encoding="utf-8").read()
        for item in data["items"]:
            self.assertIn(item["title"], page)


if __name__ == "__main__":
    unittest.main()
