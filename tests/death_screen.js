/* Death-screen hygiene — the results panel is translucent and the canvas stops ticking beneath it, so
   anything left in the transient effect lists at finishRun() would sit frozen behind the stats (a giant
   gold "-38" over the build icons on phones, half-filled slam circles, enemy projectiles mid-flight).
   Also covers the frame where the player dies AND has a pending level-up: the death animation must win,
   otherwise the level-up cards open over a corpse and the dying second never runs.
   Headless (no DOM): loads the real game modules with stubs. Usage: node tests/death_screen.js */
"use strict";
const fs = require("fs"), path = require("path");
global.window = global; global.localStorage = { getItem: () => null, setItem() {}, removeItem() {} }; global.performance = { now: () => Date.now() };
global.document = { createElement: () => ({ getContext: () => null, width: 0, height: 0 }), addEventListener() {}, getElementById: () => null, querySelectorAll: () => [] };
global.location = { search: "", hostname: "localhost", referrer: "" };
for (const f of ["config.js", "rng.js", "sdk.js", "audio.js", "save.js", "director.js", "game.js"]) (0, eval)(fs.readFileSync(path.join(__dirname, "..", "game", "js", f), "utf8") + "\n//# sourceURL=" + f);
const OM = global.OMR, G = OM.Game;
OM.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} };
const stub = (extra) => new Proxy(Object.assign({ play() {}, showLevelUp() {}, banner() {} }, extra || {}), { get: (t, k) => (k in t ? t[k] : () => {}) });
OM.UI = stub(); OM.SDK = stub(); OM.Audio = stub();
OM.Save.load(); OM.Save.data.unlocked = OM.CHAR_ORDER.slice(); OM.Save.data.char = "rookie";

const fails = [], ok = (c, m) => { if (!c) { fails.push(m); console.log("  FAIL:", m); } };
const leftovers = () => ({ texts: G.texts.length, parts: G.parts.length, eprojs: G.eprojs.length, hazards: G.hazards.length, projs: G.projs.length });
const dirty = () => { for (let i = 0; i < 40; i++) G.addText(G.player.x + i, G.player.y - i, "-" + (30 + i), "#ffd166", 1.6, 28); for (let i = 0; i < 30; i++) G.spawnParts(G.player.x, G.player.y, 3, "#fff", 100, 3); for (let i = 0; i < 12; i++) G.eprojs.push({ x: i * 10, y: 0, vx: 100, vy: 0, dmg: 1, life: 5, r: 8, kind: "bone", boss: true }); G.hazards.push({ kind: "slam", x: 0, y: 0, r: 100, t: 0.2, delay: 0.65, life: 0.35, dmg: 1, sparks: 0, hit: false }); };

// 1) plain death with every transient effect alive → results must be clean
{
  G.startRun("normal", "rookie"); G.time = 120; dirty();
  const before = leftovers(); ok(before.texts >= 40 && before.eprojs === 12 && before.hazards === 1, "fixture: effects alive before death");
  G.hurtPlayer(1e9); ok(G.state === "dying", "lethal hit enters dying");
  let n = 0; while (G.state === "dying" && n < 600) { G.step(1 / 60); n++; }
  ok(G.state === "results", "dying animation ends in results");
  const after = leftovers(); ok(Object.values(after).every((v) => v === 0), "results: no frozen texts/parts/projectiles/hazards behind the panel " + JSON.stringify(after));
}
// 2) death on the same frame as a level-up → dying must win over the level-up cards, then results must be clean
{
  G.startRun("normal", "rookie"); G.time = 120; dirty();
  G.pendingLevels = 1; // a level-up is waiting to open at the end of this very frame
  G.hurtPlayer(1e9); ok(G.state === "dying", "lethal hit enters dying (level-up pending)");
  G.step(1 / 60); // the frame that would have opened the cards
  ok(G.state === "dying", "death wins the frame: level-up cards do not open over the corpse (state=" + G.state + ")");
  let n = 0; while (G.state === "dying" && n < 600) { G.step(1 / 60); n++; }
  ok(G.state === "results", "…and the run ends in results");
  const after = leftovers(); ok(Object.values(after).every((v) => v === 0), "results clean after death-with-pending-level-up " + JSON.stringify(after));
}
// 3) dawn → results is clean too
{
  G.startRun("normal", "rookie"); G.time = 599.9; dirty();
  let k = 0; while (G.state === "playing" && k < 600) { if (G.state === "levelup") { G.pickOption(G.currentOptions[0]); continue; } G.step(1 / 60); k++; }
  ok(G.state === "dawn", "reaching RUN_LENGTH enters dawn (state=" + G.state + ")");
  G.finishRun(true); ok(G.state === "results", "dawn → results");
  const after = leftovers(); ok(Object.values(after).every((v) => v === 0), "results clean after dawn " + JSON.stringify(after));
}
console.log(fails.length ? "DEATH SCREEN: FAILED\n  " + fails.join("\n  ") : "DEATH SCREEN: all checks passed (results screen is clean, death beats level-up)");
process.exit(fails.length ? 1 : 0);
