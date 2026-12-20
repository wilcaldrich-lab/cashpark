const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const ADDR = 'bc1qffs3txq2str34pdjg82xggq3u6sv0mlukax9yh';
const privateEmail = ['wilcaldrich', 'gmail.com'].join('@');
const astro = /\b(astrology|horoscope|zodiac|aries|taurus|gemini|cancer|leo|virgo|libra|scorpio|sagittarius|capricorn|aquarius|pisces)\b/i;

test('ladder, glossary, and security pages keep the safety rules', () => {
  for (const file of ['ladder.html', 'glossary.html', 'counterfeit.html']) {
    const html = read(file);
    assert.match(html, new RegExp('href="https://cashscoreboard.com/' + file.replace('.', '\\.') + '"'));
    assert.equal((html.match(/<h1\b/g) || []).length, 1, file);
    assert.equal(html.includes(ADDR), true, file);
    assert.equal(html.includes(privateEmail), false, file);
    assert.equal(astro.test(html), false, file);
    assert.match(html, /Related Scoreboards/);
  }
  assert.match(read('all-pages.html'), /href="\/ladder\.html"/);
  assert.match(read('index.html'), /href="ladder\.html"/);
});

test('ladder uses the verified bill yields and the statute formula', () => {
  const html = read('ladder.html');
  const rates = JSON.parse(read('data/rates.json'));
  const daily = rates.tbills_daily;
  for (const term of ['4-Week', '13-Week', '26-Week', '52-Week']) {
    const row = daily.find(r => r.term === term);
    assert.match(row.as_of, /^\d{4}-\d{2}-\d{2}$/);
    assert.equal(html.includes(row.as_of), true, term + ' date');
    assert.equal(html.includes(row.coupon_equivalent_yield_pct.toFixed(2)), true, term);
  }
  assert.match(html, /31 U\.S\.C\. § 3124/);
  assert.match(html, /1 minus the state and local rate/);
  assert.match(html, /every 1 week/);
  assert.match(html, /3\.25 weeks/);
  assert.match(html, /6\.5 weeks/);
});

test('glossary has the searched terms and counterfeit colors stay sourced', () => {
  const gloss = read('glossary.html');
  const entries = gloss.match(/class="card glossary-item"/g) || [];
  assert.ok(entries.length >= 25, 'entries ' + entries.length);
  for (const bit of ['APY', 'APR', 'HYSA', 'Money market fund', 'Brokerage sweep', 'FDIC insurance', 'NCUA insurance', 'SIPC', 'T-bill', 'Coupon-equivalent yield', 'Federal funds target range', 'CPI-U', 'FedNow', 'CBDC', 'M1', 'M2', 'Seigniorage', 'Purchasing power', 'Denomination', 'Legal tender', 'Currency transaction report', 'IRS Form 8300', 'Structuring', 'Bank run', '31 U.S.C. § 5324', '$250,000', '$500,000']) {
    assert.equal(gloss.includes(bit), true, bit);
  }
  const bill = read('counterfeit.html');
  for (const bit of ['copper to green', 'Glows blue', 'Glows orange', 'Glows green', 'Glows yellow', 'Glows pink', 'n/a. Not listed on the current $5 design.', '7.2 years', '5.8 years', '5.7 years', '11.1 years', '14.9 years', '24.0 years', 'May 2025']) {
    assert.equal(bill.includes(bit), true, bit);
  }
  assert.match(bill, /uscurrency\.gov\/denominations\/100/);
  assert.match(bill, /how-long-is-the-life-span-of-us-paper-money\.htm/);
});

test('sitemap lists 65 URLs including the three new tools', () => {
  const locs = [...read('sitemap.xml').matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
  assert.equal(locs.length, 68);
  for (const url of [
    'https://cashscoreboard.com/ladder.html',
    'https://cashscoreboard.com/glossary.html',
    'https://cashscoreboard.com/counterfeit.html',
    'https://cashscoreboard.com/'
  ]) {
    assert.equal(locs.includes(url), true, url);
  }
  assert.equal(locs.includes('https://cashscoreboard.com/index.html'), false);
});
