(function () {
  'use strict';

  var root = document.getElementById('bte-article-metrics');
  if (!root) {
    return;
  }

  var shown = { dimensions: false, altmetric: false };
  var settled = { dimensions: false, altmetric: false };

  function visible(el) {
    if (!el) {
      return false;
    }
    if (el.classList.contains('altmetric-hidden')) {
      return false;
    }
    var style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden') {
      return false;
    }
    return el.offsetWidth > 0 || el.offsetHeight > 0 || el.childElementCount > 0;
  }

  function apply() {
    if (shown.dimensions || shown.altmetric) {
      root.hidden = false;
      root.removeAttribute('hidden');
    } else if (settled.dimensions && settled.altmetric) {
      root.hidden = true;
      root.setAttribute('hidden', '');
    }
  }

  function set(kind, isShown) {
    shown[kind] = !!isShown;
    settled[kind] = true;
    apply();
  }

  root.addEventListener('dimensions_embed:show', function () { set('dimensions', true); });
  root.addEventListener('dimensions_embed:hide', function () { set('dimensions', false); });
  root.addEventListener('altmetric:show', function () { set('altmetric', true); });
  root.addEventListener('altmetric:hide', function () { set('altmetric', false); });

  var started = Date.now();
  var timer = window.setInterval(function () {
    var dim = root.querySelector('.__dimensions_badge_embed__');
    var alt = root.querySelector('.altmetric-embed');
    if (!settled.dimensions && dim && (dim.hasAttribute('data-dimensions-badge-installed') || dim.classList.contains('__dimensions_badge_embed__') && visible(dim))) {
      if (dim.hasAttribute('data-dimensions-badge-installed') || visible(dim)) {
        set('dimensions', visible(dim));
      }
    }
    if (!settled.altmetric && alt && (alt.classList.contains('altmetric-hidden') || visible(alt))) {
      set('altmetric', visible(alt) && !alt.classList.contains('altmetric-hidden'));
    }
    if ((settled.dimensions && settled.altmetric) || Date.now() - started > 8000) {
      window.clearInterval(timer);
      if (!settled.dimensions) { set('dimensions', visible(dim)); }
      if (!settled.altmetric) { set('altmetric', visible(alt) && !(alt && alt.classList.contains('altmetric-hidden'))); }
    }
  }, 200);
})();
