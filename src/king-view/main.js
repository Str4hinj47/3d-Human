import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { grade } from '../grade.js';
import { loadKing } from '../knight/king.js';
import { createTerrain, loadLand, shared } from '../knight/land.js';
import { createRoads } from '../knight/roads.js';
import { createTowns } from '../knight/towns.js';
import { SUN } from '../knight/yard.js';

// The king's castle on its own, with the new outer ward round the capital's suburbs: the same valley, model and
// loaders as the game (src/knight/land.js, king.js, towns.js), with the people, carts and fighting left out.

const $ = (s) => document.querySelector(s);
const say = (text) => {
  $('#status').hidden = !text;
  $('#status').textContent = text ?? '';
};

grade({ contrast: 1.1, colour: 0.82, balance: [0.98, 1.0, 1.04] }); // the game's grey light, a little lifted for looking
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
canvas.addEventListener('webglcontextlost', () => say('The graphics chip ran out of memory. Close other 3D tabs and reload this page.'));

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
Object.assign(orbit, { enableDamping: true, dampingFactor: 0.08, minDistance: 12, maxDistance: 2400, maxPolarAngle: Math.PI * 0.54 });

scene.add(new THREE.HemisphereLight(0xaeb6bf, 0x3a352c, 0.75));
const sun = new THREE.DirectionalLight(0xd6dde6, 3.2);
sun.position.copy(SUN).multiplyScalar(420).add(new THREE.Vector3(15, -17, -650));
sun.castShadow = true;
sun.shadow.mapSize.setScalar(4096);
Object.assign(sun.shadow.camera, { left: -340, right: 340, top: 340, bottom: -340, near: 20, far: 1100 });
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.6;
scene.add(sun, sun.target);
sun.target.position.set(15, -10, -640);

function resize() {
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(innerWidth, innerHeight, false);
  lens.aspect = innerWidth / innerHeight;
  lens.updateProjectionMatrix();
}
addEventListener('resize', resize);
resize();

/** Camera positions in the game's metres: the castle stands at (15, -17, -660). */
const VIEWS = {
  front: { pos: [15, 30, -285], target: [15, 2, -660] },
  east: { pos: [370, 95, -600], target: [15, 0, -660] },
  aerial: { pos: [235, 335, -350], target: [15, -14, -615] },
  keep: { pos: [42, -6, -612], target: [15, 12, -716] },
  ward: { pos: [265, 175, 10], target: [15, -12, -370], span: 580, sun: [15, -10, -380] },
  gate: { pos: [85, 10, -95], target: [15, -2, -190], span: 170, sun: [15, -8, -220] },
};
function look(name) {
  const v = VIEWS[name];
  if (!v) return;
  lens.position.set(...v.pos);
  orbit.target.set(...v.target);
  orbit.update();
  // the one shadow map follows the view: tight on the castle alone, wide over the whole outer ward
  const span = v.span ?? 340;
  sun.target.position.set(...(v.sun ?? [15, -10, -640]));
  sun.position.copy(sun.target.position).addScaledVector(SUN, 420);
  Object.assign(sun.shadow.camera, { left: -span, right: span, top: span, bottom: -span, near: 20, far: span > 340 ? 2000 : 1100 });
  sun.shadow.camera.updateProjectionMatrix();
  renderer.shadowMap.needsUpdate = true;
}
look('front');
// a first framing that shows the front, the bridge and the east wall together
lens.position.set(195, 108, -388);
orbit.target.set(15, 0, -650);
orbit.update();

for (const b of document.querySelectorAll('[data-view]')) b.addEventListener('click', () => look(b.dataset.view));

/** The game's castle and town materials also read the valley's light maps; here they get plain copies of the same pictures. */
const plainCache = new Map();
function plainify(root) {
  const plain = (m) => {
    if (!plainCache.has(m)) {
      plainCache.set(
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
    return plainCache.get(m);
  };
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.material = plain(o.material);
    o.castShadow = o.receiveShadow = true;
  });
}

let king = null;
let towns = null;
let land = null;
let terrain = null;
let bridgeDown = true;
$('#bridge').addEventListener('click', () => {
  if (!king) return;
  bridgeDown = !bridgeDown;
  king.move('bridge', bridgeDown);
  $('#bridge').textContent = bridgeDown ? 'Raise the drawbridge' : 'Lower the drawbridge';
});

async function load() {
  say('Loading the valley…');
  land = await loadLand(renderer, { touch: false });
  terrain = createTerrain(scene, land, { environment });
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  king = await loadKing(scene, land, renderer, { environment, time, touch: false, onProgress: (k) => say(`Loading the king's castle… ${Math.round(k * 100)}%`) }, loader);
  say('Building the towns…');
  towns = createTowns(scene, land, { environment, looks: king.looks, time });
  const roads = createRoads(scene, land, { environment, looks: king.looks });
  plainify(king.root);
  plainify(towns.group);
  for (const name of ['bridge', 'port1', 'port2']) king.move(name, true, true);
  king.update(0, lens);
  renderer.shadowMap.needsUpdate = true;
  window.__king = { renderer, scene, lens, orbit, king, towns, roads, land, look };
  say();
  window.__kingReady = true;
}
load().catch((error) => {
  console.error(error);
  say(`The castle could not be loaded: ${error?.message ?? error}. Reload the page to try again.`);
});

const clock = new THREE.Clock();
const frustum = new THREE.Frustum();
const pm = new THREE.Matrix4();
renderer.setAnimationLoop(() => {
  const dt = Math.min(0.05, clock.getDelta());
  time.value += dt;
  king?.update?.(dt, lens);
  orbit.update();
  if (terrain) {
    shared.viewer.value.copy(lens.position);
    pm.multiplyMatrices(lens.projectionMatrix, lens.matrixWorldInverse);
    frustum.setFromProjectionMatrix(pm);
    terrain.update(lens, frustum);
  }
  renderer.render(scene, lens);
});
