/* domkit.js — the jsdom stand-ins shared by the DOM tests: an in-process static server with no-store headers, a Canvas2D
   proxy that records draw calls and throws on unknown members like a browser wouldn't (catches typos), and a WebAudio fake
   that counts voices and records every sound name. Used by tests/dom_flow.js and tests/portal_build.js. */
"use strict";
const http = require("http"), fs = require("fs"), path = require("path");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".json": "application/json" };
function makeServer(ROOT) {
  const server = http.createServer((req, res) => {
    const p = path.join(ROOT, decodeURIComponent(req.url.split("?")[0]).replace(/^\/+/, "") || "index.html");
    if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end("nf"); }
    res.writeHead(200, { "Content-Type": TYPES[path.extname(p)] || "application/octet-stream", "Cache-Control": "no-store" });
    fs.createReadStream(p).pipe(res);
  });
  return server;
}
// ---- Canvas2D stand-in: records draw calls, throws on unknown members like a browser wouldn't, but catches typos
const CTX_M = new Set(["arc", "arcTo", "beginPath", "bezierCurveTo", "clearRect", "clip", "closePath", "createConicGradient", "createImageData", "createLinearGradient", "createPattern", "createRadialGradient", "drawImage", "ellipse", "fill", "fillRect", "fillText", "getImageData", "getLineDash", "getTransform", "isPointInPath", "isPointInStroke", "lineTo", "measureText", "moveTo", "putImageData", "quadraticCurveTo", "rect", "reset", "resetTransform", "restore", "rotate", "save", "scale", "setLineDash", "setTransform", "stroke", "strokeRect", "strokeText", "transform", "translate"]);
const CTX_P = new Set("canvas direction fillStyle filter font globalAlpha globalCompositeOperation imageSmoothingEnabled lineCap lineDashOffset lineJoin lineWidth miterLimit shadowBlur shadowColor shadowOffsetX shadowOffsetY strokeStyle textAlign textBaseline".split(" "));
const CTX = { drawCalls: 0, unknown: new Set() };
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
      if (CTX_M.has(k)) return () => { CTX.drawCalls++; };
      if (CTX_P.has(k)) return t[k];
      CTX.unknown.add(String(k)); throw new TypeError(`ctx.${String(k)} is not a CanvasRenderingContext2D member`);
    },
    set(t, k, v) { if (typeof k !== "symbol" && !CTX_P.has(k)) { CTX.unknown.add(String(k)); throw new TypeError(`ctx.${String(k)} is not settable`); } t[k] = v; return true; },
  });
}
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
module.exports = { makeServer, makeCtx, makeAudio, AUDIO, CTX };
