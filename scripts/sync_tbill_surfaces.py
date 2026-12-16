#!/usr/bin/env python3
"""Copy Treasury bill figures from data/rates.json into pages the rate prerender does not rewrite.

ladder.html, purchasing-power.html, the cash-score defaults, the glossary and
physical-cash sentences, the embed fallback, the homepage pulse strip, and
data/cash-pulse.json all quote the 52-week bill (and, on the ladder, the 4-,
13-, and 26-week bills) as fixed text. refresh-tbills.py only rewrites
data/rates.json. This script runs after that so those quotes stay on the
same as-of date and coupon-equivalent yields.
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
RATES = ROOT / "data" / "rates.json"
PULSE = ROOT / "data" / "cash-pulse.json"
GLOBAL = ROOT / "data" / "global-rates.json"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def pct(value) -> str:
    return f"{float(value):.2f}"


def bills(rates) -> dict:
    out = {}
    for row in rates.get("tbills_daily") or []:
        if row.get("coupon_equivalent_yield_pct") is None:
            continue
        out[row["term"]] = row
    missing = [term for term in ("4-Week", "13-Week", "26-Week", "52-Week") if term not in out]
    if missing:
        raise SystemExit("rates.json is missing coupon-equivalent rows: " + ", ".join(missing))
    return out


def replace(text: str, pattern: str, repl: str, label: str, count: int = 0) -> str:
    new, n = re.subn(pattern, repl, text, count=count)
    if n == 0:
        raise SystemExit(f"{label}: pattern did not match")
    return new


def sync_ladder(text: str, rows: dict) -> str:
    as_of = rows["52-Week"]["as_of"]
    w4, w13, w26, w52 = (pct(rows[t]["coupon_equivalent_yield_pct"]) for t in ("4-Week", "13-Week", "26-Week", "52-Week"))
    text = replace(text, r"Yields are as of \d{4}-\d{2}-\d{2}", f"Yields are as of {as_of}", "ladder description")
    text = replace(
        text,
        r"in the site rates file, as of \d{4}-\d{2}-\d{2}",
        f"in the site rates file, as of {as_of}",
        "ladder intro",
    )
    text = replace(
        text,
        r'(id="tax-bill"[^>]*value=")[\d.]+',
        rf"\g<1>{w52}",
        "ladder tax default",
        count=1,
    )
    text = replace(text, r"52-week \d+\.\d+%", f"52-week {w52}%", "ladder 52-week button", count=1)
    text = replace(text, r"13-week \d+\.\d+%", f"13-week {w13}%", "ladder 13-week button", count=1)
    text = replace(text, r"4-week \d+\.\d+%", f"4-week {w4}%", "ladder 4-week button", count=1)
    text = replace(
        text,
        r"Using the 52-week coupon-equivalent yield, \d+\.\d+%, as of \d{4}-\d{2}-\d{2}\.",
        f"Using the 52-week coupon-equivalent yield, {w52}%, as of {as_of}.",
        "ladder 52-week note",
    )
    text = replace(
        text,
        r"Using the 13-week coupon-equivalent yield, \d+\.\d+%, as of \d{4}-\d{2}-\d{2}\.",
        f"Using the 13-week coupon-equivalent yield, {w13}%, as of {as_of}.",
        "ladder 13-week note",
    )
    text = replace(
        text,
        r"Using the 4-week coupon-equivalent yield, \d+\.\d+%, as of \d{4}-\d{2}-\d{2}\.",
        f"Using the 4-week coupon-equivalent yield, {w4}%, as of {as_of}.",
        "ladder 4-week note",
    )
    text = replace(
        text,
        r"4-week \(\d+\.\d+% as of \d{4}-\d{2}-\d{2}\)",
        f"4-week ({w4}% as of {as_of})",
        "ladder 4-week option",
    )
    text = replace(
        text,
        r"13-week \(\d+\.\d+% as of \d{4}-\d{2}-\d{2}\)",
        f"13-week ({w13}% as of {as_of})",
        "ladder 13-week option",
    )
    text = replace(
        text,
        r"26-week \(\d+\.\d+% as of \d{4}-\d{2}-\d{2}\)",
        f"26-week ({w26}% as of {as_of})",
        "ladder 26-week option",
    )
    text = replace(
        text,
        r"On \d{4}-\d{2}-\d{2} the file shows \d+\.\d+% for 52 weeks, \d+\.\d+% for 26 weeks, \d+\.\d+% for 13 weeks, and \d+\.\d+% for 4 weeks\.",
        f"On {as_of} the file shows {w52}% for 52 weeks, {w26}% for 26 weeks, {w13}% for 13 weeks, and {w4}% for 4 weeks.",
        "ladder prose",
    )
    text = replace(
        text,
        r"var ladderYield = \{ '4': [\d.]+, '13': [\d.]+, '26': [\d.]+ \};",
        f"var ladderYield = {{ '4': {w4}, '13': {w13}, '26': {w26} }};",
        "ladder yield map",
    )
    text = replace(
        text,
        r"var yields = \{ '52': '[\d.]+', '13': '[\d.]+', '4': '[\d.]+' \};",
        f"var yields = {{ '52': '{w52}', '13': '{w13}', '4': '{w4}' }};",
        "ladder preset map",
    )
    text = replace(
        text,
        r"As of \d{4}-\d{2}-\d{2}\.';",
        f"As of {as_of}.';",
        "ladder total line",
    )
    return text


def bill_figures(rate: str) -> dict:
    payload = {
        "annual": load(ROOT / "data" / "cpi-us.json")["annual"],
        "latest_monthly": load(ROOT / "data" / "cpi-us.json")["latest_monthly"],
        "prior_monthly": load(ROOT / "data" / "cpi-us.json")["prior_monthly"],
        "tbill": {"rate": rate},
    }
    path = ROOT / "data" / "pp-payload.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    try:
        raw = subprocess.check_output(
            ["node", "-e",
             "const fs=require('fs'); const api=require('./js/purchasing-power.js');"
             "const p=JSON.parse(fs.readFileSync(process.argv[1],'utf8'));"
             "process.stdout.write(JSON.stringify(api.fragments(p,10000,'1970')));",
             str(path)],
            cwd=ROOT,
            text=True,
        )
    finally:
        path.unlink(missing_ok=True)
    return json.loads(raw)


def sync_purchasing_power(text: str, rows: dict, global_rates: dict) -> str:
    row = rows["52-Week"]
    rate = pct(row["coupon_equivalent_yield_pct"])
    as_of = row["as_of"]
    fig = bill_figures(rate)
    text = replace(
        text,
        r"<h3>[^<]*Treasury bill, [\d.]+% coupon-equivalent yield, as of \d{4}-\d{2}-\d{2}</h3>",
        f"<h3>{row['term']} Treasury bill, {rate}% coupon-equivalent yield, as of {as_of}</h3>",
        "purchasing-power heading",
    )
    for span, value in (
        ("pp-bill-nominal", fig["billNominal"]),
        ("pp-bill-drag", fig["billDrag"]),
        ("pp-bill-real", fig["billReal"]),
    ):
        text = replace(
            text,
            rf'(id="{span}">)[^<]+',
            rf"\g<1>{value}",
            span,
            count=1,
        )
    text = replace(
        text,
        r'"tbill": \{"rate": "[^"]+", "term": "[^"]+", "as_of": "[^"]+"\}',
        f'"tbill": {{"rate": "{rate}", "term": "{row["term"]}", "as_of": "{as_of}"}}',
        "purchasing-power data",
    )
    us = global_rates["regions"]["US"]
    bill = us["bill"]
    real = us["real"]
    if bill.get("value") is not None and real.get("value") is not None:
        text = replace(
            text,
            r"(<td>United States</td><td>positive</td><td>)[^<]+(</td><td>)[^<]+(</td><td>)[^<]+(</td><td>)[^<]+",
            rf"\g<1>{pct(real['value'])}%\g<2>{real['as_of']}\g<3>{pct(bill['value'])}%\g<4>{bill['as_of']}",
            "purchasing-power US row",
            count=1,
        )
    return text


def sync_global(global_rates: dict, rows: dict) -> dict:
    thirteen = rows["13-Week"]
    us = global_rates["regions"]["US"]
    inflation = (us.get("inflation") or {}).get("value")
    us.setdefault("bill", {})
    us["bill"]["value"] = float(thirteen["coupon_equivalent_yield_pct"])
    us["bill"]["as_of"] = thirteen["as_of"]
    us["bill"]["note"] = "13-week Treasury bill coupon-equivalent yield from data/rates.json."
    if inflation is not None:
        real = round(float(thirteen["coupon_equivalent_yield_pct"]) - float(inflation), 2)
        us.setdefault("real", {})
        us["real"]["value"] = real
        us["real"]["as_of"] = thirteen["as_of"]
        us["real"]["note"] = (
            f"Nominal as of {thirteen['as_of']} minus inflation as of {us['inflation'].get('as_of')}. "
            "The two dates may differ."
        )
    return global_rates


def patch_global_html(name: str, rows: dict, global_rates: dict) -> None:
    path = ROOT / name
    text = path.read_text(encoding="utf-8")
    us = global_rates["regions"]["US"]
    bill_pct = pct(us["bill"]["value"]) + "%"
    bill_as_of = us["bill"]["as_of"]
    real_pct = pct(us["real"]["value"]) + "%"
    real_as_of = us["real"]["as_of"]
    if name == "global/us/index.html":
        text = replace(
            text,
            r"(<td>Short-term sovereign or bill yield</td><td>)[^<]+(</td><td>)[^<]+",
            rf"\g<1>{bill_pct}\g<2>{bill_as_of}",
            "us bill row",
            count=1,
        )
        text = replace(
            text,
            r"(<td>Real yield \(nominal short rate minus inflation\)</td><td>)[^<]+(</td><td>)[^<]+",
            rf"\g<1>{real_pct}\g<2>{real_as_of}",
            "us real row",
            count=1,
        )
    else:
        text = replace(
            text,
            r'("bill": \{"value": )[-0-9.]+(, "as_of": ")[^"]+',
            rf"\g<1>{us['bill']['value']}\g<2>{bill_as_of}",
            "global embed bill",
            count=1,
        )
        text = replace(
            text,
            r'("real": \{"value": )[-0-9.]+(, "as_of": ")[^"]+',
            rf"\g<1>{us['real']['value']}\g<2>{real_as_of}",
            "global embed real",
            count=1,
        )
        note = us["real"]["note"].replace("\\", "\\\\")
        text = replace(
            text,
            r'Nominal as of \d{4}-\d{2}-\d{2} minus inflation as of [^.]+\.',
            note.split(".")[0] + ".",
            "global embed note",
            count=1,
        )
        text = replace(
            text,
            r'(<td><a href="/global/us/">United States</a></td><td>USD</td><td>[^<]+</td><td>[^<]+</td><td><a href="[^"]+"[^>]*>[^<]+</a></td><td>)[^<]+(</td><td>)[^<]+',
            rf"\g<1>{bill_pct}\g<2>{bill_as_of}",
            "global table bill",
            count=1,
        )
        text = replace(
            text,
            r'(<td>3\.7%</td><td>2026-11</td><td><a href="https://api\.bls\.gov[^"]+"[^>]*>[^<]+</a></td><td>)[^<]+(</td><td>)[^<]+',
            rf"\g<1>{real_pct}\g<2>{real_as_of}",
            "global table real",
            count=1,
        )
    path.write_text(text, encoding="utf-8")


def sync_pulse(rows: dict, today: str) -> None:
    row = rows["52-Week"]
    value = pct(row["coupon_equivalent_yield_pct"]) + "%"
    as_of = row["as_of"]
    w13 = pct(rows["13-Week"]["coupon_equivalent_yield_pct"])
    w26 = pct(rows["26-Week"]["coupon_equivalent_yield_pct"])
    why = (
        "That coupon-equivalent yield is the highest verified Treasury bill row on this site's rates file for "
        f"{as_of}. The 13-week yield that day is {w13}%, and the 26-week yield is {w26}%."
    )
    pulse = load(PULSE)
    metric = next(item for item in pulse["metrics"] if item["id"] == "tbill-52w")
    changed = metric.get("value") != value or metric.get("as_of") != as_of
    metric["value"] = value
    metric["as_of"] = as_of
    item = next(entry for entry in pulse["items"] if str(entry.get("title", "")).startswith("52-week bill yield"))
    item["date"] = as_of
    item["title"] = f"52-week bill yield is {value}"
    item["why"] = why
    if changed:
        pulse["updated_at"] = today
    save(PULSE, pulse)

    page = (ROOT / "pulse.html").read_text(encoding="utf-8")
    page = replace(page, r"updated \d{4}-\d{2}-\d{2}", f"updated {pulse['updated_at']}", "pulse pill", count=1)
    page = replace(
        page,
        r"(<td>52-week bill coupon-equivalent yield</td><td>)[^<]+(</td><td>)\d{4}-\d{2}-\d{2}",
        rf"\g<1>{value}\g<2>{as_of}",
        "pulse metric",
        count=1,
    )
    page = replace(
        page,
        r"<p class=\"small muted\">\d{4}-\d{2}-\d{2} · Rates</p>\s*<h3>52-week bill yield is [^<]+</h3>\s*<p>[^<]*</p>",
        f'<p class="small muted">{as_of} · Rates</p>\n    <h3>52-week bill yield is {value}</h3>\n    <p>{why}</p>',
        "pulse feed",
        count=1,
    )
    (ROOT / "pulse.html").write_text(page, encoding="utf-8")

    home = (ROOT / "index.html").read_text(encoding="utf-8")
    home = replace(
        home,
        r"52-week bill \d+\.\d+% as of \d{4}-\d{2}-\d{2}",
        f"52-week bill {value} as of {as_of}",
        "homepage strip",
        count=1,
    )
    (ROOT / "index.html").write_text(home, encoding="utf-8")


def sync_mentions(rows: dict) -> None:
    row = rows["52-Week"]
    rate = pct(row["coupon_equivalent_yield_pct"])
    as_of = row["as_of"]
    w4 = pct(rows["4-Week"]["coupon_equivalent_yield_pct"])
    w13 = pct(rows["13-Week"]["coupon_equivalent_yield_pct"])
    drag = int(round(10000 * float(rate) / 100))
    gap = drag - 7

    gloss = (ROOT / "glossary.html").read_text(encoding="utf-8")
    gloss = replace(
        gloss,
        r"coupon-equivalent yields as of \d{4}-\d{2}-\d{2}",
        f"coupon-equivalent yields as of {as_of}",
        "glossary ladder",
    )
    gloss = replace(
        gloss,
        r"52-week bill’s \d+\.\d+% \(as of \d{4}-\d{2}-\d{2}\) is \$[\d,]+. At the FDIC national checking rate of 0\.07% it is \$7\. The gap is \$[\d,]+",
        f"52-week bill’s {rate}% (as of {as_of}) is ${drag}. At the FDIC national checking rate of 0.07% it is $7. The gap is ${gap}",
        "glossary drag",
    )
    gloss = replace(
        gloss,
        r"On \d{4}-\d{2}-\d{2} the 52-week figure was \d+\.\d+%, the 13-week figure was \d+\.\d+%, and the 4-week figure was \d+\.\d+%",
        f"On {as_of} the 52-week figure was {rate}%, the 13-week figure was {w13}%, and the 4-week figure was {w4}%",
        "glossary t-bill",
    )
    (ROOT / "glossary.html").write_text(gloss, encoding="utf-8")

    physical = (ROOT / "physical-cash.html").read_text(encoding="utf-8")
    physical = replace(
        physical,
        r"52-week coupon-equivalent yield \d+\.\d+% as of \d{4}-\d{2}-\d{2}",
        f"52-week coupon-equivalent yield {rate}% as of {as_of}",
        "physical cash",
    )
    (ROOT / "physical-cash.html").write_text(physical, encoding="utf-8")

    card = (ROOT / "embed-card.html").read_text(encoding="utf-8")
    card = replace(card, r'id="badge-rate">[\d.]+%', f'id="badge-rate">{rate}%', "embed rate", count=1)
    card = replace(
        card,
        r"52-Week coupon-equivalent yield, as of \d{4}-\d{2}-\d{2}",
        f"52-Week coupon-equivalent yield, as of {as_of}",
        "embed name",
    )
    gap_pts = round((float(rate) - 3.7) * 100) / 100
    card = replace(
        card,
        r"Real line: [\d.]+ percentage points\. Simple subtraction: [\d.]+ minus 3\.7",
        f"Real line: {gap_pts} percentage points. Simple subtraction: {rate} minus 3.7",
        "embed real",
    )
    (ROOT / "embed-card.html").write_text(card, encoding="utf-8")

    score_raw = subprocess.check_output(
        ["node", "-e",
         "const {grade,dollars,pct}=require('./js/cash-score.js');"
         f"const bench={rate};"
         "const r=grade({buckets:[{amount:2000,apy:0.07},{amount:8000,apy:0.39},{amount:5000,apy:bench},{amount:400,apy:0}],"
         "benchmark:bench,cpi:3.7,expenses:2500,physical:400,liquid:10000});"
         "process.stdout.write(JSON.stringify({letter:r.letter,score:r.score.toFixed(1),weighted:pct(r.weighted),real:pct(r.real),gap1:dollars(r.gap1),gap5:dollars(r.gap5)}));"],
        cwd=ROOT,
        text=True,
    )
    score = json.loads(score_raw)
    page = (ROOT / "cash-score.html").read_text(encoding="utf-8")
    page = replace(page, r"var bench = [\d.]+", f"var bench = {rate}", "cash-score bench", count=1)
    page = replace(
        page,
        r'(id="cs-bill-apy"[^>]*value=")[\d.]+',
        rf'\g<1>{rate}',
        "cash-score input",
        count=1,
    )
    page = replace(
        page,
        r"52-week T-bill yield on this site \(\d+\.\d+% as of \d{4}-\d{2}-\d{2}\)",
        f"52-week T-bill yield on this site ({rate}% as of {as_of})",
        "cash-score intro",
    )
    page = replace(
        page,
        r"treat \d+\.\d+% as a product you hold",
        f"treat {rate}% as a product you hold",
        "cash-score next step",
    )
    page = replace(
        page,
        r"Cash Score: [A-F][+-]?",
        f"Cash Score: {score['letter']}",
        "cash-score letter",
        count=1,
    )
    page = replace(
        page,
        r'id="cs-summary">[^<]+',
        f'id="cs-summary">{score["score"]} out of 100. Weighted yield {score["weighted"]}. Real yield after the 3.7% CPI-U figure: {score["real"]}.',
        "cash-score summary",
        count=1,
    )
    page = replace(
        page,
        r'id="cs-gap">[^<]+',
        'id="cs-gap">Annual dollars left on the table versus '
        f'{rate}%, compounded annually before tax: {score["gap1"]} for 1 year and {score["gap5"]} for 5 years.',
        "cash-score gap",
        count=1,
    )
    page = replace(
        page,
        r"weighted%20APY%20of%20[\d.]+%25",
        "weighted%20APY%20of%20" + score["weighted"].replace("%", "%25"),
        "cash-score share",
        count=1,
    )
    (ROOT / "cash-score.html").write_text(page, encoding="utf-8")


def main() -> None:
    rates = load(RATES)
    rows = bills(rates)
    today = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    ladder = ROOT / "ladder.html"
    ladder.write_text(sync_ladder(ladder.read_text(encoding="utf-8"), rows), encoding="utf-8")
    global_rates = sync_global(load(GLOBAL), rows)
    save(GLOBAL, global_rates)
    page = ROOT / "purchasing-power.html"
    page.write_text(sync_purchasing_power(page.read_text(encoding="utf-8"), rows, global_rates), encoding="utf-8")
    patch_global_html("global/index.html", rows, global_rates)
    patch_global_html("global/us/index.html", rows, global_rates)
    sync_pulse(rows, today)
    sync_mentions(rows)
    top = rows["52-Week"]
    print(f"synced bill pages to {top['term']} {pct(top['coupon_equivalent_yield_pct'])}% as of {top['as_of']}")


if __name__ == "__main__":
    main()
