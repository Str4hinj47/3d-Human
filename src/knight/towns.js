import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { outdoor } from './land.js';
import { hang } from './yard.js';
import { CROWN } from './coats.js';
import { createTownGround } from './ground.js';
import { SHOP_TYPES, shopSignTexture } from './trades.js';

// The three towns of the valley and the capital's outer ward, built at run time from the king's own pictures.
// A town is what the charters say it is: a wall or a palisade with gates to count tolls at, a market square with a
// cross, a well and stalls, a church and a guildhall about it, narrow burgage plots fronting the streets with
// gardens behind, smiths and brewhouses by the gates, gallows and fields outside. The capital keeps its castle
// and its first city wall, and gains a second enceinte round the suburbs that grew up against it, as real capitals do.

const { clamp } = THREE.MathUtils;

function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const TOWNS = [
  { name: 'Aldmere', x: -185, z: -172, hw: 95, hd: 75, main: 'x', wall: 'palisade', seed: 11, church: 1 },
  { name: 'Stoneford', x: 185, z: 290, hw: 90, hd: 80, main: 'z', wall: 'stone', seed: 23, church: 2 },
  { name: 'Hightown', x: 285, z: -275, hw: 90, hd: 75, main: 'x', wall: 'stone', seed: 37, church: 1, keep: true },
];
const CAPITAL = { ox: 15, oz: -660 }; // the castle's middle, in the app's metres (see land.king.at)

// ground the trees must not grow on, for plants.js: the towns, the capital's new wards, and the new lanes (see roads.js)
export const CLEARINGS = [
  ...TOWNS.map((t) => ({ x: t.x, z: t.z, r: Math.max(t.hw, t.hd) + 45 })),
  { x: 15, z: -300, r: 165 },
  { x: 15, z: -460, r: 150 },
  { x: -100, z: -470, r: 110 },
  { x: 130, z: -470, r: 110 },
  { x: -20, z: -136, r: 12 }, { x: 0, z: -120, r: 12 },
  { x: -140, z: -258, r: 12 }, { x: -90, z: -275, r: 12 }, { x: -30, z: -290, r: 12 },
  { x: 60, z: 288, r: 12 }, { x: 25, z: 298, r: 11 },
  { x: 175, z: -263, r: 11 },
  { x: 188, z: -330, r: 11 }, { x: 190, z: -295, r: 11 },
  { x: -185, z: -340, r: 12 }, { x: -205, z: -312, r: 12 }, { x: -185, z: -282, r: 12 },
];

export function createTowns(scene, land, { environment, looks: L, time }) {
  const height = (x, z) => land.height(x, z);
  const group = new THREE.Group();
  group.name = 'towns';
  scene.add(group);
  const buckets = new Map();
  const colliders = [];
  const shops = []; // the enterable shops: where they are, who keeps them, and where to stand to trade (see main.js)
  const flameAnchors = []; // where flames burn: street lamps, shop lamps, hearths (lit and rendered by flames.js from main.js)
  const flame = (x, y, z, w, h, kind) => flameAnchors.push({ x, y, z, w, h, kind, seed: flameAnchors.length * 1.71 + x * 0.13 + z * 0.29 });
  const plain = (color, rough = 1) => {
    const m = new THREE.MeshStandardMaterial({ color, roughness: rough, envMap: environment });
    m.envMapIntensity = 0.3;
    return outdoor(m, { key: 'town' });
  };
  // the town floors: not one paving, but the surfaces a medieval town actually had, street by street (see ground.js)
  const ground = createTownGround(environment);
  const pave = ground.cobble; // fallback for any pad not yet given its own surface
  const MAT = {
    earth: plain('#4c3b28'),
    hedge: plain('#3e4c2b'),
    hay: plain('#8a7648'),
    crop: plain('#6d6b3a'),
    crop2: plain('#7a6238'),
    pasture: plain('#55663c'),
    rope: plain('#2e2620'),
    window: plain('#17140f'),
    glow: new THREE.MeshBasicMaterial({ color: '#ff9a3c' }),
    lamp: new THREE.MeshBasicMaterial({ color: '#ffb46b' }),
  };

  // ---- pieces, gathered into one mesh per picture
  const colored = (geo, tint = 1) => {
    const n = geo.attributes.position.count;
    const c = Array.isArray(tint) ? tint : [tint, tint, tint];
    const arr = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) arr.set(c, i * 3);
    geo.setAttribute('color', new THREE.BufferAttribute(arr, 3));
    return geo;
  };
  const scaleUV = (geo, k) => {
    const uv = geo.attributes.uv;
    if (uv) for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * k, uv.getY(i) * k);
    return geo;
  };
  const at = (x, y, z, yaw = 0, pitch = 0) =>
    new THREE.Matrix4().compose(
      new THREE.Vector3(x, y, z),
      new THREE.Quaternion().setFromEuler(new THREE.Euler(pitch, yaw, 0, 'YXZ')),
      new THREE.Vector3(1, 1, 1),
    );
  const push = (geo, mat, m) => {
    const g = geo.index ? geo.toNonIndexed() : geo;
    g.clearGroups();
    if (m) g.applyMatrix4(m);
    if (!buckets.has(mat)) buckets.set(mat, []);
    buckets.get(mat).push(g);
  };
  const box = (mat, sx, sy, sz, x, y, z, yaw = 0, tint = 1, pitch = 0) => {
    const g = colored(scaleUV(new THREE.BoxGeometry(sx, sy, sz), Math.max(sx, sy, sz) / 3), tint);
    push(g, mat, at(x, y, z, yaw, pitch));
  };
  const cyl = (mat, rt, rb, h, seg, x, y, z, tint = 1, yaw = 0) =>
    push(colored(scaleUV(new THREE.CylinderGeometry(rt, rb, h, seg), h / 3), tint), mat, at(x, y, z, yaw));
  const cone = (mat, r, h, seg, x, y, z, tint = 1, yaw = 0) =>
    push(colored(scaleUV(new THREE.ConeGeometry(r, h, seg), h / 3), tint), mat, at(x, y, z, yaw));
  const ball = (mat, rad, x, y, z, tint = 1, sx = 1, sy = 1, sz = 1, yaw = 0) => {
    const g = new THREE.SphereGeometry(rad, 10, 8);
    g.scale(sx, sy, sz);
    push(colored(scaleUV(g, 0.6), tint), mat, at(x, y, z, yaw));
  };
  // a roof: two slopes and gable ends, the ridge running along z in its own frame
  function prism(mat, w, d, h, x, y, z, yaw = 0, tint = 1) {
    const a = w / 2, b = d / 2;
    const A = [-a, 0, -b], B = [a, 0, -b], C = [a, 0, b], D = [-a, 0, b], E = [0, h, -b], F = [0, h, b];
    const tris = [A, D, F, A, F, E, B, F, C, B, E, F, A, E, B, D, C, F];
    const pos = [], uv = [];
    for (const p of tris) {
      pos.push(...p);
      uv.push((p[0] + p[2]) / 3, (p[1] + Math.abs(p[0])) / 3);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    g.computeVertexNormals();
    push(colored(g, tint), mat, at(x, y, z, yaw));
  }
  const decks = []; // streets carried over wet hollows: their ground is in `deck` below, for feet as well as eyes
  // a piece of ground that follows the land: streets, squares, fields (minY keeps a causeway deck above the water)
  function pad(mat, x0, x1, z0, z1, lift = 0.07, step = 4, minY = -Infinity, tint = 1) {
    const nx = Math.max(1, Math.ceil((x1 - x0) / step)), nz = Math.max(1, Math.ceil((z1 - z0) / step));
    const pos = [], uv = [], idx = [];
    for (let j = 0; j <= nz; j++)
      for (let i = 0; i <= nx; i++) {
        const x = x0 + ((x1 - x0) * i) / nx, z = z0 + ((z1 - z0) * j) / nz;
        pos.push(x, Math.max(height(x, z) + lift + 0.12, minY), z); // a hand's breadth over the surveyed points, so the land never pokes through between them
        uv.push(x / 3.6, z / 3.6);
      }
    for (let j = 0; j < nz; j++)
      for (let i = 0; i < nx; i++) {
        const a = j * (nx + 1) + i, b = a + 1, c = a + nx + 1, d = c + 1;
        idx.push(a, c, b, b, c, d);
      }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    g.setIndex(idx);
    g.computeVertexNormals();
    push(colored(g, tint), mat, null);
  }
  const solid = (x0, x1, z0, z1, y1, kind = 'stone', y0 = undefined) => colliders.push({ x0, x1, z0, z1, y1, kind, y0 }); // y0: a collider that only starts at this height (a lintel)
  const local = (cx, cz, yaw, lx, lz) => [cx + lx * Math.cos(yaw) + lz * Math.sin(yaw), cz - lx * Math.sin(yaw) + lz * Math.cos(yaw)];

  // ---- buildings
  function house(r, cx, cz, yaw, w, d, floors, o = {}) {
    const cs = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([sx, sz]) => {
      const [x, z] = local(cx, cz, yaw, (sx * w) / 2, (sz * d) / 2);
      return height(x, z);
    });
    const base = Math.min(...cs) - 1.1;
    const trade = o.trade ? SHOP_TYPES[o.trade] : null;
    const enterable = !!trade; // a real shop: hollow ground floor, door open, counter and keeper inside
    const groundH = trade?.ceiling ?? 2.65;
    // a shop's heights hang from the ground at its own door, not the buried base (lowest corner − 1.1):
    // from the base, a sloping plot leaves a metre-high doorway and a ceiling at head height inside
    const [doorGx, doorGz] = local(cx, cz, yaw, w * 0.27, d / 2);
    const doorGround = enterable ? height(doorGx, doorGz) : base;
    const ceilY0 = doorGround + groundH;
    const wallH = Math.max(2.5 + floors * 2.35 + r() * 0.4, enterable ? ceilY0 - base + 1.6 : 0);
    const top = base + wallH;
    const wallMat = o.wall || (enterable ? (trade.wall === 'stone' ? L.stone : trade.wall === 'timber' ? L.timber : L.plaster) : [L.plaster, L.plaster, L.timber, L.block][Math.floor(r() * 4)]);
    const roofMat = o.roof || (r() < 0.6 ? L.tile : L.slate);
    const tint = 0.78 + r() * 0.3;
    const face = (lx, y, lz) => local(cx, cz, yaw, lx, lz);
    const tm = [L.timber, L.timber, L.planks][Math.floor(r() * 3)];
    const roofH = 1.7 + r() * 1.5;
    prism(roofMat, w + 0.8, d + 0.8, roofH, cx, top - 0.15, cz, yaw, 0.85 + r() * 0.25);
    const [chx, chz] = local(cx, cz, yaw, -w / 4, 0);
    box(L.stone, 0.8, roofH + 1.2, 0.8, chx, top + roofH / 2 - 0.2, chz, yaw, 0.9);
    if (enterable) {
      // ---- an enterable shop-house: walls with a door gap and a shop window, a room behind the counter
      const ceilY = ceilY0;
      const solidSeg = (lx, lz, len, thick, axis, y1, y0col = undefined) => {
        const [x, z] = face(lx, 0, lz);
        const alongX = axis === 'x' ? Math.abs(Math.cos(yaw)) > 0.5 : Math.abs(Math.sin(yaw)) > 0.5;
        if (alongX) solid(x - len / 2, x + len / 2, z - thick / 2, z + thick / 2, y1, 'wood', y0col);
        else solid(x - thick / 2, x + thick / 2, z - len / 2, z + len / 2, y1, 'wood', y0col);
      };
      // colY0: leave undefined for a collider from the ground, 'none' for none at all (a doorway lintel), or a height to start at (a window lintel)
      const seg = (mat, lx, lz, len, thick, y0, y1, axis, tint2 = 0.92, colY0 = undefined) => {
        const [x, z] = face(lx, 0, lz);
        if (axis === 'x') box(mat, len, y1 - y0, thick, x, (y0 + y1) / 2, z, yaw, tint2);
        else box(mat, thick, y1 - y0, len, x, (y0 + y1) / 2, z, yaw, tint2);
        if (colY0 !== 'none') solidSeg(lx, lz, len, thick, axis, y1 + 0.12, colY0);
      };
      const gy = (lx, lz) => { const [x, z] = face(lx, 0, lz); return height(x, z); };
      const put = (lx, lz) => face(lx, 0, lz);
      // the floor: beaten earth, boards, flags or ash, by trade
      const corners = [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([lx, lz]) => face(lx, 0, lz));
      pad(ground[trade.floor] || ground.planks, Math.min(...corners.map((c) => c[0])) - 0.1, Math.max(...corners.map((c) => c[0])) + 0.1, Math.min(...corners.map((c) => c[1])) - 0.1, Math.max(...corners.map((c) => c[1])) + 0.1, 0.015, 2.5);
      // walls: front with a door (right) and a wide shop window (left); back and sides solid
      const doorX = w * 0.27, doorW = 1.35, doorTop = doorGround + 2.28;
      const winX = -w * 0.2, winW = Math.min(2.7, w * 0.44), winY0 = doorGround + 0.98, winY1 = doorGround + Math.min(2.18, groundH - 0.32);
      const fz = d / 2, th = 0.3;
      const run = (a, b, y0, y1, colY0 = undefined) => { if (b - a > 0.15) seg(wallMat, (a + b) / 2, fz, b - a, th, y0, y1, 'x', tint, colY0); };
      run(-w / 2, winX - winW / 2, base, ceilY);
      run(winX + winW / 2, doorX - doorW / 2, base, ceilY);
      run(doorX + doorW / 2, w / 2, base, ceilY);
      run(winX - winW / 2, winX + winW / 2, base, winY0); // sill under the window
      run(winX - winW / 2, winX + winW / 2, winY1, ceilY, winY0); // lintel over it: shut to a body, though the shutters stand open
      run(doorX - doorW / 2, doorX + doorW / 2, doorTop, ceilY, 'none'); // lintel over the door: no collider, or nobody could come in
      seg(wallMat, 0, -fz, w, th, base, ceilY, 'x', tint);
      seg(wallMat, -w / 2, 0, d, th, base, ceilY, 'z', tint);
      seg(wallMat, w / 2, 0, d, th, base, ceilY, 'z', tint);
      // the upper floor and the ceiling over the shop
      if (top > ceilY + 0.2) box(wallMat, w, top - ceilY, d, cx, (ceilY + top) / 2, cz, yaw, tint * 0.97);
      if (floors > 1) box(wallMat, w + 0.35, 2.3, d + 0.35, cx, top - 1.15, cz, yaw, tint * 0.96);
      box(L.planks, w, 0.12, d, cx, ceilY + 0.05, cz, yaw, 0.7);
      for (const jz of [-d / 3, 0, d / 3]) { const [x, z] = put(0, jz); box(L.timber, w, 0.18, 0.2, x, ceilY - 0.12, z, yaw, 0.8); }
      // timber framing and upper windows on the street front
      { const [x, z] = put(0, fz + 0.2); box(tm, w, 0.2, 0.09, x, ceilY + 0.02, z, yaw, 0.8); }
      for (const px of [-w / 2 + 0.14, winX - winW / 2 - 0.05, doorX + doorW / 2 + 0.05, w / 2 - 0.14]) {
        const [x, z] = put(px, fz + 0.19); box(tm, 0.2, groundH - 0.3, 0.08, x, doorGround + groundH / 2, z, yaw, 0.8);
      }
      const upY = Math.min(top - 1.0, ceilY + 1.25);
      if (upY > ceilY + 0.5) for (const wx of [-w / 4, w / 4]) { const [x, z] = put(wx, fz + 0.24); box(r() < 0.7 ? MAT.window : L.glass, 0.85, 1.1, 0.08, x, upY, z, yaw, 0.9); }
      for (const s of [-1, 1]) for (const lz of [-d / 5, d / 5]) { const [x, z] = put(s * (w / 2 + 0.19), lz); box(MAT.window, 0.08, 1.0, 0.85, x, Math.min(top - 1.0, ceilY + 1.2), z, yaw, 0.9); }
      // threshold, the folding shutters (down for a counter, up for shelter), and the door standing open
      { const [x, z] = put(doorX, fz + 0.45); box(ground.flags, doorW + 0.8, 0.14, 1.1, x, height(x, z) + 0.04, z, yaw, 0.95); }
      { const [x, z] = put(winX, fz + 0.62); box(L.planks, winW, 0.08, 0.95, x, winY0 + 0.1, z, yaw, 0.85, 0.42); }
      { const [x, z] = put(winX, fz + 0.5); box(L.planks, winW, 0.08, 0.95, x, winY1 + 0.3, z, yaw, 0.85, -0.55); }
      { const [x, z] = put(doorX + 0.5, fz - 0.62); box(L.planks, 1.15, 2.1, 0.08, x, gy(doorX, fz) + 1.05, z, yaw + 0.85, 0.78); }
      // the counter, between the window and the room; the keeper stands behind it, customers before it
      const counterX = winX + 0.1, counterZ = fz - 1.15, counterLen = winW + 0.8, cg = gy(counterX, counterZ);
      { const [x, z] = put(counterX, counterZ); box(L.planks, counterLen, 1.0, 0.72, x, cg + 0.5, z, yaw, 0.88); box(L.timber, counterLen + 0.2, 0.09, 0.92, x, cg + 1.04, z, yaw, 0.85); }
      solidSeg(counterX, counterZ, counterLen, 0.85, 'x', cg + 1.12);
      // shelves at the back and along one side, a work table in the middle
      const shelfZ = -fz + 0.62, sg = gy(0, shelfZ);
      for (const sy of [0.8, 1.35, 1.9]) { const [x, z] = put(0, shelfZ); box(L.planks, w * 0.66, 0.08, 0.55, x, sg + sy, z, yaw, 0.82); }
      for (const ux of [-w * 0.32, w * 0.32]) { const [x, z] = put(ux, shelfZ); box(L.timber, 0.14, 2.0, 0.5, x, sg + 1.0, z, yaw, 0.8); }
      solidSeg(0, shelfZ, w * 0.66, 0.62, 'x', sg + 2.0);
      const sideX = -w / 2 + 0.58; { const [x, z] = put(sideX, -0.4); box(L.planks, 0.55, 0.08, d * 0.55, x, gy(sideX, -0.4) + 1.25, z, yaw, 0.82); }
      solidSeg(sideX, -0.4, d * 0.55, 0.62, 'z', gy(sideX, -0.4) + 1.9);
      const tg = gy(0.3, -0.4);
      { const [x, z] = put(0.3, -0.4); box(L.planks, 2.5, 0.12, 1.15, x, tg + 0.84, z, yaw, 0.88); for (const [lx, lz] of [[-1.05, -0.42], [1.05, -0.42], [-1.05, 0.42], [1.05, 0.42]]) { const [xx, zz] = put(0.3 + lx, -0.4 + lz); box(L.timber, 0.13, 0.84, 0.13, xx, height(xx, zz) + 0.42, zz, yaw, 0.8); } }
      solidSeg(0.3, -0.4, 2.5, 1.2, 'x', tg + 0.95);
      // a lamp over the counter (main.js lights the nearest shop like this one)
      const lampPos = put(counterX - counterLen / 2 + 0.3, counterZ + 0.4);
      { const [x, z] = lampPos; cyl(L.iron, 0.03, 0.03, 0.55, 5, x, ceilY - 0.38, z, 1); cyl(L.iron, 0.05, 0.27, 0.22, 8, x, ceilY - 0.78, z, 1); flame(x, ceilY - 1.16, z, 0.17, 0.22, 'shop'); }
      // the goods, by trade
      const goods = (lx, lz, y, make) => { const [x, z] = put(lx, lz); make(x, z, y); };
      const onCounter = (slot, make) => goods(counterX - counterLen / 2 + 0.5 + slot * ((counterLen - 1) / 3), counterZ, cg + 1.09, make);
      const onShelf = (row, slot, make) => goods(-w * 0.28 + slot * (w * 0.18), shelfZ, sg + [0.8, 1.35, 1.9][row] + 0.04, make);
      const barrel = (lx, lz, tint2 = 0.85) => goods(lx, lz, gy(lx, lz), (x, z, y) => cyl(L.timber, 0.3, 0.36, 0.82, 9, x, y + 0.41, z, tint2));
      const crate = (lx, lz) => goods(lx, lz, gy(lx, lz), (x, z, y) => box(L.planks, 0.8, 0.72, 0.8, x, y + 0.36, z, yaw + 0.3, 0.85));
      const clothBolt = (cols) => (x, z, y) => box(L.cloth, 1.15, 0.16, 0.34, x, y + 0.08, z, yaw, cols);
      switch (o.trade) {
        case 'smithy': {
          goods(-w / 4, shelfZ + 0.4, gy(-w / 4, shelfZ + 0.4), (x, z, y) => { box(L.stone, 2.3, 1.45, 1.0, x, y + 0.72, z, yaw, 0.9); const [fx, fz2] = put(-w / 4, shelfZ + 0.95); box(MAT.glow, 1.35, 0.75, 0.18, fx, y + 0.72, fz2, yaw, 1); const [gx2, gz2] = put(-w / 4, shelfZ + 1.06); flame(gx2, y + 0.36, gz2, 1.2, 0.95, 'forge'); });
          goods(0.3, -0.4, tg + 0.9, (x, z, y) => { box(L.iron, 0.55, 0.42, 0.9, x, y + 0.3, z, yaw, 1); box(L.iron, 1.25, 0.14, 0.3, x, y + 0.55, z, yaw, 1); });
          for (let i = 0; i < 4; i++) onShelf(1, i, (x, z, y) => box(L.steel, 0.09, 1.15, 0.035, x, y + 0.58, z, yaw + 0.1, 1));
          barrel(counterX + counterLen / 2 - 0.2, counterZ - 0.9);
          break;
        }
        case 'armourer':
          for (let i = 0; i < 3; i++) onShelf(1, i, (x, z, y) => { ball(L.steel, 0.3, x, y + 0.22, z, 1, 1, 0.82, 1, yaw); cone(L.steel, 0.2, 0.34, 9, x, y + 0.52, z, 1, yaw); });
          for (let i = 0; i < 3; i++) onCounter(i, (x, z, y) => box(L.timber, 0.72, 1.0, 0.07, x, y + 0.5, z, yaw + 0.12, 0.85));
          goods(0.3, -0.4, tg + 0.9, (x, z, y) => box(L.steel, 0.85, 0.62, 0.5, x, y + 0.31, z, yaw, 1));
          break;
        case 'cutler':
          for (let i = 0; i < 4; i++) onCounter(i % 3, (x, z, y) => box(L.steel, 0.75, 0.035, 0.09, x, y + 0.06 + ((i / 3) | 0) * 0.07, z, yaw + 0.15 * i, 1));
          for (let i = 0; i < 4; i++) onShelf(1, i, (x, z, y) => box(L.steel, 0.07, 1.05, 0.03, x, y + 0.53, z, yaw, 1));
          goods(sideX, -1.6, gy(sideX, -1.6), (x, z, y) => cyl(L.stone, 0.55, 0.55, 0.22, 12, x, y + 0.45, z, 0.9));
          break;
        case 'bowyer':
          for (let i = 0; i < 4; i++) onShelf(1, i, (x, z, y) => box(L.timber, 0.07, 1.75, 0.07, x, y + 0.88, z, yaw + (i - 1.5) * 0.09, 0.9));
          for (let i = 0; i < 3; i++) goods(0.3, -0.4, tg + 0.9 + i * 0.09, (x, z, y) => box(L.timber, 1.9, 0.07, 0.09, x, y, z, yaw + 0.06 * i, 0.9));
          break;
        case 'fletcher':
          barrel(counterX - counterLen / 2 + 0.4, counterZ - 1.0);
          for (let i = 0; i < 6; i++) goods(counterX - counterLen / 2 + 0.4 + (r() - 0.5) * 0.3, counterZ - 1.0 + (r() - 0.5) * 0.3, gy(counterX, counterZ - 1.0) + 0.8, (x, z, y) => cyl(L.timber, 0.02, 0.02, 1.25, 5, x, y + 0.3, z, 0.9));
          for (let i = 0; i < 3; i++) onShelf(1, i, (x, z, y) => cone(L.cloth, 0.16, 0.5, 8, x, y + 0.25, z, [0.8, 0.75, 0.7], yaw));
          break;
        case 'baker': {
          const loaf = (x, z, y) => ball(MAT.hay, 0.16, x, y + 0.08, z, [1.0, 0.78, 0.52], 1.3, 0.6, 0.85, yaw + r() * 0.6);
          for (let i = 0; i < 4; i++) onCounter(i % 3, loaf);
          for (let i = 0; i < 5; i++) onShelf(0, i % 4, loaf);
          goods(w / 4, shelfZ + 0.4, gy(w / 4, shelfZ + 0.4), (x, z, y) => { box(L.stone, 2.2, 1.7, 1.0, x, y + 0.85, z, yaw, 0.9); const [fx, fz2] = put(w / 4, shelfZ + 0.95); box(MAT.glow, 1.2, 0.6, 0.15, fx, y + 0.8, fz2, yaw, 1); const [gx2, gz2] = put(w / 4, shelfZ + 1.08); flame(gx2, y + 0.52, gz2, 1.0, 0.7, 'forge'); });
          barrel(-w * 0.3, counterZ - 0.9, 0.95);
          break;
        }
        case 'inn': {
          for (const [lx, lz] of [[-1.7, -1.6], [2.0, -1.9]]) {
            goods(lx, lz, gy(lx, lz), (x, z, y) => { box(L.planks, 1.9, 0.1, 1.0, x, y + 0.78, z, yaw, 0.9); for (const s of [-1, 1]) { const [bx2, bz2] = put(lx + s * 0.7, lz); box(L.timber, 0.12, 0.78, 0.8, bx2, y + 0.39, bz2, yaw, 0.8); } });
            goods(lx - 0.4, lz + 1.1, gy(lx, lz + 1.1), (x, z, y) => box(L.planks, 1.7, 0.08, 0.32, x, y + 0.46, z, yaw, 0.85));
            goods(lx + 0.4, lz - 0.2, gy(lx, lz) + 0.83, (x, z, y) => cyl(L.timber, 0.07, 0.06, 0.16, 7, x, y + 0.08, z, 0.9));
          }
          barrel(w / 3, shelfZ + 1.0); barrel(w / 3 - 0.85, shelfZ + 1.0, 0.9);
          break;
        }
        case 'butcher': {
          const meat = (x, z, y) => ball(L.cloth, 0.2, x, y + 0.1, z, [0.72, 0.3, 0.24], 1.2, 0.55, 0.85, yaw);
          for (let i = 0; i < 3; i++) onCounter(i, meat);
          for (let i = 0; i < 4; i++) goods(-w * 0.25 + i * (w * 0.17), shelfZ + 0.55, sg + 2.05, (x, z, y) => ball(L.cloth, 0.21, x, y - 0.4, z, [0.68, 0.28, 0.22], 0.75, 1.25, 0.75, yaw));
          { const [x, z] = put(0, shelfZ + 0.55); box(L.timber, w * 0.66, 0.09, 0.09, x, sg + 2.08, z, yaw, 0.8); }
          break;
        }
        case 'surgeon':
          for (let i = 0; i < 4; i++) onShelf(1, i, (x, z, y) => cyl(L.glass, 0.09, 0.11, 0.34, 7, x, y + 0.17, z, 0.9));
          for (let i = 0; i < 3; i++) onCounter(i, (x, z, y) => cyl(L.plaster, 0.13, 0.13, 0.16, 9, x, y + 0.08, z, 0.95));
          goods(counterX - 0.6, counterZ, cg + 1.09, (x, z, y) => { cyl(L.stone, 0.2, 0.13, 0.18, 9, x, y + 0.09, z, 0.9); box(L.timber, 0.07, 0.34, 0.07, x + 0.12, y + 0.3, z, yaw + 0.5, 0.85); });
          break;
        case 'draper': {
          const cols = [[0.75, 0.3, 0.3], [0.3, 0.42, 0.7], [0.55, 0.62, 0.32], [0.72, 0.58, 0.3], [0.45, 0.3, 0.55]];
          for (let i = 0; i < 5; i++) onShelf(0, i % 4, clothBolt(cols[i % 5]));
          for (let i = 0; i < 4; i++) onCounter(i % 3, clothBolt(cols[(i + 2) % 5]));
          for (let i = 0; i < 3; i++) goods(-w * 0.2 + i * 0.9, -fz + 0.35, sg + 1.15, (x, z, y) => box(L.cloth, 0.75, 1.5, 0.05, x, y, z, yaw, cols[i]));
          break;
        }
        case 'mercer': {
          const cols = [[0.85, 0.55, 0.2], [0.7, 0.25, 0.2], [0.4, 0.55, 0.25]];
          for (let i = 0; i < 3; i++) onCounter(i, (x, z, y) => cone(L.cloth, 0.24, 0.42, 9, x, y + 0.21, z, cols[i], yaw));
          for (let i = 0; i < 4; i++) onShelf(1, i, (x, z, y) => cyl(L.timber, 0.11, 0.13, 0.36, 8, x, y + 0.18, z, 0.9));
          goods(counterX + 0.7, counterZ, cg + 1.09, (x, z, y) => { box(L.timber, 0.07, 0.5, 0.07, x, y + 0.25, z, yaw, 0.85); box(L.timber, 0.85, 0.06, 0.06, x, y + 0.48, z, yaw, 0.85); });
          break;
        }
        case 'cordwainer':
          for (let i = 0; i < 4; i++) onShelf(1, i, (x, z, y) => { box(L.leather, 0.36, 0.13, 0.14, x, y + 0.07, z, yaw, 0.9); ball(L.leather, 0.09, x - 0.22, y + 0.06, z, 0.9, 1, 0.6, 0.8, yaw); });
          for (let i = 0; i < 3; i++) onCounter(i, (x, z, y) => cyl(L.leather, 0.13, 0.13, 0.5, 8, x, y + 0.25, z, 0.85));
          barrel(w * 0.3, counterZ - 0.9, 0.8);
          break;
        case 'tanner': {
          for (let i = 0; i < 4; i++) goods(-w * 0.27 + i * (w * 0.18), shelfZ + 0.3, sg + 1.25, (x, z, y) => box(L.plaster, 0.85, 1.35, 0.05, x, y, z, yaw, [0.92, 0.78, 0.56]));
          barrel(-w * 0.2, counterZ - 0.9, 0.75); barrel(w * 0.05, counterZ - 0.9, 0.7); crate(w * 0.32, shelfZ + 1.1);
          break;
        }
        case 'potter':
          for (let i = 0; i < 4; i++) onShelf(1, i, (x, z, y) => { ball(L.cloth, 0.2, x, y + 0.18, z, [0.78, 0.52, 0.36], 1, 0.9, 1, yaw); cyl(L.cloth, 0.09, 0.12, 0.18, 8, x, y + 0.42, z, [0.72, 0.47, 0.32]); });
          for (let i = 0; i < 3; i++) onCounter(i, (x, z, y) => ball(L.plaster, 0.17, x, y + 0.15, z, [0.8, 0.66, 0.5], 1, 0.9, 1, yaw));
          break;
        case 'cooper':
          barrel(-w * 0.25, counterZ - 0.95, 0.9); barrel(w * 0.02, counterZ - 0.95, 0.85); barrel(w * 0.29, counterZ - 0.95, 0.95);
          for (let i = 0; i < 3; i++) onShelf(0, i, (x, z, y) => cyl(L.planks, 0.16, 0.19, 0.42, 9, x, y + 0.21, z, 0.85));
          break;
        case 'chandler': {
          for (let i = 0; i < 5; i++) onShelf(1, i % 4, (x, z, y) => { cyl(L.plaster, 0.045, 0.055, 0.3, 7, x, y + 0.15, z, 0.95); ball(MAT.lamp, 0.035, x, y + 0.36, z, 1, 0.7, 1.4, 0.7, yaw); });
          for (let i = 0; i < 2; i++) onCounter(i, (x, z, y) => { box(L.iron, 0.24, 0.34, 0.24, x, y + 0.17, z, yaw, 1); box(MAT.lamp, 0.15, 0.2, 0.15, x, y + 0.16, z, yaw + 0.4, 1); });
          break;
        }
        case 'goldsmith':
          for (let i = 0; i < 3; i++) onCounter(i, (x, z, y) => { box(L.gold, 0.42, 0.09, 0.3, x, y + 0.05, z, yaw, 1); ball(L.gold, 0.09, x, y + 0.16, z, 1, 1, 0.7, 1, yaw); });
          for (let i = 0; i < 4; i++) onShelf(1, i, (x, z, y) => cyl(L.gold, 0.07, 0.09, 0.3, 8, x, y + 0.15, z, 1));
          goods(0.3, -0.4, tg + 0.9, (x, z, y) => box(L.gold, 1.15, 0.07, 0.12, x, y + 0.05, z, yaw, 1));
          break;
        default:
          crate(-w * 0.3, counterZ - 0.9);
      }
      // the hanging sign, painted with the trade's picture
      const signMat = new THREE.MeshStandardMaterial({ map: shopSignTexture(trade.icon), roughness: 0.85, metalness: 0, side: THREE.DoubleSide, envMap: environment });
      signMat.envMapIntensity = 0.25;
      outdoor(signMat, { key: 'town' });
      {
        const sx0 = w / 2 - 0.75, sz0 = fz + 1.08, signY = ceilY - 0.5;
        const [bx2, bz2] = put(sx0, fz + 0.55);
        box(L.timber, 0.09, 0.09, 1.2, bx2, ceilY + 0.04, bz2, yaw, 0.8);
        const [px2, pz2] = put(sx0, sz0);
        box(L.planks, 0.08, 1.02, 1.32, px2, signY, pz2, yaw, 0.82);
        box(L.iron, 0.05, 0.42, 0.05, px2, ceilY - 0.18, pz2, yaw, 1);
        for (const s of [-1, 1]) {
          const [x, z] = put(sx0 + s * 0.055, sz0);
          const m = new THREE.Mesh(new THREE.PlaneGeometry(1.18, 0.88), signMat);
          m.position.set(x, signY, z);
          m.rotation.y = yaw + s * Math.PI / 2;
          m.castShadow = false;
          m.receiveShadow = true;
          group.add(m);
        }
      }
      const keeper = o.keeper || trade.keepers[shops.length % trade.keepers.length];
      const kPos = put(counterX, counterZ - 1.05);
      const cPos = put(counterX + counterLen / 2 - 0.55, counterZ + 0.62);
      const dPos = put(doorX, fz + 0.3);
      shops.push({
        id: `${o.townName || 'town'}-${o.trade}-${shops.length}`,
        trade: o.trade, title: trade.title, keeper, town: o.townName || '',
        door: new THREE.Vector3(dPos[0], height(dPos[0], dPos[1]), dPos[1]),
        counter: new THREE.Vector3(cPos[0], height(cPos[0], cPos[1]), cPos[1]),
        keeperPos: new THREE.Vector3(kPos[0], height(kPos[0], kPos[1]), kPos[1]),
        lamp: new THREE.Vector3(lampPos[0], ceilY - 0.95, lampPos[1]),
        face: yaw,
      });
    } else {
      box(wallMat, w, wallH, d, cx, base + wallH / 2, cz, yaw, tint);
      if (floors > 1) box(wallMat, w + 0.35, 2.3, d + 0.35, cx, top - 1.15, cz, yaw, tint * 0.97); // the jettied upper floor
      // the street front: door, windows, timbers; a shop gets a canopy, a counter and a wide dark mouth
      const shop = o.shop && r() < 0.55;
      for (let f = 0; f < floors; f++) {
        const y = base + 1.25 + f * 2.35;
        const jz = f === floors - 1 && floors > 1 ? d / 2 + 0.18 : d / 2;
        const [bx, bz] = face(0, y, jz + 0.05);
        box(tm, w, 0.18, 0.07, bx, y - 1.05, bz, yaw, 0.8);
        for (const wx of [-w / 4, w / 4]) {
          if (shop && f === 0 && wx < 0) continue;
          const [x, z] = face(wx, y, jz + 0.04);
          box(r() < 0.75 ? MAT.window : L.glass, 0.85, 1.15, 0.08, x, y, z, yaw, 0.9);
        }
      }
      for (const vx of [-w / 2 + 0.12, w / 2 - 0.12]) {
        const [x, z] = face(vx, 0, d / 2 + 0.04);
        box(tm, 0.2, wallH - 0.4, 0.07, x, base + wallH / 2, z, yaw, 0.8);
      }
      const doorX = shop ? w / 4 : (r() - 0.5) * w * 0.4;
      const [dx, dz] = face(doorX, 0, (shop ? d / 2 + 0.18 : d / 2) + 0.04);
      box(L.planks, shop ? 1.9 : 1.1, shop ? 2.3 : 2.1, 0.09, dx, base + (shop ? 1.5 : 1.3), dz, yaw, 0.75);
      if (shop) {
        const [ax, az] = face(0, 0, d / 2 + 0.95);
        box(r() < 0.5 ? L.cloth : L.planks, w * 0.85, 0.07, 1.9, ax, base + 2.75, az, yaw, 0.9, 0.35);
        const [px, pz] = face(-w * 0.35, 0, d / 2 + 1.7);
        box(tm, 0.12, 2.4, 0.12, px, base + 1.2, pz, yaw, 0.8);
        const [qx, qz] = face(w * 0.35, 0, d / 2 + 1.7);
        box(tm, 0.12, 2.4, 0.12, qx, base + 1.2, qz, yaw, 0.8);
        const [cx2, cz2] = face(-w / 8, 0, d / 2 + 1.15);
        box(L.planks, 2.2, 0.75, 0.8, cx2, base + 0.55, cz2, yaw, 0.85);
        const [bx2, bz2] = face(w / 4, 0, d / 2 + 1.2);
        cyl(L.timber, 0.32, 0.36, 0.8, 9, bx2, base + 0.4, bz2, 0.85);
      }
      if (r() < 0.38) { // a barrel and a crate by the door, where the street allows
        const [sx, sz] = face(w / 2 - 0.7, 0, d / 2 + 0.8);
        cyl(L.timber, 0.3, 0.35, 0.8, 8, sx, height(sx, sz) + 0.4, sz, 0.85);
        const [kx, kz] = face(w / 2 - 1.5, 0, d / 2 + 0.75);
        box(L.planks, 0.8, 0.75, 0.8, kx, height(kx, kz) + 0.38, kz, yaw + 0.3, 0.85);
      }
    }
    if (!enterable && r() < 0.16) { // a fruit tree in the garden behind
      const [tx, tz] = face((r() - 0.5) * w * 0.6, 0, -d / 2 - 2.6);
      orchardTree(r, tx, tz);
    }
    const straight = Math.abs(Math.sin(yaw)) < 0.1 || Math.abs(Math.cos(yaw)) < 0.1;
    const along = Math.abs(Math.cos(yaw)) > 0.5;
    if (!enterable) solid(cx - (along ? w : d) / 2, cx + (along ? w : d) / 2, cz - (along ? d : w) / 2, cz + (along ? d : w) / 2, top + roofH, 'wood');
    return straight;
  }
  function hall(r, cx, cz, yaw, w, d, h, o = {}) {
    const base = Math.min(height(cx - w / 2, cz - d / 2), height(cx + w / 2, cz + d / 2), height(cx, cz)) - 1.1;
    const top = base + h;
    box(o.wall || L.plaster, w, h, d, cx, base + h / 2, cz, yaw, o.tint || 0.95);
    if (o.jetty) box(o.wall || L.plaster, w + 0.4, 2.4, d + 0.4, cx, top - 1.2, cz, yaw, 0.92);
    prism(o.roof || L.tile, w + 0.9, d + 0.9, h * 0.55, cx, top - 0.1, cz, yaw, 0.9);
    const straight = Math.abs(Math.cos(yaw)) > 0.5;
    solid(cx - (straight ? w : d) / 2 - 0.2, cx + (straight ? w : d) / 2 + 0.2, cz - (straight ? d : w) / 2 - 0.2, cz + (straight ? d : w) / 2 + 0.2, top + h * 0.55, 'stone');
    return base;
  }
  function church(r, cx, cz, yaw, big = 1) {
    const w = 10 * big, d = 21 * big, h = 8.5 * big;
    const base = hall(r, cx, cz, yaw, w, d, h, { wall: L.block, roof: L.slate, tint: 1 });
    // tall windows down both sides, buttresses, a porch to the square
    for (const s of [-1, 1]) {
      for (let i = -1; i <= 1; i++) {
        const [x, z] = local(cx, cz, yaw, s * (w / 2 + 0.05), i * d * 0.28);
        box(L.glass, 0.1, 3.4 * big, 1.3 * big, x, base + h * 0.55, z, yaw + (s > 0 ? 0 : Math.PI), 0.8);
        const [bx, bz] = local(cx, cz, yaw, s * (w / 2 + 0.35), i * d * 0.28 + d * 0.14);
        box(L.stone, 0.8, h * 0.8, 0.8, bx, base + h * 0.4, bz, yaw, 0.9);
      }
    }
    const [tx, tz] = local(cx, cz, yaw, 0, d / 2 + 2.6 * big);
    const th = 15 * big;
    box(L.block, 5.4 * big, th, 5.4 * big, tx, base + th / 2 - 1, tz, yaw, 1);
    cone(L.slate, 4.4 * big, 9 * big, 4, tx, base + th + 4.5 * big - 1, tz, 0.9, Math.PI / 4 + yaw);
    box(L.iron, 0.16, 2.2 * big, 0.16, tx, base + th + 9.4 * big, tz, yaw, 1);
    box(L.iron, 1.3 * big, 0.16, 0.16, tx, base + th + 9.8 * big, tz, yaw, 1);
    const [px, pz] = local(cx, cz, yaw, 0, d / 2 - 0.4);
    box(L.stone, 3.4 * big, 3.6 * big, 2.2 * big, px, base + 1.8 * big, pz, yaw, 0.95);
    solid(tx - 2.8 * big, tx + 2.8 * big, tz - 2.8 * big, tz + 2.8 * big, base + th + 9 * big, 'stone');
    return base;
  }
  function tower(cx, cz, rad, h, o = {}) {
    const base = height(cx, cz) - 1.6;
    cyl(o.mat || L.stone, rad * 0.88, rad, h, o.seg || 14, cx, base + h / 2, cz, o.tint || 0.95);
    cyl(o.mat || L.stone, rad * 1.12, rad * 1.05, 1.1, o.seg || 14, cx, base + h + 0.4, cz, 0.95);
    if (o.roof !== false) cone(o.roofMat || L.slate, rad * 1.35, rad * 1.5, o.seg || 14, cx, base + h + 1 + rad * 0.75, cz, 0.9);
    solid(cx - rad, cx + rad, cz - rad, cz + rad, base + h + (o.roof === false ? 1 : rad * 1.5), 'stone');
    return base;
  }
  function gate(cx, cz, yaw, wide = 7, tall = 6.5, high = 11, towerR = 3.4, o = {}) {
    const base = Math.min(height(cx - 6, cz - 6), height(cx + 6, cz + 6)) - 1.4;
    for (const s of [-1, 1]) {
      const [x, z] = local(cx, cz, yaw, s * (wide / 2 + towerR - 0.4), 0);
      tower(x, z, towerR, high, { seg: 12 });
    }
    // short stubs of curtain wall out of each tower, so no break can open between tower and wall however the
    // wall's six-metre lengths happen to fall against the gate opening
    const stubTh = o.thick ?? 2.4, stubH = o.h ?? high - 3, stubMat = o.mat || L.stone;
    for (const s of [-1, 1]) {
      const [x, z] = local(cx, cz, yaw, s * (wide / 2 + towerR + 1.9), 0);
      box(stubMat, 7, stubH + 1.2, stubTh, x, base + stubH / 2 + 0.2, z, yaw, 0.95);
      if (Math.abs(Math.cos(yaw)) > 0.5) solid(x - 3.5, x + 3.5, z - stubTh / 2, z + stubTh / 2, base + stubH + 0.4, 'stone');
      else solid(x - stubTh / 2, x + stubTh / 2, z - 3.5, z + 3.5, base + stubH + 0.4, 'stone');
    }
    const [lx, lz] = [cx, cz];
    box(L.stone, wide + towerR * 2 + 1.5, high - tall + 1.5, 4.6, lx, base + (high + tall) / 2 + 0.4, lz, yaw, 0.97);
    prism(L.slate, 4.6, wide + towerR * 2 + 2.2, 3.2, lx, base + high + 1.1, lz, yaw + Math.PI / 2, 0.9);
    for (let i = -2; i <= 2; i++) {
      const [x, z] = local(cx, cz, yaw, i * wide * 0.18, 0);
      box(L.iron, 0.16, tall - 1.6, 0.16, x, base + tall - 1.4, z, yaw, 1);
    }
    box(L.planks, wide + 0.6, 0.22, 0.22, lx, base + tall - 0.9, lz, yaw + Math.PI / 2, 0.8);
    return base;
  }
  // a straight wall along x (at z=fixed) or along z (at x=fixed); gaps are [a,b] along its length
  function wallRun(axis, fixed, from, to, o = {}) {
    const h = o.h || 8, th = o.thick || 2.4, mat = o.mat || L.stone;
    const gaps = o.gaps || [];
    const outward = o.outward || 1;
    const inGap = (c) => gaps.some(([a, b]) => c > a && c < b);
    for (let q = from; q < to; q += 6) {
      const e = Math.min(to, q + 6), c = (q + e) / 2;
      if (inGap(c)) continue;
      const [x0, z0] = axis === 'x' ? [q, fixed] : [fixed, q];
      const [x1, z1] = axis === 'x' ? [e, fixed] : [fixed, e];
      const hm = (height(x0, z0) + height(x1, z1)) / 2;
      const len = e - q + 0.5;
      if (axis === 'x') {
        box(mat, len, h, th, c, hm + h / 2 - 1.2, fixed, 0, 0.92 + ((Math.abs(c) * 7) % 10) * 0.012);
        if (o.stakes) for (let s = q + 0.5; s < e; s += 1.15) cone(L.timber, 0.17, 0.85, 5, s, height(s, fixed) + h - 0.6, fixed, 0.85);
        else {
          box(mat, len, 0.95, th * 0.55, c, hm + h + 0.15, fixed + outward * (th / 2 - 0.12), 0, 0.95);
          for (let s = q + 0.7; s < e; s += 2.3) box(mat, 1.15, 0.75, 0.4, s, hm + h + 0.9, fixed + outward * (th / 2 - 0.12), 0, 0.95);
        }
        solid(q, e, fixed - th / 2, fixed + th / 2, hm + h + 0.6, 'stone');
      } else {
        box(mat, th, h, len, fixed, hm + h / 2 - 1.2, c, 0, 0.92 + ((Math.abs(c) * 7) % 10) * 0.012);
        if (o.stakes) for (let s = q + 0.5; s < e; s += 1.15) cone(L.timber, 0.17, 0.85, 5, fixed, height(fixed, s) + h - 0.6, s, 0.85);
        else {
          box(mat, th * 0.55, 0.95, len, fixed + outward * (th / 2 - 0.12), hm + h + 0.15, c, 0, 0.95);
          for (let s = q + 0.7; s < e; s += 2.3) box(mat, 0.4, 0.75, 1.15, fixed + outward * (th / 2 - 0.12), hm + h + 0.9, s, 0, 0.95);
        }
        solid(fixed - th / 2, fixed + th / 2, q, e, hm + h + 0.6, 'stone');
      }
    }
  }
  function ditchRun(axis, fixed, from, to, outward = 1, dist = 6.5) {
    for (let q = from; q < to; q += 6) {
      const e = Math.min(to, q + 6), c = (q + e) / 2;
      const off = fixed + outward * dist;
      const [x, z] = axis === 'x' ? [c, off] : [off, c];
      const hm = height(x, z);
      if (axis === 'x') box(MAT.earth, e - q + 0.4, 0.55, 6, c, hm - 0.22, off, 0, 1);
      else box(MAT.earth, 6, 0.55, e - q + 0.4, off, hm - 0.22, c, 0, 1);
    }
  }
  function fenceRun(axis, fixed, from, to) {
    for (let q = from; q < to; q += 3.4) {
      const e = Math.min(to, q + 3.4), c = (q + e) / 2;
      const [x, z] = axis === 'x' ? [c, fixed] : [fixed, c];
      const hm = height(x, z);
      box(L.timber, axis === 'x' ? e - q : 0.09, 0.1, axis === 'x' ? 0.09 : e - q, x, hm + 0.62, z, 0, 0.85);
      box(L.timber, axis === 'x' ? e - q : 0.09, 0.1, axis === 'x' ? 0.09 : e - q, x, hm + 0.98, z, 0, 0.85);
      const [px, pz] = axis === 'x' ? [q, fixed] : [fixed, q];
      box(L.timber, 0.15, 1.25, 0.15, px, height(px, pz) + 0.55, pz, 0, 0.8);
      solid(px - 0.12, px + 0.12, pz - 0.12, pz + 0.12, height(px, pz) + 1.2, 'wood');
    }
  }
  // houses fronting a street: axis 'x' runs east-west at z=fixed; side -1 is the north side (fronts look south)
  function frontage(r, axis, fixed, from, to, side, skip, o = {}) {
    const streetHalf = o.streetHalf || 4.4;
    let q = from + 5;
    while (q < to - 6) {
      const w = 6.4 + r() * 3.2, d = 8.6 + r() * 5.6;
      const c = q + w / 2;
      let cx, cz, yaw, hw, hd;
      if (axis === 'x') {
        cx = c; cz = fixed + side * (streetHalf + d / 2 + 0.5); yaw = side < 0 ? 0 : Math.PI; hw = w / 2; hd = d / 2;
      } else {
        cz = c; cx = fixed + side * (streetHalf + d / 2 + 0.5); yaw = side < 0 ? Math.PI / 2 : -Math.PI / 2; hw = d / 2; hd = w / 2;
      }
      if (!skip.some((s) => cx + hw > s.x0 && cx - hw < s.x1 && cz + hd > s.z0 && cz - hd < s.z1)) {
        const floors = r() < 0.32 ? 1 : r() < 0.78 ? 2 : 3;
        house(r, cx, cz, yaw, w, d, floors, { ...o, shop: o.shops });
      }
      q += w + (r() < 0.16 ? 2.4 : 0.4);
    }
  }
  function stall(r, x, z, yaw, tint) {
    const y = height(x, z);
    for (const [lx, lz] of [[-1.5, -1], [1.5, -1], [-1.5, 1], [1.5, 1]]) {
      const [px, pz] = local(x, z, yaw, lx, lz);
      box(L.timber, 0.12, 2.4, 0.12, px, height(px, pz) + 1.2, pz, yaw, 0.85);
    }
    box(L.cloth, 3.8, 0.08, 2.8, x, y + 2.5, z, yaw, tint);
    const [cx2, cz2] = local(x, z, yaw, 0, 0.3);
    box(L.planks, 3.2, 0.8, 1.1, cx2, height(cx2, cz2) + 0.45, cz2, yaw, 0.9);
    const [bx, bz] = local(x, z, yaw, 2.1, 0.8);
    cyl(L.timber, 0.3, 0.34, 0.8, 9, bx, height(bx, bz) + 0.4, bz, 0.85);
    solid(x - 1.8, x + 1.8, z - 1.4, z + 1.4, y + 2.5, 'wood');
    return y;
  }
  function well(x, z) {
    const y = height(x, z);
    cyl(L.stone, 1.05, 1.15, 1.1, 10, x, y + 0.5, z, 0.95);
    cyl(L.dark, 0.85, 0.85, 0.15, 10, x, y + 1.02, z, 1);
    for (const s of [-1.25, 1.25]) box(L.timber, 0.14, 2.6, 0.14, x + s, y + 1.3, z, 0, 0.85);
    prism(L.tile, 3.4, 2.2, 1, x, y + 2.55, z, Math.PI / 2, 0.9);
    box(L.planks, 0.45, 0.5, 0.45, x, y + 1.6, z, 0, 0.85);
    solid(x - 1.2, x + 1.2, z - 1.2, z + 1.2, y + 2.6, 'stone');
  }
  function marketCross(x, z, big = 1) {
    const y = height(x, z);
    cyl(L.stone, 1.6 * big, 2 * big, 0.5, 8, x, y + 0.25, z, 0.95);
    cyl(L.stone, 0.35 * big, 0.5 * big, 3.4 * big, 8, x, y + 0.4 + 1.7 * big, z, 0.95);
    box(L.stone, 0.16, 1.5 * big, 0.16, x, y + 3.9 * big, z, 0, 0.95);
    box(L.stone, 1.05 * big, 0.16, 0.16, x, y + 4.25 * big, z, 0, 0.95);
    solid(x - 1.4 * big, x + 1.4 * big, z - 1.4 * big, z + 1.4 * big, y + 3 * big, 'stone');
  }
  function stocks(x, z, yaw) {
    for (const s of [-1, 1]) {
      const [px, pz] = local(x, z, yaw, s * 1.1, 0);
      box(L.timber, 0.18, 1.5, 0.4, px, height(px, pz) + 0.7, pz, yaw, 0.85);
    }
    box(L.planks, 2.6, 0.55, 0.12, x, height(x, z) + 0.95, z, yaw, 0.85);
    solid(x - 1.4, x + 1.4, z - 0.4, z + 0.4, height(x, z) + 1.5, 'wood');
  }
  function gallows(x, z, yaw) {
    for (const s of [-1.6, 1.6]) {
      const [px, pz] = local(x, z, yaw, s, 0);
      box(L.timber, 0.3, 5.2, 0.3, px, height(px, pz) + 2.6, pz, yaw, 0.75);
      solid(px - 0.25, px + 0.25, pz - 0.25, pz + 0.25, height(px, pz) + 5.2, 'wood');
    }
    box(L.timber, 4.6, 0.28, 0.28, x, height(x, z) + 5, z, yaw, 0.75);
    const [rx, rz] = local(x, z, yaw, 1.2, 0);
    cyl(MAT.rope, 0.035, 0.035, 1.6, 5, rx, height(rx, rz) + 4.1, rz, 1);
  }
  function stores(r, x, z) { // barrels and a crate where men leave them: by forges, granaries and shop doors
    const n = 2 + Math.floor(r() * 2);
    for (let i = 0; i < n; i++) {
      const bx = x + (r() - 0.5) * 2.2, bz = z + (r() - 0.5) * 2.2, by = height(bx, bz);
      cyl(L.timber, 0.3, 0.36, 0.82, 9, bx, by + 0.41, bz, 0.8 + r() * 0.2);
      solid(bx - 0.36, bx + 0.36, bz - 0.36, bz + 0.36, by + 0.85, 'wood');
    }
    const kx = x + (r() - 0.5) * 2.4, kz = z + (r() - 0.5) * 2.4;
    box(L.planks, 0.95, 0.85, 0.95, kx, height(kx, kz) + 0.43, kz, r() * 0.8, 0.85);
    solid(kx - 0.5, kx + 0.5, kz - 0.5, kz + 0.5, height(kx, kz) + 0.9, 'wood');
  }
  function cart(r, x, z, yaw) { // a hay cart at rest: bed, shafts tipped down, wheels chocked, hay still aboard
    const y = height(x, z);
    box(L.planks, 2.1, 0.16, 3.6, x, y + 1.08, z, yaw, 0.9);
    for (const s of [-1, 1]) {
      const [rx, rz] = local(x, z, yaw, s * 1.0, 0);
      box(L.planks, 0.08, 0.55, 3.6, rx, y + 1.4, rz, yaw, 0.85);
      const [shx, shz] = local(x, z, yaw, s * 0.7, 2.9);
      box(L.timber, 0.1, 0.12, 2.6, shx, y + 0.62, shz, yaw, 0.8, 0.32);
      const [wx, wz] = local(x, z, yaw, s * 1.12, -0.3);
      push(colored(scaleUV(new THREE.CylinderGeometry(0.82, 0.82, 0.14, 12).rotateZ(Math.PI / 2), 0.5), 0.8), L.timber, at(wx, y + 0.82, wz, yaw));
    }
    prism(MAT.hay, 1.9, 2.8, 1.0, x, y + 1.12, z, yaw, 1);
    solid(x - 1.3, x + 1.3, z - 1.9, z + 1.9, y + 1.6, 'wood');
  }
  function signpost(x, z, yaw) { // a post with two arms where the road comes in at a gate
    const y = height(x, z);
    box(L.timber, 0.17, 2.9, 0.17, x, y + 1.45, z, yaw, 0.85);
    for (const [dy, turn, len] of [[2.5, 0.55, 1.7], [2.12, -0.5, 1.45]]) {
      const a = yaw + turn;
      box(L.planks, len, 0.3, 0.07, x + Math.sin(a) * len * 0.38, y + dy, z + Math.cos(a) * len * 0.38, a + Math.PI / 2, 0.85);
    }
    solid(x - 0.16, x + 0.16, z - 0.16, z + 0.16, y + 2.9, 'wood');
  }
  function graveyard(r, cx, cz, yaw, big = 1) { // two rows of leaning stones along the church's flank
    for (const lx of [-(5 * big + 3), -(5 * big + 5.8)]) {
      for (let lz = -7 * big; lz <= 7 * big; lz += 3.1 * big) {
        if (r() < 0.18) continue;
        const [x, z] = local(cx, cz, yaw, lx + (r() - 0.5) * 0.5, lz + (r() - 0.5) * 0.8);
        box(L.stone, 0.72, 1.0 + r() * 0.25, 0.15, x, height(x, z) + 0.42, z, yaw + (r() - 0.5) * 0.25, 0.75 + r() * 0.3, (r() - 0.5) * 0.24);
      }
    }
  }
  function bench(x, z, yaw) {
    const y = height(x, z);
    box(L.planks, 2.0, 0.09, 0.42, x, y + 0.48, z, yaw, 0.85);
    for (const s of [-1, 1]) {
      const [lx, lz] = local(x, z, yaw, s * 0.8, 0);
      box(L.timber, 0.14, 0.48, 0.36, lx, height(lx, lz) + 0.24, lz, yaw, 0.8);
    }
    solid(x - 0.4, x + 0.4, z - 0.4, z + 0.4, y + 0.55, 'wood');
  }
  function trough(x, z, yaw) { // a watering trough by the well
    const y = height(x, z);
    box(L.timber, 1.9, 0.5, 0.62, x, y + 0.25, z, yaw, 0.8);
    box(MAT.window, 1.65, 0.07, 0.4, x, y + 0.51, z, yaw, 1);
    solid(x - 0.6, x + 0.6, z - 0.35, z + 0.35, y + 0.55, 'wood');
  }
  function orchardTree(r, x, z) { // a fruit tree in a garden plot
    const y = height(x, z);
    cyl(L.timber, 0.13, 0.2, 1.7, 7, x, y + 0.85, z, 0.8);
    push(colored(scaleUV(new THREE.SphereGeometry(1.55, 8, 6), 1), 0.85 + r() * 0.2), MAT.hedge, at(x, y + 2.5, z, r() * 3));
    push(colored(scaleUV(new THREE.SphereGeometry(1.0, 7, 5), 1), 0.9), MAT.hedge, at(x + 0.9, y + 2.0, z + 0.5, r() * 3));
    solid(x - 0.22, x + 0.22, z - 0.22, z + 0.22, y + 1.8, 'wood');
  }
  function forge(r, x, z, yaw, townName = '', enterable = false) {
    if (enterable) { // the town smithy: a real shop with hearth, anvil and a keeper the player can trade with
      house(r, x, z, yaw, 10, 12, 1, { wall: L.stone, roof: L.tile, trade: 'smithy', townName });
      const [ax, az] = local(x, z, yaw, 2.5, 7.6);
      box(L.iron, 0.9, 0.55, 0.45, ax, height(ax, az) + 0.5, az, yaw, 1);
      stores(r, ...local(x, z, yaw, -5.2, 4.2));
      return;
    }
    const base = hall(r, x, z, yaw, 9, 11, 4.6, { wall: L.stone, roof: L.tile, tint: 0.9 });
    const [hx, hz] = local(x, z, yaw, 2.5, 4.6);
    box(MAT.glow, 1.5, 1.1, 0.7, hx, base + 0.9, hz, yaw, 1);
    const [ax, az] = local(x, z, yaw, 2.5, 6.4);
    box(L.iron, 0.9, 0.55, 0.45, ax, height(ax, az) + 0.5, az, yaw, 1);
    stores(r, ...local(x, z, yaw, -4.6, 3.2));
  }
  function field(r, x0, x1, z0, z1, mat) {
    pad(mat, x0, x1, z0, z1, 0.06, 6);
    fenceRun('x', z0, x0, x1); fenceRun('x', z1, x0, x1);
    fenceRun('z', x0, z0, z1); fenceRun('z', x1, z0, z1);
    if (r() < 0.8) {
      const hx = (x0 + x1) / 2 + (r() - 0.5) * 14, hz = (z0 + z1) / 2 + (r() - 0.5) * 8;
      cone(MAT.hay, 1.7, 2.6, 9, hx, height(hx, hz) + 1.25, hz, 1);
      solid(hx - 1.6, hx + 1.6, hz - 1.6, hz + 1.6, height(hx, hz) + 2.6, 'wood');
    }
  }

  // ---- one town
  function town(t) {
    const r = rng(t.seed * 7919 + 13);
    const { x: cx, z: cz, hw, hd } = t;
    const stone = t.wall === 'stone';
    const mainX = t.main === 'x';
    const crossOff = mainX ? 16 : -12;
    const square = { x0: cx - 17, x1: cx + 17, z0: cz - 15, z1: cz + 15 };
    const skip = [square];
    // the enterable shops, on plots of their own along the market street (the smithy is the forge, below)
    const shopSpecs = [];
    {
      const plans = {
        Aldmere: ['baker', 'inn', 'butcher', 'cordwainer', 'fletcher', 'draper'],
        Stoneford: ['armourer', 'cutler', 'surgeon', 'potter', 'cooper', 'mercer'],
        Hightown: ['bowyer', 'tanner', 'baker', 'inn', 'chandler', 'draper'],
      };
      const offsets = [-62, -38, 30, 58, -24, 44], sides = [-1, 1, -1, 1, 1, -1];
      (plans[t.name] || []).forEach((trade, i) => {
        const along = offsets[i], side = sides[i];
        const w = trade === 'inn' ? 10 : 8.6, d = trade === 'inn' ? 13 : 11;
        let scx, scz, syaw;
        if (mainX) { scx = cx + along; scz = cz + side * (5.1 + d / 2); syaw = side < 0 ? 0 : Math.PI; }
        else { scz = cz + along; scx = cx + side * (5.1 + d / 2); syaw = side < 0 ? Math.PI / 2 : -Math.PI / 2; }
        const rect = mainX
          ? { x0: scx - w / 2 - 0.4, x1: scx + w / 2 + 0.4, z0: scz - d / 2 - 0.4, z1: scz + d / 2 + 0.4 }
          : { x0: scx - d / 2 - 0.4, x1: scx + d / 2 + 0.4, z0: scz - w / 2 - 0.4, z1: scz + w / 2 + 0.4 };
        shopSpecs.push({ trade, cx: scx, cz: scz, yaw: syaw, w, d, rect });
      });
    }
    const townSkip = [...skip, ...shopSpecs.map((s) => s.rect)];
    // streets and the square: cobbles on the market street, setts or gravel across, great flags in the square,
    // with a wet gutter down the middle, stone kerbs, and the cart tracks worn lighter than the rest
    const mainSurf = ground.cobble, crossSurf = stone ? ground.sett : ground.gravel;
    if (mainX) {
      pad(mainSurf, cx - hw - 26, cx + hw + 26, cz - 4.6, cz + 4.6, 0.07, 5);
      pad(crossSurf, cx + crossOff - 3.4, cx + crossOff + 3.4, cz - hd - 14, cz + hd + 14, 0.07, 5);
      pad(ground.wet, cx - hw - 26, cx + hw + 26, cz - 0.55, cz + 0.55, 0.095, 3, -Infinity, 0.9);
      for (const s of [-1, 1]) {
        pad(ground.sett, cx - hw - 26, cx + hw + 26, Math.min(cz + s * 3.95, cz + s * 4.6), Math.max(cz + s * 3.95, cz + s * 4.6), 0.09, 5, -Infinity, 0.92);
        pad(ground.gravel, cx - hw, cx + hw, Math.min(cz + s * 0.78, cz + s * 1.3), Math.max(cz + s * 0.78, cz + s * 1.3), 0.088, 4, -Infinity, 0.85);
      }
    } else {
      pad(mainSurf, cx - 4.6, cx + 4.6, cz - hd - 26, cz + hd + 26, 0.07, 5);
      pad(crossSurf, cx - hw - 14, cx + hw + 14, cz + crossOff - 3.4, cz + crossOff + 3.4, 0.07, 5);
      pad(ground.wet, cx - 0.55, cx + 0.55, cz - hd - 26, cz + hd + 26, 0.095, 3, -Infinity, 0.9);
      for (const s of [-1, 1]) {
        pad(ground.sett, Math.min(cx + s * 3.95, cx + s * 4.6), Math.max(cx + s * 3.95, cx + s * 4.6), cz - hd - 26, cz + hd + 26, 0.09, 5, -Infinity, 0.92);
        pad(ground.gravel, Math.min(cx + s * 0.78, cx + s * 1.3), Math.max(cx + s * 0.78, cx + s * 1.3), cz - hd, cz + hd, 0.088, 4, -Infinity, 0.85);
      }
    }
    pad(ground.flags, square.x0, square.x1, square.z0, square.z1, 0.09, 4);
    pad(ground.sett, square.x0, square.x1, square.z0, square.z0 + 0.85, 0.105, 3, -Infinity, 0.95);
    pad(ground.sett, square.x0, square.x1, square.z1 - 0.85, square.z1, 0.105, 3, -Infinity, 0.95);
    pad(ground.sett, square.x0, square.x0 + 0.85, square.z0, square.z1, 0.105, 3, -Infinity, 0.95);
    pad(ground.sett, square.x1 - 0.85, square.x1, square.z0, square.z1, 0.105, 3, -Infinity, 0.95); // the square's stone edging
    // where the market street runs through a wet hollow (Stoneford's south street, in the lake's basin), carry it
    // over the water on a stone bank: deck clamped above the lake, skirted down to the ground at the edges
    const clampY = land.lake + 0.55;
    const onStreet = (d) => (mainX ? height(cx + d, cz) : height(cx, cz + d));
    let streetMin = Infinity;
    for (let d = -(mainX ? hw : hd) - 26; d <= (mainX ? hw : hd) + 26; d += 4) streetMin = Math.min(streetMin, onStreet(d));
    const inLake = cx > -50 && cx < 710 && cz > 90 && cz < 790;
    if (inLake && streetMin < clampY) {
      const rect = mainX
        ? { x0: cx - hw - 26, x1: cx + hw + 26, z0: cz - 4.6, z1: cz + 4.6 }
        : { x0: cx - 4.6, x1: cx + 4.6, z0: cz - hd - 26, z1: cz + hd + 26 };
      pad(ground.sett, rect.x0, rect.x1, rect.z0, rect.z1, 0.07, 4, clampY);
      if (mainX) pad(ground.wet, rect.x0, rect.x1, cz - 0.6, cz + 0.6, 0.1, 3, clampY, 0.9);
      else pad(ground.wet, cx - 0.6, cx + 0.6, rect.z0, rect.z1, 0.1, 3, clampY, 0.9);
      decks.push({ ...rect, y: clampY });
      const skirt = (ex, ez, segFrom, segTo) => {
        const top = Math.max(height(ex, ez) + 0.19, clampY), ground = height(ex, ez);
        if (top - ground < 0.7) return;
        if (mainX) box(L.stone, segTo - segFrom, top - ground + 0.4, 0.8, ex, (top + ground - 0.4) / 2 + 0.2, ez, 0, 0.92);
        else box(L.stone, 0.8, top - ground + 0.4, segTo - segFrom, ex, (top + ground - 0.4) / 2 + 0.2, ez, 0, 0.92);
        solid(mainX ? segFrom : ex - 0.45, mainX ? segTo : ex + 0.45, mainX ? ez - 0.45 : segFrom, mainX ? ez + 0.45 : segTo, top, 'stone');
      };
      const [a0, a1] = mainX ? [rect.x0, rect.x1] : [rect.z0, rect.z1];
      for (let q = a0; q < a1; q += 4) {
        const e = Math.min(a1, q + 4), c = (q + e) / 2;
        for (const s of [-1, 1]) {
          if (mainX) skirt(c, cz + s * 4.5, q, e);
          else skirt(cx + s * 4.5, c, q, e);
        }
      }
    }
    // the enceinte: palisade for the poor town, stone wall with a wall-walk for the others
    const wallH = stone ? 7.4 : 4.4, th = stone ? 2.3 : 0.7;
    const gapMain = mainX ? [cz - 5.5, cz + 5.5] : [cx - 5.5, cx + 5.5];
    const gapCross = mainX ? [cx + crossOff - 4, cx + crossOff + 4] : [cz + crossOff - 4, cz + crossOff + 4];
    const wallO = { h: wallH, thick: th, mat: stone ? L.stone : L.planks, stakes: !stone };
    if (mainX) {
      wallRun('z', cx - hw, cz - hd, cz + hd, { ...wallO, gaps: [[cz - 4, cz + 4]], outward: -1 });
      wallRun('z', cx + hw, cz - hd, cz + hd, { ...wallO, gaps: [[cz - 4, cz + 4]], outward: 1 });
      wallRun('x', cz - hd, cx - hw, cx + hw, { ...wallO, gaps: [gapCross], outward: -1 });
      wallRun('x', cz + hd, cx - hw, cx + hw, { ...wallO, outward: 1 });
    } else {
      wallRun('x', cz - hd, cx - hw, cx + hw, { ...wallO, gaps: [[cx - 4, cx + 4]], outward: -1 });
      wallRun('x', cz + hd, cx - hw, cx + hw, { ...wallO, gaps: [[cx - 4, cx + 4]], outward: 1 });
      wallRun('z', cx - hw, cz - hd, cz + hd, { ...wallO, gaps: [gapCross], outward: -1 });
      wallRun('z', cx + hw, cz - hd, cz + hd, { ...wallO, outward: 1 });
    }
    ditchRun('z', cx - hw, cz - hd, cz + hd, -1, th / 2 + 3.4);
    ditchRun('z', cx + hw, cz - hd, cz + hd, 1, th / 2 + 3.4);
    ditchRun('x', cz - hd, cx - hw, cx + hw, -1, th / 2 + 3.4);
    ditchRun('x', cz + hd, cx - hw, cx + hw, 1, th / 2 + 3.4);
    for (const [tx, tz] of [[cx - hw, cz - hd], [cx + hw, cz - hd], [cx - hw, cz + hd], [cx + hw, cz + hd],
      [mainX ? cx : cx - hw, mainX ? cz - hd : cz], [mainX ? cx : cx + hw, mainX ? cz + hd : cz]])
      if (stone) tower(tx, tz, 3.4, wallH + 3.4, { seg: 12 });
      else tower(tx, tz, 2.2, wallH + 2.2, { mat: L.timber, roofMat: L.planks, seg: 8 });
    const gateList = mainX
      ? [
          { x: cx - hw, z: cz, yaw: Math.PI / 2, wide: 7, tall: 5.6, high: stone ? 10.5 : 8, tr: stone ? 3.2 : 2.4 },
          { x: cx + hw, z: cz, yaw: -Math.PI / 2, wide: 7, tall: 5.6, high: stone ? 10.5 : 8, tr: stone ? 3.2 : 2.4 },
          { x: cx + crossOff, z: cz - hd, yaw: 0, wide: 5.5, tall: 4.6, high: stone ? 9 : 7, tr: stone ? 2.8 : 2.2 },
        ]
      : [
          { x: cx, z: cz - hd, yaw: 0, wide: 7, tall: 5.6, high: stone ? 10.5 : 8, tr: stone ? 3.2 : 2.4 },
          { x: cx, z: cz + hd, yaw: Math.PI, wide: 7, tall: 5.6, high: stone ? 10.5 : 8, tr: stone ? 3.2 : 2.4 },
          { x: cx - hw, z: cz + crossOff, yaw: Math.PI / 2, wide: 5.5, tall: 4.6, high: stone ? 9 : 7, tr: stone ? 2.8 : 2.2 },
        ];
    for (const g of gateList) {
      gate(g.x, g.z, g.yaw, g.wide, g.tall, g.high, g.tr, { thick: th, h: wallH, mat: wallO.mat });
      const dx = g.x - cx, dz = g.z - cz, dl = Math.hypot(dx, dz) || 1;
      signpost(g.x + (dx / dl) * 9 - (dz / dl) * 5.5, g.z + (dz / dl) * 9 + (dx / dl) * 5.5, g.yaw);
    }
    // burgage frontages along the streets; shops on the market streets
    const shopO = { shops: true, streetHalf: 4.6 };
    if (mainX) {
      for (const s of [-1, 1]) {
        frontage(r, 'x', cz, cx - hw + 8, cx + hw - 8, s, townSkip, shopO);
        frontage(r, 'z', cx + crossOff, cz - hd + 8, cz + hd - 8, s, townSkip, { streetHalf: 3.4 });
      }
    } else {
      for (const s of [-1, 1]) {
        frontage(r, 'z', cx, cz - hd + 8, cz + hd - 8, s, townSkip, shopO);
        frontage(r, 'x', cz + crossOff, cx - hw + 8, cx + hw - 8, s, townSkip, { streetHalf: 3.4 });
      }
    }
    // a back row facing inward along the walls, gardens between it and the street houses
    if (t.seed !== 11) {
      const backSkip = mainX
        ? [...townSkip, { x0: cx + crossOff - 4.5, x1: cx + crossOff + 4.5, z0: cz - hd, z1: cz + hd }]
        : [...townSkip, { x0: cx - hw, x1: cx + hw, z0: cz + crossOff - 4.5, z1: cz + crossOff + 4.5 }];
      frontage(r, 'x', cz - hd + 13, cx - hw + 10, cx + hw - 10, 1, backSkip, { streetHalf: 3 });
      frontage(r, 'x', cz + hd - 13, cx - hw + 10, cx + hw - 10, -1, backSkip, { streetHalf: 3 });
    }
    // the enterable shops on their reserved plots
    for (const s of shopSpecs) house(r, s.cx, s.cz, s.yaw, s.w, s.d, 2, { trade: s.trade, townName: t.name, roof: r() < 0.5 ? L.tile : L.slate });
    // square, church, guildhall, well, stalls, stocks; each with its own ground underfoot
    pad(ground.wet, cx - 7, cx + 1, cz + 0.5, cz + 7.5, 0.1, 2, -Infinity, 0.95); // wet setts round the well
    pad(ground.brick, cx + 3, cx + 20, cz + 0.5, cz + 6, 0.1, 3, -Infinity, 0.95); // the guildhall's brick forecourt
    well(cx - 3, cz + 4);
    trough(cx - 6.5, cz + 6.5, 0.4);
    marketCross(cx + 5, cz - 4, t.church === 2 ? 1.25 : 1);
    stocks(cx - 12, cz - 10, 0);
    hall(r, cx + 11.5, cz + 11, Math.PI, t.church === 2 ? 17 : 14, 10, 6.4, { wall: L.timber, roof: L.tile, jetty: true, tint: 0.95 }); // the guildhall
    for (const s of [-1, 1]) bench(...local(cx + 11.5, cz + 11, Math.PI, s * 3.2, 6.4), Math.PI);
    const chBig = t.church === 2 ? 1.35 : 0.95, chYaw = mainX ? Math.PI / 2 : 0;
    const chX = cx - hw + 17, chZ = cz - hd + 18;
    church(r, chX, chZ, chYaw, chBig);
    { const [px, pz] = local(chX, chZ, chYaw, 0, (21 * chBig) / 2 + 1.2); pad(ground.flags, px - 3.2, px + 3.2, pz - 3.2, pz + 3.2, 0.1, 2, -Infinity, 0.95); } // flags at the church porch
    graveyard(r, chX, chZ, chYaw, chBig);
    const stallTints = [0.95, 0.75, 1.05, 0.85, 0.7, 1];
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2 + 0.5;
      stall(r, cx + Math.cos(a) * 10.5, cz + Math.sin(a) * 8.5, -a + Math.PI / 2, stallTints[i]);
    }
    const foX = cx - hw + 13, foZ = cz + (mainX ? hd - 12 : crossOff + 14), foYaw = mainX ? 0 : Math.PI / 2;
    pad(ground.ash, foX - 9, foX + 9, foZ - 9, foZ + 9, 0.085, 3); // cinders round the forge
    forge(r, foX, foZ, foYaw, t.name, true);
    pad(ground.gravel, cx + hw - 20, cx + hw - 4, cz - hd + 4, cz - hd + 20, 0.06, 3); // the granary yard
    cart(r, ...local(foX, foZ, foYaw, 7.2, 7.6), foYaw + 0.5);
    house(r, cx + hw - 12, cz - hd + 12, Math.PI / 2, 8, 12, 3, { wall: L.stone, roof: L.slate, shop: false }); // a granary by the gate
    stores(r, cx + hw - 17, cz - hd + 15);
    cart(r, cx + hw - 18, cz - hd + 8, -0.6);
    if (t.keep) {
      tower(cx + hw - 13, cz + hd - 13, 5.2, 15, { seg: 14 });
      hall(r, cx + hw - 22, cz + hd - 13, -Math.PI / 2, 15, 9, 6.5, { wall: L.stone, roof: L.slate, tint: 0.95 });
    }
    // suburbs outside the gates, fields and the gallows tree hill
    const sub = (x, z, yaw) => house(r, x, z, yaw, 6.5 + r() * 2.5, 9 + r() * 4, 1 + (r() < 0.4 ? 1 : 0), {});
    if (mainX) {
      sub(cx - hw - 16, cz - 10, Math.PI / 2); sub(cx - hw - 15, cz + 10, -Math.PI / 2); sub(cx - hw - 27, cz - 9, Math.PI / 2);
      sub(cx + hw + 16, cz + 10, -Math.PI / 2); sub(cx + hw + 15, cz - 10, Math.PI / 2);
      gallows(cx - hw - 34, cz + 24, 0.4);
      field(r, cx - hw - 46, cx - hw - 12, cz + hd + 12, cz + hd + 34, MAT.crop);
      field(r, cx + hw + 14, cx + hw + 44, cz - hd - 32, cz - hd - 12, MAT.crop2);
      pad(MAT.pasture, cx + hw + 14, cx + hw + 46, cz + hd + 12, cz + hd + 36, 0.05, 7);
    } else {
      sub(cx - 10, cz + hd + 16, 0); sub(cx + 10, cz + hd + 15, Math.PI); sub(cx - 9, cz + hd + 27, 0);
      sub(cx + 10, cz - hd - 16, Math.PI); sub(cx - 10, cz - hd - 15, 0);
      gallows(cx + 26, cz + hd + 34, -0.4);
      field(r, cx + hw + 12, cx + hw + 42, cz - 20, cz + 8, MAT.crop);
      field(r, cx - hw - 42, cx - hw - 12, cz + hd + 12, cz + hd + 34, MAT.crop2);
      pad(MAT.pasture, cx - hw - 44, cx - hw - 12, cz - hd - 34, cz - hd - 12, 0.05, 7);
    }
    // lamps where the streets meet
    for (const [lx, lz] of [[cx - 4, cz - 5], [cx + 6, cz + 5], [cx + (mainX ? crossOff : 0), cz + (mainX ? 0 : crossOff)]]) {
      const y = height(lx, lz);
      box(L.timber, 0.16, 3.1, 0.16, lx, y + 1.55, lz, 0, 0.85);
      box(L.iron, 0.42, 0.07, 0.42, lx, y + 3.34, lz, 0, 0.9); // the lantern's cap
      box(L.iron, 0.38, 0.06, 0.38, lx, y + 2.94, lz, 0, 0.9); // and its base plate, so the flame burns in the open frame between
      for (const [ox, oz] of [[-0.17, -0.17], [0.17, -0.17], [-0.17, 0.17], [0.17, 0.17]]) box(L.iron, 0.05, 0.42, 0.05, lx + ox, y + 3.14, lz + oz, 0, 0.9);
      flame(lx, y + 2.97, lz, 0.36, 0.44, 'lamp');
      solid(lx - 0.15, lx + 0.15, lz - 0.15, lz + 0.15, y + 3.2, 'wood');
    }
    if (time) {
      const bannerAt = (x, z, y, turn, w = 1.8, h = 3.4) => {
        const b = hang(scene, CROWN, new THREE.Vector3(x, y, z), time, { w, h, turn });
        b.traverse((o) => (o.castShadow = false));
        group.add(b);
      };
      if (mainX) {
        bannerAt(cx - hw - 1, cz - 4, height(cx - hw, cz) + 8.5, Math.PI / 2);
        bannerAt(cx + crossOff, cz - hd - 1, height(cx, cz - hd) + 8, 0);
      }
    }
    // where the watch and the folk belong (see main.js): gates with the way out, square, church and hall
    return {
      name: t.name, x: cx, z: cz, hw, hd, seed: t.seed, keep: !!t.keep,
      gates: gateList.map((g) => ({ x: g.x, z: g.z, face: Math.atan2(g.x - cx, g.z - cz) })),
      market: { x: cx, z: cz },
      church: { x: chX, z: chZ },
      hall: { x: cx + 11.5, z: cz + 11 },
    };
  }

  // ---- the capital's outer ward: a second wall round the suburbs, as London grew its own
  function capital() {
    const r = rng(4242);
    const { ox, oz } = CAPITAL;
    const Lx = (lx) => ox + lx;
    const Lz = (lz) => oz + lz;
    const x0 = Lx(-160), x1 = Lx(160), z0 = Lz(112), z1 = Lz(470);
    const wallO = { h: 9, thick: 2.6, mat: L.stone };
    wallRun('z', x0, z0, z1, { ...wallO, gaps: [[Lz(296), Lz(304)]], outward: -1 });
    wallRun('z', x1, z0, z1, { ...wallO, gaps: [[Lz(296), Lz(304)]], outward: 1 });
    wallRun('x', z1, x0, x1, { ...wallO, gaps: [[Lx(-6), Lx(6)]], outward: 1 });
    // short walls closing the north corners to the moat line (the moat's square runs x -96..126 just north of z0)
    wallRun('x', z0, x0, -96, { ...wallO, outward: -1 });
    wallRun('x', z0, 126, x1, { ...wallO, outward: -1 });
    tower(x0, z0, 4.2, 13, { seg: 14 });
    tower(x1, z0, 4.2, 13, { seg: 14 });
    ditchRun('z', x0, z0, z1, -1, 7.4);
    ditchRun('z', x1, z0, z1, 1, 7.4);
    ditchRun('x', z1, x0, x1, 1, 7.4);
    for (let z = z0 + 20; z < z1; z += 52) { tower(x0, z, 4.2, 13, { seg: 14 }); tower(x1, z, 4.2, 13, { seg: 14 }); }
    for (let x = x0 + 30; x < x1; x += 54) tower(x, z1, 4.2, 13, { seg: 14 });
    tower(x0, z1, 5, 15, { seg: 14 }); tower(x1, z1, 5, 15, { seg: 14 });
    gate(Lx(0), z1, 0, 9, 6.5, 13.5, 4.4, { thick: 2.6, h: 9, mat: L.stone }); // the grand south gate, on the king's road
    gate(x1, Lz(300), -Math.PI / 2, 7, 5.6, 11, 3.6, { thick: 2.6, h: 9, mat: L.stone });
    gate(x0, Lz(300), Math.PI / 2, 7, 5.6, 11, 3.6, { thick: 2.6, h: 9, mat: L.stone });
    // streets: the avenue from the old south gate, ring streets, and the east and west wards' own.
    // Pitched setts on the grand avenue, cobbles on the ring streets, gravel down the side lanes.
    pad(ground.sett, Lx(-6), Lx(6), Lz(272), Lz(470), 0.07, 5);
    pad(ground.sett, Lx(-6), Lx(6), Lz(470), Lz(545), 0.06, 6); // out through the gate, up the king's road
    pad(ground.wet, Lx(-0.55), Lx(0.55), Lz(272), Lz(545), 0.095, 3, -Infinity, 0.9); // the avenue gutter
    for (const s of [-1, 1]) pad(ground.cobble, Math.min(Lx(s * 5.15), Lx(s * 6)), Math.max(Lx(s * 5.15), Lx(s * 6)), Lz(272), Lz(470), 0.09, 5, -Infinity, 0.92);
    for (const lz of [330, 392, 442]) pad(ground.cobble, Lx(-154), Lx(154), Lz(lz - 3.6), Lz(lz + 3.6), 0.07, 5);
    for (const lx of [-118, -58, 58, 118]) pad(ground.gravel, Lx(lx - 3.2), Lx(lx + 3.2), Lz(278), Lz(464), 0.07, 5);
    pad(ground.cobble, Lx(96), Lx(154), Lz(436 - 3.6), Lz(436 + 3.6), 0.07, 5);
    pad(ground.cobble, Lx(-154), Lx(-96), Lz(436 - 3.6), Lz(436 + 3.6), 0.07, 5);
    const square = { x0: Lx(-24), x1: Lx(24), z0: Lz(342), z1: Lz(378) };
    const avenue = { x0: Lx(-10), x1: Lx(10), z0: Lz(272), z1: Lz(478) };
    const crossStreets = [330, 392, 442].map((lz) => ({ x0: Lx(-160), x1: Lx(160), z0: Lz(lz - 4.5), z1: Lz(lz + 4.5) }));
    const skip = [square, avenue];
    // the ward's enterable shops along the avenue
    const capSpecs = [];
    for (const [trade, lz, side] of [['cutler', 292, -1], ['armourer', 316, 1], ['bowyer', 384, -1], ['goldsmith', 404, 1], ['mercer', 428, -1], ['surgeon', 458, 1]]) {
      const w = 8.6, d = 11;
      const scx = Lx(side * (6.5 + d / 2)), scz = Lz(lz), syaw = side < 0 ? Math.PI / 2 : -Math.PI / 2;
      capSpecs.push({ trade, cx: scx, cz: scz, yaw: syaw, w, d, rect: { x0: scx - d / 2 - 0.4, x1: scx + d / 2 + 0.4, z0: scz - w / 2 - 0.4, z1: scz + w / 2 + 0.4 } });
    }
    const reserved = capSpecs.map((s) => s.rect);
    // houses: down the avenue, along the ring streets, and in the east and west wards
    const avenueSkip = [square, ...crossStreets, ...reserved];
    frontage(r, 'z', Lx(0), Lz(284), Lz(455), -1, avenueSkip, { shops: true, streetHalf: 6 });
    frontage(r, 'z', Lx(0), Lz(284), Lz(455), 1, avenueSkip, { shops: true, streetHalf: 6 });
    const verticals = [-118, -58, 58, 118].map((lx) => ({ x0: Lx(lx - 4), x1: Lx(lx + 4), z0: Lz(278), z1: Lz(464) }));
    for (const lz of [330, 392, 442]) {
      frontage(r, 'x', Lz(lz), Lx(-150), Lx(150), -1, [...skip, ...verticals, ...reserved], { streetHalf: 3.6 });
      frontage(r, 'x', Lz(lz), Lx(-150), Lx(150), 1, [...skip, ...verticals, ...reserved], { streetHalf: 3.6 });
    }
    for (const lx of [-118, 118]) {
      frontage(r, 'z', Lx(lx), Lz(284), Lz(460), -1, [...skip, ...crossStreets, ...reserved], { streetHalf: 3.2 });
      frontage(r, 'z', Lx(lx), Lz(284), Lz(460), 1, [...skip, ...crossStreets, ...reserved], { streetHalf: 3.2 });
    }
    // the east and west wards between the old wall and the new
    const wardSkip = [square, ...reserved];
    frontage(r, 'z', Lx(140), Lz(128), Lz(326), -1, wardSkip, { streetHalf: 3.4 });
    frontage(r, 'z', Lx(140), Lz(128), Lz(326), 1, wardSkip, { streetHalf: 3.4 });
    frontage(r, 'z', Lx(-140), Lz(128), Lz(326), -1, wardSkip, { streetHalf: 3.4 });
    frontage(r, 'z', Lx(-140), Lz(128), Lz(326), 1, wardSkip, { streetHalf: 3.4 });
    // the ward's enterable shops
    for (const s of capSpecs) house(r, s.cx, s.cz, s.yaw, s.w, s.d, 2, { trade: s.trade, townName: 'Capital ward', roof: r() < 0.45 ? L.tile : L.slate });
    // the south square: a second market, with hall, church, cross and stalls
    pad(ground.flags, square.x0, square.x1, square.z0, square.z1, 0.09, 4);
    pad(ground.sett, square.x0, square.x1, square.z0, square.z0 + 0.85, 0.105, 3, -Infinity, 0.95);
    pad(ground.sett, square.x0, square.x1, square.z1 - 0.85, square.z1, 0.105, 3, -Infinity, 0.95);
    pad(ground.sett, square.x0, square.x0 + 0.85, square.z0, square.z1, 0.105, 3, -Infinity, 0.95);
    pad(ground.sett, square.x1 - 0.85, square.x1, square.z0, square.z1, 0.105, 3, -Infinity, 0.95);
    pad(ground.wet, Lx(-12), Lx(-2), Lz(347), Lz(357), 0.1, 2, -Infinity, 0.95); // round the well
    pad(ground.brick, Lx(6), Lx(12.5), Lz(350), Lz(370), 0.1, 3, -Infinity, 0.95); // the guildhall forecourt
    pad(ground.flags, Lx(-12.5), Lx(-6), Lz(352), Lz(368), 0.1, 3, -Infinity, 0.95); // the church porch
    hall(r, Lx(19), Lz(360), -Math.PI / 2, 22, 13, 8, { wall: L.stone, roof: L.slate, tint: 0.98 }); // the guildhall of the south ward
    church(r, Lx(-19), Lz(360), Math.PI / 2, 1.25);
    marketCross(Lx(0), Lz(360), 1.6);
    well(Lx(-7), Lz(352));
    stocks(Lx(10), Lz(348), 0);
    graveyard(r, Lx(-19), Lz(360), Math.PI / 2, 1.25);
    trough(Lx(-10.5), Lz(354), 0.5);
    for (const s of [-1, 1]) bench(...local(Lx(19), Lz(360), -Math.PI / 2, s * 4, 8.2), -Math.PI / 2);
    cart(r, Lx(27), Lz(371), 0.9);
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2 + 0.3;
      stall(r, Lx(Math.cos(a) * 13), Lz(360 + Math.sin(a) * 10), -a + Math.PI / 2, [0.95, 0.8, 1.05, 0.85][i % 4]);
    }
    pad(ground.ash, Lx(117), Lx(135), Lz(395), Lz(413), 0.085, 3);
    pad(ground.ash, Lx(-135), Lx(-117), Lz(395), Lz(413), 0.085, 3);
    pad(ground.ash, Lx(117), Lx(135), Lz(283), Lz(301), 0.085, 3);
    forge(r, Lx(126), Lz(404), -Math.PI / 2, 'Capital ward', true); // the ward smithy is a shop; the other two stay workshops
    forge(r, Lx(-126), Lz(404), Math.PI / 2);
    forge(r, Lx(126), Lz(292), -Math.PI / 2);
    for (const gx of [150, -150]) for (let i = 0; i < 3; i++)
      house(r, Lx(gx), Lz(286 + i * 13), gx > 0 ? -Math.PI / 2 : Math.PI / 2, 9, 12, 3, { wall: L.stone, roof: L.slate, shop: false }); // granaries inside the side gates
    stores(r, Lx(146), Lz(302));
    stores(r, Lx(-146), Lz(302));
    cart(r, Lx(141), Lz(314), -Math.PI / 2);
    // suburbs up the king's road, and the gallows ground
    for (let i = 0; i < 4; i++) {
      house(r, Lx(-13), Lz(492 + i * 17), Math.PI / 2, 7 + r() * 2, 10, 1 + (r() < 0.5 ? 1 : 0), {});
      house(r, Lx(13), Lz(500 + i * 17), -Math.PI / 2, 7 + r() * 2, 10, 1 + (r() < 0.4 ? 1 : 0), {});
    }
    gallows(Lx(38), Lz(512), 0.5);
    field(r, Lx(24), Lx(78), Lz(486), Lz(522), MAT.crop);
    field(r, Lx(-78), Lx(-26), Lz(490), Lz(526), MAT.crop2);
    pad(MAT.pasture, Lx(92), Lx(150), Lz(470), Lz(530), 0.05, 7);
    fenceRun('x', Lz(530), Lx(92), Lx(150));
    // banners on the grand gate, and lamps on the avenue
    if (time) for (const s of [-1, 1]) {
      const b = hang(scene, CROWN, new THREE.Vector3(Lx(s * 6.4), height(Lx(s * 6), z1) + 12.4, z1 - 3.4), time, { w: 2.6, h: 6, turn: 0 });
      b.traverse((o) => (o.castShadow = false));
      group.add(b);
    }
    for (let i = 0; i < 6; i++) {
      const lx = i % 2 ? Lx(5.4) : Lx(-5.4), lz = Lz(300 + i * 30);
      const y = height(lx, lz);
      box(L.timber, 0.17, 3.3, 0.17, lx, y + 1.65, lz, 0, 0.85);
      box(L.iron, 0.44, 0.07, 0.44, lx, y + 3.54, lz, 0, 0.9);
      box(L.iron, 0.4, 0.06, 0.4, lx, y + 3.12, lz, 0, 0.9);
      for (const [ox, oz] of [[-0.18, -0.18], [0.18, -0.18], [-0.18, 0.18], [0.18, 0.18]]) box(L.iron, 0.05, 0.44, 0.05, lx + ox, y + 3.33, lz + oz, 0, 0.9);
      flame(lx, y + 3.15, lz, 0.38, 0.46, 'lamp');
      solid(lx - 0.15, lx + 0.15, lz - 0.15, lz + 0.15, y + 3.4, 'wood');
    }
    signpost(Lx(8), z1 + 10, 0);
    signpost(x1 + 10, Lz(300) - 6, Math.PI / 2);
    signpost(x0 - 10, Lz(300) + 6, -Math.PI / 2);
    for (const [gx, gz] of [[38, 305], [-38, 318], [38, 360], [-40, 360], [38, 415], [-38, 428]]) orchardTree(r, Lx(gx), Lz(gz));
    return {
      gates: [
        { x: Lx(0), z: z1, face: 0 },
        { x: x1, z: Lz(300), face: Math.PI / 2 },
        { x: x0, z: Lz(300), face: -Math.PI / 2 },
      ],
      square: { x: Lx(0), z: Lz(360) },
      church: { x: Lx(-19), z: Lz(360) },
    };
  }

  const places = TOWNS.map((t) => town(t));
  const capitalData = capital();

  let meshes = 0, tris = 0;
  for (const [mat, list] of buckets) {
    if (!list.length) continue;
    const merged = mergeGeometries(list, false);
    const mesh = new THREE.Mesh(merged, mat);
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    group.add(mesh);
    meshes++;
    tris += merged.attributes.position.count / 3;
    for (const g of list) g.dispose();
  }

  // ---- collision and sight, on a coarse grid so the whole valley can be asked cheaply
  const CELL = 16;
  const grid = new Map();
  const key = (x, z) => Math.floor(x / CELL) * 100000 + Math.floor(z / CELL);
  for (const b of colliders) {
    for (let i = Math.floor((b.x0 - 1) / CELL); i <= Math.floor((b.x1 + 1) / CELL); i++)
      for (let j = Math.floor((b.z0 - 1) / CELL); j <= Math.floor((b.z1 + 1) / CELL); j++) {
        const k = i * 100000 + j;
        if (!grid.has(k)) grid.set(k, []);
        grid.get(k).push(b);
      }
  }
  const near = (x, z, reach) => {
    const out = [];
    for (let i = Math.floor((x - reach) / CELL); i <= Math.floor((x + reach) / CELL); i++)
      for (let j = Math.floor((z - reach) / CELL); j <= Math.floor((z + reach) / CELL); j++) out.push(...(grid.get(i * 100000 + j) ?? []));
    return out;
  };
  return {
    group,
    places,
    capital: capitalData,
    shops,
    flames: flameAnchors,
    /** The height of a causeway deck at a point, or -Infinity off one: feet follow it as they follow the land. */
    deck(x, z) {
      for (const d of decks) if (x > d.x0 && x < d.x1 && z > d.z0 && z < d.z1) return Math.max(height(x, z) + 0.19, d.y);
      return -Infinity;
    },
    stats: { meshes, tris: Math.round(tris), colliders: colliders.length },
    collide(p, radius) {
      for (const b of near(p.x, p.z, radius + 1)) {
        if (p.y > b.y1 - 0.3) continue;
        if (b.y0 !== undefined && p.y + 1.75 <= b.y0) continue; // wholly under a lintel that starts overhead
        const qx = clamp(p.x, b.x0, b.x1), qz = clamp(p.z, b.z0, b.z1);
        let dx = p.x - qx, dz = p.z - qz;
        const d = Math.hypot(dx, dz);
        if (d >= radius) continue;
        if (d > 1e-4) {
          p.x = qx + (dx / d) * radius;
          p.z = qz + (dz / d) * radius;
        } else {
          const left = p.x - b.x0, right = b.x1 - p.x, top = p.z - b.z0, bot = b.z1 - p.z;
          const m = Math.min(left, right, top, bot);
          if (m === left) p.x = b.x0 - radius;
          else if (m === right) p.x = b.x1 + radius;
          else if (m === top) p.z = b.z0 - radius;
          else p.z = b.z1 + radius;
        }
      }
    },
    solid(from, to) {
      const len = from.distanceTo(to);
      const steps = Math.min(40, Math.max(1, Math.ceil(len / 0.5)));
      for (let i = 1; i <= steps; i++) {
        const x = from.x + ((to.x - from.x) * i) / steps;
        const y = from.y + ((to.y - from.y) * i) / steps;
        const z = from.z + ((to.z - from.z) * i) / steps;
        for (const b of near(x, z, 1))
          if (x > b.x0 && x < b.x1 && z > b.z0 && z < b.z1 && y < b.y1 && y > b.y1 - 14) return { point: new THREE.Vector3(x, y, z), kind: b.kind };
      }
      return null;
    },
  };
}
