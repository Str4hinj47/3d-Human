import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { outdoor } from './land.js';
import { TOWNS } from './towns.js';

// The valley's roads: ribbons of worn dirt (stone on the king's own road) laid over the tracks the land already
// carries, following the ground metre by metre, with wheel ruts, edge stones, milestones and signposts at the
// junctions. The old tracks run from the start to the castle and between the four bout sites; these add the legs
// the towns and the capital's new ward need: from the grand south gate to the junction, from every town gate
// out to the through roads, and lanes from the capital's side gates to Aldmere's north gate and Hightown's west
// gate. Inside the walls the streets and squares are the towns' own paving, so the ribbons stop at the walls.

function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// legs the old tracks do not already cover, gate to junction (the first point is inside the gate, under its paving)
const CONNECTORS = [
  { name: 'king-approach', mat: 'stone', width: 7, miles: true, pts: [[15, -100], [-2, -120], [-20, -135], [-34, -140]] },
  { name: 'aldmere-north', width: 4.2, pts: [[-169, -247], [-140, -258], [-90, -275], [-30, -290], [4, -300]] },
  { name: 'stoneford-west', width: 4.6, pts: [[95, 278], [45, 290], [20, 300]] },
  { name: 'hightown-west', width: 4.2, pts: [[202, -275], [172, -262], [150, -248]] },
  { name: 'capital-east', width: 4.2, pts: [[183, -360], [188, -315], [190, -280]] },
  { name: 'capital-west', width: 4.2, pts: [[-152, -358], [-200, -340], [-215, -300], [-190, -265], [-169, -255]] },
];
const JUNCTIONS = [
  { x: -34, z: -140, r: 9, yaw: 0.7 }, // king's road, the start road and the Hightown road meet here
  { x: 20, z: 300, r: 8, yaw: -0.5 }, // Stoneford's west gate lane meets the southern road
  { x: 4, z: -300, r: 7, yaw: 1.3 }, // Aldmere's north lane meets the king's road
  { x: 150, z: -248, r: 6, yaw: 0.9 }, // Hightown's west lane meets its road
];
const CAPITAL_WARD = { x0: -161, x1: 176, z0: -551, z1: -189 };
const PROFILE = [-0.5, -0.22, 0, 0.22, 0.5];
const PROFILE_Y = [0, 0.02, 0.05, 0.02, 0];
const PROFILE_C = [0.74, 0.6, 1.12, 0.6, 0.74]; // the wheel ruts sit at ±0.22 of the width

export function createRoads(scene, land, { environment, looks: L }) {
  const height = (x, z) => land.height(x, z);
  const group = new THREE.Group();
  group.name = 'roads';
  scene.add(group);
  const excluded = [
    CAPITAL_WARD,
    ...TOWNS.map((t) => ({ x0: t.x - t.hw - 1, x1: t.x + t.hw + 1, z0: t.z - t.hd - 1, z1: t.z + t.hd + 1 })),
  ];
  const inside = (x, z) => excluded.some((b) => x > b.x0 && x < b.x1 && z > b.z0 && z < b.z1);

  const dirt = outdoor(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1, envMap: environment, envMapIntensity: 0.3 }), { key: 'road' });
  const paving = L.paving.clone();
  paving.envMapIntensity = 0.3;
  outdoor(paving, { key: 'road' });

  // ---- stones, milestones and signposts, gathered into one mesh per picture like the towns
  const buckets = new Map();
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
    new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(pitch, yaw, 0, 'YXZ')), new THREE.Vector3(1, 1, 1));
  const push = (geo, mat, m) => {
    const g = geo.index ? geo.toNonIndexed() : geo;
    g.clearGroups();
    if (m) g.applyMatrix4(m);
    if (!buckets.has(mat)) buckets.set(mat, []);
    buckets.get(mat).push(g);
  };
  const box = (mat, sx, sy, sz, x, y, z, yaw = 0, tint = 1, pitch = 0) =>
    push(colored(scaleUV(new THREE.BoxGeometry(sx, sy, sz), Math.max(sx, sy, sz) / 3), tint), mat, at(x, y, z, yaw, pitch));
  const cyl = (mat, rt, rb, h, seg, x, y, z, tint = 1, yaw = 0) =>
    push(colored(scaleUV(new THREE.CylinderGeometry(rt, rb, h, seg), h / 3), tint), mat, at(x, y, z, yaw));

  // ---- one ribbon of road along a curve, clipped where it enters a town or the ward
  let drawn = 0, stones = 0, miles = 0;
  function ribbon(route, seed) {
    const r = rng(seed);
    const curve = new THREE.CatmullRomCurve3(route.pts.map(([x, z]) => new THREE.Vector3(x, 0, z)), false, 'centripetal');
    const pts = curve.getSpacedPoints(Math.max(2, Math.ceil(curve.getLength() / 4)));
    const runs = [];
    let run = null;
    for (let i = 0; i < pts.length - 1; i++) {
      const mx = (pts[i].x + pts[i + 1].x) / 2, mz = (pts[i].z + pts[i + 1].z) / 2;
      if (inside(mx, mz)) {
        run = null;
        continue;
      }
      if (!run) runs.push((run = [pts[i]]));
      run.push(pts[i + 1]);
      drawn += pts[i].distanceTo(pts[i + 1]);
    }
    const mat = route.mat === 'stone' ? paving : dirt;
    for (const line of runs) {
      if (line.length < 2) continue;
      const pos = [], col = [], uv = [], idx = [];
      let dist = 0;
      line.forEach((p, i) => {
        const q = line[Math.min(i + 1, line.length - 1)], o = line[Math.max(i - 1, 0)];
        let dx = q.x - o.x, dz = q.z - o.z;
        const dl = Math.hypot(dx, dz) || 1;
        dx /= dl; dz /= dl;
        if (i) dist += p.distanceTo(line[i - 1]);
        const tint = [0.64, 0.54, 0.4].map((b) => b * (0.86 + r() * 0.28)); // sun-baked dirt, a little varied yard by yard
        PROFILE.forEach((f, k) => {
          const x = p.x - dz * f * route.width, z = p.z + dx * f * route.width;
          pos.push(x, height(x, z) + 0.1 + PROFILE_Y[k], z);
          col.push(...tint.map((b) => b * PROFILE_C[k] * 1.55));
          uv.push(f + 0.5, dist / 4.5);
        });
        // edging stones and milestones along the way
        if (i && i < line.length - 1) {
          for (const s of [-1, 1]) {
            if (r() < 0.45) continue;
            const x = p.x - dz * s * (route.width / 2 + 0.45) + dx * (r() - 0.5) * 1.4;
            const z = p.z + dx * s * (route.width / 2 + 0.45) + dz * (r() - 0.5) * 1.4;
            box(L.stone, 0.55, 0.38 + r() * 0.18, 0.75, x, height(x, z) + 0.16, z, Math.atan2(dx, dz) + (r() - 0.5) * 0.5, 0.62 + r() * 0.2);
            stones++;
          }
          if (route.miles && r() < 0.06) {
            const x = p.x - dz * (route.width / 2 + 1), z = p.z + dx * (route.width / 2 + 1);
            cyl(L.stone, 0.24, 0.32, 1.15, 6, x, height(x, z) + 0.55, z, 0.95);
            box(L.stone, 0.55, 0.18, 0.55, x, height(x, z) + 1.18, z, r() * 3, 0.9);
            miles++;
          }
        }
      });
      for (let i = 0; i < line.length - 1; i++) for (let k = 0; k < 4; k++) {
        const a = i * 5 + k, b = a + 1, c = a + 5, d = c + 1;
        idx.push(a, c, b, b, c, d);
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
      g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
      g.setIndex(idx);
      g.computeVertexNormals();
      const mesh = new THREE.Mesh(g, mat);
      mesh.receiveShadow = true;
      mesh.matrixAutoUpdate = false;
      group.add(mesh);
    }
  }

  // ---- junction pads where roads part company
  for (const j of JUNCTIONS) {
    const pos = [], col = [], uv = [], idx = [];
    const rings = [0, 0.55, 1], segs = 14;
    rings.forEach((f, ri) => {
      for (let s = 0; s <= segs; s++) {
        const a = (s / segs) * Math.PI * 2;
        const x = j.x + Math.cos(a) * j.r * f, z = j.z + Math.sin(a) * j.r * f;
        pos.push(x, height(x, z) + 0.1, z);
        const b = 0.62 * (0.82 + f * 0.2);
        col.push(b, b * 0.84, b * 0.62);
        uv.push(x / 4.5, z / 4.5);
      }
    });
    for (let ri = 0; ri < rings.length - 1; ri++)
      for (let s = 0; s < segs; s++) {
        const a = ri * (segs + 1) + s, b = a + 1, c = a + segs + 1, d = c + 1;
        idx.push(a, c, b, b, c, d);
      }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    g.setIndex(idx);
    g.computeVertexNormals();
    const mesh = new THREE.Mesh(g, dirt);
    mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    group.add(mesh);
    // a signpost: post and two arms pointing the ways on
    const px = j.x + 3.4, pz = j.z - 2.2, py = height(px, pz);
    box(L.timber, 0.18, 2.9, 0.18, px, py + 1.45, pz, 0, 0.85);
    box(L.planks, 1.8, 0.3, 0.07, px + Math.sin(j.yaw) * 0.75, py + 2.45, pz + Math.cos(j.yaw) * 0.75, j.yaw + Math.PI / 2, 0.85);
    box(L.planks, 1.6, 0.28, 0.07, px + Math.sin(j.yaw + 2.2) * 0.65, py + 2.05, pz + Math.cos(j.yaw + 2.2) * 0.65, j.yaw + 2.2 + Math.PI / 2, 0.8);
  }

  (land.roads ?? []).forEach((pts, i) => ribbon({ pts, width: i === 0 ? 6.5 : i === 1 ? 5.5 : 5, mat: i === 0 ? 'stone' : 'dirt', miles: i === 0 || i === 1 || i === 4 }, 31 + i * 17));
  CONNECTORS.forEach((c, i) => ribbon(c, 900 + i * 13));

  let meshes = 0, tris = 0;
  for (const [mat, list] of buckets) {
    if (!list.length) continue;
    const merged = mergeGeometries(list, false);
    const mesh = new THREE.Mesh(merged, mat);
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    group.add(mesh);
    meshes++;
    for (const g of list) g.dispose();
  }
  group.traverse((o) => {
    if (o.isMesh) tris += ((o.geometry.index?.count ?? o.geometry.attributes.position.count) || 0) / 3;
  });

  return {
    group,
    junctions: JUNCTIONS.map((j) => new THREE.Vector3(j.x, height(j.x, j.z), j.z)),
    stats: { meshes, tris: Math.round(tris), length: Math.round(drawn), stones, milestones: miles, junctions: JUNCTIONS.length },
  };
}
