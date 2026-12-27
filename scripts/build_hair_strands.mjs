/**
 * True Individual 3D Hair Strand Groom Generator (XGen / Blender Curves style!)
 *
 * ZERO flat cards. ZERO alpha-cutout strips. ZERO blurry textures.
 * Generates ~16,000 genuine individual curved, tapered, clumped 3D hair strands
 * derived from ~210 anatomical guide locks over the exact skull mesh!
 *
 * Outputs:
 *   1. assets/hair_strands.bin        — compact typed binary strand groom (~1.7 MB)
 *      for real-time camera-facing Marschner/Kajiya-Kay strand rendering in Three.js
 *   2. assets/human_male_rigged.glb   — clean PBR-skinned rigged mesh (old hair cards
 *      removed!) with subtle natural hair-root shading painted softly into scalp COLOR_0
 */

import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const IN_GLB = path.join(ROOT, 'assets/.human_male_rigged_skinned.glb');
const OUT_GLB = path.join(ROOT, 'assets/human_male_rigged.glb');
const OUT_BIN = path.join(ROOT, 'assets/hair_strands.bin');

if (!fs.existsSync(IN_GLB)) {
  throw new Error(`Missing clean skinned base GLB: ${IN_GLB}`);
}

// ---------------------------------------------------------------------------
// Deterministic PRNG + Vector Math
// ---------------------------------------------------------------------------
let _seed = 987654321;
function rand() {
  _seed = (_seed + 0x6d2b79f5) >>> 0;
  let t = Math.imul(_seed ^ (_seed >>> 15), 1 | _seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
function rrange(a, b) { return a + (b - a) * rand(); }
function randGauss() {
  // Fast Box-Muller-ish bell curve centered at 0, approx std=0.45
  return (rand() + rand() + rand() + rand() - 2.0) * 0.65;
}
function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
function lerp(a, b, t) { return a + (b - a) * t; }
function smoothRange(e0, e1, x) {
  const t = clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
}

const vAdd = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const vSub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const vScale = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const vDot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const vCross = (a, b) => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
];
const vLen = (a) => Math.hypot(a[0], a[1], a[2]);
const vNorm = (a) => {
  const l = Math.hypot(a[0], a[1], a[2]);
  return l > 1e-8 ? [a[0] / l, a[1] / l, a[2] / l] : [0, 1, 0];
};
const vLerp = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];

// ---------------------------------------------------------------------------
// 1. Load Clean Skinned Base GLB & Extract Skull Surface
// ---------------------------------------------------------------------------
const srcBuf = fs.readFileSync(IN_GLB);
const jsonLen = srcBuf.readUInt32LE(12);
const gltf = JSON.parse(srcBuf.toString('utf8', 20, 20 + jsonLen));
const srcBinStart = 20 + jsonLen + 8;
const srcBinLen = srcBuf.readUInt32LE(20 + jsonLen);
const srcBin = Buffer.from(srcBuf.subarray(srcBinStart, srcBinStart + srcBinLen));

function readAccessor(accIdx) {
  const a = gltf.accessors[accIdx];
  const bv = gltf.bufferViews[a.bufferView];
  const off = (bv.byteOffset || 0) + (a.byteOffset || 0);
  const cc = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[a.type];
  const bsz = (a.componentType === 5126 || a.componentType === 5125) ? 4 : (a.componentType === 5123 ? 2 : 1);
  const raw = srcBin.buffer.slice(srcBin.byteOffset + off, srcBin.byteOffset + off + a.count * cc * bsz);
  if (a.componentType === 5126) return new Float32Array(raw);
  if (a.componentType === 5125) return new Uint32Array(raw);
  if (a.componentType === 5123) return new Uint16Array(raw);
  return new Uint8Array(raw);
}

const bodyPrim = gltf.meshes[0].primitives[0];
const bPos = readAccessor(bodyPrim.attributes.POSITION);
const bNrm = readAccessor(bodyPrim.attributes.NORMAL);
const bCol = readAccessor(bodyPrim.attributes.COLOR_0);
const bIdx = readAccessor(bodyPrim.indices);

const SKULL_CENTER = [0.0, 1.586, 0.036];
const isEarPoint = (x, y, z) => (
  Math.abs(x) > 0.080 && y > 1.525 && y < 1.598 && z > 0.014 && z < 0.052
);

const skullVerts = new Set();
for (let i = 0; i < bIdx.length; i += 3) {
  const a = bIdx[i], b = bIdx[i + 1], c = bIdx[i + 2];
  const cy = (bPos[a * 3 + 1] + bPos[b * 3 + 1] + bPos[c * 3 + 1]) / 3;
  if (cy < 1.475) continue;
  const cx = (bPos[a * 3] + bPos[b * 3] + bPos[c * 3]) / 3;
  const cz = (bPos[a * 3 + 2] + bPos[b * 3 + 2] + bPos[c * 3 + 2]) / 3;
  if (isEarPoint(cx, cy, cz)) continue;
  skullVerts.add(a); skullVerts.add(b); skullVerts.add(c);
}
const skullVertArr = Array.from(skullVerts);

// Fast spatial grid for skull nearest-vertex queries (sub-millisecond!)
const GRID_CELL = 0.025;
const grid = new Map();
const gKey = (ix, iy, iz) => `${ix},${iy},${iz}`;
for (const v of skullVertArr) {
  const ix = Math.floor(bPos[v * 3] / GRID_CELL);
  const iy = Math.floor(bPos[v * 3 + 1] / GRID_CELL);
  const iz = Math.floor(bPos[v * 3 + 2] / GRID_CELL);
  const k = gKey(ix, iy, iz);
  let arr = grid.get(k);
  if (!arr) { arr = []; grid.set(k, arr); }
  arr.push(v);
}

function snapToSkull(pt) {
  const gx = Math.floor(pt[0] / GRID_CELL);
  const gy = Math.floor(pt[1] / GRID_CELL);
  const gz = Math.floor(pt[2] / GRID_CELL);
  let bestD2 = Infinity, bestV = skullVertArr[0];
  for (let dx = -1; dx <= 1; dx++) {
    for (let dy = -1; dy <= 1; dy++) {
      for (let dz = -1; dz <= 1; dz++) {
        const arr = grid.get(gKey(gx + dx, gy + dy, gz + dz));
        if (!arr) continue;
        for (let i = 0; i < arr.length; i++) {
          const v = arr[i];
          const px = pt[0] - bPos[v * 3], py = pt[1] - bPos[v * 3 + 1], pz = pt[2] - bPos[v * 3 + 2];
          const d2 = px * px + py * py + pz * pz;
          if (d2 < bestD2) { bestD2 = d2; bestV = v; }
        }
      }
    }
  }
  if (!Number.isFinite(bestD2)) {
    for (let i = 0; i < skullVertArr.length; i++) {
      const v = skullVertArr[i];
      const px = pt[0] - bPos[v * 3], py = pt[1] - bPos[v * 3 + 1], pz = pt[2] - bPos[v * 3 + 2];
      const d2 = px * px + py * py + pz * pz;
      if (d2 < bestD2) { bestD2 = d2; bestV = v; }
    }
  }
  return {
    p: [bPos[bestV * 3], bPos[bestV * 3 + 1], bPos[bestV * 3 + 2]],
    n: vNorm([bNrm[bestV * 3], bNrm[bestV * 3 + 1], bNrm[bestV * 3 + 2]]),
  };
}

// ---------------------------------------------------------------------------
// 2. Clean Anatomical Male Hairline (Brushed-back/side-swept short crop!)
// ---------------------------------------------------------------------------
function hairlineMinY(x, z) {
  const ax = Math.abs(x);
  const dz = z - SKULL_CENTER[2];
  const ang = Math.atan2(ax, dz); // 0=forehead center, PI/2=ear, PI=nape center

  // Athletic youthful masculine hairline (NO recession AND NOT low bowl-cut — exact sweet spot!)
  // + pure smooth rounded barbershop U-curve across back of neck (zero flat bar or sharp corners!)
  const keys = [
    [0.00, 1.629], // clean athletic center forehead
    [0.18, 1.630], // natural straight front line
    [0.38, 1.632], // FULL youthful temple corners (12 mm fuller than old 1.644 receding M!)
    [0.60, 1.617], // crisp natural vertical temple curve
    [0.88, 1.589],
    [1.16, 1.560], // neat short sideburn
    [1.36, 1.584],
    [1.52, 1.593], // tight clean arch directly over ear top
    [1.68, 1.588], // clean line immediately behind ear
    [1.78, 1.576], // smooth transition into pure rounded nape U-curve
  ];
  let baseY;
  if (ang >= 1.78) {
    const u = clamp((ang - 1.78) / (Math.PI - 1.78), 0, 1);
    baseY = 1.522 + 0.054 * Math.pow(1.0 - u, 3.8);
  } else {
    baseY = keys[keys.length - 1][1];
    for (let i = 0; i < keys.length - 1; i++) {
      const [a0, y0] = keys[i], [a1, y1] = keys[i + 1];
      if (ang >= a0 && ang <= a1) {
        baseY = lerp(y0, y1, smoothRange(a0, a1, ang));
        break;
      }
    }
  }
  // Subtle organic micro-irregularity ONLY on front hairline (breaks up ruler-straight edge!)
  if (ang < 0.85) {
    const frontMask = 1.0 - smoothRange(0.55, 0.85, ang);
    const asym = 0.0010 * Math.sin(x * 38.0 + 0.6);
    const micro = 0.0018 * Math.sin(x * 165.0 + 1.2) + 0.0010 * Math.cos(x * 310.0 - 0.5);
    baseY += (asym + micro) * frontMask;
  }
  return baseY;
}

function hairlineSDF(x, y, z) {
  if (isEarPoint(x, y, z)) return -1.0;
  if (z > 0.132 && y < 1.622) return -1.0;
  return y - hairlineMinY(x, z);
}

// Smooth barber-cut bottom trim specifically on the back of the neck (clean curved neckline!)
function isNapeZone(x, z) {
  const ang = Math.atan2(Math.abs(x), z - SKULL_CENTER[2]);
  return ang > 1.78;
}
function clampToNapeCurve(pt) {
  if (!isNapeZone(pt[0], pt[2])) return false;
  const cutY = hairlineMinY(pt[0], pt[2]);
  if (pt[1] < cutY) {
    pt[1] = cutY;
    return true;
  }
  return false;
}

// ---------------------------------------------------------------------------
// 3. Soft Scalp Hair-Root Shadow into Skin COLOR_0 (keeps REAL skin pores/normals!)
//    This prevents bright bald scalp glowing between real individual hair strands!
// ---------------------------------------------------------------------------
const outCol = Float32Array.from(bCol);
for (let i = 0; i < bPos.length / 3; i++) {
  const x = bPos[i * 3], y = bPos[i * 3 + 1], z = bPos[i * 3 + 2];
  if (y < 1.495) continue;
  const h = hairlineSDF(x, y, z);
  if (h <= -0.008) continue;
  // Softly feather scalp root transition along front forehead (zero hard LEGO wall!),
  // deeper espresso root tint further inside crown/back so zero pale scalp shows through!
  const isForehead = smoothRange(0.055, 0.115, z) * smoothRange(1.595, 1.630, y);
  // Soft organic scalp-to-skin fade matching the sides (zero hard razor border on nape!)
  const mask = smoothRange(-0.002, lerp(0.016, 0.026, isForehead), h);
  const density = mask * lerp(0.46, 0.86, smoothRange(0.0, lerp(0.036, 0.056, isForehead), h));
  const fol = Math.sin(x * 740.0 + Math.cos(z * 660.0) * 2.2) * 0.5 + 0.5;
  const f = clamp(density * (0.82 + 0.18 * fol), 0, 0.90);
  const crownBoost = smoothRange(1.53, 1.65, y) * 0.24 * (1.0 - isForehead * 0.65);
  const fFinal = clamp(f + crownBoost * mask, 0, 0.96);
  outCol[i * 3]     = lerp(outCol[i * 3],     0.018, fFinal);
  outCol[i * 3 + 1] = lerp(outCol[i * 3 + 1], 0.011, fFinal);
  outCol[i * 3 + 2] = lerp(outCol[i * 3 + 2], 0.007, fFinal);
}

// Rewrite clean skinned GLB (replacing COLOR_0 with soft scalp-shadowed version!)
const colBuf = Buffer.from(outCol.buffer);
const newBin = Buffer.from(srcBin);
const colAcc = gltf.accessors[bodyPrim.attributes.COLOR_0];
const colBV = gltf.bufferViews[colAcc.bufferView];
colBuf.copy(newBin, (colBV.byteOffset || 0) + (colAcc.byteOffset || 0));

let jsonBuf = Buffer.from(JSON.stringify(gltf), 'utf8');
const jPad = (4 - (jsonBuf.length % 4)) % 4;
if (jPad) jsonBuf = Buffer.concat([jsonBuf, Buffer.alloc(jPad, 0x20)]);
const bPad = (4 - (newBin.length % 4)) % 4;
const finalBin = bPad ? Buffer.concat([newBin, Buffer.alloc(bPad)]) : newBin;
const totalLen = 12 + 8 + jsonBuf.length + 8 + finalBin.length;
const hdr = Buffer.alloc(12); hdr.writeUInt32LE(0x46546c67, 0); hdr.writeUInt32LE(2, 4); hdr.writeUInt32LE(totalLen, 8);
const jh = Buffer.alloc(8); jh.writeUInt32LE(jsonBuf.length, 0); jh.writeUInt32LE(0x4e4f534a, 4);
const bh = Buffer.alloc(8); bh.writeUInt32LE(finalBin.length, 0); bh.writeUInt32LE(0x004e4942, 4);
fs.writeFileSync(OUT_GLB, Buffer.concat([hdr, jh, jsonBuf, bh, finalBin]));
console.log(`Clean skinned GLB updated (soft scalp root tint, ZERO cards): ${(totalLen / (1024 * 1024)).toFixed(2)} MB`);

// ---------------------------------------------------------------------------
// 4. Anatomical Male Hair Flow Field (Classic Brushed-Back & Side-Swept Quiff!)
//    Forehead cleanly framed — hair sweeps UP, BACK, & subtly to his LEFT (+X)!
//    Sides & back taper seamlessly downward around the ear to the nape!
// ---------------------------------------------------------------------------
const CROWN_WHORL = [0.012, 1.662, -0.025];

function hairFlowDir(p, n) {
  const [x, y, z] = p;
  // Blend weights (ALL smooth — ZERO discontinuous parting lines!)
  // Force entire front forehead & upper temple hairline to sweep WITH the top (never downwards!)
  const wFront = smoothRange(0.045, 0.088, z) * smoothRange(1.596, 1.622, y);
  const wTop = Math.max(
    smoothRange(1.618, 1.662, y) * smoothRange(-0.048, 0.045, z),
    wFront
  );
  const frontLift = smoothRange(0.02, 0.125, z);

  // Classic brushed-back & subtly side-swept top (same smooth direction across whole front!)
  const topDir = vNorm([
    0.46 + 0.16 * frontLift,          // gentle sweep to character's left (+X)
    0.16 + 0.18 * frontLift,          // natural brushed-up lift off forehead!
    -0.86 + 0.12 * (1.0 - frontLift), // graceful continuous sweep backward over crown
  ]);

  // Smooth continuous crown flow (eliminates last upper-back parting slit!)
  const distW = Math.hypot(p[0] - CROWN_WHORL[0], p[1] - CROWN_WHORL[1], p[2] - CROWN_WHORL[2]);
  const fromW = distW > 0.004 ? vNorm(vSub(p, CROWN_WHORL)) : [0.16, -0.45, -0.88];
  const swirl = vNorm(vCross([0, 1, 0], fromW));
  const backSwept = vNorm([0.12, -0.46, -0.88]);
  const crownDir = vNorm(vAdd(vAdd(vScale(fromW, 0.12), vScale(swirl, 0.26)), vScale(backSwept, 0.88)));

  // Sides & nape falling smoothly down with natural gravity hug (zero pull on front forehead!)
  const sideDir = vNorm([
    x >= 0 ? -0.06 : 0.06,
    -0.96,
    z > 0.045 ? -0.22 : -0.14,
  ]);

  const wCrown = smoothRange(1.595, 1.658, y) * (1.0 - wTop * 0.92);
  const wSide = Math.max(0.02, (1.0 - Math.max(wTop, wCrown)) * (1.0 - wFront * 0.96));

  let dir = vAdd(vAdd(vScale(topDir, wTop), vScale(crownDir, wCrown)), vScale(sideDir, wSide));
  // Keep mostly tangent to skull so hair drapes naturally instead of puffing out!
  const tangKeep = lerp(0.94, 0.62, wTop * frontLift);
  dir = vSub(dir, vScale(n, vDot(dir, n) * tangKeep));
  return vNorm(dir);
}

// Anatomical haircut length map (lush tapered fade on sides/nape, fuller top!)
function hairLengthAt(p) {
  const [x, y, z] = p;
  const h = hairlineSDF(x, y, z);
  const isTop = smoothRange(1.615, 1.668, y) * smoothRange(-0.045, 0.075, z);
  const isFront = smoothRange(0.03, 0.125, z) * isTop;
  const fadeEdge = smoothRange(0.0, 0.036, h);
  const sideLen = lerp(0.014, 0.028, fadeEdge);
  const topLen = lerp(0.038, 0.056, isFront) * lerp(0.78, 1.0, fadeEdge);
  return lerp(sideLen, topLen, isTop);
}

// ---------------------------------------------------------------------------
// 5. Generate Sculpted Anatomical Guide Curves (PTS = 12 smooth splines!)
//    Uses SMOOTH radial surface offset + Laplacian curve smoothing so ZERO
//    strands ever kink, bend 90°, zig-zag, or poke sideways like spikes!
// ---------------------------------------------------------------------------
const PTS = 12;

function smoothCurve(pts, rootNormal, iters = 3) {
  const n = pts.length;
  const cur = pts.map((p) => [p[0], p[1], p[2]]);
  for (let it = 0; it < iters; it++) {
    const next = cur.map((p) => [p[0], p[1], p[2]]);
    for (let i = 1; i < n - 1; i++) {
      // Laplacian smooth (preserves endpoints, removes ALL sharp bends/kinks!)
      next[i][0] = cur[i][0] * 0.44 + (cur[i - 1][0] + cur[i + 1][0]) * 0.28;
      next[i][1] = cur[i][1] * 0.44 + (cur[i - 1][1] + cur[i + 1][1]) * 0.28;
      next[i][2] = cur[i][2] * 0.44 + (cur[i - 1][2] + cur[i + 1][2]) * 0.28;
    }
    for (let i = 1; i < n - 1; i++) cur[i] = next[i];
  }
  // Gentle continuous collision guard (smooth ramp from root 0.35mm -> mid 2.4mm!)
  for (let i = 1; i < n; i++) {
    const t = i / (n - 1);
    const sp = cur[i];
    if (Math.abs(sp[0]) > 0.079 && sp[1] > 1.524 && sp[1] < 1.599 && sp[2] > 0.014 && sp[2] < 0.052) {
      sp[1] = 1.600;
    }
    const chk = snapToSkull(sp);
    const sn = vNorm(vSub(sp, SKULL_CENTER));
    const minClear = 0.0005 + Math.min(1, t * 2.4) * 0.0020;
    const d = vDot(vSub(sp, chk.p), sn);
    if (d < minClear) {
      const push = minClear - d;
      sp[0] += sn[0] * push; sp[1] += sn[1] * push; sp[2] += sn[2] * push;
    }
  }
  return cur;
}

function buildGuideCurve(rootPt, lenMul = 1.0) {
  const s0 = snapToSkull(rootPt);
  let pts = [vAdd(s0.p, vScale(s0.n, 0.0004))];
  const totalLen = hairLengthAt(s0.p) * lenMul;
  const step = totalLen / (PTS - 1);
  let curP = pts[0];
  let curDir = hairFlowDir(s0.p, s0.n);

  const isTopFront = smoothRange(1.622, 1.668, s0.p[1]) * smoothRange(0.0, 0.12, s0.p[2]);
  const archLift = lerp(0.0044, 0.013, isTopFront);
  const gravitySag = lerp(0.0012, 0.0036, isTopFront);

  for (let i = 1; i < PTS; i++) {
    const t = i / (PTS - 1);
    const localN = vNorm(vSub(curP, SKULL_CENTER));
    const nextDir = vNorm(vLerp(curDir, hairFlowDir(curP, localN), 0.24));
    let np = vAdd(curP, vScale(nextDir, step));

    // Smooth continuous outward clearance ramp (no abrupt jump at i=1!)
    const chk = snapToSkull(np);
    const smoothN = vNorm(vSub(np, SKULL_CENTER));
    const minOut = 0.0005 + Math.pow(Math.min(1, t * 1.8), 0.9) * 0.0022 + Math.sin(t * Math.PI * 0.92) * archLift;
    const distOut = vDot(vSub(np, chk.p), smoothN);
    if (distOut < minOut) {
      np = vAdd(np, vScale(smoothN, minOut - distOut));
    }
    if (isTopFront > 0.35) {
      np[1] -= Math.pow(t, 2.0) * gravitySag;
    } else {
      const desired = 0.0007 + Math.sin(t * Math.PI * 0.88) * 0.0046;
      const curOff = vDot(vSub(np, chk.p), smoothN);
      np = vAdd(np, vScale(smoothN, (desired - curOff) * 0.55));
    }

    if (Math.abs(np[0]) > 0.078 && np[1] > 1.524 && np[1] < 1.599 && np[2] > 0.014 && np[2] < 0.052) {
      np[1] = 1.600;
    }
    clampToNapeCurve(np);
    pts.push(np);
    curP = np;
    curDir = nextDir;
  }
  pts = smoothCurve(pts, s0.n, 5);
  return { pts, root: s0.p, rootN: s0.n, totalLen, isTopFront };
}

// Stratified Poisson-like sampling over the entire scalp
function sampleScalp(count, minDistStart = 0.011, filterFn = () => true) {
  const cands = [];
  for (const v of skullVertArr) {
    const x = bPos[v * 3], y = bPos[v * 3 + 1], z = bPos[v * 3 + 2];
    if (hairlineSDF(x, y, z) < 0.0005) continue;
    if (filterFn(x, y, z)) cands.push([x, y, z]);
  }
  for (let i = cands.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [cands[i], cands[j]] = [cands[j], cands[i]];
  }
  const picked = [];
  for (const md of [minDistStart, minDistStart * 0.72, minDistStart * 0.48, 0.003]) {
    const md2 = md * md;
    for (const c of cands) {
      if (picked.length >= count) return picked;
      let ok = true;
      for (const p of picked) {
        const dx = c[0] - p[0], dy = c[1] - p[1], dz = c[2] - p[2];
        if (dx * dx + dy * dy + dz * dz < md2) { ok = false; break; }
      }
      if (ok) picked.push(c);
    }
  }
  return picked;
}

const guides = [];
// Main even coverage guides across ENTIRE scalp (dense back/sides + top!)
for (const r of sampleScalp(290, 0.010)) {
  guides.push(buildGuideCurve(r, rrange(0.92, 1.12)));
}
// Extra density guides along front hairline, top, & crown
for (const r of sampleScalp(70, 0.009, (x, y, z) => y > 1.615 && z > -0.02)) {
  guides.push(buildGuideCurve(r, rrange(0.95, 1.18)));
}
// Extra seamless coverage guides on back occipital & crown whorl (zero peeking scalp!)
for (const r of sampleScalp(70, 0.008, (x, y, z) => z < 0.020 && y < 1.640)) {
  guides.push(buildGuideCurve(r, rrange(0.95, 1.18)));
}
for (const r of sampleScalp(55, 0.007, (x, y, z) => y > 1.595 && y < 1.678 && z > -0.068 && z < 0.020)) {
  guides.push(buildGuideCurve(r, rrange(1.12, 1.32)));
}
for (const r of sampleScalp(60, 0.006, (x, y, z) => x > -0.045 && x < 0.060 && y > 1.590 && y < 1.678 && z > -0.078 && z < 0.010)) {
  guides.push(buildGuideCurve(r, rrange(1.22, 1.44)));
}
// Extra lush seamless coverage guides on back occipital & behind both ears (zero bald slits!)
for (const r of sampleScalp(75, 0.007, (x, y, z) => z < 0.020 && y < 1.650 && y > 1.525)) {
  guides.push(buildGuideCurve(r, rrange(1.02, 1.24)));
}
for (const r of sampleScalp(36, 0.006, (x, y, z) => Math.abs(x) > 0.052 && y > 1.535 && y < 1.622 && z > -0.040 && z < 0.045)) {
  guides.push(buildGuideCurve(r, rrange(0.88, 1.12)));
}
// Extra density guides filling BOTH temple corners (slightly recessed 3mm behind edge for feathery finish!)
for (const r of sampleScalp(52, 0.007, (x, y, z) => z > 0.050 && y > 1.618 && y < 1.654 && hairlineSDF(x, y, z) > 0.003)) {
  guides.push(buildGuideCurve(r, rrange(0.95, 1.18)));
}
// Extra density guides along back nape rim so the curved bottom cut looks lush & barber-sharp!
for (const r of sampleScalp(56, 0.007, (x, y, z) => isNapeZone(x, z) && y > 1.525 && y < 1.572)) {
  guides.push(buildGuideCurve(r, rrange(0.75, 0.95)));
}
// Neat tight ear-arch blend guides
for (const r of sampleScalp(24, 0.007, (x, y, z) => Math.abs(x) > 0.058 && y > 1.580 && y < 1.622 && z > 0.010 && z < 0.072)) {
  guides.push(buildGuideCurve(r, rrange(0.75, 0.96)));
}
console.log(`Built ${guides.length} anatomical guide locks`);

// ---------------------------------------------------------------------------
// 6. Spawn ~18,000 REAL Clumped, Tapered, Wavy Individual 3D Hair Strands!
// ---------------------------------------------------------------------------
// Rich natural dark-brown melanin strand palette (sRGB 0..255)
const strandPalette = [
  [30, 20, 14],   // deep espresso
  [44, 29, 20],   // dark brown
  [60, 40, 27],   // natural chestnut-brown
  [79, 53, 35],   // warm walnut
  [102, 69, 44],  // sunlit golden-brown highlight strand
];

const strandsPos = [];   // flat Float32
const strandsCol = [];   // flat Uint8 RGB
const strandsMeta = [];  // flat Uint8 [width, ao, shift, alpha]
let strandCount = 0;

function spawnChildStrands(guide, count, isFlyawayBand = false) {
  const { pts: gPts, root, rootN, isTopFront } = guide;
  // Build local root tangent basis for circular disc root scatter
  const t0 = vNorm(vSub(gPts[1], gPts[0]));
  const b1 = vNorm(vCross(t0, rootN));
  const b2 = vNorm(vCross(rootN, b1));
  const rootSpread = isTopFront > 0.4 ? 0.0095 : 0.0085;
  const lockColorBias = rrange(-0.12, 0.14);

  for (let s = 0; s < count; s++) {
    const isFly = isFlyawayBand || rand() < 0.032;
    // Scatter root on actual skull surface inside clump disc
    const ang = rand() * Math.PI * 2;
    const rad = Math.sqrt(rand()) * rootSpread;
    const rawRoot = vAdd(root, vAdd(vScale(b1, Math.cos(ang) * rad), vScale(b2, Math.sin(ang) * rad)));
    const rs = snapToSkull(rawRoot);
    const hEdge = hairlineSDF(rs.p[0], rs.p[1], rs.p[2]);
    if (hEdge < -0.0010) continue;
    // Organic feather fade on the very front 10 mm forehead edge (no stamped solid cliff!)
    if (!isFlyawayBand && rs.p[2] > 0.070 && rs.p[1] > 1.605 && hEdge < 0.011) {
      const keepProb = smoothRange(0.0, 0.011, hEdge) * 0.82 + 0.18;
      if (rand() > keepProb) continue;
    }

    // Clump parameters (silky natural locks converging smoothly toward fine tips!)
    const clumpStrength = isFly ? rrange(0.28, 0.56) : rrange(0.52, 0.84);
    const lenScale = isFly ? rrange(0.55, 0.88) : rrange(0.68, 1.12);
    const waveAmp = isFly ? rrange(0.00015, 0.00055) : rrange(0.0002, 0.00075);
    const waveFreq = rrange(0.75, 1.35) * Math.PI;
    const wavePhase = rrange(0, Math.PI * 2);
    const flyLift = isFly ? rrange(0.0, 0.00035) : 0.0;
    const rootOff = vSub(rs.p, gPts[0]);

    // Natural strand color variation (rich dark espresso to warm chestnut, zero grey flashes!)
    const pi = Math.min(strandPalette.length - 1, Math.floor(Math.pow(rand(), 1.65) * strandPalette.length));
    const baseC = strandPalette[pi];
    const jitter = clamp(rrange(0.84, 1.18) + lockColorBias * 0.7, 0.68, 1.28);
    strandsCol.push(
      clamp(Math.round(baseC[0] * jitter), 12, 195),
      clamp(Math.round(baseC[1] * jitter), 8, 150),
      clamp(Math.round(baseC[2] * jitter), 5, 112)
    );

    // Fine realistic hair fiber weight (0.14 - 0.30 mm radius tapering to razor-fine tip!)
    const wNorm = clamp(isFly ? rrange(0.22, 0.42) : rrange(0.40, 0.86), 0.1, 1.0);
    // Hair AO (deeper near scalp, brighter on outer lifted layers)
    const aoNorm = clamp(isFly ? rrange(0.82, 0.98) : rrange(0.58, 1.0), 0.35, 1.0);
    const shiftNorm = rand();
    strandsMeta.push(
      Math.round(wNorm * 255),
      Math.round(aoNorm * 255),
      Math.round(shiftNorm * 255),
      isFly ? 210 : 255
    );

    // Generate smooth 12-point 3D strand curve, then Laplacian-smooth to remove ALL kinks!
    let rawPts = [];
    for (let i = 0; i < PTS; i++) {
      const t = i / (PTS - 1);
      const gt = clamp(t * lenScale, 0, 1) * (PTS - 1);
      const gi = Math.min(PTS - 2, Math.floor(gt));
      const gf = gt - gi;
      const gp = vLerp(gPts[gi], gPts[gi + 1], gf);

      const spreadFactor = lerp(1.0, 1.0 - clumpStrength, Math.pow(t, 0.85));
      const wEnv = Math.sin(t * Math.PI);
      const wave = Math.sin(t * waveFreq + wavePhase) * waveAmp * wEnv;
      const wSide = Math.cos(t * waveFreq * 0.78 + wavePhase * 1.2) * waveAmp * 0.55 * wEnv;

      let sp = vAdd(gp, vScale(rootOff, spreadFactor));
      sp = vAdd(sp, vAdd(vScale(b1, wave), vScale(b2, wSide)));
      sp = vAdd(sp, vScale(rs.n, flyLift * Math.sin(t * Math.PI * 0.8)));

      if (i === 0) {
        sp = vAdd(rs.p, vScale(rs.n, 0.0003));
      }
      rawPts.push(sp);
    }
    // Guarantee clean monotonicity along curve (no hairpin flip-backs inside skull!)
    rawPts = smoothCurve(rawPts, rs.n, 4);
    // Crisp barber-cut curved neckline across back of neck (ZERO ragged strands hanging low!)
    for (let i = 1; i < PTS; i++) {
      if (isNapeZone(rawPts[i][0], rawPts[i][2])) {
        // Natural feathered nape curve matching the sides (gentle soft pull, ±4 mm tip scatter — zero hard border!)
        const microErr = (rand() - 0.5) * 0.0076;
        const cutY = hairlineMinY(rawPts[i][0], rawPts[i][2]) + microErr;
        if (rawPts[i][1] < cutY) {
          const skC = snapToSkull([rawPts[i][0], cutY, rawPts[i][2]]);
          const t = i / (PTS - 1);
          const taper = lerp(0.0014, 0.0003, smoothRange(0.4, 1.0, t));
          rawPts[i][1] = lerp(rawPts[i][1], cutY, 0.52);
          // Gently keep overhanging tips close to neck surface like natural side hair
          rawPts[i][0] = lerp(rawPts[i][0], skC.p[0] + skC.n[0] * taper, 0.45);
          rawPts[i][2] = lerp(rawPts[i][2], skC.p[2] + skC.n[2] * taper, 0.45);
        }
      }
    }
    for (let i = 0; i < PTS; i++) {
      strandsPos.push(rawPts[i][0], rawPts[i][1], rawPts[i][2]);
    }
    strandCount++;
  }
}

// Populate dense real individual hair strands across every lock!
for (const g of guides) {
  const perLock = g.isTopFront > 0.35 ? 58 : 54;
  spawnChildStrands(g, perLock, false);
}

// Soft, delicate irregular baby hairsfeathering the entire forehead & temple hairline!
for (let i = 0; i < 640; i++) {
  const x = rrange(-0.070, 0.070);
  const z = 0.125 - smoothRange(0.025, 0.074, Math.abs(x)) * 0.052 + rrange(-0.004, 0.004);
  const y = hairlineMinY(x, z) + rrange(-0.0045, 0.0055);
  const rs = snapToSkull([x, y, z]);
  if (isEarPoint(rs.p[0], rs.p[1], rs.p[2])) continue;
  const g = buildGuideCurve(rs.p, rrange(0.28, 0.62));
  spawnChildStrands(g, 1, true);
}

console.log(`Generated ${strandCount.toLocaleString()} REAL individual 3D hair strands (${(strandCount * (PTS - 1)).toLocaleString()} curved segments)`);

// ---------------------------------------------------------------------------
// 7. Pack Compact Binary Groom File: assets/hair_strands.bin
//    Header (16B): uint32 magic('HST1'=0x31545348), strandCount, PTS, flags
//    Body:
//      positions: Float32Array[strandCount * PTS * 3]
//      colors:    Uint8Array[strandCount * 3]
//      meta:      Uint8Array[strandCount * 4]
// ---------------------------------------------------------------------------
const header = new Uint32Array([0x31545348, strandCount, PTS, 0]);
const posBuf = Buffer.from(new Float32Array(strandsPos).buffer);
const colBin = Buffer.from(new Uint8Array(strandsCol).buffer);
const metaBuf = Buffer.from(new Uint8Array(strandsMeta).buffer);
const outBin = Buffer.concat([Buffer.from(header.buffer), posBuf, colBin, metaBuf]);
fs.writeFileSync(OUT_BIN, outBin);
console.log(`Saved ${OUT_BIN} (${(outBin.length / (1024 * 1024)).toFixed(2)} MB)`);
