'use strict';

const fs = require('fs');
const path = require('path');
const catalog = require('./catalog.json');

const FILE_DIR = path.join(__dirname, '_files');
const DOWNLOAD_TTL_MS = 72 * 60 * 60 * 1000;

function sendText(res, status, message) {
  res.statusCode = status;
  res.setHeader('Content-Type', 'text/plain; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Robots-Tag', 'noindex, nofollow');
  res.end(message);
}

function sendJson(res, status, body) {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Robots-Tag', 'noindex, nofollow');
  res.end(JSON.stringify(body));
}

function sessionIdFrom(req) {
  const url = new URL(req.url, 'https://localhost');
  return url.searchParams.get('session_id') || '';
}

function isValidSessionId(sessionId) {
  return /^cs_(test|live)_[A-Za-z0-9]+$/.test(sessionId) && sessionId.length >= 20 && sessionId.length <= 255;
}

function isDownloadExpired(createdSeconds, nowMs) {
  if (typeof createdSeconds !== 'number' || !Number.isFinite(createdSeconds)) return false;
  return nowMs - createdSeconds * 1000 > DOWNLOAD_TTL_MS;
}

function matchSku(session) {
  const items = (session.line_items && session.line_items.data) || [];
  const products = catalog.products || {};
  for (const sku of Object.keys(products)) {
    const meta = products[sku];
    const hit = items.some(function (item) {
      const price = item.price || {};
      return price.id === meta.price_id || price.product === meta.product_id;
    });
    if (hit) return sku;
  }
  return null;
}

function entitlementFor(sku) {
  const product = (catalog.products || {})[sku] || null;
  const delivery = (catalog.delivery || {})[sku] || null;
  return {
    ok: true,
    http: 200,
    code: 'ok',
    sku: sku,
    name: (delivery && delivery.title) || (product && product.name) || null,
    filename: (delivery && delivery.filename) || null,
    content_type: (delivery && delivery.content_type) || null,
    summary: (delivery && delivery.summary) || null,
    success_path: (delivery && delivery.success_path) || null,
  };
}

async function verifySession(sessionId, nowMs) {
  const now = typeof nowMs === 'number' ? nowMs : Date.now();
  if (!isValidSessionId(sessionId)) {
    return { ok: false, http: 400, code: 'invalid_session', error: 'Missing or invalid checkout session.' };
  }
  const key = process.env.STRIPE_SECRET_KEY;
  if (!key) {
    return { ok: false, http: 503, code: 'config', error: 'Download is not configured yet.' };
  }
  let session;
  try {
    const stripeRes = await fetch(
      'https://api.stripe.com/v1/checkout/sessions/' + encodeURIComponent(sessionId) + '?expand[]=line_items',
      { headers: { Authorization: 'Bearer ' + key } }
    );
    if (!stripeRes.ok) {
      return { ok: false, http: 403, code: 'verify_failed', error: 'Unable to verify payment.' };
    }
    session = await stripeRes.json();
  } catch (err) {
    return { ok: false, http: 503, code: 'unavailable', error: 'Unable to verify payment.' };
  }
  if (!session || session.payment_status !== 'paid') {
    return { ok: false, http: 403, code: 'unpaid', error: 'This checkout is not paid.' };
  }
  if (isDownloadExpired(session.created, now)) {
    return { ok: false, http: 403, code: 'expired', error: 'This download link has expired.' };
  }
  const sku = matchSku(session);
  if (!sku) {
    return { ok: false, http: 403, code: 'unknown_product', error: 'This checkout is not for a cashscoreboard.com download.' };
  }
  return entitlementFor(sku);
}

function readEntitledFile(filename) {
  if (typeof filename !== 'string' || !filename || filename !== path.basename(filename)) {
    throw new Error('bad filename');
  }
  return fs.readFileSync(path.join(FILE_DIR, filename));
}

module.exports = {
  sendText,
  sendJson,
  sessionIdFrom,
  isValidSessionId,
  isDownloadExpired,
  DOWNLOAD_TTL_MS,
  verifySession,
  readEntitledFile,
  catalog,
};
