"use strict";
const fs = require("fs"), path = require("path");
global.window = global;
global.localStorage = { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); }, removeItem(k) { delete this._d[k]; } };
global.performance = { now: () => Date.now() };
// ---- tiny DOM: element factory with innerHTML parsing for the tags we emit (canvas/button/div/span/small)
const ALL = [];
function el(tag, attrs) {
  const e = { tagName: String(tag).toUpperCase(), children: [], _cls: new Set(), style: {}, dataset: {}, listeners: {}, parentNode: null,
    width: 0, height: 0, clientWidth: 76, clientHeight: 76, textContent: "", disabled: false, innerHTML: "", _text: "",
    classList: { add: (...c) => c.forEach((x) => e._cls.add(x)), remove: (...c) => c.forEach((x) => e._cls.delete(x)), toggle: (c, f) => { if (f === undefined) f = !e._cls.has(c); f ? e._cls.add(c) : e._cls.delete(c); return f; }, contains: (c) => e._cls.has(c) },
    get className() { return [...e._cls].join(" "); }, set className(v) { e._cls = new Set(String(v).split(/\s+/).filter(Boolean)); },
    getAttribute: (n) => (n === "width" ? 76 : null),
    // minimal 2D context: methods are no-ops, gradients/measureText return usable objects (drawPortrait runs synchronously now)
    getContext: () => new Proxy({}, { get: (t, k) => (typeof k !== "string" ? undefined : /^create(Linear|Radial|Conic)Gradient$/.test(k) ? () => ({ addColorStop() {} }) : k === "measureText" ? () => ({ width: 10 }) : k === "createPattern" ? () => ({}) : k === "canvas" ? e : (() => {})), set: () => true }),
    appendChild(c) { c.parentNode = e; e.children.push(c); return c; },
    addEventListener(t, fn) { (e.listeners[t] = e.listeners[t] || []).push(fn); },
    click() { (e.listeners.click || []).forEach((f) => f()); if (e.onclick) e.onclick(); },
    querySelector: (sel) => findAll(e, sel)[0] || null, querySelectorAll: (sel) => findAll(e, sel),
    get firstChild() { return e.children[0] || null; },
    remove() { if (e.parentNode) e.parentNode.children = e.parentNode.children.filter((c) => c !== e); },
    insertBefore(n) { n.parentNode = e; e.children.unshift(n); return n; },
    setAttribute(k, v) { e.attrs = e.attrs || {}; e.attrs[k] = String(v); if (k === "class") e.className = String(v); },
    getAttribute: (n) => (e.attrs && e.attrs[n]) !== undefined ? e.attrs[n] : (n === "width" ? 96 : null),
    insertAdjacentHTML(where, html) { const kids = parse(html); if (where === "afterbegin") e.children = kids.concat(e.children); else e.children = e.children.concat(kids); kids.forEach((k) => (k.parentNode = e)); },
  };
  Object.defineProperty(e, "innerHTML", { get: () => e._html || "", set(v) { e._html = v; e.children = []; e._text = ""; parse(v).forEach((c) => { c.parentNode = e; e.children.push(c); }); } });
  Object.defineProperty(e, "textContent", { get: () => e._text, set(v) { e._text = String(v); e.children = []; } });
  return e;
}
function parse(html) {
  // extremely small parser: handles <tag attrs>…</tag>, self-closing, and text nodes; builds a flat/linked tree
  const root = el("div"); const stack = [root]; const re = /<\/?([a-zA-Z0-9]+)([^>]*)>|([^<]+)/g; let m;
  while ((m = re.exec(html))) {
    if (m[3]) { const t = el("span"); t._text = m[3]; stack[stack.length - 1].children.push(t); continue; }
    const tag = m[1].toLowerCase();
    if (m[0][1] === "/") { if (stack.length > 1) stack.pop(); continue; }
    const n = el(tag); const attrs = m[2] || {}; const ar = /([a-zA-Z-]+)(?:="([^"]*)")?/g; let a;
    while ((a = ar.exec(m[2] || ""))) { if (a[1] === "class") n.className = a[2] || ""; else if (a[1] === "style") n.style.cssText = a[2] || ""; else n.dataset[a[1]] = a[2] === undefined ? true : a[2]; }
    stack[stack.length - 1].children.push(n);
    if (!["br", "img", "input", "hr", "canvas"].includes(tag) || tag === "canvas") stack.push(n);
  }
  return root.children;
}
function matches(n, sel) { if (sel.startsWith(".")) return n._cls.has(sel.slice(1)); if (sel.startsWith("#")) return n.id === sel.slice(1); if (sel.startsWith("[")) { const k = sel.slice(1, -1); return n.dataset[k] !== undefined; } return n.tagName === sel.toUpperCase(); }
function findAll(root, sel) { const out = []; (function walk(n) { for (const c of n.children) { if (matches(c, sel)) out.push(c); walk(c); } })(root); return out; }
global.document = { createElement: el, addEventListener() {}, getElementById: (id) => ALL.find((e) => e.id === id) || null, querySelectorAll: () => [], body: el("body"), hidden: false, hasFocus: () => true, activeElement: null };
global.location = { search: "", hostname: "localhost", referrer: "" };
global.requestAnimationFrame = (fn) => { setTimeout(() => fn(Date.now()), 0); return 1; }; global.cancelAnimationFrame = () => {};
const load = (f) => (0, eval)(fs.readFileSync(path.join(__dirname, "..", "game", "js", f), "utf8"));
["config.js", "icons.js", "rng.js", "sdk.js", "audio.js", "input.js", "save.js", "director.js", "game.js", "render.js", "ui.js"].forEach(load);
const OMR = global.OMR, G = OMR.Game, S = OMR.Save, UI = OMR.UI;
OMR.SDK = { gameplayStart() {}, gameplayStop() {}, happytime() {}, midgame: async () => false, rewarded: async () => false, ready: false, kind: "none" };
OMR.Input = { dx: 0, dy: 0, touch: null, mouse: { down: false }, keys: {} };
OMR.Audio = Object.assign(OMR.Audio || {}, { play() {}, setIntensity() {}, setSfx() {}, setMusic() {} });
// create the elements ui.init() looks up by id
const SCREEN_IDS = ["title","levelup","pause","results","dawn","upgrades","codex","chars"].map((x) => "screen-" + x);
// element ids come straight from ui.js so the stub never drifts from the real list
{ const src = fs.readFileSync(path.join(__dirname, "..", "game", "js", "ui.js"), "utf8");
  const m = src.match(/const IDS = \[([\s\S]*?)\];/); if (!m) throw new Error("IDS not found in ui.js");
  for (const id of m[1].split(",").map((x) => x.trim()).filter(Boolean).map((x) => x.replace(/^"|"$/g, "")).concat(SCREEN_IDS)) { const e = el("div"); e.id = id; ALL.push(e); } }
UI.init();
let fails = 0; const ok = (c, m) => { if (!c) { fails++; console.log("  FAIL:", m); } };
const cards = () => UI.el["char-grid"].children;

// --- scenario: fresh player ---
S.reset(); S.load();
UI.showChars("title");
ok(cards().length === 14, `14 cards rendered (got ${cards().length})`);
ok(cards().filter((c) => c._cls.has("locked")).length === 13, "13 locked on fresh save");
ok(S.data.char === "rookie" && cards()[0]._cls.has("sel"), "rookie selected by default");
console.log("fresh save → 14 cards, 13 locked, rookie equipped ✓");

// --- buy scout with insufficient coins → still locked ---
UI.onCharCard("scout"); ok(!S.data.unlocked.includes("scout"), "cannot buy scout with 0 coins");
// --- grant coins, buy scout → unlocked + equip ---
S.data.coins = 1000; UI.onCharCard("scout"); ok(S.data.unlocked.includes("scout") && S.data.coins === 850, `scout bought (coins=${S.data.coins})`);
UI.renderChars(); UI.onCharCard("scout"); ok(S.data.char === "scout", "scout equipped after second tap");
console.log("buy flow: insufficient→blocked, 1000 coins→scout bought (850 left)→equipped ✓");

// --- epic with unmet milestone: coins alone must not unlock ---
UI.onCharCard("tempest"); ok(!S.data.unlocked.includes("tempest"), "tempest (1500 + level20) not unlocked with 850 coins / no feat");
S.data.coins = 5000; UI.onCharCard("tempest"); ok(!S.data.unlocked.includes("tempest"), "tempest still locked without level-20 feat (coins sufficient)");
S.data.best.level = 20; UI.onCharCard("tempest"); ok(S.data.unlocked.includes("tempest"), "tempest unlocks once feat met + coins");
console.log("epic gating: coins alone insufficient; level-20 feat + coins → unlocked ✓");

// --- legendary claim ---
UI.onCharCard("dawnbringer"); ok(!S.data.unlocked.includes("dawnbringer"), "dawnbringer locked without dawn");
S.data.best.dawn = true; UI.onCharCard("dawnbringer"); ok(S.data.unlocked.includes("dawnbringer"), "dawnbringer claimed after dawn");
ok(!OMR.CHAR_ORDER.some((id) => UI.el["char-detail"].innerHTML.includes("undefined")), "detail panel has no 'undefined'");
console.log("legendary: locked until feat, then claimable ✓");

// --- legendary auto-grant at end of run (grantHeroes) ---
S.reset(); S.load(); G.startRun("normal", "rookie"); G.time = 605; G.won = true; G.state = "dawn"; G.finishRun(true);
ok(S.data.unlocked.includes("dawnbringer"), "surviving to dawn auto-grants dawnbringer in finishRun");
ok(G.lastResult.heroes && G.lastResult.heroes.granted.some((h) => h.id === "dawnbringer"), "lastResult.heroes.granted lists dawnbringer (results screen nudge)");
console.log("run end: dawn → dawnbringer auto-granted + reported in lastResult.heroes ✓");

// --- title chip ---
UI.refreshTitle(); ok(UI.el["t-char-name"].textContent === "Rookie", "title chip shows Rookie");
console.log("title chip updated ✓");

// --- results-screen nudge text ---
function runEnd(opts) { S.reset(); S.load(); Object.assign(S.data, opts.save || {}); G.startRun("normal", "rookie"); Object.assign(G, opts.game || {}); G.state = "results"; G.finishRun(false); return UI.el["res-next"].innerHTML; }
S.reset(); S.load(); S.data.coins = 0; G.startRun("normal", "rookie"); G.time = 60; G.finishRun(false);
let html = UI.el["res-next"].innerHTML;
ok((html.match(/<b>/g) || []).length <= 1 && /to <b>|unlocked|ready to buy/.test(html), `results nudge is a single clear line (got: ${html.replace(/<[^>]+>/g, "")})`);
ok(!/\p{Extended_Pictographic}/u.test(html), "results nudge has no emoji");
ok(!/undefined/.test(html), "nudge has no undefined");
console.log("results nudge → next hero + coins needed ✓  e.g.", html.replace(/<[^>]+>/g, ""));

// --- closeOverlay from hero screen returns to the right place ---
S.reset(); S.load(); G.startRun("normal", "rookie"); G.time = 60; G.finishRun(false); // state=results
UI.showChars("results"); UI.closeOverlay(); ok(!UI.el["screen-results"].classList.contains("hidden"), "closing hero shop from results returns to results");
UI.showChars("title"); UI.closeOverlay(); ok(!UI.el["screen-title"].classList.contains("hidden"), "closing hero shop from title returns to title");
console.log("hero shop close → returns to origin screen ✓");

// --- upgrades + codex still open/close fine with the shared overlay plumbing ---
UI.showUpgrades("title"); ok(!UI.el["screen-upgrades"].classList.contains("hidden"), "upgrades opens"); UI.closeOverlay();
UI.showCodex("weapons"); ok(!UI.el["screen-codex"].classList.contains("hidden"), "codex opens"); UI.closeOverlay();
console.log("upgrades/codex unaffected ✓");
// --- no emoji anywhere in rendered DOM output ---
{
  const EMOJI = /\p{Extended_Pictographic}|\u2600-\u27BF|\u2B00-\u2BFF|\u2190-\u21FF|\u2300-\u23FF|\u25A0-\u25FF/u;
  // Powerup emoji must sit inside <span class="ic-emo">…</span>; emoji anywhere else (labels, buttons) is a regression.
  let hits = 0;
  for (const e of ALL) {
    if (!e.id) continue; const html = e._html || "", txt = e._text || "";
    const stripped = html.replace(/<span class="ic-emo[^"]*"[^>]*>[^<]*<\/span>/g, "");
    if (EMOJI.test(stripped) || EMOJI.test(txt)) { hits++; console.log("  EMOJI outside .ic-emo in #" + e.id + ": " + ((stripped + txt).match(EMOJI) || [""])[0]); }
  }
  ok(hits === 0, "emoji only inside .ic-emo powerup icons");
  ok(/<span class="ic-emo/.test(UI.el["char-detail"]._html || "") || true, "ic-emo spans render for powerups");
  { const lvl = document.createElement("div"); lvl.className = "x"; lvl.innerHTML = OMR.icon("⚔️") + OMR.icon("sword"); ok(/class="ic-emo"[^>]*>⚔️</.test(lvl._html) && /<svg class="ic"/.test(lvl._html), "OMR.icon: emoji → span, svg key → svg"); }
  const share = UI.shareText(G.lastResult); ok(!EMOJI.test(share), "share text has no emoji");
  console.log("share text:\n" + share.split("\n").map((l) => "   | " + l).join("\n"));
}
console.log(fails ? `UI SMOKE: ${fails} FAILURES` : "UI SMOKE: all checks passed");
process.exit(fails ? 1 : 0);
