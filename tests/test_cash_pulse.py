import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class CashPulseTest(unittest.TestCase):
    def test_snapshot_has_sourced_metrics_and_feed(self):
        with open(os.path.join(ROOT, "data", "cash-pulse.json"), encoding="utf-8") as handle:
            data = json.load(handle)
        with open(os.path.join(ROOT, "data", "rates.json"), encoding="utf-8") as handle:
            rates = json.load(handle)
        self.assertRegex(data["updated_at"], DATE_RE)
        self.assertGreaterEqual(len(data["metrics"]), 5)
        self.assertGreaterEqual(len(data["items"]), 6)
        self.assertLessEqual(len(data["items"]), 8)
        with open(os.path.join(ROOT, "pulse.html"), encoding="utf-8") as handle:
            page = handle.read()
        self.assertIn("updated " + data["updated_at"], page)
        for row in data["metrics"] + data["items"]:
            self.assertTrue(row["source_url"].startswith("https://"))
        values = {row["id"]: row["value"] for row in data["metrics"]}
        self.assertEqual(values["fed-funds-target"], "4.00% to 4.25%")
        self.assertEqual(values["fdic-limit"], "$250,000")
        bill = next(row for row in rates["tbills_daily"] if row["term"] == "52-Week")
        pulse_bill = next(row for row in data["metrics"] if row["id"] == "tbill-52w")
        bill_pct = f"{float(bill['coupon_equivalent_yield_pct']):.2f}%"
        self.assertEqual(pulse_bill["value"], bill_pct)
        self.assertEqual(pulse_bill["as_of"], bill["as_of"])
        self.assertEqual(values["tbill-52w"], bill_pct)
        for metric in data["metrics"]:
            self.assertIn(metric["value"], page)
        for item in data["items"]:
            self.assertIn(item["title"], page)
            if item.get("why"):
                self.assertIn(item["why"], page)


if __name__ == "__main__":
    unittest.main()
