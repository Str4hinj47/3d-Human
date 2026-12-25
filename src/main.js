import '@fontsource-variable/instrument-sans';
import './style.css';
import * as THREE from 'three';
import { FollowCamera } from './camera.js';
import { FACES, MOVES, PEOPLE } from './content.js';
import { grade } from './grade.js';
import { createInput } from './input.js';
import { loadPerson } from './person.js';
import { loadFabrics } from './materials.js';
import { buildRoom } from './room.js';

const $ = (selector) => document.querySelector(selector);
const canvas = $('#view');
const touch = matchMedia('(pointer: coarse)').matches;
const WALK = 1.35;
const SPRINT = 5.4;

// The garden outside tints everything green and yellow, as it would an uncorrected photo.
grade({ balance: [0.98, 0.98, 1.17] });

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
} catch {
  $('#loading').classList.add('failed');
  $('#loading-text').textContent = 'This browser could not start 3D graphics (WebGL 2).';
  throw new Error('WebGL 2 is not available');
}
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 1.5;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;

canvas.addEventListener('webglcontextlost', () => {
  $('#loading').classList.add('on', 'failed');
  $('#loading-text').textContent = 'The graphics chip ran out of room. Close other 3D tabs and reload this page.';
});
canvas.addEventListener('webglcontextrestored', () => $('#loading').classList.remove('on', 'failed'));

const scene = new THREE.Scene();
const lens = new THREE.PerspectiveCamera(36, 1, 0.08, 400);
const camera = new FollowCamera(lens, []);
let room = null;
const input = createInput(canvas, $('#stick'), {
  onLook: (dx, dy) => camera.look(dx, dy),
  onZoom: (factor) => camera.zoom(factor),
});

// Fine hair needs more than one sample per pixel. Slow machines step down until they keep up.
let sharpness = Math.min(2, Math.max(touch ? 1 : 1.5, devicePixelRatio));
let slow = 0;
function keepUp(ms) {
  if (ms > 250 || document.hidden) return; // a pause, not a slow machine
  slow = Math.max(0, slow + (ms > 24 ? 1 : -1));
  if (slow < 45 || sharpness <= 0.8) return;
  slow = 0;
  sharpness = Math.max(0.8, sharpness - 0.25);
  resize();
}

function resize() {
  renderer.setPixelRatio(sharpness);
  renderer.setSize(innerWidth, innerHeight, false);
  lens.aspect = innerWidth / innerHeight;
  // sit the picture a little higher, so the menu does not cover the feet
  lens.setViewOffset(innerWidth, innerHeight, 0, Math.min(64, innerHeight * 0.075), innerWidth, innerHeight);
}
addEventListener('resize', resize);
resize();

// People ---------------------------------------------------------------

let person = null;
let chosen = null;
let loading = null;

async function choose(entry) {
  if (!room) return;
  if (entry === chosen && (person || loading)) return;
  loading?.abort();
  const mine = (loading = new AbortController());
  const previous = chosen;
  chosen = entry;
  renderTray();
  const status = $('#loading');
  status.classList.remove('failed');
  status.classList.add('on');
  $('#loading-text').textContent = `Loading ${entry.label.toLowerCase()}`;
  $('#loading-bar').style.width = '0';
  try {
    const next = await loadPerson(entry.file, {
      dye: entry.dye,
      signal: mine.signal,
      onProgress: (part) => {
        if (mine === loading) $('#loading-bar').style.width = `${part * 100}%`;
      },
    });
    if (mine !== loading) return next.dispose();
    if (person) {
      next.object.position.copy(person.object.position);
      next.heading = person.heading;
      next.setMood(person.mood);
      person.dispose();
    } else {
      next.object.position.set(-1.7, 0, 1.2);
      next.heading = -0.35;
      camera.yaw = camera.wantYaw = 0.12;
    }
    scene.add(next.object);
    if (!person) camera.focusOn(next, 1);
    person = next;
    status.classList.remove('on');
  } catch (error) {
    if (mine !== loading) return;
    console.error(error);
    chosen = person ? previous : null;
    status.classList.add('failed');
    $('#loading-text').textContent = `${entry.label} did not load: ${error.message}. Pick someone to try again.`;
    renderTray();
  } finally {
    if (mine === loading) loading = null;
  }
}

// Menus ----------------------------------------------------------------

let tab = null;

function button(label, pressed, onClick, image) {
  const b = document.createElement('button');
  b.type = 'button';
  if (pressed !== null) b.setAttribute('aria-pressed', pressed);
  if (image) {
    const img = new Image(72, 90);
    img.src = image;
    img.alt = '';
    b.append(img);
  }
  const text = document.createElement('span');
  text.textContent = label;
  b.append(text);
  b.addEventListener('click', onClick);
  return b;
}

function perform(move) {
  if (!person) return;
  person.perform(move);
  camera.faceFront(person.heading, 0.35);
}

function renderTray() {
  const tray = $('#tray');
  const at = tray.dataset.tab === tab ? tray.scrollLeft : 0;
  tray.hidden = !tab;
  tray.dataset.tab = tab ?? '';
  for (const b of document.querySelectorAll('#tabs button')) b.setAttribute('aria-expanded', b.dataset.tab === tab);
  if (tab === 'people') {
    tray.replaceChildren(...PEOPLE.map((p) => button(p.label, p === chosen, () => choose(p), `${import.meta.env.BASE_URL}people/${p.file}.jpg`)));
  } else if (tab === 'moves') {
    tray.replaceChildren(...MOVES.map((m) => button(m.label, null, () => perform(m))));
  } else if (tab === 'face') {
    tray.replaceChildren(
      ...FACES.map((f) =>
        button(f.label, f.name === (person?.mood ?? 'neutral'), () => {
          if (!person) return;
          person.setMood(f.name);
          camera.setClose(true, person.heading);
          renderTray();
        }),
      ),
    );
  }
  tray.scrollLeft = at;
}

function openTab(name) {
  tab = name === tab ? null : name;
  renderTray();
  if (person) camera.setClose(tab === 'face', person.heading);
}
for (const b of document.querySelectorAll('#tabs button')) b.addEventListener('click', () => openTab(b.dataset.tab));

addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
  const move = MOVES[Number(e.code.replace('Digit', '')) - 1];
  if (e.code.startsWith('Digit') && move) {
    camera.setClose(false);
    perform(move);
  }
  if (e.key === 'Escape' && tab) openTab(tab);
});

const hint = $('#hint');
hint.textContent = touch
  ? 'Left thumb walks, further out runs. Right thumb looks around.'
  : 'WASD to walk, hold Shift to run. Drag to look, scroll to zoom, 1 to 8 for moves.';

// Loop -----------------------------------------------------------------

const velocity = new THREE.Vector3();
const collide = (position) => room.collide(position, 0.3);
let before = performance.now();
let walked = 0;

function step(dt, now) {
  if (!person) return;
  const { x, y, pace } = input.move();
  // gentle stick = stroll, most of the way = run, rim = sprint
  const speed = pace ? (pace <= 0.55 ? Math.max(0.7, WALK * (pace / 0.4)) : 1.9 + ((pace - 0.55) / 0.45) * (SPRINT - 1.9)) : 0;
  const sin = Math.sin(camera.yaw);
  const cos = Math.cos(camera.yaw);
  velocity.set(-sin * y + cos * x, 0, -cos * y - sin * x).multiplyScalar(speed);
  person.attentive = camera.close;
  person.update(dt, velocity, collide, lens.position);
  room.follow(person, camera, dt);
  if (speed) {
    camera.setClose(false);
    walked += dt;
    if (walked > 1.5) hint.classList.add('done');
  }
  camera.update(dt, person);
}

renderer.setAnimationLoop(() => {
  const now = performance.now();
  if (person) keepUp(now - before);
  const dt = Math.min(0.05, (now - before) / 1000);
  before = now;
  step(dt, now);
  renderer.render(scene, lens);
});

if (import.meta.env.DEV) window.__app = { collide, scene, lens, camera, renderer, step, choose, perform, PEOPLE, MOVES, get person() { return person; } };

async function start() {
  const status = $('#loading');
  status.classList.add('on');
  $('#loading-text').textContent = 'Loading the room';
  try {
    [room] = await Promise.all([
      buildRoom(scene, renderer, { shadowSize: touch ? 2048 : 4096, onProgress: (part) => ($('#loading-bar').style.width = `${part * 100}%`) }),
      loadFabrics(),
    ]);
  } catch (error) {
    console.error(error);
    status.classList.add('failed');
    $('#loading-text').textContent = `The room did not load: ${error.message}. Reload the page to try again.`;
    return;
  }
  camera.solid = room.solid;
  camera.bounds = room.bounds;
  room.bakeShadow(lens);
  $('#controls').classList.remove('off');
  choose(PEOPLE[0]);
}
start();
