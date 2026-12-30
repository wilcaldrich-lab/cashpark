const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
function walk(dir, rel) {
  const out = [];
  for (const name of fs.readdirSync(dir)) {
    if (name === 'node_modules' || name === '.git' || name === 'scripts' || name === 'tests') continue;
    const full = path.join(dir, name);
    const next = rel ? rel + '/' + name : name;
    if (fs.statSync(full).isDirectory()) {
      if (!rel && ['css', 'js', 'api', 'data', 'img', 'og'].includes(name)) continue;
      out.push(...walk(full, next));
    } else if (name.endsWith('.html')) out.push(next);
  }
  return out;
}
const pages = walk(root, '').sort();
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const noindex = h => /<meta[^>]+name="robots"[^>]+noindex/i.test(h);
const indexable = pages.filter(f => f !== '404.html' && !noindex(read(f)));
const CLUSTER = new Set([
  'global/index.html',
  'global/us/index.html',
  'global/uk/index.html',
  'global/ca/index.html',
  'global/au/index.html',
]);
const CLUSTER_LINKS = [
  ['x-default', 'https://cashscoreboard.com/global/'],
  ['en-US', 'https://cashscoreboard.com/global/us/'],
  ['en-GB', 'https://cashscoreboard.com/global/uk/'],
  ['en-CA', 'https://cashscoreboard.com/global/ca/'],
  ['en-AU', 'https://cashscoreboard.com/global/au/'],
];
const expectedUrl = f => {
  if (f === 'index.html') return 'https://cashscoreboard.com/';
  if (f.endsWith('/index.html')) return 'https://cashscoreboard.com/' + f.slice(0, -'index.html'.length);
  return 'https://cashscoreboard.com/' + f;
};

test('every indexable page has a self canonical, title and description in range', () => {
  for (const f of indexable) {
    const h = read(f);
    const canon = (h.match(/<link rel="canonical" href="([^"]+)"/) || [])[1];
    assert.equal(canon, expectedUrl(f), f + ' canonical');
    const title = (h.match(/<title>([\s\S]*?)<\/title>/) || [])[1].trim();
    assert.ok(title.length >= 20 && title.length < 60, `${f} title length ${title.length}`);
    const long = title.replace(' · cashscoreboard.com', '');
    assert.ok(long.length <= 50, `${f} topic part of title too long (${long.length})`);
    const desc = (h.match(/<meta name="description" content="([^"]*)"/) || [])[1];
    assert.ok(desc && desc.length >= 70 && desc.length < 155, `${f} description length ${desc && desc.length}`);
    if (CLUSTER.has(f)) {
      for (const [lang, href] of CLUSTER_LINKS) {
        assert.match(h, new RegExp('<link rel="alternate" hreflang="' + lang + '" href="' + href.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '"/>'), f + ' ' + lang);
      }
    } else {
      const canonRe = canon.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      assert.match(h, new RegExp('<link rel="alternate" hreflang="en" href="' + canonRe + '"/>'), f + ' hreflang en');
      assert.match(h, new RegExp('<link rel="alternate" hreflang="x-default" href="' + canonRe + '"/>'), f + ' hreflang x-default');
    }
  }
});

test('titles and descriptions are unique', () => {
  const titles = new Set(), descs = new Set();
  for (const f of indexable) {
    const h = read(f);
    const t = h.match(/<title>([\s\S]*?)<\/title>/)[1].trim();
    const d = h.match(/<meta name="description" content="([^"]*)"/)[1];
    assert.ok(!titles.has(t), 'duplicate title ' + t); titles.add(t);
    assert.ok(!descs.has(d), 'duplicate description ' + d); descs.add(d);
  }
});

test('sitemap lists exactly the indexable pages, bare-domain https URLs, valid dates', () => {
  const xml = read('sitemap.xml');
  const locs = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]).sort();
  assert.deepEqual(locs, indexable.map(expectedUrl).sort());
  const today = new Date(Date.now() + 24 * 3600 * 1000).toISOString().slice(0, 10);
  for (const m of xml.matchAll(/<lastmod>([^<]+)<\/lastmod>/g)) {
    assert.match(m[1], /^\d{4}-\d{2}-\d{2}$/);
    assert.ok(m[1] <= today, 'lastmod in the future: ' + m[1]);
  }
  assert.equal([...xml.matchAll(/<lastmod>/g)].length, locs.length);
});

test('IndexNow key file matches its name and the site has no search box', () => {
  const keys = fs.readdirSync(root).filter(name => /^[0-9a-f]{32}\.txt$/.test(name));
  assert.equal(keys.length, 1);
  assert.equal(fs.readFileSync(path.join(root, keys[0]), 'utf8').trim(), keys[0].slice(0, -4));
  assert.equal(read('index.html').includes('SearchAction'), false);
});

test('robots.txt allows crawling and points at the sitemap', () => {
  const r = read('robots.txt');
  assert.match(r, /User-agent: \*\s+Allow: \//);
  assert.match(r, /Sitemap: https:\/\/cashscoreboard\.com\/sitemap\.xml/);
  assert.ok(!/Disallow:\s*\/\s*$/m.test(r));
});

test('llms.txt summarizes the site and stays out of the HTML sitemap', () => {
  const text = read('llms.txt');
  const xml = read('sitemap.xml');
  assert.match(text, /cashscoreboard\.com/);
  assert.match(text, /https:\/\/cashscoreboard\.com\/figxx-yield\.html/);
  assert.match(text, /U\.S\. Treasury/);
  assert.match(text, /FDIC/);
  assert.match(text, /Not investment, tax, or legal advice/);
  assert.equal(text.includes('@'), false);
  assert.equal(xml.includes('llms.txt'), false);
});

test('Canada page cites the current CDIC coverage URL', () => {
  const html = read('global/ca/index.html');
  assert.match(html, /https:\/\/www\.cdic\.ca\/depositors\/whats-covered\//);
  assert.equal(html.includes('https://www.cdic.ca/what-happens-in-a-failure/what-is-covered/'), false);
});

test('rate pages ship pre-rendered table rows, not an empty shell', () => {
  for (const f of ['hysa.html', 'money-market-funds.html', 'no-penalty-cds.html', 't-bills.html', 'brokerage-sweeps.html']) {
    const h = read(f);
    const body = h.match(/<tbody id="[^"]+">([\s\S]*?)<\/tbody>/);
    assert.ok(body && /<tr>/.test(body[1]), f + ' has an empty tbody in the static HTML');
    assert.ok(!/Loading verified rows/.test(h), f + ' still shows the loading text');
  }
});
