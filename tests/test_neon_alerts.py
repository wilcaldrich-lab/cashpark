"""Neon rate alerts engine: thresholds, baselines, leader changes, and dry-run safety."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import neon_alerts as na

ROOT = Path(__file__).resolve().parents[1]


def rates(hysa=4.00, mmf=3.90, tbill=4.30, extra=None, drop=False):
    d = {
        "generated_at_et": "2026-12-03 11:53 EST", "tbills_refreshed_at_et": "2026-12-02 21:03 EST",
        "brokerage_sweeps": [], "no_penalty_cds": [],
        "money_market_funds": [{"ticker": "AAAXX", "name": "Fund A", "rate_pct": mmf, "metric": "7-day yield", "as_of": "2026-12-02", "source_url": "https://example.com/a"}],
        "hysa": [{"name": "FDIC national average — Savings", "rate_pct": 0.39, "metric": "National deposit rate (not a product offer)", "as_of": "2026-11-16", "source_url": "https://fdic.gov"},
                 {"name": "Bank B Savings", "rate_pct": hysa, "metric": "APY", "as_of": "2026-12-03", "source_url": "https://example.com/b"}],
        "tbills_daily": [{"term": "13-Week", "coupon_equivalent_yield_pct": tbill, "rate_pct": tbill, "as_of": "2026-12-02", "source_url": "https://home.treasury.gov"}],
    }
    if extra:
        d["hysa"].append(extra)
    if drop:
        d["money_market_funds"] = []
    return d


class Engine(unittest.TestCase):
    def test_first_run_seeds_without_alerting(self):
        state, alerts = na.evaluate(None, rates(), "t0")
        self.assertEqual(alerts, [])
        self.assertIn("hysa:Bank B Savings", state["tiers"]["sensitive"])
        self.assertNotIn("hysa:FDIC national average — Savings", state["tiers"]["sensitive"], "benchmark is not tracked")

    def test_thresholds_per_tier(self):
        s0, _ = na.evaluate(None, rates(), "t0")
        s1, alerts = na.evaluate(s0, rates(hysa=3.70), "t1")  # -0.30 pt
        tiers = {a["tier"] for a in alerts}
        self.assertEqual(tiers, {"sensitive", "standard"})
        move = alerts[0]["moves"][0]
        self.assertAlmostEqual(move["delta"], -0.30)
        self.assertEqual(move["old_rate"], 4.00)
        self.assertEqual(s1["tiers"]["big-moves"]["hysa:Bank B Savings"]["rate"], 4.00, "big-moves baseline unchanged")

    def test_exact_threshold_counts_and_drift_accumulates(self):
        s0, _ = na.evaluate(None, rates(), "t0")
        s1, a1 = na.evaluate(s0, rates(tbill=4.36), "t1")  # +0.06
        self.assertEqual(a1, [])
        s2, a2 = na.evaluate(s1, rates(tbill=4.40), "t2")  # +0.10 cumulative
        self.assertEqual([a["tier"] for a in a2], ["sensitive"])
        s3, a3 = na.evaluate(s2, rates(tbill=4.40), "t3")
        self.assertEqual(a3, [], "no repeat alert when nothing moved")

    def test_leader_change_only_for_sensitive(self):
        s0, _ = na.evaluate(None, rates(), "t0")
        newbank = {"name": "Bank C Savings", "rate_pct": 4.05, "metric": "APY", "as_of": "2026-12-03", "source_url": "https://example.com/c"}
        _, alerts = na.evaluate(s0, rates(extra=newbank), "t1")
        self.assertEqual([a["tier"] for a in alerts], ["sensitive"])
        self.assertEqual(alerts[0]["leader_changes"][0]["new"]["name"], "Bank C Savings")
        self.assertEqual(alerts[0]["moves"], [], "a brand-new row is seeded, not a move")

    def test_dropped_row_listed_as_gap_and_removed(self):
        s0, _ = na.evaluate(None, rates(), "t0")
        s1, alerts = na.evaluate(s0, rates(hysa=3.5, drop=True), "t1")
        self.assertIn("AAAXX", alerts[0]["gaps"])
        self.assertNotIn("mmf:AAAXX", s1["tiers"]["sensitive"])

    def test_render_has_sources_disclaimer_unsubscribe_and_no_private_email(self):
        s0, _ = na.evaluate(None, rates(), "t0")
        _, alerts = na.evaluate(s0, rates(hysa=3.5), "t1")
        h = na.render_html(alerts[0]); t = na.render_text(alerts[0])
        for body in (h, t):
            self.assertIn("https://example.com/b", body)
            self.assertIn("Not investment, tax, or legal advice", body)
            self.assertNotIn("gmail", body.lower())
        self.assertIn("{$unsubscribe}", h)
        self.assertIn("down to 3.50%", na.subject(alerts[0]))

    def test_dry_run_never_calls_the_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "old.json").write_text(json.dumps(rates()))
            (tmp / "new.json").write_text(json.dumps(rates(hysa=3.5)))
            with mock.patch.object(na.urllib.request, "urlopen", side_effect=AssertionError("network")), mock.patch.dict(os.environ, {}, clear=True):
                rc = na.main(["--rates", str(tmp / "new.json"), "--baseline-rates", str(tmp / "old.json"), "--state", str(tmp / "s.json"), "--out", str(tmp / "out"), "--send"])
            self.assertEqual(rc, 0)
            self.assertTrue(list((tmp / "out").glob("*-standard.html")))
            self.assertTrue((tmp / "s.json").exists())

    def test_send_posts_campaign_then_schedules_instant(self):
        calls = []

        def fake(method, path, key, body=None):
            calls.append((method, path, body))
            return {"data": {"id": "123"}} if path == "/campaigns" else {}
        s0, _ = na.evaluate(None, rates(), "t0")
        _, alerts = na.evaluate(s0, rates(hysa=3.5), "t1")
        env = {"MAILERLITE_API_KEY": "x", "ML_SEGMENT_SENSITIVE": "1", "ML_SEGMENT_STANDARD": "2", "ML_SEGMENT_BIG": "3"}
        with mock.patch.object(na, "ml_request", side_effect=fake):
            cid = na.send(alerts[1], env)
        self.assertEqual(cid, "123")
        self.assertEqual(calls[0][2]["segments"], ["2"])
        self.assertNotIn("groups", calls[0][2], "alerts go to a tier segment inside the Weekly group, never the whole group")
        self.assertEqual(na.WEEKLY_GROUP_ID, "202991475695290045")
        self.assertEqual(calls[0][2]["emails"][0]["from"], "newsletter@cashscoreboard.com")
        self.assertEqual(calls[1], ("POST", "/campaigns/123/schedule", {"delivery": "instant"}))

    def test_committed_state_matches_current_rates(self):
        state = json.loads((ROOT / "data" / "alerts-state.json").read_text())
        _, alerts = na.evaluate(state, json.loads((ROOT / "data" / "rates.json").read_text()), "now")
        self.assertEqual(alerts, [], "seeded state must not fire a flood of alerts on the first live run")


if __name__ == "__main__":
    unittest.main()
