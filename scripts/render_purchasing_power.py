#!/usr/bin/env python3
"""Write purchasing-power.html from data/cpi-us.json, data/rates.json, and data/global-rates.json."""
import html
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDR = "bc1qffs3txq2str34pdjg82xggq3u6sv0mlukax9yh"
TITLE = "Cash purchasing power · cashscoreboard.com"
DESCRIPTION = "What past dollars buy at the latest BLS CPI-U index, and whether today's top T-bill yield beats that inflation."

EXPLAINER = """
<p>CPI-U is the Consumer Price Index for All Urban Consumers, all items, U.S. city average, not seasonally adjusted. The Bureau of Labor Statistics series ID is CUUR0000SA0. BLS publishes a monthly index and an annual average. In the public API the annual average is period M13. This page stores those published index levels in data/cpi-us.json and uses no other price history. A year the API does not return is left out. An unfinished year does not get an annual average invented from the months that have arrived.</p>
<p>Purchasing power on this page is a ratio of two of those indexes. Pick a start year. Take the dollar amount you enter. Multiply it by that year's annual-average index divided by the latest monthly index. The result is what those old dollars buy at the latest index. The other direction, latest index divided by the start-year index, times the same amount, is what you would need at the latest index to buy the same basket the original dollars bought then. Cumulative inflation is the latest index divided by the start index, minus one. Both index levels are printed next to the result so the division can be checked. This is not a story about what a bank paid in that year. Deposit rates and bill yields from past decades are not in this file, so they are not shown.</p>
<p>Nominal yield is the rate before inflation. Real yield is what remains after a price change. Subtracting the two percents is a shortcut. The dollar lines here do a specific pair of steps, and they say so. Nominal dollars earned are simple interest: the amount times the published percent, divided by 100, rounded to the cent. That is the same simple-interest rule as the other calculators on this site. It is not monthly compounding and it is not a bank APY. The inflation step then reprices the ending pile of dollars with the latest CPI-U index and the index from the same month a year earlier. Real purchasing power change is that buying power minus the amount you started with. Inflation drag is the ending dollar balance minus that buying power. For cash at zero, nominal earnings are zero, and the drag is the entire loss of buying power on the original amount.</p>
<p>Zero interest is still a real outcome. A checking balance or cash kept at home can show the same dollar count a year later. The statement does not print a loss. The index moved. The same dollars cover less of the CPI basket. That is the shrinkage. It is quiet because nothing in the account went down in nominal dollars. The calculator's first column is that case, labeled as zero, not as a guess about a particular bank's checking rate. If your account pays something, it is not this column.</p>
<p>The second column uses the highest coupon-equivalent yield among the Treasury bill rows in the rates file, with that row's as-of date and source link. A coupon-equivalent yield is the Treasury's way of stating a discounted bill so it can be compared with other annual rates. It is not a savings APY, and it is not a promise that next week's auction will match it. Beating inflation, in this panel, means the real purchasing power change is above zero. A yield can be positive and still lose purchasing power when it is below the CPI change. The comparison is before tax. Treasury interest is taxed by the federal government. This page does not compute a bracket, a state, or a withholding. An after-tax figure would be a different number.</p>
<p>A high-yield savings APY and a money market fund's 7-day yield are different contracts. An APY describes a deposit. A 7-day yield annualizes recent fund income and can change the next time the fund publishes. Neither is dropped into this one-year CPI math, because treating a 7-day yield as a locked annual rate would invent a year the fund did not promise. Those figures stay on the <a href="/hysa.html">savings</a> page and the <a href="/money-market-funds.html">money market fund</a> page, each with its own date. The <a href="/t-bills.html">T-bill</a> page has every bill term, not only the top one. The <a href="/calculator.html">idle-cash calculator</a> can apply simple interest to a rate you have read on an issuer's page. The <a href="/global/">global scoreboard</a> lines up other currencies, and it leaves a cell at n/a when a feed did not parse.</p>
<p>The global table on this page is that same real-yield file, not a new estimate. Real yield there is the stored short yield minus the stored inflation rate, and only when both were fetched. A blank is n/a. It is not zero, and it is not the policy rate minus inflation. Positive means the stored real yield is above zero. Negative means the stored inflation rate is higher than the stored short yield. The yield date and the inflation date can differ. The file records both.</p>
<p>Nothing here is a forecast. The latest index is the latest month BLS has published. The bill yield is the yield on the as-of date in the rates file. The next month's index is not estimated, and a missing official series is not filled. Confirm the BLS series page and the Treasury page before you move money. This is not investment, tax, or legal advice.</p>
"""

FAQS = [
    (
        "Which CPI number is used for a past year?",
        "The BLS annual average, period M13, for series CUUR0000SA0. The current side of the ratio is the latest monthly index in the file, not an annual average for a year that is still in progress.",
    ),
    (
        "Why is a savings APY not in the real-yield panel?",
        "A savings APY is a deposit rate and can change. This panel uses zero and the top verified Treasury bill coupon-equivalent yield so each input is one sourced percent with a date.",
    ),
    (
        "Does a positive real result mean the cash beat inflation after tax?",
        "No. The result is before tax. It is simple interest, not a compounded APY, and it uses the CPI index change over the latest twelve months rather than a prediction.",
    ),
    (
        "What happens when a year has no annual average?",
        "That year is omitted. The calculator does not estimate an index, and it does not average a partial year and label it M13.",
    ),
]


def esc(value):
    return html.escape(str(value), quote=True)


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as handle:
        return json.load(handle)


def top_bill(rates):
    rows = [r for r in rates.get("tbills_daily") or [] if r.get("coupon_equivalent_yield_pct") is not None]
    if not rows:
        return None
    row = max(rows, key=lambda r: float(r["coupon_equivalent_yield_pct"]))
    rate = row["coupon_equivalent_yield_pct"]
    text = "{0:.4f}".format(float(rate)).rstrip("0").rstrip(".")
    return {
        "term": row.get("term"),
        "rate": text,
        "as_of": row.get("as_of"),
        "source_name": row.get("source_name"),
        "source_url": row.get("source_url"),
    }


def fmt_pct(value):
    if value is None:
        return "n/a"
    text = "{0:.4f}".format(float(value)).rstrip("0").rstrip(".")
    return text + "%"


def sign_word(value):
    if value is None:
        return "n/a"
    if value > 0:
        return "positive"
    if value < 0:
        return "negative"
    return "zero"


def global_rows(payload):
    order = ("US", "UK", "EA", "CA", "AU", "JP")
    lines = []
    for key in order:
        row = payload["regions"][key]
        real = row.get("real") or {}
        bill = row.get("bill") or {}
        inf = row.get("inflation") or {}
        value = real.get("value")
        source = "n/a"
        if real.get("source_url") and value is not None:
            source = '<a href="{0}" rel="noopener noreferrer" target="_blank">{1}</a>'.format(
                esc(real["source_url"]), esc(real.get("source_name") or "source")
            )
        lines.append(
            "<tr><td>{name}</td><td>{sign}</td><td>{real}</td><td>{asof}</td><td>{bill}</td><td>{bill_asof}</td><td>{inf}</td><td>{inf_asof}</td><td>{source}</td></tr>".format(
                name=esc(row["name"]),
                sign=sign_word(value),
                real=fmt_pct(value),
                asof=esc(real.get("as_of") or "n/a") if value is not None else "n/a",
                bill=fmt_pct(bill.get("value")),
                bill_asof=esc(bill.get("as_of") or "n/a") if bill.get("value") is not None else "n/a",
                inf=fmt_pct(inf.get("value")),
                inf_asof=esc(inf.get("as_of") or "n/a") if inf.get("value") is not None else "n/a",
                source=source,
            )
        )
    return "\n".join(lines)


def figures(payload):
    path = os.path.join(ROOT, "data", "pp-payload.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
    out = subprocess.check_output(
        ["node", os.path.join(ROOT, "js", "purchasing-power.js"), path],
        cwd=ROOT,
        text=True,
    )
    os.remove(path)
    return json.loads(out)


def page(cpi, bill, global_rates, calc):
    start = calc["start"]
    fig = calc["figures"]
    latest = cpi["latest_monthly"]
    prior = cpi["prior_monthly"]
    options = []
    for row in cpi["annual"]:
        selected = " selected" if row["year"] == start else ""
        options.append('<option value="{0}"{1}>{0}</option>'.format(esc(row["year"]), selected))
    milestones = []
    for row in calc["rows"]:
        milestones.append(
            "<tr><td>{year}</td><td>{index}</td><td>{power}</td><td>{needed}</td><td>{cumul}</td></tr>".format(
                year=esc(row["year"]),
                index=esc(row["index"]),
                power=esc(row["power"]),
                needed=esc(row["needed"]),
                cumul=esc(row["cumul"]),
            )
        )
    if bill:
        bill_label = "{term} Treasury bill, {rate}% coupon-equivalent yield, as of {as_of}".format(
            term=esc(bill["term"]), rate=esc(bill["rate"]), as_of=esc(bill["as_of"])
        )
        bill_source = '<a href="{0}" rel="noopener noreferrer" target="_blank">{1}</a>'.format(
            esc(bill["source_url"]), esc(bill["source_name"])
        )
    else:
        bill_label = "n/a"
        bill_source = "n/a"
    embed = {
        "annual": cpi["annual"],
        "latest_monthly": latest,
        "prior_monthly": prior,
        "tbill": None if not bill else {"rate": bill["rate"], "term": bill["term"], "as_of": bill["as_of"]},
    }
    faq_entities = [
        {
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        }
        for q, a in FAQS
    ]
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Idle cash scoreboard", "item": "https://cashscoreboard.com/"},
                    {"@type": "ListItem", "position": 2, "name": "Cash purchasing power", "item": "https://cashscoreboard.com/purchasing-power.html"},
                ],
            },
            {"@type": "FAQPage", "mainEntity": faq_entities},
        ],
    }
    faq_html = []
    for q, a in FAQS:
        faq_html.append("<h3>{0}</h3><p>{1}</p>".format(esc(q), esc(a)))
    yoy_note = "n/a"
    if prior:
        yoy_note = (
            "The latest CPI-U index is {latest} ({latest_label}). "
            "{prior_label} was {prior}. The index ratio is {yoy}. "
            "Rounded to one decimal, that is the {rounded}% figure on the global scoreboard, from the same two indexes."
        ).format(
            latest=esc(latest["index"]),
            latest_label=esc(latest["label"]),
            prior_label=esc(prior["label"]),
            prior=esc(prior["index"]),
            yoy=esc(fig["yoy"]),
            rounded=esc(global_rates["regions"]["US"]["inflation"].get("value")),
        )
    words = len(EXPLAINER.split())
    if words < 500:
        raise SystemExit("explainer is {0} words".format(words))
    if not (70 <= len(DESCRIPTION) < 155 and 20 <= len(TITLE) < 60):
        raise SystemExit("title {0} description {1}".format(len(TITLE), len(DESCRIPTION)))
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<base href="/"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{title}</title>
<meta name="description" content="{description}"/>
<link rel="canonical" href="https://cashscoreboard.com/purchasing-power.html"/>
<link rel="alternate" hreflang="en" href="https://cashscoreboard.com/purchasing-power.html"/>
<link rel="alternate" hreflang="x-default" href="https://cashscoreboard.com/purchasing-power.html"/>
<meta property="og:title" content="{title}"/>
<meta property="og:description" content="{description}"/>
<meta property="og:type" content="website"/>
<meta property="og:url" content="https://cashscoreboard.com/purchasing-power.html"/>
<meta property="og:image" content="https://cashscoreboard.com/og/purchasing-power.png"/>
<meta property="og:image:width" content="1200"/>
<meta property="og:image:height" content="630"/>
<meta property="og:image:alt" content="Cash purchasing power"/>
<meta name="twitter:card" content="summary_large_image"/>
<meta name="twitter:title" content="{title}"/>
<meta name="twitter:description" content="{description}"/>
<meta name="twitter:image" content="https://cashscoreboard.com/og/purchasing-power.png"/>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
<link rel="stylesheet" href="css/site.css"/>
<link rel="icon" href="favicon.svg" type="image/svg+xml"/>
<link rel="icon" href="favicon.ico" sizes="any"/>
<link rel="apple-touch-icon" href="/apple-touch-icon.png"/>
<link rel="manifest" href="/manifest.webmanifest"/>
<script type="application/ld+json">
{graph}
</script>
</head>
<body>
<div class="btc-tip" role="note"><span class="btc-tip-label">Tip in Bitcoin:</span> <a class="btc-tip-addr" href="bitcoin:{addr}"><code>{addr}</code></a> <button type="button" class="btc-tip-copy" data-btc="{addr}">Copy</button></div>
<header><div class="wrap nav">
  <a class="brand" href="/">cashscoreboard<span>.com</span></a>
  <nav class="links">
    <a href="/">Scoreboard</a>
    <a href="/global/">Global</a>
    <a href="purchasing-power.html">Purchasing power</a>
    <a href="calculator.html">Calculator</a>
    <a href="brokerage-sweeps.html">Sweeps</a>
    <a href="money-market-funds.html">MMFs</a>
    <a href="hysa.html">HYSA</a>
    <a href="t-bills.html">T-Bills</a>
    <a href="cashless.html">Cashless</a>
    <a href="cash-laws.html">Cash laws</a>
    <a href="paper-cash.html">Paper Cash</a>
    <a href="methodology.html">Methodology</a>
    <a href="newsletter.html">Newsletter</a>
    <a href="disclosures.html">Disclosures</a>
  </nav>
</div></header>
<main class="wrap">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Idle cash scoreboard</a><span aria-hidden="true">/</span><span aria-current="page">Cash purchasing power</span></nav>
<section class="hero">
  <div class="pill">BLS CPI-U</div>
  <h1>Cash purchasing power</h1>
  <p>Two views of the same dollars. One uses official CPI-U indexes to show what a past amount buys at the latest index. The other asks whether cash at zero, or the top verified T-bill, beat the latest twelve-month index change. No estimated history.</p>
</section>
<section class="card">
  <h2>Cash Purchasing Power Calculator</h2>
  <div class="pp-controls">
    <label for="pp-amount">Dollar amount<input id="pp-amount" type="number" min="0" step="1" value="10000" inputmode="decimal"/></label>
    <label for="pp-year">Start year (BLS annual average)<select id="pp-year">{options}</select></label>
  </div>
  <div class="pp-grid">
    <section aria-labelledby="pp-a-title">
      <h2 id="pp-a-title">What did idle cash lose?</h2>
      <p class="small muted">Purchasing power uses the start year's M13 annual average and the latest monthly index. Cumulative inflation is the latest index divided by that annual average, minus one.</p>
      <p id="pp-power" class="pp-out">{power}</p>
      <p id="pp-cumul" class="pp-out">{cumul}</p>
      <p id="pp-needed" class="pp-out">{needed}</p>
      <p class="small">Source: <a href="{source}" rel="noopener noreferrer" target="_blank">BLS CPI-U {series}</a>. Latest index {latest_index} as of {latest_asof}.</p>
    </section>
    <section aria-labelledby="pp-b-title">
      <h2 id="pp-b-title">Is your cash beating inflation right now?</h2>
      <p class="small muted">{yoy} Nominal dollars are simple interest for one year. Inflation drag reprices that ending balance with the two monthly indexes. Before tax. Not a forecast.</p>
      <h3>Cash at 0%</h3>
      <p class="pp-out">Nominal dollars earned: <span id="pp-zero-nominal">{zero_nominal}</span></p>
      <p class="pp-out">Inflation drag: <span id="pp-zero-drag">{zero_drag}</span></p>
      <p class="pp-out">Real purchasing power change: <span id="pp-zero-real">{zero_real}</span></p>
      <h3>{bill_label}</h3>
      <p class="small">Source: {bill_source}</p>
      <p class="pp-out">Nominal dollars earned: <span id="pp-bill-nominal">{bill_nominal}</span></p>
      <p class="pp-out">Inflation drag: <span id="pp-bill-drag">{bill_drag}</span></p>
      <p class="pp-out">Real purchasing power change: <span id="pp-bill-real">{bill_real}</span></p>
    </section>
  </div>
</section>
<section class="card signup-card" style="margin-top:1rem">
  <div class="cashpark-ml-embed" id="cashpark-weekly-signup">
    <h2>cashscoreboard.com Weekly</h2>
    <p class="lede">Idle-cash rate notes. Verified sources only. One email field.</p>
    <form id="cashpark-ml-form" action="https://assets.mailerlite.com/jsonp/2706336/forms/202991480307975789/subscribe" method="get" novalidate>
      <input type="hidden" name="ml-submit" value="1"/>
      <input type="hidden" name="anticsrf" value="true"/>
      <input type="email" name="fields[email]" required placeholder="you@example.com" aria-label="Email address" autocomplete="email"/>
      <button type="submit">Subscribe</button>
    </form>
    <p class="privacy">Privacy: the address is used only for these notes. It is not sold. Unsubscribe from any email. Not investment advice.</p>
    <p class="msg" id="cashpark-ml-msg" hidden></p>
  </div>
</section>
<section class="card" style="margin-top:1rem">
  <h2>Global real cash yields</h2>
  <p class="small muted">Copied from the global rates file. Real yield is the short yield minus inflation, and only when both were fetched. n/a is not zero.</p>
  <div style="overflow:auto"><table>
    <thead><tr><th>Region</th><th>Real yield sign</th><th>Real yield</th><th>As of</th><th>Short yield</th><th>Short as of</th><th>Inflation</th><th>Inflation as of</th><th>Source</th></tr></thead>
    <tbody>
{global_rows}
    </tbody>
  </table></div>
</section>
<section class="card" style="margin-top:1rem">
  <h2>Historical milestones for $10,000</h2>
  <p class="small muted">Each index is the BLS M13 annual average. Buying power and dollars needed use the latest monthly index, {latest_label} ({latest_index}).</p>
  <div style="overflow:auto"><table>
    <thead><tr><th>Year</th><th>CPI-U annual average</th><th>Buying power of $10,000</th><th>Dollars needed now</th><th>Cumulative CPI change</th></tr></thead>
    <tbody>
{milestones}
    </tbody>
  </table></div>
</section>
<section class="card" id="pp-explainer" style="margin-top:1rem">
  <h2>How the index math works</h2>
  {explainer}
</section>
<section class="card" id="faq" style="margin-top:1rem">
  <h2>Questions</h2>
  {faqs}
</section>
<section class="card related-scoreboards" style="margin-top:1rem">
  <h2>Related Scoreboards &amp; Guides</h2>
  <ul class="clean">
    <li><a href="/">U.S. cash scoreboard</a></li>
    <li><a href="/t-bills.html">Treasury bill yields</a></li>
    <li><a href="/hysa.html">High-yield savings</a></li>
    <li><a href="/calculator.html">Idle-cash calculator</a></li>
    <li><a href="/global/">Global cash yield scoreboard</a></li>
  </ul>
</section>
<script type="application/json" id="pp-data">{embed}</script>
</main>
<footer class="wrap">
  <p><strong>Not investment, tax, or legal advice.</strong> Rates and indexes change. Confirm the linked BLS and Treasury pages before acting.</p>
  <p class="footer-links" data-footer="all-pages"><a href="/all-pages.html">All pages</a></p>
</footer>
<script src="js/purchasing-power.js"></script>
<script src="js/site.js"></script>
</body>
</html>
""".format(
        title=esc(TITLE),
        description=esc(DESCRIPTION),
        graph=json.dumps(graph, indent=2),
        addr=ADDR,
        options="\n".join(options),
        power=esc(fig["power"]),
        cumul=esc(fig["cumul"]),
        needed=esc(fig["needed"]),
        source=esc(cpi["source_url"]),
        series=esc(cpi["series_id"]),
        latest_index=esc(latest["index"]),
        latest_asof=esc(latest["as_of"]),
        latest_label=esc(latest["label"]),
        yoy=yoy_note,
        zero_nominal=esc(fig["zeroNominal"]),
        zero_drag=esc(fig["zeroDrag"]),
        zero_real=esc(fig["zeroReal"]),
        bill_label=bill_label,
        bill_source=bill_source,
        bill_nominal=esc(fig["billNominal"]),
        bill_drag=esc(fig["billDrag"]),
        bill_real=esc(fig["billReal"]),
        global_rows=global_rows(global_rates),
        milestones="\n".join(milestones),
        explainer=EXPLAINER,
        faqs="\n".join(faq_html),
        embed=json.dumps(embed).replace("<", "\\u003c"),
    )


def write_og():
    from PIL import Image, ImageDraw, ImageFont
    font_path = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf"
    if not os.path.exists(font_path):
        font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font = ImageFont.truetype(font_path, 54)
    small = ImageFont.truetype(font_path, 28)
    img = Image.new("RGB", (1200, 630), "#06060b")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 18, 630], fill="#fcee0a")
    draw.rectangle([0, 560, 1200, 630], fill="#12121e")
    draw.text((70, 180), "Cash purchasing", fill="#f4f7fb", font=font)
    draw.text((70, 250), "power", fill="#fcee0a", font=font)
    draw.text((70, 360), "BLS CPI-U  ·  real cash yield", fill="#00f0ff", font=small)
    draw.text((70, 575), "cashscoreboard.com", fill="#fcee0a", font=small)
    os.makedirs(os.path.join(ROOT, "og"), exist_ok=True)
    img.save(os.path.join(ROOT, "og", "purchasing-power.png"), format="PNG")


def wire_links():
    nav_old = '<a href="/global/">Global</a>'
    nav_new = '<a href="/global/">Global</a>\n    <a href="purchasing-power.html">Purchasing power</a>'
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules", "scripts", "tests", "css", "js", "api", "data", "img", "og"} and not d.startswith(".")]
        for name in filenames:
            if not name.endswith(".html"):
                continue
            path = os.path.join(dirpath, name)
            text = open(path, encoding="utf-8").read()
            if nav_old in text and "purchasing-power.html" not in text:
                text = text.replace(nav_old, nav_new, 1)
                open(path, "w", encoding="utf-8").write(text)
    inserts = {
        os.path.join(ROOT, "calculator.html"): (
            '<ul class="clean">\n    <li><a href="/can-you-still-pay-cash-in-2030.html">',
            '<ul class="clean">\n    <li><a href="/purchasing-power.html">Cash purchasing power</a></li>\n    <li><a href="/can-you-still-pay-cash-in-2030.html">',
        ),
        os.path.join(ROOT, "t-bills.html"): (
            '<ul class="clean">\n    <li><a href="/tbill-coupon-equivalent-yield.html">',
            '<ul class="clean">\n    <li><a href="/purchasing-power.html">Cash purchasing power</a></li>\n    <li><a href="/tbill-coupon-equivalent-yield.html">',
        ),
        os.path.join(ROOT, "hysa.html"): (
            '<ul class="clean">\n    <li><a href="/">Where is idle cash actually earning?</a></li>',
            '<ul class="clean">\n    <li><a href="/purchasing-power.html">Cash purchasing power</a></li>\n    <li><a href="/">Where is idle cash actually earning?</a></li>',
        ),
        os.path.join(ROOT, "paper-cash.html"): (
            '<ul class="clean">\n    <li><a href="/robinhood-gold-interest.html">',
            '<ul class="clean">\n    <li><a href="/purchasing-power.html">Cash purchasing power</a></li>\n    <li><a href="/robinhood-gold-interest.html">',
        ),
        os.path.join(ROOT, "global", "index.html"): (
            '<ul class="clean">\n    <li><a href="/global/jp/">',
            '<ul class="clean">\n    <li><a href="/purchasing-power.html">Cash purchasing power</a></li>\n    <li><a href="/global/jp/">',
        ),
    }
    for path, (old, new) in inserts.items():
        text = open(path, encoding="utf-8").read()
        if "/purchasing-power.html" not in text.split("Related Scoreboards")[-1] and old in text:
            open(path, "w", encoding="utf-8").write(text.replace(old, new, 1))
    home = os.path.join(ROOT, "index.html")
    text = open(home, encoding="utf-8").read()
    card = '<a class="card" href="calculator.html"><h3>Idle-cash calculator</h3>'
    extra = '<a class="card" href="purchasing-power.html"><h3>Cash purchasing power</h3><p class="muted small">BLS CPI-U index math for a past dollar amount, and whether the top T-bill beats the latest inflation print.</p></a>\n  ' + card
    if 'href="purchasing-power.html"' not in text and card in text:
        text = text.replace(card, extra, 1)
    guide = '<li><a href="etrade-cash-sweep-rate.html">'
    if "purchasing-power.html" not in text.split("<h2>Guides</h2>")[-1]:
        text = text.replace(guide, '<li><a href="purchasing-power.html">Cash purchasing power</a></li>\n    ' + guide, 1)
    open(home, "w", encoding="utf-8").write(text)
    global_path = os.path.join(ROOT, "global", "index.html")
    text = open(global_path, encoding="utf-8").read()
    needle = 'Dollar product rates stay on the <a href="/">U.S. scoreboard</a>.</p>'
    addition = needle + '\n<p>The <a href="/purchasing-power.html">cash purchasing power</a> page uses the U.S. CPI-U index from this same BLS series to show what a past dollar amount buys now, and whether the top T-bill yield beats the latest inflation print.</p>'
    if "purchasing-power.html" not in text.split("Dollar product rates")[0] and needle in text and text.count("purchasing-power.html") < 2:
        # The related list may already contain the link. Add the sentence once.
        if "uses the U.S. CPI-U index" not in text:
            text = text.replace(needle, addition, 1)
            open(global_path, "w", encoding="utf-8").write(text)
    pages = os.path.join(ROOT, "all-pages.html")
    text = open(pages, encoding="utf-8").read()
    item = '<li><a href="/purchasing-power.html">Cash purchasing power</a></li>\n'
    anchor = '<li><a href="/calculator.html">Idle cash calculator</a></li>'
    if item.strip() not in text and anchor in text:
        text = text.replace(anchor, item + anchor, 1)
        open(pages, "w", encoding="utf-8").write(text)


def main():
    cpi = load("cpi-us.json")
    rates = load("rates.json")
    global_rates = load("global-rates.json")
    bill = top_bill(rates)
    milestones = ["1970", "1980", "1990", "2000", "2010", "2020"]
    latest_year = cpi["annual"][-1]["year"]
    if latest_year not in milestones:
        milestones.append(latest_year)
    payload = {
        "annual": cpi["annual"],
        "latest_monthly": cpi["latest_monthly"],
        "prior_monthly": cpi["prior_monthly"],
        "tbill": None if not bill else {"rate": bill["rate"]},
        "milestones": milestones,
    }
    calc = figures(payload)
    text = page(cpi, bill, global_rates, calc)
    dest = os.path.join(ROOT, "purchasing-power.html")
    with open(dest, "w", encoding="utf-8") as handle:
        handle.write(text)
    write_og()
    wire_links()
    print("wrote", dest)


if __name__ == "__main__":
    main()
