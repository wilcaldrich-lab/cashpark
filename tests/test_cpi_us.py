import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CpiUsTest(unittest.TestCase):
    def test_file_is_official_bls_cpi_u(self):
        with open(os.path.join(ROOT, "data", "cpi-us.json"), encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertEqual(data["series_id"], "CUUR0000SA0")
        self.assertTrue(data["source_url"].startswith("https://data.bls.gov/"))
        self.assertTrue(data["api_url"].startswith("https://api.bls.gov/"))
        years = [int(row["year"]) for row in data["annual"]]
        self.assertEqual(years[0], 1970)
        self.assertEqual(years, list(range(years[0], years[-1] + 1)))
        for row in data["annual"]:
            self.assertEqual(row["period"], "M13")
            float(row["index"])
        latest = data["latest_monthly"]
        prior = data["prior_monthly"]
        self.assertRegex(latest["as_of"], r"^\d{4}-\d{2}$")
        self.assertEqual(int(prior["year"]), int(latest["year"]) - 1)
        self.assertEqual(prior["period"], latest["period"])
        self.assertNotIn(latest["year"], [row["year"] for row in data["annual"]])


if __name__ == "__main__":
    unittest.main()
