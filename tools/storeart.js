#!/usr/bin/env node
// Store art: renders the portal and store images with the game's own renderer (headless Skia canvas, the same
// Render.draw / drawPortrait the game runs) — no mock-ups, every pixel is the game.
//
//   node tools/storeart.js                 # everything below → store/ (+ desktop/icon.png/.ico for the Electron shell)
//   node tools/storeart.js thumb|keyart|logo|shots|anim|icon|capsules    # one piece
//   FFMPEG=/path/to/ffmpeg node tools/storeart.js anim     # the animated thumbnail needs an ffmpeg binary
//
// Poki (developers.poki.com/guide/game-thumbnail): a full-bleed square thumbnail ≥ 628 px — no text, the main
//   character (the Rookie, default skin) in a dynamic pose, one clear foreground object, contrast with the #83FFE7
//   page background → store/poki-thumbnail-1080.png (1080×1080: 200 css px of arena magnified 5.4×).
//   Animated thumbnail (developers.poki.com/guide/your-game-page): 1080×1080, 50 fps, 4–6 s, muted .mp4 →
//   store/poki-animated-thumbnail-1080.mp4: three 1080×1080 live scenes (the thumbnail's cut, the Stormcaller's
//   lightning, the Reaper's raised dead vs the Slime King), no HUD, no cursor.
// Epic (Storefront Media Guide): offer images 2560×1440 + 1200×1600 (frame + logo), key art (the raw frame),
//   product logo 960×540 PNG, media carousel 1920×1080 images (≥ 5 recommended) → store/epic-*.png, all real frames
//   of real runs (a bot plays, the hero is immortal so the shutter can wait for the right moment; no HUD — the HUD is DOM).
const fs = require("fs"), path = require("path");
const { Canvas, loadImage } = require(require.resolve("@napi-rs/canvas", { paths: [process.cwd()] }));
const args = process.argv.slice(2), flagVals = new Set(args.filter((a) => a.startsWith("--")).map((a) => args[args.indexOf(a) + 1]));
const only = args.find((a) => !a.startsWith("--") && !flagVals.has(a)) || null;
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };

global.window = global; global.localStorage = { getItem: () => null, setItem() {}, removeItem() {} }; global.performance = { now: () => Date.now() };
global.document = { createElement: () => new Canvas(4, 4), addEventListener() {}, getElementById: () => null, querySelectorAll: () => [] }; global.location = { search: "", hostname: "localhost", referrer: "" };
for (const f of ["config.js", "rng.js", "sdk.js", "audio.js", "save.js", "director.js", "game.js", "render.js"]) (0, eval)(fs.readFileSync(path.join(__dirname, "..", "game", "js", f), "utf8"));
const OM = global.OMR, G = OM.Game, R = OM.Render, C = OM.CONFIG; global.TAU = Math.PI * 2;
OM.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} }; OM.UI = new Proxy({}, { get: (t, k) => k in t ? t[k] : () => {} }); OM.SDK = new Proxy({}, { get: () => () => {} }); OM.Audio = new Proxy({ play() {}, resumeMusic() {}, setIntensity() {}, setDucked() {} }, { get: (t, k) => k in t ? t[k] : () => {} }); OMR.Render = OM.Render;
OM.Save.load(); OM.Save.data.unlocked = OM.CHAR_ORDER.slice();
const OUT = path.join(__dirname, "..", "store"); fs.mkdirSync(OUT, { recursive: true }); fs.mkdirSync(path.join(OUT, "frames"), { recursive: true });
const hurt0 = G.hurtPlayer, speed0 = C.PLAYER.speed;
const save = (name, canvas, maxKB) => { const file = path.join(OUT, name); fs.writeFileSync(file, canvas.toBuffer("image/png")); const kb = fs.statSync(file).size / 1024; console.log(`  ${name.padEnd(34)} ${canvas.width}×${canvas.height}  ${kb.toFixed(0)} KB${maxKB && kb > maxKB ? "  (over the limit!)" : ""}`); return file; };
const near = (G, r) => { const p = G.player; let n = 0; for (const e of G.enemies) if (!e.dead && Math.abs(e.x - p.x) < r && Math.abs(e.y - p.y) < r * 0.6) n++; return n; }; // enemies inside a 2r × 1.2r box around the hero (≈ what a 16:9 frame shows)
const bossNear = (G, d) => !!G.boss && !G.boss.dead && Math.hypot(G.boss.x - G.player.x, G.boss.y - G.player.y) < d;
const busy = (G) => Math.min(G.projs.length + G.parts.length, 60) / 3; // projectiles and particles in flight
const dense = (G, n, r) => Math.min(near(G, r), n) * 2; // denser is better up to n enemies around the hero (past 70 the renderer goes lite; a wall of mobs reads badly)
const rank = (q, G) => (q.kind === "evo" ? 0 : q.kind === "weapon" ? (G.hasWeapon(q.id) ? 1 : 2) : 3) + Math.random() * 0.9; // what the level-up bot picks: evolutions, then new weapons, then anything

// A live game at any size: the view in css px (what the player sees) × dpr (the magnification of the shot), zoomed by `scale`.
// setup() starts a seeded run and plays it with a bot (the bot keeps the hero inside the horde — the "smart" profile outruns
// everything and the frame ends up empty: "still" = stand and fight, "circle" = sim.js's fixed-circle kiter) and finds the
// best moment: pass 1 scores every step (o.score, default = enemies around the hero; o.until = a gate such as t > 150 s),
// pass 2 replays the identical run up to that step. tick(dt) advances one frame; draw() renders it.
const mulberry32 = (seed) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
function setup(o) {
  const W = o.w, H = o.h, D = o.dpr || 1, c = new Canvas(W * D, H * D), x = c.getContext("2d");
  const S = o.scale || 1; // R.scale: the renderer's zoom (the game uses max(w,h)/980); the visible arena is W/S × H/S css px
  Object.assign(R, { ctx: x, w: W, h: H, dpr: D, scale: S, quality: 2 });
  const begin = () => { Math.random = mulberry32(o.seed || 7); OM.Save.data.char = o.hero || "rookie"; G.view = { w: W / S, h: H / S }; G.startRun(o.mode || "normal", o.hero || "rookie"); };
  begin();
  if (!OMR.CHARACTERS[o.hero] || G.charId !== o.hero) throw new Error(`storeart: unknown hero "${o.hero}" (the game fell back to ${G.charId})`);
  G.hurtPlayer = o.immortal === false ? hurt0 : () => {}; C.PLAYER.speed = speed0;
  const bot = (t) => {
    if (o.bot === "still") { OM.Input.dx = 0; OM.Input.dy = 0; }
    else if (o.bot === "wander") { OM.Input.dx = Math.cos(t * 0.23) * 0.5; OM.Input.dy = Math.sin(t * 0.31) * 0.5; }
    else { const dir = Math.floor(t / 20) % 2 ? 1 : -1; OM.Input.dx = Math.cos(t * 0.9) * dir; OM.Input.dy = Math.sin(t * 0.9) * dir; }
  };
  const tick = (dt) => {
    bot(G.time); G.step(dt);
    if (G.state === "levelup" && G.currentOptions) { let best = 0; G.currentOptions.forEach((q, i) => { if (rank(q, G) < rank(G.currentOptions[best], G)) best = i; }); G.pickOption(G.currentOptions[best]); }
    if (G.state === "dawn") G.continueEndless();
  };
  const gate = o.until || (() => true), score = o.score || ((G) => near(G, 320));
  const steps = Math.round((o.seconds || 0) * 60);
  let best = -Infinity, bestI = 0;
  for (let f = 0; f < steps; f++) { tick(1 / 60); if (G.state === "results") break; if (gate(G)) { const v = score(G); if (v > best) { best = v; bestI = f + 1; } } }
  if (bestI && bestI < steps) { begin(); G.hurtPlayer = o.immortal === false ? hurt0 : () => {}; C.PLAYER.speed = speed0; for (let f = 0; f < bestI; f++) tick(1 / 60); } // the replay: the same seeded run up to the best moment
  const draw = () => { R.t = G.time; R.draw(); };
  if (o.after) o.after(G);
  if (process.env.DBG) console.log(`   [dbg] ${o.hero} state=${G.state} t=${G.time.toFixed(0)} step=${bestI} best=${best.toFixed(0)} enemies=${G.enemies.length} kills=${G.kills} level=${G.level} boss=${G.boss ? G.boss.type + "/" + (G.boss.dead ? "dead" : "alive") : "-"} p=(${G.player.x.toFixed(0)},${G.player.y.toFixed(0)}) near=${near(G, 300)} view=${G.view.w.toFixed(0)}x${G.view.h.toFixed(0)}`);
  return { canvas: c, G, tick, draw, best };
}
// one still: the frame after the pre-roll
function shoot(o) { const S = setup(o); S.draw(); return S; }

const want = (k) => !only || only === "all" || only === k;
console.log("store art → store/");

// The Poki thumbnail's scene: the Rookie at the origin, a handful of enemies parked around him (alive — they hop and
// blink — but unable to move or attack), loot on the floor; the sword fires at the nearest slime.
function thumbnailScene(G) {
  G.enemies.length = 0; G.gems.length = 0; G.projs.length = 0; G.parts.length = 0; G.texts.length = 0;
  G.player.x = 0; G.player.y = 0; G.player.face = 1;
  const place = (type, x, y, extra) => { const e = G.spawnEnemy(type, { at: { x, y }, angle: 0, dist: 0, force: true }); e.hp = e.maxHp = 1e9; e.speed = 0; e.spawnT = 0; e.knockMul = 0; e.def = Object.assign({}, e.def, { atk: null }); if (extra) extra(e); return e; }; // knockMul 0: the sword's knockback must not push them out of the tile
  place("slime", 44, 8); place("slime", -60, -34, (e) => { e.walk = 1.1; }); place("slime", -58, 44, (e) => { e.walk = 2.3; }); place("bat", 70, -56, (e) => { e.walk = 0.6; }); place("skeleton", -88, 6, (e) => { e.walk = 0.9; }); place("slime", 76, 62, (e) => { e.walk = 0.4; }); place("slime", 6, -72, (e) => { e.walk = 3.1; });
  for (const [gx, gy] of [[22, 36], [-30, 16], [36, -30], [-14, -60], [60, 26], [-66, -14], [4, 64], [30, 74]]) G.dropGem(gx, gy, 1);
  G.weapons[0].cd = 0; for (let i = 0; i < 5; i++) G.step(1 / 60); // the blade is mid-arc, the first hit lands
  G.spawnParts(58, 8, 6, "#4fc44c", 90, 2);
}
const THUMB = { w: 200, h: 200, dpr: 5.4, hero: "rookie", bot: "still", seconds: 0 }; // 200 css px of arena, magnified 5.4× → the hero is a quarter of the tile

// ---------------------------------------------------------------- Poki: the static thumbnail (1080×1080, no text, the Rookie mid-cut)
if (want("thumb")) {
  const { canvas } = shoot(Object.assign({}, THUMB, { after: (G) => {
    thumbnailScene(G);
    G.texts.length = 0; G.addText(50, -6, "24!", "#ffd166", 9, 17); Object.assign(G.texts[0], { vy: 0 }); // the number holds still for the shot
  } }));
  save("poki-thumbnail-1080.png", canvas);
}

// ---------------------------------------------------------------- Poki: the animated thumbnail (1080×1080, 50 fps, 5 s, muted) — three live scenes, cut on the action
if (want("anim")) {
  const FPS = 50, scenes = [
    { frames: 100, o: Object.assign({}, THUMB, { after: thumbnailScene }) }, // 0.0–2.0 s: the thumbnail's cut, moving
    { frames: 75, o: { w: 270, h: 270, dpr: 4, hero: "gambler", bot: "still", seconds: 300, until: (G) => G.time > 120 && G.enemies.length <= 70, score: (G) => dense(G, 14, 170) + G.projs.filter((p) => p.type === "bolt").length * 8 + busy(G) } }, // 2.0–3.5 s: the Stormcaller's lightning
    { frames: 75, o: { w: 270, h: 270, dpr: 4, hero: "reaper", bot: "still", seconds: 360, until: (G) => G.time > 120 && G.enemies.length <= 70 && G.minions.length >= 4, score: (G) => dense(G, 12, 170) + G.minions.length * 4 + (bossNear(G, 140) ? 30 : 0) + busy(G) } }, // 3.5–5.0 s: the Reaper's raised dead vs the Slime King
  ];
  for (const f of fs.readdirSync(path.join(OUT, "frames"))) fs.unlinkSync(path.join(OUT, "frames", f));
  let n = 0; const t0 = Date.now();
  for (const sc of scenes) { const S = setup(sc.o); for (let i = 0; i < sc.frames; i++) { S.tick(1 / FPS); S.draw(); fs.writeFileSync(path.join(OUT, "frames", String(n++).padStart(4, "0") + ".png"), S.canvas.toBuffer("image/png")); } }
  console.log(`  frames/                            ${n} × 1080×1080 (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
  const ffmpeg = process.env.FFMPEG || null, mp4 = path.join(OUT, "poki-animated-thumbnail-1080.mp4");
  const cmd = `ffmpeg -y -framerate ${FPS} -i store/frames/%04d.png -c:v libx264 -pix_fmt yuv420p -crf 17 -preset slow -movflags +faststart -an store/poki-animated-thumbnail-1080.mp4`;
  if (!ffmpeg) console.log(`  (no ffmpeg: set FFMPEG=/path/to/ffmpeg and re-run \`node tools/storeart.js anim\`, or run\n     ${cmd})`);
  else {
    const { execFileSync } = require("child_process"); execFileSync(ffmpeg, ["-y", "-framerate", String(FPS), "-i", path.join(OUT, "frames", "%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "slow", "-movflags", "+faststart", "-an", mp4], { stdio: ["ignore", "ignore", "ignore"] });
    const mb = fs.statSync(mp4).size / 1048576; console.log(`  poki-animated-thumbnail-1080.mp4   1080×1080  ${n / FPS} s @ ${FPS} fps  ${mb.toFixed(1)} MB${mb > 100 ? "  (over the limit!)" : ""}`);
    for (const f of fs.readdirSync(path.join(OUT, "frames"))) fs.unlinkSync(path.join(OUT, "frames", f));
  }
}

// ---------------------------------------------------------------- Epic: key art (2560×1440) and portrait (1200×1600): a real boss fight at full detail
if (want("keyart") || want("portrait")) {
  const key = shoot({ w: 640, h: 360, dpr: 4, scale: 1.3, hero: "knight", bot: "still", seconds: 240, until: (G) => G.time > 150 && G.enemies.length <= 70, score: (G) => dense(G, 18, 300) + (bossNear(G, 160) ? 30 : 0) + busy(G) });
  save("epic-keyart-2560x1440.png", key.canvas);
  const port = shoot({ w: 300, h: 400, dpr: 4, scale: 1.2, hero: "reaper", bot: "still", seconds: 240, until: (G) => G.time > 120 && G.enemies.length <= 70, score: (G) => dense(G, 16, 200) + G.minions.length * 4 + busy(G) });
  save("epic-portrait-1200x1600.png", port.canvas);
  if (want("capsules")) composeCapsules();
}

// ---------------------------------------------------------------- Epic: the product logo (960×540 PNG, transparent)
if (want("logo")) {
  // the title screen's logo (index.html .logo / style.css): "ONE MORE" small and letter-spaced over a huge "RUN", the R gold —
  // on a transparent 960×540 so the store can put it on any art; dark outline + soft shadow so it also reads on light art
  const c = new Canvas(960, 540), x = c.getContext("2d"), F = "'DejaVu Sans', Arial, sans-serif";
  x.textAlign = "center"; x.textBaseline = "middle";
  x.font = `700 56px ${F}`; x.letterSpacing = "24px";
  x.shadowColor = "rgba(0,0,0,0.65)"; x.shadowBlur = 14; x.shadowOffsetY = 5;
  x.fillStyle = "#eef1f7"; x.fillText("ONE MORE", 480 + 12, 128); // + half a letter-space: the trailing space shifts the centre
  x.letterSpacing = "0px"; x.font = `700 300px ${F}`;
  const rw = x.measureText("R").width, uw = x.measureText("UN").width, gap = -10, x0 = 480 - (rw + gap + uw) / 2;
  x.shadowBlur = 26; x.shadowOffsetY = 10;
  x.lineWidth = 12; x.lineJoin = "round"; x.strokeStyle = "#0a0d14";
  x.strokeText("R", x0 + rw / 2, 300); x.strokeText("UN", x0 + rw + gap + uw / 2, 300);
  x.shadowColor = "transparent";
  x.fillStyle = "#f2b84b"; x.fillText("R", x0 + rw / 2, 300);
  x.fillStyle = "#eef1f7"; x.fillText("UN", x0 + rw + gap + uw / 2, 300);
  x.font = `700 34px ${F}`; x.letterSpacing = "10px"; x.fillStyle = "#ffd27a";
  x.shadowColor = "rgba(0,0,0,0.65)"; x.shadowBlur = 12; x.shadowOffsetY = 4;
  x.fillText("SURVIVE UNTIL DAWN", 480 + 5, 462);
  save("epic-logo-960x540.png", c, 1024);
}

// ---------------------------------------------------------------- Epic: the offer images = key art + logo (a soft dark band behind the logo keeps it readable)
async function composeCapsules() {
  const logoFile = path.join(OUT, "epic-logo-960x540.png"); if (!fs.existsSync(logoFile)) { console.log("  (capsules need the logo: run `node tools/storeart.js logo` first)"); return; }
  const logo = await loadImage(logoFile);
  const compose = async (srcName, outName, logoW, logoY) => {
    const img = await loadImage(path.join(OUT, srcName)), c = new Canvas(img.width, img.height), x = c.getContext("2d");
    x.drawImage(img, 0, 0);
    const bandH = Math.round(img.height * 0.42), g = x.createLinearGradient(0, 0, 0, bandH); g.addColorStop(0, "rgba(10,13,20,0.55)"); g.addColorStop(0.6, "rgba(10,13,20,0.25)"); g.addColorStop(1, "rgba(10,13,20,0)");
    x.fillStyle = g; x.fillRect(0, 0, img.width, bandH);
    const lw = logoW, lh = Math.round(lw * 540 / 960); x.drawImage(logo, Math.round((img.width - lw) / 2), logoY, lw, lh);
    save(outName, c);
  };
  await compose("epic-keyart-2560x1440.png", "epic-capsule-2560x1440.png", 1280, -96);
  await compose("epic-portrait-1200x1600.png", "epic-capsule-1200x1600.png", 1040, 40);
}
if (only === "capsules") composeCapsules();

// ---------------------------------------------------------------- Epic: media carousel screenshots (1920×1080, real frames of real runs at the game's own zoom: max(w,h)/980)
if (want("shots")) {
  const shots = [
    ["epic-screenshot-1-opening.png", { hero: "rookie", scale: 1.3, until: (G) => G.time > 12 && G.time < 60, score: (G) => dense(G, 12, 300) + busy(G) }],
    ["epic-screenshot-2-build.png", { hero: "pyromancer", scale: 1.3, until: (G) => G.time > 150 && G.weapons.length >= 4 && G.enemies.length <= 70, score: (G) => dense(G, 20, 300) + busy(G) }],
    ["epic-screenshot-3-boss.png", { hero: "knight", scale: 1.3, until: (G) => G.time > 185 && !!G.boss && !G.boss.dead && G.enemies.length <= 70, score: (G) => dense(G, 18, 320) + (bossNear(G, 190) ? 40 : 0) + busy(G) }],
    ["epic-screenshot-4-storm.png", { hero: "gambler", scale: 1.3, until: (G) => G.time > 240 && G.enemies.length <= 70, score: (G) => dense(G, 20, 320) + G.projs.filter((p) => p.type === "bolt").length * 6 + busy(G) }],
    ["epic-screenshot-5-light.png", { hero: "sunpriest", scale: 1.3, until: (G) => G.time > 200 && G.enemies.length <= 70, score: (G) => dense(G, 20, 320) + G.fields.length * 10 + busy(G) }],
    ["epic-screenshot-6-bones.png", { hero: "warden", scale: 1.3, until: (G) => G.time > 100 && G.enemies.length <= 70, score: (G) => dense(G, 20, 320) + G.enemies.filter((e) => e.type === "skeleton").length * 3 + busy(G) }],
    ["epic-screenshot-7-reaper.png", { hero: "reaper", scale: 1.3, until: (G) => G.time > 120 && G.minions.length >= 4 && G.enemies.length <= 70, score: (G) => dense(G, 18, 320) + G.minions.length * 4 + busy(G) }],
  ];
  for (const [name, o] of shots) { const s = shoot(Object.assign({ w: 1280, h: 720, dpr: 1.5, seconds: 720, bot: "still" }, o)); save(name, s.canvas); console.log(`      (${name}: t=${s.G.time.toFixed(0)}s, ${s.G.enemies.length} enemies, ${s.G.weapons.map((w) => w.id).join("+")})`); }
}

// ---------------------------------------------------------------- The desktop build's icon: the game's own portrait renderer at 512, then a multi-size .ico
if (want("icon")) {
  const { execSync } = require("child_process");
  global.devicePixelRatio = 2; const pc = new Canvas(512, 512); pc.clientWidth = 256; pc.getAttribute = () => "256";
  R.drawPortrait(pc, OM.CHARACTERS.rookie.look, 0.3); // → a 512×512 portrait with a transparent background
  const c = new Canvas(512, 512), x = c.getContext("2d"), g = x.createRadialGradient(256, 236, 30, 256, 256, 400);
  g.addColorStop(0, "#2a3652"); g.addColorStop(1, "#0f1422"); x.fillStyle = g; x.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 40; i++) { x.fillStyle = `rgba(255,255,255,${0.15 + Math.random() * 0.5})`; x.fillRect(Math.random() * 512, Math.random() * 512, 2, 2); } // stars
  x.drawImage(pc, 0, 0);
  fs.writeFileSync(path.join(OUT, "icon-512.png"), c.toBuffer("image/png")); console.log("  icon-512.png                       512×512  (the shop portrait renderer on the night sky)");
  try {
    const desk = path.join(__dirname, "..", "desktop"); fs.copyFileSync(path.join(OUT, "icon-512.png"), path.join(desk, "icon.png"));
    execSync(`convert "${path.join(OUT, "icon-512.png")}" -define icon:auto-resize=256,128,64,48,32,16 "${path.join(desk, "icon.ico")}"`);
    console.log("  desktop/icon.png + desktop/icon.ico (256…16 px)  for the Electron shell");
  } catch (e) { console.log("  (ImageMagick not available — desktop/icon.ico not written:", e.message.split("\n")[0], ")"); }
}
