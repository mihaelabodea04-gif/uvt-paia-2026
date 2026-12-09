// cats.js — Cats roaming freely across the entire background
// Black kitten + white cat with wander steering, obstacle avoidance,
// sitting/licking idle states, alternating footprints that fade after 3 s.

(function () {
  'use strict';

  // ── Canvas setup ─────────────────────────────────────────────────────────────
  const canvas = document.createElement('canvas');
  canvas.style.cssText =
    'position:fixed;top:0;left:0;width:100%;height:100%;pointer-events:none;z-index:3;';
  document.body.appendChild(canvas);
  const ctx = canvas.getContext('2d');

  let W = 0, H = 0;

  function resize() {
    W = canvas.width  = window.innerWidth;
    H = canvas.height = window.innerHeight;
  }
  window.addEventListener('resize', resize);

  function getCalcRect() {
    const el = document.querySelector('.calculator');
    return el ? el.getBoundingClientRect() : null;
  }

  // ── Footprints ────────────────────────────────────────────────────────────────
  const prints = [];
  const PRINT_LIFE = 3000;

  function spawnPrint(x, y, angle, dark) {
    prints.push({ x, y, angle, dark, born: performance.now() });
  }

  function drawPrint(px, py, angle, alpha, dark) {
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.translate(px, py);
    ctx.rotate(angle + Math.PI / 2); // toes point forward
    ctx.fillStyle = dark ? 'rgba(30,20,25,1)' : 'rgba(185,170,178,1)';
    // main pad
    ctx.beginPath(); ctx.ellipse(0, 3.5, 4.2, 3.2, 0, 0, Math.PI * 2); ctx.fill();
    // 4 toes
    for (const [tx, ty] of [[-5, -3], [-2, -6.5], [2, -6.5], [5, -3]]) {
      ctx.beginPath(); ctx.arc(tx, ty, 2.1, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }

  function tickPrints(now) {
    for (let i = prints.length - 1; i >= 0; i--) {
      const p = prints[i];
      const age = now - p.born;
      if (age > PRINT_LIFE) { prints.splice(i, 1); continue; }
      drawPrint(p.x, p.y, p.angle, (1 - age / PRINT_LIFE) * 0.62, p.dark);
    }
  }

  // ── Colour palettes ───────────────────────────────────────────────────────────
  function pal(dark) {
    return dark
      ? { body: '#1e1a1e', shade: '#0e0a0e', eye: '#00e87a',
          inner: '#ff99bb', wsk: 'rgba(255,255,255,0.55)', belly: null }
      : { body: '#f0eceb', shade: '#cac2c6', eye: '#55aaff',
          inner: '#ffb3cc', wsk: 'rgba(0,0,0,0.22)',        belly: '#fff' };
  }

  // ── Shared drawing helpers ────────────────────────────────────────────────────
  function swingLeg(ox, oy, len, w, swing, col) {
    ctx.save();
    ctx.translate(ox, oy);
    ctx.rotate(swing);
    ctx.fillStyle = col;
    ctx.beginPath();
    ctx.ellipse(0, len * 0.5, w * 0.5, len * 0.5, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  function ears(hx, hy, s, shade, inner) {
    ctx.fillStyle = shade;
    ctx.beginPath();
    ctx.moveTo(hx-s*0.17, hy-s*0.26); ctx.lineTo(hx-s*0.06, hy-s*0.54);
    ctx.lineTo(hx+s*0.09, hy-s*0.26); ctx.closePath(); ctx.fill();
    ctx.beginPath();
    ctx.moveTo(hx+s*0.09, hy-s*0.26); ctx.lineTo(hx+s*0.23, hy-s*0.52);
    ctx.lineTo(hx+s*0.37, hy-s*0.26); ctx.closePath(); ctx.fill();
    ctx.fillStyle = inner;
    ctx.beginPath();
    ctx.moveTo(hx-s*0.14, hy-s*0.28); ctx.lineTo(hx-s*0.06, hy-s*0.47);
    ctx.lineTo(hx+s*0.07, hy-s*0.28); ctx.closePath(); ctx.fill();
    ctx.beginPath();
    ctx.moveTo(hx+s*0.11, hy-s*0.28); ctx.lineTo(hx+s*0.23, hy-s*0.47);
    ctx.lineTo(hx+s*0.34, hy-s*0.28); ctx.closePath(); ctx.fill();
  }

  function eyesSide(hx, hy, s, eyeCol) {
    ctx.fillStyle = eyeCol;
    ctx.beginPath(); ctx.ellipse(hx+s*0.07, hy-s*0.07, s*0.10, s*0.11, 0, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle = '#111';
    ctx.beginPath(); ctx.ellipse(hx+s*0.07, hy-s*0.07, s*0.055, s*0.08, 0, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle = '#fff';
    ctx.beginPath(); ctx.arc(hx+s*0.09, hy-s*0.11, s*0.03, 0, Math.PI*2); ctx.fill();
  }

  function eyesFront(hx, hy, s, eyeCol, squint) {
    if (squint) {
      ctx.strokeStyle = eyeCol; ctx.lineWidth = s*0.09; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.arc(hx-s*0.14, hy, s*0.11, Math.PI+0.4, -0.4); ctx.stroke();
      ctx.beginPath(); ctx.arc(hx+s*0.14, hy, s*0.11, Math.PI+0.4, -0.4); ctx.stroke();
    } else {
      ctx.fillStyle = eyeCol;
      ctx.beginPath(); ctx.ellipse(hx-s*0.14, hy, s*0.11, s*0.12, 0, 0, Math.PI*2); ctx.fill();
      ctx.beginPath(); ctx.ellipse(hx+s*0.14, hy, s*0.11, s*0.12, 0, 0, Math.PI*2); ctx.fill();
      ctx.fillStyle = '#111';
      ctx.beginPath(); ctx.ellipse(hx-s*0.14, hy, s*0.055, s*0.08, 0, 0, Math.PI*2); ctx.fill();
      ctx.beginPath(); ctx.ellipse(hx+s*0.14, hy, s*0.055, s*0.08, 0, 0, Math.PI*2); ctx.fill();
      ctx.fillStyle = '#fff';
      ctx.beginPath(); ctx.arc(hx-s*0.12, hy-s*0.04, s*0.03, 0, Math.PI*2); ctx.fill();
      ctx.beginPath(); ctx.arc(hx+s*0.16, hy-s*0.04, s*0.03, 0, Math.PI*2); ctx.fill();
    }
  }

  function nose(hx, hy, s) {
    ctx.fillStyle = '#ff69b4';
    ctx.beginPath();
    ctx.moveTo(hx,       hy+s*0.09);
    ctx.lineTo(hx-s*0.08, hy+s*0.17);
    ctx.lineTo(hx+s*0.08, hy+s*0.17);
    ctx.closePath(); ctx.fill();
  }

  // ── Walking cat (horizontal, head to +x) ─────────────────────────────────────
  function drawWalking(s, walkCycle, tailAngle, dark) {
    const c   = pal(dark);
    const sw  = Math.sin(walkCycle) * 0.5;

    // tail
    ctx.save();
    ctx.lineWidth = s*0.21; ctx.lineCap = 'round'; ctx.strokeStyle = c.shade;
    const tbx = -s*0.64, tby = -s*0.04;
    ctx.beginPath();
    ctx.moveTo(tbx, tby);
    ctx.quadraticCurveTo(tbx-s*0.5, tby+tailAngle*s*0.55, tbx-s*0.22, tby+tailAngle*s*1.0);
    ctx.stroke();
    ctx.fillStyle = dark ? '#3c3c3c' : '#fff';
    ctx.beginPath(); ctx.arc(tbx-s*0.22, tby+tailAngle*s*1.0, s*0.14, 0, Math.PI*2); ctx.fill();
    ctx.restore();

    // legs: back pair then front pair
    swingLeg(-s*0.44, s*0.26, s*0.60, s*0.17,  0.3+sw, c.shade);
    swingLeg(-s*0.32, s*0.26, s*0.60, s*0.17,  0.3-sw, c.shade);
    swingLeg( s*0.26, s*0.20, s*0.60, s*0.17, -0.1-sw, c.shade);
    swingLeg( s*0.40, s*0.20, s*0.60, s*0.17, -0.1+sw, c.shade);

    // body
    ctx.fillStyle = c.body;
    ctx.beginPath(); ctx.ellipse(0, 0, s*0.70, s*0.37, 0, 0, Math.PI*2); ctx.fill();
    if (c.belly) {
      ctx.fillStyle = c.belly;
      ctx.beginPath(); ctx.ellipse(0, s*0.08, s*0.38, s*0.21, 0, 0, Math.PI*2); ctx.fill();
    }

    // head
    const hx = s*0.75, hy = -s*0.19;
    ctx.fillStyle = c.body;
    ctx.beginPath(); ctx.ellipse(hx, hy, s*0.38, s*0.33, -0.14, 0, Math.PI*2); ctx.fill();

    ears(hx, hy, s, c.shade, c.inner);
    eyesSide(hx, hy, s, c.eye);

    // nose (side view)
    ctx.fillStyle = '#ff69b4';
    ctx.beginPath();
    ctx.moveTo(hx+s*0.33, hy+s*0.01);
    ctx.lineTo(hx+s*0.27, hy+s*0.09);
    ctx.lineTo(hx+s*0.39, hy+s*0.09);
    ctx.closePath(); ctx.fill();

    // whiskers
    ctx.strokeStyle = c.wsk; ctx.lineWidth = 0.9; ctx.lineCap = 'round';
    for (const [ex, ey] of [
      [hx+s*0.65, hy+s*0.02], [hx+s*0.65, hy+s*0.11], [hx+s*0.65, hy+s*0.20],
    ]) { ctx.beginPath(); ctx.moveTo(hx+s*0.33, hy+s*0.07); ctx.lineTo(ex, ey); ctx.stroke(); }
  }

  // ── Sitting / licking cat (upright front view, head to -y) ───────────────────
  function drawSitting(s, tailAngle, lickPhase, state, dark) {
    const c = pal(dark);

    // tail curled to side
    ctx.save();
    ctx.lineWidth = s*0.20; ctx.lineCap = 'round'; ctx.strokeStyle = c.shade;
    ctx.beginPath();
    ctx.moveTo(s*0.08, s*0.44);
    ctx.quadraticCurveTo(s*0.65+tailAngle*s*0.25, s*0.65, s*0.38, s*0.68);
    ctx.stroke();
    ctx.fillStyle = dark ? '#3c3c3c' : '#fff';
    ctx.beginPath(); ctx.arc(s*0.38, s*0.68, s*0.13, 0, Math.PI*2); ctx.fill();
    ctx.restore();

    // hind legs
    ctx.fillStyle = c.shade;
    ctx.beginPath(); ctx.ellipse(-s*0.24, s*0.44, s*0.21, s*0.14,  0.4, 0, Math.PI*2); ctx.fill();
    ctx.beginPath(); ctx.ellipse( s*0.14, s*0.44, s*0.21, s*0.14, -0.4, 0, Math.PI*2); ctx.fill();

    // body
    ctx.fillStyle = c.body;
    ctx.beginPath(); ctx.ellipse(0, s*0.14, s*0.35, s*0.49, 0, 0, Math.PI*2); ctx.fill();
    if (c.belly) {
      ctx.fillStyle = c.belly;
      ctx.beginPath(); ctx.ellipse(0, s*0.22, s*0.21, s*0.30, 0, 0, Math.PI*2); ctx.fill();
    }

    // paws
    ctx.fillStyle = c.shade;
    if (state === 'licking') {
      ctx.beginPath(); ctx.ellipse(s*0.18, s*0.57, s*0.14, s*0.09, -0.3, 0, Math.PI*2); ctx.fill();
      const pawX = -s*0.08 + lickPhase * s*0.12;
      const pawY = -s*0.48 - Math.abs(lickPhase) * s*0.26;
      ctx.beginPath(); ctx.ellipse(pawX, pawY, s*0.14, s*0.09, -0.5, 0, Math.PI*2); ctx.fill();
    } else {
      ctx.beginPath(); ctx.ellipse(-s*0.18, s*0.57, s*0.14, s*0.09, 0.3, 0, Math.PI*2); ctx.fill();
      ctx.beginPath(); ctx.ellipse( s*0.14, s*0.57, s*0.14, s*0.09,-0.3, 0, Math.PI*2); ctx.fill();
    }

    // head
    const hx = 0, hy = -s*0.52;
    ctx.fillStyle = c.body;
    ctx.beginPath(); ctx.arc(hx, hy, s*0.36, 0, Math.PI*2); ctx.fill();

    // ears (upright)
    ctx.fillStyle = c.shade;
    ctx.beginPath();
    ctx.moveTo(hx-s*0.22, hy-s*0.21); ctx.lineTo(hx-s*0.33, hy-s*0.54); ctx.lineTo(hx-s*0.08, hy-s*0.30);
    ctx.closePath(); ctx.fill();
    ctx.beginPath();
    ctx.moveTo(hx+s*0.08, hy-s*0.30); ctx.lineTo(hx+s*0.33, hy-s*0.54); ctx.lineTo(hx+s*0.22, hy-s*0.21);
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = c.inner;
    ctx.beginPath();
    ctx.moveTo(hx-s*0.19, hy-s*0.23); ctx.lineTo(hx-s*0.28, hy-s*0.47); ctx.lineTo(hx-s*0.09, hy-s*0.30);
    ctx.closePath(); ctx.fill();
    ctx.beginPath();
    ctx.moveTo(hx+s*0.09, hy-s*0.30); ctx.lineTo(hx+s*0.28, hy-s*0.47); ctx.lineTo(hx+s*0.19, hy-s*0.23);
    ctx.closePath(); ctx.fill();

    eyesFront(hx, hy, s, c.eye, state === 'licking');
    nose(hx, hy, s);

    // whiskers
    ctx.strokeStyle = c.wsk; ctx.lineWidth = 0.9; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(hx, hy+s*0.13); ctx.lineTo(hx-s*0.42, hy+s*0.07); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(hx, hy+s*0.13); ctx.lineTo(hx-s*0.42, hy+s*0.17); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(hx, hy+s*0.13); ctx.lineTo(hx+s*0.42, hy+s*0.07); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(hx, hy+s*0.13); ctx.lineTo(hx+s*0.42, hy+s*0.17); ctx.stroke();

    // mouth
    ctx.strokeStyle = c.wsk; ctx.lineWidth = 1.1; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(hx, hy+s*0.17); ctx.lineTo(hx-s*0.08, hy+s*0.24); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(hx, hy+s*0.17); ctx.lineTo(hx+s*0.08, hy+s*0.24); ctx.stroke();

    // tongue
    if (state === 'licking' && lickPhase > -0.1) {
      ctx.fillStyle = '#ff5588';
      ctx.beginPath(); ctx.ellipse(hx, hy+s*0.27, s*0.07, s*0.10, 0, 0, Math.PI*2); ctx.fill();
    }
  }

  // ── Cat class with free-roam steering ─────────────────────────────────────────
  class Cat {
    constructor({ dark, x, y, angle, speed, size }) {
      this.dark  = dark;
      this.x = x; this.y = y;
      this.angle = angle;
      this.speed = speed;
      this.size  = size;
      this.wander     = 0;       // accumulated turn drift
      this.state      = 'walking';
      this.stateTimer = 0;
      this.walkCycle  = 0;
      this.tailAngle  = 0.5;
      this.tailDir    = 1;
      this.lickPhase  = 0;
      this.stepClock  = 0;
      this.stepSide   = 1;
      this.nextSitIn  = 280 + Math.floor(Math.random() * 380);
    }

    steer() {
      const margin    = 85;
      const lookAhead = 68;

      // Predict a point ahead in the current direction
      const fx = this.x + Math.cos(this.angle) * lookAhead;
      const fy = this.y + Math.sin(this.angle) * lookAhead;

      let avoidX = 0, avoidY = 0;

      // Avoid screen edges
      if (fx < margin)         avoidX += 1;
      if (fx > W - margin)     avoidX -= 1;
      if (fy < margin)         avoidY += 1;
      if (fy > H - margin)     avoidY -= 1;

      // Avoid calculator bounding box
      const rect = getCalcRect();
      if (rect) {
        const pad = 55;
        const inX = fx > rect.left - pad && fx < rect.right  + pad;
        const inY = fy > rect.top  - pad && fy < rect.bottom + pad;
        if (inX && inY) {
          const cx = rect.left + rect.width  / 2;
          const cy = rect.top  + rect.height / 2;
          const dx = fx - cx, dy = fy - cy;
          const len = Math.hypot(dx, dy) || 1;
          avoidX += dx / len * 1.4;
          avoidY += dy / len * 1.4;
        }
      }

      if (avoidX !== 0 || avoidY !== 0) {
        // Steer toward avoidance direction
        const target = Math.atan2(avoidY, avoidX);
        let diff = target - this.angle;
        while (diff >  Math.PI) diff -= Math.PI * 2;
        while (diff < -Math.PI) diff += Math.PI * 2;
        this.angle  += diff * 0.13;
        this.wander *= 0.4; // damp wander during avoidance
      } else {
        // Natural wandering: smoothly randomise heading
        this.wander += (Math.random() - 0.5) * 0.07;
        this.wander  = Math.max(-0.55, Math.min(0.55, this.wander));
        this.angle  += this.wander * 0.032;
      }
    }

    update() {
      // Tail always wags regardless of state
      this.tailAngle += 0.045 * this.tailDir;
      if (this.tailAngle > 0.9) this.tailDir = -1;
      if (this.tailAngle < 0.0) this.tailDir =  1;

      this.stateTimer++;

      switch (this.state) {

        case 'walking': {
          this.steer();
          this.x += Math.cos(this.angle) * this.speed;
          this.y += Math.sin(this.angle) * this.speed;

          // Hard clamp so cats never leave the viewport
          this.x = Math.max(this.size + 4, Math.min(W - this.size - 4, this.x));
          this.y = Math.max(this.size + 4, Math.min(H - this.size - 4, this.y));

          this.walkCycle += 0.3;
          this.stepClock++;

          // Drop footprint every 14 frames, alternating sides
          if (this.stepClock % 14 === 0) {
            const perp = this.angle + Math.PI / 2;
            const off  = this.stepSide * this.size * 0.3;
            spawnPrint(
              this.x + Math.cos(perp) * off,
              this.y + Math.sin(perp) * off,
              this.angle, this.dark
            );
            this.stepSide *= -1;
          }

          // Decide to sit (not too close to calculator or edges)
          this.nextSitIn--;
          if (this.nextSitIn <= 0) {
            const margin = 70;
            const rect   = getCalcRect();
            const nearCalc = rect &&
              this.x > rect.left - margin && this.x < rect.right  + margin &&
              this.y > rect.top  - margin && this.y < rect.bottom + margin;
            const nearEdge =
              this.x < margin || this.x > W - margin ||
              this.y < margin || this.y > H - margin;
            if (!nearCalc && !nearEdge) {
              this.state = 'sitting';
              this.stateTimer = 0;
            } else {
              this.nextSitIn = 60; // retry soon
            }
          }
          break;
        }

        case 'sitting':
          if (this.stateTimer > 55) {
            this.state = 'licking';
            this.stateTimer = 0;
          }
          break;

        case 'licking':
          this.lickPhase = Math.sin(this.stateTimer * 0.14);
          if (this.stateTimer > 165) {
            this.state = 'walking';
            this.stateTimer = 0;
            this.nextSitIn = 280 + Math.floor(Math.random() * 380);
          }
          break;
      }
    }

    draw() {
      ctx.save();
      ctx.translate(this.x, this.y);

      if (this.state === 'walking') {
        ctx.rotate(this.angle);
        drawWalking(this.size, this.walkCycle, this.tailAngle, this.dark);
      } else {
        // Sitting: always face up toward the viewer — no rotation needed
        // (drawSitting draws head at local (0, -s*0.52) = screen-up)
        drawSitting(this.size, this.tailAngle, this.lickPhase, this.state, this.dark);
      }

      ctx.restore();
    }
  }

  // ── Spawn helpers ─────────────────────────────────────────────────────────────
  function safeSpawn(size) {
    const rect = getCalcRect();
    const margin = 70;
    let x, y, tries = 0;
    do {
      x = margin + Math.random() * (W - margin * 2);
      y = margin + Math.random() * (H - margin * 2);
      tries++;
    } while (tries < 50 && rect &&
      x > rect.left - margin && x < rect.right  + margin &&
      y > rect.top  - margin && y < rect.bottom + margin);
    return { x, y };
  }

  // ── Create cats & start loop ──────────────────────────────────────────────────
  const cats = [];

  function init() {
    const a = safeSpawn(20);
    const b = safeSpawn(25);
    cats.push(new Cat({ dark: true,  ...a, angle: Math.random() * Math.PI * 2, speed: 1.65, size: 20 }));
    cats.push(new Cat({ dark: false, ...b, angle: Math.random() * Math.PI * 2, speed: 1.10, size: 25 }));
  }

  function loop() {
    ctx.clearRect(0, 0, W, H);
    const now = performance.now();
    tickPrints(now);
    cats.forEach(c => { c.update(); c.draw(); });
    requestAnimationFrame(loop);
  }

  window.addEventListener('load', () => {
    resize();
    init();
    loop();
  });

})();
