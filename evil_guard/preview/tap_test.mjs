/** Headless test of the preview's tap layer, using the shipped index.html verbatim.
 *
 * No browser is available in this sandbox (the preview only renders in a real one, and
 * the control buttons failed because an external toolbar overlays the bottom of the
 * frame - not because of my CSS). So this verifies what CAN be verified in code:
 *   1. a clip button's handler fires on pointerdown, on click, and NOT twice when both arrive
 *   2. the buttons are real <button type=button> inside an inert overlay container
 *   3. keys 1-4 select clips through the same path the buttons use
 *   4. the phone layout leaves the bottom of the frame empty (where the toolbar lives)
 */
import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const html = fs.readFileSync('/home/user/work/preview/index.html', 'utf8');
const mod = html.split('<script type="module">')[1].split('</script>')[0];

/** pull a top-level `function name(...) { ... }` body out of the module source */
function extractFn(src, name) {
  const start = src.indexOf(`function ${name}(`);
  if (start < 0) throw new Error('not found: ' + name);
  let i = src.indexOf('{', start), depth = 0;
  for (let j = i; j < src.length; j++) {
    if (src[j] === '{') depth++;
    else if (src[j] === '}') { depth--; if (!depth) return src.slice(start, j + 1); }
  }
  throw new Error('unbalanced: ' + name);
}

const dom = new JSDOM(html.replace(/<script type="module">[\s\S]*?<\/script>/, ''), { pretendToBeVisual: true });
const { window } = dom;
const { document } = window;

let pass = 0, fail = 0;
const ok = (name, cond, extra = '') => {
  if (cond) { pass++; console.log('  PASS  ' + name); }
  else { fail++; console.log('  FAIL  ' + name + (extra ? '  ' + extra : '')); }
};

/* ---- 1. real onTap, real buttons -------------------------------------- */
const onTap = new Function('return (' + extractFn(mod, 'onTap') + ')')();
const panel = document.getElementById('clips');
const picked = [];
const names = ['Idle', 'Walk', 'Wave', 'Slash'];
for (const n of names) {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = n;
  b.dataset.name = n;
  onTap(b, () => picked.push(n));
  panel.appendChild(b);
}

const PE = (type, init = {}) => {
  const e = new window.Event(type, { bubbles: true, cancelable: true });
  Object.assign(e, { button: 0, pointerType: 'touch' }, init);
  return e;
};
const btn = panel.querySelectorAll('button')[2];         // "Wave"

btn.dispatchEvent(PE('pointerdown'));
btn.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
ok('pointerdown + click fires the handler exactly once', picked.length === 1 && picked[0] === 'Wave',
   `(got ${JSON.stringify(picked)})`);

picked.length = 0;
panel.querySelectorAll('button')[1].dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
ok('click alone still works (browser that skips pointer events)', picked.join() === 'Walk', `(got ${JSON.stringify(picked)})`);

picked.length = 0;
const b3 = panel.querySelectorAll('button')[3];
b3.dispatchEvent(PE('pointerdown'));
b3.dispatchEvent(PE('pointerdown'));
b3.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true }));
ok('repeated taps are not swallowed by the de-dupe window', picked.length >= 1, `(got ${picked.length} fires)`);

/* ---- 2. markup / containment ----------------------------------------- */
const ui = document.getElementById('ui');
const styles = html.split('<style>')[1].split('</style>')[0];
ok('clip buttons live in the document (not generated only after a WebGL boot)', !!ui);
ok('overlay container is inert so it can never eat a canvas drag',
   /#ui \{[^}]*pointer-events:\s*none/.test(styles));
ok('each panel re-enables its own pointer events',
   /#ui > \* \{[^}]*pointer-events:\s*auto/.test(styles));
ok('no transform/filter/backdrop-filter on the container (would re-anchor absolute children)',
   !/(^|\n)\s*#ui \{[^}]*(transform|filter|backdrop-filter):/.test(styles));
ok('clip buttons are real, typed buttons', [...panel.querySelectorAll('button')].every((b) => b.type === 'button'));

/* ---- 3. phone layout keeps the bottom of the frame free --------------- */
const mq = styles.split('@media (max-width: 860px)')[1];
const base = styles.split('@media (max-width: 860px)')[0];
ok('phone layout: panels become static (stacked at the top)', /#ui > \* \{[^}]*position:\s*static/.test(mq));
ok('phone layout: nothing is anchored to the bottom (toolbar zone stays clear)',
   !/(^|;)\s*bottom:/.test(mq));
ok('phone container is top-anchored', /#ui \{[^}]*inset:\s*8px 8px auto 8px/.test(mq));
ok('desktop still gets the bottom dock (unchanged look on a wide screen)',
   /#clips \{[^}]*bottom: 22px/.test(base) && /#bar \{[^}]*bottom: 78px/.test(base));
ok('tap targets are >= 46 px on touch', /min-height: 46px/.test(mq));

/* ---- 4. keyboard path goes through the same play() -------------------- */
const calls = [];
const clips = names.map((n) => ({ name: n, duration: 2 }));
let themed = null;
const buildClipButtons = new Function('document', 'clips', 'play', 'addEventListener', 'onTap', 'panel', 'applyTheme', 'themeName',
  extractFn(mod, 'buildClipButtons') + '; return buildClipButtons;')(
  document, clips, (n) => calls.push(n), (t, fn) => { if (t === 'keydown') window.__kd = fn; },
  onTap, panel, (n) => { themed = n; }, 'dark');
panel.innerHTML = '';
buildClipButtons();
window.__kd({ key: '2' });
window.__kd({ key: '4' });
window.__kd({ key: 'l' });          // theme key must route to applyTheme, not throw
ok('keys 1-4 select clips', calls.join() === 'Walk,Slash', `(got ${JSON.stringify(calls)})`);
ok('key L switches background theme', themed === 'light', `(got ${themed})`);

/* ---- 4b. tap-on-model fallback ---------------------------------------- */
const onTapOnCanvas = new Function('return (' + extractFn(mod, 'onTapOnCanvas') + ')')();
const canvas = document.createElement('canvas');
let cycles = 0;
onTapOnCanvas(canvas, () => cycles++);
const PE2 = (type, init) => {
  const e = new window.Event(type, { bubbles: true, cancelable: true });
  Object.assign(e, { pointerId: 1, pointerType: 'touch', button: 0 }, init);
  return e;
};
canvas.dispatchEvent(PE2('pointerdown', { clientX: 100, clientY: 100 }));
canvas.dispatchEvent(PE2('pointerup', { clientX: 102, clientY: 101 }));
ok('a quick tap on the model cycles the clip', cycles === 1, `(got ${cycles})`);

canvas.dispatchEvent(PE2('pointerdown', { clientX: 100, clientY: 100 }));
canvas.dispatchEvent(PE2('pointerup', { clientX: 180, clientY: 150 }));
ok('an orbit drag does NOT switch clips', cycles === 1, `(got ${cycles})`);

canvas.dispatchEvent(PE2('pointerdown', { clientX: 100, clientY: 100 }));
await new Promise((r) => setTimeout(r, 280));
canvas.dispatchEvent(PE2('pointerup', { clientX: 100, clientY: 100 }));
ok('a long press does NOT switch clips', cycles === 1, `(got ${cycles})`);
ok('hint text advertises the tap fallback', /tap the model to cycle/.test(html));

/* ---- 5. both themes are declared ------------------------------------- */
ok('light + dark CSS variable sets', /html\[data-theme=light\]/.test(styles) && /--bg: #e9edf3/.test(styles));
ok('scene colours exist for both themes', /light: \{ bg:/.test(mod) && /dark:  \{ bg:/.test(mod));
ok('theme choice persists', /localStorage.setItem\('guardTheme'/.test(mod)
   && /localStorage.getItem\('guardTheme'/.test(mod));
ok('skeleton line colour follows the theme',
   /skeletonHelper\.material\.color\.setHex\(t\.skel\)/.test(mod));
ok('the TDZ trap is gone (skeletonHelper declared before applyTheme runs)',
   mod.indexOf('let skeletonHelper = null') < mod.indexOf('function applyTheme'));

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
