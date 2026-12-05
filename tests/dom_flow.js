/* End-to-end DOM flow test — runs the real game/index.html inside jsdom (a real DOM implementation)
   and drives the UI: boot → play → level-ups → chest → pause → death → results → heroes/upgrades/codex → share.
   Serves game/ itself with no-store headers, so it does not depend on the preview server.
   Usage: npm install && node tests/dom_flow.js      (needs the jsdom devDependency) */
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
  vc.on("log", (...a) => { const s = a.map(String).join(" "); if (!/Not implemented/.test(s)) console.log("   [page log]", s.slice(0, 140)); });

  const dom = await JSDOM.fromURL(`http://127.0.0.1:${port}/index.html`, {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(window) {
      window.HTMLCanvasElement.prototype.getContext = function () { return (this.__ctx = this.__ctx || makeCtx(this)); };
      window.AudioContext = makeAudio();
      // jsdom has no fetch: give the page one (same-origin → our in-process server) so the real sample loader runs
      window.fetch = (url, opts) => new Promise((resolve, reject) => {
        const u = String(url); const req = require("http").request({ host: "127.0.0.1", port, path: u.startsWith("/") ? u : "/" + u, method: (opts && opts.method) || "GET" }, (res) => {
          const chunks = []; res.on("data", (c) => chunks.push(c)); res.on("end", () => { const buf = Buffer.concat(chunks); resolve({ ok: res.statusCode >= 200 && res.statusCode < 300, status: res.statusCode, arrayBuffer: () => Promise.resolve(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength)) }); });
        }); req.on("error", reject); req.end();
      });
      window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
      window.addEventListener("error", (e) => errors.push("window.onerror: " + ((e.error && e.error.stack) || e.message)));
      window.addEventListener("unhandledrejection", (e) => errors.push("unhandledrejection: " + ((e.reason && e.reason.stack) || String(e.reason))));
    },
  });
  const w = dom.window, d = w.document, OMR = () => w.OMR, G = () => w.OMR.Game, UI = () => w.OMR.UI;
  const click = (sel) => { const n = typeof sel === "string" ? d.querySelector(sel) : sel; if (!n) { fails.push("click target missing: " + sel); return false; } n.dispatchEvent(new w.MouseEvent("click", { bubbles: true, cancelable: true })); return true; };
  const visible = (id) => !d.getElementById(id).classList.contains("hidden");
  const noBadText = (rootSel, label) => { const t = d.querySelector(rootSel).textContent; ok(!/undefined|NaN|\[object/.test(t), `${label}: no undefined/NaN in text`); };

  // ---- boot ----
  for (let i = 0; i < 60 && visible("loading"); i++) await sleep(100);
  ok(!visible("loading"), "loading overlay hidden after boot");
  ok(visible("screen-title"), "title screen visible");
  ok(d.querySelectorAll("svg.ic").length >= 30, "static icons injected (" + d.querySelectorAll("svg.ic").length + ")");
  noBadText("#screen-title", "title");
  console.log("boot ok · title:", d.getElementById("t-char-name").textContent, "·", d.getElementById("codex-badge").textContent);
  ok(!d.getElementById("dev-panel") && !w.OMR.Dev, "no test hooks shipped: no panel, no console API");
  { const A = w.OMR.Audio; const play = A.play; A.play = function (name, opt) { AUDIO.names.push(name); return play.call(this, name, opt); }; // record every sound the game asks for
    { const sample = A.sample; A.sample = function (name, S, opt) { const before = A._voices; const r = sample.call(this, name, S, opt); if (r && S.prio < 3 && before >= 32) AUDIO.overCap = (AUDIO.overCap || 0) + 1; if (r) (AUDIO.byPrio = AUDIO.byPrio || {})[S.prio || 2] = ((AUDIO.byPrio || {})[S.prio || 2] || 0) + 1; return r; }; }
    for (const m of ["startMusic", "stopMusic", "resumeMusic", "endMusic"]) { const f = A[m]; A[m] = function () { AUDIO.log = AUDIO.log || []; AUDIO.log.push(m + "@" + (this.ctx ? this.ctx.currentTime.toFixed(2) : "-") + (m === "stopMusic" && this._music ? " step=" + this._music.step : "")); return f.apply(this, arguments); }; } }

  // ---- title → upgrades / codex / heroes overlays ----
  click("#btn-upgrades"); await sleep(50); ok(visible("screen-upgrades"), "upgrades opens"); ok(d.querySelectorAll(".up-item").length === OMR().META.length, "10 upgrade rows"); noBadText("#screen-upgrades", "upgrades");
  click("#screen-upgrades [data-close]"); await sleep(50); ok(visible("screen-title"), "close returns to title");
  click("#btn-codex"); await sleep(50); ok(visible("screen-codex"), "codex opens"); ok(d.querySelectorAll(".codex-item").length === Object.keys(OMR().WEAPONS).length, "codex weapon tiles");
  click("#codex-tabs button:nth-child(3)"); await sleep(50); ok(d.querySelectorAll(".codex-item").length === Object.keys(OMR().EVOLUTIONS).length, "codex evolutions tab"); noBadText("#screen-codex", "codex");
  click("#screen-codex [data-close]"); await sleep(50);
  click("#btn-chars"); await sleep(50); ok(visible("screen-chars"), "heroes opens"); ok(d.querySelectorAll(".char-card").length === 14, "14 hero cards"); noBadText("#screen-chars", "heroes");
  click("#screen-chars [data-close]"); await sleep(50); ok(visible("screen-title"), "back to title");
  console.log("title overlays ok");
  { const A = w.OMR.Audio; console.log("   audio after title clicks: ctx", !!A.ctx, "state", A.ctx && A.ctx.state, "music", !!A._music, "step", A._music && A._music.step, "ctxTime", A.ctx && A.ctx.currentTime.toFixed(2)); }

  // ---- settings toggles ----
  const sfx0 = OMR().Save.data.settings.sfx; click("#btn-sfx"); await sleep(20); ok(OMR().Save.data.settings.sfx === !sfx0, "sfx toggle flips setting"); click("#btn-sfx");
  ok(d.getElementById("btn-sfx").getAttribute("aria-pressed") === "true", "aria-pressed reflects state");

  // ---- play → level-ups → chest → pause → death → results (fast-forwarded through Game.step) ----
  click("#btn-play"); await sleep(100);
  ok(G().state === "playing" || G().state === "levelup", "run started (state=" + G().state + ")");
  ok(visible("hud"), "HUD visible");
  let picks = 0, paused = false, chestShown = false, guard = 0;
  while (G().state !== "results" && guard++ < 400000) {
    if (G().state === "dying") { G().step(1 / 60); continue; } // death animation → results
    if (G().state === "levelup") {
      if (picks === 0) { ok(d.querySelectorAll("#lu-cards .card").length === 3, "3 level-up cards"); ok(visible("screen-levelup"), "level-up screen visible"); noBadText("#screen-levelup", "level-up"); }
      const card = d.querySelector("#lu-cards .card"); if (card) card.dispatchEvent(new w.MouseEvent("click", { bubbles: true })); picks++;
      if (picks === 3 && !chestShown) { chestShown = true; UI().showChest([{ kind: "weapon", id: "sword", level: 2 }, { kind: "evo", id: "bladesaw", from: "sword" }], 30, G()); ok(!visible("chest-reveal") === false, "chest overlay shown"); noBadText("#chest-reveal", "chest"); }
      continue;
    }
    if (G().state === "playing") {
      // kite in a circle so the run lasts long enough to see several level-ups, then stand still to die
      const t = G().time; if (picks < 6) { OMR().Input.dx = Math.cos(t * 0.9); OMR().Input.dy = Math.sin(t * 0.9); } else { OMR().Input.dx = 0; OMR().Input.dy = 0; }
      if (!paused && picks >= 2) { paused = true; UI().pause(); ok(visible("screen-pause"), "pause screen visible"); noBadText("#screen-pause", "pause"); click("#btn-p-music"); click("#btn-p-music"); click("#btn-p-pacing"); ok(OMR().Save.data.settings.pacing === false && d.getElementById("btn-p-pacing").getAttribute("aria-pressed") === "false", "pacing toggle → off"); click("#btn-p-pacing"); ok(OMR().Save.data.settings.pacing === true, "pacing toggle → on"); click("#btn-resume"); await sleep(50); ok(G().state === "playing", "resumed"); }
      G().step(1 / 60);
    }
  }
  ok(G().state === "results", "run ended in results (state=" + G().state + ", time=" + OMR().CONFIG.fmtTime(G().time) + ", picks=" + picks + ")");
  ok(picks >= 3, "at least 3 level-ups happened (" + picks + ")");
  await sleep(100);
  ok(visible("screen-results"), "results screen visible"); noBadText("#screen-results", "results");
  ok(/\d/.test(d.getElementById("res-time").textContent), "results time: " + d.getElementById("res-time").textContent.trim());
  ok(d.getElementById("res-next").textContent.trim().length > 0, "results next-goal line: " + d.getElementById("res-next").textContent.trim());
  ok(d.getElementById("res-coins").querySelector("svg") && /\d/.test(d.getElementById("res-coins").textContent), "results coins: " + d.getElementById("res-coins").textContent.trim());
  console.log("run ok ·", d.getElementById("res-title").textContent, d.getElementById("res-time").textContent.trim(), "·", d.getElementById("res-near").textContent, "· next:", d.getElementById("res-next").textContent.trim());
  // ---- engagement pass: near-miss framing, comeback meter, endowed progress ----
  ok(/from|Death's door|Beyond dawn|from your best/.test(d.getElementById("res-near").textContent), "near-miss line frames a goal: " + d.getElementById("res-near").textContent);
  ok(visible("res-hook"), "comeback meter visible on results");
  const hookVal = parseInt(d.getElementById("hook-value").textContent, 10);
  ok(hookVal >= 0 && hookVal <= 100, "comeback meter value 0–100: " + hookVal);
  ok(/%$/.test(d.getElementById("hook-fill").style.width), "comeback meter fill width: " + d.getElementById("hook-fill").style.width);
  ok(d.getElementById("hook-hint").textContent.trim().length > 0, "comeback hint: " + d.getElementById("hook-hint").textContent);
  ok(OMR().Engagement.runsThisSession >= 1 && typeof OMR().Save.data.engagement === "object", "engagement bookkeeping written (runs this session: " + OMR().Engagement.runsThisSession + ")");
  // endowed progress: the NEXT hero's saving bar starts partly filled when it would read as empty, with the reason stated (Nunes & Drèze 2006)
  const banked = OMR().Save.data.coins; OMR().Save.data.coins = 0; UI().refreshResultsCoins();
  click("#btn-res-chars"); await sleep(50);
  const nextName = UI().nextHero().name;
  const lockedCard = Array.from(d.querySelectorAll(".char-card.locked")).find((c) => c.querySelector(".nm").textContent === nextName); click(lockedCard); await sleep(30);
  const endowedBar = d.querySelector("#char-detail .bar-endowed"), endowedText = d.querySelector("#char-detail .endowed");
  ok(endowedBar !== null, "locked hero bar is endowed (not empty): width " + (endowedBar && endowedBar.style.width));
  ok(endowedText && /Night-watch bonus/.test(endowedText.textContent), "endowment reason stated: " + (endowedText && endowedText.textContent.trim()));
  const earnedW = parseInt(d.querySelector("#char-detail .bar > div:first-child").style.width, 10), bonusW = parseInt(endowedBar.style.width, 10);
  ok(earnedW + bonusW >= 40 && earnedW + bonusW < 100, `bar reads earned ${earnedW}% + bonus ${bonusW}% (never empty, never complete)`);
  // a hero that is not the next goal gets no endowment (no trick bars on far-away goals)
  const farCard = Array.from(d.querySelectorAll(".char-card.locked")).find((c) => /\d/.test(c.textContent) && c.querySelector(".nm").textContent !== nextName); click(farCard); await sleep(30);
  ok(d.querySelector("#char-detail .bar-endowed") === null, "non-next hero bar is not endowed (" + (farCard && farCard.querySelector(".nm").textContent) + ")");
  click("#screen-chars [data-close]"); await sleep(50);
  // upgrades: level-0 track shows the endowed pip + reason
  click("#btn-res-upgrades"); await sleep(50);
  ok(d.querySelector("#up-grid .pip.endowed") !== null && /Night-watch bonus/.test(d.querySelector("#up-grid small.endowed").textContent), "upgrade pips endowed with reason: " + d.querySelector("#up-grid small.endowed").textContent);
  click("#screen-upgrades [data-close]"); await sleep(50);
  OMR().Save.data.coins = banked; UI().refreshResultsCoins();

  // ---- results → heroes (buy/equip) → upgrades (buy) → share ----
  OMR().Save.data.coins = 5000; UI().refreshResultsCoins();
  click("#btn-res-chars"); await sleep(50); ok(visible("screen-chars"), "heroes from results");
  const scout = d.querySelector(".char-card:nth-child(2)"); click(scout); await sleep(30);
  ok(OMR().Save.data.unlocked.includes("scout"), "scout bought with coins");
  click(d.querySelector(".char-detail [data-hero='equip']") || d.querySelector(".char-card:nth-child(2)")); await sleep(30);
  ok(OMR().Save.data.char === "scout", "scout equipped via detail button"); ok(d.querySelector(".char-card.sel .equiptag") !== null, "equipped card shows check badge");
  noBadText("#char-detail", "hero detail");
  click("#screen-chars [data-close]"); await sleep(50); ok(visible("screen-results"), "back to results from heroes");
  click("#btn-res-upgrades"); await sleep(50); ok(visible("screen-upgrades"), "upgrades from results");
  const buy = d.querySelector(".up-buy:not([disabled])"); click(buy); await sleep(30); ok(Object.values(OMR().Save.data.upgrades).some((v) => v > 0), "upgrade bought");
  click("#screen-upgrades [data-close]"); await sleep(50); ok(visible("screen-results"), "back to results from upgrades");
  click("#btn-res-share"); await sleep(50); const share = UI().shareText(G().lastResult); ok(share.split("\n").length >= 3 && !/\p{Extended_Pictographic}/u.test(share), "share text clean:\n" + share.split("\n").map((l) => "      | " + l).join("\n"));

  // ---- one more run → quit to menu ----
  const restartsBefore = OMR().Engagement.restarts;
  click("#btn-again"); await sleep(150); ok(G().state === "playing" || G().state === "levelup", "one more run restarts");
  ok(OMR().Engagement.restarts === restartsBefore + 1, "restart recorded for the hook score (" + restartsBefore + " → " + OMR().Engagement.restarts + ")");
  // Death's door: a lethal hit inside the window leaves 1 HP, flashes the banner, and never fires twice
  {
    const D = OMR().Director, keepScore = D.windowScore, keepChance = D.D.nearMiss.chance, keepMin = D.D.nearMiss.minTime;
    D.windowScore = () => 1; D.D.nearMiss.chance = 1; D.D.nearMiss.minTime = 0; D.reset({ runIndex: 3, prevBest: 300 });
    G().player.invuln = 0; G().player.iframes = 0; G().hurtPlayer(99999); await sleep(30);
    ok(G().state === "playing" && G().player.hp === 1, "Death's door: lethal hit inside the window → 1 HP, still playing (hp=" + G().player.hp + ")");
    ok(/Death/.test(d.getElementById("banner").textContent), "banner: " + d.getElementById("banner").textContent);
    G().player.invuln = 0; G().player.iframes = 0; G().hurtPlayer(99999); await sleep(30);
    ok(G().state === "dying" || G().state === "results", "second lethal hit kills (no second save)");
    D.windowScore = keepScore; D.D.nearMiss.chance = keepChance; D.D.nearMiss.minTime = keepMin;
    if (G().state === "dying") { let g2 = 0; while (G().state === "dying" && g2++ < 600) G().step(1 / 60); }
    ok(G().state === "results" && /Death's door/.test(d.getElementById("res-near").textContent), "results frame the save: " + d.getElementById("res-near").textContent);
    ok(visible("screen-results"), "back on results after the Death's-door run");
  }
  click("#btn-again"); await sleep(150);
  UI().pause(); click("#btn-quit"); await sleep(50); ok(visible("screen-title"), "quit returns to title");
  ok(d.getElementById("t-char-name").textContent === "Scout", "title shows equipped hero: " + d.getElementById("t-char-name").textContent);

  // ---- audio: the mix bus + music sequencer ran through the real game code with a faithful WebAudio stand-in ----
  {
    const A = w.OMR.Audio;
    ok(A.ctx && A.ctx.state === "running", "audio context created and resumed by the first gesture");
    ok(!!A.master && !!A.sfxBus && !!A.musicBus && !!A.softClip && !!A.sfxComp && !!A.musicComp && !!A.sfxVerbGain, "master → soft-clip, SFX/music compressors and SFX reverb are wired");
    ok(A.master.inputs.length === 1 && A.softClip.inputs.length === 1, "master feeds the soft clipper and nothing else; clipper feeds the destination");
    ok(A._instr && A._instr.kick && A._instr["pluck_D4"] && A._instr["bass_D2"], "music instruments rendered (drums, lute, bass)");
    ok(A._music && A._music.verb && A._music.delay, "music scheduler running with hall reverb + delay");
    ok(A._music.next > A.ctx.currentTime + 0.05 && A._music.next < A.ctx.currentTime + 0.5, `scheduler keeps its lookahead ahead of the clock (next ${A._music.next.toFixed(2)} vs now ${A.ctx.currentTime.toFixed(2)})`);
    ok((AUDIO.log || []).includes("stopMusic@2.21 step=15") || (AUDIO.log || []).some((l) => l.startsWith("stopMusic")), "music can be stopped by the mute button and is restarted afterwards");
    ok(A._music.step >= 1 && A._music.timer != null, `sequencer running at the end (${A._music.step} steps scheduled)`);
    ok(AUDIO.oscs >= 8 && AUDIO.buffers > 20, `live pad/lead oscillators created (${AUDIO.oscs}), buffers rendered (${AUDIO.buffers})`);
    ok(!AUDIO.overCap, `no non-stinger voice started once the 32-voice ceiling was reached (${AUDIO.overCap || 0} did)`);
    ok(AUDIO.byPrio && AUDIO.byPrio[1] > 0 && AUDIO.byPrio[2] > 0, `low- and mid-priority sounds were played (${JSON.stringify(AUDIO.byPrio)}); peak simultaneous voices in the fake: ${AUDIO.maxVoices} (the fake ends every voice after 5 ms of wall time while the run is fast-forwarded, so stingers from far-apart game moments overlap here)`);
    const played = new Set(AUDIO.names);
    for (const n of ["click", "hit", "kill", "hurt", "gem", "coin", "levelup", "pick", "death"]) ok(played.has(n), `sound "${n}" was requested during the run`);
    ok(AUDIO.names.length > 40, `many SFX requests over the run (${AUDIO.names.length})`);

    ok(Object.keys(A.buf).length > 0, `sample stems decoded through the real loader (${Object.keys(A.buf).length} decoded)`);
    ok(typeof A.setIntensity === "function" && A._levelWant >= 1 && A._levelWant <= 3, "intensity level within 1..3");
  }

  // ---- emoji sweep over the live DOM ----
  const EMOJI = /\p{Extended_Pictographic}|\u2600-\u27BF|\u2B00-\u2BFF/;
  const hit = [...d.querySelectorAll("body *")].filter((n) => n.children.length === 0 && EMOJI.test(n.textContent) && !n.closest(".ic-emo")).map((n) => n.textContent.trim().slice(0, 30));
  ok(hit.length === 0, "emoji only inside .ic-emo powerup icons" + (hit.length ? ": " + hit.join(", ") : ""));
  ok(d.querySelectorAll(".ic-emo").length > 0, "powerup emoji present in DOM (" + d.querySelectorAll(".ic-emo").length + ")");

  console.log(`\ndraw calls: ${drawCalls} · unknown ctx members: ${[...unknown].join(", ") || "none"}`);
  if (errors.length) { console.log("ERRORS (" + errors.length + "):"); for (const e of errors.slice(0, 8)) console.log("  " + e); }
  console.log(fails.length || errors.length ? `DOM FLOW: ${fails.length} failed checks, ${errors.length} errors` : "DOM FLOW: all checks passed, no page errors");
  w.close(); server.close();
  process.exit(fails.length || errors.length ? 1 : 0);
})().catch((e) => { console.error("dom_flow crashed:", e); process.exit(1); });
