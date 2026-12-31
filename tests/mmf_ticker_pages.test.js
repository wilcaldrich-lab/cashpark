const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const rates = JSON.parse(read('data/rates.json'));
const pages = [
  ['snaxx-yield.html', 'SNAXX', 'SNAXX current yield'],
  ['swgxx-yield.html', 'SWGXX', 'SWGXX current yield'],
  ['figxx-yield.html', 'FIGXX', 'FIGXX 7-Day Yield Today'],
  ['scoxx-yield.html', 'SCOXX', 'SCOXX 7-Day Yield Today'],
  ['swkxx-yield.html', 'SWKXX', 'SWKXX 7-Day Yield Today'],
  ['sguxx-yield.html', 'SGUXX', 'SGUXX 7-Day Yield Today'],
];
const privateEmail = ['wilcaldrich', 'gmail.com'].join('@');
const astro = /\b(astrology|horoscope|zodiac|aries|taurus|gemini|cancer|leo|virgo|libra|scorpio|sagittarius|capricorn|aquarius|pisces)\b/i;

test('ticker pages target the verified funds and stay tied to the rates file', () => {
  for (const [file, ticker, h1] of pages) {
    const html = read(file);
    const row = rates.money_market_funds.find(r => r.ticker === ticker);
    assert.ok(row, ticker + ' missing from rates.json');
    assert.match(html, new RegExp('<title>' + h1.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ' · cashscoreboard.com</title>'));
    assert.match(html, new RegExp('<h1>' + h1.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '</h1>'));
    assert.match(html, /"@type": "FAQPage"/);
    assert.match(html, /"@type": "BreadcrumbList"/);
    assert.match(html, /loadRates\(/);
    assert.match(html, /href="money-market-funds.html"/);
    assert.match(html, /href="t-bills.html"/);
    assert.match(html, /href="hysa.html"/);
    assert.match(html, new RegExp(row.source_url.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
    const shown = (Math.round((row.rate_pct + Number.EPSILON) * 1000) / 1000).toFixed(3).replace(/0$/, '') + '%';
    assert.equal(html.includes(shown) || html.includes(row.rate_pct.toFixed(2) + '%'), true, file + ' yield');
    assert.match(html, new RegExp(row.as_of));
    assert.equal((html.match(/<h1\b/g) || []).length, 1, file);
    assert.equal(html.includes(privateEmail), false, file);
    assert.equal(astro.test(html), false, file);
    assert.match(html, /Not investment, tax, or legal advice/);
  }
});

test('money market funds page links the new ticker pages', () => {
  const html = read('money-market-funds.html');
  for (const [file] of pages) {
    assert.match(html, new RegExp('href="' + file + '"'), file);
  }
  assert.match(html, /href="figxx-yield.html"[^>]*>[\s\S]*FIGXX[\s\S]*7-Day Yield Today/);
  assert.match(html, /href="snaxx-yield.html"[^>]*>[\s\S]*SNAXX[\s\S]*current yield/);
  assert.match(html, /href="swgxx-yield.html"[^>]*>[\s\S]*SWGXX[\s\S]*current yield/);
  assert.match(html, /href="scoxx-yield.html"[^>]*>[\s\S]*SCOXX[\s\S]*7-Day Yield Today/);
  assert.match(html, /href="swkxx-yield.html"[^>]*>[\s\S]*SWKXX[\s\S]*7-Day Yield Today/);
  assert.match(html, /href="sguxx-yield.html"[^>]*>[\s\S]*SGUXX[\s\S]*7-Day Yield Today/);
});

test('new Schwab ticker pages answer the 7-day yield query from the rates file', () => {
  for (const ticker of ['SCOXX', 'SWKXX', 'SGUXX']) {
    const file = ticker.toLowerCase() + '-yield.html';
    const html = read(file);
    const row = rates.money_market_funds.find(r => r.ticker === ticker);
    const shown = (Math.round((row.rate_pct + Number.EPSILON) * 1000) / 1000).toFixed(3).replace(/0$/, '') + '%';
    assert.match(html, new RegExp('<h1>' + ticker + ' 7-Day Yield Today</h1>'));
    assert.match(html, new RegExp('The ' + ticker + ' 7-day yield today is '));
    assert.equal(html.includes(shown) || html.includes(row.rate_pct.toFixed(2) + '%'), true, file);
    assert.match(html, new RegExp(row.as_of));
    assert.match(html, /loadRates\(/);
    assert.equal(html.includes(row.name.replace(/ — /g, ' — ')) || html.includes(row.name), true, file + ' name');
  }
});

test('FIGXX page answers the 7-day yield query from the rates file', () => {
  const html = read('figxx-yield.html');
  const row = rates.money_market_funds.find(r => r.ticker === 'FIGXX');
  const shown = (Math.round((row.rate_pct + Number.EPSILON) * 1000) / 1000).toFixed(3).replace(/0$/, '') + '%';
  assert.match(html, /<h1>FIGXX 7-Day Yield Today<\/h1>/);
  assert.match(html, /id="lead"/);
  assert.match(html, /The FIGXX 7-day yield today is /);
  assert.equal(html.includes(shown) || html.includes(row.rate_pct.toFixed(2) + '%'), true);
  assert.match(html, new RegExp(row.as_of));
  assert.match(html, /loadRates\(/);
  assert.match(html, /pct\(f\.rate_pct\)/);
});

test('ticker pages do not show the seo pill above the heading', () => {
  const files = pages.map(p => p[0]).concat(['fidelity-spaxx-yield.html']);
  for (const file of files) {
    const html = read(file);
    assert.equal(html.includes('<div class="pill">seo</div>'), false, file);
    assert.match(html, /<section class="hero"><h1>/);
  }
});

test('narrow ticker tables stack so Fund, Yield, and As of stay in view', () => {
  const css = read('css/site.css');
  assert.match(css, /body\[data-ticker\] table td::before/);
  assert.match(css, /content:attr\(data-label\)/);
  assert.match(css, /min-width:0/);
  const js = read('js/site.js');
  assert.match(js, /function labelTableCells/);
  assert.match(js, /setAttribute\('data-label'/);
  assert.match(read('fidelity-spaxx-yield.html'), /class="stack-narrow"/);
  assert.match(read('vanguard-settlement-fund.html'), /class="stack-narrow"/);
});

test('sitemap lists the ticker pages', () => {
  const xml = read('sitemap.xml');
  for (const [file] of pages) {
    assert.equal(xml.includes('https://cashscoreboard.com/' + file), true, file);
  }
});
