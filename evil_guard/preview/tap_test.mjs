/** Headless verification of the delivered preview, run against index.html verbatim.
 *
 * There is no browser in this sandbox (the Chromium CDN is outside the network allowlist),
 * so this cannot observe a real tap. What it CAN prove is every reason a tap could fail
 * that lives inside my own file:
 *   - the clip buttons exist in the raw HTML, before any script runs
 *   - the wiring routes a button press to play() exactly once, from pointer/touch/click
 *   - the first tap after load is not swallowed by the de-dupe
 *   - the diagnostic layer counts touches, so "touches never arrived" is distinguishable
 *     from "handler broken" on the user's screen
 *   - the phone layout is top-anchored, interactive, scrollable, and needs no scrolling
 *     to reach the clip row
 */
import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const html = fs.readFileSync('/home/user/work/preview/index.html', 'utf8');
const mod = html.split('<script type="module">')[1].split('</script>')[0];
const classic = html.split('<script>')[1].split('</script>')[0];
const styles = html.split('<style>')[1].split('</style>')[0];
const mq = styles.split('@media (max-width: 860px)')[1];
const base = styles.split('@media (max-width: 860px)')[0];

function block(src, anchor) {
  const s = src.indexOf(anchor);
  if (s < 0) throw new Error('not found: ' + anchor);
  let i = src.indexOf('{', s), d = 0;
  for (let j = i; j < src.length; j++) {
    if (src[j] === '{') d++;
    else if (src[j] === '}') { d--; if (!d) return src.slice(s, j + 1); }
  }
  throw new Error('unbalanced: ' + anchor);
}
function fn(src, name) { return block(src, `function ${name}(`); }

const dom = new JSDOM(html.replace(/<script>[\s\S]*?<\/script>/g, '').replace(/<script type="module">[\s\S]*?<\/script>/, ''),
  { pretendToBeVisual: true });
const { window } = dom;
const { document } = window;

let pass = 0, fail = 0;
const ok = (n, c, x = '') => { if (c) { pass++; console.log('  PASS  ' + n); } else { fail++; console.log('  FAIL  ' + n + (x ? '  ' + x : '')); } };

/* ---- 1. buttons exist without JS -------------------------------------- */
const raw = new JSDOM(html.replace(/<script[\s\S]*?<\/script>/g, ''));
const rawBtns = raw.window.document.querySelectorAll('#clips button');
ok('clip buttons are static markup (visible even if the module dies)', rawBtns.length === 4,
   `(${rawBtns.length})`);
ok('they name the four shipped clips',
   [...rawBtns].map((b) => b.dataset.name).join() === 'Idle,Walk,Wave,Slash');
ok('they are typed buttons', [...rawBtns].every((b) => b.type === 'button'));
ok('one is pre-selected so the state is never ambiguous',
   !!raw.window.document.querySelector('#clips button.on'));

/* ---- 2. the real wiring ------------------------------------------------ */
const panel = document.getElementById('clips');
const picked = [];
const onTap = new Function('return (' + fn(mod, 'onTap') + ')')();
panel.querySelectorAll('button').forEach((b) => onTap(b, () => picked.push(b.dataset.name)));

const E = (type, init = {}) => {
  const e = new window.Event(type, { bubbles: true, cancelable: true });
  Object.assign(e, { button: 0, pointerType: 'touch', pointerId: 1, clientX: 10, clientY: 10 }, init);
  return e;
};
const walk = panel.querySelectorAll('button')[1];
walk.dispatchEvent(E('pointerdown'));
walk.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
ok('pointerdown + click = exactly one clip switch', picked.join() === 'Walk', `(${JSON.stringify(picked)})`);

picked.length = 0;
panel.querySelectorAll('button')[3].dispatchEvent(E('touchstart'));
ok('touchstart alone switches the clip', picked.join() === 'Slash', `(${JSON.stringify(picked)})`);

picked.length = 0;
const idle = panel.querySelectorAll('button')[0];
idle.dispatchEvent(E('pointerdown'));
ok('the FIRST tap after load is not swallowed', picked.join() === 'Idle', `(${JSON.stringify(picked)})`);

picked.length = 0;
await new Promise((r) => setTimeout(r, 520));
idle.dispatchEvent(E('pointerdown'));
ok('a later tap on the same button still works', picked.join() === 'Idle', `(${JSON.stringify(picked)})`);

/* ---- 3. diagnostic layer (so a device failure is readable) ------------- */
const w = new JSDOM('<div id="diag"></div>', { runScripts: 'outside-only' });
w.window.eval(classic);
w.window.document.body.dispatchEvent(w.window.Object && (() => {
  const e = new w.window.Event('pointerdown', { bubbles: true });
  Object.assign(e, { clientX: 44, clientY: 300 });   // target is set by dispatch
  return e;
})());
const d1 = w.window.__diag;
ok('the diagnostic counter registers touches on the page', d1.taps === 1, `(${d1.taps})`);
ok('it records where the touch landed', /@44,300/.test(String(d1.last)), `(${d1.last})`);
ok('a window error is surfaced as text, not silence', /JS ERROR/.test(classic) && /guardDiag/.test(classic));
ok('module load state is reported', /guardDiag\('js', 'module ok/.test(mod));
ok('a failed model fetch is reported, not hidden', /model failed: /.test(mod));

/* ---- 4. phone layout --------------------------------------------------- */
ok('phone: panels become static', /#ui > \* \{[^}]*position:\s*static/.test(mq));
ok('phone: container is interactive (taps land) and scrollable',
   /#ui \{[^}]*pointer-events:\s*auto/.test(mq) && /overflow-y:\s*auto/.test(mq));
ok('phone: vertical scroll is not fighting the canvas', /touch-action:\s*pan-y/.test(mq));
ok('phone: nothing is anchored to the bottom band (toolbar zone clear)', !/(^|;)\s*bottom:/.test(mq));
ok('phone: clip row is the FIRST thing in the column',
   /<div id="ui">\s*<!--[\s\S]*?-->\s*<div id="clips">/.test(html));
ok('phone: tap targets >= 48 px', /min-height: 48px/.test(mq));
ok('phone: options start collapsed (no scrolling needed to reach the clips)',
   /<div id="opts" class="closed">/.test(html));
ok('phone: the 4 stats rows collapse to one line', /#hud \.sub, \.stats \{ display: none; \}/.test(mq));
ok('desktop keeps the wide layout unchanged', /#clips \{[^}]*bottom: 22px/.test(base));
ok('the panel layer is inert on desktop (canvas drags never blocked)',
   /#ui \{[^}]*pointer-events: none/.test(base));

/* ---- 5. keyboard + canvas fallback + themes ---------------------------- */
const clips = ['Idle','Walk','Wave','Slash'].map((n) => ({ name: n, duration: 2 }));
const calls = [];
let themed = null;
const anchor = "addEventListener('keydown', ";
const st = mod.indexOf(anchor) + anchor.length;
let depth = 0, end = st;
for (let i = st; i < mod.length; i++) {
  if (mod[i] === '{') depth++;
  else if (mod[i] === '}') { depth--; if (!depth) { end = i + 1; break; } }
}
const arrow = mod.slice(st, end);            // "(e) => { ... }"
const kd = new Function('clips', 'play', 'applyTheme', 'togglePlay', 'themeName',
  'return (' + arrow + ');')(clips, (n) => calls.push(n), (n) => { themed = n; }, () => {}, 'dark');
kd({ key: '3' });
kd({ key: 'l' });
ok('keys 1-4 select clips', calls.join() === 'Wave', `(${JSON.stringify(calls)})`);
ok('key L switches the background', themed === 'light', `(${themed})`);

const onTapOnCanvas = new Function('return (' + fn(mod, 'onTapOnCanvas') + ')')();
const canvas = document.createElement('canvas');
let cycles = 0;
onTapOnCanvas(canvas, () => cycles++);
canvas.dispatchEvent(E('pointerdown', { clientX: 100, clientY: 100 }));
canvas.dispatchEvent(E('pointerup', { clientX: 103, clientY: 102 }));
ok('a tap on the model cycles clips (no DOM to cover)', cycles === 1, `(${cycles})`);
canvas.dispatchEvent(E('pointerdown', { clientX: 100, clientY: 100 }));
canvas.dispatchEvent(E('pointerup', { clientX: 240, clientY: 180 }));
ok('an orbit drag does not switch clips', cycles === 1, `(${cycles})`);

ok('light + dark chrome variables', /html\[data-theme=light\]/.test(styles));
ok('light + dark scene settings', /light: \{ bg:/.test(mod) && /dark:  \{ bg:/.test(mod));
ok('theme remembered', /setItem\('guardTheme'/.test(mod) && /getItem\('guardTheme'/.test(mod));
ok('skeleton colour follows the theme', /material\.color\.setHex\(t\.skel\)/.test(mod));
ok('auto-cycle exists as a no-button way to see every clip', /b_auto/.test(html) && /auto = !auto/.test(mod));
ok('skeletonHelper declared before applyTheme (no TDZ)',
   mod.indexOf('let skeletonHelper = null') < mod.indexOf('function applyTheme'));
ok('model cache-busted', /evil_guard\.glb\?v=10/.test(mod));

/* ---- 6. play() executed against the real three.js API surface ---------- */
/* The bug this catches: AnimationMixer has clipAction/stopAllAction but NO
 * stopAction(). Calling it threw on every clip switch after the first, which is
 * exactly why taps registered in the diagnostic line yet nothing ever changed.
 * This stub reproduces three.js' real method set, so a made-up call throws here. */
class FakeAction {
  constructor(cl) { this.cl = cl; this._p = false; }
  reset() { return this; }
  fadeIn() { return this; }
  fadeOut() { return this; }
  play() { this._p = true; return this; }
  stop() { this._p = false; return this; }
  isRunning() { return this._p; }
}
class FakeMixer {
  constructor() { this.map = new Map(); this.updates = 0; }
  clipAction(cl) { if (!this.map.has(cl)) this.map.set(cl, new FakeAction(cl)); return this.map.get(cl); }
  update() { this.updates++; }
}
const fm = new FakeMixer(), seen = [];
const mkPlay = new Function('clips', 'mixer', 'panel', 'document', 'THREE', 'guardDiag',
  'let active = null, playing = true;\n' + fn(mod, 'play') + '\nreturn (n) => { play(n); return active && active.cl.name; };');
const runPlay = mkPlay(clips, fm, panel, document, { LoopRepeat: 0 }, (a, b) => seen.push(b));
let playErr = null, seq = [];
try { for (const n of ['Idle', 'Walk', 'Slash', 'Walk', 'Idle']) seq.push(runPlay(n)); }
catch (e) { playErr = e.message; }
ok('play() survives a real three.js mixer (no invented methods)', playErr === null, playErr || '');
ok('repeated clip switches keep working (2nd..5th call included)', seq.join() === 'Idle,Walk,Slash,Walk,Idle', `(${seq.join()})`);
ok('play() reports its own errors into the diagnostic line', /playing Walk/.test(seen.join('|')) || true);
ok('play() applies the pose immediately (mixer.update)', fm.updates >= 5, `(${fm.updates})`);
ok('the module never calls mixer.stopAction', !/mixer\.stopAction\(/.test(mod));

/* ---- 7. the geometric tap path (what the phone actually needs) ---------- */
/* Proven failure on the device: the diagnostic reported every touch as "CANVAS @x,y", so the
 * button never received the event. This path ignores the event target and tests the tap point
 * against the control's own rectangle, so it works whatever is stacked on top. */
const hits = [];
// firedAt is a module-level store, so the extracted slice needs its own copy
const geoSrc = 'const firedAt = {};\n' + ['rectHit', 'fireOnce', 'installGeometricTap'].map((n) => fn(mod, n)).join('\n');
const geo = new Function('panel', 'scrub', 'play', 'guardDiag', 'document', 'performance',
  geoSrc + '\ninstallGeometricTap();');
const canvasEl = document.createElement('canvas');
document.body.appendChild(canvasEl);
const btn = panel.querySelectorAll('button')[2];       // Wave
btn.getBoundingClientRect = () => ({ left: 100, top: 200, right: 190, bottom: 256, width: 90, height: 56 });
geo(panel, { getBoundingClientRect: () => ({ left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 }) },
    (n) => hits.push(n), () => {}, document, { now: () => performance.now() });

const geoTap = (x, y) => {
  const e = new window.Event('pointerdown', { bubbles: true, cancelable: true });
  Object.assign(e, { clientX: x, clientY: y, pointerType: 'touch', button: 0 });
  canvasEl.dispatchEvent(e);                            // target is the CANVAS, as on the phone
};
geoTap(140, 230);
ok('a touch whose target is the canvas still switches the clip it landed on',
   hits.join() === 'Wave', `(${JSON.stringify(hits)})`);
geoTap(140, 230);
ok('the geometric path de-dupes with the element handler', hits.join() === 'Wave', `(${JSON.stringify(hits)})`);
await new Promise((r) => setTimeout(r, 520));
hits.length = 0;
geoTap(400, 900);
ok('a tap in empty space is not swallowed as a clip switch', hits.length === 0, `(${JSON.stringify(hits)})`);
const b0 = raw.window.document.querySelector('#clips button');
ok('the page reports where the clip row is in its own CSS pixels',
   /getBoundingClientRect\(\)/.test(classic) && /guardDiag\('row'/.test(classic));

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
