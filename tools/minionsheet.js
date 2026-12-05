#!/usr/bin/env node
// Summoner sheet: the heroes who raise troops (the Reaper's Raise Dead, the Slime King's Royal Brood) the way the player
// sees them — the hero mid-cast at 5x, the hero with his troops in a fight at 1.6x, and close-ups of the troops in
// each state (walking, the evolution's armoured form, the low-quality lite mode a crowded phone gets) next to the enemy they
// are battering — into out/minion_sheet_N.png (4 heroes per sheet, 5 rows).
//
//   node tools/minionsheet.js                 # every summoner
//   node tools/minionsheet.js reaper          # just the Reaper
//   node tools/minionsheet.js --zoom 8        # close-up magnification
//
// Look at the sheets before calling a troop design done. Headless Skia canvas, same code path as the game.
const fs = require("fs"), path = require("path");
const { Canvas } = require(require.resolve("@napi-rs/canvas", { paths: [process.cwd()] }));
const args = process.argv.slice(2); let ZOOM = 8;
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; }; ZOOM = parseFloat(opt("--zoom", ZOOM));
const wanted = args.filter((a, i) => !a.startsWith("--") && a !== opt("--zoom", null));

global.window = global; global.localStorage = { getItem: () => null, setItem() {}, removeItem() {} }; global.performance = { now: () => Date.now() };
global.document = { createElement: () => new Canvas(4, 4), addEventListener: {}, getElementById: () => null, querySelectorAll: () => [] }; global.location = { search: "", hostname: "localhost", referrer: "" };
for (const f of ["config.js", "rng.js", "sdk.js", "audio.js", "save.js", "director.js", "game.js", "render.js"]) (0, eval)(fs.readFileSync(path.join(__dirname, "..", "game", "js", f), "utf8"));
const OM = global.OMR, G = OM.Game, R = OM.Render; global.TAU = Math.PI * 2;
OM.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} }; OM.UI = new Proxy({}, { get: (t, k) => k in t ? t[k] : () => {} }); OM.SDK = new Proxy({}, { get: () => () => {} }); OM.Audio = new Proxy({ play() {}, resumeMusic() {}, setIntensity() {}, setDucked() {} }, { get: (t, k) => k in t ? t[k] : () => {} }); OMR.Render = OM.Render;
OM.Save.load(); OM.Save.data.unlocked = OM.CHAR_ORDER.slice();
const ids = wanted.length ? wanted : OM.CHAR_ORDER.filter((id) => { const w = OM.WEAPONS[OM.CHARACTERS[id].weapon]; return w && w.kind === "minion"; });

const W = 980, H = 611, D = 4, c = new Canvas(W * D, H * D), x = c.getContext("2d");
Object.assign(R, { ctx: x, w: W, h: H, dpr: D, scale: 1, quality: 2 });
// a quiet arena: no director, no waves, the hero at the origin; `brute` parks an enemy that cannot hit back for the troops to batter
const setup = (hero, evo, brute) => { OM.Save.data.char = hero; G.view = { w: W, h: H }; G.startRun("daily", hero); G.hurtPlayer = () => {}; G.time = 200; OMR.WAVES = [{ until: 1e9, spawn: [] }]; OMR.EVENTS = []; G.enemies.length = 0;
  if (evo && G.startWeaponEvo) { G.weapons[0].id = G.startWeaponEvo; G.weapons[0].stats = G.weaponStats(G.weapons[0]); }
  G.computeStats(); G.player.x = 0; G.player.y = 0; G.player.face = 1;
  if (brute) { const e = G.spawnEnemy(brute, { at: { x: 0, y: 0 }, angle: 0, dist: 95, force: true }); e.hp = e.maxHp = 1e9; e.speed = 0; e.spawnT = 0; e.knockMul = 0; e.def = Object.assign({}, e.def, { atk: null }); } // pinned: the troops' knockback must not walk it off the sheet
  return G; };
const run = (sec) => { for (let f = 0; f < sec * 60; f++) G.step(1 / 60); };

const TW = 360, PER = 4, outDir = path.join(__dirname, "..", "out"); fs.mkdirSync(outDir, { recursive: true });
const crop = (o, col, row, cx, cy, z) => { R.t = G.time; R.draw(); const sw = TW / z, sh = TW / z; o.drawImage(c, (cx + W / 2 - sw / 2) * D, (cy + H / 2 - sh / 2) * D, sw * D, sh * D, col * TW, row * TW, TW, TW); };
const label = (o, col, row, text) => { o.font = "600 18px sans-serif"; o.textAlign = "left"; o.textBaseline = "top"; o.fillStyle = "rgba(0,0,0,0.55)"; o.fillRect(col * TW + 6, row * TW + 6, o.measureText(text).width + 14, 26); o.fillStyle = "#fff"; o.fillText(text, col * TW + 13, row * TW + 9); };
const m0 = () => G.minions.find((m) => !m.dead);
const sheets = []; for (let i = 0; i < ids.length; i += PER) sheets.push(ids.slice(i, i + PER));
sheets.forEach((group, si) => {
  const sheet = new Canvas(TW * group.length, TW * 5), o = sheet.getContext("2d"); o.fillStyle = "#1c2036"; o.fillRect(0, 0, sheet.width, sheet.height);
  group.forEach((id, col) => {
    const name = OM.CHARACTERS[id].name, kind = OM.WEAPONS[OM.CHARACTERS[id].weapon].name, evoName = (OM.EVOLUTIONS[(OM.WEAPONS[OM.CHARACTERS[id].weapon].evo || {}).id] || {}).name || "—";
    // 1) mid-cast at 5x: the first troop is raised on the spot (cd starts at 0), so a third of a second in the arm is up and it is half out of the ground
    setup(id, false, false); G.weapons[0].cd = 0; run(0.3); crop(o, col, 0, 0, -24, 5); label(o, col, 0, `${name} · raising (${kind}) 5x`);
    // 2) the fight at 1.6x: troops round a parked brute after six seconds
    setup(id, false, "brute"); run(6); const m = m0(); crop(o, col, 1, 0, -14, 1.6); label(o, col, 1, `${name} + troops vs brute · 1.6x`);
    // 3) one troop close-up, as it walks / cuts
    if (m) { crop(o, col, 2, m.x, m.y - 10, ZOOM); label(o, col, 2, `one troop ${ZOOM}x · ${m.target ? "hunting" : "loitering"}`); }
    // 4) the evolution's troop close-up
    setup(id, true, "brute"); run(5); const b = m0(); if (b) { crop(o, col, 3, b.x, b.y - 10, ZOOM); label(o, col, 3, `${evoName} troop ${ZOOM}x`); }
  });
  // 5) the same fight on a slow phone: quality 0 → Render.lite (no glows, no wakes, no highlights) — must still read as the same troop
  group.forEach((id, col) => {
    setup(id, false, "brute"); run(6); R.quality = 0; const m = m0(); if (m) { crop(o, col, 4, m.x, m.y - 10, ZOOM); label(o, col, 4, `lite mode (quality 0) ${ZOOM}x`); } R.quality = 2;
  });
  const file = path.join(outDir, `minion_sheet_${si + 1}.png`); fs.writeFileSync(file, sheet.toBuffer("image/png")); console.log("wrote", path.relative(process.cwd(), file), "·", group.join(", "));
});
