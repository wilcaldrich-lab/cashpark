const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { grade } = require('../js/cash-score.js');

const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const ADDR = 'bc1qffs3txq2str34pdjg82xggq3u6sv0mlukax9yh';
const privateEmail = ['wilcaldrich', 'gmail.com'].join('@');
const astro = /\b(astrology|horoscope|zodiac|aries|taurus|gemini|cancer|leo|virgo|libra|scorpio|sagittarius|capricorn|aquarius|pisces)\b/i;

test('cash-pulse.json matches the pulse page and uses sourced figures', () => {
  const data = JSON.parse(read('data/cash-pulse.json'));
  const rates = JSON.parse(read('data/rates.json'));
  assert.match(data.updated_at, /^\d{4}-\d{2}-\d{2}$/);
  assert.ok(data.metrics.length >= 5);
  assert.ok(data.items.length >= 6 && data.items.length <= 8);
  const page = read('pulse.html');
  assert.equal(page.includes('updated ' + data.updated_at), true, 'pulse page date');
  for (const item of data.items) {
    assert.equal(page.includes(item.title), true, item.title);
    assert.match(item.source_url, /^https:\/\//);
    assert.ok(item.as_of || item.date);
    assert.ok(item.why && item.why.length > 20);
    if (item.why) assert.equal(page.includes(item.why), true, item.title + ' why');
  }
  for (const metric of data.metrics) {
    assert.match(metric.source_url, /^https:\/\//);
    assert.equal(page.includes(metric.value), true, metric.id);
  }
  const bill = rates.tbills_daily.find(row => row.term === '52-Week');
  const pulseBill = data.metrics.find(row => row.id === 'tbill-52w');
  assert.ok(bill && pulseBill);
  const billPct = Number(bill.coupon_equivalent_yield_pct).toFixed(2) + '%';
  assert.equal(pulseBill.value, billPct);
  assert.equal(pulseBill.as_of, bill.as_of);
  assert.equal(page.includes(billPct), true);
  assert.match(page, /4\.00% to 4\.25%/);
  assert.match(page, /\$2,394\.9 billion/);
  assert.match(page, /\$250,000/);
});

test('cash score math uses the verified defaults and hides balances from the share text', () => {
  const result = grade({
    buckets: [
      { amount: 2000, apy: 0.07 },
      { amount: 8000, apy: 0.39 },
      { amount: 5000, apy: 4.68 },
      { amount: 400, apy: 0 },
    ],
    benchmark: 4.68,
    cpi: 3.7,
    expenses: 2500,
    physical: 400,
    liquid: 10000,
  });
  assert.equal(result.letter, 'F');
  assert.equal(result.score, 38.5);
  const html = read('cash-score.html');
  const rates = JSON.parse(read('data/rates.json'));
  const bill = rates.tbills_daily.find(row => row.term === '52-Week');
  assert.match(html, /0\.07%/);
  assert.match(html, new RegExp(bill.coupon_equivalent_yield_pct.toFixed(2).replace('.', '\\.') + '%'));
  assert.match(html, /Cash Score: F/);
  assert.match(html, /x\.com\/intent\/tweet/);
  assert.equal(html.includes('value="2000"') && html.includes('cs-share'), true);
  const share = html.match(/intent\/tweet\?text=([^"]+)/)[1];
  assert.equal(decodeURIComponent(share).includes('2000'), false);
  assert.equal(decodeURIComponent(share).includes('$'), false);
});

test('physical cash page quotes the Fed denomination table and leaves unverified ATM cells n/a', () => {
  const html = read('physical-cash.html');
  assert.match(html, /\$2,394\.9/);
  assert.match(html, /\$1,988\.8/);
  assert.match(html, /December 31, 2025/);
  assert.match(html, /coin_currcircvalue\.htm/);
  assert.match(html, /Ally Bank/);
  assert.match(html, /\$1,010/);
  assert.match(html, /<td>Chase<\/td><td>n\/a<\/td>/);
  assert.match(html, /31 U\.S\.C\. § 5324/);
  assert.match(html, /\$200/);
});

test('sitemap lists the phase 2 pages and the report', () => {
  const xml = read('sitemap.xml');
  const locs = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
  assert.equal(locs.length, 71);
  for (const file of ['cash-score.html', 'physical-cash.html', 'pulse.html']) {
    const html = read(file);
    assert.equal(locs.includes('https://cashscoreboard.com/' + file), true, file);
    assert.equal(html.includes(ADDR), true, file);
    assert.equal(html.includes(privateEmail), false, file);
    assert.equal(astro.test(html), false, file);
    assert.equal((html.match(/<h1\b/g) || []).length, 1, file);
  }
  assert.match(read('index.html'), /Daily Cash Pulse/);
  assert.match(read('index.html'), /cash-score\.html/);
  assert.match(read('all-pages.html'), /physical-cash\.html/);
});
