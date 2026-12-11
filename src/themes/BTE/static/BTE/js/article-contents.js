/* BTE article Contents (JAN-12).
   Contents panel uses the same look and backdrop as the Foundation mobile menu.
   Does not replace the header menu. Desktop (>=1024px) is unchanged. */
(function () {
  'use strict';

  var MQ = '(max-width: 1023.98px)';
  var T = { close: 'Close', contents: 'Contents', articleInfo: 'Article Information' };
  var ext = window.BTE_AC_I18N || {};
  Object.keys(ext).forEach(function (k) { if (ext[k]) { T[k] = ext[k]; } });

  function el(tag, cls, attrs) {
    var n = document.createElement(tag);
    if (cls) { n.className = cls; }
    if (attrs) { Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); }); }
    return n;
  }
  function txt(s) { return (s || '').replace(/\s+/g, ' ').trim(); }
  function stripIds(node) {
    Array.prototype.forEach.call(node.querySelectorAll('[id]'), function (n) { n.removeAttribute('id'); });
    Array.prototype.forEach.call(node.querySelectorAll('[for]'), function (n) { n.removeAttribute('for'); });
    Array.prototype.forEach.call(node.querySelectorAll('.hide-for-small-only,.show-for-small-only'), function (n) {
      n.classList.remove('hide-for-small-only');
      n.classList.remove('show-for-small-only');
    });
    node.classList.remove('hide-for-small-only');
  }
  function articleHasInfo() {
    return !!document.querySelector('.side-info') &&
      (document.querySelectorAll('#toc li a').length > 0 || document.querySelectorAll('.side-info .section').length > 0);
  }
  function mqMatch() {
    try { return window.matchMedia(MQ).matches; } catch (e) { return window.innerWidth < 1024; }
  }
  function overlay() { return window.BTENavOverlay || null; }

  function init() {
    if (!articleHasInfo()) { return; }
    var mq = window.matchMedia(MQ);
    var panel, list, fab;
    var openState = false;

    panel = el('nav', 'bte-ac', {
      id: 'bte-ac',
      hidden: '',
      'aria-hidden': 'true',
      'aria-label': T.contents
    });
    list = el('ul', 'menu vertical');
    panel.appendChild(list);
    document.body.appendChild(panel);

    function accordion(label, content) {
      var wrap = el('li', 'bte-ac__acc');
      var btn = el('button', 'bte-ac__row', {
        type: 'button',
        'aria-expanded': 'false'
      });
      btn.textContent = label;
      var pane = el('div', 'bte-ac__pane', { role: 'region', 'aria-label': label });
      pane.appendChild(content);
      btn.addEventListener('click', function () {
        var on = btn.getAttribute('aria-expanded') !== 'true';
        btn.setAttribute('aria-expanded', on ? 'true' : 'false');
        wrap.classList.toggle('is-open', on);
      });
      wrap.appendChild(btn);
      wrap.appendChild(pane);
      return wrap;
    }

    function fill() {
      list.textContent = '';
      var links = document.querySelectorAll('#toc li a');
      Array.prototype.forEach.call(links, function (a) {
        var li = el('li');
        var l = el('a', 'bte-ac__link', { href: a.getAttribute('href') });
        l.textContent = txt(a.textContent);
        l.addEventListener('click', function (ev) {
          var id = (a.getAttribute('href') || '').replace(/^#/, '');
          var target = id && document.getElementById(id);
          if (!target) { return; }
          ev.preventDefault();
          close(false, function () {
            var mb = document.querySelector('.mini-bar');
            var off = (mb ? mb.offsetHeight : 0) + 8;
            var y = target.getBoundingClientRect().top + window.pageYOffset - off;
            try { window.scrollTo({ top: y, left: 0, behavior: 'instant' }); } catch (e) { window.scrollTo(0, y); }
            try { window.history.replaceState(null, '', '#' + id); } catch (e2) { /* ignore */ }
            target.setAttribute('tabindex', '-1');
            try { target.focus({ preventScroll: true }); } catch (e3) { target.focus(); }
          });
        });
        li.appendChild(l);
        list.appendChild(li);
      });
      Array.prototype.forEach.call(document.querySelectorAll('.side-info .section'), function (sec) {
        if (sec.id === 'toc-section') { return; }
        if (sec.hidden || sec.hasAttribute('hidden')) { return; }
        var h = sec.querySelector('h2, h3');
        if (!h) { return; }
        var c = sec.cloneNode(true);
        var ch = c.querySelector('h2, h3');
        var label = txt(h.textContent);
        if (ch) { ch.parentNode.removeChild(ch); }
        stripIds(c);
        if (!txt(c.textContent) && !c.querySelector('input')) { return; }
        list.appendChild(accordion(label, c));
      });
    }

    function open(opener) {
      if (openState) { return; }
      fill();
      if (overlay()) { overlay().measureHeader(); }
      panel.hidden = false;
      panel.classList.add('is-open');
      panel.setAttribute('aria-hidden', 'false');
      openState = true;
      if (opener) { opener.setAttribute('aria-expanded', 'true'); }
      if (overlay()) {
        overlay().open('contents');
        if (overlay().setBackdropTop) { overlay().setBackdropTop(); }
      }
      var first = panel.querySelector('a, button');
      if (first) {
        try { first.focus({ preventScroll: true }); } catch (e) { first.focus(); }
      }
      if (fab) { fab.classList.remove('is-visible'); }
    }

    function close(returnFocus, onDone) {
      if (!openState) { if (onDone) { onDone(); } return; }
      openState = false;
      panel.classList.remove('is-open');
      panel.hidden = true;
      panel.setAttribute('aria-hidden', 'true');
      if (fab) { fab.setAttribute('aria-expanded', 'false'); }
      if (overlay() && overlay().source() === 'contents') {
        overlay().close({ fromContents: true });
      }
      if (returnFocus !== false && fab) {
        try { fab.focus({ preventScroll: true }); } catch (e) {
          try { fab.focus(); } catch (e2) { /* ignore */ }
        }
      }
      updateFab();
      if (onDone) { onDone(); }
    }

    if (overlay()) {
      overlay().registerContents(function (why) {
        if (why === 'switch') { close(false); }
        else { close(true); }
      });
    }

    function updateFab() {
      if (!fab) { return; }
      var n = document.querySelector('.bte-cookie-notice');
      var lift = 0;
      if (n) {
        var cs = window.getComputedStyle(n), r = n.getBoundingClientRect();
        if (cs.display !== 'none' && cs.visibility !== 'hidden' && r.height > 0) {
          lift = Math.round(r.height + 16);
        }
      }
      fab.style.setProperty('--bte-ac-lift', lift + 'px');
      var show = mqMatch() && !openState && (window.pageYOffset || 0) > 160;
      fab.classList.toggle('is-visible', show);
    }

    fab = el('button', 'bte-ac-fab', {
      type: 'button',
      'aria-haspopup': 'true',
      'aria-expanded': 'false',
      'aria-controls': 'bte-ac'
    });
    fab.appendChild(el('span', 'bte-ac-fab__label')).textContent = T.contents;
    document.body.appendChild(fab);
    fab.addEventListener('click', function () {
      if (openState) { close(true); }
      else { open(fab); }
    });

    var tick = false;
    window.addEventListener('scroll', function () {
      if (tick) { return; }
      tick = true;
      window.requestAnimationFrame(function () { tick = false; updateFab(); });
    }, { passive: true });
    document.addEventListener('click', function () { window.setTimeout(updateFab, 350); });

    function sync() {
      var on = mqMatch();
      if (!on) { close(false); }
      if (fab) { fab.hidden = !on; }
      updateFab();
    }
    if (mq.addEventListener) { mq.addEventListener('change', sync); }
    else if (mq.addListener) { mq.addListener(sync); }
    window.addEventListener('resize', function () {
      if (overlay()) { overlay().measureHeader(); }
      sync();
    });
    sync();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
