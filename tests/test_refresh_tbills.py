"""Treasury daily-bill parser: live file shape and missing yields."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.refresh_tbills import choose_daily_rows, fetch, parse, refresh_file

ROOT = Path(__file__).resolve().parents[1]
RATES = ROOT / "data" / "rates.json"

BOTH = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
      xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">
  <entry>
    <content type="application/xml">
      <m:properties>
        <d:INDEX_DATE>2026-11-06T00:00:00</d:INDEX_DATE>
        <d:ROUND_B1_CLOSE_4WK_2>3.88</d:ROUND_B1_CLOSE_4WK_2>
        <d:ROUND_B1_YIELD_4WK_2>3.95</d:ROUND_B1_YIELD_4WK_2>
        <d:MATURITY_DATE_4WK>2026-12-08T00:00:00</d:MATURITY_DATE_4WK>
        <d:CS_4WK_CLOSE_AVG>9.99</d:CS_4WK_CLOSE_AVG>
        <d:CS_4WK_YIELD_AVG>9.99</d:CS_4WK_YIELD_AVG>
        <d:ROUND_B1_CLOSE_13WK_2>4.01</d:ROUND_B1_CLOSE_13WK_2>
        <d:ROUND_B1_YIELD_13WK_2 m:null="true"></d:ROUND_B1_YIELD_13WK_2>
      </m:properties>
    </content>
  </entry>
</feed>
"""

AVG_ONLY = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
      xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">
  <entry>
    <content type="application/xml">
      <m:properties>
        <d:INDEX_DATE>2026-11-06T00:00:00</d:INDEX_DATE>
        <d:CS_4WK_CLOSE_AVG>3.88</d:CS_4WK_CLOSE_AVG>
        <d:CS_4WK_YIELD_AVG>3.95</d:CS_4WK_YIELD_AVG>
      </m:properties>
    </content>
  </entry>
</feed>
"""


class RefreshTbillTests(unittest.TestCase):
    def test_rounded_quotes_not_averages(self):
        as_of, rows = parse(BOTH, 2026)
        self.assertEqual(as_of, "2026-11-06")
        by_term = {row["term"]: row for row in rows}
        four = by_term["4-Week"]
        self.assertEqual(four["discount_pct"], 3.88)
        self.assertEqual(four["coupon_equivalent_yield_pct"], 3.95)
        self.assertEqual(four["rate_pct"], 3.95)
        self.assertEqual(four["maturity"], "2026-12-08")
        self.assertIn("coupon", four["metric"].lower())
        self.assertIn("bank discount", four["metric"].lower())
        thirteen = by_term["13-Week"]
        self.assertEqual(thirteen["discount_pct"], 4.01)
        self.assertNotIn("coupon_equivalent_yield_pct", thirteen)
        self.assertNotIn("rate_pct", thirteen)
        self.assertEqual(thirteen["metric"], "Bank discount rate")
        self.assertNotIn("9.99", json.dumps(rows))

    def test_average_series_is_not_a_daily_quote(self):
        with self.assertRaises(SystemExit):
            parse(AVG_ONLY, 2026)

    def test_live_rates_file_shape(self):
        data = json.loads(RATES.read_text())
        rows = data["tbills_daily"]
        self.assertGreaterEqual(len(rows), 1)
        for row in rows:
            self.assertTrue(row.get("term"))
            self.assertRegex(row.get("as_of", ""), r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(row.get("source_url"))
            numbers = [
                row.get("discount_pct"),
                row.get("coupon_equivalent_yield_pct"),
            ]
            present = [n for n in numbers if isinstance(n, (int, float))]
            self.assertTrue(present, row)
            for n in present:
                self.assertEqual(n, n)  # not NaN
            metric = (row.get("metric") or "").lower()
            if "coupon" in metric or "equivalent" in metric:
                self.assertIsInstance(row.get("coupon_equivalent_yield_pct"), (int, float))
            if row.get("rate_pct") is not None:
                self.assertEqual(row["rate_pct"], row.get("coupon_equivalent_yield_pct"))
            blob = json.dumps(row)
            self.assertNotIn("NaN", blob)
            self.assertNotIn("undefined", blob)

    def test_live_auctions_keep_rates_and_have_close_dates(self):
        data = json.loads(RATES.read_text())
        rows = data["tbills_auctions"]
        self.assertGreaterEqual(len(rows), 1)
        # Close dates are completed auctions: not after today, and not after
        # the snapshot that stored them. A fixed calendar ceiling goes stale
        # the next time Treasury publishes a bill.
        today = datetime.now(ZoneInfo("America/New_York")).date()
        ceiling = today
        stamp = (data.get("tbills_refreshed_at_et") or "").split(" ", 1)[0]
        try:
            refresh_day = datetime.strptime(stamp, "%Y-%m-%d").date()
        except ValueError:
            refresh_day = None
        if refresh_day is not None:
            ceiling = min(today, refresh_day)
        for row in rows:
            self.assertRegex(row.get("auction_date") or "", r"^\d{4}-\d{2}-\d{2}$")
            close = datetime.strptime(row["auction_date"], "%Y-%m-%d").date()
            self.assertLessEqual(close, ceiling)
            inv = row["investment_rate_pct"]
            disc = row["high_discount_rate_pct"]
            self.assertIsInstance(inv, (int, float))
            self.assertIsInstance(disc, (int, float))
            self.assertEqual(inv, inv)
            self.assertEqual(disc, disc)
            self.assertTrue(row.get("cusip"))
            self.assertTrue(row.get("maturity"))


class FeedFailureTests(unittest.TestCase):
    def test_current_year_wins_when_fresh(self):
        calls = []

        def fetch_text(year):
            calls.append(year)
            return BOTH

        as_of, rows = choose_daily_rows(datetime(2026, 11, 10).date(), fetch_text)
        self.assertEqual(calls, [2026])
        self.assertEqual(as_of, "2026-11-06")
        self.assertEqual(rows[0]["rate_pct"], 3.95)

    def test_empty_current_year_uses_a_fresh_prior_year(self):
        def fetch_text(year):
            if year == 2026:
                raise SystemExit("No ATOM entries in Treasury XML")
            return BOTH

        as_of, _rows = choose_daily_rows(datetime(2026, 11, 10).date(), fetch_text)
        self.assertEqual(as_of, "2026-11-06")

    def test_stale_fallback_does_not_publish(self):
        def fetch_text(year):
            if year == 2026:
                raise urllib.error.URLError("down")
            return BOTH

        with self.assertRaises(SystemExit):
            choose_daily_rows(datetime(2026, 12, 20).date(), fetch_text)

    def test_future_quote_is_rejected(self):
        def fetch_text(_year):
            return BOTH

        with self.assertRaises(SystemExit):
            choose_daily_rows(datetime(2026, 11, 1).date(), fetch_text)

    def test_failed_feed_does_not_touch_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rates.json"
            original = '{"tbills_daily": []}\n'
            path.write_text(original)

            def fetch_text(_year):
                raise urllib.error.URLError("down")

            now = datetime(2026, 11, 12, 9, 30, tzinfo=ZoneInfo("America/New_York"))
            with self.assertRaises(SystemExit):
                refresh_file(path, fetch_text, now)
            self.assertEqual(path.read_text(), original)
            self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_fetch_retries_then_returns(self):
        calls = {"n": 0}

        class Resp:
            def read(self):
                return b"<ok/>"

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        def urlopen(_req, timeout=0):
            calls["n"] += 1
            if calls["n"] < 3:
                raise urllib.error.URLError("nope")
            return Resp()

        text = fetch(2026, urlopen=urlopen, attempts=3, sleep=lambda _s: None)
        self.assertEqual(text, "<ok/>")
        self.assertEqual(calls["n"], 3)



class DailyJsonFallbackTests(unittest.TestCase):
    PAYLOAD = {
        "complete": True,
        "effective_date": "2026-12-01",
        "current": {
            "Date": "12/01/2026",
            "4 WEEKS BANK DISCOUNT": "4.13", "4 WEEKS COUPON EQUIVALENT": "4.20",
            "6 WEEKS BANK DISCOUNT": "4.14", "6 WEEKS COUPON EQUIVALENT": "4.22",
            "8 WEEKS BANK DISCOUNT": "4.12", "8 WEEKS COUPON EQUIVALENT": "4.20",
            "13 WEEKS BANK DISCOUNT": "4.22", "13 WEEKS COUPON EQUIVALENT": "4.32",
            "17 WEEKS BANK DISCOUNT": "4.29", "17 WEEKS COUPON EQUIVALENT": "4.41",
            "26 WEEKS BANK DISCOUNT": "4.37", "26 WEEKS COUPON EQUIVALENT": "4.53",
            "52 WEEKS BANK DISCOUNT": "4.47", "52 WEEKS COUPON EQUIVALENT": "4.69",
        },
    }

    def test_parse_daily_json_rows(self):
        from scripts.refresh_tbills import parse_daily_json
        as_of, rows = parse_daily_json(self.PAYLOAD)
        self.assertEqual(as_of, "2026-12-01")
        self.assertEqual([r["term"] for r in rows][:2], ["4-Week", "6-Week"])
        self.assertEqual(rows[0]["rate_pct"], 4.20)
        self.assertEqual(rows[0]["discount_pct"], 4.13)
        self.assertEqual(rows[-1]["rate_pct"], 4.69)

    def test_incomplete_payload_rejected(self):
        from scripts.refresh_tbills import parse_daily_json
        with self.assertRaises(SystemExit):
            parse_daily_json({"complete": False, "current": {}})

    def test_refresh_all_uses_json_when_xml_404s(self):
        from scripts.refresh_tbills import refresh_all, parse_daily_json
        def bad_xml(_year):
            raise urllib.error.HTTPError("u", 404, "Not Found", {}, None)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rates.json"
            path.write_text(json.dumps({"tbills_daily": [], "tbills_auctions": [{"keep": 1}]}))
            now = datetime(2026, 12, 2, 10, 0, tzinfo=ZoneInfo("America/New_York"))
            def no_auctions():
                raise SystemExit("auction feed down")
            daily, auctions, errors = refresh_all(
                path, bad_xml, no_auctions, now, lambda: parse_daily_json(self.PAYLOAD))
            data = json.loads(path.read_text())
            self.assertEqual(daily[0], "2026-12-01")
            self.assertEqual(data["tbills_daily"][0]["as_of"], "2026-12-01")
            self.assertEqual(data["tbills_auctions"], [{"keep": 1}])
            self.assertTrue(any("Treasury JSON API for daily bill quotes" in e for e in errors))

    XML_DEC3 = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
      xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">
  <entry>
    <content type="application/xml">
      <m:properties>
        <d:INDEX_DATE>2026-12-03T00:00:00</d:INDEX_DATE>
        <d:ROUND_B1_CLOSE_4WK_2>4.11</d:ROUND_B1_CLOSE_4WK_2>
        <d:ROUND_B1_YIELD_4WK_2>4.18</d:ROUND_B1_YIELD_4WK_2>
        <d:MATURITY_DATE_4WK>2027-01-05T00:00:00</d:MATURITY_DATE_4WK>
        <d:ROUND_B1_CLOSE_13WK_2>4.22</d:ROUND_B1_CLOSE_13WK_2>
        <d:ROUND_B1_YIELD_13WK_2>4.32</d:ROUND_B1_YIELD_13WK_2>
      </m:properties>
    </content>
  </entry>
</feed>
"""

    def test_refresh_all_uses_newer_json_when_xml_lags(self):
        """Yearly XML can succeed with yesterday's quote after JSON has published today."""
        from scripts.refresh_tbills import refresh_all, parse_daily_json

        newer = dict(self.PAYLOAD)
        newer["effective_date"] = "2026-12-04"
        newer["current"] = dict(self.PAYLOAD["current"])
        newer["current"]["Date"] = "12/04/2026"
        newer["current"]["4 WEEKS COUPON EQUIVALENT"] = "4.17"
        newer["current"]["4 WEEKS BANK DISCOUNT"] = "4.10"

        def xml_ok(_year):
            return self.XML_DEC3

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rates.json"
            path.write_text(json.dumps({"tbills_daily": [], "tbills_auctions": [{"keep": 1}]}))
            now = datetime(2026, 12, 5, 10, 49, tzinfo=ZoneInfo("America/New_York"))

            def no_auctions():
                raise SystemExit("auction feed down")

            daily, auctions, errors = refresh_all(
                path, xml_ok, no_auctions, now, lambda: parse_daily_json(newer)
            )
            data = json.loads(path.read_text())
            self.assertEqual(daily[0], "2026-12-04")
            four = {row["term"]: row for row in data["tbills_daily"]}["4-Week"]
            self.assertEqual(four["as_of"], "2026-12-04")
            self.assertEqual(four["rate_pct"], 4.17)
            self.assertEqual(four["discount_pct"], 4.10)
            self.assertEqual(four["maturity"], "2027-01-05")
            self.assertIn("current.json", four["source_url"])
            self.assertEqual(data["tbills_auctions"], [{"keep": 1}])
            self.assertTrue(any("newer daily quote" in e for e in errors))

    def test_refresh_all_keeps_xml_when_json_is_not_newer(self):
        from scripts.refresh_tbills import refresh_all, parse_daily_json

        # JSON still on Dec 3, same as XML.
        same = dict(self.PAYLOAD)
        same["effective_date"] = "2026-12-03"

        def xml_ok(_year):
            return self.XML_DEC3

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rates.json"
            path.write_text(json.dumps({"tbills_daily": [], "tbills_auctions": []}))
            now = datetime(2026, 12, 5, 10, 49, tzinfo=ZoneInfo("America/New_York"))

            def no_auctions():
                raise SystemExit("auction feed down")

            daily, _auctions, errors = refresh_all(
                path, xml_ok, no_auctions, now, lambda: parse_daily_json(same)
            )
            data = json.loads(path.read_text())
            four = {row["term"]: row for row in data["tbills_daily"]}["4-Week"]
            self.assertEqual(daily[0], "2026-12-03")
            self.assertEqual(four["rate_pct"], 4.18)
            self.assertEqual(four["maturity"], "2027-01-05")
            self.assertIn("pages/xml", four["source_url"])
            self.assertFalse(any("newer daily quote" in e for e in errors))
            self.assertFalse(any("Treasury JSON API for daily bill quotes" in e for e in errors))

    def test_refresh_all_keeps_xml_when_json_fails(self):
        from scripts.refresh_tbills import refresh_all

        def xml_ok(_year):
            return self.XML_DEC3

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rates.json"
            path.write_text(json.dumps({"tbills_daily": [], "tbills_auctions": []}))
            now = datetime(2026, 12, 5, 10, 49, tzinfo=ZoneInfo("America/New_York"))

            def no_auctions():
                raise SystemExit("auction feed down")

            def bad_json():
                raise SystemExit("json down")

            daily, _auctions, errors = refresh_all(
                path, xml_ok, no_auctions, now, bad_json
            )
            self.assertEqual(daily[0], "2026-12-03")
            self.assertFalse(any("JSON fallback failed" in e for e in errors))


def _pct(n: float) -> str:
    """Match js/site.js pct(): three decimals, drop one trailing zero."""
    rounded = round((n + 1e-15) * 1000) / 1000
    text = f"{rounded:.3f}"
    if text.endswith("0"):
        text = text[:-1]
    return text + "%"


class PrerenderedDailyBillTests(unittest.TestCase):
    """Static HTML must show the same daily T-bill rows as data/rates.json."""

    def test_tbill_pages_match_rates_file(self):
        data = json.loads(RATES.read_text())
        rows = data["tbills_daily"]
        self.assertGreaterEqual(len(rows), 1)
        pages = {
            "t-bills.html": (ROOT / "t-bills.html").read_text(),
            "index.html": (ROOT / "index.html").read_text(),
            "t-bill-vs-hysa.html": (ROOT / "t-bill-vs-hysa.html").read_text(),
            "best-place-for-idle-cash.html": (ROOT / "best-place-for-idle-cash.html").read_text(),
        }
        short_only = (ROOT / "where-to-park-cash-short-term.html").read_text()
        urls = " ".join(row.get("source_url") or "" for row in rows)
        status = re.search(
            r'id="tbill-live-status"[^>]*>(.*?)</p>',
            pages["t-bills.html"],
        )
        self.assertIsNotNone(status)
        intro = re.search(
            r'<section class="hero">.*?<p>(.*?)</p>',
            pages["t-bills.html"],
            re.S,
        )
        self.assertIsNotNone(intro)
        self.assertNotIn("XML rounded", intro.group(1))
        self.assertIn("whichever is newer", intro.group(1))
        meta = re.search(
            r'<meta name="description" content="([^"]*)"',
            pages["t-bills.html"],
        )
        self.assertIsNotNone(meta)
        self.assertLessEqual(len(meta.group(1)), 160)
        self.assertNotIn("daily XML feed", meta.group(1))
        self.assertIn("whichever is newer", meta.group(1))
        if "current.json" in urls and "pages/xml" not in urls:
            self.assertIn("Treasury JSON API", status.group(1))
            self.assertNotIn("Treasury XML feed", status.group(1))
        elif "pages/xml" in urls and "current.json" not in urls:
            self.assertIn("Treasury XML feed", status.group(1))
        short = {"4-Week", "6-Week", "8-Week", "13-Week", "17-Week", "26-Week"}
        for row in rows:
            coupon = row.get("coupon_equivalent_yield_pct")
            if not isinstance(coupon, (int, float)):
                continue
            shown = _pct(coupon)
            as_of = row["as_of"]
            term = row["term"]
            for name, html in pages.items():
                self.assertIn(as_of, html, name)
                self.assertIn(shown, html, f"{name} {term}")
                self.assertIn(term, html, name)
            if term in short:
                self.assertIn(shown, short_only, term)
                self.assertIn(as_of, short_only, term)


if __name__ == "__main__":
    unittest.main()
