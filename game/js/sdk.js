/* sdk.js — portal adapter (Poki SDK v2 / CrazyGames SDK v3 / none).
   Which portal a build talks to is fixed at build time (window.OMR_BUILD.portal, written by tools/build.js and set
   before this file); the unpacked sources fall back to ?portal=, the host or the referrer. Every method is a safe
   no-op when no SDK is present (local preview, the desktop build for the stores, other hosts), and nothing here ever
   blocks the game: every call is wrapped and the SDK load times out.
   Portal rules this file implements (Poki "Requirements", CrazyGames "SDK compliance"):
   - events never fire twice in succession, and nothing fires while an ad is showing (adBusy → the UI refuses input)
   - Poki: gameLoadingFinished() when the loading ends, commercialBreak() only when the player shows intent to go back
     to play (one more run / resume), NO internal ad timer (their system paces ads), rewardedBreak() opt-in only,
     audio suspended for the whole break, happytime() sparingly */
(function () {
  const OMR = window.OMR;

  function detect() {
    try {
      const b = window.OMR_BUILD; if (b && (b.portal || b.desktop)) return b.portal || "none";
      const q = new URLSearchParams(location.search).get("portal");
      if (q === "crazygames" || q === "poki" || q === "none") return q;
      const host = location.hostname || "", ref = document.referrer || "";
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
    _playing: false, _adBusy: false, _loading: false,
    get adBusy() { return this._adBusy; }, // the UI checks this: no key or click may reach the game during an ad

    async init(timeoutMs) {
      timeoutMs = timeoutMs || 4000;
      const kind = detect();
      try { document.documentElement.setAttribute("data-portal", kind); } catch (e) {} // CSS keys off it (ad button labels)
      try {
        if (kind === "crazygames") {
          if (!(window.CrazyGames && window.CrazyGames.SDK)) await withTimeout(loadScript("https://sdk.crazygames.com/crazygames-sdk-v3.js"), timeoutMs);
          const CG = window.CrazyGames && window.CrazyGames.SDK;
          if (CG) {
            await withTimeout(CG.init(), timeoutMs);
            this.cg = CG;
            if (this._loading) { try { CG.game.loadingStart(); } catch (e) {} } // main.js asks for loadingStart() before the SDK exists
            // environment: 'crazygames' | 'local' | 'disabled'
            const env = await Promise.race([CG.environment, new Promise((r) => setTimeout(() => r("local"), 1500))]);
            this.kind = env === "disabled" ? "none" : "crazygames";
          }
        } else if (kind === "poki") {
          // Poki's build has <script src="https://game-cdn.poki.com/scripts/v2/poki-sdk.js"> in <head> (Poki serves it);
          // the dynamic load is the fallback for the unpacked sources previewed with ?portal=poki
          if (!window.PokiSDK) await withTimeout(loadScript("https://game-cdn.poki.com/scripts/v2/poki-sdk.js"), timeoutMs);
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

    loadingStart() { this._loading = true; try { this.cg && this.cg.game.loadingStart(); } catch (e) {} }, // called before init(): replayed to the SDK once it is up
    loadingStop()  { this._loading = false; try { this.cg && this.cg.game.loadingStop(); } catch (e) {} try { this.poki && this.poki.gameLoadingFinished(); } catch (e) {} }, // Poki measures conversion-to-play from this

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
    happytime() { try { this.cg && this.cg.game.happytime(); } catch (e) {} try { this.poki && this.poki.happytime(); } catch (e) {} },

    // A commercial break at a natural break — only ever called when the player has just shown intent to go back to play
    // ("one more run", "resume"). Poki's system decides whether an ad plays, so this is called every time (no internal
    // timer, their rule); CrazyGames' SDK paces its midgame ads the same way. Resolves true if an ad probably played.
    async midgame() {
      if (this._adBusy || this.kind === "none") return false;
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

    // Rewarded ad (opt-in: the button says so). Resolves true only if the video was actually shown — never on a guess.
    async rewarded(size) {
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
          success = !!(await this.poki.rewardedBreak(size ? { size } : undefined));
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
