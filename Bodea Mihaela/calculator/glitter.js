// glitter.js — pink + black glitter twinkling in a frame around the calculator.
// The canvas is *added to the page* as a sibling next to `.calculator`, never
// inside it: an inset shadow can't be overflow-clipped by the shell, and
// negative z-index children would otherwise sit behind the page background.
(function () {
  'use strict';

  const PINK  = ['#ff69b4', '#ff1493', '#ff85c2', '#ffb3cc', '#ffd6e7', '#ff4d94'];
  const BLACK = ['#0a0a12', '#1b1b28', '#2e2e40', '#5a5a72', '#ffffff'];
  const BAND  = 30;                 // px of glitter either side of the shell
  const COUNT = 190;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function createStar(w, h) {
    // Pick an edge of the shell box (the centre hole), then push the sparkle
    // out into the band by a random amount.
    const side = Math.floor(Math.random() * 4);
    const out = Math.random() * BAND;
    let x, y;
    if (side === 0)      { x = Math.random() * w; y = out; }
    else if (side === 1) { x = w - out;           y = Math.random() * h; }
    else if (side === 2) { x = Math.random() * w; y = h - out; }
    else                 { x = out;               y = Math.random() * h; }

    const isPink = Math.random() < 0.68;
    return {
      x, y,
      r: 1.3 + Math.random() * 2.2,
      color: isPink
        ? PINK[Math.floor(Math.random() * PINK.length)]
        : BLACK[Math.floor(Math.random() * BLACK.length)],
      phase: Math.random() * Math.PI * 2,
      speed: 0.6 + Math.random() * 1.8,
      big: Math.random() < 0.14,   // a few 4-point sparkles
    };
  }

  function makeFrame(shell) {
    const canvas = document.createElement('canvas');
    canvas.className = 'glitter-frame';
    canvas.setAttribute('aria-hidden', 'true');
    shell.parentNode.insertBefore(canvas, shell);

    const ctx = canvas.getContext('2d');
    let stars = [];
    let size = { w: 0, h: 0 };   // CSS px: shell size + 2 * BAND
    let animId = null;

    function draw(t) {
      ctx.clearRect(0, 0, size.w, size.h);
      const inset = BAND;
      const holeW = size.w - BAND * 2;
      const holeH = size.h - BAND * 2;
      const radius = 24;         // shell corner radius

      // Only the band is glitter; the centre is the calculator itself.
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, size.w, size.h);
      ctx.roundRect(inset, inset, holeW, holeH, radius);
      ctx.clip('evenodd');

      // dark, slightly glossy bed so black sparkles read as black
      const bed = ctx.createLinearGradient(0, 0, size.w, size.h);
      bed.addColorStop(0,    '#2a1626');
      bed.addColorStop(0.45, '#150a16');
      bed.addColorStop(1,    '#33192c');
      ctx.fillStyle = bed;
      ctx.fillRect(0, 0, size.w, size.h);

      stars.forEach(s => {
        ctx.globalAlpha = reduceMotion
          ? 1
          : 0.35 + 0.65 * Math.abs(Math.sin(t / 1000 * s.speed + s.phase));
        ctx.fillStyle = s.color;

        if (s.big) {
          const r = s.r * 3.2;
          ctx.beginPath();
          ctx.moveTo(s.x, s.y - r);
          ctx.quadraticCurveTo(s.x, s.y, s.x + r, s.y);
          ctx.quadraticCurveTo(s.x, s.y, s.x, s.y + r);
          ctx.quadraticCurveTo(s.x, s.y, s.x - r, s.y);
          ctx.quadraticCurveTo(s.x, s.y, s.x, s.y - r);
          ctx.fill();
        } else {
          ctx.beginPath();
          ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
          ctx.fill();
        }
      });
      ctx.globalAlpha = 1;
      ctx.restore();

      // pink shimmer along the shell edge
      ctx.save();
      ctx.beginPath();
      ctx.roundRect(inset, inset, holeW, holeH, radius);
      ctx.strokeStyle = 'rgba(255, 105, 180, 0.45)';
      ctx.lineWidth = 1.5;
      ctx.stroke();
      ctx.restore();
    }

    function loop(t) {
      draw(t);
      animId = requestAnimationFrame(loop);
    }

    function place() {
      // clientWidth/Height are the shell's padding box: insets never affect them,
      // so re-running this can't make the frame creep larger.
      const w = shell.clientWidth + BAND * 2;
      const h = shell.clientHeight + BAND * 2;
      const dpr = window.devicePixelRatio || 1;

      canvas.width  = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      canvas.style.width  = w + 'px';
      canvas.style.height = h + 'px';
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      size = { w, h };
      stars = Array.from({ length: COUNT }, () => createStar(size.w, size.h));
      draw(performance.now());
    }

    // Position the canvas over the shell + its band (document coordinates).
    function position() {
      const r = shell.getBoundingClientRect();
      canvas.style.left = (window.scrollX + r.left - BAND) + 'px';
      canvas.style.top  = (window.scrollY + r.top  - BAND) + 'px';
    }

    function refresh() { position(); place(); }

    if ('ResizeObserver' in window) new ResizeObserver(refresh).observe(shell);
    window.addEventListener('resize', refresh);
    window.addEventListener('scroll', position, { passive: true });
    refresh();

    if (!reduceMotion) animId = requestAnimationFrame(loop);

    // Touch/click: a little sparkle flare on the frame.
    function flare() {
      for (let i = 0; i < 8; i++) {
        stars.push(Object.assign(createStar(size.w, size.h), { big: true }));
      }
      if (stars.length > COUNT * 2) stars.splice(0, stars.length - COUNT * 2);
    }
    shell.addEventListener('pointerdown', flare);

    return function destroy() {
      if (animId) cancelAnimationFrame(animId);
      shell.removeEventListener('pointerdown', flare);
      window.removeEventListener('resize', refresh);
      window.removeEventListener('scroll', position);
      if (canvas.parentNode) canvas.parentNode.removeChild(canvas);
    };
  }

  function init() {
    document.querySelectorAll('.calculator').forEach(makeFrame);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
