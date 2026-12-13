const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const ADDR = 'bc1qffs3txq2str34pdjg82xggq3u6sv0mlukax9yh';

function sitemapPages() {
  const xml = fs.readFileSync(path.join(root, 'sitemap.xml'), 'utf8');
  return [...xml.matchAll(/<loc>https:\/\/cashscoreboard\.com\/([^<]*)<\/loc>/g)].map(m => {
    if (m[1] === '') return 'index.html';
    if (m[1].endsWith('/')) return m[1] + 'index.html';
    return m[1];
  });
}

test('every sitemap page and the 404 page show the Bitcoin tip address', () => {
  const names = sitemapPages();
  assert.ok(names.length >= 47, 'sitemap page count ' + names.length);
  names.push('404.html');
  for (const name of names) {
    const html = fs.readFileSync(path.join(root, name), 'utf8');
    assert.equal(html.includes(ADDR), true, name);
    assert.match(html, new RegExp('href="bitcoin:' + ADDR + '"'), name);
    assert.match(html, /class="btc-tip"/, name);
    assert.ok(html.indexOf('class="btc-tip"') < html.indexOf('<header>'), name + ' bar is above the header');
  }
});
