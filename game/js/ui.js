/* =====================================================================
   ONE MORE RUN — ui.js
   DOM overlays: title, HUD, level-up cards, chest reveal, pause, results,
   dawn, upgrades, codex, heroes, toasts, banners, sharing.
   All icons come from OMR.icon() (icons.js) — no emoji in any string here.
   ===================================================================== */
(function () {
  const OMR = window.OMR, C = OMR.CONFIG;
  // Null-safe lookup: if the markup and this script ever disagree (stale cache, partial load),
  // updates go to a detached element instead of crashing boot with "null.textContent".
  const $ = (id) => document.getElementById(id) || document.createElement(/^screen-/.test(id) ? "div" : /^btn-/.test(id) ? "button" : /portrait/.test(id) ? "canvas" : "div");
  const fmtN = (n) => (n >= 10000 ? (n / 1000).toFixed(1).replace(/\.0$/, "") + "k" : String(Math.round(n)));
  const SCREENS = ["title", "levelup", "pause", "results", "dawn", "upgrades", "codex", "chars"];
  const IDS = [
    "hud", "xpfill", "lvltext", "hpfill", "hptext", "timer", "night", "night-fill", "kills", "coins", "bossbar", "bossname", "bossfill", "banner", "buildbar",
    "btn-play", "btn-daily", "btn-upgrades", "btn-codex", "btn-chars", "btn-sfx", "btn-music", "btn-mute", "btn-pause",
    "t-coins", "t-best", "t-streak", "t-char-name", "t-portrait", "daily-badge", "up-badge", "codex-badge",
    "lu-cards", "btn-reroll", "reroll-n", "btn-skip",
    "btn-resume", "btn-p-sfx", "btn-p-music", "btn-p-pacing", "btn-restart", "btn-quit",
    "res-title", "res-time", "res-near", "res-level", "res-kills", "res-boss", "res-chests", "res-build", "res-coins", "res-ach", "res-next",
    "res-hook", "hook-label", "hook-value", "hook-fill", "hook-hint",
    "btn-again", "btn-res-revive", "btn-res-double", "btn-res-chars", "btn-res-upgrades", "btn-res-share", "btn-res-menu",
    "btn-endless", "btn-dawn-results", "up-coins", "up-grid", "codex-tabs", "codex-grid", "codex-count", "char-grid", "char-detail", "char-coins",
    "chest-reveal", "chest-lines", "toasts", "loading",
  ];

  const UI = (OMR.UI = {
    el: {}, bannerT: null, chestT: null, _last: {}, _overlayFrom: "title",
    ic: (name, cls) => OMR.icon(name, cls),

    init() {
      for (const id of IDS) this.el[id] = $(id);
      for (const s of SCREENS) this.el["screen-" + s] = $("screen-" + s);
      // Static icons: any element with data-icon="key" gets the svg injected as its first child.
      document.querySelectorAll("[data-icon]").forEach((n) => n.insertAdjacentHTML("afterbegin", OMR.icon(n.dataset.icon)));

      const on = (id, fn) => { const b = this.el[id]; if (b) b.addEventListener("click", (e) => { e.preventDefault(); OMR.Audio.unlock(); OMR.Audio.play("click"); fn(e); }); };
      on("btn-play", () => this.startRunFlow("normal"));
      on("btn-daily", () => this.startRunFlow("daily"));
      on("btn-upgrades", () => this.showUpgrades("title"));
      on("btn-codex", () => this.showCodex("weapons"));
      on("btn-chars", () => this.showChars("title"));
      on("btn-sfx", () => this.toggleSfx());
      on("btn-p-sfx", () => this.toggleSfx());
      on("btn-music", () => this.toggleMusic());
      on("btn-p-music", () => this.toggleMusic());
      on("btn-p-pacing", () => this.togglePacing());
      on("btn-mute", () => this.toggleAll());
      on("btn-pause", () => this.pause());
      on("btn-resume", () => this.resumeFlow());
      on("btn-restart", () => { this.hideAll(); this.startRunFlow(OMR.Game.mode, true); });
      on("btn-quit", () => this.quitToMenu());
      on("btn-reroll", () => OMR.Game.reroll());
      on("btn-skip", () => OMR.Game.skipOption());
      on("btn-again", () => this.startRunFlow((OMR.Game.lastResult && OMR.Game.lastResult.mode) || "normal"));
      on("btn-res-revive", () => this.rewardedRevive());
      on("btn-res-double", () => this.rewardedDouble());
      on("btn-res-chars", () => this.showChars("results"));
      on("btn-res-upgrades", () => this.showUpgrades("results"));
      on("btn-res-share", () => this.share(OMR.Game.lastResult));
      on("btn-res-menu", () => this.quitToMenu());
      on("btn-endless", () => OMR.Game.continueEndless());
      on("btn-dawn-results", () => OMR.Game.finishRun(true));
      document.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => { OMR.Audio.play("click"); this.closeOverlay(); }));
    },

    // ---------------------------------------------------------------- screens
    show(name) { for (const s of SCREENS) this.el["screen-" + s].classList.toggle("hidden", s !== name); this.resetInput(); },
    // Overlays swallow pointer events, so drop any stale joystick/mouse state when one opens.
    resetInput() { const I = OMR.Input; if (!I) return; I.touch = null; I.mouse.down = false; },
    hideAll() { for (const s of SCREENS) this.el["screen-" + s].classList.add("hidden"); },
    showHUD(v) { this.el.hud.classList.toggle("hidden", !v); if (v) this._last = {}; },
    hideLoading() { this.el.loading.classList.add("hidden"); },

    showTitle() { this.hideAll(); this.showHUD(false); this.refreshTitle(); this.show("title"); },
    refreshTitle() {
      const S = OMR.Save.data, E = this.el, ch = OMR.CHARACTERS[S.char] || OMR.CHARACTERS.rookie;
      E["t-coins"].textContent = fmtN(S.coins);
      E["t-best"].textContent = C.fmtTime(S.best.time || 0);
      E["t-streak"].textContent = String(S.daily.streak || 0);
      E["t-char-name"].textContent = ch.name;
      this._titleLook = ch.look;
      E["daily-badge"].textContent = S.daily.streak ? `Streak ${S.daily.streak}` : "New seed daily";
      const ready = OMR.META.filter((m) => (S.upgrades[m.id] || 0) < m.max && S.coins >= C.metaCost(S.upgrades[m.id] || 0)).length;
      E["up-badge"].textContent = ready ? `${ready} ready` : "";
      const d = OMR.Save.discoveredCount(), t = OMR.Save.totalCodex();
      E["codex-badge"].textContent = d < t ? `${d} / ${t}` : "Complete";
      this.refreshSettings();
    },
    refreshSettings() {
      const st = OMR.Save.data.settings, E = this.el, on = (el, v) => { el.classList.toggle("off", !v); el.setAttribute("aria-pressed", v ? "true" : "false"); };
      E["btn-sfx"].innerHTML = OMR.icon(st.sfx ? "volume-2" : "volume-x"); on(E["btn-sfx"], st.sfx);
      E["btn-music"].innerHTML = OMR.icon(st.music ? "audio-lines" : "audio-lines-off"); on(E["btn-music"], st.music);
      on(E["btn-p-sfx"], st.sfx); on(E["btn-p-music"], st.music); on(E["btn-p-pacing"], st.pacing !== false);
      E["btn-mute"].innerHTML = OMR.icon(st.sfx || st.music ? "volume-2" : "volume-x"); on(E["btn-mute"], st.sfx || st.music);
    },
    toggleSfx() { const st = OMR.Save.data.settings; st.sfx = !st.sfx; OMR.Audio.setSfx(st.sfx); OMR.Save.save(); this.refreshSettings(); },
    toggleMusic() { const st = OMR.Save.data.settings; st.music = !st.music; OMR.Audio.setMusic(st.music); OMR.Save.save(); this.refreshSettings(); },
    togglePacing() { const st = OMR.Save.data.settings; st.pacing = st.pacing === false; OMR.Save.save(); this.refreshSettings(); this.toast(st.pacing ? "Adaptive pacing on" : "Fixed pacing", { plain: true }); },
    toggleAll() { const st = OMR.Save.data.settings; const v = !(st.sfx || st.music); st.sfx = v; st.music = v; OMR.Audio.setSfx(v); OMR.Audio.setMusic(v); OMR.Save.save(); this.refreshSettings(); },

    // ---------------------------------------------------------------- run flow
    async startRunFlow(mode, skipAd) {
      const G = OMR.Game;
      if (OMR.SDK && OMR.SDK.adBusy) return; // an ad is showing: nothing may restart the game under it
      // "One more run" is the player's intent to keep playing → the portal's commercial break goes right here, before the new run
      if (!skipAd && (G.state === "results" || G.state === "dawn")) { this.show("results"); await OMR.SDK.midgame(); }
      this.hideAll();
      if (G.state === "results" && G.lastResult && !G.lastResult.won && OMR.Engagement) OMR.Engagement.recordRestart();
      G.startRun(mode || "normal", OMR.Save.data.char);
    },
    onRunStart(G) {
      this.hideAll(); this.showHUD(true); this.updateBuildBar(G); this._last = {}; this.updateHUD(G);
      setTimeout(() => this.banner(G.mode === "daily" ? `Daily ${OMR.dailyNumber()}` : "Survive until dawn"), 250);
    },
    quitToMenu() { const G = OMR.Game; G.abort(); OMR.Audio.setIntensity(1); this.showTitle(); },
    pause() { const G = OMR.Game; if (G.state !== "playing" && G.state !== "levelup") return; G.pause(); this.show("pause"); },
    togglePause() { const G = OMR.Game; if (G.state === "playing" || G.state === "levelup") this.pause(); else if (G.state === "paused") this.resumeFlow(); },
    async resumeFlow() {
      const G = OMR.Game; if (G.state !== "paused") return;
      if (OMR.SDK && OMR.SDK.adBusy) return;
      await OMR.SDK.midgame(); // leaving the pause menu back into play: exactly where Poki wants the commercial break
      G.resumeFromPause();
      if (G.state === "levelup") this.show("levelup"); else this.hideAll();
    },

    // ---------------------------------------------------------------- HUD
    tick() {
      const G = OMR.Game;
      if (G.player && (G.state === "playing" || G.state === "levelup" || G.state === "paused" || G.state === "dying" || G.state === "dawn")) this.updateHUD(G);
    },
    updateHUD(G) {
      const p = G.player, E = this.el, L = this._last;
      const hp = Math.max(0, Math.ceil(p.hp));
      if (L.hp !== hp || L.maxHp !== p.maxHp) { L.hp = hp; L.maxHp = p.maxHp; E.hpfill.style.width = (hp / p.maxHp) * 100 + "%"; E.hptext.textContent = `${hp} / ${p.maxHp}`; }
      const xpF = Math.round((G.xp / G.xpNeed) * 100);
      if (L.xp !== xpF || L.lvl !== G.level) { L.xp = xpF; L.lvl = G.level; E.xpfill.style.width = xpF + "%"; E.lvltext.textContent = String(G.level); }
      const t = C.fmtTime(G.time); if (L.t !== t) { L.t = t; E.timer.textContent = t; }
      // Night track: the whole run at a glance — fill = elapsed, ticks = the bosses. Past the midpoint of the
      // current goal the fill turns gold (goal-gradient: switch from "progress made" to "remaining").
      if (E["night-fill"]) {
        const pct = Math.min(100, Math.round((G.time / C.RUN_LENGTH) * 100));
        if (L.n !== pct) { L.n = pct; E["night-fill"].style.width = pct + "%"; }
        const goal = OMR.Director ? OMR.Director.goalAt(G.time, G) : null, late = !!(goal && goal.frac >= 0.5) && !G.endless;
        if (L.late !== late) { L.late = late; E.night.classList.toggle("late", late); }
      }
      if (L.k !== G.kills) { L.k = G.kills; E.kills.textContent = fmtN(G.kills); }
      if (L.c !== G.coins) { L.c = G.coins; E.coins.textContent = fmtN(G.coins); }
      const b = G.boss && !G.boss.dead ? G.boss : null;
      if (b) { E.bossbar.classList.remove("hidden"); if (L.boss !== b.id) { L.boss = b.id; E.bossname.textContent = b.def.name; } E.bossfill.style.width = Math.max(0, (b.hp / b.maxHp) * 100) + "%"; }
      else if (L.boss !== null) { L.boss = null; E.bossbar.classList.add("hidden"); }
    },
    slotHTML(id, level, kind) {
      const d = kind === "evo" ? OMR.EVOLUTIONS[id] : kind === "pas" ? OMR.PASSIVES[id] : OMR.WEAPONS[id];
      const cls = kind === "evo" ? "slot evo" : kind === "pas" ? "slot pas" : "slot";
      const nm = (kind === "evo" || (kind === "pas" ? false : true)) && OMR.Game && OMR.Game.heroId ? OMR.Game.weaponName(id) : d.name; // weapons/evolutions carry the hero's name for them
      return `<span class="${cls}" title="${nm}">${OMR.icon(d.icon)}${kind === "evo" ? "" : `<small>${level}</small>`}</span>`;
    },
    updateBuildBar(G) {
      let html = "";
      for (const w of G.weapons) html += this.slotHTML(w.id, w.level, OMR.EVOLUTIONS[w.id] ? "evo" : "w");
      for (const id in G.passives) html += this.slotHTML(id, G.passives[id], "pas");
      this.el.buildbar.innerHTML = html;
    },
    banner(text) {
      const b = this.el.banner; b.textContent = text; b.classList.remove("hidden");
      b.style.animation = "none"; void b.offsetWidth; b.style.animation = "";
      clearTimeout(this.bannerT); this.bannerT = setTimeout(() => b.classList.add("hidden"), 2450);
    },
    // text: string. opts: {icon, plain} (a boolean `true` means plain, for older callers)
    toast(text, opts) {
      const o = opts === true ? { plain: true } : (opts || {});
      const d = document.createElement("div"); d.className = "toast" + (o.plain ? " plain" : "");
      d.innerHTML = (o.icon ? OMR.icon(o.icon) : "") + `<span>${text}</span>`;
      this.el.toasts.appendChild(d); setTimeout(() => d.remove(), 2900);
      while (this.el.toasts.children.length > 4) this.el.toasts.firstChild.remove();
    },

    // ---------------------------------------------------------------- level up
    showLevelUp(options, G) {
      const cards = this.el["lu-cards"]; cards.innerHTML = "";
      options.forEach((o, i) => {
        const d = G.describeOption(o);
        const c = document.createElement("button"); c.className = "card " + d.cls;
        c.innerHTML = `<span class="key">${i + 1}</span><span class="ic-box">${OMR.icon(d.icon)}</span><span class="txt"><span class="tag">${d.tag}</span><span class="nm">${d.name}</span><span class="ds">${d.desc}</span></span>`;
        c.addEventListener("click", () => G.pickOption(o));
        cards.appendChild(c);
      });
      this.el["reroll-n"].textContent = String(G.rerolls); this.el["btn-reroll"].disabled = G.rerolls <= 0;
      this.show("levelup");
    },
    hideLevelUp() { this.el["screen-levelup"].classList.add("hidden"); },
    pickByKey(i) { const G = OMR.Game; if (G.state === "levelup" && G.currentOptions && G.currentOptions[i]) G.pickOption(G.currentOptions[i]); },

    showChest(results, coins, G) {
      const box = this.el["chest-reveal"], lines = this.el["chest-lines"]; lines.innerHTML = "";
      results.forEach((o, i) => {
        const d = G.describeOption(o);
        const div = document.createElement("div"); div.className = "chest-line" + (o.kind === "evo" ? " evo" : "");
        div.style.animationDelay = 0.3 + i * 0.22 + "s";
        div.innerHTML = `${OMR.icon(d.icon)}<span>${d.name}${o.kind === "weapon" || o.kind === "passive" ? " · Lv " + o.level : ""}</span>`;
        lines.appendChild(div);
      });
      const c = document.createElement("div"); c.className = "chest-line"; c.style.animationDelay = 0.3 + results.length * 0.22 + "s";
      c.innerHTML = `${OMR.icon("coins")}<span>+${coins}</span>`; lines.appendChild(c);
      box.classList.remove("hidden"); clearTimeout(this.chestT); this.chestT = setTimeout(() => box.classList.add("hidden"), 2800);
    },

    // ---------------------------------------------------------------- results
    showResults(res, G) {
      const E = this.el, fmt = C.fmtTime, S = OMR.Save.data;
      this.showHUD(false);
      E["res-title"].textContent = res.won ? "You survived" : "You died"; E["res-title"].classList.toggle("win", res.won);
      E["res-time"].innerHTML = `<span>${fmt(res.time)}</span>` + (res.newBestTime ? `<span class="newbest">${OMR.icon("trophy")}${res.prevBest > 0 ? "New best" : "First record"}</span>` : "");
      // One-line near-miss framing
      let near = "";
      if (res.daily) near = `Daily ${res.daily.number} · ${res.daily.streak}-day streak`;
      else if (res.won) near = res.time > 600 ? "Beyond dawn" : "You made it";
      else {
        const next = [[180, "the Slime King"], [360, "the Bone Lord"], [540, "the Doom Brute"], [600, "dawn"]].find(([t]) => res.time < t);
        // Near-miss framing (peak-end): lead with the record when it was close, else with the goal
        if (!res.newBestTime && res.prevBest > res.time && res.prevBest - res.time <= 60) near = `${fmt(res.prevBest - res.time)} from your best`;
        else if (next) near = `${fmt(next[0] - res.time)} from ${next[1]}`;
        else near = "Beyond dawn";
        if (res.nearMiss) near = `Death's door saved you once · ${near}`;
      }
      E["res-near"].textContent = near;
      E["res-level"].textContent = res.level; E["res-kills"].textContent = fmtN(res.kills); E["res-boss"].textContent = res.bossKills; E["res-chests"].textContent = res.chests;
      let b = ""; for (const w of res.build) b += this.slotHTML(w.id, w.level, w.evo ? "evo" : "w");
      for (const p of res.passives) b += this.slotHTML(p.id, p.level, "pas");
      E["res-build"].innerHTML = b;
      E["res-coins"].innerHTML = `${OMR.icon("coins")}<span>+${fmtN(res.coins)}</span>` + (res.coinsDoubled ? `<span class="label">×2</span>` : "");
      // Single next-goal line
      const H = res.heroes || { granted: [], available: [] }, nxt = H.granted[0] || H.available[0] || this.nextHero();
      let line = "";
      if (H.granted.length) line = `${OMR.icon("crown")}<span><b>${H.granted.map((h) => h.name).join(", ")}</b> unlocked</span>`;
      else if (H.available.length) line = `${OMR.icon("users")}<span><b>${H.available[0].name}</b> ready to buy</span>`;
      else if (nxt && nxt.cost > 0) line = `${OMR.icon("coins")}<span>${fmtN(Math.max(0, nxt.cost - S.coins))} to <b>${nxt.name}</b></span><span class="rarity" style="color:${OMR.RARITY[nxt.rarity].color}">${OMR.RARITY[nxt.rarity].name}</span>`;
      else if (nxt) line = `${OMR.icon("crown")}<span><b>${nxt.name}</b> · ${OMR.REQ[nxt.req].text}</span>`;
      E["res-next"].innerHTML = line;
      this.renderHook(res);
      E["res-ach"].innerHTML = res.ach.map((a, i) => `<div style="animation-delay:${0.4 + i * 0.2}s">${OMR.icon(a.icon)}<span>${a.name} · +${a.coins}</span></div>`).join("");
      E["btn-res-revive"].classList.toggle("hidden", !res.canRevive);
      E["btn-res-double"].classList.toggle("hidden", !res.canDouble || !!(OMR.CONFIG && OMR.CONFIG.DESKTOP)); // the store build has no ads to watch
      E["btn-res-revive"].disabled = false; E["btn-res-double"].disabled = false;
      this.show("results");
      void G;
    },
    // A rewarded reward is granted ONLY for a shown video. Without a portal SDK: the desktop build gives the revive
    // (it has no ads), the unpacked preview says so in a toast, a release build on the web grants nothing (an ad blocker
    // must never pay out — Poki's rule).
    async _rewarded(size) {
      if (OMR.SDK && OMR.SDK.adBusy) return false;
      if (OMR.SDK.kind !== "none") return OMR.SDK.rewarded(size);
      if (OMR.CONFIG && OMR.CONFIG.DESKTOP) return true;
      if (OMR.CONFIG && OMR.CONFIG.DEV) { this.toast("No portal SDK — reward granted (dev mode)", true); return true; }
      return false;
    },
    async rewardedRevive() {
      const G = OMR.Game, res = G.lastResult; if (!res || !res.canRevive) return;
      if (OMR.SDK && OMR.SDK.adBusy) return;
      this.el["btn-res-revive"].disabled = true;
      const ok = await this._rewarded("large");
      if (!ok) { this.toast("Ad not available right now", true); this.el["btn-res-revive"].disabled = false; return; }
      this.hideAll(); this.showHUD(true); G.revive(); this.updateBuildBar(G);
    },
    async rewardedDouble() {
      const G = OMR.Game, res = G.lastResult; if (!res || !res.canDouble) return;
      if (OMR.SDK && OMR.SDK.adBusy) return;
      this.el["btn-res-double"].disabled = true;
      const ok = await this._rewarded("small");
      if (!ok) { this.toast("Ad not available right now", true); this.el["btn-res-double"].disabled = false; return; }
      G.doubledThisRun = true; res.canDouble = false; res.coins += res.baseCoins; res.coinsDoubled = true;
      OMR.Save.addCoins(res.baseCoins); OMR.Save.save();
      this.el["res-coins"].innerHTML = `${OMR.icon("coins")}<span>+${fmtN(res.coins)}</span><span class="label">×2</span>`; this.el["btn-res-double"].classList.add("hidden"); OMR.Audio.play("coin");
    },

    // ---------------------------------------------------------------- share
    shareText(res) {
      if (!res) return "One More Run — Survive until dawn.";
      const fmt = C.fmtTime, nl = "\n";
      const build = res.build.map((w) => (w.evo ? w.name : `${w.name} ${w.level}`)).join(", ") + (res.passives.length ? " · " + res.passives.map((p) => `${p.name} ${p.level}`).join(", ") : "");
      if (res.mode === "daily" && res.daily) {
        return [`One More Run · Daily ${res.daily.number}`, `${fmt(res.time)} · Lv ${res.level} · ${res.kills.toLocaleString()} kills`, build, `${res.daily.streak}-day streak`].join(nl);
      }
      return [`One More Run — ${res.won ? "survived until dawn" : "survived " + fmt(res.time)}`, `Lv ${res.level} · ${res.kills.toLocaleString()} kills · ${res.bossKills} bosses`, build, "Can you make it to dawn?"].join(nl);
    },
    async share(res) {
      const text = this.shareText(res);
      OMR.Audio.play("click");
      if (navigator.share) { try { await navigator.share({ text }); return; } catch (e) { /* cancelled → fall through */ } }
      try { await navigator.clipboard.writeText(text); this.toast("Result copied", { icon: "check" }); }
      catch (e) {
        const ta = document.createElement("textarea"); ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0"; document.body.appendChild(ta); ta.select();
        try { document.execCommand("copy"); this.toast("Result copied", { icon: "check" }); } catch (_) { this.toast("Sharing not available here", true); }
        ta.remove();
      }
    },

    // ---------------------------------------------------------------- dawn
    showDawn() { this.showHUD(false); this.show("dawn"); },

    // ---------------------------------------------------------------- upgrades (meta)
    showUpgrades(from) {
      this._overlayFrom = from || "title";
      const S = OMR.Save.data, grid = this.el["up-grid"]; grid.innerHTML = "";
      this.el["up-coins"].textContent = fmtN(S.coins);
      for (const m of OMR.META) {
        const lvl = S.upgrades[m.id] || 0, maxed = lvl >= m.max, cost = maxed ? 0 : C.metaCost(lvl);
        const item = document.createElement("div"); item.className = "up-item" + (maxed ? " maxed" : "");
        // Endowed progress on the pip row: level-0 tracks show the first pip half-lit with the reason
        const endowed = OMR.Engagement && OMR.Engagement.endowment, showEndow = endowed && lvl === 0 && S.coins < cost;
        let pips = ""; for (let i = 0; i < m.max; i++) pips += `<span class="pip${i < lvl ? " on" : (showEndow && i === 0 ? " endowed" : "")}"></span>`;
        item.innerHTML = `<div class="up-ic">${OMR.icon(m.icon)}</div><div><div class="up-nm">${m.name}</div><div class="up-ds">${m.desc}</div><div class="pips">${pips}</div>${showEndow ? `<small class="endowed">${endowed.reason}</small>` : ""}</div>`;
        const btn = document.createElement("button"); btn.className = "btn btn-primary up-buy";
        btn.innerHTML = maxed ? `${OMR.icon("check")}<span>Max</span>` : `${OMR.icon("coins")}<span>${fmtN(cost)}</span>`; btn.disabled = maxed || S.coins < cost;
        btn.addEventListener("click", () => {
          if (maxed || OMR.Save.data.coins < cost) return;
          OMR.Save.data.coins -= cost; OMR.Save.data.upgrades[m.id] = lvl + 1; OMR.Save.save(); OMR.Audio.play("coin");
          this.toast(`${m.name} · Lv ${lvl + 1}`, { icon: m.icon });
          this.showUpgrades(this._overlayFrom);
        });
        item.appendChild(btn); grid.appendChild(item);
      }
      this.show("upgrades");
    },
    closeOverlay() {
      const G = OMR.Game;
      this.stopPortraitLoop();
      if (this._overlayFrom === "results" && G.state === "results") { this.show("results"); this.refreshResultsCoins(); }
      else this.showTitle();
    },
    // "Comeback meter": the player-facing hook score (0–100) built only from what the player did.
    renderHook(res) {
      const E = this.el, Eng = OMR.Engagement; if (!E["res-hook"] || !Eng) return;
      const score = Eng.lastHook || 0, i = Eng.lastInputs || {};
      E["hook-value"].textContent = score;
      E["hook-fill"].style.width = Math.max(4, score) + "%";
      E["hook-fill"].className = score >= 70 ? "hot" : score >= 40 ? "warm" : "";
      // One short hint naming the next, closest lever — never a judgement of the player.
      const levers = [];
      if ((i.deathsInWindow || 0) < 0.3 && Eng.deaths > 0) levers.push("push past the next boss");
      if ((i.runsPerSession || 0) < 3) levers.push("one more run raises it");
      if (((OMR.Save.data.daily && OMR.Save.data.daily.streak) || 0) < 3) levers.push("daily streak ×3");
      E["hook-hint"].textContent = levers.length ? levers[0] : "on a roll";
      E["res-hook"].classList.remove("hidden");
      void res;
    },
    refreshResultsCoins() {
      const G = OMR.Game, res = G.lastResult; if (!res) return;
      this.el["res-coins"].innerHTML = `${OMR.icon("coins")}<span>+${fmtN(res.coins)}</span>` + (res.coinsDoubled ? `<span class="label">×2</span>` : "");
      const nxt = this.nextHero(), S = OMR.Save.data;
      if (nxt && nxt.cost > 0 && !(res.heroes && (res.heroes.granted.length || res.heroes.available.length))) this.el["res-next"].innerHTML = `${OMR.icon("coins")}<span>${fmtN(Math.max(0, nxt.cost - S.coins))} to <b>${nxt.name}</b></span><span class="rarity" style="color:${OMR.RARITY[nxt.rarity].color}">${OMR.RARITY[nxt.rarity].name}</span>`;
    },

    // ---------------------------------------------------------------- codex
    showCodex(tab) {
      tab = tab || this._codexTab || "weapons"; this._codexTab = tab;
      const S = OMR.Save.data, tabs = this.el["codex-tabs"], grid = this.el["codex-grid"];
      const defs = { weapons: ["Weapons", OMR.WEAPONS], passives: ["Passives", OMR.PASSIVES], evolutions: ["Evolutions", OMR.EVOLUTIONS] };
      tabs.innerHTML = "";
      for (const k in defs) { const b = document.createElement("button"); b.className = k === tab ? "on" : ""; b.textContent = defs[k][0]; b.addEventListener("click", () => this.showCodex(k)); tabs.appendChild(b); }
      grid.innerHTML = "";
      const cat = defs[tab][1], seen = S.codex[tab] || {}; let n = 0, total = 0;
      for (const id in cat) {
        total++; const d = cat[id], got = !!seen[id]; if (got) n++;
        const item = document.createElement("div"); item.className = "codex-item" + (got ? "" : " locked");
        item.innerHTML = got
          ? `<div class="up-ic">${OMR.icon(d.icon)}</div><div><div class="codex-nm">${d.name}</div><div class="codex-ds">${d.desc}</div></div>`
          : `<div class="up-ic">${OMR.icon("lock")}</div><div><div class="codex-nm">Undiscovered</div><div class="codex-ds">${tab === "evolutions" ? "Max a weapon, then take its paired passive" : "Appears in level-ups"}</div></div>`;
        grid.appendChild(item);
      }
      this.el["codex-count"].textContent = `${n} / ${total}`;
      this.show("codex");
    },

    // ---------------------------------------------------------------- heroes
    // Hero shop: buy with coins, or earn Legendaries by feats. `from` remembers which screen to return to.
    showChars(from) {
      const S = OMR.Save.data;
      this._overlayFrom = from || (OMR.Game.state === "results" ? "results" : "title");
      this._charSel = S.char || "rookie";
      this.renderChars();
      this.show("chars");
      this.paintPortraits(performance.now() / 1000); // first paint without waiting for a frame
      this.startPortraitLoop();
    },
    nextHero() {
      const S = OMR.Save.data;
      const pool = OMR.CHAR_ORDER.map((id) => OMR.CHARACTERS[id]).filter((c) => !S.unlocked.includes(c.id) && c.cost > 0);
      if (!pool.length) return null;
      pool.sort((a, b) => a.cost - b.cost);
      return pool[0];
    },
    renderChars() {
      const S = OMR.Save.data, E = this.el, grid = E["char-grid"]; grid.innerHTML = "";
      E["char-coins"].textContent = fmtN(S.coins);
      this._portraits = [];
      for (const id of OMR.CHAR_ORDER) {
        const ch = OMR.CHARACTERS[id], unlocked = S.unlocked.includes(id), sel = S.char === id, R = OMR.RARITY[ch.rarity];
        const claimable = !unlocked && ch.cost === 0 && OMR.reqMet(ch);
        const card = document.createElement("div");
        card.className = `char-card rarity-${ch.rarity}` + (sel ? " sel" : "") + (unlocked ? "" : " locked");
        const meta = unlocked ? `<span class="meta">${R.name}</span>`
          : ch.cost > 0 ? `<span class="meta">${OMR.icon("coins")}${fmtN(ch.cost)}</span>`
          : `<span class="meta">${OMR.icon("lock")}Feat</span>`;
        card.innerHTML = `<canvas class="portrait" width="96" height="96"></canvas><div class="nm">${ch.name}</div>${meta}
          ${sel ? `<span class="equiptag">${OMR.icon("check")}</span>` : claimable ? `<span class="newtag">Claim</span>` : ""}`;
        card.title = `${ch.name} · ${R.name}`;
        card.addEventListener("click", () => this.onCharCard(id));
        grid.appendChild(card);
        this._portraits.push({ c: card.querySelector("canvas"), look: ch.look, seed: OMR.CHAR_ORDER.indexOf(id) });
      }
      this.renderCharDetail();
      this.paintPortraits(performance.now() / 1000); // new canvases are painted right away (buy/equip/claim re-renders)
    },
    onCharCard(id) {
      const S = OMR.Save.data, ch = OMR.CHARACTERS[id], unlocked = S.unlocked.includes(id);
      this._charSel = id;
      if (unlocked) {
        if (S.char !== id) { S.char = id; OMR.Save.save(); OMR.Audio.play("equip"); this.toast(`${ch.name} equipped`, { icon: "check" }); }
        this.renderChars(); return;
      }
      if (ch.cost > 0) {
        if (ch.req && !OMR.reqMet(ch)) { OMR.Audio.play("error"); this.toast(OMR.REQ[ch.req].text, { icon: "lock", plain: true }); }
        else if (S.coins < ch.cost) { OMR.Audio.play("error"); this.toast(`${fmtN(ch.cost - S.coins)} more coins`, { icon: "coins", plain: true }); }
        else { S.coins -= ch.cost; S.unlocked.push(id); delete S.notified[id]; OMR.Save.save(); OMR.Audio.play("coin"); this.toast(`${ch.name} unlocked`, { icon: "coins" }); }
        this.renderChars(); return;
      }
      // Legendary: free, gated by a feat
      if (OMR.reqMet(ch)) { S.unlocked.push(id); delete S.notified[id]; OMR.Save.save(); OMR.Audio.play("coin"); this.toast(`${ch.name} unlocked`, { icon: "crown" }); }
      else { OMR.Audio.play("error"); this.toast(OMR.REQ[ch.req].text, { icon: "lock", plain: true }); }
      this.renderChars();
    },
    renderCharDetail() {
      const S = OMR.Save.data, id = this._charSel, ch = OMR.CHARACTERS[id], R = OMR.RARITY[ch.rarity], d = this.el["char-detail"];
      const unlocked = S.unlocked.includes(id), canReq = OMR.reqMet(ch), w = OMR.WEAPONS[ch.weapon];
      d.className = `char-detail rarity-${ch.rarity}`;
      const perks = ch.perks.map((p) => `<span>${p}</span>`).join("");
      let action = "";
      if (unlocked) action = S.char === id ? `<span class="cd-equipped">${OMR.icon("check")}Equipped</span>` : `<button class="btn btn-primary" data-hero="equip">${OMR.icon("check")}<span>Equip</span></button>`;
      else if (ch.cost > 0) {
        const have = Math.min(S.coins, ch.cost), gated = ch.req && !canReq;
        // Endowed progress (Nunes & Drèze 2006): a saving bar that would read as "empty" starts
        // partially filled — but only with the reason stated, or the effect disappears.
        const nxt = this.nextHero(), isNext = !!(nxt && nxt.id === id); // only the goal the results screen names
        const endow = OMR.Engagement && OMR.Engagement.endowment, base = Math.round((have / ch.cost) * 100);
        const bonus = endow && isNext && base < endow.fraction * 100 ? Math.round(endow.fraction * 100 * (1 - base / (endow.fraction * 100))) : 0;
        action = `<div class="cd-progress"><div class="bar"><div style="width:${base}%"></div>${bonus ? `<div class="bar-endowed" style="left:${base}%;width:${bonus}%"></div>` : ""}</div><small><b>${fmtN(have)}</b> / ${fmtN(ch.cost)}${bonus ? ` · <span class="endowed">${endow.reason} +${bonus}%</span>` : ""}${gated ? ` · ${OMR.REQ[ch.req].text}` : ""}</small></div>
          <button class="btn btn-primary" data-hero="buy" ${S.coins >= ch.cost && !gated ? "" : "disabled"}>${OMR.icon(gated ? "lock" : "coins")}<span>${gated ? "Locked" : "Buy"}</span></button>`;
      } else {
        action = canReq ? `<button class="btn btn-primary" data-hero="claim">${OMR.icon("gift")}<span>Claim</span></button>`
          : `<div class="cd-progress"><div class="bar"><div style="width:${OMR.reqProgress(ch)}%"></div></div><small>${OMR.reqText(ch)}</small></div>${OMR.icon("lock", "cd-lock")}`;
      }
      d.innerHTML = `<canvas class="portrait" width="160" height="160"></canvas>
        <div><div class="cd-head"><span class="cd-name">${ch.name}</span><span class="rarity-badge">${R.name}</span><span class="chip">${OMR.icon(w.icon)}${w.name}</span></div>
        <div class="cd-perks">${perks}</div>
        <div class="cd-action">${action}</div></div>`;
      for (const b of d.querySelectorAll("[data-hero]")) b.onclick = () => this.onCharCard(id);
      this._detailPortrait = { c: d.querySelector("canvas"), look: ch.look, seed: 0.5 };
    },
    // Paint every visible portrait once (synchronous) — used right after building the grid and by the animation loop.
    paintPortraits(t) {
      for (const p of this._portraits || []) OMR.Render.drawPortrait(p.c, p.look, t + p.seed);
      if (this._detailPortrait) OMR.Render.drawPortrait(this._detailPortrait.c, this._detailPortrait.look, t);
    },
    startPortraitLoop() {
      // Only cancel the pending frame here — do NOT clear _portraits (the loop needs them).
      if (this._raf) cancelAnimationFrame(this._raf);
      const tick = () => { this._raf = requestAnimationFrame(tick); this.paintPortraits(performance.now() / 1000); };
      this._raf = requestAnimationFrame(tick);
    },
    stopPortraitLoop() {
      if (this._raf) { cancelAnimationFrame(this._raf); this._raf = null; }
      this._portraits = null; this._detailPortrait = null;
    },
  });
})();
