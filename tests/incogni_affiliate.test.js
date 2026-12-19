const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const TRACKING = 'https://deal.incogni.io/aff_c?offer_id=2&amp;aff_id=3352&amp;aff_sub=cashscoreboard';
const DISCLOSURE = 'Affiliate link: we may earn a commission if you sign up, at no extra cost to you';
const placements = ['hysa.html', 'emergency-fund.html'];

test('Incogni placements use the approved tracking URL, rel, and nearby disclosure', () => {
  for (const file of placements) {
    const html = read(file);
    assert.match(html, /id="incogni"/, file);
    assert.match(html, new RegExp('href="' + TRACKING.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '"'), file);
    assert.match(html, /rel="noopener noreferrer sponsored"/, file);
    assert.match(html, /target="_blank"/, file);
    assert.equal(html.includes(DISCLOSURE), true, file);
    assert.match(html, /disclosures\.html#affiliates/, file);
  }
});

test('disclosures page names Incogni and keeps bank Visit buttons unlabeled as affiliates', () => {
  const html = read('disclosures.html');
  assert.match(html, /Incogni/);
  assert.match(html, new RegExp(TRACKING.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
  assert.match(html, /rel="noopener noreferrer sponsored"/);
  assert.match(html, /Bank “Visit …” buttons are still direct links/);
  assert.equal(html.includes('No affiliate links are live today'), false);
});

test('rate-table Visit buttons stay direct issuer links', () => {
  const html = read('hysa.html');
  assert.match(html, /data-affiliate-status="direct"/);
  assert.match(html, /Visit Ally/);
  assert.equal(html.includes('deal.incogni.io') && html.includes('data-affiliate-slot="ally"'), true);
  const visit = html.match(/<a class="affiliate-cta direct"[^>]*>Visit Ally<\/a>/);
  assert.ok(visit, 'Visit Ally button');
  assert.equal(visit[0].includes('incogni'), false);
});
