// confetti.js — shared pink confetti burst, used by both calculators.
const Confetti = (() => {
  const canvas = document.getElementById('confetti-canvas');
  const ctx = canvas.getContext('2d');
  let particles = [];
  let animId = null;

  const COLORS = [
    '#ff69b4', '#ff1493', '#ff85c2', '#c71585',
    '#ffb3cc', '#ffd6e7', '#ff4d94', '#db0070',
  ];

  function resize() {
    canvas.width  = window.innerWidth;
    canvas.height = window.innerHeight;
  }
  window.addEventListener('resize', resize);
  resize();

  function createParticle() {
    const side = Math.random() < 0.5 ? -1 : 1;
    return {
      x: Math.random() * canvas.width,
      y: -10,
      w: 8 + Math.random() * 8,
      h: 4 + Math.random() * 4,
      color: COLORS[Math.floor(Math.random() * COLORS.length)],
      angle: Math.random() * Math.PI * 2,
      spin:  (Math.random() * 0.2 - 0.1),
      vx:    side * (1 + Math.random() * 2),
      vy:    3 + Math.random() * 4,
      alpha: 1,
      decay: 0.012 + Math.random() * 0.008,
    };
  }

  function tick() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    particles.forEach(p => {
      p.x     += p.vx;
      p.y     += p.vy;
      p.vy    += 0.12;           // gravity
      p.angle += p.spin;
      p.alpha -= p.decay;

      ctx.save();
      ctx.globalAlpha = Math.max(0, p.alpha);
      ctx.translate(p.x, p.y);
      ctx.rotate(p.angle);
      ctx.fillStyle = p.color;
      ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
      ctx.restore();
    });

    particles = particles.filter(p => p.alpha > 0);
    if (particles.length > 0) {
      animId = requestAnimationFrame(tick);
    } else {
      animId = null;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
  }

  return {
    launch(count = 160) {
      for (let i = 0; i < count; i++) particles.push(createParticle());
      if (!animId) tick();
    }
  };
})();
