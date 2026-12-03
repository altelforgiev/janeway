/* BTE nav overlay (JAN-12).
   Hooks the original Foundation #main-menu toggler (does not replace it):
   while the mobile menu is open, dim+blur the page, lock scroll, Esc/backdrop close.
   Also used by the article Contents panel (same backdrop). */
(function () {
  'use strict';

  var MQ_SMALL = '(max-width: 39.9375em)';
  var root = document.documentElement;
  var backdrop = null;
  var state = {
    source: null, /* 'menu' | 'contents' | null */
    scrollY: 0,
    switching: false,
    contentsCloser: null
  };

  function reducedMotion() {
    try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; }
  }
  function isSmall() {
    try { return window.matchMedia(MQ_SMALL).matches; } catch (e) { return window.innerWidth < 640; }
  }
  function headerEl() {
    return document.querySelector('header.main-header');
  }
  function menuNav() {
    return document.querySelector('header.main-header > nav.top-nav#main-menu') ||
      document.querySelector('header.main-header nav.top-nav');
  }
  function hamburgerBtn() {
    return document.querySelector('[data-responsive-toggle="main-menu"] [data-toggle], [data-responsive-toggle="main-menu"] button');
  }
  function measureHeader() {
    var header = headerEl();
    if (!header) { return; }
    /* While the menu is overlaid it is absolutely positioned, so header height
       is the logo bar. When it is still in flow (first frame), subtract the nav. */
    var h = header.getBoundingClientRect().height;
    var nav = menuNav();
    if (nav && isSmall()) {
      var cs = window.getComputedStyle(nav);
      if (cs.position !== 'absolute' && cs.position !== 'fixed' && cs.display !== 'none') {
        h = Math.max(0, h - nav.getBoundingClientRect().height);
      }
    }
    if (h > 40) {
      root.style.setProperty('--bte-nav-header-h', Math.round(h) + 'px');
    }
  }
  function setBackdropTop() {
    measureHeader();
    var top = 0;
    var header = headerEl();
    if (header) {
      var r = header.getBoundingClientRect();
      /* logo bar only */
      var nav = menuNav();
      var h = r.height;
      if (nav) {
        var cs = window.getComputedStyle(nav);
        if (cs.position === 'fixed' || cs.position === 'absolute') {
          h = Math.min(h, Math.round(r.height));
        }
      }
      top = Math.round((header.querySelector('.main.top-bar') || header).getBoundingClientRect().bottom);
    }
    if (state.source === 'menu') {
      var nav = menuNav();
      if (nav && window.getComputedStyle(nav).display !== 'none') {
        top = Math.max(top, Math.round(nav.getBoundingClientRect().bottom));
      }
    }
    if (state.source === 'contents') {
      var panel = document.getElementById('bte-ac');
      if (panel && panel.classList.contains('is-open')) {
        top = Math.max(top, Math.round(panel.getBoundingClientRect().bottom));
      }
    }
    if (top < 40) { top = 145; }
    root.style.setProperty('--bte-nav-backdrop-top', top + 'px');
  }
  function menuIsVisible() {
    if (!isSmall()) { return false; }
    var nav = menuNav();
    if (!nav) { return false; }
    var cs = window.getComputedStyle(nav);
    return cs.display !== 'none' && nav.offsetHeight > 0;
  }

  function ensureBackdrop() {
    if (backdrop) { return backdrop; }
    backdrop = document.createElement('div');
    backdrop.className = 'bte-nav-backdrop';
    backdrop.setAttribute('hidden', '');
    backdrop.setAttribute('data-bte-nav-backdrop', '1');
    backdrop.addEventListener('click', function () { close(); });
    document.body.insertBefore(backdrop, document.body.firstChild);
    return backdrop;
  }

  function lock() {
    if (root.classList.contains('bte-nav-lock')) { return; }
    state.scrollY = window.pageYOffset || root.scrollTop || 0;
    root.classList.add('bte-nav-lock');
  }
  function unlock() {
    if (!root.classList.contains('bte-nav-lock')) { return; }
    root.classList.remove('bte-nav-lock');
    /* overflow:hidden keeps the current scroll position; nothing to restore. */
  }

  function showBackdrop() {
    ensureBackdrop();
    setBackdropTop();
    backdrop.hidden = false;
    lock();
    root.classList.add('bte-nav-open');
    void backdrop.offsetWidth;
    backdrop.classList.add('is-open');
    window.requestAnimationFrame(function () { setBackdropTop(); });
  }
  function hideBackdrop() {
    if (!backdrop) { return; }
    backdrop.classList.remove('is-open');
    root.classList.remove('bte-nav-open');
    function done() {
      if (state.source) { return; }
      backdrop.hidden = true;
    }
    if (reducedMotion()) { done(); }
    else { window.setTimeout(done, 300); }
    unlock();
  }

  function clickHamburger() {
    var btn = hamburgerBtn();
    if (btn) { btn.click(); }
  }

  function open(source) {
    if (!source) { return; }
    if (state.source === source) {
      showBackdrop();
      return;
    }
    if (state.source === 'menu' && source !== 'menu') {
      state.switching = true;
      clickHamburger();
    }
    if (state.source === 'contents' && source !== 'contents') {
      if (typeof state.contentsCloser === 'function') { state.contentsCloser('switch'); }
    }
    state.source = source;
    showBackdrop();
  }

  function finishClose() {
    state.source = null;
    state.switching = false;
    hideBackdrop();
  }

  function close(opts) {
    opts = opts || {};
    var src = state.source;
    if (!src) { return; }
    if (src === 'menu') {
      if (opts.fromMenu) {
        finishClose();
        return;
      }
      if (menuIsVisible()) { clickHamburger(); }
      else { finishClose(); }
      return;
    }
    if (src === 'contents') {
      if (typeof state.contentsCloser === 'function' && !opts.fromContents) {
        state.contentsCloser('close');
      }
      finishClose();
    }
  }

  function syncMenu() {
    if (state.switching) {
      state.switching = false;
      if (state.source === 'menu' && !menuIsVisible()) {
        /* switched away; backdrop stays for the other source */
        return;
      }
    }
    if (menuIsVisible()) {
      open('menu');
    } else if (state.source === 'menu') {
      finishClose();
    }
  }

  function onKey(ev) {
    if (!state.source) { return; }
    if (ev.key === 'Escape' || ev.key === 'Esc') {
      ev.preventDefault();
      close();
    }
  }

  function init() {
    ensureBackdrop();
    measureHeader();
    window.addEventListener('resize', function () {
      measureHeader();
      if (state.source) { setBackdropTop(); }
      if (!isSmall() && state.source === 'menu') { finishClose(); }
    });
    document.addEventListener('keydown', onKey);
    var nav = menuNav();
    if (nav && window.MutationObserver) {
      var obs = new MutationObserver(function () { syncMenu(); });
      obs.observe(nav, { attributes: true, attributeFilter: ['style', 'class', 'hidden'] });
    }
    document.addEventListener('click', function (ev) {
      if (!ev.target || !ev.target.closest) { return; }
      if (ev.target.closest('[data-responsive-toggle="main-menu"]')) {
        window.setTimeout(syncMenu, 0);
      }
      if (state.source && ev.target.closest('#main-menu, #bte-ac')) {
        window.setTimeout(setBackdropTop, 220);
      }
    });
    if (window.jQuery) {
      window.jQuery(document).on('on.zf.toggler off.zf.toggler', '#main-menu', function () {
        window.setTimeout(syncMenu, 0);
      });
    }
    syncMenu();
  }

  window.BTENavOverlay = {
    open: open,
    close: close,
    measureHeader: measureHeader,
    setBackdropTop: setBackdropTop,
    isOpen: function () { return !!state.source; },
    source: function () { return state.source; },
    registerContents: function (closer) { state.contentsCloser = closer; }
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
