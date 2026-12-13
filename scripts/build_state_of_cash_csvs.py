#!/usr/bin/env python3
"""Write the State of Cash 2026 CSVs from files already in the repo."""
import csv
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "state-of-cash-2026")


def write(name, header, rows):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    print(name, len(rows))


def yields():
    rates = json.load(open(os.path.join(ROOT, "data", "rates.json"), encoding="utf-8"))
    rows = []
    for row in rates["tbills_daily"]:
        if row.get("coupon_equivalent_yield_pct") is None:
            continue
        rows.append([
            row["term"] + " Treasury bill",
            row["coupon_equivalent_yield_pct"],
            row["as_of"],
            "coupon equivalent yield",
            row["source_name"],
            row["source_url"],
        ])
    rows.append([
        "FDIC national interest checking",
        "0.07",
        "2026-11-16",
        "national deposit rate",
        "FDIC National Rates and Rate Caps, November 2026",
        "https://www.fdic.gov/national-rates-and-rate-caps/national-rates-and-rate-caps-november-2026",
    ])
    savings = next(r for r in rates["hysa"] if r["name"].startswith("FDIC national average"))
    rows.append([
        savings["name"],
        savings["rate_pct"],
        savings["as_of"],
        savings["metric"],
        savings["source_name"],
        savings["source_url"],
    ])
    write(
        "us-cash-yields-2026.csv",
        ["series", "value_pct", "as_of", "metric", "source_name", "source_url"],
        rows,
    )


def circulation():
    value = ["15.2", "3.6", "18.7", "24.4", "220.4", "123.5", "1988.8", "0.3", "2394.9"]
    volume = ["15.2", "1.8", "3.7", "2.4", "11.0", "2.5", "19.9", "0.0004", "56.6"]
    labels = ["1", "2", "5", "10", "20", "50", "100", "500 to 10000", "Total"]
    vurl = "https://www.federalreserve.gov/paymentsystems/coin_currcircvalue.htm"
    uurl = "https://www.federalreserve.gov/paymentsystems/coin_currcircvolume.htm"
    rows = []
    for label, val, vol in zip(labels, value, volume):
        rows.append([label, val, vol, "2025-12-31", vurl, uurl])
    write(
        "us-currency-circulation-2025.csv",
        ["denomination_usd", "value_billions", "volume_billions_of_notes", "as_of", "value_source_url", "volume_source_url"],
        rows,
    )


def cpi():
    data = json.load(open(os.path.join(ROOT, "data", "cpi-us.json"), encoding="utf-8"))
    rows = [[r["year"], r["period"], r["index"], data["source_url"]] for r in data["annual"]]
    for key in ("prior_monthly", "latest_monthly"):
        row = data[key]
        rows.append([row["year"], row["period"], row["index"], data["source_url"]])
    write("us-purchasing-power-cpi.csv", ["year", "period", "index", "source_url"], rows)


def laws():
    html = open(os.path.join(ROOT, "cash-laws.html"), encoding="utf-8").read()
    rows = []
    for match in re.finditer(
        r'<tr id="(law-[^"]+)" data-kind="([^"]+)" data-name="([^"]+)">([\s\S]*?)</tr>',
        html,
    ):
        slug, kind, name, inner = match.groups()
        status = re.search(r'class="badge[^"]*">([^<]+)', inner)
        href = re.search(r'href="(https://[^"]+)"', inner)
        rows.append([
            name,
            kind,
            status.group(1).strip() if status else "",
            href.group(1) if href else "",
            "https://cashscoreboard.com/cash-laws.html#" + slug,
        ])
    write(
        "us-cash-acceptance-laws-2026.csv",
        ["jurisdiction", "kind", "status", "primary_source_url", "tracker_url"],
        rows,
    )


def shares():
    html = open(os.path.join(ROOT, "cashless.html"), encoding="utf-8").read()
    block = re.search(r'id="cash-share"[\s\S]*?</tbody>', html).group(0)
    rows = []
    for tr in re.findall(r"<tr>([\s\S]*?)</tr>", block):
        cells = re.findall(r"<td>([\s\S]*?)</td>", tr)
        if len(cells) < 5:
            continue
        text = [re.sub(r"<[^>]+>", "", c).strip() for c in cells]
        href = re.search(r'href="(https://[^"]+)"', cells[4])
        rows.append([text[0], text[1], text[2], text[3], href.group(1) if href else ""])
    write(
        "global-cash-share-2026.csv",
        ["place", "cash_share", "measure", "period", "source_url"],
        rows,
    )


if __name__ == "__main__":
    yields()
    circulation()
    cpi()
    laws()
    shares()
