'use strict';

const { sendText, sessionIdFrom, verifySession, readEntitledFile, catalog } = require('./_lib');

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
  if (result.sku !== 'planner' && result.sku !== 'bundle') {
    sendText(res, 403, 'This checkout is not for the Cash Planner spreadsheet.');
    return;
  }
  const filename = catalog.delivery.planner.filename;
  let data;
  try {
    data = readEntitledFile(filename);
  } catch (err) {
    sendText(res, 500, 'The file is temporarily unavailable.');
    return;
  }
  res.statusCode = 200;
  res.setHeader('Content-Type', 'application/zip');
  res.setHeader('Content-Disposition', 'attachment; filename="' + filename + '"');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Robots-Tag', 'noindex, nofollow');
  res.end(data);
};
