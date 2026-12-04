/* sdk.js — portal adapter. Detects CrazyGames / Poki from host, referrer or ?portal=.
   Every method is a safe no-op when no SDK is present (local preview, other hosts). */
(function () {
  const OMR = window.OMR;

  function detect() {
    try {
      const q = new URLSearchParams(location.search).get("portal");
      if (q === "crazygames" || q === "poki" || q === "none") return q;
      const host = location.hostname || "";
      const ref = document.referrer || "";
      if (/crazygames/i.test(host) || /crazygames/i.test(ref)) return "crazygames";
      if (/poki/i.test(host) || /poki\.com/i.test(ref)) return "poki";
    } catch (e) { /* ignore */ }
    return "none";
  }
  function loadScript(src) {
    return new Promise((res, rej) => {
      const s = document.createElement("script");
      s.src = src; s.async = true;
      s.onload = () => res(); s.onerror = () => rej(new Error("sdk load failed"));
      document.head.appendChild(s);
    });
  }
  function withTimeout(p, ms) {
    return Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error("timeout")), ms))]);
  }

  const SDK = (OMR.SDK = {
    kind: "none", cg: null, poki: null, ready: false,
    _playing: false, _adBusy: false, _lastMid: 0,

    async init(timeoutMs) {
      timeoutMs = timeoutMs || 4000;
      const kind = detect();
      try {
        if (kind === "crazygames") {
          await withTimeout(loadScript("https://sdk.crazygames.com/crazygames-sdk-v3.js"), timeoutMs);
          const CG = window.CrazyGames && window.CrazyGames.SDK;
          if (CG) {
            await withTimeout(CG.init(), timeoutMs);
            this.cg = CG;
            // environment: 'crazygames' | 'local' | 'disabled'
            const env = await Promise.race([CG.environment, new Promise(r => setTimeout(() => r("local"), 1500))]);
            this.kind = env === "disabled" ? "none" : "crazygames";
          }
        } else if (kind === "poki") {
          await withTimeout(loadScript("https://game-cdn.poki.com/scripts/v2/poki-sdk.js"), timeoutMs);
          if (window.PokiSDK) {
            await withTimeout(window.PokiSDK.init(), timeoutMs);
            this.poki = window.PokiSDK;
            this.kind = "poki";
          }
        }
      } catch (e) {
        console.warn("[SDK] init failed, running standalone:", e && e.message);
        this.kind = "none"; this.cg = null; this.poki = null;
      }
      this.ready = true;
      return this.kind;
    },

    loadingStart() { try { this.cg && this.cg.game.loadingStart(); } catch (e) {} },
    loadingStop()  { try { this.cg && this.cg.game.loadingStop(); } catch (e) {} },

    gameplayStart() {
      if (this._playing || this._adBusy) return;
      this._playing = true;
      try { this.cg && this.cg.game.gameplayStart(); } catch (e) {}
      try { this.poki && this.poki.gameplayStart(); } catch (e) {}
    },
    gameplayStop() {
      if (!this._playing) return;
      this._playing = false;
      try { this.cg && this.cg.game.gameplayStop(); } catch (e) {}
      try { this.poki && this.poki.gameplayStop(); } catch (e) {}
    },
    happytime() { try { this.cg && this.cg.game.happytime(); } catch (e) {} },

    // Midgame ad at a natural break (between runs). Returns true if an ad probably played.
    async midgame() {
      if (this._adBusy || this.kind === "none") return false;
      const now = Date.now();
      if (now - this._lastMid < 90000) return false;
      this._lastMid = now;
      this.gameplayStop();
      this._adBusy = true;
      OMR.Audio && OMR.Audio.suspendForAd();
      let shown = false;
      try {
        if (this.cg) {
          shown = await new Promise((resolve) => {
            let done = false;
            const finish = (v) => { if (!done) { done = true; resolve(v); } };
            const timer = setTimeout(() => finish(false), 30000);
            this.cg.ad.requestAd("midgame", {
              adStarted: () => {},
              adFinished: () => { clearTimeout(timer); finish(true); },
              adError: () => { clearTimeout(timer); finish(false); },
            });
          });
        } else if (this.poki) {
          await this.poki.commercialBreak();
          shown = true;
        }
      } catch (e) { console.warn("[SDK] midgame ad error", e); }
      this._adBusy = false;
      OMR.Audio && OMR.Audio.resumeFromAd();
      return shown;
    },

    // Rewarded ad (opt-in). Resolves true only if the video was actually shown.
    async rewarded() {
      if (this._adBusy || this.kind === "none") return false;
      this.gameplayStop();
      this._adBusy = true;
      OMR.Audio && OMR.Audio.suspendForAd();
      let success = false;
      try {
        if (this.cg) {
          success = await new Promise((resolve) => {
            let done = false;
            const finish = (v) => { if (!done) { done = true; resolve(v); } };
            const timer = setTimeout(() => finish(false), 60000);
            this.cg.ad.requestAd("rewarded", {
              adStarted: () => {},
              adFinished: () => { clearTimeout(timer); finish(true); },
              adError: () => { clearTimeout(timer); finish(false); },
            });
          });
        } else if (this.poki) {
          success = !!(await this.poki.rewardedBreak(() => {}));
        }
      } catch (e) { console.warn("[SDK] rewarded error", e); success = false; }
      this._adBusy = false;
      OMR.Audio && OMR.Audio.resumeFromAd();
      return success;
    },

    async adBlocked() {
      try {
        if (this.cg && this.cg.ad && this.cg.ad.hasAdblock) return !!(await this.cg.ad.hasAdblock());
        if (this.poki && this.poki.isAdBlocked) return !!(await this.poki.isAdBlocked());
      } catch (e) {}
      return false;
    },

    async dataGet(key) {
      try { if (this.cg && this.cg.data) return await this.cg.data.getItem(key); } catch (e) {}
      return null;
    },
    async dataSet(key, val) {
      try { if (this.cg && this.cg.data) await this.cg.data.setItem(key, val); } catch (e) {}
    },
    portalMuted() {
      try { return !!(this.cg && this.cg.game && this.cg.game.settings && this.cg.game.settings.muteAudio); } catch (e) { return false; }
    },
  });
})();
