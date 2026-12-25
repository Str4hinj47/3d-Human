import * as THREE from 'three';
import { tile } from './look.js';

// A yew longbow, its arrows and the quiver, all made here. The bow stands along y, its back (the side towards the
// target) looks along z, and the middle of the grip is at 0.

const LIMB = 0.79; // metres from the grip to a tip, along the wood
export const DRAW = 0.7; // from the grip to the string at full draw
export const REST = new THREE.Vector3(0.017, 0.045, 0.012); // where the arrow lies: over the fist, on the bow's left
export const ARROW = 0.78;

/** A limb's curve for a tip turned by `angle`: a point at `k` from grip to tip, and which way the wood leans there. */
function curve(angle) {
  const N = 40;
  const list = [[0, 0, 0]];
  let y = 0;
  let z = 0;
  for (let i = 1; i <= N; i++) {
    const a = angle * ((i - 0.5) / N) ** 1.3;
    y += (Math.cos(a) * LIMB) / N;
    z -= (Math.sin(a) * LIMB) / N;
    list.push([y, z, angle * (i / N) ** 1.3]);
  }
  return (k) => list[Math.round(k * N)];
}
const strung = curve(0.44);
const half = Math.hypot(strung(1)[0], 0); // half the string
export const BRACE = -strung(1)[1];
/** The bend at which the string, unstretched, reaches back `d`. */
function bent(d) {
  let lo = 0.44;
  let hi = 1.8;
  for (let i = 0; i < 24; i++) {
    const mid = (lo + hi) / 2;
    const [y, z] = curve(mid)(1);
    if (Math.hypot(y, d + z) > half) lo = mid;
    else hi = mid;
  }
  return curve(lo);
}
const drawn = bent(DRAW);

const merge = (parts) => {
  const g = new THREE.BufferGeometry();
  const index = [];
  const data = { position: [], normal: [], uv: [] };
  let n = 0;
  for (const p of parts) {
    for (const name in data) data[name].push(...p.attributes[name].array);
    for (const i of p.index.array) index.push(i + n);
    n += p.attributes.position.count;
  }
  for (const name in data) g.setAttribute(name, new THREE.Float32BufferAttribute(data[name], name === 'uv' ? 2 : 3));
  g.setIndex(index);
  return g;
};

function stave(shape) {
  const RINGS = 48;
  const SIDES = 12;
  const position = [];
  const uv = [];
  const index = [];
  for (let i = 0; i <= RINGS; i++) {
    const s = (i / RINGS) * 2 - 1;
    const k = Math.abs(s);
    const [y, z, lean] = shape(k);
    const w = 0.0165 * (1 - 0.62 * k ** 1.4);
    const t = 0.0155 * (1 - 0.6 * k ** 1.2);
    const cos = Math.cos(lean);
    const sin = Math.sin(lean) * Math.sign(s);
    for (let j = 0; j <= SIDES; j++) {
      const a = (j / SIDES) * Math.PI * 2;
      const x = Math.cos(a) * w;
      const d = Math.sin(a) * t * (Math.sin(a) > 0 ? 0.62 : 1); // flat on the back, round on the belly
      position.push(x, y * Math.sign(s || 1) + d * sin, z + d * cos);
      uv.push(j / SIDES / 2, s * 1.5);
    }
  }
  for (let i = 0; i < RINGS; i++) {
    for (let j = 0; j < SIDES; j++) {
      const a = i * (SIDES + 1) + j;
      index.push(a, a + SIDES + 1, a + 1, a + 1, a + SIDES + 1, a + SIDES + 2);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(position, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(index);
  g.computeVertexNormals();
  return g;
}

const solid = (name, o) => new THREE.MeshStandardMaterial({ name, roughness: 0.7, ...o });
let made;
/** Materials that no coat of arms changes. */
function stuff() {
  made ??= {
    yew: solid('yew', { color: '#8a5a30', roughness: 0.55, map: tile('leather_d', 0.6), normalMap: tile('linen_n', 1.5), normalScale: new THREE.Vector2(0.25, 0.25) }),
    horn: solid('horn', { color: '#2a221b', roughness: 0.35 }),
    cord: solid('cord', { color: '#c9bb98', roughness: 0.9 }),
    grip: solid('grip', { color: '#4a2c18', map: tile('leather_d', 1), normalMap: tile('leather_n', 1), roughness: 0.9 }),
    ash: solid('ash', { color: '#b98f5c' }),
    feather: solid('feather', { color: '#ece7db', roughness: 0.95, side: THREE.DoubleSide }),
    point: solid('point', { color: '#8d9198', metalness: 1, roughness: 0.4 }),
  };
  return made;
}
export const materials = () => Object.values(stuff());

export class Bow {
  constructor() {
    const { yew, horn, cord, grip } = stuff();
    this.object = new THREE.Group();
    const g = stave(strung);
    const to = stave(drawn);
    g.morphAttributes.position = [to.attributes.position];
    g.morphAttributes.normal = [to.attributes.normal];
    this.stave = new THREE.Mesh(g, yew);
    this.stave.frustumCulled = false;
    const wrap = new THREE.Mesh(new THREE.CylinderGeometry(0.0185, 0.0185, 0.12, 14, 1).scale(1, 1, 0.92), grip);
    this.nocks = [1, -1].map((s) => new THREE.Mesh(new THREE.ConeGeometry(0.0085, 0.045, 8).rotateX(s > 0 ? 0 : Math.PI), horn));
    this.strings = [0, 1].map(() => new THREE.Mesh(new THREE.CylinderGeometry(0.0016, 0.0016, 1, 5, 1).translate(0, 0.5, 0), cord));
    this.object.add(this.stave, wrap, ...this.nocks, ...this.strings);
    this.object.traverse((o) => (o.castShadow = o.receiveShadow = true));
    this.pull(null);
  }

  /** The string at `hand` (a point in the bow's own space), or let go. */
  pull(hand, hum = 0) {
    const back = hand ? Math.max(BRACE, -hand.z) : BRACE + hum;
    const k = Math.min(1.05, (back - BRACE) / (DRAW - BRACE));
    this.stave.morphTargetInfluences[0] = k;
    const middle = hand && back > BRACE ? hand : _a.set(0, REST.y, -back);
    for (const [i, s] of [1, -1].entries()) {
      const [y0, z0] = strung(1);
      const [y1, z1] = drawn(1);
      _b.set(0, (y0 + (y1 - y0) * k) * s, z0 + (z1 - z0) * k);
      this.nocks[i].position.copy(_b);
      this.nocks[i].rotation.x = -(0.44 + k * 0.5) * s;
      const string = this.strings[i];
      string.position.copy(_b);
      _c.subVectors(middle, _b);
      string.scale.set(1, _c.length(), 1);
      string.quaternion.setFromUnitVectors(UP, _c.normalize());
    }
  }
}
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _c = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);

let shaft;
/** An arrow along z, the string's notch at 0 and the point at `ARROW`. */
export function arrow() {
  const { ash, feather, point, horn } = stuff();
  if (!shaft) {
    const along = (g) => g.rotateX(Math.PI / 2);
    const vanes = [0, 1, 2].map((i) => {
      const g = new THREE.BufferGeometry();
      // low at the front, high at the back, cut at a slant
      const line = [[0.03, 0.004], [0.035, 0.019], [0.06, 0.02], [0.12, 0.014], [0.17, 0.004]];
      const p = [];
      const index = [];
      line.forEach(([z, r], k) => {
        p.push(0, 0.003, z, 0, r, z);
        if (k) index.push(k * 2 - 2, k * 2 - 1, k * 2, k * 2, k * 2 - 1, k * 2 + 1);
      });
      g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
      g.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array((p.length / 3) * 2), 2));
      g.setIndex(index);
      g.computeVertexNormals();
      return g.rotateZ((i * Math.PI * 2) / 3 + Math.PI / 2);
    });
    shaft = [
      [along(new THREE.CylinderGeometry(0.0042, 0.0046, ARROW - 0.05, 7, 1)).translate(0, 0, (ARROW - 0.05) / 2), ash],
      [merge(vanes), feather],
      [along(new THREE.ConeGeometry(0.0075, 0.075, 4)).translate(0, 0, ARROW - 0.037), point],
      [along(new THREE.CylinderGeometry(0.0055, 0.0055, 0.02, 7, 1)).translate(0, 0, 0.005), horn],
    ];
  }
  const g = new THREE.Group();
  for (const [geometry, material] of shaft) {
    const m = new THREE.Mesh(geometry, material);
    m.castShadow = true;
    g.add(m);
  }
  return g;
}

/** A leather quiver along y, its mouth up, 0 at the mouth. `belt` and `brass` take the armour's materials. */
export function quiver() {
  const belt = new THREE.MeshStandardMaterial({ name: 'belt' });
  const g = new THREE.Group();
  const profile = [[0.001, -0.56], [0.034, -0.56], [0.04, -0.5], [0.05, -0.1], [0.055, 0], [0.05, 0.003], [0.045, -0.06], [0.001, -0.07]];
  g.add(new THREE.Mesh(new THREE.LatheGeometry(profile.map(([x, y]) => new THREE.Vector2(x, y)), 18), new THREE.MeshStandardMaterial({ name: 'leather' })));
  for (const y of [-0.035, -0.3]) g.add(new THREE.Mesh(new THREE.TorusGeometry(y < -0.1 ? 0.0465 : 0.054, 0.006, 6, 20).rotateX(Math.PI / 2).scale(1, 2.2, 1).translate(0, y, 0), belt));
  const arrows = [];
  for (let i = 0; i < 9; i++) {
    const a = arrow();
    const r = i ? 0.031 * Math.sqrt(i / 8) : 0;
    a.rotation.set(Math.PI / 2 + Math.sin(i * 7) * 0.05, Math.cos(i * 5) * 0.05, 0);
    a.position.set(Math.cos(i * 2.4) * r, 0.235 + Math.sin(i * 3.1) * 0.015, Math.sin(i * 2.4) * r); // points down
    g.add(a);
    arrows.push(a);
  }
  g.traverse((o) => (o.castShadow = o.receiveShadow = true));
  return { object: g, show: (n) => arrows.forEach((a, i) => (a.visible = i < n)) };
}

/** The sheath for a blade `length` long, `wide` and thick; along y with its mouth at 0, going down. */
export function scabbard(length, wide, thick) {
  const g = new THREE.Group();
  const body = new THREE.CylinderGeometry(1, 0.55, length, 12, 6).translate(0, -length / 2, 0).scale(wide / 2 + 0.006, 1, thick / 2 + 0.006);
  g.add(new THREE.Mesh(body, new THREE.MeshStandardMaterial({ name: 'belt' })));
  const brass = new THREE.MeshStandardMaterial({ name: 'brass' });
  const band = (y, h, k) => g.add(new THREE.Mesh(new THREE.CylinderGeometry(1, 0.98, h, 12).translate(0, y, 0).scale((wide / 2 + 0.006) * k + 0.003, 1, (thick / 2 + 0.006) * k + 0.003), brass));
  band(-0.02, 0.04, 1);
  band(-length + 0.05, 0.1, 0.6);
  g.traverse((o) => (o.castShadow = o.receiveShadow = true));
  return g;
}
