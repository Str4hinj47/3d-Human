import '@fontsource-variable/instrument-sans';
import './style.css';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { MOVES, PEOPLE } from '../content.js';
import { EXPRESSIONS } from '../faces.js';
import { grade } from '../grade.js';
import { COATS, CROWN, GREEN, HALL, KING, REBEL, STARTERS, WATCH } from '../knight/coats.js';
import { Archer } from '../knight/archer.js';
import { Fighter } from '../knight/fighter.js';
import { badge } from '../knight/heraldry.js';
import { armour, dress, loadLooks } from '../knight/look.js';
import { loadFabrics } from '../materials.js';
import { loadPerson } from '../person.js';

// Every character on a plain backdrop, with every clip in their file: no game and no room.

const BASE = import.meta.env.BASE_URL;
const $ = (s) => document.querySelector(s);

// Who actually appears in the game: the player, a rebel, the city's folk, the king's men who spawn, Godric in his duel, and the king.
const CAST = [
  { label: 'You, at the start', look: STARTERS[0], helm: 'none' },
  { label: 'Your knight', look: COATS[0], helm: 'nasal' },
  { label: 'A rebel farmer', look: REBEL, helm: 'none' },
  ...PEOPLE.map((p) => ({ ...p, label: `Villager · ${p.label}` })),
  { label: "King's watchman", look: WATCH, helm: 'nasal' },
  { label: "King's guard", look: CROWN, helm: 'great' },
  { label: "King's archer", look: CROWN, helm: 'nasal', bow: true },
  { label: 'Hall guard', look: HALL, helm: 'great' },
  { label: 'Godric the Green', look: GREEN, helm: 'great' },
  { label: 'King Edric', look: KING, helm: 'great', crown: true },
];

// Names for the clips, in the order they are listed. A clip that is not here is listed last, under its own name.
const NAMES = {
  idle: 'Stand', look: 'Look around', walk: 'Walk', back: 'Walk back', left: 'Step left', right: 'Step right', run: 'Run', sprint: 'Sprint',
  cut1: 'First cut', cut2: 'Second cut', cut3: 'Third cut', wind: 'Draw back', heavy: 'Heavy blow', charge: 'Running blow',
  block: 'Block (pose)', roll: 'Roll', jolt: 'Blow on shield', hit1: 'Light hit', hit2: 'Hard hit', death: 'Death',
  ...Object.fromEntries(MOVES.map((m) => [m.clip, m.label])),
};
const ORDER = Object.keys(NAMES);
const place = (name) => (ORDER.indexOf(name) + 1 || 99);
const SPEEDS = [1, 0.5, 0.25];

const say = (text) => {
  $('#status').hidden = !text;
  $('#status').textContent = text ?? '';
};

// Stage ----------------------------------------------------------------

grade();
const canvas = $('#view');
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
} catch {
  say('This browser could not start 3D graphics (WebGL 2).');
  throw new Error('WebGL 2 is not available');
}
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
canvas.addEventListener('webglcontextlost', () => say('The graphics chip ran out of memory. Close other 3D tabs and reload this page.'));

const scene = new THREE.Scene(); // the page's own colour is the backdrop
renderer.setClearColor('#8b8d8f');
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.03).texture;
scene.environmentIntensity = 0.55;

const key = new THREE.DirectionalLight('#fff1e0', 3.4);
key.castShadow = true;
key.shadow.mapSize.setScalar(2048);
Object.assign(key.shadow.camera, { left: -1.7, right: 1.7, top: 1.7, bottom: -1.7, near: 1, far: 12 });
key.shadow.bias = -0.0005;
key.shadow.normalBias = 0.008;
key.shadow.radius = 4;
const rim = new THREE.DirectionalLight('#dce8ff', 2.2);
scene.add(key, key.target, rim, rim.target);

const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ opacity: 0.42 }));
floor.receiveShadow = true;
scene.add(floor);

const lens = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
const orbit = new OrbitControls(lens, canvas);
Object.assign(orbit, { enableDamping: true, enablePan: false, minDistance: 0.8, maxDistance: 9, maxPolarAngle: Math.PI * 0.52 });

function resize() {
  const narrow = innerWidth <= 760;
  renderer.setPixelRatio(Math.min(2, devicePixelRatio));
  renderer.setSize(innerWidth, innerHeight, false);
  lens.aspect = innerWidth / innerHeight;
  lens.setViewOffset(innerWidth, innerHeight, 0, narrow ? 24 : 30, innerWidth, innerHeight);
}
addEventListener('resize', resize);
resize();
orbit.target.set(0, 0.95, 0);
lens.position.set(0.9, 1.35, lens.aspect < 0.8 ? 6.6 : 5);

// Characters -----------------------------------------------------------

let knight; // one body for all of them, which changes clothes
let fabrics;
let bowman; // the same body with a bow in his hands, when an archer is chosen
let crownMesh;
const sets = new Map(); // armour by look
const QUIET = { nock() {}, draw() {}, loose() {}, swap() {} };
const AIM = new THREE.Vector3();

function makeCrown() {
  const gold = new THREE.MeshStandardMaterial({ name: 'gold', color: '#d9a93a', metalness: 1, roughness: 0.35 });
  const g = new THREE.Group();
  const add = (geo) => {
    const m = new THREE.Mesh(geo, gold);
    m.castShadow = true;
    g.add(m);
  };
  add(new THREE.CylinderGeometry(0.128, 0.122, 0.045, 28, 1, true));
  add(new THREE.TorusGeometry(0.123, 0.007, 8, 28).rotateX(Math.PI / 2).translate(0, -0.022, 0));
  for (let i = 0; i < 8; i++) add(new THREE.ConeGeometry(0.024, 0.075, 4).translate(0, 0.05, 0.127).rotateY((i * Math.PI) / 4));
  return g;
}

async function loadKnight() {
  const [gltf] = await Promise.all([new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(`${BASE}castle/knight.person`), loadLooks()]);
  sets.set(COATS[0], dress(gltf.scene, COATS[0]));
  const fighter = new Fighter(gltf, sets.get(COATS[0]), 'nasal');
  fighter.mixer.stopAllAction(); // the clips are played one at a time here
  crownMesh = makeCrown();
  fighter.bones.head.getWorldPosition(crownMesh.position).add(AIM.set(0, 0.2, 0.015));
  crownMesh.visible = false;
  fighter.object.add(crownMesh);
  fighter.object.updateMatrixWorld(true);
  fighter.bones.head.attach(crownMesh);
  return { fighter, clips: gltf.animations };
}

async function load(entry, signal) {
  if (entry.look) {
    const { fighter, clips } = await (knight ??= loadKnight().catch((error) => {
      knight = null;
      throw error;
    }));
    signal.throwIfAborted();
    if (!sets.has(entry.look)) sets.set(entry.look, armour(entry.look));
    fighter.wear(sets.get(entry.look), entry.helm, entry.look.peasant ? { hide: [['Armour', 'steel']] } : undefined);
    crownMesh.visible = !!entry.crown;
    if (entry.bow) {
      bowman ??= new Archer(fighter);
      bowman.reset('bow');
      bowman.bow.object.visible = bowman.quiver.object.visible = true;
      bowman.press();
    } else if (bowman) {
      bowman.cancel();
      bowman.take('sword');
      bowman.bow.object.visible = bowman.quiver.object.visible = bowman.arrow.visible = false;
    }
    return {
      object: fighter.object,
      hips: fighter.hips,
      clips,
      face: (dt) => {
        if (entry.bow && bowman) {
          if (!bowman.count) bowman.count = 16;
          bowman.think(dt, QUIET);
          AIM.copy(lens.position).sub(fighter.position);
          AIM.y = 0.35;
          AIM.normalize();
          bowman.pose(AIM, fighter.heading, dt, false);
        }
        fighter.express(dt);
      },
      dispose() {},
    };
  }
  await (fabrics ??= loadFabrics().catch((error) => {
    fabrics = null;
    throw error;
  }));
  const person = await loadPerson(entry.file, {
    dye: entry.dye, signal, onProgress: (part) => signal.aborted || say(`Loading ${entry.label}: ${Math.round(part * 100)}%`),
  });
  person.mixer.stopAllAction();
  return {
    object: person.object,
    hips: person.object.getObjectByName('pelvis'),
    clips: [...person.clips.values()],
    face(dt, clip) {
      person.move = MOVES.find((m) => m.clip === clip) ?? null;
      person.target = EXPRESSIONS[person.move?.face ?? 'neutral'];
      person.updateFace(dt, lens.position);
    },
    dispose: () => person.dispose(),
  };
}

let chosen = null;
let actor = null;
let loading = null;

async function choose(entry) {
  if (entry === chosen) return;
  loading?.abort();
  const mine = (loading = new AbortController());
  const before = chosen;
  chosen = entry;
  listPeople();
  say(`Loading ${entry.label}`);
  try {
    const next = await load(entry, mine.signal);
    if (mine.signal.aborted) return next.dispose();
    const same = actor?.object === next.object;
    if (!same) {
      if (actor) {
        scene.remove(actor.object);
        actor.mixer.stopAllAction();
        actor.dispose();
      }
      actor = Object.assign(next, { mixer: new THREE.AnimationMixer(next.object), action: null });
      actor.clips = [...next.clips].sort((a, b) => place(a.name) - place(b.name));
      scene.add(actor.object);
      play(actor.clips.find((c) => c.name === clip) ?? actor.clips[0]);
    }
    say();
  } catch (error) {
    if (mine.signal.aborted) return;
    console.error(error);
    chosen = before;
    listPeople();
    say(`${entry.label} did not load: ${error.message}. Pick someone to try again.`);
  }
}

// Player ---------------------------------------------------------------

let clip = 'idle';
let playing = true;
let speed = 1;

function play(next) {
  const before = actor.action;
  clip = next.name;
  const action = actor.mixer.clipAction(next);
  action.reset();
  action.setLoop(next.duration ? THREE.LoopRepeat : THREE.LoopOnce);
  action.clampWhenFinished = true;
  action.play();
  if (before && before !== action) {
    if (playing) action.crossFadeFrom(before, 0.2, false);
    else before.stop();
  }
  actor.action = action;
  listClips();
  setPlaying(true);
}

function setPlaying(on) {
  playing = on;
  $('#play').textContent = on ? 'Pause' : 'Play';
}
$('#play').addEventListener('click', () => setPlaying(!playing));
$('#speed').addEventListener('click', () => setSpeed(SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length]));
function setSpeed(value) {
  speed = value;
  $('#speed').textContent = `${value}×`;
  $('#speed').setAttribute('aria-label', `Speed ${value}`);
}
setSpeed(1);
$('#scrub').addEventListener('input', (e) => {
  if (!actor) return;
  setPlaying(false);
  // only the clip being looked at, even when it was still fading in
  for (const c of actor.clips) if (c.name !== clip) actor.mixer.existingAction(c)?.stop();
  actor.action.stopFading().setEffectiveWeight(1);
  actor.action.time = e.target.value * actor.action.getClip().duration * 0.9999;
});

// Lists ----------------------------------------------------------------

function button(label, pressed, onClick, image, kind) {
  const b = document.createElement('button');
  b.type = 'button';
  b.setAttribute('aria-pressed', pressed);
  if (image) {
    const img = new Image();
    img.src = image;
    img.alt = '';
    img.className = kind;
    b.append(img);
  }
  b.append(label);
  b.addEventListener('click', onClick);
  return b;
}

/** Fills a list once, then only moves the mark, so that focus and scrolling stay where they are. */
function list(nav, names, current, make) {
  const id = names.join('|');
  if (nav.dataset.names !== id) {
    nav.dataset.names = id;
    nav.replaceChildren(...names.map((_, i) => make(i)));
  }
  [...nav.children].forEach((b, i) => b.setAttribute('aria-pressed', i === current));
}

const listPeople = () =>
  list($('#people'), CAST.map((c) => c.label), CAST.indexOf(chosen), (i) => {
    const c = CAST[i];
    return button(c.label, false, () => choose(c), c.look ? badge(c.look) : `${BASE}people/${c.file}.jpg`, c.look ? 'arms' : 'photo');
  });
const listClips = () => {
  const { clips } = actor;
  list($('#clips'), clips.map((c) => c.name), clips.findIndex((c) => c.name === clip), (i) => button(NAMES[clips[i].name] ?? clips[i].name, false, () => play(clips[i])));
};

// Loop -----------------------------------------------------------------

const at = new THREE.Vector3();
const shift = new THREE.Vector3();

function step(dt) {
  if (actor) {
    actor.mixer.update(playing ? dt * speed : 0);
    actor.face(dt, clip);
    // dances wander off: keep the hips in the middle and the light on them
    actor.object.updateMatrixWorld(true);
    actor.hips.getWorldPosition(at);
    shift.set(at.x - orbit.target.x, 0, at.z - orbit.target.z).multiplyScalar(1 - Math.exp(-4 * dt));
    orbit.target.add(shift);
    lens.position.add(shift);
    key.target.position.copy(orbit.target);
    key.position.set(-2.4, 4.2, 3.4).add(orbit.target);
    rim.target.position.copy(orbit.target);
    rim.position.set(2.6, 2.6, -3.6).add(orbit.target);

    const { duration } = actor.action.getClip();
    const scrub = $('#scrub');
    scrub.disabled = !duration;
    scrub.value = duration ? actor.action.time / duration : 0;
    $('#time').textContent = duration ? `${actor.action.time.toFixed(1)} / ${duration.toFixed(1)} s` : 'Still pose';
  }
  orbit.update();
}

let before = performance.now();
renderer.setAnimationLoop((now) => {
  const dt = Math.min(0.05, Math.max(0, (now - before) / 1000));
  before = now;
  step(dt);
  renderer.render(scene, lens);
});

if (import.meta.env.DEV) window.__app = { scene, lens, renderer, orbit, step, get person() { return actor; } };

listPeople();
choose(CAST[0]);
