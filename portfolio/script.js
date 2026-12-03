/* Easeit 易思 — 作品集单页交互
   Lightbox / 滚动揭示 / 移动端导航 / 平滑滚动高亮 */
(function () {
  'use strict';

  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------------- Scroll reveal ---------------- */
  var revealEls = document.querySelectorAll('.reveal');
  if (reduceMotion || !('IntersectionObserver' in window)) {
    revealEls.forEach(function (el) { el.classList.add('in'); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('in');
          io.unobserve(entry.target);
        }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.06 });
    revealEls.forEach(function (el) { io.observe(el); });
  }

  /* ---------------- Lightbox ---------------- */
  var lb = document.getElementById('lightbox');
  var lbImg = document.getElementById('lb-img');
  var lbCap = document.getElementById('lb-cap');
  var lbClose = lb.querySelector('.lb-close');
  var lbPrev = lb.querySelector('.lb-prev');
  var lbNext = lb.querySelector('.lb-next');
  var shots = Array.prototype.slice.call(document.querySelectorAll('[data-zoom]'));
  var current = -1;
  var lastFocus = null;

  function show(i) {
    if (i < 0 || i >= shots.length) return;
    current = i;
    var el = shots[i];
    var img = el.querySelector('img');
    lbImg.src = img.getAttribute('src');
    lbImg.alt = img.getAttribute('alt') || '';
    lbCap.textContent = el.getAttribute('data-caption') || img.getAttribute('alt') || '';
    lb.classList.add('open');
    document.body.style.overflow = 'hidden';
    lbClose.focus();
  }

  function close() {
    lb.classList.remove('open');
    document.body.style.overflow = '';
    if (lastFocus) lastFocus.focus();
  }

  shots.forEach(function (el, i) {
    el.addEventListener('click', function (e) {
      e.preventDefault();
      lastFocus = el;
      show(i);
    });
    el.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ' || e.key === 'Spacebar') {
        e.preventDefault();
        lastFocus = el;
        show(i);
      }
    });
    el.setAttribute('tabindex', '0');
    el.setAttribute('role', 'button');
  });

  lbClose.addEventListener('click', close);
  lbPrev.addEventListener('click', function () { show((current - 1 + shots.length) % shots.length); });
  lbNext.addEventListener('click', function () { show((current + 1) % shots.length); });
  lb.addEventListener('click', function (e) {
    if (e.target === lb) close();
  });
  document.addEventListener('keydown', function (e) {
    if (!lb.classList.contains('open')) return;
    if (e.key === 'Escape') { close(); }
    else if (e.key === 'ArrowLeft') { show((current - 1 + shots.length) % shots.length); }
    else if (e.key === 'ArrowRight') { show((current + 1) % shots.length); }
    else if (e.key === 'Tab') {
      // trap focus inside the dialog
      var focusables = [lbClose, lbPrev, lbNext];
      var idx = focusables.indexOf(document.activeElement);
      if (idx === -1) { e.preventDefault(); lbClose.focus(); return; }
      var next = (idx + (e.shiftKey ? -1 : 1) + focusables.length) % focusables.length;
      e.preventDefault();
      focusables[next].focus();
    }
  });

  /* ---------------- Active nav highlight ---------------- */
  var navLinks = Array.prototype.slice.call(document.querySelectorAll('.nav-links a[href^="#"]'));
  var sections = navLinks
    .map(function (a) { return document.querySelector(a.getAttribute('href')); })
    .filter(Boolean);

  function syncNav() {
    var pos = window.scrollY + 140;
    var activeId = null;
    sections.forEach(function (sec) {
      if (sec.offsetTop <= pos) activeId = sec.id;
    });
    navLinks.forEach(function (a) {
      var on = a.getAttribute('href') === '#' + activeId;
      a.style.color = on ? 'var(--blue-deep)' : '';
      a.style.background = on ? 'rgba(240,228,135,.45)' : '';
    });
  }
  var ticking = false;
  window.addEventListener('scroll', function () {
    if (!ticking) {
      window.requestAnimationFrame(function () { syncNav(); ticking = false; });
      ticking = true;
    }
  }, { passive: true });
  syncNav();

  /* ---------------- Smooth scroll offset for sticky nav ---------------- */
  document.querySelectorAll('a[href^="#"]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      var id = a.getAttribute('href');
      if (id === '#' || id.length < 2) return;
      var target = document.querySelector(id);
      if (!target) return;
      e.preventDefault();
      var top = target.getBoundingClientRect().top + window.scrollY - 74;
      window.scrollTo({ top: top, behavior: reduceMotion ? 'auto' : 'smooth' });
      if (history.replaceState) history.replaceState(null, '', id);
    });
  });
})();
