/* cashscoreboard.com neon theme helpers. Loaded by site.js after DOMContentLoaded.
   Builds the homepage live-rate ticker and top-rate readout from data/rates.json.
   No libraries. Honors prefers-reduced-motion. Uses helpers from site.js (loadRates, pct, esc, sortByRateDesc, finiteNumber, tbillScoreboardRow). */
(function(){
  'use strict';
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var ticker = document.getElementById('rate-ticker');
  var topEl = document.getElementById('splash-top');
  if(!ticker && !topEl) return;
  if(typeof loadRates !== 'function' || typeof pct !== 'function') return;

  function collect(data){
    var rows = [];
    (data.brokerage_sweeps||[]).forEach(function(r){ rows.push({k:'Sweep', name:r.name, rate:r.rate_pct}); });
    (data.money_market_funds||[]).forEach(function(r){ rows.push({k:'MMF', name:r.ticker || r.name, rate:r.rate_pct}); });
    (data.tbills_daily||[]).forEach(function(r){ var t = tbillScoreboardRow(r); if(t) rows.push({k:'T-bill', name:t.name, rate:t.rate}); });
    (data.hysa||[]).forEach(function(r){ rows.push({k:/national/i.test(r.metric||'') ? 'Benchmark' : 'HYSA', name:r.name, rate:r.rate_pct}); });
    (data.no_penalty_cds||[]).forEach(function(r){ rows.push({k:'CD', name:r.name, rate:r.rate_pct}); });
    return sortByRateDesc(rows.filter(function(r){ return finiteNumber(r.rate) != null; }), function(r){ return r.rate; });
  }

  function countUp(el, target){
    var finalText = pct(target);
    if(reduce || !window.requestAnimationFrame){ el.textContent = finalText; return; }
    var start = null, dur = 1100;
    function step(ts){
      if(start == null) start = ts;
      var t = Math.min(1, (ts - start) / dur);
      var eased = 1 - Math.pow(1 - t, 3);
      el.textContent = t < 1 ? (target * eased).toFixed(2) + '%' : finalText;
      if(t < 1) window.requestAnimationFrame(step);
    }
    window.requestAnimationFrame(step);
  }

  loadRates().then(function(data){
    var rows = collect(data);
    if(!rows.length){ if(ticker) ticker.hidden = true; return; }
    if(topEl){
      var best = rows[0];
      var big = topEl.querySelector('.big');
      var who = topEl.querySelector('.who');
      if(who) who.textContent = best.k + ' · ' + best.name;
      if(big) countUp(big, Number(best.rate));
      topEl.hidden = false;
    }
    if(ticker){
      var items = rows.slice(0, 14).map(function(r){
        return '<li><span class="k">' + esc(r.k) + '</span>' + esc(r.name) + '<span class="r">' + esc(pct(r.rate)) + '</span></li>';
      }).join('');
      var track = ticker.querySelector('.ticker-track');
      // Second copy makes the loop seamless; it is hidden from screen readers.
      track.innerHTML = '<ul class="ticker-list">' + items + '</ul><ul class="ticker-list" aria-hidden="true">' + items + '</ul>';
      ticker.hidden = false;
    }
  }).catch(function(){ if(ticker) ticker.hidden = true; });
})();
