/* Lightweight badge. Inserts an iframe to embed-card.html on this host. No other libraries. */
(function () {
  var script = document.currentScript;
  if (!script) return;
  var theme = script.getAttribute('data-theme') || 'dark';
  var size = script.getAttribute('data-size') || 'full';
  var origin = '';
  try { origin = new URL(script.src, location.href).origin; } catch (e) { origin = 'https://cashscoreboard.com'; }
  var frame = document.createElement('iframe');
  frame.title = 'cashscoreboard.com live cash yield';
  frame.loading = 'lazy';
  frame.setAttribute('referrerpolicy', 'no-referrer-when-downgrade');
  frame.src = origin + '/embed-card.html?theme=' + encodeURIComponent(theme) + '&size=' + encodeURIComponent(size);
  frame.style.border = '0';
  frame.style.maxWidth = '100%';
  frame.style.width = size === 'compact' ? '320px' : '440px';
  frame.style.height = size === 'compact' ? '220px' : '320px';
  frame.style.background = 'transparent';
  script.insertAdjacentElement('afterend', frame);
})();
