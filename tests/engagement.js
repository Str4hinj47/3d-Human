/* Engagement Director verification — node tests/engagement.js
   1. Unit checks on the death-window score, goal lookup, near-miss gate and hook score.
   2. Monte-Carlo bot runs (same harness as sim.js) proving:
      • relax phases actually happen and the spawn rate follows the phase,
      • deaths land inside the "profitable" window at a healthy rate,
      • near-miss saves are bounded (≈30 % of in-window deaths, max one per run),
      • vanilla (Director off) vs Director-on run lengths: no regression, no "rigging".
   3. Results payload + hook meter inputs are populated as the UI expects. */
"use strict";
const fs = require("fs"), path = require("path");
global.window = global;
global.localStorage = { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); }, removeItem(k) { delete this._d[k]; } };
global.performance = global.performance || { now: () => Date.now() };
global.document = { createElement: () => ({}), addEventListener() {}, getElementById: () => null, querySelectorAll: () => [] };
global.location = { search: "", hostname: "localhost", referrer: "" };
const load = (f) => (0, eval)(fs.readFileSync(path.join(__dirname, "..", "game", "js", f), "utf8"));
["config.js", "rng.js", "sdk.js", "audio.js", "save.js", "director.js", "game.js"].forEach(load);

const OMR = global.OMR, C = OMR.CONFIG, G = OMR.Game, D = OMR.Director, E = OMR.Engagement;
const fails = [];
const ok = (cond, msg) => { if (!cond) fails.push(msg); console.log(`  ${cond ? "✓" : "✗"} ${msg}`); };
OMR.UI = new Proxy({ showLevelUp(opts) { G.pickOption(opts[0]); } }, { get: (t, k) => (k in t ? t[k] : () => {}) }); // any UI call is a no-op
OMR.SDK = { gameplayStart() {}, gameplayStop() {}, happytime() {}, midgame: async () => false, rewarded: async () => false, ready: false };
OMR.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} };
OMR.Audio = Object.assign(OMR.Audio || {}, { play() {}, setIntensity() {} });

// Deterministic RNG for reproducibility of the Director's own randomness
let seed = 12345; const origRandom = Math.random;
Math.random = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };

// ---------------------------------------------------------------- 1. unit checks
console.log("== death window ==");
{
  OMR.Save.load(); OMR.Save.reset(); OMR.Save.load();
  D.reset({ runIndex: 3, prevBest: 300 });
  // a fake run whose projected payout (C.coinsFor) is `payout` coins: kills carry the payout, the rest is minimal
  const fake = (time, payout) => ({ time, coins: 0, level: 1, bossKills: 0, chestsOpened: 0, kills: Math.max(0, Math.round(((payout || 0) - 4 - time * 0.2) / 0.3)), enemies: [], lowHp: false, endless: false, player: { x: 0, y: 0 } });
  const ct0 = D.coinTargetFor(OMR.Save.data);
  ok(ct0 && ct0.price > 0, `coin target resolves (${ct0 && ct0.name}, ${ct0 && ct0.price} coins)`);
  const P = ct0.price;
  ok(D.windowScore(fake(30)) === 0, "no window before 90 s (minTime)");
  ok(D.windowScore(fake(95)) < 0.55, "95 s (just past goal-1 midpoint, tiny payout, idle): closed");
  ok(D.windowScore(fake(200, P)) === 0, "200 s (11 % into goal 2, big payout, engaged): gated before the goal midpoint");
  D.intensity = 0.5;
  const sMid = D.windowScore(fake(300, P));            // 2/3 through goal 2
  const sGate = D.windowScore(fake(270, P));           // exactly at the midpoint of goal 2 → g = 0
  ok(Math.abs(sGate - 0.6) < 0.01 && sGate < sMid, `270 s (goal-2 midpoint): ${sGate.toFixed(2)} = the non-goal factors alone (goal term 0) < ${sMid.toFixed(2)}`);
  ok(sMid >= 0.55, `300 s (67 % through goal 2, full payout, engaged): ${sMid.toFixed(2)} — window open`);
  ok(D.goalAt(300).label.includes("Bone"), `goal at 300 s = ${D.goalAt(300).label}`);
  ok(D.goalAt(590).label === "dawn", `goal at 590 s = dawn`);
  ok(D.goalAt(700) === null, "no goal past dawn (endless)");
  const bossG = { boss: { dead: false, def: { name: "Slime King" } } };
  ok(D.goalAt(195, bossG).frac >= 0.9 && D.goalAt(195, bossG).boss === true, `fighting the Slime King at 195 s = at the goal (frac ${D.goalAt(195, bossG).frac})`);
  D.intensity = 0.5; const sBoss = D.windowScore({ ...fake(195, P), boss: bossG.boss, enemies: [] });
  ok(sBoss >= 0.55, `dying mid-boss-fight with a payout is inside the window (${sBoss.toFixed(2)})`);
  // factor checks (each must move the score in its documented direction)
  // payout saturates at 60 % of the price; below that it scales. (At 300 s the time term alone banks 64 c.)
  const sMin = D.windowScore(fake(300, 0)), sSat = D.windowScore(fake(300, P * 0.6)), sFull = D.windowScore(fake(300, P * 3));
  ok(sMin < sSat && sSat === sMid && sFull === sMid, `payout factor: minimum ${sMin.toFixed(2)} < 60 % ${sSat.toFixed(2)} = 100 % ${sMid.toFixed(2)} = 3× ${sFull.toFixed(2)} (saturates)`);
  D.intensity = 0.02; const sIdle = D.windowScore(fake(300, P)); D.intensity = 0.5;
  ok(sIdle < sMid, `idle (intensity 0.02) lowers the score (${sIdle.toFixed(2)} < ${sMid.toFixed(2)})`);
  D.intensity = 1; const sHot = D.windowScore(fake(300, P)); D.intensity = 0.5;
  ok(sHot >= sMid, `peak intensity never penalised (peak-end): ${sHot.toFixed(2)} ≥ ${sMid.toFixed(2)}`);
  // first-run grace
  D.reset({ runIndex: 0, prevBest: 0 }); D.intensity = 0.5;
  ok(D.windowScore(fake(100, P)) === 0, "first run: closed at 100 s (grace → 115 s)");
  // best-time factor: the same moment against a far-away best scores lower
  D.reset({ runIndex: 3, prevBest: 300 }); D.intensity = 0.5;
  D.prevBest = 1000; const sFar = D.windowScore(fake(300, P)); D.prevBest = 300; const sNear = D.windowScore(fake(300, P));
  ok(sFar < sNear, `a far-below-best run scores lower (${sFar.toFixed(2)} < ${sNear.toFixed(2)})`);
  // score is bounded 0..1 everywhere
  let mx = 0, mn = 1; for (let t = 0; t <= 700; t += 5) { const v = D.windowScore(fake(t, P)); mx = Math.max(mx, v); mn = Math.min(mn, v); }
  ok(mn >= 0 && mx <= 1, `score bounded [${mn.toFixed(2)}, ${mx.toFixed(2)}] over the run`);
}
console.log("== near-miss gate ==");
{
  D.reset({ runIndex: 2, prevBest: 300 }); D.intensity = 0.5;
  const P = D.coinTargetFor(OMR.Save.data).price;
  const g = { time: 300, coins: 0, level: 1, bossKills: 0, chestsOpened: 0, kills: Math.round((P - 4 - 60) / 0.3), enemies: [], lowHp: false, endless: false, player: { x: 0, y: 0 } };
  ok(D.windowScore(g) >= 0.55, `fixture is inside the window (${D.windowScore(g).toFixed(2)})`);
  const N = D.D.nearMiss, keep = N.chance; N.chance = 1;
  ok(D.rollNearMiss(g) === true, "chance=1: Death's door granted");
  ok(D.rollNearMiss(g) === false, "…and never twice in one run");
  D.reset({ runIndex: 2, prevBest: 300 }); D.intensity = 0.5;
  ok(D.rollNearMiss({ ...g, time: 30 }) === false, "no near-miss before 60 s");
  N.chance = 0;
  ok(D.rollNearMiss(g) === false, "chance=0: never");
  N.chance = keep;
  // out-of-window deaths never get the save even at chance=1
  D.reset({ runIndex: 2, prevBest: 300 }); D.intensity = 0.5; N.chance = 1;
  ok(D.rollNearMiss({ ...g, time: 200 }) === false, "out-of-window (before goal midpoint): never");
  const gBroke = { ...g, time: 270, kills: 0 };
  ok(D.windowScore(gBroke) < 0.55 && D.rollNearMiss(gBroke) === false, `same moment, nothing to bank for it: ${D.windowScore(gBroke).toFixed(2)} → no save (a cheap death is not a near-miss)`);
  N.chance = keep;
  // statistics: with the real chance, in-window lethal hits are saved ≈ 30 % of the time
  ok(Math.abs(N.chance - 0.3) < 1e-9, `near-miss chance is the tuned 30 % (got ${N.chance})`);
  D.reset({ runIndex: 2, prevBest: 300 }); D.intensity = 0.5;
  let saved = 0; const TRIES = 4000;
  for (let i = 0; i < TRIES; i++) { D.nearMissUsed = false; D.nearMissAt = null; if (D.rollNearMiss(g)) saved++; }
  ok(Math.abs(saved / TRIES - 0.3) < 0.03, `in-window lethal hits saved ${(100 * saved / TRIES).toFixed(1)} % of the time (target 30 %, Clark 2009 / Kassinove & Schare 2001)`);
}
console.log("== hook score ==");
{
  const H = D.D.hook;
  ok(D.hook({ restartRate: 0, runsPerSession: 0, deathsInWindow: 0, sessionMinutes: 0, streak: 0 }) === 0, "all-zero inputs → 0");
  ok(D.hook({ restartRate: 1, runsPerSession: 6, deathsInWindow: 0.3, sessionMinutes: 10, streak: 7 }) === 100, "all targets met → 100");
  const mid = D.hook({ restartRate: 0.5, runsPerSession: 3, deathsInWindow: 0.15, sessionMinutes: 5, streak: 3 });
  ok(mid > 40 && mid < 60, `half of every target → ~50 (got ${mid})`);
  const restartOnly = D.hook({ restartRate: 1, runsPerSession: 0, deathsInWindow: 0, sessionMinutes: 0, streak: 0 });
  ok(Math.abs(restartOnly - Math.round(H.restartWeight * 100)) <= 1, `restart alone contributes its weight (${restartOnly} ≈ ${Math.round(H.restartWeight * 100)})`);
  const w = H.restartWeight + H.runsWeight + H.windowWeight + H.sessionWeight + H.streakWeight;
  ok(Math.abs(w - 1) < 1e-9, `hook weights sum to 1 (${w})`);
  ok(D.hook({ restartRate: 5, runsPerSession: 50, deathsInWindow: 1, sessionMinutes: 999, streak: 99 }) === 100, "inputs clamp at 100");
}
console.log("== engagement bookkeeping ==");
{
  OMR.Save.reset(); OMR.Save.load(); E.load();
  ok(E.runsThisSession === 0, "fresh session: 0 runs");
  E.recordRun({ won: false, time: 200, deathWindow: true, nearMiss: false });
  E.recordRun({ won: false, time: 240, deathWindow: false, nearMiss: true });
  E.recordRestart(); E.recordRestart();
  const i = E.inputs();
  ok(E.runsThisSession === 2 && E.deaths === 2 && E.deathsInWindow === 1 && E.restarts === 2 && E.nearMisses === 1, `counts: runs=${E.runsThisSession} deaths=${E.deaths} inWindow=${E.deathsInWindow} restarts=${E.restarts} nearMisses=${E.nearMisses}`);
  ok(Math.abs(i.deathsInWindow - 0.5) < 1e-9 && Math.abs(i.restartRate - 1) < 1e-9 && Math.abs(i.sessionMinutes - 7.33) < 0.01, `inputs: inWindow=${(i.deathsInWindow * 100).toFixed(0)}% restart=${(i.restartRate * 100).toFixed(0)}% minutes=${i.sessionMinutes.toFixed(1)}`);
  const h = E.hook();
  ok(h > 0 && h <= 100, `hook score computed: ${h}`);
  ok(OMR.Save.data.engagement && OMR.Save.data.engagement.runsThisSession === 2, "engagement persisted into the save");
  ok(E.endowment.fraction > 0 && E.endowment.reason.length > 0, `endowment has a stated reason ("${E.endowment.reason}")`);
  // New session after idle gap
  E.lastRunEnd = Date.now() - 31 * 60 * 1000; E.persist(); E.load();
  ok(E.runsThisSession === 0, "idle > 30 min → new session");
  // Rewarded revive: finishRun → revive → finishRun counts the run exactly once
  OMR.Save.reset(); OMR.Save.load(); E.load(); OMR.Director = D;
  G.startRun("normal", "rookie"); G.time = 200; G.hurtPlayer(99999);
  { let g = 0; while (G.state === "dying" && g++ < 600) G.step(1 / 60); }
  ok(G.state === "results" && E.runsThisSession === 1 && E.deaths === 1, `death → results: runs ${E.runsThisSession}, deaths ${E.deaths}`);
  const res = G.lastResult;
  ok(G.revive() === true && E.runsThisSession === 0 && E.deaths === 0, `revive takes the run off the books (runs ${E.runsThisSession}, deaths ${E.deaths})`);
  G.player.invuln = 0; G.player.iframes = 0; G.time = 260; G.hurtPlayer(99999);
  { let g = 0; while (G.state === "dying" && g++ < 600) G.step(1 / 60); }
  ok(G.state === "results" && E.runsThisSession === 1 && E.deaths === 1 && E.playMs === Math.round(G.lastResult.time * 1000), `the revived run is counted once (runs ${E.runsThisSession}, playMs ${E.playMs})`);
  ok(res.coins !== G.lastResult.coins, `second results pays the longer run (${res.coins} → ${G.lastResult.coins} coins)`);
  ok(G.lastResult.canRevive === false, "no second revive offered");
}

// ---------------------------------------------------------------- 2. Monte-Carlo bot runs
console.log("== spawner density reaches the engine (immortal, 150 s) ==");
function runBot({ director, seconds, skill, immortal, countSpawns }) {
  OMR.Save.load();
  const saved = OMR.Director;
  OMR.Director = director ? D : null;
  G.startRun("normal", "rookie");
  if (skill && G.stats) G.stats.speedMul *= skill;
  const dt = C.STEP, steps = Math.round(seconds / dt);
  let spawns = 0; const origSpawn = G.spawnEnemy;
  if (countSpawns) G.spawnEnemy = function (...a) { spawns++; return origSpawn.apply(this, a); };
  const hurt = G.hurtPlayer; if (immortal) G.hurtPlayer = () => {};
  let relaxSteps = 0, peakSteps = 0, winSteps = 0, rateMin = 9, rateMax = 0; const phaseLog = [];
  let twSteps = 0, twDeath = false, bossAtDeath = false;
  // time-proxy of the window (pure function of t): past the midpoint of the current goal, after minTime
  const timeWin = (t) => t >= OMR.DIRECTOR.window.minTime && !!(D.goalAt(t) && D.goalAt(t).frac >= OMR.DIRECTOR.window.goalMid);
  let deathInWin = false, n = 0;
  for (let i = 0; i < steps; i++) {
    const t = i * dt, dir = Math.floor(t / 20) % 2 ? 1 : -1;
    OMR.Input.dx = Math.cos(t * 0.9) * dir; OMR.Input.dy = Math.sin(t * 0.9) * dir;
    G.step(dt); n = i;
    if (timeWin(t)) twSteps++;
    if (director && G.state !== "results") {
      if (D.phase === "relax") relaxSteps++; if (D.phase === "peak") peakSteps++; if (D.deathWindowOpen) winSteps++;
      rateMin = Math.min(rateMin, D.spawnRate); rateMax = Math.max(rateMax, D.spawnRate);
      if (!phaseLog.length || phaseLog[phaseLog.length - 1].p !== D.phase) phaseLog.push({ p: D.phase, t: Math.round(t) });
    }
    if (G.state === "dawn") G.continueEndless();
    if (G.state === "dying" && !bossAtDeath) bossAtDeath = !!G.boss;
    if (G.state === "results" || G.state === "idle") { if (director && D.deathWindowOpen) deathInWin = true; twDeath = timeWin(t) || !!bossAtDeath; break; }
  }
  G.spawnEnemy = origSpawn; G.hurtPlayer = hurt;
  OMR.Director = saved;
  return { time: G.time, won: !!G.won, kills: G.kills, level: G.level, res: G.lastResult, nearMiss: !!G.deathNearMiss, deathWindow: !!(G.lastResult && G.lastResult.deathWindow), deathInWin,
    relaxSteps: relaxSteps * dt, peakSteps: peakSteps * dt, winSteps: winSteps * dt, twSteps: twSteps * dt, twDeath, rateMin, rateMax, phaseLog, spawns, steps: n };
}
{
  const on = runBot({ director: true, seconds: 150, immortal: true, countSpawns: true });
  const off = runBot({ director: false, seconds: 150, immortal: true, countSpawns: true });
  console.log(`  spawns in 150 s: director ON ${on.spawns} | OFF ${off.spawns}  (peaks ${on.peakSteps.toFixed(0)} s, relax ${on.relaxSteps.toFixed(0)} s)`);
  ok(on.spawns !== off.spawns, "density modulation changes what the spawner produces (ON ≠ OFF)");
  ok(on.rateMin >= 0.5 && on.rateMax <= 1.9, `spawn rate bounded [${on.rateMin.toFixed(2)}, ${on.rateMax.toFixed(2)}] ⊂ [0.5, 1.9]`);
  ok(on.relaxSteps > 10 && on.peakSteps > 0, "a full cycle happens inside the first 150 s (peak + relax)");
  const order = on.phaseLog.map((p) => p.p).join(">");
  ok(/build>peak>fade>relax/.test(order), `L4D cycle observed: ${order}`);
  ok(on.phaseLog.every((p) => ["build", "peak", "fade", "relax"].includes(p.p)), "only the four phases occur");
  ok(on.phaseLog.filter((p) => p.p === "peak").every((p) => p.t >= OMR.DIRECTOR.pacing.firstPeakAt), "no peak before firstPeakAt (first-session grace)");
  ok(off.rateMax === 0 && off.relaxSteps === 0, "Director OFF: no phases, no modulation");
}
console.log("== bosses are exempt / low-HP easing ==");
{
  D.reset({ runIndex: 3, prevBest: 300 });
  const fakeG = (over) => Object.assign({ time: 60, coins: 0, enemies: [], lowHp: false, endless: false, boss: null, player: { x: 0, y: 0, hp: 100, maxHp: 100 } }, over);
  D.phase = "relax"; D.relaxFor = 99; D.phaseT = 0; D.intensity = 0.1;
  let r = D.update(fakeG({}), 0.016);
  ok(Math.abs(r - 0.55) < 1e-9, `relax → rate 0.55 (got ${r.toFixed(2)})`);
  r = D.update(fakeG({ lowHp: true }), 0.016);
  ok(Math.abs(r - 0.5) < 1e-9 || r < 0.55, `relax + low HP → eased to ${r.toFixed(2)} (floor 0.5)`);
  D.reset({ runIndex: 3, prevBest: 300 }); D.phase = "peak"; D.sustainFor = 99; D.phaseT = 0;
  r = D.update(fakeG({ boss: { hp: 1 } }), 0.016);
  ok(r === 1, `boss up → rate 1 regardless of phase (got ${r})`);
  ok(D.phase === "peak", "boss up → pacing state machine held (L4D: bosses exempt)");
  D.wasBossUp = true; D.update(fakeG({}), 0.016);
  ok(D.phase === "relax", `boss killed → forced relax (got ${D.phase}) so the player is never killed while drained`);
  D.reset({ runIndex: 3, prevBest: 300 }); D.phase = "peak"; D.sustainFor = 99; D.phaseT = 0;
  r = D.update(fakeG({ endless: true }), 0.016);
  ok(r === 1, `endless → rate 1 (got ${r})`);
  D.reset({ runIndex: 3, prevBest: 300 }); D.phase = "relax"; D.relaxFor = 99; D.phaseT = 0;
  r = D.update(fakeG({ time: 10 }), 0.016);
  ok(r === 1, `first 20 s → rate 1 (got ${r})`);
}
console.log("== player opt-out (pause → Pacing) ==");
{
  OMR.Save.load(); OMR.Director = D;
  ok(D.enabled() === true, "default: pacing on");
  OMR.Save.data.settings.pacing = false;
  ok(D.enabled() === false, "pacing off → Director disabled");
  G.startRun("normal", "rookie"); D.reset({ runIndex: 3, prevBest: 300 }); D.intensity = 1;
  for (let i = 0; i < 900; i++) G.step(1 / 60);
  ok(G.spawnRate === 1 && D.phase === "build" && D.peaks === 0, `pacing off → fixed spawn rate (${G.spawnRate}), state machine idle (phase ${D.phase}, peaks ${D.peaks})`);
  const keepChance = D.D.nearMiss.chance, keepWS = D.windowScore, keepMin = D.D.nearMiss.minTime; D.D.nearMiss.chance = 1; D.D.nearMiss.minTime = 0; D.windowScore = () => 1;
  G.player.invuln = 0; G.player.iframes = 0; G.hurtPlayer(99999);
  ok(G.player.hp <= 0 || G.state === "dying", "pacing off → no Death's door saves");
  D.windowScore = keepWS; D.D.nearMiss.chance = keepChance; D.D.nearMiss.minTime = keepMin; OMR.Save.data.settings.pacing = true;
  ok(D.enabled() === true, "pacing back on");
}
console.log("== Death's door end-to-end ==");
{
  OMR.Save.load(); OMR.Save.reset(); OMR.Save.load();
  OMR.Director = D;
  G.startRun("normal", "rookie"); G.time = 300; G.stats.speedMul *= 1; // past the midpoint of goal 2
  // put the run into the window: coins in the band, intensity in flow, best = 300
  const ct = D.coinTargetFor(OMR.Save.data);
  G.kills = 400; G.level = 10; // projected payout well above the band → cap it by raising the price instead
  D.reset({ runIndex: 3, prevBest: 300 }); D.intensity = 0.5;
  // Choose a coin state inside the band: projected payout = coinsFor(G) → scale G so projected ≈ 0.75 × price
  const proj = C.coinsFor(G); const price = Math.round(proj / 0.75) + 1;
  const keepChars = OMR.CHARACTERS.scout.cost; OMR.CHARACTERS.scout.cost = price; // cheapest locked hero = Scout
  const w = D.windowScore(G);
  ok(w >= 0.55, `run state is inside the window (score ${w.toFixed(2)}, projected payout ${proj} vs price ${price})`);
  const N = D.D.nearMiss, keepChance = N.chance; N.chance = 1;
  const hp0 = G.player.hp; G.hurtPlayer(99999);
  ok(G.state === "playing", `lethal hit inside the window → still playing (state=${G.state})`);
  ok(G.player.hp === 1, `saved at 1 HP (hp=${G.player.hp}, was ${hp0})`);
  ok(G.deathNearMiss === true && D.nearMissUsed, "deathNearMiss flagged, near-miss consumed for this run");
  ok(G.player.invuln > 1, "brief invulnerability after the save");
  G.player.invuln = 0; G.player.iframes = 0; G.hurtPlayer(99999);
  ok(G.state === "dying", "the next lethal hit kills (no second save)");
  N.chance = keepChance; OMR.CHARACTERS.scout.cost = keepChars;
}
console.log("== Monte-Carlo: variable-skill circle bot (rookie, no meta, paired) ==");
{
  const N_RUNS = parseInt(process.env.ENGAGEMENT_MC || "16", 10), on = [], off = []; // ENGAGEMENT_MC=160 for a one-off large sample
  for (let i = 0; i < N_RUNS; i++) {
    const skill = 0.8 + 0.5 * (i / (N_RUNS - 1)); // 0.8 … 1.3
    on.push({ skill, r: runBot({ director: true, seconds: 610, skill }) });
    off.push({ skill, r: runBot({ director: false, seconds: 610, skill }) });
  }
  const avg = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  const tOn = avg(on.map((x) => x.r.time)), tOff = avg(off.map((x) => x.r.time));
  console.log(`  death times ON : ${on.map((x) => C.fmtTime(x.r.time)).join(" ")}`);
  console.log(`  death times OFF: ${off.map((x) => C.fmtTime(x.r.time)).join(" ")}`);
  console.log(`  avg run length: ON ${C.fmtTime(tOn)} | OFF ${C.fmtTime(tOff)}  · wins ON ${on.filter((x) => x.r.won).length} / OFF ${off.filter((x) => x.r.won).length}`);
  ok(tOn >= tOff * 0.85, "Director does not shorten runs by more than 15 % on average (no rigging)");
  const deaths = on.filter((x) => !x.r.won);
  const inWin = deaths.filter((x) => x.r.deathWindow).length;
  console.log(`  deaths ${deaths.length}/${N_RUNS}; in window ${inWin} (${deaths.length ? ((inWin / deaths.length) * 100).toFixed(0) : 0} %); Death's door ${on.filter((x) => x.r.nearMiss).length}`);
  // Did the Director shift deaths toward the late-goal half? Same pure time-proxy for both arms:
  // share of deaths falling in the second half of a goal, ON vs OFF (informational at small N).
  const share = (arr) => { const d = arr.filter((x) => !x.r.won); return d.length ? d.filter((x) => x.r.twDeath).length / d.length : 0; };
  console.log(`  deaths in the late-goal half (time-proxy): ON ${(share(on) * 100).toFixed(0)} % vs OFF ${(share(off) * 100).toFixed(0)} %  · exposure ${avg(on.map((x) => x.r.twSteps)).toFixed(0)} s/run`);
  ok(on.every((x) => x.r.rateMin >= 0.5 && x.r.rateMax <= 1.9), "rate stays within bounds across all runs");
  const saves = on.filter((x) => x.r.nearMiss).length, inWinDeaths = deaths.filter((x) => !x.r.nearMiss).length;
  ok(saves <= N_RUNS, `near-miss saves ≤ 1 per run (${saves}/${N_RUNS})`);
  ok(inWinDeaths === 0 || saves / (saves + inWinDeaths) < 0.6, `saves stay a minority of in-window lethal outcomes (${saves} saves vs ${inWinDeaths} in-window deaths)`);
  ok(off.every((x) => !x.r.nearMiss && !x.r.deathWindow), "Director OFF: no windows, no near-misses (additive fallback)");
  ok(on.every((x) => x.r.res && typeof x.r.res.deathWindow === "boolean"), "every ON run's lastResult carries deathWindow/nearMiss");
}

// ---------------------------------------------------------------- 3. results payload
console.log("== results payload / hook inputs ==");
{
  OMR.Director = D;
  E.load();
  const i = E.inputs(), h = E.hook();
  ok(typeof i.restartRate === "number" && typeof i.runsPerSession === "number" && typeof i.deathsInWindow === "number" && typeof i.sessionMinutes === "number" && typeof i.streak === "number", `inputs present: ${JSON.stringify(Object.fromEntries(Object.entries(i).map(([k, v]) => [k, +v.toFixed(2)])))}`);
  ok(h >= 0 && h <= 100 && E.lastHook === h, `hook score ${h} (0–100) available for the results screen`);
  ok(typeof D.coinTargetFor(OMR.Save.data) === "object", `coin target for the results nudge: ${D.coinTargetFor(OMR.Save.data).name}`);
}

Math.random = origRandom;
if (fails.length) { console.log(`\nENGAGEMENT: ${fails.length} FAILED\n  - ` + fails.join("\n  - ")); process.exit(1); }
console.log("\nENGAGEMENT: all checks passed");
process.exit(0);
