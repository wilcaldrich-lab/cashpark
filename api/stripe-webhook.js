'use strict';
// Stripe -> MailerLite sync for Neon rate alerts.
// checkout.session.completed for the neon-alerts product: upsert the buyer into the
//   "cashscoreboard.com Weekly" group with field neon_alerts = chosen tier.
// customer.subscription.deleted (and unpaid/canceled updates): clear neon_alerts.
// Needs STRIPE_WEBHOOK_SECRET, STRIPE_SECRET_KEY and MAILERLITE_API_KEY. Without them it
// answers 503 and changes nothing. It never sends email itself.
const crypto = require('crypto');
const { catalog } = require('./_lib');

const TOLERANCE_S = 300;
const AUD = catalog.alerts_audience || {};
const TIERS = AUD.tiers || ['sensitive', 'standard', 'big-moves'];

function verifySignature(raw, header, secret, nowS) {
  if (!header || !secret) return false;
  const parts = {};
  String(header).split(',').forEach((kv) => {
    const i = kv.indexOf('=');
    if (i > 0) { const k = kv.slice(0, i).trim(); (parts[k] = parts[k] || []).push(kv.slice(i + 1).trim()); }
  });
  const t = Number((parts.t || [])[0]);
  if (!Number.isFinite(t) || Math.abs((nowS || Math.floor(Date.now() / 1000)) - t) > TOLERANCE_S) return false;
  const expected = crypto.createHmac('sha256', secret).update(t + '.' + raw, 'utf8').digest('hex');
  return (parts.v1 || []).some((sig) => sig.length === expected.length && crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expected)));
}

function tierFrom(session) {
  const f = (session.custom_fields || []).find((x) => x && x.key === (AUD.checkout_custom_field_key || 'alertsensitivity'));
  let v = f && f.dropdown && f.dropdown.value;
  // Stripe dropdown values must be alphanumeric, so the Payment Link sends "bigmoves".
  if (v === 'bigmoves') v = 'big-moves';
  return TIERS.includes(v) ? v : (AUD.default_tier || 'standard');
}

function isAlertsSession(session) {
  const meta = catalog.products['neon-alerts'] || {};
  const items = (session.line_items && session.line_items.data) || [];
  return items.some((it) => it.price && (it.price.product === meta.product_id || it.price.id === meta.price_id || it.price.id === meta.price_id_yearly));
}

async function stripeGet(path, key, f) {
  const res = await (f || fetch)('https://api.stripe.com/v1/' + path, { headers: { Authorization: 'Bearer ' + key } });
  if (!res.ok) throw new Error('stripe ' + res.status);
  return res.json();
}

async function mlUpsert(email, fields, groups, key, f) {
  const body = { email: email, fields: fields };
  if (groups) body.groups = groups;
  const res = await (f || fetch)('https://connect.mailerlite.com/api/subscribers', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error('mailerlite ' + res.status);
  return res.json();
}

async function handleEvent(event, env, f) {
  const sk = env.STRIPE_SECRET_KEY, mk = env.MAILERLITE_API_KEY;
  const obj = (event.data && event.data.object) || {};
  if (event.type === 'checkout.session.completed') {
    const session = await stripeGet('checkout/sessions/' + encodeURIComponent(obj.id) + '?expand[]=line_items', sk, f);
    if (!isAlertsSession(session)) return { action: 'ignored', reason: 'not neon-alerts' };
    if (session.payment_status !== 'paid' && session.status !== 'complete') return { action: 'ignored', reason: 'not paid' };
    const email = session.customer_details && session.customer_details.email;
    if (!email) return { action: 'ignored', reason: 'no email' };
    const tier = tierFrom(session);
    await mlUpsert(email, { [AUD.field || 'neon_alerts']: tier }, [AUD.mailerlite_group_id], mk, f);
    return { action: 'subscribed', tier: tier };
  }
  const ended = event.type === 'customer.subscription.deleted' ||
    (event.type === 'customer.subscription.updated' && ['canceled', 'unpaid', 'incomplete_expired'].includes(obj.status));
  if (ended) {
    const items = (obj.items && obj.items.data) || [];
    const meta = catalog.products['neon-alerts'] || {};
    if (!items.some((it) => it.price && it.price.product === meta.product_id)) return { action: 'ignored', reason: 'not neon-alerts' };
    const customer = await stripeGet('customers/' + encodeURIComponent(obj.customer), sk, f);
    if (!customer.email) return { action: 'ignored', reason: 'no email' };
    await mlUpsert(customer.email, { [AUD.field || 'neon_alerts']: '' }, null, mk, f);
    return { action: 'unsubscribed_from_alerts' };
  }
  return { action: 'ignored', reason: 'event type' };
}

function readRaw(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    req.on('data', (c) => chunks.push(Buffer.isBuffer(c) ? c : Buffer.from(c)));
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

async function handler(req, res) {
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Robots-Tag', 'noindex, nofollow');
  const send = (code, body) => { res.statusCode = code; res.end(JSON.stringify(body)); };
  if (req.method !== 'POST') return send(405, { ok: false, error: 'Method not allowed.' });
  const env = process.env;
  if (!env.STRIPE_WEBHOOK_SECRET || !env.STRIPE_SECRET_KEY || !env.MAILERLITE_API_KEY) return send(503, { ok: false, error: 'Alerts sync is not configured.' });
  const raw = await readRaw(req);
  if (!verifySignature(raw, req.headers['stripe-signature'], env.STRIPE_WEBHOOK_SECRET)) return send(400, { ok: false, error: 'Bad signature.' });
  let event;
  try { event = JSON.parse(raw); } catch (e) { return send(400, { ok: false, error: 'Bad JSON.' }); }
  try {
    const out = await handleEvent(event, env);
    return send(200, { ok: true, ...out });
  } catch (e) {
    return send(500, { ok: false, error: 'Sync failed; Stripe will retry.' });
  }
}

module.exports = handler;
module.exports.verifySignature = verifySignature;
module.exports.handleEvent = handleEvent;
module.exports.tierFrom = tierFrom;
