/* 文章里的图片：点一下放大查看，再点 / 按 Esc 关掉 */
(function () {
  'use strict';
  var prose = document.querySelector('.prose');
  if (!prose) return;

  var box, big, cap, opened = false, lastFocus = null;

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
  }

  function open(src, alt) {
    if (!box) build();
    lastFocus = document.activeElement;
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
