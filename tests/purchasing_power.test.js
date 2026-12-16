const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const pp = require('../js/purchasing-power.js');

const root = path.join(__dirname, '..');
const cpi = JSON.parse(fs.readFileSync(path.join(root, 'data/cpi-us.json'), 'utf8'));
const page = fs.readFileSync(path.join(root, 'purchasing-power.html'), 'utf8');

test('CPI-U file is the official CUUR0000SA0 series with annual averages and a latest month', () => {
  assert.equal(cpi.series_id, 'CUUR0000SA0');
  assert.match(cpi.source_url, /^https:\/\/data\.bls\.gov\//);
  assert.match(cpi.api_url, /^https:\/\/api\.bls\.gov\//);
  assert.match(cpi.latest_monthly.as_of, /^\d{4}-\d{2}$/);
  assert.match(cpi.latest_monthly.index, /^\d+(\.\d+)?$/);
  const years = cpi.annual.map(row => Number(row.year));
  assert.equal(years[0], 1970);
  assert.ok(years[years.length - 1] >= 2020);
  for (let i = 1; i < years.length; i++) assert.equal(years[i], years[i - 1] + 1);
  for (const row of cpi.annual) {
    assert.equal(row.period, 'M13');
    assert.match(row.index, /^\d+(\.\d+)?$/);
  }
  assert.equal(cpi.annual.some(row => row.year === cpi.latest_monthly.year), false);
  assert.equal(cpi.prior_monthly.year, String(Number(cpi.latest_monthly.year) - 1));
  assert.equal(cpi.prior_monthly.period, cpi.latest_monthly.period);
});

test('purchasing-power page prerenders the BLS ratio and the T-bill comparison', () => {
  const rates = JSON.parse(fs.readFileSync(path.join(root, 'data/rates.json'), 'utf8'));
  const top = rates.tbills_daily.slice().sort((a, b) => b.coupon_equivalent_yield_pct - a.coupon_equivalent_yield_pct)[0];
  const start = cpi.annual[0];
  const fig = pp.fragments({
    annual: cpi.annual,
    latest_monthly: cpi.latest_monthly,
    prior_monthly: cpi.prior_monthly,
    tbill: { rate: String(top.coupon_equivalent_yield_pct) },
  }, 10000, start.year);
  assert.equal(start.index, '38.8');
  assert.equal(fig.powerDollars, '$1,154.62');
  assert.equal(fig.neededDollars, '$86,608.25');
  assert.equal(fig.cumulPct, '766.08%');
  assert.equal(fig.zeroNominal, '$0.00');
  assert.equal(page.includes(fig.billNominal), true);
  for (const bit of [fig.power, fig.cumul, fig.needed, fig.zeroDrag, fig.zeroReal, fig.billDrag, fig.billReal]) {
    assert.equal(page.includes(bit), true, bit);
  }
  assert.match(page, /<link rel="canonical" href="https:\/\/cashscoreboard\.com\/purchasing-power\.html"\/>/);
  assert.equal((page.match(/<h1\b/g) || []).length, 1);
  assert.match(page, /"@type": "FAQPage"/);
  assert.match(page, /"@type": "BreadcrumbList"/);
  assert.match(page, /id="pp-amount"/);
  assert.match(page, /id="pp-year"/);
  assert.match(page, /og\/purchasing-power\.png/);
  assert.match(page, /cashpark-ml-form/);
  assert.match(page, new RegExp(top.term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
  assert.match(page, new RegExp(String(top.coupon_equivalent_yield_pct)));
  assert.match(page, new RegExp(top.as_of));
});

test('the previous 55 sitemap URLs keep their canonicals', () => {
  const urls = JSON.parse(fs.readFileSync(path.join(root, 'tests/fixtures/urls-2026-12-13-sitemap55.json'), 'utf8'));
  assert.equal(urls.length, 55);
  for (const url of urls) {
    const rel = url.replace('https://cashscoreboard.com/', '');
    const file = rel === '' ? 'index.html' : (rel.endsWith('/') ? rel + 'index.html' : rel);
    const html = fs.readFileSync(path.join(root, file), 'utf8');
    const canon = html.match(/<link rel="canonical" href="([^"]+)"/)[1];
    assert.equal(canon, url, file);
  }
});

test('purchasing power is linked from the hub pages and tracked', () => {
  for (const file of ['index.html', 'calculator.html', 't-bills.html', 'hysa.html', 'global/index.html', 'paper-cash.html', 'all-pages.html']) {
    const html = fs.readFileSync(path.join(root, file), 'utf8');
    assert.match(html, /purchasing-power\.html/, file);
  }
  const site = fs.readFileSync(path.join(root, 'js/site.js'), 'utf8');
  assert.match(site, /calculator:'purchasing_power'/);
});
