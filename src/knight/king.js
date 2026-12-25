import * as THREE from 'three';
import { CROWN } from './coats.js';
import { outdoor, shared } from './land.js';
import { fire, hang, SUN } from './yard.js';
import { furnishCastle } from './interior.js';
import { json, loadWith } from '../download.js';

// The king's castle and his city: how they look, what is solid, what can be walked on, and the gates that move.
// tools/king/build.py makes the shapes and king.json. There, and in this file, 0 is the middle of the castle, x east and z south.

const BASE = `${import.meta.env.BASE_URL}king/`;
const { clamp } = THREE.MathUtils;
const CELL = 8;
const BRIDGE = { z: 93.1, long: 12.6, half: 2.75 };
const PICTURES = ['stone', 'block', 'slate', 'tile', 'plaster', 'timber', 'planks', 'paving', 'cloth'];
const LOOKS = {
  stone: [0.95, 1.3], block: [0.93, 1.2], slate: [0.62, 1], tile: [0.85, 1.1], plaster: [0.96, 0.8], timber: [0.85, 1], planks: [0.8, 1], paving: [0.9, 1], cloth: [1, 0.7],
  iron: [0.55, 0, 0.85], steel: [0.32, 0, 1], gold: [0.38, 0, 1], glass: [0.12, 0], dark: [1, 0],
};

async function materials(environment, renderer) {
  const loader = new THREE.TextureLoader();
  const picture = async (name, srgb) => {
    const t = await loadWith(loader, `${BASE}tex/${name}.webp`);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.flipY = false;
    t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    return t;
  };
  const set = {};
  await Promise.all(Object.entries(LOOKS).map(async ([name, [roughness, bumps, metalness = 0]]) => {
    const pictured = PICTURES.includes(name);
    const [map, normalMap] = pictured ? await Promise.all([picture(name, true), picture(`${name}_n`)]) : [];
    const m = new THREE.MeshStandardMaterial({ name, vertexColors: true, roughness, metalness, envMap: environment });
    if (pictured) Object.assign(m, { map, normalMap, normalScale: new THREE.Vector2(bumps, -bumps) });
    if (name === 'glass') m.color.set('#26333c');
    if (name === 'gold') m.color.set('#d9a441');
    if (name === 'iron') m.color.set('#77736d');
    if (name === 'steel') m.color.set('#c4c6ca');
    set[name] = outdoor(m, { key: 'king' });
    m.userData.outdoor = true;
  }));
  return set;
}

export async function loadKing(scene, land, renderer, { environment, time, touch, onProgress }, loader) {
  const [gltf, info, looks] = await Promise.all([
    loadWith(loader, `${BASE}king.scene`, (e) => onProgress(e.loaded / 6.6e6)),
    json(`${BASE}king.json`),
    materials(environment, renderer),
  ]);
  const [ox, oz] = land.king.at;
  const oy = land.king.level;
  const { spots } = info;
  const root = new THREE.Group();
  root.position.set(ox, oy, oz);
  scene.add(root);

  // what stands still, and the parts of what moves by name
  const things = {};
  const still = new THREE.Group();
  root.add(still);
  gltf.scene.updateMatrixWorld(true);
  const meshes = [];
  gltf.scene.traverse((o) => o.isMesh && meshes.push(o));
  for (const o of meshes) {
    o.material = looks[o.material.name];
    o.receiveShadow = true;
    const name = [o.userData.name, o.parent?.userData.name].map((n) => /thing-([a-z0-9]+)/.exec(n ?? '')?.[1]).find(Boolean);
    const moved = o.matrixWorld.clone();
    (name ? (things[name] ??= new THREE.Group()) : still).add(o);
    moved.decompose(o.position, o.quaternion, o.scale);
    if (name) o.castShadow = true;
  }

  // ---- the gates
  const part = (name, x, y, z, turn = 0) => {
    const g = things[name].clone();
    g.position.set(x, y, z);
    g.rotation.y = turn;
    root.add(g);
    return g;
  };
  const bridge = part('bridge', 0, 0.05, BRIDGE.z);
  const port1 = part('port1', 0, 0, 90);
  const port2 = part('port2', 0, 0, -1.5);
  const postern = part('postern', 85, 0, 31, Math.PI / 2);
  const [wx, wy, wz, wt] = spots.winch[0];
  part('winch', wx, wy, wz, wt);
  const drum = part('drum', wx, wy + 1.05, wz, wt);
  const chains = [-1, 1].map((s) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 1, 6).translate(0, 0.5, 0), looks.iron);
    m.geometry.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(m.geometry.attributes.position.count * 3).fill(0.4), 3));
    m.position.set(s * 2.45, 8.8, 92.6);
    root.add(m);
    return m;
  });
  // how far each is open, 0 to 1; `to`: where it is going, `pace`: how fast
  const gates = { bridge: { at: 0, to: 0, pace: 0.16 }, port1: { at: 0, to: 0, pace: 0.2 }, port2: { at: 0, to: 0, pace: 0.2 }, postern: { at: 0, to: 0, pace: 1.2 } };
  const end = new THREE.Vector3();
  const UP = new THREE.Vector3(0, 1, 0);
  function pose() {
    const fallen = gates.bridge.at ** 2; // slow at first, then with its own weight
    bridge.rotation.x = -(1 - fallen) * (Math.PI / 2 - 0.03);
    drum.rotation.x = -fallen * 14;
    port1.position.y = gates.port1.at * 6.4;
    port2.position.y = gates.port2.at * 5.5;
    postern.rotation.y = Math.PI / 2 - gates.postern.at * 1.7;
    for (const c of chains) {
      end.set(c.position.x, 0.2, 11.7).applyEuler(bridge.rotation).add(bridge.position).sub(c.position);
      c.scale.y = end.length();
      c.quaternion.setFromUnitVectors(UP, end.normalize());
    }
  }

  // ---- what is solid
  const grid = new Map();
  const put = (x0, x1, z0, z1, thing) => {
    for (let i = Math.floor(x0 / CELL); i <= Math.floor(x1 / CELL); i++) {
      for (let j = Math.floor(z0 / CELL); j <= Math.floor(z1 / CELL); j++) {
        const key = i * 1000 + j;
        if (!grid.has(key)) grid.set(key, { solids: [], floors: [] });
        grid.get(key)[thing.floor ? 'floors' : 'solids'].push(thing);
      }
    }
  };
  const around = (x, z, hx, hz, a, thing) => {
    const c = Math.abs(Math.cos(a));
    const s = Math.abs(Math.sin(a));
    const ex = hx * c + hz * s + 0.8;
    const ez = hx * s + hz * c + 0.8;
    put(x - ex, x + ex, z - ez, z + ez, thing);
  };
  const box = ([x, z, hx, hz, a, y0, y1, kind], shut) => {
    // the parapets are as high as their gaps for an arrow, and as their teeth for a man
    const thin = hz < 0.3 && y0 > 5;
    const b = { x, z, hx, hz, a, c: Math.cos(a), s: Math.sin(a), y0, y1, top: thin ? Math.min(y1, y0 + 1.05) : y1, kind, thin, low: y1 - y0 < 2, shut };
    around(x, z, hx, hz, a, b);
    return b;
  };
  info.boxes.forEach((b) => box(b));
  const decks = [...spots.tower, ...spots.gatetower];
  for (const [x, z, r, y0, y1, kind] of info.rounds) {
    const deck = decks.find((d) => Math.hypot(d[0] - x, d[2] - z) < 0.1);
    const top = deck ? deck[1] : y1;
    around(x, z, r, r, 0, { x, z, r, y0, y1: top, top, kind, low: top - y0 < 2 });
    if (!deck) continue;
    around(x, z, r, r, 0, { x, z, r: r + 0.25, inner: r - 0.25, y0: top, y1: top + 1.9, top: top + 1.05, kind, thin: true });
    around(x, z, r, r, 0, { floor: true, x, z, r, ya: top, yb: top });
  }
  for (const [x, z, hx, hz, a, ya, yb] of info.floors) around(x, z, hx, hz, a, { floor: true, x, z, hx, hz, c: Math.cos(a), s: Math.sin(a), ya, yb });
  box([0, 90, 3, 0.15, 0, 0, 7, 'wood'], () => gates.port1.at < 0.5);
  box([0, -1.5, 2.5, 0.15, 0, 0, 6, 'wood'], () => gates.port2.at < 0.5);
  box([85, 30, 0.15, 1, 0, 0, 2.9, 'wood'], () => gates.postern.at < 0.5);
  box([0, BRIDGE.z, 2.75, 0.2, 0, 0, 12.6, 'wood'], () => gates.bridge.at < 0.9);
  around(0, BRIDGE.z + BRIDGE.long / 2, BRIDGE.half + 0.1, BRIDGE.long / 2, 0, { floor: true, x: 0, z: BRIDGE.z + BRIDGE.long / 2, hx: BRIDGE.half + 0.1, hz: BRIDGE.long / 2, c: 1, s: 0, ya: 0.15, yb: 0.15, open: () => gates.bridge.at > 0.95 });

  /** The tower whose top is at this spot, in the app's metres: { x, z, r }. */
  const towerAt = (p) => {
    const t = info.rounds.find(([x, z, r]) => Math.hypot(x - p.x + ox, z - p.z + oz) < r && decks.some((d) => Math.hypot(d[0] - x, d[2] - z) < 0.1 && Math.abs(d[1] + oy - p.y) < 1));
    return t && { x: t[0] + ox, z: t[1] + oz, r: t[2] - 0.66 };
  };
  const NONE = { solids: [], floors: [] };
  const cellAt = (x, z) => grid.get(Math.floor(x / CELL) * 1000 + Math.floor(z / CELL)) ?? NONE;
  const inside = (x, z) => x > -112 && x < 116 && z > -112 && z < 292;
  const inBox = (b, x, z) => {
    const dx = x - b.x;
    const dz = z - b.z;
    return Math.abs(dx * b.c - dz * b.s) < b.hx && Math.abs(dx * b.s + dz * b.c) < b.hz;
  };
  const within = (b, x, z) => {
    if (!b.r) return inBox(b, x, z);
    const d = Math.hypot(x - b.x, z - b.z);
    return d < b.r && !(d < b.inner);
  };
  /** The solid thing at this point, for arrows and the camera; `eyes` look over parapets and barrels. */
  const at = (x, y, z, eyes) => cellAt(x, z).solids.find((b) => y > b.y0 && y < b.top && !(eyes && (b.thin || b.low)) && (!b.shut || b.shut()) && within(b, x, z));

  /** The highest floor at x, z that a man whose feet are at y can stand on. */
  function floorAt(x, z, y) {
    let best = -Infinity;
    for (const f of cellAt(x, z).floors) {
      if (f.open && !f.open()) continue;
      let h = f.ya;
      if (f.r) {
        if (Math.hypot(x - f.x, z - f.z) > f.r) continue;
      } else {
        const dx = x - f.x;
        const dz = z - f.z;
        const lx = dx * f.c - dz * f.s;
        if (Math.abs(lx) > f.hx || Math.abs(dx * f.s + dz * f.c) > f.hz) continue;
        h += (f.yb - f.ya) * (lx / f.hx / 2 + 0.5);
      }
      if (h <= y + 0.75 && h > best) best = h;
    }
    return best;
  }

  // ---- water in the moat
  const shape = new THREE.Shape([[-111, -111], [111, -111], [111, 111], [-111, 111]].map(([x, y]) => new THREE.Vector2(x, y)));
  shape.holes.push(new THREE.Path([[-92, -92], [-92, 92], [92, 92], [92, -92]].map(([x, y]) => new THREE.Vector2(x, y))));
  const water = new THREE.Mesh(new THREE.ShapeGeometry(shape).rotateX(-Math.PI / 2), outdoor(new THREE.MeshStandardMaterial({ name: 'moat', color: '#141d17', roughness: 0.08, envMap: environment }), {
    key: 'moat',
    fragment(shader) {
      shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_maps>', `
        { vec2 w = ( cameraPosition - ( vec4( vViewPosition, 0.0 ) * viewMatrix ).xyz ).xz;
          float t = time * 0.5;
          vec2 tilt = vec2( lump( w * 1.3 + t ) - lump( w * 1.3 + vec2( 0.4, 0.0 ) + t ), lump( w * 1.3 + 7.0 - t ) - lump( w * 1.3 + vec2( 7.0, 7.4 ) - t ) ) * 0.12;
          normal = normalize( ( viewMatrix * vec4( normalize( vec3( tilt.x, 1.0, tilt.y ) ), 0.0 ) ).xyz ); }`);
    },
  }));
  water.position.y = -3.1;
  water.receiveShadow = true;
  root.add(water);

  // ---- cloth and fire
  const spotAt = ([x, y, z]) => new THREE.Vector3(x + ox, y + oy, z + oz);
  const quiet = (g) => g.traverse((o) => (o.castShadow = false));
  spots.banner.forEach((b, i) => quiet(hang(scene, CROWN, spotAt(b), time, { w: i < 4 ? 2.2 : 1.7, h: i < 4 ? 6 : i < 6 ? 7 : 3.6, turn: b[3] })));
  quiet(hang(scene, CROWN, spotAt(spots.arms[0]), time, { w: 2.2, h: 2.9, arms: false }).translateY(1.5));
  for (const f of spots.flag) quiet(hang(scene, CROWN, spotAt(f).add(new THREE.Vector3(1.1, 0, 0)), time, { w: 2, h: 3, arms: false }));
  const flames = spots.fire.map((f) => fire(scene, spotAt(f), time, { glow: false }));
  const furnish = furnishCastle({ parent: still, scene, out: (x, y, z) => new THREE.Vector3(x + ox, y + oy, z + oz), time, environment });

  // ---- its shadow, which never changes but for the gates
  root.updateMatrixWorld(true);
  const size = Math.min(touch ? 2048 : 4096, renderer.capabilities.maxTextureSize);
  const shade = new THREE.WebGLRenderTarget(size, size, { depthTexture: new THREE.DepthTexture(size, size, THREE.UnsignedIntType), minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
  Object.assign(shade.depthTexture, { compareFunction: THREE.LessEqualCompare, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
  shared.kingShade.value = shade.depthTexture;
  const light = new THREE.OrthographicCamera();
  light.position.set(ox, oy, oz + 90).addScaledVector(SUN, 300);
  light.lookAt(ox, oy, oz + 90);
  light.updateMatrixWorld();
  const bounds = new THREE.Box3(new THREE.Vector3(-100, -9, -100), new THREE.Vector3(100, 53, 285)).translate(root.position).applyMatrix4(light.matrixWorldInverse);
  Object.assign(light, { left: bounds.min.x, right: bounds.max.x, bottom: bounds.min.y, top: bounds.max.y, near: -bounds.max.z - 5, far: -bounds.min.z + 5 });
  light.updateProjectionMatrix();
  shared.kingAt.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5 - 0.0005, 0, 0, 0, 1).multiply(light.projectionMatrix).multiply(light.matrixWorldInverse);
  const casts = new THREE.Scene();
  casts.overrideMaterial = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, colorWrite: false });
  function castShade() {
    const parts = [still, bridge, port1, port2, postern];
    const before = renderer.getRenderTarget();
    renderer.setRenderTarget(shade);
    renderer.clear();
    casts.add(root); // for a moment
    water.visible = false;
    const seen = root.children.filter((o) => o.visible && !parts.includes(o));
    for (const o of seen) o.visible = false;
    renderer.render(casts, light);
    for (const o of seen) o.visible = true;
    water.visible = true;
    scene.add(root);
    renderer.setRenderTarget(before);
  }
  pose();
  castShade();
  // one mesh for each picture is enough for the shadow, but the city is drawn in parts: they stay as they came
  still.traverse((o) => (o.matrixAutoUpdate = false));

  let turning = false;
  const king = {
    towerAt, root, info, spots, gates, things, looks,
    /** Between the app's metres and the castle's own. */
    out: (x, y, z) => new THREE.Vector3(x + ox, y + oy, z + oz),
    here: (p) => ({ x: p.x - ox, y: p.y - oy, z: p.z - oz }),
    /** Opens or shuts one of the gates; `now`: at once. */
    move(name, open, now) {
      gates[name].to = open ? 1 : 0;
      if (now) gates[name].at = gates[name].to;
      turning = true;
    },
    /** Returns the gates that have just stopped. */
    update(dt, camera) {
      furnish.update(dt, camera);
      for (const f of flames) f.rotation.y = Math.atan2(camera.position.x - f.position.x, camera.position.z - f.position.z);
      if (!turning) return [];
      const done = [];
      turning = false;
      for (const [name, g] of Object.entries(gates)) {
        if (g.at === g.to) continue;
        g.at = clamp(g.at + Math.sign(g.to - g.at) * g.pace * dt, 0, 1);
        if (g.at === g.to) done.push(name);
        else turning = true;
      }
      pose();
      root.updateMatrixWorld(true);
      if (!turning) castShade();
      return done;
    },
    inside: (p) => inside(p.x - ox, p.z - oz),
    /** Within the walls of the castle itself. */
    walled: (p) => Math.max(Math.abs(p.x - ox), Math.abs(p.z - oz)) < 92,
    /** Without `y`: for someone who stays on the ground, or on a bridge over it. */
    height(x, z, y, ground) {
      const lx = x - ox;
      const lz = z - oz;
      if (!inside(lx, lz)) return ground;
      return Math.max(ground, floorAt(lx, lz, y === undefined ? 1 : y - oy) + oy);
    },
    collide(p, radius) {
      let x = p.x - ox;
      let z = p.z - oz;
      if (!inside(x, z)) return;
      const y = p.y - oy;
      for (let again = 0; again < 2; again++) {
        for (const b of cellAt(x, z).solids) {
          if (b.y1 < y + 0.5 || b.y0 > y + 1.75 || (b.shut && !b.shut())) continue;
          const dx = x - b.x;
          const dz = z - b.z;
          if (b.r) {
            const d = Math.hypot(dx, dz);
            if (d < 1e-4) continue;
            if (b.inner && d < (b.inner + b.r) / 2) {
              if (d > b.inner - radius) (x = b.x + (dx / d) * (b.inner - radius)), (z = b.z + (dz / d) * (b.inner - radius));
            } else if (d < b.r + radius) (x = b.x + (dx / d) * (b.r + radius)), (z = b.z + (dz / d) * (b.r + radius));
            continue;
          }
          let lx = dx * b.c - dz * b.s;
          let lz = dx * b.s + dz * b.c;
          const qx = clamp(lx, -b.hx, b.hx);
          const qz = clamp(lz, -b.hz, b.hz);
          const d = Math.hypot(lx - qx, lz - qz);
          if (d >= radius) continue;
          if (d > 1e-4) {
            lx = qx + ((lx - qx) / d) * radius;
            lz = qz + ((lz - qz) / d) * radius;
          } else if (b.hx - Math.abs(lx) < b.hz - Math.abs(lz)) lx = Math.sign(lx) * (b.hx + radius);
          else lz = Math.sign(lz) * (b.hz + radius);
          x = b.x + lx * b.c + lz * b.s;
          z = b.z - lx * b.s + lz * b.c;
        }
      }
      // nobody goes into the moat; on a bridge nobody falls off it
      const q = Math.max(Math.abs(x), Math.abs(z));
      if (q > 92 && q < 112.5 && y < 3) {
        if (gates.bridge.at > 0.95 && z > 0 && Math.abs(x) < 4.5) x = clamp(x, radius - BRIDGE.half, BRIDGE.half - radius);
        else if (x > 0 && Math.abs(z - 30) < 2) z = clamp(z, 29 + Math.min(0.9, radius), 31 - Math.min(0.9, radius));
        else if (floorAt(x, z, y) < -1) {
          const to = q < 102 ? 92 : 112.5;
          if (Math.abs(x) > Math.abs(z)) x = Math.sign(x) * to;
          else z = Math.sign(z) * to;
        }
      }
      p.x = x + ox;
      p.z = z + oz;
    },
    solid(from, to) {
      const n = Math.max(1, Math.ceil(from.distanceTo(to) / 0.25));
      for (let i = 1; i <= n; i++) {
        const x = from.x + ((to.x - from.x) * i) / n - ox;
        const y = from.y + ((to.y - from.y) * i) / n - oy;
        const z = from.z + ((to.z - from.z) * i) / n - oz;
        if (!inside(x, z)) continue;
        const b = at(x, y, z);
        if (b) return { point: new THREE.Vector3(x + ox, y + oy, z + oz), kind: b.kind };
        const f = floorAt(x, z, y);
        if (y < f && y > f - 0.5) return { point: new THREE.Vector3(x + ox, f + oy, z + oz), kind: f > 0.12 && f < 0.2 ? 'wood' : 'stone' };
      }
      return null;
    },
    /** Is there no wall between two points? */
    sees(from, to) {
      const n = Math.ceil(from.distanceTo(to) / 0.9);
      for (let i = 1; i < n; i++) {
        const x = from.x + ((to.x - from.x) * i) / n - ox;
        const z = from.z + ((to.z - from.z) * i) / n - oz;
        if (inside(x, z) && at(x, from.y + ((to.y - from.y) * i) / n - oy, z, true)) return false;
      }
      return true;
    },
    /** Is there a wall here, or within `clear` of here? */
    full(p, clear = 0) {
      const x = p.x - ox;
      const y = p.y - oy;
      const z = p.z - oz;
      if (!inside(x, z)) return false;
      return !!(at(x, y, z) || (clear && (at(x + clear, y, z) || at(x - clear, y, z) || at(x, y, z + clear) || at(x, y, z - clear) || at(x, y + clear, z))));
    },
  };
  return king;
}
