/* =====================================================================
   ONE MORE RUN — desktop shell (Electron)
   Packages the web build for the app stores (Epic Games Store first). One BrowserWindow
   serves desktop/app/ — the "desktop" target of tools/build.js: no portal SDK, no ads,
   a free revive — over the app:// scheme, so fetch() (the audio samples) and localStorage
   (the save) behave exactly as on a website; the game itself is unchanged.

   Run:        npm install && npm start            (after `node tools/build.js desktop` at the repo root)
   Windows:    npm run dist:win   → release/win-unpacked/  (upload this folder with Epic's BuildPatchTool;
                                                     launch command "One More Run.exe", no arguments)
   macOS:      npm run dist:mac  → release/One More Run-<version>-mac.zip (sign + notarise on a Mac first)
   ===================================================================== */
"use strict";
const { app, BrowserWindow, Menu, protocol, net } = require("electron");
const path = require("path"), fs = require("fs"), url = require("url");

const APP = path.join(__dirname, "app"); // tools/build.js desktop → desktop/app/ (index.html at its root)
const SCHEME = "app", HOST = "one-more-run", HOME = `${SCHEME}://${HOST}/index.html`;
protocol.registerSchemesAsPrivileged([{ scheme: SCHEME, privileges: { standard: true, secure: true, supportFetchAPI: true, corsEnabled: true, stream: true } }]);

if (!fs.existsSync(path.join(APP, "index.html"))) {
  console.error(`[desktop] ${APP}/index.html is missing — run \`node tools/build.js desktop\` in the repository root first.`);
  app.quit();
}

// app://one-more-run/<file> → desktop/app/<file>, nothing outside it (the game never requests anything else; there is no network)
function handle(request) {
  try {
    const rel = decodeURIComponent(new URL(request.url).pathname || "/");
    const file = path.normalize(path.join(APP, rel === "/" ? "/index.html" : rel));
    if (!file.startsWith(APP + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return new Response("not found", { status: 404 });
    return net.fetch(url.pathToFileURL(file).toString()); // Electron's file fetch: right MIME types, ranges, asar-aware
  } catch (e) { return new Response("bad request", { status: 400 }); }
}

let win = null;
function createWindow() {
  win = new BrowserWindow({
    width: 1280, height: 720, minWidth: 960, minHeight: 540, // 16:9 minimum; scales to any monitor up to 4K (the canvas is fluid)
    backgroundColor: "#0a0d14", title: "One More Run", autoHideMenuBar: true, show: false,
    icon: fs.existsSync(path.join(__dirname, "icon.ico")) ? path.join(__dirname, "icon.ico") : undefined,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, spellcheck: false, devTools: !app.isPackaged },
  });
  win.setMenu(null); // no menu bar: the game's own pause menu (P / Space / Esc) is the whole UI
  win.once("ready-to-show", () => win.show());
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" })); // nothing ever opens a second window or an external page
  win.webContents.on("will-navigate", (e, u) => { if (!u.startsWith(`${SCHEME}://${HOST}/`)) e.preventDefault(); });
  win.webContents.on("before-input-event", (e, input) => { // F11 or Alt+Enter: fullscreen (the one thing a store build adds)
    if (input.type === "keyDown" && !input.isAutoRepeat && (input.code === "F11" || (input.alt && input.code === "Enter"))) { e.preventDefault(); win.setFullScreen(!win.isFullScreen()); }
  });
  win.webContents.on("render-process-gone", (_e, d) => { if (d.reason !== "clean-exit" && win && !win.isDestroyed()) win.webContents.reload(); });
  win.webContents.setVisualZoomLevelLimits(1, 1).catch(() => {});
  win.loadURL(HOME);
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) app.quit();
else {
  app.on("second-instance", () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
  app.whenReady().then(() => {
    Menu.setApplicationMenu(null);
    protocol.handle(SCHEME, handle);
    createWindow();
    app.on("activate", () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
  });
}
app.on("window-all-closed", () => app.quit());
