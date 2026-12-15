/* BTE back-to-top button (JAN-34). No dependencies.
   - shows after about one screen of scrolling; the red fill follows scroll progress
   - on < 1024px article pages, where the "Contents" pill (.bte-ac-fab, article-contents.js) exists,
     the button is docked to the left of that pill and shows/hides together with it
     (same 160px threshold, hidden while the Contents panel is open)
   - scroll handling is throttled with requestAnimationFrame
   - smooth scroll, or instant with prefers-reduced-motion; afterwards focus moves to the top */
(function () {
  'use strict';

  var btn = document.getElementById('bte-btt');
  if (!btn) { return; }

  var MQ_SMALL = '(max-width: 1023.98px)';
  var MQ_MOTION = '(prefers-reduced-motion: reduce)';
  var tick = false;

  function matches(q) {
    try { return window.matchMedia(q).matches; } catch (e) { return false; }
  }
  function scrollY() { return window.pageYOffset || document.documentElement.scrollTop || 0; }

  function cookieLift() {
    var n = document.querySelector('.bte-cookie-notice');
    if (!n) { return 0; }
    var cs = window.getComputedStyle(n), r = n.getBoundingClientRect();
    if (cs.display !== 'none' && cs.visibility !== 'hidden' && r.height > 0) {
      return Math.round(r.height + 16);
    }
    return 0;
  }

  function update() {
    tick = false;
    var y = scrollY();
    var vh = window.innerHeight || document.documentElement.clientHeight || 0;
    var max = Math.max(0, (document.documentElement.scrollHeight || 0) - vh);
    var p = max > 0 ? Math.min(1, Math.max(0, y / max)) : 0;

    // dock next to the Contents pill when it exists (created later by article-contents.js)
    var pill = document.querySelector('.bte-ac-fab');
    var docked = !!pill && !pill.hidden && matches(MQ_SMALL) && pill.offsetWidth > 0;
    var show;
    if (docked) {
      var pr = pill.getBoundingClientRect();
      btn.style.setProperty('--bte-btt-size', pr.height + 'px');
      btn.style.setProperty('--bte-btt-dock-right', (window.innerWidth - pr.right + pr.width + 8) + 'px');
      // same rule as the pill itself (article-contents.js): after 160px, hidden while the panel is open
      show = y > 160 && pill.getAttribute('aria-expanded') !== 'true';
    } else {
      btn.style.removeProperty('--bte-btt-size');
      btn.style.removeProperty('--bte-btt-dock-right');
      show = y > vh;
    }
    btn.classList.toggle('is-docked', docked);
    btn.style.setProperty('--bte-btt-lift', cookieLift() + 'px');
    btn.style.setProperty('--bte-btt-p', (p * 100).toFixed(1) + '%');
    btn.hidden = false;
    btn.classList.toggle('is-visible', show);
  }

  function schedule() {
    if (tick) { return; }
    tick = true;
    window.requestAnimationFrame(update);
  }

  function focusTop(viaKeyboard) {
    var target = null;
    if (viaKeyboard) { target = document.querySelector('.skip-to-content'); }
    if (!target) {
      target = document.body;
      if (!target.hasAttribute('tabindex')) { target.setAttribute('tabindex', '-1'); }
    }
    try { target.focus({ preventScroll: true }); } catch (e) { target.focus(); }
  }

  btn.addEventListener('click', function (ev) {
    var keyboard = ev.detail === 0;
    var reduced = matches(MQ_MOTION);
    try {
      window.scrollTo({ top: 0, left: 0, behavior: reduced ? 'auto' : 'smooth' });
    } catch (e) {
      window.scrollTo(0, 0);
      reduced = true;
    }
    if (reduced) { focusTop(keyboard); return; }
    // wait for the smooth scroll to finish (or give up after 1.5 s), then move focus
    var t0 = Date.now();
    (function wait() {
      if (scrollY() <= 0 || Date.now() - t0 > 1500) { focusTop(keyboard); return; }
      window.requestAnimationFrame(wait);
    })();
  });

  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', schedule);
  window.addEventListener('load', schedule);
  document.addEventListener('DOMContentLoaded', function () { window.setTimeout(schedule, 0); });
  // the Contents pill and the cookie notice change on clicks (opening the panel, accepting cookies)
  document.addEventListener('click', function () { window.setTimeout(schedule, 350); });
  schedule();
})();
