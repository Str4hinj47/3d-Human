"use strict";
const fs = require("fs"), path = require("path");
global.window = global;
global.localStorage = { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); }, removeItem(k) { delete this._d[k]; } };
global.performance = { now: () => Date.now() };
// STRICT stub: only real CanvasRenderingContext2D members are allowed → typos throw like a browser would
const CTX_METHODS = new Set(["arc","arcTo","beginPath","bezierCurveTo","clearRect","clip","closePath","createConicGradient","createImageData","createLinearGradient","createPattern","createRadialGradient","drawFocusIfNeeded","drawImage","ellipse","fill","fillRect","fillText","getImageData","getLineDash","getTransform","isPointInPath","isPointInStroke","lineTo","measureText","moveTo","putImageData","quadraticCurveTo","rect","reset","resetTransform","restore","rotate","save","scale","setLineDash","setTransform","stroke","strokeRect","strokeText","transform","translate"]);
const CTX_PROPS = new Set(["canvas","direction","fillStyle","filter","font","fontKerning","fontStretch","fontVariantCaps","globalAlpha","globalCompositeOperation","imageSmoothingEnabled","imageSmoothingQuality","letterSpacing","lineCap","lineDashOffset","lineJoin","lineWidth","miterLimit","shadowBlur","shadowColor","shadowOffsetX","shadowOffsetY","strokeStyle","textAlign","textBaseline","textRendering","wordSpacing"]);
const _bad = []; let ops = 0, ctxDepth = 0; // ops = fill/stroke calls made through the stub (proves a drawer actually paints); ctxDepth = open save()s (a drawer must not leak a transform)
const ctxStub = () => new Proxy({}, { get: (t, k) => {
  if (k === "fill" || k === "stroke") return () => { ops++; };
  if (k === "save") return () => { ctxDepth++; };
  if (k === "restore") return () => { ctxDepth--; };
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
["config.js", "rng.js", "sdk.js", "audio.js", "input.js", "save.js", "director.js", "game.js", "render.js", "ui.js"].forEach(load);
const OMR = global.OMR, G = OMR.Game, R = OMR.Render;
OMR.UI = Object.assign(OMR.UI || {}, { banner() {}, toast() {}, showLevelUp() {}, hideLevelUp() {}, showChest() {}, showResults() {}, showDawn() {}, onRunStart() {}, updateBuildBar() {}, hideAll() {}, init() {}, show() {}, showHUD() {}, tick() {}, resetInput() {}, el: {} });
OMR.SDK = { gameplayStart() {}, gameplayStop() {}, happytime() {}, midgame: async () => false, rewarded: async () => false, ready: false };
OMR.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} };
OMR.Audio = Object.assign(OMR.Audio || {}, { play() {}, setIntensity() {} });

// Fake canvas that records draw ops so we can prove something was drawn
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
    const kind = G.weapons[0].stats.kind, kit = OMR.kitFor(id, G.weapons[0]), o = G.attackOrigin(originKey, G.weapons[0]); // hand for thrown/flung items, focal point otherwise
    if (!kit) { tf++; console.log(`STYLE ${id}: ${wid} has no kit entry`); }
    if (kind === "aura" || kind === "orbit") { G.weapons[0].cd = 0; G.step(1 / 60); continue; } // drawn from weapon state, checked by palette below
    fireOnce();
    if (kind === "lightning") { if (!G.parts.some((q) => q.type === "bolt" && (q.skin === "g_lightning" || q.skin === ownSkin) && q.color === pal0)) { tf++; console.log(`STYLE ${id}: ${wid} strike not in hero palette`); } continue; }
    const pr = spawned[0];
    if (!pr) { tf++; console.log(`STYLE ${id}: ${wid} fired nothing`); continue; }
    if ((pr.skin !== "g_" + kind && pr.skin !== ownSkin) || pr.style !== style) { tf++; console.log(`STYLE ${id}: ${wid} skin=${pr.skin} style=${pr.style}`); }
    if (pr.color !== pal0 || !Array.isArray(pr.pal) || pr.pal[0] !== pal0) { tf++; console.log(`STYLE ${id}: ${wid} not in hero palette (${pr.color} vs ${pal0})`); }
    if (Math.abs(pr.x - o.x) > 40 || Math.abs(pr.y - o.y) > 40) { tf++; console.log(`STYLE ${id}: ${wid} left from (${pr.x.toFixed(0)},${pr.y.toFixed(0)}) not the ${originKey} (${o.x.toFixed(0)},${o.y.toFixed(0)})`); }
    if (style === "staff" && OMR.ATTACK[id].origin === "staff" && kit && kit.item === "staff" && Math.abs(pr.y - OMR.STAFF_BOWL.y) > (kind === "slash" ? 12 : 6)) { tf++; console.log(`STYLE ${id}: ${wid} did not leave from the staff bowl (y=${pr.y.toFixed(0)})`); } // weapons cast through the staff leave from its bowl; an off-hand throw leaves from that hand
  }
}
console.log(tf ? `FIGHTING STYLE: ${tf} failures` : `FIGHTING STYLE: ${OMR.CHAR_ORDER.length} heroes × ${KINDS.length} weapons — every picked-up weapon takes the hero's origin, palette and name`);

// 4b) articulated heroes: every hero × weapon has a kit entry (what is held, which hand, which motion); both hands resolve;
//    thrown/flung items leave from the hand at release; the off-hand weapon only appears once picked up (pyromancer + sword → whip)
{
  let kf = 0; global.__kf = 0; const ANIMS = ["throw", "swing", "whip", "draw", "cast", "bash", "fling", "toss", "skyward", "idle"], ITEMS = ["none", "sword", "bow", "staff", "shield", "bomb", "scythe", "book", "dice", "wrench", "daggers", "cards", "wand", "flask", "rock", "javelin", "orb", "ember", "whip"];
  for (const id of OMR.CHAR_ORDER) for (const wid of KINDS) { const k = OMR.KIT[id][wid] || OMR.KIT_DEFAULT[wid]; if (!k) { kf++; console.log(`KIT ${id}: ${wid} has no kit`); continue; }
    if (!ITEMS.includes(k.item) || !ANIMS.includes(k.anim) || !["main", "off"].includes(k.hand)) { kf++; console.log(`KIT ${id}: ${wid} bad entry ${JSON.stringify(k)}`); } }
  // hand motion: every (anim, item) pair used by a kit produces a visible anticipation (hand far from rest) and returns to rest
  const pairs = new Set(); for (const hid in OMR.KIT) for (const wid in OMR.KIT[hid]) { const k = OMR.KIT[hid][wid]; if (k) pairs.add(k.anim + "/" + k.item); } for (const wid in OMR.KIT_DEFAULT) { const k = OMR.KIT_DEFAULT[wid]; if (k) pairs.add(k.anim + "/" + k.item); }
  for (const pair of pairs) { const [anim, item] = pair.split("/");
    const h = (since, cd) => ({ since, cd, cdT: 1, alt: 0, w: { cd } });
    const rest = OMR.Render.armPose("main", h(9, 0), item, anim, {}, 0, false, 0), ant = OMR.Render.armPose("main", h(0.95, 0.12), item, anim, {}, 0, false, 0), rel = OMR.Render.armPose("main", h(0.03, 1), item, anim, {}, 0, false, 0);
    if (![rest, ant, rel].every((a) => Number.isFinite(a.hx) && Number.isFinite(a.hy) && Number.isFinite(a.rot))) { kf++; console.log(`ARM ${anim}/${item}: non-finite pose`); }
    if (["throw", "swing", "whip", "fling", "toss", "skyward"].includes(anim) && Math.hypot(ant.hx - rest.hx, ant.hy - rest.hy) < 4) { kf++; console.log(`ARM ${anim}/${item}: no anticipation (hand stays at rest)`); }
    if (["draw", "cast", "bash"].includes(anim) && Math.hypot(ant.hx - rest.hx, ant.hy - rest.hy) + (ant.pull || 0) * 10 + Math.abs(ant.rot - rest.rot) * 10 < 1.5) { kf++; console.log(`ARM ${anim}/${item}: no wind-up before release`); }
    if (item === "bomb" && anim === "throw" && rel.show > 0.05) { kf++; console.log(`ARM throw/bomb: bomb still in hand at release`); }
    if (item === "bomb" && anim === "throw" && OMR.Render.armPose("main", h(0.2, 1), item, anim, {}, 0, false, 0).show > 0.05) { kf++; console.log(`ARM throw/bomb: hand never empties before the reload`); }
    if (item === "bomb" && anim === "throw" && OMR.Render.armPose("main", h(0.25, 1), item, anim, {}, 0, false, 0).hy < -21) { kf++; console.log(`ARM throw/bomb: hand does not dip to the belt pouch for the next bomb`); }
    if (item === "bomb" && anim === "throw" && OMR.Render.armPose("main", h(0.6, 1), item, anim, {}, 0, false, 0).show < 0.9) { kf++; console.log(`ARM throw/bomb: no new bomb pulled from the pouch`); }
  }
  // in-run: pyromancer with bomb only → no off-hand item; + sword → whip in the off hand, bombs leave from the throwing hand
  OMR.Save.load(); OMR.Save.data.unlocked = OMR.CHAR_ORDER.slice(); OMR.Save.data.char = "pyromancer";
  G.startRun("normal", "pyromancer"); G.view = { w: 960, h: 600 }; G.player.x = 0; G.player.y = 0; G.player.face = 1; G.enemies.length = 0; OMR.Input.dx = OMR.Input.dy = 0;
  G.weapons.length = 0; G.weapons.push(G.makeWeapon("bomb")); G.computeStats();
  if (G.offWeapon()) { kf++; console.log(`KIT pyromancer: off-hand weapon before any pickup (${G.offWeapon().id})`); }
  const e2 = G.spawnEnemy("slime", { at: { x: 0, y: 0 }, angle: -0.2, dist: 120, force: true }); e2.hp = e2.maxHp = 1e9; e2.vx = e2.vy = 0;
  spawned.length = 0; fireOnce(); const pr0 = spawned[0]; const rp = OMR.Render.releasePoint("bomb", "throw", true);
  if (!pr0 || Math.abs(pr0.x - rp[0]) > 8 || Math.abs(pr0.y - rp[1]) > 8) { kf++; console.log(`KIT pyromancer: bomb did not leave from the hand (${pr0 ? pr0.x.toFixed(0) + "," + pr0.y.toFixed(0) : "none"} vs ${rp[0].toFixed(0)},${rp[1].toFixed(0)})`); }
  if (!(G.hands.main.since < 0.05) || G.hands.main.w !== G.weapons[0]) { kf++; console.log(`KIT pyromancer: main hand did not start its motion on fire`); }
  G.weapons.push(G.makeWeapon("sword")); G.computeStats();
  const ow = G.offWeapon(); if (!ow || ow.id !== "sword") { kf++; console.log(`KIT pyromancer: sword pickup did not go to the off hand (${ow && ow.id})`); }
  const ok = OMR.kitFor("pyromancer", ow); if (!ok || ok.item !== "whip" || ok.anim !== "whip" || ok.hand !== "off") { kf++; console.log(`KIT pyromancer: off-hand kit is ${JSON.stringify(ok)}`); }
  for (let i = 0; i < 120; i++) G.step(1 / 60);
  if (!(G.hands.off.w)) { kf++; console.log(`KIT pyromancer: the whip hand never fired`); }
  // the swing goes where the damage goes: the hero turns to the target's side, the projectile leaves that way, and the
  // strike/lash follow the aim's vertical part (up target → higher cut end / leash angled up)
  {
    const strikeHy = (aim) => OMR.Render.armPose("main", { since: 0.16, cd: 1, cdT: 1, alt: 0, w: { cd: 1 }, aim }, "sword", "swing", {}, 0, false, 0).hy;
    if (!(strikeHy(-Math.PI / 2) < strikeHy(0) - 4 && strikeHy(0) < strikeHy(Math.PI / 2) - 4)) { kf++; console.log(`AIM: the cut does not follow the target up/down (${strikeHy(-Math.PI / 2)}, ${strikeHy(0)}, ${strikeHy(Math.PI / 2)})`); }
    const wtilt = (aim) => OMR.Render.armPose("off", { since: 0.03, cd: 1, cdT: 1, alt: 0, w: { cd: 1 }, aim }, "whip", "whip", {}, 0, false, 0).whip.tilt;
    if (!(wtilt(-Math.PI / 2) < -0.9 && wtilt(Math.PI / 2) > 0.9)) { kf++; console.log(`AIM: the whip lash does not follow the target up/down`); }
    for (const [hero, ids, wid] of [["knight", ["sword"], "sword"], ["pyromancer", ["bomb", "sword"], "sword"], ["reaper", ["knives"], "knives"], ["acolyte", ["bolt"], "bolt"], ["scout", ["arrows"], "arrows"], ["tinkerer", ["bomb"], "bomb"]]) {
      OMR.Save.load(); OMR.Save.data.unlocked = OMR.CHAR_ORDER.slice(); OMR.Save.data.char = hero; G.startRun("normal", hero); G.view = { w: 960, h: 600 }; G.player.x = 0; G.player.y = 0; G.enemies.length = 0; OMR.Input.dx = OMR.Input.dy = 0;
      G.weapons.length = 0; for (const id of ids) G.weapons.push(G.makeWeapon(id)); G.computeStats();
      for (const side of [-1, 1]) { // target on the left, then on the right
        G.enemies.length = 0; G.player.face = -side; G.faceHold = 0; G.projs.length = 0; spawned.length = 0; for (const w of G.weapons) w.cd = 0;
        const e = G.spawnEnemy("slime", { at: { x: 0, y: 0 }, angle: side < 0 ? Math.PI - 0.3 : 0.3, dist: 120, force: true }); e.hp = e.maxHp = 1e9; e.vx = e.vy = 0;
        for (let i = 0; i < 4; i++) G.step(1 / 60);
        const pr = spawned.find((q) => q.type !== "c") || G.projs.find((q) => q.vx === undefined || Math.hypot(q.vx, q.vy) > 0);
        if (G.player.face !== side) { kf++; console.log(`AIM ${hero}/${wid}: target on the ${side < 0 ? "left" : "right"} but the hero faces ${G.player.face}`); }
        if (!pr) { kf++; console.log(`AIM ${hero}/${wid}: nothing fired toward the ${side < 0 ? "left" : "right"}`); continue; }
        const goes = pr.vx !== undefined ? Math.sign(pr.vx) || 1 : Math.sign(pr.tx - G.player.x) || 1;
        if (goes !== side) { kf++; console.log(`AIM ${hero}/${wid}: the attack goes ${goes < 0 ? "left" : "right"} while the target is on the ${side < 0 ? "left" : "right"}`); }
      }
    }
  }
  global.__kf = kf; console.log(kf ? `ARTICULATED HEROES: ${kf} failures` : `ARTICULATED HEROES: ${OMR.CHAR_ORDER.length} heroes × ${KINDS.length} weapons have a kit; every motion anticipates → releases → reloads; thrown items leave from the hand; off-hand pickup works (pyromancer + sword → flaming whip)`);
}

// 4c) per-hero projectile kit: every hero has themed drawers for ALL eight weapon kinds (Render.HERO_KIT: orbit orbs,
//     daggers, arrows, sword swings, bolts, bombs, auras, lightning strikes) — each paints through the strict ctx stub,
//     and in-game every picked-up weapon (and every evolution) routes through the kit for every hero, so nobody falls back
//     to the generic ball / stick / arc. The ctx save/restore stack must balance after every draw call.
let hf = 0; const kitCalls = [];
const KINDS8 = ["orbit", "knife", "arrow", "slash", "bolt", "bomb", "aura", "strike"], DRAW_A = { orbit: 12, knife: 5, arrow: 6, slash: 80, bolt: 9, bomb: 10, aura: 72, strike: 60 };
{
  const origHeroProj = R.heroProj.bind(R); R.heroProj = (ctx, kind, hero) => { const r = origHeroProj(ctx, kind, hero, DRAW_A[kind], 1.3, { c1: "#ffffff", c2: "#ffd166", c3: "#ffffff" }, 0, 3, 0.4, 7.7, 0.6); kitCalls.push(hero + ":" + kind); return r; };
  for (const id of OMR.CHAR_ORDER) {
    const K = R.HERO_KIT[id];
    for (const kind of KINDS8) {
      if (!K || typeof K[kind] !== "function") { hf++; console.log(`HERO KIT ${id}: no ${kind} drawer`); continue; }
      const ctx = ctxStub(); ops = 0; ctxDepth = 0; try { K[kind](R, ctx, DRAW_A[kind], 1.3, { c1: "#ffffff", c2: "#ffd166", c3: "#ffffff" }, 0, 3, 0.4, 7.7, 0.6); } catch (err) { hf++; console.log(`HERO KIT ${id}: ${kind} threw ${err.message}`); continue; }
      if (ops < 2) { hf++; console.log(`HERO KIT ${id}: ${kind} draws nothing`); }
      if (ctxDepth !== 0) { hf++; console.log(`HERO KIT ${id}: ${kind} leaks ${ctxDepth} ctx.save()`); }
    }
  }
  const ROUTE = { slash: "slash", bolt: "bolt", aura: "aura", bomb: "bomb", lightning: "strike", orbit: "orbit", knives: "knife", arrows: "arrow" }, seen = new Set();
  for (const id of OMR.CHAR_ORDER) for (const wid of ["sword", "bolt", "aura", "bomb", "lightning", "orbit", "knives", "arrows", "storm", "plague", "meteor", "thunderhead", "bladesaw", "gravitywell"]) {
    OMR.Save.load(); OMR.Save.data.unlocked = OMR.CHAR_ORDER.slice(); OMR.Save.data.char = id;
    G.startRun("normal", id); G.view = { w: 960, h: 600 }; G.player.x = 0; G.player.y = 0; G.player.face = 1; G.enemies.length = 0;
    G.weapons.length = 0; G.weapons.push(G.makeWeapon(wid)); G.computeStats();
    const e = G.spawnEnemy("slime", { at: { x: 0, y: 0 }, angle: 0, dist: 130, force: true }); e.hp = e.maxHp = 1e9; e.vx = e.vy = 0;
    if (G.isMainWeapon(G.weapons[0])) continue; // a hero's own kind (and its evolution) uses the bespoke attack skin, verified by ATTACK SKINS above
    kitCalls.length = 0; R.t = 1.3; ctxDepth = 0;
    for (let f = 0; f < 60; f++) { G.weapons[0].cd = 0; G.step(1 / 60); R.drawWeapons(ctxStub(), G, -1e4, -1e4, 1e4, 1e4); R.drawParticles(ctxStub(), G); if (ctxDepth !== 0) { hf++; console.log(`HERO KIT ${id}: ${wid} leaks ${ctxDepth} ctx.save() after a frame`); ctxDepth = 0; break; } }
    if (wid === "bladesaw" || wid === "gravitywell") continue; // orbit evolutions keep their own identity (saw discs / gravity orbs in the hero's colour), not the kit
    const need = ROUTE[G.weapons[0].stats.kind]; if (!need) { hf++; console.log(`HERO KIT ${id}: ${wid} has kind ${G.weapons[0].stats.kind} with no kit route`); continue; }
    if (!kitCalls.includes(id + ":" + need)) { hf++; console.log(`HERO KIT ${id}: picked-up ${wid} never used the hero's ${need} drawer (calls: ${[...new Set(kitCalls)].join(",") || "none"})`); }
    seen.add(id + ":" + need);
  }
  if (seen.size < (OMR.CHAR_ORDER.length - 2) * 3 + (OMR.CHAR_ORDER.length - 3) * 2) { hf++; console.log(`HERO KIT: only ${seen.size} hero/kind pairs exercised`); } // every hero minus its main weapon (scout/reaper own arrows/knives)
  R.heroProj = origHeroProj;
}
console.log(hf ? `HERO KIT: ${hf} failures` : `HERO KIT: ${OMR.CHAR_ORDER.length} heroes × {orbit, daggers, arrows, sword, bolt, bomb, aura, lightning} themed per hero; every picked-up weapon and evolution routes through the kit; ctx stack balanced`);
global.__hf = hf;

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
process.exit(fails + rf + sf + tf + gf + global.__kf + global.__hf ? 1 : 0);
