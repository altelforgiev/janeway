/* BTE back-office: follow the public site's dark-theme choice (JAN-14).
 * Same localStorage key as the public BTE theme: 'theme' = 'dark-theme' | 'light-theme' | 'system'.
 * Missing key or 'system' follows prefers-color-scheme.
 * 1) runs synchronously in <head>: sets html.bte-admin-dark before first paint (no flash);
 * 2) injects a small toggle button into the top bar (no template change needed).
 * Remove the one <script> line from admin/core/base.html to disable. */
(function () {
  var KEY = 'theme', DARK = 'dark-theme', LIGHT = 'light-theme', CLS = 'bte-admin-dark';
  var root = document.documentElement;
  function stored() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function systemDark() {
    try { return window.matchMedia('(prefers-color-scheme: dark)').matches; } catch (e) { return false; }
  }
  function resolvedDark(saved) {
    if (saved === DARK) return true;
    if (saved === LIGHT) return false;
    return systemDark();
  }
  function apply(dark) {
    root.classList.toggle(CLS, dark);
    var b = document.getElementById('bte-admin-theme-toggle');
    if (b) { b.setAttribute('aria-pressed', dark ? 'true' : 'false'); b.title = dark ? 'Switch to light theme' : 'Switch to dark theme'; }
  }
  apply(resolvedDark(stored()));

  window.addEventListener('storage', function (e) { if (e.key === KEY) apply(resolvedDark(e.newValue)); });
  try {
    var mq = window.matchMedia('(prefers-color-scheme: dark)');
    var onMq = function () {
      var s = stored();
      if (s !== DARK && s !== LIGHT) apply(resolvedDark(s));
    };
    if (mq.addEventListener) mq.addEventListener('change', onMq);
    else if (mq.addListener) mq.addListener(onMq);
  } catch (e) {}

  function init() {
    var header = document.querySelector('header.main-header');
    if (!header || document.getElementById('bte-admin-theme-toggle')) return;
    var b = document.createElement('button');
    b.type = 'button'; b.id = 'bte-admin-theme-toggle';
    b.setAttribute('aria-label', 'Dark theme');
    b.setAttribute('aria-pressed', root.classList.contains(CLS) ? 'true' : 'false');
    b.title = root.classList.contains(CLS) ? 'Switch to light theme' : 'Switch to dark theme';
    b.innerHTML = '<svg aria-hidden="true" focusable="false" width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';
    b.addEventListener('click', function () {
      var dark = !root.classList.contains(CLS);
      try { localStorage.setItem(KEY, dark ? DARK : LIGHT); } catch (e) {}
      apply(dark);
    });
    header.appendChild(b);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
