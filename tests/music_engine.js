// Music engine invariants: the sequencer schedules every 16th, keeps the lookahead window, switches levels only at bar
// lines (with a crash on the way up), never schedules a note from a missing instrument buffer, routes through the hall
// reverb + delay when available and silently degrades when the browser lacks those nodes. Run: node tests/music_engine.js
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..", "game");
global.window = global; global.OMR = {};
let fails = 0; const ok = (c, m) => { if (!c) { fails++; console.log("  FAIL:", m); } };

// ---- fake WebAudio with the optional nodes switchable ----
function makeAC(opts) {
  const started = [], created = []; const clock = { now: 0 };
  class FakeParam { constructor(v) { this.value = v; this.events = []; } setValueAtTime(v, t) { this.value = v; this.events.push(["set", v, t]); } linearRampToValueAtTime(v, t) { this.value = v; this.events.push(["lin", v, t]); } exponentialRampToValueAtTime(v, t) { this.value = v; this.events.push(["exp", v, t]); } setTargetAtTime(v, t) { this.value = v; this.events.push(["tgt", v, t]); } cancelScheduledValues() { this.events.push(["cancel"]); } }
  class FakeNode { constructor(kind) { this.kind = kind; this.gain = new FakeParam(1); this.frequency = new FakeParam(440); this.Q = new FakeParam(1); this.playbackRate = new FakeParam(1); this.detune = new FakeParam(0); this.delayTime = new FakeParam(0); this.buffer = null; this.curve = null; this.oversample = ""; this.inputs = []; created.push(this); }
    connect(n) { if (!n) throw new TypeError("connect(undefined)"); (this.outputs = this.outputs || []).push(n); if (n && typeof n === "object" && !("value" in n)) (n.inputs = n.inputs || []).push(this); } disconnect() {} start(t) { this.startedAt = t; this.startedClock = clock.now; started.push(this); } stop() {} }
  class FakeAC { constructor() { this._t = 0; this.sampleRate = 44100; this.state = "running"; this.destination = new FakeNode("dest"); }
    get currentTime() { return this._t; } set currentTime(v) { this._t = v; clock.now = v; }
    createGain() { return new FakeNode("gain"); } createBufferSource() { return new FakeNode("src"); } createOscillator() { return new FakeNode("osc"); } createBiquadFilter() { return new FakeNode("filter"); }
    createBuffer(ch, len, sr) { const data = new Float32Array(len); return { length: len, numberOfChannels: ch, sampleRate: sr, duration: len / sr, getChannelData: () => data }; }
    resume() {}
    createConvolver() { if (!opts.convolver) throw new Error("no createConvolver"); return new FakeNode("convolver"); }
    createDelay() { if (!opts.delay) throw new Error("no createDelay"); return new FakeNode("delay"); }
    createWaveShaper() { if (!opts.shaper) throw new Error("no createWaveShaper"); return new FakeNode("shaper"); }
    createDynamicsCompressor() { if (!opts.comp) throw new Error("no createDynamicsCompressor"); const n = new FakeNode("comp"); n.threshold = new FakeParam(0); n.knee = new FakeParam(0); n.ratio = new FakeParam(1); n.attack = new FakeParam(0); n.release = new FakeParam(0); return n; }
    createStereoPanner() { if (!opts.panner) throw new Error("no createStereoPanner"); return new FakeNode("panner"); }
  }
  return { AC: FakeAC, started, created, clock };
}

function load(AC) {
  global.OMR = {}; global.AudioContext = AC; global.fetch = () => Promise.resolve({ ok: false, status: 404 });
  const intervals = []; global.setInterval = (fn, ms) => { intervals.push({ fn, ms }); return intervals.length; }; global.clearInterval = () => {};
  (0, eval)(fs.readFileSync(path.join(ROOT, "js", "audio.js"), "utf8"));
  return { A: OMR.Audio, intervals };
}

(async () => {
  // 1) full-featured browser: every optional node exists → the graph is built and the scheduler runs
  {
    const { AC, started, created } = makeAC({ convolver: true, delay: true, shaper: true, comp: true, panner: true });
    const { A, intervals } = load(AC);
    A.init(); A.unlocked = true; A.musicOn = true; A.sfxOn = true; A.MUSIC_LEVEL = 1; A.startMusic();
    ok(A._music && intervals.length === 1 && intervals[0].ms === 25, "startMusic creates the scheduler state and one 25 ms interval");
    const M = A._music, SC = A.SCORE;
    ok(!!M.verb && !!M.delay && !!A.softClip && !!A.sfxComp && !!A.musicComp && !!A.sfxVerbGain, "hall reverb, delay, master soft-clip and bus compressors are created when available");
    ok(A.softClip.curve && A.softClip.curve.length === 2048 && A.softClip.curve[1024] < 0.01 && Math.abs(A.softClip.curve[2047] - 1) < 0.01, "soft-clip curve is odd-symmetric, ~0 at centre and bounded at ±1");
    // instrument buffers: normalised, non-silent, every note the score needs is rendered
    const I = A._instr; let allOk = true, missing = [];
    for (const n of new Set(SC.roots)) if (!I["bass_" + n]) missing.push("bass_" + n);
    const used = new Set(SC.prog.flat().concat([SC.motifA, SC.motifB, SC.motifA2, SC.motifB2].flatMap((m) => m.map((e) => e[1]))));
    for (const n of used) if (!I["pluck_" + n]) missing.push("pluck_" + n);
    ok(missing.length === 0, `every bass/pluck note in the score has a rendered buffer (missing: ${missing.join(",") || "none"})`);
    for (const k of ["kick", "snare", "hatC", "hatO", "crash", "rim", "tomL", "tomH"]) { const d = I[k].getChannelData(0); let pk = 0; for (const v of d) pk = Math.max(pk, Math.abs(v)); if (!(pk > 0.2 && pk <= 1)) allOk = false; }
    ok(allOk, "drum buffers are audible and bounded below 1.0");
    // the bass buffers are per-root but the sequencer pitches them by playbackRate — check the keys match the roots
    ok(SC.roots.every((r) => I["bass_" + r].duration > 0.3), "bass buffers are long enough to be pitched and gated");
    // run the scheduler across 8 bars at every level: advance the clock in 10 ms ticks like a browser would
    const tick = 0.01; const runBars = (bars) => { const end = M.step + bars * 16; let guard = 0; while (M.step < end && guard++ < 1e6) { A.ctx.currentTime += tick; A.schedule(); } };
    for (let L = 1; L <= 3; L++) { A.setIntensity(L); runBars(8); ok(M.level === L || L === 1, `level ${L} applied at a bar line (now ${M.level})`); }
    const srcs = started.filter((s) => s.kind === "src");
    ok(srcs.length > 300, `the sequencer scheduled many one-shot voices (${srcs.length})`);
    const oscs = created.filter((n) => n.kind === "osc");
    ok(oscs.length >= 8, `pads/lead created live oscillators (${oscs.length})`);
    ok(M.leadOsc && M.leadOsc.length === 2, "lead voice is a triangle + saw pair");
    ok(M.lfoGain && M.lfoGain.outputs.length === 2, "vibrato LFO modulates both lead oscillators' detune");
    const dens = (L) => Object.values(SC.drums[L]).reduce((a, m) => a + Object.keys(m).length, 0);
    ok(dens(1) < dens(2) && dens(2) < dens(3), `drum density grows with intensity (${dens(1)} < ${dens(2)} < ${dens(3)})`);
    ok(SC.bass[1].length < SC.bass[2].length && SC.bass[2].length <= SC.bass[3].length, "bass line gets busier with intensity");
    ok(SC.arp[2].length > 0 && SC.arp[3].length === 8, "arpeggio enters at level 2 and runs in 16ths at level 3");
    ok(Math.abs(M.stepDur - 60 / SC.bpm / 4) < 1e-9, `16th-note duration matches ${SC.bpm} BPM`);
    const past = srcs.filter((s) => s.startedAt < s.startedClock - 1e-6);
    ok(past.length === 0, `no voice was scheduled behind the clock (${past.length})`);
    ok(srcs.every((s) => s.startedAt <= s.startedClock + 0.14 + 0.01), `every voice is scheduled within the 140 ms lookahead (+10 ms max humanisation jitter)`);
    ok(SC.prog.length === 8 && SC.roots.length === 8, "8-bar progression");
    const hm = ["D", "E", "F", "G", "A", "Bb", "C", "C#"]; // D harmonic minor
    const inScale = SC.prog.flat().concat([SC.motifA, SC.motifB, SC.motifA2, SC.motifB2].flatMap((m) => m.map((e) => e[1]))).every((n) => hm.includes(n.replace(/\d$/, "")));
    ok(inScale, "every note in the score belongs to D minor / harmonic minor");
    ok(M.bus && M.bus.inputs.length >= 1 && M.bus.outputs[0] === A.musicBus, "music voices route through the level trim → musicBus");
    // 2) level change applies at the next bar line with a crash; down-shift is quiet
    const toBar = () => { let guard = 0; while (M.step % 16 !== 0 && guard++ < 1000) { A.ctx.currentTime += tick; A.schedule(); } };
    // (the scheduler runs ahead of the bar line, so the request is made before stepping to it)
    A.setIntensity(1); while (M.level !== 1) { A.ctx.currentTime += tick; A.schedule(); }   // first drop 3 → 1 (quiet, no crash)
    started.length = 0; A.setIntensity(2); while (M.level !== 2) { A.ctx.currentTime += tick; A.schedule(); }
    ok(started.some((s) => s.buffer === I.crash), "raising the intensity fires a crash cymbal at the bar line");
    started.length = 0; A.setIntensity(1); while (M.level !== 1) { A.ctx.currentTime += tick; A.schedule(); }
    ok(!started.some((s) => s.buffer === I.crash), "dropping the intensity does not crash");
    ok(M.bus.gain.events.length >= 2, "the per-level bus trim is re-applied at the bar line");
    A.stopMusic(); ok(A._music === null, "stopMusic clears the scheduler");
  }
  // 5) degraded browsers: no convolver / delay / shaper / compressor → music still runs, nothing throws
  for (const opts of [{}, { convolver: true }, { delay: true, shaper: true }]) {
    const { AC, started } = makeAC(opts); let A = load(AC).A;
    let threw = false, why = ""; try { A._initErr = null; try { A.init(); } catch (e) { why = "init threw: " + e.message; } if (!A.ctx) { // surface the swallowed exception
        const src = fs.readFileSync(path.join(ROOT, "js", "audio.js"), "utf8").replace("} catch (e) { this.ctx = null; }", "} catch (e) { this.ctx = null; this._initErr = e; }"); global.OMR = {}; global.AudioContext = AC; (0, eval)(src); const B = OMR.Audio; B.init(); why = B._initErr ? "init swallowed: " + B._initErr.stack.split("\n").slice(0, 3).join(" @ ") : "init() left ctx null (no exception)"; A = B; }
        if (!A.ctx) throw new Error(why); A.musicOn = true; A.MUSIC_LEVEL = 1; A.startMusic(); if (!A._music) throw new Error("startMusic() created no scheduler"); for (let k = 0; k < 400; k++) { A.ctx.currentTime += 0.01; if (k === 200) A.setIntensity(3); A.schedule(); } A.play("bossIntro"); A.play("hit"); A.stopMusic(); } catch (e) { threw = true; why = e.stack.split("\n").slice(0, 2).join(" @ "); }
    if (threw) console.log("    why:", why);
    ok(!threw, `runs without optional nodes (${JSON.stringify(opts)})`);
    ok(started.filter((s) => s.kind === "src").length > 20, `voices still scheduled without optional nodes (${JSON.stringify(opts)})`);
  }
  // 6) NOTE(): names → Hz
  {
    const { AC } = makeAC({ convolver: true, delay: true, shaper: true, comp: true }); const { A } = load(AC); A.init();
    const hz = (n) => A.NOTE(n);
    ok(Math.abs(hz("A4") - 440) < 0.01 && Math.abs(hz("D4") - 293.66) < 0.01 && Math.abs(hz("Bb3") - 233.08) < 0.01 && Math.abs(hz("C#5") - 554.37) < 0.01, "NOTE() converts names to Hz (A4=440, D4, Bb3, C#5)");
    ok(Math.abs(hz("D5") / hz("D4") - 2) < 1e-9 && Math.abs(hz("D3") / hz("D4") - 0.5) < 1e-9, "octaves double/halve");
  }
  // 7) ducking / menu dip: setDucked and duckMusic ramp the music bus
  {
    const { AC } = makeAC({ convolver: true, delay: true, shaper: true, comp: true }); const { A } = load(AC); A.init(); A.musicOn = true; A.sfxOn = true; A.MUSIC_LEVEL = 0.35; A.startMusic();
    const g = A.musicBus.gain; A.setDucked(true); ok(Math.abs(g.value - 0.35 * 0.32) < 1e-9 && A.musicLP.frequency.value === 700, "setDucked(true) drops the music to 32 % and low-passes it to 700 Hz");
    A.setDucked(false); ok(Math.abs(g.value - 0.35) < 1e-9 && A.musicLP.frequency.value === 18000, "setDucked(false) restores the level and the filter");
    ok(A.musicBus.outputs.length === 1 && A.musicBus.outputs[0] === A.musicLP && A.musicLP.outputs.length === 1 && A.musicLP.outputs[0] === A.musicComp && A.musicComp.outputs.length === 1 && A.musicComp.outputs[0] === A.master, "music chain is bus → low-pass → compressor → master (nothing bypasses the filter)");    A.ctx.currentTime = 5; g.events.length = 0; A.duckMusic(0.5);
    ok(g.events.some((e) => e[0] === "lin" && Math.abs(e[1] - 0.175) < 1e-9) && g.events.some((e) => e[0] === "lin" && Math.abs(e[1] - 0.35) < 1e-9), "duckMusic(0.5) ramps the music bus to 50 % and back to the base level");
    A.ctx.currentTime = 6; A.endMusic(0.9); ok(g.value === 0 && A._music && A._music.timer === null, "endMusic fades the bus to 0 and halts the scheduler interval");
    A.resumeMusic(); ok(A._ended === false && A._music.timer != null, "resumeMusic restarts the scheduler");
    A.stopMusic(); ok(A._music === null, "stopMusic clears the scheduler");
    ok(A.MUSIC_LEVEL > 0 && A.MUSIC_LEVEL < 1, "MUSIC_LEVEL is a calibrated fraction");
  }
  console.log(fails ? `MUSIC ENGINE: ${fails} failures` : "MUSIC ENGINE: scheduler, levels, routing, fallbacks and NOTE() OK");
  process.exit(fails ? 1 : 0);
})();
