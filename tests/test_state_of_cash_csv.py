import csv
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, "data", "state-of-cash-2026")


def rows(name):
    with open(os.path.join(PACK, name), encoding="utf-8", newline="") as handle:
        loaded = list(csv.reader(handle))
    return loaded[0], loaded[1:]


class StateOfCashCsvTest(unittest.TestCase):
    def test_pack_matches_repo_sources(self):
        header, data = rows("us-cash-yields-2026.csv")
        self.assertEqual(header[0], "series")
        self.assertEqual(len(data), 9)
        self.assertTrue(any(row[1] == "4.68" and row[2] == "2026-12-11" for row in data))
        self.assertTrue(any(row[0] == "FDIC national interest checking" and row[1] == "0.07" for row in data))

        header, data = rows("us-currency-circulation-2025.csv")
        self.assertEqual(len(data), 9)
        total = next(row for row in data if row[0] == "Total")
        self.assertEqual(total[1], "2394.9")
        self.assertEqual(total[2], "56.6")
        hundreds = next(row for row in data if row[0] == "100")
        self.assertEqual(hundreds[1], "1988.8")

        with open(os.path.join(ROOT, "data", "cpi-us.json"), encoding="utf-8") as handle:
            cpi = json.load(handle)
        header, data = rows("us-purchasing-power-cpi.csv")
        self.assertEqual(len(data), len(cpi["annual"]) + 2)
        self.assertEqual(data[0][:3], ["1970", "M13", "38.8"])

        header, data = rows("us-cash-acceptance-laws-2026.csv")
        self.assertEqual(len(data), 21)
        self.assertEqual(header[0], "jurisdiction")

        header, data = rows("global-cash-share-2026.csv")
        self.assertEqual(len(data), 5)
        places = {row[0]: row[1] for row in data}
        self.assertEqual(places["United States"], "14%")
        self.assertEqual(places["Euro area"], "52%")
        self.assertTrue(places["Canada"].startswith("18%"))


if __name__ == "__main__":
    unittest.main()
