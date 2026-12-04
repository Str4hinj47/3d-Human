/* End-to-end DOM flow test — runs the real game/index.html inside jsdom (a real DOM implementation)
   and drives the UI: boot → play → level-ups → chest → pause → death → results → heroes/upgrades/codex → share.
   Serves game/ itself with no-store headers, so it does not depend on the preview server.
   Usage: npm install && node tests/dom_flow.js      (needs the jsdom devDependency) */
"use strict";
const http = require("http"), fs = require("fs"), path = require("path");
let JSDOM, VirtualConsole;
try { ({ JSDOM, VirtualConsole } = require("jsdom")); } catch (e) { console.log("dom_flow: jsdom not installed — run `npm install` (devDependency). Skipping."); process.exit(0); }

const ROOT = path.join(__dirname, "..", "game");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".json": "application/json" };

// ---- in-process static server with no-store headers --------------------------------
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split("?")[0]).replace(/^\/+/, "") || "index.html");
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end("nf"); }
  res.writeHead(200, { "Content-Type": TYPES[path.extname(p)] || "application/octet-stream", "Cache-Control": "no-store" });
  fs.createReadStream(p).pipe(res);
});

// ---- Canvas2D stand-in: records draw calls, throws on unknown members like a browser wouldn't, but catches typos
const CTX_M = new Set(["arc", "arcTo", "beginPath", "bezierCurveTo", "clearRect", "clip", "closePath", "createConicGradient", "createImageData", "createLinearGradient", "createPattern", "createRadialGradient", "drawImage", "ellipse", "fill", "fillRect", "fillText", "getImageData", "getLineDash", "getTransform", "isPointInPath", "isPointInStroke", "lineTo", "measureText", "moveTo", "putImageData", "quadraticCurveTo", "rect", "reset", "resetTransform", "restore", "rotate", "save", "scale", "setLineDash", "setTransform", "stroke", "strokeRect", "strokeText", "transform", "translate"]);
const CTX_P = new Set("canvas direction fillStyle filter font globalAlpha globalCompositeOperation imageSmoothingEnabled lineCap lineDashOffset lineJoin lineWidth miterLimit shadowBlur shadowColor shadowOffsetX shadowOffsetY strokeStyle textAlign textBaseline".split(" "));
let drawCalls = 0; const unknown = new Set();
function makeCtx(canvas) {
  const store = {};
  return new Proxy(store, {
    get(t, k) {
      if (typeof k === "symbol") return undefined;
      if (k === "canvas") return canvas;
      if (/^create(Linear|Radial|Conic)Gradient$/.test(k)) return () => ({ addColorStop() {} });
      if (k === "createPattern") return () => ({});
      if (k === "createImageData") return () => ({ data: new Uint8ClampedArray(4), width: 1, height: 1 });
      if (k === "measureText") return () => ({ width: 10 });
      if (CTX_M.has(k)) return () => { drawCalls++; };
      if (CTX_P.has(k)) return t[k];
      unknown.add(String(k)); throw new TypeError(`ctx.${String(k)} is not a CanvasRenderingContext2D member`);
    },
    set(t, k, v) { if (typeof k !== "symbol" && !CTX_P.has(k)) { unknown.add(String(k)); throw new TypeError(`ctx.${String(k)} is not settable`); } t[k] = v; return true; },
  });
}

const errors = [], fails = [];
const ok = (c, m) => { if (!c) { fails.push(m); console.log("  FAIL:", m); } };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const port = server.address().port;
  const vc = new VirtualConsole();
  vc.on("error", (...a) => errors.push("console.error: " + a.map(String).join(" ").split("\n").slice(0, 3).join(" | ")));
  vc.on("jsdomError", (e) => { const s = String((e && (e.stack || e.message)) || e); if (!/Not implemented/.test(s)) errors.push("jsdomError: " + s.split("\n").slice(0, 3).join(" | ")); });
  vc.on("log", (...a) => { const s = a.map(String).join(" "); if (!/Not implemented/.test(s)) console.log("   [page log]", s.slice(0, 140)); });

  const dom = await JSDOM.fromURL(`http://127.0.0.1:${port}/index.html`, {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(window) {
      window.HTMLCanvasElement.prototype.getContext = function () { return (this.__ctx = this.__ctx || makeCtx(this)); };
      window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
      window.addEventListener("error", (e) => errors.push("window.onerror: " + ((e.error && e.error.stack) || e.message)));
      window.addEventListener("unhandledrejection", (e) => errors.push("unhandledrejection: " + ((e.reason && e.reason.stack) || String(e.reason))));
    },
  });
  const w = dom.window, d = w.document, OMR = () => w.OMR, G = () => w.OMR.Game, UI = () => w.OMR.UI;
  const click = (sel) => { const n = typeof sel === "string" ? d.querySelector(sel) : sel; if (!n) { fails.push("click target missing: " + sel); return false; } n.dispatchEvent(new w.MouseEvent("click", { bubbles: true, cancelable: true })); return true; };
  const visible = (id) => !d.getElementById(id).classList.contains("hidden");
  const noBadText = (rootSel, label) => { const t = d.querySelector(rootSel).textContent; ok(!/undefined|NaN|\[object/.test(t), `${label}: no undefined/NaN in text`); };

  // ---- boot ----
  for (let i = 0; i < 60 && visible("loading"); i++) await sleep(100);
  ok(!visible("loading"), "loading overlay hidden after boot");
  ok(visible("screen-title"), "title screen visible");
  ok(d.querySelectorAll("svg.ic").length >= 30, "static icons injected (" + d.querySelectorAll("svg.ic").length + ")");
  noBadText("#screen-title", "title");
  console.log("boot ok · title:", d.getElementById("t-char-name").textContent, "·", d.getElementById("codex-badge").textContent);

  // ---- title → upgrades / codex / heroes overlays ----
  click("#btn-upgrades"); await sleep(50); ok(visible("screen-upgrades"), "upgrades opens"); ok(d.querySelectorAll(".up-item").length === OMR().META.length, "10 upgrade rows"); noBadText("#screen-upgrades", "upgrades");
  click("#screen-upgrades [data-close]"); await sleep(50); ok(visible("screen-title"), "close returns to title");
  click("#btn-codex"); await sleep(50); ok(visible("screen-codex"), "codex opens"); ok(d.querySelectorAll(".codex-item").length === Object.keys(OMR().WEAPONS).length, "codex weapon tiles");
  click("#codex-tabs button:nth-child(3)"); await sleep(50); ok(d.querySelectorAll(".codex-item").length === Object.keys(OMR().EVOLUTIONS).length, "codex evolutions tab"); noBadText("#screen-codex", "codex");
  click("#screen-codex [data-close]"); await sleep(50);
  click("#btn-chars"); await sleep(50); ok(visible("screen-chars"), "heroes opens"); ok(d.querySelectorAll(".char-card").length === 14, "14 hero cards"); noBadText("#screen-chars", "heroes");
  click("#screen-chars [data-close]"); await sleep(50); ok(visible("screen-title"), "back to title");
  console.log("title overlays ok");

  // ---- settings toggles ----
  const sfx0 = OMR().Save.data.settings.sfx; click("#btn-sfx"); await sleep(20); ok(OMR().Save.data.settings.sfx === !sfx0, "sfx toggle flips setting"); click("#btn-sfx");
  ok(d.getElementById("btn-sfx").getAttribute("aria-pressed") === "true", "aria-pressed reflects state");

  // ---- play → level-ups → chest → pause → death → results (fast-forwarded through Game.step) ----
  click("#btn-play"); await sleep(100);
  ok(G().state === "playing" || G().state === "levelup", "run started (state=" + G().state + ")");
  ok(visible("hud"), "HUD visible");
  let picks = 0, paused = false, chestShown = false, guard = 0;
  while (G().state !== "results" && guard++ < 400000) {
    if (G().state === "dying") { G().step(1 / 60); continue; } // death animation → results
    if (G().state === "levelup") {
      if (picks === 0) { ok(d.querySelectorAll("#lu-cards .card").length === 3, "3 level-up cards"); ok(visible("screen-levelup"), "level-up screen visible"); noBadText("#screen-levelup", "level-up"); }
      const card = d.querySelector("#lu-cards .card"); if (card) card.dispatchEvent(new w.MouseEvent("click", { bubbles: true })); picks++;
      if (picks === 3 && !chestShown) { chestShown = true; UI().showChest([{ kind: "weapon", id: "sword", level: 2 }, { kind: "evo", id: "bladesaw", from: "sword" }], 30, G()); ok(!visible("chest-reveal") === false, "chest overlay shown"); noBadText("#chest-reveal", "chest"); }
      continue;
    }
    if (G().state === "playing") {
      // kite in a circle so the run lasts long enough to see several level-ups, then stand still to die
      const t = G().time; if (picks < 6) { OMR().Input.dx = Math.cos(t * 0.9); OMR().Input.dy = Math.sin(t * 0.9); } else { OMR().Input.dx = 0; OMR().Input.dy = 0; }
      if (!paused && picks >= 2) { paused = true; UI().pause(); ok(visible("screen-pause"), "pause screen visible"); noBadText("#screen-pause", "pause"); click("#btn-p-music"); click("#btn-p-music"); click("#btn-resume"); await sleep(50); ok(G().state === "playing", "resumed"); }
      G().step(1 / 60);
    }
  }
  ok(G().state === "results", "run ended in results (state=" + G().state + ", time=" + OMR().CONFIG.fmtTime(G().time) + ", picks=" + picks + ")");
  ok(picks >= 3, "at least 3 level-ups happened (" + picks + ")");
  await sleep(100);
  ok(visible("screen-results"), "results screen visible"); noBadText("#screen-results", "results");
  ok(/\d/.test(d.getElementById("res-time").textContent), "results time: " + d.getElementById("res-time").textContent.trim());
  ok(d.getElementById("res-next").textContent.trim().length > 0, "results next-goal line: " + d.getElementById("res-next").textContent.trim());
  ok(d.getElementById("res-coins").querySelector("svg") && /\d/.test(d.getElementById("res-coins").textContent), "results coins: " + d.getElementById("res-coins").textContent.trim());
  console.log("run ok ·", d.getElementById("res-title").textContent, d.getElementById("res-time").textContent.trim(), "·", d.getElementById("res-near").textContent, "· next:", d.getElementById("res-next").textContent.trim());

  // ---- results → heroes (buy/equip) → upgrades (buy) → share ----
  OMR().Save.data.coins = 5000; UI().refreshResultsCoins();
  click("#btn-res-chars"); await sleep(50); ok(visible("screen-chars"), "heroes from results");
  const scout = d.querySelector(".char-card:nth-child(2)"); click(scout); await sleep(30);
  ok(OMR().Save.data.unlocked.includes("scout"), "scout bought with coins");
  click(d.querySelector(".char-detail [data-hero='equip']") || d.querySelector(".char-card:nth-child(2)")); await sleep(30);
  ok(OMR().Save.data.char === "scout", "scout equipped via detail button"); ok(d.querySelector(".char-card.sel .equiptag") !== null, "equipped card shows check badge");
  noBadText("#char-detail", "hero detail");
  click("#screen-chars [data-close]"); await sleep(50); ok(visible("screen-results"), "back to results from heroes");
  click("#btn-res-upgrades"); await sleep(50); ok(visible("screen-upgrades"), "upgrades from results");
  const buy = d.querySelector(".up-buy:not([disabled])"); click(buy); await sleep(30); ok(Object.values(OMR().Save.data.upgrades).some((v) => v > 0), "upgrade bought");
  click("#screen-upgrades [data-close]"); await sleep(50); ok(visible("screen-results"), "back to results from upgrades");
  click("#btn-res-share"); await sleep(50); const share = UI().shareText(G().lastResult); ok(share.split("\n").length >= 3 && !/\p{Extended_Pictographic}/u.test(share), "share text clean:\n" + share.split("\n").map((l) => "      | " + l).join("\n"));

  // ---- one more run → quit to menu ----
  click("#btn-again"); await sleep(150); ok(G().state === "playing" || G().state === "levelup", "one more run restarts");
  UI().pause(); click("#btn-quit"); await sleep(50); ok(visible("screen-title"), "quit returns to title");
  ok(d.getElementById("t-char-name").textContent === "Scout", "title shows equipped hero: " + d.getElementById("t-char-name").textContent);

  // ---- emoji sweep over the live DOM ----
  const EMOJI = /\p{Extended_Pictographic}|\u2600-\u27BF|\u2B00-\u2BFF/;
  const hit = [...d.querySelectorAll("body *")].filter((n) => n.children.length === 0 && EMOJI.test(n.textContent) && !n.closest(".ic-emo")).map((n) => n.textContent.trim().slice(0, 30));
  ok(hit.length === 0, "emoji only inside .ic-emo powerup icons" + (hit.length ? ": " + hit.join(", ") : ""));
  ok(d.querySelectorAll(".ic-emo").length > 0, "powerup emoji present in DOM (" + d.querySelectorAll(".ic-emo").length + ")");

  // ---- developer mode: ?dev=1 unlocks everything for skin testing ----
  { const failsBefore = fails.length;
    const dom2 = await JSDOM.fromURL(`http://127.0.0.1:${port}/index.html?dev=1`, {
      runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
      beforeParse(window) {
        window.HTMLCanvasElement.prototype.getContext = function () { return (this.__ctx = this.__ctx || makeCtx(this)); };
        window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
        window.confirm = () => false;
      },
    });
    const w2 = dom2.window, d2 = w2.document;
    for (let i = 0; i < 60 && !d2.getElementById("loading").classList.contains("hidden"); i++) await sleep(100);
    const OM2 = w2.OMR, G2 = OM2.Game;
    ok(OM2.Dev && OM2.Dev.enabled, "?dev=1 enables developer mode");
    ok(!d2.getElementById("dev-panel").classList.contains("hidden"), "developer panel visible on the title screen");
    d2.querySelector('[data-dev="unlock"]').click(); await sleep(30);
    ok(OM2.Save.data.unlocked.length === OM2.CHAR_ORDER.length, "Unlock all heroes → " + OM2.Save.data.unlocked.length + " unlocked");
    const coins0 = OM2.Save.data.coins; d2.querySelector('[data-dev="coins"]').click(); await sleep(30);
    ok(OM2.Save.data.coins === coins0 + 10000, "+10k coins");
    d2.querySelector('[data-dev="meta"]').click(); await sleep(30);
    ok(OM2.META.every((m) => OM2.Save.data.upgrades[m.id] === m.max), "Max upgrades");
    d2.querySelector('[data-dev="codex"]').click(); await sleep(30);
    ok(OM2.Save.discoveredCount() === OM2.Save.totalCodex(), "Reveal codex (" + OM2.Save.discoveredCount() + "/" + OM2.Save.totalCodex() + ")");
    d2.querySelector('[data-dev="weapons"]').click(); await sleep(30);
    ok(OM2.Dev.allWeapons === true && d2.querySelector('[data-dev-state="weapons"]').textContent === "on", "all-weapons toggle shows on");
    d2.getElementById("btn-chars").click(); await sleep(50);
    ok(d2.querySelectorAll(".char-card").length === OM2.CHAR_ORDER.length && d2.querySelectorAll(".char-card.locked, .char-card[data-locked=\"1\"]").length === 0, "heroes screen: every hero selectable");
    d2.querySelector("#screen-chars [data-close]").click(); await sleep(50);
    ok(!d2.getElementById("dev-panel").classList.contains("hidden"), "panel back after closing the heroes screen");
    d2.getElementById("btn-play").click(); await sleep(150);
    ok(G2.state === "playing" && G2.weapons.length === OM2.CONFIG.WEAPON_SLOTS, "run starts with every weapon slot filled (" + G2.weapons.length + ")");
    ok(d2.getElementById("dev-panel").classList.contains("hidden"), "panel hidden during a run");
    w2.dispatchEvent(new w2.KeyboardEvent("keydown", { key: "F9" })); await sleep(30);
    ok(OM2.Dev.god === true, "F9 toggles god mode");
    const hp0 = G2.player.hp; G2.hurtPlayer(50); ok(G2.player.hp === hp0, "god mode: no damage");
    w2.dispatchEvent(new w2.KeyboardEvent("keydown", { key: "F7" })); await sleep(50);
    ok(G2.state === "levelup" && !d2.getElementById("screen-levelup").classList.contains("hidden"), "F7 opens the level-up screen");
    OM2.UI.pickByKey(1); await sleep(50);
    ok(G2.state === "playing", "pick resumes");
    w2.close();
    // and a normal boot never shows it
    const dom3 = await JSDOM.fromURL(`http://127.0.0.1:${port}/index.html`, { runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
      beforeParse(window) { window.HTMLCanvasElement.prototype.getContext = function () { return (this.__ctx = this.__ctx || makeCtx(this)); }; window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} }); } });
    const w3 = dom3.window, d3 = w3.document;
    for (let i = 0; i < 60 && !d3.getElementById("loading").classList.contains("hidden"); i++) await sleep(100);
    ok(d3.getElementById("dev-panel").classList.contains("hidden") && !w3.OMR.Dev.enabled, "without ?dev the panel stays hidden");
    w3.close();
    console.log(`developer mode: ${fails.length - failsBefore === 0 ? "all checks passed" : (fails.length - failsBefore) + " FAILED"} (unlock-all, coins, meta, codex, all-weapons run, F7/F9, hidden without ?dev)`);
  }

  console.log(`\ndraw calls: ${drawCalls} · unknown ctx members: ${[...unknown].join(", ") || "none"}`);
  if (errors.length) { console.log("ERRORS (" + errors.length + "):"); for (const e of errors.slice(0, 8)) console.log("  " + e); }
  console.log(fails.length || errors.length ? `DOM FLOW: ${fails.length} failed checks, ${errors.length} errors` : "DOM FLOW: all checks passed, no page errors");
  w.close(); server.close();
  process.exit(fails.length || errors.length ? 1 : 0);
})().catch((e) => { console.error("dom_flow crashed:", e); process.exit(1); });
