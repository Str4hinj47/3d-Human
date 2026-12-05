/* save.js — persistent progress (localStorage; synced through CrazyGames data module when available) */
(function () {
  const OMR = window.OMR;
  const KEY = "omr_save_v1";

  function defaults() {
    return {
      v: 2, coins: 0, upgrades: {}, char: "rookie", unlocked: ["rookie"],
      codex: { weapons: {}, passives: {}, evolutions: {} },
      ach: {},
      best: { time: 0, kills: 0, level: 0, dawn: false },
      totals: { kills: 0, runs: 0, playtime: 0, chests: 0, bosses: 0, evolutions: 0 },
      daily: { lastKey: null, streak: 0, bestStreak: 0, best: {} }, // best[YYYYMMDD] = { time, kills, level }
      settings: { sfx: true, music: true, pacing: true }, // pacing = Engagement Director (density-only; see docs/ADDICTIVENESS.md)
      notified: {}, // heroes whose milestone was reached (so we toast once)
    };
  }
  const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);
  function merge(base, src) {
    if (!isObj(src)) return base;
    for (const k in src) {
      if (isObj(base[k]) && isObj(src[k])) merge(base[k], src[k]);
      else if (src[k] !== undefined) base[k] = src[k];
    }
    return base;
  }
  // Older saves used hero ids knight/mage/ranger/tank → map onto the new roster.
  const HERO_MIGRATION = { knight: "knight", mage: "acolyte", ranger: "scout", tank: "warden" };
  function migrate(data) {
    const C = OMR.CHARACTERS;
    const map = (arr) => Array.from(new Set(arr.map((id) => HERO_MIGRATION[id] || id).filter((id) => C[id])));
    data.char = HERO_MIGRATION[data.char] || data.char;
    if (data.settings) delete data.settings.dev;
    data.unlocked = Array.isArray(data.unlocked) ? map(data.unlocked) : [];
    if (!data.unlocked.includes("rookie")) data.unlocked.unshift("rookie");
    if (!C[data.char] || !data.unlocked.includes(data.char)) data.char = "rookie";
    // Buyable heroes that were purchased must stay unlocked even if a future version changes their gating
    for (const id of data.unlocked) { if (C[id] && C[id].cost > 0) delete data.notified?.[id]; }
    // Legendaries auto-grant once their feat has been met (evaluate against the data being migrated)
    for (const id of OMR.CHAR_ORDER) { const ch = C[id]; if (ch.cost === 0 && ch.req && !data.unlocked.includes(id) && OMR.reqMet(ch, data)) data.unlocked.push(id); }
    return data;
  }

  const S = (OMR.Save = {
    data: defaults(),
    defaults, migrate,
    load() {
      try {
        const raw = localStorage.getItem(KEY);
        if (raw) this.data = migrate(merge(defaults(), JSON.parse(raw)));
      } catch (e) { /* corrupted → fresh */ }
      return this.data;
    },
    // Take cloud copy if it's "further" (more runs played) than local.
    mergeRemote(remote) {
      if (!isObj(remote)) return;
      const local = this.data;
      const remoteRuns = (remote.totals && remote.totals.runs) || 0;
      if (remoteRuns > (local.totals.runs || 0)) this.data = migrate(merge(defaults(), remote));
    },
    save() {
      try { localStorage.setItem(KEY, JSON.stringify(this.data)); } catch (e) {}
      OMR.SDK && OMR.SDK.ready && OMR.SDK.dataSet(KEY, this.data);
    },
    reset() { this.data = defaults(); try { localStorage.removeItem(KEY); } catch (e) {} },

    // ---- test build ----
    // Everything unlocked + maxed, so the whole game can be tried without grinding. On when CONFIG.UNLOCK_ALL is set,
    // on the Arena preview host, or with ?unlock=all in the URL. Never on in the normal release paths.
    testBuild() {
      const C = OMR.CONFIG || {};
      if (C.UNLOCK_ALL) return true;
      if (!C.DEV) return false; // release builds (tools/build.js): no URL or preview-host cheats
      try { if (/(^|\.)e2b\.app$/i.test(location.hostname || "")) return true; } catch (e) {}
      try { return /[?&]unlock=all\b/.test(location.search || ""); } catch (e) { return false; }
    },
    // Idempotent and never lowers anything: all 14 heroes, every meta upgrade at max, 9999+ coins, every feat's
    // condition met (level 20, 10 bosses, 10 chests, 5-day streak, dawn, full codex). Achievements are left alone on
    // purpose — they still pop (and pay out) while you play.
    unlockAll() {
      const d = this.data, C = OMR.CONFIG, num = (o, k, v) => { o[k] = Math.max(o[k] || 0, v); };
      d.unlocked = OMR.CHAR_ORDER.slice();
      d.upgrades = d.upgrades || {}; for (const m of OMR.META) d.upgrades[m.id] = Math.max(d.upgrades[m.id] || 0, m.max);
      d.coins = Math.max(d.coins || 0, 9999);
      d.best = d.best || {}; num(d.best, "level", 20); num(d.best, "time", C.RUN_LENGTH); d.best.dawn = true;
      d.totals = d.totals || {}; num(d.totals, "bosses", 10); num(d.totals, "chests", 10);
      d.daily = d.daily || {}; num(d.daily, "bestStreak", 5);
      d.codex = d.codex || {}; const now = Date.now();
      for (const [cat, table] of [["weapons", OMR.WEAPONS], ["passives", OMR.PASSIVES], ["evolutions", OMR.EVOLUTIONS]]) { d.codex[cat] = d.codex[cat] || {}; for (const id in table) if (!d.codex[cat][id]) d.codex[cat][id] = now; }
      d.notified = d.notified || {}; for (const id of OMR.CHAR_ORDER) if (!d.notified[id]) d.notified[id] = now; // no "hero available" notices for heroes you already have
      return d;
    },

    // ---- helpers ----
    discover(cat, id) {
      if (!this.data.codex[cat]) this.data.codex[cat] = {};
      if (this.data.codex[cat][id]) return false;
      this.data.codex[cat][id] = Date.now();
      return true;
    },
    discoveredCount() {
      const c = this.data.codex; let n = 0;
      for (const k in c) for (const id in c[k]) n++;
      return n;
    },
    totalCodex() {
      return Object.keys(OMR.WEAPONS).length + Object.keys(OMR.PASSIVES).length + Object.keys(OMR.EVOLUTIONS).length;
    },
    addCoins(n) { this.data.coins = Math.max(0, (this.data.coins || 0) + n); },
  });

  // ====================================================================== ENGAGEMENT (hook score)
  // Session-level bookkeeping for the hook ("addictiveness factor") score. Everything is derived from
  // what the player did: restarts, runs per session, where deaths landed, time played, daily streak.
  // It is shown to the player as a "Comeback meter" on the results screen — there is no dev panel.
  const SESSION_IDLE_MS = 30 * 60 * 1000; // a gap longer than this starts a new session
  const E = (OMR.Engagement = {
    sessionStart: Date.now(), lastRunEnd: Date.now(), runsThisSession: 0, restarts: 0, deaths: 0, deathsInWindow: 0,
    nearMisses: 0, playMs: 0, lastHook: 0, lastInputs: null,
    // Endowed progress: the hero/upgrade bar starts partially filled on the first session (with a reason).
    endowment: { fraction: 0.4, reason: "Night-watch bonus" },
    load() {
      const S = OMR.Save.data, now = Date.now();
      const st = S.engagement || (S.engagement = {});
      if (!st.sessionStart || now - (st.lastRunEnd || 0) > SESSION_IDLE_MS) { st.sessionStart = now; st.runsThisSession = 0; st.restarts = 0; st.deaths = 0; st.deathsInWindow = 0; st.nearMisses = 0; st.playMs = 0; }
      Object.assign(this, st);
      this.lastInputs = null;
      return this;
    },
    restartRate() { return this.deaths > 0 ? this.restarts / this.deaths : (this.runsThisSession > 1 ? 1 : 0); },
    inputs() {
      const streak = (OMR.Save.data.daily && OMR.Save.data.daily.streak) || 0;
      return { restartRate: this.restartRate(), runsPerSession: this.runsThisSession, deathsInWindow: this.deaths > 0 ? this.deathsInWindow / this.deaths : 0, sessionMinutes: this.playMs / 60000, streak };
    },
    hook() { const i = this.inputs(); this.lastInputs = i; this.lastHook = OMR.Director ? OMR.Director.hook(i) : 0; return this.lastHook; },
    // Called from Game.finishRun
    recordRun(r) {
      this.load();
      this._snapshot = { runsThisSession: this.runsThisSession, deaths: this.deaths, deathsInWindow: this.deathsInWindow, nearMisses: this.nearMisses, playMs: this.playMs };
      this.runsThisSession++; this.playMs += (r.time || 0) * 1000;
      if (!r.won) { this.deaths++; if (r.deathWindow) this.deathsInWindow++; }
      if (r.nearMiss) this.nearMisses++;
      this.lastRunEnd = Date.now();
      this.hook();
      this.persist();
    },
    // Called when the player starts another run after a death (results → Play again / Restart)
    recordRestart() { this.restarts++; this.persist(); },
    // A rewarded revive continues the same run: take the last recordRun back off the books (Game.revive)
    undoLastRun() { if (!this._snapshot) return; Object.assign(this, this._snapshot); this._snapshot = null; this.persist(); },
    persist() {
      const st = (OMR.Save.data.engagement = OMR.Save.data.engagement || {});
      Object.assign(st, { sessionStart: this.sessionStart, lastRunEnd: this.lastRunEnd, runsThisSession: this.runsThisSession, restarts: this.restarts, deaths: this.deaths, deathsInWindow: this.deathsInWindow, nearMisses: this.nearMisses, playMs: this.playMs });
      OMR.Save.save();
    },
  });
})();
