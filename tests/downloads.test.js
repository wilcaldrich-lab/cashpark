const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const lib = require('../api/_lib');

const PLANNER_PRICE = 'price_1UhGtbHO4e3BMmWjx7wMVLyx';
const SESSION = 'cs_test_' + 'a'.repeat(24);

function paidSession(createdSeconds) {
  return {
    id: SESSION,
    payment_status: 'paid',
    created: createdSeconds,
    line_items: {
      data: [{ price: { id: PLANNER_PRICE, product: 'prod_ViiKIbrpTaw6Mp' } }],
    },
  };
}

test('helper module is not a routed file named api/lib.js', () => {
  assert.equal(fs.existsSync(path.join(root, 'api/lib.js')), false);
  assert.equal(fs.existsSync(path.join(root, 'api/_lib.js')), true);
  for (const file of ['api/download.js', 'api/download-planner.js', 'api/session.js']) {
    const source = fs.readFileSync(path.join(root, file), 'utf8');
    assert.match(source, /require\('\.\/_lib'\)/);
    assert.doesNotMatch(source, /require\('\.\/lib'\)/);
  }
  const vercel = JSON.parse(fs.readFileSync(path.join(root, 'vercel.json'), 'utf8'));
  assert.equal(Object.prototype.hasOwnProperty.call(vercel.functions, 'api/lib.js'), false);
  assert.ok(vercel.routes.some((route) => route.src.includes('/api/lib') && route.status === 404));
});

test('session ids keep the live 400 shape and the test/live length window', () => {
  assert.equal(lib.isValidSessionId(''), false);
  assert.equal(lib.isValidSessionId('nope'), false);
  assert.equal(lib.isValidSessionId('cs_live_short'), false);
  assert.equal(lib.isValidSessionId('cs_live_' + 'A'.repeat(300)), false);
  assert.equal(lib.isValidSessionId('cs_test_' + 'a'.repeat(12)), true);
  assert.equal(lib.isValidSessionId(SESSION), true);
});

test('a download stays valid through 72 hours and expires after that', () => {
  const created = 1_700_000_000;
  const start = created * 1000;
  assert.equal(lib.isDownloadExpired(created, start), false);
  assert.equal(lib.isDownloadExpired(created, start + lib.DOWNLOAD_TTL_MS), false);
  assert.equal(lib.isDownloadExpired(created, start + lib.DOWNLOAD_TTL_MS + 1), true);
  assert.equal(lib.isDownloadExpired(undefined, start), false);
  assert.equal(lib.DOWNLOAD_TTL_MS, 72 * 60 * 60 * 1000);
});

test('verifySession preserves 400, 403, and 503 and accepts a fresh paid checkout', async () => {
  const previousKey = process.env.STRIPE_SECRET_KEY;
  const previousFetch = global.fetch;
  try {
    delete process.env.STRIPE_SECRET_KEY;
    const missing = await lib.verifySession('');
    assert.equal(missing.http, 400);
    assert.equal(missing.code, 'invalid_session');
    assert.equal(missing.error, 'Missing or invalid checkout session.');

    const unconfigured = await lib.verifySession(SESSION);
    assert.equal(unconfigured.http, 503);
    assert.equal(unconfigured.error, 'Download is not configured yet.');

    process.env.STRIPE_SECRET_KEY = 'test-key-not-a-secret';
    global.fetch = async () => ({ ok: false, status: 404, json: async () => ({}) });
    const unverified = await lib.verifySession(SESSION);
    assert.equal(unverified.http, 403);
    assert.equal(unverified.code, 'verify_failed');
    assert.equal(unverified.error, 'Unable to verify payment.');

    global.fetch = async () => { throw new Error('network'); };
    const down = await lib.verifySession(SESSION);
    assert.equal(down.http, 503);
    assert.equal(down.error, 'Unable to verify payment.');

    const created = 1_700_000_000;
    global.fetch = async () => ({ ok: true, json: async () => paidSession(created) });
    const fresh = await lib.verifySession(SESSION, created * 1000 + 60 * 1000);
    assert.equal(fresh.ok, true);
    assert.equal(fresh.http, 200);
    assert.equal(fresh.sku, 'planner');
    assert.equal(fresh.filename, 'cashscoreboard-cash-planner-pack.zip');

    const expired = await lib.verifySession(SESSION, created * 1000 + lib.DOWNLOAD_TTL_MS + 1000);
    assert.equal(expired.ok, false);
    assert.equal(expired.http, 403);
    assert.equal(expired.code, 'expired');
    assert.equal(expired.error, 'This download link has expired.');

    global.fetch = async () => ({
      ok: true,
      json: async () => ({ payment_status: 'unpaid', created, line_items: { data: [] } }),
    });
    const unpaid = await lib.verifySession(SESSION, created * 1000);
    assert.equal(unpaid.http, 403);
    assert.equal(unpaid.code, 'unpaid');
    assert.equal(unpaid.error, 'This checkout is not paid.');
  } finally {
    if (previousKey === undefined) delete process.env.STRIPE_SECRET_KEY;
    else process.env.STRIPE_SECRET_KEY = previousKey;
    global.fetch = previousFetch;
  }
});

test('pro alerts has no Stripe buy link', () => {
  const banned = '28EeVd6gigj91n54Wy6Ri01';
  const pages = fs.readdirSync(root).filter((name) => name.endsWith('.html'));
  pages.push('js/site.js');
  for (const rel of pages) {
    const source = fs.readFileSync(path.join(root, rel), 'utf8');
    assert.equal(source.includes(banned), false, rel);
    assert.equal(source.includes('buy.stripe.com/' + banned), false, rel);
  }
  const pro = fs.readFileSync(path.join(root, 'pro-alerts.html'), 'utf8');
  assert.equal(pro.includes('buy.stripe.com'), false);
  assert.match(pro, /coming soon/i);
  assert.match(pro, /cashpark-ml-form/);
});
