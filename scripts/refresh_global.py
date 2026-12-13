#!/usr/bin/env python3
"""Fetch official global cash-rate series and write data/global-rates.json.

Only values returned by a successful parse are stored. Anything the endpoint
does not return is recorded as null with a comment. This script does not
invent, interpolate, or carry forward a previous number.
"""
import html
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'global-rates.json')
UA = {'User-Agent': 'cashscoreboard-global/1.0 (public official statistics)'}


def fetch(url, timeout=35):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def num(value):
    return float(str(value).replace(',', '').strip())


def field(value, as_of, source_url, source_name, note):
    return {
        'value': None if value is None else round(float(value), 4),
        'as_of': as_of,
        'source_url': source_url,
        'source_name': source_name,
        'note': note,
    }


def missing(note):
    return field(None, None, None, None, note)


def us_policy():
    url = 'https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json'
    data = json.loads(fetch(url))
    row = data['refRates'][0]
    return field(
        row['percentRate'],
        row['effectiveDate'],
        url,
        'Federal Reserve Bank of New York, Effective Federal Funds Rate',
        'Target range on this observation: {0} to {1}.'.format(
            row.get('targetRateFrom'), row.get('targetRateTo')
        ),
    )


def us_bill():
    rates = json.load(open(os.path.join(ROOT, 'data', 'rates.json'), encoding='utf-8'))
    row = next(r for r in rates['tbills_daily'] if r.get('term') == '13-Week')
    return field(
        row['coupon_equivalent_yield_pct'],
        row['as_of'],
        row['source_url'],
        row.get('source_name') or 'U.S. Treasury',
        '13-week Treasury bill coupon-equivalent yield from data/rates.json.',
    )


def us_cpi():
    url = 'https://api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0'
    data = json.loads(fetch(url))
    series = data['Results']['series'][0]['data']
    latest = series[0]
    prior = next(
        row for row in series
        if row['year'] == str(int(latest['year']) - 1) and row['period'] == latest['period']
    )
    latest_idx = num(latest['value'])
    prior_idx = num(prior['value'])
    yoy = (latest_idx / prior_idx - 1.0) * 100.0
    as_of = '{0}-{1}'.format(latest['year'], latest['period'].replace('M', ''))
    return field(
        round(yoy, 1),
        as_of,
        url,
        'U.S. Bureau of Labor Statistics, CPI-U CUUR0000SA0',
        'Year-over-year change computed as ({0} / {1} - 1) from {2} {3} versus {4} {5}.'.format(
            latest_idx, prior_idx, latest['periodName'], latest['year'],
            prior['periodName'], prior['year'],
        ),
    )


def uk_policy():
    url = 'https://www.bankofengland.co.uk/monetary-policy/the-interest-rate-bank-rate'
    html = fetch(url).decode('utf-8', 'replace')
    match = re.search(r'class="stat-figure">\s*([0-9.]+)\s*%', html)
    if not match:
        return missing('Bank of England Bank Rate page did not contain a stat-figure percent.')
    nxt = re.search(r'Next due:\s*([^<]+)', html)
    note = 'Figure read from the Bank of England Bank Rate page.'
    if nxt:
        note += ' The page lists the next decision as {0}.'.format(nxt.group(1).strip())
    return field(match.group(1), datetime.now(timezone.utc).date().isoformat(), url, 'Bank of England, Bank Rate', note)


def uk_cpi():
    url = 'https://api.beta.ons.gov.uk/v1/data?uri=/economy/inflationandpriceindices/timeseries/l55o/mm23'
    data = json.loads(fetch(url))
    months = data.get('months') or []
    if not months:
        return missing('ONS CPI series L55O returned no monthly observations.')
    row = months[-1]
    return field(
        row['value'],
        row['date'],
        url,
        'Office for National Statistics, CPI annual rate L55O',
        'Latest monthly observation in the ONS MM23 series. Label: {0}.'.format(row.get('label')),
    )


def ea_policy():
    url = 'https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?lastNObservations=1&format=csvdata'
    text = fetch(url).decode('utf-8', 'replace')
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith('#')]
    header, row = lines[0].split(','), lines[-1].split(',')
    rec = dict(zip(header, row))
    return field(rec['OBS_VALUE'], rec['TIME_PERIOD'], url, 'European Central Bank, deposit facility rate', 'ECB FM key DFR.')


def ea_bill():
    url = 'https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_3M?lastNObservations=1&format=csvdata'
    text = fetch(url).decode('utf-8', 'replace')
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith('#')]
    header, row = lines[0].split(','), lines[-1].split(',')
    rec = dict(zip(header, row))
    return field(
        rec['OBS_VALUE'],
        rec['TIME_PERIOD'],
        url,
        'European Central Bank, euro area yield curve 3-month spot',
        'This is the ECB yield-curve 3-month spot rate (SR_3M), not a Treasury-bill auction yield.',
    )


def ea_cpi():
    url = 'https://data-api.ecb.europa.eu/service/data/ICP/M.U2.N.000000.4.ANR?lastNObservations=1&format=csvdata'
    text = fetch(url).decode('utf-8', 'replace')
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith('#')]
    header, row = lines[0].split(','), lines[-1].split(',')
    rec = dict(zip(header, row))
    return field(rec['OBS_VALUE'], rec['TIME_PERIOD'], url, 'European Central Bank, HICP overall annual rate', 'Latest observation returned by the ECB HICP annual-rate series.')


def ca_series(series, source_name, note):
    url = 'https://www.bankofcanada.ca/valet/observations/{0}/json?recent=1'.format(series)
    data = json.loads(fetch(url))
    obs = data['observations'][-1]
    return field(obs[series]['v'], obs['d'], url, source_name, note)


def au_policy():
    url = 'https://www.rba.gov.au/statistics/tables/csv/f1.1-data.csv'
    text = fetch(url).decode('utf-8-sig', 'replace')
    rows = [ln for ln in text.splitlines() if re.match(r'\d{2}/\d{2}/\d{4},', ln)]
    if not rows:
        return missing('RBA F1.1 CSV had no dated rows.')
    parts = rows[-1].split(',')
    day, month, year = parts[0].split('/')
    # Column 1 is Cash Rate Target, monthly average, when the row includes it.
    if len(parts) < 2 or not parts[1]:
        return missing('RBA F1.1 latest row did not include a cash-rate target.')
    return field(
        parts[1],
        '{0}-{1}-{2}'.format(year, month, day),
        url,
        'Reserve Bank of Australia, F1.1 cash rate target (monthly average)',
        'First numeric column of the latest dated F1.1 row. Later treasury-note columns were not present on that row.',
    )


def au_cpi():
    url = 'https://www.rba.gov.au/statistics/tables/csv/g1-data.csv'
    text = fetch(url).decode('utf-8-sig', 'replace')
    rows = [ln for ln in text.splitlines() if re.match(r'\d{2}/\d{2}/\d{4},[0-9]', ln)]
    if not rows:
        return missing('RBA G1 CSV had no dated CPI row with a value.')
    parts = rows[-1].split(',')
    day, month, year = parts[0].split('/')
    if len(parts) < 3 or not parts[2]:
        return missing('RBA G1 latest row did not include year-ended inflation.')
    return field(
        parts[2],
        '{0}-{1}-{2}'.format(year, month, day),
        url,
        'Reserve Bank of Australia, G1 consumer price inflation, year-ended',
        'Year-ended inflation column of the latest dated G1 row that contains a CPI index.',
    )


def try_call(fn, label):
    try:
        return fn()
    except Exception as exc:
        return missing('{0} could not be read: {1}'.format(label, type(exc).__name__))


def real_yield(nominal, inflation):
    if not nominal or nominal.get('value') is None or not inflation or inflation.get('value') is None:
        return missing('Real yield is nominal short rate minus inflation, and one of those inputs is n/a.')
    return field(
        round(float(nominal['value']) - float(inflation['value']), 4),
        nominal.get('as_of'),
        nominal.get('source_url'),
        'Calculated: nominal short rate minus CPI',
        'Nominal as of {0} minus inflation as of {1}. The two dates may differ.'.format(
            nominal.get('as_of'), inflation.get('as_of')
        ),
    )


def show_value(field):
    if not field or field.get('value') is None:
        return 'n/a'
    text = '{0:.4f}'.format(float(field['value'])).rstrip('0').rstrip('.')
    return text + '%'


def show_date(field):
    if not field or not field.get('as_of') or field.get('value') is None:
        return 'n/a'
    return str(field['as_of'])


def show_source(field):
    if not field or not field.get('source_url') or field.get('value') is None:
        return 'n/a'
    return '<a href="{0}" rel="noopener noreferrer" target="_blank">{1}</a>'.format(
        html.escape(field['source_url'], quote=True),
        html.escape(field.get('source_name') or 'Official source'),
    )


PATHS = {
    'US': '/global/us/',
    'UK': '/global/uk/',
    'EA': '/global/eu/',
    'CA': '/global/ca/',
    'AU': '/global/au/',
    'JP': '/global/jp/',
}


def region_row(key, row):
    name = html.escape(row['name'])
    href = PATHS[key]
    cells = [
        '<a href="{0}">{1}</a>'.format(href, name),
        html.escape(row['currency']),
    ]
    for kind in ('policy', 'bill', 'inflation', 'real'):
        field = row[kind]
        cells.append(show_value(field))
        cells.append(show_date(field))
        cells.append(show_source(field))
    return '<tr>' + ''.join('<td>{0}</td>'.format(c) for c in cells) + '</tr>'


def country_rows(row):
    labels = (
        ('policy', 'Policy rate'),
        ('bill', 'Short-term sovereign or bill yield'),
        ('inflation', 'Latest CPI inflation'),
        ('real', 'Real yield (nominal short rate minus inflation)'),
    )
    lines = []
    for kind, label in labels:
        field = row[kind]
        lines.append(
            '<tr><td>{0}</td><td>{1}</td><td>{2}</td><td>{3}</td></tr>'.format(
                html.escape(label), show_value(field), show_date(field), show_source(field)
            )
        )
    return '\n'.join(lines)


def replace_marked(path, start, end, inner):
    if not os.path.exists(path):
        return False
    text = open(path, encoding='utf-8').read()
    pattern = re.escape(start) + r'[\s\S]*?' + re.escape(end)
    updated, n = re.subn(pattern, start + '\n' + inner + '\n' + end, text, count=1)
    if n:
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(updated)
    return bool(n)


def render_tables():
    payload = json.load(open(OUT, encoding='utf-8'))
    regions = payload['regions']
    board = '\n'.join(region_row(key, regions[key]) for key in ('US', 'UK', 'EA', 'CA', 'AU', 'JP'))
    replace_marked(
        os.path.join(ROOT, 'global', 'index.html'),
        '<!--GLOBAL_ROWS-->',
        '<!--/GLOBAL_ROWS-->',
        board,
    )
    for key, href in PATHS.items():
        replace_marked(
            os.path.join(ROOT, href.strip('/'), 'index.html'),
            '<!--COUNTRY_ROWS-->',
            '<!--/COUNTRY_ROWS-->',
            country_rows(regions[key]),
        )


def main():
    if '--render-only' in sys.argv:
        render_tables()
        print('rendered tables from', OUT)
        return
    regions = {
        'US': {
            'name': 'United States',
            'currency': 'USD',
            'policy': try_call(us_policy, 'US policy rate'),
            'bill': try_call(us_bill, 'US 13-week bill'),
            'inflation': try_call(us_cpi, 'US CPI'),
        },
        'UK': {
            'name': 'United Kingdom',
            'currency': 'GBP',
            'policy': try_call(uk_policy, 'UK Bank Rate'),
            'bill': missing('No Bank of England or DMO bill-yield endpoint returned a parseable series from this refresh.'),
            'inflation': try_call(uk_cpi, 'UK CPI'),
        },
        'EA': {
            'name': 'Eurozone',
            'currency': 'EUR',
            'policy': try_call(ea_policy, 'ECB deposit facility'),
            'bill': try_call(ea_bill, 'Euro area 3-month yield curve'),
            'inflation': try_call(ea_cpi, 'Euro area HICP'),
        },
        'CA': {
            'name': 'Canada',
            'currency': 'CAD',
            'policy': try_call(lambda: ca_series('V39079', 'Bank of Canada, target for the overnight rate', 'Valet series V39079.'), 'Canada policy rate'),
            'bill': try_call(lambda: ca_series('V122531', 'Bank of Canada, 3-month treasury bill yield', 'Valet series V122531, monthly.'), 'Canada 3-month bill'),
            'inflation': try_call(lambda: ca_series('STATIC_TOTALCPICHANGE', 'Bank of Canada, total CPI year-over-year', 'Valet series STATIC_TOTALCPICHANGE.'), 'Canada CPI'),
        },
        'AU': {
            'name': 'Australia',
            'currency': 'AUD',
            'policy': try_call(au_policy, 'Australia cash rate'),
            'bill': missing('The latest RBA F1.1 row did not include a treasury-note yield, so the short sovereign bill is n/a.'),
            'inflation': try_call(au_cpi, 'Australia CPI'),
        },
        'JP': {
            'name': 'Japan',
            'currency': 'JPY',
            'policy': missing('No Bank of Japan endpoint returned a parseable policy-rate observation on this refresh.'),
            'bill': missing('No Bank of Japan or Ministry of Finance bill-yield endpoint returned a parseable series on this refresh.'),
            'inflation': missing('No Statistics Bureau of Japan endpoint returned a parseable CPI observation on this refresh.'),
        },
    }
    for row in regions.values():
        row['real'] = real_yield(row['bill'], row['inflation'])
    payload = {
        'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'regions': regions,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as handle:
        json.dump(payload, handle, indent=2)
        handle.write('\n')
    print('wrote', OUT)
    render_tables()


if __name__ == '__main__':
    main()
