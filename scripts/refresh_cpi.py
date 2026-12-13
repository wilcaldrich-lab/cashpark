#!/usr/bin/env python3
"""Fetch BLS CPI-U CUUR0000SA0 and write data/cpi-us.json.

Annual figures are the official M13 annual averages from the BLS public API.
Monthly figures are the published monthly indexes. Nothing is interpolated.
A year the API does not return is omitted.

    python3 scripts/refresh_cpi.py
    python3 scripts/refresh_cpi.py --render-only
"""
import json
import os
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "cpi-us.json")
API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
SERIES = "CUUR0000SA0"
SOURCE = "https://data.bls.gov/timeseries/CUUR0000SA0"
UA = {
    "User-Agent": "cashscoreboard-cpi/1.0 (public BLS statistics)",
    "Content-Type": "application/json",
}


def fetch_range(start, end):
    payload = json.dumps({
        "seriesid": [SERIES],
        "startyear": str(start),
        "endyear": str(end),
        "annualaverage": True,
    }).encode("utf-8")
    req = urllib.request.Request(API, data=payload, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("status") != "REQUEST_SUCCEEDED":
        raise SystemExit("BLS request failed for {0}-{1}: {2}".format(start, end, data.get("message")))
    messages = data.get("message") or []
    if any("reduced" in str(m).lower() for m in messages):
        raise SystemExit("BLS shortened the {0}-{1} request: {2}".format(start, end, messages))
    series = data.get("Results", {}).get("series") or []
    if not series:
        raise SystemExit("BLS returned no series for {0}-{1}".format(start, end))
    return series[0].get("data") or []


def month_number(period):
    if not period.startswith("M"):
        return None
    n = int(period[1:])
    if 1 <= n <= 12:
        return n
    return None


def build():
    rows = []
    for start in range(1970, 2030, 10):
        end = min(start + 9, datetime.now(timezone.utc).year)
        if start > end:
            break
        rows.extend(fetch_range(start, end))
    annual = {}
    monthly = {}
    for row in rows:
        year = row.get("year")
        period = row.get("period")
        value = row.get("value")
        if not year or not period or value in (None, "", "-"):
            continue
        if period == "M13":
            annual[year] = value
        elif month_number(period):
            monthly[(year, period)] = {
                "year": year,
                "period": period,
                "period_name": row.get("periodName"),
                "index": value,
                "latest": row.get("latest") == "true" or row.get("latest") is True,
            }
    if not monthly:
        raise SystemExit("BLS returned no monthly CPI-U observations")
    latest_key = max(monthly, key=lambda k: (int(k[0]), month_number(k[1])))
    latest = monthly[latest_key]
    prior_key = (str(int(latest["year"]) - 1), latest["period"])
    prior = monthly.get(prior_key)
    annual_rows = [
        {"year": year, "index": annual[year], "period": "M13"}
        for year in sorted(annual, key=int)
    ]
    payload = {
        "series_id": SERIES,
        "series_name": "CPI-U, all items, U.S. city average, not seasonally adjusted",
        "source_url": SOURCE,
        "api_url": API,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latest_monthly": {
            "year": latest["year"],
            "period": latest["period"],
            "period_name": latest["period_name"],
            "index": latest["index"],
            "as_of": "{0}-{1}".format(latest["year"], latest["period"].replace("M", "")),
            "label": "{0} {1}".format(latest["period_name"], latest["year"]),
        },
        "prior_monthly": None if not prior else {
            "year": prior["year"],
            "period": prior["period"],
            "period_name": prior["period_name"],
            "index": prior["index"],
            "as_of": "{0}-{1}".format(prior["year"], prior["period"].replace("M", "")),
            "label": "{0} {1}".format(prior["period_name"], prior["year"]),
        },
        "annual": annual_rows,
        "note": "Annual indexes are BLS period M13. A year without M13 is omitted. The latest month is the newest M01-M12 observation returned.",
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    print("wrote", OUT, "annual", len(annual_rows), "latest", payload["latest_monthly"]["label"], payload["latest_monthly"]["index"])
    return payload


if __name__ == "__main__":
    import subprocess
    import sys
    if "--render-only" not in sys.argv:
        build()
    subprocess.check_call([sys.executable, os.path.join(os.path.dirname(__file__), "render_purchasing_power.py")])
