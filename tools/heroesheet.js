#!/usr/bin/env node
// Character sheet: renders every hero (or the ids given on the command line) the way the player
// sees them — the in-run sprite at 5x, the HEROES shop portrait (120 css px, magnified), and the
// in-run sprite at 1.6x next to two slimes for scale — into out/hero_sheet_N.png (5 heroes per sheet).
//
//   node tools/heroesheet.js            # all heroes
//   node tools/heroesheet.js knight reaper
//   node tools/heroesheet.js --t 1.7    # a different animation instant
//   node tools/heroesheet.js --zoom 10 --cy -38   # close-up: the first row at 10x round y=-38 (heads)
//   node tools/heroesheet.js --rows 1     # only the first row (the close-up)
//
// Look at the sheets before calling a design done. Headless Skia canvas, same code path as the game.
const fs = require("fs"), path = require("path");
const { Canvas } = require(require.resolve("@napi-rs/canvas", { paths: [process.cwd()] }));
const args = process.argv.slice(2); let T = 0.3, ZOOM = 5, CY = -24, ROWS = 3;
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const KEYS = ["--t", "--zoom", "--cy", "--rows"], wanted = args.filter((a, i) => !a.startsWith("--") && !KEYS.includes(args[i - 1])); T = parseFloat(opt("--t", T)); ZOOM = parseFloat(opt("--zoom", ZOOM)); CY = parseFloat(opt("--cy", CY)); ROWS = parseInt(opt("--rows", ROWS), 10);

global.window = global; global.localStorage = { getItem: () => null, setItem() {}, removeItem() {} }; global.performance = { now: () => Date.now() };
global.document = { createElement: () => new Canvas(4, 4), addEventListener() {}, getElementById: () => null, querySelectorAll: () => [] }; global.location = { search: "", hostname: "localhost", referrer: "" };
for (const f of ["config.js", "rng.js", "sdk.js", "audio.js", "save.js", "director.js", "game.js", "render.js"]) (0, eval)(fs.readFileSync(path.join(__dirname, "..", "game", "js", f), "utf8"));
const OM = global.OMR, G = OM.Game, R = OM.Render; global.TAU = Math.PI * 2;
OM.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} }; OM.UI = new Proxy({}, { get: (t, k) => k in t ? t[k] : () => {} }); OM.SDK = new Proxy({}, { get: () => () => {} }); OM.Audio = new Proxy({ play() {}, resumeMusic() {}, setIntensity() {}, setDucked() {} }, { get: (t, k) => k in t ? t[k] : () => {} }); OMR.Render = OM.Render;
OM.Save.load(); OM.Save.data.unlocked = OM.CHAR_ORDER.slice();
const ids = wanted.length ? wanted : OM.CHAR_ORDER.slice();

const W = 980, H = 611, D = 4, c = new Canvas(W * D, H * D), x = c.getContext("2d");
Object.assign(R, { ctx: x, w: W, h: H, dpr: D, scale: 1, quality: 2 });
const setup = (hero, withMobs) => { OM.Save.data.char = hero; G.view = { w: W, h: H }; G.startRun("daily", hero); G.hurtPlayer = () => {}; G.time = 200; OMR.WAVES = [{ until: 1e9, spawn: [] }]; OMR.EVENTS = []; G.enemies.length = 0; G.weapons.length = 0; G.computeStats(); G.player.x = 0; G.player.y = 0;
  if (withMobs) for (const [mx, my] of [[-46, 10], [52, -6]]) { const e = G.spawnEnemy("slime", { at: { x: mx, y: my }, angle: 0, dist: 0, force: true }); e.hp = e.maxHp = 1e9; e.speed = 0; e.spawnT = 0; e.walk = 0.3; } return G; };
global.devicePixelRatio = 2; const pc = new Canvas(240, 240), px = pc.getContext("2d"); pc.clientWidth = 120; pc.getAttribute = () => "120";

const TW = 360, PER = 5, outDir = path.join(__dirname, "..", "out"); fs.mkdirSync(outDir, { recursive: true }); const suffix = ZOOM !== 5 || ROWS !== 3 ? "_close" : "";
const crop = (o, col, row, cx, cy, z) => { R.t = G.time; R.draw(); const sw = TW / z, sh = TW / z; o.drawImage(c, (cx + W / 2 - sw / 2) * D, (cy + H / 2 - sh / 2) * D, sw * D, sh * D, col * TW, row * TW, TW, TW); };
const label = (o, col, row, text) => { o.font = "600 18px sans-serif"; o.textAlign = "left"; o.textBaseline = "top"; o.fillStyle = "rgba(0,0,0,0.55)"; o.fillRect(col * TW + 6, row * TW + 6, o.measureText(text).width + 14, 26); o.fillStyle = "#fff"; o.fillText(text, col * TW + 13, row * TW + 9); };
const sheets = []; for (let i = 0; i < ids.length; i += PER) sheets.push(ids.slice(i, i + PER));
let n = 0;
sheets.forEach((group, si) => {
  const sheet = new Canvas(TW * group.length, TW * ROWS), o = sheet.getContext("2d"); o.fillStyle = "#1c2036"; o.fillRect(0, 0, sheet.width, sheet.height);
  group.forEach((id, col) => {
    const name = OM.CHARACTERS[id].name;
    let g = setup(id, false); for (let f = 0; f < 40; f++) g.step(1 / 60); g.time = 200 + T; crop(o, col, 0, 0, CY, ZOOM); label(o, col, 0, name + " · in-run " + ZOOM + "x");
    if (ROWS < 2) return;
    g = setup(id, false); for (let f = 0; f < 40; f++) g.step(1 / 60); g.time = 200 + T; R.t = g.time; px.setTransform(1, 0, 0, 1, 0, 0); px.fillStyle = "#141a33"; px.fillRect(0, 0, 240, 240); R.drawPortrait(pc, OM.CHARACTERS[id].look, T); o.drawImage(pc, 0, 0, 240, 240, col * TW, TW, TW, TW); label(o, col, 1, name + " · shop portrait");
    if (ROWS < 3) { n++; return; }
    g = setup(id, true); for (let f = 0; f < 40; f++) g.step(1 / 60); g.time = 200 + T; crop(o, col, 2, 0, -14, 1.6); label(o, col, 2, name + " · in-run 1.6x + slimes"); n++;
  });
  const file = path.join(outDir, `hero_sheet${suffix}_${si + 1}.png`); fs.writeFileSync(file, sheet.toBuffer("image/png")); console.log("wrote", path.relative(process.cwd(), file), "·", group.join(", "));
});
