#!/usr/bin/env node
// Key art for a cabinet, drawn like a poster rather than grabbed from the game: the brand coin as a low
// moon, the boss in front of it, the hero in front of him, the floor, and the title set in the sign's type.
// The characters are the game's own drawing code (headless Skia, same path as the sprites), posed by hand.
//
//   node portal/tools/thumb.js            # media/one-more-run/thumb.jpg (1600×900), thumb-portrait.jpg (900×1200), thumb-clean.jpg (for the social card)
//
// Look at both before calling it done.
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..", "..");
const { Canvas, GlobalFonts } = require(require.resolve("@napi-rs/canvas", { paths: [ROOT] }));
for (const [fam, file] of [["Bungee", "bungee-latin-400-normal.woff2"], ["Hanken Grotesk", "hanken-grotesk-latin-600-normal.woff2"], ["Hanken Grotesk", "hanken-grotesk-latin-700-normal.woff2"], ["IBM Plex Mono", "ibm-plex-mono-latin-500-normal.woff2"]]) GlobalFonts.registerFromPath(path.join(__dirname, "..", "fonts", file), fam);

// ---- the game's drawing code, without a browser ----
global.window = global; global.localStorage = { getItem: () => null, setItem() {}, removeItem() {} }; global.performance = { now: () => Date.now() };
global.document = { createElement: () => new Canvas(4, 4), addEventListener() {}, getElementById: () => null, querySelectorAll: () => [] }; global.location = { search: "", hostname: "localhost", referrer: "" };
for (const f of ["config.js", "rng.js", "sdk.js", "audio.js", "save.js", "director.js", "game.js", "render.js"]) (0, eval)(fs.readFileSync(path.join(ROOT, "game", "js", f), "utf8"));
const OM = global.OMR, G = OM.Game, R = OM.Render; global.TAU = Math.PI * 2;
OM.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} }; OM.UI = new Proxy({}, { get: (t, k) => k in t ? t[k] : () => {} });
OM.SDK = new Proxy({}, { get: () => () => {} }); OM.Audio = new Proxy({ play() {}, resumeMusic() {}, setIntensity() {}, setDucked() {} }, { get: (t, k) => k in t ? t[k] : () => {} }); OMR.Render = OM.Render;
OM.Save.load(); OM.Save.data.unlocked = OM.CHAR_ORDER.slice();
OMR.WAVES = [{ until: 1e9, spawn: [] }]; OMR.EVENTS = []; OM.DIRECTOR_OFF = true;

const INK = "#0D0F16", INK2 = "#08090E", PANEL = "#141722", LINE = "#2A2F42", PAPER = "#F2EADB", MUTED = "#A7ABC0", AMBER = "#FFB224", AMBER_HI = "#FFE3A0";
const D = 2; // supersample: every pass is drawn at 2x and the JPEG is written at 1x

// A run with the hero standing still long enough for the orbit shields to settle; nothing else on the floor.
function scene(heroId) {
  OM.Save.data.char = heroId; G.view = { w: 1600, h: 900 }; G.startRun("daily", heroId); G.hurtPlayer = () => {};
  G.time = 200; G.directorOff = true; G.waveIdx = 0; OMR.WAVES = [{ until: 1e9, spawn: [] }]; OMR.EVENTS = [];
  for (let f = 0; f < 150; f++) G.step(1 / 60);
  G.enemies.length = 0; G.gems && (G.gems.length = 0); G.drops && (G.drops.length = 0); G.texts && (G.texts.length = 0);
  return G;
}
// One transparent pass: the drawing code in world units, centred on (cx, cy) of a w×h sheet, s pixels per unit.
function pass(w, h, s, cx, cy, draw) {
  const c = new Canvas(w * D, h * D), x = c.getContext("2d");
  Object.assign(R, { ctx: x, w, h, dpr: D, scale: s, quality: 2, lite: false }); R.t = G.time;
  x.setTransform(D * s, 0, 0, D * s, cx * D, cy * D); draw(x); return c;
}
const boss = (type, x, y, walk, rMul) => { const e = G.spawnEnemy(type, { at: { x, y }, dist: 0, force: true, rMul: rMul || 1 }); e.spawnT = 0; e.walk = walk; e.x = x; e.y = y; if (e.ai) e.ai.cast = 0; e.def = Object.assign({}, e.def, { boss: false }); return e; }; // no hp bar on a poster
const mob = (type, x, y, walk, rMul, elite) => { const e = G.spawnEnemy(type, { at: { x, y }, dist: 0, force: true, rMul: rMul || 1, elite }); e.spawnT = 0; e.walk = walk; e.x = x; e.y = y; return e; };

// ---- the poster ----
function coin(x, cx, cy, r) { // the brand mark as a moon: an amber disc, an ink ring, an ink crescent
  x.fillStyle = AMBER; x.beginPath(); x.arc(cx, cy, r, 0, TAU); x.fill();
  x.strokeStyle = INK; x.lineWidth = r * 0.1; x.beginPath(); x.arc(cx, cy, r * 0.825, 0, TAU); x.stroke();
  x.save(); x.beginPath(); x.arc(cx, cy, r * 0.55, 0, TAU); x.clip(); // the crescent: the inner disc, minus a disc pushed up-right
  x.fillStyle = INK; x.fillRect(cx - r, cy - r, 2 * r, 2 * r);
  x.fillStyle = AMBER; x.beginPath(); x.arc(cx - r * 0.35, cy + r * 0.25, r * 0.525, 0, TAU); x.fill(); x.restore(); // cut from the lower-left, so the crescent hangs top-right, clear of the King
}
function bulbs(x, w, y, r, gap) {
  for (let i = 0, px = r + 6; px < w - r; i++, px += gap) { x.fillStyle = i % 2 ? "#3A4058" : AMBER; x.beginPath(); x.arc(px, y, i % 2 ? r * 0.78 : r, 0, TAU); x.fill(); }
}
function plate(x, px, py, k) { // the header sign in miniature, with its bulbs
  const w = 128 * k, h = 62 * k; x.fillStyle = INK2; x.strokeStyle = AMBER; x.lineWidth = 2 * k;
  x.beginPath(); if (x.roundRect) x.roundRect(px, py, w, h, 10 * k); else x.rect(px, py, w, h); x.fill(); x.stroke();
  x.save(); x.translate(px + 6 * k, py + 9 * k); bulbs(x, w - 12 * k, 0, 2.2 * k, 10 * k); x.translate(0, h - 18 * k); bulbs(x, w - 12 * k, 0, 2.2 * k, 10 * k); x.restore();
  x.textAlign = "left"; x.textBaseline = "alphabetic";
  x.font = `400 ${17 * k}px Bungee`; x.fillStyle = AMBER; x.fillText("OPEN", px + 18 * k, py + 31 * k);
  x.fillStyle = PAPER; x.fillText("LATE", px + 18 * k, py + 48 * k);
}
function title(x, px, py, k) {
  x.textAlign = "left"; x.textBaseline = "alphabetic";
  x.font = `400 ${54 * k}px Bungee`; x.fillStyle = PAPER; x.fillText("ONE MORE", px, py);
  x.font = `400 ${222 * k}px Bungee`; x.fillStyle = AMBER; x.fillText("RUN", px, py + 206 * k);
  x.font = `500 ${28 * k}px "IBM Plex Mono"`; x.fillStyle = AMBER_HI; x.fillText("SURVIVE UNTIL DAWN", px + 6 * k, py + 258 * k);
}
// The court: the boss in front of the moon and his slimes along the floor, one transparent pass, positioned in poster pixels.
function court(x, W, H, s, cx, cy, king, mobs) {
  const at = (px, py) => ({ x: (px - cx) / s, y: (py - cy) / s });
  scene("knight");
  const k = at(king.x, king.y); boss("boss_slime", k.x, k.y, 2.2, king.rMul || 1);
  for (const [px, py, w, rm] of mobs) { const m = at(px, py); mob("slime", m.x, m.y, w, rm); }
  const c = pass(W, H, s, cx, cy, (g) => { R.drawEnemies(g, G, -1e5, -1e5, 1e5, 1e5); });
  x.drawImage(c, 0, 0, W, H);
}
function hero(x, W, H, s, cx, cy) {
  const p = G.player; p.x = 0; p.y = 0; p.face = 1; p.moving = false; p.walk = 0; G.time = 200 + 0.9; R.t = G.time;
  const c = pass(W, H, s, cx, cy, (g) => { R.drawPlayer(g, G); R.drawWeapons(g, G, -1e5, -1e5, 1e5, 1e5); });
  x.drawImage(c, 0, 0, W, H);
}
function room(x, W, H, horizon, gx, gy, gr) {
  x.fillStyle = INK; x.fillRect(0, 0, W, H); x.fillStyle = PANEL; x.fillRect(0, horizon, W, H - horizon);
  x.strokeStyle = LINE; x.lineWidth = 2; x.beginPath(); x.moveTo(0, horizon); x.lineTo(W, horizon); x.stroke();
  const glow = x.createRadialGradient(gx, gy, 60, gx, gy, gr); glow.addColorStop(0, "rgba(255,178,36,0.14)"); glow.addColorStop(1, "rgba(255,178,36,0)"); x.fillStyle = glow; x.fillRect(0, 0, W, H);
}
function marquee(x, W) { bulbs(x, W, 14, 5, 30); x.strokeStyle = LINE; x.lineWidth = 2; x.beginPath(); x.moveTo(0, 26); x.lineTo(W, 26); x.stroke(); }

function landscape(clean) { // clean: no marquee, no sign — for embedding inside another brand frame (the social card)
  const W = 1600, H = 900, c = new Canvas(W * D, H * D), x = c.getContext("2d"); x.scale(D, D);
  room(x, W, H, 700, 1250, 390, 700);
  coin(x, 1250, 390, 285);
  court(x, W, H, 5.6, 1170, 560, { x: 1170, y: 545, rMul: 0.82 }, [[860, 800, 1.1, 0.9], [975, 826, 3.3, 0.75], [1300, 815, 0.4, 0.85], [1430, 790, 4.1, 1.0], [1545, 822, 5.2, 0.75], [430, 722, 2.7, 0.7], [305, 760, 1.6, 0.8]]);
  hero(x, W, H, 8, 700, 600);
  title(x, 64, 150, 1);
  if (clean) return c;
  plate(x, 64, 806, 1); x.font = '500 15px "IBM Plex Mono"'; x.fillStyle = MUTED; x.textAlign = "left"; x.textBaseline = "alphabetic"; x.fillText("CABINET 01  ·  A TEN-MINUTE ROGUELITE", 212, 842);
  marquee(x, W);
  return c;
}
function portrait() {
  const W = 900, H = 1200, c = new Canvas(W * D, H * D), x = c.getContext("2d"); x.scale(D, D);
  room(x, W, H, 940, 620, 620, 560);
  coin(x, 620, 620, 295);
  court(x, W, H, 6, 600, 760, { x: 580, y: 770, rMul: 0.8 }, [[140, 1010, 1.1, 0.8], [270, 1050, 3.3, 0.7], [640, 1040, 2.0, 0.85], [770, 1010, 0.4, 0.8], [850, 1062, 4.1, 0.9], [700, 1075, 5.2, 0.7]]);
  hero(x, W, H, 7.6, 285, 905);
  title(x, 56, 150, 0.82);
  plate(x, 56, 1104, 1); x.font = '500 15px "IBM Plex Mono"'; x.fillStyle = MUTED; x.textAlign = "left"; x.textBaseline = "alphabetic"; x.fillText("CABINET 01", 204, 1140);
  marquee(x, W);
  return c;
}
const out = path.join(__dirname, "..", "media", "one-more-run"); fs.mkdirSync(out, { recursive: true });
for (const [name, c] of [["thumb.jpg", landscape(false)], ["thumb-portrait.jpg", portrait()], ["thumb-clean.jpg", landscape(true)]]) {
  const small = new Canvas(c.width / D, c.height / D), s = small.getContext("2d"); s.drawImage(c, 0, 0, small.width, small.height);
  fs.writeFileSync(path.join(out, name), small.toBuffer("image/jpeg", 86)); console.log("wrote", path.relative(ROOT, path.join(out, name)), small.width + "×" + small.height);
}
