/* =====================================================================
   ONE MORE RUN — render.js
   Canvas 2D renderer. Everything is drawn procedurally: no image assets.
   Camera follows the player; world units scale with the larger screen edge.
   ===================================================================== */
(function () {
  const OMR = window.OMR, TAU = Math.PI * 2;
  const R = (OMR.Render = {
    canvas: null, ctx: null, dpr: 1, w: 0, h: 0, scale: 1,
    pattern: null, vignette: null, t: 0,

    init(canvas) {
      this.canvas = canvas; this.ctx = canvas.getContext("2d", { alpha: false });
      this.pattern = this.makePattern();
      this.resize();
    },
    resize() {
      const w = window.innerWidth, h = window.innerHeight;
      this.dpr = Math.min(2, window.devicePixelRatio || 1);
      this.w = w; this.h = h;
      this.canvas.width = Math.floor(w * this.dpr); this.canvas.height = Math.floor(h * this.dpr);
      this.canvas.style.width = w + "px"; this.canvas.style.height = h + "px";
      this.scale = Math.max(w, h) / 1050;
      this.makeVignette();
    },
    makeVignette() {
      const c = document.createElement("canvas"); c.width = Math.max(2, Math.floor(this.w / 2)); c.height = Math.max(2, Math.floor(this.h / 2));
      const g = c.getContext("2d");
      const grd = g.createRadialGradient(c.width / 2, c.height / 2, Math.min(c.width, c.height) * 0.35, c.width / 2, c.height / 2, Math.max(c.width, c.height) * 0.75);
      grd.addColorStop(0, "rgba(0,0,0,0)"); grd.addColorStop(1, "rgba(0,0,0,0.6)");
      g.fillStyle = grd; g.fillRect(0, 0, c.width, c.height);
      this.vignette = c;
    },
    makePattern() {
      const S = 192, c = document.createElement("canvas"); c.width = S; c.height = S; const g = c.getContext("2d");
      let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
      g.fillStyle = "#151b28"; g.fillRect(0, 0, S, S);
      for (let i = 0; i < 14; i++) { g.fillStyle = "rgba(255,255,255,0.025)"; g.beginPath(); g.ellipse(rnd() * S, rnd() * S, 12 + rnd() * 28, 8 + rnd() * 18, rnd() * 3, 0, TAU); g.fill(); }
      for (let i = 0; i < 22; i++) { g.fillStyle = "rgba(0,0,0,0.18)"; g.beginPath(); g.ellipse(rnd() * S, rnd() * S, 4 + rnd() * 12, 3 + rnd() * 7, rnd() * 3, 0, TAU); g.fill(); }
      for (let i = 0; i < 40; i++) { const x = rnd() * S, y = rnd() * S; g.strokeStyle = "rgba(120,160,140,0.22)"; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (rnd() - 0.5) * 6, y - 4 - rnd() * 6); g.stroke(); }
      for (let i = 0; i < 6; i++) { g.fillStyle = i % 2 ? "rgba(140,120,220,0.35)" : "rgba(230,200,120,0.3)"; g.beginPath(); g.arc(rnd() * S, rnd() * S, 1.6, 0, TAU); g.fill(); }
      return this.ctx.createPattern(c, "repeat");
    },

    // ------------------------------------------------------------ ambient grade (night → dawn)
    // Colour keys along the run: ground tint, horizon wash, light colour, vignette strength. Interpolated by run time
    // and eased every frame, so the backdrop drifts smoothly from moonlit night to a warm dawn (and on into morning in endless).
    GRADE_KEYS: [
      { t: 0,   ground: [14, 18, 30],  top: [26, 36, 66],   light: [160, 185, 255], vig: 0.60 },
      { t: 170, ground: [19, 15, 36],  top: [44, 30, 76],   light: [186, 160, 255], vig: 0.66 },  // first boss: deep violet
      { t: 350, ground: [10, 17, 33],  top: [20, 40, 78],   light: [140, 200, 255], vig: 0.60 },  // cold small hours
      { t: 530, ground: [24, 22, 46],  top: [96, 62, 110],  light: [255, 170, 150], vig: 0.50 },  // pre-dawn indigo
      { t: 600, ground: [62, 44, 46],  top: [255, 176, 118], light: [255, 214, 160], vig: 0.34 },  // dawn
      { t: 760, ground: [78, 64, 58],  top: [255, 226, 180], light: [255, 242, 210], vig: 0.24 }   // morning (endless)
    ],
    updateGrade(G) {
      const K = this.GRADE_KEYS, t = Math.max(0, Math.min(G.time || 0, K[K.length - 1].t));
      let i = 0; while (i < K.length - 2 && t > K[i + 1].t) i++;
      const a = K[i], b = K[i + 1], u = Math.max(0, Math.min(1, (t - a.t) / (b.t - a.t))), f = u * u * (3 - 2 * u);
      const mixA = (p, q, k) => [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, p[2] + (q[2] - p[2]) * k];
      const tg = { ground: mixA(a.ground, b.ground, f), top: mixA(a.top, b.top, f), light: mixA(a.light, b.light, f), vig: a.vig + (b.vig - a.vig) * f, boss: 0 };
      // boss fights: crimson grade eases in over ~1s and out again
      this.bossEase = (this.bossEase || 0) + ((G.boss && G.state === "playing" ? 1 : 0) - (this.bossEase || 0)) * 0.035;
      const be = this.bossEase; tg.boss = be;
      tg.ground = mixA(tg.ground, [78, 18, 32], be * 0.55); tg.top = mixA(tg.top, [140, 34, 56], be * 0.5); tg.vig += 0.14 * be;
      // smooth toward the target (exponential, ≈0.6s time constant) so nothing ever snaps
      const k = 1 - Math.exp(-(1 / 60) * 1.8), g = (this.grade = this.grade || { ground: tg.ground.slice(), top: tg.top.slice(), light: tg.light.slice(), vig: tg.vig, boss: 0 });
      g.ground = mixA(g.ground, tg.ground, k); g.top = mixA(g.top, tg.top, k); g.light = mixA(g.light, tg.light, k);
      g.vig += (tg.vig - g.vig) * k; g.boss += (tg.boss - g.boss) * k;
      return g;
    },
    rgb(c) { return `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`; },
    rgba(c, a) { return `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`; },

    // World-space ambient layers over the ground: graded tint, drifting light pools, fog banks and rising motes.
    // Everything is cell-hashed and time-driven (no state, no allocation) and scrolls with parallax so the scene breathes.
    drawAmbient(ctx, G, L, T, R, B, gr) {
      const p = G.player, t = this.t;
      ctx.fillStyle = this.rgba(gr.ground, 0.55); ctx.fillRect(L, T, R - L, B - T); // grade the ground pattern
      const layer = (par, period, fn) => { // parallax-scrolling infinite cell grid
        const ox = p.x * par, oy = p.y * par, x0 = Math.floor((L + ox) / period) * period - ox, y0 = Math.floor((T + oy) / period) * period - oy;
        for (let x = x0; x < R; x += period) for (let y = y0; y < B; y += period) { const h = this.hash(x + ox, y + oy); fn(x, y, h); }
      };
      // moonlight / dawn pools: large soft beams that drift slowly
      layer(0.45, 560, (x, y, h) => {
        const cx = x + period0(h) * 560 + Math.sin(t * 0.11 + h * 9) * 60, cy = y + period0(h * 1.7) * 560 + Math.cos(t * 0.09 + h * 7) * 50, r = 170 + period0(h * 2.3) * 120;
        const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r); g.addColorStop(0, this.rgba(gr.light, 0.085 + 0.03 * Math.sin(t * 0.4 + h * 5))); g.addColorStop(1, this.rgba(gr.light, 0));
        ctx.fillStyle = g; ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
      });
      // fog banks: flatter, slower, lighter than the ground
      layer(0.3, 440, (x, y, h) => {
        const cx = x + period0(h * 3.1) * 440 + Math.sin(t * 0.07 + h * 11) * 90, cy = y + period0(h * 4.7) * 440 + Math.cos(t * 0.05 + h * 13) * 70, r = 120 + period0(h * 5.3) * 110;
        const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r); const a = 0.05 + 0.02 * Math.sin(t * 0.3 + h * 6);
        g.addColorStop(0, this.rgba(gr.top, a)); g.addColorStop(1, this.rgba(gr.top, 0));
        ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(cx, cy, r, r * 0.55, 0, 0, TAU); ctx.fill();
      });
      // motes: slow rising sparks of the current light, twinkling
      layer(0.75, 260, (x, y, h) => {
        for (let i = 0; i < 3; i++) {
          const hh = h * (i + 1) * 1.618, ph = t * (0.25 + period0(hh) * 0.3) + period0(hh * 2) * 10;
          const mx = x + period0(hh * 3) * 260 + Math.sin(ph * 2.1) * 14, my = y + period0(hh * 5) * 260 - ((t * (8 + period0(hh * 7) * 10) + period0(hh) * 260) % 260) + 130;
          const a = (0.25 + 0.75 * period0(hh * 9)) * (0.45 + 0.55 * Math.sin(t * (1.5 + period0(hh * 11)) + ph * 3));
          if (a <= 0.04) continue;
          ctx.fillStyle = this.rgba(gr.light, a * 0.8); ctx.beginPath(); ctx.arc(mx, my, 1.1 + period0(hh * 13) * 1.2, 0, TAU); ctx.fill();
        }
      });
      function period0(v) { const q = Math.sin(v * 12.9898) * 43758.5453; return q - Math.floor(q); }
    },
    hash(x, y) { const q = Math.sin(x * 0.017 + y * 0.031) * 43758.5453; return q - Math.floor(q); },
    // screen-space: horizon wash (sky reflecting) + graded vignette + boss crimson
    drawGradeOverlay(ctx, G, w, h, gr) {
      const t = this.t, g = ctx.createLinearGradient(0, 0, 0, h * 0.62);
      g.addColorStop(0, this.rgba(gr.top, 0.30)); g.addColorStop(1, this.rgba(gr.top, 0));
      ctx.fillStyle = g; ctx.fillRect(0, 0, w, h * 0.62);
      if (gr.boss > 0.01) {
        const pulse = 0.8 + 0.2 * Math.sin(t * 2.2), rg = ctx.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.3, w / 2, h / 2, Math.max(w, h) * 0.72);
        rg.addColorStop(0, "rgba(120,10,30,0)"); rg.addColorStop(1, `rgba(150,18,40,${(0.26 * gr.boss * pulse).toFixed(3)})`);
        ctx.fillStyle = rg; ctx.fillRect(0, 0, w, h);
      }
    },

    draw() {
      const G = OMR.Game, ctx = this.ctx, w = this.w, h = this.h, dpr = this.dpr;
      this.t += 1 / 60;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const gr = this.updateGrade(G);
      ctx.fillStyle = this.rgb(gr.ground); ctx.fillRect(0, 0, w, h);
      if (!G.player || G.state === "idle") return;
      const p = G.player, s = this.scale;
      const shx = (Math.random() - 0.5) * 2 * G.shake, shy = (Math.random() - 0.5) * 2 * G.shake;
      ctx.save();
      ctx.translate(w / 2 + shx, h / 2 + shy); ctx.scale(s, s); ctx.translate(-p.x, -p.y);
      const vw = w / s, vh = h / s; G.view.w = vw; G.view.h = vh;
      const L = p.x - vw / 2 - 90, T = p.y - vh / 2 - 90, Rr = p.x + vw / 2 + 90, B = p.y + vh / 2 + 90;
      this.drawGround(ctx, L, T, vw + 180, vh + 180);
      this.drawAmbient(ctx, G, L, T, Rr, B, gr);
      this.drawZones(ctx, G);
      this.drawGems(ctx, G, L, T, Rr, B);
      this.drawDrops(ctx, G, L, T, Rr, B);
      this.drawEnemies(ctx, G, L, T, Rr, B);
      this.drawEnemyProjs(ctx, G);
      this.drawPlayer(ctx, G);
      this.drawWeapons(ctx, G, L, T, Rr, B);
      this.drawParticles(ctx, G);
      this.drawTexts(ctx, G);
      ctx.restore();
      this.drawScreenFx(ctx, G, w, h);
      this.drawJoystick(ctx);
    },

    // ------------------------------------------------------------ ground
    drawGround(ctx, x, y, w, h) {
      if (this.pattern) { ctx.fillStyle = this.pattern; ctx.fillRect(x, y, w, h); }
      else { ctx.fillStyle = "#151b28"; ctx.fillRect(x, y, w, h); }
    },

    // ------------------------------------------------------------ zones (burning ground)
    drawZones(ctx, G) {
      for (const z of G.zones) {
        const a = Math.min(1, z.life / 0.5);
        const fl = 0.22 + Math.sin(this.t * 14 + z.x) * 0.06;
        ctx.globalAlpha = a * fl; ctx.fillStyle = "#ff7b3c"; ctx.beginPath(); ctx.arc(z.x, z.y, z.r, 0, TAU); ctx.fill();
        ctx.globalAlpha = a * 0.5; ctx.strokeStyle = "#ffb347"; ctx.lineWidth = 3; ctx.stroke();
        ctx.globalAlpha = 1;
      }
    },

    // ------------------------------------------------------------ gems
    drawGems(ctx, G, L, T, Rr, B) {
      const t = this.t;
      for (const g of G.gems) {
        if (g.x < L || g.x > Rr || g.y < T || g.y > B) continue;
        const big = g.v >= 25, mid = g.v >= 5;
        const size = big ? 9 : mid ? 7 : 5;
        const col = big ? "#ffc93c" : mid ? "#5ad35a" : "#5ad3ff";
        const y = g.y + Math.sin(t * 4 + g.t) * 2;
        if (mid) { ctx.shadowColor = col; ctx.shadowBlur = big ? 14 : 8; }
        ctx.fillStyle = col;
        ctx.beginPath(); ctx.moveTo(g.x, y - size); ctx.lineTo(g.x + size * 0.75, y); ctx.lineTo(g.x, y + size); ctx.lineTo(g.x - size * 0.75, y); ctx.closePath(); ctx.fill();
        ctx.shadowBlur = 0;
        ctx.fillStyle = "rgba(255,255,255,0.55)"; ctx.beginPath(); ctx.moveTo(g.x, y - size); ctx.lineTo(g.x + size * 0.75, y); ctx.lineTo(g.x, y - size * 0.1); ctx.lineTo(g.x - size * 0.75, y); ctx.closePath(); ctx.fill();
      }
    },

    // ------------------------------------------------------------ drops
    drawDrops(ctx, G, L, T, Rr, B) {
      const t = this.t;
      for (const d of G.drops) {
        if (d.x < L || d.x > Rr || d.y < T || d.y > B) continue;
        const y = d.y + Math.sin(t * 3 + d.x) * 3 - 6;
        ctx.save(); ctx.translate(d.x, y);
        ctx.shadowBlur = 16;
        if (d.type === "heart") {
          ctx.shadowColor = "#ff5d73"; ctx.fillStyle = "#ff5d73";
          const s = 11;
          ctx.beginPath(); ctx.moveTo(0, s * 0.9); ctx.bezierCurveTo(-s * 1.4, -s * 0.2, -s * 0.6, -s * 1.2, 0, -s * 0.4); ctx.bezierCurveTo(s * 0.6, -s * 1.2, s * 1.4, -s * 0.2, 0, s * 0.9); ctx.fill();
          ctx.fillStyle = "rgba(255,255,255,0.5)"; ctx.beginPath(); ctx.arc(-s * 0.4, -s * 0.5, s * 0.22, 0, TAU); ctx.fill();
        } else if (d.type === "magnet") {
          ctx.shadowColor = "#82aaff"; ctx.strokeStyle = "#ff4d4d"; ctx.lineWidth = 6; ctx.lineCap = "butt";
          ctx.beginPath(); ctx.arc(0, -2, 9, Math.PI, 0); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(-9, -2); ctx.lineTo(-9, 8); ctx.moveTo(9, -2); ctx.lineTo(9, 8); ctx.stroke();
          ctx.strokeStyle = "#e8ecff"; ctx.beginPath(); ctx.moveTo(-9, 5); ctx.lineTo(-9, 9); ctx.moveTo(9, 5); ctx.lineTo(9, 9); ctx.stroke();
        } else {
          ctx.shadowColor = "#ffc93c";
          ctx.fillStyle = "#8b5a2b"; ctx.fillRect(-14, -10, 28, 20);
          ctx.fillStyle = "#a86f3a"; ctx.fillRect(-14, -10, 28, 8);
          ctx.fillStyle = "#ffc93c"; ctx.fillRect(-3, -12, 6, 24); ctx.fillRect(-14, -3, 28, 4);
          ctx.fillStyle = "#fff1b8"; ctx.fillRect(-2, -1, 4, 5);
        }
        ctx.restore();
      }
    },

    // ------------------------------------------------------------ enemies
    drawEnemies(ctx, G, L, T, Rr, B) {
      const p = G.player, t = this.t;
      for (const e of G.enemies) {
        if (e.dead) continue;
        if (e.x < L || e.x > Rr || e.y < T || e.y > B) continue;
        const def = e.def, r = e.r;
        let sc = 1, alpha = 1;
        if (e.spawnT > 0) { sc = Math.max(0.05, 1 - e.spawnT / 0.45); alpha = sc; }
        ctx.save(); ctx.translate(e.x, e.y); ctx.globalAlpha = alpha;
        // shadow
        ctx.fillStyle = "rgba(0,0,0,0.35)"; ctx.beginPath(); ctx.ellipse(0, r * 0.85, r * 0.95 * sc, r * 0.32 * sc, 0, 0, TAU); ctx.fill();
        ctx.scale(sc, sc);
        const look = Math.atan2(p.y - e.y, p.x - e.x), lx = Math.cos(look) * r * 0.08, ly = Math.sin(look) * r * 0.08;
        switch (def.shape) {
          case "slime": this.shapeSlime(ctx, e, r, lx, ly); break;
          case "bat": this.shapeBat(ctx, e, r, lx, ly); break;
          case "skull": this.shapeSkull(ctx, e, r, lx, ly, def.boss); break;
          case "spitter": this.shapeSpitter(ctx, e, r, lx, ly); break;
          case "brute": this.shapeBrute(ctx, e, r, lx, ly); break;
          case "ghost": this.shapeGhost(ctx, e, r, lx, ly, t); break;
          case "death": this.shapeDeath(ctx, e, r, t); break;
        }
        if (e.flash > 0) { ctx.globalAlpha = alpha * 0.8; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, 0, r * 1.05, 0, TAU); ctx.fill(); ctx.globalAlpha = alpha; }
        if (e.slowT > 0) { ctx.strokeStyle = "rgba(157,255,106,0.7)"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, r + 4, 0, TAU); ctx.stroke(); }
        if (e.elite) { ctx.strokeStyle = "#ffc93c"; ctx.lineWidth = 3; ctx.shadowColor = "#ffc93c"; ctx.shadowBlur = 10; ctx.beginPath(); ctx.arc(0, 0, r + 7 + Math.sin(t * 6) * 2, 0, TAU); ctx.stroke(); ctx.shadowBlur = 0; }
        if (def.boss && e.type !== "death") { // crown
          ctx.fillStyle = "#ffc93c"; ctx.beginPath();
          ctx.moveTo(-r * 0.5, -r * 0.75); ctx.lineTo(-r * 0.5, -r * 1.25); ctx.lineTo(-r * 0.2, -r * 0.95); ctx.lineTo(0, -r * 1.35); ctx.lineTo(r * 0.2, -r * 0.95); ctx.lineTo(r * 0.5, -r * 1.25); ctx.lineTo(r * 0.5, -r * 0.75); ctx.closePath(); ctx.fill();
        }
        if (e.elite || def.boss) { // mini hp bar
          const w = r * 2.2, frac = Math.max(0, e.hp / e.maxHp);
          ctx.fillStyle = "rgba(0,0,0,0.6)"; ctx.fillRect(-w / 2, -r - 16, w, 5);
          ctx.fillStyle = def.boss ? "#ff4d4d" : "#ffc93c"; ctx.fillRect(-w / 2, -r - 16, w * frac, 5);
        }
        ctx.restore();
      }
    },
    shapeSlime(ctx, e, r, lx, ly) {
      const sq = 1 + Math.sin(e.walk * 8) * 0.06;
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.ellipse(0, 0, r, r * 0.88 * sq, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = e.def.dark; ctx.globalAlpha *= 0.35; ctx.beginPath(); ctx.ellipse(0, r * 0.35, r * 0.8, r * 0.4, 0, 0, TAU); ctx.fill(); ctx.globalAlpha /= 0.35;
      ctx.fillStyle = "rgba(255,255,255,0.3)"; ctx.beginPath(); ctx.ellipse(-r * 0.35, -r * 0.4, r * 0.28, r * 0.16, -0.5, 0, TAU); ctx.fill();
      ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(-r * 0.32, -r * 0.1, r * 0.22, 0, TAU); ctx.arc(r * 0.32, -r * 0.1, r * 0.22, 0, TAU); ctx.fill();
      ctx.fillStyle = e.def.boss ? "#ff3b3b" : "#102010"; ctx.beginPath(); ctx.arc(-r * 0.32 + lx, -r * 0.1 + ly, r * 0.11, 0, TAU); ctx.arc(r * 0.32 + lx, -r * 0.1 + ly, r * 0.11, 0, TAU); ctx.fill();
      ctx.strokeStyle = "#102010"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, r * 0.25, r * 0.22, 0.2, Math.PI - 0.2); ctx.stroke();
    },
    shapeBat(ctx, e, r, lx, ly) {
      const flap = Math.sin(e.walk * 22) * 0.5;
      ctx.fillStyle = e.def.dark;
      for (const s of [-1, 1]) { ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(s * r * 1.8, -r * (0.5 + flap)); ctx.lineTo(s * r * 1.2, r * 0.35); ctx.lineTo(s * r * 0.5, r * 0.1); ctx.closePath(); ctx.fill(); }
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, 0, r * 0.8, 0, TAU); ctx.fill();
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.moveTo(-r * 0.5, -r * 0.5); ctx.lineTo(-r * 0.35, -r * 1.1); ctx.lineTo(-r * 0.1, -r * 0.6); ctx.closePath(); ctx.fill();
      ctx.beginPath(); ctx.moveTo(r * 0.5, -r * 0.5); ctx.lineTo(r * 0.35, -r * 1.1); ctx.lineTo(r * 0.1, -r * 0.6); ctx.closePath(); ctx.fill();
      ctx.fillStyle = "#ff5d5d"; ctx.beginPath(); ctx.arc(-r * 0.3 + lx, -r * 0.1 + ly, r * 0.16, 0, TAU); ctx.arc(r * 0.3 + lx, -r * 0.1 + ly, r * 0.16, 0, TAU); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.moveTo(-r * 0.2, r * 0.4); ctx.lineTo(-r * 0.1, r * 0.7); ctx.lineTo(0, r * 0.4); ctx.lineTo(r * 0.1, r * 0.7); ctx.lineTo(r * 0.2, r * 0.4); ctx.closePath(); ctx.fill();
    },
    shapeSkull(ctx, e, r, lx, ly, boss) {
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, -r * 0.1, r, 0, TAU); ctx.fill();
      ctx.fillStyle = e.def.dark; ctx.fillRect(-r * 0.55, r * 0.55, r * 1.1, r * 0.4);
      ctx.fillStyle = e.def.color; ctx.fillRect(-r * 0.55, r * 0.55, r * 1.1, r * 0.15);
      ctx.strokeStyle = e.def.dark; ctx.lineWidth = 1.5;
      for (let i = -2; i <= 2; i++) { ctx.beginPath(); ctx.moveTo(i * r * 0.22, r * 0.7); ctx.lineTo(i * r * 0.22, r * 0.95); ctx.stroke(); }
      ctx.fillStyle = "#1a1a24"; ctx.beginPath(); ctx.ellipse(-r * 0.38, -r * 0.15, r * 0.24, r * 0.3, 0, 0, TAU); ctx.ellipse(r * 0.38, -r * 0.15, r * 0.24, r * 0.3, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = boss ? "#ff2d2d" : "#7fe3ff"; ctx.shadowColor = ctx.fillStyle; ctx.shadowBlur = boss ? 14 : 6;
      ctx.beginPath(); ctx.arc(-r * 0.38 + lx, -r * 0.15 + ly, r * 0.1, 0, TAU); ctx.arc(r * 0.38 + lx, -r * 0.15 + ly, r * 0.1, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
      ctx.fillStyle = "#1a1a24"; ctx.beginPath(); ctx.moveTo(-r * 0.1, r * 0.15); ctx.lineTo(r * 0.1, r * 0.15); ctx.lineTo(0, r * 0.4); ctx.closePath(); ctx.fill();
    },
    shapeSpitter(ctx, e, r, lx, ly) {
      const charge = e.atkCd < 0.5 ? 1 + (0.5 - e.atkCd) : 1;
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.ellipse(0, r * 0.45, r * 0.7, r * 0.3, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = "#3a1400"; ctx.beginPath(); ctx.arc(0, r * 0.15, r * 0.42 * Math.min(1.5, charge), 0, TAU); ctx.fill();
      ctx.fillStyle = "#ff6b6b"; ctx.beginPath(); ctx.ellipse(0, r * 0.3, r * 0.2, r * 0.1, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(-r * 0.4, -r * 0.4, r * 0.22, 0, TAU); ctx.arc(r * 0.4, -r * 0.4, r * 0.22, 0, TAU); ctx.fill();
      ctx.fillStyle = "#1a1a24"; ctx.beginPath(); ctx.arc(-r * 0.4 + lx, -r * 0.4 + ly, r * 0.11, 0, TAU); ctx.arc(r * 0.4 + lx, -r * 0.4 + ly, r * 0.11, 0, TAU); ctx.fill();
      ctx.strokeStyle = "#3a1400"; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(-r * 0.65, -r * 0.75); ctx.lineTo(-r * 0.2, -r * 0.6); ctx.moveTo(r * 0.65, -r * 0.75); ctx.lineTo(r * 0.2, -r * 0.6); ctx.stroke();
    },
    shapeBrute(ctx, e, r, lx, ly) {
      const walk = Math.sin(e.walk * 6) * 0.08;
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.arc(-r * 0.95, r * 0.2 + walk * r, r * 0.32, 0, TAU); ctx.arc(r * 0.95, r * 0.2 - walk * r, r * 0.32, 0, TAU); ctx.fill();
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.ellipse(0, r * 0.35, r * 0.62, r * 0.42, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = "#f3e7c9"; ctx.beginPath(); ctx.moveTo(-r * 0.55, -r * 0.75); ctx.lineTo(-r * 0.95, -r * 1.35); ctx.lineTo(-r * 0.25, -r * 0.95); ctx.closePath(); ctx.fill();
      ctx.beginPath(); ctx.moveTo(r * 0.55, -r * 0.75); ctx.lineTo(r * 0.95, -r * 1.35); ctx.lineTo(r * 0.25, -r * 0.95); ctx.closePath(); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(-r * 0.33, -r * 0.2, r * 0.18, 0, TAU); ctx.arc(r * 0.33, -r * 0.2, r * 0.18, 0, TAU); ctx.fill();
      ctx.fillStyle = "#c0392b"; ctx.beginPath(); ctx.arc(-r * 0.33 + lx, -r * 0.2 + ly, r * 0.1, 0, TAU); ctx.arc(r * 0.33 + lx, -r * 0.2 + ly, r * 0.1, 0, TAU); ctx.fill();
      ctx.strokeStyle = "#2a0a05"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-r * 0.6, -r * 0.5); ctx.lineTo(-r * 0.15, -r * 0.38); ctx.moveTo(r * 0.6, -r * 0.5); ctx.lineTo(r * 0.15, -r * 0.38); ctx.stroke();
      ctx.fillStyle = "#2a0a05"; ctx.beginPath(); ctx.rect(-r * 0.4, r * 0.05, r * 0.8, r * 0.16); ctx.fill();
      ctx.fillStyle = "#fff"; for (let i = -1; i <= 1; i += 2) ctx.fillRect(i * r * 0.22 - r * 0.06, r * 0.05, r * 0.12, r * 0.12);
    },
    shapeGhost(ctx, e, r, lx, ly, t) {
      ctx.globalAlpha *= 0.82;
      const bob = Math.sin(t * 3 + e.phase) * 2;
      ctx.translate(0, bob);
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, -r * 0.1, r, Math.PI, 0);
      const waves = 4; for (let i = 0; i <= waves; i++) { const x = r - (i / waves) * r * 2; const y = r * 0.75 + Math.sin(t * 8 + i * 1.5 + e.phase) * r * 0.12; ctx.lineTo(x, y); }
      ctx.closePath(); ctx.fill();
      ctx.fillStyle = "#1a1a2a"; ctx.beginPath(); ctx.ellipse(-r * 0.35, -r * 0.2, r * 0.16, r * 0.24, 0, 0, TAU); ctx.ellipse(r * 0.35, -r * 0.2, r * 0.16, r * 0.24, 0, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.ellipse(lx * 2, r * 0.25 + ly, r * 0.16, r * 0.2, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = "rgba(255,255,255,0.35)"; ctx.beginPath(); ctx.ellipse(-r * 0.3, -r * 0.6, r * 0.3, r * 0.15, -0.4, 0, TAU); ctx.fill();
      ctx.globalAlpha /= 0.82;
    },
    shapeDeath(ctx, e, r, t) {
      const g = ctx.createRadialGradient(0, 0, r * 0.2, 0, 0, r * 1.1); g.addColorStop(0, "#2a2436"); g.addColorStop(1, "#050308");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
      ctx.fillStyle = "#0a0610"; ctx.beginPath(); ctx.ellipse(0, r * 0.05, r * 0.55, r * 0.7, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = "#ff2d2d"; ctx.shadowColor = "#ff2d2d"; ctx.shadowBlur = 16;
      ctx.beginPath(); ctx.arc(-r * 0.22, -r * 0.1, r * 0.1 + Math.sin(t * 10) * r * 0.02, 0, TAU); ctx.arc(r * 0.22, -r * 0.1, r * 0.1 + Math.sin(t * 10) * r * 0.02, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
      ctx.strokeStyle = "#5a4a3a"; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(r * 0.9, -r * 1.8); ctx.lineTo(r * 0.9, r * 0.8); ctx.stroke();
      ctx.strokeStyle = "#d8dde8"; ctx.lineWidth = 5; ctx.beginPath(); ctx.arc(r * 0.2, -r * 1.6, r * 0.8, -0.4, Math.PI * 0.9); ctx.stroke();
    },

    drawEnemyProjs(ctx, G) {
      for (const b of G.eprojs) {
        const col = b.boss ? "#ff4d6d" : "#ff9f43";
        ctx.shadowColor = col; ctx.shadowBlur = 10; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
        ctx.fillStyle = "#fff0d6"; ctx.beginPath(); ctx.arc(b.x, b.y, b.r * 0.45, 0, TAU); ctx.fill();
      }
    },

    // ------------------------------------------------------------ hero (data-driven skins)
    // Draws any hero from its `look` spec: body style, head, eyes, hat, item, cape, wings, aura.
    // ctx is expected at the hero's FEET (0,0); +y is down; the hero is ~60 units tall.
    drawHero(ctx, L, t, o) {
      o = o || {};
      const bob = o.moving ? -Math.abs(Math.sin(o.walk || 0)) * 3 : Math.sin(t * 2.2 + (o.seed || 0)) * 1.2;
      const S = L.scale || 1, as = this.atkS(o), sw = this.isBlade(L) ? this.swordSwing(1 - (o.attack || 0), o.alt) : null, st = sw ? sw.strike : 0;
      ctx.save();
      ctx.translate((o.face || 1) * (2.5 * as + 3.5 * st), bob - 1.5 * as - 1.5 * st); ctx.scale((o.face || 1) * S, S); // lunge + hop on attack, deeper on the sword's strike
      if (sw) ctx.rotate(0.10 * st); // lean into the cut (mirrored space → toward facing)
      ctx.lineJoin = "round"; ctx.lineCap = "round";
      const OUT = "rgba(8,10,20,0.85)";
      if (L.style === "slime") { this.heroSlime(ctx, L, t, o, OUT); ctx.restore(); return; }
      if (L.wings) this.heroWings(ctx, L.wings, t);
      if (L.cape) this.heroCape(ctx, L.cape, t, o);
      this.heroBody(ctx, L, OUT);
      this.heroHead(ctx, L, t, o, OUT);
      if (L.hat && L.hat !== "hood") this.heroHat(ctx, L, t, OUT);
      if (L.item && L.item !== "none") this.heroItem(ctx, L, t, o, OUT);
      ctx.restore();
    },
    // Colour set for a weapon: the hero's starting weapon uses its own colour; anything picked up uses the hero's palette.
    weaponPal(G, w) { const main = w.id === G.startWeaponId || (G.startWeaponEvo && w.id === G.startWeaponEvo), hs = G.heroStyle ? G.heroStyle() : null; return { main, c1: hs ? hs.pal[0] : w.stats.color, c2: hs.pal[1], motif: hs.motif, style: hs.style }; },
    // 0 → 1 → 0 over the life of an attack (o.attack: 1 = just fired, decays to 0)
    atkS(o) { return o && o.attack > 0 ? Math.sin((1 - o.attack) * Math.PI) : 0; },
    fs(ctx, fill, stroke, fn) { ctx.beginPath(); fn(); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 2; ctx.stroke(); } },
    circ(ctx, x, y, r, fill, stroke) { this.fs(ctx, fill, stroke, () => ctx.arc(x, y, r, 0, TAU)); },

    heroBody(ctx, L, OUT) {
      const B = L.body, B2 = L.body2, A = L.accent;
      switch (L.style) {
        case "robe":
          this.fs(ctx, B, OUT, () => { ctx.moveTo(-7, -27); ctx.lineTo(8, -27); ctx.lineTo(15, 0); ctx.lineTo(-15, 0); ctx.closePath(); });
          this.fs(ctx, this.hexA(B2, 0.75), null, () => { ctx.moveTo(-2, -27); ctx.lineTo(4, -27); ctx.lineTo(7, 0); ctx.lineTo(-5, 0); ctx.closePath(); });
          this.fs(ctx, A, null, () => { ctx.moveTo(-7, -27); ctx.lineTo(8, -27); ctx.lineTo(4, -22); ctx.lineTo(-3, -22); ctx.closePath(); });
          break;
        case "armor":
          this.circ(ctx, -11, -23, 6.5, B2, OUT); this.circ(ctx, 11, -23, 6.5, B2, OUT);
          this.fs(ctx, B, OUT, () => this.rrect(ctx, -12, -27, 24, 25, 7));
          ctx.fillStyle = B2; ctx.fillRect(-12, -9, 24, 4);
          this.fs(ctx, A, null, () => { ctx.moveTo(0, -21); ctx.lineTo(3.5, -16.5); ctx.lineTo(0, -12); ctx.lineTo(-3.5, -16.5); ctx.closePath(); });
          break;
        case "coat":
          this.fs(ctx, B, OUT, () => this.rrect(ctx, -10, -28, 21, 26, 5));
          this.fs(ctx, B2, null, () => { ctx.moveTo(-4, -28); ctx.lineTo(6, -28); ctx.lineTo(1, -14); ctx.closePath(); });
          ctx.fillStyle = A; ctx.beginPath(); ctx.arc(1, -11, 1.4, 0, TAU); ctx.arc(1, -5, 1.4, 0, TAU); ctx.fill();
          ctx.fillStyle = "#1a1b2a"; ctx.fillRect(-8, -3, 7, 3); ctx.fillRect(2, -3, 7, 3);
          break;
        default: // tunic
          ctx.fillStyle = B2; ctx.fillRect(-7, -8, 6, 8); ctx.fillRect(1, -8, 6, 8);
          this.fs(ctx, B, OUT, () => this.rrect(ctx, -10, -26, 20, 20, 6));
          ctx.fillStyle = B2; ctx.fillRect(-10, -11, 20, 4);
          this.fs(ctx, A, null, () => ctx.ellipse(0, -26, 7, 3.5, 0, 0, TAU));
      }
    },

    heroHead(ctx, L, t, o, OUT) {
      const hx = 1, hy = -35;
      ctx.fillStyle = L.skin; ctx.fillRect(-2, -28, 5, 4);
      if (L.hat === "hood") {
        this.circ(ctx, hx - 1, hy - 1, 12.5, L.body, OUT);
        this.fs(ctx, L.skin, OUT, () => ctx.ellipse(hx + 3, hy + 2, 6.5, 7.2, 0, 0, TAU));
        this.heroEyes(ctx, L, t, o, hx + 1, hy + 1);
        return;
      }
      this.circ(ctx, hx, hy, 9.5, L.skin, OUT);
      this.circ(ctx, hx - 9.5, hy + 1, 2.2, L.skin, OUT);
      if (L.hair && !["helmet", "horns", "wizard", "tophat", "crown", "halo", "antenna", "goggles"].includes(L.hat)) {
        this.fs(ctx, L.hair, OUT, () => ctx.arc(hx, hy - 1, 9.8, Math.PI * 1.02, Math.PI * 1.98));
        this.fs(ctx, L.hair, null, () => { ctx.moveTo(hx - 9.5, hy - 2); ctx.lineTo(hx - 3, hy - 5); ctx.lineTo(hx - 8, hy + 2); ctx.closePath(); });
      }
      this.heroEyes(ctx, L, t, o, hx, hy);
      ctx.strokeStyle = "rgba(60,30,20,0.7)"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(hx + 5, hy + 4, 2.2, 0.2, Math.PI - 0.4); ctx.stroke();
    },

    heroEyes(ctx, L, t, o, hx, hy) {
      const blink = Math.sin(t * 1.7 + (o.seed || 0) * 2.1) > 0.97;
      const ex = [hx + 2.5, hx + 7], ey = hy - 0.5;
      for (const x of ex) {
        if (L.eyes === "glow") {
          ctx.save(); ctx.shadowColor = L.eyesColor || L.accent; ctx.shadowBlur = 8; ctx.fillStyle = L.eyesColor || L.accent;
          ctx.beginPath(); ctx.arc(x, ey, 1.9, 0, TAU); ctx.fill(); ctx.restore();
        } else if (blink) {
          ctx.strokeStyle = "#1a1a2a"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(x - 1.8, ey); ctx.lineTo(x + 1.8, ey); ctx.stroke();
        } else {
          ctx.fillStyle = "#1a1a2a"; ctx.beginPath(); ctx.ellipse(x, ey, 1.7, 2.3, 0, 0, TAU); ctx.fill();
          ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(x + 0.5, ey - 0.8, 0.6, 0, TAU); ctx.fill();
        }
      }
    },

    heroHat(ctx, L, t, OUT) {
      const H = L.hatColor || L.body2, A = L.accent, hx = 1, hy = -35;
      switch (L.hat) {
        case "bandana":
          this.fs(ctx, H, OUT, () => { ctx.moveTo(hx - 10, hy - 4); ctx.lineTo(hx + 10, hy - 4); ctx.lineTo(hx + 10, hy - 1); ctx.lineTo(hx - 10, hy - 1); ctx.closePath(); });
          this.fs(ctx, H, OUT, () => { ctx.moveTo(hx - 9, hy - 3); ctx.lineTo(hx - 19, hy - 8 + Math.sin(t * 5) * 1.5); ctx.lineTo(hx - 15, hy + 1); ctx.closePath(); });
          break;
        case "helmet":
          this.fs(ctx, H, OUT, () => ctx.arc(hx, hy - 1, 10.5, Math.PI, 0));
          ctx.fillStyle = L.body2; ctx.fillRect(hx - 11, hy - 3, 22, 3); ctx.fillRect(hx + 5, hy - 3, 3, 7);
          this.fs(ctx, A, OUT, () => { ctx.moveTo(hx - 3, hy - 11); ctx.lineTo(hx + 2, hy - 11); ctx.lineTo(hx - 5, hy - 22); ctx.lineTo(hx - 11, hy - 17); ctx.closePath(); });
          break;
        case "horns":
          this.fs(ctx, H, OUT, () => ctx.arc(hx, hy - 1, 10.5, Math.PI, 0));
          ctx.fillStyle = L.body2; ctx.fillRect(hx - 11, hy - 3, 22, 3);
          this.fs(ctx, "#f3e7c9", OUT, () => { ctx.moveTo(hx - 8, hy - 8); ctx.lineTo(hx - 18, hy - 19); ctx.lineTo(hx - 4, hy - 11); ctx.closePath(); });
          this.fs(ctx, "#f3e7c9", OUT, () => { ctx.moveTo(hx + 8, hy - 8); ctx.lineTo(hx + 18, hy - 19); ctx.lineTo(hx + 4, hy - 11); ctx.closePath(); });
          break;
        case "wizard":
          this.fs(ctx, H, OUT, () => { ctx.moveTo(hx - 9, hy - 6); ctx.lineTo(hx + 11, hy - 6); ctx.lineTo(hx + 5, hy - 28); ctx.closePath(); });
          this.fs(ctx, H, OUT, () => ctx.ellipse(hx + 1, hy - 6, 15, 3.6, 0, 0, TAU));
          this.circ(ctx, hx + 3, hy - 13, 2, A, null);
          break;
        case "crown": this.heroCrown(ctx, hx, hy - 8, OUT, "#e63946"); break;
        case "tophat":
          this.fs(ctx, "#1a1b2a", OUT, () => ctx.rect(hx - 7, hy - 24, 15, 19));
          this.fs(ctx, "#1a1b2a", OUT, () => ctx.ellipse(hx + 1, hy - 5, 14, 3.5, 0, 0, TAU));
          ctx.fillStyle = A; ctx.fillRect(hx - 7, hy - 11, 15, 3.5);
          break;
        case "goggles":
          ctx.fillStyle = "#3e2723"; ctx.fillRect(hx - 10, hy - 7, 21, 3);
          this.circ(ctx, hx + 1, hy - 6, 3.6, A, "#3e2723"); this.circ(ctx, hx + 8, hy - 6, 3.6, A, "#3e2723");
          ctx.fillStyle = "rgba(255,255,255,0.6)"; ctx.beginPath(); ctx.arc(hx + 2, hy - 7.2, 1.1, 0, TAU); ctx.arc(hx + 9, hy - 7.2, 1.1, 0, TAU); ctx.fill();
          break;
        case "halo":
          ctx.save(); ctx.shadowColor = "#fff1b8"; ctx.shadowBlur = 12; ctx.strokeStyle = "#ffe9a8"; ctx.lineWidth = 3;
          ctx.beginPath(); ctx.ellipse(hx, hy - 15 + Math.sin(t * 2) * 1, 9, 3, 0, 0, TAU); ctx.stroke(); ctx.restore();
          break;
        case "antenna":
          ctx.strokeStyle = L.body2; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(hx, hy - 9); ctx.lineTo(hx, hy - 22); ctx.stroke();
          ctx.save(); ctx.shadowColor = A; ctx.shadowBlur = 10; this.circ(ctx, hx, hy - 24, 3 + Math.sin(t * 6) * 0.6, A, null); ctx.restore();
          break;
      }
    },
    heroCrown(ctx, x, y, OUT, gem) {
      this.fs(ctx, "#ffc93c", OUT, () => { ctx.moveTo(x - 9, y); ctx.lineTo(x - 9, y - 9); ctx.lineTo(x - 4.5, y - 4); ctx.lineTo(x, y - 11); ctx.lineTo(x + 4.5, y - 4); ctx.lineTo(x + 9, y - 9); ctx.lineTo(x + 9, y); ctx.closePath(); });
      this.circ(ctx, x, y - 3, 1.6, gem || "#e63946", null);
    },

    // Realistic sword swing over the life of an attack (u: 0 just fired → 1 finished):
    //   anticipation  (u 0.00–0.22) blade winds back over the shoulder, hand rises        — ease-out, slow
    //   strike        (u 0.22–0.45) whip forward and down through a ~170° arc, hand drives  — ease-in, fast (the "snap")
    //   follow-through(u 0.45–1.00) settle back to guard                                  — smooth-step
    // `alt` = second cut of the combo: lower, flatter sweep. Returns blade rotation, hand offset and strike intensity.
    swordSwing(u, alt) {
      const eo = (x) => 1 - (1 - x) * (1 - x), ei = (x) => x * x * x, ss = (x) => x * x * (3 - 2 * x);
      let rot, dx, dy, strike = 0;
      if (u < 0.22) { const k = eo(u / 0.22); rot = -0.95 * k; dx = -2 * k; dy = -4 * k; }
      else if (u < 0.45) { const k = ei((u - 0.22) / 0.23); rot = -0.95 + 2.5 * k; dx = -2 + 7 * k; dy = -4 + 6 * k; strike = Math.sin(k * Math.PI); }
      else { const k = ss((u - 0.45) / 0.55); rot = 1.55 * (1 - k); dx = 5 * (1 - k); dy = 2 * (1 - k); strike = 0.3 * (1 - k); } // ends forward-down, then settles to guard
      if (alt) { rot *= 0.8; dy += 4 * Math.max(0.15, strike); dx *= 0.8; } // flatter, hip-level cut
      return { rot, dx, dy, strike };
    },
    isBlade(L) { return L.item === "sword" || L.item === "scythe" || L.item === "wrench"; },
    // Tapered blade trail (thin at the ends, thick mid-sweep, bright leading edge). Used for every blade-style slash.
    bladeTrail(ctx, x, y, angle, R, span, a, color, accent, thick) {
      ctx.save(); ctx.translate(x, y); ctx.rotate(angle); ctx.globalAlpha *= a;
      const N = 14; ctx.fillStyle = color; ctx.shadowColor = accent || color; ctx.shadowBlur = 14; ctx.beginPath();
      for (let i = 0; i <= N; i++) { const q = -span + (2 * span * i) / N, w = thick * Math.sin((i / N) * Math.PI) * (0.35 + 0.65 * a); const px = Math.cos(q) * (R + w), py = Math.sin(q) * (R + w); if (i) ctx.lineTo(px, py); else ctx.moveTo(px, py); }
      for (let i = N; i >= 0; i--) { const q = -span + (2 * span * i) / N, w = thick * Math.sin((i / N) * Math.PI) * (0.35 + 0.65 * a); ctx.lineTo(Math.cos(q) * (R - w * 0.4), Math.sin(q) * (R - w * 0.4)); }
      ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0;
      ctx.strokeStyle = accent || "#ffffff"; ctx.lineWidth = 2; ctx.lineCap = "round"; ctx.beginPath(); ctx.arc(0, 0, R + thick * 0.85, span * 0.25, span); ctx.stroke();
      ctx.restore();
    },
    heroItem(ctx, L, t, o, OUT) {
      const A = L.accent, sway = Math.sin(t * 3) * 0.06 + (o.moving ? Math.sin(o.walk) * 0.08 : 0);
      const s = this.atkS(o), sw = this.isBlade(L) ? this.swordSwing(1 - (o.attack || 0), o.alt) : null;
      // Attack motion per held item: blades use the full swordSwing curve; casters raise, throwers toss, shield bashes.
      let dx = 0, dy = 0, rot = sway;
      switch (L.item) {
        case "sword": case "scythe": case "wrench": rot += sw.rot; dx += sw.dx; dy += sw.dy; break;
        case "staff": case "book": rot += -0.35 * s; dy = -4 * s; break;
        case "bow": rot += 0.18 * s; dx = 3 * s; break;
        case "bomb": case "dice": rot += 2.2 * s; dy = -7 * s; dx = 3 * s; break;
        case "shield": dx = 5 * s; break;
      }
      const staff = L.item === "staff";
      ctx.save(); ctx.translate((staff ? 15 : 11) + dx, -16 + dy); ctx.rotate(rot + (staff ? 0.16 : 0)); // staff leans outward: bowl clear of the hat
      if (sw && sw.strike > 0.12 && L.item === "sword") {
        // motion blur: ghost blades at the angles the blade just passed (behind the swing direction)
        for (let i = 1; i <= 3; i++) { ctx.save(); ctx.rotate(-i * 0.42 * Math.min(1, sw.strike * 1.6)); ctx.globalAlpha *= [0.28, 0.17, 0.09][i - 1] * Math.min(1, sw.strike * 1.4);
          ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 4.5 - i * 0.6; ctx.beginPath(); ctx.moveTo(2, -4); ctx.lineTo(13, -22); ctx.stroke(); ctx.restore(); }
      }
      switch (L.item) {
        case "sword":
          ctx.strokeStyle = OUT; ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(1, -2); ctx.lineTo(13, -22); ctx.stroke();
          ctx.strokeStyle = "#e8ecff"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(1, -2); ctx.lineTo(13, -22); ctx.stroke();
          ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-2, -6); ctx.lineTo(5, 1); ctx.stroke();
          break;
        case "bow":
          ctx.strokeStyle = OUT; ctx.lineWidth = 5; ctx.beginPath(); ctx.arc(2, 0, 13, -Math.PI / 2.1, Math.PI / 2.1); ctx.stroke();
          ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(2, 0, 13, -Math.PI / 2.1, Math.PI / 2.1); ctx.stroke();
          ctx.strokeStyle = "#e8ecff"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(5, -12.5); ctx.lineTo(5, 12.5); ctx.stroke();
          break;
        case "staff":
          // taller shaft so the bowl clears the wizard hat; the hero's bolt spawns from the bowl (see OMR.ATTACK_ORIGIN.staff)
          ctx.strokeStyle = OUT; ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(2, 16); ctx.lineTo(2, -30); ctx.stroke();
          ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(2, 16); ctx.lineTo(2, -30); ctx.stroke();
          // bowl: a golden cup holding the orb
          this.fs(ctx, "#d9a441", OUT, () => { ctx.moveTo(-6, -34); ctx.lineTo(10, -34); ctx.quadraticCurveTo(9, -26, 2, -25); ctx.quadraticCurveTo(-5, -26, -6, -34); ctx.closePath(); });
          ctx.strokeStyle = "#d9a441"; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.moveTo(-6, -34); ctx.lineTo(-9, -36); ctx.moveTo(10, -34); ctx.lineTo(13, -36); ctx.stroke();
          ctx.save(); ctx.shadowColor = A; ctx.shadowBlur = 14 + 18 * s; this.circ(ctx, 2, -39, 4.5 + 2.5 * s, A, OUT); ctx.restore();
          ctx.fillStyle = "rgba(255,255,255,0.8)"; ctx.beginPath(); ctx.arc(1, -40.5, 1.6, 0, TAU); ctx.fill();
          break;
        case "shield":
          this.fs(ctx, "#a1887f", OUT, () => this.rrect(ctx, 0, -9, 13, 24, 4));
          this.circ(ctx, 6.5, 3, 3, A, null);
          break;
        case "bomb":
          this.circ(ctx, 3, 2, 6.5, "#2b2b33", OUT);
          ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(6, -4); ctx.lineTo(9, -9); ctx.stroke();
          this.circ(ctx, 9.5, -10, 2 + Math.sin(t * 20) * 0.6, "#ffc93c", null);
          break;
        case "scythe":
          ctx.strokeStyle = OUT; ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(2, 16); ctx.lineTo(2, -30); ctx.stroke();
          ctx.strokeStyle = "#3a2a1a"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(2, 16); ctx.lineTo(2, -30); ctx.stroke();
          ctx.save(); ctx.shadowColor = A; ctx.shadowBlur = 8; ctx.strokeStyle = "#c9d3e6"; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(2, -30); ctx.quadraticCurveTo(22, -34, 18, -18); ctx.stroke(); ctx.restore();
          break;
        case "book":
          this.fs(ctx, L.body2, OUT, () => this.rrect(ctx, -1, -7, 13, 15, 2));
          ctx.fillStyle = A; ctx.fillRect(1, -5, 9, 11);
          ctx.save(); ctx.shadowColor = "#fff"; ctx.shadowBlur = 6; ctx.fillStyle = "#fff"; ctx.fillRect(3, -3, 5, 7); ctx.restore();
          break;
        case "dice":
          this.fs(ctx, "#f2f4ff", OUT, () => this.rrect(ctx, -1, -8, 8, 8, 2)); this.fs(ctx, "#f2f4ff", OUT, () => this.rrect(ctx, 4, -1, 8, 8, 2));
          ctx.fillStyle = "#1a1b2a"; ctx.beginPath(); ctx.arc(3, -4, 1.1, 0, TAU); ctx.arc(8, 3, 1.1, 0, TAU); ctx.arc(5.5, 0.5, 1.1, 0, TAU); ctx.arc(10.5, 5.5, 1.1, 0, TAU); ctx.fill();
          break;
        case "wrench":
          ctx.strokeStyle = OUT; ctx.lineWidth = 5.5; ctx.beginPath(); ctx.moveTo(0, 4); ctx.lineTo(10, -12); ctx.stroke();
          ctx.strokeStyle = "#9aa3b5"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(0, 4); ctx.lineTo(10, -12); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(7, -16); ctx.lineTo(11, -11); ctx.lineTo(15, -15); ctx.stroke();
          break;
      }
      ctx.restore();
      if (s > 0.08 && (L.item === "sword" || L.item === "scythe" || L.item === "wrench")) {
        // quick white slash arc in front of the hero, follows the swing and fades
        ctx.save(); ctx.globalAlpha *= 0.75 * s; ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 3; ctx.lineCap = "round";
        ctx.beginPath(); ctx.arc(4, -16, 25, -1.3 + (1 - s) * 0.5, 0.4 + (1 - s) * 0.2); ctx.stroke(); ctx.restore();
      }
      if (s > 0.45 && (L.item === "staff" || L.item === "book" || L.item === "bow")) {
        // cast flash: at the staff bowl for casters, at the bow hand for archers
        const fx = L.item === "staff" ? 13 : 14, fy = L.item === "staff" ? -55 : -31;
        ctx.save(); ctx.globalAlpha *= Math.min(1, (s - 0.45) * 1.8); ctx.shadowColor = A; ctx.shadowBlur = 16; this.circ(ctx, fx, fy, (L.item === "staff" ? 5 : 3) + 3 * s, A, null); ctx.restore();
      }
    },

    heroCape(ctx, color, t, o) {
      const sway = Math.sin(t * 4) * 2.5 + (o.moving ? -7 : 0);
      this.fs(ctx, color, "rgba(8,10,20,0.6)", () => { ctx.moveTo(-6, -27); ctx.lineTo(6, -27); ctx.lineTo(2 + sway * 0.4, -4); ctx.quadraticCurveTo(-6 + sway, 2, -12 + sway, -6); ctx.closePath(); });
    },
    heroWings(ctx, color, t) {
      const flap = Math.sin(t * 7) * 0.22;
      for (const s of [-1, 1]) {
        ctx.save(); ctx.translate(s * 5, -30); ctx.rotate(s * (-0.55 + flap)); ctx.scale(s, 1);
        ctx.fillStyle = color; ctx.strokeStyle = "rgba(8,10,20,0.45)"; ctx.lineWidth = 1.5;
        for (let i = 0; i < 3; i++) { ctx.beginPath(); ctx.ellipse(9 + i * 4, -3 - i * 6, 11 - i * 1.5, 4.6 - i * 0.9, -0.55 - i * 0.3, 0, TAU); ctx.fill(); ctx.stroke(); }
        ctx.restore();
      }
    },
    heroSlime(ctx, L, t, o, OUT) {
      const sq = (1 + Math.sin((o.moving ? o.walk : t * 2) * 8) * 0.06) * (1 - 0.12 * this.atkS(o));
      const g = ctx.createRadialGradient(-5, -22, 2, 0, -14, 22); g.addColorStop(0, L.skin); g.addColorStop(1, L.body);
      this.fs(ctx, g, OUT, () => ctx.ellipse(0, -14, 19, 16 * sq, 0, 0, TAU));
      this.fs(ctx, this.hexA(L.body2, 0.5), null, () => ctx.ellipse(0, -6, 14, 5.5, 0, 0, TAU));
      this.fs(ctx, "rgba(255,255,255,0.3)", null, () => ctx.ellipse(-7, -24, 5, 2.6, -0.5, 0, TAU));
      this.circ(ctx, -5, -16, 4.5, "#fff", OUT); this.circ(ctx, 7, -16, 4.5, "#fff", OUT);
      ctx.save(); ctx.shadowColor = L.eyesColor || "#ff2d2d"; ctx.shadowBlur = 8; this.circ(ctx, -4, -15.5, 2, L.eyesColor || "#ff2d2d", null); this.circ(ctx, 8, -15.5, 2, L.eyesColor || "#ff2d2d", null); ctx.restore();
      ctx.strokeStyle = "#103010"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(1, -8, 4, 0.2, Math.PI - 0.2); ctx.stroke();
      if (L.hat === "crown") this.heroCrown(ctx, 0, -30, OUT, L.accent);
    },

    // ------------------------------------------------------------ player (in-run)
    drawPlayer(ctx, G) {
      const p = G.player, L = G.look || OMR.CHARACTERS.rookie.look, t = this.t;
      ctx.save(); ctx.translate(p.x, p.y);
      ctx.fillStyle = "rgba(0,0,0,0.4)"; ctx.beginPath(); ctx.ellipse(0, 14, 14, 5, 0, 0, TAU); ctx.fill();
      if (L.aura) {
        const r = 36 + Math.sin(t * 3) * 3, g = ctx.createRadialGradient(0, -16, 4, 0, -16, r);
        g.addColorStop(0, this.hexA(L.aura, 0.35)); g.addColorStop(1, this.hexA(L.aura, 0));
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, -16, r, 0, TAU); ctx.fill();
        ctx.strokeStyle = this.hexA(L.aura, 0.4); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.ellipse(0, 14, 19, 6.5, 0, 0, TAU); ctx.stroke();
      }
      if (p.invuln > 0 && Math.floor(t * 18) % 2 === 0) ctx.globalAlpha = 0.45;
      this.drawHero(ctx, L, t, { face: p.face, moving: p.moving, walk: p.walk, seed: 1, attack: G.attackT || 0, aim: G.attackAim || 0, alt: G.attackFlip ? 1 : 0 });
      // casters: the staff bowl glows brighter as the main weapon's cooldown nears zero (anticipation), then flashes on fire
      if (L.item === "staff" && G.attackSkin && G.attackSkin.origin === "staff") {
        const w = G.weapons.find((q) => q.id === G.startWeaponId || q.id === G.startWeaponEvo), st = w && w.stats;
        const charge = st && st.cd > 0 ? 1 - Math.min(1, Math.max(0, w.cd / st.cd)) : 0, fl = (G.attackT || 0);
        const B = OMR.STAFF_BOWL, r = 3 + 3 * charge + 7 * Math.max(0, fl - 0.6) * 2.5, al = 0.2 + 0.4 * charge + 0.5 * Math.max(0, fl - 0.6) * 2.5;
        ctx.save(); ctx.globalAlpha *= Math.min(1, al); ctx.shadowColor = L.accent; ctx.shadowBlur = 8 + 12 * charge; ctx.fillStyle = L.accent;
        ctx.beginPath(); ctx.arc(B.x * (p.face || 1), B.y, r, 0, TAU); ctx.fill(); ctx.restore();
      }
      if (p.hurtT > 0) { ctx.globalAlpha = Math.min(1, p.hurtT * 4); ctx.fillStyle = "#ff3030"; ctx.beginPath(); ctx.arc(0, -20, 21, 0, TAU); ctx.fill(); }
      ctx.restore();
    },

    // Portrait for DOM cards: draws the hero into a square canvas (CSS-sized), idle animation.
    drawPortrait(canvas, L, t) {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const w = canvas.clientWidth || parseInt(canvas.getAttribute("width"), 10) || 72;
      const px = Math.floor(w * dpr);
      if (canvas.width !== px) { canvas.width = px; canvas.height = px; }
      const ctx = canvas.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, w);
      const k = w / 74;
      ctx.save(); ctx.translate(w / 2, w * 0.9); ctx.scale(k, k);
      ctx.fillStyle = "rgba(0,0,0,0.35)"; ctx.beginPath(); ctx.ellipse(0, 2, 17, 5.5, 0, 0, TAU); ctx.fill();
      if (L.aura) { const r = 34 + Math.sin(t * 3) * 2, g = ctx.createRadialGradient(0, -18, 4, 0, -18, r); g.addColorStop(0, this.hexA(L.aura, 0.4)); g.addColorStop(1, this.hexA(L.aura, 0)); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, -18, r, 0, TAU); ctx.fill(); }
      this.drawHero(ctx, L, t, { face: 1, moving: false, walk: 0, seed: 0.3 });
      ctx.restore();
    },
    rrect(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r); ctx.lineTo(x + w, y + h - r); ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h); ctx.lineTo(x + r, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - r); ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y); ctx.closePath(); },

    // ------------------------------------------------------------ weapons
    drawWeapons(ctx, G, L, T, Rr, B) {
      const p = G.player, t = this.t;
      for (const w of G.weapons) {
        const st = w.stats; if (!st) continue;
        if (st.kind === "aura") {
          const pulse = 1 + Math.sin(t * 5) * 0.03, r = st.area * pulse;
          const heroSkin = (w.id === G.startWeaponId || (G.startWeaponEvo && w.id === G.startWeaponEvo)) && G.attackSkin ? G.attackSkin.skin : null;
          const WP = this.weaponPal(G, w), ac = WP.c1; // picked-up auras glow in the hero's colour
          const g = ctx.createRadialGradient(p.x, p.y, r * 0.2, p.x, p.y, r);
          g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(0.7, this.hexA(ac, 0.18)); g.addColorStop(1, this.hexA(ac, 0.45));
          ctx.fillStyle = g; ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, TAU); ctx.fill();
          ctx.strokeStyle = this.hexA(ac, 0.6); ctx.lineWidth = 2; ctx.stroke();
          if (!WP.main) { for (let i = 0; i < 7; i++) { const a = t * 0.9 + (i * TAU) / 7; this.motifDeco(ctx, WP.motif, p.x + Math.cos(a) * r, p.y + Math.sin(a) * r, 2.2, WP.c2, t, a + Math.PI / 2); } } // the hero's ornament rides the ring
          if (heroSkin === "stoneAura") {
            // warden: rune stones orbiting the ring, each flaring when it passes the front
            ctx.fillStyle = "#6b7a5a"; ctx.strokeStyle = "#e8c170"; ctx.lineWidth = 1.5;
            for (let i = 0; i < 8; i++) { const a = t * 0.8 + (i * TAU) / 8, sx = p.x + Math.cos(a) * r, sy = p.y + Math.sin(a) * r * 0.92, fl = 0.5 + 0.5 * Math.sin(t * 6 + i);
              ctx.save(); ctx.translate(sx, sy); ctx.rotate(a); ctx.beginPath(); ctx.moveTo(-5, 4); ctx.lineTo(-3, -5); ctx.lineTo(3, -6); ctx.lineTo(5, 4); ctx.closePath(); ctx.fill(); ctx.globalAlpha *= 0.4 + 0.6 * fl; ctx.stroke(); ctx.restore(); }
            ctx.fillStyle = this.hexA("#e8c170", 0.55); for (let i = 0; i < 6; i++) { const a = t * 1.2 + i * 1.1, rr = r * (0.3 + ((t * 0.25 + i * 0.17) % 0.65)); ctx.beginPath(); ctx.arc(p.x + Math.cos(a) * rr, p.y + Math.sin(a) * rr - 6, 2, 0, TAU); ctx.fill(); }
          } else if (heroSkin === "gooAura") {
            // slime king: wobbling goo edge + rising bubbles that pop
            ctx.strokeStyle = this.hexA("#c8ff6a", 0.7); ctx.lineWidth = 5; ctx.beginPath();
            for (let i = 0; i <= 48; i++) { const a = (i / 48) * TAU, rr = r + Math.sin(a * 6 + t * 4) * 3; const x = p.x + Math.cos(a) * rr, y = p.y + Math.sin(a) * rr; i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }
            ctx.closePath(); ctx.stroke();
            ctx.fillStyle = this.hexA("#c8ff6a", 0.75);
            for (let i = 0; i < 9; i++) { const ph = (t * 0.6 + i * 0.37) % 1, a = i * 2.4 + Math.sin(t + i) * 0.4, rr = r * (0.15 + 0.75 * ((i * 0.61) % 1)); const br = 2 + 3 * Math.sin(ph * Math.PI); ctx.globalAlpha *= Math.sin(ph * Math.PI); ctx.beginPath(); ctx.arc(p.x + Math.cos(a) * rr, p.y + Math.sin(a) * rr - ph * 18, br, 0, TAU); ctx.fill(); ctx.globalAlpha = 1; }
          }
          if (st.slow) { ctx.fillStyle = this.hexA(st.color, 0.5); for (let i = 0; i < 5; i++) { const a = t * 1.5 + i * 1.3; const rr = r * (0.4 + ((t * 0.3 + i * 0.2) % 0.6)); ctx.beginPath(); ctx.arc(p.x + Math.cos(a) * rr, p.y + Math.sin(a) * rr, 3, 0, TAU); ctx.fill(); } }
        } else if (st.kind === "orbit") {
          const pos = G.orbPositions(w), WPO = this.weaponPal(G, w), oc = WPO.c1;
          const orbSkin = WPO.main && G.attackSkin ? G.attackSkin.skin : null;
          for (let i = 0; i < pos.length; i++) {
            const o = pos[i], a = w.angle + (i / pos.length) * TAU;
            if (!WPO.main) { // picked-up orbit: hero-palette orb in the hero's own shape language
              ctx.save(); ctx.strokeStyle = this.hexA(oc, 0.35); ctx.lineWidth = st.area * 1.2; ctx.lineCap = "round";
              ctx.beginPath(); ctx.moveTo(p.x + Math.cos(a - 0.35) * st.orbitR, p.y + Math.sin(a - 0.35) * st.orbitR); ctx.lineTo(o.x, o.y); ctx.stroke();
              ctx.translate(o.x, o.y); ctx.shadowColor = oc; ctx.shadowBlur = 14; ctx.fillStyle = oc;
              if (WPO.style === "blade") { ctx.rotate(a + Math.PI / 2); ctx.beginPath(); ctx.moveTo(0, -st.area * 1.6); ctx.quadraticCurveTo(st.area * 0.9, 0, 0, st.area * 1.4); ctx.quadraticCurveTo(-st.area * 0.6, 0, 0, -st.area * 1.6); ctx.fill(); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.ellipse(0, -st.area * 0.2, st.area * 0.25, st.area * 0.9, 0, 0, TAU); ctx.fill(); }
              else if (WPO.style === "bow") { ctx.rotate(a); ctx.beginPath(); ctx.moveTo(st.area * 1.6, 0); ctx.lineTo(-st.area * 0.4, st.area * 0.7); ctx.lineTo(-st.area * 1.2, 0); ctx.lineTo(-st.area * 0.4, -st.area * 0.7); ctx.closePath(); ctx.fill(); ctx.strokeStyle = WPO.c2; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(-st.area * 1.2, 0); ctx.lineTo(-st.area * 2.4, 0); ctx.stroke(); }
              else if (WPO.style === "body") { ctx.beginPath(); ctx.arc(0, 0, st.area, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.arc(st.area * 0.7, st.area * 0.8, st.area * 0.45, 0, TAU); ctx.fill(); ctx.fillStyle = WPO.c2; ctx.beginPath(); ctx.arc(-st.area * 0.3, -st.area * 0.3, st.area * 0.35, 0, TAU); ctx.fill(); }
              else { ctx.beginPath(); ctx.arc(0, 0, st.area, 0, TAU); ctx.fill(); ctx.fillStyle = "rgba(255,255,255,0.75)"; ctx.beginPath(); ctx.arc(-st.area * 0.3, -st.area * 0.3, st.area * 0.35, 0, TAU); ctx.fill(); }
              ctx.shadowBlur = 0; if (WPO.style === "staff" || WPO.motif !== "sparkle") this.motifDeco(ctx, WPO.motif, 0, 0, st.area * 0.55, WPO.style === "staff" ? WPO.c2 : "#ffffff", t, t * 4 + i);
              ctx.restore(); continue;
            }
            if (orbSkin === "stormOrb") {
              // tempest: each orb is a tiny storm ball with a jagged arc to its neighbour
              ctx.save(); ctx.strokeStyle = this.hexA(st.color, 0.35); ctx.lineWidth = st.area * 1.2; ctx.lineCap = "round";
              ctx.beginPath(); ctx.moveTo(p.x + Math.cos(a - 0.35) * st.orbitR, p.y + Math.sin(a - 0.35) * st.orbitR); ctx.lineTo(o.x, o.y); ctx.stroke();
              const n = pos[(i + 1) % pos.length];
              if (pos.length > 1 && Math.sin(t * 18 + i * 3) > 0.2) { ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1.5; ctx.shadowColor = st.color; ctx.shadowBlur = 10; ctx.beginPath(); ctx.moveTo(o.x, o.y); const mx = (o.x + n.x) / 2 + Math.sin(t * 40 + i) * 6, my = (o.y + n.y) / 2 + Math.cos(t * 37 + i) * 6; ctx.lineTo(mx, my); ctx.lineTo(n.x, n.y); ctx.stroke(); ctx.shadowBlur = 0; }
              ctx.shadowColor = st.color; ctx.shadowBlur = 16; ctx.fillStyle = st.color; ctx.beginPath(); ctx.arc(o.x, o.y, st.area, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
              ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(o.x - st.area * 0.3, o.y - st.area * 0.3, st.area * 0.35, 0, TAU); ctx.fill();
              ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(o.x, o.y, st.area + 4 + Math.sin(t * 12 + i) * 2, 0, TAU); ctx.stroke();
              ctx.restore(); continue;
            }
            ctx.strokeStyle = this.hexA(st.color, 0.35); ctx.lineWidth = st.area * 1.2; ctx.lineCap = "round";
            ctx.beginPath(); ctx.moveTo(p.x + Math.cos(a - 0.35) * st.orbitR, p.y + Math.sin(a - 0.35) * st.orbitR); ctx.lineTo(o.x, o.y); ctx.stroke();
            ctx.shadowColor = st.color; ctx.shadowBlur = 16; ctx.fillStyle = st.color; ctx.beginPath(); ctx.arc(o.x, o.y, st.area, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
            ctx.fillStyle = "rgba(255,255,255,0.7)"; ctx.beginPath(); ctx.arc(o.x - st.area * 0.3, o.y - st.area * 0.3, st.area * 0.35, 0, TAU); ctx.fill();
            if (st.pull) { ctx.strokeStyle = this.hexA(st.color, 0.5); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(o.x, o.y, st.area + 8 + Math.sin(t * 6 + i) * 4, 0, TAU); ctx.stroke(); }
          }
        }
      }
      for (const pr of G.projs) {
        if (pr.x < L || pr.x > Rr || pr.y < T || pr.y > B) continue;
        if (pr.skin && (this.drawSkinnedProj(ctx, pr, t) || this.drawGenericProj(ctx, pr, t))) continue;
        switch (pr.type) {
          case "slash": {
            const a = Math.min(1, pr.life / 0.12);
            this.bladeTrail(ctx, pr.x, pr.y - 24, pr.angle, pr.area * 0.72, 1.05, a, pr.color, "#ffffff", 13); // blade sweeps at chest height, hit circle stays on the ground
            break;
          }
          case "bolt": {
            const sp = Math.hypot(pr.vx, pr.vy) || 1;
            ctx.strokeStyle = this.hexA(pr.color, 0.5); ctx.lineWidth = pr.area * 1.2; ctx.lineCap = "round";
            ctx.beginPath(); ctx.moveTo(pr.x - (pr.vx / sp) * 22, pr.y - (pr.vy / sp) * 22); ctx.lineTo(pr.x, pr.y); ctx.stroke();
            ctx.shadowColor = pr.color; ctx.shadowBlur = 14; ctx.fillStyle = pr.color; ctx.beginPath(); ctx.arc(pr.x, pr.y, pr.area, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
            ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(pr.x, pr.y, pr.area * 0.45, 0, TAU); ctx.fill(); break;
          }
          case "arrow": {
            const sp = Math.hypot(pr.vx, pr.vy) || 1, ux = pr.vx / sp, uy = pr.vy / sp;
            ctx.strokeStyle = pr.color; ctx.lineWidth = 3; ctx.lineCap = "round";
            ctx.beginPath(); ctx.moveTo(pr.x - ux * 20, pr.y - uy * 20); ctx.lineTo(pr.x, pr.y); ctx.stroke();
            ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.moveTo(pr.x + ux * 6, pr.y + uy * 6); ctx.lineTo(pr.x - uy * 4, pr.y + ux * 4); ctx.lineTo(pr.x + uy * 4, pr.y - ux * 4); ctx.closePath(); ctx.fill(); break;
          }
          case "knife": {
            const sp = Math.hypot(pr.vx, pr.vy) || 1, ux = pr.vx / sp, uy = pr.vy / sp;
            ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 3; ctx.lineCap = "round"; ctx.shadowColor = "#ffffff"; ctx.shadowBlur = 6;
            ctx.beginPath(); ctx.moveTo(pr.x - ux * 14, pr.y - uy * 14); ctx.lineTo(pr.x, pr.y); ctx.stroke(); ctx.shadowBlur = 0; break;
          }
          case "bomb": {
            const h = Math.sin(Math.min(1, (4 - pr.life) / 4) * Math.PI) * 24;
            ctx.fillStyle = "rgba(0,0,0,0.3)"; ctx.beginPath(); ctx.ellipse(pr.x, pr.y + 8, 8, 3, 0, 0, TAU); ctx.fill();
            ctx.fillStyle = "#2b2b33"; ctx.beginPath(); ctx.arc(pr.x, pr.y - h, 9, 0, TAU); ctx.fill();
            ctx.fillStyle = "#ffc93c"; ctx.beginPath(); ctx.arc(pr.x + 5, pr.y - h - 8, 2.5 + Math.sin(t * 30) * 1, 0, TAU); ctx.fill(); break;
          }
        }
      }
    },

    // ------------------------------------------------------------ hero fighting styles (every picked-up weapon)
    rrect(ctx, x, y, w, h, r) { // roundRect without ctx.roundRect (Safari < 16)
      ctx.beginPath(); ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r); ctx.lineTo(x + w, y + h - r);
      ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h); ctx.lineTo(x + r, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - r); ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y); ctx.closePath();
    },
    // small per-hero ornament: halo, rays, star, arc, flame, leaf, die, gear, drop, wisp, sparkle
    motifDeco(ctx, m, x, y, r, color, t, rot) {
      ctx.save(); ctx.translate(x, y); ctx.rotate(rot || 0); ctx.fillStyle = color; ctx.strokeStyle = color; ctx.lineWidth = Math.max(1, r * 0.3); ctx.lineCap = "round";
      switch (m) {
        case "halo": ctx.beginPath(); ctx.ellipse(0, 0, r * 2.2, r * 0.8, 0, 0, TAU); ctx.stroke(); break;
        case "rays": for (let i = 0; i < 6; i++) { const q = (i * TAU) / 6; ctx.beginPath(); ctx.moveTo(Math.cos(q) * r, Math.sin(q) * r); ctx.lineTo(Math.cos(q) * r * 2.2, Math.sin(q) * r * 2.2); ctx.stroke(); } break;
        case "star": ctx.beginPath(); for (let i = 0; i < 8; i++) { const q = (i * Math.PI) / 4, rr = i % 2 ? r * 0.45 : r * 1.8; ctx.lineTo(Math.cos(q) * rr, Math.sin(q) * rr); } ctx.closePath(); ctx.fill(); break;
        case "arc": ctx.lineWidth = Math.max(1, r * 0.35); ctx.beginPath(); ctx.moveTo(-r * 1.5, -r); ctx.lineTo(r * 0.2, -r * 0.2); ctx.lineTo(-r * 0.4, r * 0.3); ctx.lineTo(r * 1.5, r); ctx.stroke(); break;
        case "flame": ctx.beginPath(); ctx.moveTo(0, -r * 1.8); ctx.quadraticCurveTo(r * 1.3, -r * 0.2, 0, r * 1.2); ctx.quadraticCurveTo(-r * 1.3, -r * 0.2, 0, -r * 1.8); ctx.fill(); break;
        case "leaf": ctx.beginPath(); ctx.ellipse(0, 0, r * 1.5, r * 0.7, 0.6, 0, TAU); ctx.fill(); break;
        case "die": this.rrect(ctx, -r, -r, r * 2, r * 2, r * 0.3); ctx.fill(); break;
        case "gear": ctx.beginPath(); for (let i = 0; i < 12; i++) { const q = (i * TAU) / 12, rr = i % 2 ? r * 0.8 : r * 1.3; ctx.lineTo(Math.cos(q) * rr, Math.sin(q) * rr); } ctx.closePath(); ctx.fill(); break;
        case "drop": ctx.beginPath(); ctx.moveTo(0, -r * 1.6); ctx.quadraticCurveTo(r * 1.3, r * 0.4, 0, r); ctx.quadraticCurveTo(-r * 1.3, r * 0.4, 0, -r * 1.6); ctx.fill(); break;
        case "wisp": ctx.beginPath(); ctx.arc(-r * 0.6, 0, r * 0.8, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.arc(r * 0.7, -r * 0.3, r * 0.5, 0, TAU); ctx.fill(); break;
        default: ctx.beginPath(); for (let i = 0; i < 4; i++) { const q = (i * Math.PI) / 2; ctx.lineTo(Math.cos(q) * r * 1.6, Math.sin(q) * r * 1.6); ctx.lineTo(Math.cos(q + Math.PI / 4) * r * 0.4, Math.sin(q + Math.PI / 4) * r * 0.4); } ctx.closePath(); ctx.fill();
      }
      ctx.restore();
    },
    // Style-shaped projectile for any weapon the hero picked up (skin "g_<kind>"). Returns true when drawn.
    drawGenericProj(ctx, pr, t) {
      const sp = Math.hypot(pr.vx, pr.vy) || 1, ux = pr.vx / sp, uy = pr.vy / sp, ang = Math.atan2(uy, ux), A = pr.area;
      const c1 = pr.pal[0], c2 = pr.pal[1], c3 = pr.pal[2], S = pr.style, M = pr.motif, W = pr.wcol || c1;
      switch (pr.skin) {
        case "g_slash": {
          const a = Math.min(1, pr.life / 0.12), cast = S === "staff" || S === "body";
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.rotate(pr.angle); ctx.globalAlpha = a;
          if (S === "blade" || S === "bow") { this.bladeTrail(ctx, pr.x, pr.y - 24, pr.angle, A * 0.75, 1.0, a, c1, c2, S === "blade" ? 13 : 9); return true; } // reaper/tinkerer-style blades & the scout's bow sweep
          if (S === "hand" && M === "die") { // gambler: a fan of cards
            for (let i = -2; i <= 2; i++) { ctx.save(); ctx.rotate(i * 0.32); ctx.translate(A * 0.75, 0); ctx.rotate(0.4 + i * 0.1); ctx.fillStyle = "#f6f1e6"; ctx.strokeStyle = W; ctx.lineWidth = 1.5; this.rrect(ctx, -5, -7, 10, 14, 1.5); ctx.fill(); ctx.stroke(); ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, 2, 0, TAU); ctx.fill(); ctx.restore(); }
          } else {
            const wob = S === "body" ? Math.sin(t * 30) * 1.5 : 0, wide = S === "hand" && M === "leaf" ? 1.25 : 1, flick = M === "flame" ? Math.sin(t * 40) * 2 : 0, span = 0.95 + (wide - 1) * 2.4;
            ctx.strokeStyle = c1; ctx.lineWidth = (cast ? 9 : 13) * wide + wob; ctx.lineCap = "round"; ctx.shadowColor = c2; ctx.shadowBlur = cast ? 16 : 18;
            ctx.beginPath(); ctx.arc(0, 0, A * 0.78 + flick, -span, span); ctx.stroke(); ctx.shadowBlur = 0;
            ctx.strokeStyle = S === "blade" || S === "bow" ? "#ffffff" : c2; ctx.lineWidth = cast ? 2.5 : 4; ctx.beginPath(); ctx.arc(0, 0, A * 0.78, -span * 0.85, span * 0.85); ctx.stroke();
            if (M === "flame") { for (let i = -1; i <= 1; i++) { const q = i * 0.55; this.motifDeco(ctx, "flame", Math.cos(q) * A * 0.95, Math.sin(q) * A * 0.95, 2.2, c2, t, q); } }
            else if (cast || M === "halo" || M === "rays" || M === "star" || M === "arc") { for (let i = -1; i <= 1; i++) { const q = i * 0.7; this.motifDeco(ctx, M, Math.cos(q) * A * 0.95, Math.sin(q) * A * 0.95, 1.8, c2, t, t * 3 + i); } }
          }
          ctx.restore(); return true; }
        case "g_bolt": {
          ctx.save(); ctx.translate(pr.x, pr.y);
          if (S === "blade") { // sword beam
            ctx.rotate(ang); ctx.shadowColor = c2; ctx.shadowBlur = 16; ctx.fillStyle = c1;
            ctx.beginPath(); ctx.moveTo(A * 2.2, 0); ctx.quadraticCurveTo(0, A * 0.9, -A * 1.6, 0); ctx.quadraticCurveTo(0, -A * 0.9, A * 2.2, 0); ctx.fill(); ctx.shadowBlur = 0;
            ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.ellipse(A * 0.2, 0, A * 1.2, A * 0.3, 0, 0, TAU); ctx.fill();
          } else if (S === "bow") { // spirit arrow
            ctx.rotate(ang); ctx.strokeStyle = this.hexA(c1, 0.5); ctx.lineWidth = A * 0.8; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-A * 3.5, 0); ctx.lineTo(0, 0); ctx.stroke();
            ctx.shadowColor = c1; ctx.shadowBlur = 14; ctx.fillStyle = c1; ctx.beginPath(); ctx.moveTo(A * 1.6, 0); ctx.lineTo(-A * 0.6, A * 0.9); ctx.lineTo(-A * 0.2, 0); ctx.lineTo(-A * 0.6, -A * 0.9); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0;
            ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.moveTo(A * 1.1, 0); ctx.lineTo(-A * 0.1, A * 0.4); ctx.lineTo(-A * 0.1, -A * 0.4); ctx.closePath(); ctx.fill();
          } else { // orb: staff = halo-ringed magic orb · hand = fireball/throwable · body = goo orb
            ctx.strokeStyle = this.hexA(c1, 0.45); ctx.lineWidth = A * 1.1; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-ux * A * 2.6, -uy * A * 2.6); ctx.lineTo(0, 0); ctx.stroke();
            if (M === "flame") { ctx.fillStyle = c2; for (let i = 0; i < 3; i++) { const q = t * 18 + i * 2.1; this.motifDeco(ctx, "flame", -ux * A * (1.6 + i * 0.8) + Math.cos(q) * 3, -uy * A * (1.6 + i * 0.8) + Math.sin(q) * 3, 2.5 + Math.sin(q) * 0.8, c2, t, ang + Math.PI / 2); } }
            ctx.shadowColor = c1; ctx.shadowBlur = 16; ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, A, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
            ctx.fillStyle = c3; ctx.beginPath(); ctx.arc(0, 0, A * 0.45, 0, TAU); ctx.fill();
            if (S === "staff") { ctx.strokeStyle = c2; ctx.lineWidth = 1.8; ctx.beginPath(); ctx.ellipse(0, 0, A * 1.8, A * 0.65, t * 4, 0, TAU); ctx.stroke(); this.motifDeco(ctx, M, Math.cos(t * 6) * A * 2, Math.sin(t * 6) * A * 2, 1.6, c2, t, 0); }
            else if (S === "body") { ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(-A * 0.5, A * 1.3, A * 0.35, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.arc(A * 0.6, A * 1.6, A * 0.25, 0, TAU); ctx.fill(); }
            else this.motifDeco(ctx, M, A * 0.15, -A * 0.15, A * 0.35, W, t, t * 3);
          }
          ctx.restore(); return true; }
        case "g_arrow": {
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.rotate(ang);
          if (S === "staff") { // magic dart
            ctx.shadowColor = c1; ctx.shadowBlur = 12; ctx.fillStyle = c1; ctx.beginPath(); ctx.moveTo(A * 2.4, 0); ctx.lineTo(0, A * 0.8); ctx.lineTo(-A * 1.4, 0); ctx.lineTo(0, -A * 0.8); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0;
            ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.moveTo(A * 1.3, 0); ctx.lineTo(0, A * 0.3); ctx.lineTo(-A * 0.5, 0); ctx.lineTo(0, -A * 0.3); ctx.closePath(); ctx.fill();
            ctx.fillStyle = c2; for (let i = 0; i < 2; i++) this.motifDeco(ctx, M, -A * (2.5 + i * 1.5), Math.sin(t * 20 + i) * 3, 1.4, c2, t, t * 5 + i);
          } else if (S === "bow") { // arrow
            ctx.strokeStyle = "#c9a46c"; ctx.lineWidth = 2.5; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-22, 0); ctx.lineTo(0, 0); ctx.stroke();
            ctx.strokeStyle = c1; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.moveTo(-20, 0); ctx.lineTo(-15, -4); ctx.moveTo(-20, 0); ctx.lineTo(-15, 4); ctx.stroke();
            ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.moveTo(7, 0); ctx.lineTo(-3.5, -3.5); ctx.lineTo(-3.5, 3.5); ctx.closePath(); ctx.fill();
          } else if (S === "hand" && M === "die") { // flying card
            ctx.fillStyle = "#f6f1e6"; ctx.strokeStyle = W; ctx.lineWidth = 1.2; this.rrect(ctx, -7, -5, 14, 10, 1.5); ctx.fill(); ctx.stroke(); ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, 2.2, 0, TAU); ctx.fill();
          } else if (S === "hand" && M === "flame") { // fire dart
            ctx.shadowColor = c1; ctx.shadowBlur = 12; ctx.fillStyle = c1; ctx.beginPath(); ctx.moveTo(9, 0); ctx.lineTo(-6, 3.5); ctx.lineTo(-12, 0); ctx.lineTo(-6, -3.5); ctx.closePath(); ctx.fill(); ctx.fillStyle = c2; this.motifDeco(ctx, "flame", -11, 0, 2.2, c2, t, -Math.PI / 2);
          } else if (S === "body") { // goo spike
            ctx.fillStyle = c1; ctx.beginPath(); ctx.moveTo(10, 0); ctx.lineTo(-8, 5); ctx.lineTo(-4, 0); ctx.lineTo(-8, -5); ctx.closePath(); ctx.fill(); ctx.fillStyle = c2; ctx.beginPath(); ctx.arc(-9, 0, 2, 0, TAU); ctx.fill();
          } else { // thrown dagger / nail / splinter
            ctx.strokeStyle = S === "blade" ? "#e8ecff" : W; ctx.lineWidth = 3; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-12, 0); ctx.lineTo(6, 0); ctx.stroke();
            ctx.strokeStyle = c1; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.moveTo(-9, -4); ctx.lineTo(-9, 4); ctx.stroke(); ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.moveTo(11, 0); ctx.lineTo(4, -3); ctx.lineTo(4, 3); ctx.closePath(); ctx.fill();
          }
          ctx.restore(); return true; }
        case "g_knife": {
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.rotate(t * 16);
          if (S === "staff") { ctx.shadowColor = c1; ctx.shadowBlur = 10; ctx.fillStyle = c1; ctx.beginPath(); ctx.moveTo(A * 1.6, 0); ctx.lineTo(0, A * 0.7); ctx.lineTo(-A * 1.6, 0); ctx.lineTo(0, -A * 0.7); ctx.closePath(); ctx.fill(); ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(0, 0, A * 0.3, 0, TAU); ctx.fill(); }
          else if (S === "body") { ctx.fillStyle = c1; ctx.beginPath(); ctx.ellipse(0, 0, A * 1.4, A * 0.8, 0, 0, TAU); ctx.fill(); ctx.fillStyle = c2; ctx.beginPath(); ctx.arc(-A * 0.4, -A * 0.2, A * 0.3, 0, TAU); ctx.fill(); }
          else if (S === "hand" && M === "die") { ctx.fillStyle = "#f6f1e6"; ctx.strokeStyle = W; ctx.lineWidth = 1.2; this.rrect(ctx, -5, -7, 10, 14, 1.5); ctx.fill(); ctx.stroke(); ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, 2, 0, TAU); ctx.fill(); }
          else if (S === "hand" && M === "gear") { ctx.fillStyle = c1; ctx.beginPath(); for (let i = 0; i < 12; i++) { const q = (i * TAU) / 12, rr = i % 2 ? A * 0.8 : A * 1.4; ctx.lineTo(Math.cos(q) * rr, Math.sin(q) * rr); } ctx.closePath(); ctx.fill(); ctx.fillStyle = "#3a2d14"; ctx.beginPath(); ctx.arc(0, 0, A * 0.35, 0, TAU); ctx.fill(); }
          else { ctx.strokeStyle = S === "blade" || S === "bow" ? "#ffffff" : c1; ctx.lineWidth = 3; ctx.lineCap = "round"; ctx.shadowColor = c2; ctx.shadowBlur = 8; ctx.beginPath(); ctx.moveTo(-A * 1.4, 0); ctx.lineTo(A * 1.4, 0); ctx.stroke(); ctx.strokeStyle = W; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(-A * 0.6, -3); ctx.lineTo(-A * 0.6, 3); ctx.stroke(); }
          ctx.restore(); return true; }
        case "g_bomb": {
          const h = Math.sin(Math.min(1, (4 - pr.life) / 4) * Math.PI) * 24, by = pr.y - h;
          ctx.fillStyle = "rgba(0,0,0,0.3)"; ctx.beginPath(); ctx.ellipse(pr.x, pr.y + 8, 8, 3, 0, 0, TAU); ctx.fill();
          ctx.save(); ctx.translate(pr.x, by);
          if (S === "staff") { // energy flask: glowing orb + ring, no fuse
            ctx.shadowColor = c1; ctx.shadowBlur = 18; ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, 10 + Math.sin(t * 20), 0, TAU); ctx.fill(); ctx.fillStyle = c3; ctx.beginPath(); ctx.arc(-2, -2, 4.5, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
            ctx.strokeStyle = c2; ctx.lineWidth = 2; ctx.beginPath(); ctx.ellipse(0, 0, 15, 5.5, t * 3, 0, TAU); ctx.stroke();
          } else if (S === "body") { // goo bomb
            ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, 11, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.arc(8, 6, 4, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.arc(-8, 7, 3, 0, TAU); ctx.fill(); ctx.fillStyle = c2; ctx.beginPath(); ctx.arc(-3, -3, 4, 0, TAU); ctx.fill();
          } else if (S === "hand" && M === "die") { // dice bomb
            ctx.rotate(t * 5); ctx.fillStyle = "#f6f1e6"; ctx.strokeStyle = W; ctx.lineWidth = 2; this.rrect(ctx, -9, -9, 18, 18, 3); ctx.fill(); ctx.stroke(); ctx.fillStyle = c1; for (const pip of [[-4, -4], [4, 4], [0, 0]]) { ctx.beginPath(); ctx.arc(pip[0], pip[1], 2, 0, TAU); ctx.fill(); }
          } else { // dark bomb with hero glow + fuse
            ctx.shadowColor = c1; ctx.shadowBlur = 12 + Math.sin(t * 25) * 4; ctx.fillStyle = "#2b2b33"; ctx.beginPath(); ctx.arc(0, 0, 9, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
            ctx.strokeStyle = c1; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, 9, 0, TAU); ctx.stroke();
            ctx.fillStyle = c2; ctx.beginPath(); ctx.arc(4, -8, 2 + Math.sin(t * 30), 0, TAU); ctx.fill();
            if (M === "flame") this.motifDeco(ctx, "flame", 4, -13, 2, c2, t, 0);
          }
          ctx.restore(); return true; }
      }
      return false;
    },

    // ------------------------------------------------------------ hero attack skins (one per character)
    // returns true when it drew the projectile (falls through to the generic renderer otherwise)
    drawSkinnedProj(ctx, pr, t) {
      const sp = Math.hypot(pr.vx, pr.vy) || 1, ux = pr.vx / sp, uy = pr.vy / sp, ang = Math.atan2(uy, ux), A = pr.area, C1 = pr.color, C2 = pr.trail || "#ffffff";
      switch (pr.skin) {
        case "slash": return false; // rookie: the plain steel crescent
        case "heavySlash": { // knight: broad, heavy blade trail with a gold edge
          this.bladeTrail(ctx, pr.x, pr.y - 22, pr.angle, A * 0.78, 1.15, Math.min(1, pr.life / 0.12), C1, "#e8c170", 19); return true; }
        case "dawnSlash": { // dawnbringer: golden blade trail with a sun-flare at the leading edge
          const a = Math.min(1, pr.life / 0.12), fl = 0.6 + 0.4 * Math.sin(t * 40);
          this.bladeTrail(ctx, pr.x, pr.y - 24, pr.angle, A * 0.78, 1.05, a, C1, "#ffffff", 14);
          ctx.save(); ctx.translate(pr.x, pr.y - 24); ctx.rotate(pr.angle); ctx.globalAlpha = a; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(Math.cos(1.0) * A * 0.78, Math.sin(1.0) * A * 0.78, 5 * fl, 0, TAU); ctx.fill(); ctx.restore(); return true; }
        case "holyOrb": { // acolyte: golden orb with a tilted halo ring, leaves from the staff bowl
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.shadowColor = C1; ctx.shadowBlur = 18;
          ctx.fillStyle = C1; ctx.beginPath(); ctx.arc(0, 0, A, 0, TAU); ctx.fill();
          ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, 0, A * 0.5, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
          ctx.strokeStyle = C2; ctx.lineWidth = 2; ctx.beginPath(); ctx.ellipse(0, 0, A * 1.9, A * 0.7, t * 4, 0, TAU); ctx.stroke();
          ctx.fillStyle = C2; for (let i = 0; i < 3; i++) { const q = t * 9 + i * 2.1; ctx.beginPath(); ctx.arc(Math.cos(q) * A * 2.1, Math.sin(q) * A * 2.1, 1.5, 0, TAU); ctx.fill(); }
          ctx.restore(); return true; }
        case "sunburst": { // sun priest: spinning rays around a white-hot core
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.shadowColor = C2; ctx.shadowBlur = 16;
          ctx.strokeStyle = C2; ctx.lineWidth = 2.5; ctx.lineCap = "round";
          for (let i = 0; i < 8; i++) { const q = t * 7 + (i * TAU) / 8, r0 = A * 0.7, r1 = A * 1.9 + Math.sin(t * 20 + i) * 2; ctx.beginPath(); ctx.moveTo(Math.cos(q) * r0, Math.sin(q) * r0); ctx.lineTo(Math.cos(q) * r1, Math.sin(q) * r1); ctx.stroke(); }
          ctx.fillStyle = C1; ctx.beginPath(); ctx.arc(0, 0, A * 0.95, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
          ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, 0, A * 0.5, 0, TAU); ctx.fill(); ctx.restore(); return true; }
        case "voidStar": { // voidwalker: violet star with a dark core and an event-horizon ring
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.shadowColor = C1; ctx.shadowBlur = 20;
          ctx.fillStyle = C1; ctx.beginPath();
          for (let i = 0; i < 10; i++) { const q = t * 3 + (i * Math.PI) / 5, r = i % 2 ? A * 0.55 : A * 1.5; ctx.lineTo(Math.cos(q) * r, Math.sin(q) * r); }
          ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0;
          ctx.fillStyle = "#0b0618"; ctx.beginPath(); ctx.arc(0, 0, A * 0.55, 0, TAU); ctx.fill();
          ctx.strokeStyle = C2; ctx.lineWidth = 2; ctx.beginPath(); ctx.ellipse(0, 0, A * 1.7, A * 0.6, -t * 2, 0, TAU); ctx.stroke(); ctx.restore(); return true; }
        case "luckyBolt": { // gambler: a tumbling golden die trailing four-leaf-clover glitter (strike themed in drawParticles)
          ctx.strokeStyle = this.hexA(C1, 0.45); ctx.lineWidth = A * 1.4; ctx.lineCap = "round";
          ctx.beginPath(); ctx.moveTo(pr.x - ux * 26, pr.y - uy * 26); ctx.lineTo(pr.x, pr.y); ctx.stroke();
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.rotate(t * 7); ctx.shadowColor = C1; ctx.shadowBlur = 16;
          const r = A * 1.15; ctx.fillStyle = C1; ctx.strokeStyle = "#8a5a12"; ctx.lineWidth = 1.5;
          this.rrect(ctx, -r, -r, r * 2, r * 2, r * 0.35); ctx.fill(); ctx.stroke(); ctx.shadowBlur = 0;
          ctx.fillStyle = "#ffffff"; for (const [px, py] of [[-r * 0.45, -r * 0.45], [r * 0.45, r * 0.45], [0, 0], [r * 0.45, -r * 0.45], [-r * 0.45, r * 0.45]]) { ctx.beginPath(); ctx.arc(px, py, r * 0.17, 0, TAU); ctx.fill(); }
          ctx.restore();
          ctx.fillStyle = C2; ctx.save(); ctx.translate(pr.x - ux * 18, pr.y - uy * 18); ctx.rotate(t * 5);
          for (let i = 0; i < 4; i++) { ctx.rotate(Math.PI / 2); ctx.beginPath(); ctx.arc(0, -A * 0.4, A * 0.3, 0, TAU); ctx.fill(); } ctx.restore(); return true; }
        case "arrow": { // scout: slim shaft, green fletching, steel head
          ctx.strokeStyle = "#c9a46c"; ctx.lineWidth = 2.5; ctx.lineCap = "round";
          ctx.beginPath(); ctx.moveTo(pr.x - ux * 22, pr.y - uy * 22); ctx.lineTo(pr.x, pr.y); ctx.stroke();
          ctx.strokeStyle = C1; ctx.lineWidth = 2.5;
          ctx.beginPath(); ctx.moveTo(pr.x - ux * 20, pr.y - uy * 20); ctx.lineTo(pr.x - ux * 15 + -uy * 4, pr.y - uy * 15 + ux * 4); ctx.moveTo(pr.x - ux * 20, pr.y - uy * 20); ctx.lineTo(pr.x - ux * 15 - -uy * 4, pr.y - uy * 15 - ux * 4); ctx.stroke();
          ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.moveTo(pr.x + ux * 7, pr.y + uy * 7); ctx.lineTo(pr.x - uy * 3.5, pr.y + ux * 3.5); ctx.lineTo(pr.x + uy * 3.5, pr.y - ux * 3.5); ctx.closePath(); ctx.fill(); return true; }
        case "sickle": { // reaper: spectral green crescent blades that spin as they fly
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.rotate(t * 14); ctx.shadowColor = C1; ctx.shadowBlur = 12;
          ctx.strokeStyle = C1; ctx.lineWidth = 3.5; ctx.lineCap = "round"; ctx.beginPath(); ctx.arc(0, 0, A * 1.1, -0.4, 1.9); ctx.stroke();
          ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, A * 1.1, 0.1, 1.5); ctx.stroke();
          ctx.fillStyle = C2; ctx.beginPath(); ctx.arc(Math.cos(1.9) * A * 1.1, Math.sin(1.9) * A * 1.1, 2, 0, TAU); ctx.fill(); ctx.restore(); return true; }
        case "firebomb": { // pyromancer: iron bomb wrapped in flames, sparks trailing
          const h = Math.sin(Math.min(1, (4 - pr.life) / 4) * Math.PI) * 24;
          ctx.fillStyle = "rgba(0,0,0,0.3)"; ctx.beginPath(); ctx.ellipse(pr.x, pr.y + 8, 8, 3, 0, 0, TAU); ctx.fill();
          ctx.save(); ctx.shadowColor = C1; ctx.shadowBlur = 16;
          ctx.fillStyle = C1; ctx.beginPath(); ctx.arc(pr.x, pr.y - h, 10 + Math.sin(t * 25) * 1.5, 0, TAU); ctx.fill();
          ctx.fillStyle = C2; ctx.beginPath(); ctx.arc(pr.x - 2, pr.y - h - 1, 6 + Math.sin(t * 30) * 1, 0, TAU); ctx.fill(); ctx.restore();
          ctx.fillStyle = "#2b2b33"; ctx.beginPath(); ctx.arc(pr.x, pr.y - h, 6, 0, TAU); ctx.fill();
          ctx.fillStyle = C2; ctx.beginPath(); ctx.arc(pr.x + 4, pr.y - h - 7, 2 + Math.sin(t * 30) * 1, 0, TAU); ctx.fill(); return true; }
        case "gearbomb": { // tinkerer: brass gear with a lit fuse and electric sparks
          const h = Math.sin(Math.min(1, (4 - pr.life) / 4) * Math.PI) * 24;
          ctx.fillStyle = "rgba(0,0,0,0.3)"; ctx.beginPath(); ctx.ellipse(pr.x, pr.y + 8, 8, 3, 0, 0, TAU); ctx.fill();
          ctx.save(); ctx.translate(pr.x, pr.y - h); ctx.rotate(t * 6); ctx.shadowColor = C1; ctx.shadowBlur = 10;
          ctx.fillStyle = C1; ctx.beginPath();
          for (let i = 0; i < 16; i++) { const q = (i * TAU) / 16, r = i % 2 ? 6.5 : 10; ctx.lineTo(Math.cos(q) * r, Math.sin(q) * r); }
          ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0;
          ctx.fillStyle = "#3a2d14"; ctx.beginPath(); ctx.arc(0, 0, 3.5, 0, TAU); ctx.fill(); ctx.restore();
          ctx.fillStyle = C2; ctx.beginPath(); ctx.arc(pr.x + 4, pr.y - h - 9, 2 + Math.sin(t * 40) * 1.2, 0, TAU); ctx.fill(); return true; }
      }
      return false;
    },

    // ------------------------------------------------------------ particles & texts
    drawParticles(ctx, G) {
      for (const p of G.parts) {
        const a = Math.max(0, p.life / p.maxLife);
        if (p.type === "c") { ctx.globalAlpha = a; ctx.fillStyle = p.color; ctx.beginPath(); ctx.arc(p.x, p.y, p.r * (0.5 + a * 0.5), 0, TAU); ctx.fill(); }
        else if (p.type === "ring") { ctx.globalAlpha = a * 0.8; ctx.strokeStyle = p.color; ctx.lineWidth = 4 * a + 1; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, TAU); ctx.stroke(); }
        else if (p.type === "bolt") {
          const jag = p.skin === "luckyBolt" ? 1.6 : p.skin === "voidStar" ? 0.6 : 1, wdt = p.skin === "voidStar" ? 5 : 3;
          ctx.globalAlpha = a; ctx.strokeStyle = p.color; ctx.lineWidth = wdt; ctx.shadowColor = p.color; ctx.shadowBlur = 12;
          ctx.beginPath(); ctx.moveTo(p.x + 30, p.y - 420);
          const segs = 7; for (let i = 1; i <= segs; i++) { const f = i / segs; const jx = (Math.sin(p.seed + i * 12.9898) * 0.5) * 40 * (1 - f) * jag; ctx.lineTo(p.x + jx, p.y - 420 + 420 * f); }
          ctx.stroke(); ctx.shadowBlur = 0;
          if (p.skin === "luckyBolt") { // gambler: four-leaf clover glitter where it lands
            ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.seed); ctx.fillStyle = p.trail || "#7dffb0";
            for (let i = 0; i < 4; i++) { ctx.rotate(Math.PI / 2); ctx.beginPath(); ctx.arc(0, -7 * a, 5 * a, 0, TAU); ctx.fill(); }
            ctx.restore();
          } else if (p.skin === "g_strike") { // picked-up lightning: hero ornament where it lands
            ctx.strokeStyle = p.trail || p.color; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(p.x, p.y, 8 + 14 * (1 - a), 0, TAU); ctx.stroke();
            this.motifDeco(ctx, p.motif || "sparkle", p.x, p.y, 5 * a, p.trail || p.color, this.t, p.seed);
          } else if (p.skin === "voidStar") { // voidwalker: a dark implosion ring instead of a white flash
            ctx.strokeStyle = p.trail || "#7a2fd6"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(p.x, p.y, 26 * (1 - a) + 6, 0, TAU); ctx.stroke();
            ctx.fillStyle = "#0b0618"; ctx.beginPath(); ctx.arc(p.x, p.y, 10 * a, 0, TAU); ctx.fill();
          } else { ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(p.x, p.y, 10 * a, 0, TAU); ctx.fill(); }
        }
      }
      ctx.globalAlpha = 1;
    },
    drawTexts(ctx, G) {
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.lineJoin = "round";
      for (const t of G.texts) {
        const a = Math.min(1, t.life / 0.3);
        ctx.globalAlpha = a; ctx.font = `900 ${t.size}px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`;
        ctx.lineWidth = 3; ctx.strokeStyle = "rgba(0,0,0,0.75)"; ctx.strokeText(t.text, t.x, t.y);
        ctx.fillStyle = t.color; ctx.fillText(t.text, t.x, t.y);
      }
      ctx.globalAlpha = 1;
    },

    // ------------------------------------------------------------ screen-space fx
    drawScreenFx(ctx, G, w, h) {
      this.drawGradeOverlay(ctx, G, w, h, this.grade || this.updateGrade(G));
      if (this.vignette) { ctx.globalAlpha = Math.min(1, (this.grade ? this.grade.vig : 0.6) / 0.6); ctx.drawImage(this.vignette, 0, 0, w, h); ctx.globalAlpha = 1; }
      const p = G.player;
      if (p && p.hp < p.maxHp * 0.3 && G.state === "playing") {
        const a = 0.14 + (Math.sin(this.t * 6) * 0.5 + 0.5) * 0.14;
        const g = ctx.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.3, w / 2, h / 2, Math.max(w, h) * 0.7);
        g.addColorStop(0, "rgba(255,0,0,0)"); g.addColorStop(1, `rgba(255,30,50,${a})`);
        ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
      }
      if (G.hurtFlash > 0) { ctx.fillStyle = `rgba(255,40,60,${G.hurtFlash * 0.35})`; ctx.fillRect(0, 0, w, h); }
      if (G.flash > 0) { ctx.globalAlpha = Math.min(1, G.flash) * 0.6; ctx.fillStyle = G.flashColor; ctx.fillRect(0, 0, w, h); ctx.globalAlpha = 1; }
      if (G.state === "dying") { ctx.fillStyle = `rgba(0,0,0,${(1 - Math.max(0, G.dyingT)) * 0.55})`; ctx.fillRect(0, 0, w, h); }
    },
    drawJoystick(ctx) {
      const tc = OMR.Input.touch; if (!tc) return;
      ctx.globalAlpha = 0.18; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(tc.bx, tc.by, 54, 0, TAU); ctx.fill();
      ctx.globalAlpha = 0.4; ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2; ctx.stroke();
      let vx = tc.x - tc.bx, vy = tc.y - tc.by; const l = Math.hypot(vx, vy); if (l > 54) { vx = (vx / l) * 54; vy = (vy / l) * 54; }
      ctx.globalAlpha = 0.5; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(tc.bx + vx, tc.by + vy, 26, 0, TAU); ctx.fill();
      ctx.globalAlpha = 1;
    },

    hexA(hex, a) {
      const h = hex.replace("#", ""); const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
      return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
    },
  });
})();
