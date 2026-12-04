/* Pixel-level DOM test — boots the real game/index.html in jsdom with Skia-backed (<canvas> → @napi-rs/canvas)
   contexts, opens the Heroes screen, lets requestAnimationFrame run, and asserts every portrait canvas has
   painted pixels. Proxy-based stubs can't see "drawn nothing" bugs; this can.
   Usage: npm install && node tests/dom_pixels.js      (needs the jsdom + @napi-rs/canvas devDependencies) */
"use strict";
const http = require("http"), fs = require("fs"), path = require("path");
let JSDOM, VirtualConsole, Canvas;
try { ({ JSDOM, VirtualConsole } = require("jsdom")); ({ Canvas } = require("@napi-rs/canvas")); }
catch (e) { console.log("dom_pixels: jsdom/@napi-rs/canvas not installed — run `npm install`. Skipping."); process.exit(0); }

const ROOT = path.join(__dirname, "..", "game");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split("?")[0]).replace(/^\/+/, "") || "index.html");
  if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); return res.end("nf"); }
  res.writeHead(200, { "Content-Type": TYPES[path.extname(p)] || "text/plain", "Cache-Control": "no-store" }); fs.createReadStream(p).pipe(res);
});

// ---- Skia-backed canvases -------------------------------------------------------------
const backing = new WeakMap();
function backingFor(el) {
  let b = backing.get(el); const w = Math.max(1, el.width || 300), h = Math.max(1, el.height || 150);
  if (!b) { b = new Canvas(w, h); backing.set(el, b); }
  else if (b.width !== w || b.height !== h) { b.width = w; b.height = h; } // resize in place: like a browser, the context stays valid and the bitmap is cleared
  return b;
}
const toBacking = (v) => (v && v.tagName === "CANVAS" ? backingFor(v) : v);
const wrapCtx = (ctx) => new Proxy(ctx, {
  get(t, k) { const v = t[k]; if (typeof v !== "function") return v;
    if (k === "createPattern") return (...a) => t.createPattern(toBacking(a[0]), a[1]);
    if (k === "drawImage") return (...a) => t.drawImage(toBacking(a[0]), ...a.slice(1));
    return v.bind(t); },
  set(t, k, v) { t[k] = v; return true; },
});
const opaquePx = (el) => { const c = backingFor(el), img = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < img.length; i += 4) if (img[i] > 20) n++; return n; };

const errors = [], fails = [];
const ok = (c, m) => { if (!c) { fails.push(m); console.log("  FAIL:", m); } };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const vc = new VirtualConsole();
  vc.on("error", (...a) => errors.push("console.error: " + a.map(String).join(" ").split("\n").slice(0, 3).join(" | ")));
  vc.on("jsdomError", (e) => { const s = String((e && (e.stack || e.message)) || e); if (!/Not implemented/.test(s)) errors.push("jsdomError: " + s.split("\n").slice(0, 3).join(" | ")); });
  const dom = await JSDOM.fromURL(`http://127.0.0.1:${server.address().port}/index.html`, {
    runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(window) {
      const proto = window.HTMLCanvasElement.prototype;
      proto.getContext = function () { return wrapCtx(backingFor(this).getContext("2d")); };
      // Like a browser, assigning canvas.width/height resizes (and clears) the bitmap immediately, keeping the context valid.
      for (const k of ["width", "height"]) {
        const desc = Object.getOwnPropertyDescriptor(proto, k); if (!desc || !desc.set) continue;
        Object.defineProperty(proto, k, { configurable: true, get() { return desc.get.call(this); }, set(v) { desc.set.call(this, v); if (backing.has(this)) backingFor(this); } });
      }
      window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
      window.addEventListener("error", (e) => errors.push("window.onerror: " + ((e.error && e.error.stack) || e.message)));
    },
  });
  const w = dom.window, d = w.document;
  for (let i = 0; i < 60 && !d.getElementById("loading").classList.contains("hidden"); i++) await sleep(100);
  ok(d.getElementById("loading").classList.contains("hidden"), "booted");

  // Title portrait (drawn by main.js's loop)
  await sleep(400);
  const tp = d.getElementById("t-portrait");
  ok(opaquePx(tp) > 150, `title portrait painted (${opaquePx(tp)} px)`);

  // Heroes screen: every card + the detail panel must have pixels, both immediately and after animation frames
  d.getElementById("btn-chars").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  const cards = [...d.querySelectorAll(".char-card")];
  ok(cards.length === 14, "14 hero cards");
  ok((w.OMR.UI._portraits || []).length === 14, "portrait loop has 14 targets (not cleared by startPortraitLoop)");
  const immediate = cards.map((c) => opaquePx(c.querySelector("canvas")));
  ok(immediate.every((n) => n > 300), "all card portraits painted synchronously on open (min " + Math.min(...immediate) + " px)");
  await sleep(500);
  const after = cards.map((c) => opaquePx(c.querySelector("canvas")));
  ok(after.every((n) => n > 300), "all card portraits still painted after animation frames (min " + Math.min(...after) + " px)");
  ok(opaquePx(d.querySelector("#char-detail canvas")) > 800, "detail portrait painted");
  // locked cards are desaturated by CSS, not by drawing — their bitmaps must still contain pixels
  console.log("portraits:", cards.map((c, i) => `${c.querySelector(".nm").textContent}=${after[i]}`).join(" "));

  // Equipping a different hero re-renders the grid: portraits must survive the re-render
  const S = w.OMR.Save.data; S.unlocked = w.OMR.CHAR_ORDER.slice(); S.coins = 99999; w.OMR.UI.onCharCard("dawnbringer");
  const re = [...d.querySelectorAll(".char-card")].map((c) => opaquePx(c.querySelector("canvas")));
  ok(re.every((n) => n > 300), "portraits repainted after buy/equip re-render (min " + Math.min(...re) + " px)");

  // In-run: the player sprite must be drawn by Render.draw() into the game canvas after a few steps
  d.getElementById("screen-chars").querySelector("[data-close]").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  await sleep(50);
  d.getElementById("btn-play").dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
  await sleep(300);
  const game = d.getElementById("game");
  ok(opaquePx(game) > game.width * game.height * 0.5, `game canvas painted (${opaquePx(game)} px of ${game.width * game.height})`);

  if (errors.length) { console.log("ERRORS (" + errors.length + "):"); errors.slice(0, 6).forEach((e) => console.log("  " + e)); }
  console.log(fails.length || errors.length ? `DOM PIXELS: ${fails.length} failed checks, ${errors.length} errors` : "DOM PIXELS: all portraits and the game canvas paint pixels");
  w.close(); server.close();
  process.exit(fails.length || errors.length ? 1 : 0);
})().catch((e) => { console.error("dom_pixels crashed:", e); process.exit(1); });
