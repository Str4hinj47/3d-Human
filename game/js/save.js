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
      settings: { sfx: true, music: true },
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
})();
