import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { grade } from '../grade.js';
import { loadKing } from '../knight/king.js';
import { createTerrain, loadLand, shared } from '../knight/land.js';
import { createRoads } from '../knight/roads.js';
import { createTowns, TOWNS } from '../knight/towns.js';
import { Flames } from '../knight/flames.js';
import { SUN } from '../knight/yard.js';

// The three towns and the capital's outer ward on their own: the same valley, castle and towns as the game
// (src/knight/land.js, king.js, towns.js), with the people and the fighting left out, so they can be walked round.

const $ = (s) => document.querySelector(s);
const say = (text) => {
  $('#status').hidden = !text;
  $('#status').textContent = text ?? '';
};

grade({ contrast: 1.1, colour: 0.82, balance: [0.98, 1.0, 1.04] });
const canvas = $('#view');
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
} catch {
  say('This browser could not start 3D graphics (WebGL 2).');
  throw new Error('WebGL 2 is not available');
}
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 0.95;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;

const time = { value: 0 };
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x565c61);
scene.fog = new THREE.Fog(0x565c61, 850, 2800);
const pmrem = new THREE.PMREMGenerator(renderer);
const environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environment = environment;
scene.environmentIntensity = 0.35;
pmrem.dispose();

const lens = new THREE.PerspectiveCamera(42, 1, 0.5, 6000);
const orbit = new OrbitControls(lens, canvas);
Object.assign(orbit, { enableDamping: true, dampingFactor: 0.08, minDistance: 10, maxDistance: 2600, maxPolarAngle: Math.PI * 0.54 });

scene.add(new THREE.HemisphereLight(0xaeb6bf, 0x3a352c, 0.75));
const sun = new THREE.DirectionalLight(0xd6dde6, 3.2);
sun.castShadow = true;
sun.shadow.mapSize.setScalar(4096);
Object.assign(sun.shadow.camera, { left: -200, right: 200, top: 200, bottom: -200, near: 20, far: 1400 });
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.6;
scene.add(sun, sun.target);

function resize() {
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(innerWidth, innerHeight, false);
  lens.aspect = innerWidth / innerHeight;
  lens.updateProjectionMatrix();
}
addEventListener('resize', resize);
resize();

let land = null;
let terrain = null;
const town = (name) => TOWNS.find((t) => t.name.toLowerCase() === name);
function view(name) {
  if (!land) return null;
  const h = (x, z) => land.height(x, z);
  const at = (t, dx, dy, dz, span) => ({ target: [t.x, h(t.x, t.z) + 3, t.z], pos: [t.x + dx, h(t.x, t.z) + dy, t.z + dz], span });
  const views = {
    aldmere: at(town('aldmere'), -88, 40, 108, 190),
    stoneford: at(town('stoneford'), 96, 44, 112, 190),
    hightown: at(town('hightown'), -92, 46, -104, 200),
    capital: { target: [15, -10, -380], pos: [235, 165, 30], span: 460 },
    valley: { target: [-30, -15, -120], pos: [460, 400, 460], span: 900 },
  };
  return views[name];
}
function look(name) {
  const v = view(name);
  if (!v) return;
  lens.position.set(...v.pos);
  orbit.target.set(...v.target);
  orbit.update();
  sun.target.position.set(...v.target);
  sun.position.copy(sun.target.position).addScaledVector(SUN, 420);
  Object.assign(sun.shadow.camera, { left: -v.span, right: v.span, top: v.span, bottom: -v.span });
  sun.shadow.camera.updateProjectionMatrix();
  renderer.shadowMap.needsUpdate = true;
}
for (const b of document.querySelectorAll('[data-view]')) b.addEventListener('click', () => look(b.dataset.view));

/** Plain copies of the game's outdoor materials, as in the king's castle viewer: the same pictures, lit for looking. */
const cache = new Map();
function plainify(root) {
  const plain = (m) => {
    if (!cache.has(m)) {
      cache.set(
        m,
        m.isMeshBasicMaterial
          ? m
          : m.name === 'moat'
            ? new THREE.MeshStandardMaterial({ color: '#16221b', roughness: 0.1, metalness: 0, envMap: environment, envMapIntensity: 0.7 })
            : new THREE.MeshStandardMaterial({
                name: m.name, color: m.color.clone(), map: m.map, normalMap: m.normalMap,
                normalScale: m.normalScale?.clone(), roughness: m.roughness, metalness: m.metalness,
                vertexColors: m.vertexColors, envMap: environment, envMapIntensity: 0.45,
              }),
      );
    }
    return cache.get(m);
  };
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.material = plain(o.material);
    o.castShadow = o.receiveShadow = true;
  });
}

let king = null;
let towns = null;
let flames = null;
async function load() {
  say('Loading the valley…');
  land = await loadLand(renderer, { touch: false });
  terrain = createTerrain(scene, land, { environment });
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  say('Loading the king’s castle…');
  king = await loadKing(scene, land, renderer, { environment, time, touch: false, onProgress: (k) => say(`Loading the king’s castle… ${Math.round(k * 100)}%`) }, loader);
  say('Building the towns…');
  towns = createTowns(scene, land, { environment, looks: king.looks, time });
  const roads = createRoads(scene, land, { environment, looks: king.looks });
  plainify(king.root);
  plainify(towns.group);
  flames = new Flames(scene, towns.flames ?? []); // the towns' lamps and hearths, burning (after plainify, so the flame shader survives)
  for (const name of ['bridge', 'port1', 'port2']) king.move(name, true, true);
  king.update(0, lens);
  renderer.shadowMap.needsUpdate = true;
  look('stoneford');
  window.__towns = { renderer, scene, lens, orbit, king, towns, roads, land, look };
  say();
  window.__townsReady = true;
}
load().catch((error) => {
  console.error(error);
  say(`The towns could not be loaded: ${error?.message ?? error}. Reload the page to try again.`);
});

const clock = new THREE.Clock();
const frustum = new THREE.Frustum();
const pm = new THREE.Matrix4();
renderer.setAnimationLoop(() => {
  const dt = Math.min(0.05, clock.getDelta());
  time.value += dt;
  king?.update?.(dt, lens);
  flames?.update(dt, lens.position);
  orbit.update();
  if (terrain) {
    shared.viewer.value.copy(lens.position);
    pm.multiplyMatrices(lens.projectionMatrix, lens.matrixWorldInverse);
    frustum.setFromProjectionMatrix(pm);
    terrain.update(lens, frustum);
  }
  renderer.render(scene, lens);
});
