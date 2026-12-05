#!/usr/bin/env node
/*
 * Pre-render rate tables into the static HTML so crawlers that do not run
 * JavaScript (or run it late) still see real content.
 *
 * For every page that calls loadRates(), this loads the page in jsdom with
 * data/rates.json, runs the page's own scripts, and copies the result into any
 * element that has an id and was empty or text-only in the source (table
 * bodies, lead sentences, notes). The in-page scripts still run in browsers and
 * overwrite the same elements with identical content, so nothing changes for
 * visitors.
 *
 * Needs jsdom (not committed): `npm install --no-save jsdom`
 * Usage: node scripts/prerender_rates.js [--check]
 *   --check  exit 1 if any page would change (no files written)
 */
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
const NODE_PATH_HINT = process.env.JSDOM_PATH || 'jsdom';
const { JSDOM, VirtualConsole } = require(NODE_PATH_HINT);

const check = process.argv.includes('--check');
const rates = fs.readFileSync(path.join(root, 'data/rates.json'), 'utf8');
const siteJs = fs.readFileSync(path.join(root, 'js/site.js'), 'utf8');

function escRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

// Find [start,end) of the inner content of the element whose open tag carries id="ID".
function innerRange(src, id) {
  const open = new RegExp('<([a-zA-Z][a-zA-Z0-9]*)\\b[^>]*\\bid="' + escRe(id) + '"[^>]*>').exec(src);
  if (!open) return null;
  const tag = open[1].toLowerCase();
  const start = open.index + open[0].length;
  const re = new RegExp('<(/?)' + tag + '\\b[^>]*>', 'gi');
  re.lastIndex = start;
  let depth = 1, m;
  while ((m = re.exec(src))) {
    if (m[1]) { depth--; if (depth === 0) return [start, m.index]; }
    else if (!/\/>$/.test(m[0])) depth++;
  }
  return null;
}

async function render(file, html) {
  const vc = new VirtualConsole(); // silence page console noise
  const dom = new JSDOM(html, {
    url: 'https://cashscoreboard.com/' + (file === 'index.html' ? '' : file),
    runScripts: 'outside-only',
    pretendToBeVisual: true,
    virtualConsole: vc,
  });
  const w = dom.window;
  w.fetch = async () => ({ ok: true, json: async () => JSON.parse(rates) });
  w.eval(siteJs);
  // Run inline scripts (not ld+json, not src scripts).
  for (const s of w.document.querySelectorAll('script:not([src])')) {
    const type = (s.getAttribute('type') || '').toLowerCase();
    if (type && type !== 'text/javascript') continue;
    try { w.eval(s.textContent); } catch (e) { /* page script errors are not ours */ }
  }
  for (let i = 0; i < 20; i++) await new Promise(r => setTimeout(r, 25));
  return dom;
}

(async () => {
  const files = fs.readdirSync(root).filter(f => f.endsWith('.html')).sort();
  let changed = 0;
  for (const f of files) {
    const p = path.join(root, f);
    let src = fs.readFileSync(p, 'utf8');
    if (!/loadRates\(/.test(src)) continue;
    // Baseline: the source without scripts executed.
    const base = new JSDOM(src, { url: 'https://cashscoreboard.com/' }).window.document;
    const dom = await render(f, src);
    const after = dom.window.document;
    const patches = [];
    for (const el of base.querySelectorAll('[id]')) {
      // Also rewrite tables that already contain rows. A later rates refresh
      // used to update only text-only stamps (the "refreshed at" line) and
      // leave yesterday's T-bill cells in the static HTML.
      if (['SCRIPT', 'STYLE'].includes(el.tagName)) continue;
      const now = after.getElementById(el.id);
      if (!now || now.innerHTML === el.innerHTML) continue;
      const r = innerRange(src, el.id);
      if (!r) continue;
      patches.push({ id: el.id, r, html: now.innerHTML });
    }
    patches.sort((a, b) => b.r[0] - a.r[0]);
    let out = src;
    for (const pt of patches) out = out.slice(0, pt.r[0]) + pt.html + out.slice(pt.r[1]);
    if (out !== src) {
      changed++;
      console.log((check ? 'would update ' : 'updated ') + f + ' (' + patches.length + ' elements)');
      if (!check) fs.writeFileSync(p, out);
    }
    dom.window.close();
  }
  console.log(changed + ' page(s) ' + (check ? 'out of date' : 'updated'));
  if (check && changed) process.exit(1);
})();
