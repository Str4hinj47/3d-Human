/* Boss flow test — runs the real game/index.html inside jsdom (a real DOM implementation) with the same
   strict Canvas2D stand-in and WebAudio fake as tests/dom_flow.js, starts a run, then fast-forwards the
   fixed-step sim through the three boss windows (Slime King 3:00, Bone Lord 6:00, Doom Brute 9:00) with
   a circle-strafing "player" and the real spawner/events/director/renderer.
   Checks: every boss spawns in its window and runs its own pattern (slime: spit fan + minions;
   bone: bone volleys + skeletons; doom: windup → charge → recover, slam + meteor hazards), with zero
   page errors and zero unknown canvas members (catches e.g. ctx.roundRect on older Safari).
   Serves game/ itself with no-store headers, so it does not depend on the preview server.
   Usage: npm install && node tests/boss_flow.js      (needs the jsdom devDependency) */
"use strict";
const http = require("http"), fs = require("fs"), path = require("path");
let JSDOM, VirtualConsole;
try { ({ JSDOM, VirtualConsole } = require("jsdom")); } catch (e) { console.log("dom_flow: jsdom not installed — run `npm install` (devDependency). Skipping."); process.exit(0); }

const ROOT = path.join(__dirname, "..", "game");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".json": "application/json" };

// ---- in-process static server with no-store headers --------------------------------
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split("?")[0]).replace(/^\/+/, "") || "index.html");
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end("nf"); }
  res.writeHead(200, { "Content-Type": TYPES[path.extname(p)] || "application/octet-stream", "Cache-Control": "no-store" });
  fs.createReadStream(p).pipe(res);
});

// ---- Canvas2D stand-in: records draw calls, throws on unknown members like a browser wouldn't, but catches typos
const CTX_M = new Set(["arc", "arcTo", "beginPath", "bezierCurveTo", "clearRect", "clip", "closePath", "createConicGradient", "createImageData", "createLinearGradient", "createPattern", "createRadialGradient", "drawImage", "ellipse", "fill", "fillRect", "fillText", "getImageData", "getLineDash", "getTransform", "isPointInPath", "isPointInStroke", "lineTo", "measureText", "moveTo", "putImageData", "quadraticCurveTo", "rect", "reset", "resetTransform", "restore", "rotate", "save", "scale", "setLineDash", "setTransform", "stroke", "strokeRect", "strokeText", "transform", "translate"]);
const CTX_P = new Set("canvas direction fillStyle filter font globalAlpha globalCompositeOperation imageSmoothingEnabled lineCap lineDashOffset lineJoin lineWidth miterLimit shadowBlur shadowColor shadowOffsetX shadowOffsetY strokeStyle textAlign textBaseline".split(" "));
let drawCalls = 0; const unknown = new Set();
function makeCtx(canvas) {
  const store = {};
  return new Proxy(store, {
    get(t, k) {
      if (typeof k === "symbol") return undefined;
      if (k === "canvas") return canvas;
      if (/^create(Linear|Radial|Conic)Gradient$/.test(k)) return () => ({ addColorStop() {} });
      if (k === "createPattern") return () => ({});
      if (k === "createImageData") return () => ({ data: new Uint8ClampedArray(4), width: 1, height: 1 });
      if (k === "measureText") return () => ({ width: 10 });
      if (CTX_M.has(k)) return () => { drawCalls++; };
      if (CTX_P.has(k)) return t[k];
      unknown.add(String(k)); throw new TypeError(`ctx.${String(k)} is not a CanvasRenderingContext2D member`);
    },
    set(t, k, v) { if (typeof k !== "symbol" && !CTX_P.has(k)) { unknown.add(String(k)); throw new TypeError(`ctx.${String(k)} is not settable`); } t[k] = v; return true; },
  });
}

const errors = [], fails = [];
const ok = (c, m) => { if (!c) { fails.push(m); console.log("  FAIL:", m); } };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---- WebAudio stand-in (jsdom has none): a faithful fake that counts voices, records every sound name and
//      throws on unknown members like a browser would, so the whole mix bus + music sequencer runs for real.
const AUDIO = { voices: 0, maxVoices: 0, names: [], oscs: 0, buffers: 0, methods: new Set() };
class FakeParam { constructor(v) { this.value = v; } setValueAtTime(v) { this.value = v; } linearRampToValueAtTime(v) { this.value = v; } exponentialRampToValueAtTime(v) { if (!(v > 0)) throw new RangeError("exponentialRampToValueAtTime target must be > 0"); this.value = v; } setTargetAtTime(v) { this.value = v; } cancelScheduledValues() {} }
class FakeNode { constructor(kind) { this.kind = kind; this.gain = new FakeParam(1); this.frequency = new FakeParam(440); this.Q = new FakeParam(1); this.playbackRate = new FakeParam(1); this.detune = new FakeParam(0); this.delayTime = new FakeParam(0); this.threshold = new FakeParam(0); this.knee = new FakeParam(0); this.ratio = new FakeParam(1); this.attack = new FakeParam(0); this.release = new FakeParam(0); this.buffer = null; this.curve = null; this.oversample = ""; this.inputs = []; }
  connect(n) { if (!n) throw new TypeError("connect(undefined)"); this.inputs.push(n); } disconnect() {}
  start(t) { if (t != null && !(t >= 0)) throw new RangeError("start(" + t + ") — negative time"); if (this.kind === "src") { AUDIO.voices++; AUDIO.maxVoices = Math.max(AUDIO.maxVoices, AUDIO.voices); setTimeout(() => { AUDIO.voices--; if (this.onended) this.onended(); }, 5); } if (this.kind === "osc") AUDIO.oscs++; }
  stop() {} }
function makeAudio() {
  const t0 = Date.now();
  const AC = function () { this.__t = 0; this.sampleRate = 44100; this.state = "suspended"; this.destination = new FakeNode("dest"); };
  Object.defineProperty(AC.prototype, "currentTime", { get() { return this.__t + (Date.now() - t0) / 1000; } });
  AC.prototype.resume = function () { this.state = "running"; };
  AC.prototype.createGain = () => new FakeNode("gain"); AC.prototype.createBufferSource = () => new FakeNode("src"); AC.prototype.createOscillator = () => new FakeNode("osc");
  AC.prototype.createBiquadFilter = () => new FakeNode("filter"); AC.prototype.createConvolver = () => new FakeNode("convolver"); AC.prototype.createDelay = () => new FakeNode("delay"); AC.prototype.createWaveShaper = () => new FakeNode("shaper");
  AC.prototype.createDynamicsCompressor = () => new FakeNode("comp");
  AC.prototype.createBuffer = (ch, len, sr) => { AUDIO.buffers++; const data = new Float32Array(len); return { length: len, numberOfChannels: ch, sampleRate: sr, duration: len / sr, getChannelData: () => data }; };
  AC.prototype.decodeAudioData = (ab, okCb, errCb) => setTimeout(() => { if (ab.byteLength < 100) { AUDIO.decodeErrors++; if (errCb) errCb(new Error("empty")); return; } okCb({ duration: 0.3, getChannelData: () => new Float32Array(100) }); }, 1);
  return AC;
}


(async () => {
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const port = server.address().port;
  const vc = new VirtualConsole();
  vc.on("error", (...a) => errors.push("console.error: " + a.map(String).join(" ").split("\n").slice(0, 3).join(" | ")));
  vc.on("jsdomError", (e) => { const s = String((e && (e.stack || e.message)) || e); if (!/Not implemented/.test(s)) errors.push("jsdomError: " + s.split("\n").slice(0, 3).join(" | ")); });
  const dom = await JSDOM.fromURL(`http://127.0.0.1:${port}/index.html`, {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(window) {
      window.HTMLCanvasElement.prototype.getContext = function () { return (this.__ctx = this.__ctx || makeCtx(this)); };
      window.AudioContext = makeAudio();
      window.fetch = (url, opts) => new Promise((resolve, reject) => {
        const u = String(url); const req = require("http").request({ host: "127.0.0.1", port, path: u.startsWith("/") ? u : "/" + u, method: (opts && opts.method) || "GET" }, (res) => {
          const chunks = []; res.on("data", (c) => chunks.push(c)); res.on("end", () => { const buf = Buffer.concat(chunks); resolve({ ok: res.statusCode >= 200 && res.statusCode < 300, status: res.statusCode, headers: { get: (k) => res.headers[k.toLowerCase()] }, arrayBuffer: () => Promise.resolve(buf), json: () => Promise.resolve(JSON.parse(buf.toString("utf8") || "{}")) }); });
        }); req.on("error", reject); req.end();
      });
      window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
      window.addEventListener("error", (e) => errors.push("window.onerror: " + ((e.error && e.error.stack) || e.message)));
      window.addEventListener("unhandledrejection", (e) => errors.push("unhandledrejection: " + ((e.reason && e.reason.stack) || String(e.reason))));
    },
  });
  const w = dom.window, d = w.document, OMR = () => w.OMR, G = () => w.OMR.Game, R = () => w.OMR.Render;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const click = (n) => { if (!n) return false; n.dispatchEvent(new w.MouseEvent("click", { bubbles: true, cancelable: true })); return true; };
  for (let i = 0; i < 60 && !d.getElementById("loading").classList.contains("hidden"); i++) await sleep(100);
  ok(!w.OMR || !!G(), "OMR.Game booted");

  // ---- boot a run with every hero unlocked and the most demanding one, then fast-forward through the three boss windows ----
  w.OMR.Save.data.unlocked = w.OMR.CHAR_ORDER.slice(); w.OMR.Save.data.char = "dawnbringer"; w.OMR.Save.data.upgrades = {}; w.OMR.Save.save();
  w.OMR.Game.startRun("normal", "dawnbringer");
  await sleep(50);
  ok(G().state === "playing", "run started");
  G().hurtPlayer = () => {}; // the probe is about code paths, not survival
  const summary = [], patterns = { slime: {}, bone: {}, doom: {} };
  const summary_ok = (name, seen) => name === "slime" ? !!(seen.projKinds.slime && seen.minions > 0) : name === "bone" ? !!(seen.projKinds.bone && seen.minions > 0) : !!(seen.states.windup && seen.states.charge && seen.states.recover && seen.haz.meteor && seen.haz.slam);
  const collect = (name, seen) => { const P = patterns[name]; if (name === "slime") { P.fan = !!seen.projKinds.slime; P.minions = seen.minions > 0; } else if (name === "bone") { P.volley = !!seen.projKinds.bone; P.minions = seen.minions > 0; } else { P.charge = !!(seen.states.windup && seen.states.charge && seen.states.recover); P.meteor = !!seen.haz.meteor; P.slam = !!seen.haz.slam; } };
  for (const [name, t0, t1] of [["slime", 178, 200], ["bone", 358, 382], ["doom", 538, 565]]) {
    G().startRun("normal", "dawnbringer"); G().hurtPlayer = () => {}; G().time = t0; G().eventIdx = 0; G().waveIdx = 0;
    const seen = { states: {}, haz: {}, projKinds: {}, minions: 0, frames: 0, bossTypes: [] };
    if (process.env.BOSS_DEBUG) console.log(`   [debug ${name}] t=${G().time} state=${G().state} eventIdx=${G().eventIdx} events=${JSON.stringify(w.OMR.EVENTS.slice(0, 4))} endless=${G().endless} runLen=${w.OMR.CONFIG.RUN_LENGTH}`);
    let enragedSeen = false;
    for (let f = 0; f < 60 * (t1 - t0); f++) {
      if (G().state === "levelup") { try { if (G().currentOptions && G().currentOptions.length) G().pickOption(G().currentOptions[0]); else G().skipOption(); } catch (err) { errors.push(`pickOption threw: ${(err && err.stack || err).toString().split("\n").slice(0, 3).join(" | ")}`); break; } if (G().state !== "playing") { seen.stuck = (seen.stuck || 0) + 1; if (seen.stuck > 5) break; } f--; continue; }
      if (G().state !== "playing") break;
      // kiting "player": circle-strafe around the boss (or the arena centre) so ranged patterns trigger
      const boss = G().enemies.find((e) => e.def.boss);
      const a = f / 60 * 0.7, cx = boss ? boss.x : 0, cy = boss ? boss.y : 0, rad = boss ? 190 : 120;
      G().player.x = cx + Math.cos(a) * rad; G().player.y = cy + Math.sin(a) * rad;
      // the boss must survive the window: keep it topped up
      if (boss && boss.hp < boss.maxHp * 0.55) { boss.hp = boss.maxHp * 0.55; }
      if (boss && boss.ai && boss.ai.enraged) enragedSeen = true;
      try { G().step(1 / 60); } catch (err) { errors.push(`step threw at ${name} t=${G().time.toFixed(1)}: ${(err && err.stack || err).toString().split("\n").slice(0, 3).join(" | ")}`); break; }
      if (f % 7 === 0) { try { R().draw(); } catch (err) { errors.push(`draw threw at ${name} t=${G().time.toFixed(1)}: ${(err && err.stack || err).toString().split("\n").slice(0, 3).join(" | ")}`); break; } }
      seen.frames++;
      if (process.env.BOSS_DEBUG && f < 3) console.log(`   [debug ${name} f=${f}] t=${G().time.toFixed(2)} eventIdx=${G().eventIdx} enemies=${G().enemies.length} bosses=${G().enemies.filter(e=>e.def.boss).map(e=>e.type+":"+Math.round(e.hp)).join(",")} time_scale_note=hitStop=${G().hitStop}`);
      for (const e of G().enemies) if (e.def.boss) { if (!seen.bossTypes.includes(e.type)) seen.bossTypes.push(e.type); if (e.ai) seen.states[e.ai.state] = (seen.states[e.ai.state] || 0) + 1; }
      for (const h of G().hazards) seen.haz[h.kind] = (seen.haz[h.kind] || 0) + 1;
      for (const p of G().eprojs) if (p.boss) seen.projKinds[p.kind || "orb"] = (seen.projKinds[p.kind || "orb"] || 0) + 1;
      seen.minions = Math.max(seen.minions, G().enemies.filter((e) => !e.def.boss).length);
    }
    const bossType = { slime: "boss_slime", bone: "boss_bone", doom: "boss_doom" }[name];
    ok(seen.bossTypes.includes(bossType), `${name}: ${bossType} spawned in its window (saw ${seen.bossTypes.join(",") || "none"})`);
    // (fast-forwarding replays earlier events, so earlier bosses can also be alive here — that is the probe, not the game)
    ok(summary_ok(name, seen), `${name}: ran its own pattern`);
    collect(name, seen);
    summary.push(`${name} [state=${G().state} t=${G().time.toFixed(0)} frames=${seen.frames}]: states ${JSON.stringify(seen.states)} hazards ${JSON.stringify(seen.haz)} bossProj ${JSON.stringify(seen.projKinds)} maxMinions ${seen.minions} enraged ${enragedSeen} stuck ${seen.stuck || 0} state=${G().state} pending=${G().pendingLevels}`);
  }
  for (const s of summary) console.log("  " + s);
  ok(patterns.slime.fan && patterns.slime.minions, "slime boss ran its legacy pattern (fan + minions)");
  ok(patterns.bone.volley && patterns.bone.minions, "bone lord fired bone volleys and raised skeletons");
  ok(patterns.doom.charge && patterns.doom.meteor && patterns.doom.slam, "doom brute charged, slammed and called meteors");
  ok(errors.length === 0, "no page errors across the three boss windows");
  console.log(`  draw calls: ${drawCalls}, unknown ctx members: ${[...unknown].join(",") || "none"}`);
  if (unknown.size) fails.push("unknown ctx members used: " + [...unknown].join(","));
  console.log(fails.length ? "BOSS FLOW: FAILED\n  " + fails.join("\n  ") : "BOSS FLOW: all checks passed, no page errors");
  dom.window.close(); server.close(); process.exit(fails.length || errors.length ? 1 : 0);
})();
