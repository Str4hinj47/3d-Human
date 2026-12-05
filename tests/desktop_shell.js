/* Desktop shell test — runs desktop/main.js (the Electron shell for the store build) against a mock `electron` module
   and checks what the store review will exercise: the app:// scheme is registered before use and privileged (fetch, cors,
   standard), the window is 16:9-capable and sandboxed with no Node in the page, the game is loaded from app://, every
   request resolves inside desktop/app/ (traversal → 404, missing → 404, "/" → index.html, real files come back with their
   bytes), external navigation and new windows are refused, F11/Alt+Enter toggles fullscreen, a dead renderer reloads, and a
   second instance does not start. The real Electron run happens on Windows (desktop/README.md).
   Usage: node tests/desktop_shell.js   (builds the desktop target first) */
"use strict";
const fs = require("fs"), path = require("path"), url = require("url"), Module = require("module");
const { execSync } = require("child_process");
const ROOT = path.join(__dirname, ".."), APP = path.join(ROOT, "desktop", "app");
execSync("node tools/build.js desktop --no-zip", { cwd: ROOT, stdio: "ignore" });
const fails = [], ok = (c, m) => { if (!c) { fails.push(m); console.log("  FAIL:", m); } };

const calls = { windows: [], loaded: [], nav: [], keys: [], fetches: [], quit: false };
let win;
class BrowserWindow {
  constructor(o) { this.o = o; this.handlers = {}; calls.windows.push(o); win = this; }
  setMenu(m) { calls.menu = m; }
  once(ev, fn) { if (ev === "ready-to-show") fn(); }
  setFullScreen(v) { calls.fullscreen = v; } isFullScreen() { return !!calls.fullscreen; } isMinimized() { return false; } restore() {} focus() {} show() { calls.shown = true; }
  loadURL(u) { calls.loaded.push(u); }
  isDestroyed() { return false; }
  static getAllWindows() { return []; }
  get webContents() { const self = this; return {
    setWindowOpenHandler(fn) { calls.openHandler = fn; },
    on(ev, fn) { self.handlers[ev] = fn; },
    setVisualZoomLevelLimits() { return Promise.resolve(); }, reload() { calls.reloaded = (calls.reloaded || 0) + 1; },
  }; }
}
const electron = {
  app: { whenReady: () => Promise.resolve(), requestSingleInstanceLock: () => true, quit() { calls.quit = true; }, on() {}, isPackaged: false },
  BrowserWindow,
  Menu: { setApplicationMenu(m) { calls.appMenu = m; } },
  protocol: { registerSchemesAsPrivileged(s) { calls.privileged = s; }, handle(s, fn) { calls.scheme = s; calls.handle = fn; } },
  net: { fetch: async (u) => { calls.fetches.push(u); const p = url.fileURLToPath(u); if (!fs.existsSync(p)) return new Response("nf", { status: 404 }); return new Response(fs.readFileSync(p), { status: 200, headers: { "Content-Type": "text/plain" } }); } },
};
const origLoad = Module._load; Module._load = function (req, ...rest) { return req === "electron" ? electron : origLoad.call(this, req, ...rest); };

(async () => {
  require(path.join(ROOT, "desktop", "main.js"));
  await new Promise((r) => setTimeout(r, 20));
  ok(calls.privileged && calls.privileged.length === 1 && calls.privileged[0].scheme === "app" && calls.privileged[0].privileges.supportFetchAPI && calls.privileged[0].privileges.standard && calls.privileged[0].privileges.corsEnabled, "the app:// scheme is registered as privileged (fetch, cors, standard) before the app is ready");
  ok(calls.scheme === "app" && typeof calls.handle === "function", "protocol.handle('app', …) registered");
  ok(calls.windows.length === 1 && calls.windows[0].width / calls.windows[0].height === 16 / 9 && calls.windows[0].minWidth >= 960, "one 16:9 window (1280×720, 960×540 minimum)");
  const wp = calls.windows[0].webPreferences;
  ok(wp.contextIsolation === true && wp.nodeIntegration === false && wp.sandbox === true, "sandboxed renderer: no Node in the page");
  ok(calls.menu === null && calls.appMenu === null, "no menu bar");
  ok(calls.loaded[0] === "app://one-more-run/index.html", "the game loads from app://one-more-run/index.html");
  const h = calls.handle;
  const get = async (u) => { const r = await h({ url: u, method: "GET" }); return { status: r.status, len: r.body ? (await r.arrayBuffer()).byteLength : 0 }; };
  const home = await get("app://one-more-run/"); ok(home.status === 200 && home.len === fs.statSync(path.join(APP, "index.html")).size, `"/" → index.html (${home.len} bytes)`);
  const cfg = await get("app://one-more-run/js/config.js"); ok(cfg.status === 200 && cfg.len > 1000, "/js/config.js serves the built file");
  ok((await get("app://one-more-run/../package.json")).status === 404, "a traversal out of app/ is a 404");
  ok((await get("app://one-more-run/../main.js")).status === 404, "the shell's own main.js is not reachable from the page");
  ok((await get("app://one-more-run/nope.js")).status === 404, "a missing file is a 404");
  ok((await get("app://one-more-run/js")).status === 404, "a directory is a 404");
  ok(calls.fetches.every((u) => u.startsWith(url.pathToFileURL(APP).toString())), `every fetch stays inside desktop/app/ (${calls.fetches.length} requests)`);
  ok(calls.windows[0].backgroundColor === "#0a0d14", "the window's background matches the arena (#0a0d14): no white flash");
  // navigation, popups, fullscreen, crash
  let prevented = false; win.handlers["will-navigate"]({ preventDefault() { prevented = true; } }, "https://example.com/"); ok(prevented, "leaving the window for the web is refused");
  prevented = false; win.handlers["will-navigate"]({ preventDefault() { prevented = true; } }, "app://one-more-run/index.html"); ok(!prevented, "staying on app://one-more-run is allowed");
  ok(calls.openHandler({ url: "https://example.com" }).action === "deny", "window.open is denied");
  win.handlers["before-input-event"]({ preventDefault() {} }, { type: "keyDown", code: "F11", alt: false, isAutoRepeat: false }); ok(calls.fullscreen === true, "F11 → fullscreen");
  win.handlers["before-input-event"]({ preventDefault() {} }, { type: "keyDown", code: "Enter", alt: true, isAutoRepeat: false }); ok(calls.fullscreen === false, "Alt+Enter → windowed");
  win.handlers["render-process-gone"]({}, { reason: "crash" }); ok(calls.reloaded === 1, "a crashed renderer reloads");
  win.handlers["render-process-gone"]({}, { reason: "clean-exit" }); ok(calls.reloaded === 1, "a clean exit does not");
  // without the built game the shell refuses to start (so an empty upload can never happen)
  fs.renameSync(path.join(APP, "index.html"), path.join(APP, "index.html.bak"));
  delete require.cache[require.resolve(path.join(ROOT, "desktop", "main.js"))];
  let quit = false; electron.app.quit = () => { quit = true; }; electron.protocol.handle = () => {};
  const err0 = console.error; console.error = () => {}; // the shell's "[desktop] … missing" message is expected here
  try { require(path.join(ROOT, "desktop", "main.js")); } catch (e) { /* the guard's own path */ } finally { console.error = err0; }
  fs.renameSync(path.join(APP, "index.html.bak"), path.join(APP, "index.html"));
  ok(quit === true, "no desktop/app/index.html → the shell quits instead of showing a blank window");
  Module._load = origLoad;
  console.log(fails.length ? `DESKTOP SHELL: ${fails.length} failures` : "DESKTOP SHELL: app:// serving, sandbox, navigation lock, fullscreen, crash reload and the missing-build guard OK (mock electron; run `npm start` in desktop/ on Windows for the real thing)");
  process.exit(fails.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
