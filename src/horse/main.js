import '@fontsource-variable/instrument-sans';
import './style.css';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { grade } from '../grade.js';
import still from './arabian.glb?url';

// The horse on a plain backdrop. The game does not use anything from this folder.

const ANIMATED = 'https://grab3d.com/dl/arabian-horse-rigged/arabian-horse-rigged.glb';
const LENGTH = 2.4; // metres from nose to tail
const SPEEDS = [1, 0.5, 0.25];
const $ = (s) => document.querySelector(s);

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
renderer.shadowMap.autoUpdate = false; // drawn again only when the horse changes or moves
renderer.setClearColor('#8b8d8f');
canvas.addEventListener('webglcontextlost', () => say('The graphics chip ran out of memory. Close other 3D tabs and reload this page.'));

const scene = new THREE.Scene();
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.03).texture;
scene.environmentIntensity = 0.5;

const key = new THREE.DirectionalLight('#fff1e0', 3.4);
key.position.set(-2.8, 4.6, 3.2);
key.castShadow = true;
key.shadow.mapSize.setScalar(4096);
Object.assign(key.shadow.camera, { left: -2.2, right: 2.2, top: 2.2, bottom: -2.2, near: 1, far: 12 });
key.shadow.bias = -0.0004;
key.shadow.normalBias = 0.006;
key.shadow.radius = 4;
const rim = new THREE.DirectionalLight('#dce8ff', 2);
rim.position.set(2.8, 2.6, -3.6);
const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ opacity: 0.42 }));
floor.receiveShadow = true;
scene.add(key, rim, floor);

const lens = new THREE.PerspectiveCamera(30, 1, 0.05, 100);
const orbit = new OrbitControls(lens, canvas);
Object.assign(orbit, { enableDamping: true, enablePan: false, minDistance: 0.7, maxDistance: 12, maxPolarAngle: Math.PI * 0.52, autoRotateSpeed: 1.2 });

/** Camera positions: where from, what at, and how much of the horse has to fit across the picture, in metres. */
const VIEWS = {
  whole: { from: [0.72, 0.16, 0.68], at: [0, 1.02, 0], wide: 2.6 },
  head: { from: [0.75, 0.08, 0.66], at: [0, 1.68, 0.86], wide: 1.05 },
  side: { from: [1, 0.05, 0], at: [0, 1.02, 0], wide: 2.8 },
  back: { from: [0.62, 0.2, -0.78], at: [0, 1.02, 0], wide: 2.6 },
};
function look(name) {
  const { from, at, wide } = VIEWS[name];
  const half = Math.tan(THREE.MathUtils.degToRad(lens.fov / 2));
  const away = Math.max(wide / 2 / (half * lens.aspect), (wide * 0.96) / 2 / half) * 1.2;
  orbit.target.set(...at);
  lens.position.set(...from).setLength(away).add(orbit.target);
  orbit.update();
}
for (const b of document.querySelectorAll('[data-view]')) b.addEventListener('click', () => look(b.dataset.view));
$('#turn').addEventListener('click', () => {
  orbit.autoRotate = !orbit.autoRotate;
  $('#turn').setAttribute('aria-pressed', orbit.autoRotate);
});

function resize() {
  renderer.setPixelRatio(Math.min(2, devicePixelRatio));
  renderer.setSize(innerWidth, innerHeight, false);
  lens.aspect = innerWidth / innerHeight;
  lens.setViewOffset(innerWidth, innerHeight, 0, innerWidth > 760 ? 38 : 20, innerWidth, innerHeight); // clear of the bar below
}
addEventListener('resize', resize);
resize();
look('whole');

// Horse ----------------------------------------------------------------

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
let horse = null;

function drop(object) {
  scene.remove(object);
  object.traverse((o) => {
    if (!o.isMesh) return;
    o.geometry.dispose();
    o.skeleton?.dispose();
    for (const m of [o.material].flat()) {
      for (const value of Object.values(m)) if (value?.isTexture) value.dispose();
      m.dispose();
    }
  });
}

function show({ scene: model, animations }) {
  const sharp = renderer.capabilities.getMaxAnisotropy();
  let meshes = 0;
  model.traverse((o) => {
    if (!o.isMesh) return;
    meshes += 1;
    o.castShadow = o.receiveShadow = true;
    o.frustumCulled = false;
    for (const m of [o.material].flat()) for (const map of [m.map, m.normalMap, m.roughnessMap]) if (map) map.anisotropy = sharp;
  });
  if (!meshes) throw new Error('there is no model in that file');

  // stand it on the floor, in the middle, at its real length, facing the same way
  const object = new THREE.Group().add(model);
  const box = new THREE.Box3().setFromObject(model, true);
  const size = box.getSize(new THREE.Vector3());
  if (size.x > size.z) object.rotation.y = -Math.PI / 2;
  const scale = LENGTH / Math.max(size.x, size.z);
  object.scale.setScalar(scale);
  const middle = box.getCenter(new THREE.Vector3()).setY(box.min.y).multiplyScalar(scale).applyEuler(object.rotation);
  object.position.sub(middle);

  if (horse) {
    horse.mixer.stopAllAction();
    drop(horse.object);
  }
  horse = { object, clips: animations, mixer: new THREE.AnimationMixer(model), action: null };
  scene.add(object);
  renderer.shadowMap.needsUpdate = true;
  $('#clips').hidden = $('#player').hidden = !animations.length;
  $('#animated').hidden = animations.length > 0;
  $('#clips').replaceChildren(...animations.map((clip) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = clip.name.replace(/^.*\|/, '').replaceAll('_', ' ');
    b.addEventListener('click', () => play(clip));
    return b;
  }));
  if (animations.length) play(animations.find((c) => /idle/i.test(c.name)) ?? animations[0]);
}

async function open(source, label) {
  say(`Loading ${label}`);
  const url = typeof source === 'string' ? source : URL.createObjectURL(source);
  try {
    show(await loader.loadAsync(url, (e) => e.lengthComputable && say(`Loading ${label}: ${Math.round((e.loaded / e.total) * 100)}%`)));
    say();
    return true;
  } catch (error) {
    console.warn(error);
    say(horse ? '' : `The horse did not load: ${error.message}. Reload the page to try again.`);
    return false;
  } finally {
    if (url !== source) URL.revokeObjectURL(url);
  }
}

$('#fetch').addEventListener('click', async () => {
  $('#fetch').disabled = true;
  if (!(await open(ANIMATED, 'the animated horse'))) {
    const link = Object.assign(document.createElement('a'), { href: ANIMATED, target: '_blank', rel: 'noreferrer', textContent: 'Download it from Grab3D' });
    $('#note').replaceChildren('It could not be loaded directly. ', link, ' (15 MB, free), then drop the file on this page.');
    $('#fetch').hidden = true;
  }
  $('#fetch').disabled = false;
});

async function openFile(file) {
  if (file && !(await open(file, file.name))) $('#note').textContent = `${file.name} could not be opened. Choose a GLB file with a horse in it.`;
}
$('#open').addEventListener('click', () => $('#file').click());
$('#file').addEventListener('change', (e) => {
  openFile(e.target.files[0]);
  e.target.value = '';
});
addEventListener('dragover', (e) => {
  e.preventDefault();
  document.body.classList.add('dropping');
});
addEventListener('dragleave', (e) => e.relatedTarget || document.body.classList.remove('dropping'));
addEventListener('drop', (e) => {
  e.preventDefault();
  document.body.classList.remove('dropping');
  openFile(e.dataTransfer.files[0]);
});

// Player ---------------------------------------------------------------

let playing = true;
let speed = 1;

function setPlaying(on) {
  playing = on;
  $('#play').textContent = on ? 'Pause' : 'Play';
}
function play(clip) {
  const before = horse.action;
  const action = horse.mixer.clipAction(clip);
  if (before !== action) {
    action.reset().play();
    if (before && playing) action.crossFadeFrom(before, 0.3, false);
    else before?.stop();
  }
  horse.action = action;
  [...$('#clips').children].forEach((b, i) => b.setAttribute('aria-pressed', horse.clips[i] === clip));
  setPlaying(true);
}
$('#play').addEventListener('click', () => setPlaying(!playing));
$('#speed').addEventListener('click', () => {
  speed = SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length];
  $('#speed').textContent = `${speed}×`;
  $('#speed').setAttribute('aria-label', `Speed ${speed}`);
});
$('#scrub').addEventListener('input', (e) => {
  setPlaying(false);
  for (const c of horse.clips) if (c !== horse.action.getClip()) horse.mixer.existingAction(c)?.stop();
  horse.action.stopFading().setEffectiveWeight(1);
  horse.action.time = e.target.value * horse.action.getClip().duration * 0.9999;
});

// Loop -----------------------------------------------------------------

let before = performance.now();
renderer.setAnimationLoop((now) => {
  const dt = Math.min(0.05, Math.max(0, (now - before) / 1000));
  before = now;
  if (horse?.action) {
    horse.mixer.update(playing ? dt * speed : 0);
    renderer.shadowMap.needsUpdate = true;
    const { duration } = horse.action.getClip();
    $('#scrub').value = duration ? horse.action.time / duration : 0;
    $('#time').textContent = `${horse.action.time.toFixed(1)} / ${duration.toFixed(1)} s`;
  }
  orbit.update(dt);
  renderer.render(scene, lens);
});

if (import.meta.env.DEV) window.__horse = { look, get horse() { return horse; } };

open(still, 'the horse');
