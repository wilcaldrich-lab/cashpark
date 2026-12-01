'use strict';

const { sendText, sessionIdFrom, verifySession, readEntitledFile } = require('./_lib');

module.exports = async (req, res) => {
  res.setHeader('X-Robots-Tag', 'noindex, nofollow');
  if (req.method !== 'GET') {
    sendText(res, 405, 'Method not allowed.');
    return;
  }
  const result = await verifySession(sessionIdFrom(req));
  if (!result.ok) {
    sendText(res, result.http, result.error);
    return;
  }
  if (!result.filename) {
    sendText(res, 403, result.summary || 'This checkout does not include a file download.');
    return;
  }
  let data;
  try {
    data = readEntitledFile(result.filename);
  } catch (err) {
    sendText(res, 500, 'The file is temporarily unavailable.');
    return;
  }
  res.statusCode = 200;
  res.setHeader('Content-Type', result.content_type || 'application/octet-stream');
  res.setHeader('Content-Disposition', 'attachment; filename="' + result.filename + '"');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Robots-Tag', 'noindex, nofollow');
  res.end(data);
};
