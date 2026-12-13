const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const ADDR = 'bc1qffs3txq2str34pdjg82xggq3u6sv0mlukax9yh';
const privateEmail = ['wilcaldrich', 'gmail.com'].join('@');

test('the 56 URLs already on the preview keep their canonicals', () => {
  const urls = JSON.parse(fs.readFileSync(path.join(root, 'tests/fixtures/urls-preview-56.json'), 'utf8'));
  assert.equal(urls.length, 56);
  for (const url of urls) {
    const rel = url.replace('https://cashscoreboard.com/', '');
    const file = rel === '' ? 'index.html' : (rel.endsWith('/') ? rel + 'index.html' : rel);
    const canon = read(file).match(/<link rel="canonical" href="([^"]+)"/)[1];
    assert.equal(canon, url, file);
  }
});

test('cash rules page cites the official thresholds and the structuring statute', () => {
  const html = read('cash-rules.html');
  assert.match(html, /href="https:\/\/cashscoreboard\.com\/cash-rules\.html"/);
  assert.match(html, /12 U\.S\.C\. § 1821/);
  assert.match(html, /\$250,000/);
  assert.match(html, /31 CFR § 1010\.311/);
  assert.match(html, /more than \$10,000/i);
  assert.match(html, /31 U\.S\.C\. § 5324/);
  assert.match(html, /Form 8300/);
  assert.match(html, /cbp\.gov/);
  assert.match(html, /31 U\.S\.C\. § 5103/);
  assert.match(html, /"@type": "FAQPage"/);
  assert.match(html, /"@type": "BreadcrumbList"/);
  assert.equal((html.match(/<h1\b/g) || []).length, 1);
  assert.equal(html.includes(privateEmail), false);
  assert.equal(html.includes(ADDR), true);
});

test('cash laws page can filter and does not invent a Maine mandate', () => {
  const html = read('cash-laws.html');
  assert.match(html, /id="law-search"/);
  assert.match(html, /data-law-filter="statewide"/);
  assert.match(html, /data-law-filter="none"/);
  assert.match(html, /data-name="massachusetts"/);
  assert.match(html, /data-name="maine"/);
  assert.match(html, /No statewide retail cash-acceptance mandate is recorded/);
  assert.doesNotMatch(html, /data-name="maine"[^>]*statewide/);
  assert.match(html, /31 U\.S\.C\. § 5103/);
  assert.match(html, /"@type": "FAQPage"/);
});

test('cashless page uses sourced survey shares and leaves unverified CBDC status as n/a', () => {
  const html = read('cashless.html');
  assert.match(html, /14%/);
  assert.match(html, /52%/);
  assert.match(html, /frbservices\.org/);
  assert.match(html, /ecb\.europa\.eu/);
  assert.match(html, /ukfinance\.org\.uk/);
  assert.match(html, /rba\.gov\.au/);
  assert.match(html, /bankofcanada\.ca/);
  assert.match(html, /FedNow/);
  assert.match(html, />n\/a</);
  assert.match(html, /href="\/purchasing-power\.html"/);
  assert.match(html, /href="\/cash-laws\.html"/);
  assert.match(html, /href="\/paper-cash\.html"/);
  assert.match(html, /href="https:\/\/cashscoreboard\.com\/cashless\.html"/);
});

test('embed showcase is indexable and the iframe card is not', () => {
  const page = read('embed.html');
  const card = read('embed-card.html');
  assert.match(page, /href="https:\/\/cashscoreboard\.com\/embed\.html"/);
  assert.match(page, /data-copy-embed="embed-iframe"/);
  assert.match(page, /id="embed-preview"/);
  assert.equal(/<meta[^>]+name="robots"[^>]+noindex/i.test(page), false);
  assert.match(card, /noindex/);
  assert.match(card, /Powered by cashscoreboard\.com/);
  assert.match(card, new RegExp(ADDR));
  const site = read('js/site.js');
  assert.match(site, /embed_copy/);
  assert.match(site, /gtag\('event'/);
});
