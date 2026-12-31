(function () {
  var id = 'G-Y2R28WTX2X';
  if (window.__cashparkGtagLoaded) return;
  window.__cashparkGtagLoaded = true;
  window.dataLayer = window.dataLayer || [];
  function gtag(){ dataLayer.push(arguments); }
  window.gtag = gtag;
  var s = document.createElement('script');
  s.async = true;
  s.src = 'https://www.googletagmanager.com/gtag/js?id=' + id;
  document.head.appendChild(s);
  gtag('js', new Date());
  gtag('config', id);
})();

async function loadRates(){
  const res = await fetch('data/rates.json', {cache:'no-store'});
  if(!res.ok) throw new Error('Could not load rates.json');
  return res.json();
}
function finiteNumber(n){
  if(n==null || n==='') return null;
  const x=Number(n);
  return Number.isFinite(x) ? x : null;
}
function money(n){
  const x=finiteNumber(n);
  return x==null ? '—' : x.toLocaleString(undefined,{style:'currency',currency:'USD',maximumFractionDigits:0});
}
function money2(n){
  const x=finiteNumber(n);
  return x==null ? '—' : x.toLocaleString(undefined,{style:'currency',currency:'USD',minimumFractionDigits:2,maximumFractionDigits:2});
}
// Simple annual interest: principal times the published percent.
// Rounded to cents so binary fractions do not show up as junk.
function annualSimpleInterest(amount, ratePct){
  const a=finiteNumber(amount);
  const r=finiteNumber(ratePct);
  if(a==null || r==null) return null;
  return Math.round((a * r / 100) * 100) / 100;
}
function sortByRateDesc(rows, pick){
  const get=typeof pick==='function' ? pick : function(row){ return row[pick||'rate']; };
  return rows.slice().sort(function(a,b){
    const av=finiteNumber(get(a));
    const bv=finiteNumber(get(b));
    return (bv==null ? -Infinity : bv) - (av==null ? -Infinity : av);
  });
}
function pct(n){
  const x=finiteNumber(n);
  if(x==null) return '—';
  // Keep a third decimal when the source has one (auction investment rates).
  // Two-decimal quotes stay two decimals: 3.9 -> 3.90, 4.64 -> 4.64.
  let s=(Math.round((x + Number.EPSILON) * 1000) / 1000).toFixed(3);
  if(s.endsWith('0')) s=s.slice(0, -1);
  return s+'%';
}
function esc(s){return String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function link(url,label){
  if(!url) return '—';
  return `<a href="${esc(url)}" rel="noopener noreferrer" target="_blank">${esc(label)||'source'}</a>`;
}
// Open-account buttons. data-affiliate-slot stays so an approved program can
// replace the URL later. Until then each button is a direct link to the
// issuer's own product page, and the site earns nothing from it.
function affiliateSlotId(row){
  const name=((row&&(row.name||row.affiliateName||row.label))||'').toLowerCase();
  if(!name) return null;
  if(/fdic|national average/.test(name)) return null;
  if(/\bally\b/.test(name)) return 'ally';
  if(/\bsofi\b/.test(name)) return 'sofi';
  if(/\bmarcus\b/.test(name)) return 'marcus';
  if(/\bsynchrony\b/.test(name)) return 'synchrony';
  if(/\bbread\b/.test(name)) return 'bread';
  if(/sallie mae/.test(name)) return 'sallie-mae';
  if(/popular direct/.test(name)) return 'popular-direct';
  if(/\bforbright\b/.test(name)) return 'forbright';
  if(/\bhappen\b/.test(name)) return 'happen';
  return null;
}
function affiliateDirect(row){
  const id=affiliateSlotId(row);
  if(!id) return null;
  const name=((row&&(row.name||row.affiliateName||row.label))||'').toLowerCase();
  const cd=/no[- ]?penalty|\bcd\b/.test(name);
  const pages={
    ally: cd
      ? ['Ally','https://www.ally.com/bank/no-penalty-cd/']
      : ['Ally','https://www.ally.com/bank/online-savings-account/'],
    sofi: ['SoFi','https://www.sofi.com/banking/high-yield-savings-account/'],
    marcus: cd
      ? ['Marcus','https://www.marcus.com/us/en/savings/no-penalty-cds']
      : ['Marcus','https://www.marcus.com/us/en/savings/high-yield-savings'],
    synchrony: cd
      ? ['Synchrony','https://www.synchrony.com/banking/products/cds/no-penalty']
      : ['Synchrony','https://www.synchrony.com/banking/products/high-yield-savings'],
    bread: ['Bread','https://www.breadfinancial.com/en/bread-savings.html'],
    'sallie-mae': ['Sallie Mae','https://www.salliemae.com/savings/high-yield-savings-account/'],
    'popular-direct': ['Popular Direct','https://www.populardirect.com/products/savings/'],
    forbright: ['Forbright','https://www.forbrightbank.com/personal-banking/growth-savings/'],
    happen: ['Happen','https://www.happen.com/personal-banking/savings/high-yield-savings']
  };
  const spec=pages[id];
  if(!spec) return null;
  return {id:id, bank:spec[0], url:spec[1]};
}
function affiliateCell(row){
  const dest=affiliateDirect(row);
  if(!dest) return '<span class="affiliate-none">Official source only</span>';
  return '<a class="affiliate-cta direct" href="'+esc(dest.url)+'" data-affiliate-slot="'+esc(dest.id)+'" data-affiliate-status="direct" rel="nofollow noopener" target="_blank" title="Direct link to the bank\'s own page. cashscoreboard.com earns nothing from this link.">Visit '+esc(dest.bank)+'</a>';
}
function rowHTML(cells){
  return `<tr>${cells.map(c=>{
    if(c==null || c==='') return '<td>—</td>';
    return `<td>${c}</td>`;
  }).join('')}</tr>`;
}
function rateCell(n, metric){
  const shown=pct(n);
  if(shown==='—') return '—';
  return '<span class="rate">'+shown+'</span>'+(metric ? '<span class="badge">'+esc(metric)+'</span>' : '');
}
// Rank and compare T-bills on the coupon-equivalent yield only.
// A bank discount is a different number and is not presented as that yield.
function tbillCouponYield(r){
  const n=finiteNumber(r && r.coupon_equivalent_yield_pct);
  return n==null ? null : {n, metric:'coupon equiv. yield'};
}
function tbillNumber(r){
  const coupon=tbillCouponYield(r);
  if(coupon) return coupon;
  const discount=finiteNumber(r && r.discount_pct);
  if(discount!=null) return {n:discount, metric:'bank discount'};
  return {n:null, metric:''};
}
function tbillScoreboardRow(r){
  const coupon=tbillCouponYield(r);
  if(!coupon) return null;
  return {cat:'T-bill (daily)', name:r.term||'—', rate:coupon.n, metric:coupon.metric, as_of:r.as_of||'—', url:r.source_url, src:r.source_name};
}
function tbillCalculatorOption(r){
  const coupon=tbillCouponYield(r);
  if(!coupon) return null;
  return {label:'T-bill '+(r.term||''), rate:coupon.n, metric:coupon.metric, as_of:r.as_of||'—', url:r.source_url};
}
function tbillDailyCells(r){
  return [
    esc((r && r.term) || '—'),
    rateCell(r && r.coupon_equivalent_yield_pct),
    rateCell(r && r.discount_pct),
    esc((r && r.maturity) || '—'),
    esc((r && r.as_of) || '—'),
    link(r && r.source_url, r && r.source_name)
  ];
}
function fillTable(id, rows){
  const el=document.getElementById(id);
  if(!el) return;
  const table=el.closest ? el.closest('table') : null;
  const span=(table && table.querySelectorAll('thead th').length) || (rows[0] ? rows[0].length : 5) || 5;
  el.innerHTML = rows.length ? rows.map(rowHTML).join('') : '<tr><td colspan="'+span+'" class="empty">No verified rows in the rates file.</td></tr>';
  labelTableCells(table);
}
function labelTableCells(table){
  if(!table) return;
  const tickerPage=document.body && document.body.hasAttribute('data-ticker');
  if(!tickerPage && !table.classList.contains('stack-narrow')) return;
  const heads=[...table.querySelectorAll('thead th')].map(th => (th.textContent || '').trim());
  table.querySelectorAll('tbody tr').forEach(tr => {
    [...tr.children].forEach((cell, i) => {
      if(heads[i]) cell.setAttribute('data-label', heads[i]);
    });
  });
}
function labelAllTables(){
  document.querySelectorAll('table').forEach(labelTableCells);
}
// Shown when data/rates.json cannot be loaded, so tables do not sit blank.
function ratesLoadFailed(ids){
  (ids||[]).forEach(function(id){
    const el=document.getElementById(id);
    if(!el) return;
    const table=el.closest ? el.closest('table') : null;
    const span=(table && table.querySelectorAll('thead th').length) || 5;
    el.innerHTML='<tr><td colspan="'+span+'" class="empty">Rates could not be loaded. Refresh the page, or check the linked official sources.</td></tr>';
    labelTableCells(table);
  });
}
function pagePath(){
  var p = location.pathname || '/';
  if(p.length>1 && p.endsWith('/')) p=p.slice(0,-1);
  if(p.endsWith('/index.html')) p=p.slice(0,-'/index.html'.length);
  if(p==='') p='/';
  return p;
}
function linkPath(href){
  if(!href || /^(https?:|mailto:|bitcoin:|#)/i.test(href)) return '';
  var p=href.split('#')[0];
  if(p==='' || p==='index.html' || p==='/index.html' || p==='/') return '/';
  if(!p.startsWith('/')) p='/'+p;
  if(p.endsWith('/index.html')) p=p.slice(0,-'/index.html'.length);
  if(p.length>1 && p.endsWith('/')) p=p.slice(0,-1);
  return p || '/';
}
function trackEvent(name, params){
  if(typeof window.gtag==='function') window.gtag('event', name, params||{});
}
function setActiveNav(){
  const path = pagePath();
  document.querySelectorAll('.links a').forEach(a=>{
    const href=linkPath(a.getAttribute('href')||'');
    if(href && href===path) a.classList.add('active');
  });
  document.querySelectorAll('th:not([scope])').forEach(th=>th.setAttribute('scope','col'));
  // Let keyboard users scroll wide tables: make each scroll wrapper a focusable, labelled region.
  document.querySelectorAll('div[style*="overflow"]').forEach(function(div){
    if(!div.querySelector('table') || div.hasAttribute('tabindex')) return;
    div.setAttribute('tabindex','0');
    div.setAttribute('role','region');
    let label='';
    const cap=div.querySelector('caption');
    if(cap) label=cap.textContent;
    else {
      let el=div.previousElementSibling;
      while(el && !/^H[1-4]$/.test(el.tagName)) el=el.previousElementSibling;
      const h=el || (div.closest('section,article') && div.closest('section,article').querySelector('h1,h2,h3'));
      if(h) label=h.textContent;
    }
    div.setAttribute('aria-label', (label||'Data table').trim().slice(0,80));
  });
}
function mailerLiteSubscribeUrl(action, email){
  return action
    + '?fields%5Bemail%5D=' + encodeURIComponent(email)
    + '&ml-submit=1&anticsrf=true&ajax=1';
}
function mailerLiteResult(res){
  if(res && res.success){
    return {ok:true, text:'Check your email and click the link to confirm. Check spam if you do not see it.'};
  }
  const err=(res && res.errors && res.errors.fields && res.errors.fields.email && res.errors.fields.email[0])
    || (res && res.message)
    || 'Could not subscribe. Try again.';
  return {ok:false, text:String(err)};
}
function bindWeeklySignup(form){
  form = form || document.getElementById('cashpark-ml-form');
  if(!form || form._cashparkBound) return;
  form._cashparkBound = true;
  const msg=document.getElementById('cashpark-ml-msg');
  form.addEventListener('submit', function(e){
    if(e && e.preventDefault) e.preventDefault();
    const emailInput=form.querySelector('input[name="fields[email]"]');
    const email=(emailInput && emailInput.value || '').trim();
    const btn=form.querySelector('button[type=submit]');
    if(msg){ msg.hidden=true; msg.className='msg'; }
    if(!email || email.indexOf('@')<1){
      if(msg){ msg.textContent='Please enter a valid email.'; msg.className='msg err'; msg.hidden=false; }
      return;
    }
    if(btn) btn.disabled=true;
    const doFetch=form._fetch || fetch;
    return doFetch(mailerLiteSubscribeUrl(form.action, email), {method:'GET', headers:{'Accept':'application/json'}})
      .then(function(res){
        if(!res.ok) throw new Error('HTTP '+res.status);
        return res.json();
      })
      .then(function(payload){
        const result=mailerLiteResult(payload);
        if(msg){ msg.textContent=result.text; msg.className='msg '+(result.ok?'ok':'err'); msg.hidden=false; }
        if(result.ok){
          form.reset();
          trackEvent('newsletter_signup', {method:'mailerlite'});
        }
      })
      .catch(function(){
        if(msg){ msg.textContent='Network error. Try again.'; msg.className='msg err'; msg.hidden=false; }
      })
      .then(function(){ if(btn) btn.disabled=false; });
  });
}
function loadCyberTheme(){
  // Neon theme extras (homepage ticker and top-rate readout). Only runs in the browser.
  if(!document.getElementById('rate-ticker') && !document.getElementById('splash-top')) return;
  if(document.querySelector('script[data-cyber]')) return;
  const s=document.createElement('script');
  s.src='js/cyber.js';
  s.setAttribute('data-cyber','1');
  document.body.appendChild(s);
}
var BTC_TIP = 'bc1qffs3txq2str34pdjg82xggq3u6sv0mlukax9yh';
function ensureBtcTip(){
  // Pages ship the bar in HTML. This adds it for any later page that loads site.js and forgets the markup.
  if(document.querySelector('.btc-tip')) return;
  var bar=document.createElement('div');
  bar.className='btc-tip';
  bar.setAttribute('role','note');
  bar.innerHTML='<span class="btc-tip-label">Tip in Bitcoin:</span> <a class="btc-tip-addr" href="bitcoin:'+BTC_TIP+'"><code>'+BTC_TIP+'</code></a> <button type="button" class="btc-tip-copy" data-btc="'+BTC_TIP+'">Copy</button>';
  document.body.insertBefore(bar, document.body.firstChild);
}
function bindBtcTip(){
  document.querySelectorAll('.btc-tip-copy').forEach(function(btn){
    if(btn._btcBound) return;
    btn._btcBound=true;
    btn.addEventListener('click', function(){
      var addr=btn.getAttribute('data-btc') || BTC_TIP;
      var label=btn.textContent;
      function done(){
        btn.textContent='Copied!';
        setTimeout(function(){ btn.textContent=label; }, 1200);
      }
      function fallback(){
        var ta=document.createElement('textarea');
        ta.value=addr;
        ta.setAttribute('readonly','');
        ta.style.position='fixed';
        ta.style.left='-9999px';
        document.body.appendChild(ta);
        ta.select();
        try{ document.execCommand('copy'); }catch(e){}
        ta.remove();
        done();
      }
      if(navigator.clipboard && navigator.clipboard.writeText){
        navigator.clipboard.writeText(addr).then(done).catch(fallback);
      }else{
        fallback();
      }
    });
  });
}
function dollarsPlain(n){
  const x=finiteNumber(n);
  if(x==null) return 'n/a';
  const sign=x<0?'-':'';
  const parts=Math.abs(x).toFixed(2).split('.');
  parts[0]=parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return sign+'$'+parts[0]+'.'+parts[1];
}
function renderInstantCalc(){
  const amountEl=document.getElementById('instant-amount');
  const out=document.getElementById('instant-out');
  if(!amountEl || !out) return;
  const amount=finiteNumber(amountEl.value);
  const rate=finiteNumber(amountEl.getAttribute('data-rate'));
  const name=amountEl.getAttribute('data-name')||'';
  const asof=amountEl.getAttribute('data-as-of')||'';
  if(amount==null || rate==null){ out.textContent='n/a'; return; }
  const earn=annualSimpleInterest(amount, rate);
  out.textContent=dollarsPlain(earn)+' a year at '+pct(rate)+' ('+name+', as of '+asof+'). Simple interest, before tax.';
}
function renderGlobalCalc(){
  const amountEl=document.getElementById('global-amount');
  const currencyEl=document.getElementById('global-currency');
  const out=document.getElementById('global-out');
  const dataEl=document.getElementById('global-rates-data');
  if(!amountEl || !currencyEl || !out || !dataEl) return;
  let payload;
  try{ payload=JSON.parse(dataEl.textContent); }catch(e){ out.textContent='n/a'; return; }
  const region=(payload.regions||{})[currencyEl.value];
  const amount=finiteNumber(amountEl.value);
  if(!region || amount==null){ out.textContent='n/a'; return; }
  const bill=region.bill && region.bill.value!=null ? region.bill : null;
  const policy=region.policy && region.policy.value!=null ? region.policy : null;
  const nominal=bill || policy;
  const real=region.real && region.real.value!=null ? region.real : null;
  if(!nominal){
    out.textContent='Nominal earnings: n/a. Real earnings: n/a. No official short rate is on file for this currency.';
    return;
  }
  const kind=bill ? 'short yield' : 'policy rate (no bill yield is on file)';
  const nom=annualSimpleInterest(amount, nominal.value);
  const realText=real ? dollarsPlain(annualSimpleInterest(amount, real.value))+' a year at '+pct(real.value)+' real, as of '+real.as_of : 'n/a';
  out.textContent='Nominal: '+dollarsPlain(nom)+' a year at '+pct(nominal.value)+' '+kind+', as of '+nominal.as_of+'. Real: '+realText+'.';
}
function bindCalculators(){
  const instant=document.getElementById('instant-amount');
  if(instant && !instant._calcBound){
    instant._calcBound=true;
    instant.addEventListener('input', function(){
      renderInstantCalc();
      trackEvent('calculator_use', {calculator:'us_idle_cash'});
    });
    renderInstantCalc();
  }
  const globalAmt=document.getElementById('global-amount');
  const globalCur=document.getElementById('global-currency');
  if(globalAmt && !globalAmt._calcBound){
    globalAmt._calcBound=true;
    function onGlobal(){
      renderGlobalCalc();
      trackEvent('calculator_use', {calculator:'global_cash'});
    }
    globalAmt.addEventListener('input', onGlobal);
    if(globalCur) globalCur.addEventListener('change', onGlobal);
    renderGlobalCalc();
  }
  var ppAmount=document.getElementById('pp-amount');
  var ppYear=document.getElementById('pp-year');
  if(ppAmount && !ppAmount._calcBound){
    ppAmount._calcBound=true;
    function onPurchasing(){
      if(typeof renderPurchasingPower==='function') renderPurchasingPower();
      trackEvent('calculator_use', {calculator:'purchasing_power'});
    }
    ppAmount.addEventListener('input', onPurchasing);
    if(ppYear) ppYear.addEventListener('change', onPurchasing);
    if(typeof renderPurchasingPower==='function') renderPurchasingPower();
  }
  ['amount','current','compare'].forEach(function(id){
    const el=document.getElementById(id);
    if(!el || el._calcTrack) return;
    el._calcTrack=true;
    el.addEventListener('input', function(){ trackEvent('calculator_use', {calculator:'compare'}); });
  });
}
function bindTracking(){
  if(document.documentElement._cashTrack) return;
  document.documentElement._cashTrack=true;
  document.addEventListener('click', function(e){
    const el=e.target && e.target.closest ? e.target.closest('a,button') : null;
    if(!el) return;
    const href=el.getAttribute('href')||'';
    if(el.classList.contains('btc-tip-copy') || href.indexOf('bitcoin:')===0 || el.id==='tip'){
      trackEvent('tip_click', {href:href||'copy'});
      return;
    }
    if(/buy\.stripe\.com/i.test(href) || el.classList.contains('buy-btn')){
      trackEvent('begin_checkout', {href:href});
      return;
    }
    if(/^https?:/i.test(href) && href.indexOf('cashscoreboard.com')===-1 && href.indexOf(location.host)===-1){
      trackEvent('outbound_click', {href:href});
    }
  });
}
function bindEmbedCopy(){
  document.querySelectorAll('[data-copy-embed]').forEach(function(btn){
    if(btn._embedBound) return;
    btn._embedBound=true;
    btn.addEventListener('click', function(){
      var id=btn.getAttribute('data-copy-embed');
      var box=id ? document.getElementById(id) : null;
      var text=box ? (box.value || box.textContent || '') : '';
      var label=btn.textContent;
      function done(){
        btn.textContent='Copied!';
        setTimeout(function(){ btn.textContent=label; }, 1200);
      }
      function fallback(){
        if(!box) return;
        box.focus();
        box.select();
        try{ document.execCommand('copy'); }catch(e){}
        done();
      }
      trackEvent('embed_copy', {format:id || 'embed'});
      if(navigator.clipboard && navigator.clipboard.writeText && text){
        navigator.clipboard.writeText(text).then(done).catch(fallback);
      }else{
        fallback();
      }
    });
  });
}
function boot(){
  ensureBtcTip();
  bindBtcTip();
  setActiveNav();
  bindWeeklySignup();
  bindCalculators();
  bindTracking();
  bindEmbedCopy();
  loadCyberTheme();
  labelAllTables();
}
document.addEventListener('DOMContentLoaded', boot);

function dailyBillSourcePhrase(data){
  const rows=(data && data.tbills_daily) || [];
  const urls=rows.map(function(r){ return String((r && r.source_url) || ''); }).join('\n');
  const json=urls.indexOf('current.json') !== -1;
  const xml=urls.indexOf('pages/xml') !== -1;
  if(json && !xml) return 'the Treasury JSON API';
  if(xml && !json) return 'the Treasury XML feed';
  return 'U.S. Treasury daily bill rates';
}
async function refreshTBillsLive(data){
  // TreasuryDirect does not send Access-Control-Allow-Origin, and its records
  // use competitiveAuctionCloseDate rather than auctionDate. A browser fetch
  // fails and would also stamp a null date, so the page keeps the file.
  const el=document.getElementById('tbill-live-status');
  if(!el) return data;
  const daily=data && data.tbills_refreshed_at_et;
  el.textContent = daily
    ? 'Daily yields were refreshed from '+dailyBillSourcePhrase(data)+' at '+daily+'. Auction dates are the competitive close dates stored with those rows. This page does not re-fetch TreasuryDirect in the browser.'
    : 'Daily yields and auction rows are the Treasury snapshots stored in the rates file.';
  el.className='small muted';
  return data;
}

(function addProductLinks(){
  function go(){
    var nav = document.querySelector('header nav.links');
    if(nav){
      var disc = Array.from(nav.querySelectorAll('a')).find(function(a){
        return /disclosures\.html/i.test(a.getAttribute('href')||'');
      });
      function make(href, label, key){
        var a = document.createElement('a');
        a.href = href;
        a.textContent = label;
        a.setAttribute('data-nav', key);
        return a;
      }
      function ensure(href, label, key){
        if(nav.querySelector('[data-nav="'+key+'"]')) return;
        var a = make(href, label, key);
        if(disc) nav.insertBefore(a, disc);
        else nav.appendChild(a);
      }
      ensure('cash-planner.html', 'Planner', 'planner');
      ensure('tbill-ladder-guide.html', 'T-bill guide', 'tbill-guide');
      ensure('budget-templates.html', 'Templates', 'budget-templates');
    }
    var footer = document.querySelector('footer');
    if(footer){
      if(!footer.querySelector('[data-footer="products"]')){
        var p = document.createElement('p');
        p.setAttribute('data-footer', 'products');
        p.innerHTML = '<a href="cash-planner.html">Cash planner spreadsheet</a> · <a href="tbill-ladder-guide.html">T-bill ladder guide</a> · <a href="budget-templates.html">Budget templates</a>';
        footer.appendChild(p);
      }
      if(!footer.querySelector('[data-footer="tip"]')){
        var tip = document.createElement('p');
        tip.setAttribute('data-footer', 'tip');
        tip.innerHTML = '<a href="support.html">Tip jar / Buy me a coffee</a>.';
        footer.appendChild(tip);
      }
    }
  }
  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go);
  else go();
})();
