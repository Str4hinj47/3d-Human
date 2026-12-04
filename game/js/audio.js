/* audio.js — sample-based SFX (Kenney CC0 packs in /audio, see audio/CREDITS.md) with the original
   synthesized sounds as fallback (until decoded, if a file fails, and layered under big impacts) + a small
   procedural music loop. Must be unlocked by a user gesture (init/resume) — handled by main.js. */
(function () {
  const OMR = window.OMR;
  const A = (OMR.Audio = {
    ctx: null, master: null, sfxBus: null, musicBus: null,
    sfxOn: true, musicOn: true, unlocked: false,
    _last: {},           // throttle map
    _music: null,        // scheduler state
    _adSuspended: false,

    init() {
      if (this.ctx) return;
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      try {
        this.ctx = new AC();
        this.master = this.ctx.createGain(); this.master.gain.value = 0.9; this.master.connect(this.ctx.destination);
        this.sfxBus = this.ctx.createGain(); this.sfxBus.connect(this.master);
        this.musicBus = this.ctx.createGain(); this.musicBus.gain.value = 0.0; this.musicBus.connect(this.master);
        // noise buffer
        const len = this.ctx.sampleRate * 1;
        this.noiseBuf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
        const d = this.noiseBuf.getChannelData(0);
        for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
      } catch (e) { this.ctx = null; }
    },
    unlock() {
      this.init();
      if (!this.ctx) return;
      if (this.ctx.state === "suspended") this.ctx.resume();
      this.unlocked = true;
      this.applySettings();
      this.loadSamples();
      if (this.musicOn) this.startMusic();
    },
    // ---------------- sample table: game sfx name → files (stems in /audio), gain, pitch variation, throttle ----------------
    // layer: also play the synth underneath (body for big impacts). with: companion samples always played too.
    // variants: alternate pools chosen by play(name, {soft|metal}). all: play every file (staggered).
    SAMPLES: {
      // — melee: recorded sword swings (artisticdude RPG pack, Ogrebane, Oculus swooshes) —
      whoosh:   { files: ["swing_1", "swing_2", "swing_3", "swish_1", "swish_3", "swoosh_1", "swoosh_2", "swoosh_3", "whoosh_m_1"], gain: 0.5, var: 0.1, ms: 110 },
      shoot:    { files: ["bow_1"], gain: 0.6, var: 0.08, ms: 70 }, // real bow release
      knife:    { files: ["knife_1", "knife_2", "whoosh_s_1", "whoosh_s_2", "whoosh_s_3"], gain: 0.42, var: 0.14, ms: 60 }, // slices + small whooshes
      zap:      { files: ["rpg_spell_1", "rpg_spell_2", "spell_1", "magic_1", "laser_1", "pew_1"], gain: 0.42, var: 0.08, ms: 80 }, // spell casts
      hit:      { files: ["punch_1", "punch_2", "punch_3", "punch_4", "hit_1", "hit_2"], gain: 0.4, var: 0.12, ms: 45, // recorded punches
                  variants: { soft: ["slime_1", "slime_2", "slime_3", "slime_5", "rd_slime_1", "hit_soft_1"], metal: ["metal_hit_1", "metal_hit_3", "metal_hit_5", "clash_1", "sword_hit_1", "sword_hit_2", "hit_metal_1", "hit_metal_2"] } },
      kill:     { files: ["punch_hard_1", "punch_hard_2", "punch_hardst_1", "kick_1", "kick_2", "kill_1", "kill_2", "chop_1"], gain: 0.5, var: 0.1, ms: 50,
                  variants: { soft: ["squish_1", "squish_2", "squish_3", "kill_soft_1"], metal: ["bones_1", "skull_1", "metal_hit_2", "metal_ring_1"] } }, // squish / bones crack
      hurt:     { files: ["punch_hardst_1", "hurt_1"], gain: 0.55, var: 0.05, layer: true },
      gem:      { files: ["gem_1", "gem_2", "gem_3", "item_gem_1", "item_gem_4"], gain: 0.3, var: 0.14, ms: 55 },
      coin:     { files: ["coin_rpg_1", "coin_rpg_2", "coin_rpg_3", "coin_drop_1", "item_coins_1", "coin_3"], gain: 0.45, var: 0.08, ms: 40 }, // real coins
      click:    { files: ["click_1", "click_2", "click_3"], gain: 0.5, var: 0.05 },
      pick:     { files: ["rpg_book_1", "rpg_book_2"], gain: 0.5, var: 0.06 }, // page flip when you take a card
      equip:    { files: ["unsheathe_1", "unsheathe_3", "unsheathe_5"], with: ["armor_1", "chainmail_1", "cloth_1"], gain: 0.5, var: 0.04 }, // wield: steel leaves the scabbard, armor rustles
      error:    { files: ["error_1"], gain: 0.5, var: 0 },
      levelup:  { files: ["lvl_orch_1", "lvl_mallet_1"], gain: 0.5, var: 0.03 }, // orchestral stingers
      chest:    { files: ["unlock_1", "rd_lock_open_1"], with: ["drawer_1", "door_open_1"], gain: 0.5, var: 0.04 }, // lock clicks, lid slides
      heart:    { files: ["bubble_1", "bubble_2", "bubble_3", "bottle_1", "pep_1"], gain: 0.5, var: 0.06 }, // potion
      magnet:   { files: ["belltree_up_1", "rise_1", "rise_2"], gain: 0.45, var: 0.04 },
      revive:   { files: ["powerup_1", "powerup_2", "jump_1", "rise_2"], gain: 0.5, var: 0.04 },
      evolve:   { files: ["stinger_steel_1", "stinger_steel_2"], with: ["anvil_1", "blade_1", "blade_2"], gain: 0.5, var: 0, layer: true }, // forged on an anvil
      dawn:     { files: ["victory_1"], gain: 0.5, var: 0 },
      boss:     { files: ["roar_1", "roar_2", "creature_roar_1", "creature_roar_3"], with: ["strings_1"], gain: 0.5, var: 0.04, layer: true }, // creature roar under creeping strings
      swarm:    { files: ["alarm_2"], gain: 0.4, var: 0, layer: true },
      bossdie:  { files: ["boom_low_1", "bell_1", "roar_rev_1"], gain: 0.6, var: 0, layer: true, all: true }, // blast + bell + dying roar
      death:    { files: ["loss_1"], with: ["fall_1"], gain: 0.5, var: 0 }, // orchestral loss
      thunder:  { files: ["thunder_3", "thunder_1", "thunder_2"], with: ["zap_1", "zap_2"], gain: 0.5, var: 0.06, layer: true },
      dice:     { files: ["dice_1", "dice_2"], gain: 0.5, var: 0.06, layer: true },
      cards:    { files: ["cards_1", "cards_2"], gain: 0.45, var: 0.08 },
      explode:  { files: ["explosion_1", "cannon_1", "boom_1"], gain: 0.55, var: 0.1, layer: true },
      fire:     { files: ["fire_1", "fire_2", "fire_3", "fire_5", "fire_7"], gain: 0.55, var: 0.1, ms: 90, layer: true } // firebomb burst / burning ground
    },
    buf: {}, _loading: false, _voices: 0,

    // Decode the sample packs in the background after the first gesture (3 at a time, hottest sounds first). Synth plays meanwhile.
    loadSamples() {
      if (this._loading || !this.ctx || typeof fetch !== "function") return;
      this._loading = true;
      const hot = ["swing_1", "punch_1", "hit_1", "gem_1", "coin_rpg_3", "knife_1", "click_1", "rpg_spell_1", "slime_1", "bow_1"];
      // Vorbis everywhere except Safari/iOS, which get the MP3 copies (only one set is ever fetched)
      const probe = typeof document !== "undefined" && document.createElement("audio");
      const ext = probe && probe.canPlayType && probe.canPlayType('audio/ogg; codecs="vorbis"') ? "ogg" : "mp3";
      const files = [...new Set(Object.values(this.SAMPLES).flatMap((d) => d.files.concat(d.with || [], ...Object.values(d.variants || {}))))];
      files.sort((a, b) => (hot.includes(b) ? 1 : 0) - (hot.includes(a) ? 1 : 0));
      let i = 0;
      const decode = (ab) => new Promise((res, rej) => { const c = this.ctx; c.decodeAudioData ? (c.decodeAudioData(ab, res, rej)) : rej(new Error("no decodeAudioData")); });
      const next = () => {
        if (i >= files.length || !this.ctx) return;
        const f = files[i++];
        fetch("audio/" + f + "." + ext).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(r.status)))).then(decode)
          .then((b) => { this.buf[f] = b; }).catch(() => { /* keep synth for this file */ }).then(next);
      };
      for (let k = 0; k < 3; k++) next();
    },
    // play a decoded sample (random variant, pitch jitter, polyphony cap). returns false if nothing played
    sample(name, S, opt) {
      const pool = (opt && opt.soft && S.variants && S.variants.soft) || (opt && opt.metal && S.variants && S.variants.metal) || S.files;
      const list = S.all ? pool : pool.filter((f) => this.buf[f]);
      if (!list.length) return false;
      if (this._voices >= 12) return false; // polyphony cap: drop rather than clip
      const play1 = (f) => { const b = this.buf[f]; if (!b) return; const src = this.ctx.createBufferSource(); src.buffer = b;
        const g = this.ctx.createGain(); g.gain.value = (S.gain || 0.5) * (opt && opt.vol != null ? opt.vol : 1);
        src.playbackRate.value = 1 + (Math.random() * 2 - 1) * (S.var || 0); src.connect(g); g.connect(this.sfxBus);
        this._voices++; src.onended = () => { this._voices = Math.max(0, this._voices - 1); }; src.start(); };
      if (S.all) pool.forEach((f, k) => setTimeout(() => play1(f), k * 90)); else play1(list[(Math.random() * list.length) | 0]);
      const extra = (S.with || []).filter((f) => this.buf[f]); if (extra.length) play1(extra[(Math.random() * extra.length) | 0]); // companion layer (always)
      return true;
    },

    applySettings() {
      if (!this.ctx) return;
      this.sfxBus.gain.value = this.sfxOn ? 1 : 0;
      this.musicBus.gain.setTargetAtTime(this.musicOn && !this._adSuspended ? 0.32 : 0, this.ctx.currentTime, 0.1);
    },
    setSfx(on) { this.sfxOn = on; this.applySettings(); },
    setMusic(on) { this.musicOn = on; this.applySettings(); if (on) this.startMusic(); },
    suspendForAd() { this._adSuspended = true; this.applySettings(); },
    resumeFromAd() { this._adSuspended = false; this.applySettings(); },

    // ---------- primitives ----------
    tone(o) {
      if (!this.ctx || !this.sfxOn) return;
      const t = this.ctx.currentTime + (o.delay || 0);
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      osc.type = o.type || "sine";
      osc.frequency.setValueAtTime(o.f0, t);
      if (o.f1 && o.f1 !== o.f0) osc.frequency.exponentialRampToValueAtTime(Math.max(20, o.f1), t + o.dur);
      const v = o.vol == null ? 0.1 : o.vol;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(v, t + (o.attack || 0.005));
      g.gain.exponentialRampToValueAtTime(0.0001, t + o.dur);
      let node = osc;
      if (o.filter) { const f = this.ctx.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = o.filter; osc.connect(f); node = f; }
      node.connect(g); g.connect(this.sfxBus);
      osc.start(t); osc.stop(t + o.dur + 0.02);
    },
    noise(o) {
      if (!this.ctx || !this.sfxOn || !this.noiseBuf) return;
      const t = this.ctx.currentTime + (o.delay || 0);
      const src = this.ctx.createBufferSource(); src.buffer = this.noiseBuf; src.loop = true;
      const f = this.ctx.createBiquadFilter(); f.type = o.type || "bandpass"; f.frequency.value = o.freq || 1200; f.Q.value = o.q || 0.8;
      const g = this.ctx.createGain();
      const v = o.vol == null ? 0.1 : o.vol;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(v, t + 0.005);
      g.gain.exponentialRampToValueAtTime(0.0001, t + o.dur);
      src.connect(f); f.connect(g); g.connect(this.sfxBus);
      src.start(t); src.stop(t + o.dur + 0.02);
    },
    throttled(key, ms) {
      const now = performance.now();
      if (this._last[key] && now - this._last[key] < ms) return true;
      this._last[key] = now; return false;
    },

    // ---------- named SFX ----------
    play(name, opt) {
      if (!this.ctx || !this.sfxOn) return;
      const S = this.SAMPLES[name];
      if (S) { if (S.ms && this.throttled("s:" + name, S.ms)) return; if (this.sample(name, S, opt) && !S.layer) return; }
      this.synth(name, opt); // no sample (yet / failed) or layered underneath
    },
    synth(name, opt) {
      const r = Math.random;
      switch (name) {
        case "equip": this.tone({ type: "triangle", f0: 520, f1: 780, dur: 0.08, vol: 0.07 }); break;
        case "dice": case "cards": this.noise({ freq: 2600, dur: 0.08, vol: 0.05, q: 1.2 }); break;
        case "shoot": if (this.throttled("shoot", 70)) return; this.tone({ type: "square", f0: 720 + r() * 120, f1: 420, dur: 0.06, vol: 0.035, filter: 2500 }); break;
        case "knife": if (this.throttled("knife", 60)) return; this.noise({ freq: 3200, dur: 0.05, vol: 0.05, q: 1.5 }); break;
        case "hit": if (this.throttled("hit", 45)) return; this.noise({ freq: 900 + r() * 400, dur: 0.04, vol: 0.06 }); break;
        case "kill": if (this.throttled("kill", 50)) return; { const p = 0.85 + r() * 0.4; this.tone({ type: "sine", f0: 320 * p, f1: 110 * p, dur: 0.13, vol: 0.09 }); this.noise({ freq: 600, dur: 0.06, vol: 0.05, type: "lowpass" }); } break;
        case "gem": if (this.throttled("gem", 55)) return; { const p = 1 + ((r() * 5) | 0) * 0.08; this.tone({ type: "sine", f0: 880 * p, f1: 1320 * p, dur: 0.07, vol: 0.04 }); } break;
        case "hurt": this.tone({ type: "sawtooth", f0: 170, f1: 55, dur: 0.25, vol: 0.16, filter: 900 }); this.noise({ freq: 300, dur: 0.18, vol: 0.12, type: "lowpass" }); break;
        case "heartbeat": this.tone({ type: "sine", f0: 70, f1: 45, dur: 0.12, vol: 0.22 }); this.tone({ type: "sine", f0: 65, f1: 40, dur: 0.12, vol: 0.18, delay: 0.18 }); break;
        case "levelup": [523, 659, 784, 1046].forEach((f, i) => this.tone({ type: "triangle", f0: f, dur: 0.18, vol: 0.09, delay: i * 0.07 })); break;
        case "pick": this.tone({ type: "triangle", f0: 660, f1: 990, dur: 0.12, vol: 0.08 }); break;
        case "click": this.tone({ type: "square", f0: 600, f1: 500, dur: 0.035, vol: 0.04, filter: 2000 }); break;
        case "coin": this.tone({ type: "triangle", f0: 1200, f1: 1800, dur: 0.09, vol: 0.05 }); break;
        case "chest": { for (let i = 0; i < 6; i++) this.tone({ type: "sine", f0: 900 + r() * 900, f1: 1400 + r() * 900, dur: 0.08, vol: 0.05, delay: i * 0.05 }); [523, 659, 784].forEach((f, i) => this.tone({ type: "triangle", f0: f, dur: 0.35, vol: 0.07, delay: 0.32 + i * 0.02 })); } break;
        case "evolve": { [392, 523, 659, 784, 1046, 1318].forEach((f, i) => this.tone({ type: "sawtooth", f0: f, dur: 0.3, vol: 0.06, delay: i * 0.06, filter: 3000 })); this.noise({ freq: 2500, dur: 0.6, vol: 0.08, type: "highpass" }); } break;
        case "boss": this.tone({ type: "sawtooth", f0: 90, f1: 60, dur: 0.7, vol: 0.18, filter: 500 }); this.tone({ type: "sawtooth", f0: 135, f1: 90, dur: 0.7, vol: 0.12, filter: 600, delay: 0.1 }); break;
        case "bossdie": this.tone({ type: "sawtooth", f0: 200, f1: 40, dur: 0.9, vol: 0.2, filter: 800 }); this.noise({ freq: 400, dur: 0.7, vol: 0.18, type: "lowpass" }); [523, 659, 784, 1046, 1318].forEach((f, i) => this.tone({ type: "triangle", f0: f, dur: 0.25, vol: 0.08, delay: 0.35 + i * 0.07 })); break;
        case "death": this.tone({ type: "sawtooth", f0: 300, f1: 35, dur: 0.9, vol: 0.2, filter: 1200 }); this.noise({ freq: 250, dur: 0.8, vol: 0.14, type: "lowpass" }); break;
        case "dawn": [523, 659, 784, 1046, 1318, 1568].forEach((f, i) => this.tone({ type: "triangle", f0: f, dur: 0.6, vol: 0.09, delay: i * 0.1 })); this.noise({ freq: 4000, dur: 1.2, vol: 0.05, type: "highpass" }); break;
        case "swarm": this.noise({ freq: 1800, dur: 0.5, vol: 0.08, type: "bandpass", q: 0.5 }); this.tone({ type: "sawtooth", f0: 220, f1: 330, dur: 0.4, vol: 0.06, filter: 1500 }); break;
        case "explode": this.noise({ freq: 180, dur: 0.35, vol: 0.16, type: "lowpass" }); this.tone({ type: "sine", f0: 120, f1: 35, dur: 0.3, vol: 0.14 }); break;
        case "heart": this.tone({ type: "sine", f0: 440, f1: 880, dur: 0.25, vol: 0.09 }); this.tone({ type: "sine", f0: 660, f1: 1320, dur: 0.25, vol: 0.07, delay: 0.08 }); break;
        case "magnet": this.tone({ type: "sine", f0: 300, f1: 1500, dur: 0.4, vol: 0.08 }); break;
        case "revive": [262, 392, 523, 784].forEach((f, i) => this.tone({ type: "triangle", f0: f, dur: 0.4, vol: 0.1, delay: i * 0.08 })); break;
        case "thunder": this.noise({ freq: 500, dur: 0.3, vol: 0.14, type: "lowpass" }); this.tone({ type: "square", f0: 1800, f1: 200, dur: 0.15, vol: 0.05, filter: 3000 }); break;
        case "zap": if (this.throttled("zap", 80)) return; this.tone({ type: "square", f0: 1400 + r() * 400, f1: 300, dur: 0.08, vol: 0.035, filter: 3000 }); break;
        case "whoosh": if (this.throttled("whoosh", 120)) return; this.noise({ freq: 700, dur: 0.12, vol: 0.04, type: "bandpass", q: 0.6 }); break;
        case "fire": if (this.throttled("fire", 120)) return; this.noise({ freq: 1400, dur: 0.35, vol: 0.09, type: "bandpass", q: 0.5 }); this.noise({ freq: 260, dur: 0.6, vol: 0.12, type: "lowpass", q: 0.7, delay: 0.05 }); break;
      }
    },

    // ---------- procedural music ----------
    startMusic() {
      if (!this.ctx || !this.musicOn || this._music) return;
      const M = (this._music = { next: this.ctx.currentTime + 0.1, step: 0, timer: null, intensity: 1 });
      const BPM = 126, STEP = 60 / BPM / 4; // 16ths
      // A minor progression: Am | F | C | G  (roots in Hz, low octave)
      const roots = [55.0, 43.65, 65.41, 49.0];        // A1 F1 C2 G1
      const chords = [[220, 261.6, 329.6], [174.6, 220, 261.6], [261.6, 329.6, 392], [196, 246.9, 293.7]];
      const schedule = () => {
        if (!this._music) return;
        while (M.next < this.ctx.currentTime + 0.15) {
          const s = M.step, bar = Math.floor(s / 16) % 4, beat = s % 16;
          const t = M.next - this.ctx.currentTime;
          // bass on 1 and 3 (and 2.75 pickup at high intensity)
          if (beat === 0 || beat === 8 || (M.intensity >= 3 && beat === 14)) this.mTone("triangle", roots[bar], 0.22, 0.5, t);
          // kick
          if (beat % 8 === 0 || (M.intensity >= 2 && beat === 10)) this.mKick(t);
          // arpeggio from intensity 2+
          if (M.intensity >= 2 && beat % 2 === 0) {
            const ch = chords[bar]; const n = ch[(beat / 2) % 3 | 0] * (beat % 4 === 0 ? 2 : 1);
            this.mTone("square", n, 0.09, 0.07, t, 1800);
          }
          // hats from intensity 3
          if (M.intensity >= 3 && beat % 2 === 1) this.mHat(t);
          M.next += STEP; M.step++;
        }
      };
      M.timer = setInterval(schedule, 40);
      schedule();
    },
    stopMusic() { if (this._music) { clearInterval(this._music.timer); this._music = null; } },
    setIntensity(i) { if (this._music) this._music.intensity = Math.max(1, Math.min(3, i)); },
    mTone(type, f, dur, vol, delay, filter) {
      const t = this.ctx.currentTime + Math.max(0, delay);
      const o = this.ctx.createOscillator(); o.type = type; o.frequency.value = f;
      const g = this.ctx.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      let n = o; if (filter) { const fl = this.ctx.createBiquadFilter(); fl.type = "lowpass"; fl.frequency.value = filter; o.connect(fl); n = fl; }
      n.connect(g); g.connect(this.musicBus); o.start(t); o.stop(t + dur + 0.05);
    },
    mKick(delay) {
      const t = this.ctx.currentTime + Math.max(0, delay);
      const o = this.ctx.createOscillator(); o.type = "sine"; o.frequency.setValueAtTime(150, t); o.frequency.exponentialRampToValueAtTime(42, t + 0.12);
      const g = this.ctx.createGain(); g.gain.setValueAtTime(0.6, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.14);
      o.connect(g); g.connect(this.musicBus); o.start(t); o.stop(t + 0.16);
    },
    mHat(delay) {
      if (!this.noiseBuf) return;
      const t = this.ctx.currentTime + Math.max(0, delay);
      const s = this.ctx.createBufferSource(); s.buffer = this.noiseBuf;
      const f = this.ctx.createBiquadFilter(); f.type = "highpass"; f.frequency.value = 7000;
      const g = this.ctx.createGain(); g.gain.setValueAtTime(0.12, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.04);
      s.connect(f); f.connect(g); g.connect(this.musicBus); s.start(t); s.stop(t + 0.05);
    },
  });
})();
