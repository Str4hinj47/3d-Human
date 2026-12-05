/* =====================================================================
   ONE MORE RUN — render.js
   Canvas 2D renderer. Everything is drawn procedurally: no image assets.
   Camera follows the player; world units scale with the larger screen edge.
   ===================================================================== */
(function () {
  const OMR = window.OMR, TAU = Math.PI * 2;
  const R = (OMR.Render = {
    canvas: null, ctx: null, dpr: 1, w: 0, h: 0, scale: 1,
    quality: 2, qualityMax: 2, dprCap: 2, _sprites: new Map(), _grads: new Map(), // adaptive quality (main.js lowers it when frames run long) + sprite/gradient caches
    pattern: null, vignette: null, t: 0,

    init(canvas) {
      this.canvas = canvas; this.ctx = canvas.getContext("2d", { alpha: false });
      this.pattern = this.makePattern();
      this.resize();
    },
    resize() {
      const w = window.innerWidth, h = window.innerHeight;
      this.dpr = Math.min(this.dprCap, window.devicePixelRatio || 1);
      this.w = w; this.h = h;
      this.canvas.width = Math.floor(w * this.dpr); this.canvas.height = Math.floor(h * this.dpr);
      this.canvas.style.width = w + "px"; this.canvas.style.height = h + "px";
      this.scale = Math.max(w, h) / 980;
      this.makeVignette(); this.clearCaches();
    },
    initialQuality() { if (Math.min(window.innerWidth, window.innerHeight) < 600) this.setQuality(1); }, // phones start at dpr 1.5 (main.js raises it again if frames are cheap)
    // Adaptive quality, driven by main.js from measured frame time. 2 = everything; 1 = dpr ≤ 1.5, fewer texts;
    // 0 = dpr 1, few particles/texts. Phones start at 1 and climb back up if they have headroom.
    setQuality(q) {
      q = Math.max(0, Math.min(this.qualityMax, q)); if (q === this.quality) return;
      this.quality = q; this.dprCap = q >= 2 ? 2 : q === 1 ? 1.5 : 1;
      OMR.CONFIG.MAX_PARTICLES = q >= 2 ? 420 : q === 1 ? 300 : 180; OMR.CONFIG.MAX_TEXTS = q >= 2 ? 70 : q === 1 ? 45 : 24;
      if (this.canvas) this.resize();
    },
    clearCaches() { this._sprites.clear(); this._grads.clear(); },
    // Offscreen sprite cache at device resolution (re-baked when scale × dpr changes): draw(g, k) paints into a
    // context whose origin is the sprite centre, k = device pixels per world unit. Sprites replace the costliest
    // per-object work on phones (shadow blurs, gradient creation, big alpha-blended fills) with one drawImage.
    sprite(key, w, h, draw) {
      const k = Math.max(0.5, this.scale * this.dpr), kk = key + "@" + k.toFixed(2); let c = this._sprites.get(kk); if (c) return c;
      c = document.createElement("canvas"); c.width = Math.max(1, Math.ceil(w * k)); c.height = Math.max(1, Math.ceil(h * k));
      const g = c.getContext("2d"); g.scale(k, k); g.translate(w / 2, h / 2); draw(g, k); this._sprites.set(kk, c); return c;
    },
    grad(key, make) { let g = this._grads.get(key); if (!g) { g = make(); this._grads.set(key, g); } return g; }, // body gradients are immutable: build once per (shape, radius, colours)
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
      this.lite = this.quality === 0 || G.enemies.length > 70; // many bodies on screen (or low quality): draw silhouettes + faces, skip knuckles/warts/bubbles
      const shx = (Math.random() - 0.5) * 2 * G.shake, shy = (Math.random() - 0.5) * 2 * G.shake;
      ctx.save();
      ctx.translate(w / 2 + shx, h / 2 + shy); ctx.scale(s, s); ctx.translate(-p.x, -p.y);
      const vw = w / s, vh = h / s; G.view.w = vw; G.view.h = vh;
      const L = p.x - vw / 2 - 90, T = p.y - vh / 2 - 90, Rr = p.x + vw / 2 + 90, B = p.y + vh / 2 + 90;
      this.drawGround(ctx, L, T, vw + 180, vh + 180);
      this.drawAmbient(ctx, G, L, T, Rr, B, gr);
      this.drawHazards(ctx, G);
      this.drawZones(ctx, G);
      this.drawGems(ctx, G, L, T, Rr, B);
      this.drawDrops(ctx, G, L, T, Rr, B);
      this.drawEnemies(ctx, G, L, T, Rr, B);
      this.drawMinions(ctx, G, L, T, Rr, B);
      this.drawEnemyProjs(ctx, G);
      this.drawPlayer(ctx, G);
      this.drawWeapons(ctx, G, L, T, Rr, B);
      this.drawFields(ctx, G);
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
      const t = this.t;
      for (const z of G.zones) {
        const a = Math.min(1, z.life / 0.5);
        if (z.kind === "vortex") { // Cyclone / Hurricane: a tornado walking through the crowd
          const grow = Math.min(1, (1 - z.life / z.maxLife) / 0.12), P = { c1: z.color, c2: z.trail || "#ffffff", c3: "#ffffff" };
          ctx.save(); ctx.translate(z.x, z.y); ctx.globalAlpha = a; if (!this.heroProj(ctx, "vortex", z.hero, z.r * grow, t, P, z.seed, a)) this.pkVortex(ctx, z.r * grow, z.color, z.trail || "#ffffff", t, z.seed, a); ctx.restore(); continue;
        }
        if (z.kind === "stasis") { // Stasis / Event Horizon: a bubble of stopped time
          const grow = Math.min(1, (1 - z.life / z.maxLife) / 0.1), P = { c1: z.color, c2: z.trail || "#ffffff", c3: "#ffffff" };
          ctx.save(); ctx.translate(z.x, z.y); ctx.globalAlpha = a; if (!this.heroProj(ctx, "stasis", z.hero, z.r * grow, t, P, z.seed, a)) this.pkStasis(ctx, z.r * grow, z.color, z.trail || "#ffffff", t, z.seed, a); ctx.restore(); continue;
        }
        const fl = 0.22 + Math.sin(t * 14 + z.x) * 0.06, fc = z.color || "#ff7b3c";
        ctx.globalAlpha = a * fl; ctx.fillStyle = fc; ctx.beginPath(); ctx.arc(z.x, z.y, z.r, 0, TAU); ctx.fill();
        ctx.globalAlpha = a * 0.5; ctx.strokeStyle = "#ffb347"; ctx.lineWidth = 3; ctx.stroke();
        ctx.globalAlpha = 1;
      }
    },

    // ------------------------------------------------------------ fields (Sunbeam · Flame Jet): sustained, anchored to the casting hand
    drawFields(ctx, G) {
      const t = this.t;
      for (const f of G.fields) {
        const u = 1 - f.life / f.maxLife, a = Math.max(0, Math.min(1, u / 0.08) * Math.min(1, f.life / 0.2)), P = { c1: f.color, c2: f.trail || "#ffffff", c3: "#ffffff" };
        ctx.save(); ctx.translate(f.x, f.y); ctx.globalAlpha *= a;
        const done = f.kind === "beam" ? this.heroProj(ctx, "beam", f.hero, f.width, t, P, f.seed, a, f) : this.heroProj(ctx, "flame", f.hero, f.width, t, P, f.seed, a, f);
        if (!done) { if (f.kind === "beam") this.pkBeam(ctx, f.ang, f.len, f.width, f.color, f.trail || "#ffffff", t, f.seed, a); else this.pkJet(ctx, f.ang, f.len, f.half, f.color, f.trail || "#ffffff", t, f.seed, a); }
        ctx.restore();
      }
    },

    // ------------------------------------------------------------ gems
    drawGems(ctx, G, L, T, Rr, B) {
      const t = this.t;
      for (const g of G.gems) {
        if (g.x < L || g.x > Rr || g.y < T || g.y > B) continue;
        const big = g.v >= 25, mid = g.v >= 5, size = big ? 9 : mid ? 7 : 5, col = big ? "#ffc93c" : mid ? "#5ad35a" : "#5ad3ff";
        const y = g.y + Math.sin(t * 4 + g.t) * 2, spr = this.gemSprite(big, mid, size, col), hw = spr._hw;
        ctx.drawImage(spr, g.x - hw, y - hw, hw * 2, hw * 2); // one blit per gem: the glow is baked into the sprite
      }
    },
    gemSprite(big, mid, size, col) { // XP gem with its glow pre-rendered — a shadow blur per gem (hundreds on the ground) was the single costliest thing on phones
      const hw = size * (mid ? 2.8 : 1.3);
      const c = this.sprite("gem:" + size + ":" + col, hw * 2, hw * 2, (g, k) => {
        if (mid) { g.shadowColor = col; g.shadowBlur = (big ? 14 : 8) * k; }
        g.fillStyle = col; g.beginPath(); g.moveTo(0, -size); g.lineTo(size * 0.75, 0); g.lineTo(0, size); g.lineTo(-size * 0.75, 0); g.closePath(); g.fill(); g.shadowBlur = 0;
        g.fillStyle = "rgba(255,255,255,0.55)"; g.beginPath(); g.moveTo(0, -size); g.lineTo(size * 0.75, 0); g.lineTo(0, -size * 0.1); g.lineTo(-size * 0.75, 0); g.closePath(); g.fill();
      });
      c._hw = hw; return c;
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
        // shadow (stays on the ground while the body hops/bobs)
        const hopH = def.hop ? Math.abs(Math.sin(e.walk * 6)) * r * 0.35 : def.boss && e.ai && e.type === "boss_bone" ? 6 + Math.sin(t * 2) * 4 : 0;
        ctx.fillStyle = "rgba(0,0,0,0.35)"; ctx.beginPath(); ctx.ellipse(0, r * 0.85, r * 0.95 * sc * (1 - hopH / (r * 2)), r * 0.3 * sc, 0, 0, TAU); ctx.fill();
        ctx.scale(sc, sc);
        const look = Math.atan2(p.y - e.y, p.x - e.x), lx = Math.cos(look) * r * 0.08, ly = Math.sin(look) * r * 0.08;
        if (e.ai) this.drawBoss(ctx, e, r, look, lx, ly, t);
        else {
          ctx.translate(0, -hopH);
          // Type glow: a soft halo in the enemy's colour, so a 10-pixel mob on a phone still reads as
          // "green slime" / "violet bat" / "red brute" — and separates the body from the dark ground.
          const VS = 1.15; // visual size-up (art only; collision radius is unchanged, which only ever helps the player)
          const vr = r * VS; ctx.scale(VS, VS);
          // Rim glow (alive enemies only — never during the spawn fade-in, where it read as a solid disc):
          // brightest just outside the body, gone by 1.3r, so it reads as light on the creature, not a circle around it.
          // (one cached sprite per colour/size — no per-enemy gradient or big alpha fill; elites glow gold, ghosts cyan)
          if (e.type !== "death" && e.spawnT <= 0) {
            const hc = e.elite ? "#ffc93c" : e.type === "ghost" ? "#4fb8ff" : def.color, R1 = vr * 1.3, el = e.elite;
            const spr = this.sprite("halo:" + hc + ":" + vr.toFixed(1) + (el ? "e" : ""), R1 * 2, R1 * 2, (g) => { const gl = g.createRadialGradient(0, 0, vr * 0.55, 0, 0, R1); gl.addColorStop(0, this.hexA(hc, el ? 0.6 : 0.42)); gl.addColorStop(0.5, this.hexA(hc, el ? 0.26 : 0.16)); gl.addColorStop(1, this.hexA(hc, 0)); g.fillStyle = gl; g.beginPath(); g.arc(0, 0, R1, 0, TAU); g.fill(); });
            ctx.drawImage(spr, -R1, -vr * 0.1 - R1, R1 * 2, R1 * 2);
          }
          switch (def.shape) {
            case "slime": this.shapeSlime(ctx, e, vr, lx * VS, ly * VS); break;
            case "bat": this.shapeBat(ctx, e, vr, lx * VS, ly * VS, look); break;
            case "skull": this.shapeSkull(ctx, e, vr, lx * VS, ly * VS, look, t); break;
            case "spitter": this.shapeSpitter(ctx, e, vr, lx * VS, ly * VS); break;
            case "brute": this.shapeBrute(ctx, e, vr, lx * VS, ly * VS, look); break;
            case "ghost": this.shapeGhost(ctx, e, vr, lx * VS, ly * VS, t); break;
            case "death": this.shapeDeath(ctx, e, r, t); break;
          }
          ctx.scale(1 / VS, 1 / VS);
          ctx.translate(0, hopH);
        }
        if (e.flash > 0) {
          // hit flash: mobs blink white; bosses get a soft hot rim so the detailed art survives the blink
          if (e.ai) { ctx.globalAlpha = alpha * Math.min(0.6, e.flash * 6); ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, -hopH, r * 1.04, 0, TAU); ctx.stroke(); }
          else { ctx.globalAlpha = alpha * (e.flash > 0.05 ? 0.8 : e.flash * 16); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, -hopH, r * 1.05, 0, TAU); ctx.fill(); }
          ctx.globalAlpha = alpha;
        }
        if (e.slowT > 0) { ctx.strokeStyle = "rgba(157,255,106,0.7)"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, -hopH, r + 4, 0, TAU); ctx.stroke(); }
        if (e.frozenT > 0) { // Stasis: stopped time — a violet glass sheen tight over the body with a bright rim and one glint (no halo)
          ctx.globalAlpha = alpha * 0.4; ctx.fillStyle = "#b06cff"; ctx.beginPath(); ctx.arc(0, -hopH, r * 1.02, 0, TAU); ctx.fill();
          ctx.globalAlpha = alpha * 0.9; ctx.strokeStyle = "#e9d5ff"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, -hopH, r * 1.02, 0, TAU); ctx.stroke();
          ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(r * 0.45, -hopH - r * 0.55, 1.6, 0, TAU); ctx.fill(); ctx.globalAlpha = alpha;
        }
        if (e.elite && e.spawnT <= 0) { // elite marker: the gold rim above + a small crown — no ring drawn around the body
          ctx.save(); ctx.translate(0, -hopH - r * 1.1); ctx.rotate(Math.sin(t * 6) * 0.06); ctx.fillStyle = "#ffc93c"; ctx.strokeStyle = "#8a5a12"; ctx.lineWidth = 1.2; ctx.beginPath();
          ctx.moveTo(-r * 0.45, 0); ctx.lineTo(-r * 0.45, -r * 0.38); ctx.lineTo(-r * 0.18, -r * 0.16); ctx.lineTo(0, -r * 0.44); ctx.lineTo(r * 0.18, -r * 0.16); ctx.lineTo(r * 0.45, -r * 0.38); ctx.lineTo(r * 0.45, 0); ctx.closePath(); ctx.fill(); ctx.stroke();
          ctx.fillStyle = "#ff5d73"; ctx.beginPath(); ctx.arc(0, -r * 0.08, r * 0.07, 0, TAU); ctx.fill(); ctx.restore();
        }
        if (def.boss && e.type !== "death" && !e.ai) { // crown (legacy path: a boss def without a brain)
          ctx.fillStyle = "#ffc93c"; ctx.beginPath();
          ctx.moveTo(-r * 0.5, -r * 0.75); ctx.lineTo(-r * 0.5, -r * 1.25); ctx.lineTo(-r * 0.2, -r * 0.95); ctx.lineTo(0, -r * 1.35); ctx.lineTo(r * 0.2, -r * 0.95); ctx.lineTo(r * 0.5, -r * 1.25); ctx.lineTo(r * 0.5, -r * 0.75); ctx.closePath(); ctx.fill();
        }
        if (e.elite || def.boss) { // mini hp bar
          const w = r * 2.2, frac = Math.max(0, e.hp / e.maxHp);
          ctx.fillStyle = "rgba(0,0,0,0.6)"; ctx.fillRect(-w / 2, -r - 16 - hopH, w, 5);
          ctx.fillStyle = def.boss ? "#ff4d4d" : "#ffc93c"; ctx.fillRect(-w / 2, -r - 16 - hopH, w * frac, 5);
        }
        ctx.restore();
      }
    },
    // eye: sclera + iris that tracks `look`
    eyes(ctx, x1, x2, y, R, iris, lx, ly, glow, sclera) { // two symmetric eyes in one pass: one path per colour instead of one per eye
      const lite = this.scale < 1.2, two = (rad, ox, oy) => { ctx.beginPath(); ctx.arc(x1 + ox, y + oy, rad, 0, TAU); ctx.moveTo(x2 + ox + rad, y + oy); ctx.arc(x2 + ox, y + oy, rad, 0, TAU); };
      if (glow) { ctx.fillStyle = this.hexA(iris, 0.35); two(R * 1.9, lx, ly); ctx.fill(); }
      ctx.fillStyle = sclera || "#ffffff"; two(R, 0, 0); ctx.fill();
      if (!lite) { ctx.strokeStyle = "rgba(20,20,30,0.55)"; ctx.lineWidth = Math.max(1, R * 0.14); ctx.stroke(); }
      ctx.fillStyle = iris; two(R * 0.5, lx, ly); ctx.fill();
      ctx.fillStyle = "#101018"; two(R * 0.26, lx, ly); ctx.fill();
      if (!lite) { ctx.fillStyle = "rgba(255,255,255,0.9)"; two(R * 0.14, lx - R * 0.18, ly - R * 0.2); ctx.fill(); }
    },
    eye(ctx, x, y, R, iris, lx, ly, glow) {
      const lite = this.scale < 1.2; // phone-sized: lid line and catch-light are sub-pixel there — skip them (3 fewer ops per eye)
      if (glow) { ctx.fillStyle = this.hexA(iris, 0.35); ctx.beginPath(); ctx.arc(x + lx, y + ly, R * 1.9, 0, TAU); ctx.fill(); } // fake glow: a translucent disc, not a shadow blur (the costliest canvas op on phones)
      ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(x, y, R, 0, TAU); ctx.fill();
      if (!lite) { ctx.strokeStyle = "rgba(20,20,30,0.55)"; ctx.lineWidth = Math.max(1, R * 0.14); ctx.stroke(); } // lid line: eyes stay legible when scaled down
      ctx.fillStyle = iris; ctx.beginPath(); ctx.arc(x + lx, y + ly, R * 0.5, 0, TAU); ctx.fill();
      ctx.fillStyle = "#101018"; ctx.beginPath(); ctx.arc(x + lx, y + ly, R * 0.26, 0, TAU); ctx.fill();
      if (!lite) { ctx.fillStyle = "rgba(255,255,255,0.9)"; ctx.beginPath(); ctx.arc(x + lx - R * 0.18, y + ly - R * 0.2, R * 0.14, 0, TAU); ctx.fill(); }
    },
    shapeSlime(ctx, e, r, lx, ly) {
      const ph = e.walk * 6, air = Math.abs(Math.sin(ph)), lunge = e.atkAnim > 0 ? 1 + e.atkAnim * 0.8 : 1;
      ctx.scale(lunge, 1 / lunge);
      const sq = 1 + Math.sin(e.walk * 8) * 0.06;
      const g = this.grad("slime:" + r.toFixed(1) + ":" + e.def.color, () => { const g = ctx.createRadialGradient(-r * 0.3, -r * 0.5, r * 0.1, 0, 0, r * 1.1); g.addColorStop(0, "#9cf07a"); g.addColorStop(0.45, e.def.color); g.addColorStop(1, e.def.dark); return g; });
      ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(0, 0, r, r * 0.86 * sq, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = e.def.dark; ctx.lineWidth = 2.4; ctx.stroke();
      if (!this.lite) { ctx.fillStyle = "rgba(255,255,255,0.22)"; ctx.beginPath(); ctx.arc(r * 0.35, r * 0.15, r * 0.18, 0, TAU); ctx.arc(-r * 0.1, r * 0.35, r * 0.12, 0, TAU); ctx.fill(); } // inner bubbles
      if (!this.lite) { ctx.fillStyle = "rgba(255,255,255,0.5)"; ctx.beginPath(); ctx.ellipse(-r * 0.38, -r * 0.5, r * 0.3, r * 0.16, -0.5, 0, TAU); ctx.fill(); } // specular
      // an evil face: yellow eyes under heavy brows slanting into a V, a wide toothy grin that opens when it lunges
      this.eyes(ctx, -r * 0.32, r * 0.32, -r * 0.1, r * 0.24, "#1a2a10", lx * 1.4, ly * 1.4, 0, "#ffe36b");
      ctx.fillStyle = "#12200f"; ctx.beginPath(); // brows and mouth share one fill: two wedges slanting into a V, then the grin
      ctx.moveTo(-r * 0.62, -r * 0.5); ctx.lineTo(-r * 0.1, -r * 0.26); ctx.lineTo(-r * 0.6, -r * 0.4); ctx.closePath(); ctx.moveTo(r * 0.62, -r * 0.5); ctx.lineTo(r * 0.1, -r * 0.26); ctx.lineTo(r * 0.6, -r * 0.4); ctx.closePath();
      if (e.atkAnim > 0) ctx.ellipse(0, r * 0.3, r * 0.3, r * 0.2, 0, 0, TAU);
      else { ctx.moveTo(-r * 0.36, r * 0.18); ctx.quadraticCurveTo(0, r * 0.24, r * 0.36, r * 0.18); ctx.quadraticCurveTo(0, r * 0.58, -r * 0.36, r * 0.18); ctx.closePath(); }
      ctx.fill();
      if (!this.lite) { ctx.fillStyle = "#f4f6e8"; ctx.beginPath(); const ty = e.atkAnim > 0 ? r * 0.13 : r * 0.19;
        for (let i = 0; i < 4; i++) { const tx = -r * 0.24 + i * r * 0.16; ctx.moveTo(tx - r * 0.055, ty); ctx.lineTo(tx + r * 0.055, ty); ctx.lineTo(tx, ty + r * 0.11); ctx.closePath(); } ctx.fill(); }
    },
    shapeBat(ctx, e, r, lx, ly, look) {
      const diving = e.diveT > 0, flap = Math.sin(e.walk * 22) * (diving ? 0.15 : 0.55);
      if (diving) { // streaks behind the dive
        ctx.strokeStyle = "rgba(200,160,255,0.35)"; ctx.lineWidth = 2;
        ctx.beginPath(); for (let i = -1; i <= 1; i++) { ctx.moveTo(-e.diveDx * r * 1.2 + i * 3, -e.diveDy * r * 1.2 + i * 4); ctx.lineTo(-e.diveDx * r * 3.2 + i * 3, -e.diveDy * r * 3.2 + i * 4); } ctx.stroke();
      }
      for (const s of [-1, 1]) { // two-segment wing with scalloped membrane
        const sx = s * (diving ? 0.5 : 1), tipX = s * r * 1.9 * sx, tipY = -r * (0.55 + flap) - (diving ? r * 0.1 : 0), midX = s * r * 1.1 * sx, midY = -r * (0.1 + flap * 0.4);
        ctx.fillStyle = e.def.dark; ctx.strokeStyle = e.def.color; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(s * r * 0.45 * sx, -r * 0.35);
        ctx.lineTo(midX, midY); ctx.lineTo(tipX, tipY); ctx.lineTo(s * r * 1.45 * sx, r * 0.2); ctx.lineTo(s * r * 1.0 * sx, r * 0.1); ctx.lineTo(s * r * 0.6 * sx, r * 0.32); ctx.closePath(); ctx.fill(); ctx.stroke();
        if (s < 0 || this.lite) continue; ctx.strokeStyle = e.def.color; ctx.lineWidth = 1.2; ctx.beginPath(); for (const q of [-1, 1]) { ctx.moveTo(q * r * 0.4 * sx, -r * 0.3); ctx.lineTo(q * midX / s, midY); ctx.lineTo(q * tipX / s, tipY); } ctx.stroke(); // wing veins (one path, both wings)
      }
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.ellipse(0, 0, r * 0.72, r * 0.82, 0, 0, TAU); ctx.fill(); ctx.strokeStyle = e.def.dark; ctx.lineWidth = 1.8; ctx.stroke();
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.moveTo(-r * 0.55, -r * 0.5); ctx.lineTo(-r * 0.45, -r * 1.15); ctx.lineTo(-r * 0.1, -r * 0.6); ctx.closePath(); ctx.fill();
      ctx.beginPath(); ctx.moveTo(r * 0.55, -r * 0.5); ctx.lineTo(r * 0.45, -r * 1.15); ctx.lineTo(r * 0.1, -r * 0.6); ctx.closePath(); ctx.fill();
      ctx.fillStyle = this.hexA("#ff5d5d", 0.35); ctx.beginPath(); ctx.arc(-r * 0.28 + lx, -r * 0.12 + ly, r * 0.4, 0, TAU); ctx.arc(r * 0.28 + lx, -r * 0.12 + ly, r * 0.4, 0, TAU); ctx.fill(); // fake glow
      ctx.fillStyle = "#ff5d5d"; ctx.beginPath(); ctx.arc(-r * 0.28 + lx, -r * 0.12 + ly, r * 0.21, 0, TAU); ctx.arc(r * 0.28 + lx, -r * 0.12 + ly, r * 0.21, 0, TAU); ctx.fill();
      ctx.fillStyle = "rgba(255,255,255,0.85)"; ctx.beginPath(); ctx.arc(-r * 0.33 + lx, -r * 0.19 + ly, r * 0.07, 0, TAU); ctx.arc(r * 0.23 + lx, -r * 0.19 + ly, r * 0.07, 0, TAU); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.moveTo(-r * 0.25, r * 0.38); ctx.lineTo(-r * 0.14, r * 0.78); ctx.lineTo(0, r * 0.42); ctx.lineTo(r * 0.14, r * 0.78); ctx.lineTo(r * 0.25, r * 0.38); ctx.closePath(); ctx.fill();
      void look;
    },
    shapeSkull(ctx, e, r, lx, ly, look, t) {
      const wind = e.wind > 0, strike = e.atkAnim > 0, stride = Math.sin(e.walk * 9) * 0.5;
      const face = Math.cos(look) >= 0 ? 1 : -1; ctx.scale(face, 1);
      // legs + ribcage + spine
      ctx.strokeStyle = e.def.dark; ctx.lineWidth = 2.6; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(-r * 0.25, r * 0.55); ctx.lineTo(-r * 0.45 - stride * r * 0.3, r * 1.05); ctx.moveTo(r * 0.25, r * 0.55); ctx.lineTo(r * 0.45 + stride * r * 0.3, r * 1.05); ctx.stroke();
      ctx.strokeStyle = e.def.color; ctx.lineWidth = 2.8;
      ctx.beginPath(); ctx.moveTo(0, r * 0.05); ctx.lineTo(0, r * 0.6); ctx.stroke();
      ctx.lineWidth = 1.6; ctx.beginPath(); for (let i = 0; i < 3; i++) { const y = r * 0.12 + i * r * 0.17, rr = r * (0.5 - i * 0.06); ctx.moveTo(Math.cos(0.15) * rr, y + Math.sin(0.15) * rr); ctx.arc(0, y, rr, 0.15, Math.PI - 0.15); } ctx.stroke(); // ribs (one path)
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.ellipse(0, r * 0.62, r * 0.42, r * 0.14, 0, 0, TAU); ctx.fill();
      // sword arm: raises during the windup, swings through on the strike
      const armA = wind ? -2.3 + (1 - e.wind / (e.def.atk ? e.def.atk.windup : 0.3)) * 0.5 : strike ? 0.9 - e.atkAnim * 2.5 : -0.3 + Math.sin(e.walk * 9) * 0.2;
      ctx.save(); ctx.translate(r * 0.45, r * 0.1); ctx.rotate(armA);
      ctx.strokeStyle = e.def.color; ctx.lineWidth = 2.2; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(r * 0.75, 0); ctx.stroke();
      ctx.strokeStyle = "#5a4632"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(r * 0.75, 0); ctx.lineTo(r * 0.95, 0); ctx.stroke();
      if (!this.lite) { ctx.fillStyle = "#7a5a3a"; ctx.fillRect(r * 0.7, -r * 0.22, r * 0.08, r * 0.44); }
      ctx.fillStyle = "#c9ccd6"; ctx.beginPath(); ctx.moveTo(r * 0.95, -r * 0.09); ctx.lineTo(r * 1.75, -r * 0.09); ctx.lineTo(r * 1.85, 0); ctx.lineTo(r * 1.75, r * 0.09); ctx.lineTo(r * 0.95, r * 0.09); ctx.closePath(); ctx.fill();
      if (!this.lite) { ctx.strokeStyle = "#6b6f7a"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(r * 1.0, 0); ctx.lineTo(r * 1.7, 0); ctx.stroke(); }
      ctx.restore();
      ctx.strokeStyle = e.def.color; ctx.lineWidth = 2.2; ctx.beginPath(); ctx.moveTo(-r * 0.45, r * 0.1); ctx.lineTo(-r * 0.8, r * 0.45 + (wind ? -r * 0.3 : 0)); ctx.stroke(); // off arm
      // skull + jaw
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, -r * 0.35, r * 0.62, 0, TAU); ctx.fill(); ctx.strokeStyle = e.def.dark; ctx.lineWidth = 1.6; ctx.stroke();
      ctx.fillStyle = e.def.dark; ctx.fillRect(-r * 0.38, r * 0.12, r * 0.76, r * 0.26);
      ctx.fillStyle = e.def.color; ctx.fillRect(-r * 0.38, r * 0.12, r * 0.76, r * 0.09);
      ctx.fillStyle = e.def.dark; ctx.beginPath(); for (let i = -2; i <= 2; i++) ctx.rect(i * r * 0.15 - r * 0.03, r * 0.2, r * 0.06, r * 0.14); ctx.fill(); // teeth (one path)
      ctx.fillStyle = "#1a1a24"; ctx.beginPath(); ctx.ellipse(-r * 0.22, -r * 0.42, r * 0.17, r * 0.21, 0, 0, TAU); ctx.ellipse(r * 0.22, -r * 0.42, r * 0.17, r * 0.21, 0, 0, TAU); ctx.fill();
      const ec = strike || wind ? "#ff6b6b" : "#7fe3ff"; ctx.fillStyle = this.hexA(ec, 0.4); ctx.beginPath(); ctx.arc(r * 0.22 + lx * face, -r * 0.42 + ly, r * 0.2, 0, TAU); ctx.arc(-r * 0.22 + lx * face, -r * 0.42 + ly, r * 0.2, 0, TAU); ctx.fill(); // fake glow
      ctx.fillStyle = ec; ctx.beginPath(); ctx.arc(r * 0.22 + lx * face, -r * 0.42 + ly, r * 0.1, 0, TAU); ctx.arc(-r * 0.22 + lx * face, -r * 0.42 + ly, r * 0.1, 0, TAU); ctx.fill();
      void t;
    },
    shapeSpitter(ctx, e, r, lx, ly) {
      const charge = e.atkCd < 0.6 ? 1 - e.atkCd / 0.6 : 0, spit = e.atkAnim > 0, breathe = 1 + Math.sin(e.walk * 4) * 0.05;
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.ellipse(-r * 0.75, r * 0.45, r * 0.32, r * 0.22, 0.3, 0, TAU); ctx.ellipse(r * 0.75, r * 0.45, r * 0.32, r * 0.22, -0.3, 0, TAU); ctx.fill(); // haunches
      const g = this.grad("spitter:" + r.toFixed(1) + ":" + e.def.color, () => { const g = ctx.createRadialGradient(-r * 0.3, -r * 0.4, r * 0.1, 0, 0, r * 1.1); g.addColorStop(0, "#ffc46b"); g.addColorStop(1, e.def.color); return g; });
      ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(0, 0, r * 1.05 * breathe, r * 0.9 / breathe, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = e.def.dark; ctx.lineWidth = 2.4; ctx.stroke();
      if (!this.lite) { ctx.fillStyle = e.def.dark; ctx.beginPath(); for (const [wx, wy, wr] of [[-0.55, -0.35, 0.1], [0.6, -0.25, 0.08], [0.1, -0.7, 0.07], [-0.2, 0.5, 0.09]]) { ctx.moveTo(wx * r + wr * r, wy * r); ctx.arc(wx * r, wy * r, wr * r, 0, TAU); } ctx.fill(); } // warts (one path)
      // eyes: heavy lids
      for (const s of [-1, 1]) { ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(s * r * 0.42, -r * 0.45, r * 0.28, 0, TAU); ctx.fill(); if (!this.lite) { ctx.strokeStyle = e.def.dark; ctx.lineWidth = 1.2; ctx.stroke(); } ctx.fillStyle = "#1a1a24"; ctx.beginPath(); ctx.arc(s * r * 0.42 + lx, -r * 0.45 + ly, r * 0.14, 0, TAU); ctx.fill(); ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(s * r * 0.42 + lx - r * 0.05, -r * 0.45 + ly - r * 0.05, r * 0.05, 0, TAU); ctx.fill(); ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(s * r * 0.42, -r * 0.45, r * 0.28, Math.PI, TAU); ctx.fill(); ctx.fillStyle = e.def.dark; ctx.fillRect(s * r * 0.42 - r * 0.28, -r * 0.47, r * 0.56, r * 0.08); }
      // mouth: glows as the spit charges, opens on release
      ctx.fillStyle = "#3a1400"; ctx.beginPath(); ctx.ellipse(0, r * 0.18, r * (0.45 + charge * 0.15), r * (0.22 + (spit ? 0.2 : charge * 0.12)), 0, 0, TAU); ctx.fill();
      if (charge > 0.05 || spit) { const gc = spit ? "#c8ff5a" : "#ffb347"; ctx.fillStyle = this.hexA(gc, 0.35); ctx.beginPath(); ctx.ellipse(0, r * 0.2, r * 0.5 * (0.5 + charge), r * 0.26 * (0.5 + charge), 0, 0, TAU); ctx.fill(); ctx.fillStyle = gc; ctx.beginPath(); ctx.ellipse(0, r * 0.2, r * 0.26 * (0.5 + charge), r * 0.12 * (0.5 + charge), 0, 0, TAU); ctx.fill(); ctx.shadowBlur = 0; }
      ctx.strokeStyle = "#3a1400"; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(-r * 0.7, -r * 0.8); ctx.lineTo(-r * 0.25, -r * 0.68); ctx.moveTo(r * 0.7, -r * 0.8); ctx.lineTo(r * 0.25, -r * 0.68); ctx.stroke();
    },
    // a fist: rounded knuckle block with an iron band — used by brutes and the Doom Brute
    fist(ctx, x, y, R, color, dark) {
      this.rrect(ctx, x - R, y - R * 0.85, R * 2, R * 1.7, R * 0.55); ctx.fillStyle = color; ctx.fill(); ctx.strokeStyle = dark; ctx.lineWidth = 1.5; ctx.stroke();
      if (!this.lite) { ctx.fillStyle = "rgba(255,255,255,0.18)"; ctx.beginPath(); for (let i = -1; i <= 1; i++) { const kx = x + i * R * 0.55; ctx.moveTo(kx + R * 0.3, y - R * 0.45); ctx.arc(kx, y - R * 0.45, R * 0.3, 0, TAU); } ctx.fill(); } // knuckles (one path)
      ctx.fillStyle = "#55555f"; ctx.fillRect(x - R * 0.95, y + R * 0.15, R * 1.9, R * 0.28); // iron band
      if (!this.lite) { ctx.fillStyle = "#c9ccd6"; ctx.fillRect(x - R * 0.12, y + R * 0.12, R * 0.24, R * 0.34); } // rivet
    },
    shapeBrute(ctx, e, r, lx, ly, look) {
      const wind = e.wind > 0, strike = e.atkAnim > 0, walk = Math.sin(e.walk * 6), face = Math.cos(look) >= 0 ? 1 : -1;
      const raise = wind ? 1 - e.wind / (e.def.atk ? e.def.atk.windup : 0.45) : 0; // 0 → 1 during the windup
      ctx.scale(face, 1);
      if (wind) { ctx.translate(0, raise * r * 0.08); ctx.scale(1 - raise * 0.04, 1 + raise * 0.05); }
      // feet
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.ellipse(-r * 0.55, r * 0.8 + walk * r * 0.08 * (wind || strike ? 0 : 1), r * 0.32, r * 0.18, 0, 0, TAU); ctx.ellipse(r * 0.55, r * 0.8 - walk * r * 0.08 * (wind || strike ? 0 : 1), r * 0.32, r * 0.18, 0, 0, TAU); ctx.fill();
      // torso
      const g = this.grad("brute:" + r.toFixed(1) + ":" + e.def.color, () => { const g = ctx.createRadialGradient(-r * 0.3, -r * 0.4, r * 0.1, 0, 0, r * 1.1); g.addColorStop(0, "#ff8d6a"); g.addColorStop(0.6, e.def.color); g.addColorStop(1, "#c43a28"); return g; });
      ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(0, 0, r * 1.02, r * 0.95, 0, 0, TAU); ctx.fill(); ctx.strokeStyle = e.def.dark; ctx.lineWidth = 2.6; ctx.stroke();
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.ellipse(0, r * 0.4, r * 0.66, r * 0.4, 0, 0, TAU); ctx.fill(); // belly
      ctx.fillStyle = "#3a3a44"; ctx.beginPath(); ctx.ellipse(-r * 0.82, -r * 0.4, r * 0.36, r * 0.24, 0.45, 0, TAU); ctx.ellipse(r * 0.82, -r * 0.4, r * 0.36, r * 0.24, -0.45, 0, TAU); ctx.fill(); // iron plates
      ctx.fillStyle = "#c9ccd6"; ctx.beginPath(); for (const s of [-1, 1]) { ctx.moveTo(s * r * 0.95, -r * 0.58); ctx.lineTo(s * r * 1.18, -r * 1.0); ctx.lineTo(s * r * 0.72, -r * 0.72); ctx.closePath(); } ctx.fill(); // spikes (one path)
      // arms → fists (knuckle-walk → raised beside the head → slam down)
      const fy = wind ? r * (0.45 - raise * 1.5) : strike ? r * 0.72 : r * 0.45 + walk * r * 0.12 * (wind || strike ? 0 : 1);
      const fx = wind ? r * (1.05 + raise * 0.05) : strike ? r * 0.9 : r * 1.02;
      ctx.strokeStyle = e.def.color; ctx.lineWidth = r * 0.34; ctx.lineCap = "round"; ctx.lineJoin = "round";
      const fistOff = (s) => (s > 0 ? 1 : -1) * walk * r * 0.12 * (wind || strike ? 0 : 1);
      const arm = () => { ctx.beginPath(); for (const s of [-1, 1]) { const ex = s * (fx + r * 0.22), ey = fy - r * 0.5 + fistOff(s) * 0.5; ctx.moveTo(s * r * 0.7, -r * 0.15); ctx.lineTo(ex, ey); ctx.lineTo(s * fx, fy + fistOff(s)); } ctx.stroke(); }; // both arms, one path
      arm();
      if (!this.lite) { ctx.strokeStyle = e.def.dark; ctx.lineWidth = 1.2; arm(); }
      for (const s of [-1, 1]) this.fist(ctx, s * fx, fy + fistOff(s), r * 0.38, e.def.dark, "#2a0a05");
      // head (in front): low between the shoulders, tusks, angry brows
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, -r * 0.42, r * 0.48, 0, TAU); ctx.fill(); ctx.strokeStyle = e.def.dark; ctx.lineWidth = 2; ctx.stroke();
      ctx.fillStyle = "#f3e7c9"; ctx.beginPath(); ctx.moveTo(-r * 0.3, -r * 0.2); ctx.lineTo(-r * 0.44, r * 0.06); ctx.lineTo(-r * 0.18, -r * 0.16); ctx.closePath(); ctx.moveTo(r * 0.3, -r * 0.2); ctx.lineTo(r * 0.44, r * 0.06); ctx.lineTo(r * 0.18, -r * 0.16); ctx.closePath(); ctx.fill(); // tusks (one path)
      this.eyes(ctx, -r * 0.2, r * 0.2, -r * 0.48, r * 0.19, "#ff3b1f", lx * face, ly, wind || strike ? 10 : 5);
      ctx.strokeStyle = "#2a0a05"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-r * 0.38, -r * 0.74); ctx.lineTo(-r * 0.08, -r * 0.6); ctx.moveTo(r * 0.38, -r * 0.74); ctx.lineTo(r * 0.08, -r * 0.6); ctx.stroke();
      ctx.fillStyle = "#2a0a05"; ctx.fillRect(-r * 0.28, -r * 0.3, r * 0.56, r * 0.12);
      if (!this.lite) { ctx.fillStyle = "#fff"; ctx.fillRect(-r * 0.18, -r * 0.3, r * 0.36, r * 0.1); } // teeth
    },
    shapeGhost(ctx, e, r, lx, ly, t) {
      ctx.globalAlpha *= 0.9 + Math.sin(t * 4 + e.phase) * 0.06;
      const bob = Math.sin(t * 3 + e.phase) * 2;
      ctx.translate(0, bob - r * 0.15);
      // (the body is pale: the cyan rim glow in drawEnemies carries the "ghost" colour — no aura disc, which read as a circle around it)
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, -r * 0.1, r, Math.PI, 0);
      const waves = 4; for (let i = 0; i <= waves; i++) { const x = r - (i / waves) * r * 2; const y = r * 0.75 + Math.sin(t * 8 + i * 1.5 + e.phase) * r * 0.12; ctx.lineTo(x, y); }
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = this.hexA("#4fb8ff", 0.35); ctx.lineWidth = 6; ctx.stroke(); ctx.strokeStyle = "#4fb8ff"; ctx.lineWidth = 2; ctx.stroke(); // rim + fake glow
      ctx.fillStyle = "#17324a"; ctx.beginPath(); ctx.ellipse(-r * 0.35, -r * 0.2, r * 0.19, r * 0.3, 0, 0, TAU); ctx.ellipse(r * 0.35, -r * 0.2, r * 0.19, r * 0.3, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(-r * 0.35 + lx, -r * 0.2 + ly, r * 0.09, 0, TAU); ctx.arc(r * 0.35 + lx, -r * 0.2 + ly, r * 0.09, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.ellipse(lx * 2, r * 0.25 + ly, r * 0.16, r * 0.2, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.ellipse(lx * 2, r * 0.3 + ly, r * 0.1, r * 0.1, 0, 0, TAU); ctx.fill();
      // little arms reaching toward the player
      ctx.strokeStyle = e.def.color; ctx.lineWidth = 3.2; ctx.lineCap = "round";
      const armP = () => { ctx.beginPath(); for (const sgn of [-1, 1]) { ctx.moveTo(sgn * r * 0.8, r * 0.1); ctx.quadraticCurveTo(sgn * r * 1.25, r * 0.05 + ly * 2, sgn * r * 1.15 + lx * 3, r * 0.45 + ly * 3); } };
      armP(); ctx.stroke(); ctx.strokeStyle = "#4fb8ff"; ctx.lineWidth = 1; armP(); ctx.stroke(); // arms + rim light, one path each
      ctx.lineWidth = 1.6; ctx.beginPath(); for (const sgn of [-1, 1]) for (let i = -1; i <= 1; i++) { ctx.moveTo(sgn * r * 1.15 + lx * 3, r * 0.45 + ly * 3); ctx.lineTo(sgn * r * 1.15 + lx * 3 + i * r * 0.1, r * 0.45 + ly * 3 + r * 0.18); } ctx.stroke(); // fingers (one path) // fingers
      ctx.lineWidth = 3;
      if (!this.lite) { ctx.fillStyle = "rgba(255,255,255,0.35)"; ctx.beginPath(); ctx.ellipse(-r * 0.3, -r * 0.6, r * 0.3, r * 0.15, -0.4, 0, TAU); ctx.fill(); }
      ctx.translate(0, -(bob - r * 0.15));
    },
    shapeDeath(ctx, e, r, t) {
      const g = ctx.createRadialGradient(0, 0, r * 0.2, 0, 0, r * 1.1); g.addColorStop(0, "#2a2436"); g.addColorStop(1, "#050308");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
      ctx.fillStyle = "#0a0610"; ctx.beginPath(); ctx.ellipse(0, r * 0.05, r * 0.55, r * 0.7, 0, 0, TAU); ctx.fill();
      const de = r * 0.1 + Math.sin(t * 10) * r * 0.02; ctx.fillStyle = this.hexA("#ff2d2d", 0.35); ctx.beginPath(); ctx.arc(-r * 0.22, -r * 0.1, de * 2.1, 0, TAU); ctx.arc(r * 0.22, -r * 0.1, de * 2.1, 0, TAU); ctx.fill();
      ctx.fillStyle = "#ff2d2d"; ctx.beginPath(); ctx.arc(-r * 0.22, -r * 0.1, de, 0, TAU); ctx.arc(r * 0.22, -r * 0.1, de, 0, TAU); ctx.fill();
      ctx.strokeStyle = "#5a4a3a"; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(r * 0.9, -r * 1.8); ctx.lineTo(r * 0.9, r * 0.8); ctx.stroke();
      ctx.strokeStyle = "#d8dde8"; ctx.lineWidth = 5; ctx.beginPath(); ctx.arc(r * 0.2, -r * 1.6, r * 0.8, -0.4, Math.PI * 0.9); ctx.stroke();
    },

    // ------------------------------------------------------------ bosses (one painter per brain)
    drawBoss(ctx, e, r, look, lx, ly, t) {
      const ai = e.ai, face = Math.cos(look) >= 0 ? 1 : -1;
      if (e.type === "boss_slime") this.bossSlime(ctx, e, r, ai, lx, ly, t);
      else if (e.type === "boss_bone") this.bossBone(ctx, e, r, ai, lx, ly, face, t);
      else this.bossDoom(ctx, e, r, ai, lx, ly, face, t);
    },
    bossSlime(ctx, e, r, ai, lx, ly, t) {
      const hop = Math.abs(Math.sin(e.walk * 3.2)) * r * 0.22, sq = 1 + Math.sin(e.walk * 5) * 0.05, cast = ai.cast > 0;
      ctx.translate(0, -hop);
      ctx.scale(1 / sq * (cast ? 1.06 : 1), sq * (cast ? 0.94 : 1));
      const g = ctx.createRadialGradient(-r * 0.35, -r * 0.6, r * 0.1, 0, 0, r * 1.15); g.addColorStop(0, "#9af06a"); g.addColorStop(0.4, e.def.color); g.addColorStop(1, e.def.dark);
      ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(0, 0, r, r * 0.9, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = e.def.dark; ctx.lineWidth = 2.5; ctx.stroke();
      ctx.fillStyle = "rgba(255,255,255,0.16)"; for (const [bx, by, br] of [[0.4, 0.2, 0.14], [-0.15, 0.45, 0.1], [0.15, -0.1, 0.07], [-0.5, 0.1, 0.08]]) { ctx.beginPath(); ctx.arc(bx * r, by * r, br * r, 0, TAU); ctx.fill(); }
      ctx.fillStyle = "rgba(0,0,0,0.22)"; ctx.beginPath(); ctx.ellipse(0, r * 0.55, r * 0.7, r * 0.3, 0, 0, TAU); ctx.fill(); // heavy base
      ctx.fillStyle = "rgba(255,255,255,0.35)"; ctx.beginPath(); ctx.ellipse(-r * 0.4, -r * 0.55, r * 0.3, r * 0.14, -0.5, 0, TAU); ctx.fill();
      // drips
      ctx.fillStyle = e.def.color; for (const [dx, dy, dr] of [[-0.85, 0.55, 0.1], [0.9, 0.4, 0.08], [0.6, 0.75, 0.07]]) { ctx.beginPath(); ctx.arc(dx * r, dy * r + Math.sin(t * 3 + dx * 9) * r * 0.04, dr * r, 0, TAU); ctx.fill(); }
      // eyes (red, tracking) + angry brows
      this.eyes(ctx, -r * 0.34, r * 0.34, -r * 0.18, r * 0.2, "#ff3b3b", lx * 1.6, ly * 1.6, 10);
      ctx.strokeStyle = e.def.dark; ctx.lineWidth = r * 0.09; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-r * 0.56, -r * 0.5); ctx.lineTo(-r * 0.18, -r * 0.36); ctx.moveTo(r * 0.56, -r * 0.5); ctx.lineTo(r * 0.18, -r * 0.36); ctx.stroke();
      // mouth: grin with teeth, wide open when spitting
      ctx.fillStyle = "#102010"; ctx.beginPath();
      if (cast) ctx.ellipse(0, r * 0.3, r * 0.42, r * 0.3, 0, 0, TAU); else ctx.arc(0, r * 0.22, r * 0.42, 0.15, Math.PI - 0.15);
      ctx.fill();
      ctx.fillStyle = "#f4ffe8"; for (let i = -1; i <= 1; i += 2) { ctx.beginPath(); ctx.moveTo(i * r * 0.26 - r * 0.07, r * (cast ? 0.08 : 0.28)); ctx.lineTo(i * r * 0.26 + r * 0.07, r * (cast ? 0.08 : 0.28)); ctx.lineTo(i * r * 0.26, r * (cast ? 0.3 : 0.5)); ctx.closePath(); ctx.fill(); }
      if (ai.enraged) { ctx.strokeStyle = "rgba(255,80,60,0.6)"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, 0, r * 1.12 + Math.sin(t * 8) * 2, 0, TAU); ctx.stroke(); }
      // crown
      ctx.save(); ctx.translate(r * 0.05, -r * 0.78); ctx.rotate(-0.12 + Math.sin(e.walk * 5) * 0.04);
      ctx.fillStyle = "#ffc93c"; ctx.beginPath(); ctx.moveTo(-r * 0.42, 0); ctx.lineTo(-r * 0.42, -r * 0.42); ctx.lineTo(-r * 0.18, -r * 0.2); ctx.lineTo(0, -r * 0.5); ctx.lineTo(r * 0.18, -r * 0.2); ctx.lineTo(r * 0.42, -r * 0.42); ctx.lineTo(r * 0.42, 0); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "#b8860b"; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.fillStyle = "#ff3b6b"; ctx.beginPath(); ctx.arc(0, -r * 0.14, r * 0.07, 0, TAU); ctx.fill(); ctx.fillStyle = "#4ad0ff"; ctx.beginPath(); ctx.arc(-r * 0.28, -r * 0.1, r * 0.05, 0, TAU); ctx.arc(r * 0.28, -r * 0.1, r * 0.05, 0, TAU); ctx.fill();
      ctx.restore();
    },
    bossBone(ctx, e, r, ai, lx, ly, face, t) {
      const bob = Math.sin(t * 2) * 4, cast = ai.cast > 0, rage = ai.enraged, glow = rage ? "#ff7a3b" : "#9dff57";
      // ground glow + cloak
      ctx.fillStyle = rage ? "rgba(255,90,40,0.22)" : "rgba(157,255,87,0.18)"; ctx.beginPath(); ctx.ellipse(0, r * 0.85, r * (1.1 + Math.sin(t * 3) * 0.08), r * 0.32, 0, 0, TAU); ctx.fill();
      ctx.translate(0, bob - r * 0.1);
      ctx.fillStyle = rage ? "#3a1030" : "#241a3a"; ctx.beginPath(); ctx.moveTo(-r * 0.55, -r * 0.35); ctx.lineTo(r * 0.55, -r * 0.35); ctx.lineTo(r * 0.95, r * 0.85);
      for (let i = 0; i <= 5; i++) { const x = r * 0.95 - (i / 5) * r * 1.9; const y = r * 0.85 + (i % 2 ? r * 0.18 : 0) + Math.sin(t * 4 + i) * r * 0.04; ctx.lineTo(x, y); }
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = rage ? "#7a2a5a" : "#4a3a7a"; ctx.lineWidth = 2; ctx.stroke();
      ctx.fillStyle = "rgba(255,255,255,0.08)"; ctx.beginPath(); ctx.moveTo(-r * 0.2, -r * 0.3); ctx.lineTo(r * 0.2, -r * 0.3); ctx.lineTo(0, r * 0.6); ctx.closePath(); ctx.fill();
      // skeletal arms (raised when casting), one holding a staff with a glowing orb
      ctx.strokeStyle = e.def.color; ctx.lineWidth = r * 0.1; ctx.lineCap = "round";
      const armY = cast ? -r * 1.15 : -r * 0.2;
      ctx.beginPath(); ctx.moveTo(-r * 0.5, -r * 0.25); ctx.lineTo(-r * 0.95, armY + Math.sin(t * 6) * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(r * 0.5, -r * 0.25); ctx.lineTo(r * 0.95, armY); ctx.stroke();
      ctx.save(); ctx.translate(r * 0.95, armY); ctx.strokeStyle = "#5a4632"; ctx.lineWidth = r * 0.07; ctx.beginPath(); ctx.moveTo(0, r * 1.1); ctx.lineTo(0, -r * 0.35); ctx.stroke();
      ctx.fillStyle = glow; ctx.shadowColor = glow; ctx.shadowBlur = cast ? 22 : 12; ctx.beginPath(); ctx.arc(0, -r * 0.45, r * (0.14 + (cast ? 0.06 : 0) + Math.sin(t * 9) * 0.015), 0, TAU); ctx.fill(); ctx.shadowBlur = 0; ctx.restore();
      // skull: cranium, cheekbones, jaw with teeth
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, -r * 0.62, r * 0.6, 0, TAU); ctx.fill();
      ctx.fillStyle = e.def.dark; ctx.beginPath(); ctx.moveTo(-r * 0.42, -r * 0.3); ctx.lineTo(r * 0.42, -r * 0.3); ctx.lineTo(r * 0.28, -r * 0.05); ctx.lineTo(-r * 0.28, -r * 0.05); ctx.closePath(); ctx.fill();
      ctx.fillStyle = e.def.color; ctx.fillRect(-r * 0.3, -r * 0.12, r * 0.6, r * 0.12);
      ctx.fillStyle = e.def.dark; for (let i = -2; i <= 2; i++) ctx.fillRect(i * r * 0.12 - r * 0.025, -r * 0.12, r * 0.05, r * 0.1);
      ctx.fillStyle = "#141420"; ctx.beginPath(); ctx.ellipse(-r * 0.23 * face, -r * 0.68, r * 0.17, r * 0.2, 0, 0, TAU); ctx.ellipse(r * 0.23 * face, -r * 0.68, r * 0.17, r * 0.2, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = glow; ctx.shadowColor = glow; ctx.shadowBlur = 14; ctx.beginPath(); ctx.arc(r * 0.23 * face + lx, -r * 0.68 + ly, r * 0.08, 0, TAU); ctx.arc(-r * 0.23 * face + lx, -r * 0.68 + ly, r * 0.08, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
      ctx.fillStyle = "#141420"; ctx.beginPath(); ctx.moveTo(-r * 0.06, -r * 0.5); ctx.lineTo(r * 0.06, -r * 0.5); ctx.lineTo(0, -r * 0.36); ctx.closePath(); ctx.fill();
      // bone crown
      ctx.fillStyle = "#e6e6e6"; ctx.strokeStyle = e.def.dark; ctx.lineWidth = 1.2;
      for (let i = -2; i <= 2; i++) { ctx.beginPath(); ctx.moveTo(i * r * 0.22 - r * 0.08, -r * 1.1); ctx.lineTo(i * r * 0.22, -r * (i % 2 ? 1.3 : 1.5)); ctx.lineTo(i * r * 0.22 + r * 0.08, -r * 1.1); ctx.closePath(); ctx.fill(); ctx.stroke(); }
      ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(0, -r * 1.12, r * 0.06, 0, TAU); ctx.fill();
      if (rage) { ctx.strokeStyle = "rgba(255,90,40,0.5)"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, -r * 0.4, r * 1.2 + Math.sin(t * 8) * 2, 0, TAU); ctx.stroke(); }
    },
    bossDoom(ctx, e, r, ai, lx, ly, face, t) {
      const st = ai.state, windup = st === "windup", charging = st === "charge", recover = st === "recover", rage = ai.enraged, cast = ai.cast > 0;
      const lava = rage ? "#ff5a1a" : "#ff9f43", pulse = 0.6 + 0.4 * Math.sin(t * (rage ? 10 : 4)), dark = e.def.dark;
      if (windup) ctx.translate((Math.random() - 0.5) * 3, (Math.random() - 0.5) * 2); // straining against the dash
      ctx.scale(face, 1);
      if (charging) ctx.scale(1.1, 0.94); else if (recover) ctx.scale(1.03, 0.92); else if (windup) { ctx.rotate(0.1); ctx.scale(0.97, 1.03); }
      if (rage) { ctx.strokeStyle = `rgba(255,80,40,${0.35 + 0.2 * Math.sin(t * 6)})`; ctx.lineWidth = 4; ctx.beginPath(); ctx.arc(0, -r * 0.1, r * 1.22, 0, TAU); ctx.stroke(); }
      // feet
      ctx.fillStyle = "#2a1210"; ctx.beginPath(); ctx.ellipse(-r * 0.58, r * 0.85, r * 0.38, r * 0.2, 0, 0, TAU); ctx.ellipse(r * 0.58, r * 0.85, r * 0.38, r * 0.2, 0, 0, TAU); ctx.fill();
      // torso: broad shoulders, narrow waist
      const g = ctx.createRadialGradient(-r * 0.35, -r * 0.5, r * 0.1, 0, 0, r * 1.2); g.addColorStop(0, "#ea6a52"); g.addColorStop(0.55, e.def.color); g.addColorStop(1, dark);
      ctx.fillStyle = g; ctx.beginPath();
      ctx.moveTo(-r * 1.1, -r * 0.5); ctx.quadraticCurveTo(-r * 1.2, r * 0.25, -r * 0.78, r * 0.72); ctx.quadraticCurveTo(0, r * 1.0, r * 0.78, r * 0.72); ctx.quadraticCurveTo(r * 1.2, r * 0.25, r * 1.1, -r * 0.5);
      ctx.quadraticCurveTo(r * 0.95, -r * 1.0, 0, -r * 1.0); ctx.quadraticCurveTo(-r * 0.95, -r * 1.0, -r * 1.1, -r * 0.5); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "#2a0a06"; ctx.lineWidth = 2.5; ctx.stroke();
      ctx.fillStyle = "rgba(42,10,6,0.45)"; ctx.beginPath(); ctx.ellipse(0, r * 0.5, r * 0.62, r * 0.4, 0, 0, TAU); ctx.fill(); // belly plate
      // lava cracks (pulse; flare while casting / enraged)
      ctx.strokeStyle = lava; ctx.lineWidth = 2.4; ctx.lineCap = "round"; ctx.shadowColor = lava; ctx.shadowBlur = 5 * pulse + (cast || windup ? 8 : 0); ctx.globalAlpha *= 0.65 + 0.35 * pulse;
      ctx.beginPath(); ctx.moveTo(-r * 0.12, -r * 0.55); ctx.lineTo(r * 0.08, -r * 0.2); ctx.lineTo(-r * 0.06, r * 0.15); ctx.lineTo(r * 0.18, r * 0.5); ctx.lineTo(r * 0.05, r * 0.8);
      ctx.moveTo(-r * 0.7, r * 0.05); ctx.lineTo(-r * 0.45, r * 0.3); ctx.lineTo(-r * 0.6, r * 0.62); ctx.moveTo(r * 0.65, -r * 0.15); ctx.lineTo(r * 0.5, r * 0.1); ctx.lineTo(r * 0.72, r * 0.35); ctx.stroke(); ctx.shadowBlur = 0; ctx.globalAlpha /= 0.65 + 0.35 * pulse;
      // iron shoulder plates + spikes
      ctx.fillStyle = "#2b2b33"; ctx.beginPath(); ctx.ellipse(-r * 0.95, -r * 0.55, r * 0.42, r * 0.3, 0.5, 0, TAU); ctx.ellipse(r * 0.95, -r * 0.55, r * 0.42, r * 0.3, -0.5, 0, TAU); ctx.fill();
      ctx.strokeStyle = "#6a6a75"; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.fillStyle = "#c9ccd6"; for (const s of [-1, 1]) { ctx.beginPath(); ctx.moveTo(s * r * 1.12, -r * 0.78); ctx.lineTo(s * r * 1.42, -r * 1.3); ctx.lineTo(s * r * 0.88, -r * 0.92); ctx.closePath(); ctx.fill(); }
      // arms → fists: knuckle-walk · pulled back for the charge · trailing in the dash · raised beside the head to cast · on the ground when spent
      const fy = cast ? -r * 1.25 : charging ? r * 0.25 : recover ? r * 0.85 : windup ? r * 0.2 : r * 0.5 + Math.sin(e.walk * 5) * r * 0.1;
      const fx = cast ? r * 1.05 : charging ? r * 1.3 : recover ? r * 1.1 : windup ? r * 0.9 : r * 1.08;
      ctx.strokeStyle = e.def.color; ctx.lineWidth = r * 0.36; ctx.lineCap = "round"; ctx.lineJoin = "round";
      const elbowY = cast ? -r * 1.5 : charging ? -r * 0.2 : recover ? r * 0.2 : windup ? -r * 0.35 : 0;
      const arm = (s) => { ctx.beginPath(); ctx.moveTo(s * r * 0.85, -r * 0.4); ctx.lineTo(s * (fx + r * 0.25), elbowY); ctx.lineTo(s * fx, fy); ctx.stroke(); };
      for (const s of [-1, 1]) arm(s);
      ctx.strokeStyle = "#2a0a06"; ctx.lineWidth = 1.3; for (const s of [-1, 1]) arm(s);
      for (const s of [-1, 1]) this.fist(ctx, s * fx, fy, r * 0.4, dark, "#2a0a06");
      // head in front: horned helm, lava eyes, tusks, jaw
      ctx.fillStyle = e.def.color; ctx.beginPath(); ctx.arc(0, -r * 0.42, r * 0.46, 0, TAU); ctx.fill(); ctx.strokeStyle = "#2a0a06"; ctx.lineWidth = 1.5; ctx.stroke();
      ctx.fillStyle = "#2b2b33"; ctx.beginPath(); ctx.arc(0, -r * 0.5, r * 0.48, Math.PI * 1.05, TAU * 0.975); ctx.closePath(); ctx.fill(); // helm
      ctx.fillStyle = "#6a6a75"; ctx.fillRect(-r * 0.06, -r * 1.02, r * 0.12, r * 0.3); // helm ridge
      ctx.strokeStyle = "#e8e0c8"; ctx.lineWidth = r * 0.13; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(-r * 0.38, -r * 0.78); ctx.quadraticCurveTo(-r * 0.9, -r * 1.0, -r * 0.78, -r * 1.5); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(r * 0.38, -r * 0.78); ctx.quadraticCurveTo(r * 0.9, -r * 1.0, r * 0.78, -r * 1.5); ctx.stroke();
      ctx.fillStyle = "#2a0a05"; ctx.beginPath(); ctx.ellipse(-r * 0.2, -r * 0.4, r * 0.15, r * 0.1, 0, 0, TAU); ctx.ellipse(r * 0.2, -r * 0.4, r * 0.15, r * 0.1, 0, 0, TAU); ctx.fill(); // sockets
      ctx.fillStyle = lava; ctx.shadowColor = lava; ctx.shadowBlur = windup || charging || cast ? 16 : 8;
      ctx.beginPath(); ctx.ellipse(-r * 0.2 + lx * face, -r * 0.4 + ly, r * 0.1, r * 0.07, 0, 0, TAU); ctx.ellipse(r * 0.2 + lx * face, -r * 0.4 + ly, r * 0.1, r * 0.07, 0, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
      ctx.fillStyle = "#2a0a05"; ctx.fillRect(-r * 0.3, -r * 0.24, r * 0.6, r * 0.14); // jaw
      ctx.fillStyle = "#f3e7c9"; for (let i = -2; i <= 2; i++) ctx.fillRect(i * r * 0.12 - r * 0.035, -r * 0.24, r * 0.07, r * 0.1);
      ctx.beginPath(); ctx.moveTo(-r * 0.3, -r * 0.12); ctx.lineTo(-r * 0.44, r * 0.14); ctx.lineTo(-r * 0.2, -r * 0.06); ctx.closePath(); ctx.fill(); // tusks
      ctx.beginPath(); ctx.moveTo(r * 0.3, -r * 0.12); ctx.lineTo(r * 0.44, r * 0.14); ctx.lineTo(r * 0.2, -r * 0.06); ctx.closePath(); ctx.fill();
      if (charging) { ctx.strokeStyle = "rgba(255,160,100,0.45)"; ctx.lineWidth = 3; for (let i = -1; i <= 1; i++) { ctx.beginPath(); ctx.moveTo(-r * 1.3, i * r * 0.45 - r * 0.2); ctx.lineTo(-r * 2.4, i * r * 0.6 - r * 0.2); ctx.stroke(); } }
    },

    // ------------------------------------------------------------ ground hazards & telegraphs (drawn under everything that stands on the ground)
    drawHazards(ctx, G) {
      const t = this.t;
      for (const h of G.hazards) {
        const k = Math.max(0, Math.min(1, h.t / h.delay)), after = h.hit ? 1 - Math.min(1, (h.t - h.delay) / h.life) : 0;
        const col = h.kind === "slam" ? "#ff6b3b" : "#ff9f43";
        if (!h.hit) {
          ctx.globalAlpha = 0.07 + 0.04 * Math.sin(t * 18); ctx.fillStyle = col; ctx.beginPath(); ctx.arc(h.x, h.y, h.r, 0, TAU); ctx.fill();
          ctx.globalAlpha = 0.22 + 0.2 * k; ctx.beginPath(); ctx.moveTo(h.x, h.y); ctx.arc(h.x, h.y, h.r, -Math.PI / 2, -Math.PI / 2 + TAU * k); ctx.closePath(); ctx.fill(); // fills up (and darkens) as the timer runs
          ctx.globalAlpha = 0.9; ctx.strokeStyle = col; ctx.lineWidth = 3; ctx.shadowColor = col; ctx.shadowBlur = 8; ctx.beginPath(); ctx.arc(h.x, h.y, h.r, 0, TAU); ctx.stroke(); ctx.shadowBlur = 0;
          ctx.globalAlpha = 0.95; ctx.strokeStyle = "#fff1c4"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(h.x, h.y, h.r * (1 - k) + 6, 0, TAU); ctx.stroke(); // closing ring: the bright "get out" cue
          if (h.kind === "meteor") { // the falling rock, descending toward impact
            const fy = -260 * (1 - k); ctx.globalAlpha = 0.9; ctx.fillStyle = "#ffd166"; ctx.shadowColor = "#ff9f43"; ctx.shadowBlur = 14; ctx.beginPath(); ctx.arc(h.x, h.y + fy, 7, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
            ctx.strokeStyle = "rgba(255,160,80,0.5)"; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(h.x, h.y + fy); ctx.lineTo(h.x + 6, h.y + fy - 40); ctx.stroke();
          }
        } else {
          ctx.globalAlpha = after * 0.55; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(h.x, h.y, h.r * (0.6 + 0.4 * (1 - after)), 0, TAU); ctx.fill();
          ctx.globalAlpha = after; ctx.fillStyle = "#fff3c4"; ctx.beginPath(); ctx.arc(h.x, h.y, h.r * 0.3 * after, 0, TAU); ctx.fill();
        }
        ctx.globalAlpha = 1;
      }
      // Doom Brute charge lane: a red lane along the locked dash direction during the windup
      for (const e of G.enemies) {
        if (!e.ai || e.ai.state !== "windup") continue;
        const k = Math.min(1, e.ai.t2 / 0.7), len = e.ai.chargeLen, w = e.r * 1.3, nx = -e.ai.dirY, ny = e.ai.dirX;
        ctx.globalAlpha = 0.12 + 0.12 * k + 0.05 * Math.sin(t * 20); ctx.fillStyle = "#ff4d4d";
        ctx.beginPath(); ctx.moveTo(e.x + nx * w, e.y + ny * w); ctx.lineTo(e.x + e.ai.dirX * len + nx * w, e.y + e.ai.dirY * len + ny * w); ctx.lineTo(e.x + e.ai.dirX * len - nx * w, e.y + e.ai.dirY * len - ny * w); ctx.lineTo(e.x - nx * w, e.y - ny * w); ctx.closePath(); ctx.fill();
        ctx.globalAlpha = 0.55 + 0.35 * k; ctx.strokeStyle = "#ffb3ad"; ctx.lineWidth = 3; ctx.shadowColor = "#ff4d4d"; ctx.shadowBlur = 6; ctx.setLineDash([10, 8]); ctx.lineDashOffset = -t * 90; ctx.beginPath(); ctx.moveTo(e.x, e.y); ctx.lineTo(e.x + e.ai.dirX * len, e.y + e.ai.dirY * len); ctx.stroke(); ctx.setLineDash([]); ctx.shadowBlur = 0;
        const ex = e.x + e.ai.dirX * len, ey = e.y + e.ai.dirY * len, a = Math.atan2(e.ai.dirY, e.ai.dirX);
        ctx.fillStyle = "#ff8a80"; ctx.beginPath(); ctx.moveTo(ex + Math.cos(a) * 14, ey + Math.sin(a) * 14); ctx.lineTo(ex + Math.cos(a + 2.5) * 16, ey + Math.sin(a + 2.5) * 16); ctx.lineTo(ex + Math.cos(a - 2.5) * 16, ey + Math.sin(a - 2.5) * 16); ctx.closePath(); ctx.fill();
        ctx.globalAlpha = 1;
      }
    },

    // Friendly troops of the minion weapons: the Slime King's subjects (Royal Brood) are little mint slimes with a gold crown —
    // a colour no enemy wears — that hop at their target, squash when they bite, and shrink away when their time is up (one cached
    // gradient per size); the Reaper's skeletons (Raise Dead) are drawn by drawSkeletonMinion.
    drawMinions(ctx, G, L, T, Rr, B) {
      for (const m of G.minions) {
        if (m.dead || m.x < L - 40 || m.x > Rr + 40 || m.y < T - 40 || m.y > B + 40) continue;
        if (m.skin === "skeleton") { this.drawSkeletonMinion(ctx, m); continue; }
        const r = m.r, u = m.hopT / 0.5, hopH = Math.abs(Math.sin(Math.PI * u)) * r * 0.7, fade = Math.min(1, m.life / 0.6), sc = Math.min(1, m.age / 0.2) * (1 + m.squish * 0.22);
        const col = m.big ? "#8fffd6" : "#6ff0c0", dark = m.big ? "#1b7d6a" : "#1e8a66";
        ctx.save(); ctx.translate(m.x, m.y); ctx.globalAlpha = fade;
        ctx.fillStyle = "rgba(0,0,0,0.35)"; ctx.beginPath(); ctx.ellipse(0, r * 0.85, r * 0.9 * (1 - hopH / (r * 3)), r * 0.3 * (1 - hopH / (r * 3)), 0, 0, TAU); ctx.fill();
        ctx.translate(0, -hopH); ctx.scale(sc, 2 - sc);
        const g = this.grad("minion:" + r.toFixed(1) + ":" + col, () => { const g = ctx.createRadialGradient(-r * 0.3, -r * 0.5, r * 0.1, 0, 0, r * 1.1); g.addColorStop(0, "#d8fff4"); g.addColorStop(0.45, col); g.addColorStop(1, dark); return g; });
        ctx.fillStyle = g; ctx.strokeStyle = dark; ctx.lineWidth = 2; ctx.beginPath(); ctx.ellipse(0, 0, r, r * 0.86, 0, 0, TAU); ctx.fill(); ctx.stroke();
        if (!this.lite) { ctx.fillStyle = "rgba(255,255,255,0.5)"; ctx.beginPath(); ctx.ellipse(-r * 0.38, -r * 0.5, r * 0.3, r * 0.16, -0.5, 0, TAU); ctx.fill(); }
        const tg = m.target && !m.target.dead ? m.target : null, lx = tg ? (tg.x - m.x) : m.face * 20, ly = tg ? (tg.y - m.y) : 0, ll = Math.hypot(lx, ly) || 1;
        this.eyes(ctx, -r * 0.32, r * 0.32, -r * 0.12, r * 0.24, dark, (lx / ll) * 1.4, (ly / ll) * 1.4, 0);
        ctx.strokeStyle = dark; ctx.lineWidth = 1.6; ctx.beginPath(); if (m.squish > 0.4) ctx.ellipse(0, r * 0.3, r * 0.2, r * 0.14, 0, 0, TAU); else ctx.arc(0, r * 0.22, r * 0.2, 0.3, Math.PI - 0.3); ctx.stroke();
        const cs = m.big ? 1.3 : 1; ctx.fillStyle = "#ffc93c"; ctx.strokeStyle = "#a66a00"; ctx.lineWidth = 1; ctx.beginPath(); // the crown: these are HIS
        ctx.moveTo(-r * 0.42 * cs, -r * 0.76); ctx.lineTo(-r * 0.42 * cs, -r * 1.14 * cs); ctx.lineTo(-r * 0.14 * cs, -r * 0.94); ctx.lineTo(0, -r * 1.26 * cs); ctx.lineTo(r * 0.14 * cs, -r * 0.94); ctx.lineTo(r * 0.42 * cs, -r * 1.14 * cs); ctx.lineTo(r * 0.42 * cs, -r * 0.76); ctx.closePath(); ctx.fill(); ctx.stroke();
        if (m.big) { ctx.fillStyle = "#ff4d6d"; ctx.beginPath(); ctx.arc(0, -r * 0.9, r * 0.1, 0, TAU); ctx.fill(); }
        ctx.restore();
      }
    },
    // The Reaper's skeletons (Raise Dead / Grave Host): bone warriors in his ragged purple that climb out of the ground round his feet
    // (scale up from the feet over a grave-glow), walk — not hop — at their target and cut with a rusty sword: a lunge and a green wake
    // on the hit. The Grave Host's wear a steel helm with a green plume and carry a round shield. Drawn from the feet up, facing
    // m.face; one ctx.save per skeleton and no blur (phones). Light upper-right, selout outlines (a dark shade of the bone, not black).
    drawSkeletonMinion(ctx, m) {
      const r = m.r, fade = Math.min(1, m.life / 0.6), k = Math.min(1, m.age / 0.35), sq = m.squish, bob = m.moving ? Math.abs(Math.sin(m.walk)) * r * 0.08 : 0;
      const BONE = "#e9e4d1", SHADE = "#a39f8c", DARK = "#1a1228", CLOAK = "#35284d", GLOW = "#9cff7a", RUST = "#8a5a3a", STEEL = "#9aa3b5";
      ctx.save(); ctx.translate(m.x, m.y + r * 0.95); ctx.globalAlpha = fade; // the origin is the ground under its feet
      ctx.fillStyle = "rgba(0,0,0,0.35)"; ctx.beginPath(); ctx.ellipse(0, 0, r * 0.62, r * 0.17, 0, 0, TAU); ctx.fill();
      if (m.age < 0.7) { const a = 1 - m.age / 0.7; ctx.fillStyle = `rgba(156,255,122,${(0.45 * a).toFixed(3)})`; ctx.beginPath(); ctx.ellipse(0, 0, r * 0.95, r * 0.3, 0, 0, TAU); ctx.fill(); ctx.fillStyle = `rgba(233,228,209,${(0.3 * a).toFixed(3)})`; ctx.beginPath(); ctx.ellipse(0, 0, r * 0.55, r * 0.18, 0, 0, TAU); ctx.fill(); } // the grave-glow it rises out of
      ctx.scale(m.face, k); ctx.translate(0, -bob); ctx.lineCap = "round"; ctx.lineJoin = "round";
      const st = m.moving ? Math.sin(m.walk) : 0; // the stride
      // legs: hip → knee → foot, the two opposite in phase, plus the foot
      ctx.strokeStyle = BONE; ctx.lineWidth = r * 0.13;
      for (const sgn of [1, -1]) { const hx = sgn * r * 0.15, fx = hx + st * sgn * r * 0.42; ctx.beginPath(); ctx.moveTo(hx, -r * 0.95); ctx.lineTo((hx + fx) / 2 + r * 0.1, -r * 0.45); ctx.lineTo(fx, -r * 0.04); ctx.stroke(); ctx.beginPath(); ctx.moveTo(fx - r * 0.02, -r * 0.04); ctx.lineTo(fx + r * 0.16, -r * 0.04); ctx.stroke(); }
      // the ragged cloak, behind the body: shoulders → tattered hem
      ctx.fillStyle = CLOAK; ctx.beginPath(); ctx.moveTo(-r * 0.5, -r * 1.52); ctx.lineTo(r * 0.5, -r * 1.52); ctx.lineTo(r * 0.62, -r * 0.4); ctx.lineTo(r * 0.45, -r * 0.2); ctx.lineTo(r * 0.28, -r * 0.42); ctx.lineTo(r * 0.08, -r * 0.14); ctx.lineTo(-r * 0.12, -r * 0.44); ctx.lineTo(-r * 0.32, -r * 0.18); ctx.lineTo(-r * 0.5, -r * 0.46); ctx.lineTo(-r * 0.6, -r * 0.3); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = DARK; ctx.lineWidth = 1; ctx.stroke(); ctx.strokeStyle = "#5a477f"; ctx.beginPath(); ctx.moveTo(-r * 0.5, -r * 1.52); ctx.lineTo(r * 0.5, -r * 1.52); ctx.stroke(); // the cloak's lit shoulder line
      // pelvis, the dark chest with three rib bands and a sternum, shoulder knobs — outlined in the bone's own shade
      ctx.fillStyle = BONE; this.rrect(ctx, -r * 0.3, -r * 1.0, r * 0.6, r * 0.15, r * 0.06); ctx.fill();
      ctx.fillStyle = "#3a3548"; this.rrect(ctx, -r * 0.4, -r * 1.52, r * 0.8, r * 0.58, r * 0.12); ctx.fill();
      ctx.fillStyle = BONE; for (let i = 0; i < 3; i++) { const w = r * (0.78 - i * 0.1), y = -r * (1.46 - i * 0.16); this.rrect(ctx, -w / 2, y, w, r * 0.11, r * 0.05); ctx.fill(); }
      ctx.fillRect(-r * 0.03, -r * 1.5, r * 0.06, r * 0.5);
      ctx.beginPath(); ctx.arc(-r * 0.42, -r * 1.48, r * 0.1, 0, TAU); ctx.arc(r * 0.42, -r * 1.48, r * 0.1, 0, TAU); ctx.fill();
      ctx.strokeStyle = SHADE; ctx.lineWidth = 1; this.rrect(ctx, -r * 0.4, -r * 1.52, r * 0.8, r * 0.58, r * 0.12); ctx.stroke();
      // rear arm: hangs — or holds the Grave Host's round shield
      ctx.strokeStyle = BONE; ctx.lineWidth = r * 0.11; ctx.beginPath(); ctx.moveTo(-r * 0.42, -r * 1.46); ctx.lineTo(-r * 0.55, -r * 1.2); ctx.lineTo(-r * 0.46, -r * 0.95); ctx.stroke();
      if (m.big) { ctx.fillStyle = "#6b5a4a"; ctx.beginPath(); ctx.arc(-r * 0.6, -r * 1.18, r * 0.42, 0, TAU); ctx.fill(); ctx.strokeStyle = STEEL; ctx.lineWidth = r * 0.08; ctx.stroke(); ctx.fillStyle = STEEL; ctx.beginPath(); ctx.arc(-r * 0.6, -r * 1.18, r * 0.1, 0, TAU); ctx.fill(); }
      // front arm with the sword: raised at rest, thrust forward on the cut (squish), the blade swinging down with it
      const thrust = sq * r * 0.35, hx = r * 0.62 + thrust, hy = -r * 1.12 - sq * r * 0.1, ang = -0.9 + sq * 1.4;
      ctx.strokeStyle = BONE; ctx.lineWidth = r * 0.11; ctx.beginPath(); ctx.moveTo(r * 0.42, -r * 1.46); ctx.lineTo(r * 0.5 + thrust * 0.5, -r * 1.3); ctx.lineTo(hx, hy); ctx.stroke();
      ctx.save(); ctx.translate(hx, hy); ctx.rotate(ang);
      if (sq > 0.55 && !this.lite) { ctx.strokeStyle = `rgba(156,255,122,${((sq - 0.55) * 1.4).toFixed(3)})`; ctx.lineWidth = r * 0.16; ctx.beginPath(); ctx.arc(-r * 0.4, 0, r * 1.2, -0.9, 0.1); ctx.stroke(); } // the cut's green wake
      ctx.fillStyle = "#4a2a1a"; ctx.fillRect(-r * 0.28, -r * 0.045, r * 0.3, r * 0.09); ctx.fillStyle = RUST; ctx.fillRect(0, -r * 0.2, r * 0.08, r * 0.4); ctx.beginPath(); ctx.arc(-r * 0.31, 0, r * 0.06, 0, TAU); ctx.fill(); // grip, crossguard, pommel
      const bl = r * (m.big ? 1.4 : 1.2); ctx.fillStyle = "#d8dade"; ctx.beginPath(); ctx.moveTo(r * 0.08, -r * 0.1); ctx.lineTo(bl - r * 0.14, -r * 0.075); ctx.lineTo(bl, 0); ctx.lineTo(bl - r * 0.14, r * 0.075); ctx.lineTo(r * 0.08, r * 0.1); ctx.closePath(); ctx.fill(); ctx.strokeStyle = "#8a8f96"; ctx.lineWidth = 0.8; ctx.stroke();
      ctx.fillStyle = "#f4f4f6"; ctx.fillRect(r * 0.12, -r * 0.09, bl - r * 0.3, r * 0.04); // the lit upper facet
      ctx.fillStyle = RUST; ctx.fillRect(r * 0.36, -r * 0.02, r * 0.22, r * 0.07); ctx.fillRect(r * 0.7, 0, r * 0.12, r * 0.05); // rust bloom on the blade
      ctx.restore();
      // the skull: cranium, jaw with teeth, two sockets with the Reaper's green in them, a nose pit — and the Grave Host's helm
      const sy = -r * 1.9;
      ctx.fillStyle = BONE; ctx.beginPath(); ctx.arc(0, sy, r * 0.36, 0, TAU); ctx.fill(); this.rrect(ctx, -r * 0.2, sy + r * 0.22, r * 0.4, r * 0.16, r * 0.05); ctx.fill();
      ctx.strokeStyle = SHADE; ctx.lineWidth = 0.9; ctx.beginPath(); ctx.arc(0, sy, r * 0.36, 0.3, Math.PI + 0.3); ctx.stroke();
      ctx.fillStyle = DARK; ctx.beginPath(); ctx.ellipse(-r * 0.14, sy - r * 0.02, r * 0.1, r * 0.11, 0, 0, TAU); ctx.ellipse(r * 0.14, sy - r * 0.02, r * 0.1, r * 0.11, 0, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.moveTo(-r * 0.04, sy + r * 0.12); ctx.lineTo(r * 0.04, sy + r * 0.12); ctx.lineTo(0, sy + r * 0.2); ctx.closePath(); ctx.fill();
      for (let i = -1; i <= 1; i++) ctx.fillRect(i * r * 0.1 - r * 0.015, sy + r * 0.26, r * 0.03, r * 0.1);
      if (!this.lite) { ctx.fillStyle = "rgba(156,255,122,0.35)"; ctx.beginPath(); ctx.arc(-r * 0.14, sy - r * 0.02, r * 0.15, 0, TAU); ctx.arc(r * 0.14, sy - r * 0.02, r * 0.15, 0, TAU); ctx.fill(); }
      ctx.fillStyle = GLOW; ctx.beginPath(); ctx.arc(-r * 0.12, sy - r * 0.02, r * 0.055, 0, TAU); ctx.arc(r * 0.16, sy - r * 0.02, r * 0.055, 0, TAU); ctx.fill(); // the pupils lean forward
      if (m.big) { ctx.fillStyle = STEEL; ctx.beginPath(); ctx.arc(0, sy, r * 0.41, Math.PI, 0); ctx.closePath(); ctx.fill(); ctx.fillRect(-r * 0.04, sy - r * 0.02, r * 0.08, r * 0.26); ctx.strokeStyle = "#5a6275"; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(0, sy, r * 0.41, Math.PI, 0); ctx.stroke(); ctx.fillStyle = GLOW; ctx.beginPath(); ctx.moveTo(-r * 0.08, sy - r * 0.38); ctx.lineTo(0, sy - r * 0.62); ctx.lineTo(r * 0.08, sy - r * 0.38); ctx.closePath(); ctx.fill(); } // helm, nose guard, a green plume
      ctx.restore();
    },
    drawEnemyProjs(ctx, G) {
      const t = this.t;
      for (const b of G.eprojs) {
        const ang = Math.atan2(b.vy, b.vx);
        if (b.warded > 0) { const c = ang + (b.wside > 0 ? 1 : -1) * Math.PI / 2; ctx.globalAlpha = 0.7; ctx.strokeStyle = "#e8c170"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(b.x, b.y, b.r + 4, c - 0.9, c + 0.9); ctx.stroke(); ctx.globalAlpha = 1; } // the ward bending this shot aside
        if (b.kind === "bone") {
          // streak + spinning bone (shaft with knobbed ends)
          ctx.globalAlpha = 0.25; ctx.strokeStyle = "#f6f6f6"; ctx.lineWidth = b.r * 1.2; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(b.x - b.vx * 0.05, b.y - b.vy * 0.05); ctx.lineTo(b.x, b.y); ctx.stroke(); ctx.globalAlpha = 1;
          ctx.save(); ctx.translate(b.x, b.y); ctx.rotate(b.spin || 0);
          ctx.fillStyle = "#f6f6f6"; ctx.strokeStyle = "#5a5a66"; ctx.lineWidth = 1.6; ctx.shadowColor = "#dff7ff"; ctx.shadowBlur = 8;
          this.rrect(ctx, -b.r * 0.6, -b.r * 0.28, b.r * 1.2, b.r * 0.56, b.r * 0.28); ctx.fill(); ctx.stroke();
          for (const s of [-1, 1]) { ctx.beginPath(); ctx.arc(s * b.r * 0.7, -b.r * 0.3, b.r * 0.36, 0, TAU); ctx.arc(s * b.r * 0.7, b.r * 0.3, b.r * 0.36, 0, TAU); ctx.fill(); ctx.stroke(); }
          ctx.shadowBlur = 0; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, -b.r * 0.08, b.r * 0.14, 0, TAU); ctx.fill();
          ctx.restore();
        } else if (b.kind === "slime" || b.kind === "spit") {
          const col = b.kind === "slime" ? "#7fe36b" : "#d6ff4a", dark = b.kind === "slime" ? "#1f6b1f" : "#5a7a00";
          ctx.globalAlpha = 0.3; ctx.strokeStyle = col; ctx.lineWidth = b.r * 1.3; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(b.x - b.vx * 0.07, b.y - b.vy * 0.07); ctx.lineTo(b.x, b.y); ctx.stroke(); ctx.globalAlpha = 1;
          ctx.fillStyle = col; ctx.strokeStyle = dark; ctx.lineWidth = 1.8; ctx.shadowColor = col; ctx.shadowBlur = 10; ctx.beginPath(); ctx.ellipse(b.x, b.y, b.r * (1 + 0.1 * Math.sin(t * 20)), b.r * 0.85, ang, 0, TAU); ctx.fill(); ctx.stroke(); ctx.shadowBlur = 0;
          ctx.fillStyle = "rgba(255,255,255,0.85)"; ctx.beginPath(); ctx.arc(b.x - b.r * 0.28, b.y - b.r * 0.28, b.r * 0.3, 0, TAU); ctx.fill();
        } else if (b.kind === "fire") {
          ctx.globalAlpha = 0.35; ctx.strokeStyle = "#ff9f43"; ctx.lineWidth = b.r * 1.4; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(b.x - b.vx * 0.06, b.y - b.vy * 0.06); ctx.lineTo(b.x, b.y); ctx.stroke(); ctx.globalAlpha = 1;
          const fl = 1 + 0.18 * Math.sin(t * 30 + b.x);
          ctx.fillStyle = "#ff6b3b"; ctx.shadowColor = "#ff6b3b"; ctx.shadowBlur = 10; ctx.beginPath(); ctx.arc(b.x, b.y, b.r * fl, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
          ctx.fillStyle = "#ffd166"; ctx.beginPath(); ctx.arc(b.x - b.vx * 0.004, b.y - b.vy * 0.004, b.r * 0.5 * fl, 0, TAU); ctx.fill();
        } else {
          const col = b.boss ? "#ff4d6d" : "#ff9f43";
          ctx.shadowColor = col; ctx.shadowBlur = 10; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
          ctx.fillStyle = "#fff0d6"; ctx.beginPath(); ctx.arc(b.x, b.y, b.r * 0.45, 0, TAU); ctx.fill();
        }
      }
    },

    // ------------------------------------------------------------ hero (articulated, data-driven skins)
    // Skeleton (hero-local units; feet at y=0, +y down, facing +x before mirroring; ~62 tall):
    //   hips (±3.5,-22) · shoulders (near +5 / far -3, -31) · neck -33 · head (1,-38) r 9.5 · upper arm 8.5 · forearm 8.5 · thigh/shin 10.5
    // A pose is a set of hand/foot targets; 2-bone IK (this.ik) places elbows/knees. Each hand runs its own motion clock
    // (Game.hands.main/off: seconds since that hand's weapon fired, seconds until it can fire again), so every attack reads as
    // anticipation → release/strike → follow-through → (throwers) reach into the belt pouch for the next one → ready → anticipation …
    drawHero(ctx, L, t, o) {
      o = o || {};
      const P = this.heroPose(L, t, o), S = P.S * (o.face || 1);
      ctx.save(); ctx.translate(S * P.lunge, P.bob); ctx.scale(S, P.S);
      if (P.lean) ctx.rotate(P.lean); // lean into the cut (mirrored space → toward facing)
      ctx.lineJoin = "round"; ctx.lineCap = "round";
      const OUT = "rgba(8,10,20,0.85)", lw0 = this.lw; this.lw = 1.5; // the hero draws with a finer line than the mobs
      if (L.style === "slime") { this.heroSlime(ctx, L, t, o, OUT); this.lw = lw0; ctx.restore(); return; }
      if (L.wings) this.heroWings(ctx, L.wings, t);
      if (L.cape) this.heroCape(ctx, L.cape, t, o, L.capeTatter);
      if (L.cowl) this.heroCowl(ctx, L.cowl, t, o, P.headX, P.headY);
      if (L.quiver) this.heroQuiver(ctx, L, OUT);
      const drawHand = (arm) => { this.heroArm(ctx, L, arm, OUT); if (arm.item === "whip") this.heroWhip(ctx, L, arm, t, OUT); else this.heldItem(ctx, L, arm, t, OUT, o.hero); if (arm.trail > 0.05) this.heroTrail(ctx, arm, L.accent); };
      const farFront = P.off.hx > 2.5; // the far arm crosses in front of the torso when it reaches forward
      this.heroLeg(ctx, L, P.farLeg, OUT, false); this.heroLeg(ctx, L, P.nearLeg, OUT, true);
      if (!farFront) drawHand(P.off);
      this.heroTorso(ctx, L, OUT, t);
      if (L.shield) this.heroShield(ctx, L, P.off, OUT);
      drawHand(P.main);
      if (farFront) drawHand(P.off);
      if (L.pauldrons) this.heroPauldrons(ctx, L, OUT); // over the shoulder joints, under the head
      this.heroHead(ctx, L, t, o, OUT, P.headX, P.headY, P);
      if (L.hat && L.hat !== "hood") this.heroHat(ctx, L, t, OUT, P.headX, P.headY);
      if (L.sparks) { const fl = Math.floor(t * 24); if (this.lh(fl * 1.31 + 7.7) < 0.55) { const q = -2.4 + this.lh(fl * 2.7) * 1.6, ln = 6 + 8 * this.lh(fl * 3.9 + 1), fz = L.hat === "fizz", tx = fz ? P.headX + (this.lh(fl * 2.1) - 0.5) * 16 : P.headX - 9, ty = fz ? P.headY - 14 : P.headY - 25; this.pkLightning(ctx, tx, ty, tx + Math.cos(q) * ln, ty + Math.sin(q) * ln, { w: 0.8, seed: fl * 1.7, t, alpha: 0.9, c: L.sparks, c2: L.sparks, branches: 0, step: 5, jag: 1.4 }); } }
      if (L.rim !== false) { ctx.save(); ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha *= 0.35; ctx.strokeStyle = L.eyesColor || L.accent || "#ffffff"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(P.headX, P.headY, 9.6, -Math.PI * 0.45, Math.PI * 0.25); ctx.stroke(); ctx.restore(); } // rim light on the facing edge
      this.lw = lw0; ctx.restore();
    },
    // Colour set for a weapon: the hero's starting weapon uses its own colour; anything picked up uses the hero's palette.
    weaponPal(G, w) { const main = w.id === G.startWeaponId || (G.startWeaponEvo && w.id === G.startWeaponEvo), hs = G.heroStyle ? G.heroStyle() : null; return { main, c1: hs ? hs.pal[0] : w.stats.color, c2: hs ? hs.pal[1] : w.stats.color, motif: hs.motif, style: hs.style }; },
    // 0 → 1 → 0 over the life of an attack (o.attack: 1 = just fired, decays to 0)
    atkS(o) { return o && o.attack > 0 ? Math.sin((1 - o.attack) * Math.PI) : 0; },
    fs(ctx, fill, stroke, fn, lw) { ctx.beginPath(); fn(); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw || this.lw || 2; ctx.stroke(); } }, // lw: this.lw is the hero's finer line (drawHero), 2 is the world's
    circ(ctx, x, y, r, fill, stroke) { this.fs(ctx, fill, stroke, () => ctx.arc(x, y, r, 0, TAU)); },
    mix(c1, c2, k) { const h = (c) => { c = c.replace("#", ""); if (c.length === 3) c = c.split("").map((x) => x + x).join(""); const n = parseInt(c, 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }; try { const a = h(c1), b = h(c2); return `rgb(${Math.round(a[0] + (b[0] - a[0]) * k)},${Math.round(a[1] + (b[1] - a[1]) * k)},${Math.round(a[2] + (b[2] - a[2]) * k)})`; } catch (e) { return c1; } },
    clamp01(x) { return Math.max(0, Math.min(1, x)); },
    // two-bone IK: joint position for a limb of lengths l1,l2 reaching from (sx,sy) to (tx,ty). bend = which side the joint folds to.
    ik(sx, sy, tx, ty, l1, l2, bend) {
      let dx = tx - sx, dy = ty - sy, d = Math.hypot(dx, dy) || 0.001; const m = l1 + l2 - 0.05, n = Math.abs(l1 - l2) + 0.05;
      if (d > m) { dx *= m / d; dy *= m / d; d = m; } else if (d < n) { dx *= n / d; dy *= n / d; d = n; }
      tx = sx + dx; ty = sy + dy;
      const a = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - a * a)), ux = dx / d, uy = dy / d;
      return { x: sx + ux * a - uy * h * bend, y: sy + uy * a + ux * h * bend, tx, ty };
    },

    // ---- pose -------------------------------------------------------------------------------------------
    heroPose(L, t, o) {
      const S = L.scale || 1, mv = !!o.moving, walk = o.walk || 0, seed = o.seed || 0, H = o.hands || {};
      const bob = mv ? -Math.abs(Math.sin(walk)) * 2.6 : Math.sin(t * 2.2 + seed) * 1.0;
      const main = this.armPose("main", H.main, o.mainItem || L.item || "none", o.mainAnim || "idle", o, t, mv, walk);
      const off = this.armPose("off", H.off, o.offItem || "none", o.offAnim || "idle", o, t, mv, walk);
      main.flame = off.flame = o.motif === "flame";
      const strike = Math.max(main.strike, off.strike * 0.7);
      const lean = 0.10 * main.strike + 0.06 * off.strike, lunge = 3.5 * strike + (o.attack > 0 ? 2.5 * this.atkS(o) : 0);
      return { S, bob, lean, lunge, main, off, nearLeg: this.legPose(1, mv, walk), farLeg: this.legPose(-1, mv, walk + Math.PI), headX: 1 + 1.6 * strike, headY: -38, mouth: strike > 0.3 || main.open || off.open };
    },
    legPose(side, mv, walk) {
      const hx = side * 3.5, hy = -22, fx = side * 3.2 + (mv ? Math.sin(walk) * 5.2 : 0), fy = mv ? -Math.max(0, Math.cos(walk)) * 3.6 : 0;
      const r = this.ik(hx, hy, fx, fy - 2.5, 10.5, 10.5, -1); // knee folds forward
      return { hx, hy, kx: r.x, ky: r.y, fx: r.tx, fy: r.ty };
    },
    // Where a projectile leaves the hero: the hand position at the release frame of the item's motion (hero-local units, facing +x).
    // Staff/book/bow keep their classic focal points via OMR.ATTACK_ORIGIN (tests assert the staff bowl).
    releasePoint(item, anim, near, aim) {
      if (item === "staff") { const t = Math.max(-1, Math.min(1, Math.sin(aim || 0))); return [OMR.STAFF_BOWL.x, OMR.STAFF_BOWL.y + 6 * t]; } // the bolt leaves the bowl, not the fist
      if (item === "book") return [14, -30];
      if (item === "bow") return [14, -22 + 6 * Math.max(-1, Math.min(1, Math.sin(aim || 0)))];
      if (item === "whip") return null; // the whip strike is drawn from the hand, its hit circle from the hero (OMR.ATTACK_ORIGIN.sword)
      const hand = this.armPose(near ? "main" : "off", { since: anim === "throw" ? 0.03 : anim === "fling" || anim === "toss" ? 0.05 : anim === "whip" ? 0.1 : 0.08, cd: 0, cdT: 1, alt: 0, w: null, aim: aim || 0 }, item || "none", anim, {}, 0, false, 0);
      const hx = hand.hx + Math.cos(hand.rot) * 6, hy = hand.hy + Math.sin(hand.rot) * 6 - (anim === "skyward" ? 4 : 0);
      return [hx, hy];
    },
    // Which way a held item points at rest: main-hand items point up-forward (classic guard), off-hand blades hang down-back.
    restRot(item, near) { return near || !item ? 0 : (["sword", "daggers", "scythe", "wrench", "wand", "javelin", "ember"].includes(item) ? Math.PI : 0); },
    // Hand motion for one weapon. h = { since, cd, cdT, alt } (see Game.hands). Returns joints + item state for drawing.
    armPose(hand, h, item, anim, o, t, mv, walk) {
      const near = hand === "main", sx = near ? 5 : -3, sy = -31, rest = near ? (item === "staff" ? [15, -16] : [11, -16]) : [-7, -17];
      const c01 = this.clamp01, eo = (x) => 1 - (1 - x) * (1 - x), ei = (x) => x * x * x, ss = (x) => x * x * (3 - 2 * x), Lp = (a, b, k) => a + (b - a) * k;
      let tx = rest[0], ty = rest[1], rot = this.restRot(item, near), show = 1, strike = 0, open = false, bend = 1, trail = 0, pull = 0, whip = null, flash = 0;
      if (mv) { tx += Math.sin(walk + (near ? 0 : Math.PI)) * 2.4; ty += Math.abs(Math.cos(walk)) * 0.4; }
      tx += Math.sin(t * 3 + (near ? 0 : 1.3)) * 0.5; // idle sway
      const since = h ? h.since : 9, cd = h ? h.cd : 0, cdT = h && h.cdT > 0 ? h.cdT : 1, alt = h ? h.alt : 0;
      // Where this hand's attack goes: the vertical part of its aim (world angle). sin() is the same in mirrored space, so
      // -1 = straight up … +1 = straight down; the hero faces the target horizontally (Game.faceHold), so the swing and the
      // projectile leave the same way. Falls back to the last attack aim, then level.
      const aimA = h && Number.isFinite(h.aim) ? h.aim : (Number.isFinite(o.aim) ? o.aim : 0);
      const tilt = Math.max(-1, Math.min(1, Math.sin(aimA)));
      // anticipation: ramps up over the last `w` seconds before the weapon is ready — only while a weapon is actually reloading, never during the previous follow-through
      const A = (w) => (h && h.w && cd > 0 ? c01(1 - cd / Math.max(0.05, Math.min(w, cdT * 0.6))) * c01((since - 0.12) / 0.15) : 0); // only while the weapon is actually reloading
      switch (anim) {
        case "throw": { // release → follow-through → hand dips to the belt pouch → the next one appears → raise → cock back behind the head → fire
          const D = Math.max(0.3, Math.min(0.8, cdT * 0.55)), r = since / D;
          if (since < 0.07) { const k = eo(since / 0.07); tx = Lp(-2, 15, k); ty = Lp(-45 + 4 * tilt, -40 + 8 * tilt, k); rot = Lp(-0.9 + 0.3 * tilt, 0.5 + 0.6 * tilt, k); show = 0; bend = k < 0.5 ? -1 : 1; strike = 1 - 0.5 * k; open = true; }
          else if (r < 0.45) { const k = ss(c01((since - 0.07) / (D * 0.45 - 0.07))); tx = Lp(15, -4, k); ty = Lp(-40 + 8 * tilt, -18, k); rot = Lp(0.5 + 0.6 * tilt, 0.2, k); show = 0; }
          else if (r < 0.62) { const k = ss((r - 0.45) / 0.17); tx = -4; ty = -18 - Math.sin(k * Math.PI) * 1.5; rot = 0.2; show = c01((r - 0.52) / 0.1); } // rummaging in the pouch
          else if (r < 1) { const k = ss((r - 0.62) / 0.38); tx = Lp(-4, 10, k); ty = Lp(-18, -27, k); rot = Lp(0.2, -0.15, k); }
          else { tx = 10; ty = -27; rot = -0.15; }
          const a = A(0.35); if (a > 0 && r > 0.9) { const k = eo(a); tx = Lp(tx, -2, k); ty = Lp(ty, -45 + 4 * tilt, k); rot = Lp(rot, -0.9 + 0.3 * tilt, k); bend = Lp(1, -1, a); }
          break;
        }
        case "swing": { // blades: cocked back over the shoulder (anticipation) → whip forward-down through ~150° (strike) → settle to guard
          const s = c01(since / 0.45);
          // the cut ends where the target is: the blade's end direction follows the aim (positive rot = clockwise = tip down),
          // so a target above ends with the blade pointing forward-up, one below with a low sweep; the wind-up mirrors it
          const ry = 7 * tilt, rr = 0.75 * Math.asin(tilt);
          if (s < 0.3) { const k = ei(s / 0.3); tx = Lp(-2, 14, k); ty = Lp(-43 + 5 * tilt, -30 + ry, k) + (alt ? 6 : 0); rot = (-1.1 + 0.3 * tilt + 2.65 * k) * (alt ? 0.85 : 1) + rr * k; strike = Math.sin(k * Math.PI); bend = k < 0.5 ? -1 : 1; open = k > 0.2 && k < 0.9; }
          else if (s < 1) { const k = ss((s - 0.3) / 0.7); tx = Lp(14, rest[0], k); ty = Lp(-30 + ry + (alt ? 6 : 0), rest[1], k); rot = ((alt ? 1.3 : 1.55) + rr) * (1 - k); strike = 0.3 * (1 - k); }
          else { const a = A(0.35); if (a > 0) { const k = eo(a); tx = Lp(rest[0], -2, k); ty = Lp(rest[1], -43 + 5 * tilt + (alt ? 7 : 0), k); rot = Lp(this.restRot(item, near), (alt ? -0.9 : -1.1) + 0.3 * tilt, k); bend = Lp(1, -1, a); } }
          trail = ["sword", "scythe", "wrench", "bow", "javelin"].includes(item) ? strike : 0;
          break;
        }
        case "whip": { // lash: the arm whips forward, the crack travels down the whip (see heroWhip)
          const q = c01(since / 0.12), f = c01((since - 0.12) / 0.45), a = since > 0.4 ? A(0.35) : 0;
          if (since < 0.12) { const k = ei(q); tx = Lp(-10, 16, k); ty = Lp(-38, -31 + 7 * tilt, k); strike = Math.sin(k * Math.PI * 0.8); bend = -1; open = true; }
          else if (f < 1) { const k = ss(f); tx = Lp(16, rest[0], k); ty = Lp(-31 + 7 * tilt, rest[1], k); strike = 0.3 * (1 - k); }
          if (a > 0) { const k = eo(a); tx = Lp(tx, -10, k); ty = Lp(ty, -38, k); bend = -1; }
          whip = { a, q, f, tilt };
          break;
        }
        case "draw": { // bow: held out toward the target; the string is drawn during anticipation and snaps on release
          const a = A(0.4); tx = 14 + (mv ? Math.sin(walk) * 1.5 : 0); ty = -24 + 6 * tilt - 2 * a; rot = 0.55 * tilt; pull = a; // the bow tilts toward the target
          if (since < 0.14) { const k = since / 0.14; tx += 2 * (1 - k); pull = 0; strike = 1 - k; open = true; }
          break;
        }
        case "cast": { // staff / book / wand / raised blade: drawn back and up as the cooldown runs down, thrusts forward on release with a flash at the focus
          const ca = 0.5 * Math.asin(tilt); // the focus leans toward the target (up → tip forward-up)
          const a = A(0.35); tx -= 2.5 * a; ty += (-4 + 5 * tilt) * a; rot -= 0.4 * a - ca * a;
          if (since < 0.28) { const k = Math.sin(c01(since / 0.28) * Math.PI); tx += 5 * k; ty += (-4 + 7 * tilt) * k; rot -= 0.35 * k - ca * k; flash = k; strike = k; open = k > 0.5; }
          break;
        }
        case "bash": { // shield / orb: held up in guard, pushed forward on the pulse
          if (item === "shield") { tx = 9; ty = -25; rot = -0.15; }
          if (since < 0.3) { const k = Math.sin(c01(since / 0.3) * Math.PI); tx += 6 * k; ty += (-2 + 7 * tilt) * k; strike = k; }
          const a = A(0.3); tx -= 3.5 * a; ty += (-1 + 4 * tilt) * a; break;
        }
        case "fling": case "toss": { // cards / daggers / dice: cocked by the ear, flicked forward, another one is ready right after
          const fa = 0.7 * Math.asin(tilt); // flung items point where they go: up → the blades/cards tilt up
          const a = A(0.3); if (a > 0 && since > 0.25) { const k = eo(a); tx = Lp(tx, -1, k); ty = Lp(ty, -37 + 3 * tilt, k); rot = Lp(this.restRot(item, near), -0.8 - 0.3 * tilt, k); bend = Lp(1, -1, a); }
          if (since < 0.1) { const k = eo(since / 0.1); tx = Lp(-1, 14, k); ty = Lp(-37 + 3 * tilt, -30 + 7 * tilt, k); rot = Lp(-0.8 - 0.3 * tilt, 0.5 + fa, k); show = 0; bend = 1; strike = 1 - k; }
          else if (since < 0.35) { const k = ss((since - 0.1) / 0.25); tx = Lp(14, rest[0], k); ty = Lp(-30 + 7 * tilt, rest[1], k); rot = Lp(0.5 + fa, this.restRot(item, near), k); show = c01((since - 0.22) / 0.12); }
          break;
        }
        case "skyward": { // lightning: the free hand rises to the sky, a spark jumps from the palm, the arm drops
          const a = A(0.45); if (a > 0 && since > 0.4) { const k = eo(a); tx = Lp(rest[0], 7, k); ty = Lp(rest[1], -50, k); rot = -0.3 * k; bend = -1; }
          if (since < 0.12) { flash = 1 - since / 0.12; tx = 7; ty = -50; rot = -0.3; bend = -1; }
          else if (since < 0.5) { const k = ss((since - 0.12) / 0.38); tx = Lp(7, rest[0], k); ty = Lp(-50, rest[1], k); rot = -0.3 * (1 - k); bend = -1; }
          break;
        }
      }
      const r = this.ik(sx, sy, tx, ty, 8.5, 8.5, bend);
      return { hand, item, anim, sx, sy, ex: r.x, ey: r.y, hx: r.tx, hy: r.ty, rot, show, strike, open, trail, pull, whip, flash, since, cd, cdT };
    },

    // ---- body parts -------------------------------------------------------------------------------------------
    // capsule limb with outline and a soft highlight on the lit side
    // cel shading: a crisp terminator - fill the rect (x,y,w,h) clipped to a shape; the light comes from the upper-right
    cel(ctx, pathFn, x, y, w, h, a = 0.2, c = "14,10,34") { ctx.save(); ctx.beginPath(); pathFn(); ctx.clip(); ctx.fillStyle = `rgba(${c},${a})`; ctx.fillRect(x, y, w, h); ctx.restore(); },
    // ambient occlusion: a soft dark ellipse (cached radial gradient), e.g. the head's shadow on the shoulders
    ao(ctx, x, y, rx, ry, a) { const g = this.grad(`ao:${rx}x${ry}:${a}`, () => { const g = ctx.createRadialGradient(0, 0, 0, 0, 0, 1); g.addColorStop(0, `rgba(10,8,26,${a})`); g.addColorStop(0.6, `rgba(10,8,26,${a * 0.45})`); g.addColorStop(1, "rgba(10,8,26,0)"); return g; }); ctx.save(); ctx.translate(x, y); ctx.scale(rx, ry); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, 1, 0, TAU); ctx.fill(); ctx.restore(); },
    limb(ctx, x1, y1, x2, y2, w, color, OUT) {
      const OL = this.lw || 2;
      ctx.strokeStyle = OUT; ctx.lineWidth = w * 2 + OL * 0.8; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      ctx.strokeStyle = color; ctx.lineWidth = w * 2; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1, nx = -dy / len, ny = dx / len, s = Math.abs(nx) > 0.3 ? (nx > 0 ? 1 : -1) : (ny > 0 ? -1 : 1); // s: the side that faces the light (upper-right)
      ctx.lineCap = "round"; ctx.strokeStyle = this.mix(color, "#1a1030", 0.42); ctx.lineWidth = w * 1.1; ctx.beginPath(); ctx.moveTo(x1 - nx * s * w * 0.45, y1 - ny * s * w * 0.45); ctx.lineTo(x2 - nx * s * w * 0.45, y2 - ny * s * w * 0.45); ctx.stroke(); // the shadow side (a thinner capsule inside the form)
      ctx.strokeStyle = this.mix(color, "#ffffff", 0.3); ctx.lineWidth = w * 0.42; ctx.beginPath(); ctx.moveTo(x1 + nx * s * w * 0.52, y1 + ny * s * w * 0.52); ctx.lineTo(x2 + nx * s * w * 0.52, y2 + ny * s * w * 0.52); ctx.stroke(); ctx.lineCap = "butt"; // the lit side
    },
    heroLeg(ctx, L, lg, OUT, near) {
      const pants = L.pants || this.mix(L.body2, "#000000", 0.3), boot = L.boots || "#2a1c12", armor = L.style === "armor", w = near ? 4.6 : 4.2, shin = armor ? this.mix(L.body2, "#ffffff", 0.1) : pants;
      this.limb(ctx, lg.hx, lg.hy, lg.kx, lg.ky, w, pants, OUT);
      this.limb(ctx, lg.kx, lg.ky, lg.fx, lg.fy, w * 0.84, shin, OUT);
      const ka = Math.atan2(lg.fy - lg.ky, lg.fx - lg.kx) + Math.PI / 2; // across the shin
      ctx.save(); ctx.translate(lg.kx, lg.ky); ctx.rotate(ka);
      this.fs(ctx, armor ? this.mix(L.body2, "#ffffff", 0.3) : this.mix(pants, "#000000", 0.34), null, () => this.rrect(ctx, -w * 0.85, -1.5, w * 1.7, 3, 1.3)); // the knee: a steel cop, or a cloth wrap
      ctx.fillStyle = "rgba(255,255,255,0.26)"; ctx.fillRect(-w * 0.65, -1.2, w * 1.3, 0.6);
      if (!armor) { ctx.strokeStyle = "rgba(0,0,0,0.22)"; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(-w * 0.7, 0.4); ctx.lineTo(w * 0.7, -0.2); ctx.stroke(); } // the wrap's overlap
      ctx.restore();
      if (armor) { ctx.strokeStyle = "rgba(255,255,255,0.25)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(lg.kx - 1, lg.ky + 2); ctx.lineTo(lg.kx - 1, lg.fy - 3); ctx.stroke(); }
      const fx = lg.fx, fy = lg.fy, bp = () => { ctx.moveTo(fx - 3.8, fy - 5.4); ctx.lineTo(fx + 3.2, fy - 5.4); ctx.lineTo(fx + 3, fy - 2.4); ctx.quadraticCurveTo(fx + 5, fy - 1.8, fx + 4.8, fy + 0.4); ctx.lineTo(fx + 4.8, fy + 1.2); ctx.lineTo(fx - 3.8, fy + 1.2); ctx.lineTo(fx - 3.8, fy - 2); ctx.closePath(); }; // the boot: shaft, ankle, toe
      this.fs(ctx, boot, OUT, bp);
      this.cel(ctx, bp, fx - 4, fy - 6, 1.9, 8, 0.28); // its dark side
      ctx.fillStyle = "rgba(0,0,0,0.3)"; ctx.fillRect(fx - 3.4, fy + 0.5, 7.8, 0.9); // sole
      ctx.fillStyle = this.mix(boot, "#ffffff", 0.24); ctx.fillRect(fx - 3.4, fy - 5.1, 6.3, 1.3); // cuff
      ctx.fillStyle = this.mix(boot, "#000000", 0.3); ctx.fillRect(fx - 3.4, fy - 3.8, 6.3, 0.7); // under the cuff
      ctx.fillStyle = "rgba(255,255,255,0.24)"; ctx.fillRect(fx + 1, fy - 1.9, 2.6, 0.7); // toe light
      if (L.bootStrap) { ctx.fillStyle = L.bootStrap; ctx.fillRect(fx - 3.3, fy - 2.3, 6.2, 1); ctx.fillStyle = "rgba(0,0,0,0.35)"; ctx.fillRect(fx - 3.3, fy - 1.4, 6.2, 0.4); ctx.fillStyle = "#c9c3b8"; ctx.fillRect(fx - 0.4, fy - 2.5, 1.2, 1.4); } // a buckled strap across the instep
    },
    heroArm(ctx, L, arm, OUT) {
      const armor = L.style === "armor", sleeved = L.style !== "tunic", near = arm.hand === "main", w = near ? 4.2 : 3.8;
      const upper = armor ? L.body2 : L.sleeve || this.mix(L.body, "#000000", sleeved ? 0.12 : 0.2), fore = armor ? this.mix(L.body2, "#ffffff", 0.08) : sleeved ? upper : L.skin;
      if (armor) { this.circ(ctx, arm.sx, arm.sy - 0.5, 4.6, L.body2, OUT); ctx.strokeStyle = "rgba(255,255,255,0.3)"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(arm.sx, arm.sy - 0.5, 3.2, Math.PI * 1.1, Math.PI * 1.7); ctx.stroke(); } // pauldron
      this.limb(ctx, arm.sx, arm.sy, arm.ex, arm.ey, w, upper, OUT);
      this.limb(ctx, arm.ex, arm.ey, arm.hx, arm.hy, w * 0.8, fore, OUT);
      if (sleeved && !armor) { const k = 0.78; this.circ(ctx, arm.ex + (arm.hx - arm.ex) * k, arm.ey + (arm.hy - arm.ey) * k, w * 0.78, L.accent, null); ctx.fillStyle = "rgba(255,255,255,0.3)"; ctx.beginPath(); ctx.arc(arm.ex + (arm.hx - arm.ex) * k - w * 0.25, arm.ey + (arm.hy - arm.ey) * k - w * 0.3, w * 0.22, 0, TAU); ctx.fill(); } // cuff and its light
      if (L.bracer && !armor) { const k = 0.6, bx = arm.ex + (arm.hx - arm.ex) * k, by = arm.ey + (arm.hy - arm.ey) * k, ba = Math.atan2(arm.hy - arm.ey, arm.hx - arm.ex); // a leather bracer with two straps
        ctx.save(); ctx.translate(bx, by); ctx.rotate(ba); this.fs(ctx, L.bracer, OUT, () => this.rrect(ctx, -2.6, -w * 0.86, 5.2, w * 1.72, 1.3)); ctx.fillStyle = this.mix(L.bracer, "#000000", 0.35); ctx.fillRect(-2.2, -w * 0.86, 0.8, w * 1.72); ctx.fillRect(1.2, -w * 0.86, 0.8, w * 1.72); ctx.fillStyle = "rgba(255,255,255,0.25)"; ctx.fillRect(-2.2, -w * 0.7, 4.4, 0.6); ctx.restore(); }
      if (armor) { // a bracer on the forearm with a lit edge and two rivets
        const k = 0.62, bx = arm.ex + (arm.hx - arm.ex) * k, by = arm.ey + (arm.hy - arm.ey) * k, ba = Math.atan2(arm.hy - arm.ey, arm.hx - arm.ex);
        ctx.save(); ctx.translate(bx, by); ctx.rotate(ba); this.fs(ctx, this.mix(L.body2, "#ffffff", 0.22), OUT, () => this.rrect(ctx, -2.2, -w * 0.9, 4.4, w * 1.8, 1.2)); ctx.fillStyle = "rgba(255,255,255,0.4)"; ctx.fillRect(-1.8, -w * 0.75, 3.6, 0.6); ctx.restore();
      }
      this.circ(ctx, arm.hx, arm.hy, 2.45, armor ? L.body2 : L.skin, OUT); // hand / gauntlet
      ctx.fillStyle = "rgba(255,255,255,0.28)"; ctx.beginPath(); ctx.arc(arm.hx - 0.8, arm.hy - 0.8, armor ? 0.8 : 0.65, 0, TAU); ctx.fill(); // knuckle light
      if (!armor) { this.circ(ctx, arm.hx - 1.2, arm.hy + 1.1, 1.05, L.skin, OUT); } // the thumb round the grip
    },
    pouch(ctx, L, OUT) { const c = L.pouch || "#5a3a22"; this.fs(ctx, c, OUT, () => this.rrect(ctx, -8.5, -14, 6.2, 6.4, 2)); ctx.strokeStyle = L.accent; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(-8, -12.4); ctx.lineTo(-2.8, -12.4); ctx.stroke(); },
    heroTorso(ctx, L, OUT, t) {
      const B = L.body, B2 = L.body2, A = L.accent, dk = "rgba(0,0,0,0.18)", lt = this.mix(B, "#ffffff", 0.2), SD = (c) => this.mix(c, "#1a1030", 0.38);
      switch (L.style) {
        case "robe": { // long robe: a shaped body with a cel shadow and a lit edge, a front panel with trims, a sash with a hanging end, a patterned hem, a collar, a scalloped mantle, folds
          const robe = () => { ctx.moveTo(-11, -30.5); ctx.quadraticCurveTo(0, -34.5, 11, -30.5); ctx.quadraticCurveTo(13, -18, 14, 0); ctx.lineTo(-14, 0); ctx.quadraticCurveTo(-13, -18, -11, -30.5); ctx.closePath(); };
          this.fs(ctx, B, OUT, robe);
          this.cel(ctx, robe, -15, -32, 10.5, 33, 0.3); // the dark side: a crisp terminator
          ctx.strokeStyle = this.mix(B, "#ffffff", 0.3); ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(10.6, -29); ctx.quadraticCurveTo(12.2, -18, 13.2, -1); ctx.stroke(); // lit edge
          this.fs(ctx, B2, null, () => { ctx.moveTo(-3.5, -30); ctx.lineTo(4.5, -30); ctx.lineTo(7, 0); ctx.lineTo(-6, 0); ctx.closePath(); }); // front panel
          ctx.strokeStyle = A; ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(-6, 0); ctx.lineTo(-3.5, -30); ctx.moveTo(7, 0); ctx.lineTo(4.5, -30); ctx.stroke(); // the panel's trims
          ctx.strokeStyle = "rgba(0,0,0,0.18)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(10, -14); ctx.lineTo(11.5, -1); ctx.moveTo(-11, -11); ctx.lineTo(-12.5, -1); ctx.stroke(); // folds
                    if (!L.tatter) { ctx.fillStyle = this.mix(B, "#000000", 0.28); ctx.fillRect(-14.4, -3.4, 28.8, 3.4); ctx.fillStyle = A; for (let i = 0; i < 7; i++) { ctx.beginPath(); ctx.arc(-12 + i * 4, -1.7, 0.6, 0, TAU); ctx.fill(); } ctx.fillStyle = "rgba(255,255,255,0.12)"; ctx.fillRect(-14.2, -3.3, 28.4, 0.6); } // the hem: a band with a row of dots and a lit edge
          else { const zig = () => { ctx.moveTo(14.4, -1); for (let i = 0; i < 8; i++) { const x = 14.4 - (i + 0.5) * 3.6; ctx.lineTo(x + 1.8, -1 + (i % 2 ? 2.8 : 1.3)); ctx.lineTo(x - 1.8, -1); } }; // a tattered hem: the cloth hangs in rags
            ctx.beginPath(); zig(); ctx.lineTo(-14.4, -3.4); ctx.lineTo(14.4, -3.4); ctx.closePath(); ctx.fillStyle = this.mix(B, "#000000", 0.28); ctx.fill(); ctx.beginPath(); zig(); ctx.strokeStyle = OUT; ctx.lineWidth = this.lw; ctx.stroke(); }
          ctx.fillStyle = A; ctx.fillRect(-12.5, -17.5, 25, 3.4); ctx.fillStyle = "rgba(0,0,0,0.25)"; ctx.fillRect(-12.5, -14.6, 25, 0.8); ctx.fillStyle = "rgba(255,255,255,0.32)"; ctx.fillRect(-12, -17.2, 24, 0.6); // sash
          this.fs(ctx, this.mix(A, "#000000", 0.15), OUT, () => { ctx.moveTo(-6.2, -14.6); ctx.lineTo(-2.4, -14.6); ctx.lineTo(-1.4, -6); ctx.lineTo(-3.4, -8.2); ctx.lineTo(-5.2, -5.6); ctx.closePath(); }); ctx.fillStyle = "rgba(255,255,255,0.3)"; ctx.fillRect(-4.8, -13.8, 0.6, 6); // the sash's hanging end and its lit fold
          this.fs(ctx, this.mix(B, "#ffffff", 0.15), OUT, () => { ctx.moveTo(-7, -30); ctx.quadraticCurveTo(0, -26, 7, -30); ctx.quadraticCurveTo(0, -33, -7, -30); ctx.closePath(); }); // collar
          // shoulder mantle (capelet): scalloped layers in the secondary colour with a trim edge and a shaded underside
          this.fs(ctx, B2, OUT, () => { ctx.moveTo(-12, -30); ctx.quadraticCurveTo(-13, -24, -11, -21); ctx.quadraticCurveTo(-8, -19, -5.5, -22); ctx.quadraticCurveTo(-3, -18.5, 0, -22); ctx.quadraticCurveTo(3, -18.5, 5.5, -22); ctx.quadraticCurveTo(8, -19, 11, -21); ctx.quadraticCurveTo(13, -24, 12, -30); ctx.quadraticCurveTo(0, -34.5, -12, -30); ctx.closePath(); });
          this.cel(ctx, () => { ctx.moveTo(-12, -30); ctx.quadraticCurveTo(-13, -24, -11, -21); ctx.quadraticCurveTo(-8, -19, -5.5, -22); ctx.quadraticCurveTo(-3, -18.5, 0, -22); ctx.quadraticCurveTo(3, -18.5, 5.5, -22); ctx.quadraticCurveTo(8, -19, 11, -21); ctx.quadraticCurveTo(13, -24, 12, -30); ctx.quadraticCurveTo(0, -34.5, -12, -30); ctx.closePath(); }, -13, -31, 7.5, 11, 0.26);
          ctx.strokeStyle = this.mix(B2, "#ffffff", 0.32); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(0, -32.6); ctx.quadraticCurveTo(8, -32.4, 11.6, -28); ctx.stroke(); // the mantle's lit edge
          ctx.strokeStyle = A; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(-11, -21.2); ctx.quadraticCurveTo(-8, -19.2, -5.5, -22); ctx.quadraticCurveTo(-3, -18.7, 0, -22); ctx.quadraticCurveTo(3, -18.7, 5.5, -22); ctx.quadraticCurveTo(8, -19.2, 11, -21.2); ctx.stroke();
          ctx.strokeStyle = "rgba(255,255,255,0.12)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(-8, -19); ctx.quadraticCurveTo(-6, -12, -7, -2); ctx.moveTo(2, -19); ctx.quadraticCurveTo(3, -12, 2, -2); ctx.stroke(); // folds
          if (L.stole) { const ST = L.stole; ctx.fillStyle = ST; ctx.fillRect(-5.6, -29, 2.6, 27); ctx.fillRect(3.2, -29, 2.6, 27); ctx.fillStyle = this.mix(ST, "#000000", 0.28); ctx.fillRect(-5.6, -29, 0.7, 27); ctx.fillRect(3.2, -29, 0.7, 27); ctx.fillStyle = L.body2; ctx.fillRect(-5.2, -6, 1.8, 2.4); ctx.fillRect(3.6, -6, 1.8, 2.4); } // the stole: two bands with their fringes
          if (L.sun) { const SU = L.sun; ctx.save(); ctx.shadowColor = SU; ctx.shadowBlur = 6; ctx.fillStyle = SU; ctx.beginPath(); for (let i = 0; i < 16; i++) { const r = i % 2 ? 2.4 : 4.8, q = (i / 16) * TAU; ctx.lineTo(-4 + Math.cos(q) * r, -22.5 + Math.sin(q) * r); } ctx.closePath(); ctx.fill(); ctx.restore(); ctx.fillStyle = "#fff6d8"; ctx.beginPath(); ctx.arc(-4, -22.5, 1.9, 0, TAU); ctx.fill(); } // the sun emblem on the chest, clear of the arm
          if (L.runes) { ctx.save(); ctx.shadowColor = L.runes; ctx.shadowBlur = 5; ctx.fillStyle = L.runes; for (const [rx, ry, rr] of [[0.5, -25, 1.4], [-3.4, -17, 1], [4.2, -12, 1.1], [0.5, -6, 0.8]]) { ctx.beginPath(); ctx.moveTo(rx, ry - rr); ctx.lineTo(rx + rr * 0.8, ry); ctx.lineTo(rx, ry + rr); ctx.lineTo(rx - rr * 0.8, ry); ctx.closePath(); ctx.fill(); } ctx.restore(); } // glowing runes down the robe
          if (L.fireCollar) { const fl = Math.floor(t * 14); for (let i = 0; i < 7; i++) { const x = -8.4 + i * 2.8, h = 3 + 2.8 * this.lh(fl + i * 2.1), bx = x + (this.lh(fl * 1.3 + i) - 0.5) * 1.6; // flames licking up from the collar
            this.fs(ctx, i % 2 ? "#ff7a2f" : "#ffb03a", null, () => { ctx.moveTo(x - 1.5, -28.5); ctx.quadraticCurveTo(x - 1.9, -28.5 - h * 0.5, bx, -28.5 - h); ctx.quadraticCurveTo(x + 1.9, -28.5 - h * 0.5, x + 1.5, -28.5); ctx.closePath(); });
            this.fs(ctx, "#fff1c4", null, () => { ctx.moveTo(x - 0.6, -28.7); ctx.quadraticCurveTo(x - 0.8, -28.5 - h * 0.3, bx * 0.5 + x * 0.5, -28.5 - h * 0.5); ctx.quadraticCurveTo(x + 0.8, -28.5 - h * 0.3, x + 0.6, -28.7); ctx.closePath(); }); } } // a collar of fire
          this.pouch(ctx, L, OUT);
          break;
        }
        case "armor": { // lamellar faulds, a two-tone cuirass with a bevel and a cel shadow, a gorget, a tabard with a cross, rivets, a belt with a buckle
          for (let i = 0; i < 3; i++) this.fs(ctx, i % 2 ? this.mix(B2, "#ffffff", 0.08) : B2, OUT, () => this.rrect(ctx, -11 + i * 0.7, -14 + i * 3.3, 22 - i * 1.4, 3.8, 1.6));
          ctx.strokeStyle = "rgba(255,255,255,0.22)"; ctx.lineWidth = 0.7; ctx.beginPath(); for (let i = 0; i < 3; i++) { ctx.moveTo(-10 + i * 0.7, -12.4 + i * 3.3); ctx.lineTo(10 - i * 0.7, -12.4 + i * 3.3); } ctx.stroke(); // lit fauld edges
          ctx.fillStyle = "rgba(0,0,0,0.3)"; for (let i = 0; i < 3; i++) for (const rx of [-6, -2, 2, 6]) { ctx.beginPath(); ctx.arc(rx + i * 0.7, -10.8 + i * 3.3, 0.45, 0, TAU); ctx.fill(); } // lamellar lacing
          const cuirass = () => { ctx.moveTo(-12, -30); ctx.quadraticCurveTo(0, -34.5, 12, -30); ctx.lineTo(10, -16); ctx.quadraticCurveTo(0, -12, -10, -16); ctx.closePath(); };
          this.fs(ctx, B, OUT, cuirass);
          this.cel(ctx, cuirass, -13, -31, 7, 20, 0.3); // the back in shadow
          this.fs(ctx, this.mix(B, "#ffffff", 0.16), null, () => { ctx.moveTo(-11, -29.4); ctx.quadraticCurveTo(0, -33.6, 11, -29.4); ctx.lineTo(9.6, -23); ctx.quadraticCurveTo(0, -19.5, -9.6, -23); ctx.closePath(); }); // the upper plate, lighter
          ctx.strokeStyle = this.mix(B, "#ffffff", 0.45); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(-10, -29); ctx.quadraticCurveTo(0, -33.5, 10, -29); ctx.stroke(); // the bevel's light
          ctx.strokeStyle = "rgba(0,0,0,0.28)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(-9.6, -23); ctx.quadraticCurveTo(0, -19.5, 9.6, -23); ctx.stroke(); // the plate's lower edge
          ctx.strokeStyle = "rgba(0,0,0,0.25)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(-1, -30); ctx.lineTo(-1.5, -14); ctx.stroke(); // cuirass seam
          ctx.strokeStyle = this.mix(B, "#ffffff", 0.3); ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(11.4, -29); ctx.lineTo(9.6, -17); ctx.stroke(); // lit edge
          if (L.fur) { const F = L.fur, FD = this.mix(F, "#000000", 0.3); // a fur mantle: a row of tufts round the shoulders, shaded beneath the head
            this.fs(ctx, F, OUT, () => { ctx.moveTo(-12.5, -30); ctx.quadraticCurveTo(-13.5, -26, -11, -25); ctx.quadraticCurveTo(-9, -23.5, -7, -26); ctx.quadraticCurveTo(-5, -23.5, -3, -26.5); ctx.quadraticCurveTo(0, -24, 3, -26.5); ctx.quadraticCurveTo(5, -23.5, 7, -26); ctx.quadraticCurveTo(9, -23.5, 11, -25); ctx.quadraticCurveTo(13.5, -26, 12.5, -30); ctx.quadraticCurveTo(0, -34, -12.5, -30); ctx.closePath(); });
            this.cel(ctx, () => { ctx.moveTo(-12.5, -30); ctx.quadraticCurveTo(-13.5, -26, -11, -25); ctx.quadraticCurveTo(-9, -23.5, -7, -26); ctx.quadraticCurveTo(-5, -23.5, -3, -26.5); ctx.quadraticCurveTo(0, -24, 3, -26.5); ctx.quadraticCurveTo(5, -23.5, 7, -26); ctx.quadraticCurveTo(9, -23.5, 11, -25); ctx.quadraticCurveTo(13.5, -26, 12.5, -30); ctx.quadraticCurveTo(0, -34, -12.5, -30); ctx.closePath(); }, -14, -35, 7, 12, 0.26);
            ctx.strokeStyle = FD; ctx.lineWidth = 0.8; ctx.beginPath(); for (const [x, y] of [[-9, -28.5], [-5, -27.5], [0, -28.5], [5, -27.5], [9, -28.5]]) { ctx.moveTo(x, y); ctx.lineTo(x + 1, y + 2.2); } ctx.stroke(); ctx.fillStyle = "rgba(255,255,255,0.3)"; ctx.beginPath(); ctx.ellipse(6, -30.6, 4, 1, -0.2, 0, TAU); ctx.fill(); }
          this.fs(ctx, B2, OUT, () => this.rrect(ctx, -5, -33.5, 11, 4, 2)); // gorget
          if (L.tabard !== false) this.fs(ctx, L.tabard || A, null, () => { ctx.moveTo(-3, -22); ctx.lineTo(4, -22); ctx.lineTo(3, -9); ctx.lineTo(0.5, -6.5); ctx.lineTo(-2, -9); ctx.closePath(); });
          if (L.tabard !== false && L.cross) { ctx.fillStyle = L.cross; ctx.fillRect(-0.3, -20.5, 1.8, 11); ctx.fillRect(-2.2, -17, 5.6, 1.8); } // a heraldic cross on the surcoat
          else { ctx.fillStyle = "rgba(0,0,0,0.3)"; ctx.beginPath(); ctx.arc(0.5, -16, 1.6, 0, TAU); ctx.fill(); }
          ctx.strokeStyle = "rgba(255,255,255,0.3)"; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(-2.4, -21); ctx.lineTo(-1.4, -9.4); ctx.moveTo(3.4, -21); ctx.lineTo(2.4, -9.4); ctx.stroke(); // the tabard's stitched edges
          ctx.fillStyle = this.mix(B, "#ffffff", 0.55); for (const [x, y] of [[-8, -27], [8, -27], [-7, -19], [7, -19]]) { ctx.beginPath(); ctx.arc(x, y, 0.8, 0, TAU); ctx.fill(); }
          ctx.fillStyle = L.belt || "#2a1c12"; ctx.fillRect(-10, -14.5, 20, 2.4); ctx.fillStyle = this.mix(A, "#ffffff", 0.25); ctx.fillRect(-1.8, -14.9, 3.6, 3.2); ctx.fillStyle = "rgba(0,0,0,0.35)"; ctx.fillRect(-0.9, -14.2, 1.8, 1.8); // buckle
          break;
        }
        case "coat": { // inner shirt, lapels, a high collar, buttons, a belt with buckle, pocket flaps, a cel shadow and a lit edge
          const shirt = L.shirt || this.mix(B2, "#ffffff", 0.3);
          this.fs(ctx, shirt, null, () => { ctx.moveTo(-4.5, -31); ctx.lineTo(6.5, -31); ctx.lineTo(3, -12); ctx.lineTo(-1.5, -12); ctx.closePath(); });
          const coat = () => { ctx.moveTo(-11, -30); ctx.quadraticCurveTo(0, -34.5, 11, -30); ctx.lineTo(11.5, -6); ctx.lineTo(12.5, 0); ctx.lineTo(-12.5, 0); ctx.lineTo(-11.5, -6); ctx.closePath(); };
          this.fs(ctx, B, OUT, coat);
          this.cel(ctx, coat, -13, -31, 7.5, 32, 0.3); // the dark side
          ctx.strokeStyle = this.mix(B, "#ffffff", 0.3); ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(10.8, -29); ctx.lineTo(11.3, -7); ctx.stroke(); // lit edge
          this.fs(ctx, lt, OUT, () => { ctx.moveTo(-4.5, -31); ctx.lineTo(-9, -24); ctx.lineTo(-3.5, -19); ctx.lineTo(-1.5, -28); ctx.closePath(); });
          this.fs(ctx, lt, OUT, () => { ctx.moveTo(6.5, -31); ctx.lineTo(9, -23); ctx.lineTo(3.5, -18.5); ctx.lineTo(3, -28); ctx.closePath(); });
          this.fs(ctx, this.mix(B, "#ffffff", 0.1), OUT, () => { ctx.moveTo(-5.5, -30.5); ctx.lineTo(-7.5, -34.5); ctx.lineTo(-1, -31.5); ctx.closePath(); }); this.fs(ctx, this.mix(B, "#ffffff", 0.1), OUT, () => { ctx.moveTo(7.5, -30.5); ctx.lineTo(9.5, -34.5); ctx.lineTo(3, -31.5); ctx.closePath(); }); // the high collar's points
          if (L.emblem) { // a lightning bolt on the chest
            ctx.fillStyle = this.hexA(L.emblem, 0.35); ctx.beginPath(); ctx.moveTo(2.2, -25); ctx.lineTo(-3, -18.6); ctx.lineTo(-0.4, -18.6); ctx.lineTo(-2.2, -14); ctx.lineTo(3.4, -20.6); ctx.lineTo(0.8, -20.6); ctx.closePath(); ctx.fill();
            ctx.fillStyle = L.emblem; ctx.beginPath(); ctx.moveTo(1.2, -24); ctx.lineTo(-1.6, -19.2); ctx.lineTo(0.2, -19.2); ctx.lineTo(-1.2, -15.2); ctx.lineTo(2.4, -20.4); ctx.lineTo(0.6, -20.4); ctx.closePath(); ctx.fill(); }
          ctx.strokeStyle = "rgba(255,255,255,0.12)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(-9, -5); ctx.quadraticCurveTo(-10, -2, -9.5, 0); ctx.moveTo(9, -5); ctx.quadraticCurveTo(10, -2, 9.5, 0); ctx.stroke();
          ctx.fillStyle = A; for (const y of [-18, -15]) { ctx.beginPath(); ctx.arc(0.8, y, 0.9, 0, TAU); ctx.fill(); } ctx.fillStyle = "rgba(255,255,255,0.55)"; for (const y of [-18, -15]) { ctx.beginPath(); ctx.arc(0.55, y - 0.3, 0.3, 0, TAU); ctx.fill(); }
          if (L.bandolier) { // a leather strap across the chest with two tool pockets
            this.fs(ctx, L.bandolier, OUT, () => { ctx.moveTo(6.5, -30.5); ctx.lineTo(10, -28.5); ctx.lineTo(-6, -8); ctx.lineTo(-9.5, -10); ctx.closePath(); });
            ctx.fillStyle = this.mix(L.bandolier, "#000000", 0.3); ctx.fillRect(1.2, -22.5, 3.6, 3.4); ctx.fillRect(-3.4, -16.5, 3.6, 3.4);
          }
          ctx.fillStyle = "#2a1c12"; ctx.fillRect(-11, -12, 22, 2.6); ctx.fillStyle = A; ctx.fillRect(-1.6, -12.3, 3.2, 3.2); ctx.fillStyle = "rgba(255,255,255,0.45)"; ctx.fillRect(-1.2, -11.9, 1, 0.8);
          ctx.strokeStyle = "rgba(0,0,0,0.3)"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(-9.5, -8); ctx.lineTo(-5.5, -8); ctx.moveTo(6.5, -8); ctx.lineTo(10.5, -8); ctx.stroke();
          ctx.strokeStyle = "rgba(255,255,255,0.25)"; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(-9.3, -7.4); ctx.lineTo(-5.7, -7.4); ctx.moveTo(6.7, -7.4); ctx.lineTo(10.3, -7.4); ctx.stroke(); // flap stitches
          this.fs(ctx, this.mix(B, "#000000", 0.22), OUT, () => { ctx.moveTo(-10, -30); ctx.lineTo(-6, -31.5); ctx.lineTo(-7, -6); ctx.lineTo(-11, -6); ctx.lineTo(-12, 0); ctx.lineTo(-10.5, 0); ctx.closePath(); }); // the coat's tail
          this.pouch(ctx, L, OUT);
          break;
        }
        default: { // tunic: a shaped body with a cel shadow and a lit edge, shoulder seams, a V collar with lacing, a leather belt with a buckle, a patterned hem, folds
          const tunic = () => { ctx.moveTo(-11, -30); ctx.quadraticCurveTo(-12.5, -21, -9, -15); ctx.lineTo(-10, -9); ctx.lineTo(10, -9); ctx.lineTo(9, -15); ctx.quadraticCurveTo(12.5, -21, 11, -30); ctx.quadraticCurveTo(0, -33.5, -11, -30); ctx.closePath(); };
          this.fs(ctx, B, OUT, tunic);
          this.cel(ctx, tunic, -13, -31, 8, 23, 0.3); // the dark side
          ctx.strokeStyle = this.mix(B, "#ffffff", 0.3); ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(10.6, -29); ctx.quadraticCurveTo(11.8, -21, 9.2, -15.5); ctx.stroke(); // lit edge
          ctx.strokeStyle = "rgba(0,0,0,0.22)"; ctx.lineWidth = 0.9; ctx.beginPath(); ctx.moveTo(9.5, -29.6); ctx.quadraticCurveTo(7, -27.5, 6.2, -25); ctx.moveTo(-9.5, -29.6); ctx.quadraticCurveTo(-7, -27.5, -6.2, -25); ctx.stroke(); // shoulder seams
          ctx.strokeStyle = "rgba(255,255,255,0.14)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(-7, -20); ctx.quadraticCurveTo(-8, -15, -7, -10); ctx.moveTo(3, -19); ctx.quadraticCurveTo(4, -15, 3, -10); ctx.stroke(); // folds
          this.fs(ctx, L.skin, OUT, () => { ctx.moveTo(-3, -31); ctx.lineTo(4, -31); ctx.lineTo(1, -25); ctx.closePath(); });
          ctx.strokeStyle = this.mix(B, "#ffffff", 0.28); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(-3.6, -30.6); ctx.lineTo(0.6, -24.6); ctx.lineTo(4.6, -30.6); ctx.stroke(); // the collar's rim
          ctx.strokeStyle = "rgba(255,255,255,0.5)"; ctx.lineWidth = 0.7; ctx.beginPath(); ctx.moveTo(-1.2, -29.2); ctx.lineTo(2.4, -28); ctx.moveTo(2.4, -29.2); ctx.lineTo(-1.2, -28); ctx.moveTo(-0.6, -27.4); ctx.lineTo(2, -26.4); ctx.moveTo(2, -27.4); ctx.lineTo(-0.6, -26.4); ctx.stroke(); // lacing across the collar
          ctx.fillStyle = this.mix(B, "#000000", 0.28); ctx.fillRect(-10.3, -10.6, 20.6, 1.6); ctx.strokeStyle = A; ctx.lineWidth = 0.7; ctx.beginPath(); for (let i = 0; i < 9; i++) { ctx.moveTo(-9.6 + i * 2.4, -9.3); ctx.lineTo(-8.4 + i * 2.4, -10.3); } ctx.stroke(); // the hem band with a stitch pattern
          const belt = L.belt || "#3a2a1a";
          ctx.fillStyle = belt; ctx.fillRect(-10.4, -14.2, 20.8, 3.2); ctx.fillStyle = "rgba(0,0,0,0.3)"; ctx.fillRect(-10.4, -11.6, 20.8, 0.7); ctx.fillStyle = "rgba(255,255,255,0.14)"; ctx.fillRect(-10, -14, 20, 0.6); for (const bx of [-7.4, 6.4]) { ctx.fillStyle = "rgba(0,0,0,0.35)"; ctx.beginPath(); ctx.arc(bx, -12.6, 0.5, 0, TAU); ctx.fill(); } // belt: holes, its light
          ctx.fillStyle = this.mix(A, "#ffffff", 0.2); ctx.fillRect(-1.8, -14.6, 3.8, 3.8); ctx.fillStyle = belt; ctx.fillRect(-0.9, -13.7, 2, 2); ctx.fillStyle = "rgba(255,255,255,0.5)"; ctx.fillRect(-1.4, -14.2, 1.2, 0.6); // buckle: frame, hole, light
          this.pouch(ctx, L, OUT);
        }
      }
      this.ao(ctx, 1, -31, 8.5, 2.4, 0.3); // the head's shadow on the shoulders
    },
    heroHead(ctx, L, t, o, OUT, hx, hy, P) {
      ctx.fillStyle = this.mix(L.skin, "#000000", 0.12); ctx.fillRect(hx - 2.5, hy + 7, 5, 5); // neck
      if (L.head === "skull" && L.hat !== "hood") { const k = L.headScale || 1; ctx.save(); if (k !== 1) { ctx.translate(hx, hy); ctx.scale(k, k); ctx.translate(-hx, -hy); } this.heroSkull(ctx, L, t, OUT, hx, hy, o); ctx.restore(); return; }
      if (L.hair && L.hairStyle === "long" && L.hat !== "hood") this.heroHairBack(ctx, L, t, OUT, hx, hy);
      if (L.hat === "hood") { // pointed cowl: outer shell, darker inner rim, face opening with a shaded left edge
        const g = ctx.createLinearGradient(hx - 12, hy - 12, hx + 12, hy + 8); g.addColorStop(0, this.mix(L.body, "#ffffff", 0.12)); g.addColorStop(1, this.mix(L.body, "#000000", 0.2));
        this.fs(ctx, g, OUT, () => { ctx.moveTo(hx - 12, hy + 9); ctx.quadraticCurveTo(hx - 15, hy - 6, hx - 7, hy - 13); ctx.quadraticCurveTo(hx - 1, hy - 19, hx - 9, hy - 25); ctx.quadraticCurveTo(hx + 6, hy - 19, hx + 12, hy - 9); ctx.quadraticCurveTo(hx + 14, hy - 1, hx + 12, hy + 9); ctx.closePath(); });
        if (L.hoodRim) { ctx.save(); ctx.strokeStyle = L.hoodRim; ctx.lineWidth = 1.1; ctx.globalAlpha *= 0.85; ctx.beginPath(); ctx.moveTo(hx - 12, hy + 9); ctx.quadraticCurveTo(hx - 15, hy - 6, hx - 7, hy - 13); ctx.quadraticCurveTo(hx - 1, hy - 19, hx - 9, hy - 25); ctx.quadraticCurveTo(hx + 6, hy - 19, hx + 12, hy - 9); ctx.quadraticCurveTo(hx + 14, hy - 1, hx + 12, hy + 9); ctx.stroke(); ctx.restore(); }
        if (L.head === "skull") { // the flaming skull sits in the cowl's opening, the fire bursting out past the point
          this.fs(ctx, this.mix(L.body, "#000000", 0.5), null, () => ctx.ellipse(hx + 0.6, hy + 0.8, 10.9, 11.4, 0, 0, TAU)); // the dark inside of the cowl round the skull
          this.heroSkull(ctx, L, t, OUT, hx, hy, o);
          return;
        }
        this.fs(ctx, this.mix(L.body, "#000000", 0.35), null, () => ctx.ellipse(hx + 2, hy + 1, 9.2, 9.8, 0, 0, TAU)); // inner rim
        this.fs(ctx, this.mix(L.skin, "#000000", 0.1), OUT, () => ctx.ellipse(hx + 2.5, hy + 1.5, 7.2, 8.2, 0, 0, TAU));
        const g2 = ctx.createLinearGradient(hx - 5, hy, hx + 6, hy); g2.addColorStop(0, "rgba(0,0,0,0.55)"); g2.addColorStop(1, "rgba(0,0,0,0)"); ctx.fillStyle = g2; ctx.beginPath(); ctx.ellipse(hx + 2.5, hy + 1.5, 7.2, 8.2, 0, 0, TAU); ctx.fill();
        if (L.skullFace) { // a grinning skull in the cowl's shadow: dark sockets with glowing pupils, the nasal cavity, a wide seam of teeth
          ctx.fillStyle = "#120e1a"; ctx.beginPath(); ctx.ellipse(hx + 0.6, hy + 0.3, 2.3, 2.7, 0, 0, TAU); ctx.ellipse(hx + 6, hy + 0.3, 2.3, 2.7, 0, 0, TAU); ctx.fill();
          ctx.beginPath(); ctx.moveTo(hx + 3.9, hy + 2.8); ctx.lineTo(hx + 4.9, hy + 5); ctx.lineTo(hx + 2.9, hy + 5); ctx.closePath(); ctx.fill(); // nasal cavity
          ctx.fillStyle = "#120e1a"; ctx.beginPath(); ctx.ellipse(hx + 3.4, hy + 6.6, 3.8, 1.7, 0, 0, TAU); ctx.fill(); // the grin, too wide
          ctx.fillStyle = "#e8e4d8"; ctx.fillRect(hx + 0.3, hy + 5.7, 6.2, 0.9); ctx.fillRect(hx + 0.8, hy + 7.3, 5.2, 0.7); // the teeth rows
          ctx.fillStyle = "#120e1a"; for (let i = 0; i < 5; i++) ctx.fillRect(hx + 1 + i * 1.25, hy + 5.6, 0.35, 1); // tooth seams
          ctx.save(); ctx.shadowColor = L.eyesColor || L.accent; ctx.shadowBlur = 7; ctx.fillStyle = L.eyesColor || L.accent; ctx.beginPath(); ctx.arc(hx + 0.9, hy + 0.5, 1, 0, TAU); ctx.arc(hx + 6.3, hy + 0.5, 1, 0, TAU); ctx.fill(); ctx.restore(); // the glowing pupils
          ctx.fillStyle = "rgba(255,255,255,0.55)"; ctx.beginPath(); ctx.arc(hx + 1.2, hy + 0.1, 0.35, 0, TAU); ctx.fill(); // a catch-light
        } else {
        ctx.fillStyle = this.mix(L.skin, "#ffffff", 0.15); ctx.beginPath(); ctx.ellipse(hx + 8.5, hy + 2.5, 1.6, 1.1, 0, 0, TAU); ctx.fill(); // nose tip
        this.heroEyes(ctx, L, t, o, hx - 0.5, hy + 0.5);
        if (P && P.mouth) { ctx.fillStyle = "#2a1414"; ctx.beginPath(); ctx.ellipse(hx + 6, hy + 6, 1.6, 1.1, 0, 0, TAU); ctx.fill(); }
        else { ctx.strokeStyle = "rgba(60,30,20,0.7)"; ctx.lineWidth = 1.1; ctx.beginPath(); ctx.arc(hx + 5.4, hy + 4.6, 2.2, 0.25, Math.PI - 0.5); ctx.stroke(); }
        }
        ctx.strokeStyle = "rgba(255,255,255,0.14)"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(hx - 8, hy - 14); ctx.quadraticCurveTo(hx - 1, hy - 18, hx - 7, hy - 23); ctx.stroke(); // fold highlight
        ctx.strokeStyle = "rgba(0,0,0,0.25)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx - 10, hy - 4); ctx.lineTo(hx - 11, hy + 7); ctx.stroke();
        return;
      }
      // the head as a lit sphere: the shadow tone all over, the lit sphere offset toward the light (upper-right), a lighter core, then the outline
      ctx.save(); ctx.beginPath(); ctx.arc(hx, hy, 9.5, 0, TAU); ctx.clip();
      ctx.fillStyle = this.mix(L.skin, "#2a1830", 0.34); ctx.fillRect(hx - 10, hy - 10, 20, 20);
      ctx.fillStyle = L.skin; ctx.beginPath(); ctx.arc(hx + 2.4, hy - 2.2, 9.5, 0, TAU); ctx.fill();
      ctx.fillStyle = this.mix(L.skin, "#ffffff", 0.16); ctx.beginPath(); ctx.arc(hx + 4.8, hy - 4.4, 5.6, 0, TAU); ctx.fill();
      ctx.restore(); this.circ(ctx, hx, hy, 9.5, null, OUT);
      ctx.fillStyle = "rgba(255,255,255,0.34)"; ctx.beginPath(); ctx.ellipse(hx + 3.4, hy - 5.8, 1.9, 1.1, -0.5, 0, TAU); ctx.fill(); // specular
      ctx.fillStyle = "rgba(255,255,255,0.12)"; ctx.beginPath(); ctx.ellipse(hx + 4, hy + 6.5, 2.2, 1.4, 0, 0, TAU); ctx.fill(); // chin light
      if (!L.beard && L.brow !== "angry" && L.eyes !== "glow" && L.eyes !== "closed") { ctx.fillStyle = "rgba(232,96,110,0.2)"; ctx.beginPath(); ctx.ellipse(hx + 1.2, hy + 3.2, 1.7, 1, 0, 0, TAU); ctx.ellipse(hx + 7.8, hy + 3.4, 1.4, 0.9, 0, 0, TAU); ctx.fill(); } // cheeks
      ctx.fillStyle = "rgba(0,0,0,0.14)"; ctx.beginPath(); ctx.ellipse(hx + 9.4, hy + 2.6, 1.1, 0.6, 0.3, 0, TAU); ctx.fill(); // the nose's shadow
      this.circ(ctx, hx - 9.3, hy + 1.2, 2.3, this.mix(L.skin, "#000000", 0.08), OUT); // ear
      ctx.strokeStyle = "rgba(0,0,0,0.2)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.arc(hx - 9.3, hy + 1.2, 1.2, Math.PI * 0.15, Math.PI * 1.05); ctx.stroke(); // inner ear
      this.fs(ctx, this.mix(L.skin, "#ffffff", 0.12), OUT, () => { ctx.moveTo(hx + 9, hy - 1.2); ctx.quadraticCurveTo(hx + 12.2, hy + 1.4, hx + 9, hy + 3.2); ctx.closePath(); }); // nose
      if (L.hair && L.hat !== "fizz" && L.hat !== "hood") this.heroHair(ctx, L, t, OUT, hx, hy);
      if (L.beard) this.heroBeard(ctx, L, OUT, hx, hy);
      this.heroEyes(ctx, L, t, o, hx, hy);
      this.heroBrows(ctx, L, hx, hy);
      if (L.beard) { /* the moustache covers the mouth */ }
      else if (P && P.mouth) { ctx.fillStyle = "#2a1414"; ctx.beginPath(); ctx.ellipse(hx + 6, hy + 4.6, 1.7, 1.3, 0, 0, TAU); ctx.fill(); }
      else if (L.mouth === "flat") { ctx.strokeStyle = "rgba(60,30,20,0.75)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx + 4.2, hy + 4.3); ctx.lineTo(hx + 7.8, hy + 4.1); ctx.stroke(); }
      else { ctx.strokeStyle = "rgba(60,30,20,0.7)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(hx + 5.6, hy + 3.8, 2.2, 0.25, Math.PI - 0.5); ctx.stroke(); ctx.strokeStyle = "rgba(255,255,255,0.22)"; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.arc(hx + 5.6, hy + 4.6, 2.2, 0.4, Math.PI - 0.7); ctx.stroke(); } // the smile and its lit lower lip
    },
    heroSkull(ctx, L, t, OUT, hx, hy, o) { // a flaming skull: cranium and jaw in one outline, ember-lit sockets, a nasal cavity, a row of teeth; a plume of fire streams back off the whole crown (white-hot core → yellow → orange → red tips) and sheds embers
      const BONE = L.skin, DK = "#1c1210", EC = L.eyesColor || "#ffb347", fl = Math.floor(t * 12), mv = o && o.moving ? -1 : 0;
      const skull = () => { ctx.moveTo(hx - 9.6, hy - 1.5); ctx.arc(hx, hy - 1.5, 9.6, Math.PI, 0); ctx.quadraticCurveTo(hx + 9.8, hy + 3, hx + 7.5, hy + 5.5); ctx.quadraticCurveTo(hx + 7, hy + 9.2, hx + 3.5, hy + 9.6); ctx.lineTo(hx - 3, hy + 9.6); ctx.quadraticCurveTo(hx - 7.5, hy + 9, hx - 8.3, hy + 5); ctx.quadraticCurveTo(hx - 9.4, hy + 2, hx - 9.6, hy - 1.5); ctx.closePath(); };
      this.fs(ctx, BONE, OUT, skull);
      this.cel(ctx, skull, hx - 10, hy + 1, 20, 10, 0.16, "20,12,10"); // the jaw in shadow
      this.cel(ctx, skull, hx - 10, hy - 11, 4.5, 14, 0.18, "20,12,10"); // the back of the skull
      this.cel(ctx, skull, hx - 10, hy - 11.5, 17, 7, 0.3, "255,150,70"); // the crown, lit warm from above by its own fire
      ctx.strokeStyle = "rgba(0,0,0,0.22)"; ctx.lineWidth = 0.9; ctx.beginPath(); ctx.moveTo(hx - 2.5, hy - 10.4); ctx.lineTo(hx - 1.2, hy - 8.2); ctx.lineTo(hx - 2.6, hy - 6.6); ctx.moveTo(hx + 6.2, hy - 8.6); ctx.lineTo(hx + 5.4, hy - 6.9); ctx.stroke(); // cracks
      ctx.strokeStyle = "rgba(0,0,0,0.3)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(hx + 8.4, hy + 2.6); ctx.quadraticCurveTo(hx + 6, hy + 4, hx + 7.4, hy + 5.4); ctx.stroke(); // the cheekbone
      for (const ex of [hx + 2.2, hx + 7]) { this.fs(ctx, DK, null, () => ctx.ellipse(ex, hy - 0.3, 2.45, 2.85, 0, 0, TAU)); } // sockets
      ctx.save(); ctx.shadowColor = EC; ctx.shadowBlur = 7; this.circ(ctx, hx + 2.5, hy - 0.2, 1.15, EC, null); this.circ(ctx, hx + 7.3, hy - 0.2, 1.15, EC, null); ctx.restore(); // embers in the sockets
      ctx.fillStyle = "rgba(255,255,255,0.6)"; ctx.beginPath(); ctx.arc(hx + 2.8, hy - 0.5, 0.4, 0, TAU); ctx.fill(); // a catch-light in the near eye
      this.fs(ctx, DK, null, () => { ctx.moveTo(hx + 4.6, hy + 2.2); ctx.lineTo(hx + 6.1, hy + 4.8); ctx.lineTo(hx + 3.7, hy + 4.8); ctx.closePath(); }); // nasal cavity
      ctx.fillStyle = DK; ctx.fillRect(hx - 3.4, hy + 6.1, 9.8, 0.9); for (let i = 0; i < 5; i++) ctx.fillRect(hx - 3 + i * 2.05, hy + 6.4, 0.8, 2.9); // the teeth: a dark gap line and dark seams between them
      // the plume: a soft glow behind, then tongues rooted round the crown from the brow to the nape, each leaning back, three layers each
      const gg = this.grad("fireglow", () => { const g = ctx.createRadialGradient(0, 0, 0, 0, 0, 1); g.addColorStop(0, "rgba(255,140,50,0.42)"); g.addColorStop(0.5, "rgba(255,110,40,0.16)"); g.addColorStop(1, "rgba(255,110,40,0)"); return g; });
      ctx.save(); ctx.translate(hx - 5 + mv * 2, hy - 14); ctx.scale(21, 17); ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(0, 0, 1, 0, TAU); ctx.fill(); ctx.restore();
      const tongue = (bx, by, h, w, l, col, k) => { const hh = h * k, ww = w * k; this.fs(ctx, col, null, () => { ctx.moveTo(bx - ww, by); ctx.quadraticCurveTo(bx - ww * 1.3, by - hh * 0.45, bx + l * k + (l < 0 ? -ww * 0.4 : 0), by - hh); ctx.quadraticCurveTo(bx + ww * 1.3, by - hh * 0.45, bx + ww, by); ctx.closePath(); }); };
      const TG = [[-0.42, 7, 3, -3.5], [-0.72, 11, 3.6, -5.5], [-1.02, 14, 3.8, -7], [-1.3, 15, 4, -9], [-1.56, 14, 3.7, -11], [-1.8, 12, 3.3, -12], [-2.02, 9, 2.8, -11], [-2.22, 6.5, 2.4, -8], [-2.5, 5, 2.2, -6]]; // [angle from the crown centre, height, half-width, lean]: brow → crown → nape
      for (let i = 0; i < TG.length; i++) { const [q, h0, w0, l0] = TG[i], h = h0 + 3 * this.lh(fl * 1.7 + i * 2.3), bx = hx + Math.cos(q) * 7.6 + mv * 1.2, by = hy - 1.5 + Math.sin(q) * 7.6, w = w0 + (i % 2) * 0.4, l = l0 - Math.sin(t * 3 + i) * 1.4 + mv * 2;
        tongue(bx, by, h, w, l, "#ff4a14", 1); tongue(bx, by, h, w, l, "#ff9a2e", 0.84); tongue(bx, by, h, w, l, "#ffd23a", 0.66); tongue(bx, by, h, w, l, "#fff1c4", 0.44); }
      for (let i = 0; i < 8; i++) { // embers shed off the plume, drifting up and back
        const ph = (t * 0.9 + this.lh(i * 3.7)) % 1, ex = hx - 6 - ph * 20 - this.lh(i * 5.1) * 9 + Math.sin(t * 2 + i) * 1.2, ey = hy - 12 - ph * 18 + this.lh(i * 2.3) * 5, er = 0.5 + 0.6 * this.lh(i * 7.9) * (1 - ph);
        ctx.fillStyle = i % 2 ? `rgba(255,176,58,${0.9 * (1 - ph)})` : `rgba(255,241,196,${0.8 * (1 - ph)})`; ctx.beginPath(); ctx.arc(ex, ey, er, 0, TAU); ctx.fill(); }
    },
    heroShield(ctx, L, arm, OUT) { // a kite shield strapped to the off arm: heraldic field, an inner rim, a cross
      const cx = arm.hx - 3, cy = arm.hy - 0.5, C = L.shield;
      this.fs(ctx, C, OUT, () => { ctx.moveTo(cx, cy - 9); ctx.quadraticCurveTo(cx + 7.2, cy - 9, cx + 7.2, cy - 2.5); ctx.quadraticCurveTo(cx + 7.2, cy + 4.5, cx, cy + 10.5); ctx.quadraticCurveTo(cx - 7.2, cy + 4.5, cx - 7.2, cy - 2.5); ctx.quadraticCurveTo(cx - 7.2, cy - 9, cx, cy - 9); ctx.closePath(); });
      ctx.strokeStyle = this.mix(C, "#000000", 0.22); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(cx, cy - 7.4); ctx.quadraticCurveTo(cx + 5.8, cy - 7.4, cx + 5.8, cy - 2.5); ctx.quadraticCurveTo(cx + 5.8, cy + 3.6, cx, cy + 8.8); ctx.quadraticCurveTo(cx - 5.8, cy + 3.6, cx - 5.8, cy - 2.5); ctx.quadraticCurveTo(cx - 5.8, cy - 7.4, cx, cy - 7.4); ctx.stroke();
      ctx.fillStyle = L.cross || L.accent; ctx.fillRect(cx - 1.1, cy - 6.5, 2.2, 12); ctx.fillRect(cx - 5, cy - 3.6, 10, 2.2);
      ctx.fillStyle = "rgba(255,255,255,0.22)"; ctx.fillRect(cx - 0.9, cy - 6.3, 0.7, 11.6); // the cross's light
      ctx.fillStyle = "rgba(0,0,0,0.3)"; for (const [rx, ry] of [[-4.6, -6.6], [4.6, -6.6], [-5.4, -2], [5.4, -2], [-3.4, 3.4], [3.4, 3.4]]) { ctx.beginPath(); ctx.arc(cx + rx, cy + ry, 0.5, 0, TAU); ctx.fill(); } // rivets
      ctx.fillStyle = "rgba(255,255,255,0.35)"; ctx.fillRect(cx - 6.2, cy - 8.2, 3, 1.2);
    },
    heroHair(ctx, L, t, OUT, hx, hy) { // the hair cap: hugs the skull, hairline above the brows, a tuft in front of the ear, a shine on the crown. Styles: short (default), messy (a jagged crown), long (+ locks in front of the ear and the far cheek; the back mass is heroHairBack)
      const HC = L.hair, st = L.hairStyle || "short";
      const hairline = () => { ctx.quadraticCurveTo(hx + 8.6, hy - 5.2, hx + 5, hy - 5.4); ctx.quadraticCurveTo(hx, hy - 5.6, hx - 4, hy - 4.6); ctx.quadraticCurveTo(hx - 7.5, hy - 3.8, hx - 10.4, hy - 1); };
      if (st === "messy") this.fs(ctx, HC, OUT, () => { ctx.moveTo(hx - 10.4, hy - 1); ctx.lineTo(hx - 11.2, hy - 5.6); ctx.lineTo(hx - 12.8, hy - 8.4); ctx.lineTo(hx - 10.4, hy - 9); ctx.lineTo(hx - 11.2, hy - 12.4); ctx.lineTo(hx - 8.8, hy - 11.4); ctx.lineTo(hx - 8.8, hy - 15); ctx.lineTo(hx - 6.4, hy - 12.8); ctx.lineTo(hx - 5.4, hy - 16.4); ctx.lineTo(hx - 3.4, hy - 13.4); ctx.lineTo(hx - 1.8, hy - 16); ctx.lineTo(hx - 0.4, hy - 13.2); ctx.lineTo(hx + 2.2, hy - 15.2); ctx.lineTo(hx + 3, hy - 12.4); ctx.lineTo(hx + 5.8, hy - 13.8); ctx.lineTo(hx + 6.6, hy - 11.2); ctx.lineTo(hx + 9.2, hy - 11.4); ctx.lineTo(hx + 9.6, hy - 8.6); ctx.lineTo(hx + 10.4, hy - 2.5); hairline(); ctx.closePath(); });
      else this.fs(ctx, HC, OUT, () => { ctx.moveTo(hx - 10.4, hy - 1); ctx.quadraticCurveTo(hx - 11, hy - 9, hx - 5, hy - 12.2); ctx.quadraticCurveTo(hx + 1, hy - 14.8, hx + 7, hy - 11.6); ctx.quadraticCurveTo(hx + 10.6, hy - 9, hx + 10.4, hy - 2.5); hairline(); ctx.closePath(); });
      ctx.strokeStyle = "rgba(16,10,30,0.26)"; ctx.lineWidth = 2.2; ctx.beginPath(); ctx.moveTo(hx + 9.6, hy - 3.2); hairline(); ctx.stroke(); // the hair's shadow on the forehead
      ctx.strokeStyle = this.mix(HC, "#000000", 0.28); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx + 9.6, hy - 3.6); hairline(); ctx.stroke(); // shade along the hairline
      if (st !== "messy") this.cel(ctx, () => { ctx.moveTo(hx - 10.4, hy - 1); ctx.quadraticCurveTo(hx - 11, hy - 9, hx - 5, hy - 12.2); ctx.quadraticCurveTo(hx + 1, hy - 14.8, hx + 7, hy - 11.6); ctx.quadraticCurveTo(hx + 10.6, hy - 9, hx + 10.4, hy - 2.5); hairline(); ctx.closePath(); }, hx - 11.5, hy - 15, 6.5, 15, 0.24); // the cap's dark side
      else this.cel(ctx, () => { ctx.moveTo(hx - 10.4, hy - 1); ctx.lineTo(hx - 11.2, hy - 5.6); ctx.lineTo(hx - 12.8, hy - 8.4); ctx.lineTo(hx - 10.4, hy - 9); ctx.lineTo(hx - 11.2, hy - 12.4); ctx.lineTo(hx - 8.8, hy - 11.4); ctx.lineTo(hx - 8.8, hy - 15); ctx.lineTo(hx - 6.4, hy - 12.8); ctx.lineTo(hx - 5.4, hy - 16.4); ctx.lineTo(hx - 3.4, hy - 13.4); ctx.lineTo(hx - 1.8, hy - 16); ctx.lineTo(hx - 0.4, hy - 13.2); ctx.lineTo(hx + 2.2, hy - 15.2); ctx.lineTo(hx + 3, hy - 12.4); ctx.lineTo(hx + 5.8, hy - 13.8); ctx.lineTo(hx + 6.6, hy - 11.2); ctx.lineTo(hx + 9.2, hy - 11.4); ctx.lineTo(hx + 9.6, hy - 8.6); ctx.lineTo(hx + 10.4, hy - 2.5); hairline(); ctx.closePath(); }, hx - 13.5, hy - 17, 8, 17, 0.24);
      ctx.strokeStyle = this.mix(HC, "#ffffff", 0.3); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx - 6, hy - 9.4); ctx.quadraticCurveTo(hx - 2, hy - 11.8, hx + 2.6, hy - 11.2); ctx.stroke(); // shine
      ctx.strokeStyle = this.mix(HC, "#000000", 0.2); ctx.lineWidth = 0.7; ctx.beginPath(); ctx.moveTo(hx - 7.6, hy - 5.8); ctx.quadraticCurveTo(hx - 5.4, hy - 9.4, hx - 1.8, hy - 10.8); ctx.moveTo(hx + 3.2, hy - 10.4); ctx.quadraticCurveTo(hx + 6.2, hy - 8.8, hx + 8, hy - 6.4); ctx.moveTo(hx - 4.2, hy - 5.2); ctx.quadraticCurveTo(hx - 3, hy - 7.6, hx - 0.6, hy - 8.8); ctx.stroke(); // strands
      this.fs(ctx, HC, OUT, () => { ctx.moveTo(hx - 10.4, hy - 1); ctx.lineTo(hx - 9.4, hy + 4.4); ctx.lineTo(hx - 6.8, hy + 0.6); ctx.closePath(); }); // tuft in front of the ear
      if (st === "long") { const sw = Math.sin(t * 2.4) * 0.8;
        this.fs(ctx, HC, OUT, () => { ctx.moveTo(hx - 10.2, hy - 3); ctx.quadraticCurveTo(hx - 12.6, hy + 3, hx - 11 + sw, hy + 9.6); ctx.quadraticCurveTo(hx - 8, hy + 6, hx - 7.6, hy + 0.5); ctx.closePath(); }); // lock in front of the ear
        this.fs(ctx, HC, OUT, () => { ctx.moveTo(hx + 9.8, hy - 3.6); ctx.quadraticCurveTo(hx + 11.6, hy + 1, hx + 10.4 + sw * 0.5, hy + 4.8); ctx.quadraticCurveTo(hx + 8.8, hy + 1.5, hx + 8.6, hy - 2.6); ctx.closePath(); }); } // lock on the far cheek
    },
    heroHairBack(ctx, L, t, OUT, hx, hy) { // long hair behind the head: a mass down the back, and strands streaming off the crown in the wind
      const HC = L.hair, sw = Math.sin(t * 2.4);
      this.fs(ctx, HC, OUT, () => { ctx.moveTo(hx - 8, hy - 9); ctx.quadraticCurveTo(hx - 13, hy - 6, hx - 14 - sw * 1.5, hy + 2); ctx.quadraticCurveTo(hx - 15, hy + 8, hx - 11, hy + 11); ctx.lineTo(hx + 3, hy + 11); ctx.quadraticCurveTo(hx + 6, hy + 4, hx + 5, hy - 5); ctx.closePath(); });
      ctx.fillStyle = "rgba(0,0,0,0.16)"; ctx.beginPath(); ctx.moveTo(hx - 8, hy + 11); ctx.lineTo(hx + 3, hy + 11); ctx.quadraticCurveTo(hx + 6, hy + 4, hx + 5, hy - 5); ctx.lineTo(hx + 1, hy - 5); ctx.quadraticCurveTo(hx + 1, hy + 4, hx - 3, hy + 11); ctx.closePath(); ctx.fill(); // shaded underside
      for (let i = 0; i < 5; i++) { const y0 = hy - 9.5 + i * 2.3, w = Math.sin(t * 3.1 + i * 1.9) * 1.6;
        this.fs(ctx, HC, OUT, () => { ctx.moveTo(hx - 6 + i * 1.5, y0); ctx.quadraticCurveTo(hx - 12, y0 - 1 + w, hx - 18 - i * 2, y0 - 4 + w * 1.5); ctx.quadraticCurveTo(hx - 12.5, y0 + 2.4 + w, hx - 5 + i * 1.5, y0 + 2.6); ctx.closePath(); }); }
    },
    heroBrows(ctx, L, hx, hy) { // brow line: arch (default), angry (inner ends down), flat (stern), soft (round)
      const c = L.browColor || this.mix(L.hair || "#3a2a1a", "#000000", 0.25), k = L.brow || "arch";
      ctx.strokeStyle = c; ctx.lineWidth = 1.15; ctx.beginPath();
      if (k === "angry") { ctx.moveTo(hx + 0.8, hy - 4.5); ctx.lineTo(hx + 4.4, hy - 3.1); ctx.moveTo(hx + 5.6, hy - 3.1); ctx.lineTo(hx + 8.8, hy - 4.5); }
      else if (k === "flat") { ctx.moveTo(hx + 0.8, hy - 3.8); ctx.lineTo(hx + 4.4, hy - 4.1); ctx.moveTo(hx + 5.6, hy - 4.1); ctx.lineTo(hx + 8.8, hy - 3.8); }
      else if (k === "soft") { ctx.moveTo(hx + 0.8, hy - 3.5); ctx.quadraticCurveTo(hx + 2.6, hy - 5, hx + 4.4, hy - 4.2); ctx.moveTo(hx + 5.6, hy - 4.2); ctx.quadraticCurveTo(hx + 7.2, hy - 5, hx + 8.8, hy - 3.5); }
      else { ctx.moveTo(hx + 0.8, hy - 3.6); ctx.quadraticCurveTo(hx + 2.5, hy - 4.9, hx + 4.3, hy - 4.3); ctx.moveTo(hx + 5.7, hy - 4.3); ctx.quadraticCurveTo(hx + 7.2, hy - 4.9, hx + 8.8, hy - 3.6); }
      ctx.stroke();
    },
    heroBeard(ctx, L, OUT, hx, hy) { // a full beard from the ears past the chin, a moustache, and a braid with a tie
      const c = L.beard;
      this.fs(ctx, c, OUT, () => { ctx.moveTo(hx - 9.6, hy + 1); ctx.quadraticCurveTo(hx - 10.6, hy + 9, hx - 6, hy + 13.5); ctx.quadraticCurveTo(hx - 2, hy + 16.5, hx + 1.5, hy + 14); ctx.quadraticCurveTo(hx + 6.5, hy + 14.5, hx + 9.4, hy + 8); ctx.quadraticCurveTo(hx + 10.6, hy + 3, hx + 8.6, hy + 0.5); ctx.quadraticCurveTo(hx + 6, hy + 4.6, hx + 2.5, hy + 5.6); ctx.quadraticCurveTo(hx - 3, hy + 6.2, hx - 9.6, hy + 1); ctx.closePath(); });
      ctx.strokeStyle = this.mix(c, "#000000", 0.25); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx - 6.5, hy + 5); ctx.quadraticCurveTo(hx - 6, hy + 10, hx - 3.6, hy + 13.6); ctx.moveTo(hx + 4.8, hy + 6); ctx.quadraticCurveTo(hx + 5.6, hy + 9.6, hx + 4.2, hy + 13); ctx.stroke(); // strands
      this.fs(ctx, c, OUT, () => { ctx.moveTo(hx + 2.2, hy + 3.2); ctx.quadraticCurveTo(hx + 5.6, hy + 2.2, hx + 8.4, hy + 4); ctx.quadraticCurveTo(hx + 5.4, hy + 5.6, hx + 2.2, hy + 3.2); ctx.closePath(); }); // moustache
      this.fs(ctx, c, OUT, () => { ctx.moveTo(hx - 2.4, hy + 14.2); ctx.lineTo(hx + 1.2, hy + 14.2); ctx.lineTo(hx + 0.4, hy + 19.4); ctx.lineTo(hx - 1.8, hy + 19.4); ctx.closePath(); }); // the braid
      ctx.fillStyle = L.accent; ctx.fillRect(hx - 2.4, hy + 17.4, 3.8, 1.4); // braid tie
    },
    heroQuiver(ctx, L, OUT) { // a quiver on the back with three arrows out of it
      ctx.save(); ctx.translate(-8.5, -27); ctx.rotate(-0.45);
      this.fs(ctx, "#6b4a2a", OUT, () => this.rrect(ctx, -3, -8, 6, 16, 2));
      ctx.fillStyle = L.accent; ctx.fillRect(-3, -3, 6, 1.6); ctx.fillRect(-3, 3, 6, 1.6);
      for (const [ax, ah] of [[-1.8, 9], [0, 11], [1.8, 8]]) { ctx.strokeStyle = "#c9a66b"; ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(ax, -8); ctx.lineTo(ax, -8 - ah); ctx.stroke(); ctx.fillStyle = L.accent; ctx.beginPath(); ctx.moveTo(ax, -8 - ah); ctx.lineTo(ax - 1.4, -8 - ah + 3.2); ctx.lineTo(ax, -8 - ah + 2.2); ctx.lineTo(ax + 1.4, -8 - ah + 3.2); ctx.closePath(); ctx.fill(); }
      ctx.restore();
    },
    heroEyes(ctx, L, t, o, hx, hy) {
      const blink = Math.sin(t * 1.7 + (o.seed || 0) * 2.1) > 0.97;
      const ex = [hx + 2.2, hx + 7], ey = hy - 1;
      for (const x of ex) {
        if (L.eyes === "closed") { ctx.strokeStyle = "#3a2a1a"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(x - 1.8, ey + 0.6); ctx.quadraticCurveTo(x, ey - 1.2, x + 1.8, ey + 0.6); ctx.stroke(); }
        else if (L.eyes === "glow") {
          ctx.save(); ctx.shadowColor = L.eyesColor || L.accent; ctx.shadowBlur = 8; ctx.fillStyle = L.eyesColor || L.accent;
          ctx.beginPath(); ctx.arc(x, ey, 1.9, 0, TAU); ctx.fill(); ctx.restore();
        } else if (L.eyes === "dot") { ctx.fillStyle = "#1a1a2a"; ctx.beginPath(); ctx.arc(x + 0.3, ey + 0.2, 0.9, 0, TAU); ctx.fill(); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(x + 0.6, ey - 0.15, 0.32, 0, TAU); ctx.fill(); } else if (blink) { // (dot eyes: dark beads with a glint — the original Pyromancer)
          ctx.strokeStyle = "#1a1a2a"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(x - 1.8, ey); ctx.lineTo(x + 1.8, ey); ctx.stroke();
        } else {
          const IC = L.eyesColor || "#3a2a3c", ig = this.grad("iris:" + IC + ":" + ey, () => { const g = ctx.createLinearGradient(0, ey - 2.3, 0, ey + 2.3); g.addColorStop(0, this.mix(IC, "#000000", 0.5)); g.addColorStop(0.55, IC); g.addColorStop(1, this.mix(IC, "#ffffff", 0.35)); return g; });
          ctx.fillStyle = "#fffaf4"; ctx.beginPath(); ctx.ellipse(x, ey, 2.05, 2.3, 0, 0, TAU); ctx.fill(); // sclera
          ctx.fillStyle = ig; ctx.beginPath(); ctx.ellipse(x + 0.5, ey + 0.1, 1.5, 2.05, 0, 0, TAU); ctx.fill(); // iris: dark under the lid, lit below
          ctx.fillStyle = "#120e1c"; ctx.beginPath(); ctx.ellipse(x + 0.5, ey + 0.1, 0.78, 1.15, 0, 0, TAU); ctx.fill(); // pupil
          ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(x + 1.1, ey - 0.95, 0.62, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.arc(x - 0.15, ey + 0.75, 0.3, 0, TAU); ctx.fill(); // catch-lights
          ctx.strokeStyle = "rgba(28,16,26,0.7)"; ctx.lineWidth = 0.95; ctx.beginPath(); ctx.ellipse(x, ey, 2.1, 2.35, 0, Math.PI * 1.08, Math.PI * 1.92); ctx.stroke(); // upper lid
          ctx.strokeStyle = "rgba(28,16,26,0.22)"; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.ellipse(x, ey, 2.1, 2.35, 0, Math.PI * 0.18, Math.PI * 0.82); ctx.stroke(); // lower lid
        }
      }
    },
    heroHat(ctx, L, t, OUT, hx, hy) {
      const H = L.hatColor || L.body2, A = L.accent;
      switch (L.hat) {
        case "bandana": { // a knotted bandana: the band, a knot at the back of the head, two tails streaming behind it
          const wv = Math.sin(t * 5), HL = this.mix(H, "#ffffff", 0.25), HD = this.mix(H, "#000000", 0.18);
          this.fs(ctx, H, OUT, () => { ctx.moveTo(hx - 10, hy - 4.6); ctx.quadraticCurveTo(hx, hy - 6.4, hx + 10, hy - 4); ctx.lineTo(hx + 10, hy - 1); ctx.quadraticCurveTo(hx, hy - 3.2, hx - 10, hy - 1.4); ctx.closePath(); });
          ctx.strokeStyle = HL; ctx.lineWidth = 0.7; ctx.beginPath(); ctx.moveTo(hx - 8.5, hy - 4.6); ctx.quadraticCurveTo(hx, hy - 6.1, hx + 8.5, hy - 4); ctx.stroke(); // the band's light
          this.fs(ctx, H, OUT, () => { ctx.moveTo(hx - 8.6, hy - 3.8); ctx.lineTo(hx - 11.8, hy - 4.8); ctx.lineTo(hx - 11.6, hy - 0.4); ctx.lineTo(hx - 8.8, hy - 1.2); ctx.closePath(); }); // the knot
          this.fs(ctx, H, OUT, () => { ctx.moveTo(hx - 11, hy - 4.4); ctx.quadraticCurveTo(hx - 16, hy - 6.2 + wv, hx - 21, hy - 3.2 + wv * 2); ctx.lineTo(hx - 18.6, hy - 0.6 + wv); ctx.quadraticCurveTo(hx - 15, hy - 1.6, hx - 11.2, hy - 1.6); ctx.closePath(); }); // the upper tail
          this.fs(ctx, HD, OUT, () => { ctx.moveTo(hx - 11, hy - 2.6); ctx.quadraticCurveTo(hx - 15, hy - 1.2 + wv, hx - 19.5, hy + 2.4 + wv * 1.5); ctx.lineTo(hx - 17, hy + 4.6 + wv); ctx.quadraticCurveTo(hx - 14, hy + 1.4, hx - 11, hy + 0.2); ctx.closePath(); }); // the lower tail, in the shade
          ctx.strokeStyle = HL; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(hx - 12.5, hy - 3.4); ctx.quadraticCurveTo(hx - 16, hy - 4.8 + wv, hx - 19.6, hy - 2.6 + wv * 1.8); ctx.stroke(); // the upper tail's light
          break;
        }
        case "greathelm": { // a flat-topped great helm: a cross-shaped vision slit, breath holes, a crest ridge and a horsehair plume streaming back
          const sw = Math.sin(t * 3) * 0.8, DK2 = this.mix(H, "#000000", 0.32), LT = this.mix(H, "#ffffff", 0.38);
          const helm = () => { ctx.moveTo(hx - 10.6, hy + 8.5); ctx.lineTo(hx - 10.6, hy - 7); ctx.quadraticCurveTo(hx - 10.6, hy - 11.6, hx - 6, hy - 11.6); ctx.lineTo(hx + 6, hy - 11.6); ctx.quadraticCurveTo(hx + 10.6, hy - 11.6, hx + 10.6, hy - 7); ctx.lineTo(hx + 10.6, hy + 8.5); ctx.quadraticCurveTo(hx + 10.6, hy + 10.4, hx + 8.6, hy + 10.4); ctx.lineTo(hx - 8.6, hy + 10.4); ctx.quadraticCurveTo(hx - 10.6, hy + 10.4, hx - 10.6, hy + 8.5); ctx.closePath(); };
          this.fs(ctx, H, OUT, helm);
          this.cel(ctx, helm, hx - 11, hy - 12, 6.2, 23, 0.3); // the back of the helm in shadow
          this.cel(ctx, helm, hx - 11, hy + 5, 22, 7, 0.16); // the jaw in shadow
          ctx.strokeStyle = LT; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.moveTo(hx + 9.2, hy + 7.5); ctx.lineTo(hx + 9.2, hy - 6); ctx.quadraticCurveTo(hx + 9.2, hy - 10.2, hx + 5.5, hy - 10.2); ctx.lineTo(hx - 3, hy - 10.2); ctx.stroke(); // lit edge
          this.fs(ctx, "#1a1d28", null, () => this.rrect(ctx, hx - 0.5, hy - 2.6, 10, 2.1, 1)); // vision slit
          this.fs(ctx, "#1a1d28", null, () => this.rrect(ctx, hx + 3.5, hy - 8.8, 2, 7.2, 0.8)); // the upright of the cross
          ctx.fillStyle = "#1a1d28"; for (const [qx, qy] of [[3.4, 3.2], [5.6, 3.2], [7.8, 3.2], [4.5, 5.8], [6.7, 5.8]]) { ctx.beginPath(); ctx.arc(hx + qx, hy + qy, 0.5, 0, TAU); ctx.fill(); } // breath holes
          ctx.strokeStyle = "rgba(255,255,255,0.22)"; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(hx - 0.2, hy - 0.4); ctx.lineTo(hx + 9.2, hy - 0.4); ctx.stroke(); // light on the slit's lower edge
          ctx.fillStyle = "rgba(255,255,255,0.24)"; ctx.fillRect(hx + 5.9, hy - 9.6, 1.3, 5.6); ctx.fillRect(hx + 5.9, hy + 0.6, 1.3, 7); // specular streak on the front, split round the slit
          ctx.fillStyle = DK2; for (const [rx, ry] of [[8.6, -6.4], [8.6, 7.6], [-5, 9.2], [0, 9.2], [5, 9.2]]) { ctx.beginPath(); ctx.arc(hx + rx, hy + ry, 0.55, 0, TAU); ctx.fill(); } // rivets
          ctx.fillStyle = DK2; ctx.fillRect(hx - 5, hy - 12.8, 10, 1.4); // crest ridge
          this.fs(ctx, A, OUT, () => { ctx.moveTo(hx - 2, hy - 13.6); ctx.quadraticCurveTo(hx - 8, hy - 15.6, hx - 12.5 - sw, hy - 23); ctx.quadraticCurveTo(hx - 6.5, hy - 20.6, hx - 0.5, hy - 15.8); ctx.closePath(); }); // plume
          break;
        }
        case "helmet": { // open-faced steel helm: dome, brim over the brows, a crest ridge and a horsehair plume streaming back
          const sw = Math.sin(t * 3) * 0.8, R2 = this.mix(H, "#000000", 0.3);
          this.fs(ctx, H, OUT, () => ctx.arc(hx, hy - 5, 10, Math.PI, 0));
          this.fs(ctx, R2, OUT, () => ctx.ellipse(hx, hy - 5, 11.6, 2.3, 0, 0, TAU)); // brim
          this.fs(ctx, A, OUT, () => { ctx.moveTo(hx - 2, hy - 13.5); ctx.quadraticCurveTo(hx - 8, hy - 15.5, hx - 12.5 - sw, hy - 23); ctx.quadraticCurveTo(hx - 6.5, hy - 20.5, hx - 0.5, hy - 15.6); ctx.closePath(); }); // plume
          ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(hx, hy - 5, 8.3, Math.PI * 1.18, Math.PI * 1.55); ctx.stroke(); // shine
          ctx.strokeStyle = R2; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx - 2, hy - 15); ctx.lineTo(hx + 4, hy - 14); ctx.stroke(); // crest base
          break;
        }
        case "horns": { // rimmed war-helm with a nose guard and two curved horns sweeping out and up
          const CB = "#f3e7c9", CD = this.mix(CB, "#000000", 0.3), R2 = this.mix(H, "#000000", 0.3);
          this.fs(ctx, H, OUT, () => ctx.arc(hx, hy - 5, 10, Math.PI, 0));
          this.cel(ctx, () => ctx.arc(hx, hy - 5, 10, Math.PI, 0), hx - 11, hy - 16, 6, 12, 0.28); ctx.strokeStyle = this.mix(H, "#ffffff", 0.38); ctx.lineWidth = 1.1; ctx.beginPath(); ctx.arc(hx, hy - 5, 8.4, Math.PI * 1.52, Math.PI * 1.86); ctx.stroke(); // the dome's shadow side and its shine
          this.fs(ctx, R2, OUT, () => ctx.ellipse(hx, hy - 5, 11.6, 2.3, 0, 0, TAU)); // rim
          this.fs(ctx, R2, OUT, () => this.rrect(ctx, hx + 4.2, hy - 6, 2.2, 3.6, 1)); // nose guard
          ctx.fillStyle = "rgba(255,255,255,0.32)"; for (const rx of [-7.5, -2.5, 2.5, 7.5]) { ctx.beginPath(); ctx.arc(hx + rx, hy - 5.1, 0.5, 0, TAU); ctx.fill(); } // rim rivets
          for (const sx of [-1, 1]) {
            this.fs(ctx, CB, OUT, () => { ctx.moveTo(hx + sx * 4.9, hy - 9.5); ctx.quadraticCurveTo(hx + sx * 14, hy - 12, hx + sx * 17, hy - 21); ctx.quadraticCurveTo(hx + sx * 11.5, hy - 16.5, hx + sx * 8.9, hy - 13.4); ctx.closePath(); });
            ctx.strokeStyle = CD; ctx.lineWidth = 0.9; ctx.beginPath(); ctx.moveTo(hx + sx * 6.9, hy - 10); ctx.quadraticCurveTo(hx + sx * 10.5, hy - 13, hx + sx * 14.6, hy - 19); ctx.stroke();
          }
          break;
        }
        case "wizard": { // a tall cone with a drooping tip, a wide brim, a band and a star
          const sw = Math.sin(t * 1.8) * 0.6;
          this.fs(ctx, H, OUT, () => { ctx.moveTo(hx - 8, hy - 6); ctx.quadraticCurveTo(hx - 6, hy - 16, hx - 3, hy - 20); ctx.quadraticCurveTo(hx - 4, hy - 25, hx - 9 + sw, hy - 28); ctx.quadraticCurveTo(hx - 2, hy - 25, hx + 2, hy - 19); ctx.quadraticCurveTo(hx + 6, hy - 13, hx + 10, hy - 6); ctx.closePath(); });
          this.fs(ctx, H, OUT, () => ctx.ellipse(hx + 1, hy - 6, 15, 3.6, 0, 0, TAU));
          ctx.fillStyle = "rgba(0,0,0,0.2)"; ctx.beginPath(); ctx.ellipse(hx + 1, hy - 6, 14.4, 2.9, 0, 0, Math.PI); ctx.fill(); // the brim's shaded underside
          this.cel(ctx, () => { ctx.moveTo(hx - 8, hy - 6); ctx.quadraticCurveTo(hx - 6, hy - 16, hx - 3, hy - 20); ctx.quadraticCurveTo(hx - 4, hy - 25, hx - 9 + sw, hy - 28); ctx.quadraticCurveTo(hx - 2, hy - 25, hx + 2, hy - 19); ctx.quadraticCurveTo(hx + 6, hy - 13, hx + 10, hy - 6); ctx.closePath(); }, hx - 10, hy - 29, 8.5, 24, 0.26); // the cone's dark side
          ctx.strokeStyle = this.mix(H, "#ffffff", 0.3); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx + 8.8, hy - 6.8); ctx.quadraticCurveTo(hx + 5.4, hy - 13, hx + 1.8, hy - 18.6); ctx.stroke(); // the cone's lit edge
          const star = (sx, sy, r) => { ctx.beginPath(); for (let i = 0; i < 8; i++) { const rr = i % 2 ? r * 0.42 : r, q = (i / 8) * TAU - Math.PI / 2; ctx.lineTo(sx + Math.cos(q) * rr, sy + Math.sin(q) * rr); } ctx.closePath(); };
          ctx.fillStyle = A; for (const [sx, sy, r] of [[hx - 4.6, hy - 11.5, 1.5], [hx + 1.2, hy - 15.5, 1.2], [hx - 3.4, hy - 20.5, 1.1]]) { star(sx, sy, r); ctx.fill(); } ctx.fillStyle = "rgba(255,255,255,0.7)"; star(hx - 4.6, hy - 11.5, 0.6); ctx.fill(); // stars on the cone
          this.circ(ctx, hx - 9.4 + sw, hy - 28.6, 1.2, A, OUT); ctx.fillStyle = "rgba(255,255,255,0.6)"; ctx.beginPath(); ctx.arc(hx - 9.8 + sw, hy - 29, 0.4, 0, TAU); ctx.fill(); // the bell on the tip
          this.cel(ctx, () => ctx.ellipse(hx + 1, hy - 6, 15, 3.6, 0, 0, TAU), hx - 15, hy - 7, 10, 5, 0.18); // the brim's dark side
          this.fs(ctx, A, null, () => { ctx.moveTo(hx - 7.4, hy - 7.5); ctx.lineTo(hx - 6.6, hy - 11); ctx.lineTo(hx + 7.2, hy - 11); ctx.lineTo(hx + 8.8, hy - 7.5); ctx.closePath(); }); // band
          ctx.strokeStyle = "rgba(255,255,255,0.32)"; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(hx - 7, hy - 8.1); ctx.lineTo(hx + 8.3, hy - 8.1); ctx.stroke(); // the band's stitch
          ctx.strokeStyle = "rgba(255,255,255,0.18)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx - 2, hy - 9); ctx.quadraticCurveTo(hx - 4, hy - 16, hx - 4, hy - 21); ctx.stroke(); // crease
          this.fs(ctx, "#fff6d6", null, () => { const sx = hx + 1, sy = hy - 9.2; ctx.moveTo(sx, sy - 2.2); ctx.quadraticCurveTo(sx, sy, sx + 2.2, sy); ctx.quadraticCurveTo(sx, sy, sx, sy + 2.2); ctx.quadraticCurveTo(sx, sy, sx - 2.2, sy); ctx.quadraticCurveTo(sx, sy, sx, sy - 2.2); }); // star
          break;
        }
        case "crown": this.heroCrown(ctx, hx, hy - 8, OUT, "#e63946"); break;
        case "tophat":
          this.fs(ctx, "#1a1b2a", OUT, () => ctx.rect(hx - 7, hy - 24, 15, 19));
          this.fs(ctx, "#1a1b2a", OUT, () => ctx.ellipse(hx + 1, hy - 5, 14, 3.5, 0, 0, TAU));
          ctx.fillStyle = A; ctx.fillRect(hx - 7, hy - 11, 15, 3.5);
          break;
        case "goggles": { // brass-rimmed goggles pushed up on the brow, strap round the head
          ctx.fillStyle = "#3e2723"; ctx.fillRect(hx - 10.5, hy - 8, 21, 3.2);
          for (const gx of [hx + 0.5, hx + 8]) { this.circ(ctx, gx, hy - 6.4, 4.2, "#c9a24a", "#3e2723"); this.circ(ctx, gx, hy - 6.4, 3, A, null); ctx.fillStyle = "rgba(255,255,255,0.75)"; ctx.beginPath(); ctx.arc(gx + 0.9, hy - 7.5, 1, 0, TAU); ctx.fill(); }
          ctx.fillStyle = "#3e2723"; ctx.fillRect(hx + 4.4, hy - 7.4, 1.8, 2); ctx.beginPath(); ctx.arc(hx - 2.6, hy - 6.4, 0.5, 0, TAU); ctx.arc(hx + 11.1, hy - 6.4, 0.5, 0, TAU); ctx.fill(); // bridge and screws
          break;
        }
        case "fizz": { // electrified hair: a wild cap with a zig-zag hairline above the brows, and a crown of spikes standing on end from the rim, fizzing a little every few frames
          const fl = Math.floor(t * 18), HC = L.hair || "#dff6ff", HC2 = this.mix(HC, A, 0.45), RT = L.hairRoot || HC, CY = hy - 0.5;
          for (let i = 0; i < 24; i++) { // spikes first, so the cap covers their roots: three tones from root to tip
            const q = -Math.PI * 0.93 + (i / 23) * Math.PI * 0.86, len = 3.5 + 6.5 * this.lh(i * 3.1 + 0.5) + (i % 3 === 0 ? 2 : 0), jx = (this.lh(fl + i * 1.7) - 0.5) * 2.6, jy = (this.lh(fl * 1.3 + i * 2.3) - 0.5) * 2.6, cq = Math.cos(q), sq = Math.sin(q);
            const bx = hx + cq * 9.2, by = CY + sq * 9.2, tx = hx + cq * (9.2 + len) + jx, ty = CY + sq * (9.2 + len) + jy, px = -sq * 1.25, py = cq * 1.25;
            this.fs(ctx, i % 2 ? HC : HC2, OUT, () => { ctx.moveTo(bx - px, by - py); ctx.lineTo(tx, ty); ctx.lineTo(bx + px, by + py); ctx.closePath(); });
            if (RT !== HC) { const k = 0.48 + 0.14 * this.lh(i * 5.3), mx = bx + (tx - bx) * k, my = by + (ty - by) * k; // dark roots: the lower half of every spike
              this.fs(ctx, RT, null, () => { ctx.moveTo(bx - px, by - py); ctx.lineTo(mx - px * (1 - k), my - py * (1 - k)); ctx.lineTo(mx + px * (1 - k), my + py * (1 - k)); ctx.lineTo(bx + px, by + py); ctx.closePath(); }); }
            { const k = 0.62 + 0.12 * this.lh(i * 7.3), mx = bx + (tx - bx) * k, my = by + (ty - by) * k; this.fs(ctx, this.mix(HC, "#ffffff", 0.65), null, () => { ctx.moveTo(mx - px * (1 - k), my - py * (1 - k)); ctx.lineTo(tx, ty); ctx.lineTo(mx + px * (1 - k), my + py * (1 - k)); ctx.closePath(); }); } // the bright tip
          }
          this.fs(ctx, RT, OUT, () => { ctx.moveTo(hx - 10.3, hy + 0.5); ctx.arc(hx, CY, 10.3, Math.PI, Math.PI * 2); ctx.lineTo(hx + 9.6, hy - 5.4);
            ctx.quadraticCurveTo(hx + 8, hy - 2.9, hx + 6.2, hy - 5.4); ctx.quadraticCurveTo(hx + 4.4, hy - 2.9, hx + 2.6, hy - 5.4); ctx.quadraticCurveTo(hx + 0.6, hy - 2.9, hx - 1.4, hy - 5.4); ctx.quadraticCurveTo(hx - 3.6, hy - 2.9, hx - 5.8, hy - 5.2); ctx.quadraticCurveTo(hx - 8, hy - 2.7, hx - 10.3, hy + 0.5); ctx.closePath(); }); // the cap, in the root colour
          ctx.strokeStyle = "rgba(16,10,30,0.3)"; ctx.lineWidth = 1.8; ctx.beginPath(); ctx.moveTo(hx + 9.6, hy - 5.4); ctx.quadraticCurveTo(hx + 8, hy - 2.9, hx + 6.2, hy - 5.4); ctx.quadraticCurveTo(hx + 4.4, hy - 2.9, hx + 2.6, hy - 5.4); ctx.quadraticCurveTo(hx + 0.6, hy - 2.9, hx - 1.4, hy - 5.4); ctx.quadraticCurveTo(hx - 3.6, hy - 2.9, hx - 5.8, hy - 5.2); ctx.stroke(); // the cap's shadow on the forehead
          ctx.strokeStyle = this.mix(RT, "#ffffff", 0.2); ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(hx - 6, hy - 8.6); ctx.quadraticCurveTo(hx - 1, hy - 10.4, hx + 4, hy - 9); ctx.stroke(); // shine on the cap
          this.fs(ctx, RT, OUT, () => { ctx.moveTo(hx - 10.3, hy - 0.5); ctx.lineTo(hx - 9.4, hy + 4.6); ctx.lineTo(hx - 6.6, hy + 0.6); ctx.closePath(); }); // tuft in front of the ear
          break;
        }
        case "feathercap": { // ranger's cap: a soft crown whose point droops back, and one long feather that sways
          const sw = Math.sin(t * 2.6) * 0.9;
          this.fs(ctx, A, OUT, () => { ctx.moveTo(hx - 12.6, hy - 14.5); ctx.quadraticCurveTo(hx - 16.5, hy - 19, hx - 18 + sw, hy - 24.5); ctx.quadraticCurveTo(hx - 13.2, hy - 22, hx - 10, hy - 16.5); ctx.closePath(); }); // feather
          ctx.strokeStyle = this.mix(A, "#000000", 0.35); ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(hx - 12, hy - 15.8); ctx.quadraticCurveTo(hx - 14.8, hy - 20, hx - 17.2 + sw, hy - 23.4); ctx.stroke(); // quill
          this.fs(ctx, H, OUT, () => { ctx.moveTo(hx - 10.6, hy - 3); ctx.quadraticCurveTo(hx - 11.2, hy - 10.5, hx - 5.5, hy - 13); ctx.quadraticCurveTo(hx - 10.5, hy - 13.5, hx - 14.5, hy - 17); ctx.quadraticCurveTo(hx - 7.5, hy - 16.5, hx - 1, hy - 14.2); ctx.quadraticCurveTo(hx + 7.5, hy - 13.5, hx + 10.6, hy - 4.5); ctx.lineTo(hx + 10.6, hy - 3); ctx.closePath(); }); // cap, point at the back
          this.cel(ctx, () => { ctx.moveTo(hx - 10.6, hy - 3); ctx.quadraticCurveTo(hx - 11.2, hy - 10.5, hx - 5.5, hy - 13); ctx.quadraticCurveTo(hx - 10.5, hy - 13.5, hx - 14.5, hy - 17); ctx.quadraticCurveTo(hx - 7.5, hy - 16.5, hx - 1, hy - 14.2); ctx.quadraticCurveTo(hx + 7.5, hy - 13.5, hx + 10.6, hy - 4.5); ctx.lineTo(hx + 10.6, hy - 3); ctx.closePath(); }, hx - 15, hy - 18, 9.5, 16, 0.26);
          ctx.strokeStyle = this.mix(H, "#ffffff", 0.32); ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(hx + 1, hy - 13.4); ctx.quadraticCurveTo(hx + 6.5, hy - 12.6, hx + 9.6, hy - 6); ctx.stroke(); // the cap's lit edge
          this.fs(ctx, this.mix(H, "#000000", 0.3), OUT, () => { ctx.moveTo(hx - 10.6, hy - 3); ctx.lineTo(hx + 10.6, hy - 3); ctx.lineTo(hx + 10.6, hy - 5.6); ctx.quadraticCurveTo(hx, hy - 7, hx - 10.6, hy - 5.6); ctx.closePath(); }); // band
          ctx.strokeStyle = "rgba(255,255,255,0.26)"; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(hx - 10, hy - 3.8); ctx.lineTo(hx + 10, hy - 3.8); ctx.stroke(); // band stitch
          ctx.strokeStyle = this.mix(A, "#000000", 0.3); ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(hx - 15.2, hy - 18.2); ctx.lineTo(hx - 17, hy - 18.6); ctx.moveTo(hx - 16.4, hy - 20.4); ctx.lineTo(hx - 18.2, hy - 20.6); ctx.moveTo(hx - 17.4, hy - 22.4); ctx.lineTo(hx - 19, hy - 22.4); ctx.stroke(); // feather barbs
          break;
        }
        case "voidcrest": { // a broken crown of void crystals floating above her brow, each drifting on its own; a third eye open on the forehead
          const RC = L.eyesColor || A, RK = this.mix(RC, "#1b1530", 0.3);
          for (let i = 0; i < 5; i++) {
            const q = -Math.PI * 0.88 + (i / 4) * Math.PI * 0.76, rr = 15 + Math.sin(t * 1.3 + i * 1.9) * 1.2, sz = (i === 2 ? 1.5 : 1.05) + (i % 2) * 0.1;
            ctx.save(); ctx.translate(hx + Math.cos(q) * rr, hy - 1 + Math.sin(q) * rr * 0.92); ctx.rotate(q + Math.PI / 2 + Math.sin(t * 0.9 + i) * 0.12); ctx.scale(sz, sz);
            this.fs(ctx, i % 2 ? RK : RC, OUT, () => { ctx.moveTo(0, -4.2); ctx.lineTo(2, 0); ctx.lineTo(0, 4.2); ctx.lineTo(-2, 0); ctx.closePath(); });
            this.fs(ctx, this.mix(RC, "#1b1530", 0.5), null, () => { ctx.moveTo(-2, 0); ctx.lineTo(0, 4.2); ctx.lineTo(2, 0); ctx.closePath(); }); // the crystal's lower facet, in shadow
            ctx.fillStyle = "rgba(255,255,255,0.75)"; ctx.beginPath(); ctx.moveTo(0, -3); ctx.lineTo(0.8, -0.4); ctx.lineTo(0, 1); ctx.closePath(); ctx.fill(); ctx.restore();
          }
          ctx.save(); ctx.shadowColor = RC; ctx.shadowBlur = 7; this.fs(ctx, "#f6ecff", null, () => { ctx.moveTo(hx + 4.6, hy - 8.2); ctx.lineTo(hx + 5.8, hy - 6.1); ctx.lineTo(hx + 4.6, hy - 4.3); ctx.lineTo(hx + 3.4, hy - 6.1); ctx.closePath(); }); ctx.restore(); // third eye
          break;
        }
        case "halo": { // a ring of light over a gold circlet
          ctx.strokeStyle = "#e6b84a"; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(hx, hy - 0.5, 9.9, Math.PI * 1.12, Math.PI * 1.88); ctx.stroke(); ctx.fillStyle = "#ffe68a"; ctx.beginPath(); ctx.arc(hx + 0.5, hy - 10.3, 1.3, 0, TAU); ctx.fill(); // circlet
          ctx.save(); ctx.shadowColor = "#fff1b8"; ctx.shadowBlur = 12; ctx.strokeStyle = "#ffe9a8"; ctx.lineWidth = 3;
          ctx.beginPath(); ctx.ellipse(hx, hy - 15 + Math.sin(t * 2) * 1, 9, 3, 0, 0, TAU); ctx.stroke(); ctx.restore();
          break;
        }
        case "antenna":
          ctx.strokeStyle = L.body2; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(hx, hy - 9); ctx.lineTo(hx, hy - 22); ctx.stroke();
          ctx.save(); ctx.shadowColor = A; ctx.shadowBlur = 10; this.circ(ctx, hx, hy - 24, 3 + Math.sin(t * 6) * 0.6, A, null); ctx.restore();
          break;
      }
    },
    heroCrown(ctx, x, y, OUT, gem) { // three points with balls on them, a shaded band, three gems
      const G = gem || "#e63946";
      this.fs(ctx, "#ffc93c", OUT, () => { ctx.moveTo(x - 9.5, y); ctx.lineTo(x - 9.5, y - 7); ctx.lineTo(x - 7.5, y - 9.5); ctx.lineTo(x - 5, y - 4.5); ctx.lineTo(x - 1.5, y - 11.5); ctx.lineTo(x + 1.5, y - 11.5); ctx.lineTo(x + 5, y - 4.5); ctx.lineTo(x + 7.5, y - 9.5); ctx.lineTo(x + 9.5, y - 7); ctx.lineTo(x + 9.5, y); ctx.closePath(); });
      ctx.fillStyle = "#ffe68a"; for (const [bx, by] of [[x - 7.5, y - 10.2], [x, y - 12.4], [x + 7.5, y - 10.2]]) { ctx.beginPath(); ctx.arc(bx, by, 1.3, 0, TAU); ctx.fill(); }
      ctx.fillStyle = "rgba(0,0,0,0.18)"; ctx.fillRect(x - 9.5, y - 2.2, 19, 2.2); ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(x - 8.5, y - 5.6); ctx.lineTo(x + 8.5, y - 5.6); ctx.stroke();
      this.circ(ctx, x, y - 2.2, 1.5, G, null); this.circ(ctx, x - 5.5, y - 1.6, 0.9, G, null); this.circ(ctx, x + 5.5, y - 1.6, 0.9, G, null);
      ctx.fillStyle = "rgba(255,255,255,0.7)"; ctx.beginPath(); ctx.arc(x - 0.4, y - 2.7, 0.4, 0, TAU); ctx.arc(x - 5.8, y - 1.9, 0.25, 0, TAU); ctx.arc(x + 5.2, y - 1.9, 0.25, 0, TAU); ctx.fill(); // gem lights
    },

    // shared helpers (also used by the projectile renderer)
    // White sweep of a blade: an arc from (x,y) sweeping `sweep` radians, fading with k (0..1). Returns nothing.
    bladeTrail(ctx, x, y, angle, radius, sweep, k, c1, c2, width) {
      if (!(k > 0.02) || !(radius > 1)) return; const a = Math.max(0, Math.min(1, k));
      ctx.save(); ctx.translate(x, y); ctx.rotate(angle); ctx.globalAlpha *= a;
      const g = ctx.createRadialGradient(0, 0, radius * 0.55, 0, 0, radius); g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(0.75, c2 || "#ffffff"); g.addColorStop(1, c1 || "#ffffff");
      ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, radius, -sweep, 0); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = "rgba(255,255,255,0.9)"; ctx.lineWidth = Math.max(1, (width || 6) * 0.18); ctx.beginPath(); ctx.arc(0, 0, radius * 0.97, -sweep, 0); ctx.stroke();
      ctx.restore();
    },
    // ---- items in hand -------------------------------------------------------------------------------------------
    // Draws the hero's item at a hand: arm = { item, hx, hy, rot, show (0..1 after a throw), pull (bow draw), flash (cast) }.
    heldItem(ctx, L, arm, t, OUT, hero) {
      const item = arm.item; if (!item || item === "none" || arm.show <= 0.01) return;
      const A = L.accent, B2 = L.body2, s = arm.flash || 0, pull = arm.pull || 0;
      ctx.save(); ctx.translate(arm.hx, arm.hy); ctx.rotate(arm.rot); if (arm.show < 1) ctx.scale(arm.show, arm.show);
      const glow = (x, y, r, k) => { if (k <= 0.02) return; ctx.save(); ctx.globalAlpha *= Math.min(1, k * 1.4); ctx.shadowColor = A; ctx.shadowBlur = 16; this.circ(ctx, x, y, r + 4 * k, A, null); ctx.restore(); };
      switch (item) {
        case "sword": { // a real sword: a tapered blade with a lit face and a shadow face split along the fuller, a flared cross-guard, a wrapped grip under the fingers, a pommel with a gem
          const ux = 0.643, uy = -0.766, vx = 0.766, vy = 0.643, P = (a, b) => [a * ux + b * vx, a * uy + b * vy];
          const poly = (pts, fill, stroke) => { ctx.beginPath(); pts.forEach(([a, b], i) => { const [x, y] = P(a, b); if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y); }); ctx.closePath(); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = this.lw || 1.5; ctx.stroke(); } };
          const line = (a1, b1, a2, b2, c, w) => { const [x1, y1] = P(a1, b1), [x2, y2] = P(a2, b2); ctx.strokeStyle = c; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); };
          const GD = L.guard || "#8b5a2b", GR = L.grip || "#4a3020", steel = L.bladeGlow ? "#e2f0ff" : "#dfe6f5";
          poly([[2.2, -2.1], [20, -1.5], [24.5, 0], [20, 1.5], [2.2, 2.1]], steel, OUT); // the blade
          poly([[2.2, 0], [24.5, 0], [20, 1.5], [2.2, 2.1]], L.bladeGlow ? "#9fc6ef" : "#a7b3d1", null); // its shadow face
          line(3, 0, 19.5, 0, "rgba(90,110,160,0.85)", 0.8); // the fuller
          line(3.2, -1.7, 19.6, -1.2, "rgba(255,255,255,0.75)", 0.6); // the lit edge
          poly([[0.8, -4.6], [2.4, -4.2], [2.0, -1.6], [2.0, 1.6], [2.4, 4.2], [0.8, 4.6], [0.2, 2.6], [0.2, -2.6]], GD, OUT); // the cross-guard, flared at the ends
          line(0.9, -4.2, 2.1, -3.9, "rgba(255,255,255,0.45)", 0.6); line(0.9, 4.2, 2.1, 3.9, "rgba(255,255,255,0.45)", 0.6); // its lights
          poly([[-2.8, -1.1], [0.4, -1.1], [0.4, 1.1], [-2.8, 1.1]], GR, OUT); // the grip
          for (let i = 0; i < 4; i++) line(-2.4 + i * 0.75, -1, -2.0 + i * 0.75, 1, "rgba(255,255,255,0.22)", 0.5); // the wraps
          for (const fa of [-2.3, -0.9]) poly([[fa, -1.35], [fa + 1.05, -1.35], [fa + 1.05, 1.35], [fa, 1.35]], L.skin, OUT); // the fingers round the grip
          const [px, py] = P(-3.4, 0); this.circ(ctx, px, py, 1.4, GD, OUT); this.circ(ctx, px, py, 0.7, L.bladeGlow || A, null); ctx.fillStyle = "rgba(255,255,255,0.5)"; ctx.beginPath(); ctx.arc(px - 0.3, py - 0.4, 0.3, 0, TAU); ctx.fill(); // the pommel and its gem
          if (L.bladeGlow) { const g1 = ctx.globalAlpha; line(2.5, 0, 24, 0, L.bladeGlow, 1.1); ctx.globalAlpha = g1; const [tx, ty] = P(24.5, 0); this.pkCorona(ctx, tx, ty, 5.5, t, 5, { n: 2, w: 0.7, alpha: 0.95, c: L.bladeGlow, c2: L.bladeGlow }); }
          glow(...P(24, 0), 3, s);
          break;
        }
        case "bow": { // a recurve bow: two limbs bulging toward the target and hooking back at the tips, a wrapped grip, the string on the archer's side (bent by the draw), a nocked arrow
          const limb = (sg) => { ctx.beginPath(); ctx.moveTo(0, sg * 1.5); ctx.quadraticCurveTo(2.4, sg * 5.5, 1.6, sg * 10); ctx.quadraticCurveTo(1.0, sg * 13, -2.2, sg * 14.6); };
          for (const sg of [-1, 1]) { limb(sg); ctx.strokeStyle = OUT; ctx.lineWidth = 3.8; ctx.stroke(); ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 2.5; ctx.stroke(); ctx.save(); ctx.translate(0.6, 0); limb(sg); ctx.restore(); ctx.strokeStyle = "rgba(255,220,160,0.55)"; ctx.lineWidth = 0.7; ctx.stroke(); ctx.fillStyle = A; ctx.beginPath(); ctx.arc(-2.2, sg * 14.6, 0.7, 0, TAU); ctx.fill(); } // each limb: outline, wood, lit edge, a nock
          this.fs(ctx, "#4a3020", OUT, () => this.rrect(ctx, -1.7, -2.8, 3.4, 5.6, 1.2)); ctx.strokeStyle = "rgba(255,255,255,0.28)"; ctx.lineWidth = 0.6; ctx.beginPath(); for (let i = 0; i < 3; i++) { ctx.moveTo(-1.5, -1.8 + i * 1.9); ctx.lineTo(1.5, -2.4 + i * 1.9); } ctx.stroke(); // the wrapped grip
          { const px = -2.2 - 9 * pull; ctx.strokeStyle = "#e8ecff"; ctx.lineWidth = 0.9; ctx.beginPath(); ctx.moveTo(-2.2, -14.4); ctx.lineTo(px, 0); ctx.lineTo(-2.2, 14.4); ctx.stroke(); // the string bends toward the body while drawn
            if (pull > 0.05) { ctx.strokeStyle = "#c9a063"; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(14, 0); ctx.stroke(); ctx.fillStyle = "#dfe6f5"; ctx.beginPath(); ctx.moveTo(14, 0); ctx.lineTo(10.5, -1.8); ctx.lineTo(10.5, 1.8); ctx.closePath(); ctx.fill(); ctx.fillStyle = A; ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px + 2.6, -1.6); ctx.lineTo(px + 2.6, 1.6); ctx.closePath(); ctx.fill(); } } // the nocked arrow and its fletching, pointing where the bow points
          break;
        }
        case "staff": { // a tall staff: a two-tone shaft with a wrapped grip, a gilded collar, a claw head cradling a glowing orb (the bolt spawns at the orb: OMR.ATTACK_ORIGIN.staff)
          ctx.strokeStyle = OUT; ctx.lineWidth = 4.6; ctx.beginPath(); ctx.moveTo(2, 16); ctx.lineTo(2, -30); ctx.stroke();
          ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(2, 16); ctx.lineTo(2, -30); ctx.stroke();
          ctx.strokeStyle = "rgba(255,255,255,0.24)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(1.1, 14); ctx.lineTo(1.1, -28); ctx.stroke(); ctx.strokeStyle = "rgba(0,0,0,0.24)"; ctx.lineWidth = 0.7; ctx.beginPath(); ctx.moveTo(3.2, 14); ctx.lineTo(3.2, -28); ctx.stroke(); // lit and shadow edges
          this.fs(ctx, "#4a3020", OUT, () => this.rrect(ctx, 0.2, -3, 3.6, 9, 1.2)); ctx.strokeStyle = "rgba(255,255,255,0.28)"; ctx.lineWidth = 0.6; ctx.beginPath(); for (let i = 0; i < 3; i++) { ctx.moveTo(0.4, -1.6 + i * 2.6); ctx.lineTo(3.6, -2.4 + i * 2.6); } ctx.stroke(); // the wrapped grip
          const G = "#d9a441", GD = this.mix(G, "#000000", 0.3), R = 4.5 + 2.5 * s;
          for (const [cx, cy, ex, ey, qx, qy] of [[-5, -33, -4.2, -41.5, -7.5, -38], [9, -33, 8.2, -41.5, 11.5, -38]]) { ctx.beginPath(); ctx.moveTo(cx, cy); ctx.quadraticCurveTo(qx, qy, ex, ey); ctx.strokeStyle = OUT; ctx.lineWidth = 3; ctx.stroke(); ctx.strokeStyle = G; ctx.lineWidth = 1.8; ctx.stroke(); } // the claw's two prongs
          this.fs(ctx, G, OUT, () => { ctx.moveTo(-5, -33); ctx.lineTo(9, -33); ctx.quadraticCurveTo(8, -27, 2, -26); ctx.quadraticCurveTo(-4, -27, -5, -33); ctx.closePath(); }); // the collar
          ctx.fillStyle = "rgba(255,255,255,0.45)"; ctx.fillRect(-4.2, -32.4, 12.4, 0.8); ctx.fillStyle = GD; ctx.fillRect(-4.4, -27.4, 12.8, 0.8); ctx.fillStyle = GD; for (const gx of [-2.6, 0.4, 3.4, 6.4]) { ctx.beginPath(); ctx.arc(gx, -30, 0.5, 0, TAU); ctx.fill(); } // its light, its shade, its studs
          ctx.save(); ctx.shadowColor = A; ctx.shadowBlur = 14 + 18 * s; this.circ(ctx, 2, -39, R, A, OUT); ctx.restore();
          this.cel(ctx, () => ctx.arc(2, -39, R, 0, TAU), 2 - R, -39, R * 0.9, 2 * R, 0.22); // the orb's dark side
          ctx.fillStyle = "rgba(255,255,255,0.85)"; ctx.beginPath(); ctx.ellipse(0.6, -40.6, 1.7, 1.1, -0.6, 0, TAU); ctx.fill(); // its specular
          ctx.strokeStyle = G; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(2, -39, R + 0.3, Math.PI * 0.3, Math.PI * 0.7); ctx.stroke(); // the claw's front finger over the orb
          break;
        }
        case "shield": { // a round-topped heater: a steel rim, a board field with a dark side, an emblem, a boss, rim rivets
          const sh = () => { ctx.moveTo(0, -10); ctx.lineTo(13, -10); ctx.lineTo(13, 6); ctx.quadraticCurveTo(13, 14, 6.5, 16); ctx.quadraticCurveTo(0, 14, 0, 6); ctx.closePath(); }, fld = () => { ctx.moveTo(1.8, -8.4); ctx.lineTo(11.4, -8.4); ctx.lineTo(11.4, 5.6); ctx.quadraticCurveTo(11.4, 12, 6.5, 13.8); ctx.quadraticCurveTo(1.8, 12, 1.8, 5.6); ctx.closePath(); };
          this.fs(ctx, "#6b4a2a", OUT, sh); this.fs(ctx, "#a1887f", null, fld);
          this.cel(ctx, fld, 1, -9, 3.4, 24, 0.24); ctx.fillStyle = "rgba(255,255,255,0.24)"; ctx.fillRect(2.6, -8, 8.2, 0.8); // the field's dark side and light
          ctx.strokeStyle = "rgba(255,255,255,0.3)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(0.9, -9); ctx.lineTo(12.1, -9); ctx.lineTo(12.1, 6); ctx.stroke(); // the rim's light
          if (L.shieldEmblem === "tree") { ctx.fillStyle = "#3f6a3e"; ctx.beginPath(); ctx.arc(6.5, -2.2, 3.2, 0, TAU); ctx.arc(4.4, 0.8, 2.4, 0, TAU); ctx.arc(8.6, 0.8, 2.4, 0, TAU); ctx.fill(); ctx.fillStyle = "#6aa36a"; ctx.beginPath(); ctx.arc(7.4, -3.4, 1.6, 0, TAU); ctx.arc(5.4, -0.4, 1, 0, TAU); ctx.fill(); ctx.fillStyle = "#5a3a22"; ctx.fillRect(5.8, 1, 1.4, 6.4); ctx.fillRect(6.2, 5.4, 3.6, 1); ctx.fillStyle = "rgba(255,255,255,0.25)"; ctx.fillRect(6, 1.2, 0.5, 5.6); } // a tree
          else { this.circ(ctx, 6.5, 1, 3, A, null); ctx.fillStyle = "rgba(0,0,0,0.25)"; ctx.beginPath(); ctx.arc(6.5, 1, 1.3, 0, TAU); ctx.fill(); }
          ctx.fillStyle = "#c9c3b8"; for (const [rx, ry] of [[2.8, -7], [10.4, -7], [2.8, 5], [10.4, 5], [6.5, 12]]) { ctx.beginPath(); ctx.arc(rx, ry, 0.55, 0, TAU); ctx.fill(); } // rim rivets
          break;
        }
        case "bomb":
          if (hero && this.heroProj(ctx, "bomb", hero, 7.5, t, { c1: A, c2: B2, c3: A })) break; // the hero's own lob, in the hand: Rock, Grenade, Iron Bomb, Boulder, Skull Bomb… (HERO_KIT) — what he holds is what he throws
          this.circ(ctx, 3, 2, 6.5, "#2b2b33", OUT);
          ctx.fillStyle = "rgba(255,255,255,0.14)"; ctx.beginPath(); ctx.arc(1, -0.5, 3, 0, TAU); ctx.fill();
          ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(6, -4); ctx.quadraticCurveTo(9, -7, 9, -9); ctx.stroke();
          this.circ(ctx, 9.5, -10, 2 + Math.sin(t * 20) * 0.6, "#ffc93c", null);
          ctx.save(); ctx.shadowColor = "#ff7a2f"; ctx.shadowBlur = 8; this.circ(ctx, 9.5, -10, 1, "#fff1b8", null); ctx.restore();
          break;
        case "scythe": { // a scythe: a two-tone shaft with a wrapped grip, a long curved blade with a lit outer edge and a dark inner face, a spiked collar
          ctx.strokeStyle = OUT; ctx.lineWidth = 4.6; ctx.beginPath(); ctx.moveTo(2, 16); ctx.lineTo(2, -30); ctx.stroke();
          ctx.strokeStyle = "#3a2a1a"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(2, 16); ctx.lineTo(2, -30); ctx.stroke();
          ctx.strokeStyle = "rgba(255,255,255,0.18)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(1.1, 14); ctx.lineTo(1.1, -28); ctx.stroke(); ctx.strokeStyle = "rgba(0,0,0,0.3)"; ctx.lineWidth = 0.7; ctx.beginPath(); ctx.moveTo(3.2, 14); ctx.lineTo(3.2, -28); ctx.stroke();
          this.fs(ctx, "#5a3a22", OUT, () => this.rrect(ctx, 0.2, -3, 3.6, 9, 1.2)); ctx.strokeStyle = "rgba(255,255,255,0.25)"; ctx.lineWidth = 0.6; ctx.beginPath(); for (let i = 0; i < 3; i++) { ctx.moveTo(0.4, -1.6 + i * 2.6); ctx.lineTo(3.6, -2.4 + i * 2.6); } ctx.stroke(); // the wrapped grip
          ctx.save(); ctx.shadowColor = A; ctx.shadowBlur = 8;
          this.fs(ctx, "#c9d3e6", OUT, () => { ctx.moveTo(1, -31.5); ctx.quadraticCurveTo(14, -37, 24, -33); ctx.quadraticCurveTo(22, -24, 16, -17); ctx.quadraticCurveTo(18, -25, 12, -28.5); ctx.quadraticCurveTo(6, -30.5, 1, -28.5); ctx.closePath(); }); // the blade
          this.fs(ctx, "#8794b4", null, () => { ctx.moveTo(1, -29.5); ctx.quadraticCurveTo(12, -30.5, 16, -17); ctx.quadraticCurveTo(22, -24, 24, -33); ctx.quadraticCurveTo(14, -34, 1, -31.5); ctx.closePath(); }); // hmm: the dark inner face
          ctx.strokeStyle = "rgba(255,255,255,0.6)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(3, -31.6); ctx.quadraticCurveTo(14, -36.4, 23.2, -33); ctx.stroke(); // the lit outer edge
          ctx.restore();
          this.fs(ctx, "#8b5a2b", OUT, () => this.rrect(ctx, -0.6, -32.6, 5.2, 4.4, 1.2)); ctx.fillStyle = "rgba(255,255,255,0.35)"; ctx.fillRect(-0.2, -32.2, 4.4, 0.7); // the collar
          glow(18, -18, 3, s);
          break;
        }
        case "book":
          this.fs(ctx, B2, OUT, () => this.rrect(ctx, -1, -7, 13, 15, 2));
          ctx.fillStyle = "#f3e9d2"; ctx.fillRect(1, -5, 9, 11); ctx.strokeStyle = "rgba(0,0,0,0.2)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(2, -2); ctx.lineTo(9, -2); ctx.moveTo(2, 1); ctx.lineTo(9, 1); ctx.moveTo(2, 4); ctx.lineTo(9, 4); ctx.stroke();
          ctx.fillStyle = A; ctx.fillRect(5.5, -5, 0.9, 11);
          glow(6.5, 0, 3, s);
          break;
        case "dice":
          this.fs(ctx, "#f2f4ff", OUT, () => this.rrect(ctx, -1, -8, 8, 8, 2)); this.fs(ctx, "#f2f4ff", OUT, () => this.rrect(ctx, 4, -1, 8, 8, 2));
          ctx.fillStyle = "#1a1b2a"; ctx.beginPath(); ctx.arc(3, -4, 1.1, 0, TAU); ctx.arc(8, 3, 1.1, 0, TAU); ctx.arc(5.5, 0.5, 1.1, 0, TAU); ctx.arc(10.5, 5.5, 1.1, 0, TAU); ctx.fill();
          ctx.fillStyle = "#e63946"; ctx.beginPath(); ctx.arc(1, -6, 1.1, 0, TAU); ctx.fill();
          break;
        case "wrench": { // a big pipe wrench: a red grooved handle, a steel head with an open jaw, a lit edge
          ctx.lineCap = "round";
          ctx.strokeStyle = OUT; ctx.lineWidth = 5.6; ctx.beginPath(); ctx.moveTo(0, 4); ctx.lineTo(9, -10.5); ctx.stroke();
          ctx.strokeStyle = "#b8323a"; ctx.lineWidth = 3.4; ctx.beginPath(); ctx.moveTo(0, 4); ctx.lineTo(9, -10.5); ctx.stroke();
          ctx.strokeStyle = "rgba(255,255,255,0.35)"; ctx.lineWidth = 0.9; ctx.beginPath(); ctx.moveTo(0.3, 2.8); ctx.lineTo(8.7, -10); ctx.stroke();
          ctx.strokeStyle = "rgba(0,0,0,0.28)"; ctx.lineWidth = 0.7; ctx.beginPath(); for (let i = 0; i < 3; i++) { ctx.moveTo(2 + i * 2.2, 0.8 - i * 3.4); ctx.lineTo(3.2 + i * 2.2, 0.2 - i * 3.4); } ctx.stroke(); ctx.lineCap = "butt"; // grip grooves
          const dx = 0.53, dy = -0.85, nx = 0.85, ny = 0.53, P = (a, b) => [9 + a * dx + b * nx, -10.5 + a * dy + b * ny], poly = (pts, fill, stroke) => { ctx.beginPath(); pts.forEach(([a, b], i) => { const [x, y] = P(a, b); if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y); }); ctx.closePath(); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = this.lw || 1.5; ctx.stroke(); } };
          poly([[-1.5, -3.4], [2.8, -3.4], [6.2, -1.2], [6.2, 3.4], [3.2, 3.4], [3.2, 0.4], [-1.5, 0.4]], "#9aa3b5", OUT); // the head, its jaw open to the upper side
          poly([[-1.5, -3.4], [2.8, -3.4], [6.2, -1.2], [6.2, 3.4], [3.2, 3.4], [3.2, 0.4], [-1.5, 0.4]], null, null); this.cel(ctx, () => poly([[-1.5, -3.4], [2.8, -3.4], [6.2, -1.2], [6.2, 3.4], [3.2, 3.4], [3.2, 0.4], [-1.5, 0.4]], null, null), 9 - 2 * nx - 3, -10.5 - 2 * ny - 3, 3, 8, 0.28);
          ctx.strokeStyle = "rgba(255,255,255,0.45)"; ctx.lineWidth = 0.7; ctx.beginPath(); { const [x1, y1] = P(-1, -2.9), [x2, y2] = P(2.6, -2.9); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); } ctx.stroke(); // the head's light
          glow(12, -12, 3, s);
          break;
        }
        case "daggers": { // a pair of throwing blades held fanned in the fist
          for (const [dx, dy, r] of [[0, 0, -0.18], [2.5, 1.5, 0.18]]) { ctx.save(); ctx.translate(dx, dy); ctx.rotate(r);
            ctx.strokeStyle = OUT; ctx.lineWidth = 3.6; ctx.beginPath(); ctx.moveTo(0, 2); ctx.lineTo(9, -7); ctx.stroke();
            ctx.strokeStyle = "#dfe6f5"; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(0, 2); ctx.lineTo(9, -7); ctx.stroke();
            ctx.strokeStyle = "#5a3a22"; ctx.lineWidth = 2.6; ctx.beginPath(); ctx.moveTo(-2.5, 4.5); ctx.lineTo(0, 2); ctx.stroke(); ctx.restore(); }
          if (arm.flame) { ctx.save(); ctx.globalAlpha *= 0.8; ctx.shadowColor = "#ff7a2f"; ctx.shadowBlur = 10; ctx.strokeStyle = "#ffb347"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(3, -1); ctx.lineTo(11, -9); ctx.stroke(); ctx.restore(); }
          break;
        }
        case "cards": { // a fan of cards
          for (let i = 0; i < 3; i++) { ctx.save(); ctx.rotate(-0.35 + i * 0.35); this.fs(ctx, "#f7f3e8", OUT, () => this.rrect(ctx, 0, -2.6, 7.5, 5.2, 0.8)); ctx.fillStyle = i === 1 ? "#e63946" : B2; ctx.fillRect(1, -1.6, 5.5, 3.2); ctx.restore(); }
          break;
        }
        case "wand":
          ctx.strokeStyle = OUT; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(-1, 4); ctx.lineTo(9, -9); ctx.stroke();
          ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 2.2; ctx.beginPath(); ctx.moveTo(-1, 4); ctx.lineTo(9, -9); ctx.stroke();
          ctx.save(); ctx.shadowColor = A; ctx.shadowBlur = 8 + 10 * s; this.circ(ctx, 9.8, -9.8, 2 + 1.5 * s, A, OUT); ctx.restore();
          glow(9.8, -9.8, 2, s);
          break;
        case "flask":
          this.fs(ctx, "rgba(190,230,255,0.75)", OUT, () => { ctx.moveTo(0, -8); ctx.lineTo(4, -8); ctx.lineTo(4, -4); ctx.quadraticCurveTo(9, -1, 7, 5); ctx.quadraticCurveTo(5, 8, 2, 8); ctx.quadraticCurveTo(-1, 8, -3, 5); ctx.quadraticCurveTo(-5, -1, 0, -4); ctx.closePath(); });
          this.fs(ctx, A, null, () => { ctx.moveTo(-3.4, 1); ctx.lineTo(7.4, 1); ctx.quadraticCurveTo(8, 6, 2, 7.4); ctx.quadraticCurveTo(-4, 6, -3.4, 1); ctx.closePath(); });
          ctx.fillStyle = "#8b5a2b"; ctx.fillRect(-0.5, -11, 5, 3.5);
          ctx.save(); ctx.globalAlpha *= 0.6; ctx.shadowColor = A; ctx.shadowBlur = 8; ctx.beginPath(); ctx.arc(2, 4, 3, 0, TAU); ctx.fill(); ctx.restore();
          break;
        case "rock":
          this.fs(ctx, "#6b6b70", OUT, () => { ctx.moveTo(-5, 3); ctx.lineTo(-4, -3); ctx.lineTo(0, -6); ctx.lineTo(5, -4); ctx.lineTo(6, 2); ctx.lineTo(3, 6); ctx.lineTo(-2, 6); ctx.closePath(); });
          ctx.strokeStyle = "rgba(255,255,255,0.2)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(-3, -2); ctx.lineTo(1, -4.5); ctx.moveTo(1, 1); ctx.lineTo(4, 3); ctx.stroke();
          break;
        case "javelin":
          ctx.strokeStyle = OUT; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(-6, 10); ctx.lineTo(16, -24); ctx.stroke();
          ctx.strokeStyle = "#a0743c"; ctx.lineWidth = 2.2; ctx.beginPath(); ctx.moveTo(-6, 10); ctx.lineTo(16, -24); ctx.stroke();
          this.fs(ctx, "#dfe6f5", OUT, () => { ctx.moveTo(16, -24); ctx.lineTo(14, -31); ctx.lineTo(20, -26); ctx.closePath(); });
          ctx.strokeStyle = A; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(11, -17); ctx.lineTo(14, -13); ctx.stroke();
          break;
        case "orb": { // a ward stone floating over the palm
          const fy = -6 + Math.sin(t * 3) * 1.2; ctx.save(); ctx.shadowColor = A; ctx.shadowBlur = 12 + 10 * s; this.circ(ctx, 2, fy, 4.2, A, OUT); ctx.restore();
          ctx.fillStyle = "rgba(255,255,255,0.7)"; ctx.beginPath(); ctx.arc(0.8, fy - 1.4, 1.3, 0, TAU); ctx.fill();
          ctx.strokeStyle = this.hexA("#ffffff", 0.35); ctx.lineWidth = 1; ctx.beginPath(); ctx.ellipse(2, fy, 7, 2.2, 0, 0, TAU); ctx.stroke();
          break;
        }
        case "sun": { // a small sun cupped in the palm (dawnbringer's Solar Bomb)
          const fl = 1 + Math.sin(t * 22) * 0.12; ctx.save(); ctx.shadowColor = "#ffd166"; ctx.shadowBlur = 14 + 10 * s; this.circ(ctx, 2, -1, 4.2 * fl, "#ffd166", null); this.circ(ctx, 2, -1.5, 2.4 * fl, "#fff3c4", null); this.circ(ctx, 2, -2, 1.2, "#ffffff", null); ctx.restore();
          ctx.strokeStyle = "#ffd166"; ctx.lineWidth = 1.2; ctx.lineCap = "round"; for (let i = 0; i < 6; i++) { const q = t * 2 + (i * TAU) / 6; ctx.beginPath(); ctx.moveTo(2 + Math.cos(q) * 5.5, -1 + Math.sin(q) * 5.5); ctx.lineTo(2 + Math.cos(q) * 7.5, -1 + Math.sin(q) * 7.5); ctx.stroke(); }
          break;
        }
        case "gear": { // a brass gear held like a disc (tinkerer's Cog Shot / Saw Discs)
          ctx.save(); ctx.translate(3, -3); ctx.rotate(t * 4); this.pkGear(ctx, 6.6, OUT, OUT, 7); this.pkGear(ctx, 5.6, A, "#3a2d14", 7); ctx.fillStyle = "#3a2d14"; ctx.beginPath(); ctx.arc(0, 0, 1.6, 0, TAU); ctx.fill(); ctx.restore(); break;
        }
        case "skull": { // a little skull (reaper's Skull Bomb)
          ctx.save(); ctx.translate(3, -4); this.pkSkull(ctx, 6.2, OUT, OUT); this.pkSkull(ctx, 5.2, "#e8e8dc", "#1a1a22"); ctx.fillStyle = A; ctx.beginPath(); ctx.arc(-1.9, -1.3, 0.9, 0, TAU); ctx.arc(1.9, -1.3, 0.9, 0, TAU); ctx.fill(); ctx.restore(); break;
        }
        case "ember": { // a fireball cupped in the palm (pyromancer's Fireball)
          const fl = 1 + Math.sin(t * 22) * 0.12; ctx.save(); ctx.shadowColor = "#ff7a2f"; ctx.shadowBlur = 14 + 10 * s; this.circ(ctx, 2, -1, 4 * fl, "#ff7a2f", null); this.circ(ctx, 2, -1.5, 2.4 * fl, "#ffc93c", null); this.circ(ctx, 2, -2, 1.2, "#fff1b8", null); ctx.restore();
          break;
        }
      }
      ctx.restore();
    },
    // white slash arc that follows a blade/strike and fades
    heroTrail(ctx, arm, accent) {
      const a = Math.min(1, arm.trail * 1.3); ctx.save(); ctx.globalAlpha *= 0.9 * a;
      this.bladeTrail(ctx, arm.hx, arm.hy, arm.rot - 0.7, 24, 1.05, a, "#ffffff", accent || "#ffffff", 7);
      ctx.restore();
    },
    // Flaming whip (held in the off hand). 13 braided segments hang from the fist; during the lash a wave travels down the
    // leash and the tip cracks with a flash. ph = { a: anticipation, q: crack progress, f: settle progress }.
    heroWhip(ctx, L, arm, t, OUT) {
      const ph = arm.whip || { a: 0, q: 0, f: 1 }, N = 13, seg = 3.4, pts = [[arm.hx, arm.hy]], tilt = Math.max(-1, Math.min(1, ph.tilt || 0));
      let x = arm.hx, y = arm.hy;
      const lash = ph.q > 0 && ph.q < 1 ? ph.q : 0, settle = ph.q >= 1 ? ph.f : 1;
      for (let i = 0; i < N; i++) {
        const u = i / (N - 1), sw = Math.sin(t * 2.6 + u * 5) * 0.08 * u;
        // rest: hangs down from the fist and curls forward along the ground (tip ahead of the hero)
        const rest = Math.PI * 0.62 + sw + (u > 0.55 ? (u - 0.55) * 1.6 : 0);
        // raised behind the shoulder while cocking, trailing back
        const ant = Math.PI * 0.95 + Math.sin(t * 6) * 0.05 * u;
        // lash: a wave travelling outward — segments snap toward the target ahead, the un-reached tail still trails back
        const fwd = -0.25 + 0.95 * tilt + u * 0.5 * (1 - Math.abs(tilt) * 0.45) + Math.sin(u * Math.PI * 2 - lash * 7) * 0.18 * (1 - lash); // the lash points at the target
        let ang;
        if (lash > 0) ang = u < lash * 1.1 ? fwd : ant;
        else if (settle < 1) { const k = settle * settle * (3 - 2 * settle); ang = fwd + (rest - fwd) * k + Math.sin(settle * Math.PI * 3) * (1 - settle) * 0.4 * Math.sin(u * Math.PI); }
        else ang = rest + (ant - rest) * ph.a;
        if (y + Math.sin(ang) * seg > 0) ang = Math.sin(ang) > 0 ? 0 : ang; // touched the ground: slide forward along it
        x += Math.cos(ang) * seg; y += Math.sin(ang) * seg; if (y > 0) y = 0; pts.push([x, y]);
      }
      const A = L.accent;
      for (let i = 0; i < N; i++) { const [x1, y1] = pts[i], [x2, y2] = pts[i + 1], u = i / N, w = 2.8 - 1.5 * u; // braided leash
        ctx.strokeStyle = OUT; ctx.lineWidth = w + 1.4; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
        ctx.strokeStyle = i % 2 ? "#5a3a22" : "#2e1d12"; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); }
      ctx.strokeStyle = "#6b4423"; ctx.lineWidth = 4.2; ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]); ctx.lineTo(pts[1][0], pts[1][1]); ctx.stroke(); // handle
      this.circ(ctx, pts[0][0], pts[0][1], 2.3, "#d9a441", OUT);
      ctx.save(); ctx.shadowColor = "#ff7a2f"; ctx.shadowBlur = 10; // flames lick off the last two thirds of the leash
      for (let i = 4; i <= N; i++) { const [px, py] = pts[i], [qx, qy] = pts[i - 1], dx = px - qx, dy = py - qy, len = Math.hypot(dx, dy) || 1, nx = -dy / len, ny = dx / len, sgn = ny < 0 ? 1 : -1, ux = dx / len, uy = dy / len;
        const fl = (0.65 + 0.35 * Math.sin(t * 17 + i * 2.1)) * (i / N) * 7.5 + 2.2, fx = nx * sgn, fy = ny * sgn;
        ctx.fillStyle = "#ff7a2f"; ctx.beginPath(); ctx.moveTo(px - ux * 1.6, py - uy * 1.6); ctx.quadraticCurveTo(px + fx * fl * 0.55 + ux * fl * 0.25, py + fy * fl * 0.55 + uy * fl * 0.25, px + fx * fl + ux * fl * 0.45, py + fy * fl + uy * fl * 0.45); ctx.quadraticCurveTo(px + fx * fl * 0.35 + ux * fl * 0.5, py + fy * fl * 0.35 + uy * fl * 0.5, px + ux * 1.6, py + uy * 1.6); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#ffc93c"; ctx.beginPath(); ctx.moveTo(px - ux * 1.1, py - uy * 1.1); ctx.quadraticCurveTo(px + fx * fl * 0.4 + ux * fl * 0.2, py + fy * fl * 0.4 + uy * fl * 0.2, px + fx * fl * 0.62 + ux * fl * 0.3, py + fy * fl * 0.62 + uy * fl * 0.3); ctx.quadraticCurveTo(px + fx * fl * 0.25 + ux * fl * 0.35, py + fy * fl * 0.25 + uy * fl * 0.35, px + ux * 1.1, py + uy * 1.1); ctx.closePath(); ctx.fill(); }
      ctx.restore();
      const tip = pts[N]; ctx.save(); ctx.shadowColor = "#fff1b8"; ctx.shadowBlur = 10; this.circ(ctx, tip[0], tip[1], 1.6, "#fff1b8", null); ctx.restore();
      if (lash > 0.7) { const k = (lash - 0.7) / 0.3; ctx.save(); ctx.globalAlpha *= k; ctx.shadowColor = "#ffc93c"; ctx.shadowBlur = 18; this.circ(ctx, tip[0], tip[1], 3 + 6 * k, "#ffc93c", null); this.circ(ctx, tip[0], tip[1], 1.5 + 2.5 * k, "#ffffff", null); ctx.restore(); } // the crack
      void OUT;
    },
    heroPauldrons(ctx, L, OUT) { // steel shoulder plates (look.pauldrons): a main plate with a rim highlight, a lower lame, an accent stud, the under-edge shadow; the far plate in shadow
      const P = L.pauldrons, PM = this.mix(P, "#000000", 0.18);
      for (const sx of (L.pauldronOne ? [1] : [-1, 1])) { ctx.save(); if (L.pauldronOne) { ctx.translate(sx * 7, -30); ctx.scale(1.18, 1.18); ctx.translate(-sx * 7, 30); } // a single, larger plate on the near shoulder
        const plate = () => { ctx.moveTo(sx * 4, -31.5); ctx.quadraticCurveTo(sx * 12, -34, sx * 14.2, -28); ctx.quadraticCurveTo(sx * 11, -24.8, sx * 5, -27.2); ctx.closePath(); };
        this.fs(ctx, P, OUT, plate);
        if (sx < 0) this.cel(ctx, plate, -15, -35, 15, 12, 0.3);
        this.fs(ctx, PM, OUT, () => { ctx.moveTo(sx * 5, -27.2); ctx.quadraticCurveTo(sx * 11, -24.8, sx * 14.2, -28); ctx.lineTo(sx * 13.4, -26); ctx.quadraticCurveTo(sx * 10.5, -23, sx * 5.4, -25.4); ctx.closePath(); }); // the lower lame
        ctx.strokeStyle = "rgba(255,255,255,0.55)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(sx * 6, -31.2); ctx.quadraticCurveTo(sx * 11.5, -32.4, sx * 13.2, -28.6); ctx.stroke();
        ctx.fillStyle = L.accent; ctx.beginPath(); ctx.arc(sx * 9.4, -29, 1.1, 0, TAU); ctx.fill(); ctx.fillStyle = "rgba(255,255,255,0.55)"; ctx.beginPath(); ctx.arc(sx * 9.1, -29.3, 0.4, 0, TAU); ctx.fill();
        ctx.strokeStyle = "rgba(255,255,255,0.3)"; ctx.lineWidth = 0.7; ctx.beginPath(); ctx.moveTo(sx * 6, -25.8); ctx.quadraticCurveTo(sx * 10.5, -23.6, sx * 13.2, -26.2); ctx.stroke(); // the lame's light
        ctx.restore(); }
    },
    L_pin(c) { return this.mix(c, "#000000", 0.3); }, // the cape's pin band: a darker shade of the cloak
    heroCowl(ctx, color, t, o, hx, hy) { // a cowl draped behind the skull and over the shoulders, continuous with the cloak; ragged at the back, its top edge lit warm by the fire
      const sw = Math.sin(t * 2.2) * 0.8 + (o && o.moving ? -2 : 0), CD = this.mix(color, "#000000", 0.35), CL = this.mix(color, "#9aa3b8", 0.3);
      const cowl = () => { ctx.moveTo(hx - 12, hy + 10); ctx.quadraticCurveTo(hx - 17, hy + 1, hx - 15 + sw * 0.3, hy - 8); ctx.lineTo(hx - 13 + sw * 0.5, hy - 10.5); ctx.lineTo(hx - 14 + sw * 0.5, hy - 13); ctx.quadraticCurveTo(hx - 12, hy - 18.5, hx - 5, hy - 16.5); ctx.lineTo(hx - 3.5, hy - 15.2); ctx.quadraticCurveTo(hx + 2, hy - 16.5, hx + 6, hy - 12); ctx.lineTo(hx + 7, hy + 3); ctx.quadraticCurveTo(hx + 9, hy + 8, hx + 12, hy + 10); ctx.closePath(); };
      this.fs(ctx, color, "rgba(8,10,20,0.7)", cowl);
      this.cel(ctx, cowl, hx - 18, hy - 20, 12, 32, 0.35); // the back of the cowl in shadow
      ctx.strokeStyle = CL; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx - 11 + sw * 0.4, hy - 7); ctx.quadraticCurveTo(hx - 11.5, hy - 13.5, hx - 6, hy - 15.6); ctx.quadraticCurveTo(hx, hy - 16.6, hx + 4.8, hy - 12.6); ctx.stroke(); // a cool rim along the hood's edge
      ctx.strokeStyle = this.mix(color, "#c8d2e8", 0.22); ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(hx - 12.5 + sw * 0.3, hy - 2); ctx.quadraticCurveTo(hx - 13 + sw * 0.3, hy + 4, hx - 11.5, hy + 9); ctx.stroke(); // a lit fold down the back
      ctx.strokeStyle = "rgba(255,150,70,0.55)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(hx - 11.5 + sw * 0.4, hy - 11.5); ctx.quadraticCurveTo(hx - 11, hy - 17, hx - 5, hy - 15.9); ctx.stroke(); // the fire's light on the hood's edge
      ctx.strokeStyle = "rgba(0,0,0,0.3)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(hx - 9, hy - 4); ctx.quadraticCurveTo(hx - 10.5 + sw * 0.3, hy + 2, hx - 9, hy + 8); ctx.moveTo(hx - 4, hy - 2); ctx.quadraticCurveTo(hx - 5, hy + 3, hx - 3.5, hy + 8); ctx.stroke(); // folds
      ctx.fillStyle = CD; ctx.beginPath(); ctx.moveTo(hx - 12, hy + 10); ctx.lineTo(hx - 14.5 + sw * 0.3, hy + 12.5); ctx.lineTo(hx - 10, hy + 11.5); ctx.lineTo(hx - 8, hy + 13.5); ctx.lineTo(hx - 5, hy + 10.5); ctx.closePath(); ctx.fill(); // ragged points where it meets the shoulders
    },
    heroCape(ctx, color, t, o, tatter) { // a cloak: pinned at the shoulders, flaring out behind (to the left = away from the facing), trailing when he runs; folds, a lit edge, the dark side
      const sway = Math.sin(t * 4) * 2.5 + (o.moving ? -7 : 0), CD = this.mix(color, "#0c0a14", 0.45);
      const cloak = () => { ctx.moveTo(-9, -29.5); ctx.lineTo(9, -29.5); ctx.quadraticCurveTo(13, -18, 13.5, -1);
        if (tatter) { ctx.lineTo(11, 1.5); ctx.lineTo(9.2, -1.5); ctx.lineTo(6.5, 2.5); ctx.lineTo(4.2, -0.5); ctx.lineTo(1 + sway * 0.3, 3); ctx.lineTo(-1.5, -0.5); ctx.lineTo(-4.5 + sway * 0.3, 3); ctx.lineTo(-7 + sway * 0.4, -0.5); ctx.lineTo(-10 + sway * 0.5, 2.5); ctx.lineTo(-12.5 + sway * 0.7, -1); ctx.lineTo(-15 + sway, 1.5); ctx.lineTo(-17 + sway, -6); } // a hem in rags
        else { ctx.quadraticCurveTo(2 + sway * 0.3, 3, -9 + sway * 0.5, 1.5); ctx.quadraticCurveTo(-16 + sway, 0, -17 + sway, -6); }
        ctx.quadraticCurveTo(-14, -18, -9, -29.5); ctx.closePath(); };
      this.fs(ctx, color, "rgba(8,10,20,0.6)", cloak);
      this.cel(ctx, cloak, -18, -30, 9 + sway * 0.5, 34, 0.3); // the trailing side in shadow
      ctx.lineWidth = 0.8; ctx.strokeStyle = CD; ctx.beginPath(); ctx.moveTo(-3, -26); ctx.quadraticCurveTo(-3.6 + sway * 0.3, -14, -6 + sway * 0.6, -2); ctx.moveTo(3, -26); ctx.quadraticCurveTo(2.4 + sway * 0.3, -14, sway * 0.5, -1); ctx.moveTo(8.5, -24); ctx.quadraticCurveTo(9 + sway * 0.2, -12, 9.6, -2); ctx.stroke(); // folds
      ctx.strokeStyle = this.mix(color, "#c8d2e8", 0.42); ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(9.6, -28); ctx.quadraticCurveTo(12.8, -18, 13.1, -2); ctx.stroke(); // lit edge
      ctx.strokeStyle = this.mix(color, "#c8d2e8", 0.3); ctx.lineWidth = 0.9; ctx.beginPath(); ctx.moveTo(-13.5 + sway, -8); ctx.quadraticCurveTo(-11, -20, -9.2, -28); ctx.moveTo(-3, -25); ctx.quadraticCurveTo(-3.8 + sway * 0.3, -14, -6.5 + sway * 0.6, -3); ctx.stroke(); // lit folds on the trailing side
      this.fs(ctx, this.L_pin(color), "rgba(8,10,20,0.6)", () => this.rrect(ctx, -9.5, -30.5, 19, 2.6, 1.2)); ctx.fillStyle = "rgba(255,255,255,0.3)"; ctx.fillRect(-8.5, -30.2, 17, 0.6); // the cape's pin band
    },
    heroWings(ctx, color, t) { // feathered wings: a tapered arm, a fan of six feathers (the primaries longer), each with a lit shaft
      const flap = Math.sin(t * 7) * 0.22, OUT2 = "rgba(8,10,20,0.6)", DK = this.mix(color, "#1a1030", 0.35);
      for (const s of [-1, 1]) {
        ctx.save(); ctx.translate(s * 5, -30); ctx.rotate(s * (-0.55 + flap)); ctx.scale(s, 1);
        for (let i = 0; i < 6; i++) { const k = i / 5, ax = 3 + k * 18, ay = -1.5 - k * 7.5, len = 9 + k * 9, ang = 1.05 + k * 0.55 + Math.sin(t * 7 + i * 0.5) * 0.05; // the feathers hang from the arm, fanning outward
          ctx.save(); ctx.translate(ax, ay); ctx.rotate(ang);
          this.fs(ctx, i % 2 ? color : DK, OUT2, () => { ctx.moveTo(-1.7, 0); ctx.quadraticCurveTo(-2.5, len * 0.6, 0, len); ctx.quadraticCurveTo(2.5, len * 0.6, 1.7, 0); ctx.closePath(); });
          ctx.strokeStyle = "rgba(255,255,255,0.4)"; ctx.lineWidth = 0.6; ctx.beginPath(); ctx.moveTo(0.7, 1.5); ctx.lineTo(0.2, len - 2.5); ctx.stroke(); ctx.restore(); }
        this.fs(ctx, this.mix(color, "#000000", 0.14), OUT2, () => { ctx.moveTo(-1, 1); ctx.quadraticCurveTo(10, -7, 23, -10.5); ctx.quadraticCurveTo(25, -8.5, 22, -6.5); ctx.quadraticCurveTo(11, -2.5, 0, 3.5); ctx.closePath(); }); // the wing's arm
        ctx.strokeStyle = "rgba(255,255,255,0.4)"; ctx.lineWidth = 0.7; ctx.beginPath(); ctx.moveTo(1, 0); ctx.quadraticCurveTo(11, -6.4, 22, -9.6); ctx.stroke(); // its light
        ctx.restore();
      }
    },
    heroSlime(ctx, L, t, o, OUT) {
      const sq = (1 + Math.sin((o.moving ? o.walk : t * 2) * 8) * 0.06) * (1 - 0.12 * this.atkS(o));
      if (L.cape) { const sw = Math.sin(t * 4) * 2 + (o.moving ? -6 : 0); this.fs(ctx, L.cape, OUT, () => { ctx.moveTo(-12, -24); ctx.quadraticCurveTo(-18, -12, -20 + sw, 6); ctx.quadraticCurveTo(-6, 9, 14, 6); ctx.quadraticCurveTo(16, -12, 10, -24); ctx.closePath(); }); ctx.fillStyle = "rgba(255,255,255,0.85)"; ctx.beginPath(); ctx.ellipse(0, -23, 13, 3.2, 0, 0, TAU); ctx.fill(); } // royal cape with a fur collar
      const g = ctx.createRadialGradient(6, -23, 2, 0, -14, 22); g.addColorStop(0, this.mix(L.skin, "#ffffff", 0.12)); g.addColorStop(0.55, L.skin); g.addColorStop(1, this.mix(L.body, "#0a2a18", 0.35));
      this.fs(ctx, g, OUT, () => ctx.ellipse(0, -14, 19, 16 * sq, 0, 0, TAU));
      this.fs(ctx, this.hexA(L.body2, 0.5), null, () => ctx.ellipse(0, -6, 14, 5.5, 0, 0, TAU));
      this.fs(ctx, "rgba(255,255,255,0.32)", null, () => ctx.ellipse(6, -24, 5, 2.6, 0.5, 0, TAU));
      if (!this.lite) for (const [dx, dy, dr] of [[-13.5, -2.5, 2.3], [12.5, -1, 1.9], [-5.5, -0.5, 1.5]]) { this.fs(ctx, L.skin, OUT, () => { ctx.moveTo(dx - dr, dy - 2); ctx.quadraticCurveTo(dx - dr, dy + 2.5, dx, dy + 3.5 + dr); ctx.quadraticCurveTo(dx + dr, dy + 2.5, dx + dr, dy - 2); ctx.closePath(); }); ctx.fillStyle = "rgba(255,255,255,0.3)"; ctx.fillRect(dx - dr * 0.5, dy - 1, 0.6, 2.2); } // drips running off the body
      ctx.fillStyle = "rgba(255,255,255,0.16)"; ctx.beginPath(); ctx.arc(-11, -11, 2.2, 0, TAU); ctx.arc(13, -13, 1.6, 0, TAU); ctx.arc(-4, -27, 1.3, 0, TAU); ctx.fill(); // inner bubbles
      this.circ(ctx, -5, -16, 4.5, "#fff", OUT); this.circ(ctx, 7, -16, 4.5, "#fff", OUT);
      ctx.save(); ctx.shadowColor = L.eyesColor || "#ff2d2d"; ctx.shadowBlur = 8; this.circ(ctx, -4, -15.5, 2, L.eyesColor || "#ff2d2d", null); this.circ(ctx, 8, -15.5, 2, L.eyesColor || "#ff2d2d", null); ctx.restore();
      ctx.strokeStyle = "#103010"; ctx.lineWidth = 2; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-9.5, -23); ctx.lineTo(-1.5, -20.2); ctx.moveTo(3, -20.2); ctx.lineTo(12.5, -23); ctx.stroke(); // heavy royal brows
      ctx.strokeStyle = "#103010"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(1, -9, 4.5, 0.3, Math.PI - 0.3); ctx.stroke(); // a wide grin
      ctx.fillStyle = "#f4f6e8"; ctx.beginPath(); for (const tx of [-2.2, 1, 4.2]) { ctx.moveTo(tx - 1, -5.6); ctx.lineTo(tx + 1, -5.6); ctx.lineTo(tx, -3.6); ctx.closePath(); } ctx.fill();
      if (L.hat === "crown") this.heroCrown(ctx, 0, -30, OUT, L.crownGem || "#e63946");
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
      // which motion each hand runs: the main hand follows the hero's starting weapon (or the first owned weapon assigned to it), the free hand follows the weapon it carries
      const kitOf = (w) => (w ? OMR.kitFor(G.heroId, w) : null), mainK = kitOf(G.mainWeapon ? G.mainWeapon() : null);
      let mainAnim = mainK && mainK.hand === "main" ? mainK.anim : "idle";
      if (mainAnim === "idle") for (const q of G.weapons || []) { const k = kitOf(q); if (k && k.hand === "main") { mainAnim = k.anim; break; } }
      const offW = G.offWeapon ? G.offWeapon() : null, offK = kitOf(offW);
      this.drawHero(ctx, L, t, { hero: G.heroId, face: p.face, moving: p.moving, walk: p.walk, seed: 1, attack: G.attackT || 0, aim: G.attackAim || 0, alt: G.attackFlip ? 1 : 0,
        hands: G.hands, mainAnim, offAnim: offK ? offK.anim : "idle", offItem: offK ? offK.item : "none", motif: OMR.HERO_MOTIF[G.heroId] });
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
    heroIdFor(L) { for (const id in OMR.CHARACTERS) if (OMR.CHARACTERS[id].look === L) return id; return "rookie"; },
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
      // at rest the main hand holds the hero's signature item (look.item); the starting weapon's own motion only if it lives in that hand
      const id = this.heroIdFor(L), own = OMR.CHARACTERS[id] ? OMR.CHARACTERS[id].weapon : null, k0 = own ? (OMR.KIT[id] || {})[own] : null, inMain = k0 && k0.hand === "main";
      this.drawHero(ctx, L, t, { hero: id, face: 1, moving: false, walk: 0, seed: 0.3, motif: OMR.HERO_MOTIF[id], mainAnim: inMain ? k0.anim : "idle", mainItem: L.item, offAnim: k0 && !inMain ? k0.anim : "idle", offItem: k0 && !inMain ? k0.item : "none" });
      ctx.restore();
    },
    rrect(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r); ctx.lineTo(x + w, y + h - r); ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h); ctx.lineTo(x + r, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - r); ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y); ctx.closePath(); },

    // ------------------------------------------------------------ weapons
    drawWeapons(ctx, G, L, T, Rr, B) {
      const p = G.player, t = this.t;
      for (const w of G.weapons) {
        const st = w.stats; if (!st) continue;
        if (st.kind === "aura") {
          const ax = p.x, ay = p.y + OMR.CONFIG.BODY_Y; // centred on the hero's body, where the hit circle is too
          const pulse = 1 + Math.sin(t * 5) * 0.03, r = st.area * pulse;
          const heroSkin = (w.id === G.startWeaponId || (G.startWeaponEvo && w.id === G.startWeaponEvo)) && G.attackSkin ? G.attackSkin.skin : null;
          const WP = this.weaponPal(G, w), ac = WP.c1; // picked-up auras glow in the hero's colour
          // A picked-up aura is the hero's own ward (Grit, Thorn Ring, Fortune Field, Void Ward…): HERO_KIT.aura, drawn around the hero's feet.
          ctx.save(); ctx.translate(ax, ay); const kitAura = !WP.main && this.heroProj(ctx, "aura", G.heroId, r, t, { c1: WP.c1, c2: WP.c2, c3: "#ffffff" }); ctx.restore();
          if (!kitAura) {
            const g = ctx.createRadialGradient(ax, ay, r * 0.2, ax, ay, r);
            g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(0.7, this.hexA(ac, 0.18)); g.addColorStop(1, this.hexA(ac, 0.45));
            ctx.fillStyle = g; ctx.beginPath(); ctx.arc(ax, ay, r, 0, TAU); ctx.fill();
            ctx.strokeStyle = this.hexA(ac, 0.6); ctx.lineWidth = 2; ctx.stroke();
            if (!WP.main) { for (let i = 0; i < 7; i++) { const a = t * 0.9 + (i * TAU) / 7; this.motifDeco(ctx, WP.motif, ax + Math.cos(a) * r, ay + Math.sin(a) * r, 2.2, WP.c2, t, a + Math.PI / 2); } } // the hero's ornament rides the ring
          }
          if (heroSkin === "stoneAura") {
            // warden: rune stones orbiting the ring, each flaring when it passes the front
            ctx.fillStyle = "#6b7a5a"; ctx.strokeStyle = "#e8c170"; ctx.lineWidth = 1.5;
            for (let i = 0; i < 8; i++) { const a = t * 0.8 + (i * TAU) / 8, sx = ax + Math.cos(a) * r, sy = ay + Math.sin(a) * r * 0.92, fl = 0.5 + 0.5 * Math.sin(t * 6 + i);
              ctx.save(); ctx.translate(sx, sy); ctx.rotate(a); ctx.beginPath(); ctx.moveTo(-5, 4); ctx.lineTo(-3, -5); ctx.lineTo(3, -6); ctx.lineTo(5, 4); ctx.closePath(); ctx.fill(); ctx.globalAlpha *= 0.4 + 0.6 * fl; ctx.stroke(); ctx.restore(); }
            ctx.fillStyle = this.hexA("#e8c170", 0.55); for (let i = 0; i < 6; i++) { const a = t * 1.2 + i * 1.1, rr = r * (0.3 + ((t * 0.25 + i * 0.17) % 0.65)); ctx.beginPath(); ctx.arc(ax + Math.cos(a) * rr, ay + Math.sin(a) * rr - 6, 2, 0, TAU); ctx.fill(); }
          } else if (heroSkin === "gooAura") {
            // slime king: wobbling goo edge + rising bubbles that pop
            ctx.strokeStyle = this.hexA("#c8ff6a", 0.7); ctx.lineWidth = 5; ctx.beginPath();
            for (let i = 0; i <= 48; i++) { const a = (i / 48) * TAU, rr = r + Math.sin(a * 6 + t * 4) * 3; const x = ax + Math.cos(a) * rr, y = ay + Math.sin(a) * rr; i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }
            ctx.closePath(); ctx.stroke();
            ctx.fillStyle = this.hexA("#c8ff6a", 0.75);
            for (let i = 0; i < 9; i++) { const ph = (t * 0.6 + i * 0.37) % 1, a = i * 2.4 + Math.sin(t + i) * 0.4, rr = r * (0.15 + 0.75 * ((i * 0.61) % 1)); const br = 2 + 3 * Math.sin(ph * Math.PI); ctx.globalAlpha *= Math.sin(ph * Math.PI); ctx.beginPath(); ctx.arc(ax + Math.cos(a) * rr, ay + Math.sin(a) * rr - ph * 18, br, 0, TAU); ctx.fill(); ctx.globalAlpha = 1; }
          }
          if (st.slow) { ctx.fillStyle = this.hexA(st.color, 0.5); for (let i = 0; i < 5; i++) { const a = t * 1.5 + i * 1.3; const rr = r * (0.4 + ((t * 0.3 + i * 0.2) % 0.6)); ctx.beginPath(); ctx.arc(ax + Math.cos(a) * rr, ay + Math.sin(a) * rr, 3, 0, TAU); ctx.fill(); } }
        } else if (st.kind === "shield") {
          // Bulwark: a ward around the body that harms nothing — it shoves enemies back and bends their shots around him.
          // A rim only (briar, standing stones, flares where something leans on it) — never a disc. HERO_KIT[hero].shield.
          const ax = p.x, ay = p.y + OMR.CONFIG.BODY_Y, r = st.area * (1 + Math.sin(t * 3) * 0.012) + 3 * (w.press || 0), WP = this.weaponPal(G, w);
          ctx.save(); ctx.translate(ax, ay);
          if (!this.heroProj(ctx, "shield", G.heroId, r, t, { c1: WP.c1, c2: WP.c2, c3: "#ffffff", press: w.press || 0, contacts: w.contacts, evo: st.pulse ? 1 : 0, shot: w.lock && w.lock.life > 0 ? w.shotA : null })) {
            ctx.strokeStyle = this.hexA(WP.c1, 0.35); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, r * 0.88, 0, TAU); ctx.stroke();
            ctx.strokeStyle = this.hexA(WP.c1, 0.75); ctx.lineWidth = 2.5; ctx.beginPath(); for (let i = 0; i < 24; i++) { const a = (i / 24) * TAU + t * 0.3; ctx.moveTo(Math.cos(a) * (r - 4), Math.sin(a) * (r - 4)); ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r); } ctx.stroke();
          }
          ctx.restore();
        } else if (st.kind === "orbit") {
          // Orbs take the HERO's shape language (Render.HERO_KIT[hero].orbit): the Knight's are shields, the
          // Pyromancer's fireballs, the Stormcaller's arcs… Evolutions keep their own identity in the hero's material:
          // Bladesaw = toothed saw discs, Gravity Well = heavy dark orbs with a pull ring.
          const pos = G.orbPositions(w), WPO = this.weaponPal(G, w), oc = WPO.c1, P = { c1: WPO.c1, c2: WPO.c2, c3: "#ffffff" }, hero = G.heroId, n = pos.length;
          for (let i = 0; i < n; i++) {
            const o = pos[i], a = w.angle + (i / n) * TAU;
            // trail: a short fading arc behind the orb along the orbit (drawn in world space, before the orb's transform).
            // A hero may draw it in her own language instead: Render.HERO_KIT[hero].orbitTrail (the Stormcaller's orbs drag a crackling bolt, not a bar).
            const oy = p.y + OMR.CONFIG.BODY_Y, TR = (this.HERO_KIT[hero] || {}).orbitTrail; // the ring circles the body (Game.orbPositions uses the same centre)
            if (TR) TR(this, ctx, p.x, oy, st.orbitR, a, st.area, oc, t);
            else { const g0 = ctx.createLinearGradient(p.x + Math.cos(a - 0.5) * st.orbitR, oy + Math.sin(a - 0.5) * st.orbitR, p.x + Math.cos(a) * st.orbitR, oy + Math.sin(a) * st.orbitR);
              g0.addColorStop(0, this.hexA(oc, 0)); g0.addColorStop(1, this.hexA(oc, 0.55));
              ctx.save(); ctx.strokeStyle = g0; ctx.lineWidth = st.area * 1.2; ctx.lineCap = "round"; ctx.beginPath(); ctx.arc(p.x, oy, st.orbitR, a - 0.5, a - 0.02); ctx.stroke(); ctx.restore(); }
            ctx.save(); ctx.translate(o.x, o.y);
            if (w.id === "bladesaw") { ctx.shadowColor = oc; ctx.shadowBlur = 12; this.pkSaw(ctx, st.area, "#dfe6f5", oc, "#aab4c8", t); ctx.shadowBlur = 0; }
            else if (w.id === "gravitywell") { ctx.fillStyle = "#1a1030"; ctx.shadowColor = oc; ctx.shadowBlur = 18; ctx.beginPath(); ctx.arc(0, 0, st.area, 0, TAU); ctx.fill(); ctx.shadowBlur = 0; ctx.strokeStyle = oc; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.ellipse(0, 0, st.area * 1.5, st.area * 0.55, t * 2 + i, 0, TAU); ctx.stroke(); ctx.fillStyle = oc; ctx.beginPath(); ctx.arc(-st.area * 0.3, -st.area * 0.3, st.area * 0.3, 0, TAU); ctx.fill(); }
            else if (!this.heroProj(ctx, "orbit", hero, st.area, t, P, i, n)) { ctx.shadowColor = oc; ctx.shadowBlur = 14; ctx.fillStyle = oc; ctx.beginPath(); ctx.arc(0, 0, st.area, 0, TAU); ctx.fill(); ctx.shadowBlur = 0; }
            if (st.pull) { ctx.strokeStyle = this.hexA(oc, 0.5); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, st.area + 8 + Math.sin(t * 6 + i) * 4, 0, TAU); ctx.stroke(); }
            ctx.restore();
          }
        }
        if (st.kind === "summon") { // the Choir: cantors hover round the staff bowl, each flashing as it sings
          const pos = G.wispPositions(w), WP = this.weaponPal(G, w), n = pos.length;
          for (let i = 0; i < n; i++) { const q = pos[i], ws = w.wisps && w.wisps[i], fl = ws ? Math.max(0, Math.min(1, ws.flash / 0.22)) : 0; ctx.save(); ctx.translate(q.x, q.y); if (!this.heroProj(ctx, "summon", G.heroId, 11, t, { c1: WP.c1, c2: WP.c2, c3: "#ffffff" }, i, n, fl, w)) this.pkWisp(ctx, 8, WP.c1, WP.c2, t, i, fl); ctx.restore(); }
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
          ctx.save(); ctx.translate(pr.x, pr.y - 22); ctx.rotate(pr.angle); ctx.globalAlpha *= a;
          if (pr.hero && this.heroProj(ctx, "slash", pr.hero, A, t, { c1, c2, c3 })) { ctx.restore(); return true; } // the hero's own swing: Shield Bash, Flame Whip, Scythe Sweep… (HERO_KIT)
          ctx.restore();
          if (S === "blade" || S === "bow") { this.bladeTrail(ctx, pr.x, pr.y - 24, pr.angle, A * 0.75, 1.0, a, c1, c2, S === "blade" ? 13 : 9); return true; } // generic fallback (bladeTrail restores itself — this early return used to leak the transform)
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.rotate(pr.angle); ctx.globalAlpha = a;
          {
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
          if (pr.hero && this.heroProj(ctx, "bolt", pr.hero, A, t, { c1, c2, c3 }, ang)) { ctx.restore(); return true; } // the hero's own missile: Steel Dart, Stone, Wraith Bolt, Cog Shot… (HERO_KIT)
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
        case "g_arrows": {
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.rotate(ang);
          if (pr.hero && this.heroProj(ctx, "arrow", pr.hero, A, t, { c1, c2, c3 })) { ctx.restore(); return true; }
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
        case "g_knives": {
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.rotate(t * 16);
          if (pr.hero && this.heroProj(ctx, "knife", pr.hero, A, t, { c1, c2, c3 })) { ctx.restore(); return true; }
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
          if (pr.hero && this.heroProj(ctx, "bomb", pr.hero, 10, t, { c1, c2, c3 })) { ctx.restore(); return true; } // the hero's own lob: Rock, Grenade, Iron Bomb, Boulder, Skull Bomb… (HERO_KIT)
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
        case "choirWisp": { // acolyte's cantor bolt: a golden orb with its own little halo and a glittering trail
          const a = Math.min(1, pr.life / 0.3), sp = Math.hypot(pr.vx, pr.vy) || 1, ux = pr.vx / sp, uy = pr.vy / sp;
          ctx.save(); ctx.translate(pr.x, pr.y); ctx.globalAlpha *= a;
          ctx.strokeStyle = this.hexA(C2, 0.5); ctx.lineWidth = A * 1.4; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-ux * 16, -uy * 16); ctx.lineTo(0, 0); ctx.stroke();
          ctx.fillStyle = this.hexA(C1, 0.35); ctx.beginPath(); ctx.arc(0, 0, A * 1.5, 0, TAU); ctx.fill();
          ctx.fillStyle = C1; ctx.beginPath(); ctx.arc(0, 0, A * 1.1, 0, TAU); ctx.fill();
          ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, 0, A * 0.5, 0, TAU); ctx.fill();
          ctx.strokeStyle = "#fff3c4"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.ellipse(0, -A * 1.35, A * 0.8, A * 0.3, 0, 0, TAU); ctx.stroke();
          ctx.restore(); return true; }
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
        case "chainArc": { // Stormcaller: a ball of lightning (his blade-arc itself is a "chain" bolt particle in drawParticles)
          this.pkPlasma(ctx, pr.x, pr.y, A * 0.7, t, 5, C1, "#8c7dff", 5); return true; }
        case "arrow": { // scout: slim shaft, green fletching, steel head
          ctx.strokeStyle = "#c9a46c"; ctx.lineWidth = 2.5; ctx.lineCap = "round";
          ctx.beginPath(); ctx.moveTo(pr.x - ux * 22, pr.y - uy * 22); ctx.lineTo(pr.x, pr.y); ctx.stroke();
          ctx.strokeStyle = C1; ctx.lineWidth = 2.5;
          ctx.beginPath(); ctx.moveTo(pr.x - ux * 20, pr.y - uy * 20); ctx.lineTo(pr.x - ux * 15 + -uy * 4, pr.y - uy * 15 + ux * 4); ctx.moveTo(pr.x - ux * 20, pr.y - uy * 20); ctx.lineTo(pr.x - ux * 15 - -uy * 4, pr.y - uy * 15 - ux * 4); ctx.stroke();
          ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.moveTo(pr.x + ux * 7, pr.y + uy * 7); ctx.lineTo(pr.x - uy * 3.5, pr.y + ux * 3.5); ctx.lineTo(pr.x + uy * 3.5, pr.y - ux * 3.5); ctx.closePath(); ctx.fill(); return true; }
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
        else if (p.type === "slash") { ctx.globalAlpha = a; ctx.strokeStyle = p.color; ctx.lineWidth = 5 * a + 1; ctx.lineCap = "round"; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, p.a - 0.9, p.a + 0.9); ctx.stroke(); ctx.lineCap = "butt"; }
        else if (p.type === "bolt") {
          const ba = Math.max(0, Math.min(1, a));
          if (p.skin === "chain" && p.from) { // an arc leaping between enemies: the voidwalker's stasis arc, or (p.hero set) the Stormcaller's own blade-arc
            ctx.save(); ctx.translate(p.x, p.y); ctx.globalAlpha *= ba; const fx = p.from.x - p.x, fy = p.from.y - p.y;
            if (p.hero) { // Stormcaller: a real arc — a white-hot wandering channel in a blue/violet halo, branches that die out, flickering; a flash where it lands
              const t = this.t || 0, aa = ba > 0.35 ? 1 : ba / 0.35, k = Math.min(1, ba * 1.5), main = !!p.main, c = p.color;
              this.pkLightning(ctx, fx, fy, 0, 0, { w: main ? 2.8 : 2.0, seed: p.seed, t, alpha: aa * (main ? 1 : 0.85), c, c2: "#7f6cff", step: main ? 12 : 10, branches: main ? 3 : 2 });
              this.pkImpact(ctx, k, t, p.seed, c);
              if (main) { // the leader leaves the blade: a hot point and streamers at the sword tip
                const g1 = ctx.globalAlpha; ctx.fillStyle = "#ffffff"; ctx.globalAlpha = g1 * 0.95; ctx.beginPath(); ctx.arc(fx, fy, 2.2, 0, TAU); ctx.fill(); ctx.globalAlpha = g1;
                this.pkCorona(ctx, fx, fy, 9, t, p.seed * 1.3, { n: 3, w: 0.8, alpha: aa * 0.9, c, c2: c });
              }
            } else {
              this.pkZig(ctx, fx, fy, 0, 0, p.color, 2.5, 1, p.seed); this.pkZig(ctx, fx, fy, 0, 0, "#ffffff", 1, 1, p.seed);
              ctx.strokeStyle = this.hexA(p.color, 0.7); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, 5 + 6 * (1 - ba), 0, TAU); ctx.stroke();
            }
            ctx.restore(); continue;
          }
          if (p.hero) { // every strike is the hero's own (HERO_KIT.strike): its form, colours and ground mark
            // the bolt starts at the top edge of the screen (the camera centres on the hero), never out of thin air
            const topY = G.player && this.h ? G.player.y - this.h / 2 / (this.scale || 1) : p.y - 420, h = Math.max(140, Math.min(520, p.y - topY + 14 - (p.cloud ? 34 : 0))); // a thunderhead hangs its cloud 34 px below the top edge so it is on screen
            ctx.save(); ctx.translate(p.x, p.y); const done = this.heroProj(ctx, "strike", p.hero, p.area || 60, this.t, { c1: p.color, c2: p.trail || p.color, c3: "#ffffff", h, cloud: !!p.cloud }, p.seed, ba); ctx.restore(); if (done) continue;
          }
          const ph = this.strikePhase(ba); ctx.save(); ctx.translate(p.x, p.y); this.pkSkyBolt(ctx, 420, 3, p.color, "#ffffff", p.seed, ph, this.t, {}); if (ph.lit) this.pkGroundBurst(ctx, p.area || 60, p.color, ph.after, p.seed); ctx.restore(); // no kit drawer: the plain bolt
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

    // ------------------------------------------------------------ per-hero projectile kit (orbit orbs · daggers · arrows)
    // Every hero's picked-up Orbit / Knives / Bow is drawn as an object THAT hero would use, in their material:
    // the Knight's orbiting things are shields, their daggers are steel with a crossguard, their arrows are bolts;
    // the Pyromancer's are fireballs, flaming knives and fire arrows; the Stormcaller's are crackling sparks and arcs
    // arrows… Drawn at the origin; the caller has already translated (and for arrows/knives rotated).
    // Each drawer: (ctx, A, t, P, i, n) where A = radius, t = time, P = { c1, c2, c3 } palette, i/n = orb index/count.
    // primitives (ctx bound by caller via closure-less helpers below)
    pkShaft(ctx, x0, x1, w, col) { ctx.strokeStyle = col; ctx.lineWidth = w; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(x0, 0); ctx.lineTo(x1, 0); ctx.stroke(); },
    pkHead(ctx, x, len, w, col, edge) { // triangular head pointing +x
      ctx.fillStyle = col; ctx.beginPath(); ctx.moveTo(x + len, 0); ctx.lineTo(x, w); ctx.lineTo(x, -w); ctx.closePath(); ctx.fill();
      if (edge) { ctx.strokeStyle = edge; ctx.lineWidth = 1; ctx.stroke(); }
    },
    pkFletch(ctx, x, len, w, col, spread) { // two fletching vanes at the tail (pointing -x)
      spread = spread || 1; ctx.strokeStyle = col; ctx.lineWidth = w; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x - len, -len * 0.55 * spread); ctx.moveTo(x, 0); ctx.lineTo(x - len, len * 0.55 * spread); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(x + len * 0.6, 0); ctx.lineTo(x - len * 0.4, -len * 0.55 * spread); ctx.moveTo(x + len * 0.6, 0); ctx.lineTo(x - len * 0.4, len * 0.55 * spread); ctx.stroke();
    },
    pkCore(ctx, A, c1, c2, c3, glow) { // glowing ball with a hot centre: the base of most orbs
      if (glow) { ctx.shadowColor = c2 || c1; ctx.shadowBlur = glow; }
      ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, A, 0, TAU); ctx.fill(); ctx.shadowBlur = 0;
      ctx.fillStyle = c3 || "#ffffff"; ctx.beginPath(); ctx.arc(-A * 0.25, -A * 0.25, A * 0.35, 0, TAU); ctx.fill();
    },
    pkFlames(ctx, A, c2, c3, t, seed) { // 3 licking flames around/behind a core
      ctx.fillStyle = c2;
      for (let k = 0; k < 3; k++) { const q = seed + k * 2.1 + t * 6, fl = A * (1.1 + 0.35 * Math.sin(t * 18 + k * 2.3)); const x = Math.cos(q) * A * 0.55, y = Math.sin(q) * A * 0.55;
        ctx.beginPath(); ctx.moveTo(x - A * 0.35, y + A * 0.2); ctx.quadraticCurveTo(x - A * 0.1, y - fl * 0.6, x, y - fl); ctx.quadraticCurveTo(x + A * 0.1, y - fl * 0.6, x + A * 0.35, y + A * 0.2); ctx.closePath(); ctx.fill(); }
      ctx.fillStyle = c3 || "#fff3c4";
      for (let k = 0; k < 2; k++) { const q = seed + k * 3.1 + t * 6, fl = A * (0.6 + 0.25 * Math.sin(t * 22 + k)); const x = Math.cos(q) * A * 0.3, y = Math.sin(q) * A * 0.3;
        ctx.beginPath(); ctx.moveTo(x - A * 0.2, y + A * 0.15); ctx.quadraticCurveTo(x, y - fl * 0.5, x, y - fl); ctx.quadraticCurveTo(x, y - fl * 0.5, x + A * 0.2, y + A * 0.15); ctx.closePath(); ctx.fill(); }
    },
    pkRing(ctx, A, c, tilt, w) { ctx.strokeStyle = c; ctx.lineWidth = w || 1.8; ctx.beginPath(); ctx.ellipse(0, 0, A, A * (tilt || 0.4), 0, 0, TAU); ctx.stroke(); },
    pkGear(ctx, A, c, hole, teeth) { ctx.fillStyle = c; ctx.beginPath(); const n = (teeth || 8) * 2; for (let i = 0; i < n; i++) { const q = (i / n) * TAU, r = i % 2 ? A * 0.72 : A; ctx.lineTo(Math.cos(q) * r, Math.sin(q) * r); } ctx.closePath(); ctx.fill(); if (hole) { ctx.fillStyle = hole; ctx.beginPath(); ctx.arc(0, 0, A * 0.32, 0, TAU); ctx.fill(); } },
    pkStar(ctx, A, c, points, inner) { ctx.fillStyle = c; ctx.beginPath(); const n = (points || 5) * 2; for (let i = 0; i < n; i++) { const q = (i / n) * TAU - Math.PI / 2, r = i % 2 ? A * (inner || 0.45) : A; ctx.lineTo(Math.cos(q) * r, Math.sin(q) * r); } ctx.closePath(); ctx.fill(); },
    pkRays(ctx, A, c, n, len, t, w) { ctx.strokeStyle = c; ctx.lineWidth = w || 2; ctx.lineCap = "round"; for (let i = 0; i < n; i++) { const q = t + (i / n) * TAU, r0 = A * 0.75, r1 = A * (len || 1.7) + Math.sin(t * 9 + i) * A * 0.15; ctx.beginPath(); ctx.moveTo(Math.cos(q) * r0, Math.sin(q) * r0); ctx.lineTo(Math.cos(q) * r1, Math.sin(q) * r1); ctx.stroke(); } },
    pkCard(ctx, w, h, face, edge, pip) { ctx.fillStyle = face; ctx.strokeStyle = edge; ctx.lineWidth = 1.2; this.rrect(ctx, -w / 2, -h / 2, w, h, 1.6); ctx.fill(); ctx.stroke(); if (pip) { ctx.fillStyle = pip; ctx.beginPath(); ctx.arc(0, 0, Math.min(w, h) * 0.22, 0, TAU); ctx.fill(); } },
    pkChip(ctx, A, c1, c2) { // poker chip: disc with dashed edge
      ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, A, 0, TAU); ctx.fill(); ctx.strokeStyle = c2; ctx.lineWidth = Math.max(1.5, A * 0.28); ctx.setLineDash([A * 0.5, A * 0.45]); ctx.beginPath(); ctx.arc(0, 0, A * 0.78, 0, TAU); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = c2; ctx.beginPath(); ctx.arc(0, 0, A * 0.38, 0, TAU); ctx.fill(); ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, A * 0.22, 0, TAU); ctx.fill();
    },
    pkSkull(ctx, A, bone, dark) { // tiny skull
      ctx.fillStyle = bone; ctx.beginPath(); ctx.arc(0, -A * 0.15, A, 0, TAU); ctx.fill(); this.rrect(ctx, -A * 0.5, A * 0.35, A, A * 0.55, A * 0.15); ctx.fill();
      ctx.fillStyle = dark; ctx.beginPath(); ctx.arc(-A * 0.38, -A * 0.2, A * 0.3, 0, TAU); ctx.arc(A * 0.38, -A * 0.2, A * 0.3, 0, TAU); ctx.fill();
      ctx.fillRect(-A * 0.4, A * 0.45, A * 0.8, A * 0.18); ctx.fillStyle = bone; for (let i = -1; i <= 1; i++) ctx.fillRect(i * A * 0.26 - A * 0.05, A * 0.45, A * 0.1, A * 0.18);
    },
    pkShield(ctx, A, c1, c2, c3) { // kite shield: steel face, coloured field, boss
      ctx.fillStyle = c1; ctx.strokeStyle = c3; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(0, -A); ctx.quadraticCurveTo(A * 0.95, -A * 0.7, A * 0.8, A * 0.1); ctx.quadraticCurveTo(A * 0.6, A * 0.85, 0, A * 1.1); ctx.quadraticCurveTo(-A * 0.6, A * 0.85, -A * 0.8, A * 0.1); ctx.quadraticCurveTo(-A * 0.95, -A * 0.7, 0, -A); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.fillStyle = c2; ctx.beginPath(); ctx.moveTo(0, -A * 0.75); ctx.quadraticCurveTo(A * 0.65, -A * 0.5, A * 0.55, A * 0.1); ctx.quadraticCurveTo(A * 0.4, A * 0.6, 0, A * 0.85); ctx.quadraticCurveTo(-A * 0.4, A * 0.6, -A * 0.55, A * 0.1); ctx.quadraticCurveTo(-A * 0.65, -A * 0.5, 0, -A * 0.75); ctx.closePath(); ctx.fill();
      ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, A * 0.22, 0, TAU); ctx.fill();
    },
    pkGoo(ctx, A, c1, c2, t, seed) { // wobbling goo blob with a highlight and a drip
      const w = 1 + Math.sin(t * 9 + seed) * 0.12; ctx.fillStyle = c1; ctx.beginPath(); ctx.ellipse(0, 0, A * w, A / w, 0, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.arc(A * 0.55, A * 0.75 + Math.sin(t * 7 + seed) * A * 0.15, A * 0.32, 0, TAU); ctx.fill();
      ctx.fillStyle = c2; ctx.beginPath(); ctx.arc(-A * 0.3, -A * 0.3, A * 0.3, 0, TAU); ctx.fill();
    },
    pkRune(ctx, A, c, glow, t, seed) { // rune stone: faceted rock with a glowing glyph
      ctx.fillStyle = "#6b7a5a"; ctx.strokeStyle = "#3b4630"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(-A * 0.8, A * 0.6); ctx.lineTo(-A * 0.9, -A * 0.2); ctx.lineTo(-A * 0.3, -A * 0.95); ctx.lineTo(A * 0.7, -A * 0.7); ctx.lineTo(A * 0.95, A * 0.25); ctx.lineTo(A * 0.4, A * 0.95); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = glow; ctx.lineWidth = 1.6; ctx.shadowColor = glow; ctx.shadowBlur = 6 + 3 * Math.sin(t * 5 + seed); ctx.beginPath(); ctx.moveTo(0, -A * 0.55); ctx.lineTo(0, A * 0.55); ctx.moveTo(-A * 0.35, -A * 0.1); ctx.lineTo(A * 0.35, A * 0.3); ctx.stroke(); ctx.shadowBlur = 0; void c;
    },
    pkSaw(ctx, A, c1, c2, c3, t) { // circular saw blade: 12 hooked teeth, a bevelled face, hub bolts, spin highlight
      const rot = t * 12, n = 12;
      ctx.fillStyle = c1; ctx.beginPath();
      for (let i = 0; i < n; i++) { const q = rot + (i / n) * TAU; // each tooth: root → ramp up → tip → notch back to the root
        ctx.lineTo(Math.cos(q) * A * 0.82, Math.sin(q) * A * 0.82); ctx.lineTo(Math.cos(q + 0.3) * A * 1.12, Math.sin(q + 0.3) * A * 1.12); ctx.lineTo(Math.cos(q + 0.36) * A * 0.86, Math.sin(q + 0.36) * A * 0.86); }
      ctx.closePath(); ctx.fill();
      ctx.fillStyle = c3 || c2; ctx.beginPath(); ctx.arc(0, 0, A * 0.7, 0, TAU); ctx.fill();
      ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, A * 0.62, 0, TAU); ctx.fill();
      ctx.fillStyle = c3 || c2; for (let i = 0; i < 3; i++) { const q = rot + (i / 3) * TAU; ctx.beginPath(); ctx.arc(Math.cos(q) * A * 0.36, Math.sin(q) * A * 0.36, A * 0.09, 0, TAU); ctx.fill(); }
      ctx.fillStyle = c2; ctx.beginPath(); ctx.arc(0, 0, A * 0.14, 0, TAU); ctx.fill();
      ctx.strokeStyle = "rgba(255,255,255,0.6)"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, A * 0.78, rot, rot + 1.1); ctx.stroke();
    },
    pkCrescent(ctx, Rr, sweep, c1, c2, rimW, glow) { // tapered crescent slash: transparent at the hub, solid at the rim. x+ = swing direction
      const g = ctx.createRadialGradient(0, 0, Rr * 0.42, 0, 0, Rr); g.addColorStop(0, this.hexA(c2 || c1, 0)); g.addColorStop(0.55, this.hexA(c2 || c1, 0.42)); g.addColorStop(0.85, c1); g.addColorStop(1, c1);
      ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, Rr, -sweep, 0); ctx.closePath(); ctx.fill();
      if (glow) { ctx.save(); ctx.shadowColor = c2 || c1; ctx.shadowBlur = glow; ctx.strokeStyle = c2 || c1; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.arc(0, 0, Rr - 2, -sweep * 0.92, -0.06); ctx.stroke(); ctx.restore(); }
      ctx.strokeStyle = "rgba(255,255,255,0.9)"; ctx.lineWidth = rimW || 1.4; ctx.beginPath(); ctx.arc(0, 0, Rr - 0.8, -sweep * 0.9, -0.08); ctx.stroke();
    },
    pkBolt(ctx, h, color, seed, jag, w, core) { // jagged bolt from the sky: (28,-h) → (0,0), glow + hot core
      const pts = []; for (let i = 0; i <= 7; i++) { const f = i / 7; pts.push([i === 0 ? 28 : i === 7 ? 0 : 28 * (1 - f) + (Math.sin(seed + i * 12.9898) * 0.5) * 46 * (1 - f) * jag, -h + h * f]); }
      ctx.save(); ctx.lineJoin = "round"; ctx.lineCap = "round"; ctx.strokeStyle = color; ctx.lineWidth = w; ctx.shadowColor = color; ctx.shadowBlur = 12; ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]); ctx.stroke(); ctx.shadowBlur = 0;
      if (core !== false) { ctx.strokeStyle = core || "#ffffff"; ctx.lineWidth = Math.max(1, w * 0.4); ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]); ctx.stroke(); }
      ctx.restore();
    },
    pkImpact(ctx, A, c, a) { // ground burst where a strike lands: expanding ring + hot centre, fading with a (1 → 0)
      ctx.save(); ctx.globalAlpha *= Math.min(1, a * 1.4); ctx.strokeStyle = c; ctx.lineWidth = 3 * a + 1; ctx.beginPath(); ctx.arc(0, 0, A * 0.3 + A * 0.45 * (1 - a), 0, TAU); ctx.stroke();
      ctx.fillStyle = "rgba(255,255,255,0.85)"; ctx.beginPath(); ctx.arc(0, 0, 3 + 9 * a, 0, TAU); ctx.fill(); ctx.restore();
    },
    pkRock(ctx, A, c1, c2, c3, seed, rot) { // faceted boulder: lit body, dark facet, highlight chips
      ctx.save(); ctx.rotate(rot || 0); ctx.fillStyle = c1; ctx.strokeStyle = c2; ctx.lineWidth = 1.2; ctx.beginPath();
      for (let i = 0; i < 7; i++) { const q = (i / 7) * TAU, r = A * (0.82 + 0.3 * ((Math.sin(seed * 7.1 + i * 3.3) + 1) / 2)); i ? ctx.lineTo(Math.cos(q) * r, Math.sin(q) * r) : ctx.moveTo(Math.cos(q) * r, Math.sin(q) * r); }
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.save(); ctx.globalAlpha *= 0.55; ctx.fillStyle = c2; ctx.beginPath(); ctx.moveTo(-A * 0.1, -A * 0.1); ctx.lineTo(A * 0.8, A * 0.2); ctx.lineTo(A * 0.3, A * 0.85); ctx.closePath(); ctx.fill(); ctx.restore();
      ctx.strokeStyle = c3; ctx.lineWidth = 1.3; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-A * 0.55, -A * 0.35); ctx.lineTo(-A * 0.1, -A * 0.6); ctx.moveTo(-A * 0.45, A * 0.15); ctx.lineTo(-A * 0.15, A * 0.45); ctx.stroke(); ctx.restore();
    },
    pkFlask(ctx, A, liquid, glass, cork, glow) { // round-bottom flask of glowing liquid, cork, glass highlight, bubble. A = body radius
      const body = () => { ctx.beginPath(); ctx.moveTo(-A * 0.42, -A * 1.5); ctx.lineTo(A * 0.42, -A * 1.5); ctx.lineTo(A * 0.42, -A * 0.7); ctx.quadraticCurveTo(A * 1.25, -A * 0.2, A * 1.05, A * 0.5); ctx.quadraticCurveTo(A * 0.85, A * 1.15, 0, A * 1.15); ctx.quadraticCurveTo(-A * 0.85, A * 1.15, -A * 1.05, A * 0.5); ctx.quadraticCurveTo(-A * 1.25, -A * 0.2, -A * 0.42, -A * 0.7); ctx.closePath(); };
      if (glow) { ctx.save(); ctx.shadowColor = liquid; ctx.shadowBlur = glow; }
      ctx.fillStyle = glass; body(); ctx.fill();
      if (glow) { ctx.restore(); ctx.save(); ctx.shadowColor = liquid; ctx.shadowBlur = glow; }
      ctx.fillStyle = liquid; ctx.beginPath(); ctx.moveTo(-A * 1.05, A * 0.1); ctx.quadraticCurveTo(-A * 0.95, A * 1.15, 0, A * 1.15); ctx.quadraticCurveTo(A * 0.95, A * 1.15, A * 1.05, A * 0.1); ctx.quadraticCurveTo(A * 0.5, -A * 0.05, -A * 1.05, A * 0.1); ctx.closePath(); ctx.fill();
      if (glow) ctx.restore();
      ctx.fillStyle = cork; ctx.fillRect(-A * 0.36, -A * 1.9, A * 0.72, A * 0.45);
      ctx.strokeStyle = "rgba(255,255,255,0.55)"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(-A * 0.72, -A * 0.2); ctx.quadraticCurveTo(-A * 0.82, A * 0.3, -A * 0.45, A * 0.7); ctx.stroke();
      ctx.fillStyle = "rgba(255,255,255,0.75)"; ctx.beginPath(); ctx.arc(A * 0.35, A * 0.35 + Math.sin(this.t * 6) * A * 0.1, A * 0.14, 0, TAU); ctx.fill();
    },
    pkDice(ctx, A, face, edge, pip, rot) { ctx.save(); ctx.rotate(rot || 0); ctx.fillStyle = face; ctx.strokeStyle = edge; ctx.lineWidth = 1.4; this.rrect(ctx, -A, -A, A * 2, A * 2, A * 0.3); ctx.fill(); ctx.stroke(); ctx.fillStyle = pip; for (const s of [[-0.42, -0.42], [0.42, 0.42], [0, 0], [0.42, -0.42], [-0.42, 0.42]]) { ctx.beginPath(); ctx.arc(s[0] * A, s[1] * A, A * 0.16, 0, TAU); ctx.fill(); } ctx.restore(); },
    pkGrenade(ctx, A, body, dark, steel, spark, t) { // frag grenade: body, cross-hatch, cap, lever, pin ring, sparking fuse
      ctx.fillStyle = body; ctx.beginPath(); ctx.arc(0, A * 0.15, A, 0, TAU); ctx.fill(); ctx.strokeStyle = dark; ctx.lineWidth = 1.4; ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-A * 0.9, -A * 0.1); ctx.lineTo(A * 0.9, -A * 0.1); ctx.moveTo(-A * 0.75, A * 0.45); ctx.lineTo(A * 0.75, A * 0.45); ctx.moveTo(-A * 0.35, -A * 0.75); ctx.lineTo(-A * 0.35, A * 1.05); ctx.moveTo(A * 0.35, -A * 0.75); ctx.lineTo(A * 0.35, A * 1.05); ctx.stroke();
      ctx.fillStyle = steel; ctx.fillRect(-A * 0.42, -A * 1.1, A * 0.84, A * 0.4);
      ctx.strokeStyle = steel; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(A * 0.4, -A * 1.0); ctx.quadraticCurveTo(A * 1.0, -A * 1.1, A * 0.95, -A * 0.45); ctx.stroke(); ctx.beginPath(); ctx.arc(-A * 0.6, -A * 1.15, A * 0.26, 0, TAU); ctx.stroke();
      ctx.fillStyle = spark; ctx.beginPath(); ctx.arc(0, -A * 1.35, A * 0.2 + Math.sin(t * 30) * A * 0.08, 0, TAU); ctx.fill();
      ctx.fillStyle = "rgba(255,255,255,0.3)"; ctx.beginPath(); ctx.arc(-A * 0.35, -A * 0.25, A * 0.3, 0, TAU); ctx.fill();
    },
    pkIronBomb(ctx, A, body, band, steel, spark, t) { // riveted iron bomb: dark sphere, coloured band, cap, fuse, spark
      ctx.fillStyle = body; ctx.beginPath(); ctx.arc(0, A * 0.1, A, 0, TAU); ctx.fill();
      ctx.strokeStyle = band; ctx.lineWidth = 2.4; ctx.beginPath(); ctx.moveTo(-A * 0.98, A * 0.1); ctx.lineTo(A * 0.98, A * 0.1); ctx.stroke();
      ctx.fillStyle = steel; for (const s of [[-0.55, -0.4], [0.55, -0.4], [-0.55, 0.6], [0.55, 0.6]]) { ctx.beginPath(); ctx.arc(s[0] * A, A * 0.1 + s[1] * A, A * 0.11, 0, TAU); ctx.fill(); }
      ctx.fillRect(-A * 0.36, -A * 1.15, A * 0.72, A * 0.4);
      ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(A * 0.2, -A * 1.15); ctx.quadraticCurveTo(A * 0.5, -A * 1.55, A * 0.85, -A * 1.45); ctx.stroke();
      ctx.fillStyle = spark; ctx.beginPath(); ctx.arc(A * 0.9, -A * 1.5, A * 0.22 + Math.sin(t * 28) * A * 0.08, 0, TAU); ctx.fill();
      ctx.fillStyle = "rgba(255,255,255,0.16)"; ctx.beginPath(); ctx.arc(-A * 0.35, -A * 0.25, A * 0.32, 0, TAU); ctx.fill();
    },
    pkAuraBase(ctx, r, c, dark) { // shared base of the picked-up auras: a soft falloff + a crisp rim (never a flat disc)
      if (dark) { ctx.fillStyle = dark; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill(); }
      const g = ctx.createRadialGradient(0, 0, r * 0.25, 0, 0, r); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(0.72, this.hexA(c, 0.10)); g.addColorStop(1, this.hexA(c, 0.30));
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
      ctx.strokeStyle = this.hexA(c, 0.8); ctx.lineWidth = 2.2; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.stroke();
    },
    pkSpark(ctx, x, y, len, ang, c, w) { ctx.strokeStyle = c; ctx.lineWidth = w || 1.5; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(ang) * len, y + Math.sin(ang) * len); ctx.stroke(); },
    // ---- realistic lightning (the Stormcaller) ------------------------------------------------------------------------
    lh(n) { const q = Math.sin(n * 12.9898 + 78.233) * 43758.5453; return q - Math.floor(q); }, // 1-D hash → [0, 1)
    // A leader channel from a to b: many short segments whose direction changes a little at every step (a mean-reverting
    // random walk about the straight line) and one hard kink. Branches leave at acute angles (20–50°), biased forward,
    // thinner and fading out; long ones carry one sub-branch. Pure function of (seed, o) — callers re-roll the seed at
    // ~24 Hz for the flicker. o: { step, jag, branches }
    lchannel(x0, y0, x1, y1, seed, o) {
      o = o || {}; const dx = x1 - x0, dy = y1 - y0, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L, lh = this.lh.bind(this);
      const step = o.step || 12, n = Math.max(3, Math.min(28, Math.round(L / step))), k = o.jag || 1, amp = Math.min(16, L * 0.12) * k;
      const ki = 1 + Math.floor(lh(seed * 3.3) * (n - 1)), kv = (lh(seed * 5.7) - 0.5) * amp * 2.4, pts = []; let off = 0;
      for (let i = 0; i <= n; i++) { const f = i / n; off = off * 0.35 + (lh(seed * 1.3 + i * 7.1) - 0.5) * amp * 2.1; if (i === ki) off += kv; if (i === 0 || i === n) off = 0; pts.push([x0 + dx * f + nx * off, y0 + dy * f + ny * off]); }
      const branches = [], nb = o.branches != null ? o.branches : L > 90 ? 3 : L > 45 ? 2 : L > 22 ? 1 : 0;
      for (let b = 0; b < nb; b++) {
        const i = 1 + Math.floor(lh(seed * 2.1 + b * 9.3) * (n - 1)), bx = pts[i][0], by = pts[i][1], qa = Math.atan2(by - pts[i - 1][1], bx - pts[i - 1][0]);
        const dir = qa + (lh(seed * 4.9 + b * 3.7) < 0.5 ? -1 : 1) * (0.35 + lh(seed * 6.3 + b * 5.9) * 0.55), bl = L * (0.16 + lh(seed * 8.1 + b * 2.3) * 0.26) * (1 - (i / n) * 0.45);
        branches.push(this.lchannel(bx, by, bx + Math.cos(dir) * bl, by + Math.sin(dir) * bl, seed * 1.7 + 11 + b * 3.1, { step: step * 0.8, jag: k * 1.15, branches: bl > 42 ? 1 : 0 }));
      }
      return { pts, branches };
    },
    // Draws a channel: violet halo → blue glow → white core → hot centre; branches in two layers, fading toward their tips.
    // upto = draw only the first so many points (a descending leader); branchA = branch alpha (0 while it descends).
    lstroke(ctx, ch, w, c, c2, a, upto, branchA) {
      if (a <= 0.01) return; const g0 = ctx.globalAlpha, P = ch.pts, u = Math.min(P.length, upto || P.length), path = (pts, m) => { ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < m; i++) ctx.lineTo(pts[i][0], pts[i][1]); };
      ctx.lineJoin = "round"; ctx.lineCap = "round";
      path(P, u); ctx.strokeStyle = c2; ctx.globalAlpha = g0 * a * 0.28; ctx.lineWidth = w * 7.5; ctx.stroke();
      ctx.strokeStyle = c; ctx.globalAlpha = g0 * a * 0.55; ctx.lineWidth = w * 3; ctx.stroke();
      ctx.strokeStyle = "#ffffff"; ctx.globalAlpha = g0 * a; ctx.lineWidth = w; ctx.stroke();
      if (w >= 1.8) { ctx.globalAlpha = g0 * a; ctx.lineWidth = w * 0.4; ctx.stroke(); }
      if (branchA > 0.02) for (const b of ch.branches) {
        const m = Math.max(2, Math.ceil(b.pts.length * 0.55));
        path(b.pts, b.pts.length); ctx.strokeStyle = c; ctx.globalAlpha = g0 * branchA * 0.4; ctx.lineWidth = w * 1.6; ctx.stroke();
        ctx.strokeStyle = "#ffffff"; path(b.pts, m); ctx.globalAlpha = g0 * branchA * 0.85; ctx.lineWidth = Math.max(0.7, w * 0.45); ctx.stroke();
        path(b.pts, b.pts.length); ctx.globalAlpha = g0 * branchA * 0.4; ctx.stroke();
        for (const sb of b.branches) { path(sb.pts, sb.pts.length); ctx.strokeStyle = c; ctx.globalAlpha = g0 * branchA * 0.4; ctx.lineWidth = w * 1.1; ctx.stroke(); path(sb.pts, Math.max(2, Math.ceil(sb.pts.length * 0.6))); ctx.strokeStyle = "#ffffff"; ctx.globalAlpha = g0 * branchA * 0.6; ctx.lineWidth = Math.max(0.5, w * 0.3); ctx.stroke(); }
      }
      ctx.globalAlpha = g0;
    },
    // One realistic, flickering arc from a to b. o: { w, seed, t, alpha, c, c2, step, jag, branches }
    pkLightning(ctx, x0, y0, x1, y1, o) {
      o = o || {}; const t = o.t || 0, fl = Math.floor(t * 24), ch = this.lchannel(x0, y0, x1, y1, o.seed + fl * 7.77, o), jit = 0.72 + 0.28 * this.lh(o.seed * 1.9 + fl * 3.3);
      this.lstroke(ctx, ch, o.w || 2, o.c || "#9cc2ff", o.c2 || "#8c7dff", (o.alpha != null ? o.alpha : 1) * jit, 0, 1); return ch;
    },
    // Streamers crawling out of a charged point (a blade tip, a struck enemy, a plasma ball): n short arcs, re-rolled per flicker.
    pkCorona(ctx, x, y, r, t, seed, o) {
      o = o || {}; const n = o.n || 4, fl = Math.floor(t * 24), g0 = ctx.globalAlpha;
      for (let i = 0; i < n; i++) { const q = (i / n) * TAU + this.lh(seed + i * 3.1 + fl * 1.7) * 1.2, r0 = r * 0.45, r1 = r * (0.7 + 0.6 * this.lh(seed * 2.2 + i * 5.3 + fl));
        this.pkLightning(ctx, x + Math.cos(q) * r0, y + Math.sin(q) * r0, x + Math.cos(q) * r1, y + Math.sin(q) * r1, { w: o.w || 0.9, seed: seed + i * 13.7, t, alpha: o.alpha != null ? o.alpha : 0.85, c: o.c, c2: o.c2 || o.c, branches: 0, step: 6, jag: 1.3 }); }
      ctx.globalAlpha = g0;
    },
    // Ball lightning: a white-hot core in a blue halo in a violet haze, streamers crawling over its surface.
    pkPlasma(ctx, x, y, r, t, seed, c, c2, n) {
      const g0 = ctx.globalAlpha, fl = Math.floor(t * 24), lh = this.lh.bind(this), br = 1 + 0.12 * Math.sin(t * 31 + seed) + 0.08 * lh(seed + fl);
      ctx.fillStyle = c2; ctx.globalAlpha = g0 * 0.06; ctx.beginPath(); ctx.arc(x, y, r * 2.4 * br, 0, TAU); ctx.fill(); // violet haze
      ctx.globalAlpha = g0 * 0.11; ctx.beginPath(); ctx.arc(x, y, r * 1.8 * br, 0, TAU); ctx.fill();
      ctx.fillStyle = c; ctx.globalAlpha = g0 * 0.2; ctx.beginPath(); ctx.arc(x, y, r * 1.3 * br, 0, TAU); ctx.fill(); // blue halo
      ctx.globalAlpha = g0 * 0.5; ctx.beginPath(); ctx.arc(x, y, r * 0.8 * br, 0, TAU); ctx.fill(); // the glowing body
      // the crackling core: a twelve-spike star whose spikes change length every flicker — never a plain disc
      ctx.fillStyle = "#ffffff"; ctx.globalAlpha = g0 * 0.96; ctx.beginPath();
      for (let i = 0; i < 24; i++) { const q = (i / 24) * TAU + fl * 0.07 + seed + (lh(seed * 1.7 + i * 3.1 + fl) - 0.5) * 0.3, rr = i % 2 ? r * 0.34 : r * (0.8 + 1.0 * lh(seed + i * 2.3 + fl * 1.7)); ctx.lineTo(x + Math.cos(q) * rr, y + Math.sin(q) * rr); }
      ctx.closePath(); ctx.fill(); ctx.strokeStyle = c; ctx.lineWidth = 1; ctx.globalAlpha = g0 * 0.85; ctx.stroke();
      this.pkCorona(ctx, x, y, r * 1.9, t, seed, { n: n || 5, w: 0.8, alpha: 0.8, c, c2: c }); ctx.globalAlpha = g0;
    },
    // Where an arc lands (ctx at the strike point): a hot flash, a tight ring, radial streamers. k = 1 → 0 fades out.
    pkImpact(ctx, k, t, seed, c) {
      if (k <= 0.01) return; const g0 = ctx.globalAlpha;
      ctx.fillStyle = "#ffffff"; ctx.globalAlpha = g0 * Math.min(1, k * 1.4); ctx.beginPath(); ctx.arc(0, 0, 1.5 + 3 * k, 0, TAU); ctx.fill();
      ctx.strokeStyle = c; ctx.globalAlpha = g0 * 0.8 * k; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, 5 + 12 * (1 - k), 0, TAU); ctx.stroke(); ctx.globalAlpha = g0;
      this.pkCorona(ctx, 0, 0, 10 + 8 * (1 - k), t, seed, { n: 4, w: 0.9, alpha: k * 0.9, c, c2: c });
    },
    // A steel blade with a corona discharge crawling off its edge and tip (Spark Knives / Arc Darts).
    pkChargedBlade(ctx, A, t, P, seed) { // a real throwing knife: a wrapped dark handle, a gunmetal blade with one bright edge — and the charge crawling off the point
      ctx.lineCap = "round"; ctx.strokeStyle = "#2b3040"; ctx.lineWidth = A * 0.8; ctx.beginPath(); ctx.moveTo(-A * 1.55, 0); ctx.lineTo(-A * 0.4, 0); ctx.stroke(); // handle
      ctx.strokeStyle = "#5c6478"; ctx.lineWidth = A * 0.8; for (const x of [-1.3, -0.95, -0.6]) { ctx.beginPath(); ctx.moveTo(x * A, 0); ctx.lineTo((x - 0.1) * A, 0); ctx.stroke(); } // wraps
      ctx.fillStyle = "#8a94a8"; ctx.beginPath(); ctx.arc(-A * 1.6, 0, A * 0.3, 0, TAU); ctx.fill(); // pommel
      ctx.fillStyle = "#aab4c8"; ctx.strokeStyle = "#3e4a66"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(-A * 0.4, -A * 0.42); ctx.lineTo(A * 1.6, -A * 0.42); ctx.lineTo(A * 2.5, 0); ctx.lineTo(A * 1.6, A * 0.42); ctx.lineTo(-A * 0.4, A * 0.42); ctx.closePath(); ctx.fill(); ctx.stroke(); // blade
      ctx.strokeStyle = "#eef3ff"; ctx.lineWidth = 0.9; ctx.beginPath(); ctx.moveTo(-A * 0.3, -A * 0.3); ctx.lineTo(A * 1.6, -A * 0.3); ctx.lineTo(A * 2.3, -A * 0.05); ctx.stroke(); // the sharp edge
      ctx.strokeStyle = "rgba(40,50,80,0.35)"; ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(-A * 0.3, A * 0.12); ctx.lineTo(A * 1.5, A * 0.12); ctx.stroke(); // the bevel
      this.pkCorona(ctx, A * 2.2, 0, A * 1.5, t, seed, { n: 3, w: 0.8, alpha: 0.9, c: P.c1, c2: P.c1 });
    },
    pkZig(ctx, x0, y0, x1, y1, c, w, jag, seed) { // zigzag spark between two points
      ctx.strokeStyle = c; ctx.lineWidth = w; ctx.lineJoin = "round"; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(x0, y0);
      const dx = x1 - x0, dy = y1 - y0, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L, n = 4;
      for (let i = 1; i <= n; i++) { const f = i / n, off = i < n ? (Math.sin(seed + i * 7.7) * 0.5) * jag : 0; ctx.lineTo(x0 + dx * f + nx * off, y0 + dy * f + ny * off); }
      ctx.stroke();
    },
    pkThorn(ctx, A, c1, c2) { // thorn spike pointing +y (outward when placed on a ring): brown base, green tip
      ctx.fillStyle = c1; ctx.beginPath(); ctx.moveTo(-A * 0.35, 0); ctx.lineTo(0, A); ctx.lineTo(A * 0.35, 0); ctx.closePath(); ctx.fill();
      ctx.fillStyle = c2; ctx.beginPath(); ctx.moveTo(-A * 0.14, A * 0.45); ctx.lineTo(0, A); ctx.lineTo(A * 0.14, A * 0.45); ctx.closePath(); ctx.fill();
    },
    // ---- per-hero drawers: orbit(ctx, A, t, P, i, n) · knife(ctx, A, t, P) · arrow(ctx, A, t, P). x+ = travel direction.
    // ---- lightning strikes: shared machinery (HERO_KIT[hero].strike composes these) --------------------------
    // A strike particle lives 0.42 s. a = life/maxLife (1 → 0), u = 1 − a:
    //   u < 0.14     descent — the bolt grows down from the sky, thin, with a bright head
    //   0.14 – 0.44  flash — full brightness; the jag re-rolls every ~40 ms (a real strike flickers), forks at full strength
    //   0.44 – 1     afterglow — the glow dies first, the core thins and burns out from the top; the ground mark lingers
    strikePhase(a) {
      a = Math.max(0, Math.min(1, a)); const u = 1 - a, lit = u >= 0.14;
      return { a, u, lit, down: Math.min(1, u / 0.14), flash: lit ? Math.max(0, 1 - (u - 0.14) / 0.3) : 0, after: lit ? (u - 0.14) / 0.86 : 0, k: lit ? Math.max(0, 1 - (u - 0.14) / 0.86) : 0 };
    },
    // Jagged path from the sky (slant, −h) down to (0, 0): lateral wander is small at both ends and widest in the middle.
    // A pure function of (seed, jag), so the flash can re-roll it. wave: a smooth spectral sine instead of a jag.
    strikePts(h, seed, jag, slant, wave) {
      const n = wave ? 22 : 12, pts = [];
      for (let i = 0; i <= n; i++) { const f = i / n; if (i === n) { pts.push([0, 0]); break; }
        const x = wave ? Math.sin(f * 7 + seed) * 14 * jag : (Math.sin(seed + i * 12.9898) * 0.6 + Math.sin(seed * 1.31 + i * 4.7) * 0.4) * 40 * jag * Math.sqrt(Math.sin(Math.PI * f));
        pts.push([slant * (1 - f) + x, -h + h * f]); }
      return pts;
    },
    // One path, three strokes: wide soft glow → coloured body → hot core (layered, not shadowBlur: phones)
    pkBoltStrokes(ctx, pts, upto, w, c, core, k, glow) {
      if (upto < 2 || k <= 0) return; const g0 = ctx.globalAlpha; ctx.save(); ctx.lineJoin = "round"; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < upto; i++) ctx.lineTo(pts[i][0], pts[i][1]);
      ctx.strokeStyle = glow || c; ctx.globalAlpha = g0 * 0.26 * k * k; ctx.lineWidth = w * 3.6; ctx.stroke();
      ctx.globalAlpha = g0 * 0.6 * k; ctx.lineWidth = w * 1.5; ctx.stroke();
      ctx.strokeStyle = core; ctx.globalAlpha = g0 * Math.min(1, k * 1.2); ctx.lineWidth = Math.max(0.8, w * 0.45); ctx.stroke(); ctx.restore();
    },
    // Forks: shorter bolts leaving the main one downward-left/right — dimmer and thinner than the main stroke
    pkBoltForks(ctx, pts, seed, count, w, c, core, k) {
      if (k <= 0 || count <= 0 || pts.length < 7) return; const g0 = ctx.globalAlpha; ctx.save(); ctx.lineJoin = "round"; ctx.lineCap = "round";
      for (let j = 0; j < count; j++) { const i = 3 + Math.floor((Math.sin(seed * 3.1 + j * 7.7) * 0.5 + 0.5) * (pts.length - 7)); const px = pts[i][0], py = pts[i][1], dir = Math.sin(seed + j * 2.3) > 0 ? 1 : -1, len = 50 + 55 * (Math.sin(seed * 1.7 + j) * 0.5 + 0.5);
        ctx.beginPath(); ctx.moveTo(px, py); for (let s = 1; s <= 4; s++) { const f = s / 4; ctx.lineTo(px + dir * len * f * 0.85 + Math.sin(seed + j * 9 + s * 5.3) * 9 * (1 - f), py + len * f * 0.6); }
        ctx.strokeStyle = c; ctx.globalAlpha = g0 * 0.3 * k; ctx.lineWidth = w * 1.4; ctx.stroke(); ctx.strokeStyle = core; ctx.globalAlpha = g0 * 0.7 * k; ctx.lineWidth = Math.max(0.7, w * 0.35); ctx.stroke(); }
      ctx.restore();
    },
    pkStormCloud(ctx, x, y, ph) { // Thunderhead: the cloud the bolt comes out of, lit from below while it flashes
      const g0 = ctx.globalAlpha, al = ph.lit ? Math.min(1, ph.k * 1.5) : 1; if (al <= 0) return; ctx.save(); ctx.translate(x, y); ctx.scale(1.35, 1.35); ctx.globalAlpha = g0 * al; // big enough to read as a cloud at phone scale
      ctx.fillStyle = "#2a3350"; ctx.beginPath(); ctx.arc(-18, 4, 16, 0, TAU); ctx.arc(0, -6, 22, 0, TAU); ctx.arc(20, 4, 15, 0, TAU); ctx.fill();
      ctx.fillStyle = "#4a5478"; ctx.beginPath(); ctx.arc(-14, -2, 11, 0, TAU); ctx.arc(2, -12, 14, 0, TAU); ctx.arc(17, -2, 10, 0, TAU); ctx.fill();
      if (ph.lit) { const fl = 0.35 + 0.65 * ph.flash; ctx.fillStyle = this.hexA("#fff176", 0.85 * fl * Math.min(1, ph.k * 1.5)); ctx.beginPath(); ctx.ellipse(0, 9, 27, 7, 0, 0, TAU); ctx.fill(); ctx.fillStyle = this.hexA("#fff176", 0.5 * fl * Math.min(1, ph.k * 1.5)); ctx.beginPath(); ctx.ellipse(0, 2, 14, 9, 0, 0, TAU); ctx.fill(); }
      ctx.restore();
    },
    // The classic sky bolt: descent (grows down, bright head), flash (flicker + forks), afterglow (burns out from the top)
    pkSkyBolt(ctx, h, w, c, core, seed, ph, t, o) {
      o = o || {}; const jag = o.jag == null ? 1 : o.jag, slant = o.slant == null ? 26 : o.slant;
      const sd = seed + (ph.flash > 0 ? (Math.floor(t * 24) % 3) * 17.3 : 0), pts = this.strikePts(h, sd, jag, slant, !!o.wave), ox = slant, oy = -h; // (ox, oy) = the bolt's fixed origin in the sky
      let upto;
      if (!ph.lit) upto = Math.max(2, Math.ceil(pts.length * ph.down));
      else { if (ph.after > 0.3) { const cut = Math.floor((pts.length - 2) * Math.min(1, (ph.after - 0.3) / 0.55)); if (cut > 0) pts.splice(0, cut); } upto = pts.length; }
      const k = ph.lit ? Math.min(1, ph.k * 1.3) : 0.8;
      if (o.cloud) this.pkStormCloud(ctx, ox, oy + 14, ph);
      this.pkBoltStrokes(ctx, pts, upto, w * (1 + 0.6 * ph.flash), c, core, k, o.glow);
      if (ph.lit) this.pkBoltForks(ctx, pts, sd, o.forks || 0, w, c, core, Math.min(1, ph.k * 1.6));
      else { const hp = pts[Math.min(upto, pts.length) - 1], g0 = ctx.globalAlpha; ctx.save(); ctx.globalAlpha = g0 * 0.95; ctx.fillStyle = core; ctx.beginPath(); ctx.arc(hp[0], hp[1], w * 1.3, 0, TAU); ctx.fill(); ctx.restore(); }
    },
    // Ground burst where a strike lands (the ground is seen at an angle, so everything is an ellipse × flat):
    // a hot flash, a ring expanding to the weapon's area, sparks flying out and falling. after = 0 → 1 since landing.
    pkGroundBurst(ctx, A, c, after, seed, o) {
      o = o || {}; if (after <= 0 || after >= 1) return; const g0 = ctx.globalAlpha, flat = o.flat == null ? 0.55 : o.flat; ctx.save(); ctx.lineCap = "round";
      const fl = Math.max(0, 1 - after / 0.2); if (fl > 0) { ctx.globalAlpha = g0 * fl * 0.9; ctx.fillStyle = o.flash || "#ffffff"; ctx.beginPath(); ctx.ellipse(0, 0, A * (0.2 + 0.3 * (1 - fl)), A * (0.2 + 0.3 * (1 - fl)) * flat, 0, 0, TAU); ctx.fill(); }
      const gr = Math.min(1, after / 0.55), rr = A * (0.25 + 0.8 * gr); ctx.globalAlpha = g0 * (1 - gr) * 0.95; ctx.strokeStyle = c; ctx.lineWidth = 1 + 3.5 * (1 - gr); ctx.beginPath(); ctx.ellipse(0, 0, rr, rr * flat, 0, 0, TAU); ctx.stroke();
      if (o.sparks !== false) { const sa = Math.max(0, 1 - after / 0.5); ctx.globalAlpha = g0 * sa; ctx.strokeStyle = o.spark || "#ffffff"; ctx.lineWidth = 1.5; ctx.beginPath();
        for (let i = 0; i < 10; i++) { const q = seed + i * 0.628, sp = 0.55 + 0.45 * (Math.sin(seed * 2.3 + i * 1.7) * 0.5 + 0.5), d = A * 0.95 * sp * Math.min(1, after / 0.45), fall = 22 * after * after, px = Math.cos(q) * d, py = Math.sin(q) * d * flat + fall; ctx.moveTo(px, py); ctx.lineTo(px - Math.cos(q) * 7, py - Math.sin(q) * 7 * flat); }
        ctx.stroke(); }
      ctx.restore();
    },
    // Pillar of light (holy / sun strikes): a soft-edged column with a hot core. Grows down, flares on landing, then
    // thins and fades. slant skews it (a sun-spear comes in at an angle). Gradients are in unit space and scaled.
    pkLightPillar(ctx, h, w, c, core, ph, slant) {
      const g0 = ctx.globalAlpha, yEnd = -h + h * ph.down, wid = w * (ph.lit ? (1 + 0.8 * ph.flash) * (0.4 + 0.6 * ph.k) : 0.6), al = ph.lit ? Math.min(1, ph.k * 1.4) : 0.75;
      if (wid <= 0.2 || al <= 0) return; ctx.save(); if (slant) ctx.transform(1, 0, -slant / h, 1, 0, 0);
      const unit = (col) => this.grad("pillar:" + col, () => { const g = ctx.createLinearGradient(-1, 0, 1, 0); g.addColorStop(0, this.hexA(col, 0)); g.addColorStop(0.35, this.hexA(col, 0.35)); g.addColorStop(0.5, this.hexA(col, 0.9)); g.addColorStop(0.65, this.hexA(col, 0.35)); g.addColorStop(1, this.hexA(col, 0)); return g; });
      const col = (wf, al2, colr) => { ctx.globalAlpha = g0 * al * al2; ctx.fillStyle = colr; ctx.beginPath(); ctx.moveTo(-wid * wf, -h); ctx.lineTo(wid * wf, -h); ctx.lineTo(wid * wf * 0.55, yEnd); ctx.lineTo(-wid * wf * 0.55, yEnd); ctx.closePath(); ctx.fill(); }; // tapered column: full width at the sky, narrowing towards the head
      if (ph.down > 0.02) { col(2.2, 0.75, unit(c)); col(0.85, 1, unit(core)); }
      if (!ph.lit) { ctx.globalAlpha = g0 * 0.9; ctx.fillStyle = core; ctx.beginPath(); ctx.ellipse(0, yEnd, wid * 0.9, wid * 0.5, 0, 0, TAU); ctx.fill(); ctx.globalAlpha = g0 * 0.35; ctx.strokeStyle = c; ctx.lineWidth = 2; ctx.beginPath(); ctx.ellipse(0, yEnd, wid * 1.8, wid * 1.1, 0, 0, TAU); ctx.stroke(); } // the head: a hot dot inside a soft ring
      ctx.restore();
    },
    // A sword of light drops point-first, flares on impact and stays planted, then fades and lifts away
    pkSkyBlade(ctx, h, c, core, ph) {
      const g0 = ctx.globalAlpha, L = 150, k = ph.lit ? Math.min(1, ph.k * 1.3) : 0.9; if (k <= 0) return;
      ctx.save(); ctx.translate(0, (ph.lit ? -26 * (1 - ph.k) : -h * (1 - ph.down) * (1 - ph.down))); ctx.rotate(0.1);
      const blade = () => { ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-6, -L * 0.78); ctx.lineTo(-5, -L); ctx.lineTo(5, -L); ctx.lineTo(6, -L * 0.78); ctx.closePath(); };
      blade(); ctx.globalAlpha = g0 * 0.35 * k; ctx.strokeStyle = c; ctx.lineWidth = 9; ctx.lineJoin = "round"; ctx.stroke(); blade(); ctx.globalAlpha = g0 * 0.85 * k; ctx.fillStyle = c; ctx.fill();
      ctx.globalAlpha = g0 * k; ctx.fillStyle = core; ctx.beginPath(); ctx.moveTo(0, -4); ctx.lineTo(-2, -L * 0.8); ctx.lineTo(0, -L + 6); ctx.lineTo(2, -L * 0.8); ctx.closePath(); ctx.fill();
      ctx.fillStyle = c; ctx.fillRect(-17, -L - 7, 34, 5); ctx.fillRect(-3, -L - 30, 6, 24); ctx.beginPath(); ctx.arc(0, -L - 32, 4, 0, TAU); ctx.fill();
      if (ph.flash > 0) { ctx.globalAlpha = g0 * ph.flash; ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-46 * ph.flash, -L - 4); ctx.lineTo(46 * ph.flash, -L - 4); ctx.stroke(); }
      ctx.restore();
    },
    // A tongue of flame falls from the sky (firestorm): the head travels down, the tail is a tapering flame that
    // flickers; after landing the streak burns out from the top (embers are the hero drawer's job)
    pkFlameStreak(ctx, h, c1, c2, ph, t, seed) {
      const g0 = ctx.globalAlpha, head = ph.lit ? 0 : -h + h * ph.down, k = ph.lit ? Math.min(1, ph.k * 1.3) : 1, top = ph.lit ? -Math.min(h, 220) * Math.max(0, ph.k) : head - 170;
      if (top > head - 6 || k <= 0) return; const len = head - top, wob = (f) => Math.sin(t * 26 + f * 9 + seed) * 6 * f; ctx.save();
      const tongue = (wf, col, al) => { ctx.globalAlpha = g0 * al * k; ctx.fillStyle = col; ctx.beginPath(); ctx.moveTo(-2.5 * wf, head);
        ctx.quadraticCurveTo(-10 * wf + wob(0.2), head - len * 0.2, -7 * wf + wob(0.5), head - len * 0.5); ctx.quadraticCurveTo(-3 * wf + wob(0.8), head - len * 0.8, wob(1), top);
        ctx.quadraticCurveTo(3 * wf + wob(0.8), head - len * 0.8, 7 * wf + wob(0.5), head - len * 0.5); ctx.quadraticCurveTo(10 * wf + wob(0.2), head - len * 0.2, 2.5 * wf, head); ctx.closePath(); ctx.fill(); };
      tongue(1.9, c1, 0.3); tongue(1.15, c1, 0.85); tongue(0.5, c2, 0.95);
      if (!ph.lit) { ctx.globalAlpha = g0; ctx.fillStyle = "#fff3c4"; ctx.beginPath(); ctx.ellipse(0, head, 6, 9, 0, 0, TAU); ctx.fill(); }
      ctx.restore();
    },
    // A glob of slime falls (slime strike) — descent only; the splat is drawn by the hero
    pkSlimeDrop(ctx, h, c1, c2, ph, t, seed) {
      if (ph.lit) return; const g0 = ctx.globalAlpha, y = -h + h * ph.down * ph.down; ctx.save(); ctx.translate(0, y);
      ctx.globalAlpha = g0 * 0.35; ctx.fillStyle = c1; ctx.beginPath(); ctx.ellipse(0, -28, 5, 24, 0, 0, TAU); ctx.fill();
      ctx.globalAlpha = g0; this.pkGoo(ctx, 11 + 2 * Math.sin(t * 30), c1, c2, t, seed); ctx.restore();
    },
    // The void collapses (voidwalker): a thin violet tear during the descent, then everything pulls INWARD — a dark
    // core, a ring shrinking from the area radius to zero, motes converging — and a faint dark mark that fades
    pkImplode(ctx, h, c1, c2, ph, t, seed, A) {
      const g0 = ctx.globalAlpha; ctx.save();
      if (!ph.lit) { const yEnd = -h + h * ph.down, x = 14 * (1 - ph.down); ctx.beginPath(); ctx.moveTo(14, -h); ctx.lineTo(x, yEnd);
        ctx.strokeStyle = c1; ctx.globalAlpha = g0 * 0.5; ctx.lineWidth = 4; ctx.stroke(); ctx.strokeStyle = "#ffffff"; ctx.globalAlpha = g0 * 0.8; ctx.lineWidth = 1; ctx.stroke();
        ctx.fillStyle = c1; ctx.globalAlpha = g0; ctx.beginPath(); ctx.arc(x, yEnd, 4, 0, TAU); ctx.fill(); }
      else { const k = Math.min(1, ph.k * 1.4), u = ph.after, R0 = A * 1.1 * Math.max(0, 1 - u / 0.45), cr = A * 0.22 * (0.6 + 0.4 * Math.sin(u * Math.PI));
        if (R0 > 0.5) { ctx.strokeStyle = c1; ctx.lineWidth = 2 + 4 * (u / 0.45); ctx.globalAlpha = g0 * k; ctx.beginPath(); ctx.arc(0, 0, R0, 0, TAU); ctx.stroke(); }
        ctx.fillStyle = "#0b0618"; ctx.globalAlpha = g0 * Math.min(1, ph.k * 1.5); ctx.beginPath(); ctx.arc(0, 0, cr, 0, TAU); ctx.fill();
        ctx.strokeStyle = c2; ctx.lineWidth = 1.2; ctx.globalAlpha = g0 * k * 0.8; ctx.beginPath(); ctx.arc(0, 0, cr + 3, 0, TAU); ctx.stroke();
        ctx.fillStyle = c2; ctx.globalAlpha = g0 * k * (u < 0.5 ? 1 : 0) * 0.9; for (let i = 0; i < 8; i++) { const q = seed + i * 0.785, d = A * 1.3 * Math.max(0, 1 - u / 0.5) * (0.6 + 0.4 * Math.sin(seed + i * 2)); ctx.beginPath(); ctx.arc(Math.cos(q) * d, Math.sin(q) * d * 0.6, 1.8, 0, TAU); ctx.fill(); }
        ctx.globalAlpha = g0 * ph.k * 0.35; ctx.fillStyle = "#0b0618"; ctx.beginPath(); ctx.ellipse(0, 0, A * 0.3, A * 0.15, 0, 0, TAU); ctx.fill();
        ctx.globalAlpha = g0 * k; ctx.fillStyle = "#ffffff"; this.pkStar(ctx, 5 + 4 * Math.sin(t * 20), "#ffffff", 4, 0.3); }
      ctx.restore();
    },
    // ---- signature powers: shared machinery (each caster's HERO_KIT drawer composes these) ---------------------
    // Cyclone: the tornado. A dust ring where it meets the ground, a funnel of rings that narrow as they rise, three
    // helix streaks spinning up it, and grit caught in the wind. Rings and streaks only — no filled disc.
    pkVortex(ctx, r, c1, c2, t, seed, a) {
      const g0 = ctx.globalAlpha; ctx.save(); ctx.lineCap = "round"; void a;
      ctx.strokeStyle = this.hexA(c2, 0.55); ctx.lineWidth = 2.5; ctx.beginPath(); ctx.ellipse(0, 0, r, r * 0.42, 0, 0, TAU); ctx.stroke();
      ctx.strokeStyle = this.hexA(c1, 0.35); ctx.lineWidth = 6; ctx.beginPath(); ctx.ellipse(0, 0, r * 0.85, r * 0.36, 0, t * 3, t * 3 + 4.2); ctx.stroke();
      const H = r * 2.2;
      for (let k = 0; k <= 6; k++) { const f = k / 6, rr = r * (1 - 0.78 * f) + 3, wob = Math.sin(t * 9 + f * 5 + seed) * 3; ctx.strokeStyle = this.hexA(c1, 0.22 + 0.14 * (1 - f)); ctx.lineWidth = 2 + 3 * (1 - f); ctx.beginPath(); ctx.ellipse(wob, -f * H, rr, rr * 0.38, 0, 0, TAU); ctx.stroke(); }
      ctx.strokeStyle = c2; ctx.lineWidth = 1.5; ctx.globalAlpha = g0 * 0.7;
      for (let s = 0; s < 3; s++) { ctx.beginPath(); for (let k = 0; k <= 14; k++) { const f = k / 14, ang = t * 7 + f * 9 + s * (TAU / 3) + seed, rr = r * (1 - 0.78 * f) * 0.95, x = Math.cos(ang) * rr, y = -f * H + Math.sin(ang) * rr * 0.38; if (k === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y); } ctx.stroke(); }
      ctx.fillStyle = c2; ctx.globalAlpha = g0 * 0.8;
      for (let i = 0; i < 7; i++) { const f = (t * 0.9 + i * 0.143 + seed * 0.01) % 1, ang = t * 6 + i * 2.1 + seed, rr = r * (1 - 0.78 * f) * 0.9; ctx.beginPath(); ctx.arc(Math.cos(ang) * rr, -f * H + Math.sin(ang) * rr * 0.38, 1.4 + (i % 3) * 0.6, 0, TAU); ctx.fill(); }
      ctx.restore();
    },
    // Stasis: a bubble of stopped time. A rune seal on the ground, a glass dome (one cached sprite per size), a bright
    // rim, a slowly turning band and stars caught mid-air. Nothing inside moves — not even the sparkles (they only twinkle).
    pkStasis(ctx, r, c1, c2, t, seed, a) {
      const g0 = ctx.globalAlpha; ctx.save(); void a;
      ctx.strokeStyle = this.hexA(c1, 0.55); ctx.lineWidth = 2; ctx.beginPath(); ctx.ellipse(0, 0, r, r * 0.45, 0, 0, TAU); ctx.stroke();
      ctx.lineWidth = 1; ctx.globalAlpha = g0 * 0.5; ctx.beginPath(); for (let i = 0; i < 12; i++) { const q = (i / 12) * TAU + t * 0.3; ctx.moveTo(Math.cos(q) * r * 0.86, Math.sin(q) * r * 0.86 * 0.45); ctx.lineTo(Math.cos(q) * r, Math.sin(q) * r * 0.45); } ctx.stroke();
      ctx.globalAlpha = g0 * 0.9; const cy = -r * 0.3, spr = this.sprite("stasis:" + r.toFixed(0) + ":" + c1, Math.ceil(r * 2.2), Math.ceil(r * 2.2), (g) => { const gl = g.createRadialGradient(r * 1.1, r * 1.1, r * 0.2, r * 1.1, r * 1.1, r * 1.05); gl.addColorStop(0, this.hexA(c1, 0.14)); gl.addColorStop(0.75, this.hexA(c1, 0.22)); gl.addColorStop(0.93, this.hexA(c2, 0.6)); gl.addColorStop(1, this.hexA(c1, 0)); return gl; });
      ctx.drawImage(spr, -r * 1.1, cy - r * 1.1, r * 2.2, r * 2.2);
      ctx.strokeStyle = this.hexA("#ffffff", 0.75); ctx.lineWidth = 2.2; ctx.beginPath(); ctx.arc(0, cy, r * 0.98, 0, TAU); ctx.stroke();
      ctx.strokeStyle = this.hexA(c2, 0.8); ctx.lineWidth = 2.5; ctx.beginPath(); ctx.ellipse(0, cy, r * 0.98, r * 0.3, t * 0.5, 0, TAU); ctx.stroke();
      ctx.fillStyle = "#ffffff"; for (let i = 0; i < 9; i++) { const q = seed + i * 0.7, f = 0.3 + 0.6 * ((Math.sin(seed * 3 + i * 1.9) + 1) / 2); ctx.globalAlpha = g0 * (0.4 + 0.6 * ((Math.sin(t * 2 + i) + 1) / 2)); ctx.beginPath(); ctx.arc(Math.cos(q) * r * 0.7 * f, cy + Math.sin(q) * r * 0.6 * f, 1.3 + (i % 3) * 0.5, 0, TAU); ctx.fill(); }
      ctx.restore();
    },
    // Sunbeam: the beam itself (drawn along +x from the casting hand). A faint after-image trails the sweep, then the
    // live beam: wide soft colour → body → hot core; a sun disc at the source and a flare where it lands.
    beamBody(ctx, len, w, c1, c2) {
      ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(len, 0);
      ctx.strokeStyle = this.hexA(c1, 0.22); ctx.lineWidth = w * 2.4; ctx.stroke();
      ctx.strokeStyle = this.hexA(c1, 0.6); ctx.lineWidth = w; ctx.stroke();
      ctx.strokeStyle = this.hexA(c2, 0.95); ctx.lineWidth = w * 0.45; ctx.stroke();
      ctx.strokeStyle = "#ffffff"; ctx.lineWidth = Math.max(1, w * 0.16); ctx.stroke();
    },
    pkBeam(ctx, ang, len, w, c1, c2, t, seed, a) {
      const g0 = ctx.globalAlpha; ctx.save(); void a; ctx.rotate(ang); const fl = 0.85 + 0.15 * Math.sin(t * 40 + seed);
      ctx.globalAlpha = g0 * 0.18; ctx.rotate(-0.07); this.beamBody(ctx, len, w * 0.8, c1, c2); ctx.rotate(0.07); // the sweep's ghost
      ctx.globalAlpha = g0; this.beamBody(ctx, len, w * fl, c1, c2);
      ctx.fillStyle = this.hexA(c1, 0.5); ctx.beginPath(); ctx.arc(0, 0, w * 1.1 * fl, 0, TAU); ctx.fill();
      ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, 0, w * 0.5, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.ellipse(len, 0, w * 0.9, w * 0.5, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = this.hexA(c2, 0.7); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.ellipse(len, 0, w * 1.6, w * 0.8, 0, 0, TAU); ctx.stroke();
      ctx.restore();
    },
    // Flame Jet: a cone of fire along +x from the fist. Five tongues (longest in the middle) each wobbling on their own,
    // layered orange → deep → yellow-hot, white at the fist, embers flying down the cone.
    pkJet(ctx, ang, len, half, c1, c2, t, seed, a) {
      const g0 = ctx.globalAlpha; ctx.save(); void a; ctx.rotate(ang);
      for (let i = -2; i <= 2; i++) { const f = 1 - Math.abs(i) * 0.18, L = len * f * (0.85 + 0.15 * Math.sin(t * 28 + i * 1.7 + seed)), spread = (i / 2) * len * 0.45 * Math.tan(half), wob = (k) => Math.sin(t * 26 + k * 7 + i * 2 + seed) * 5 * k;
        const tongue = (wf, col, al) => { ctx.globalAlpha = g0 * al; ctx.fillStyle = col; ctx.beginPath(); ctx.moveTo(0, -4 * wf); ctx.quadraticCurveTo(L * 0.3, spread * 0.4 - 9 * wf + wob(0.3), L, spread + wob(1)); ctx.quadraticCurveTo(L * 0.3, spread * 0.4 + 9 * wf + wob(0.3), 0, 4 * wf); ctx.closePath(); ctx.fill(); };
        tongue(1.9, c1, 0.28); tongue(1.1, c1, 0.6); tongue(0.5, c2, 0.95); }
      ctx.globalAlpha = g0; ctx.fillStyle = "#fff3c4"; ctx.beginPath(); ctx.ellipse(4, 0, 9, 7, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = c2; for (let i = 0; i < 6; i++) { const d = len * ((t * 1.7 + i * 0.17 + seed * 0.01) % 1), q = (i % 2 ? 1 : -1) * d * Math.tan(half) * 0.8; ctx.globalAlpha = g0 * (1 - d / len); ctx.beginPath(); ctx.arc(d, q + Math.sin(t * 12 + i) * 4, 1.5 + (i % 3) * 0.5, 0, TAU); ctx.fill(); }
      ctx.restore();
    },
    // A cantor of the Choir (generic form): a glowing orb with a halo and two little wings; `fl` = it has just sung
    pkWisp(ctx, r, c1, c2, t, i, fl) {
      const g0 = ctx.globalAlpha; ctx.save(); const flap = Math.sin(t * 14 + i) * 0.35;
      ctx.strokeStyle = this.hexA(c2, 0.85); ctx.lineWidth = 1.6; ctx.lineCap = "round";
      for (const s of [-1, 1]) { ctx.beginPath(); ctx.moveTo(s * r * 0.5, 0); ctx.quadraticCurveTo(s * r * 1.4, -r * (0.6 + flap), s * r * 1.9, r * 0.1); ctx.stroke(); }
      ctx.fillStyle = this.hexA(c1, 0.35); ctx.beginPath(); ctx.arc(0, 0, r * (1.4 + fl * 0.6), 0, TAU); ctx.fill();
      ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.fill();
      ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, -r * 0.1, r * (0.5 + fl * 0.5), 0, TAU); ctx.fill();
      ctx.strokeStyle = "#fff3c4"; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.ellipse(0, -r * 1.35, r * 0.75, r * 0.26, 0, 0, TAU); ctx.stroke();
      ctx.restore();
    },
    HERO_KIT: {
      rookie: {
        orbit: (R, ctx, A, t, P, i, n) => { ctx.rotate(t * 9 + i * (TAU / n)); R.pkShaft(ctx, -A * 1.1, A * 0.2, 2.4, "#e8ecff"); R.pkHead(ctx, A * 0.2, A * 1.0, A * 0.45, P.c1, "#ffffff"); R.pkFletch(ctx, -A * 1.0, A * 0.5, 1.6, P.c2, 0.8); },
        knife: (R, ctx, A, t, P) => { R.pkShaft(ctx, -A * 1.3, A * 0.3, 2.6, "#e8ecff"); R.pkHead(ctx, A * 0.3, A * 1.2, A * 0.5, P.c1, "#ffffff"); ctx.fillStyle = P.c2; ctx.fillRect(-A * 0.6, -A * 0.55, A * 0.25, A * 1.1); ctx.fillStyle = "#6b4a2a"; ctx.fillRect(-A * 1.3, -A * 0.28, A * 0.6, A * 0.56); },
        arrow: (R, ctx, A, t, P) => { R.pkShaft(ctx, -A * 1.5, A * 0.2, 2.8, "#e8ecff"); R.pkHead(ctx, A * 0.2, A * 1.3, A * 0.55, P.c1, "#ffffff"); ctx.fillStyle = P.c2; ctx.fillRect(-A * 0.95, -A * 0.62, A * 0.22, A * 1.24); ctx.fillStyle = "#6b4a2a"; ctx.fillRect(-A * 1.5, -A * 0.3, A * 0.55, A * 0.6); }, // Thrown Daggers (not arrows)
      },
      scout: {
        orbit: (R, ctx, A, t, P, i, n) => { ctx.rotate(t * 5 + i * (TAU / n)); R.pkShaft(ctx, -A * 1.4, A * 0.3, 2, "#c9a46c"); R.pkHead(ctx, A * 0.3, A * 1.0, A * 0.4, "#e9f5e9", "#ffffff"); R.pkFletch(ctx, -A * 1.3, A * 0.8, 2.2, P.c2, 1.3); },
        knife: (R, ctx, A, t, P) => { R.pkShaft(ctx, -A * 1.1, A * 0.1, 3, "#8a6a46"); R.pkHead(ctx, A * 0.1, A * 1.4, A * 0.5, "#e9f5e9", "#ffffff"); ctx.strokeStyle = P.c2; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(-A * 0.9, -A * 0.2); ctx.lineTo(-A * 0.5, -A * 0.45); ctx.stroke(); },
        arrow: (R, ctx, A, t, P) => { R.pkShaft(ctx, -24, 5, 2.2, "#c9a46c"); R.pkHead(ctx, 5, 9, 3.5, "#ffffff"); R.pkFletch(ctx, -22, 8, 2.4, P.c2, 1.2); ctx.fillStyle = P.c1; ctx.beginPath(); ctx.ellipse(-17, -3, 3, 1.5, -0.5, 0, TAU); ctx.fill(); },
      },
      acolyte: {
        summon: (R, ctx, A, t, P, i, n, fl) => { // the Choir: little golden cantors with halos, wings beating, flashing as they sing
          const g0 = ctx.globalAlpha, r = A * 0.8, flap = Math.sin(t * 14 + i) * 0.35; ctx.save(); ctx.globalAlpha = g0 * (0.35 + 0.65 * fl); R.pkRays(ctx, r * (2.2 + fl * 1.5), P.c1, 6, 1.6, t * 2 + i, 1.6); ctx.globalAlpha = g0;
          ctx.strokeStyle = "#fff3c4"; ctx.lineWidth = 1.6; ctx.lineCap = "round"; for (const sd of [-1, 1]) { ctx.beginPath(); ctx.moveTo(sd * r * 0.5, 0); ctx.quadraticCurveTo(sd * r * 1.5, -r * (0.7 + flap), sd * r * 2.0, r * 0.1); ctx.stroke(); }
          R.pkCore(ctx, r, P.c1, P.c2, "#ffffff", 8);
          ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.ellipse(0, -r * 1.35, r * 0.75, r * 0.26, 0, 0, TAU); ctx.stroke();
          ctx.fillStyle = "#1a1030"; ctx.beginPath(); ctx.arc(-r * 0.28, r * 0.05, r * 0.1, 0, TAU); ctx.arc(r * 0.28, r * 0.05, r * 0.1, 0, TAU); ctx.fill(); ctx.restore(); void n; },
        orbit: (R, ctx, A, t, P, i, n) => { R.pkCore(ctx, A * 0.85, P.c1, P.c2, "#ffffff", 12); R.pkRing(ctx, A * 1.5, P.c2, 0.4 + 0.2 * Math.sin(t * 3 + i), 1.8); },
        knife: (R, ctx, A, t, P) => { ctx.shadowColor = P.c1; ctx.shadowBlur = 10; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 1.6, 0); ctx.lineTo(0, A * 0.6); ctx.lineTo(-A * 1.4, 0); ctx.lineTo(0, -A * 0.6); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.moveTo(A * 1.1, 0); ctx.lineTo(0, A * 0.25); ctx.lineTo(-A * 0.6, 0); ctx.lineTo(0, -A * 0.25); ctx.closePath(); ctx.fill(); },
        arrow: (R, ctx, A, t, P) => { ctx.shadowColor = P.c1; ctx.shadowBlur = 12; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 2.6, 0); ctx.lineTo(0, A * 0.7); ctx.lineTo(-A * 1.6, 0); ctx.lineTo(0, -A * 0.7); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.moveTo(A * 1.5, 0); ctx.lineTo(-A * 0.2, A * 0.25); ctx.lineTo(-A * 0.2, -A * 0.25); ctx.closePath(); ctx.fill(); R.pkRing(ctx, A * 0.9, P.c2, 0.35, 1.4); },
      },
      knight: {
        orbit: (R, ctx, A, t, P, i, n) => { ctx.rotate(Math.sin(t * 2 + i) * 0.15); R.pkShield(ctx, A * 1.05, "#c7d2e6", P.c2 || "#4fa3ff", "#6f7d99"); },
        knife: (R, ctx, A, t, P) => { R.pkShaft(ctx, -A * 1.0, A * 0.2, 3, "#c7d2e6"); R.pkHead(ctx, A * 0.2, A * 1.3, A * 0.55, P.c1, "#ffffff"); ctx.fillStyle = "#8a94aa"; ctx.fillRect(-A * 0.2, -A * 0.7, A * 0.25, A * 1.4); ctx.fillStyle = "#6f4a2a"; ctx.fillRect(-A * 1.0, -A * 0.3, A * 0.65, A * 0.6); ctx.fillStyle = "#c7d2e6"; ctx.beginPath(); ctx.arc(-A * 1.05, 0, A * 0.28, 0, TAU); ctx.fill(); },
        arrow: (R, ctx, A, t, P) => { R.pkShaft(ctx, -16, 3, 3, "#8a94aa"); R.pkHead(ctx, 3, 7, 4.5, "#c7d2e6", "#ffffff"); ctx.fillStyle = P.c2 || "#4fa3ff"; ctx.fillRect(-16, -3, 4, 6); },
      },
      pyromancer: {
        orbit: (R, ctx, A, t, P, i, n) => { R.pkFlames(ctx, A, P.c1, P.c2, t, i * 2.1); R.pkCore(ctx, A * 0.7, P.c2, P.c1, "#ffffff", 14); },
        knife: (R, ctx, A, t, P) => { ctx.fillStyle = "#3b2a22"; ctx.beginPath(); ctx.moveTo(A * 1.3, 0); ctx.lineTo(A * 0.1, A * 0.45); ctx.lineTo(-A * 1.0, 0); ctx.lineTo(A * 0.1, -A * 0.45); ctx.closePath(); ctx.fill(); ctx.shadowColor = P.c1; ctx.shadowBlur = 12; R.pkFlames(ctx, A * 0.9, P.c1, P.c2, t, 1.3); ctx.shadowBlur = 0; },
        arrow: (R, ctx, A, t, P) => { R.pkShaft(ctx, -20, 2, 2.4, "#3b2a22"); ctx.shadowColor = P.c1; ctx.shadowBlur = 12; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(10, 0); ctx.lineTo(0, 4); ctx.lineTo(-4, 0); ctx.lineTo(0, -4); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; R.pkFlames(ctx, A * 0.8, P.c1, P.c2, t, 0.4); ctx.fillStyle = "#5a3a2a"; ctx.beginPath(); ctx.moveTo(-20, 0); ctx.lineTo(-14, -4); ctx.lineTo(-10, 0); ctx.lineTo(-14, 4); ctx.closePath(); ctx.fill(); },
      },
      warden: {
        orbit: (R, ctx, A, t, P, i, n) => { ctx.rotate(t * 1.5 + i); R.pkRune(ctx, A, P.c1, P.c2, t, i); },
        knife: (R, ctx, A, t, P) => { ctx.fillStyle = "#8a9a7a"; ctx.strokeStyle = "#4b5a40"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(A * 1.5, 0); ctx.lineTo(A * 0.2, A * 0.55); ctx.lineTo(-A * 1.0, A * 0.25); ctx.lineTo(-A * 1.3, 0); ctx.lineTo(-A * 1.0, -A * 0.25); ctx.lineTo(A * 0.2, -A * 0.55); ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.strokeStyle = P.c2; ctx.lineWidth = 1.4; ctx.shadowColor = P.c2; ctx.shadowBlur = 6; ctx.beginPath(); ctx.moveTo(A * 0.3, -A * 0.2); ctx.lineTo(-A * 0.4, A * 0.2); ctx.stroke(); ctx.shadowBlur = 0; },
        arrow: (R, ctx, A, t, P) => { R.pkShaft(ctx, -22, 3, 2.6, "#6b7a3a"); R.pkHead(ctx, 3, 8, 4, "#8a9a7a", "#4b5a40"); ctx.fillStyle = P.c2; for (const s of [-1, 1]) { ctx.beginPath(); ctx.ellipse(-14, s * 4, 5, 2.2, s * 0.6, 0, TAU); ctx.fill(); } },
      },
      gambler: {
        orbit: (R, ctx, A, t, P, i, n) => { R.pkPlasma(ctx, 0, 0, A * 0.75, t, 50 + i * 7, P.c1, "#8c7dff", 3); }, // Charged Orbs: little balls of lightning
        orbitTrail: (R, ctx, px, py, R0, a, A, c, t) => { // a thin streak with a bolt crackling along it
          const g = ctx.createLinearGradient(px + Math.cos(a - 0.6) * R0, py + Math.sin(a - 0.6) * R0, px + Math.cos(a) * R0, py + Math.sin(a) * R0); g.addColorStop(0, R.hexA(c, 0)); g.addColorStop(1, R.hexA(c, 0.6));
          ctx.save(); ctx.strokeStyle = g; ctx.lineWidth = A * 0.4; ctx.lineCap = "round"; ctx.beginPath(); ctx.arc(px, py, R0, a - 0.45, a - 0.04); ctx.stroke(); ctx.restore();
          for (let i = 0; i < 3; i++) { const q0 = a - 0.52 + (i / 3) * 0.4, q1 = q0 + 0.2; R.pkLightning(ctx, px + Math.cos(q0) * R0, py + Math.sin(q0) * R0, px + Math.cos(q1) * R0, py + Math.sin(q1) * R0, { w: 1, seed: 300 + i * 7, t, alpha: 0.3 + 0.55 * (i / 2), c, c2: c, branches: 0, step: 6, jag: 1.4 }); } },
        knife: (R, ctx, A, t, P) => { R.pkChargedBlade(ctx, A, t, P, 90); }, // Spark Knives: steel, with a corona on the edge
        arrow: (R, ctx, A, t, P) => { R.pkShaft(ctx, -20, 3, 2.2, "#c9d3e6"); R.pkHead(ctx, 3, 8, 3.5, "#e8eefc", "#5a6680"); R.pkCorona(ctx, 7, 0, A * 2.2, t, 130, { n: 3, w: 0.8, alpha: 0.9, c: P.c1, c2: P.c1 }); }, // Arc Darts: steel dart, corona at the tip
      },
      tempest: {      },
      tempest: {
        vortex: (R, ctx, A, t, P, seed, a) => { // Cyclone / Hurricane: the tornado, ringed with wind arcs and lashed with rain
          R.pkVortex(ctx, A, P.c1, P.c2, t, seed, a); const g0 = ctx.globalAlpha; ctx.save(); ctx.globalAlpha = g0 * 0.8; ctx.strokeStyle = R.hexA("#cfefff", 0.7); ctx.lineWidth = 2; ctx.lineCap = "round";
          for (let k = 0; k < 2; k++) { const q = t * 5 + k * Math.PI, rr = A * (1.25 + 0.1 * Math.sin(t * 3 + k)); ctx.beginPath(); ctx.ellipse(0, -A * 0.3, rr, rr * 0.45, 0, q, q + 1.6); ctx.stroke(); }
          ctx.strokeStyle = R.hexA("#ffffff", 0.45); ctx.lineWidth = 1.2; ctx.beginPath(); for (let i = 0; i < 10; i++) { const rx = ((i * 37 + Math.floor(seed) * 13) % 100) - 50, ry = -((Math.floor(t * 260) + i * 53) % 220) - 10; ctx.moveTo(rx * 1.6, ry); ctx.lineTo(rx * 1.6 - 3, ry + 12); } ctx.stroke(); ctx.restore(); },
        orbit: (R, ctx, A, t, P, i, n) => { R.pkCore(ctx, A, P.c1, "#ffffff", "#ffffff", 16); R.pkRing(ctx, A * 1.35, "#ffffff", 1, 1.2); ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1.3; ctx.beginPath(); const q = t * 20 + i * 2; for (let k = 0; k < 4; k++) ctx.lineTo(Math.cos(q + k * 1.6) * A * (1.3 + 0.3 * Math.sin(t * 30 + k)), Math.sin(q + k * 1.6) * A * (1.3 + 0.3 * Math.cos(t * 27 + k))); ctx.stroke(); },
        knife: (R, ctx, A, t, P) => { ctx.shadowColor = P.c1; ctx.shadowBlur = 12; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.moveTo(A * 1.6, 0); ctx.lineTo(A * 0.4, A * 0.35); ctx.lineTo(0, A * 0.1); ctx.lineTo(-A * 0.6, A * 0.4); ctx.lineTo(-A * 1.5, 0); ctx.lineTo(-A * 0.6, -A * 0.4); ctx.lineTo(0, -A * 0.1); ctx.lineTo(A * 0.4, -A * 0.35); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; ctx.strokeStyle = P.c1; ctx.lineWidth = 1; ctx.stroke(); },
        arrow: (R, ctx, A, t, P) => { ctx.shadowColor = P.c1; ctx.shadowBlur = 14; ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2.4; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.beginPath(); ctx.moveTo(-22, 0); ctx.lineTo(-12, -3); ctx.lineTo(-4, 2); ctx.lineTo(4, -2); ctx.lineTo(10, 0); ctx.stroke(); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.moveTo(16, 0); ctx.lineTo(7, -4); ctx.lineTo(7, 4); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; },
      },
      reaper: {
        orbit: (R, ctx, A, t, P, i, n) => { ctx.rotate(Math.sin(t * 3 + i) * 0.25); R.pkSkull(ctx, A * 0.9, "#f4f4f4", "#1a2a1a"); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(-A * 0.34, -A * 0.18, A * 0.14, 0, TAU); ctx.arc(A * 0.34, -A * 0.18, A * 0.14, 0, TAU); ctx.fill(); },
        knife: (R, ctx, A, t, P) => { ctx.shadowColor = P.c1; ctx.shadowBlur = 10; ctx.fillStyle = "#f4f4f4"; ctx.beginPath(); ctx.moveTo(A * 1.6, 0); ctx.lineTo(A * 0.3, A * 0.35); ctx.lineTo(-A * 0.3, A * 0.2); ctx.quadraticCurveTo(-A * 0.9, A * 0.6, -A * 1.3, A * 0.2); ctx.lineTo(-A * 1.3, -A * 0.2); ctx.quadraticCurveTo(-A * 0.9, -A * 0.6, -A * 0.3, -A * 0.2); ctx.lineTo(A * 0.3, -A * 0.35); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; ctx.strokeStyle = "#1a2a1a"; ctx.lineWidth = 1.2; ctx.stroke(); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(-A * 0.75, 0, A * 0.16, 0, TAU); ctx.fill(); },
        arrow: (R, ctx, A, t, P) => { R.pkShaft(ctx, -22, 2, 2.6, "#f4f4f4"); R.pkSkull(ctx, A * 0.75, "#f4f4f4", "#1a2a1a"); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(A * 0.75 - A * 0.28, -A * 0.18, A * 0.11, 0, TAU); ctx.arc(A * 0.75 + A * 0.28, -A * 0.18, A * 0.11, 0, TAU); ctx.fill(); ctx.strokeStyle = P.c1; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(-22, 0); ctx.lineTo(-18, -4); ctx.moveTo(-22, 0); ctx.lineTo(-18, 4); ctx.stroke(); },
      },
      tinkerer: {
        orbit: (R, ctx, A, t, P, i, n) => { ctx.rotate(t * 6 + i); R.pkGear(ctx, A, P.c1, "#3a2d14", 8); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(A * 0.45, -A * 0.6, 1.4 + Math.sin(t * 30 + i), 0, TAU); ctx.fill(); },
        knife: (R, ctx, A, t, P) => { ctx.rotate(t * 14); R.pkGear(ctx, A * 1.2, P.c1, "#3a2d14", 6); },
        arrow: (R, ctx, A, t, P) => { R.pkShaft(ctx, -18, 2, 3, P.c1); ctx.strokeStyle = "#8a6a2a"; ctx.lineWidth = 1.2; for (let k = 0; k < 4; k++) { ctx.beginPath(); ctx.moveTo(-16 + k * 4, -3); ctx.lineTo(-13 + k * 4, 3); ctx.stroke(); } R.pkHead(ctx, 2, 8, 4, "#c9ccd6", "#ffffff"); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(-18, 0, 2.4, 0, TAU); ctx.fill(); },
      },
      sunpriest: {
        beam: (R, ctx, A, t, P, seed, a, f) => { // Sunbeam / Solar Flare: sunlight poured from the book — a sun disc at the source, light spilling off the beam
          f = f || { ang: 0.2, len: 220 }; R.pkBeam(ctx, f.ang, f.len, A, P.c1, P.c2, t, seed, a); const g0 = ctx.globalAlpha; ctx.save();
          ctx.save(); ctx.rotate(f.ang); ctx.strokeStyle = R.hexA(P.c2, 0.35); ctx.lineWidth = 1.2; ctx.beginPath(); for (let k = 1; k <= 3; k++) { const x = ((t * 420 + k * 70) % f.len); ctx.moveTo(x, -A * 1.3); ctx.lineTo(x + 10, -A * 2.0); ctx.moveTo(x, A * 1.3); ctx.lineTo(x + 10, A * 2.0); } ctx.stroke(); ctx.restore();
          ctx.globalAlpha = g0; R.pkRays(ctx, A * 1.9, P.c2, 10, 2.0, t * 1.5 + seed, 2.4); R.pkStar(ctx, A * 1.1, "#ffffff", 4, 0.3); ctx.restore(); },
        orbit: (R, ctx, A, t, P, i, n) => { R.pkRays(ctx, A, P.c2, 8, 1.9, t * 2 + i, 2.2); R.pkCore(ctx, A * 0.9, P.c1, P.c2, "#ffffff", 14); },
        knife: (R, ctx, A, t, P) => { ctx.shadowColor = P.c2; ctx.shadowBlur = 12; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 1.8, 0); ctx.lineTo(A * 0.2, A * 0.4); ctx.lineTo(-A * 1.2, 0); ctx.lineTo(A * 0.2, -A * 0.4); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; R.pkRays(ctx, A * 0.6, P.c2, 6, 1.6, t * 5, 1.2); },
        arrow: (R, ctx, A, t, P) => { ctx.shadowColor = P.c1; ctx.shadowBlur = 14; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 2.8, 0); ctx.lineTo(0, A * 0.5); ctx.lineTo(-A * 1.2, 0); ctx.lineTo(0, -A * 0.5); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; ctx.strokeStyle = P.c2; ctx.lineWidth = 1.4; for (const s of [-1, 1]) { ctx.beginPath(); ctx.moveTo(-A * 0.4, 0); ctx.lineTo(-A * 1.2, s * A * 0.9); ctx.stroke(); } },
      },
      dawnbringer: {
        orbit: (R, ctx, A, t, P, i, n) => { ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(0, -A * 1.9); ctx.lineTo(A * 0.35, -A * 0.35); ctx.lineTo(A * 1.9, 0); ctx.lineTo(A * 0.35, A * 0.35); ctx.lineTo(0, A * 1.9); ctx.lineTo(-A * 0.35, A * 0.35); ctx.lineTo(-A * 1.9, 0); ctx.lineTo(-A * 0.35, -A * 0.35); ctx.closePath(); ctx.fill(); R.pkCore(ctx, A * 0.7, "#ffffff", P.c1, "#ffffff", 14); },
        knife: (R, ctx, A, t, P) => { ctx.shadowColor = P.c1; ctx.shadowBlur = 10; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 1.9, 0); ctx.lineTo(A * 0.3, A * 0.35); ctx.lineTo(-A * 1.2, 0); ctx.lineTo(A * 0.3, -A * 0.35); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.moveTo(A * 1.5, 0); ctx.lineTo(A * 0.4, A * 0.12); ctx.lineTo(A * 0.4, -A * 0.12); ctx.closePath(); ctx.fill(); },
        arrow: (R, ctx, A, t, P) => { ctx.shadowColor = P.c1; ctx.shadowBlur = 14; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 3.0, 0); ctx.lineTo(A * 0.2, A * 0.45); ctx.lineTo(-A * 1.4, 0); ctx.lineTo(A * 0.2, -A * 0.45); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.moveTo(A * 2.0, 0); ctx.lineTo(A * 0.4, A * 0.15); ctx.lineTo(A * 0.4, -A * 0.15); ctx.closePath(); ctx.fill(); },
      },
      voidwalker: {
        stasis: (R, ctx, A, t, P, seed, a) => { // Stasis / Event Horizon: the bubble, with a dark heart and a star that does not turn
          R.pkStasis(ctx, A, P.c1, P.c2, t, seed, a); const g0 = ctx.globalAlpha; ctx.save(); ctx.globalAlpha = g0 * 0.9;
          ctx.fillStyle = "#0b0618"; ctx.beginPath(); ctx.arc(0, -A * 0.3, A * 0.16, 0, TAU); ctx.fill(); ctx.strokeStyle = R.hexA(P.c2, 0.8); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(0, -A * 0.3, A * 0.16 + 3, 0, TAU); ctx.stroke();
          ctx.fillStyle = "#ffffff"; R.pkStar(ctx, A * 0.14, "#ffffff", 4, 0.3); ctx.restore(); },
        orbit: (R, ctx, A, t, P, i, n) => { ctx.fillStyle = "#0b0618"; ctx.shadowColor = P.c1; ctx.shadowBlur = 16; ctx.beginPath(); ctx.arc(0, 0, A, 0, TAU); ctx.fill(); ctx.shadowBlur = 0; R.pkStar(ctx, A * 1.5, P.c1, 4, 0.4); ctx.fillStyle = "#0b0618"; ctx.beginPath(); ctx.arc(0, 0, A * 0.75, 0, TAU); ctx.fill(); R.pkRing(ctx, A * 1.5, P.c2, 0.3, 1.6); },
        knife: (R, ctx, A, t, P) => { R.pkStar(ctx, A * 1.4, P.c1, 4, 0.35); ctx.fillStyle = "#0b0618"; ctx.beginPath(); ctx.arc(0, 0, A * 0.45, 0, TAU); ctx.fill(); },
        arrow: (R, ctx, A, t, P) => { ctx.shadowColor = P.c1; ctx.shadowBlur = 14; ctx.fillStyle = "#0b0618"; ctx.beginPath(); ctx.moveTo(A * 2.4, 0); ctx.lineTo(0, A * 0.7); ctx.lineTo(-A * 1.6, 0); ctx.lineTo(0, -A * 0.7); ctx.closePath(); ctx.fill(); ctx.shadowBlur = 0; ctx.strokeStyle = P.c1; ctx.lineWidth = 1.6; ctx.stroke(); R.pkRing(ctx, A * 0.9, P.c2, 0.35, 1.4); },
      },
      slimeking: {
        orbit: (R, ctx, A, t, P, i, n) => { R.pkGoo(ctx, A, P.c1, P.c2, t, i); ctx.fillStyle = "#1f6b1f"; ctx.beginPath(); ctx.arc(-A * 0.3, -A * 0.1, A * 0.18, 0, TAU); ctx.arc(A * 0.3, -A * 0.1, A * 0.18, 0, TAU); ctx.fill(); },
        knife: (R, ctx, A, t, P) => { R.pkGoo(ctx, A * 0.9, P.c1, P.c2, t, 0.7); },
        arrow: (R, ctx, A, t, P) => { ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 2.0, 0); ctx.quadraticCurveTo(0, A * 0.9, -A * 1.8, 0); ctx.quadraticCurveTo(0, -A * 0.9, A * 2.0, 0); ctx.closePath(); ctx.fill(); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(-A * 0.4, -A * 0.25, A * 0.3, 0, TAU); ctx.fill(); },
      },
    },
    // ---- picked-up sword · bolt · bomb · aura · lightning, in each hero's material (merged into HERO_KIT below) ----
    // slash(ctx, A, t, P)      A ≈ 80–130: swing crescent around the hero, drawn at chest height, x+ = swing direction
    // bolt(ctx, A, t, P, ang)  A ≈ 9–13: seeking bolt at the projectile, ang = heading (rotate if the bolt is directional)
    // bomb(ctx, A, t, P)       A = 10: lobbed bomb at the projectile (A is the draw radius; the blast radius is separate)
    // aura(ctx, r, t, P)       r ≈ 72–150: always-on ring around the hero, drawn at the hero's feet
    // strike(ctx, A, t, P, seed, a) A = hit radius: lightning strike at the impact point, a = 1 → 0 over 0.2 s
    HERO_KIT_MORE: {
      rookie: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.78, 0.95, "#dfe6f5", P.c2, 1.4, 8); }, // Training Sword: plain steel (his own sword is the bespoke skin)
        bolt: (R, ctx, A, t, P, ang) => { ctx.rotate(ang); ctx.strokeStyle = R.hexA(P.c1, 0.35); ctx.lineWidth = A * 0.9; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-A * 3.4, 0); ctx.lineTo(-A * 1.2, 0); ctx.stroke(); R.pkShaft(ctx, -A * 2.0, A * 0.3, 2.4, "#c7d2e6"); R.pkHead(ctx, A * 0.3, A * 1.3, A * 0.5, P.c1, "#ffffff"); R.pkFletch(ctx, -A * 1.9, A * 0.9, 1.8, P.c2, 0.9); }, // Steel Dart
        bomb: (R, ctx, A, t, P) => { R.pkRock(ctx, A * 0.95, "#9a9a8a", "#5f5f55", "#d0d0c4", 3.1, t * 5); }, // Rock
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1); ctx.save(); ctx.setLineDash([6, 10]); ctx.strokeStyle = R.hexA(P.c2, 0.6); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, r * 0.82, 0, TAU); ctx.stroke(); ctx.restore(); for (let i = 0; i < 6; i++) { const q = t * 0.6 + (i * TAU) / 6; R.motifDeco(ctx, "sparkle", Math.cos(q) * r, Math.sin(q) * r, 2.4, "#ffffff", t, q); } }, // Grit
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420; R.pkSkyBolt(ctx, h, 3.2, P.c1, "#ffffff", seed, ph, t, { forks: 1, glow: P.c2 , cloud: !!P.cloud }); if (ph.lit) { R.pkGroundBurst(ctx, A, P.c2, ph.after, seed); R.motifDeco(ctx, "sparkle", 0, -4, 7 * ph.k + 1, "#ffffff", t, seed); } }, // Sky Bolt: a clean, honest bolt with one fork and a scatter of sparks
      },
      scout: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.8, 1.0, "#e9f5e9", P.c2, 1.2, 10); ctx.strokeStyle = "#8a6a46"; ctx.lineWidth = 3.5; ctx.lineCap = "round"; ctx.beginPath(); ctx.arc(0, 0, A * 0.8, -1.15, 0.1); ctx.stroke(); ctx.strokeStyle = "#c9a46c"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(0, 0, A * 0.8 + 1, -1.1, 0.05); ctx.stroke(); ctx.strokeStyle = "#f4f1e6"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(Math.cos(-1.15) * A * 0.8, Math.sin(-1.15) * A * 0.8); ctx.lineTo(Math.cos(0.1) * A * 0.8, Math.sin(0.1) * A * 0.8); ctx.stroke(); ctx.save(); ctx.translate(A * 0.8, 0); ctx.rotate(-0.3); R.pkFletch(ctx, -2, 9, 2.2, P.c2, 1.1); ctx.restore(); }, // Bow Sweep: the bow itself sweeps, green trail
        bolt: (R, ctx, A, t, P, ang) => { ctx.rotate(ang); ctx.strokeStyle = R.hexA(P.c1, 0.5); ctx.lineWidth = A * 0.8; ctx.lineCap = "round"; ctx.beginPath(); ctx.moveTo(-A * 3.5, 0); ctx.lineTo(0, 0); ctx.stroke(); ctx.save(); ctx.shadowColor = P.c1; ctx.shadowBlur = 14; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 1.6, 0); ctx.lineTo(-A * 0.6, A * 0.9); ctx.lineTo(-A * 0.2, 0); ctx.lineTo(-A * 0.6, -A * 0.9); ctx.closePath(); ctx.fill(); ctx.restore(); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.moveTo(A * 1.1, 0); ctx.lineTo(-A * 0.1, A * 0.4); ctx.lineTo(-A * 0.1, -A * 0.4); ctx.closePath(); ctx.fill(); R.pkFletch(ctx, -A * 3.0, A * 0.9, 1.8, P.c2, 1); }, // Spirit Arrow
        bomb: (R, ctx, A, t, P) => { R.pkGrenade(ctx, A * 0.9, "#3d5a3a", "#243622", "#8a94aa", "#ffc93c", t); }, // Grenade
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c2); for (let i = 0; i < 14; i++) { const q = t * 0.5 + (i * TAU) / 14; ctx.save(); ctx.translate(Math.cos(q) * r, Math.sin(q) * r); ctx.rotate(q - Math.PI / 2); R.pkThorn(ctx, 9 + (i % 2) * 3, "#5a4a2a", P.c1); ctx.restore(); } for (let i = 0; i < 4; i++) { const q = -t * 0.8 + (i * TAU) / 4; ctx.save(); ctx.translate(Math.cos(q) * r * 0.8, Math.sin(q) * r * 0.8); ctx.rotate(q); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.ellipse(0, 0, 5, 2.2, 0, 0, TAU); ctx.fill(); ctx.restore(); } }, // Thorn Ring
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; R.pkSkyBolt(ctx, h, 3, P.c1, "#ffffff", seed, ph, t, { forks: 1, slant: 38, glow: P.c2 , cloud: !!P.cloud }); if (ph.lit) { R.pkGroundBurst(ctx, A, P.c2, ph.after, seed); for (let i = 0; i < 5; i++) { const q = seed + i * 1.26, d = A * 0.65 * Math.min(1, ph.after / 0.6) * (0.6 + 0.4 * Math.sin(seed * 3 + i)), up = -26 * Math.sin(Math.min(1, ph.after / 0.7) * Math.PI); ctx.save(); ctx.translate(Math.cos(q) * d, Math.sin(q) * d * 0.55 + up); ctx.rotate(q + ph.after * 4); ctx.globalAlpha = g0 * ph.k; ctx.fillStyle = i % 2 ? "#7fdc8a" : "#4caf50"; ctx.beginPath(); ctx.ellipse(0, 0, 6, 3, 0, 0, TAU); ctx.fill(); ctx.restore(); } } }, // Sky Bolt (scout): leaves kicked up where it lands
      },
      acolyte: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.78, 1.0, P.c1, P.c2, 1.4, 14); ctx.save(); ctx.translate(A * 0.74, -A * 0.22); ctx.rotate(-0.4); R.pkRing(ctx, A * 0.2, P.c2, 0.35, 1.6); ctx.restore(); for (let i = 0; i < 3; i++) { const q = -0.75 + i * 0.3; R.motifDeco(ctx, "sparkle", Math.cos(q) * A * 0.78, Math.sin(q) * A * 0.78, 2.2, "#ffffff", t, q); } }, // Holy Crescent
        bolt: (R, ctx, A, t, P) => { R.pkCore(ctx, A, P.c1, P.c2, "#ffffff", 16); R.pkRing(ctx, A * 1.8, P.c2, 0.4, 2); ctx.fillStyle = P.c2; for (let i = 0; i < 3; i++) { const q = t * 9 + i * 2.1; ctx.beginPath(); ctx.arc(Math.cos(q) * A * 2.1, Math.sin(q) * A * 2.1, 1.5, 0, TAU); ctx.fill(); } }, // Holy Orb
        bomb: (R, ctx, A, t, P) => { R.pkFlask(ctx, A * 0.95, P.c1, "rgba(255,243,196,0.55)", "#8a6a46", 14); ctx.save(); ctx.rotate(t * 2); R.pkRing(ctx, A * 1.7, P.c2, 0.5, 1.5); ctx.restore(); }, // Holy Flask
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1); ctx.strokeStyle = R.hexA(P.c2, 0.55); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(0, 0, r * 0.86, 0, TAU); ctx.stroke(); for (let i = 0; i < 8; i++) { const q = t * 0.4 + (i * TAU) / 8; ctx.save(); ctx.translate(Math.cos(q) * r * 0.93, Math.sin(q) * r * 0.93); ctx.rotate(q); ctx.strokeStyle = P.c2; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.ellipse(0, 0, 6, 2.2, 0, 0, TAU); ctx.stroke(); ctx.restore(); } for (let i = 0; i < 6; i++) { const ph = (t * 0.5 + i * 0.37) % 1, q = i * 2.4 + t * 0.3; ctx.save(); ctx.globalAlpha *= Math.sin(ph * Math.PI); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(Math.cos(q) * r * (1 - ph * 0.6), Math.sin(q) * r * (1 - ph * 0.6), 2, 0, TAU); ctx.fill(); ctx.restore(); } }, // Holy Ward
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420; R.pkLightPillar(ctx, h, 9, P.c1, "#fff8dc", ph, 0); if (ph.lit) { const k = Math.min(1, ph.k * 1.3), g0 = ctx.globalAlpha; R.pkGroundBurst(ctx, A, P.c2, ph.after, seed, { flat: 0.5, spark: P.c1 }); ctx.save(); ctx.globalAlpha = g0 * k; R.pkRays(ctx, A * 0.32, P.c1, 8, 1.9, seed, 2.2); const hr = A * 0.55 + A * 0.25 * ph.after; ctx.strokeStyle = P.c1; ctx.lineWidth = 2; ctx.beginPath(); ctx.ellipse(0, 0, hr, hr * 0.5, 0, 0, TAU); ctx.stroke(); ctx.globalAlpha = g0 * k * 0.7; ctx.lineWidth = 1; ctx.beginPath(); ctx.ellipse(0, 0, A * 0.3, A * 0.15, 0, 0, TAU); ctx.stroke(); ctx.restore(); } }, // Smite: a pillar of light, rays and a halo on the ground
      },
      knight: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.78, 0.9, "#c7d2e6", "#e8c170", 2.2, 10); }, // Greatsword (fallback; bespoke heavySlash is his own)
        bolt: (R, ctx, A, t, P, ang) => { ctx.rotate(ang); ctx.save(); ctx.shadowColor = P.c2; ctx.shadowBlur = 16; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 2.4, 0); ctx.quadraticCurveTo(0, A * 0.95, -A * 1.7, 0); ctx.quadraticCurveTo(0, -A * 0.95, A * 2.4, 0); ctx.fill(); ctx.restore(); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.ellipse(A * 0.2, 0, A * 1.2, A * 0.3, 0, 0, TAU); ctx.fill(); ctx.strokeStyle = P.c2; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(A * 2.4, 0); ctx.quadraticCurveTo(0, A * 0.95, -A * 1.7, 0); ctx.quadraticCurveTo(0, -A * 0.95, A * 2.4, 0); ctx.stroke(); ctx.strokeStyle = P.c2; ctx.lineWidth = 2.2; ctx.beginPath(); ctx.moveTo(-A * 1.1, -A * 0.5); ctx.lineTo(-A * 1.1, A * 0.5); ctx.stroke(); }, // Sword Beam: lance of force with a crossguard glint
        bomb: (R, ctx, A, t, P) => { R.pkIronBomb(ctx, A, "#3a3f4a", P.c2, "#8a94aa", "#cfe4ff", t); }, // Iron Bomb
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c2); for (let i = 0; i < 6; i++) { const q = t * 0.7 + (i * TAU) / 6; ctx.save(); ctx.translate(Math.cos(q) * r, Math.sin(q) * r); ctx.rotate(q + Math.PI / 2); R.pkShield(ctx, 9, "#c7d2e6", P.c2, "#6f7d99"); ctx.restore(); } ctx.save(); ctx.setLineDash([4, 8]); ctx.strokeStyle = R.hexA("#ffffff", 0.35); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, r * 0.8, 0, TAU); ctx.stroke(); ctx.restore(); }, // Warcry: shields ride the ring
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; if (ph.lit && ph.flash > 0) { ctx.save(); ctx.globalAlpha = g0 * ph.flash * 0.7; ctx.translate(0, -26); R.pkShield(ctx, 22, "#c7d2e6", P.c2, "#6f7d99"); ctx.restore(); } R.pkSkyBlade(ctx, h, P.c2, "#ffffff", ph); if (ph.lit) R.pkGroundBurst(ctx, A, P.c2, ph.after, seed, { spark: "#c7d2e6" }); }, // Oath Strike: a sword of light falls point-first and stays planted
      },
      pyromancer: {
        slash: (R, ctx, A, t, P) => { const L = A * 1.05, x0 = -A * 0.2; ctx.lineCap = "round"; ctx.lineJoin = "round"; const lash = (col, w, blur) => { ctx.save(); ctx.strokeStyle = col; ctx.lineWidth = w; if (blur) { ctx.shadowColor = P.c1; ctx.shadowBlur = blur; } ctx.beginPath(); ctx.moveTo(x0, 0); for (let i = 1; i <= 3; i++) { const f = i / 3, x = x0 + L * f, y = Math.sin(f * 6 + t * 20) * A * 0.22 * (1 - f * 0.5); ctx.quadraticCurveTo(x - L / 6, y - A * 0.18 * (i % 2 ? 1 : -1), x, y); } ctx.stroke(); ctx.restore(); }; lash("#5a1e0e", 9); lash(P.c1, 6, 14); lash(P.c2, 3); const ex = x0 + L, ey = Math.sin(6 + t * 20) * A * 0.11; ctx.save(); ctx.translate(ex, ey); R.pkFlames(ctx, A * 0.09, P.c1, P.c2, t, 0); ctx.restore(); ctx.save(); ctx.fillStyle = P.c2; for (let i = 0; i < 5; i++) { const q = t * 9 + i * 1.7; ctx.globalAlpha = 0.8 - i * 0.12; ctx.beginPath(); ctx.arc(ex - 6 + Math.cos(q) * 12, ey - 8 + Math.sin(q) * 9, 1.6 + (i % 2) * 0.8, 0, TAU); ctx.fill(); } ctx.restore(); }, // Flame Whip: a cracking lash of fire
        bolt: (R, ctx, A, t, P, ang) => { ctx.save(); ctx.globalAlpha *= 0.35; ctx.fillStyle = "#3a3a3a"; for (let i = 1; i <= 3; i++) { ctx.beginPath(); ctx.arc(-Math.cos(ang) * A * (0.9 + i * 0.8), -Math.sin(ang) * A * (0.9 + i * 0.8) - i * 2, A * (0.35 + i * 0.18), 0, TAU); ctx.fill(); } ctx.restore(); R.pkFlames(ctx, A * 0.95, P.c1, P.c2, t, t * 2); R.pkCore(ctx, A * 0.72, P.c2, P.c1, "#ffffff", 14); ctx.fillStyle = P.c2; for (let i = 0; i < 3; i++) { const q = t * 11 + i * 2.2; ctx.beginPath(); ctx.arc(Math.cos(q) * A * 1.4, Math.sin(q) * A * 1.4, 1.3, 0, TAU); ctx.fill(); } }, // Fireball
        bomb: (R, ctx, A, t, P) => { R.pkFlames(ctx, A * 0.9, P.c1, P.c2, t, 1.3); ctx.fillStyle = "#2b2b33"; ctx.beginPath(); ctx.arc(0, A * 0.2, A * 0.8, 0, TAU); ctx.fill(); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(A * 0.6, -A * 1.2, A * 0.22 + Math.sin(t * 30) * A * 0.08, 0, TAU); ctx.fill(); }, // Firebomb (fallback; bespoke is his own)
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1); ctx.save(); ctx.strokeStyle = R.hexA(P.c2, 0.7); ctx.lineWidth = 2.5; ctx.beginPath(); for (let i = 0; i <= 48; i++) { const q = (i / 48) * TAU, rr = r + Math.sin(q * 9 + t * 6) * 3; const x = Math.cos(q) * rr, y = Math.sin(q) * rr; i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); } ctx.closePath(); ctx.stroke(); ctx.restore(); for (let i = 0; i < 10; i++) { const q = t * 0.9 + (i * TAU) / 10, fl = 2 + 0.6 * Math.sin(t * 14 + i * 1.9); R.motifDeco(ctx, "flame", Math.cos(q) * r, Math.sin(q) * r, fl, P.c2, t, 0); } }, // Heat Haze: shimmering, flickering rim
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; R.pkFlameStreak(ctx, h, P.c1, P.c2, ph, t, seed); if (ph.lit) { const k = Math.min(1, ph.k * 1.3); R.pkGroundBurst(ctx, A, P.c1, ph.after, seed, { flash: "#ffd166", spark: P.c2 }); ctx.save(); ctx.globalAlpha = g0 * Math.max(0, 1 - ph.after / 0.9) * 0.45; ctx.fillStyle = "#1a0a05"; ctx.beginPath(); ctx.ellipse(0, 2, A * 0.34, A * 0.17, 0, 0, TAU); ctx.fill(); ctx.restore(); ctx.save(); ctx.globalAlpha = g0 * k * 0.9; R.pkFlames(ctx, A * 0.3, P.c1, P.c2, t, seed); ctx.restore(); ctx.save(); ctx.fillStyle = P.c2; for (let i = 0; i < 8; i++) { const q = seed + i * 0.785, d = (10 + 40 * ph.after) * (0.5 + 0.5 * Math.sin(seed * 2 + i * 1.3)); ctx.globalAlpha = g0 * Math.max(0, 1 - ph.after / 0.8) * 0.9; ctx.beginPath(); ctx.arc(Math.cos(q) * d, -34 * ph.after - 30 * ph.after * ph.after + Math.sin(q) * d * 0.4, 1.5 + 1.2 * (Math.sin(t * 18 + i) * 0.5 + 0.5), 0, TAU); ctx.fill(); } ctx.restore(); } }, // Firestorm: a tongue of flame falls, the ground catches, embers rise
      },
      warden: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.7, 0.72, "#8a9a7a", P.c2, 2, 8); ctx.save(); ctx.fillStyle = "#c8bfa8"; for (let i = 0; i < 3; i++) { ctx.globalAlpha = 0.45 - i * 0.1; ctx.beginPath(); ctx.arc(A * 0.7 - i * 6, -A * 0.12 + i * 7, 5 + i * 2, 0, TAU); ctx.fill(); } ctx.restore(); for (const q of [-0.62, -0.22]) { ctx.save(); ctx.translate(Math.cos(q) * A * 0.7, Math.sin(q) * A * 0.7); ctx.rotate(q); R.pkRune(ctx, 7, P.c1, P.c2, t, q); ctx.restore(); } }, // Shield Bash: stone shockwave with dust and rune stones
        bolt: (R, ctx, A, t, P, ang) => { ctx.save(); ctx.fillStyle = "#c8bfa8"; for (let i = 1; i <= 3; i++) { ctx.globalAlpha = 0.35 - i * 0.08; ctx.beginPath(); ctx.arc(-Math.cos(ang) * A * i * 0.9, -Math.sin(ang) * A * i * 0.9, A * 0.3 + i * 0.6, 0, TAU); ctx.fill(); } ctx.restore(); R.pkRock(ctx, A, "#8a9a7a", "#5a6a4a", "#b8c4a8", 1.7, t * 6); ctx.save(); ctx.rotate(t * 6); ctx.strokeStyle = P.c2; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(0, -A * 0.4); ctx.lineTo(0, A * 0.4); ctx.moveTo(-A * 0.25, 0); ctx.lineTo(A * 0.25, A * 0.25); ctx.stroke(); ctx.restore(); }, // Stone: a hurled rune rock
        bomb: (R, ctx, A, t, P) => { R.pkRock(ctx, A * 1.15, "#8a9a7a", "#5a6a4a", "#b8c4a8", 4.2, t * 3); ctx.fillStyle = P.c1; ctx.beginPath(); ctx.ellipse(-A * 0.3, -A * 0.5, A * 0.35, A * 0.18, -0.5, 0, TAU); ctx.fill(); ctx.save(); ctx.rotate(t * 3); ctx.strokeStyle = P.c2; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(A * 0.1, -A * 0.35); ctx.lineTo(A * 0.3, A * 0.3); ctx.stroke(); ctx.restore(); }, // Boulder
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1); ctx.fillStyle = "#6b7a5a"; ctx.strokeStyle = P.c2; ctx.lineWidth = 1.5; for (let i = 0; i < 8; i++) { const q = t * 0.8 + (i * TAU) / 8, sx = Math.cos(q) * r, sy = Math.sin(q) * r * 0.92, fl = 0.5 + 0.5 * Math.sin(t * 6 + i); ctx.save(); ctx.translate(sx, sy); ctx.rotate(q); ctx.beginPath(); ctx.moveTo(-5, 4); ctx.lineTo(-3, -5); ctx.lineTo(3, -6); ctx.lineTo(5, 4); ctx.closePath(); ctx.fill(); ctx.globalAlpha *= 0.4 + 0.6 * fl; ctx.stroke(); ctx.restore(); } }, // Briar Ring (fallback; bespoke stoneAura is his own)
        shield: (R, ctx, r, t, P) => { // Briar Ward (his Bulwark): braided briar with standing stones on the rim; the stones brace outward and the briar flares where something leans on it. No fill.
          const pr = P.press || 0, ev = P.evo || 0, g0 = ctx.globalAlpha;
          ctx.strokeStyle = R.hexA(P.c1, 0.2 + 0.15 * pr); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, r * (ev ? 0.78 : 0.88), 0, TAU); ctx.stroke(); // inner rim
          ctx.lineWidth = 2.5 + 0.5 * pr; ctx.strokeStyle = R.hexA(P.c1, 0.7 + 0.3 * pr);
          for (let k = 0; k < 2 + ev; k++) { ctx.beginPath(); for (let i = 0; i <= 48; i++) { const q = (i / 48) * TAU, rr = r + Math.sin(q * 9 + t * 2.5 + k * 2.1) * (2.5 + 2.5 * pr); const x = Math.cos(q) * rr, y = Math.sin(q) * rr; if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y); } ctx.closePath(); ctx.stroke(); } // the braid
          ctx.fillStyle = R.hexA(P.c2, 0.9); const nT = 18 + 6 * ev; for (let i = 0; i < nT; i++) { const q = (i / nT) * TAU + t * 0.15, L = 6 + 4 * pr + 2 * ev; ctx.save(); ctx.translate(Math.cos(q) * r, Math.sin(q) * r); ctx.rotate(q + Math.PI / 2); ctx.beginPath(); ctx.moveTo(-2.5, 0); ctx.lineTo(0, -L); ctx.lineTo(2.5, 0); ctx.closePath(); ctx.fill(); ctx.restore(); } // thorns
          ctx.fillStyle = "#6b7a5a"; ctx.strokeStyle = P.c2; ctx.lineWidth = 1.5; const nS = 6 + 3 * ev; for (let i = 0; i < nS; i++) { const q = t * 0.35 + (i / nS) * TAU, fl = 0.5 + 0.5 * Math.sin(t * 5 + i); ctx.save(); ctx.translate(Math.cos(q) * r, Math.sin(q) * r * 0.92); ctx.rotate(q + Math.PI / 2); ctx.globalAlpha = g0 * (0.55 + 0.45 * fl); ctx.scale(1.25, 1.25); ctx.beginPath(); ctx.moveTo(-5, 4); ctx.lineTo(-3, -5 - 3 * pr); ctx.lineTo(3, -6 - 3 * pr); ctx.lineTo(5, 4); ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.restore(); } // standing stones, bracing outward under pressure
          if (P.contacts && P.contacts.length) { ctx.strokeStyle = R.hexA(P.c3, 0.55); ctx.lineWidth = 3; for (const c of P.contacts) { ctx.globalAlpha = g0 * (0.35 + 0.6 * c.f); ctx.beginPath(); ctx.arc(0, 0, r + 2, c.a - 0.3, c.a + 0.3); ctx.stroke(); } ctx.globalAlpha = g0; } // where they lean on it
          if (P.shot != null) { ctx.strokeStyle = R.hexA(P.c2, 0.9); ctx.lineWidth = 3.5; ctx.beginPath(); ctx.arc(0, 0, r + 3, P.shot - 0.4, P.shot + 0.4); ctx.stroke(); } // the one shot it is turning, marked on the rim
        },
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; if (!ph.lit) { ctx.save(); ctx.globalAlpha = g0 * Math.max(0.25, ph.down); R.pkZig(ctx, 12, -h, 0, -h + (h - 6) * ph.down, R.hexA(P.c1, 0.8), 2, 0.5, seed); ctx.fillStyle = P.c1; ctx.beginPath(); ctx.arc(0, -h + (h - 6) * ph.down, 2.5, 0, TAU); ctx.fill(); ctx.restore(); return; } // a thin green spark calls them, then the roots erupt
          const grow = Math.min(1, ph.after / 0.3), k = Math.min(1, ph.k * 1.4); R.pkGroundBurst(ctx, A, "#c8bfa8", ph.after, seed, { flash: "#c8bfa8", spark: "#8a6a46", flat: 0.5 });
          ctx.save(); ctx.globalAlpha = g0 * k; ctx.lineCap = "round";
          for (let i = 0; i < 7; i++) { const q = seed + (i * TAU) / 7, ex = Math.cos(q) * A * 0.9 * grow, ey = Math.sin(q) * A * 0.5 * grow, mx = ex * 0.5 - Math.sin(q) * 9, my = ey * 0.5 + Math.cos(q) * 5;
            ctx.strokeStyle = "#5a3b22"; ctx.lineWidth = 6; ctx.beginPath(); ctx.moveTo(0, 0); ctx.quadraticCurveTo(mx, my, ex, ey); ctx.stroke(); ctx.strokeStyle = "#8a5a2b"; ctx.lineWidth = 3; ctx.stroke();
            ctx.fillStyle = "#6b4a2a"; ctx.beginPath(); ctx.moveTo(mx, my); ctx.lineTo(mx + Math.cos(q + 1.2) * 7, my + Math.sin(q + 1.2) * 7); ctx.lineTo(mx + Math.cos(q + 1.9) * 2, my + Math.sin(q + 1.9) * 2); ctx.closePath(); ctx.fill();
            ctx.fillStyle = i % 2 ? P.c1 : "#5aa84a"; for (let j = 1; j <= 2; j++) { const f = 0.45 + 0.25 * j, lx = 2 * (1 - f) * f * mx + f * f * ex, ly = 2 * (1 - f) * f * my + f * f * ey; ctx.save(); ctx.translate(lx, ly); ctx.rotate(q + (j % 2 ? 1 : -1) * 0.9); ctx.beginPath(); ctx.ellipse(5, 0, 6, 2.6, 0, 0, TAU); ctx.fill(); ctx.restore(); } }
          ctx.restore(); }, // Root Strike: thorny roots burst out of the ground, leaves unfurling
      },
      gambler: {
        slash: (R, ctx, A, t, P) => { // Storm Edge: the blade's crescent trail, lightning running out along it, a corona at the tip
          ctx.save(); ctx.rotate(0.5); R.pkCrescent(ctx, A * 0.9, 1.0, "#f4f8ff", P.c1, 1.3, 8);
          R.pkLightning(ctx, Math.cos(-0.88) * A * 0.8, Math.sin(-0.88) * A * 0.8, Math.cos(-0.12) * A * 0.84, Math.sin(-0.12) * A * 0.84, { w: 1.4, seed: 40, t, alpha: 0.95, c: P.c1, c2: P.c1, branches: 1, step: 7 }); // one arc running along the blade trail
          R.pkCorona(ctx, A * 0.95, 0, A * 0.75, t, 77, { n: 3, w: 0.8, alpha: 0.9, c: P.c1, c2: P.c1 }); ctx.restore(); },
        bolt: (R, ctx, A, t, P) => { R.pkPlasma(ctx, 0, 0, A * 0.65, t, 21, P.c1, "#8c7dff", 5); }, // Spark Bolt: a ball of lightning
        bomb: (R, ctx, A, t, P) => { R.pkPlasma(ctx, 0, 0, A * 0.8, t, 33, P.c1, "#8c7dff", 7); }, // Storm Sphere: a ball-lightning grenade
        aura: (R, ctx, r, t, P) => { // Static Field: the rim is where the field ends — ground streamers rise inside it, arcs crawl along it
          R.pkAuraBase(ctx, r, P.c1); const fl = Math.floor(t * 12);
          for (let i = 0; i < 5; i++) { const q = R.lh(i * 7.7 + fl * 1.3) * TAU, x = Math.cos(q) * r * (0.5 + 0.45 * R.lh(i * 3.1 + fl)), y = Math.sin(q) * r * 0.85, hgt = 20 + 16 * R.lh(i * 5.5 + fl); R.pkLightning(ctx, x, y + 16, x + (R.lh(i + fl) - 0.5) * 10, y + 16 - hgt, { w: 1, seed: 80 + i * 5 + fl, t, alpha: 0.85, c: P.c1, c2: P.c1, branches: 1, step: 5, jag: 1.2 }); }
          for (let i = 0; i < 2; i++) { const q0 = R.lh(i * 4.4 + Math.floor(t * 9)) * TAU; R.pkLightning(ctx, Math.cos(q0) * r, Math.sin(q0) * r, Math.cos(q0 + 0.42) * r, Math.sin(q0 + 0.42) * r, { w: 1.2, seed: 95 + i * 7 + Math.floor(t * 9), t, alpha: 0.95, c: P.c1, c2: P.c1, branches: 1, step: 6 }); } },
        strike: (R, ctx, A, t, P, seed, a) => { // Sky Arc: a real cloud-to-ground bolt — a wandering channel stepping down, branches that die out, a blinding flash, a ground shock
          const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha, fl = Math.floor(t * 24), ch = R.lchannel(26, -h, 0, 0, seed + fl * 7.7, { step: 15, jag: 1.15, branches: 4 }), pts = ch.pts;
          let upto = pts.length; if (!ph.lit) upto = Math.max(2, Math.ceil(pts.length * ph.down)); else if (ph.after > 0.3) { const cut = Math.floor((pts.length - 2) * Math.min(1, (ph.after - 0.3) / 0.55)); if (cut > 0) pts.splice(0, cut); }
          const k = ph.lit ? Math.min(1, ph.k * 1.3) : 0.9;
          R.lstroke(ctx, { pts, branches: ch.branches }, (ph.lit ? 3 : 2.2) * (1 + 0.6 * ph.flash), P.c1, "#7f6cff", k, upto, ph.lit ? Math.min(1, ph.k * 1.6) : 0);
          if (!ph.lit) { const hp = pts[upto - 1]; ctx.save(); ctx.fillStyle = "#ffffff"; ctx.globalAlpha = g0 * 0.95; ctx.beginPath(); ctx.arc(hp[0], hp[1], 2.6, 0, TAU); ctx.fill(); ctx.restore(); }
          else { R.pkGroundBurst(ctx, A, P.c1, ph.after, seed, { flash: "#ffffff", spark: P.c2 }); ctx.save(); ctx.globalAlpha = g0 * k; R.pkImpact(ctx, k, t, seed, P.c1); ctx.restore(); } }, // Sky Arc
      },
      tempest: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.8, 1.05, "#ffffff", P.c1, 1.2, 12); ctx.strokeStyle = R.hexA(P.c1, 0.8); ctx.lineWidth = 1.6; for (const [rr, sp] of [[A * 0.5, 1.6], [A * 0.62, -1.1]]) { ctx.beginPath(); ctx.arc(0, 0, rr, -t * sp, -t * sp + 2.2); ctx.stroke(); } ctx.save(); ctx.translate(A * 0.8, 0); R.motifDeco(ctx, "arc", 0, 0, 3, "#ffffff", t, 0); ctx.restore(); }, // Wind Crescent: crescent with trailing swirls
        bolt: (R, ctx, A, t, P) => { R.pkCore(ctx, A, P.c1, "#ffffff", "#ffffff", 16); R.pkRing(ctx, A * 1.4, "#ffffff", 0.45 + 0.2 * Math.sin(t * 4), 1.3); for (let i = 0; i < 2; i++) { const q = t * 7 + i * Math.PI, q2 = q + 0.7; R.pkZig(ctx, Math.cos(q) * A * 1.2, Math.sin(q) * A * 1.2, Math.cos(q2) * A * 1.9, Math.sin(q2) * A * 1.9, "#ffffff", 1.4, 6, i * 3.3 + t * 5); } ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(-A * 0.25, -A * 0.25, A * 0.3, 0, TAU); ctx.fill(); }, // Storm Orb
        bomb: (R, ctx, A, t, P) => { R.pkFlask(ctx, A * 0.95, P.c1, "rgba(210,240,255,0.6)", "#5a4a3a", 12); for (let i = 0; i < 2; i++) { const q = t * 9 + i * 2.6; R.pkZig(ctx, Math.cos(q) * A * 0.4, -A * 0.6 + Math.sin(q) * A * 0.3, Math.cos(q + 1.2) * A * 1.5, Math.sin(q + 1.2) * A * 1.2, "#ffffff", 1.3, 5, q); } }, // Thunder Flask: a storm in a bottle, arcs crackling off the glass
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1); ctx.save(); ctx.lineCap = "round"; for (const [rr, sp, al] of [[0.55, 1.4, 0.8], [0.72, -1.0, 0.6], [0.9, 0.8, 0.45]]) { ctx.strokeStyle = R.hexA("#ffffff", al); ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, r * rr, t * sp, t * sp + 2.4); ctx.stroke(); } ctx.restore(); for (let i = 0; i < 6; i++) { const q = -t * 1.1 + (i * TAU) / 6; R.motifDeco(ctx, "arc", Math.cos(q) * r, Math.sin(q) * r, 2.4, "#ffffff", t, q + Math.PI / 2); } }, // Gale Ward: spiralling wind
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; R.pkSkyBolt(ctx, h, 4.2, P.c1, "#ffffff", seed, ph, t, { forks: 3, jag: 1.1 , cloud: !!P.cloud }); if (ph.lit) { const k = Math.min(1, ph.k * 1.3); R.pkGroundBurst(ctx, A, "#ffffff", ph.after, seed, { spark: P.c1 });
          ctx.save(); ctx.globalAlpha = g0 * k * 0.8; ctx.strokeStyle = P.c1; ctx.lineWidth = 2.5; ctx.lineCap = "round"; for (let i = 0; i < 2; i++) { const q = t * 7 + i * Math.PI, wr = A * (0.55 + 0.3 * ph.after); ctx.beginPath(); ctx.ellipse(0, 0, wr, wr * 0.5, 0, q, q + 1.9); ctx.stroke(); } ctx.restore(); // the wind swirl
          ctx.save(); ctx.strokeStyle = R.hexA("#cfefff", 0.7); ctx.lineWidth = 1.2; ctx.globalAlpha = g0 * k; ctx.beginPath(); for (let i = 0; i < 10; i++) { const rx = ((i * 37 + Math.floor(seed) * 13) % 90) - 45, ry = ((Math.floor(ph.after * 260) + i * 53) % 200) - 160; ctx.moveTo(rx, ry); ctx.lineTo(rx - 3, ry + 12); } ctx.stroke(); ctx.restore(); } }, // Tempest Strike: a forked bolt in a whirl of wind and rain
      },
      reaper: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.8, 1.0, P.c1, P.c2, 1.6, 12); ctx.strokeStyle = "#e8f0e8"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, A * 0.8 - 2, -0.92, -0.06); ctx.stroke(); for (const q of [-0.95, -0.55]) { ctx.save(); ctx.globalAlpha *= 0.8; R.motifDeco(ctx, "wisp", Math.cos(q) * A * 0.72, Math.sin(q) * A * 0.72, 2.4, P.c2, t, 0); ctx.restore(); } }, // Scythe Sweep: steel-edged sickle crescent with trailing wisps
        bolt: (R, ctx, A, t, P, ang) => { ctx.save(); ctx.fillStyle = P.c1; for (let i = 1; i <= 2; i++) { ctx.globalAlpha = 0.35 - i * 0.12; ctx.beginPath(); ctx.arc(-Math.cos(ang) * A * i * 1.1, -Math.sin(ang) * A * i * 1.1, A * (1 - i * 0.3), 0, TAU); ctx.fill(); } ctx.restore(); ctx.save(); ctx.shadowColor = P.c1; ctx.shadowBlur = 12; R.pkSkull(ctx, A * 0.9, "#f4f4f4", "#1a2a1a"); ctx.restore(); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(-A * 0.32, -A * 0.32, A * 0.14, 0, TAU); ctx.arc(A * 0.32, -A * 0.32, A * 0.14, 0, TAU); ctx.fill(); }, // Wraith Bolt: a glowing skull
        bomb: (R, ctx, A, t, P) => { R.pkSkull(ctx, A * 0.95, "#e8e8dc", "#1a1a22"); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(-A * 0.34, -A * 0.33, A * 0.14, 0, TAU); ctx.arc(A * 0.34, -A * 0.33, A * 0.14, 0, TAU); ctx.fill(); ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(0, -A * 1.1); ctx.quadraticCurveTo(A * 0.3, -A * 1.5, A * 0.7, -A * 1.45); ctx.stroke(); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(A * 0.75, -A * 1.5, A * 0.2 + Math.sin(t * 30) * A * 0.08, 0, TAU); ctx.fill(); }, // Skull Bomb
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1, R.hexA("#061406", 0.22)); for (let i = 0; i < 6; i++) { const q = t * 0.5 + (i * TAU) / 6; ctx.save(); ctx.translate(Math.cos(q) * r, Math.sin(q) * r); ctx.rotate(Math.sin(t * 2 + i) * 0.25); R.pkSkull(ctx, 5, "#e8e8dc", "#1a2a1a"); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(-1.7, -1.1, 0.8, 0, TAU); ctx.arc(1.7, -1.1, 0.8, 0, TAU); ctx.fill(); ctx.restore(); } for (let i = 0; i < 5; i++) { const ph = (t * 0.4 + i * 0.37) % 1, q = i * 2.4 + t * 0.25; ctx.save(); ctx.globalAlpha *= Math.sin(ph * Math.PI); R.motifDeco(ctx, "wisp", Math.cos(q) * r * (1 - ph * 0.7), Math.sin(q) * r * (1 - ph * 0.7), 2.4, P.c2, t, 0); ctx.restore(); } }, // Dread Aura
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; R.pkSkyBolt(ctx, h, 2.6, P.c1, "#e8ffe0", seed, ph, t, { wave: true, slant: 10, glow: P.c2 , cloud: !!P.cloud }); if (ph.lit) { const k = Math.min(1, ph.k * 1.3); R.pkGroundBurst(ctx, A, P.c2, ph.after, seed, { flash: "#e8ffe0", spark: P.c1, flat: 0.5 });
          ctx.save(); ctx.globalAlpha = g0 * k * 0.5; ctx.strokeStyle = P.c1; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.ellipse(0, 0, A * (0.35 + 0.6 * ph.after), A * (0.35 + 0.6 * ph.after) * 0.45, 0, 0, TAU); ctx.stroke(); ctx.restore(); // the pale ring of mist spreading
          ctx.save(); ctx.globalAlpha = g0 * k * 0.9; ctx.translate(0, -22 - 34 * ph.after); R.motifDeco(ctx, "wisp", 0, 0, 4, P.c1, t, 0); ctx.restore(); } }, // Pale Strike: a spectral wavy bolt; a wisp rises off the mist
      },
      tinkerer: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.78, 0.9, "#c7d2e6", P.c1, 1.4, 8); ctx.save(); ctx.translate(A * 0.78, 0); ctx.rotate(t * 14); R.pkGear(ctx, 7, P.c1, "#3a2d14", 6); ctx.restore(); for (let i = 0; i < 4; i++) { const q = -0.25 + i * 0.2 + Math.sin(t * 20 + i) * 0.1; R.pkSpark(ctx, Math.cos(q) * A * 0.8, Math.sin(q) * A * 0.8, 9 + (i % 2) * 5, q + 0.9, i % 2 ? "#ffffff" : P.c2, 1.5); } }, // Wrench Arc: steel arc, spinning gear, sparks
        bolt: (R, ctx, A, t, P) => { ctx.save(); ctx.rotate(t * 14); R.pkGear(ctx, A * 1.1, P.c1, "#3a2d14", 8); ctx.restore(); ctx.strokeStyle = "#8a6a2a"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(0, 0, A * 0.5, 0, TAU); ctx.stroke(); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(0, 0, A * 0.16, 0, TAU); ctx.fill(); for (let i = 0; i < 3; i++) { const q = Math.PI + (i - 1) * 0.5 + Math.sin(t * 15 + i) * 0.2; R.pkSpark(ctx, Math.cos(q) * A * 1.2, Math.sin(q) * A * 1.2, 7, q, i % 2 ? "#ffffff" : P.c2, 1.4); } }, // Cog Shot: a spinning brass gear throwing sparks
        bomb: (R, ctx, A, t, P) => { ctx.fillStyle = "#2b2b33"; ctx.beginPath(); ctx.arc(0, A * 0.1, A * 0.85, 0, TAU); ctx.fill(); ctx.save(); ctx.translate(A * 0.35, -A * 0.35); ctx.rotate(t * 6); R.pkGear(ctx, A * 0.6, P.c1, "#3a2d14", 6); ctx.restore(); ctx.strokeStyle = "#8b5a2b"; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(-A * 0.3, -A * 0.75); ctx.quadraticCurveTo(-A * 0.6, -A * 1.3, -A * 0.95, -A * 1.2); ctx.stroke(); ctx.fillStyle = P.c2; ctx.beginPath(); ctx.arc(-A, -A * 1.25, A * 0.2 + Math.sin(t * 30) * A * 0.08, 0, TAU); ctx.fill(); }, // Gear Bomb (fallback; bespoke gearbomb is his own)
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1); for (let i = 0; i < 6; i++) { const q = t * 0.6 + (i * TAU) / 6; ctx.save(); ctx.translate(Math.cos(q) * r, Math.sin(q) * r); ctx.rotate(t * (i % 2 ? 3 : -3) + i); R.pkGear(ctx, 6, P.c1, "#3a2d14", 6); ctx.restore(); } ctx.fillStyle = P.c2; for (let i = 0; i < 8; i++) { const q = -t * 0.6 + (i * TAU) / 8 + 0.3; ctx.beginPath(); ctx.arc(Math.cos(q) * r, Math.sin(q) * r, 1.4, 0, TAU); ctx.fill(); } for (let i = 0; i < 6; i++) { const ph = (t * 0.7 + i * 0.41) % 1, q = i * 1.9 + 0.5; ctx.save(); ctx.globalAlpha *= Math.sin(ph * Math.PI) * 0.5; ctx.fillStyle = "#dfe6f5"; ctx.beginPath(); ctx.arc(Math.cos(q) * r * 0.95, Math.sin(q) * r * 0.95 - ph * 22, 4 + ph * 5, 0, TAU); ctx.fill(); ctx.restore(); } }, // Steam Field: gears, rivets and rising steam
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; R.pkSkyBolt(ctx, h, 3.4, P.c2, "#ffffff", seed, ph, t, { forks: 2, jag: 1.7 , cloud: !!P.cloud }); if (ph.lit) { const k = Math.min(1, ph.k * 1.3); R.pkGroundBurst(ctx, A, P.c2, ph.after, seed, { spark: P.c1 }); ctx.save(); ctx.globalAlpha = g0 * k;
          ctx.save(); ctx.translate(0, -4); ctx.rotate(seed + t * 9); R.pkGear(ctx, 9, P.c1, "#3a2d14", 7); ctx.restore(); // the gear the arcs crackle off
          for (let i = 0; i < 8; i++) { const q = seed + i * 0.785 + Math.sin(t * 30 + i) * 0.1, d0 = 11, d1 = 16 + 28 * Math.min(1, ph.after / 0.4) * (0.6 + 0.4 * Math.sin(seed * 3 + i * 2.1)); R.pkZig(ctx, Math.cos(q) * d0, -4 + Math.sin(q) * d0 * 0.6, Math.cos(q) * d1, -4 + Math.sin(q) * d1 * 0.6, i % 2 ? "#ffffff" : P.c2, 1.4, 1, seed + i); }
          ctx.restore(); } }, // Tesla Strike: a crackling bolt, arcs off a spinning brass gear
      },
      sunpriest: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.78, 1.0, P.c1, P.c2, 1.4, 14); ctx.save(); ctx.translate(A * 0.72, -A * 0.15); ctx.rotate(-0.3); R.pkRays(ctx, 4, P.c2, 8, 1.8, t * 2, 1.8); ctx.restore(); }, // Sun Crescent
        bolt: (R, ctx, A, t, P) => { R.pkRays(ctx, A, P.c2, 8, 1.9, t * 2, 2.2); R.pkCore(ctx, A * 0.9, P.c1, P.c2, "#ffffff", 14); }, // Sunburst (fallback; bespoke is his own)
        bomb: (R, ctx, A, t, P) => { ctx.save(); ctx.globalAlpha *= 0.6; ctx.rotate(t * 2); R.pkRays(ctx, A * 1.1, P.c2, 6, 1.5, 0, 1.6); ctx.restore(); R.pkFlask(ctx, A * 0.95, P.c2, "rgba(255,250,230,0.55)", "#8a6a46", 14); }, // Sun Flask
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1); for (let i = 0; i < 12; i++) { const q = t * 0.4 + (i * TAU) / 12; R.pkSpark(ctx, Math.cos(q) * r, Math.sin(q) * r, 7 + Math.sin(t * 5 + i) * 2, q, P.c2, 1.6); } for (let i = 0; i < 6; i++) { const ph = (t * 0.45 + i * 0.37) % 1, q = i * 2.4 + t * 0.3; ctx.save(); ctx.globalAlpha *= Math.sin(ph * Math.PI); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(Math.cos(q) * r * (1 - ph * 0.6), Math.sin(q) * r * (1 - ph * 0.6), 2, 0, TAU); ctx.fill(); ctx.restore(); } }, // Glow Ward
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; R.pkLightPillar(ctx, h, 13, P.c1, "#ffffff", ph, 0); if (ph.lit) { const k = Math.min(1, ph.k * 1.3); R.pkGroundBurst(ctx, A, P.c2, ph.after, seed, { flash: "#ffffff", spark: P.c2, flat: 0.5 }); ctx.save(); ctx.globalAlpha = g0 * k; ctx.save(); ctx.rotate(t * 0.8); R.pkRays(ctx, A * 0.34, P.c2, 12, 2.1, seed, 2.4); ctx.restore();
          ctx.strokeStyle = P.c2; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.ellipse(0, 0, A * 0.62, A * 0.31, 0, 0, TAU); ctx.stroke(); ctx.globalAlpha = g0 * k * 0.7; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.ellipse(0, 0, A * 0.45, A * 0.22, 0, 0, TAU); ctx.stroke(); ctx.globalAlpha = g0 * k; ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, 0, A * 0.12 + 3 * Math.sin(t * 14), 0, TAU); ctx.fill(); ctx.restore(); } }, // Judgement: a wide pillar of sunlight, a double halo and twelve rays
      },
      dawnbringer: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.78, 1.0, P.c1, "#ffffff", 1.4, 12); R.pkStar(ctx, 5, "#ffffff", 4, 0.4); }, // Dawnblade (fallback; bespoke dawnSlash is his own)
        bolt: (R, ctx, A, t, P, ang) => { ctx.rotate(ang); ctx.save(); ctx.shadowColor = P.c1; ctx.shadowBlur = 16; ctx.fillStyle = P.c1; ctx.beginPath(); ctx.moveTo(A * 2.6, 0); ctx.quadraticCurveTo(0, A * 0.85, -A * 1.6, 0); ctx.quadraticCurveTo(0, -A * 0.85, A * 2.6, 0); ctx.fill(); ctx.restore(); ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.ellipse(A * 0.3, 0, A * 1.2, A * 0.25, 0, 0, TAU); ctx.fill(); ctx.save(); ctx.translate(A * 2.0, 0); ctx.rotate(t * 4); R.pkStar(ctx, A * 0.7, "#ffffff", 4, 0.35); ctx.restore(); }, // Dawn Beam: a golden lance with a star at its tip
        bomb: (R, ctx, A, t, P) => { ctx.save(); ctx.rotate(t * 3); R.pkRays(ctx, A * 0.9, P.c2, 10, 1.7, 0, 2.2); ctx.restore(); R.pkCore(ctx, A * 0.8, P.c1, P.c2, "#ffffff", 16); }, // Solar Bomb: a captive sun
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1); for (let i = 0; i < 8; i++) { const q = t * 0.5 + (i * TAU) / 8; ctx.save(); ctx.translate(Math.cos(q) * r, Math.sin(q) * r); ctx.rotate(t * 2); R.pkStar(ctx, 5, "#ffffff", 4, 0.4); ctx.restore(); } ctx.strokeStyle = R.hexA("#ffffff", 0.35); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(0, 0, r * 0.85, 0, TAU); ctx.stroke(); }, // Dawn Ward
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; R.pkLightPillar(ctx, h, 6, P.c1, "#ffffff", ph, 70); if (ph.lit) { const k = Math.min(1, ph.k * 1.3); R.pkGroundBurst(ctx, A, P.c1, ph.after, seed, { flash: "#ffffff", spark: "#ffffff" }); ctx.save(); ctx.globalAlpha = g0 * k; ctx.save(); ctx.rotate(seed + t * 2); R.pkStar(ctx, 11 + 18 * k, "#ffffff", 4, 0.3); ctx.restore(); ctx.save(); ctx.globalAlpha = g0 * k * 0.8; ctx.rotate(-t * 1.5); R.pkRays(ctx, A * 0.3, P.c1, 8, 2.0, seed, 1.8); ctx.restore(); ctx.restore(); } }, // Sun Strike: a slanted spear of sunlight and a four-point star
      },
      voidwalker: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.78, 1.0, "#2a1048", P.c1, 1.2, 14); ctx.strokeStyle = P.c1; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, A * 0.78 - 1, -0.9, -0.08); ctx.stroke(); for (const q of [-0.9, -0.1]) { ctx.save(); ctx.translate(Math.cos(q) * A * 0.78, Math.sin(q) * A * 0.78); ctx.rotate(t * 3); R.pkStar(ctx, 4, P.c1, 4, 0.35); ctx.restore(); } }, // Void Crescent
        bolt: (R, ctx, A, t, P) => { ctx.save(); ctx.shadowColor = P.c1; ctx.shadowBlur = 16; ctx.fillStyle = "#0b0618"; ctx.beginPath(); ctx.arc(0, 0, A, 0, TAU); ctx.fill(); ctx.restore(); ctx.save(); ctx.rotate(t * 3); R.pkStar(ctx, A * 0.9, P.c1, 5, 0.45); ctx.restore(); ctx.fillStyle = "#0b0618"; ctx.beginPath(); ctx.arc(0, 0, A * 0.5, 0, TAU); ctx.fill(); R.pkRing(ctx, A * 1.7, P.c2, 0.35, 2); }, // Void Orb (fallback; bespoke voidStar is his own)
        bomb: (R, ctx, A, t, P) => { R.pkFlask(ctx, A * 0.95, "#2a1048", "rgba(200,170,255,0.45)", "#3a2a5a", 14); ctx.save(); ctx.rotate(t * 3); R.pkStar(ctx, A * 0.35, P.c1, 4, 0.35); ctx.restore(); ctx.save(); ctx.rotate(-t * 2); R.pkRing(ctx, A * 1.6, P.c1, 0.45, 1.4); ctx.restore(); }, // Void Flask: a bottled event horizon
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1, R.hexA("#0b0618", 0.28)); ctx.save(); ctx.rotate(-t * 0.7); ctx.strokeStyle = R.hexA(P.c2, 0.8); ctx.lineWidth = 1.6; ctx.beginPath(); ctx.ellipse(0, 0, r * 0.98, r * 0.5, 0, 0, TAU); ctx.stroke(); ctx.restore(); for (let i = 0; i < 8; i++) { const q = t * 0.5 + (i * TAU) / 8; ctx.save(); ctx.translate(Math.cos(q) * r, Math.sin(q) * r); ctx.rotate(t * 2); R.pkStar(ctx, 3.5, P.c2, 4, 0.35); ctx.restore(); } }, // Void Ward
        strike: (R, ctx, A, t, P, seed, a) => { R.pkImplode(ctx, P.h || 420, P.c1, P.c2, R.strikePhase(a), t, seed, A); }, // Collapse: the void tears open, then everything is pulled in
      },
      slimeking: {
        slash: (R, ctx, A, t, P) => { R.pkCrescent(ctx, A * 0.75, 1.0, P.c1, P.c2, 1.6, 8); ctx.fillStyle = P.c1; for (const [q, rr] of [[-0.2, 0.75], [-0.5, 0.75], [-0.8, 0.72]]) { ctx.beginPath(); ctx.arc(Math.cos(q) * A * rr, Math.sin(q) * A * rr + 6 + Math.sin(t * 8 + q * 5) * 2, 4 + Math.sin(q * 7) * 1.5, 0, TAU); ctx.fill(); } ctx.fillStyle = P.c2; for (let i = 0; i < 4; i++) { const q = -0.75 + i * 0.22; ctx.beginPath(); ctx.arc(Math.cos(q) * A * 0.95, Math.sin(q) * A * 0.95 - 4, 2, 0, TAU); ctx.fill(); } }, // Goo Splash: a splash of slime with dripping blobs
        bolt: (R, ctx, A, t, P, ang) => { ctx.save(); ctx.fillStyle = P.c1; for (let i = 1; i <= 2; i++) { ctx.globalAlpha = 0.6 - i * 0.2; ctx.beginPath(); ctx.arc(-Math.cos(ang) * A * i * 1.2, -Math.sin(ang) * A * i * 1.2, A * (0.5 - i * 0.15), 0, TAU); ctx.fill(); } ctx.restore(); R.pkGoo(ctx, A, P.c1, P.c2, t, 0.3); ctx.fillStyle = "#1f6b1f"; ctx.beginPath(); ctx.arc(-A * 0.3, -A * 0.1, A * 0.16, 0, TAU); ctx.arc(A * 0.3, -A * 0.1, A * 0.16, 0, TAU); ctx.fill(); }, // Goo Orb: a blob with eyes
        bomb: (R, ctx, A, t, P) => { R.pkGoo(ctx, A, P.c1, P.c2, t, 0.7); ctx.fillStyle = P.c1; ctx.beginPath(); ctx.arc(A * 0.75, A * 0.55, A * 0.36, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.arc(-A * 0.75, A * 0.65, A * 0.27, 0, TAU); ctx.fill(); ctx.fillStyle = "#1f6b1f"; ctx.beginPath(); ctx.arc(-A * 0.3, -A * 0.1, A * 0.16, 0, TAU); ctx.arc(A * 0.3, -A * 0.1, A * 0.16, 0, TAU); ctx.fill(); }, // Goo Bomb
        aura: (R, ctx, r, t, P) => { R.pkAuraBase(ctx, r, P.c1); ctx.save(); ctx.strokeStyle = R.hexA(P.c2, 0.7); ctx.lineWidth = 5; ctx.beginPath(); for (let i = 0; i <= 48; i++) { const q = (i / 48) * TAU, rr = r + Math.sin(q * 6 + t * 4) * 3; const x = Math.cos(q) * rr, y = Math.sin(q) * rr; i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); } ctx.closePath(); ctx.stroke(); ctx.fillStyle = R.hexA(P.c2, 0.75); for (let i = 0; i < 9; i++) { const ph = (t * 0.6 + i * 0.37) % 1, q = i * 2.4 + Math.sin(t + i) * 0.4, rr = r * (0.15 + 0.75 * ((i * 0.61) % 1)), br = 2 + 3 * Math.sin(ph * Math.PI); ctx.globalAlpha = Math.sin(ph * Math.PI); ctx.beginPath(); ctx.arc(Math.cos(q) * rr, Math.sin(q) * rr, br, 0, TAU); ctx.fill(); } ctx.restore(); }, // Goo Aura (fallback; bespoke gooAura is his own)
        strike: (R, ctx, A, t, P, seed, a) => { const ph = R.strikePhase(a), h = P.h || 420, g0 = ctx.globalAlpha; if (!ph.lit) { R.pkSlimeDrop(ctx, h, P.c1, P.c2, ph, t, seed); return; } const k = Math.min(1, ph.k * 1.3);
          ctx.save(); ctx.globalAlpha = g0 * k; R.pkGoo(ctx, A * 0.2 + 8 * Math.min(1, ph.after / 0.15), P.c1, P.c2, t, seed); ctx.restore(); // the splat
          const sr = A * 0.3 + A * 0.55 * Math.min(1, ph.after / 0.5); ctx.save(); ctx.strokeStyle = P.c2; ctx.lineWidth = 3 * k + 1; ctx.globalAlpha = g0 * k; ctx.beginPath(); ctx.ellipse(0, 4, sr, sr * 0.5, 0, 0, TAU); ctx.stroke(); ctx.restore();
          ctx.save(); ctx.fillStyle = P.c1; for (let i = 0; i < 7; i++) { const q = seed + (i * TAU) / 7, d = A * 0.6 * Math.min(1, ph.after / 0.5), hop = -34 * Math.sin(Math.min(1, ph.after / 0.6) * Math.PI) * (0.5 + 0.5 * Math.sin(seed + i)); ctx.globalAlpha = g0 * k; ctx.beginPath(); ctx.arc(Math.cos(q) * d, 4 + Math.sin(q) * d * 0.5 + hop + 40 * ph.after * ph.after, 2.5 + 1.5 * (Math.sin(seed * 2 + i) * 0.5 + 0.5), 0, TAU); ctx.fill(); } ctx.restore(); }, // Slime Strike: a glob of slime falls from the sky and splats
      },
    },
    // Draw a hero-themed projectile part. kind: "orbit" | "knife" | "arrow" | "slash" | "bolt" | "bomb" | "aura" | "strike".
    // Returns false when the hero has no drawer for that kind. Extra args (orb index/count, heading, strike seed/alpha) pass through.
    heroProj(ctx, kind, hero, A, t, P, ...rest) {
      const K = this.HERO_KIT[hero]; if (!K || !K[kind]) return false;
      K[kind](this, ctx, kind === "knife" || kind === "arrow" ? A * 1.35 : A, t, P, ...rest); return true; // daggers/arrows draw 1.35× (hitbox unchanged) so the motif reads at phone scale
    },
    hexA(hex, a) {
      const h = hex.replace("#", ""); const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
      return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
    },
  });
  for (const id in OMR.Render.HERO_KIT_MORE) Object.assign(OMR.Render.HERO_KIT[id], OMR.Render.HERO_KIT_MORE[id]); // sword/bolt/bomb/aura/lightning join orbit/knife/arrow
})();
