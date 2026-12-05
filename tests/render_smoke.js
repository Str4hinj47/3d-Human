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
  } else if (kind === "chain") { // the Stormcaller's Arc Lightning: an arc from his blade to the nearest foe, then leaping foe to foe, weaker each jump
    if (sk.skin !== "chainArc") { sf++; console.log(`ATTACK SKIN ${id}: an arc hero must carry the chainArc skin (got ${sk.skin})`); }
    OMR.Input.dx = OMR.Input.dy = 0; G.player.x = 0; G.player.y = 0; G.enemies.length = 0; G.stats.crit = 0; // no crits: the per-jump falloff is under test
    const st = G.weapons[0].stats;
    if (!(st.chain >= 2 && st.jump >= 60 && st.range >= 150 && st.falloff < 1)) { sf++; console.log(`ATTACK SKIN ${id}: Arc Lightning must leap several times within reach, weaker each jump (chain ${st.chain}, jump ${st.jump}, range ${st.range}, falloff ${st.falloff})`); }
    const park = (x, y) => { const q = G.spawnEnemy("slime", { at: { x, y }, angle: 0, dist: 0, force: true }); q.hp = q.maxHp = 1e9; q.speed = 0; q.spawnT = 0; q.vx = q.vy = 0; return q; };
    const gap = st.jump - 25, row = [park(110, 0), park(110 + gap, 0), park(110 + 2 * gap, 0)]; // a line of three, each within a jump of the last
    const far = park(row[2].x + st.range + 200, 0); // beyond both reach and jump
    const lone = park(-150, 0); // within reach of the blade, but the nearest foe is row[0]; it is a whole range away from the line → never struck
    const o = G.attackOrigin(sk.origin), od = Math.hypot(o.x, o.y);
    fireOnce();
    const arcs = G.parts.filter((q) => q.type === "bolt" && q.skin === "chain" && q.from);
    if (arcs.length < 2) { sf++; console.log(`ATTACK SKIN ${id}: the arc did not leap (${arcs.length} arc segment)`); continue; }
    const a0 = arcs[0], d0 = Math.hypot(a0.from.x - o.x, a0.from.y - o.y);
    const dc = Math.hypot(a0.from.x - G.player.x, a0.from.y - (G.player.y + OMR.CONFIG.BODY_Y)); // distance from the body centre
    if (d0 > 40 || a0.from.y > G.player.y + OMR.CONFIG.BODY_Y) { sf++; console.log(`ATTACK SKIN ${id}: the first arc must leave the sword hand (from d=${d0.toFixed(0)}, origin d=${od.toFixed(0)}, y=${a0.from.y.toFixed(0)})`); }
    if (dc < 14) { sf++; console.log(`ATTACK SKIN ${id}: the arc starts at the body centre, not from the hand (d=${dc.toFixed(0)})`); }
    if (!a0.main || a0.hero !== id) { sf++; console.log(`ATTACK SKIN ${id}: the blade-arc must be flagged as his main arc (hero ${a0.hero})`); }
    const hit = row.filter((q) => q.hp < q.maxHp), took = hit.map((q) => q.maxHp - q.hp);
    if (hit.length !== row.length) { sf++; console.log(`ATTACK SKIN ${id}: the arc must leap along the whole line (struck ${hit.length} of ${row.length})`); }
    else if (!(took[0] > took[1] && took[1] > took[2])) { sf++; console.log(`ATTACK SKIN ${id}: each jump must land weaker (${took.map((v) => v.toFixed(1)).join(" → ")})`); }
    if (far.hp < far.maxHp) { sf++; console.log(`ATTACK SKIN ${id}: an enemy beyond range was struck`); }
    if (lone.hp < lone.maxHp) { sf++; console.log(`ATTACK SKIN ${id}: an enemy out of jump reach of the line was struck (the arc must go to the nearest first)`); }
    if (G.projs.length) { sf++; console.log(`ATTACK SKIN ${id}: an arc is not a projectile — nothing should have been fired`); }
    // ...and its evolution, Chain Storm: no jump loses damage, and the first target forks a short arc into a neighbour the chain itself cannot reach
    G.weapons[0].id = "chainstorm"; G.weapons[0].stats = G.weaponStats(G.weapons[0]); G.stats.crit = 0; const es = G.weapons[0].stats;
    G.enemies.length = 0; const c0 = park(100, 0), tail = park(100 + es.jump - 25, 0), side = park(40, 110); // side: within a jump of c0, out of reach of the tail, farther from the blade than c0
    fireOnce();
    const struck = [c0, tail, side].filter((q) => q.hp < q.maxHp).length;
    if (struck !== 3) { sf++; console.log(`ATTACK SKIN ${id}: Chain Storm must strike the first target, the next in line and the forked neighbour (struck ${struck} of 3)`); }
    if (!(tail.hp < tail.maxHp && Math.abs((c0.maxHp - c0.hp) - (tail.maxHp - tail.hp)) < 1e-6)) { sf++; console.log(`ATTACK SKIN ${id}: Chain Storm jumps must not lose damage (${(c0.maxHp - c0.hp).toFixed(1)} → ${(tail.maxHp - tail.hp).toFixed(1)})`); }
    if (side.hp < side.maxHp && !G.parts.some((q) => q.type === "bolt" && q.skin === "chain" && q.from && Math.hypot(q.from.x - c0.x, q.from.y - c0.y) < 1)) { sf++; console.log(`ATTACK SKIN ${id}: the fork must leap out of the first target`); }
    if (G.parts.filter((q) => q.type === "bolt" && q.skin === "chain").length < 3) { sf++; console.log(`ATTACK SKIN ${id}: Chain Storm drew fewer than three arcs`); }
  } else if (kind !== "lightning" && sk.origin && !["vortex", "stasis", "beam", "flame", "minion"].includes(kind)) { // bolt / arrows / knives / bomb (and the choir's bolts) leave from the hero's origin
    fireOnce(); const pr = spawned.find((q) => q.skin === sk.skin);
    if (!pr) { sf++; console.log(`ATTACK SKIN ${id}: no skinned projectile fired`); continue; }
    const d = Math.hypot(pr.x - G.player.x, pr.y - G.player.y);
    if (Math.abs(d - od) > 30) { sf++; console.log(`ATTACK SKIN ${id}: projectile spawn d=${d.toFixed(0)} but origin d=${od.toFixed(0)}`); }
    if (pr.y > G.player.y - 20) { sf++; console.log(`ATTACK SKIN ${id}: projectile spawned below hand height (y=${pr.y.toFixed(0)})`); }
    if (sk.origin === "staff" && Math.abs(pr.y - OMR.STAFF_BOWL.y) > 6) { sf++; console.log(`ATTACK SKIN ${id}: bolt did not leave from the staff bowl (y=${pr.y.toFixed(0)} vs ${OMR.STAFF_BOWL.y})`); }
  } else if (kind === "vortex" || kind === "stasis" || kind === "beam" || kind === "flame") { // the casters' signature powers: a zone (cyclone, stasis) or a sustained field (sunbeam, flame jet), skinned and placed right
    fireOnce();
    const ents = kind === "beam" || kind === "flame" ? G.fields : G.zones, ent = ents.find((q) => q.skin === sk.skin);
    if (!ent) { sf++; console.log(`ATTACK SKIN ${id}: ${kind} power was not created with its skin ${sk.skin}`); continue; }
    if (kind === "beam" || kind === "flame") { const d = Math.hypot(ent.x - G.player.x, ent.y - G.player.y); if (Math.abs(d - od) > 30 || ent.y > G.player.y - 20) { sf++; console.log(`ATTACK SKIN ${id}: ${kind} starts at (${ent.x.toFixed(0)},${ent.y.toFixed(0)}) not the ${sk.origin} (${o.x.toFixed(0)},${o.y.toFixed(0)})`); } }
    else if (kind === "stasis" && Math.hypot(ent.x - e.x, ent.y - e.y) > 1) { sf++; console.log(`ATTACK SKIN ${id}: the stasis bubble did not land on the crowd`); }
  } else if (kind === "shield") { // the warden's Bulwark: a ward that harms nothing — it shoves enemies back and bends shots around the body
    if (sk.skin !== "briarWard") { sf++; console.log(`ATTACK SKIN ${id}: a shield hero must carry the briarWard skin (got ${sk.skin})`); }
    if (!G.weapons.some((q) => q.id === "sword")) { sf++; console.log(`ATTACK SKIN ${id}: the Bulwark deals no damage — the hero must also start with his Shield Bash`); }
    fireOnce();
    if (!G.ward || Math.abs(G.ward.r - G.weapons[0].stats.area) > 0.5) { sf++; console.log(`ATTACK SKIN ${id}: no ward around the hero (r=${G.ward && G.ward.r}, want ${G.weapons[0].stats.area})`); continue; }
    OMR.Input.dx = OMR.Input.dy = 0; G.player.x = 0; G.player.y = 0; // stand still: the ward alone is under test (no walking away, no bash)
    G.weapons.splice(1);
    // it shoves: a stand-still slime set inside the rim is pushed outward, and nothing is ever harmed
    G.enemies.length = 0; const s = G.spawnEnemy("slime", { at: { x: 0, y: 0 }, angle: 0, dist: 30, force: true }); s.hp = s.maxHp = 1e9; s.spawnT = 0; s.speed = 0;
    const cy = G.player.y + OMR.CONFIG.BODY_Y, d0 = Math.hypot(s.x - G.player.x, s.y - cy), dealt0 = G.damageDealt;
    for (let i = 0; i < 30; i++) G.step(1 / 60);
    const d1 = Math.hypot(s.x - G.player.x, s.y - cy);
    if (d1 - d0 < 10) { sf++; console.log(`ATTACK SKIN ${id}: the ward did not shove the enemy back (d ${d0.toFixed(0)} → ${d1.toFixed(0)})`); }
    if (s.hp !== 1e9 || G.damageDealt !== dealt0) { sf++; console.log(`ATTACK SKIN ${id}: the ward must not harm (hp ${s.hp}, dealt ${G.damageDealt - dealt0})`); }
    // it turns ONE shot at a time: two dead-on spits from opposite sides → exactly one is bent past, the other lands
    const fire = (ang) => { const b = { x: G.player.x + Math.cos(ang) * 175, y: G.player.y + Math.sin(ang) * 175, vx: -Math.cos(ang) * 200, vy: -Math.sin(ang) * 200, dmg: 6, life: 3, r: 7, kind: "spit" }; G.eprojs.push(b); return b; };
    const hp0 = G.player.hp; G.eprojs.length = 0; G.weapons[0].lock = null; G.weapons[0].deflectT = 0; const pair = [fire(0.3), fire(0.3 + Math.PI)];
    for (let i = 0; i < 120; i++) G.step(1 / 60); // 2 s: both shots have long since arrived
    const turned = pair.filter((b) => b.life > 0).length;
    if (turned !== 1) { sf++; console.log(`ATTACK SKIN ${id}: the ward must turn exactly one shot at a time (turned ${turned} of 2)`); }
    if (pair.some((b) => b.life > 0 && !b.turned)) { sf++; console.log(`ATTACK SKIN ${id}: a shot got past without ever being turned`); }
    if (G.player.hp >= hp0) { sf++; console.log(`ATTACK SKIN ${id}: the second simultaneous shot should have landed (hp ${hp0} → ${G.player.hp})`); }
    // ...and half a second later it can turn the next one
    G.eprojs.length = 0; const hp1 = G.player.hp, late = fire(-0.8); for (let i = 0; i < 120; i++) G.step(1 / 60);
    if (late.life <= 0 || G.player.hp !== hp1) { sf++; console.log(`ATTACK SKIN ${id}: the ward did not turn the next shot after recovering`); }
  } else if (kind === "minion") { // the summoners — the Slime King's Royal Brood (royalBrood) and the Reaper's Raise Dead (raiseDead): loyal troops that fight for their master
    const skel = sk.skin === "raiseDead", troop = skel ? "skeleton" : "subject", evoId = skel ? "gravehost" : "legion";
    if (sk.skin !== "royalBrood" && !skel) { sf++; console.log(`ATTACK SKIN ${id}: a summoner must carry the royalBrood or raiseDead skin (got ${sk.skin})`); }
    OMR.Input.dx = OMR.Input.dy = 0; G.player.x = 0; G.player.y = 0; G.enemies.length = 0;
    fireOnce(); // his cooldown is spent → a subject is spat out on the spot
    if (G.minions.length !== 1) { sf++; console.log(`ATTACK SKIN ${id}: the summoner raised no ${troop} (${G.minions.length})`); continue; }
    if (G.minions[0].skin !== (skel ? "skeleton" : "slime")) { sf++; console.log(`ATTACK SKIN ${id}: the troop carries the wrong skin (${G.minions[0].skin})`); }
    const m0 = G.minions[0], dm = Math.hypot(m0.x - G.player.x, m0.y - (G.player.y + OMR.CONFIG.BODY_Y));
    if (dm > 30) { sf++; console.log(`ATTACK SKIN ${id}: troops must come from their master's body (d=${dm.toFixed(0)})`); }
    const cap = G.weapons[0].stats.count; for (let i = 0; i < 60 * 8; i++) G.step(1 / 60);
    if (G.minions.length !== cap) { sf++; console.log(`ATTACK SKIN ${id}: the troop should settle at its cap (${cap}) — ${G.minions.length} alive`); }
    // they fight: a parked enemy is battered — by the troops alone; the king has no other weapon and the Reaper's cut is theirs
    const WAVES0 = OMR.WAVES, EV0 = OMR.EVENTS; OMR.WAVES = [{ until: 1e9, spawn: [] }]; OMR.EVENTS = []; G.waveIdx = 0; G.directorOff = true; // the brood fights alone: a bat walking in mid-fight would be a legitimate target
    G.enemies.length = 0; const e = G.spawnEnemy("brute", { at: { x: 0, y: 0 }, angle: 0, dist: 90, force: true }); e.hp = e.maxHp = 1e9; e.spawnT = 0; e.speed = 0; e.def = Object.assign({}, e.def, { atk: null });
    const dealt0 = G.damageDealt; for (let i = 0; i < 60 * 6; i++) G.step(1 / 60);
    if (G.damageDealt - dealt0 < 40) { sf++; console.log(`ATTACK SKIN ${id}: the troops did not fight (dealt ${(G.damageDealt - dealt0).toFixed(0)})`); }
    if (!G.minions.every((q) => q.target === e || q.target === null)) { sf++; console.log(`ATTACK SKIN ${id}: a ${troop} is chasing something that is not there`); }
    // the evolution: a legion subject that scores a kill splits in two, a Grave Host skeleton rises where the kill fell — never past the cap
    G.enemies.length = 0; G.minions.length = 0; G.weapons[0].id = evoId; G.weapons[0].stats = G.weaponStats(G.weapons[0]); G.weapons[0].cd = 0;
    if (skel && G.weapons[0].id !== G.startWeaponEvo) { sf++; console.log(`ATTACK SKIN ${id}: Raise Dead must evolve into the Grave Host (got ${G.startWeaponEvo})`); }
    for (let i = 0; i < 60 * 8; i++) G.step(1 / 60);
    const capL = G.weapons[0].stats.count, alive0 = Math.min(G.minions.length, capL - 1); G.minions.length = alive0; G.weapons[0].cd = 99; // no fresh spawn during the kill: the +1 must be the split
    const s = G.spawnEnemy("slime", { at: { x: G.minions[0].x + 8, y: G.minions[0].y }, angle: 0, dist: 0, force: true }); s.hp = 1; s.spawnT = 0;
    for (let i = 0; i < 180 && !s.dead; i++) G.step(1 / 60);
    if (!s.dead) { sf++; console.log(`ATTACK SKIN ${id}: an evolved ${troop} could not kill a 1-hp slime next to it`); }
    else if (G.minions.length !== alive0 + 1) { sf++; console.log(`ATTACK SKIN ${id}: a kill must ${skel ? "raise one more skeleton" : "split the subject in two"} (${alive0} → ${G.minions.length})`); }
    if (skel && !G.minions.every((q) => q.skin === "skeleton" && q.big)) { sf++; console.log(`ATTACK SKIN ${id}: the Grave Host must be helmed skeletons`); }
    G.weapons[0].cd = 0; for (let i = 0; i < 60 * 6; i++) G.step(1 / 60);
    if (G.minions.length > capL) { sf++; console.log(`ATTACK SKIN ${id}: the troop grew past its cap (${G.minions.length} > ${capL})`); }
    OMR.WAVES = WAVES0; OMR.EVENTS = EV0;
  } else if (kind === "aura" || kind === "orbit") {
    if (!((sk.skin.endsWith("Aura") && kind === "aura") || (sk.skin === "stormOrb" && kind === "orbit"))) { sf++; console.log(`ATTACK SKIN ${id}: skin ${sk.skin} on a ${kind} weapon`); }
  } else { // lightning (the sky-strike heroes): strike() must theme the bolt particle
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
  let kf = 0; global.__kf = 0; const ANIMS = ["throw", "swing", "whip", "draw", "cast", "bash", "fling", "toss", "skyward", "idle"], ITEMS = ["none", "sword", "bow", "staff", "shield", "bomb", "scythe", "book", "dice", "wrench", "daggers", "cards", "wand", "flask", "rock", "javelin", "orb", "ember", "whip", "skull", "gear", "sun"];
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
  // in-run: the pyromancer throws his bombs from the main hand — the hand that holds the bomb (kit bomb → main); nothing sits in the
  // off hand until he picks something up; + sword → whip in the off hand
  OMR.Save.load(); OMR.Save.data.unlocked = OMR.CHAR_ORDER.slice(); OMR.Save.data.char = "pyromancer";
  G.startRun("normal", "pyromancer"); G.view = { w: 960, h: 600 }; G.player.x = 0; G.player.y = 0; G.player.face = 1; G.enemies.length = 0; OMR.Input.dx = OMR.Input.dy = 0;
  G.weapons.length = 0; G.computeStats();
  if (G.offWeapon()) { kf++; console.log(`KIT pyromancer: off-hand weapon with no weapons at all (${G.offWeapon().id})`); }
  G.weapons.push(G.makeWeapon("bomb")); G.computeStats();
  const kb = OMR.kitFor("pyromancer", G.weapons[0]); if (!kb || kb.item !== "bomb" || kb.anim !== "throw" || kb.hand !== "main") { kf++; console.log(`KIT pyromancer: his bomb must be thrown from the main hand (${JSON.stringify(kb)})`); }
  if (G.offWeapon()) { kf++; console.log(`KIT pyromancer: his own bomb must not sit in the off hand (${G.offWeapon().id})`); }
  const e2 = G.spawnEnemy("slime", { at: { x: 0, y: 0 }, angle: -0.2, dist: 120, force: true }); e2.hp = e2.maxHp = 1e9; e2.vx = e2.vy = 0;
  spawned.length = 0; fireOnce(); const pr0 = spawned[0]; const rp = OMR.Render.releasePoint("bomb", "throw", true);
  if (!pr0 || Math.abs(pr0.x - rp[0]) > 8 || Math.abs(pr0.y - rp[1]) > 8) { kf++; console.log(`KIT pyromancer: bomb did not leave from the main hand (${pr0 ? pr0.x.toFixed(0) + "," + pr0.y.toFixed(0) : "none"} vs ${rp[0].toFixed(0)},${rp[1].toFixed(0)})`); }
  if (!(G.hands.main.since < 0.05) || G.hands.main.w !== G.weapons[0]) { kf++; console.log(`KIT pyromancer: the main hand did not start its motion on fire`); }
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
  if (seen.size < (OMR.CHAR_ORDER.length - 2) * 3 + (OMR.CHAR_ORDER.length - 3) * 2) { hf++; console.log(`HERO KIT: only ${seen.size} hero/kind pairs exercised`); } // every hero minus its main weapon (the scout owns arrows; the Reaper's Raise Dead is a minion weapon and is covered above)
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
// 5) perf budget (phones): mobs cost no shadow blurs and no per-enemy gradients; halos/gems are cached sprites; op counts per
//    mob stay inside the budget (also in the crowded "lite" mode); the quality governor's contract; the hero's aura ring is
//    centred on the body (CONFIG.BODY_Y), the same centre the hit circle uses
{
  let pf = 0; const C = OMR.CONFIG;
  OMR.Save.load(); OMR.Save.data.unlocked = OMR.CHAR_ORDER.slice(); OMR.Save.data.char = "rookie"; G.startRun("normal", "rookie");
  OMR.WAVES = [{ until: 1e9, spawn: [] }]; OMR.EVENTS = []; G.time = 200; G.enemies.length = 0;
  const cnt = { f: 0, s: 0, g: 0, b: 0, img: 0, arcs: [], tr: [] }, counted = () => new Proxy({}, { get: (t, k) => {
    if (k === "fill") return () => { cnt.f++; }; if (k === "stroke") return () => { cnt.s++; };
    if (k === "translate") return (x, y) => { cnt.tr.push([x, y]); };
    if (k === "drawImage") return () => { cnt.img++; };
    if (k === "createRadialGradient" || k === "createLinearGradient") return () => { cnt.g++; return { addColorStop() {} }; };
    if (k === "arc") return (x, y, r) => { cnt.arcs.push([x, y, r]); };
    if (k === "canvas") return { width: 300, height: 300, clientWidth: 76, clientHeight: 76, getAttribute: () => 76 };
    if (k === "measureText") return () => ({ width: 10 });
    if (CTX_METHODS.has(k)) return () => {};
    if (typeof k === "symbol") return undefined;
    return t[k];
  }, set: (t, k, v) => { if (k === "shadowBlur" && v > 0) cnt.b++; if (typeof k !== "symbol" && !CTX_PROPS.has(k)) { _bad.push(k); throw new TypeError(`ctx.${String(k)} is not settable`); } t[k] = v; return true; } });
  R.clearCaches(); R.lite = false; R.quality = 2; R.scale = 1; R.dpr = 1;
  const types = ["slime", "bat", "skeleton", "spitter", "brute", "ghost"], budget = { slime: 12, bat: 15, skeleton: 17, spitter: 18, brute: 26, ghost: 13 }, budgetLite = { slime: 11, bat: 13, skeleton: 17, spitter: 17, brute: 23, ghost: 13 };
  for (const lite of [false, true]) for (const tp of types) {
    G.enemies.length = 0; const e = G.spawnEnemy(tp, { at: { x: 0, y: 0 }, angle: 0, dist: 0, force: true }); e.spawnT = 0; e.speed = 0; e.hp = e.maxHp = 1e9;
    R.lite = lite; const cx = counted(); ctxDepth = 0; R.drawEnemies(cx, G, -1e4, -1e4, 1e4, 1e4); // 1st draw warms the caches
    cnt.f = cnt.s = cnt.g = cnt.b = cnt.img = 0; R.drawEnemies(cx, G, -1e4, -1e4, 1e4, 1e4);
    if (ctxDepth !== 0) { pf++; console.log(`PERF: drawEnemies leaks ${ctxDepth} ctx.save()`); }
    if (cnt.b !== 0) { pf++; console.log(`PERF: ${tp} sets shadowBlur ${cnt.b}× (a blur per mob is the costliest thing on phones)`); }
    if (cnt.g !== 0) { pf++; console.log(`PERF: ${tp} creates ${cnt.g} gradients per frame (bodies use the cached gradient)`); }
    if (cnt.img !== 1) { pf++; console.log(`PERF: ${tp} halo: expected 1 sprite blit, got ${cnt.img}`); }
    const n = cnt.f + cnt.s, cap = lite ? budgetLite[tp] : budget[tp]; if (n > cap) { pf++; console.log(`PERF: ${tp}${lite ? " (lite)" : ""} draws ${n} paths (budget ${cap})`); }
  }
  // 60 mobs at once: still no blurs, no gradients (after the cache warms up), and the sprites are shared, not one per enemy
  G.enemies.length = 0; for (let i = 0; i < 60; i++) { const e = G.spawnEnemy(types[i % 6], { at: { x: (i % 10) * 60 - 300, y: Math.floor(i / 10) * 60 - 150 }, angle: 0, dist: 0, force: true }); e.spawnT = 0; e.speed = 0; e.hp = e.maxHp = 1e9; }
  R.lite = false; cnt.f = cnt.s = cnt.g = cnt.b = cnt.img = 0; const cx = counted(); R.drawEnemies(cx, G, -1e4, -1e4, 1e4, 1e4); R.drawEnemies(cx, G, -1e4, -1e4, 1e4, 1e4);
  if (cnt.b !== 0) { pf++; console.log(`PERF: 60 mobs set shadowBlur ${cnt.b}× over two frames`); }
  if (cnt.g !== 0) { pf++; console.log(`PERF: 60 mobs create ${cnt.g} gradients over two frames (the body gradients should be cached after the first)`); }
  if (cnt.img !== 120) { pf++; console.log(`PERF: 60 mobs × 2 frames: expected 120 sprite blits, got ${cnt.img}`); }
  if (R._sprites.size > 12) { pf++; console.log(`PERF: ${R._sprites.size} sprite variants for one size class (expected ≤ 12: one per colour/size)`); }
  R.lite = true; cnt.f = cnt.s = 0; R.drawEnemies(cx, G, -1e4, -1e4, 1e4, 1e4); const liteOps = cnt.f + cnt.s; R.lite = false; cnt.f = cnt.s = 0; R.drawEnemies(cx, G, -1e4, -1e4, 1e4, 1e4); const fullOps = cnt.f + cnt.s;
  if (liteOps > fullOps * 0.88) { pf++; console.log(`PERF: lite mode saves nothing (${liteOps} vs ${fullOps} paths)`); }
  // gems: one blit each, never a blur
  G.gems.length = 0; for (let i = 0; i < 40; i++) G.gems.push({ x: i * 10 - 200, y: 0, v: i % 7 === 0 ? 30 : i % 3 === 0 ? 6 : 1, t: i, pull: 0 });
  cnt.b = cnt.img = cnt.f = cnt.s = 0; R.drawGems(cx, G, -1e4, -1e4, 1e4, 1e4);
  if (cnt.b !== 0 || cnt.img !== 40 || cnt.f + cnt.s !== 0) { pf++; console.log(`PERF: gems → blurs ${cnt.b}, blits ${cnt.img}, paths ${cnt.f + cnt.s} (expected 0 / 40 / 0)`); }
  // quality governor contract
  const q0 = C.MAX_PARTICLES, q2 = C.MAX_TEXTS; R.setQuality(0); if (R.dprCap !== 1 || C.MAX_PARTICLES !== 180 || C.MAX_TEXTS !== 24 || R.quality !== 0) { pf++; console.log("PERF: setQuality(0) contract broken"); }
  R.setQuality(1); if (R.dprCap !== 1.5 || C.MAX_PARTICLES !== 300 || C.MAX_TEXTS !== 45) { pf++; console.log("PERF: setQuality(1) contract broken"); }
  R.setQuality(2); if (R.dprCap !== 2 || C.MAX_PARTICLES !== q0 || C.MAX_TEXTS !== q2) { pf++; console.log("PERF: setQuality(2) contract broken"); }
  // the aura ring (visual) and the hit circle (Game.auraTick) share the body centre
  G.weapons.length = 0; G.computeStats(); const aw = G.makeWeapon("aura"); G.weapons.push(aw); aw.level = 2; aw.stats = G.weaponStats(aw); aw.cd = 9;
  const p = G.player; p.x = 123; p.y = -45; cnt.arcs.length = 0; cnt.tr.length = 0; R.drawWeapons(cx, G, -1e4, -1e4, 1e4, 1e4);
  // the ring is either drawn around a translate(ax, ay) (the hero's own kit aura) or as an arc at (ax, ay): both must sit at the body centre
  const at = (x, y) => Math.abs(x - p.x) < 0.6 && Math.abs(y - (p.y + C.BODY_Y)) < 0.6;
  const ring = cnt.arcs.find(([x, y, r]) => at(x, y) && Math.abs(r - aw.stats.area) < aw.stats.area * 0.1), kitRing = cnt.tr.some(([x, y]) => at(x, y));
  if (!ring && !kitRing) { pf++; console.log(`PERF/aura: nothing drawn around the body centre (${p.x}, ${(p.y + C.BODY_Y).toFixed(1)}); arcs ${cnt.arcs.length}, translates ${cnt.tr.length}`); }
  // and the hit circle uses the same centre: an enemy standing right at the ring's edge, level with the chest, is hit; one at the feet level below it is not
  G.enemies.length = 0; const mk = (x, y) => { const e = G.spawnEnemy("slime", { at: { x, y }, angle: 0, dist: 0, force: true }); e.spawnT = 0; e.hp = e.maxHp = 1e9; e.speed = 0; return e; };
  const R0 = aw.stats.area + 14; // + the slime's radius
  const edge = mk(p.x + aw.stats.area - 5, p.y + C.BODY_Y), top = mk(p.x, p.y + C.BODY_Y - R0 + 5), far = mk(p.x, p.y + C.BODY_Y + R0 + 5), hpE = edge.hp, hpT = top.hp, hpF = far.hp;
  for (let i = 0; i < 50; i++) { aw.cd = 0; G.step(1 / 60); }
  if (edge.hp >= hpE) { pf++; console.log("PERF/aura: enemy on the ring's edge (chest level) is not hit"); }
  if (top.hp >= hpT) { pf++; console.log("PERF/aura: enemy just inside the ring above the head is not hit (hit circle is not centred on the body)"); }
  if (far.hp < hpF) { pf++; console.log("PERF/aura: enemy beyond the ring (bottom) is hit — hit circle and ring disagree"); }
  console.log(pf ? `PERF BUDGET: ${pf} failures` : `PERF BUDGET: mobs draw 0 blurs / 0 gradients per frame, halos + gems are cached sprites, ${fullOps} paths for 60 mobs (${liteOps} when crowded), quality governor 2→1→0 contracts hold, aura ring = hit circle = body centre`);
  global.__pf = pf;
}
process.exit(fails + rf + sf + tf + gf + global.__kf + global.__hf + global.__pf ? 1 : 0);
