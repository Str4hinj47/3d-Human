/* The arcade site (portal/): every page is whole and every path it names exists.
   Checks: one h1 / title / description / lang / skip link per page, alt on every image, text on every link; every local
   href, img src, script and stylesheet resolves (clean URLs → .html, /media/ → portal/media, /game/ → the ad-free build
   or the sources); every class used in the HTML has a rule in style.css and every @font-face file exists; the cabinet embeds
   the ad-free build when one is built; site.js opens and closes the screenshot viewer. Also crawls the internal links.
   Usage: node tests/portal_site.js   (after `node tools/build.js desktop --no-zip` for the embed check) */
"use strict";
const fs = require("fs"), path = require("path");
const { JSDOM } = require("jsdom");
const ROOT = path.join(__dirname, ".."), SITE = path.join(ROOT, "portal");
const pages = ["index.html", "games.html", "about.html", "play.html"];
const fails = [], ok = (c, m) => { if (!c) { fails.push(m); console.log("  FAIL:", m); } };
const css = fs.readFileSync(path.join(SITE, "style.css"), "utf8");
const cssClasses = new Set([...css.matchAll(/\.([a-zA-Z_][\w-]*)/g)].map((m) => m[1]));
const resolveLocal = (from, url) => { // what portal/serve.py would serve, as a file path or null
  const u = url.split("#")[0].split("?")[0];
  if (/^(https?:|mailto:|data:)/.test(u)) return "external";
  if (u.startsWith("/game/")) { const base = fs.existsSync(path.join(ROOT, "dist", "desktop", "index.html")) ? path.join(ROOT, "dist", "desktop") : path.join(ROOT, "game"); return path.join(base, u.slice(6)) || path.join(base, "index.html"); }
  if (u.startsWith("/media/")) return path.join(SITE, u.slice(1));
  let t = u.startsWith("/") ? path.join(SITE, u.slice(1)) : path.resolve(path.dirname(from), u);
  if (u.endsWith("/") || u === "") t = path.join(t, "index.html");
  else if (!path.extname(t) && fs.existsSync(t + ".html")) t += ".html";
  return t;
};
const seen = new Set();
function checkPage(file) {
  if (seen.has(file)) return; seen.add(file);
  const html = fs.readFileSync(file, "utf8"), dom = new JSDOM(html, { url: "http://localhost/" + path.basename(file), runScripts: "outside-only" }), d = dom.window.document;
  const name = path.basename(file);
  ok(d.querySelectorAll("h1").length === 1, `${name}: exactly one h1 (got ${d.querySelectorAll("h1").length})`);
  ok(d.title && d.title.includes("Open Late"), `${name}: title names the arcade`);
  ok(d.querySelector('meta[name="description"]') && d.querySelector('meta[name="description"]').content.length > 50, `${name}: meta description`);
  ok(d.documentElement.lang === "en", `${name}: lang`);
  ok(d.querySelector('a.skip[href="#main"]') && d.querySelector("main#main"), `${name}: skip link → main`);
  ok(!!d.querySelector('link[rel="icon"]') && !!d.querySelector('meta[name="theme-color"]'), `${name}: favicon + theme colour`);
  for (const img of d.querySelectorAll("img")) {
    ok(img.hasAttribute("alt"), `${name}: img without alt (${img.getAttribute("src")})`);
    if (!img.hasAttribute("src")) continue; // the viewer's image gets its src on click
    const f = resolveLocal(file, img.getAttribute("src")); ok(f !== "external" && fs.existsSync(f), `${name}: image missing ${img.getAttribute("src")}`);
  }
  for (const l of d.querySelectorAll("link[href]")) { const f = resolveLocal(file, l.getAttribute("href")); ok(f === "external" || fs.existsSync(f), `${name}: link missing ${l.getAttribute("href")}`); }
  for (const s of d.querySelectorAll("script[src]")) { const f = resolveLocal(file, s.getAttribute("src")); ok(fs.existsSync(f), `${name}: script missing ${s.getAttribute("src")}`); }
  for (const a of d.querySelectorAll("a[href]")) {
    ok((a.textContent || "").trim().length > 0 || a.hasAttribute("aria-label") || !!a.querySelector("img[alt]:not([alt=''])"), `${name}: link without a name (${a.getAttribute("href")})`);
    const href = a.getAttribute("href");
    if (href.startsWith("#")) { ok(href === "#" || d.getElementById(href.slice(1)), `${name}: anchor ${href} has no target`); continue; }
    const f = resolveLocal(file, href);
    if (f === "external") continue;
    ok(fs.existsSync(f), `${name}: link missing ${href}`);
    if (fs.existsSync(f) && f.endsWith(".html") && f.startsWith(SITE)) checkPage(f);
  }
  for (const el of d.querySelectorAll("[class]")) for (const c of el.classList) if (!cssClasses.has(c)) ok(false, `${name}: class .${c} has no rule in style.css`);
  // the cabinet page embeds the game same-origin, fullscreen-capable, and the build it embeds is the ad-free one
  const frame = d.querySelector("iframe");
  if (frame) {
    ok(frame.getAttribute("src") === "/game/index.html" && frame.hasAttribute("allowfullscreen") && /fullscreen/.test(frame.getAttribute("allow") || ""), `${name}: the cabinet iframe is same-origin and fullscreen-capable`);
    const served = resolveLocal(file, "/game/index.html");
    const built = fs.readFileSync(served, "utf8");
    ok(/OMR_BUILD=\{[^}]*"desktop":true/.test(built), `${name}: /game/ serves the ad-free build (got ${served.replace(ROOT, "")})`);
  }
  if (name === "play.html") {
    ok(d.querySelectorAll(".shots a").length >= 3, "play: at least three screenshots");
    ok(d.querySelectorAll("[data-fullscreen]").length === 2, "play: two fullscreen buttons");
  }
  // the page's own script runs without throwing
  const errors = [];
  dom.window.addEventListener("error", (e) => errors.push(e.message));
  const js = fs.readFileSync(path.join(SITE, "site.js"), "utf8");
  dom.window.eval(js);
  if (name === "play.html") {
    const box = d.getElementById("lightbox"), shot = d.querySelector(".shots a");
    shot.dispatchEvent(new dom.window.Event("click", { cancelable: true }));
    ok(box.hasAttribute("open") || box.open, "play: a screenshot click opens the viewer");
    d.getElementById("lightbox-close").dispatchEvent(new dom.window.Event("click"));
    ok(!box.hasAttribute("open") && !box.open, "play: Close closes the viewer");
  }
  ok(errors.length === 0, `${name}: script errors ${errors.join("; ")}`);
  dom.window.close();
}
console.log("portal pages:", pages.join(", "));
for (const p of pages) checkPage(path.join(SITE, p));
// the stylesheet: balanced braces, every @font-face file present, every page's class covered (checked above)
ok((css.match(/{/g) || []).length === (css.match(/}/g) || []).length, "style.css: balanced braces");
for (const m of css.matchAll(/url\("([^"]+)"\)/g)) ok(fs.existsSync(path.join(SITE, m[1])), `style.css: ${m[1]} missing`);
ok(/prefers-reduced-motion/.test(css), "style.css: honours prefers-reduced-motion");
// the brand files
for (const f of ["logo.svg", "logo-mark.svg", "favicon-32.png", "favicon-192.png", "apple-touch-icon.png", "icon-512.png", "og.png", "site.webmanifest"]) ok(fs.existsSync(path.join(SITE, f)), `portal/${f} missing`);
const manifest = JSON.parse(fs.readFileSync(path.join(SITE, "site.webmanifest"), "utf8"));
ok(manifest.name === "Open Late" && manifest.icons.length >= 2, "manifest: name + icons");
console.log(fails.length ? `PORTAL SITE: ${fails.length} failures` : `PORTAL SITE: ${seen.size} pages whole, ${[...cssClasses].length} classes, every path resolves, the cabinet embeds the ad-free build, viewer OK`);
process.exit(fails.length ? 1 : 0);
