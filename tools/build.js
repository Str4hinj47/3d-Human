#!/usr/bin/env node
// Production builds for the portals — one folder + one zip per target, index.html at the root:
//
//   node tools/build.js              # every target
//   node tools/build.js poki         # just one (poki | crazygames | desktop | web)
//   node tools/build.js --no-zip     # folders only
//
//   poki         Poki for Developers: <script src="https://game-cdn.poki.com/scripts/v2/poki-sdk.js"> in <head>,
//                window.OMR_BUILD={portal:"poki"} → js/sdk.js talks to PokiSDK only (no other external request exists)
//   crazygames   CrazyGames: their SDK v3 <script> in <head>, OMR_BUILD={portal:"crazygames"}
//   desktop      the Electron build for the app stores (desktop/): no portal, no ads — free revive, 2× coins hidden
//   web          standalone (itch.io, your own site): no portal SDK
//
// What a build does to the sources: JS minified (esbuild, es2019), CSS minified, the ?v= cache-busters dropped,
// an inline OMR_BUILD flag + the portal SDK tag injected first in <head>, the audio folder copied as is (only one of
// ogg/mp3 is ever fetched per browser), a data: favicon so nothing 404s on a CDN, and the result zipped.
// Release builds also lose the dev cheats (config.DEV=false → no ?unlock=all, no preview-host unlock).
const fs = require("fs"), path = require("path"), { execSync } = require("child_process");
const esbuild = require(require.resolve("esbuild", { paths: [process.cwd()] }));

const ROOT = path.join(__dirname, ".."), SRC = path.join(ROOT, "game"), DIST = path.join(ROOT, "dist");
const args = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const NO_ZIP = process.argv.includes("--no-zip");
const TARGETS = {
  poki:        { build: { portal: "poki" },        head: '<script src="https://game-cdn.poki.com/scripts/v2/poki-sdk.js"></script>' },
  crazygames:  { build: { portal: "crazygames" },  head: '<script src="https://sdk.crazygames.com/crazygames-sdk-v3.js"></script>' },
  desktop:     { build: { portal: null, desktop: true }, head: "", app: path.join(ROOT, "desktop", "app") },
  web:         { build: { portal: "none" },        head: "" },
};
const want = args.length ? args : Object.keys(TARGETS);
for (const t of want) if (!TARGETS[t]) { console.error(`unknown target "${t}" (poki | crazygames | desktop | web)`); process.exit(2); }

const JS_ORDER = ["config", "icons", "rng", "sdk", "audio", "input", "save", "director", "game", "render", "ui", "main"];
const MB = (n) => (n / 1048576).toFixed(2) + " MB";
const dirSize = (d) => fs.readdirSync(d, { withFileTypes: true }).reduce((n, e) => n + (e.isDirectory() ? dirSize(path.join(d, e.name)) : fs.statSync(path.join(d, e.name)).size), 0);

function buildOne(name) {
  const T = TARGETS[name], out = path.join(DIST, name);
  fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(path.join(out, "js"), { recursive: true }); fs.mkdirSync(path.join(out, "css"), { recursive: true });

  // ---- index.html: build flag + portal SDK first in <head>, cache-busters dropped, data: favicon
  let html = fs.readFileSync(path.join(SRC, "index.html"), "utf8");
  const inject = `<script>window.OMR_BUILD=${JSON.stringify(T.build)};</script>${T.head ? "\n" + T.head : ""}\n<link rel="icon" href="data:,">\n`;
  if (!html.includes("<head>")) throw new Error("index.html: no <head>");
  html = html.replace("<head>", "<head>\n" + inject);
  html = html.replace(/\?v=\d+/g, "");
  if (/https?:\/\//.test(html.replace(/https?:\/\/(game-cdn\.poki\.com|sdk\.crazygames\.com|www\.w3\.org)\/[^\s"'()<>]*/g, ""))) throw new Error("index.html: an external URL would be a request Poki blocks");
  fs.writeFileSync(path.join(out, "index.html"), html);

  // ---- css + js: minified
  fs.writeFileSync(path.join(out, "css", "style.css"), esbuild.transformSync(fs.readFileSync(path.join(SRC, "css", "style.css"), "utf8"), { loader: "css", minify: true }).code);
  for (const f of JS_ORDER) {
    const src = fs.readFileSync(path.join(SRC, "js", f + ".js"), "utf8");
    const r = esbuild.transformSync(src, { loader: "js", minify: true, target: "es2019", charset: "utf8", legalComments: "none" });
    fs.writeFileSync(path.join(out, "js", f + ".js"), r.code);
  }
  for (const f of fs.readdirSync(path.join(SRC, "js"))) if (f.endsWith(".js") && !JS_ORDER.includes(f.replace(/\.js$/, ""))) throw new Error(`js/${f} is not in the build order (index.html loads: ${JS_ORDER.join(", ")})`);

  // ---- audio: copied as is (ogg + mp3 twins: a browser fetches one set)
  const audioOut = path.join(out, "audio"); fs.mkdirSync(audioOut, { recursive: true });
  for (const f of fs.readdirSync(path.join(SRC, "audio"))) fs.copyFileSync(path.join(SRC, "audio", f), path.join(audioOut, f));

  // ---- sizes: what the first frame costs vs. what the whole thing weighs
  const initial = ["index.html", "css/style.css"].concat(JS_ORDER.map((f) => "js/" + f + ".js")).reduce((n, f) => n + fs.statSync(path.join(out, f)).size, 0);
  const ogg = fs.readdirSync(audioOut).filter((f) => f.endsWith(".ogg")).reduce((n, f) => n + fs.statSync(path.join(audioOut, f)).size, 0);
  const total = dirSize(out);
  const lines = [`  ${name.padEnd(12)} initial ${MB(initial)} (html+css+js) · audio ${MB(ogg)} per format (fetched after the first tap) · folder ${MB(total)}`];

  if (T.app) { fs.rmSync(T.app, { recursive: true, force: true }); fs.cpSync(out, T.app, { recursive: true }); lines.push(`  ${"".padEnd(12)} → ${path.relative(ROOT, T.app)}/ (the Electron shell loads this)`); }
  if (!NO_ZIP) {
    const zip = path.join(DIST, `one-more-run-${name}.zip`);
    fs.rmSync(zip, { force: true });
    execSync(`zip -r -X -q "${zip}" .`, { cwd: out, stdio: "inherit" });
    lines.push(`  ${"".padEnd(12)} → ${path.relative(ROOT, zip)} ${MB(fs.statSync(zip).size)}`);
  }
  return { lines, initial, total };
}

fs.mkdirSync(DIST, { recursive: true });
console.log(`build → ${path.relative(ROOT, DIST)}/  (${want.join(", ")})`);
for (const t of want) { const r = buildOne(t); console.log(r.lines.join("\n")); if (r.initial > 4 * 1048576) console.log(`  WARNING: ${t}: initial payload over 4 MB — Poki wants the whole game well under 8 MB`); }
