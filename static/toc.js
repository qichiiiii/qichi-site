/* 文章页左侧大纲：从正文标题生成，可折叠，滚动时高亮当前章节 */
(function () {
  'use strict';

  var prose = document.querySelector('.prose');
  var toc = document.getElementById('toc');
  if (!prose || !toc) return;

  var heads = Array.prototype.slice.call(prose.querySelectorAll('h2,h3,h4'));
  if (heads.length < 2) {                 // 只有一两个标题就不显示了
    if (toc.parentNode) toc.parentNode.removeChild(toc);
    return;
  }

  var nav = document.getElementById('toc-list');
  var btn = document.getElementById('toc-toggle');
  var links = [];

  heads.forEach(function (h, i) {
    if (!h.id) h.id = 'sec-' + (i + 1);
    var a = document.createElement('a');
    a.href = '#' + h.id;
    a.textContent = h.textContent.trim();
    a.className = 'lv' + h.tagName.charAt(1);
    nav.appendChild(a);
    links.push(a);
  });

  // 滚动时高亮当前章节
  var ticking = false;
  function sync() {
    var y = window.scrollY + 130;
    var cur = 0;
    for (var i = 0; i < heads.length; i++) {
      if (heads[i].getBoundingClientRect().top + window.scrollY <= y) cur = i;
    }
    if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) {
      cur = heads.length - 1;
    }
    for (var j = 0; j < links.length; j++) {
      links[j].classList.toggle('on', j === cur);
    }
    followActive(links[cur]);
  }

  // 长文章读到后面时，让当前条目自动滚进可视范围
  var followLock = 0;
  function followActive(a) {
    if (!a || document.body.classList.contains('toc-collapsed')) return;
    var box = toc.getBoundingClientRect();
    var r = a.getBoundingClientRect();
    var pad = 56;                                  // 上下留一点余量
    if (r.top >= box.top + pad && r.bottom <= box.bottom - 8) return;
    var now = Date.now();
    if (now - followLock < 260) return;             // 别跟用户的手动滚动打架
    followLock = now;
    toc.scrollTo({ top: toc.scrollTop + (r.top - box.top) - pad, behavior: 'smooth' });
  }
  window.addEventListener('scroll', function () {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(function () { ticking = false; sync(); });
  }, { passive: true });
  window.addEventListener('resize', sync, { passive: true });
  toc.addEventListener('wheel', function () { followLock = Date.now() + 900; }, { passive: true });
  sync();

  // 折叠状态记在本地
  var KEY = 'qichi-toc-collapsed';
  function setCollapsed(v) {
    document.body.classList.toggle('toc-collapsed', v);
    if (btn) btn.setAttribute('aria-expanded', String(!v));
    try { localStorage.setItem(KEY, v ? '1' : '0'); } catch (e) {}
  }
  var saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) {}
  setCollapsed(saved === null ? window.innerWidth < 1200 : saved === '1');

  if (btn) {
    btn.addEventListener('click', function () {
      setCollapsed(!document.body.classList.contains('toc-collapsed'));
    });
  }

  // 手机上点完收起，免得挡住正文
  links.forEach(function (a) {
    a.addEventListener('click', function () {
      if (window.innerWidth < 1200) setCollapsed(true);
    });
  });

  // 手机端：展开后只要开始滑动或点击正文，就自动收起
  function autoClose() {
    if (window.innerWidth < 1200 && !document.body.classList.contains('toc-collapsed')) {
      setCollapsed(true);
    }
  }
  window.addEventListener('scroll', autoClose, { passive: true });
  document.addEventListener('click', function (e) {
    if (toc.contains(e.target)) return;   // 点目录自己不算
    autoClose();
  }, true);

  // 手机端：展开后只要开始滑动或点击正文，就自动收起
  function autoClose() {
    if (window.innerWidth < 1200 && !document.body.classList.contains('toc-collapsed')) {
      setCollapsed(true);
    }
  }
  window.addEventListener('scroll', autoClose, { passive: true });
  document.addEventListener('click', function (e) {
    if (toc.contains(e.target)) return;   // 点目录自己不算
    autoClose();
  }, true);
})();
