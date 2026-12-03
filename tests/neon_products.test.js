const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
const lib = require('../api/_lib');
const hook = require('../api/stripe-webhook');
const catalog = require('../api/catalog.json');

const SESSION = 'cs_test_' + 'b'.repeat(24);
function sign(raw, secret, t) { return 't=' + t + ',v1=' + crypto.createHmac('sha256', secret).update(t + '.' + raw).digest('hex'); }
function res(status, body) { return { ok: status < 300, status, json: async () => body }; }

test('new SKUs are in the catalog with draft Stripe ids and files or a success page', () => {
  for (const sku of ['cyberdeck', 'neon-district', 'neon-alerts']) {
    const p = catalog.products[sku];
    assert.match(p.product_id, /^prod_/); assert.match(p.price_id, /^price_/);
    assert.ok(catalog.delivery[sku]);
  }
  assert.equal(catalog.delivery.cyberdeck.filename, 'cashscoreboard-cash-cyberdeck.zip');
  assert.equal(catalog.delivery['neon-district'].filename, 'cashscoreboard-neon-district-budget-sheets.zip');
  assert.equal(catalog.delivery['neon-alerts'].filename, null);
  assert.equal(catalog.alerts_audience.mailerlite_group_id, '202991475695290045');
});

test('a paid Cyberdeck checkout maps to the Cyberdeck zip', async () => {
  const prevKey = process.env.STRIPE_SECRET_KEY, prevFetch = global.fetch;
  try {
    process.env.STRIPE_SECRET_KEY = 'sk_test_x';
    global.fetch = async () => res(200, { id: SESSION, payment_status: 'paid', created: Math.floor(Date.now() / 1000), line_items: { data: [{ price: { id: catalog.products.cyberdeck.price_id, product: catalog.products.cyberdeck.product_id } }] } });
    const r = await lib.verifySession(SESSION);
    assert.equal(r.ok, true); assert.equal(r.sku, 'cyberdeck'); assert.equal(r.filename, 'cashscoreboard-cash-cyberdeck.zip');
    global.fetch = async () => res(200, { id: SESSION, payment_status: 'paid', created: Math.floor(Date.now() / 1000), line_items: { data: [{ price: { id: 'price_other_yearly', product: catalog.products['neon-alerts'].product_id } }] } });
    const a = await lib.verifySession(SESSION);
    assert.equal(a.sku, 'neon-alerts'); assert.equal(a.success_path, '/neon-alerts-success.html');
  } finally { process.env.STRIPE_SECRET_KEY = prevKey; global.fetch = prevFetch; if (prevKey === undefined) delete process.env.STRIPE_SECRET_KEY; }
});

test('webhook signature: valid, wrong secret, stale timestamp', () => {
  const raw = '{"id":"evt_1"}'; const now = 1_800_000_000;
  assert.equal(hook.verifySignature(raw, sign(raw, 'whsec_a', now), 'whsec_a', now), true);
  assert.equal(hook.verifySignature(raw, sign(raw, 'whsec_b', now), 'whsec_a', now), false);
  assert.equal(hook.verifySignature(raw, sign(raw, 'whsec_a', now - 301), 'whsec_a', now), false);
  assert.equal(hook.verifySignature(raw + ' ', sign(raw, 'whsec_a', now), 'whsec_a', now), false);
  assert.equal(hook.verifySignature(raw, '', 'whsec_a', now), false);
});

test('checkout for alerts upserts into the Weekly group with the chosen tier; other products are ignored', async () => {
  const calls = [];
  const f = async (url, opts) => {
    calls.push({ url, opts });
    if (url.includes('checkout/sessions')) {
      return res(200, { payment_status: 'paid', status: 'complete', customer_details: { email: 'buyer@example.com' },
        custom_fields: [{ key: 'alertsensitivity', dropdown: { value: 'sensitive' } }],
        line_items: { data: [{ price: { id: catalog.products['neon-alerts'].price_id, product: catalog.products['neon-alerts'].product_id } }] } });
    }
    return res(200, { data: { id: '1' } });
  };
  const out = await hook.handleEvent({ type: 'checkout.session.completed', data: { object: { id: 'cs_test_1' } } }, { STRIPE_SECRET_KEY: 'k', MAILERLITE_API_KEY: 'm' }, f);
  assert.deepEqual(out, { action: 'subscribed', tier: 'sensitive' });
  const ml = calls.find((c) => c.url.includes('mailerlite'));
  const body = JSON.parse(ml.opts.body);
  assert.deepEqual(body, { email: 'buyer@example.com', fields: { neon_alerts: 'sensitive' }, groups: ['202991475695290045'] });
  const f2 = async (url) => res(200, { payment_status: 'paid', customer_details: { email: 'x@example.com' }, line_items: { data: [{ price: { id: catalog.products.cyberdeck.price_id, product: catalog.products.cyberdeck.product_id } }] } });
  assert.equal((await hook.handleEvent({ type: 'checkout.session.completed', data: { object: { id: 'cs_test_2' } } }, {}, f2)).action, 'ignored');
  assert.equal(hook.tierFrom({ custom_fields: [{ key: 'alertsensitivity', dropdown: { value: 'nonsense' } }] }), 'standard');
  assert.equal(hook.tierFrom({ custom_fields: [{ key: 'alertsensitivity', dropdown: { value: 'bigmoves' } }] }), 'big-moves');
});

test('cancellation clears the alerts field but leaves the Weekly group alone', async () => {
  const calls = [];
  const f = async (url, opts) => { calls.push({ url, opts }); return url.includes('/customers/') ? res(200, { email: 'buyer@example.com' }) : res(200, {}); };
  const out = await hook.handleEvent({ type: 'customer.subscription.deleted', data: { object: { customer: 'cus_1', status: 'canceled', items: { data: [{ price: { product: catalog.products['neon-alerts'].product_id } }] } } } }, { STRIPE_SECRET_KEY: 'k', MAILERLITE_API_KEY: 'm' }, f);
  assert.equal(out.action, 'unsubscribed_from_alerts');
  const body = JSON.parse(calls.find((c) => c.url.includes('mailerlite')).opts.body);
  assert.deepEqual(body, { email: 'buyer@example.com', fields: { neon_alerts: '' } });
});

const LIVE_LINKS = {
  'cash-cyberdeck.html': ['5kQ4gzawy5EvfdV1Km6Ri06'],
  'neon-rate-alerts.html': ['dRm00j8oqeb16Hp2Oq6Ri08', '7sY9AT0VY1of5DlagS6Ri09'],
  'neon-district-budget-sheets.html': ['8x29ATgUWaYPfdV3Su6Ri07'],
};

test('product pages are live: real buy links, indexable, disclosures and refund note present, no private email', () => {
  for (const page of Object.keys(LIVE_LINKS)) {
    const html = fs.readFileSync(path.join(root, page), 'utf8');
    const links = [...html.matchAll(/buy\.stripe\.com\/([A-Za-z0-9]+)/g)].map((m) => m[1]);
    assert.deepEqual(links.sort(), LIVE_LINKS[page].slice().sort(), page);
    assert.doesNotMatch(html, /noindex/i, page);
    assert.doesNotMatch(html, /not on sale|not for sale|buy-placeholder/i, page);
    assert.match(html, /Not investment, tax, or legal advice/);
    assert.match(html, /refund/i);
    assert.match(html, /support@cashscoreboard\.com/);
    assert.doesNotMatch(html, /@gmail\.com/i);
    assert.doesNotMatch(html, /Night City|Cyberpunk 2077|CD PROJEKT/i);
    assert.match(html, /js\/site\.js/);
  }
});

test('the old Pro alerts payment link stays off the site', () => {
  for (const f of fs.readdirSync(root).filter((x) => x.endsWith('.html'))) {
    assert.doesNotMatch(fs.readFileSync(path.join(root, f), 'utf8'), /28EeVd6gigj91n54Wy6Ri01/, f);
  }
});
