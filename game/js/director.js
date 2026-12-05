/* =====================================================================
   ONE MORE RUN — director.js
   Engagement Director: hidden pacing (build → peak → fade → relax), the
   "most profitable death window", the near-miss generator and the hook score.
   Modulates spawn DENSITY only. Never enemy stats, drops, prices or outcomes.
   Research + rationale: docs/ADDICTIVENESS.md
   ===================================================================== */
(function () {
  const OMR = window.OMR, C = OMR.CONFIG;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const rand = (r) => r[0] + Math.random() * (r[1] - r[0]);

  const BOSS_T = (OMR.EVENTS || []).filter((e) => e.type === "boss").map((e) => ({ t: e.t, msg: e.msg }));

  const Director = (OMR.Director = {
    D: OMR.DIRECTOR,
    // Player opt-out (pause → Pacing). Off = fixed spawn rate, no near-miss generator; the hook score and
    // the results framing still work. Disclosed and optional is what keeps adaptive pacing off the dark-pattern list.
    enabled() { const st = OMR.Save && OMR.Save.data && OMR.Save.data.settings; return !(st && st.pacing === false); },
    // ---------------------------------------------------------------- lifecycle
    reset(opts) {
      opts = opts || {};
      this.intensity = 0.12; this.phase = "build"; this.phaseT = 0; this.sustainFor = rand(this.D.pacing.sustain);
      this.relaxFor = rand(this.D.pacing.relax);
      this.peaks = 0; this.relaxes = 0; this.lastRelaxEnd = -1e9; this.lastPeakAt = -1e9;
      this.deathWindowOpen = false; this.windowHighT = 0; this.nearMissUsed = false; this.nearMissAt = null;
      this.deathInWindow = false; this.deathWindowLog = []; this.firstWindowAt = null;
      this.spawnRate = 1; this.coinTarget = null; this.coinTargetName = ""; this.goal = null;
      this.runIndex = opts.runIndex || 0; this.prevBest = opts.prevBest || 0;
      this.leanT = 0; this.wasBossUp = false; this.elitesSeen = 0;
    },
    // ---------------------------------------------------------------- goals & prices
    // Current visible goal: the next boss (fixed event) or dawn. `frac` runs 0..1 across the goal.
    // The goal of a segment is *beating* its boss, not reaching it: while a boss is alive you are at the
    // goal (frac 0.9), so dying mid-fight is the strongest near-miss there is — never a "cheap" death.
    goalAt(t, G) {
      const bossAlive = !!(G && G.boss && !G.boss.dead);
      if (bossAlive) return { label: G.boss.def.name, at: t, start: t, frac: 0.9, boss: true };
      for (let i = 0; i < BOSS_T.length; i++) {
        const b = BOSS_T[i]; if (b.t > t) { const prev = i === 0 ? 0 : BOSS_T[i - 1].t; return { label: b.msg || "Boss", at: b.t, start: prev, frac: (t - prev) / (b.t - prev) }; }
      }
      if (t < C.RUN_LENGTH) return { label: "dawn", at: C.RUN_LENGTH, start: BOSS_T.length ? BOSS_T[BOSS_T.length - 1].t : 0, frac: (t - (BOSS_T.length ? BOSS_T[BOSS_T.length - 1].t : 0)) / Math.max(1, C.RUN_LENGTH - (BOSS_T.length ? BOSS_T[BOSS_T.length - 1].t : 0)) };
      return null;
    },
    // The next visible price the player is saving towards: cheapest locked hero, else cheapest upgrade.
    coinTargetFor(S) {
      S = S || (OMR.Save && OMR.Save.data) || { unlocked: [], upgrades: {}, coins: 0 };
      const ch = OMR.CHARACTERS;
      const locked = OMR.CHAR_ORDER.filter((id) => ch[id] && ch[id].cost > 0 && !(S.unlocked || []).includes(id)).sort((a, b) => ch[a].cost - ch[b].cost);
      if (locked.length) return { price: ch[locked[0]].cost, name: ch[locked[0]].name };
      const up = OMR.META_UPGRADES || OMR.UPGRADES;
      if (up && OMR.upgradeCost) {
        const k = Object.keys(up).filter((id) => (S.upgrades[id] || 0) < up[id].maxLevel).sort((a, b) => OMR.upgradeCost(a, S.upgrades[a] || 0) - OMR.upgradeCost(b, S.upgrades[b] || 0))[0];
        if (k) return { price: OMR.upgradeCost(k, S.upgrades[k] || 0), name: up[k].name };
      }
      return null;
    },
    // ---------------------------------------------------------------- THE death window
    // "How profitable would dying right now be?" 0..1. Pure function of observable state; used by
    // the spawner (lean-in) and by the near-miss generator. Never forces a death.
    windowScore(G) {
      const W = this.D.window, t = G.time, S = (OMR.Save && OMR.Save.data) || {};
      const grace = (this.runIndex === 0 ? W.firstRunGrace : 0);
      if (t < W.minTime + grace) return 0;
      const goal = this.goalAt(t, G); if (!goal) return 0;
      this.goal = goal;
      // Hard gate: never before the midpoint of the current visible goal (goal-gradient, Kivetz 2006;
      // Koo & Fishbach 2012 — the pull switches to "remaining" only past the midpoint).
      if (goal.frac < W.goalMid) return 0;
      const best = Math.max(this.prevBest || 0, (S.best && S.best.time) || 0);
      // (1) goal proximity — past the midpoint of the current visible goal (goal-gradient)
      const g = clamp((goal.frac - W.goalMid) / (1 - W.goalMid), 0, 1);
      // (2) run vs previous best — the loss must read as a near-record, not a regression
      const b = best > 0 ? clamp((t / best - 0.4) / (W.runVsBest - 0.4), 0, 1) : 0.5;
      // (3) what this run would bank vs the next visible price. Both "just short" (goal-gradient) and
      //     "now you can afford it" (every death leaves you stronger) are strong endings; a payout too
      //     small to matter is a weak one. Monotone: full pull once ≥ 60 % of the price.
      const ct = this.coinTargetFor(S);
      let c = 0;
      if (ct) {
        this.coinTarget = ct.price; this.coinTargetName = ct.name;
        // bank + what this run would pay out if it ended now (the same number the results screen credits)
        const projected = (S.coins || 0) + (C.coinsFor ? C.coinsFor(G) : 0);
        c = clamp((projected / ct.price) / W.coinLow, 0, 1);
      }
      // (4) engagement: a death in the thick of a fight reads as a fight (peak-end), not a stray hit
      const f = clamp(this.intensity / W.flowLow, 0, 1);
      return g * 0.4 + b * 0.2 + c * 0.25 + f * 0.15;
    },
    // Factors exposed for the results screen / tests
    windowFactors(G) {
      const s = this.windowScore(G), out = { score: s, goal: this.goal, coinTarget: this.coinTarget, coinTargetName: this.coinTargetName };
      return out;
    },
    // ---------------------------------------------------------------- near-miss
    // Decide (once per run, ~30 % of in-window deaths) whether a lethal hit becomes a "Death's door"
    // survival at 1 HP. Returns true when the save is granted.
    rollNearMiss(G) {
      const N = this.D.nearMiss;
      if (this.nearMissUsed || G.time < N.minTime) return false;
      if (this.nearMissAt !== null && G.time - this.nearMissAt < N.minGap) return false;
      if (this.windowScore(G) < 0.55) return false;
      if (Math.random() >= N.chance) return false;
      this.nearMissUsed = true; this.nearMissAt = G.time; return true;
    },
    // ---------------------------------------------------------------- per-step
    update(G, dt) {
      const I = this.D.intensity, P = this.D.pacing, t = G.time;
      const bossUp = !!G.boss; // real bosses only: an elite you run past must not freeze the pacing
      // A boss kill is the run's biggest peak → force a relax right after it (L4D), so the player is
      // never killed while drained and the next build-up hits harder.
      if (this.wasBossUp && !bossUp && !G.endless) { this.phase = "relax"; this.phaseT = 0; this.relaxFor = rand(P.relax) * 0.8; this.relaxes++; }
      this.wasBossUp = bossUp;
      // elite appearing = a spike (not a hold: an elite you run past must not freeze pacing)
      const elites = G.enemies ? G.enemies.reduce((n, e) => n + (e.elite && !e.dead ? 1 : 0), 0) : 0;
      if (elites > (this.elitesSeen || 0)) this.intensity = clamp(this.intensity + I.eliteSpike, 0, I.max);
      this.elitesSeen = elites;
      // intensity: rises on events (see onDamage/onKill), decays otherwise; faster decay in relax
      this.intensity = Math.max(0, this.intensity - (I.decay + (this.phase === "relax" ? I.decayRelax : 0)) * dt);
      // pacing state machine — bosses are exempt from pacing (L4D)
      if (bossUp) { /* hold */ }
      else if (this.phase === "build") {
        if (this.intensity >= P.buildTarget && t >= P.firstPeakAt && t - this.lastPeakAt > 8) { this.phase = "peak"; this.phaseT = 0; this.sustainFor = rand(P.sustain); this.peaks++; this.lastPeakAt = t; }
      } else if (this.phase === "peak") {
        this.phaseT += dt; if (this.phaseT >= this.sustainFor) { this.phase = "fade"; this.phaseT = 0; }
      } else if (this.phase === "fade") {
        this.phaseT += dt; if (this.phaseT >= P.fade) { this.phase = "relax"; this.phaseT = 0; this.relaxFor = rand(P.relax); this.relaxes++; }
      } else if (this.phase === "relax") {
        this.phaseT += dt; if (this.phaseT >= this.relaxFor) { this.phase = "build"; this.phaseT = 0; this.lastRelaxEnd = t; }
      }
      // death window
      const w = this.windowScore(G);
      this.deathWindowOpen = w >= 0.55;
      if (this.deathWindowOpen) { this.leanT += dt; if (this.firstWindowAt === null) this.firstWindowAt = t; }
      // spawn density by phase
      const R = P.spawnRate;
      let rate = this.phase === "peak" ? R.peak : this.phase === "fade" ? R.fade : this.phase === "relax" ? R.relax : R.build;
      if (this.deathWindowOpen) rate = Math.min(1.9, rate * 1.25);  // lean in, capped
      // …and ease off slightly while it is closed (never during a peak: amplitude is preserved, only the
      // frequency of pressure moves — L4D). This is what keeps cheap deaths out of the post-boss stretch.
      else if (t >= this.D.window.minTime + (this.runIndex === 0 ? this.D.window.firstRunGrace : 0) && this.phase !== "peak") rate *= 0.88;
      if (this.phase === "relax" && t - this.lastRelaxEnd < P.minRelaxGap) rate = Math.max(rate, 0.8);
      if (t < 20) rate = 1;                 // opening seconds untouched
      if (t < P.firstPeakAt) rate = 1;      // no peaks/relaxes before the first-session grace
      if (bossUp || G.endless) rate = 1;    // bosses & endless: vanilla
      if (G.lowHp) rate *= 0.85;            // a dying player gets a lighter screen — not a save
      rate = clamp(rate, 0.5, 1.9);         // hard bounds: never a walk in the park, never a wall
      if (G.lowHp) this.intensity = Math.max(this.intensity, 0.3);
      else if (this.phase === "build" && !bossUp && t > 20) this.intensity = Math.max(this.intensity, 0.18);
      if (bossUp) this.intensity = Math.max(this.intensity, 0.5);
      this.spawnRate = rate;
      return rate;
    },
    onDamage(G, frac) { this.intensity = clamp(this.intensity + this.D.intensity.damageGain * frac * 100, 0, this.D.intensity.max); },
    onKill(G, x, y) {
      const p = G.player; if (!p) return;
      const d = Math.hypot(x - p.x, y - p.y); if (d > this.D.intensity.killRadius) return;
      const gain = this.D.intensity.killGain * (1 - d / this.D.intensity.killRadius);
      this.intensity = clamp(this.intensity + gain, 0, this.D.intensity.max);
    },
    // ---------------------------------------------------------------- hook score
    // "Addictiveness factor" 0..100 from observable behaviour. Higher = the loop is working.
    // Weights: restart rate (did they go again?), runs/session, share of deaths in the window,
    // session length, daily streak. All inputs are things the player did — never things we did.
    hook(inputs) {
      const H = this.D.hook;
      const s = (v, target) => clamp(v / target, 0, 1);
      const restart = s(inputs.restartRate, H.targetRestarts);       // 0..1 (1 = every death → another run)
      const runs = s(inputs.runsPerSession, H.targetRuns);
      const win = s(inputs.deathsInWindow, H.targetWindow);          // ratio 0..1 vs 30 % target
      const sess = s(inputs.sessionMinutes, H.targetSessionMin);
      const streak = s(inputs.streak, H.targetStreak);
      const raw = restart * H.restartWeight + runs * H.runsWeight + win * H.windowWeight + sess * H.sessionWeight + streak * H.streakWeight;
      return Math.round(clamp(raw, 0, 1) * 100 / (H.restartWeight + H.runsWeight + H.windowWeight + H.sessionWeight + H.streakWeight));
    },
  });
})();
