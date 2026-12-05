/* Headless simulation harness: runs game.js logic without a browser.
   Usage: node tests/sim.js
   - Run A: immortal bot → exercises every wave/event/boss up to dawn + endless.
   - Run B: naive kiting bot → shows where a first-time player roughly dies. */
"use strict";
const fs = require("fs"), path = require("path");

// ---- minimal browser stubs -------------------------------------------------
global.window = global;
global.localStorage = { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); }, removeItem(k) { delete this._d[k]; } };
global.performance = global.performance || { now: () => Date.now() };
global.document = { createElement: () => ({}), addEventListener() {}, getElementById: () => null, querySelectorAll: () => [] };
global.location = { search: "", hostname: "localhost", referrer: "" };

const load = (f) => (0, eval)(fs.readFileSync(path.join(__dirname, "..", "game", "js", f), "utf8"));
["config.js", "rng.js", "sdk.js", "audio.js", "save.js", "director.js", "game.js"].forEach(load);

const OMR = global.OMR, C = OMR.CONFIG, G = OMR.Game;
const ORIG = { hurtPlayer: G.hurtPlayer, speed: C.PLAYER.speed };
// no-op collaborators
// "Sensible human" picker: evolution > upgrade owned weapon > new weapon > passive (with some noise)
const rank = (o) => (o.kind === "evo" ? 0 : o.kind === "weapon" ? (G.hasWeapon(o.id) ? 1 : 2) : 3) + Math.random() * 0.9;
OMR.UI = { banner() {}, toast() {}, showLevelUp(opts) { G.pickOption(opts.slice().sort((a, b) => rank(a) - rank(b))[0]); }, hideLevelUp() {}, showChest() {}, showResults() {}, showDawn() {}, onRunStart() {}, updateBuildBar() {}, hideAll() {} };
OMR.SDK = { gameplayStart() {}, gameplayStop() {}, happytime() {}, midgame: async () => false, rewarded: async () => false, ready: false };
OMR.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} };
OMR.Audio = Object.assign(OMR.Audio || {}, { play() {}, setIntensity() {} });

// ---- data consistency checks ----------------------------------------------
const problems = [];
for (const id in OMR.WEAPONS) { const w = OMR.WEAPONS[id]; if (!w.evo || !OMR.EVOLUTIONS[w.evo.id]) problems.push(`weapon ${id}: missing evolution`); else { if (!OMR.PASSIVES[w.evo.with]) problems.push(`weapon ${id}: evo passive ${w.evo.with} unknown`); if (w.levels.length !== w.maxLevel - 1) problems.push(`weapon ${id}: levels length ${w.levels.length} != maxLevel-1`); } }
for (const id in OMR.EVOLUTIONS) { const e = OMR.EVOLUTIONS[id]; if (!OMR.WEAPONS[e.from]) problems.push(`evo ${id}: from ${e.from} unknown`); }
for (const ev of OMR.EVENTS) if (!OMR.ENEMIES[ev.enemy]) problems.push(`event @${ev.t}: enemy ${ev.enemy} unknown`);
for (const ph of OMR.WAVES) for (const s of ph.spawn) if (!OMR.ENEMIES[s.type]) problems.push(`wave: enemy ${s.type} unknown`);
for (const id in OMR.CHARACTERS) if (!OMR.WEAPONS[OMR.CHARACTERS[id].weapon]) problems.push(`char ${id}: weapon unknown`);
// ---- hero system validation --------------------------------------------------
{
  const RAR = OMR.RARITY, seen = new Set();
  for (const id of OMR.CHAR_ORDER) {
    const ch = OMR.CHARACTERS[id]; if (!ch) { problems.push(`CHAR_ORDER lists unknown hero ${id}`); continue; }
    if (ch.id !== id) problems.push(`hero ${id}: id mismatch (${ch.id})`);
    if (!RAR[ch.rarity]) problems.push(`hero ${id}: rarity ${ch.rarity} unknown`);
    if (ch.req && !OMR.REQ[ch.req]) problems.push(`hero ${id}: req ${ch.req} unknown`);
    if (ch.rarity === "legendary" && ch.cost !== 0) problems.push(`hero ${id}: legendary must cost 0`);
    if (ch.rarity !== "legendary" && !(ch.cost >= 0)) problems.push(`hero ${id}: non-legendary must have a price`);
    for (const k of ["name", "tagline", "desc", "weapon", "rarity", "cost", "perks", "mods", "look"]) if (ch[k] === undefined) problems.push(`hero ${id}: missing ${k}`);
    const L = ch.look;
    if (!["tunic", "robe", "armor", "coat", "slime"].includes(L.style)) problems.push(`hero ${id}: style ${L.style}`);
    if (L.hat && !["bandana", "hood", "wizard", "helmet", "horns", "tophat", "antenna", "goggles", "halo", "crown", null].includes(L.hat)) problems.push(`hero ${id}: hat ${L.hat}`);
    if (L.item && !["sword", "bow", "staff", "bomb", "shield", "dice", "wrench", "book", "scythe", "ember", "none"].includes(L.item)) problems.push(`hero ${id}: item ${L.item}`);
    for (const k in ch.mods) if (!["speedMul", "hpMul", "cdMul", "areaMul", "dmgMul", "luck", "xpMul", "armor"].includes(k)) problems.push(`hero ${id}: unknown mod ${k}`);
    for (const c of [L.skin, L.body, L.body2, L.accent, L.hatColor, L.hair, L.cape, L.wings, L.aura, L.trail, L.eyesColor].filter(Boolean)) if (!/^#[0-9a-fA-F]{6}$/.test(c)) problems.push(`hero ${id}: bad color ${c}`);
  }
  const free = OMR.CHAR_ORDER.filter((id) => OMR.CHARACTERS[id].cost === 0 && !OMR.CHARACTERS[id].req);
  if (free.length !== 1 || free[0] !== "rookie") problems.push(`expected exactly one free hero (rookie), got ${free.join(",")}`);
  for (const id of OMR.CHAR_ORDER) seen.add(id); for (const id in OMR.CHARACTERS) if (!seen.has(id)) problems.push(`hero ${id} missing from CHAR_ORDER`);
  console.log(`heroes: ${OMR.CHAR_ORDER.length} (${["common", "rare", "epic", "legendary"].map((r) => `${r}=${OMR.CHAR_ORDER.filter((id) => OMR.CHARACTERS[id].rarity === r).length}`).join(", ")})`);
  // migration: a v1 save with old ids must land on the new roster and auto-grant earned legendaries
  const fake = OMR.Save.defaults(); fake.v = 1; fake.char = "mage"; fake.unlocked = ["knight", "mage", "ranger", "tank"]; fake.best = { time: 612, kills: 900, level: 24, dawn: true }; fake.totals.bosses = 4;
  const mig = OMR.Save.migrate(JSON.parse(JSON.stringify(fake)));
  if (mig.char !== "acolyte") problems.push(`migrate: mage→${mig.char} (expected acolyte)`);
  for (const id of ["rookie", "knight", "acolyte", "scout", "warden"]) if (!mig.unlocked.includes(id)) problems.push(`migrate: ${id} not unlocked`);
  if (!mig.unlocked.includes("dawnbringer")) problems.push("migrate: dawnbringer not auto-granted with best.dawn=true");
  if (mig.unlocked.includes("reaper")) problems.push("migrate: reaper (1800 coins) wrongly auto-granted");
  if (!mig.unlocked.includes("slimeking") && false) problems.push(""); // (bosses10 feat not met at 4 — expected locked)
  console.log(`migrate: v1 knight/mage/ranger/tank → ${mig.unlocked.join(",")} | char=${mig.char}`);
}
for (const a of OMR.ACHIEVEMENTS) if (a.unlock && !OMR.CHARACTERS[a.unlock]) problems.push(`ach ${a.id}: unlock ${a.unlock} unknown`);
for (const k in OMR.ENEMIES) if (!["slime", "bat", "skull", "spitter", "brute", "ghost", "death"].includes(OMR.ENEMIES[k].shape)) problems.push(`enemy ${k}: shape ${OMR.ENEMIES[k].shape} not renderable`);
console.log(problems.length ? "DATA PROBLEMS:\n  " + problems.join("\n  ") : "data check: OK");

// ---- simulation -------------------------------------------------------------
let START_HP = 0, START_W = null;
function simulate(label, { immortal, seconds, mode, bot, hero, quiet }) {
  OMR.Save.load();
  if (hero) { OMR.Save.data.unlocked = Array.from(new Set(OMR.Save.data.unlocked.concat(hero))); OMR.Save.data.char = hero; }
  G.startRun(mode || "normal", hero || "rookie");
  START_HP = G.player.maxHp; START_W = G.weapons[0] && G.weapons[0].id;
  if (immortal) G.hurtPlayer = () => {};
  if (bot === "slow") C.PLAYER.speed = ORIG.speed * 0.6;
  const dt = C.STEP, steps = Math.round(seconds / dt);
  let maxEnemies = 0, maxProjs = 0, firstLevel = null, firstKill = null, evos = [], t0 = Date.now(), minHp = 1e9;
  for (let i = 0; i < steps; i++) {
    const t = i * dt;
    // bot profiles: "smart" = flees swarms, collects gems; "circle" = fixed-circle kiter; "slow" = 60% speed; "still" = AFK
    const p = G.player;
    if (bot === "still") { OMR.Input.dx = 0; OMR.Input.dy = 0; }
    else if (bot === "smart") {
      let rx = 0, ry = 0, threat = 0;
      for (const e of G.enemies) { const dx = p.x - e.x, dy = p.y - e.y; const d = Math.hypot(dx, dy) || 1; if (d < 190 + e.r) { rx += dx / (d * d) * 100; ry += dy / (d * d) * 100; threat++; } }
      if (threat > 0) { const l = Math.hypot(rx, ry) || 1; OMR.Input.dx = rx / l; OMR.Input.dy = ry / l; }
      else {
        let g = null, gd = 1e9; for (const gm of G.gems) { const d = Math.hypot(gm.x - p.x, gm.y - p.y); if (d < gd) { gd = d; g = gm; } }
        if (g) { const d = Math.hypot(g.x - p.x, g.y - p.y) || 1; OMR.Input.dx = (g.x - p.x) / d; OMR.Input.dy = (g.y - p.y) / d; }
        else { OMR.Input.dx = Math.cos(t * 0.5); OMR.Input.dy = Math.sin(t * 0.5); }
      }
    }
    else { const dir = Math.floor(t / 20) % 2 ? 1 : -1; OMR.Input.dx = Math.cos(t * 0.9) * dir; OMR.Input.dy = Math.sin(t * 0.9) * dir; }
    minHp = Math.min(minHp, G.player.hp);
    G.step(dt);
    maxEnemies = Math.max(maxEnemies, G.enemies.length); maxProjs = Math.max(maxProjs, G.projs.length);
    if (firstLevel === null && G.level > 1) firstLevel = G.time;
    if (firstKill === null && G.kills > 0) firstKill = G.time;
    for (const w of G.weapons) if (OMR.EVOLUTIONS[w.id] && !evos.includes(w.id)) evos.push(w.id);
    if (G.state === "dawn") { G.continueEndless(); }
    if (G.state === "results") break;
    if (G.state === "idle") break;
  }
  G.hurtPlayer = ORIG.hurtPlayer; C.PLAYER.speed = ORIG.speed;
  const ms = Date.now() - t0;
  const r = G.lastResult || {};
  if (!quiet) {
  console.log(`\n[${label}] state=${G.state} time=${C.fmtTime(G.time)} kills=${G.kills} level=${G.level} hp=${G.player.hp | 0}/${G.player.maxHp}`);
  console.log(`   weapons: ${G.weapons.map((w) => `${w.id}${OMR.EVOLUTIONS[w.id] ? "(✨)" : " L" + w.level}`).join(", ")}`);
  console.log(`   passives: ${Object.entries(G.passives).map(([k, v]) => `${k}${v}`).join(", ") || "-"}`);
  console.log(`   firstKill=${firstKill?.toFixed(1)}s firstLevelUp=${firstLevel?.toFixed(1)}s peakEnemies=${maxEnemies} peakProjs=${maxProjs} bosses=${G.bossKills} chests=${G.chestsOpened} minHp=${minHp | 0}`);
  console.log(`   sim cost: ${(ms / 1000).toFixed(1)}s for ${steps} steps (${(ms / steps).toFixed(3)} ms/step)${r.coins !== undefined ? ` | runCoins=${r.coins} ach=${(r.ach || []).map((a) => a.id).join(",")}` : ""}`);
  }
  return G;
}

try {
  if (process.env.HERO_SWEEP) {
    console.log("=== HERO SWEEP (3 mortal circle runs each) ===");
    for (const id of (process.env.HERO_SWEEP === "1" ? OMR.CHAR_ORDER.join(",") : process.env.HERO_SWEEP).split(",")) {
      const ts = []; for (let i = 0; i < 3; i++) { simulate(`sweep:${id}#${i}`, { immortal: false, seconds: 610, bot: "circle", hero: id, quiet: true }); ts.push(G.time); }
      const avg = ts.reduce((a, b) => a + b, 0) / ts.length;
      console.log(`  ${id.padEnd(12)} avg=${C.fmtTime(avg)}  runs=[${ts.map((t) => C.fmtTime(t)).join(", ")}]  start=${OMR.CHARACTERS[id].weapon}`);
    }
    process.exit(0);
  }
  simulate("IMMORTAL circle", { immortal: true, seconds: 660, bot: "circle" });
  for (let i = 0; i < 2; i++) simulate(`MORTAL circle #${i + 1}`, { immortal: false, seconds: 610, bot: "circle" });
  simulate("MORTAL still  (AFK)", { immortal: false, seconds: 610, bot: "still" });
  // One mortal run per hero (circle bot, no meta) — sanity check that every hero's perks & starting weapon work and none crash
  console.log("\n=== PER-HERO (mortal circle, no meta) ===");
  const heroRows = [];
  const base = (id) => { const m = OMR.CHARACTERS[id].mods; return `spd×${(m.speedMul || 1).toFixed(2)} hp×${(m.hpMul || 1).toFixed(2)}`; };
  for (const id of OMR.CHAR_ORDER) { const G0 = simulate(`hero:${id}`, { immortal: false, seconds: 610, bot: "circle", hero: id, quiet: true }); heroRows.push({ id, time: G0.time, level: G0.level, kills: G0.kills, startHp: START_HP, base: base(id), w0: START_W, heroes: G0.lastResult && G0.lastResult.heroes }); }
  for (const r of heroRows) console.log(`  ${r.id.padEnd(12)} ${C.fmtTime(r.time)} Lv${String(r.level).padStart(2)} kills=${String(r.kills).padStart(4)} startHp=${r.startHp} ${r.base} start=${r.w0}${r.heroes && r.heroes.granted.length ? " 👑" + r.heroes.granted.map((h) => h.id).join(",") : ""}`);
  const bad = heroRows.filter((r) => r.w0 !== OMR.CHARACTERS[r.id].weapon); if (bad.length) console.log("  !! STARTING WEAPON MISMATCH:", bad.map((r) => `${r.id}→${r.w0}`).join(", "));
  const badHp = heroRows.filter((r) => r.startHp !== Math.round(C.PLAYER.hp * (OMR.CHARACTERS[r.id].mods.hpMul || 1))); if (badHp.length) console.log("  !! START HP MISMATCH:", badHp.map((r) => `${r.id}→${r.startHp}`).join(", "));
  // With a fully bought meta (simulates a returning player): every upgrade maxed
  // simulate() reloads from localStorage, so persist the meta there (then clear it again)
  const savedRaw = localStorage.getItem("omr_save_v1");
  OMR.Save.data.upgrades = { might: 5, haste: 5, vitality: 5, speed: 5, area: 5, magnet: 5, growth: 5, luck: 5, armor: 3, revival: 1 };
  OMR.Save.save();
  const metaG = simulate("MORTAL circle + FULL META #1", { immortal: false, seconds: 610, bot: "circle" });
  console.log(`   (meta check: startHp=${metaG.player.maxHp} — expect 140 with vitality 5; hpMul applies on top)`);
  simulate("MORTAL circle + FULL META #2", { immortal: false, seconds: 610, bot: "circle" });
  if (savedRaw === null) localStorage.removeItem("omr_save_v1"); else localStorage.setItem("omr_save_v1", savedRaw);
} catch (e) { console.error("SIM CRASH:", e && e.stack || e); process.exit(1);}
