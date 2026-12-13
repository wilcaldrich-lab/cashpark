const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const pages = [
  'hysa-vs-no-penalty-cd.html',
  'sweep-vs-money-market.html',
  'tbill-coupon-equivalent-yield.html',
  'emergency-fund.html',
  'how-a-t-bill-ladder-works.html',
];

function read(name) {
  return fs.readFileSync(path.join(root, name), 'utf8');
}

test('each explainer has the site SEO tags, one H1, and a FAQ', () => {
  const titles = new Set();
  for (const name of pages) {
    const html = read(name);
    const title = html.match(/<title>([\s\S]*?)<\/title>/)[1].trim();
    const desc = html.match(/<meta name="description" content="([^"]*)"/)[1];
    const canon = html.match(/<link rel="canonical" href="([^"]+)"/)[1];
    assert.equal(canon, 'https://cashscoreboard.com/' + name, name);
    assert.ok(title.length >= 20 && title.length < 60, name + ' title ' + title.length);
    assert.ok(desc.length >= 70 && desc.length < 155, name + ' desc ' + desc.length);
    assert.equal(titles.has(title), false);
    titles.add(title);
    assert.match(html, new RegExp('hreflang="en" href="' + canon.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '"'));
    assert.match(html, /hreflang="x-default"/);
    assert.equal((html.match(/<h1\b/g) || []).length, 1, name);
    assert.match(html, /"@type": "BreadcrumbList"/);
    assert.match(html, /"@type": "FAQPage"/);
    assert.match(html, /"@type": "Dataset"/);
    assert.match(html, /loadRates\(/);
    assert.match(html, /Not investment, tax, or legal advice/);
    const privateEmail = ['wilcaldrich', 'gmail.com'].join('@');
    assert.equal(html.includes(privateEmail), false);
    assert.match(html, /href="\/"/);
    assert.equal(/href="index\.html"/.test(html), false, name);
  }
});

test('explainers link back from the pages they complement', () => {
  const home = read('index.html');
  const pairs = [
    ['hysa.html', 'hysa-vs-no-penalty-cd.html'],
    ['no-penalty-cds.html', 'hysa-vs-no-penalty-cd.html'],
    ['brokerage-sweeps.html', 'sweep-vs-money-market.html'],
    ['money-market-funds.html', 'sweep-vs-money-market.html'],
    ['t-bills.html', 'tbill-coupon-equivalent-yield.html'],
    ['t-bill-vs-hysa.html', 'how-a-t-bill-ladder-works.html'],
    ['tbill-ladder-guide.html', 'how-a-t-bill-ladder-works.html'],
    ['where-to-park-cash-short-term.html', 'emergency-fund.html'],
    ['best-place-for-idle-cash.html', 'emergency-fund.html'],
  ];
  for (const name of pages) assert.match(home, new RegExp('href="' + name + '"'));
  for (const [host, target] of pairs) {
    assert.match(read(host), new RegExp('href="' + target + '"'), host + ' -> ' + target);
    assert.match(read(target), new RegExp('href="' + host + '"'), target + ' -> ' + host);
  }
});

test('explainer rate tables are filled from the rates file, not left on the loading row', () => {
  for (const name of pages) {
    const html = read(name);
    assert.equal(/Loading verified rows/.test(html), false, name);
    assert.match(html, /<tbody id="[^"]+">\s*<tr>/);
  }
});
