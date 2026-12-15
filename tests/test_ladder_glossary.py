import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as handle:
        return handle.read()


class LadderGlossaryTest(unittest.TestCase):
    def test_yields_match_rates_file(self):
        rates = json.loads(read("data/rates.json"))
        page = read("ladder.html")
        wanted = {"4-Week", "13-Week", "26-Week", "52-Week"}
        for row in rates["tbills_daily"]:
            if row["term"] in wanted:
                shown = f"{row['coupon_equivalent_yield_pct']:.2f}"
                self.assertIn(row["as_of"], page)
                self.assertIn(shown, page)
        self.assertIn("31 U.S.C. § 3124", page)

    def test_pages_and_sitemap(self):
        gloss = read("glossary.html")
        self.assertGreaterEqual(gloss.count('class="card glossary-item"'), 25)
        self.assertIn("31 U.S.C. § 5324", gloss)
        bill = read("counterfeit.html")
        self.assertIn("Glows pink", bill)
        self.assertIn("n/a. Not listed on the current $5 design.", bill)
        self.assertIn("May 2025", bill)
        locs = read("sitemap.xml").count("<loc>")
        self.assertEqual(locs, 65)


if __name__ == "__main__":
    unittest.main()
