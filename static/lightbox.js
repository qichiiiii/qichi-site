/* 文章里的图片：点一下放大查看，再点 / 按 Esc 关掉 */
(function () {
  'use strict';
  var prose = document.querySelector('.prose');
  if (!prose) return;

  var box, big, cap, opened = false, lastFocus = null;
  var scale = 1, tx = 0, ty = 0;
  var MIN_SCALE = 0.5, MAX_SCALE = 8;
  var drag = null, dragMoved = false, suppressClick = false, zoomAnimTimer = 0;

  function isZoomed() { return Math.abs(scale - 1) > 0.001; }

  function syncCursor() {
    if (!box) return;
    box.classList.toggle('zoomed', isZoomed());
    if (!isZoomed()) box.classList.remove('dragging');
  }

  function stopZoomAnim() {
    if (zoomAnimTimer) { clearTimeout(zoomAnimTimer); zoomAnimTimer = 0; }
    if (big) big.classList.remove('zoom-anim');
  }

  function applyZoom() {
    stopZoomAnim();                                    // 滚轮/拖动时不要过渡，跟手
    if (scale === 1 && tx === 0 && ty === 0) big.style.transform = '';
    else big.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + scale + ')';
    syncCursor();
  }

  function resetZoom(animate) {
    var fromZoom = !!big && isZoomed();
    scale = 1; tx = 0; ty = 0;
    drag = null; dragMoved = false;
    if (box) box.classList.remove('dragging');
    if (big) {
      if (animate && fromZoom) {                       // 单击还原：平滑缩回原大小
        stopZoomAnim();
        big.classList.add('zoom-anim');
        big.style.transform = '';
        zoomAnimTimer = setTimeout(function () { stopZoomAnim(); }, 280);
      } else {
        stopZoomAnim();
        big.style.transform = '';
      }
    }
    syncCursor();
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
      + '<img alt="" draggable="false"><p class="lb-cap"></p>';
    big = box.querySelector('img');
    cap = box.querySelector('.lb-cap');
    box.addEventListener('click', function (e) {
      if (suppressClick) { suppressClick = false; return; }   // 刚拖完的那一下不算点击
      if (e.target === box || e.target.classList.contains('lb-close')) { close(); return; }
      if (e.target === big) {
        if (isZoomed()) resetZoom(true);                    // 放大后单击：动画回到原始合适大小
        else close();
      }
    });
    box.addEventListener('wheel', onWheel, { passive: false });

    // 放大后按住左键拖动图片
    box.addEventListener('pointerdown', function (e) {
      if (e.target !== big || e.button !== 0 || scale <= 1) return;
      e.preventDefault();
      drag = { id: e.pointerId, x: e.clientX, y: e.clientY, tx: tx, ty: ty };
      dragMoved = false;
      try { big.setPointerCapture(e.pointerId); } catch (err) {}
      box.classList.add('dragging');
    });
    box.addEventListener('pointermove', function (e) {
      if (!drag || e.pointerId !== drag.id) return;
      var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!dragMoved && Math.abs(dx) + Math.abs(dy) > 4) dragMoved = true;
      if (!dragMoved) return;
      tx = drag.tx + dx;
      ty = drag.ty + dy;
      applyZoom();
    });
    function endDrag(e) {
      if (!drag || (e && e.pointerId !== undefined && e.pointerId !== drag.id)) return;
      var moved = dragMoved;
      try { big.releasePointerCapture(drag.id); } catch (err) {}
      drag = null; dragMoved = false;
      box.classList.remove('dragging');
      var reset = e && e.type === 'pointerup' && !moved && isZoomed();
      if (reset) resetZoom(true);                              // 放大状态下单击（没拖动）：动画回到原始大小
      if (moved || reset) {
        suppressClick = true;
        setTimeout(function () { suppressClick = false; }, 0);
      }
    }
    box.addEventListener('pointerup', endDrag);
    box.addEventListener('pointercancel', endDrag);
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
