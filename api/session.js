'use strict';

const { sendJson, sessionIdFrom, verifySession } = require('./_lib');

module.exports = async (req, res) => {
  res.setHeader('X-Robots-Tag', 'noindex, nofollow');
  if (req.method !== 'GET') {
    sendJson(res, 405, { ok: false, error: 'Method not allowed.', code: 'method' });
    return;
  }
  const result = await verifySession(sessionIdFrom(req));
  const body = {
    ok: !!result.ok,
    code: result.code || (result.ok ? 'ok' : 'error'),
    error: result.error || null,
    sku: result.sku || null,
    name: result.name || null,
    filename: result.filename || null,
    summary: result.summary || null,
    success_path: result.success_path || null,
  };
  sendJson(res, result.ok ? 200 : result.http, body);
};
