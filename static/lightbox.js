/* 文章里的图片：点一下放大查看，再点 / 按 Esc 关掉 */
(function () {
  'use strict';
  var prose = document.querySelector('.prose');
  if (!prose) return;

  var box, big, cap, opened = false, lastFocus = null;
  var scale = 1, tx = 0, ty = 0;
  var MIN_SCALE = 0.5, MAX_SCALE = 8;

  function applyZoom() {
    if (scale === 1 && tx === 0 && ty === 0) big.style.transform = '';
    else big.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + scale + ')';
  }

  function resetZoom() {
    scale = 1; tx = 0; ty = 0;
    if (big) big.style.transform = '';
  }

  function onWheel(e) {
    e.preventDefault();                                  // 滚轮只缩放图片，不滚页面
    var unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 300 : 1;
    var next = scale * Math.exp(-e.deltaY * unit * 0.0015);
    next = Math.max(MIN_SCALE, Math.min(MAX_SCALE, next));
    if (next === scale) return;
    // 以鼠标位置为锚点缩放：指针下的那一点保持不动
    var r = big.getBoundingClientRect();
    var bx = (r.left + r.right) / 2 - tx;                 // 未变换时的图片中心
    var by = (r.top + r.bottom) / 2 - ty;
    var ux = (e.clientX - bx - tx) / scale;
    var uy = (e.clientY - by - ty) / scale;
    tx = e.clientX - bx - ux * next;
    ty = e.clientY - by - uy * next;
    scale = next;
    if (scale === 1) { tx = 0; ty = 0; }
    applyZoom();
  }

  function build() {
    box = document.createElement('div');
    box.className = 'lightbox';
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-modal', 'true');
    box.setAttribute('aria-label', '图片预览');
    box.innerHTML = '<button class="lb-close" type="button" aria-label="关闭">×</button>'
      + '<img alt=""><p class="lb-cap"></p>';
    big = box.querySelector('img');
    cap = box.querySelector('.lb-cap');
    box.addEventListener('click', function (e) {
      if (e.target === box || e.target === big || e.target.classList.contains('lb-close')) close();
    });
    box.addEventListener('wheel', onWheel, { passive: false });
  }

  function open(src, alt) {
    if (!box) build();
    lastFocus = document.activeElement;
    resetZoom();
    big.src = src;
    big.alt = alt || '';
    cap.textContent = alt || '';
    document.body.appendChild(box);
    document.body.classList.add('lb-locked');
    requestAnimationFrame(function () { box.classList.add('on'); });
    opened = true;
    box.querySelector('.lb-close').focus();
  }

  function close() {
    if (!opened) return;
    opened = false;
    box.classList.remove('on');
    document.body.classList.remove('lb-locked');
    setTimeout(function () { if (!opened && box && box.parentNode) box.parentNode.removeChild(box); }, 180);
    resetZoom();
    if (lastFocus && lastFocus.focus) try { lastFocus.focus(); } catch (e) {}
  }

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && opened) { e.preventDefault(); close(); }
  });

  prose.addEventListener('click', function (e) {
    var img = e.target.closest ? e.target.closest('img') : null;
    if (!img || !prose.contains(img)) return;
    if (img.closest('.katex')) return;                    // 公式里的图不算
    if (img.classList.contains('lb-skip')) return;
    e.preventDefault();
    open(img.currentSrc || img.src, img.getAttribute('alt') || '');
  });
})();
