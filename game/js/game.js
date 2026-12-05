/* =====================================================================
   ONE MORE RUN — game.js
   Run state, weapons, enemies, spawner, collisions, level-ups, chests, results.
   Fixed-step update driven by main.js. Rendering lives in render.js, DOM in ui.js.
   ===================================================================== */
(function () {
  const OMR = window.OMR, C = OMR.CONFIG, TAU = Math.PI * 2;
  const G = (OMR.Game = {
    state: "idle", // idle | playing | levelup | paused | dying | dawn | results
    mode: "normal", endless: false, won: false,
    time: 0, kills: 0, level: 1, xp: 0, xpNeed: 10, coins: 0, bossKills: 0, chestsOpened: 0, damageDealt: 0,
    player: null, charId: "rookie",
    enemies: [], projs: [], eprojs: [], gems: [], drops: [], parts: [], texts: [], zones: [], minions: [],
    weapons: [], passives: {}, stats: null, rng: Math.random, seed: 0,
    spawnT: {}, waveIdx: 0, eventIdx: 0, deathT: 30,
    shake: 0, flash: 0, flashColor: "#fff", hurtFlash: 0, hitStop: 0, slowT: 0, dyingT: 0,
    pendingLevels: 0, rerolls: 0, revives: 0, revivedThisRun: false, doubledThisRun: false,
    boss: null, combo: 0, comboT: 0, lowHp: false, heartT: 0, eid: 0,
    view: { w: 1000, h: 700 }, CELL: 80, grid: new Map(),
    currentOptions: null, lastResult: null, prevBest: 0, runAchievements: [],
    firstKillAt: null, firstLevelAt: null,

    // ------------------------------------------------------------------ helpers
    defOf(id) { return OMR.WEAPONS[id] || OMR.EVOLUTIONS[id]; },
    hasWeapon(id) { return this.weapons.some((w) => w.id === id); },
    hand0() { return { since: 9, cd: 0, cdT: 1, alt: 0, w: null, aim: 0 }; },
    // a weapon fired → its hand restarts its motion toward `aim` (which hand / which motion comes from the hero's kit, see OMR.KIT)
    pulseHand(hand, w, st, aim) { const h = this.hands && this.hands[hand]; if (!h) return; h.since = 0; h.alt ^= 1; h.w = w; h.cdT = (st && st.cd) || 1; if (Number.isFinite(aim)) h.aim = aim; },
    mainWeapon() { return this.weapons.find((w) => w.id === this.startWeaponId || (this.startWeaponEvo && w.id === this.startWeaponEvo)) || null; },
    // the weapon currently carried in the free hand: the hero's starting weapon if its kit says hand:"off" (it keeps its hand),
    // otherwise the first owned weapon (by OMR.OFF_PRIORITY) whose kit entry is hand:"off"
    offWeapon() {
      const own = this.mainWeapon(); if (own) { const k = OMR.kitFor(this.heroId, own); if (k && k.hand === "off") return own; }
      for (const id of OMR.OFF_PRIORITY) { const w = this.weapons.find((q) => q.stats && (OMR.KIND_ID[q.stats.kind] || q.id) === id); if (!w) continue; const k = OMR.kitFor(this.heroId, w); if (k && k.hand === "off") return w; }
      return null;
    },
    makeWeapon(id) { return { id, level: 1, cd: 0.4, angle: this.rng() * TAU, stats: null, hitCds: new Map() }; },
    spawnDistance() { return Math.hypot(this.view.w, this.view.h) / 2 + 80; },
    minionFor(t) { return t > 300 ? "skeleton" : t > 120 ? "bat" : "slime"; },
    // Just outside the visible rectangle along `ang` (+ margin) — where regular spawns appear. The circumscribed circle
    // (spawnDistance) is far outside a wide screen's short sides, so slow slimes took ~11 s to walk in; from the edge it is ~6–8 s.
    edgeDistance(ang) {
      const c = Math.abs(Math.cos(ang)), s = Math.abs(Math.sin(ang)), hw = this.view.w / 2 + 70, hh = this.view.h / 2 + 70;
      return Math.min(c > 1e-6 ? hw / c : 1e9, s > 1e-6 ? hh / s : 1e9);
    },
    nearestEnemy(x, y, maxD) {
      let best = null, bd = maxD * maxD;
      for (const e of this.enemies) { if (e.dead) continue; const dx = e.x - x, dy = e.y - y, d = dx * dx + dy * dy; if (d < bd) { bd = d; best = e; } }
      return best;
    },
    randomEnemyOnScreen() {
      const p = this.player, hw = this.view.w / 2 + 40, hh = this.view.h / 2 + 40, list = [];
      for (const e of this.enemies) { if (e.dead) continue; if (Math.abs(e.x - p.x) < hw && Math.abs(e.y - p.y) < hh) list.push(e); }
      return list.length ? list[(this.rng() * list.length) | 0] : null;
    },
    // the on-screen enemy (within `maxD` of the hero) with the most neighbours within `rad` (elites count triple), ties
    // going to the nearer one: where a Stasis bubble or a Cyclone belongs — the crowd that is actually on you, not a
    // fresh spawn group at the screen edge
    crowdPoint(rad, maxD) {
      const p = this.player, hw = this.view.w / 2, hh = this.view.h / 2, list = [], md2 = (maxD || 1e9) * (maxD || 1e9);
      for (const e of this.enemies) if (!e.dead && Math.abs(e.x - p.x) < hw && Math.abs(e.y - p.y) < hh) { const dx = e.x - p.x, dy = e.y - p.y; if (dx * dx + dy * dy < md2) list.push(e); }
      if (!list.length) return null;
      const r2 = rad * rad; let best = list[0], bn = -1e9;
      for (const e of list) { let n = 0; for (const o of list) { if (o === e) continue; const dx = o.x - e.x, dy = o.y - e.y; if (dx * dx + dy * dy < r2) n += o.elite ? 3 : 1; } const score = n - Math.hypot(e.x - p.x, e.y - p.y) / 400; if (score > bn) { bn = score; best = e; } }
      return best;
    },
    // Choir: the cantors hover round the staff bowl (hero-local ring, so they read as "his" wherever he walks)
    wispPositions(w) {
      const p = this.player, st = w.stats, n = st.count, out = [], t = this.time * 1.3;
      for (let i = 0; i < n; i++) { const a = t + (i / n) * TAU; out.push({ x: p.x + Math.cos(a) * 30, y: p.y - 54 + Math.sin(a) * 4 }); }
      return out;
    },
    choirTick(w, dt) {
      const st = w.stats;
      if (!w.wisps || w.wisps.length !== st.count) { const old = w.wisps || []; w.wisps = Array.from({ length: st.count }, (_, i) => old[i] || { cd: i * 0.3, flash: 0 }); } // new cantors join staggered
      for (const ws of w.wisps) ws.flash -= dt;
      if (w.cd > 0) return; // the choir gathers (and re-gathers when it grows) after a beat
      const fireCd = Math.max(0.2, (st.fireCd || 0.9) * this.stats.cdMul), pos = this.wispPositions(w), sk = this.isMainWeapon(w) ? this.attackSkin : null, HS = this.heroStyle();
      for (let i = 0; i < w.wisps.length; i++) {
        const ws = w.wisps[i]; ws.cd -= dt; if (ws.cd > 0) continue;
        const q = pos[i], tgt = this.nearestEnemy(q.x, q.y, 520); if (!tgt) { ws.cd = 0.15; continue; }
        ws.cd = fireCd * (0.85 + 0.3 * this.rng()); ws.flash = 0.22;
        const ang = Math.atan2(tgt.y - q.y, tgt.x - q.x) + (this.rng() - 0.5) * 0.25;
        this.mkProj({ type: "bolt", skin: sk ? sk.skin : "g_summon", style: HS.style, pal: HS.pal, motif: HS.motif, wcol: st.color, x: q.x, y: q.y, vx: Math.cos(ang) * st.speed, vy: Math.sin(ang) * st.speed,
          dmg: st.dmg, area: st.area, pierce: st.pierce, life: st.life, knock: st.knock, color: HS.pal[0], trail: HS.pal[1], homing: st.homing, healKill: st.healKill || 0, wisp: true });
        if (i === 0) { const kit = OMR.kitFor(this.heroId, w); if (kit) this.pulseHand(kit.hand, w, { cd: fireCd }, Math.atan2(tgt.y - this.player.y, tgt.x - this.player.x)); OMR.Audio.play("zap", { soft: true }); }
      }
    },

    // ------------------------------------------------------------------ run lifecycle
    startRun(mode, charId) {
      mode = mode || "normal";
      OMR.Audio.resumeMusic(); OMR.Audio.setIntensity(1); OMR.Audio.setDucked(false); // a fresh run: score back, night-watch level
      const S = OMR.Save.data;
      charId = charId || S.char || "rookie";
      if (!OMR.CHARACTERS[charId] || !S.unlocked.includes(charId)) charId = "rookie";
      this.mode = mode; this.charId = charId; this.endless = false; this.won = false;
      this.time = 0; this.kills = 0; this.level = 1; this.xp = 0; this.xpNeed = C.xpNeed(1); this.coins = 0; this.bossKills = 0;
      this.chestsOpened = 0; this.damageDealt = 0;
      this.enemies = []; this.projs = []; this.eprojs = []; this.gems = []; this.drops = []; this.parts = []; this.texts = []; this.zones = []; this.fields = []; this.hazards = []; this.ward = null; this.minions = [];
      this.weapons = []; this.passives = {}; this.spawnT = {}; this.waveIdx = 0; this.eventIdx = 0; this.deathT = 30;
      this.shake = 0; this.flash = 0; this.hurtFlash = 0; this.hitStop = 0; this.slowT = 0; this.dyingT = 0;
      this.pendingLevels = 0; this.revivedThisRun = false; this.doubledThisRun = false; this.boss = null; this.combo = 0; this.comboT = 0;
      this.lowHp = false; this.heartT = 0; this.currentOptions = null; this.lastResult = null; this.runAchievements = [];
      this.firstKillAt = null; this.firstLevelAt = null; this.grid.clear();
      this.seed = mode === "daily" ? OMR.dailySeed() : OMR.randomSeed();
      this.rng = OMR.RNG(this.seed);
      this.prevBest = S.best.time || 0;
      if (OMR.Director) OMR.Director.reset({ runIndex: S.totals.runs || 0, prevBest: this.prevBest });
      this.deathNearMiss = false; this.deathWindow = false;
      const ch = OMR.CHARACTERS[charId];
      this.look = ch.look; this.attackT = 0; this.attackAim = 0; this.attackSkin = OMR.ATTACK[charId] || OMR.ATTACK.rookie; this.heroId = charId;
      this.hands = { main: this.hand0(), off: this.hand0() }; // per-hand motion clocks (see Render.armPose): since = s since that hand's weapon fired, cd = s until it can fire again, aim = where its last attack went
      this.faceHold = 0; // directional attacks turn the hero toward the target; movement only re-steers facing once this runs out
      this.player = { x: 0, y: 0, r: C.PLAYER.radius, hp: 100, maxHp: 100, dirX: 1, dirY: 0, face: 1, walk: 0, moving: false, hurtT: 0, invuln: 0, iframes: 0 };
      this.weapons.push(this.makeWeapon(ch.weapon));
      this.startWeaponId = ch.weapon; this.startWeaponEvo = (OMR.WEAPONS[ch.weapon].evo || {}).id || null; // evolved main weapon keeps the hero's attack skin
      OMR.Save.discover("weapons", ch.weapon);
      if (ch.extra) { this.weapons.push(this.makeWeapon(ch.extra)); OMR.Save.discover("weapons", ch.extra); }
      this.computeStats();
      this.player.hp = this.player.maxHp;
      this.revives = this.stats.revival;
      this.rerolls = this.stats.rerolls || 1;
      this.state = "playing";
      OMR.SDK.gameplayStart();
      OMR.UI.onRunStart(this);
      // Opening moment: slimes already close, so the first kill lands ≈2s and the first level-up ≈10s; a second wave
      // (EVENTS t=5) and the edge-spawned trickle keep the screen busy right after the first ring falls.
      for (let i = 0; i < 14; i++) this.spawnEnemy("slime", { dist: 110 + (i % 5) * 55, force: true });
    },

    pause() {
      if (this.state !== "playing" && this.state !== "levelup") return;
      this._pausedFrom = this.state; this.state = "paused"; OMR.SDK.gameplayStop(); OMR.Audio.setDucked(true);
    },
    resumeFromPause() { if (this.state !== "paused") return; this.state = this._pausedFrom || "playing"; if (this.state === "playing") { OMR.SDK.gameplayStart(); OMR.Audio.setDucked(false); } },
    abort() { this.state = "idle"; OMR.SDK.gameplayStop(); OMR.Audio.resumeMusic(); },

    computeStats() {
      const s = { dmgMul: 1, cdMul: 1, maxHp: C.PLAYER.hp, speedMul: 1, areaMul: 1, pickupMul: 1, xpMul: 1, luck: 0, armor: 0, revival: 0 };
      const up = OMR.Save.data.upgrades || {};
      for (const m of OMR.META) { const l = up[m.id] || 0; if (l > 0) m.apply(s, l); }
      for (const id in this.passives) { const p = OMR.PASSIVES[id]; if (p) p.apply(s, this.passives[id]); }
      // Hero perks: *Mul keys multiply the matching stat, everything else adds. (`hpMul` → maxHp)
      const ch = OMR.CHARACTERS[this.charId];
      for (const k in ch.mods) {
        const v = ch.mods[k];
        if (k === "hpMul") s.maxHp *= v;
        else if (k.endsWith("Mul")) s[k] *= v;
        else s[k] = (s[k] || 0) + v;
      }
      s.pickup = C.PLAYER.pickup * s.pickupMul;
      s.crit = C.CRIT_BASE + s.luck;
      s.rerolls = 1 + Math.floor((up.luck || 0) / 2);
      this.stats = s;
      // Keep the live player in step with computed max HP (hero hpMul, meta Vitality, Vitality passive).
      // When max HP grows mid-run, the gain is granted as healing (never above the new cap).
      if (this.player) {
        const newMax = Math.max(1, Math.round(s.maxHp)), old = this.player.maxHp || newMax;
        if (newMax !== old) { const gain = newMax - old; this.player.maxHp = newMax; if (gain > 0) this.player.hp = Math.min(newMax, this.player.hp + gain); else this.player.hp = Math.min(this.player.hp, newMax); }
      }
      for (const w of this.weapons) w.stats = this.weaponStats(w);
    },
    weaponStats(w) {
      const def = this.defOf(w.id); const st = Object.assign({}, def.base);
      if (def.levels) for (let i = 0; i < w.level - 1 && i < def.levels.length; i++) { const m = def.levels[i]; for (const k in m) st[k] = (st[k] || 0) + m[k]; }
      const s = this.stats;
      st.dmg = st.dmg * s.dmgMul; st.cd = (st.cd || 0) * s.cdMul; st.area = (st.area || 0) * s.areaMul;
      if (st.orbitR) st.orbitR *= s.areaMul;
      if (st.len) st.len *= s.areaMul; // reach of the beam / jet
      st.pierce = st.pierce || 0; st.count = st.count || 1; st.life = st.life || 2; st.speed = st.speed || 0; st.knock = st.knock || 0;
      st.color = def.color; st.name = def.name; st.icon = def.icon; st.kind = def.kind;
      return st;
    },

    // ------------------------------------------------------------------ main step
    step(dt) {
      if (this.state === "dying") {
        this.dyingT -= dt; this.updateFx(dt); this.updateParticles(dt);
        for (const e of this.enemies) { e.walk += dt; }
        if (this.dyingT <= 0) this.finishRun(false);
        return;
      }
      if (this.state !== "playing") return;
      const ts = this.hitStop > 0 ? 0.12 : this.slowT > 0 ? 0.3 : 1;
      this.hitStop -= dt; this.slowT -= dt;
      const g = dt * ts;
      this.time += g;
      this.updatePlayer(g);
      this.updateWeapons(g);
      this.spawnRate = OMR.Director && OMR.Director.enabled() ? OMR.Director.update(this, g) : 1;
      this.updateSpawner(g);
      this.buildGrid();
      this.updateEnemies(g);
      this.updateMinions(g);
      this.updateProjectiles(g);
      this.updateEnemyProjs(g);
      this.updateHazards(g);
      this.updateZones(g);
      this.updateFields(g);
      this.updateGems(g);
      this.updateDrops(g);
      this.updateFx(dt);
      this.updateParticles(dt);
      this.compact();
      if (!this.endless && this.time >= C.RUN_LENGTH) { this.onDawn(); return; }
      if (this.state !== "playing") return; // died during this frame: the death animation owns the screen now, not the level-up cards
      if (this.pendingLevels > 0) { this.openLevelUp(); return; }
      const bossUp = this.enemies.some((e) => e.boss || e.elite);
      OMR.Audio.setIntensity(bossUp || this.lowHp ? 3 : this.time < 110 ? 1 : this.time < 300 ? 2 : 3);
    },

    // ------------------------------------------------------------------ player
    updatePlayer(dt) {
      const p = this.player, inp = OMR.Input;
      let dx = inp.dx, dy = inp.dy; const len = Math.hypot(dx, dy);
      if (len > 0.01) {
        dx /= len; dy /= len; p.dirX = dx; p.dirY = dy; p.moving = true;
        if (this.faceHold <= 0) { if (dx > 0.15) p.face = 1; else if (dx < -0.15) p.face = -1; } // while a directional attack is steering, the hero keeps facing its target
        p.walk += dt * 11;
      } else p.moving = false;
      if (this.faceHold > 0) this.faceHold -= dt;
      if (this.attackT > 0) this.attackT = Math.max(0, this.attackT - dt * 3.4); // ~0.3s swing
      if (this.hands) for (const k of ["main", "off"]) { const h = this.hands[k]; h.since = Math.min(9, h.since + dt); h.cd = h.w ? Math.max(0, h.w.cd) : 0; if (h.w && h.w.stats) h.cdT = h.w.stats.cd || 1; }
      const sp = C.PLAYER.speed * this.stats.speedMul;
      p.x += dx * sp * dt; p.y += dy * sp * dt;
      // Legendary trails leave glowing footprints while moving
      const L = this.look;
      if (L && L.trail && len > 0.01 && this.parts.length < C.MAX_PARTICLES) {
        this.trailT = (this.trailT || 0) - dt;
        if (this.trailT <= 0) { this.trailT = 0.05; this.parts.push({ type: "c", x: p.x + (this.rng() - 0.5) * 12, y: p.y + 10 + (this.rng() - 0.5) * 6, vx: -dx * 25, vy: -22, life: 0.55, maxLife: 0.55, r: 3.2, color: L.trail }); }
      }
      if (p.hurtT > 0) p.hurtT -= dt; if (p.invuln > 0) p.invuln -= dt; if (p.iframes > 0) p.iframes -= dt;
      this.lowHp = p.hp < p.maxHp * 0.3;
      if (this.lowHp) { this.heartT -= dt; if (this.heartT <= 0) { OMR.Audio.play("heartbeat"); this.heartT = 0.85; } }
    },

    heal(n) { const p = this.player; const before = p.hp; p.hp = Math.min(p.maxHp, p.hp + n); const got = Math.round(p.hp - before); if (got > 0) this.addText(p.x, p.y - 34, "+" + got, "#5ad35a", 0.8, 15); },

    hurtPlayer(dmg) {
      const p = this.player;
      if (this.state !== "playing") return;
      if ((p.invuln > 0 || p.iframes > 0) && dmg < 1000) return;
      const d = Math.max(1, dmg - this.stats.armor);
      const hpBefore = p.hp;
      p.hp -= d; p.hurtT = 0.18; p.iframes = 0.35; this.hurtFlash = Math.min(1, this.hurtFlash + 0.45);
      if (OMR.Director) OMR.Director.onDamage(this, Math.min(1, d / Math.max(1, p.maxHp)));
      this.shake = Math.max(this.shake, 5); OMR.Audio.play("hurt");
      if (this.texts.length < C.MAX_TEXTS) this.addText(p.x, p.y - 30, "-" + Math.round(d), "#ff5d73", 0.7, 14);
      if (p.hp <= 0) {
        // Engagement Director: "Death's door" — a lethal hit inside the death window may leave the
        // player at 1 HP instead (once per run, ~30 % of in-window deaths). Agency preserved: the
        // player still has to get out; nothing about the enemies changes.
        if (OMR.Director && OMR.Director.enabled() && !this.revivedThisRun && hpBefore > 0 && OMR.Director.rollNearMiss(this)) {
          p.hp = 1; p.invuln = 1.6; this.deathNearMiss = true; this.flash = 0.5; this.flashColor = "#ffd166"; this.shake = 10;
          this.addText(p.x, p.y - 60, "DEATH'S DOOR", "#ffd166", 1.4, 24); this.ring(p.x, p.y, 180, "#ffd166", 0.5);
          OMR.Audio.play("revive"); OMR.UI.banner("Death's door · 1 HP"); return;
        }
        if (this.revives > 0) {
          this.revives--; p.hp = Math.ceil(p.maxHp * 0.5); p.invuln = 2.5;
          this.flash = 0.7; this.flashColor = "#ffffff"; this.shake = 12; OMR.Audio.play("revive");
          this.addText(p.x, p.y - 60, "REVIVED!", "#ffc93c", 1.6, 28);
          this.ring(p.x, p.y, 260, "#ffc93c", 0.6);
          for (const e of this.enemies) { if (!e.dead && !e.def.boss && Math.hypot(e.x - p.x, e.y - p.y) < 240) this.hitEnemy(e, 9999, 0, 0, false); }
        } else this.die();
      }
    },

    die() {
      this.state = "dying"; this.dyingT = 1.0; this.slowT = 0; OMR.SDK.gameplayStop(); OMR.Audio.endMusic(0.9);
      OMR.Audio.play("death"); this.shake = 10; this.flash = 0.5; this.flashColor = "#ff3030";
      const p = this.player; this.ring(p.x, p.y, 200, "#ff5d73", 0.7); this.spawnParts(p.x, p.y, 26, "#ff5d73", 220, 4);
      p.hp = 0;
    },

    onDawn() {
      this.won = true; this.state = "dawn"; OMR.SDK.gameplayStop(); OMR.SDK.happytime(); OMR.Audio.endMusic(2.5);
      OMR.Audio.play("dawn"); this.flash = 1; this.flashColor = "#fff1b8"; this.shake = 6;
      this.checkAchievements(false);
      OMR.UI.showDawn(this);
    },
    continueEndless() {
      if (this.state !== "dawn") return;
      this.endless = true; this.state = "playing"; this.deathT = 20; OMR.SDK.gameplayStart(); OMR.UI.hideAll();
      OMR.UI.banner("Endless · Death is coming");
    },

    // Rewarded-ad revive from the results screen
    revive() {
      if (!this.lastResult || this.lastResult.won || this.revivedThisRun) return false;
      this.revivedThisRun = true; this.state = "playing";
      const p = this.player; p.hp = Math.ceil(p.maxHp * 0.6); p.invuln = 3;
      for (const e of this.enemies) { if (!e.dead && !e.def.boss && Math.hypot(e.x - p.x, e.y - p.y) < 260) this.hitEnemy(e, 9999, 0, 0, false); }
      this.flash = 0.8; this.flashColor = "#fff"; OMR.Audio.play("revive");
      this.addText(p.x, p.y - 60, "SECOND CHANCE!", "#ffc93c", 1.6, 28);
      // undo the bookkeeping done in finishRun for this run
      const S = OMR.Save, T = S.data.totals; const r = this.lastResult;
      T.runs--; T.kills -= r.kills; T.playtime -= r.time; T.bosses -= r.bossKills; S.addCoins(-r.coins);
      if (OMR.Engagement) OMR.Engagement.undoLastRun(); // the same run will be recorded again when it really ends
      S.save(); OMR.SDK.gameplayStart(); OMR.UI.hideAll();
      return true;
    },

    finishRun(won) {
      this.state = "results"; OMR.SDK.gameplayStop();
      // The results panel is translucent and the canvas stops ticking under it: clear every transient
      // effect (floating damage numbers, particles, enemy projectiles, ground hazards) so a frozen
      // "-38" or a half-filled slam circle can't sit behind the stats on the death screen.
      this.texts.length = 0; this.parts.length = 0; this.eprojs.length = 0; this.hazards.length = 0; this.projs.length = 0; this.shake = 0; this.hurtFlash = 0; this.flash = 0;
      const S = OMR.Save, T = S.data.totals, time = this.time;
      const coins = C.coinsFor(this);
      // Engagement Director: evaluate "was this death inside the profitable window?" with the same state the
      // last played frame saw (bank before this run's payout is credited, payout projected) — a measurement,
      // computed whether or not pacing is on; it never changes anything about the run.
      this.deathWindow = !won && !!OMR.Director && OMR.Director.windowScore(this) >= 0.55;
      if (OMR.Engagement) OMR.Engagement.recordRun({ won, time, deathWindow: this.deathWindow, nearMiss: this.deathNearMiss });
      T.kills += this.kills; T.runs++; T.playtime += time; T.bosses += this.bossKills;
      const newBestTime = time > (S.data.best.time || 0);
      if (newBestTime) S.data.best.time = time;
      if (this.kills > (S.data.best.kills || 0)) S.data.best.kills = this.kills;
      if (this.level > (S.data.best.level || 0)) S.data.best.level = this.level;
      if (this.won || this.time >= 600) S.data.best.dawn = true;
      let daily = null;
      if (this.mode === "daily") {
        const key = OMR.dailyKey(), D = S.data.daily;
        if (D.lastKey !== key) { D.lastKey = key; D.streak = (D.streak || 0) + 1; if (D.streak > (D.bestStreak || 0)) D.bestStreak = D.streak; }
        const prev = D.best[key];
        if (!prev || time > prev.time) D.best[key] = { time, kills: this.kills, level: this.level };
        daily = { number: OMR.dailyNumber(), streak: D.streak, best: D.best[key] };
      }
      S.addCoins(coins);
      const achNow = this.checkAchievements(true);
      const seen = new Set(this.runAchievements.map((a) => a.id));
      const ach = this.runAchievements.concat(achNow.filter((a) => !seen.has(a.id)));
      const heroes = this.grantHeroes();
      S.save();
      this.lastResult = {
        won, time, kills: this.kills, deathWindow: this.deathWindow, nearMiss: this.deathNearMiss, level: this.level, bossKills: this.bossKills, chests: this.chestsOpened,
        coins, baseCoins: coins, ach, heroes, newBestTime, prevBest: this.prevBest, mode: this.mode, daily, seed: this.seed,
        canRevive: !won && !this.revivedThisRun, canDouble: !this.doubledThisRun,
        build: this.weapons.map((w) => { const d = this.defOf(w.id); return { id: w.id, icon: d.icon, name: this.weaponName(w.id), level: w.level, evo: !!OMR.EVOLUTIONS[w.id] }; }),
        passives: Object.keys(this.passives).map((id) => ({ id, icon: OMR.PASSIVES[id].icon, name: OMR.PASSIVES[id].name, level: this.passives[id] })),
      };
      OMR.UI.showResults(this.lastResult, this);
    },

    // ------------------------------------------------------------------ enemies
    spawnEnemy(type, opts) {
      opts = opts || {}; const def = OMR.ENEMIES[type]; if (!def) return null;
      const cap = C.MAX_ENEMIES + (opts.force ? 80 : 0);
      if (this.enemies.length >= cap) return null;
      const m = this.time / 60, base = opts.at || this.player;
      const ang = opts.angle != null ? opts.angle : this.rng() * TAU;
      const dist = opts.dist != null ? opts.dist : opts.edge != null ? this.edgeDistance(ang) * opts.edge : this.spawnDistance();
      const hpMul = C.hpScale(m) * (opts.hpMul || 1);
      const e = {
        id: ++this.eid, type, def, x: base.x + Math.cos(ang) * dist, y: base.y + Math.sin(ang) * dist,
        hp: def.hp * hpMul, maxHp: def.hp * hpMul, speed: def.speed * C.speedScale(m) * (opts.spdMul || 1), r: def.r * (opts.rMul || 1),
        dmg: def.dmg * C.dmgScale(m), xp: def.xp, flash: 0, slowT: 0, atkCd: 1 + this.rng() * 2, touchCd: 0, phase: this.rng() * TAU, walk: this.rng() * 10,
        elite: !!opts.elite, dead: false, knockMul: def.boss ? 0.04 : opts.elite ? 0.35 : 1, spawnCd: 5, spawnT: 0.45,
        wind: 0, atkAnim: 0, diveT: 0, diveCd: 1 + this.rng() * 2, diveDx: 0, diveDy: 0,
      };
      if (opts.elite) { e.hp *= 8; e.maxHp = e.hp; e.r *= 1.35; e.xp *= 10; e.dmg *= 1.4; }
      // Bosses get a brain: see OMR.BOSSES + updateBoss. First attacks are staggered so a boss never opens with everything.
      if (def.boss && type !== "death" && OMR.BOSSES[type]) { const B = OMR.BOSSES[type]; e.ai = { state: "idle", t: 0, cast: 0, enraged: false, noMove: false, dirX: 0, dirY: 0, chargeT: 0, chargeLen: 0, doubled: false, volley: 0, cd: {} }; for (const k of ["fan", "volley", "ring", "charge", "slam", "meteor"]) if (B[k]) e.ai.cd[k] = (B[k].cd || 3) + 1 + this.rng() * 1.5; }
      this.enemies.push(e);
      if (def.boss && type !== "death") this.boss = e;
      return e;
    },

    updateSpawner(dt) {
      const t = this.time;
      while (this.waveIdx + 1 < OMR.WAVES.length && t >= OMR.WAVES[this.waveIdx].until) this.waveIdx++;
      const phase = OMR.WAVES[this.waveIdx], rate = C.rateScale(t / 60);
      for (const s of phase.spawn) {
        this.spawnT[s.type] = (this.spawnT[s.type] || 0.5) - dt;
        if (this.spawnT[s.type] <= 0) { this.spawnT[s.type] = s.every * rate / (this.spawnRate || 1); this.spawnEnemy(s.type, { edge: 1 }); }
      }
      while (this.eventIdx < OMR.EVENTS.length && t >= OMR.EVENTS[this.eventIdx].t) this.runEvent(OMR.EVENTS[this.eventIdx++]);
      if (this.endless) { this.deathT -= dt; if (this.deathT <= 0) { this.deathT = 22; const d = this.spawnEnemy("death", { force: true }); if (d) d.speed += (this.time - C.RUN_LENGTH) * 0.25; } }
    },

    runEvent(ev) {
      if (ev.type === "ring") {
        for (let i = 0; i < ev.count; i++) { const ang = (i / ev.count) * TAU; this.spawnEnemy(ev.enemy, { angle: ang, dist: ev.edge != null ? this.edgeDistance(ang) * ev.edge : this.spawnDistance() * 0.95, force: true }); }
        if (!ev.quiet) { OMR.UI.banner(OMR.ENEMIES[ev.enemy].name + " swarm"); OMR.Audio.play("swarm"); }
      } else if (ev.type === "elite") {
        this.spawnEnemy(ev.enemy, { elite: true, force: true }); OMR.UI.banner("Elite incoming"); OMR.Audio.play("boss");
      } else if (ev.type === "boss") {
        this.spawnEnemy(ev.enemy, { force: true }); OMR.UI.banner(ev.msg || "BOSS"); OMR.Audio.play("boss"); OMR.Audio.play("bossIntro"); this.shake = 8;
      }
    },

    buildGrid() {
      const g = this.grid; g.clear(); const cs = this.CELL;
      for (const e of this.enemies) { if (e.dead) continue; const k = (Math.floor(e.x / cs) + 32768) * 65536 + (Math.floor(e.y / cs) + 32768); const a = g.get(k); if (a) a.push(e); else g.set(k, [e]); }
    },
    queryGrid(x, y, r, cb) {
      const cs = this.CELL, x0 = Math.floor((x - r) / cs), x1 = Math.floor((x + r) / cs), y0 = Math.floor((y - r) / cs), y1 = Math.floor((y + r) / cs);
      for (let cx = x0; cx <= x1; cx++) for (let cy = y0; cy <= y1; cy++) { const a = this.grid.get((cx + 32768) * 65536 + (cy + 32768)); if (a) for (let i = 0; i < a.length; i++) cb(a[i]); }
    },

    updateEnemies(dt) {
      const p = this.player, t = this.time;
      for (const e of this.enemies) {
        if (e.dead) continue;
        e.flash -= dt; if (e.slowT > 0) e.slowT -= dt; if (e.spawnT > 0) { e.spawnT -= dt; e.walk += dt; continue; }
        if (e.frozenT > 0) { e.frozenT -= dt; e.walk += dt * 0.2; continue; } // Stasis: time has stopped for this one
        const def = e.def;
        let dx = p.x - e.x, dy = p.y - e.y; const d = Math.hypot(dx, dy) || 1; dx /= d; dy /= d;
        if (def.wobble && !(e.diveT > 0)) { const s = Math.sin(t * 7 + e.phase) * 0.7; const nx = -dy, ny = dx; dx += nx * s; dy += ny * s; const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l; }
        if (e.atkAnim > 0) e.atkAnim -= dt;
        const spd = e.speed * (e.slowT > 0 ? 0.5 : 1);
        // ---- bosses: their own brain (may move the boss itself, e.g. a charge)
        if (e.ai) { this.updateBoss(e, dt, d, dx, dy, spd); if (e.dead || e.ai.moved) { e.walk += dt; continue; } }
        // ---- bats: a dive is a locked-direction burst toward where the player was
        else if (def.dive) {
          if (e.diveT > 0) {
            e.diveT -= dt; const k = def.dive.speedMul * spd;
            e.x += e.diveDx * k * dt; e.y += e.diveDy * k * dt; e.walk += dt * 2.5;
            if (e.diveT <= 0) e.diveCd = def.dive.cd;
            if (d < e.r + p.r + 2) this.hurtPlayer(e.dmg); // contact during the dive
            continue;
          }
          e.diveCd -= dt;
          if (e.diveCd <= 0 && d > def.dive.minDist && d < def.dive.maxDist) { e.diveT = def.dive.time; e.diveDx = dx; e.diveDy = dy; e.atkAnim = 0.3; OMR.Audio.play("whoosh"); }
        }
        // ---- telegraphed melee (skeleton slash, brute slam): raise → strike if still in reach → cooldown
        else if (def.atk) {
          const A = def.atk;
          if (e.wind > 0) {
            e.wind -= dt;
            if (e.wind <= 0) { e.atkAnim = 0.32; e.touchCd = A.cd; if (d < e.r + p.r + A.reach) this.hurtPlayer(e.dmg); this.enemyStrikeFx(e, A.kind); }
            // planted while winding up — step out of reach and the swing hits air
            e.walk += dt; continue;
          }
          if (e.touchCd <= 0 && d < e.r + p.r + A.range) { e.wind = A.windup; e.walk += dt; continue; }
        }
        let sx = 0, sy = 0, n = 0;
        if (!def.boss && def.shape !== "ghost") this.queryGrid(e.x, e.y, e.r * 2, (o) => { if (o === e || o.dead || n >= 5) return; const ox = e.x - o.x, oy = e.y - o.y; const od = Math.hypot(ox, oy) || 1; const min = (e.r + o.r) * 0.9; if (od < min) { sx += (ox / od) * ((min - od) / min); sy += (oy / od) * ((min - od) / min); n++; } });
        const mul = e.ai && e.ai.noMove ? 0 : 1;
        e.x += (dx * spd * mul + sx * 90) * dt; e.y += (dy * spd * mul + sy * 90) * dt;
        e.walk += dt;
        if (def.ranged) { e.atkCd -= dt; if (e.atkCd <= 0 && d < def.ranged.range && d > 110) { e.atkCd = def.ranged.cd; e.atkAnim = 0.35; this.eprojs.push({ x: e.x, y: e.y, vx: dx * def.ranged.speed, vy: dy * def.ranged.speed, dmg: def.ranged.dmg, life: 3, r: 7, kind: def.ranged.kind || "spit" }); OMR.Audio.play("shoot"); } }
        if (e.type === "death") { if (d < e.r + p.r) this.hurtPlayer(99999); }
        else if (!def.atk && !e.ai) { e.touchCd -= dt; if (d < e.r + p.r + 2 && e.touchCd <= 0) { e.touchCd = 1.0; e.atkAnim = 0.3; this.hurtPlayer(e.dmg); if (def.hop) this.spawnParts(e.x, e.y + e.r * 0.6, 3, def.dark, 60, 2); } }
      }
    },

    // ------------------------------------------------------------------ bosses
    // One brain per boss (OMR.BOSSES). Everything is telegraphed: a windup, an aim line or a ground circle the
    // player can read and step out of. Bosses never one-shot: every number here is a multiple of e.dmg.
    updateBoss(e, dt, d, dx, dy, spd) {
      const B = OMR.BOSSES[e.type], ai = e.ai, p = this.player, t = this.time;
      ai.t += dt; if (ai.cast > 0) ai.cast -= dt; ai.noMove = false; ai.moved = false;
      if (!ai.enraged && e.hp < e.maxHp * 0.5) {
        ai.enraged = true; ai.cast = 0.8; this.ring(e.x, e.y, 150, "#ff5d3b", 0.7); this.shake = 10;
        OMR.Audio.play("boss"); OMR.UI.banner(e.def.name + " enraged"); this.addText(e.x, e.y - e.r - 30, "ENRAGED", "#ff5d3b", 1.2, 20);
      }
      const ph = (k) => (ai.enraged && B[k] && B[k].enraged ? Object.assign({}, B[k], B[k].enraged) : B[k]);
      // minions (every boss summons; the type is its own)
      e.spawnCd -= dt; if (e.spawnCd <= 0) { e.spawnCd = B.minionEvery; for (let k = 0; k < B.minionCount; k++) this.spawnEnemy(B.minion, { dist: 70, angle: (k / B.minionCount) * TAU + ai.t, at: e, force: true }); ai.cast = 0.5; this.spawnParts(e.x, e.y, 10, e.def.color, 120, 3); OMR.Audio.play("swarm"); }
      const cd = (k, c) => { ai.cd[k] -= dt; if (ai.cd[k] <= 0) { ai.cd[k] = c; return true; } return false; };
      if (B.ai === "slime") {
        // The original boss attack, kept verbatim: spit a fan when the player keeps their distance.
        const F = B.fan;
        if (d > F.minDist && cd("fan", F.cd)) { this.bossFan(e, dx, dy, F.count, F.spread, F.speed, e.dmg * F.dmgMul, F.kind); ai.cast = 0.45; }
        e.touchCd -= dt; if (d < e.r + p.r + 2 && e.touchCd <= 0) { e.touchCd = 1.0; ai.cast = 0.3; this.hurtPlayer(e.dmg); }
      } else if (B.ai === "bone") {
        // Caster: keeps its distance, volleys bones at you, and encircles you with a bone ring if you get close.
        const V = ph("volley"), R = ph("ring");
        if (d < B.keepDist) { ai.noMove = true; e.x -= dx * spd * 0.7 * dt; e.y -= dy * spd * 0.7 * dt; } // back off
        else if (d <= B.keepDist + 160) ai.noMove = true;                                                           // hold and cast
        // else: close in normally (generic movement)
        // Caster tells: the staff flares for a moment BEFORE the bones fly (fairness: the windup is the tell).
        if (ai.cast === undefined) ai.cast = 0;
        if (ai.pending) { // a volley is winding up — fire it when the cast timer runs out
          ai.pendingT -= dt; ai.cast = Math.max(ai.cast, 0.05);
          if (ai.pendingT <= 0) { ai.pending = false; this.bossFan(e, dx, dy, ai.pendingN, V.spread, ai.pendingV, e.dmg * V.dmgMul, V.kind); ai.volley++; OMR.Audio.play("shoot"); ai.cast = 0.25; }
        } else if (d < R.minDist && cd("ring", R.cd)) { this.bossRing(e, R.count, R.speed, e.dmg * R.dmgMul, R.kind, ai.t); ai.cast = 0.7; OMR.Audio.play("knife"); }
        else if (cd("volley", V.cd)) { ai.pending = true; ai.pendingT = ai.enraged ? 0.3 : 0.38; ai.pendingN = V.count; ai.pendingV = V.speed; ai.cast = ai.pendingT; OMR.Audio.play("whoosh"); }
        e.touchCd -= dt; if (d < e.r + p.r + 2 && e.touchCd <= 0) { e.touchCd = 1.0; this.hurtPlayer(e.dmg); }
      } else if (B.ai === "doom") {
        // Bruiser: charge (aim line → dash), ground slam (circle → shockwave), meteor rain (staggered fire circles).
        const C = ph("charge"), S = ph("slam"), M = ph("meteor");
        if (ai.state === "idle") {
          // Attack choice: every attack whose range condition holds and whose cooldown is up is a candidate;
          // the one used last is skipped when there is another candidate, so the pattern alternates
          // (charge → meteors → charge → slam…) instead of the top-priority attack starving the others.
          for (const k of ["charge", "slam", "meteor"]) ai.cd[k] = (ai.cd[k] ?? 0) - dt;
          const can = { charge: C && d > C.minDist && d < C.maxDist && ai.cd.charge <= 0, slam: S && d < S.maxDist && ai.cd.slam <= 0, meteor: M && ai.cd.meteor <= 0 };
          let pick = ["charge", "slam", "meteor"].find((k) => can[k] && k !== ai.last);
          if (!pick) pick = ["charge", "slam", "meteor"].find((k) => can[k]);
          if (pick === "charge") { ai.cd.charge = C.cd; ai.last = "charge"; ai.state = "windup"; ai.t2 = 0; ai.dirX = dx; ai.dirY = dy; ai.chargeLen = Math.min(d + 120, 520); ai.doubled = false; ai.cast = 0; OMR.Audio.play("boss"); }
          else if (pick === "slam") { ai.cd.slam = S.cd; ai.last = "slam";
            this.hazards.push({ kind: "slam", x: e.x, y: e.y, r: S.r, t: 0, delay: S.windup, life: 0.35, dmg: e.dmg * S.dmgMul, sparks: S.sparks, sparkDmg: e.dmg * S.sparkDmg, hit: false, owner: e });
            ai.cast = S.windup; OMR.Audio.play("whoosh"); }
          else if (pick === "meteor") { ai.cd.meteor = M.cd; ai.last = "meteor"; this.bossMeteors(e, M); ai.cast = 0.8; OMR.Audio.play("fire"); }
          e.touchCd -= dt; if (d < e.r + p.r + 2 && e.touchCd <= 0) { e.touchCd = 1.0; this.hurtPlayer(e.dmg); }
        } else if (ai.state === "windup") {
          ai.t2 += dt; ai.noMove = true;
          // jitter: the brute strains against the dash (renderer shakes it harder as the windup runs down)
          if (ai.t2 >= C.windup) { ai.state = "charge"; ai.t2 = 0; ai.chargeT = 0; OMR.Audio.play("whoosh"); this.shake = Math.max(this.shake, 4); }
        } else if (ai.state === "charge") {
          ai.t2 += dt; const step = C.speed * dt; e.x += ai.dirX * step; e.y += ai.dirY * step; ai.chargeT += step; e.walk += dt * 3;
          ai.moved = true;
          if (this.parts.length < C.MAX_PARTICLES && this.rng() < 0.6) this.spawnParts(e.x - ai.dirX * e.r, e.y - ai.dirY * e.r + e.r * 0.6, 1, "#8a6a4a", 40, 2);
          if (d < e.r + p.r + 4) this.hurtPlayer(e.dmg * C.dmgMul);
          if (ai.chargeT >= ai.chargeLen || ai.t2 >= C.time * 1.6) {
            ai.state = "recover"; ai.t2 = 0; this.shake = Math.max(this.shake, 9); this.ring(e.x, e.y, 90, "#cbb89a", 0.35); this.spawnParts(e.x, e.y + e.r * 0.5, 12, "#8a6a4a", 140, 3); OMR.Audio.play("explode");
            if (ai.enraged && C.double && !ai.doubled) { ai.doubled = true; ai.state = "windup"; ai.t2 = C.windup * 0.55; ai.dirX = dx; ai.dirY = dy; ai.chargeLen = Math.min(d + 120, 520); }
          }
        } else if (ai.state === "recover") {
          ai.t2 += dt; ai.noMove = true;
          if (ai.t2 >= C.recover) { ai.state = "idle"; ai.t2 = 0; }
        }
      }
    },
    bossFan(e, dx, dy, n, spread, speed, dmg, kind) {
      const a0 = Math.atan2(dy, dx);
      for (let k = 0; k < n; k++) { const a = a0 + (n > 1 ? (k / (n - 1) - 0.5) : 0) * spread; this.eprojs.push({ x: e.x, y: e.y, vx: Math.cos(a) * speed, vy: Math.sin(a) * speed, dmg, life: 4, r: 9, boss: true, kind: kind || "slime", spin: this.rng() * TAU }); }
      e.flash = 0.1; OMR.Audio.play("whoosh");
    },
    bossRing(e, n, speed, dmg, kind, t) {
      for (let k = 0; k < n; k++) { const a = (k / n) * TAU + t; this.eprojs.push({ x: e.x, y: e.y, vx: Math.cos(a) * speed, vy: Math.sin(a) * speed, dmg, life: 5, r: 8, boss: true, kind: kind || "bone", spin: this.rng() * TAU }); }
      this.ring(e.x, e.y, 60, "#9dff57", 0.4); e.flash = 0.1;
    },
    bossMeteors(e, M) {
      const p = this.player;
      const spots = [{ x: p.x, y: p.y, t: 0 }];
      for (let k = 1; k < M.count; k++) { const a = (k / (M.count - 1)) * TAU + this.rng() * 0.8, r = M.spread * (0.7 + this.rng() * 0.5); spots.push({ x: p.x + Math.cos(a) * r, y: p.y + Math.sin(a) * r, t: k * M.stagger }); }
      for (const s of spots) this.hazards.push({ kind: "meteor", x: s.x, y: s.y, r: M.r, t: -s.t, delay: M.delay, life: 0.3, dmg: e.dmg * M.dmgMul, sparks: 0, hit: false, owner: e });
    },
    // Ground hazards: a telegraph circle fills, then erupts once (damage if the player is inside), then fades.
    updateHazards(dt) {
      const p = this.player;
      for (const h of this.hazards) {
        h.t += dt;
        if (!h.hit && h.t >= h.delay) {
          h.hit = true;
          if (h.kind === "slam") { this.shake = Math.max(this.shake, 12); this.ring(h.x, h.y, h.r, "#ffb347", 0.45); this.spawnParts(h.x, h.y, 18, "#cbb89a", 180, 3); OMR.Audio.play("explode"); }
          else { this.shake = Math.max(this.shake, 7); this.ring(h.x, h.y, h.r, "#ff6b3b", 0.4); this.spawnParts(h.x, h.y, 14, "#ff9f43", 160, 3, -60); OMR.Audio.play("thunder"); }
          if (Math.hypot(p.x - h.x, p.y - h.y) < h.r + p.r * 0.5) this.hurtPlayer(h.dmg);
          if (h.sparks) for (let k = 0; k < h.sparks; k++) { const a = (k / h.sparks) * TAU; this.eprojs.push({ x: h.x + Math.cos(a) * h.r * 0.3, y: h.y + Math.sin(a) * h.r * 0.3, vx: Math.cos(a) * 190, vy: Math.sin(a) * 190, dmg: h.sparkDmg, life: 1.6, r: 6, boss: true, kind: "fire" }); }
        }
      }
      if (this.hazards.some((h) => h.t >= h.delay + h.life)) this.hazards = this.hazards.filter((h) => h.t < h.delay + h.life);
    },
    // Visible "I'm attacking" feedback for regular enemies (the damage itself is applied by the caller)
    enemyStrikeFx(e, kind) {
      if (this.parts.length >= C.MAX_PARTICLES) return;
      if (kind === "slash") { const a = Math.atan2(this.player.y - e.y, this.player.x - e.x); this.parts.push({ type: "slash", x: e.x, y: e.y, life: 0.18, maxLife: 0.18, r: e.r + 14, a, color: "#f4f4ff" }); }
      else if (kind === "slam") { this.ring(e.x, e.y + e.r * 0.5, e.r + 26, "#ffb347", 0.3); this.spawnParts(e.x, e.y + e.r * 0.6, 8, "#8a6a4a", 110, 3); this.shake = Math.max(this.shake, 3); OMR.Audio.play("explode"); }
    },

    hitEnemy(e, dmg, kx, ky, crit, src) {
      if (e.dead) return;
      e.hp -= dmg; e.flash = 0.07; this.damageDealt += dmg;
      if ((kx || ky) && e.knockMul > 0) { const k = 4 * (crit ? 1.5 : 1) * e.knockMul; e.x += kx * k; e.y += ky * k; }
      const q = (OMR.Render && OMR.Render.quality != null) ? OMR.Render.quality : 2; // low quality (slow phone): only big hits and crits get a number
      if (this.texts.length < C.MAX_TEXTS && (crit || dmg >= (q === 0 ? 40 : 25) || (q > 0 && this.rng() < 0.3))) this.addText(e.x + (this.rng() - 0.5) * 14, e.y - e.r - 4, Math.round(dmg) + (crit ? "!" : ""), crit ? "#ffd166" : "#ffffff", 0.55, crit ? 17 : 12);
      if (this.parts.length < C.MAX_PARTICLES) this.spawnParts(e.x, e.y, 2, e.def.color, 90, 2);
      OMR.Audio.play("hit", { soft: /slime|bat|ghost|spitter/.test(e.type), metal: /skeleton/.test(e.type) });
      if (e.hp <= 0) this.killEnemy(e, src);
    },

    killEnemy(e, src) {
      if (e.dead) return;
      e.dead = true; this.kills++;
      const riser = this.weapons.find((w) => w.stats && w.stats.rise); if (riser) this.raiseMinion(riser, e.x, e.y); // Grave Host: the fallen stand up again
      if (src && src.healKill) this.heal(src.healKill); // Seraph: every cantor kill mends you a little
      this.combo++; this.comboT = 2.5; // (these two were swallowed by the comment above when the Seraph landed: the combo never ticked)
      if (OMR.Director) OMR.Director.onKill(this, e.x, e.y);
      if (this.firstKillAt === null) { this.firstKillAt = this.time; this.checkAchievements(false); }
      const boss = !!e.def.boss;
      this.spawnParts(e.x, e.y, boss ? 40 : e.elite ? 18 : 7, e.def.color, boss ? 320 : 130, boss ? 5 : 3);
      this.dropGem(e.x, e.y, e.xp);
      OMR.Audio.play("kill", { soft: /slime|bat|ghost|spitter/.test(e.type), metal: /skeleton/.test(e.type) });
      if (this.combo > 0 && this.combo % 25 === 0) { this.addText(this.player.x, this.player.y - 50, this.combo + " COMBO", "#ffc93c", 1, 20); }
      if (boss) {
        if (e.type !== "death") {
          this.bossKills++; this.boss = null; this.hitStop = 0.3; this.shake = 16;
          this.ring(e.x, e.y, 300, e.def.color, 0.6); this.ring(e.x, e.y, 180, "#ffffff", 0.4);
          this.drops.push({ type: "chest", x: e.x, y: e.y, t: 0 }); this.drops.push({ type: "heart", x: e.x + 40, y: e.y, t: 0 }); this.drops.push({ type: "heart", x: e.x - 40, y: e.y, t: 0 });
          this.coins += 20; OMR.Audio.play("bossdie"); OMR.SDK.happytime(); OMR.UI.banner("Boss down"); OMR.Save.data.totals.bosses++; this.checkAchievements(false);
        }
      } else if (e.elite) {
        this.drops.push({ type: "chest", x: e.x, y: e.y, t: 0 }); this.ring(e.x, e.y, 120, "#ffc93c", 0.5);
        this.addText(e.x, e.y - 36, "ELITE DOWN", "#ffc93c", 1.2, 18);
      } else {
        const r = this.rng();
        if (r < 0.012) this.drops.push({ type: "heart", x: e.x, y: e.y, t: 0 });
        else if (r < 0.0155) this.drops.push({ type: "magnet", x: e.x, y: e.y, t: 0 });
        else if (r < 0.0185) this.drops.push({ type: "chest", x: e.x, y: e.y, t: 0 });
      }
    },

    // ------------------------------------------------------------------ weapons
    updateWeapons(dt) {
      const p = this.player;
      for (const w of this.weapons) {
        const st = w.stats;
        if (st.kind === "orbit") { w.angle += st.orbitSpeed * dt; this.orbitHits(w); if (st.pull) this.pullGems(w); // the hero twirls the focus each time the orbs come round
          if (this.time - (w.lastPulse || -9) > Math.max(0.5, 2 * Math.PI / Math.max(1, st.count || 1) / Math.max(0.2, st.orbitSpeed || 1))) { w.lastPulse = this.time; const k = OMR.kitFor(this.heroId, w); if (k) this.pulseHand(k.hand, w, { cd: 0 }, null); } continue; }
        w.cd -= dt;
        if (st.kind === "aura") { if (w.cd <= 0) { w.cd = st.cd; this.auraTick(w); } continue; }
        if (st.kind === "summon") { this.choirTick(w, dt); continue; }
        if (st.kind === "shield") { this.wardTick(w, dt); continue; }
        if (st.kind === "minion") { this.broodTick(w, dt); continue; }
        if (w.cd <= 0) { w.cd = Math.max(0.05, st.cd); this.fire(w); }
      }
    },
    orbPositions(w) {
      const p = this.player, st = w.stats, out = [];
      for (let i = 0; i < st.count; i++) { const a = w.angle + (i / st.count) * TAU; out.push({ x: p.x + Math.cos(a) * st.orbitR, y: p.y + C.BODY_Y + Math.sin(a) * st.orbitR }); } // circles the body, like the aura
      return out;
    },
    orbitHits(w) {
      const st = w.stats, now = this.time;
      if (w.hitCds.size > 3000) w.hitCds.clear();
      for (const o of this.orbPositions(w)) {
        this.queryGrid(o.x, o.y, st.area + 60, (e) => {
          if (e.dead) return;
          const dx = e.x - o.x, dy = e.y - o.y, rr = st.area + e.r; if (dx * dx + dy * dy > rr * rr) return;
          const next = w.hitCds.get(e.id) || 0; if (now < next) return;
          w.hitCds.set(e.id, now + (st.hitCd || 0.4));
          const crit = this.rng() < this.stats.crit; const l = Math.hypot(dx, dy) || 1;
          this.hitEnemy(e, st.dmg * (crit ? 2 : 1), dx / l, dy / l, crit);
        });
      }
    },
    pullGems(w) {
      const p = this.player;
      for (const g of this.gems) { if (g.pull > 0) continue; for (const o of this.orbPositions(w)) { if (Math.hypot(g.x - o.x, g.y - o.y) < 160) { g.pull = 300; break; } } }
      void p;
    },
    // ---- Royal Brood: the Slime King does not fight — his subjects do. He spits out a loyal slime that hops at the nearest
    // enemy and batters it (hitCd per enemy), lives a while, then pops. Only `count` live at once; bosses squash them.
    broodTick(w, dt) {
      const p = this.player, st = w.stats, skel = st.skin === "skeleton";
      if (this.minions.length < st.count && w.cd <= 0) {
        w.cd = Math.max(0.3, st.cd); const a = this.rng() * TAU, cy = skel ? p.y - 5 : p.y + C.BODY_Y + 6; // skeletons climb out of the ground round his feet; subjects are spat from the king's body
        this.makeMinion(w, p.x + Math.cos(a) * (skel ? 13 : 8), cy + Math.sin(a) * (skel ? 5 : 4), skel ? 40 : 110);
        this.attackT = Math.max(this.attackT || 0, skel ? 0.3 : 0.45); // the king squishes as he spits one out; the apprentice's robe sways
        const kit = OMR.kitFor(this.heroId, w); if (kit && kit.anim !== "idle") { const tg = this.nearestEnemy(p.x, p.y, 320); this.pulseHand(kit.hand, w, { cd: Math.max(0.3, st.cd) }, tg ? Math.atan2(tg.y - p.y, tg.x - p.x) : (p.face > 0 ? 0 : Math.PI)); } // he lifts the scythe
      }
    },
    // one loyal troop of a minion weapon (Royal Brood subjects / Raise Dead skeletons): it hunts the nearest enemy and bites,
    // lives a while, then pops. `skin` picks the body and the gait (Render.drawMinions, updateMinions); `big` is the armoured evolution.
    makeMinion(w, x, y, burst) {
      const st = w.stats, skel = st.skin === "skeleton", a = this.rng() * TAU;
      this.minions.push({ x, y, vx: Math.cos(a) * burst, vy: Math.sin(a) * burst, r: st.area, speed: st.speed, life: st.life, maxLife: st.life, age: 0, phase: this.rng() * TAU, hopT: 0, walk: this.rng() * TAU, moving: false, target: null, retarget: 0, hitCds: new Map(), dmg: st.dmg, knock: st.knock, hitCd: st.hitCd || 0.5, split: !!st.split, w, squish: 0, face: 1, skin: skel ? "skeleton" : "slime", big: !!st.big });
      if (this.parts.length < C.MAX_PARTICLES) { this.spawnParts(x, y, skel ? 6 : 4, skel ? "#e9e4d1" : "#6ff0c0", 80, 2); if (skel) this.spawnParts(x, y, 4, "#9cff7a", 50, 2); }
      OMR.Audio.play(skel ? "raise" : "blub");
    },
    // Grave Host (the Raise Dead's evolution): every enemy that falls — to anything — climbs back up under his banner, never past the cap
    raiseMinion(w, x, y) {
      const st = w.stats; if (this.minions.length >= st.count) return;
      const a = this.rng() * TAU; this.makeMinion(w, x + Math.cos(a) * 5, y + 3, 30);
    },
    updateMinions(dt) {
      const p = this.player, t = this.time, list = this.minions; if (!list.length) return;
      const bosses = this.enemies.filter((e) => !e.dead && e.def.boss && e.spawnT <= 0);
      let anyDead = false; const pop = (m, n) => { m.dead = true; anyDead = true; if (this.parts.length < C.MAX_PARTICLES) this.spawnParts(m.x, m.y, n, m.skin === "skeleton" ? "#e9e4d1" : "#6ff0c0", 80, 2); }; // bones or slime
      for (const m of list) {
        if (m.dead) { anyDead = true; continue; }
        const skel = m.skin === "skeleton";
        m.life -= dt; m.age += dt; if (m.life <= 0) { pop(m, 5); continue; }
        for (const b of bosses) if (Math.hypot(b.x - m.x, b.y - m.y) < b.r - 4) { pop(m, 6); break; } // a boss squashes them
        if (m.dead) continue;
        for (const h of this.hazards) if (h.hit && Math.hypot(h.x - m.x, h.y - m.y) < h.r) { pop(m, 6); break; } // and so does a slam or a meteor
        if (m.dead) continue;
        m.squish = Math.max(0, m.squish - dt * 4);
        m.retarget -= dt;
        if (m.retarget <= 0 || !m.target || m.target.dead) { m.retarget = 0.3; let best = null, bd = 1e9; this.queryGrid(m.x, m.y, skel ? 320 : 240, (e) => { if (e.dead || e.spawnT > 0 || e.type === "death") return; const q = (e.x - m.x) * (e.x - m.x) + (e.y - m.y) * (e.y - m.y); if (q < bd) { bd = q; best = e; } }); m.target = best; }
        m.hopT = (m.hopT + dt) % 0.5; const burst = skel ? 1 : 0.3 + 1.4 * Math.abs(Math.sin(Math.PI * m.hopT / 0.5)); // subjects hop; skeletons walk
        const tg = m.target; let dx, dy, want;
        if (tg) { dx = tg.x - m.x; dy = tg.y - m.y; want = Math.min(1, Math.max(0, (Math.hypot(dx, dy) - m.r - tg.r + (skel ? 12 : 4)) / 30)); }
        else { const a = m.phase + t * 0.6; dx = p.x + Math.cos(a) * 58 - m.x; dy = p.y + C.BODY_Y + 8 + Math.sin(a) * 42 - m.y; want = Math.min(1, Math.hypot(dx, dy) / 40); } // no enemy near: loiter round their master
        m.moving = want > 0.15; if (m.moving) m.walk += dt * (skel ? 9 : 0);
        const d = Math.hypot(dx, dy) || 1;
        m.x += ((dx / d) * m.speed * burst * want + m.vx) * dt; m.y += ((dy / d) * m.speed * burst * want + m.vy) * dt; m.vx *= 0.85; m.vy *= 0.85; if (Math.abs(dx) > 4) m.face = dx > 0 ? 1 : -1;
        if (tg) {
          const ex = tg.x - m.x, ey = tg.y - m.y, dd = Math.hypot(ex, ey) || 1;
          if (dd < m.r + tg.r + (skel ? 8 : 3)) { const last = m.hitCds.get(tg); if (last === undefined || t - last >= m.hitCd) { // bite — or a sword cut
            m.hitCds.set(tg, t); const crit = this.rng() < this.stats.crit;
            this.hitEnemy(tg, m.dmg * (crit ? 2 : 1), (ex / dd) * m.knock * 0.3, (ey / dd) * m.knock * 0.3, crit, m.w);
            m.squish = 1; if (skel) { m.vx += (ex / dd) * 60; m.vy += (ey / dd) * 60; OMR.Audio.play("hit", { metal: true }); } else { m.vx -= (ex / dd) * 70; m.vy -= (ey / dd) * 70; OMR.Audio.play("hit", { soft: true }); } // a skeleton lunges into the cut and clangs; a subject bounces off with a squish
            if (tg.dead && m.split && list.filter((q) => !q.dead).length < m.w.stats.count) { list.push(Object.assign({}, m, { hitCds: new Map(), target: null, retarget: 0, phase: this.rng() * TAU, vx: Math.cos(m.phase) * 120, vy: Math.sin(m.phase) * 120, squish: 1, age: 0 })); if (this.parts.length < C.MAX_PARTICLES) this.spawnParts(m.x, m.y, 5, "#8fffd6", 70, 2); } // a kill splits it in two
          } }
        }
      }
      for (let i = 0; i < list.length; i++) { const a = list[i]; if (a.dead) continue; for (let j = i + 1; j < list.length; j++) { const b = list[j]; if (b.dead) continue; const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, min = a.r + b.r; if (d < min) { const k = ((min - d) / d) * 0.5; a.x -= dx * k; a.y -= dy * k; b.x += dx * k; b.y += dy * k; } } } // subjects keep off each other
      if (anyDead) this.minions = list.filter((m) => !m.dead);
    },
    // ---- Bulwark: a ward that harms nothing. Enemies crossing its rim are shoved back — hard at the edge, softer inside, weaker the
    // more of them lean on it at once, bosses barely — and enemy shots pass through it but are bent around the body (wardSteer).
    wardTick(w, dt) {
      const p = this.player, st = w.stats, cy = p.y + C.BODY_Y, R = st.area;
      if (st.pulse) { w.pulseT = (w.pulseT == null ? st.pulse * 0.6 : w.pulseT) - dt; if (w.pulseT <= 0) { w.pulseT = st.pulse; this.wardPulse(w, R * 1.9); } }
      const list = this.wardList || (this.wardList = []); list.length = 0;
      this.queryGrid(p.x, cy, R + 60, (e) => { if (e.dead || e.spawnT > 0) return; const dx = e.x - p.x, dy = e.y - cy, rr = R + e.r; if (dx * dx + dy * dy <= rr * rr) list.push(e); });
      const n = list.length, ct = w.contacts || (w.contacts = []); ct.length = 0; w.press = 0;
      this.ward = { r: R, steer: st.steer || 0, w };
      if (w.deflectT > 0) w.deflectT -= dt;
      if (!n) return;
      const K = st.knock / (1 + 0.18 * n);
      for (const e of list) {
        const dx = e.x - p.x, dy = e.y - cy, d = Math.hypot(dx, dy) || 1, q = 1 - d / (R + e.r); if (q <= 0) continue; const f = Math.sqrt(q); // strong right at the rim, so they lean on it rather than sinking in
        const push = K * f * (e.def.boss ? 0.12 : e.elite ? 0.5 : 1);
        e.x += (dx / d) * push * dt; e.y += (dy / d) * push * dt;
        if (ct.length < 10) ct.push({ a: Math.atan2(dy, dx), f }); if (f > w.press) w.press = f;
      }
      if (this.time - (w.lastBash || -9) > 0.6) { w.lastBash = this.time; const kit = OMR.kitFor(this.heroId, w); if (kit) this.pulseHand(kit.hand, w, { cd: 0.6 }, ct.length ? ct[0].a : undefined); } // he thrusts the shield at what leans on it
    },
    // Bastion: the ward lets go — everything leaning on it (and every shot inside) is thrown clear. Still no damage.
    wardPulse(w, R) {
      const p = this.player, cy = p.y + C.BODY_Y;
      this.queryGrid(p.x, cy, R + 60, (e) => { if (e.dead || e.spawnT > 0) return; const dx = e.x - p.x, dy = e.y - cy, d = Math.hypot(dx, dy) || 1; if (d > R + e.r) return; const k = (1 - 0.5 * d / R) * (e.def.boss ? 0.15 : e.elite ? 0.5 : 1); e.x += (dx / d) * 40 * k; e.y += (dy / d) * 40 * k; });
      for (const b of this.eprojs) { const dx = b.x - p.x, dy = b.y - p.y, d = Math.hypot(dx, dy) || 1; if (d > R) continue; const sp = Math.hypot(b.vx, b.vy) || 1; b.vx += (dx / d) * 160; b.vy += (dy / d) * 160; const ns = Math.hypot(b.vx, b.vy) || 1; b.vx *= sp / ns; b.vy *= sp / ns; }
      this.ring(p.x, cy, R, "#e8c170", 0.4); this.shake = Math.max(this.shake, 2.5); OMR.Audio.play("whoosh");
      const kit = OMR.kitFor(this.heroId, w); if (kit) this.pulseHand(kit.hand, w, { cd: 0.5 });
    },
    // The shot the ward has locked is not stopped: it is bent sideways, away from the body, until it is past. Speed is kept.
    // Returns false once there is nothing left to turn (past the body, out of the ward) so the lock is released.
    wardSteer(b, dt, p, W) {
      const rx = b.x - p.x, ry = b.y - p.y, d = Math.hypot(rx, ry); if (d > W.r || d < 1) return false;
      const sp = Math.hypot(b.vx, b.vy) || 1, tc = -(rx * b.vx + ry * b.vy) / (sp * sp); if (tc <= 0.02) return false; // tc = s until its closest approach; past him → nothing left to turn
      W.w.shotA = Math.atan2(ry, rx);
      const miss = Math.abs(rx * b.vy - ry * b.vx) / sp, need = b.r + p.r + 9; // how far off it would pass as it flies now / what a clean miss needs
      const nx = -b.vy / sp, ny = b.vx / sp, sd = rx * nx + ry * ny; // n = perpendicular to its path; the hero is on the −n side when sd > 0, so bend toward +n·sign(sd)
      if (Math.abs(sd) > 1.5) b.wside = sd > 0 ? 1 : -1; else if (!b.wside) b.wside = (b.x * 7 + b.y * 3) > 0 ? 1 : -1; // dead-on: pick a side and keep it
      const k = Math.min(W.steer, 2 * Math.max(0, need + 4 - miss) / (tc * tc)) * dt; // just the turn that makes it pass clear, capped by the ward's strength
      b.vx += nx * b.wside * k; b.vy += ny * b.wside * k;
      const ns = Math.hypot(b.vx, b.vy) || 1; b.vx *= sp / ns; b.vy *= sp / ns; b.warded = 0.1; // speed is kept — it is steered, not slowed
      if (!b.inWard) { b.inWard = true; if (this.parts.length < C.MAX_PARTICLES) this.spawnParts(b.x, b.y, 3, "#e8c170", 60, 1); }
      return true;
    },
    auraTick(w) {
      const p = this.player, st = w.stats, cy = p.y + C.BODY_Y; // the ring is centred on the hero's body (see Render)
      if ((this.attackT || 0) < 0.4) this.attackT = 0.75; // gentle pulse for aura heroes
      const kit = OMR.kitFor(this.heroId, w); if (kit) this.pulseHand(kit.hand, w, st);
      this.queryGrid(p.x, cy, st.area + 60, (e) => {
        if (e.dead) return;
        const dx = e.x - p.x, dy = e.y - cy, rr = st.area + e.r; if (dx * dx + dy * dy > rr * rr) return;
        const crit = this.rng() < this.stats.crit; const l = Math.hypot(dx, dy) || 1;
        this.hitEnemy(e, st.dmg * (crit ? 2 : 1), (dx / l) * 0.3, (dy / l) * 0.3, crit);
        if (st.slow) e.slowT = 1.0;
      });
    },
    mkProj(o) { o.hit = null; o.dead = false; o.retarget = 0; o.target = null; o.chained = null; o.hero = this.heroId; this.projs.push(o); return o; },

    // Where a projectile leaves the hero: skin origin (hero-local px) → world, mirrored by facing, scaled by look.scale.
    attackOrigin(kind, w, aim) {
      const p = this.player, sk = this.attackSkin || OMR.ATTACK.rookie;
      const o = (kind && OMR.ATTACK_ORIGIN[kind]) || (sk.origin && OMR.ATTACK_ORIGIN[sk.origin]) || [0, -20];
      const S = (this.look && this.look.scale) || 1, f = p.face || 1;
      let x = o[0], y = o[1];
      // thrown / flung / cast items leave from the hand that performs the motion (see Render.armPose), at the point it
      // reaches when swinging toward `aim`, so the projectile visibly departs the fist toward the target; blades/bows/staves keep their focal points.
      const kit = w ? OMR.kitFor(this.heroId, w) : null;
      if (kit && ["throw", "fling", "toss", "skyward", "cast", "bash", "whip"].includes(kit.anim) && OMR.Render && OMR.Render.releasePoint) {
        const hp = OMR.Render.releasePoint(kit.item, kit.anim, kit.hand === "main", aim || 0);
        if (hp) { x = hp[0]; y = hp[1]; }
      }
      return { x: p.x + x * S * f, y: p.y + y * S };
    },
    // Per-hero signature tweak of a base stat (see OMR.ATTACK_SIG). `k` is the signature key.
    sig(k, base) { const sk = this.attackSkin; return sk && sk.sig && sk.sig[k] !== undefined ? OMR.ATTACK_SIG[k](base, sk.sig[k]) : base; },
    // Hero fighting style: where every weapon leaves from + palette/motif (see OMR.HERO_STYLE). Falls back to the hand.
    heroStyle() { return { style: OMR.HERO_STYLE[this.heroId] || "hand", origin: OMR.STYLE_ORIGIN[OMR.HERO_STYLE[this.heroId] || "hand"] || "hand", pal: this.attackSkin ? [this.attackSkin.color, this.attackSkin.trail, "#ffffff"] : ["#ffffff", "#ffd166", "#ffffff"], motif: OMR.HERO_MOTIF[this.heroId] || "sparkle" }; },
    isMainWeapon(w) { return w.id === this.startWeaponId || (this.startWeaponEvo && w.id === this.startWeaponEvo); },
    fire(w) {
      const st0 = w.stats, p = this.player, HS = this.heroStyle();
      // The hero's *starting* weapon (and its evolution) keeps its bespoke skin + mechanical signature.
      // Every other weapon takes the hero's style: same stats, but it leaves from the hero's focal point
      // (staff bowl / bow / sword hand …) and is drawn in the hero's shape language and palette.
      const isMain = this.isMainWeapon(w), sk = isMain ? (this.attackSkin || OMR.ATTACK.rookie) : null;
      const st = Object.assign({}, st0, { color: HS.pal[0] });
      if (sk) Object.assign(st, {
        speed: this.sig("speed", st0.speed), area: this.sig("area", st0.area), pierce: this.sig("pierce", st0.pierce || 0),
        knock: this.sig("knock", st0.knock), homing: this.sig("homing", st0.homing), chain: this.sig("chain", st0.chain),
        count: this.sig("count", st0.count), burn: this.sig("burn", st0.burn), critBonus: this.sig("crit", st0.critBonus || 0)
      });
      const originKey = isMain && sk.origin ? sk.origin : HS.origin;
      const skin = sk ? sk.skin : "g_" + st.kind; // "g_<kind>" → Render.drawGenericProj (style-shaped)
      const pal = HS.pal, motif = HS.motif, wcol = st0.color;
      // Auto-aim: directional weapons target the nearest enemy (bombs: the enemy they will actually be lobbed at); fall back to movement direction.
      let bombTarget = null;
      if (st.kind === "bomb") { bombTarget = this.randomEnemyOnScreen() || this.nearestEnemy(p.x, p.y, 900); if (!bombTarget) { w.cd = 0.3; return; } }
      if (st.kind === "chain" && !this.nearestEnemy(p.x, p.y, st.range + 60)) { w.cd = 0.25; return; } // nobody in reach: no swing at the air, try again shortly
      const oAim = this.attackOrigin(originKey, w, 0), tgt = bombTarget || this.nearestEnemy(p.x, p.y, st.kind === "bolt" ? 800 : 560);
      const base = tgt ? Math.atan2(tgt.y - oAim.y, tgt.x - oAim.x) : Math.atan2(p.dirY, p.dirX);
      // The hero turns toward what they are attacking (unless it is straight above/below), and keeps facing it for a while,
      // so the arm swings the way the attack goes. Auras, orbits and sky-lightning are not directional.
      if (OMR.DIRECTIONAL[st.kind]) { this.faceHold = 1.5; const cx = Math.cos(base); if (cx > 0.2) p.face = 1; else if (cx < -0.2) p.face = -1; }
      const o0 = this.attackOrigin(originKey, w, base);
      // Attack animation: let the current swing finish before re-triggering, so many weapons don't strobe.
      if ((this.attackT || 0) < 0.55) { this.attackT = 1; this.attackAim = base; this.attackFlip = !this.attackFlip; } // alternate cuts for the sword combo
      const kit = OMR.kitFor(this.heroId, w); if (kit) this.pulseHand(kit.hand, w, st, base); // the hand holding this weapon starts its motion toward the target
      switch (st.kind) {
        case "slash": {
          for (let i = 0; i < st.count; i++) {
            const ang = base + (i === 0 ? 0 : (i % 2 === 1 ? 2.1 : -2.1));
            const cast = HS.style === "staff" || HS.style === "body"; // casters/slime: crescent spell at focal height, melee: ground-level swing
            this.mkProj({ type: "slash", skin, style: HS.style, pal, motif, wcol, x: o0.x + Math.cos(ang) * 10, y: o0.y + (cast ? 4 : 14) + Math.sin(ang) * 10, vx: Math.cos(ang) * st.speed, vy: Math.sin(ang) * st.speed, dmg: st.dmg, area: st.area, pierce: 99, life: st.life, knock: st.knock, color: st.color, trail: pal[1], angle: ang });
          }
          OMR.Audio.play(HS.motif === "die" ? "cards" : "whoosh"); break; // gambler's card fan
        }
        case "bolt": {
          const target = this.nearestEnemy(p.x, p.y, 800);
          for (let i = 0; i < st.count; i++) {
            const ang = target ? Math.atan2(target.y - o0.y, target.x - o0.x) + (i - (st.count - 1) / 2) * 0.4 : w.angle;
            this.mkProj({ type: "bolt", skin, style: HS.style, pal, motif, wcol, x: o0.x, y: o0.y, vx: Math.cos(ang) * st.speed, vy: Math.sin(ang) * st.speed, dmg: st.dmg, area: st.area, pierce: st.pierce, life: st.life, knock: st.knock, color: st.color, trail: pal[1], homing: st.homing, chain: st.chain, critBonus: st.critBonus || 0, target });
          }
          OMR.Audio.play("zap"); break;
        }
        case "arrows": {
          const spread = ((st.spread || 0) * Math.PI) / 180;
          for (let i = 0; i < st.count; i++) {
            const ang = st.count === 1 ? base : base + (i / (st.count - 1) - 0.5) * spread;
            this.mkProj({ type: "arrow", skin, style: HS.style, pal, motif, wcol, x: o0.x, y: o0.y, vx: Math.cos(ang) * st.speed, vy: Math.sin(ang) * st.speed, dmg: st.dmg, area: st.area, pierce: st.pierce, life: st.life, knock: st.knock, color: st.color, trail: pal[1], critBonus: st.critBonus || 0 });
          }
          OMR.Audio.play("shoot"); break;
        }
        case "knives": {
          for (let i = 0; i < st.count; i++) {
            let ang;
            if (st.allDirs) { w.angle += 0.9; ang = w.angle; } else ang = base + (i - (st.count - 1) / 2) * 0.12;
            this.mkProj({ type: "knife", skin, style: HS.style, pal, motif, wcol, x: o0.x, y: o0.y, vx: Math.cos(ang) * st.speed, vy: Math.sin(ang) * st.speed, dmg: st.dmg, area: st.area, pierce: st.pierce, life: st.life, knock: st.knock, color: st.color, trail: pal[1] });
          }
          OMR.Audio.play("knife"); break;
        }
        case "bomb": {
          const target = bombTarget;
          for (let i = 0; i < st.count; i++) {
            const ang = w.angle + i * 2.1; w.angle += 1.3;
            const tx = target.x + Math.cos(ang) * (i ? 60 : 0), ty = target.y + Math.sin(ang) * (i ? 60 : 0);
            this.mkProj({ type: "bomb", skin, style: HS.style, pal, motif, wcol, x: o0.x, y: o0.y, tx, ty, speed: st.speed, dmg: st.dmg, area: st.area, pierce: 99, life: 4, knock: st.knock, color: st.color, trail: pal[1], burn: !!st.burn });
          }
          OMR.Audio.play("whoosh"); break;
        }
        case "lightning": {
          const used = new Set();
          for (let i = 0; i < st.count; i++) {
            const t = this.randomEnemyOnScreen(); if (!t || used.has(t.id)) continue; used.add(t.id);
            this.strike(t.x, t.y, st, skin, pal[1], motif, w.id);
          }
          OMR.Audio.play("thunder"); break;
        }
        case "chain": { // Stormcaller: an arc leaps from his blade to the nearest foe, then on to the next — each jump weaker (Chain Storm: not weaker, and it forks)
          const first = this.nearestEnemy(o0.x, o0.y, st.range);
          if (!first) { w.cd = 0.25; return; }
          const seen = new Set([first.id]), targets = [first];
          for (let i = 0; i < st.chain; i++) { // every jump: the nearest enemy to the last one struck, within jump reach, never one already struck
            const last = targets[targets.length - 1]; let best = null, bd = st.jump * st.jump;
            for (const e of this.enemies) { if (e.dead || seen.has(e.id)) continue; const dx = e.x - last.x, dy = e.y - last.y, d = dx * dx + dy * dy; if (d < bd) { bd = d; best = e; } }
            if (!best) break; seen.add(best.id); targets.push(best);
          }
          let from = { x: o0.x, y: o0.y }, dmg = st.dmg, n = 0;
          for (const e of targets) {
            this.bolt(e.x, e.y, st.color, "chain", pal[1], motif, this.heroId, 0, { from: { x: from.x, y: from.y }, main: n === 0 });
            const dx = e.x - from.x, dy = e.y - from.y, l = Math.hypot(dx, dy) || 1, crit = this.rng() < this.stats.crit;
            this.hitEnemy(e, dmg * (crit ? 2 : 1), dx / l, dy / l, crit); from = e; dmg *= st.falloff; n++;
          }
          if (st.fork) { // Chain Storm: the first target also throws short forks at the enemies around it
            for (let f = 0, extra = 0; f < this.enemies.length && extra < st.fork; f++) {
              const e = this.enemies[f]; if (e.dead || seen.has(e.id) || Math.hypot(e.x - first.x, e.y - first.y) > st.jump) continue; seen.add(e.id); extra++;
              this.bolt(e.x, e.y, st.color, "chain", pal[1], motif, this.heroId, 0, { from: { x: first.x, y: first.y } });
              const dx = e.x - first.x, dy = e.y - first.y, l = Math.hypot(dx, dy) || 1; this.hitEnemy(e, st.dmg * 0.6, dx / l, dy / l, false);
            }
          }
          this.flash = Math.max(this.flash, 0.08); this.flashColor = pal[1];
          OMR.Audio.play(targets.length > 1 ? "thunder" : "zap"); break;
        }
        case "vortex": { // Cyclone: walks out of the staff toward the thickest crowd, dragging enemies with it
          const c = this.crowdPoint(110, 420), tgt = c || this.nearestEnemy(p.x, p.y, 900);
          for (let i = 0; i < st.count; i++) {
            const ox = i ? Math.cos(w.angle + i * 2.1) * 70 : 0, oy = i ? Math.sin(w.angle + i * 2.1) * 70 : 0;
            this.zones.push({ kind: "vortex", skin, hero: this.heroId, color: st.color, trail: pal[1], pal, motif, x: o0.x, y: o0.y, tx: (tgt ? tgt.x : p.x) + ox, ty: (tgt ? tgt.y : p.y) + oy, r: st.area, life: st.life, maxLife: st.life,
              dmg: st.dmg, tick: 0, tickEvery: st.tickEvery || 0.2, pull: st.pull || 150, speed: st.speed || 95, slow: !!st.slow, retarget: 0, seed: this.rng() * 100 });
          }
          w.angle += 1.7; this.ring(o0.x, o0.y, 28, st.color, 0.3); OMR.Audio.play("whoosh"); break;
        }
        case "stasis": { // Stasis: a bubble of stopped time on the thickest crowd
          const c = this.crowdPoint(120, 340), tgt = c || this.nearestEnemy(p.x, p.y, 900); if (!tgt) { w.cd = 0.4; return; }
          this.zones.push({ kind: "stasis", skin, hero: this.heroId, color: st.color, trail: pal[1], pal, x: tgt.x, y: tgt.y, r: st.area, life: st.life, maxLife: st.life, dmg: st.dmg, tick: 0, tickEvery: st.tickEvery || 0.3, burst: st.burst || 0, seed: this.rng() * 100 });
          this.flash = Math.max(this.flash, 0.08); this.flashColor = pal[1]; OMR.Audio.play("magnet"); break;
        }
        case "beam": { // Sunbeam: a beam from the book that sweeps across the target (count > 1: a wider, crossing sweep)
          const sweep = st.sweep || 1.2;
          for (let i = 0; i < st.count; i++) {
            const a0 = base + (st.count > 1 ? (i - (st.count - 1) / 2) * 0.9 : 0), dir = i % 2 ? -1 : 1, a1 = a0 - sweep * 0.5 * dir;
            this.fields.push({ kind: "beam", skin, hero: this.heroId, w, originKey, color: st.color, trail: pal[1], pal, motif, x: o0.x, y: o0.y, ang: a1, ang0: a1, ang1: a0 + sweep * 0.5 * dir,
              len: st.len || 240, width: st.area, dmg: st.dmg, tick: 0, tickEvery: st.tickEvery || 0.1, life: st.life, maxLife: st.life, burn: !!st.burn, burnT: 0, knock: st.knock || 1, seed: this.rng() * 100 });
          }
          OMR.Audio.play("zap"); break;
        }
      }
    },
    strike(x, y, st, skin, trail, motif, wid) {
      this.bolt(x, y, st.color, skin, trail, motif, this.heroId, st.area, { cloud: wid === "thunderhead" }); this.flash = Math.max(this.flash, 0.12); this.flashColor = trail || "#fff8c4"; // the ground ring is part of the strike's own art now
      const cb = (st.critBonus || 0);
      this.queryGrid(x, y, st.area + 60, (e) => {
        if (e.dead) return; const dx = e.x - x, dy = e.y - y, rr = st.area + e.r; if (dx * dx + dy * dy > rr * rr) return;
        const crit = this.rng() < this.stats.crit + 0.1 + cb; const l = Math.hypot(dx, dy) || 1;
        this.hitEnemy(e, st.dmg * (crit ? 2 : 1), dx / l, dy / l, crit);
      });
    },
    chainFrom(e, pr) {
      let n = 0;
      for (const o of this.enemies) {
        if (n >= pr.chain) break; if (o === e || o.dead || pr.chained.has(o.id)) continue;
        if (Math.hypot(o.x - e.x, o.y - e.y) < 190) {
          pr.chained.add(o.id); n++;
          this.bolt(o.x, o.y, pr.color, "chain", null, null, null, 0, { from: { x: e.x, y: e.y } });
          const crit = this.rng() < this.stats.crit; const dx = o.x - e.x, dy = o.y - e.y, l = Math.hypot(dx, dy) || 1;
          this.hitEnemy(o, pr.dmg * 0.7 * (crit ? 2 : 1), dx / l, dy / l, crit);
          e = o; // chain onward from the last hit
        }
      }
    },
    explode(pr) {
      const st_area = pr.area;
      this.ring(pr.x, pr.y, st_area, pr.color, 0.35); this.spawnParts(pr.x, pr.y, 16, pr.color, 260, 4); this.spawnParts(pr.x, pr.y, 8, pr.skin ? (pr.trail || "#fff3c4") : "#fff3c4", 160, 3);
      if (pr.skin === "gearbomb") this.spawnParts(pr.x, pr.y, 6, "#ffffff", 320, 3); // extra shrapnel sparks
      this.shake = Math.max(this.shake, 4); OMR.Audio.play("explode");
      this.queryGrid(pr.x, pr.y, st_area + 60, (e) => {
        if (e.dead) return; const dx = e.x - pr.x, dy = e.y - pr.y, rr = st_area + e.r; if (dx * dx + dy * dy > rr * rr) return;
        const crit = this.rng() < this.stats.crit; const l = Math.hypot(dx, dy) || 1;
        this.hitEnemy(e, pr.dmg * (crit ? 2 : 1), dx / l, dy / l, crit);
      });
      if (pr.burn) OMR.Audio.play("fire"); // firebomb: real flame burst under the explosion
      if (pr.burn) this.zones.push({ x: pr.x, y: pr.y, r: st_area * 0.75, life: 3.5, maxLife: 3.5, dps: pr.dmg * 0.3, tick: 0 });
    },

    updateProjectiles(dt) {
      for (const pr of this.projs) {
        pr.life -= dt;
        if (pr.type === "bomb") {
          const dx = pr.tx - pr.x, dy = pr.ty - pr.y, d = Math.hypot(dx, dy);
          if (d < 14 || pr.life <= 0) { this.explode(pr); pr.dead = true; continue; }
          pr.x += (dx / d) * pr.speed * dt; pr.y += (dy / d) * pr.speed * dt; continue;
        }
        if (pr.homing) {
          pr.retarget -= dt;
          if (!pr.target || pr.target.dead || pr.retarget <= 0) { pr.target = this.nearestEnemy(pr.x, pr.y, 520); pr.retarget = 0.12; }
          if (pr.target) {
            const ax = pr.target.x - pr.x, ay = pr.target.y - pr.y, al = Math.hypot(ax, ay) || 1, sp = Math.hypot(pr.vx, pr.vy) || 1;
            const k = Math.min(1, pr.homing * dt);
            pr.vx += ((ax / al) * sp - pr.vx) * k; pr.vy += ((ay / al) * sp - pr.vy) * k;
            const l = Math.hypot(pr.vx, pr.vy) || 1; pr.vx = (pr.vx / l) * sp; pr.vy = (pr.vy / l) * sp;
          }
        }
        pr.x += pr.vx * dt; pr.y += pr.vy * dt;
        if (pr.life <= 0) { pr.dead = true; continue; }
        if (pr.type === "slash") { pr.vx *= 0.85; pr.vy *= 0.85; }
        // hero attack trails: a few colored motes per projectile (bombs leave a trail along their lob)
        if (pr.skin && pr.type !== "slash" && this.parts.length < C.MAX_PARTICLES * 0.6 && this.rng() < (pr.type === "bomb" ? 0.5 : 0.35)) {
          pr.tt = (pr.tt || 0) + 1;
          this.parts.push({ type: "c", x: pr.x - pr.vx * 0.02 + (this.rng() - 0.5) * 6, y: pr.y - pr.vy * 0.02 + (this.rng() - 0.5) * 6, vx: (this.rng() - 0.5) * 20, vy: (this.rng() - 0.5) * 20 - 10, r: 1.5 + this.rng() * 1.5, life: 0.35, maxLife: 0.35, color: this.rng() < 0.5 ? pr.color : (pr.trail || pr.color), skin: pr.skin, motif: pr.motif });
        }
        const reach = pr.area + 60;
        this.queryGrid(pr.x, pr.y, reach, (e) => {
          if (pr.dead || e.dead) return;
          const dx = e.x - pr.x, dy = e.y - pr.y, rr = pr.area + e.r; if (dx * dx + dy * dy > rr * rr) return;
          if (pr.hit && pr.hit.has(e.id)) return;
          const crit = this.rng() < this.stats.crit + (pr.critBonus || 0);
          const kl = Math.hypot(pr.vx, pr.vy) || 1;
          this.hitEnemy(e, pr.dmg * (crit ? 2 : 1), pr.vx / kl, pr.vy / kl, crit, pr);
          if (pr.chain) { if (!pr.chained) pr.chained = new Set(); pr.chained.add(e.id); this.chainFrom(e, pr); }
          if (pr.pierce > 0) { if (!pr.hit) pr.hit = new Set(); pr.hit.add(e.id); pr.pierce--; } else pr.dead = true;
        });
      }
      if (this.projs.some((p) => p.dead)) this.projs = this.projs.filter((p) => !p.dead);
    },

    // Sustained directional powers: the Sunbeam (sweeps from the book).
    // Both stay anchored to the hand that casts them, tick damage along their reach, and may leave burning ground.
    updateFields(dt) {
      for (const f of this.fields) {
        f.life -= dt; f.tick -= dt;
        const o = this.attackOrigin(f.originKey, f.w, f.ang); f.x = o.x; f.y = o.y;
        if (f.kind === "beam") { const u = Math.min(1, Math.max(0, 1 - f.life / f.maxLife)); f.ang = f.ang0 + (f.ang1 - f.ang0) * (u * u * (3 - 2 * u)); } // smoothstep sweep
        else { // the jet re-aims at the nearest enemy, and the hero keeps facing where it goes
          const tgt = this.nearestEnemy(f.x, f.y, 320); if (tgt) { let d = Math.atan2(tgt.y - f.y, tgt.x - f.x) - f.ang; while (d > Math.PI) d -= TAU; while (d < -Math.PI) d += TAU; f.ang += Math.max(-6 * dt, Math.min(6 * dt, d)); }
          const cx = Math.cos(f.ang); if (cx > 0.2) this.player.face = 1; else if (cx < -0.2) this.player.face = -1; this.faceHold = Math.max(this.faceHold || 0, 0.2);
        }
        if (f.tick > 0) continue;
        f.tick = f.tickEvery;
        const ux = Math.cos(f.ang), uy = Math.sin(f.ang), hw = f.width * 0.5, tanH = Math.tan(f.half || 0.4);
        for (const e of this.enemies) {
          if (e.dead) continue;
          const dx = e.x - f.x, dy = e.y - f.y, along = dx * ux + dy * uy; if (along < -e.r || along > f.len) continue;
          const perp = Math.abs(dy * ux - dx * uy), reach = f.kind === "beam" ? hw + e.r * 0.8 : tanH * Math.max(0, along) + 10 + e.r * 0.8; if (perp > reach) continue;
          const crit = this.rng() < this.stats.crit;
          this.hitEnemy(e, f.dmg * (crit ? 2 : 1), ux * f.knock, uy * f.knock, crit); // the jet's knock shoves them back out of the flame
          if (this.parts.length < C.MAX_PARTICLES * 0.5 && this.rng() < 0.3) this.spawnParts(e.x, e.y - 6, 1, f.kind === "beam" ? "#ffffff" : f.trail, 60, 2, true);
        }
        if (f.burn) { f.burnT -= f.tickEvery; if (f.burnT <= 0 && this.zones.length < 24) { f.burnT = 0.22; const d = f.len * (0.35 + 0.6 * this.rng()); this.zones.push({ x: f.x + ux * d, y: f.y + uy * d, r: f.kind === "beam" ? 26 : 30, life: 2.2, maxLife: 2.2, dps: f.dmg * 0.9, tick: 0, color: f.kind === "beam" ? "#ffb13d" : "#ff7a2f" }); } }
      }
      if (this.fields.some((f) => f.life <= 0)) this.fields = this.fields.filter((f) => f.life > 0);
    },

    updateEnemyProjs(dt) {
      const p = this.player, W = this.ward, wd = W && W.w;
      if (wd && wd.lock && wd.lock.life <= 0) { wd.lock = null; wd.deflectT = 0.5; } // the shot it was turning is gone
      for (const b of this.eprojs) {
        b.life -= dt; b.px = b.x; b.py = b.y;
        if (W && !b.noward && b.life > 0) { // one shot at a time: the locked shot is bent until it is past; the next can be locked half a second later
          if (wd.lock === b) { if (!this.wardSteer(b, dt, p, W)) { wd.lock = null; wd.deflectT = 0.5; } }
          else if (!wd.lock && !(wd.deflectT > 0) && !b.turned && this.wardSteer(b, dt, p, W)) { wd.lock = b; b.turned = true; }
        }
        if (b.warded > 0) b.warded -= dt; b.x += b.vx * dt; b.y += b.vy * dt; if (b.spin !== undefined) b.spin += dt * 14;
        if (Math.hypot(b.x - p.x, b.y - p.y) < b.r + p.r) { this.hurtPlayer(b.dmg); b.life = 0; if (this.parts.length < C.MAX_PARTICLES) this.spawnParts(b.x, b.y, 4, b.kind === "bone" ? "#f6f6f6" : b.kind === "fire" ? "#ff9f43" : "#9dff57", 90, 2); }
      }
      if (this.eprojs.some((b) => b.life <= 0)) this.eprojs = this.eprojs.filter((b) => b.life > 0);
    },

    updateZones(dt) {
      for (const z of this.zones) {
        z.life -= dt; z.tick -= dt;
        if (z.kind === "vortex") { // the tornado walks toward the nearest enemy, dragging everything near into its funnel
          z.retarget -= dt; if (z.retarget <= 0) { z.retarget = 0.6; const c = this.nearestEnemy(z.x, z.y, 420); if (c) { z.tx = c.x; z.ty = c.y; } }
          const ddx = z.tx - z.x, ddy = z.ty - z.y, dd = Math.hypot(ddx, ddy); if (dd > 6) { z.x += (ddx / dd) * z.speed * dt; z.y += (ddy / dd) * z.speed * dt; }
          this.queryGrid(z.x, z.y, z.r * 1.8 + 60, (e) => {
            if (e.dead || e.def.boss || e.frozenT > 0) return; const ex = z.x - e.x, ey = z.y - e.y, l = Math.hypot(ex, ey) || 1; if (l > z.r * 1.8 + e.r) return;
            const k = (z.pull * (e.elite ? 0.4 : 1) * dt) / l; e.x += ex * k; e.y += ey * k; if (z.slow) e.slowT = Math.max(e.slowT, 0.3);
          });
          if (z.tick <= 0) { z.tick = z.tickEvery; this.queryGrid(z.x, z.y, z.r + 60, (e) => { if (e.dead) return; const ex = e.x - z.x, ey = e.y - z.y, rr = z.r + e.r; if (ex * ex + ey * ey > rr * rr) return; const crit = this.rng() < this.stats.crit, q = this.rng() * TAU; this.hitEnemy(e, z.dmg * (crit ? 2 : 1), Math.cos(q) * 0.4, Math.sin(q) * 0.4 - 0.3, crit); }); }
          continue;
        }
        if (z.kind === "stasis") { // time stops inside; bosses only slow; Event Horizon bursts when it collapses
          const tickNow = z.tick <= 0;
          this.queryGrid(z.x, z.y, z.r + 60, (e) => {
            if (e.dead) return; const ex = e.x - z.x, ey = e.y - z.y, rr = z.r + e.r; if (ex * ex + ey * ey > rr * rr) return;
            if (e.def.boss) e.slowT = Math.max(e.slowT, 0.25); else e.frozenT = Math.max(e.frozenT || 0, 0.12);
            if (tickNow) { const crit = this.rng() < this.stats.crit; this.hitEnemy(e, z.dmg * (crit ? 2 : 1), 0, 0, crit); }
          });
          if (tickNow) z.tick = z.tickEvery;
          if (z.life <= 0 && z.burst) {
            this.ring(z.x, z.y, z.r, z.color, 0.45); this.shake = Math.max(this.shake, 6); OMR.Audio.play("explode");
            this.queryGrid(z.x, z.y, z.r + 60, (e) => { if (e.dead) return; const ex = e.x - z.x, ey = e.y - z.y, rr = z.r + e.r; if (ex * ex + ey * ey > rr * rr) return; const l = Math.hypot(ex, ey) || 1; this.hitEnemy(e, z.burst, ex / l, ey / l, false); });
          }
          continue;
        }
        if (z.tick <= 0) {
          z.tick = 0.5;
          this.queryGrid(z.x, z.y, z.r + 60, (e) => { if (e.dead) return; if (Math.hypot(e.x - z.x, e.y - z.y) < z.r + e.r) this.hitEnemy(e, z.dps * 0.5, 0, 0, false, z); });
        }
      }
      if (this.zones.some((z) => z.life <= 0)) this.zones = this.zones.filter((z) => z.life > 0);
    },

    // ------------------------------------------------------------------ pickups
    dropGem(x, y, v) {
      const gs = this.gems;
      if (gs.length > C.MAX_GEMS * 0.5) { for (let i = gs.length - 1; i >= Math.max(0, gs.length - 40); i--) { const g = gs[i]; if (g.v === v && Math.abs(g.x - x) < 48 && Math.abs(g.y - y) < 48) { g.v += v; return; } } }
      if (gs.length >= C.MAX_GEMS) { const a = gs.shift(), b = gs.shift(); gs.push({ x: b.x, y: b.y, v: a.v + b.v, t: 0, pull: 0 }); }
      gs.push({ x: x + (this.rng() - 0.5) * 18, y: y + (this.rng() - 0.5) * 18, v, t: this.rng() * 6, pull: 0 });
    },
    updateGems(dt) {
      const p = this.player, pr = this.stats.pickup;
      for (const g of this.gems) {
        g.t += dt;
        const dx = p.x - g.x, dy = p.y - g.y, d = Math.hypot(dx, dy) || 1;
        if (g.pull > 0 || d < pr) { g.pull = Math.min(1500, g.pull + 2200 * dt); g.x += (dx / d) * g.pull * dt; g.y += (dy / d) * g.pull * dt; }
        if (d < 20) { g.dead = true; this.xp += g.v * this.stats.xpMul; OMR.Audio.play("gem"); }
      }
      if (this.gems.some((g) => g.dead)) this.gems = this.gems.filter((g) => !g.dead);
      while (this.xp >= this.xpNeed) { this.xp -= this.xpNeed; this.level++; this.xpNeed = C.xpNeed(this.level); this.pendingLevels++; if (this.firstLevelAt === null) this.firstLevelAt = this.time; }
    },
    updateDrops(dt) {
      const p = this.player, pr = this.stats.pickup + 14;
      for (const d of this.drops) {
        d.t += dt;
        if (Math.hypot(d.x - p.x, d.y - p.y) < pr + 10) { d.dead = true; this.collectDrop(d); }
      }
      if (this.drops.some((d) => d.dead)) this.drops = this.drops.filter((d) => !d.dead);
    },
    collectDrop(d) {
      if (d.type === "heart") { this.heal(Math.round(this.player.maxHp * 0.3)); OMR.Audio.play("heart"); }
      else if (d.type === "magnet") { for (const g of this.gems) g.pull = Math.max(g.pull, 500); OMR.Audio.play("magnet"); this.addText(this.player.x, this.player.y - 40, "MAGNET!", "#82aaff", 1, 18); }
      else if (d.type === "chest") this.openChest();
    },

    // ------------------------------------------------------------------ level-ups
    rollOptions(n, noEvo) {
      const rng = this.rng, pool = [];
      const push = (o, w) => pool.push({ o, w });
      for (const w of this.weapons) {
        const def = this.defOf(w.id);
        if (def.maxLevel > 1 && w.level < def.maxLevel) push({ kind: "weapon", id: w.id, level: w.level + 1 }, 10);
        if (!noEvo && def.evo && w.level >= def.maxLevel && !this.hasWeapon(def.evo.id) && this.passives[def.evo.with]) push({ kind: "evo", id: def.evo.id, from: w.id }, 1000);
      }
      if (this.weapons.length < C.WEAPON_SLOTS) for (const id in OMR.WEAPONS) if (!this.hasWeapon(id) && (!OMR.WEAPONS[id].exclusive || OMR.WEAPONS[id].exclusive === this.heroId)) push({ kind: "weapon", id, level: 1 }, 7);
      const pCount = Object.keys(this.passives).length;
      for (const id in this.passives) if (this.passives[id] < OMR.PASSIVES[id].maxLevel) push({ kind: "passive", id, level: this.passives[id] + 1 }, 9);
      if (pCount < C.PASSIVE_SLOTS) for (const id in OMR.PASSIVES) if (!(id in this.passives)) push({ kind: "passive", id, level: 1 }, 6);
      const out = [], items = pool.slice();
      while (out.length < n && items.length) {
        const total = items.reduce((a, b) => a + b.w, 0); let r = rng() * total, idx = 0;
        for (; idx < items.length; idx++) { r -= items[idx].w; if (r <= 0) break; }
        idx = Math.min(idx, items.length - 1); out.push(items[idx].o); items.splice(idx, 1);
      }
      while (out.length < n) out.push(out.length === 0 ? { kind: "heal" } : { kind: "coins" });
      return out;
    },
    weaponName(id) { return OMR.weaponName(id, this.heroId || this.charId || OMR.Save.data.char); },
    // card description in the hero's own terms: "Volley of arrows" never appears under "Holy Darts"
    weaponDesc(id) {
      const def = OMR.WEAPONS[id]; if (!def) return "";
      const h = this.heroId || this.charId || OMR.Save.data.char, style = OMR.HERO_STYLE[h] || "hand", noun = (OMR.WEAPON_NOUNS[h] || {})[id];
      if (style === "hand" && noun) { const n = noun.toLowerCase(); return ({ sword: `Sweeps a ${n} at the nearest enemy.`, bolt: `Hurls a ${n} that seeks out the nearest enemy.`, arrows: `A volley of ${n} at the nearest enemy.`, aura: `Creates a ${n} around you. Always on.`, bomb: `Lobs a ${n} at a random enemy. Explodes.`, knives: `Rapid ${n} at the nearest enemy.`, orbit: `${noun}: orbitals that circle you and grind enemies.`, lightning: `Calls a ${n} on a random enemy.` })[id] || def.desc; }
      return (OMR.STYLE_DESC[style] || {})[id] || def.desc;
    },
    describeOption(o) {
      if (o.kind === "weapon") { const def = OMR.WEAPONS[o.id]; const isNew = o.level === 1; const mod = isNew ? null : def.levels[o.level - 2]; return { icon: def.icon, name: this.weaponName(o.id), tag: isNew ? "New weapon" : `Lv ${o.level - 1} → ${o.level}`, desc: isNew ? this.weaponDesc(o.id) : OMR.describeMods(mod || {}, def.kind, def.unit), cls: "weapon" }; }
      if (o.kind === "passive") { const def = OMR.PASSIVES[o.id]; const isNew = !(o.id in this.passives); return { icon: def.icon, name: def.name, tag: isNew ? "New passive" : `Lv ${o.level - 1} → ${o.level}`, desc: def.desc, cls: "passive" }; }
      if (o.kind === "evo") { const def = OMR.EVOLUTIONS[o.id]; return { icon: def.icon, name: this.weaponName(o.id), tag: "Evolution", desc: def.desc, cls: "evo" }; }
      if (o.kind === "heal") return { icon: "🍖", name: "Roast Chicken", tag: "Heal", desc: "Restore 40 HP", cls: "passive" };
      return { icon: "🪙", name: "Coins", tag: "Bonus", desc: "+15 coins", cls: "passive" };
    },
    openLevelUp() {
      this.state = "levelup"; OMR.SDK.gameplayStop(); OMR.Audio.play("levelup"); OMR.Audio.duckMusic(0.55);
      this.currentOptions = this.rollOptions(3);
      OMR.UI.showLevelUp(this.currentOptions, this);
    },
    applyOption(o) {
      if (o.kind === "weapon") {
        const w = this.hasWeapon(o.id) ? this.weapons.find((x) => x.id === o.id) : null;
        if (w) w.level = o.level; else this.weapons.push(this.makeWeapon(o.id));
        OMR.Save.discover("weapons", o.id);
      } else if (o.kind === "passive") {
        this.passives[o.id] = o.level; OMR.Save.discover("passives", o.id);
      } else if (o.kind === "evo") {
        const i = this.weapons.findIndex((w) => w.id === o.from);
        if (i >= 0) { this.weapons[i] = this.makeWeapon(o.id); this.onEvolution(o.id); }
      } else if (o.kind === "heal") this.heal(40);
      else if (o.kind === "coins") this.coins += 15;
      this.computeStats();
      this.checkAchievements(false);
    },
    pickOption(o) {
      if (this.state !== "levelup") return;
      this.applyOption(o); this.pendingLevels = Math.max(0, this.pendingLevels - 1); OMR.Audio.play("pick");
      OMR.UI.updateBuildBar(this);
      if (this.pendingLevels > 0) { this.currentOptions = this.rollOptions(3); OMR.UI.showLevelUp(this.currentOptions, this); }
      else this.resumeFromLevelUp();
    },
    reroll() { if (this.state !== "levelup" || this.rerolls <= 0) return; this.rerolls--; OMR.Audio.play("click"); this.currentOptions = this.rollOptions(3); OMR.UI.showLevelUp(this.currentOptions, this); },
    skipOption() {
      if (this.state !== "levelup") return; this.coins += 10; this.pendingLevels = Math.max(0, this.pendingLevels - 1); OMR.Audio.play("coin");
      if (this.pendingLevels > 0) { this.currentOptions = this.rollOptions(3); OMR.UI.showLevelUp(this.currentOptions, this); } else this.resumeFromLevelUp();
    },
    resumeFromLevelUp() { this.state = "playing"; OMR.UI.hideLevelUp(); OMR.SDK.gameplayStart(); this.checkAchievements(false); },

    onEvolution(id) {
      OMR.Save.discover("evolutions", id); OMR.Save.data.totals.evolutions = (OMR.Save.data.totals.evolutions || 0) + 1;
      const def = OMR.EVOLUTIONS[id];
      this.flash = 0.7; this.flashColor = "#ffc93c"; this.shake = 10; OMR.Audio.play("evolve"); OMR.SDK.happytime();
      OMR.UI.banner(def.name + " unleashed"); this.ring(this.player.x, this.player.y, 320, "#ffc93c", 0.7);
      OMR.Save.save();
    },

    eligibleEvolution() {
      for (const w of this.weapons) { const def = this.defOf(w.id); if (def.evo && w.level >= def.maxLevel && this.passives[def.evo.with] && !this.hasWeapon(def.evo.id)) return { kind: "evo", id: def.evo.id, from: w.id }; }
      return null;
    },
    openChest() {
      this.chestsOpened++; OMR.Save.data.totals.chests = (OMR.Save.data.totals.chests || 0) + 1;
      OMR.Audio.play("chest"); this.slowT = 1.4; this.flash = 0.4; this.flashColor = "#ffc93c";
      const r = this.rng() - this.stats.luck * 0.35; let n = r < 0.14 ? 5 : r < 0.45 ? 3 : 1;
      const results = [];
      const evo = this.eligibleEvolution();
      if (evo) { this.applyOption(evo); results.push(evo); n = Math.max(0, n - 1); }
      for (let i = 0; i < n; i++) { const o = this.rollOptions(1, true)[0]; this.applyOption(o); results.push(o); }
      const c = 10 + Math.floor(this.rng() * 25); this.coins += c;
      this.ring(this.player.x, this.player.y, 160, "#ffc93c", 0.5);
      OMR.UI.showChest(results, c, this); OMR.UI.updateBuildBar(this);
      this.checkAchievements(false);
    },

    // ------------------------------------------------------------------ heroes
    // Legendary heroes (cost 0 + req) unlock automatically when the feat is met.
    // Buyable heroes whose milestone was just reached get a one-time "available" notice.
    grantHeroes() {
      const S = OMR.Save, granted = []; let available = null;
      for (const id of OMR.CHAR_ORDER) {
        const ch = OMR.CHARACTERS[id];
        if (S.data.unlocked.includes(id) || !OMR.reqMet(ch)) continue;
        if (ch.cost === 0) { S.data.unlocked.push(id); granted.push(ch); continue; }
        if (S.data.notified[id]) continue;
        // Announce the single cheapest newly-affordable hero once; the rest stay quiet (the results line tracks the next target anyway).
        if (S.data.coins >= ch.cost && (!available || ch.cost < available.cost)) available = ch;
        S.data.notified[id] = Date.now();
      }
      return { granted, available: available ? [available] : [] };
    },

    // ------------------------------------------------------------------ achievements
    checkAchievements(final) {
      const S = OMR.Save, T = S.data.totals, got = [];
      const cond = {
        first_blood: this.kills >= 1, century: this.kills >= 100, slayer: T.kills >= 1000, level20: this.level >= 20, level30: this.level >= 30,
        survive3: this.time >= 180, survive5: this.time >= 300, dawn: this.won || this.time >= 600, evolution: (T.evolutions || 0) >= 1,
        boss: (T.bosses || 0) >= 1, chests5: (T.chests || 0) >= 5, collector: S.discoveredCount() >= 10, daily3: (S.data.daily.streak || 0) >= 3, runs10: T.runs >= 10,
      };
      for (const a of OMR.ACHIEVEMENTS) {
        if (S.data.ach[a.id]) continue;
        if (!cond[a.id]) continue;
        S.data.ach[a.id] = Date.now(); got.push(a); S.addCoins(a.coins);
        if (!final) { OMR.UI.toast(`${a.name} · +${a.coins}`, { icon: "trophy" }); this.runAchievements.push(a); }
      }
      return got;
    },

    // ------------------------------------------------------------------ fx
    addText(x, y, text, color, life, size) { this.texts.push({ x, y, text: String(text), color, life, maxLife: life, size: size || 14, vy: -42 }); },
    spawnParts(x, y, n, color, speed, r, up) {
      for (let i = 0; i < n; i++) {
        if (this.parts.length >= C.MAX_PARTICLES) return;
        const a = this.rng() * TAU, s = speed * (0.3 + this.rng());
        this.parts.push({ type: "c", x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s - (up || 0), life: 0.35 + this.rng() * 0.35, maxLife: 0.7, r: (r || 3) * (0.6 + this.rng() * 0.8), color });
      }
    },
    ring(x, y, R, color, life) { if (this.parts.length >= C.MAX_PARTICLES) return; this.parts.push({ type: "ring", x, y, r: 0, R, life, maxLife: life, color }); },
    bolt(x, y, color, skin, trail, motif, hero, area, opts) { if (this.parts.length >= C.MAX_PARTICLES + 40) return; opts = opts || {}; this.parts.push({ type: "bolt", x, y, life: 0.42, maxLife: 0.42, color: color || "#fff176", skin: skin || null, trail: trail || null, motif: motif || null, hero: hero || null, area: area || 60, seed: this.rng() * 1000, cloud: !!opts.cloud, from: opts.from || null, main: !!opts.main }); }, // 0.42 s = descent → flash → afterglow (Render.strikePhase); main = the Stormcaller's arc from his own blade
    updateParticles(dt) {
      for (const p of this.parts) {
        p.life -= dt;
        if (p.type === "c") { p.x += p.vx * dt; p.y += p.vy * dt; p.vx *= 0.9; p.vy *= 0.9; }
        else if (p.type === "ring") p.r = p.R * (1 - p.life / p.maxLife);
      }
      if (this.parts.some((p) => p.life <= 0)) this.parts = this.parts.filter((p) => p.life > 0);
      for (const t of this.texts) { t.life -= dt; t.y += t.vy * dt; t.vy *= 0.92; }
      if (this.texts.some((t) => t.life <= 0)) this.texts = this.texts.filter((t) => t.life > 0);
    },
    updateFx(dt) {
      this.shake = Math.max(0, this.shake - 32 * dt); this.flash = Math.max(0, this.flash - 1.8 * dt); this.hurtFlash = Math.max(0, this.hurtFlash - 1.6 * dt);
      if (this.comboT > 0) { this.comboT -= dt; if (this.comboT <= 0) this.combo = 0; }
    },
    compact() {
      if (this.enemies.some((e) => e.dead)) this.enemies = this.enemies.filter((e) => !e.dead);
    },
  });
})();
