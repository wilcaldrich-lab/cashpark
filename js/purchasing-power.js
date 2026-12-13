/* Purchasing-power math for series CUUR0000SA0.
   Indexes stay the strings BLS published. Ratios use integer half-up rounding.
   Nominal interest is simple (amount times the published percent), rounded to cents. */
(function (root) {
  function indexParts(value) {
    var s = String(value).trim();
    var neg = s.charAt(0) === '-';
    if (neg) s = s.slice(1);
    var bits = s.split('.');
    var frac = bits[1] || '';
    return {
      num: BigInt(bits[0] + frac) * (neg ? -1n : 1n),
      scale: 10n ** BigInt(frac.length)
    };
  }
  function divRound(n, d) {
    if (d < 0n) { n = -n; d = -d; }
    var neg = n < 0n;
    if (neg) n = -n;
    var q = n / d;
    var r = n % d;
    if (r * 2n >= d) q += 1n;
    return neg ? -q : q;
  }
  function amountCents(amount) {
    var n = Number(amount);
    if (!Number.isFinite(n) || n < 0) return null;
    return divRound(BigInt(Math.round(n * 1000)), 10n);
  }
  function dollars(cents) {
    var neg = cents < 0n;
    var abs = neg ? -cents : cents;
    var whole = (abs / 100n).toString();
    var frac = (abs % 100n).toString().padStart(2, '0');
    whole = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    return (neg ? '-$' : '$') + whole + '.' + frac;
  }
  function percentHundredths(num, den) {
    return divRound(num * 10000n, den);
  }
  function formatHundredths(h) {
    var neg = h < 0n;
    var abs = neg ? -h : h;
    var whole = (abs / 100n).toString();
    var frac = (abs % 100n).toString().padStart(2, '0');
    return (neg ? '-' : '') + whole + '.' + frac + '%';
  }
  function rateParts(rate) {
    var s = String(rate).trim();
    var neg = s.charAt(0) === '-';
    if (neg) s = s.slice(1);
    var bits = s.split('.');
    var frac = bits[1] || '';
    return {
      num: BigInt(bits[0] + frac) * (neg ? -1n : 1n),
      den: (10n ** BigInt(frac.length)) * 100n
    };
  }
  function historical(amount, startIndex, latestIndex) {
    var cents = amountCents(amount);
    if (cents == null || startIndex == null || latestIndex == null) return null;
    var start = indexParts(startIndex);
    var latest = indexParts(latestIndex);
    if (start.num <= 0n || latest.num <= 0n) return null;
    var power = divRound(cents * start.num * latest.scale, start.scale * latest.num);
    var needed = divRound(cents * latest.num * start.scale, latest.scale * start.num);
    var cumul = percentHundredths(latest.num * start.scale - start.num * latest.scale, latest.scale * start.num);
    return { power: power, needed: needed, cumul: cumul };
  }
  function nominalCents(amount, rate) {
    var cents = amountCents(amount);
    if (cents == null || rate == null || rate === '') return null;
    var r = rateParts(rate);
    return divRound(cents * r.num, r.den);
  }
  function realYear(amount, rate, latestIndex, priorIndex) {
    var cents = amountCents(amount);
    if (cents == null || latestIndex == null || priorIndex == null) return null;
    var earned = rate == null || rate === '' ? 0n : nominalCents(amount, rate);
    if (earned == null) return null;
    var latest = indexParts(latestIndex);
    var prior = indexParts(priorIndex);
    if (latest.num <= 0n || prior.num <= 0n) return null;
    var ending = cents + earned;
    var real = divRound(ending * prior.num * latest.scale, prior.scale * latest.num);
    return {
      nominal: earned,
      drag: ending - real,
      change: real - cents
    };
  }
  function findAnnual(data, year) {
    var rows = (data && data.annual) || [];
    for (var i = 0; i < rows.length; i++) {
      if (String(rows[i].year) === String(year)) return rows[i];
    }
    return null;
  }
  function renderPurchasingPower() {
    var dataEl = document.getElementById('pp-data');
    var amountEl = document.getElementById('pp-amount');
    var yearEl = document.getElementById('pp-year');
    if (!dataEl || !amountEl || !yearEl) return;
    var data;
    try { data = JSON.parse(dataEl.textContent); } catch (e) { return; }
    var amount = amountEl.value;
    var year = yearEl.value;
    var row = findAnnual(data, year);
    var latest = data.latest_monthly || {};
    var prior = data.prior_monthly || {};
    var hist = row ? historical(amount, row.index, latest.index) : null;
    var zero = realYear(amount, '0', latest.index, prior && prior.index);
    var bill = data.tbill && data.tbill.rate != null ? realYear(amount, data.tbill.rate, latest.index, prior && prior.index) : null;
    function put(id, text) {
      var el = document.getElementById(id);
      if (el) el.textContent = text;
    }
    var when = latest.label || 'the latest month';
    if (!hist) {
      put('pp-power', 'n/a');
      put('pp-cumul', 'n/a');
      put('pp-needed', 'n/a');
    } else {
      put('pp-power', dollars(hist.power) + ' of buying power in ' + when + '. Indexes: ' + row.index + ' (' + year + ' annual average) and ' + latest.index + ' (' + when + ').');
      put('pp-cumul', formatHundredths(hist.cumul) + ' cumulative CPI-U change from the ' + year + ' annual average to ' + when + '.');
      put('pp-needed', dollars(hist.needed) + ' in ' + when + ' matches the buying power of ' + dollars(amountCents(amount)) + ' in ' + year + '.');
    }
    function putReal(prefix, result) {
      if (!result) {
        put(prefix + '-nominal', 'n/a');
        put(prefix + '-drag', 'n/a');
        put(prefix + '-real', 'n/a');
        return;
      }
      put(prefix + '-nominal', dollars(result.nominal));
      put(prefix + '-drag', dollars(result.drag));
      put(prefix + '-real', dollars(result.change));
    }
    putReal('pp-zero', zero);
    putReal('pp-bill', bill);
  }
  function fragments(data, amount, year) {
    var latest = data.latest_monthly || {};
    var prior = data.prior_monthly || {};
    var row = findAnnual(data, year);
    var hist = row ? historical(amount, row.index, latest.index) : null;
    var zero = realYear(amount, '0', latest.index, prior && prior.index);
    var bill = data.tbill && data.tbill.rate != null ? realYear(amount, String(data.tbill.rate), latest.index, prior && prior.index) : null;
    var when = latest.label || 'the latest month';
    var cents = amountCents(amount);
    var yoy = (latest.index && prior && prior.index) ? historical(100, prior.index, latest.index) : null;
    return {
      power: hist ? dollars(hist.power) + ' of buying power in ' + when + '. Indexes: ' + row.index + ' (' + year + ' annual average) and ' + latest.index + ' (' + when + ').' : 'n/a',
      powerDollars: hist ? dollars(hist.power) : 'n/a',
      cumul: hist ? formatHundredths(hist.cumul) + ' cumulative CPI-U change from the ' + year + ' annual average to ' + when + '.' : 'n/a',
      cumulPct: hist ? formatHundredths(hist.cumul) : 'n/a',
      needed: hist ? dollars(hist.needed) + ' in ' + when + ' matches the buying power of ' + dollars(cents) + ' in ' + year + '.' : 'n/a',
      neededDollars: hist ? dollars(hist.needed) : 'n/a',
      zeroNominal: zero ? dollars(zero.nominal) : 'n/a',
      zeroDrag: zero ? dollars(zero.drag) : 'n/a',
      zeroReal: zero ? dollars(zero.change) : 'n/a',
      billNominal: bill ? dollars(bill.nominal) : 'n/a',
      billDrag: bill ? dollars(bill.drag) : 'n/a',
      billReal: bill ? dollars(bill.change) : 'n/a',
      yoy: yoy ? formatHundredths(yoy.cumul) : 'n/a'
    };
  }
  var api = {
    historical: historical,
    realYear: realYear,
    dollars: dollars,
    formatHundredths: formatHundredths,
    amountCents: amountCents,
    fragments: fragments,
    renderPurchasingPower: renderPurchasingPower
  };
  root.renderPurchasingPower = renderPurchasingPower;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
if (typeof require !== 'undefined' && require.main === module) {
  const fs = require('fs');
  const payload = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const api = module.exports;
  const years = payload.annual.map(function (row) { return String(row.year); });
  const start = years[0];
  const out = { start: start, figures: api.fragments(payload, 10000, start), rows: [] };
  (payload.milestones || []).forEach(function (year) {
    const fig = api.fragments(payload, 10000, year);
    const row = payload.annual.find(function (item) { return String(item.year) === String(year); });
    out.rows.push({
      year: String(year),
      index: row ? row.index : 'n/a',
      power: fig.powerDollars,
      needed: fig.neededDollars,
      cumul: fig.cumulPct
    });
  });
  process.stdout.write(JSON.stringify(out));
}
