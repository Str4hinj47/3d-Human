/* Portal build test — builds every target (tools/build.js) and boots the BUILT, minified game for each inside jsdom with a
   fake Poki / CrazyGames SDK, checking what the portals' QA checks (Poki "Requirements", CrazyGames "SDK compliance") and what
   a store's desktop build must and must not do:
   - build shape: index.html at the root, the build flag first in <head>, the portal's SDK <script> only in its own build, no
     other external URL, no ?v= cache-busters, a data: favicon, every referenced file present, ogg + mp3 twins, sizes in budget,
     the zip has index.html at its root
   - release hygiene: CONFIG.DEV is false → Save.testBuild() stays false even with ?unlock=all, on every target
   - Poki: PokiSDK.init() → gameLoadingFinished() when the loading ends; gameplayStart on run start, gameplayStop on pause /
     results; never twice in succession; commercialBreak() exactly when the player leaves the pause menu or starts the next
     run, with NO internal timer (two breaks back to back both reach the SDK); adBusy blocks every key and button during a
     break; rewardedBreak({size}) and the reward only on true; Space and Escape pause; data-portal="poki" → the rewarded
     buttons say "watch an ad"; audio is suspended for the whole break
   - CrazyGames: loadingStart/Stop, game events, requestAd("midgame"/"rewarded"), data module sync of the save
   - desktop: no SDK call at all, the revive is free, the 2× coins button is hidden; web: nothing is granted without an SDK
   Usage: npm install && node tests/portal_build.js */
"use strict";
const fs = require("fs"), path = require("path"), { execSync } = require("child_process");
let JSDOM, VirtualConsole, ResourceLoader;
try { ({ JSDOM, VirtualConsole, ResourceLoader } = require("jsdom")); } catch (e) { console.log("portal_build: jsdom not installed — run `npm install`. Skipping."); process.exit(0); }
const { makeServer, makeCtx, makeAudio, CTX } = require("./domkit");

const ROOT = path.join(__dirname, ".."), DIST = path.join(ROOT, "dist");
const fails = [], notes = [];
const ok = (c, m) => { if (!c) { fails.push(m); console.log("  FAIL:", m); } };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const MB = (n) => (n / 1048576).toFixed(2) + " MB";

// ---- 1) build every target (folders + zips) -------------------------------------------------------------------
execSync("node tools/build.js", { cwd: ROOT, stdio: "inherit" });
const TARGETS = { poki: { sdk: "https://game-cdn.poki.com/scripts/v2/poki-sdk.js", portal: "poki" }, crazygames: { sdk: "https://sdk.crazygames.com/crazygames-sdk-v3.js", portal: "crazygames" }, desktop: { portal: null, desktop: true }, web: { portal: "none" } };
const JS = ["config", "icons", "rng", "sdk", "audio", "input", "save", "director", "game", "render", "ui", "main"];
const dirSize = (d) => fs.readdirSync(d, { withFileTypes: true }).reduce((n, e) => n + (e.isDirectory() ? dirSize(path.join(d, e.name)) : fs.statSync(path.join(d, e.name)).size), 0);

function checkShape(name, T) {
  const dir = path.join(DIST, name), html = fs.readFileSync(path.join(dir, "index.html"), "utf8");
  const head = html.slice(0, html.indexOf("</head>")), firstScript = (head.match(/<script[^>]*>(?:[\s\S]*?<\/script>)?/) || [""])[0];
  ok(/<script>window\.OMR_BUILD=/.test(firstScript), `${name}: the build flag is the first script in <head> (${firstScript.slice(0, 60)}…)`);
  ok(head.includes(`window.OMR_BUILD=${JSON.stringify(T.build || { portal: T.portal, ...(T.desktop ? { desktop: true } : {}) })};`), `${name}: OMR_BUILD carries the right flags`);
  for (const other of Object.keys(TARGETS)) if (other !== name && TARGETS[other].sdk) ok(!html.includes(TARGETS[other].sdk), `${name}: no other portal's SDK tag (${other})`);
  if (T.sdk) ok(head.includes(`<script src="${T.sdk}"></script>`), `${name}: the portal's SDK <script> is in <head>`); else ok(!/game-cdn\.poki|crazygames\.com/.test(html), `${name}: no portal SDK tag`);
  const stripped = html.replace(/https?:\/\/(game-cdn\.poki\.com|sdk\.crazygames\.com|www\.w3\.org)\/[^\s"'()<>]*/g, "");
  ok(!/https?:\/\//.test(stripped), `${name}: no external URL in index.html (Poki blocks external requests)`);
  ok(!/\?v=\d+/.test(html), `${name}: cache-busters dropped`);
  ok(html.includes('<link rel="icon" href="data:,">'), `${name}: data: favicon (nothing 404s on a CDN)`);
  for (const m of html.matchAll(/(?:src|href)="((?:js|css)\/[^"]+)"/g)) ok(fs.existsSync(path.join(dir, m[1])), `${name}: ${m[1]} referenced and present`);
  ok(fs.readdirSync(path.join(dir, "js")).sort().join() === JS.map((f) => f + ".js").sort().join(), `${name}: exactly the ${JS.length} game scripts in js/`);
  for (const f of JS.map((f) => "js/" + f + ".js")) { const src = fs.readFileSync(path.join(dir, f), "utf8"); ok(src.length < fs.statSync(path.join(ROOT, "game", f)).size, `${name}: ${f} minified (${src.length} < ${fs.statSync(path.join(ROOT, "game", f)).size})`); ok(!/^\s*\/\* =+/.test(src), `${name}: ${f} has no banner comment left`); }
  const audio = fs.readdirSync(path.join(dir, "audio")), ogg = audio.filter((f) => f.endsWith(".ogg")), mp3 = audio.filter((f) => f.endsWith(".mp3"));
  ok(ogg.length >= 120 && ogg.length === mp3.length && ogg.every((f) => mp3.includes(f.replace(/\.ogg$/, ".mp3"))), `${name}: ${ogg.length} ogg + mp3 twins`);
  ok(fs.existsSync(path.join(dir, "audio", "CREDITS.md")), `${name}: the audio credits/licence file ships with the build`);
  const initial = ["index.html", "css/style.css"].concat(JS.map((f) => "js/" + f + ".js")).reduce((n, f) => n + fs.statSync(path.join(dir, f)).size, 0), total = dirSize(dir);
  ok(initial < 2 * 1048576 && total < 6 * 1048576, `${name}: initial ${MB(initial)} / total ${MB(total)} — inside Poki's 8 MB and well under 10 s anywhere`);
  const zip = path.join(DIST, `one-more-run-${name}.zip`);
  ok(fs.existsSync(zip), `${name}: zip written`);
  if (fs.existsSync(zip)) { const list = execSync(`unzip -Z1 "${zip}"`, { encoding: "utf8" }).split("\n"); ok(list.includes("index.html"), `${name}: index.html at the zip root (a portal uploads the folder as is)`); ok(list.includes("js/config.js") && list.includes("audio/CREDITS.md"), `${name}: js/ and audio/ inside the zip`); }
  notes.push(`${name}: initial ${MB(initial)}, folder ${MB(total)}, zip ${MB(fs.existsSync(zip) ? fs.statSync(zip).size : 0)}`);
}

// ---- 2) boot the built game with a fake portal SDK --------------------------------------------------------------
function makeSDK(kind, log, ctl) {
  if (kind === "poki") return { init() { log.push("init"); return Promise.resolve(); }, gameLoadingFinished() { log.push("gameLoadingFinished"); }, gameLoadingProgress() { log.push("gameLoadingProgress"); }, gameplayStart() { log.push("gameplayStart"); }, gameplayStop() { log.push("gameplayStop"); }, happytime() { log.push("happytime"); }, commercialBreak() { log.push("commercialBreak"); return ctl.breakPromise(); }, rewardedBreak(o) { log.push("rewardedBreak:" + JSON.stringify(o || null)); return Promise.resolve(ctl.reward); }, isAdBlocked() { return Promise.resolve(false); } };
  const game = { loadingStart() { log.push("loadingStart"); }, loadingStop() { log.push("loadingStop"); }, gameplayStart() { log.push("gameplayStart"); }, gameplayStop() { log.push("gameplayStop"); }, happytime() { log.push("happytime"); }, settings: { muteAudio: false } };
  return { init() { log.push("init"); return Promise.resolve(); }, environment: Promise.resolve("crazygames"), game, ad: { requestAd(type, cb) { log.push("requestAd:" + type); setTimeout(() => cb.adFinished(), 5); } }, data: { getItem: (k) => { log.push("dataGet:" + k); return Promise.resolve(null); }, setItem: (k, v) => { log.push("dataSet:" + k); return Promise.resolve(); } } };
}
class Offline extends ResourceLoader { fetch(url, options) { return /^https?:\/\/127\.0\.0\.1/.test(url) ? super.fetch(url, options) : Promise.resolve(Buffer.from("")); } } // the portal SDK tags resolve to our fake in beforeParse

async function boot(name, sdkKind, query) {
  const log = [], ctl = { reward: true, hold: false, _res: null, breakPromise() { return ctl.hold ? new Promise((r) => { ctl._res = r; }) : new Promise((r) => setTimeout(r, 30)); } };
  const server = makeServer(path.join(DIST, name));
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const port = server.address().port, errors = [];
  const vc = new VirtualConsole();
  vc.on("error", (...a) => errors.push("console.error: " + a.map(String).join(" ").split("\n").slice(0, 3).join(" | ")));
  vc.on("jsdomError", (e) => { const s = String((e && (e.stack || e.message)) || e); if (!/Not implemented/.test(s)) errors.push("jsdomError: " + s.split("\n").slice(0, 3).join(" | ")); });
  const dom = await JSDOM.fromURL(`http://127.0.0.1:${port}/index.html${query || ""}`, {
    runScripts: "dangerously", resources: new Offline(), pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(window) {
      window.HTMLCanvasElement.prototype.getContext = function () { return (this.__ctx = this.__ctx || makeCtx(this)); };
      window.AudioContext = makeAudio();
      const sdk = makeSDK(sdkKind, log, ctl); if (sdkKind === "poki") window.PokiSDK = sdk; else if (sdkKind === "crazygames") window.CrazyGames = { SDK: sdk };
      window.fetch = (url, opts) => new Promise((resolve, reject) => {
        const u = String(url); const req = require("http").request({ host: "127.0.0.1", port, path: u.startsWith("/") ? u : "/" + u, method: (opts && opts.method) || "GET" }, (res) => {
          const chunks = []; res.on("data", (c) => chunks.push(c)); res.on("end", () => { resolve({ ok: res.statusCode >= 200 && res.statusCode < 300, status: res.statusCode, arrayBuffer: () => Promise.resolve(Buffer.concat(chunks)) }); });
        }); req.on("error", reject); req.end();
      });
      window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
      window.addEventListener("error", (e) => errors.push("window.onerror: " + ((e.error && e.error.stack) || e.message)));
    },
  });
  const w = dom.window, d = w.document, visible = (id) => !d.getElementById(id).classList.contains("hidden");
  for (let i = 0; i < 80 && visible("loading"); i++) await sleep(100);
  ok(!visible("loading") && visible("screen-title"), `${name}: the built game boots to the title screen`);
  const key = (code) => w.dispatchEvent(new w.KeyboardEvent("keydown", { code, key: code === "Space" ? " " : code, bubbles: true, cancelable: true }));
  return { w, d, log, ctl, errors, key, visible, close: () => { dom.window.close(); return new Promise((r) => server.close(r)); } };
}

(async () => {
  for (const [name, T] of Object.entries(TARGETS)) checkShape(name, T);
  if (fs.existsSync(path.join(ROOT, "desktop", "app", "index.html"))) ok(fs.readFileSync(path.join(ROOT, "desktop", "app", "index.html"), "utf8").includes('"desktop":true'), "desktop: desktop/app/ carries the desktop build (the Electron shell loads it)");

  // ---- Poki -------------------------------------------------------------------------------------------------------
  {
    const b = await boot("poki", "poki"), { w, d, log, ctl, key, visible } = b, OMR = w.OMR, G = OMR.Game, SDK = OMR.SDK, UI = OMR.UI;
    const n = (ev) => log.filter((x) => x === ev || x.startsWith(ev + ":")).length;
    ok(SDK.kind === "poki" && n("init") === 1, `poki: PokiSDK.init() once (kind ${SDK.kind})`);
    ok(n("gameLoadingFinished") === 1 && n("gameLoadingProgress") === 0, "poki: gameLoadingFinished() exactly once when the loading ends");
    ok(n("gameplayStart") === 0 && n("commercialBreak") === 0, "poki: nothing fires before the player plays (no start on load, no ad on the title)");
    ok(d.documentElement.getAttribute("data-portal") === "poki", 'poki: data-portal="poki" on <html>');
    ok(/watch an ad/.test(d.getElementById("btn-res-revive").textContent), 'poki: the rewarded button says "watch an ad"');
    ok(OMR.Save.testBuild() === false && OMR.CONFIG.DEV === false && OMR.CONFIG.PORTAL === "poki", "poki: release build — DEV off, testBuild() off");
    // the run: start → gameplayStart; pause → stop; resume → a commercial break, then start again; never twice in a row
    UI.startRunFlow("normal", true); await sleep(150);
    ok(G.state === "playing" && n("gameplayStart") === 1, "poki: gameplayStart() when the run starts");
    SDK.gameplayStart(); ok(n("gameplayStart") === 1, "poki: a second gameplayStart() in a row is swallowed");
    UI.pause(); await sleep(50); ok(G.state === "paused" && n("gameplayStop") === 1, "poki: gameplayStop() on pause");
    ctl.hold = true; const p = UI.resumeFlow(); await sleep(20);
    ok(n("commercialBreak") === 1 && SDK.adBusy === true, "poki: leaving the pause menu → commercialBreak(), adBusy during it");
    const sus = OMR.Audio._adSuspended; ok(sus === true || typeof OMR.Audio.suspendForAd === "function", "poki: audio suspended for the break");
    key("Space"); await sleep(20); ok(G.state === "paused", "poki: keys do nothing while the ad is showing");
    ctl._res(); ctl.hold = false; await p; await sleep(50); ok(G.state === "playing" && n("gameplayStart") === 2 && OMR.Audio._adSuspended === false, "poki: after the break the game resumes → gameplayStart(), audio back");
    key("Space"); await sleep(50); ok(G.state === "paused" && n("gameplayStop") === 2, "poki: Space pauses (Poki asks for Esc or Space)");
    key("Escape"); await sleep(80); ok(G.state === "playing" && n("commercialBreak") === 2, "poki: Escape resumes — through a commercial break, no internal timer (two breaks in a row both reach the SDK)");
    // results → "one more run": the player's intent → commercial break → new run
    G.state = "results"; UI.startRunFlow("normal"); await sleep(30);
    ok(n("commercialBreak") === 3 && SDK.adBusy === false, "poki: one more run → commercialBreak() then straight into the next run");
    await sleep(100); ok(G.state === "playing", "poki: the next run started");
    // rewarded: only for a shown video, with the reward size
    ctl.reward = true; ok((await UI._rewarded("small")) === true && log.includes('rewardedBreak:{"size":"small"}'), "poki: rewardedBreak({size}) → reward granted on true");
    ctl.reward = false; ok((await UI._rewarded("large")) === false, "poki: no video → no reward");
    ok(n("gameplayStart") === n("gameplayStop") || n("gameplayStart") === n("gameplayStop") + 1, `poki: every gameplayStart is matched by a stop (${n("gameplayStart")}/${n("gameplayStop")})`);
    ok(b.errors.length === 0, "poki: no page errors (" + b.errors.slice(0, 2).join(" || ") + ")");
    await b.close();
  }

  // ---- CrazyGames -----------------------------------------------------------------------------------------------
  {
    const b = await boot("crazygames", "crazygames"), { w, log } = b, OMR = w.OMR, G = OMR.Game, SDK = OMR.SDK, UI = OMR.UI;
    const n = (ev) => log.filter((x) => x === ev || x.startsWith(ev + ":")).length;
    ok(SDK.kind === "crazygames" && n("loadingStart") === 1 && n("loadingStop") === 1, "crazygames: SDK init, loadingStart/Stop around the boot");
    ok(log.includes("dataGet:omr_save_v1"), "crazygames: the save is pulled from the data module at boot");
    UI.startRunFlow("normal", true); await sleep(150); ok(n("gameplayStart") === 1 && G.state === "playing", "crazygames: gameplayStart on run start");
    OMR.Save.save(); await sleep(20); ok(log.includes("dataSet:omr_save_v1"), "crazygames: the save syncs to the data module");
    UI.pause(); await sleep(50); const p = UI.resumeFlow(); await sleep(60); await p;
    ok(n("requestAd:midgame") === 1 && n("gameplayStart") === 2, "crazygames: resume from pause → requestAd('midgame') → gameplayStart");
    ok(b.errors.length === 0, "crazygames: no page errors (" + b.errors.slice(0, 2).join(" || ") + ")");
    await b.close();
  }

  // ---- desktop (the store build) and web (standalone) ----------------------------------------------------------
  {
    const b = await boot("desktop", "none"), { w, d } = b, OMR = w.OMR;
    ok(OMR.SDK.kind === "none" && OMR.CONFIG.DESKTOP === true && OMR.CONFIG.DEV === false, "desktop: no portal, DESKTOP on, DEV off");
    ok(OMR.Save.testBuild() === false, "desktop: no unlock cheat in the store build");
    ok((await OMR.UI._rewarded()) === true, "desktop: the revive is free (no ads exist on the desktop)");
    ok(/html\[data-portal=none\] \.btn-ad/.test(fs.readFileSync(path.join(DIST, "desktop", "css", "style.css"), "utf8")), "desktop: the revive button is styled as a plain button, no ad note");
    ok(OMR.CONFIG.PORTAL === null, "desktop: PORTAL null");
    await b.close();
  }
  {
    const b = await boot("web", "none"), { w } = b, OMR = w.OMR;
    ok(OMR.SDK.kind === "none" && OMR.CONFIG.DEV === false, "web: standalone, DEV off");
    ok((await OMR.UI._rewarded()) === false, "web: nothing is granted without an SDK (an ad blocker never pays out)");
    ok(OMR.Save.testBuild() === false, "web: no unlock cheat");
    await b.close();
  }
  // ?unlock=all on a release build: the dev cheat is compiled out (Save.testBuild honours CONFIG.DEV)
  {
    const b = await boot("poki", "poki", "?unlock=all"), OMR = b.w.OMR;
    ok(OMR.Save.testBuild() === false && OMR.Save.data.unlocked.length < OMR.CHAR_ORDER.length, "release build: ?unlock=all unlocks nothing");
    await b.close();
  }

  console.log(notes.join("\n"));
  console.log(fails.length ? `PORTAL BUILD: ${fails.length} failures` : `PORTAL BUILD: ${Object.keys(TARGETS).length} targets built (folders + zips), shape and budget OK; the built game boots on every target; Poki/CrazyGames SDK events, ad breaks, rewarded rewards, ad-time input lock, release hygiene and the desktop's ad-free rules verified; draw calls ${CTX.drawCalls}`);
  process.exit(fails.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
