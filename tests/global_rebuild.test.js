const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const ADDR = 'bc1qffs3txq2str34pdjg82xggq3u6sv0mlukax9yh';
const privateEmail = ['wilcaldrich', 'gmail.com'].join('@');
const ASTRO = /\b(astrology|horoscope|zodiac|aries|taurus|gemini|cancer|leo|virgo|libra|scorpio|sagittarius|capricorn|aquarius|pisces)\b/i;

function walk(dir, rel) {
  const out = [];
  for (const name of fs.readdirSync(dir)) {
    if (name === 'node_modules' || name === '.git' || name === 'scripts' || name === 'tests') continue;
    const full = path.join(dir, name);
    const next = rel ? rel + '/' + name : name;
    const stat = fs.statSync(full);
    if (stat.isDirectory()) {
      if (!rel && ['css', 'js', 'api', 'data', 'img', 'og'].includes(name)) continue;
      out.push(...walk(full, next));
    } else out.push(next);
  }
  return out;
}

const htmlFiles = walk(root, '').filter(f => f.endsWith('.html')).sort();
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const noindex = h => /<meta[^>]+name="robots"[^>]+noindex/i.test(h);
const indexable = htmlFiles.filter(f => f !== '404.html' && !noindex(read(f)));

function fileForHref(href) {
  if (href === '/') return 'index.html';
  let p = href.replace(/^\//, '');
  if (p.endsWith('/')) p += 'index.html';
  return p;
}

function resolveHref(href) {
  if (!href) return null;
  const raw = href.split('#')[0].split('?')[0].trim();
  if (!raw || /^(mailto:|bitcoin:|javascript:|#)/i.test(raw)) return null;
  if (/^https?:/i.test(raw)) {
    if (raw === 'https://cashscoreboard.com' || raw === 'https://cashscoreboard.com/') return '/';
    if (!raw.startsWith('https://cashscoreboard.com/')) return null;
    return raw.slice('https://cashscoreboard.com'.length).split('#')[0] || '/';
  }
  let pathOnly = raw.startsWith('/') ? raw : '/' + raw;
  if (pathOnly === '/index.html') pathOnly = '/';
  return pathOnly;
}

function anchors(html) {
  const visible = html.replace(/<script\b[\s\S]*?<\/script>/gi, ' ');
  return [...visible.matchAll(/<a\b[^>]*href="([^"]*)"/gi)].map(m => m[1]);
}

function words(html) {
  const main = html.match(/<main\b[\s\S]*?<\/main>/i);
  if (!main) return 0;
  const text = main[0]
    .replace(/<(script|style)\b[\s\S]*?<\/\1>/gi, ' ')
    .replace(/<[^>]+>/g, ' ');
  return text.split(/\s+/).filter(Boolean).length;
}

test('legacy sitemap URLs still exist with the same canonicals', () => {
  const urls = JSON.parse(fs.readFileSync(path.join(root, 'tests/fixtures/urls-2026-12-13.json'), 'utf8'));
  assert.equal(urls.length, 47);
  for (const url of urls) {
    const rel = url.replace('https://cashscoreboard.com/', '');
    const file = rel === '' ? 'index.html' : rel;
    const html = read(file);
    const canon = html.match(/<link rel="canonical" href="([^"]+)"/)[1];
    assert.equal(canon, url, file);
  }
});

test('internal links do not point at index.html, and home has 46 inbound links', () => {
  const inbound = {};
  for (const file of indexable) inbound[fileForHref(publicPath(file))] = 0;
  function publicPath(file) {
    if (file === 'index.html') return '/';
    if (file.endsWith('/index.html')) return '/' + file.slice(0, -'index.html'.length);
    return '/' + file;
  }
  const broken = [];
  for (const file of htmlFiles) {
    const html = read(file);
    assert.equal(/href=["']\/?index\.html(?:#|["'])/.test(html), false, file + ' links to index.html');
    for (const href of anchors(html)) {
      const resolved = resolveHref(href);
      if (!resolved) continue;
      const target = fileForHref(resolved);
      const targetPath = path.join(root, target);
      if (!fs.existsSync(targetPath)) broken.push(file + ' -> ' + href);
      if (file !== target && inbound[target] != null) inbound[target] += 1;
    }
  }
  assert.deepEqual(broken, []);
  assert.ok(inbound['index.html'] >= 46, 'home inbound ' + inbound['index.html']);
  for (const file of indexable) {
    assert.ok(inbound[file] >= 5, file + ' inbound ' + inbound[file]);
  }
});

test('indexable pages have one h1, unique titles and descriptions, valid JSON-LD, and enough words', () => {
  const titles = new Set();
  const descs = new Set();
  for (const file of indexable) {
    const html = read(file);
    assert.equal((html.match(/<h1\b/gi) || []).length, 1, file);
    const title = html.match(/<title>([\s\S]*?)<\/title>/)[1].trim();
    const desc = html.match(/<meta name="description" content="([^"]*)"/)[1];
    assert.equal(titles.has(title), false, title);
    assert.equal(descs.has(desc), false, desc);
    titles.add(title);
    descs.add(desc);
    assert.ok(words(html) >= 450, file + ' words ' + words(html));
    if (file.startsWith('global/') && file !== 'global/index.html') {
      assert.ok(words(html) >= 500, file + ' country words ' + words(html));
    }
    for (const block of html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)) {
      JSON.parse(block[1]);
    }
    assert.match(html, /class="crumbs"/, file + ' breadcrumb');
    assert.match(html, /Related Scoreboards/, file + ' related');
  }
});

test('sitemap matches indexable pages and global URLs are included', () => {
  const xml = read('sitemap.xml');
  const locs = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
  for (const url of [
    'https://cashscoreboard.com/global/',
    'https://cashscoreboard.com/global/us/',
    'https://cashscoreboard.com/global/uk/',
    'https://cashscoreboard.com/global/eu/',
    'https://cashscoreboard.com/global/ca/',
    'https://cashscoreboard.com/global/au/',
    'https://cashscoreboard.com/global/jp/',
    'https://cashscoreboard.com/all-pages.html',
  ]) {
    assert.ok(locs.includes(url), url);
  }
  assert.equal(locs.length, indexable.length);
});

test('regional hreflang is bidirectional and only among pages that exist', () => {
  const cluster = {
    'global/index.html': 'x-default',
    'global/us/index.html': 'en-US',
    'global/uk/index.html': 'en-GB',
    'global/ca/index.html': 'en-CA',
    'global/au/index.html': 'en-AU',
  };
  const hrefs = {
    'x-default': 'https://cashscoreboard.com/global/',
    'en-US': 'https://cashscoreboard.com/global/us/',
    'en-GB': 'https://cashscoreboard.com/global/uk/',
    'en-CA': 'https://cashscoreboard.com/global/ca/',
    'en-AU': 'https://cashscoreboard.com/global/au/',
  };
  for (const file of Object.keys(cluster)) {
    const html = read(file);
    for (const [lang, href] of Object.entries(hrefs)) {
      assert.match(html, new RegExp('hreflang="' + lang + '" href="' + href + '"'));
    }
    assert.equal(html.includes('hreflang="en-JP"'), false, file);
  }
  for (const file of ['global/eu/index.html', 'global/jp/index.html']) {
    const html = read(file);
    assert.match(html, /hreflang="en"/);
    assert.equal(html.includes('hreflang="en-GB"'), false, file);
  }
});

test('every page shows the Bitcoin tip, and banned strings are absent', () => {
  for (const file of htmlFiles) {
    const html = read(file);
    assert.equal(html.includes(ADDR), true, file);
    assert.equal(html.includes(privateEmail), false, file);
    assert.equal(ASTRO.test(html), false, file);
  }
  const site = fs.readFileSync(path.join(root, 'js/site.js'), 'utf8');
  for (const name of ['newsletter_signup', 'outbound_click', 'begin_checkout', 'tip_click', 'calculator_use']) {
    assert.equal(site.includes("'" + name + "'") || site.includes('"' + name + '"'), true, name);
  }
  assert.match(site, /gtag\('event'/);
});

test('noindex pages, icons, and manifest stay in place', () => {
  for (const file of ['pro-alerts.html', 'pro-alerts-success.html', '404.html']) {
    assert.match(read(file), /noindex/);
  }
  for (const name of ['favicon.ico', 'apple-touch-icon.png', 'manifest.webmanifest']) {
    assert.equal(fs.existsSync(path.join(root, name)), true, name);
  }
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'manifest.webmanifest'), 'utf8'));
  assert.equal(manifest.start_url, '/');
});

test('global table is pre-rendered with real figures and explicit gaps', () => {
  const html = read('global/index.html');
  const data = JSON.parse(fs.readFileSync(path.join(root, 'data/global-rates.json'), 'utf8'));
  const bill = data.regions.US.bill.value.toFixed(2) + '%';
  assert.match(html, /4\.14%/);
  assert.match(html, new RegExp(bill.replace('.', '\\.')));
  assert.match(html, />n\/a</);
  assert.equal(data.regions.JP.policy.value, null);
  assert.equal(data.regions.UK.bill.value, null);
  assert.ok(data.regions.US.bill.value > 0);
});
