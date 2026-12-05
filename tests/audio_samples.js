"use strict";
// Sample-based SFX layer: manifest ↔ folder consistency, decode of every file, play() routing (samples vs synth fallback),
// variant hints, layering, throttle and polyphony cap — with a fake AudioContext/fetch. Run: node tests/audio_samples.js
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..", "game"), AUDIO_DIR = path.join(ROOT, "audio");
global.window = global; global.localStorage = { getItem: () => null, setItem() {}, removeItem() {} }; global.performance = { now: () => Date.now() };
global.document = { createElement: () => ({ canPlayType: () => "probably" }), addEventListener() {}, getElementById: () => null, querySelectorAll: () => [] };
global.location = { search: "", hostname: "localhost", referrer: "" };
global.OMR = { UI: new Proxy({}, { get: () => () => {} }), SDK: new Proxy({}, { get: () => () => {} }), Input: {} };
(0, eval)(fs.readFileSync(path.join(ROOT, "js", "audio.js"), "utf8"));
const A = OMR.Audio;
let fails = 0; const ok = (c, m) => { if (!c) { fails++; console.log("  FAIL:", m); } };

// ---- fake WebAudio ----
const started = [];
class FakeParam { constructor(v) { this.value = v; } setValueAtTime() {} linearRampToValueAtTime() {} exponentialRampToValueAtTime() {} setTargetAtTime() {} }
class FakeNode { constructor() { this.gain = new FakeParam(1); this.frequency = new FakeParam(440); this.Q = new FakeParam(1); this.playbackRate = new FakeParam(1); this.detune = new FakeParam(0); this.buffer = null; } connect() {} start() { started.push(this); setTimeout(() => this.onended && this.onended(), 5); } stop() {} }
class FakeAC {
  constructor() { this.currentTime = 0; this.sampleRate = 8000; this.state = "running"; this.destination = new FakeNode(); }
  createGain() { return new FakeNode(); } createBufferSource() { const n = new FakeNode(); n.isSample = true; return n; } createOscillator() { return new FakeNode(); }
  createBiquadFilter() { return new FakeNode(); } createBuffer(ch, len) { return { getChannelData: () => new Float32Array(len) }; }
  resume() {} decodeAudioData(ab, okCb) { okCb({ duration: ab.byteLength / 16000 }); }
}
global.AudioContext = FakeAC;
let fetched = [];
global.fetch = (url) => { const f = path.join(ROOT, url); if (!fs.existsSync(f)) return Promise.resolve({ ok: false, status: 404 }); fetched.push(url); return Promise.resolve({ ok: true, arrayBuffer: () => Promise.resolve(fs.readFileSync(f)) }); };

(async () => {
  // 1) manifest ↔ folder
  const stems = new Set(Object.values(A.SAMPLES).flatMap((d) => d.files.concat(d.with || [], ...Object.values(d.variants || {}))));
  const onDisk = new Set(fs.readdirSync(AUDIO_DIR).filter((f) => f.endsWith(".ogg")).map((f) => f.replace(/\.ogg$/, "")));
  for (const s of stems) ok(onDisk.has(s), `sample "${s}" listed in SAMPLES but missing from game/audio`);
  for (const f of onDisk) ok(stems.has(f), `file ${f}.ogg in game/audio is not used by any sound`);
  for (const [name, d] of Object.entries(A.SAMPLES)) ok(d.synth || (d.files.length > 0 && d.gain > 0 && d.gain <= 1), `sound "${name}" has files and sane gain (or is synth-only)`);
  const mp3s = new Set(fs.readdirSync(AUDIO_DIR).filter((f) => f.endsWith(".mp3")).map((f) => f.replace(/\.mp3$/, "")));
  ok(mp3s.size === onDisk.size && [...onDisk].every((f) => mp3s.has(f)), "every Ogg has an MP3 twin (Safari/iOS fallback; a browser fetches only one set)");
  const totalKB = [...onDisk].reduce((n, f) => n + fs.statSync(path.join(AUDIO_DIR, f + ".ogg")).size + fs.statSync(path.join(AUDIO_DIR, f + ".mp3")).size, 0) / 1024;
  const oggKB = [...onDisk].reduce((n, f) => n + fs.statSync(path.join(AUDIO_DIR, f + ".ogg")).size, 0) / 1024;
  ok(Math.max(oggKB, totalKB - oggKB) < 1500, `sample set a browser actually downloads is small (ogg ${oggKB | 0} KB / mp3 ${(totalKB - oggKB) | 0} KB)`);
  // every ogg is really an ogg
  for (const f of onDisk) ok(fs.readFileSync(path.join(AUDIO_DIR, f + ".ogg")).subarray(0, 4).toString() === "OggS", `${f}.ogg is Ogg Vorbis`);
  for (const f of mp3s) { const h = fs.readFileSync(path.join(AUDIO_DIR, f + ".mp3")); ok(h.subarray(0, 3).toString("latin1") === "ID3" || (h[0] === 0xff && (h[1] & 0xe0) === 0xe0), `${f}.mp3 is MPEG audio`); }

  // 2) boot + load: before decode → synth; after → samples
  const synthCalls = []; A.synth = (n) => synthCalls.push(n); A.startMusic = () => {};
  A.init(); ok(A.ctx, "fake AudioContext created");
  A.play("hit"); ok(synthCalls.includes("hit") && started.length === 0, "before samples are decoded the synth plays (no sample yet)");
  A.loadSamples(); await new Promise((r) => setTimeout(r, 400));
  ok(Object.keys(A.buf).length === stems.size, `all ${stems.size} sample files decoded (${Object.keys(A.buf).length})`);
  ok(new Set(fetched).size === stems.size, "every sample fetched exactly once (3 concurrent loaders, no duplicates)");

  // 3) routing: sample-only sounds do NOT also trigger the synth; layered ones do
  started.length = 0; synthCalls.length = 0;
  for (const name of ["click", "gem", "levelup", "zap", "knife", "evolve", "hurt", "thunder"]) A.play(name);
  await new Promise((r) => setTimeout(r, 20));
  const sampleStarts = started.filter((n) => n.isSample).length;
  ok(sampleStarts >= 8, `each play() started a sample voice (${sampleStarts})`);
  for (const n of ["evolve", "hurt", "thunder"]) ok(synthCalls.includes(n), `${n} is layered with the synth`);
  for (const n of ["click", "gem", "levelup", "zap", "knife"]) ok(!synthCalls.includes(n), `${n} uses the sample only`);
  ok(started.every((n) => n.buffer && n.buffer.duration > 0), "every sample voice has a decoded buffer");
  const jitter = new Set(started.filter((n) => n.isSample).map((n) => n.playbackRate.value.toFixed(2)));
  ok(jitter.size > 1, `pitch jitter applied (${jitter.size} distinct rates)`);

  // 4) throttle: rapid hits → one sample per window, and no synth leak
  await new Promise((r) => setTimeout(r, 20)); started.length = 0; synthCalls.length = 0; A._last = {};
  for (let i = 0; i < 10; i++) A.play("hit");
  await new Promise((r) => setTimeout(r, 20));
  ok(started.filter((n) => n.isSample).length === 1 && synthCalls.length === 0, "hit is throttled to one voice per 45 ms (and does not fall through to the synth)");
  started.length = 0; A.play("thunder"); await new Promise((r) => setTimeout(r, 10));
  ok(started.filter((n) => n.isSample).length === 2 && started.some((n) => ["thunder_1", "thunder_2", "thunder_3"].some((f) => n.buffer === A.buf[f])) && started.some((n) => n.buffer === A.buf.zap_1 || n.buffer === A.buf.zap_2), "thunder = big zap + electric crack companion");

  // 5) variant hints
  A._last = {}; started.length = 0; A.play("hit", { soft: true }); await new Promise((r) => setTimeout(r, 10));
  const inPool = (f) => A.SAMPLES.hit.variants[f].map((n) => A.buf[n]).includes(started[0].buffer);
  ok(started.length === 1 && inPool("soft"), "soft hint picks a soft (slime) impact");
  A._last = {}; started.length = 0; A.play("hit", { metal: true }); await new Promise((r) => setTimeout(r, 10));
  ok(started.length === 1 && inPool("metal"), "metal hint picks a metal impact");
  A._last = {}; started.length = 0; A.play("kill", { metal: true }); await new Promise((r) => setTimeout(r, 10));
  ok(started.length === 1 && A.SAMPLES.kill.variants.metal.map((n) => A.buf[n]).includes(started[0].buffer), "skeleton kills crunch bones");

  // 6) voice cap with priority: prio-1 ambience/pickups are dropped first, prio-2 at a higher cap, prio-3 stingers always play
  await new Promise((r) => setTimeout(r, 30)); A._last = {};
  const voicesWith = async (count, names) => { await new Promise((r) => setTimeout(r, 30)); started.length = 0; A._voices = count; names.forEach((n) => A.play(n)); const v = started.filter((n) => n.isSample).length; await new Promise((r) => setTimeout(r, 2)); return v; };
  ok((await voicesWith(14, ["fire", "cards", "knife", "gem", "coin"])) === 0, "prio-1 sounds are dropped first once 14 voices are up");
  ok((await voicesWith(13, ["hit", "click"])) === 2, "prio-2 sounds still play up to 20 voices");
  ok((await voicesWith(40, ["levelup", "hurt"])) === 2, "prio-3 stingers always play regardless of the cap");
  A._voices = 0; started.length = 0;
  for (const n of ["click", "pick", "equip", "levelup", "chest", "heart", "magnet", "dawn", "coin", "revive", "evolve", "dice", "cards", "boss"]) A.play(n);
  await new Promise((r) => setTimeout(r, 5));
  ok(A._voices >= 0, "voice counter stays sane");

  // 7) unknown sound → synth only, no crash
  synthCalls.length = 0; started.length = 0; A.play("heartbeat"); ok(synthCalls.includes("heartbeat") && !started.length, "synth-only sounds (heartbeat) never touch the sampler");
  A._last = {}; A.play("whoosh"); await new Promise((r) => setTimeout(r, 10)); ok(started.length === 1 && !synthCalls.includes("whoosh"), "sword whoosh now comes from a recorded swing, not the synth");
  A._last = {}; started.length = 0; A.play("shoot"); await new Promise((r) => setTimeout(r, 10)); ok(started.length === 1 && started[0].buffer === A.buf.bow_1, "bow shot uses the recorded bow");
  A._last = {}; started.length = 0; A.play("equip"); await new Promise((r) => setTimeout(r, 10)); ok(started.length === 2, "wielding a hero = unsheathe + armor rustle");

  // 8) a missing file keeps the synth for that sound (simulate: drop a buffer)
  for (const f of ["thunder_1", "thunder_2", "thunder_3", "zap_1", "zap_2"]) delete A.buf[f]; A._last = {}; started.length = 0; synthCalls.length = 0; A.play("thunder");
  ok(started.length === 0 && synthCalls.includes("thunder"), "undecoded files fall back to the synth");

  console.log(fails ? `AUDIO SAMPLES: ${fails} failures` : `AUDIO SAMPLES: ${stems.size} files / ${totalKB | 0} KB, all decode; routing, variants, layering, throttle and polyphony OK`);
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.error("audio_samples crashed:", e); process.exit(1); });
