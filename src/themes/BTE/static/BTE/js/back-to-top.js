/* BTE back-to-top arrow (JAN-34, redesign). No dependencies.
   Visibility follows the scroll direction:
   - hidden near the top (y <= min(viewport height, 400px))
   - scrolling down: hidden
   - scrolling up by at least 25px (accumulated): fades / rises into view
   - within 120px of the bottom of the page: shown
   While scrolling up the arrow gently lifts and stretches (proportional to the impulse,
   clamped), relaxing ~200ms after scrolling pauses. Disabled with prefers-reduced-motion.
   On < 1024px article pages the arrow is placed to the left of the "Contents" pill
   (.bte-ac-fab) and hidden while the Contents panel is open.
   Scroll handling is throttled with requestAnimationFrame. */
(function () {
  'use strict';

  var btn = document.getElementById('bte-btt');
  if (!btn) { return; }

  var MQ_SMALL = '(max-width: 1023.98px)';
  var MQ_MOTION = '(prefers-reduced-motion: reduce)';
  var UP_DELTA = 25;      // intentional upward scroll before showing
  var DOWN_DELTA = 8;     // downward scroll before hiding
  var BOTTOM_ZONE = 120;  // px from the bottom of the page
  var IDLE_MS = 200;      // pause after which the arrow relaxes
  var tick = false;
  var lastY = null;
  var upAcc = 0, downAcc = 0;
  var revealed = false;   // shown because of an upward scroll
  var impulse = 0;
  var idleTimer = null;

  function matches(q) {
    try { return window.matchMedia(q).matches; } catch (e) { return false; }
  }
  function scrollY() { return window.pageYOffset || document.documentElement.scrollTop || 0; }
  function reduced() { return matches(MQ_MOTION); }

  function cookieLift() {
    var n = document.querySelector('.bte-cookie-notice');
    if (!n) { return 0; }
    var cs = window.getComputedStyle(n), r = n.getBoundingClientRect();
    if (cs.display !== 'none' && cs.visibility !== 'hidden' && r.height > 0) {
      return Math.round(r.height + 16);
    }
    return 0;
  }

  function setMotion(lift, stretch) {
    btn.style.setProperty('--bte-btt-dy', (-lift).toFixed(2) + 'px');
    btn.style.setProperty('--bte-btt-sy', (1 + stretch).toFixed(3));
    btn.style.setProperty('--bte-btt-sx', (1 - stretch * 0.5).toFixed(3));
  }
  function relax() {
    impulse = 0;
    setMotion(0, 0);
  }
  function deform(up) {
    if (reduced()) { return; }
    impulse = Math.min(1, impulse * 0.6 + up / 60);
    setMotion(4 * impulse, 0.12 * impulse);   // max 4px lift, 12% stretch
    if (idleTimer) { window.clearTimeout(idleTimer); }
    idleTimer = window.setTimeout(relax, IDLE_MS);
  }

  function update() {
    tick = false;
    var y = Math.max(0, scrollY());
    var vh = window.innerHeight || document.documentElement.clientHeight || 0;
    var docH = Math.max(document.documentElement.scrollHeight || 0, document.body ? document.body.scrollHeight : 0);
    var max = Math.max(0, docH - vh);
    var delta = lastY === null ? 0 : y - lastY;
    lastY = y;

    if (delta > 0) {
      downAcc += delta;
      upAcc = 0;
      if (downAcc >= DOWN_DELTA) { revealed = false; }
    } else if (delta < 0) {
      upAcc += -delta;
      downAcc = 0;
      if (upAcc >= UP_DELTA) { revealed = true; }
      deform(-delta);
    }

    var nearTop = y <= Math.min(vh, 400);
    var nearBottom = max > 0 && (max - y) <= BOTTOM_ZONE;
    if (nearTop) { revealed = false; }
    var show = !nearTop && (revealed || nearBottom);

    // dock next to the Contents pill when it exists (created later by article-contents.js)
    var pill = document.querySelector('.bte-ac-fab');
    var docked = !!pill && !pill.hidden && matches(MQ_SMALL) && pill.getBoundingClientRect().width > 0;
    if (docked) {
      var pr = pill.getBoundingClientRect();
      btn.style.setProperty('--bte-btt-dock-right', (window.innerWidth - pr.right + pr.width + 8) + 'px');
      if (pill.getAttribute('aria-expanded') === 'true') { show = false; }
      // the pill itself appears only after 160px; keep the pair together
      if (y <= 160) { show = false; }
    } else {
      btn.style.removeProperty('--bte-btt-dock-right');
    }
    btn.classList.toggle('is-docked', docked);
    btn.style.setProperty('--bte-btt-lift', cookieLift() + 'px');
    btn.hidden = false;
    btn.classList.toggle('is-visible', show);
    if (!show) { relax(); }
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
    var instant = reduced();
    revealed = false;
    try {
      window.scrollTo({ top: 0, left: 0, behavior: instant ? 'auto' : 'smooth' });
    } catch (e) {
      window.scrollTo(0, 0);
      instant = true;
    }
    if (instant) { focusTop(keyboard); return; }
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
  document.addEventListener('click', function () { window.setTimeout(schedule, 350); });
  schedule();
})();
