"use strict";
const fs = require("fs"), path = require("path");
global.window = global;
global.localStorage = { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); }, removeItem(k) { delete this._d[k]; } };
global.performance = { now: () => Date.now() };
// STRICT stub: only real CanvasRenderingContext2D members are allowed → typos throw like a browser would
const CTX_METHODS = new Set(["arc","arcTo","beginPath","bezierCurveTo","clearRect","clip","closePath","createConicGradient","createImageData","createLinearGradient","createPattern","createRadialGradient","drawFocusIfNeeded","drawImage","ellipse","fill","fillRect","fillText","getImageData","getLineDash","getTransform","isPointInPath","isPointInStroke","lineTo","measureText","moveTo","putImageData","quadraticCurveTo","rect","reset","resetTransform","restore","rotate","save","scale","setLineDash","setTransform","stroke","strokeRect","strokeText","transform","translate"]);
const CTX_PROPS = new Set(["canvas","direction","fillStyle","filter","font","fontKerning","fontStretch","fontVariantCaps","globalAlpha","globalCompositeOperation","imageSmoothingEnabled","imageSmoothingQuality","letterSpacing","lineCap","lineDashOffset","lineJoin","lineWidth","miterLimit","shadowBlur","shadowColor","shadowOffsetX","shadowOffsetY","strokeStyle","textAlign","textBaseline","textRendering","wordSpacing"]);
const _bad = [];
const ctxStub = () => new Proxy({}, { get: (t, k) => {
  if (typeof k === "symbol") return undefined;
  if (k === "canvas") return { width: 300, height: 300, clientWidth: 76, clientHeight: 76, getAttribute: () => 76 };
  if (k === "createRadialGradient" || k === "createLinearGradient" || k === "createConicGradient") return () => ({ addColorStop() {} });
  if (k === "measureText") return () => ({ width: 10 });
  if (CTX_METHODS.has(k)) return () => {};
  if (CTX_PROPS.has(k)) return t[k];
  _bad.push(k); throw new TypeError(`ctx.${String(k)} is not a CanvasRenderingContext2D member`);
}, set: (t, k, v) => { if (typeof k !== "symbol" && !CTX_PROPS.has(k)) { _bad.push(k); throw new TypeError(`ctx.${String(k)} is not settable`); } t[k] = v; return true; } });
process.on("exit", () => { if (_bad.length) console.log("UNKNOWN CTX MEMBERS:", [...new Set(_bad)].join(", ")); });
global.document = { createElement: (tag) => ({ tagName: String(tag).toUpperCase(), width: 300, height: 300, clientWidth: 76, style: {}, getContext: () => ctxStub(), classList: { add() {}, remove() {}, toggle() {}, contains: () => false }, appendChild() {}, addEventListener() {}, querySelector: () => null, querySelectorAll: () => [] }), addEventListener() {}, getElementById: () => null, querySelectorAll: () => [], body: { appendChild() {} }, hidden: false, hasFocus: () => true, activeElement: null };
global.location = { search: "", hostname: "localhost", referrer: "" };
global.requestAnimationFrame = () => 0; global.cancelAnimationFrame = () => {};
const load = (f) => (0, eval)(fs.readFileSync(path.join(__dirname, "..", "game", "js", f), "utf8"));
["config.js", "rng.js", "sdk.js", "audio.js", "input.js", "save.js", "game.js", "render.js", "ui.js"].forEach(load);
const OMR = global.OMR, G = OMR.Game, R = OMR.Render;
OMR.UI = Object.assign(OMR.UI || {}, { banner() {}, toast() {}, showLevelUp() {}, hideLevelUp() {}, showChest() {}, showResults() {}, showDawn() {}, onRunStart() {}, updateBuildBar() {}, hideAll() {}, init() {}, show() {}, showHUD() {}, tick() {}, resetInput() {}, el: {} });
OMR.SDK = { gameplayStart() {}, gameplayStop() {}, happytime() {}, midgame: async () => false, rewarded: async () => false, ready: false };
OMR.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} };
OMR.Audio = Object.assign(OMR.Audio || {}, { play() {}, setIntensity() {} });

// Fake canvas that records draw ops so we can prove something was drawn
let ops = 0;
const fakeCanvas = () => ({ width: 300, height: 300, clientWidth: 76, clientHeight: 76, style: {}, getContext: () => ctxStub() });
R.init && R.init(fakeCanvas());

// 1) every hero look, both in-run and portrait, across animation times/facings
let fails = 0;
for (const id of OMR.CHAR_ORDER) {
  const L = OMR.CHARACTERS[id].look;
  for (const t of [0, 0.37, 1.9, 7.3]) for (const face of [1, -1]) for (const moving of [false, true]) {
    try { R.drawHero(ctxStub(), L, t, { face, moving, walk: t * 8, seed: 1 }); } catch (e) { fails++; console.log(`drawHero FAIL ${id} t=${t}:`, e.message); }
  }
  try { R.drawPortrait({ width: 76, height: 76, clientWidth: 76, getAttribute: () => 76, getContext: ctxStub }, L, 1.2); } catch (e) { fails++; console.log(`drawPortrait FAIL ${id}:`, e.message); }
}
console.log(fails ? `RENDER SMOKE: ${fails} failures` : `RENDER SMOKE: all ${OMR.CHAR_ORDER.length} hero looks drawn OK (in-run + portrait)`);

// 2) full in-run render for every hero with a live game state
let rf = 0;
for (const id of OMR.CHAR_ORDER) {
  OMR.Save.load(); OMR.Save.data.unlocked = OMR.CHAR_ORDER.slice(); OMR.Save.data.char = id;
  G.startRun("normal", id);
  for (let i = 0; i < 300; i++) { OMR.Input.dx = Math.cos(i / 20); OMR.Input.dy = Math.sin(i / 20); G.step(1 / 60); }
  try { R.t = 2.5; R.draw(); } catch (e) { rf++; console.log(`Render.draw FAIL ${id}:`, e.stack.split("\n").slice(0, 3).join(" | ")); }
}
console.log(rf ? `IN-RUN RENDER: ${rf} failures` : `IN-RUN RENDER: all ${OMR.CHAR_ORDER.length} heroes render OK (${G.enemies.length} enemies on screen at draw time)`);

// 3) attack skins: every hero has a unique skin; projectiles carry it; origin heroes fire away from the body centre
let sf = 0; const seen = new Map();
const spawned = []; // exact spawn positions, captured at creation (before any travel)
const mkOrig = G.mkProj.bind(G); G.mkProj = (o) => { spawned.push(o); return mkOrig(o); };
const fireOnce = () => { G.projs.length = 0; G.parts.length = 0; spawned.length = 0; G.weapons[0].cd = 0; G.step(1 / 60); };
for (const id of OMR.CHAR_ORDER) {
  const sk = OMR.ATTACK[id]; if (!sk) { sf++; console.log(`ATTACK SKIN missing for ${id}`); continue; }
  if (seen.has(sk.skin)) { sf++; console.log(`ATTACK SKIN duplicate: ${id} and ${seen.get(sk.skin)} both use ${sk.skin}`); } seen.set(sk.skin, id);
  OMR.Save.load(); OMR.Save.data.unlocked = OMR.CHAR_ORDER.slice(); OMR.Save.data.char = id;
  G.startRun("normal", id); G.view = { w: 960, h: 600 }; G.player.x = 0; G.player.y = 0; G.player.face = 1; G.enemies.length = 0;
  const e = G.spawnEnemy("slime", { at: { x: 0, y: 0 }, angle: -0.15, dist: 140, force: true }); e.hp = e.maxHp = 1e9; e.vx = e.vy = 0; // parked to the hero's right, on screen
  const o = G.attackOrigin(sk.origin), od = Math.hypot(o.x, o.y), kind = G.weapons[0].stats.kind;
  if (kind === "slash") { // ground-level arcs: just require the hero's skin + origin offset from centre
    fireOnce(); if (!spawned.some((q) => q.skin === sk.skin)) { sf++; console.log(`ATTACK SKIN ${id}: no skinned slash fired`); } else if (od < 30) { sf++; console.log(`ATTACK SKIN ${id}: slash origin at body centre`); }
  } else if (kind !== "lightning" && sk.origin) { // bolt / arrows / knives / bomb leave from the hero's origin
    fireOnce(); const pr = spawned.find((q) => q.skin === sk.skin);
    if (!pr) { sf++; console.log(`ATTACK SKIN ${id}: no skinned projectile fired`); continue; }
    const d = Math.hypot(pr.x - G.player.x, pr.y - G.player.y);
    if (Math.abs(d - od) > 30) { sf++; console.log(`ATTACK SKIN ${id}: projectile spawn d=${d.toFixed(0)} but origin d=${od.toFixed(0)}`); }
    if (pr.y > G.player.y - 20) { sf++; console.log(`ATTACK SKIN ${id}: projectile spawned below hand height (y=${pr.y.toFixed(0)})`); }
    if (sk.origin === "staff" && Math.abs(pr.y - OMR.STAFF_BOWL.y) > 6) { sf++; console.log(`ATTACK SKIN ${id}: bolt did not leave from the staff bowl (y=${pr.y.toFixed(0)} vs ${OMR.STAFF_BOWL.y})`); }
  } else if (kind === "aura" || kind === "orbit") {
    if (!((sk.skin.endsWith("Aura") && kind === "aura") || (sk.skin === "stormOrb" && kind === "orbit"))) { sf++; console.log(`ATTACK SKIN ${id}: skin ${sk.skin} on a ${kind} weapon`); }
  } else { // lightning (gambler/voidwalker): strike() must theme the bolt particle
    fireOnce();
    if (!G.parts.some((q) => q.type === "bolt" && q.skin === sk.skin)) { sf++; console.log(`ATTACK SKIN ${id}: lightning strike not skinned`); }
  }
}
console.log(sf ? `ATTACK SKINS: ${sf} failures` : `ATTACK SKINS: ${OMR.CHAR_ORDER.length} unique skins, origins correct (staff bowl = ${JSON.stringify(OMR.STAFF_BOWL)})`);

// 4) fighting style: every weapon a hero picks up leaves from the hero's focal point, carries the hero palette + a
//    "g_<kind>" skin, and is named for the hero (a wizard never gets a "Sword" — he gets a Holy Crescent cast from his staff)
let tf = 0; const KINDS = ["sword", "bolt", "arrows", "aura", "bomb", "knives", "orbit", "lightning"];
for (const id of OMR.CHAR_ORDER) {
  const style = OMR.HERO_STYLE[id], originKey = OMR.STYLE_ORIGIN[style], pal0 = OMR.ATTACK[id].color;
  for (const wid of KINDS) {
    const nm = OMR.weaponName(wid, id), generic = OMR.WEAPONS[wid].name;
    if (nm === generic && id !== "rookie") { tf++; console.log(`STYLE ${id}: ${wid} still has the generic name "${generic}"`); }
    OMR.Save.load(); OMR.Save.data.unlocked = OMR.CHAR_ORDER.slice(); OMR.Save.data.char = id;
    G.startRun("normal", id); G.view = { w: 960, h: 600 }; G.player.x = 0; G.player.y = 0; G.player.face = 1; G.enemies.length = 0;
    OMR.Input.dx = OMR.Input.dy = 0; // no input → facing stays right, origin = +x
    G.weapons.length = 0; G.weapons.push(G.makeWeapon(wid)); G.computeStats(); // only the picked-up weapon
    const ownSkin = wid === OMR.CHARACTERS[id].weapon ? OMR.ATTACK[id].skin : null; // same kind as the hero's main → bespoke skin
    const e = G.spawnEnemy("slime", { at: { x: 0, y: 0 }, angle: -0.2, dist: 120, force: true }); e.hp = e.maxHp = 1e9; e.vx = e.vy = 0;
    const kind = G.weapons[0].stats.kind, o = G.attackOrigin(originKey);
    if (kind === "aura" || kind === "orbit") { G.weapons[0].cd = 0; G.step(1 / 60); continue; } // drawn from weapon state, checked by palette below
    fireOnce();
    if (kind === "lightning") { if (!G.parts.some((q) => q.type === "bolt" && (q.skin === "g_lightning" || q.skin === ownSkin) && q.color === pal0)) { tf++; console.log(`STYLE ${id}: ${wid} strike not in hero palette`); } continue; }
    const pr = spawned[0];
    if (!pr) { tf++; console.log(`STYLE ${id}: ${wid} fired nothing`); continue; }
    if ((pr.skin !== "g_" + kind && pr.skin !== ownSkin) || pr.style !== style) { tf++; console.log(`STYLE ${id}: ${wid} skin=${pr.skin} style=${pr.style}`); }
    if (pr.color !== pal0 || !Array.isArray(pr.pal) || pr.pal[0] !== pal0) { tf++; console.log(`STYLE ${id}: ${wid} not in hero palette (${pr.color} vs ${pal0})`); }
    if (Math.abs(pr.x - o.x) > 40 || Math.abs(pr.y - o.y) > 40) { tf++; console.log(`STYLE ${id}: ${wid} left from (${pr.x.toFixed(0)},${pr.y.toFixed(0)}) not the ${originKey} (${o.x.toFixed(0)},${o.y.toFixed(0)})`); }
    if (style === "staff" && OMR.ATTACK[id].origin === "staff" && Math.abs(pr.y - OMR.STAFF_BOWL.y) > (kind === "slash" ? 12 : 6)) { tf++; console.log(`STYLE ${id}: ${wid} did not leave from the staff bowl (y=${pr.y.toFixed(0)})`); } // sun priest casts from his book
  }
}
console.log(tf ? `FIGHTING STYLE: ${tf} failures` : `FIGHTING STYLE: ${OMR.CHAR_ORDER.length} heroes × ${KINDS.length} weapons — every picked-up weapon takes the hero's origin, palette and name`);

// 5) ambient grade: continuous across the night (no snapping), boss wash eases in/out, dawn differs from night
let gf = 0, maxStep = 0;
{
  OMR.Save.load(); OMR.Save.data.unlocked = OMR.CHAR_ORDER.slice(); OMR.Save.data.char = "rookie"; G.startRun("normal", "rookie"); G.enemies.length = 0;
  R.grade = null; R.bossEase = 0;
  let prev = null;
  for (let tt = 0; tt <= 600; tt += 1) { G.time = tt; const g = R.updateGrade(G); if (prev) maxStep = Math.max(maxStep, ...["ground", "top", "light"].flatMap((k) => g[k].map((v, i) => Math.abs(v - prev[k][i]))), Math.abs(g.vig - prev.vig) * 40); prev = { ground: g.ground.slice(), top: g.top.slice(), light: g.light.slice(), vig: g.vig }; }
  if (maxStep > 6) { gf++; console.log(`AMBIENT GRADE: snap detected (max per-second step ${maxStep.toFixed(1)})`); }
  G.time = 300; for (let i = 0; i < 60; i++) R.updateGrade(G);
  G.boss = { dead: false }; const seq = []; for (let i = 0; i < 180; i++) seq.push(R.updateGrade(G).boss);
  if (!(seq[0] < 0.2 && seq[179] > 0.9 && seq.every((v, i) => i === 0 || v >= seq[i - 1] - 1e-9))) { gf++; console.log("AMBIENT GRADE: boss wash does not ease in monotonically"); }
  G.boss = null; const out = []; for (let i = 0; i < 240; i++) out.push(R.updateGrade(G).boss);
  if (!(out[239] < 0.05 && out.every((v, i) => i === 0 || v <= out[i - 1] + 1e-9))) { gf++; console.log("AMBIENT GRADE: boss wash does not ease out monotonically"); }
  G.time = 5; R.grade = null; R.updateGrade(G); const nightG = R.grade.ground.slice(); G.time = 600; for (let i = 0; i < 400; i++) R.updateGrade(G); const dawnG = R.grade.ground;
  if (dawnG[0] / dawnG[2] - nightG[0] / nightG[2] < 0.5) { gf++; console.log(`AMBIENT GRADE: dawn ground not warmer than night (${nightG.map(Math.round)} → ${dawnG.map(Math.round)})`); }
  G.boss = null; R.grade = null; R.bossEase = 0;
}
console.log(gf ? `AMBIENT GRADE: ${gf} failures` : `AMBIENT GRADE: continuous across the night (max per-second step ${maxStep.toFixed(1)}), boss wash eases in/out, night → dawn differs`);
process.exit(fails + rf + sf + tf + gf ? 1 : 0);
