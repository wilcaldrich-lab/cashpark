const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const ADDR = 'bc1qffs3txq2str34pdjg82xggq3u6sv0mlukax9yh';
const privateEmail = ['wilcaldrich', 'gmail.com'].join('@');
const astro = /\b(astrology|horoscope|zodiac|aries|taurus|gemini|cancer|leo|virgo|libra|scorpio|sagittarius|capricorn|aquarius|pisces)\b/i;

function csvRows(name) {
  const text = read('data/state-of-cash-2026/' + name).trim();
  const lines = text.split(/\r?\n/);
  return { header: lines[0].split(','), rows: lines.slice(1) };
}

test('state of cash page cites the verified headline figures', () => {
  const html = read('state-of-cash-2026.html');
  assert.match(html, /href="https:\/\/cashscoreboard\.com\/state-of-cash-2026\.html"/);
  assert.equal((html.match(/<h1\b/g) || []).length, 1);
  for (const bit of ['$461', '$429', '$1,154.62', '766.08%', '$2,394.9', '56.6', '$1,988.8', '4.68%', '0.07%', '0.39%', '3.7%', '336.040', '324.122', '31 U.S.C. § 5324', '$250,000']) {
    assert.equal(html.includes(bit), true, bit);
  }
  assert.match(html, /data-copy-embed="cite-text"/);
  assert.match(html, /Source: cashscoreboard\.com — State of Cash 2026/);
  assert.equal(html.includes(ADDR), true);
  assert.equal(html.includes(privateEmail), false);
  assert.equal(astro.test(html), false);
  assert.match(read('index.html'), /state-of-cash-2026\.html/);
});

test('five open-data CSVs match the repo sources', () => {
  const yields = csvRows('us-cash-yields-2026.csv');
  assert.equal(yields.rows.length, 9);
  assert.match(yields.header.join(','), /series,value_pct/);
  assert.equal(yields.rows.some(r => r.includes('4.68')), true);
  assert.equal(yields.rows.some(r => r.startsWith('FDIC national interest checking,0.07,')), true);

  const circ = csvRows('us-currency-circulation-2025.csv');
  assert.equal(circ.rows.length, 9);
  assert.equal(circ.rows.some(r => r.startsWith('100,1988.8,19.9,')), true);
  assert.equal(circ.rows.some(r => r.startsWith('Total,2394.9,56.6,')), true);

  const cpi = csvRows('us-purchasing-power-cpi.csv');
  const cpiJson = JSON.parse(read('data/cpi-us.json'));
  assert.equal(cpi.rows.length, cpiJson.annual.length + 2);
  assert.equal(cpi.rows[0].startsWith('1970,M13,38.8,'), true);
  assert.equal(cpi.rows.some(r => r.startsWith('2026,M11,336.040,')), true);

  const laws = csvRows('us-cash-acceptance-laws-2026.csv');
  const detailed = read('cash-laws.html').match(/<tr id="law-/g) || [];
  assert.equal(laws.rows.length, detailed.length);
  assert.equal(laws.rows.length, 21);

  const share = csvRows('global-cash-share-2026.csv');
  assert.equal(share.rows.length, 5);
  assert.equal(share.rows.some(r => r.startsWith('United States,14%,')), true);
  assert.equal(share.rows.some(r => r.startsWith('Euro area,52%,')), true);
});

test('sitemap lists 62 URLs including the report', () => {
  const locs = [...read('sitemap.xml').matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
  assert.equal(locs.length, 68);
  assert.equal(locs.includes('https://cashscoreboard.com/state-of-cash-2026.html'), true);
  assert.equal(locs.includes('https://cashscoreboard.com/'), true);
  assert.equal(locs.includes('https://cashscoreboard.com/index.html'), false);
});
