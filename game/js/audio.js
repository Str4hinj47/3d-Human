/* audio.js — sample-based SFX (open-licensed recordings in /audio, see audio/CREDITS.md), a mixed master bus and a small
   sequencer/sampler music engine. Must be unlocked by a user gesture (init/resume) — handled by main.js.
   Signal flow:  voices → sfxBus → sfxComp → master → softClip → speakers
                 music voices → musicBus → musicComp → master
                 SFX reverb send (short room) and music reverb send (hall) feed master. Nothing clips: the master limiter is last. */
(function () {
  const OMR = window.OMR;
  const A = (OMR.Audio = {
    ctx: null, master: null, sfxBus: null, musicBus: null,
    sfxOn: true, musicOn: true, unlocked: false,
    _last: {},           // throttle map
    _music: null,        // scheduler state
    _adSuspended: false,
    _instr: null,        // pre-rendered instrument buffers (music)
    PAD_LEVEL: [0, 0.55, 0.9, 1.0], // pad trim per intensity level (sparse at night, full in battle)
    MUSIC_LEVEL: 0.35,   // music bus gain when on — calibrated offline (see /tmp calib: levels land at ≈ −24.5 LUFS, under the −21…−22 hit stems)

    init() {
      if (this.ctx) return;
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      try {
        const c = (this.ctx = new AC());
        this.master = c.createGain(); this.master.gain.value = 0.9;
        // Optional nodes are feature-detected by *trying* them (a browser can expose a method that still throws).
        const opt = (fn) => { try { return fn(); } catch (e) { return null; } };
        // master soft clipper: the only thing that can touch full scale; everything upstream is kept below it
        this.softClip = opt(() => c.createWaveShaper());
        if (this.softClip) { this.softClip.curve = this.clipCurve(1.6); this.softClip.oversample = "2x"; this.master.connect(this.softClip); this.softClip.connect(c.destination); } else this.master.connect(c.destination);
        this.sfxBus = c.createGain(); this.sfxComp = this.comp(-12, 3, 0.003, 0.12); if (this.sfxComp) { this.sfxBus.connect(this.sfxComp); this.sfxComp.connect(this.master); } else this.sfxBus.connect(this.master);
        this.musicBus = c.createGain(); this.musicBus.gain.value = 0.0; this.musicLP = c.createBiquadFilter(); this.musicLP.type = "lowpass"; this.musicLP.frequency.value = 18000; this.musicBus.connect(this.musicLP);
        this.musicComp = this.comp(-14, 3, 0.01, 0.25); if (this.musicComp) { this.musicLP.connect(this.musicComp); this.musicComp.connect(this.master); } else this.musicLP.connect(this.master);
        // SFX room reverb (short, dark) — glues the foley into one space. Dry stays dominant.
        this.sfxSend = c.createGain(); this.sfxSend.gain.value = 1; this.sfxVerbGain = c.createGain(); this.sfxVerbGain.connect(this.master);
        const cv = opt(() => c.createConvolver());
        if (cv) { cv.buffer = this.impulse(0.7, 4500); this.sfxSend.connect(cv); cv.connect(this.sfxVerbGain); this.sfxVerbGain.gain.value = 0.16; } else this.sfxVerbGain.gain.value = 0;
        // noise buffer (synth fallbacks)
        const len = c.sampleRate; this.noiseBuf = c.createBuffer(1, len, c.sampleRate); const d = this.noiseBuf.getChannelData(0);
        for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
      } catch (e) { this.ctx = null; }
    },
    comp(thr, ratio, att, rel) { const c = this.ctx; let k = null; try { k = c.createDynamicsCompressor ? c.createDynamicsCompressor() : null; if (k) { k.threshold.value = thr; k.knee.value = 10; k.ratio.value = ratio; k.attack.value = att; k.release.value = rel; } } catch (e) { k = null; } return k; }, // null → caller bypasses
    // soft saturation curve: linear below ~0.6, tanh above, never reaches 1
    clipCurve(k) { const n = 2048, r = new Float32Array(n); for (let i = 0; i < n; i++) { const x = (i / (n - 1)) * 2 - 1; r[i] = Math.tanh(k * x) / Math.tanh(k); } return r; },
    // synthetic impulse response: exponentially decaying noise, darkened over time
    impulse(rt60, lp) {
      const c = this.ctx, sr = c.sampleRate, n = Math.floor(sr * rt60), b = c.createBuffer(2, n, sr);
      let seed = 7; const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;
      for (let ch = 0; ch < 2; ch++) { const d = b.getChannelData(ch); let y = 0; const a = 1 - Math.exp(-2 * Math.PI * lp / sr); const pre = Math.floor(sr * 0.012);
        for (let i = 0; i < n; i++) { const t = Math.max(0, i - pre) / sr; const env = i < pre ? 0 : Math.exp(-6.9 * t / rt60) * Math.min(1, (i - pre) / 120); const w = rnd() * 2 - 1; y += a * (w - y); d[i] = (0.65 * y + 0.35 * w) * env * 0.5; } }
      return b;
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
    // Stems are loudness-normalised per category (big −17 / stinger −19 / impact −21 / weapon −23.5 / ui −23 / pickup −25.5 LUFS),
    // so `gain` is only a small trim. var = pitch jitter (kept small: recordings sound wrong when stretched). ms = throttle.
    // prio 1 (ambient/pickups) is dropped first when the voice cap is hit; prio 3 (stingers, boss) always plays. rev = reverb send.
    // layer: also play the synth underneath (sub-bass body for big impacts). with: companion sample always played too. all: play every file (staggered).
    // variants: alternate pools chosen by play(name, {soft|metal}). duck: dip the music under this sound.
    SAMPLES: {
      whoosh:   { files: ["swing_1", "swing_2", "swing_3", "swish_1", "swish_3", "swoosh_1", "swoosh_2", "swoosh_3", "whoosh_m_1"], gain: 0.8, var: 0.06, ms: 120, prio: 1, rev: 0.25 },
      shoot:    { files: ["bow_1"], gain: 0.9, var: 0.05, ms: 70, prio: 2, rev: 0.3 },
      knife:    { files: ["knife_1", "knife_2", "whoosh_s_1", "whoosh_s_2", "whoosh_s_3"], gain: 0.7, var: 0.08, ms: 70, prio: 1, rev: 0.2 },
      zap:      { files: ["rpg_spell_1", "rpg_spell_2", "spell_1", "magic_1"], gain: 0.85, var: 0.05, ms: 90, prio: 2, rev: 0.45 },
      hit:      { files: ["punch_hard_1", "punch_hard_2", "punch_hardst_1", "hit_1", "hit_2"], gain: 0.85, var: 0.08, ms: 55, prio: 2, rev: 0.3,
                  variants: { soft: ["slime_1", "slime_2", "slime_3", "slime_5", "rd_slime_1", "squish_1"], metal: ["metal_hit_1", "metal_hit_3", "metal_hit_5", "clash_1", "sword_hit_1", "sword_hit_2", "hit_metal_1", "hit_metal_2"] } },
      kill:     { files: ["punch_hard_1", "punch_hardst_1", "kill_1", "kill_2", "chop_1"], gain: 0.95, var: 0.07, ms: 60, prio: 2, rev: 0.3,
                  variants: { soft: ["squish_2", "squish_3", "slime_2", "slime_5"], metal: ["bones_1", "skull_1", "metal_hit_2", "metal_ring_1"] } },
      hurt:     { files: ["punch_hardst_1", "hurt_1"], gain: 1.0, var: 0.04, prio: 3, layer: true, rev: 0.2, duck: 0.5 },
      gem:      { files: ["gem_1", "gem_2", "gem_3", "item_gem_1", "item_gem_4"], gain: 0.8, var: 0.1, ms: 70, prio: 1, rev: 0.3 },
      coin:     { files: ["coin_rpg_1", "coin_rpg_2", "coin_rpg_3", "coin_drop_1", "item_coins_1", "coin_3"], gain: 0.8, var: 0.06, ms: 50, prio: 1, rev: 0.2 },
      click:    { files: ["click_1", "click_2", "click_3"], gain: 0.8, var: 0.03, prio: 2 },
      blub:     { files: ["slime_1", "squish_2"], gain: 0.7, var: 0.08, ms: 120, prio: 2, rev: 0.2 }, // a subject is born
      raise:    { files: ["bones_1", "rise_1", "rise_2", "skull_1"], gain: 0.85, var: 0.08, ms: 140, prio: 2, rev: 0.3 }, // a skeleton climbs out of the ground
      pick:     { files: ["rpg_book_1", "rpg_book_2"], gain: 0.8, var: 0.05, prio: 2, rev: 0.2 },
      equip:    { files: ["unsheathe_1", "unsheathe_3", "unsheathe_5"], with: ["armor_1", "chainmail_1", "cloth_1"], withGain: 0.6, gain: 0.85, var: 0.03, prio: 3, rev: 0.3 },
      error:    { files: ["error_1"], gain: 0.8, var: 0, prio: 2 },
      levelup:  { files: ["lvl_orch_1", "lvl_mallet_1"], gain: 1.0, var: 0.02, prio: 3, rev: 0.35, duck: 0.5 },
      chest:    { files: ["unlock_1", "rd_lock_open_1"], with: ["drawer_1", "door_open_1"], withGain: 0.7, gain: 0.9, var: 0.03, prio: 2, rev: 0.3 },
      heart:    { files: ["bubble_1", "bubble_2", "bubble_3", "bottle_1", "pep_1"], gain: 0.9, var: 0.05, prio: 2, rev: 0.3 },
      magnet:   { files: ["belltree_up_1", "rise_1", "rise_2"], gain: 0.9, var: 0.03, prio: 2, rev: 0.4 },
      revive:   { files: ["powerup_1", "powerup_2", "jump_1", "rise_2"], gain: 1.0, var: 0.03, prio: 3, rev: 0.4, duck: 0.5 },
      evolve:   { files: ["stinger_steel_1", "stinger_steel_2"], with: ["anvil_1", "blade_1", "blade_2"], withGain: 0.8, gain: 1.0, var: 0, prio: 3, layer: true, rev: 0.4, duck: 0.5 },
      dawn:     { files: ["victory_1"], gain: 1.0, var: 0, prio: 3, rev: 0.4, duck: 0.7 },
      boss:     { files: ["roar_1", "roar_2", "creature_roar_1", "creature_roar_3"], with: ["strings_1"], withGain: 0.7, gain: 1.0, var: 0.03, prio: 3, layer: true, rev: 0.4, duck: 0.6 },
      swarm:    { files: ["alarm_2"], gain: 0.7, var: 0, prio: 2, layer: true, rev: 0.3 },
      bossdie:  { files: ["boom_low_1", "bell_1", "roar_rev_1"], gain: 1.0, var: 0, prio: 3, layer: true, all: true, rev: 0.5, duck: 0.7 },
      death:    { files: ["loss_1"], with: ["fall_1"], withGain: 0.7, gain: 1.0, var: 0, prio: 3, rev: 0.4, duck: 0.8 },
      thunder:  { files: ["thunder_1", "thunder_2", "thunder_3"], with: ["zap_1", "zap_2"], withGain: 0.6, gain: 0.6, var: 0.05, ms: 160, prio: 2, layer: true, rev: 0.4 },
      dice:     { files: ["dice_1", "dice_2"], gain: 0.9, var: 0.05, ms: 90, prio: 2 },
      cards:    { files: ["cards_1", "cards_2"], gain: 0.8, var: 0.06, ms: 80, prio: 1 },
      explode:  { files: ["explosion_1", "cannon_1", "boom_1"], gain: 1.0, var: 0.06, ms: 90, prio: 3, layer: true, rev: 0.35, duck: 0.4 },
      fire:     { files: ["fire_1", "fire_2", "fire_3", "fire_5", "fire_7"], gain: 0.8, var: 0.06, ms: 120, prio: 1, rev: 0.3 },
      bossIntro: { files: [], synth: true, prio: 3, duck: 0.6 } // no recording: a brass swell + drum impact (see synth()) — needs to be clean and loud, so it is synthesised
    },
    buf: {}, _loading: false, _voices: 0,

    // Decode the sample packs in the background after the first gesture (3 at a time, hottest sounds first). Synth plays meanwhile.
    loadSamples() {
      if (this._loading || !this.ctx || typeof fetch !== "function") return;
      this._loading = true;
      const hot = ["swing_1", "punch_hard_1", "hit_1", "gem_1", "coin_rpg_3", "knife_1", "click_1", "rpg_spell_1", "slime_1", "bow_1", "squish_2"];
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
    // play a decoded sample (random variant, small pitch jitter, priority voice cap, optional reverb send). returns false if nothing played
    sample(name, S, opt) {
      const pool = (opt && opt.soft && S.variants && S.variants.soft) || (opt && opt.metal && S.variants && S.variants.metal) || S.files;
      const list = S.all ? pool : pool.filter((f) => this.buf[f]);
      if (!list.length) return false;
      const prio = S.prio || 2, cap = prio >= 3 ? 1e9 : prio === 2 ? 20 : 14;
      if (this._voices >= cap) return false; // voice cap: low-priority sounds drop first, important ones never
      const hard = prio >= 3 ? 1e9 : 32; // stingers are never refused; everything else yields at the absolute ceiling
      const play1 = (f, g0) => { const b = this.buf[f]; if (!b || this._voices >= hard) return; const src = this.ctx.createBufferSource(); src.buffer = b;
        const g = this.ctx.createGain(); g.gain.value = g0 * (opt && opt.vol != null ? opt.vol : 1);
        src.playbackRate.value = 1 + (Math.random() * 2 - 1) * (S.var || 0); src.connect(g); g.connect(this.sfxBus);
        if (S.rev && this.sfxSend) { const s = this.ctx.createGain(); s.gain.value = S.rev; g.connect(s); s.connect(this.sfxSend); }
        this._voices++; src.onended = () => { this._voices = Math.max(0, this._voices - 1); }; src.start(); };
      const base = S.gain || 0.8;
      if (S.all) pool.forEach((f, k) => setTimeout(() => play1(f, base), k * 90)); else play1(list[(Math.random() * list.length) | 0], base);
      const extra = (S.with || []).filter((f) => this.buf[f]); if (extra.length) play1(extra[(Math.random() * extra.length) | 0], base * (S.withGain || 1)); // companion layer (always)
      return true;
    },

    applySettings() {
      if (!this.ctx) return;
      this.sfxBus.gain.value = this.sfxOn ? 1 : 0;
      this.musicBus.gain.setTargetAtTime(this.musicOn && !this._adSuspended && !this._ended ? this.MUSIC_LEVEL * (this._menuDucked ? 0.32 : 1) : 0, this.ctx.currentTime, 0.1);
    },
    setSfx(on) { this.sfxOn = on; this.applySettings(); },
    // held dip for menus (pause / level-up): music drops 10 dB and is muffled (low-pass to 700 Hz) so the player can think
    setDucked(on) {
      this._menuDucked = !!on;
      if (!this.ctx || !this.musicBus) return;
      const t = this.ctx.currentTime, base = this.MUSIC_LEVEL, k = on ? 0.32 : 1, g = this.musicBus.gain;
      g.cancelScheduledValues(t); g.setValueAtTime(g.value, t); g.linearRampToValueAtTime(base * k, t + 0.25);
      this.musicLP.frequency.cancelScheduledValues(t); this.musicLP.frequency.setValueAtTime(this.musicLP.frequency.value, t); this.musicLP.frequency.linearRampToValueAtTime(on ? 700 : 18000, t + 0.25);
    },
    setMusic(on) { this.musicOn = on; this.applySettings(); if (on) this.startMusic(); else this.stopMusic(); },
    suspendForAd() { this._adSuspended = true; this.applySettings(); },
    resumeFromAd() { this._adSuspended = false; this.applySettings(); },
    // dip the music under a big moment, then come back
    duckMusic(k) {
      if (!this.ctx || !this.musicOn || !k || !this.musicBus) return;
      const g = this.musicBus.gain, t = this.ctx.currentTime, base = this.MUSIC_LEVEL;
      if (!g.cancelScheduledValues || !g.setValueAtTime) return;
      g.cancelScheduledValues(t); g.setValueAtTime(g.value, t); g.linearRampToValueAtTime(base * (1 - k), t + 0.04); g.linearRampToValueAtTime(base, t + 1.4);
    },

    // ---------- primitives (synth fallbacks / layered sub) ----------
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
      if (S) { if (S.ms && this.throttled("s:" + name, S.ms)) return; if (S.duck) this.duckMusic(S.duck); if (S.files.length && this.sample(name, S, opt) && !S.layer) return; }
      if (this.synth(name, opt) === false) return; // no sample (yet / failed) or layered underneath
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
        case "hurt": this.tone({ type: "sine", f0: 140, f1: 48, dur: 0.22, vol: 0.2, attack: 0.004 }); break; // sub thump under the recording (small speakers)
        case "heartbeat": this.tone({ type: "sine", f0: 70, f1: 45, dur: 0.12, vol: 0.22 }); this.tone({ type: "sine", f0: 65, f1: 40, dur: 0.12, vol: 0.18, delay: 0.18 }); break;
        case "levelup": [587.3, 698.5, 880, 1174.7].forEach((f, i) => this.tone({ type: "triangle", f0: f, dur: 0.18, vol: 0.09, delay: i * 0.07 })); break; // D5 F5 A5 D6 — the score's key
        case "pick": this.tone({ type: "triangle", f0: 660, f1: 990, dur: 0.12, vol: 0.08 }); break;
        case "click": this.tone({ type: "square", f0: 600, f1: 500, dur: 0.035, vol: 0.04, filter: 2000 }); break;
        case "coin": this.tone({ type: "triangle", f0: 1200, f1: 1800, dur: 0.09, vol: 0.05 }); break;
        case "chest": { for (let i = 0; i < 6; i++) this.tone({ type: "sine", f0: 900 + r() * 900, f1: 1400 + r() * 900, dur: 0.08, vol: 0.05, delay: i * 0.05 }); [587.3, 880, 1174.7].forEach((f, i) => this.tone({ type: "triangle", f0: f, dur: 0.35, vol: 0.07, delay: 0.32 + i * 0.02 })); } break;
        case "evolve": { [293.7, 349.2, 440, 587.3, 698.5, 880].forEach((f, i) => this.tone({ type: "sawtooth", f0: f, dur: 0.3, vol: 0.06, delay: i * 0.06, filter: 3000 })); this.noise({ freq: 2500, dur: 0.6, vol: 0.08, type: "highpass" }); } break;
        case "boss": this.tone({ type: "sine", f0: 90, f1: 50, dur: 0.9, vol: 0.22, attack: 0.02 }); this.tone({ type: "sine", f0: 135, f1: 75, dur: 0.7, vol: 0.12, delay: 0.15 }); break; // sub growl under the roar
        case "bossdie": this.tone({ type: "sine", f0: 160, f1: 32, dur: 1.1, vol: 0.26, attack: 0.005 }); this.noise({ freq: 300, dur: 0.5, vol: 0.08, type: "lowpass" }); break;
        case "death": this.tone({ type: "sine", f0: 220, f1: 30, dur: 1.0, vol: 0.22, attack: 0.01 }); break;
        case "dawn": [587.3, 698.5, 880, 1174.7, 1396.9, 1760].forEach((f, i) => this.tone({ type: "triangle", f0: f, dur: 0.6, vol: 0.09, delay: i * 0.1 })); // rising D minor this.noise({ freq: 4000, dur: 1.2, vol: 0.05, type: "highpass" }); break;
        case "swarm": this.noise({ freq: 1800, dur: 0.5, vol: 0.06, type: "bandpass", q: 0.5 }); break;
        case "explode": this.tone({ type: "sine", f0: 110, f1: 30, dur: 0.5, vol: 0.24, attack: 0.004 }); break; // sub under the blast
        case "heart": this.tone({ type: "sine", f0: 440, f1: 880, dur: 0.25, vol: 0.09 }); this.tone({ type: "sine", f0: 660, f1: 1320, dur: 0.25, vol: 0.07, delay: 0.08 }); break;
        case "magnet": this.tone({ type: "sine", f0: 300, f1: 1500, dur: 0.4, vol: 0.08 }); break;
        case "revive": [293.7, 440, 587.3, 880].forEach((f, i) => this.tone({ type: "triangle", f0: f, dur: 0.4, vol: 0.1, delay: i * 0.08 })); break;
        case "thunder": this.noise({ freq: 2400, dur: 0.05, vol: 0.12, type: "highpass", q: 0.5 }); this.tone({ type: "sine", f0: 120, f1: 40, dur: 0.5, vol: 0.14, attack: 0.004 }); break; // the crack + sub under the rumble
        case "zap": if (this.throttled("zap", 80)) return; this.tone({ type: "square", f0: 1400 + r() * 400, f1: 300, dur: 0.08, vol: 0.035, filter: 3000 }); break;
        case "whoosh": if (this.throttled("whoosh", 120)) return; this.noise({ freq: 700, dur: 0.12, vol: 0.04, type: "bandpass", q: 0.6 }); break;
        case "raise": if (this.throttled("raise", 140)) return; this.noise({ freq: 1800, dur: 0.16, vol: 0.05, type: "bandpass", q: 0.8 }); [110, 165, 220].forEach((f, i) => this.tone({ type: "sawtooth", f0: f, f1: f * 1.5, dur: 0.32, vol: 0.045, delay: i * 0.05, filter: 900 })); break; // bones rattling + a low choir as the dead stand up
        case "fire": if (this.throttled("fire", 120)) return; this.noise({ freq: 1400, dur: 0.35, vol: 0.07, type: "bandpass", q: 0.5 }); this.noise({ freq: 260, dur: 0.6, vol: 0.08, type: "lowpass", q: 0.7, delay: 0.05 }); break;
        case "bossIntro": { // brass swell (detuned saws through a rising filter) + deep impact + a bell-like tone: the "something big is here" cue. A1 + C#4/E4 (the dominant of D minor)
          const c = this.ctx, t = c.currentTime;
          const f = c.createBiquadFilter(); f.type = "lowpass"; f.frequency.setValueAtTime(220, t); f.frequency.exponentialRampToValueAtTime(2600, t + 0.9); f.Q.value = 1.2;
          const g = c.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.3, t + 0.5); g.gain.setValueAtTime(0.3, t + 1.3); g.gain.exponentialRampToValueAtTime(0.0001, t + 2.4);
          f.connect(g); g.connect(this.sfxBus); const s = c.createGain(); s.gain.value = 0.5; g.connect(s); s.connect(this.sfxSend);
          for (const [fr, dt] of [[55, 0], [55, 9], [82.4, -7], [110, 4], [164.8, 6]]) { const o = c.createOscillator(); o.type = "sawtooth"; o.frequency.value = fr; o.detune.value = dt; o.connect(f); o.start(t); o.stop(t + 2.5); }
          this.tone({ type: "sine", f0: 120, f1: 28, dur: 1.2, vol: 0.3, attack: 0.004 }); // impact
          this.tone({ type: "sine", f0: 880, f1: 870, dur: 1.6, vol: 0.05, attack: 0.01 }); this.tone({ type: "sine", f0: 1320, f1: 1310, dur: 1.2, vol: 0.03, attack: 0.01, delay: 0.02 }); // bell
          break;
        }
      }
    },

    // ===================================================================== MUSIC
    // A sampler/sequencer: drums, a Karplus–Strong lute and a filtered bass are rendered once into buffers (buildInstruments);
    // pads and the lead are live oscillators (so their filters can breathe). 8-bar loop in D minor, three intensity levels that
    // the game switches by run time (1 night watch → 2 battle → 3 boss), applied at bar lines with a crash. Everything is
    // humanised (±6 ms, ±8 % velocity) and routed through a hall reverb + a dotted-eighth delay.
    NOTE(n) { // "D4", "Bb3", "C#5" → Hz
      const m = /^([A-G])([#b]?)(-?\d)$/.exec(n); if (!m) return 440;
      const base = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 }[m[1]] + (m[2] === "#" ? 1 : m[2] === "b" ? -1 : 0);
      return 440 * Math.pow(2, (base + (parseInt(m[3], 10) + 1) * 12 - 69) / 12);
    },
    // ---- instrument generators (pure: (sr, rng) → Float32Array) so the mix can be calibrated offline ----
    SYNTH: {
      kick(sr, r) { const n = (sr * 0.5) | 0, d = new Float32Array(n); let ph = 0; for (let i = 0; i < n; i++) { const t = i / sr, f = 44 + 170 * Math.exp(-t * 42); ph += 2 * Math.PI * f / sr; d[i] = (Math.sin(ph) * Math.exp(-t * 6.5) * 0.95) + (t < 0.003 ? (r() * 2 - 1) * 0.5 * (1 - t / 0.003) : 0); } return d; },
      tom(sr, r, f0, f1, dec) { const n = (sr * 0.55) | 0, d = new Float32Array(n); let ph = 0; for (let i = 0; i < n; i++) { const t = i / sr, f = f1 + f0 * Math.exp(-t * 18); ph += 2 * Math.PI * f / sr; d[i] = Math.sin(ph) * Math.exp(-t * dec) * 0.9 + (t < 0.004 ? (r() * 2 - 1) * 0.25 * (1 - t / 0.004) : 0); } return d; },
      // one-pole filters (hp: y += a·(x − x1 − y1) … written out inline below)
      snare(sr, r) { const n = (sr * 0.35) | 0, d = new Float32Array(n); let ph = 0, hp1 = 0, hp1x = 0, hp2 = 0, hp2x = 0, lp = 0; const a = 1 - Math.exp(-2 * Math.PI * 1800 / sr), ah = Math.exp(-2 * Math.PI * 700 / sr);
        for (let i = 0; i < n; i++) { const t = i / sr, f = 190 + 120 * Math.exp(-t * 60); ph += 2 * Math.PI * f / sr; const body = Math.sin(ph) * Math.exp(-t * 26) * 0.55; const w = r() * 2 - 1;
          hp1 = ah * (hp1 + w - hp1x); hp1x = w; hp2 = ah * (hp2 + hp1 - hp2x); hp2x = hp1; lp += a * (hp2 - lp); // band-passed noise ≈ 700 Hz–1.8 kHz
          d[i] = body + lp * Math.exp(-t * 15) * 1.6 + (t < 0.002 ? w * 0.5 * (1 - t / 0.002) : 0); } return d; },
      hat(sr, r, open) { const n = (sr * (open ? 0.32 : 0.07)) | 0, d = new Float32Array(n); let h1 = 0, h1x = 0, h2 = 0, h2x = 0, h3 = 0, h3x = 0; const ah = Math.exp(-2 * Math.PI * 6500 / sr);
        for (let i = 0; i < n; i++) { const t = i / sr, w = r() * 2 - 1; h1 = ah * (h1 + w - h1x); h1x = w; h2 = ah * (h2 + h1 - h2x); h2x = h1; h3 = ah * (h3 + h2 - h3x); h3x = h2; d[i] = h3 * Math.exp(-t * (open ? 9 : 55)) * (open ? 0.3 : 0.5); } return d; },
      crash(sr, r) { const n = (sr * 1.8) | 0, d = new Float32Array(n); let h1 = 0, h1x = 0, h2 = 0, h2x = 0; const ah = Math.exp(-2 * Math.PI * 4200 / sr);
        for (let i = 0; i < n; i++) { const t = i / sr, w = r() * 2 - 1; h1 = ah * (h1 + w - h1x); h1x = w; h2 = ah * (h2 + h1 - h2x); h2x = h1; d[i] = h2 * Math.exp(-t * 2.2) * 0.6 * Math.min(1, t / 0.004); } return d; },
      rim(sr, r) { const n = (sr * 0.12) | 0, d = new Float32Array(n); let ph = 0, ph2 = 0; for (let i = 0; i < n; i++) { const t = i / sr; ph += 2 * Math.PI * 1750 / sr; ph2 += 2 * Math.PI * 2600 / sr; d[i] = (Math.sin(ph) * 0.6 + Math.sin(ph2) * 0.4) * Math.exp(-t * 60) * 0.7 + (t < 0.001 ? (r() * 2 - 1) * 0.3 : 0); } return d; },
      bass(sr, r, f) { const n = (sr * 0.75) | 0, d = new Float32Array(n); let ph1 = 0, ph2 = 0, ph3 = 0, lp = 0, lp2 = 0; const det = 1.004; for (let i = 0; i < n; i++) { const t = i / sr; ph1 += 2 * Math.PI * f / sr; ph2 += 2 * Math.PI * f * det / sr; ph3 += 2 * Math.PI * f * 0.5 / sr; const saw = (x) => 2 * (x - Math.floor(x + 0.5)); const sq = (x) => (Math.sin(x) > 0 ? 1 : -1); const cut = 160 + 1400 * Math.exp(-t * 9); const a = 1 - Math.exp(-2 * Math.PI * cut / sr); const v = saw(ph1) * 0.5 + saw(ph2) * 0.5 + sq(ph3) * 0.25; lp += a * (v - lp); lp2 += a * (lp - lp2); const env = Math.min(1, t / 0.006) * (0.55 + 0.45 * Math.exp(-t * 4)) * Math.exp(-Math.max(0, t - 0.5) * 14); d[i] = (lp2 * 0.8 + Math.sin(ph3) * 0.5) * env * 0.8; } return d; },
      pluck(sr, r, f) { // Karplus–Strong: a lute/harp-like string
        const n = (sr * 1.4) | 0, N = Math.max(2, Math.round(sr / f)), d = new Float32Array(n), ring = new Float32Array(N); let lp = 0;
        for (let i = 0; i < N; i++) { const w = r() * 2 - 1; lp += 0.5 * (w - lp); ring[i] = lp; }
        const damp = 0.5 + 0.5 * Math.exp(-f / 900); let idx = 0, prev = 0;
        for (let i = 0; i < n; i++) { const cur = ring[idx]; const v = damp * 0.5 * (cur + prev) * 0.9965; ring[idx] = v; prev = cur; d[i] = cur * Math.min(1, i / 40) * Math.exp(-i / sr * 1.6); idx = (idx + 1) % N; }
        return d; },
    },
    buildInstruments() {
      const c = this.ctx, sr = c.sampleRate, S = this.SYNTH, I = (this._instr = { notes: {} });
      let seed = 11; const r = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;
      const mk = (d, pk) => { let m = 0; for (let i = 0; i < d.length; i++) m = Math.max(m, Math.abs(d[i])); const g = m > 0 ? (pk || 0.9) / m : 1; const b = c.createBuffer(1, d.length, sr), o = b.getChannelData(0); for (let i = 0; i < d.length; i++) o[i] = d[i] * g; return b; }; // normalised to a set peak
      I.kick = mk(S.kick(sr, r), 0.95); I.snare = mk(S.snare(sr, r), 0.85); I.hatC = mk(S.hat(sr, r, false), 0.45); I.hatO = mk(S.hat(sr, r, true), 0.4); I.crash = mk(S.crash(sr, r), 0.6); I.rim = mk(S.rim(sr, r), 0.6);
      I.tomL = mk(S.tom(sr, r, 70, 95, 9), 0.85); I.tomH = mk(S.tom(sr, r, 110, 150, 10), 0.8);
      for (const n of new Set(this.SCORE.roots)) I["bass_" + n] = mk(S.bass(sr, r, this.NOTE(n)), 0.85);
      const used = new Set(this.SCORE.prog.flat().concat([this.SCORE.motifA, this.SCORE.motifB, this.SCORE.motifA2, this.SCORE.motifB2].flatMap((m) => m.map((e) => e[1]))));
      for (const n of used) I["pluck_" + n] = mk(S.pluck(sr, r, this.NOTE(n)), 0.8);
    },
    // ---- score ----
    SCORE: {
      bpm: 112,
      // 8 bars: Dm | Bb | F | C | Dm | Gm | Bb | A   (pad voicings: root, 3rd, 5th, root up)
      prog: [["D3", "F3", "A3", "D4"], ["Bb2", "D3", "F3", "Bb3"], ["F3", "A3", "C4", "F4"], ["C3", "E3", "G3", "C4"], ["D3", "F3", "A3", "D4"], ["G2", "Bb3", "D4", "G3"], ["Bb2", "D3", "F3", "Bb3"], ["A2", "C#4", "E4", "A3"]],
      roots: ["D2", "Bb1", "F2", "C2", "D2", "G2", "Bb1", "A2"],
      drums: { // step → velocity (16 steps per bar)
        1: { kick: { 0: 0.75, 8: 0.5 }, rim: { 4: 0.35, 12: 0.35 } },
        2: { kick: { 0: 0.95, 6: 0.55, 8: 0.9, 10: 0.5 }, snare: { 4: 0.85, 7: 0.22, 12: 0.85, 15: 0.3 }, hatC: { 0: 0.5, 2: 0.3, 4: 0.3, 6: 0.3, 8: 0.5, 10: 0.3, 12: 0.3, 14: 0.3 } },
        3: { kick: { 0: 1, 3: 0.5, 8: 0.95, 11: 0.5 }, snare: { 4: 0.9, 12: 0.9 }, tomL: { 6: 0.6, 14: 0.7 }, tomH: { 2: 0.45, 10: 0.5 }, hatC: { 0: 0.45, 1: 0.22, 2: 0.3, 3: 0.22, 4: 0.3, 5: 0.22, 6: 0.3, 7: 0.22, 8: 0.45, 9: 0.22, 10: 0.3, 11: 0.22, 12: 0.3, 13: 0.22, 14: 0.3, 15: 0.22 } },
      },
      bass: { // [step, interval (semitones from the bar's root), length in steps]
        1: [[0, 0, 6], [8, 7, 6]],
        2: [[0, 0, 2], [3, 0, 2], [6, 7, 2], [8, 0, 2], [10, 0, 2], [12, 12, 2], [14, 7, 2]],
        3: [[0, 0, 2], [2, 12, 2], [4, 0, 2], [6, 7, 2], [8, 0, 2], [10, 12, 2], [12, 0, 2], [14, 7, 2]],
      },
      arp: { // [step, chord-tone index (0 root, 1 3rd, 2 5th, 3 root up), +octave]
        2: [[0, 0, 0], [3, 1, 0], [6, 2, 0], [8, 3, 0], [11, 2, 0], [14, 1, 0]],
        3: [[0, 0, 1], [2, 1, 1], [4, 2, 1], [6, 3, 1], [8, 3, 1], [10, 2, 1], [12, 1, 1], [14, 0, 1]],
      },
      // lead / lute motifs over 2-bar phrases: [step in phrase, note, length in steps]
      motifA: [[0, "D5", 3], [3, "C5", 2], [6, "A4", 2], [8, "Bb4", 3], [11, "A4", 3], [14, "F4", 2]],
      motifB: [[0, "A4", 3], [3, "G4", 2], [6, "F4", 2], [8, "E4", 4], [12, "C4", 2], [14, "D4", 2]],
      motifA2: [[0, "D5", 2], [2, "F5", 2], [4, "E5", 2], [6, "D5", 2], [8, "Bb4", 3], [11, "C5", 3], [14, "D5", 2]],
      motifB2: [[0, "F5", 3], [3, "E5", 2], [6, "D5", 2], [8, "C#5", 4], [12, "E5", 2], [14, "D5", 2]],
    },
    startMusic() {
      if (!this.ctx || !this.musicOn || this._music) return;
      const c = this.ctx, SC = this.SCORE, M = (this._music = { step: 0, next: c.currentTime + 0.08, timer: null, level: this._levelWant || 1, want: this._levelWant || 1, stepDur: 60 / SC.bpm / 4, padNotes: null, padOsc: [], padGain: null, leadOsc: null, leadGain: null, leadFilter: null, lfo: null });
      if (!this._instr) this.buildInstruments();
      // hall reverb + dotted-eighth delay for the melodic voices
      M.bus = c.createGain(); M.bus.gain.value = 1; M.bus.connect(this.musicBus);
      const opt = (fn) => { try { return fn(); } catch (e) { return null; } };
      M.verb = opt(() => { const v = c.createConvolver(); v.buffer = this.impulse(2.4, 3500); return v; });
      M.send = c.createGain(); M.send.gain.value = 1;
      if (M.verb) { M.verbGain = c.createGain(); M.verbGain.gain.value = 0.42; M.send.connect(M.verb); M.verb.connect(M.verbGain); M.verbGain.connect(this.musicBus); } else M.send.gain.value = 0;
      M.delay = opt(() => { const d = c.createDelay(1.0); d.delayTime.value = M.stepDur * 3; return d; });
      if (M.delay) { M.delayGain = c.createGain(); M.delayGain.gain.value = 0.32; M.delayFb = c.createGain(); M.delayFb.gain.value = 0.35; M.delayFilter = c.createBiquadFilter(); M.delayFilter.type = "lowpass"; M.delayFilter.frequency.value = 2200; M.delay.connect(M.delayFilter); M.delayFilter.connect(M.delayGain); M.delayGain.connect(this.musicBus); M.delayFilter.connect(M.delayFb); M.delayFb.connect(M.delay); M.dsend = c.createGain(); M.dsend.gain.value = 1; M.dsend.connect(M.delay); } else { M.dsend = c.createGain(); M.dsend.gain.value = 0; }
      // pads: a low-passed bank of detuned saws that follows the chord (live, so the filter can open with intensity)
      M.padFilter = c.createBiquadFilter(); M.padFilter.type = "lowpass"; M.padFilter.frequency.value = 700; M.padFilter.Q.value = 0.6;
      M.padGain = c.createGain(); M.padGain.gain.value = 0.0; M.padFilter.connect(M.padGain); M.padGain.connect(M.bus);
      const ps = c.createGain(); ps.gain.value = 0.6; M.padGain.connect(ps); ps.connect(M.send);
      M.padGain.gain.setTargetAtTime(this.PAD_LEVEL[this._levelWant || 1], c.currentTime, 1.5);
      // lead: triangle + a touch of saw, vibrato after the attack, portamento between notes
      M.leadFilter = c.createBiquadFilter(); M.leadFilter.type = "lowpass"; M.leadFilter.frequency.value = 2400; M.leadFilter.Q.value = 0.8;
      M.leadGain = c.createGain(); M.leadGain.gain.value = 0; M.leadFilter.connect(M.leadGain); M.leadGain.connect(M.bus);
      const ls = c.createGain(); ls.gain.value = 0.5; M.leadGain.connect(ls); ls.connect(M.send); const ld = c.createGain(); ld.gain.value = 0.35; M.leadGain.connect(ld); ld.connect(M.dsend);
      M.lfo = c.createOscillator(); M.lfo.frequency.value = 5.2; M.lfoGain = c.createGain(); M.lfoGain.gain.value = 0; M.lfo.connect(M.lfoGain); M.lfo.start();
      M.timer = setInterval(() => this.schedule(), 25);
      this.schedule();
    },
    stopMusic() { const M = this._music; if (!M) return; clearInterval(M.timer); try { for (const o of M.padOsc) { o.g.gain.setTargetAtTime(0, this.ctx.currentTime, 0.05); o.osc.stop(this.ctx.currentTime + 0.3); } if (M.leadOsc) { M.leadGain.gain.setTargetAtTime(0, this.ctx.currentTime, 0.05); for (const o of M.leadOsc) o.stop(this.ctx.currentTime + 0.3); } if (M.lfo) M.lfo.stop(this.ctx.currentTime + 0.3); } catch (e) { /* already gone */ } this._music = null; },
    setIntensity(i) { i = Math.max(1, Math.min(3, i | 0)); this._levelWant = i; if (this._music) this._music.want = i; },
    // ending: fade the score out under the death / dawn stinger and hold the sequencer; resumeMusic() brings it back for the next run
    endMusic(fade = 0.8) {
      if (!this.ctx || !this.musicBus) return; this._ended = true;
      const g = this.musicBus.gain, t = this.ctx.currentTime;
      if (g.cancelScheduledValues) { g.cancelScheduledValues(t); g.setValueAtTime(g.value, t); g.linearRampToValueAtTime(0, t + fade); }
      if (this._music) { clearInterval(this._music.timer); this._music.timer = null; }
    },
    resumeMusic() { this._ended = false; this.applySettings(); if (this.musicOn && !this._music) this.startMusic(); else if (this._music && !this._music.timer) { this._music.next = this.ctx.currentTime + 0.05; this._music.timer = setInterval(() => this.schedule(), 25); } },
    // the pad chord changes every 2 bars; crossfade old oscillators out
    setPad(M, chord) {
      const c = this.ctx, t = c.currentTime;
      for (const o of M.padOsc) { o.g.gain.cancelScheduledValues(t); o.g.gain.setValueAtTime(o.g.gain.value, t); o.g.gain.linearRampToValueAtTime(0, t + 1.2); try { o.osc.stop(t + 1.3); } catch (e) { /* */ } }
      M.padOsc = [];
      chord.forEach((n, i) => { for (const det of [-6, 6]) { const osc = c.createOscillator(); osc.type = "sawtooth"; osc.frequency.value = this.NOTE(n); osc.detune.value = det + (i === 0 ? 0 : 2); const g = c.createGain(); g.gain.value = 0; osc.connect(g); g.connect(M.padFilter); osc.start(t); g.gain.linearRampToValueAtTime(i === 0 ? 0.11 : 0.08, t + 0.9); M.padOsc.push({ osc, g }); } });
      M.padNotes = chord;
    },
    leadNote(M, f, t, dur, vel) {
      const c = this.ctx;
      if (!M.leadOsc) { M.leadOsc = []; const o1 = c.createOscillator(); o1.type = "triangle"; const o2 = c.createOscillator(); o2.type = "sawtooth"; const g2 = c.createGain(); g2.gain.value = 0.18; o2.connect(g2); g2.connect(M.leadFilter); o1.connect(M.leadFilter); M.lfoGain.connect(o1.detune); M.lfoGain.connect(o2.detune); o1.start(); o2.start(); M.leadOsc = [o1, o2]; }
      for (const o of M.leadOsc) { o.frequency.cancelScheduledValues(t); o.frequency.setTargetAtTime(f, t, 0.035); }
      const g = M.leadGain.gain; g.cancelScheduledValues(t); g.setValueAtTime(g.value, t); g.linearRampToValueAtTime(0.3 * vel, t + 0.04); g.setValueAtTime(0.3 * vel, t + Math.max(0.05, dur - 0.06)); g.linearRampToValueAtTime(0.0001, t + dur + 0.08);
      M.lfoGain.gain.cancelScheduledValues(t); M.lfoGain.gain.setValueAtTime(0, t); M.lfoGain.gain.linearRampToValueAtTime(9, t + 0.35);
    },
    hit(M, buf, t, vel, send, dsend) { // one-shot sampler voice
      const c = this.ctx, s = c.createBufferSource(); s.buffer = buf; const g = c.createGain(); g.gain.value = vel; s.connect(g); g.connect(M.bus);
      if (send && M.send) { const sg = c.createGain(); sg.gain.value = send; g.connect(sg); sg.connect(M.send); }
      if (dsend && M.dsend) { const dg = c.createGain(); dg.gain.value = dsend; g.connect(dg); dg.connect(M.dsend); }
      s.start(t);
    },
    schedule() {
      const M = this._music; if (!M || !this.ctx) return;
      const c = this.ctx, SC = this.SCORE, I = this._instr, SD = M.stepDur, r = Math.random, jit = (ms) => (r() * 2 - 1) * ms / 1000;
      while (M.next < c.currentTime + 0.14) {
        const step = M.step, bar = Math.floor(step / 16), s16 = step % 16, loop8 = bar % 8, t0 = M.next;
        if (s16 === 0) { // bar line: apply level changes, pads every 2 bars, crash on the way up
          if (M.want !== M.level) { if (M.want > M.level) this.hit(M, I.crash, t0, 0.55, 0.6, 0); M.level = M.want; }
          M.bus.gain.setTargetAtTime([1, 0.8, 0.68][M.level - 1], t0, 0.4); // denser levels are trimmed so they do not simply get louder
          if (!M.padNotes || M.padNotes.join() !== SC.prog[loop8].join()) this.setPad(M, SC.prog[loop8]); // only re-voice when the chord changes (no re-attack on a held chord)
          M.padFilter.frequency.setTargetAtTime([700, 1050, 1600][M.level - 1], t0, 0.6);
          M.padGain.gain.setTargetAtTime(this.PAD_LEVEL[M.level], t0, 0.8);
        }
        const L = M.level, D = SC.drums[L], root = SC.roots[loop8], chord = SC.prog[loop8];
        const ph = (loop8 % 2) * 16 + s16; // step within the 2-bar phrase
        // drums
        const DGV = { kick: 0.95, snare: 0.7, hatC: 0.5, rim: 0.45, tomL: 0.8, tomH: 0.7 };
        for (const k in D) if (D[k][s16] != null) { const v = D[k][s16] * (0.92 + r() * 0.16); this.hit(M, I[k], t0 + (k === "kick" ? jit(1) : jit(5)), v * DGV[k], k === "snare" ? 0.35 : 0, 0); }
        if (L >= 2 && s16 === 14 && bar % 4 === 3 && r() < 0.5) this.hit(M, I.hatO, t0 + jit(4), 0.3, 0.2, 0); // occasional open hat
        // bass
        for (const [st, iv, len] of SC.bass[L]) if (st === s16) { const buf = I["bass_" + root]; const s = c.createBufferSource(); s.buffer = buf; s.playbackRate.value = Math.pow(2, iv / 12); const g = c.createGain(); g.gain.value = (L === 1 ? 0.28 : 0.36) * (0.9 + r() * 0.2); const e = c.createGain(); const t = t0 + jit(2); e.gain.setValueAtTime(1, t); e.gain.setValueAtTime(1, t + len * SD - 0.03); e.gain.linearRampToValueAtTime(0, t + len * SD); s.connect(g); g.connect(e); e.connect(M.bus); s.start(t); s.stop(t + len * SD + 0.05); }
        // lute: arpeggio (L2+) and the motifs at L1
        const pl = (note, t, v, oct) => { const b = I["pluck_" + note]; if (!b) return; this.hit(M, b, t, v, 0.5, 0.3); if (oct) { const s2 = c.createBufferSource(); s2.buffer = b; s2.playbackRate.value = 2; const g2 = c.createGain(); g2.gain.value = v * 0.35; s2.connect(g2); g2.connect(M.bus); s2.start(t); } };
        if (L === 1) { const m = (loop8 < 2 || (loop8 >= 4 && loop8 < 6)) ? SC.motifA : (loop8 < 4 ? SC.motifB : SC.motifB2); for (const [st, n, len] of m) if (st === ph) pl(n, t0 + jit(6), 1.25, 0); }
        if (L >= 2) for (const [st, idx, oct] of SC.arp[L]) if (st === s16) pl(chord[idx % 4], t0 + jit(5), 1.0, oct);
        // lead (L2: every other phrase; L3: always, second half an octave up on A2/B2)
        if (L >= 2 && (L === 3 || loop8 % 4 < 2)) { const m = loop8 < 2 ? SC.motifA : loop8 < 4 ? SC.motifB : loop8 < 6 ? SC.motifA2 : SC.motifB2; for (const [st, n, len] of m) if (st === ph) this.leadNote(M, this.NOTE(n), t0 + jit(4), len * SD * 0.92, L === 3 ? 0.9 : 0.7); }
        M.next += SD; M.step++;
      }
    },
  });
})();
