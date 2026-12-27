/**
 * Realistic Real-Time Male Hair Card & Hair Cap Pipeline — Iteration 2
 *
 * Hairstyle: Clean Modern Short Textured Taper (short tapered sides & nape,
 * natural ear clearance, continuous crown swirl with ZERO parting crack,
 * softly textured forward-and-side-swept top crop, feathered natural hairline).
 */

import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const TEX_DIR = path.join(ROOT, 'assets/textures');
const IN_GLB = path.join(ROOT, 'assets/.human_male_rigged_skinned.glb');
const OUT_GLB = path.join(ROOT, 'assets/human_male_rigged.glb');

fs.mkdirSync(TEX_DIR, { recursive: true });
if (!fs.existsSync(IN_GLB)) fs.copyFileSync(OUT_GLB, IN_GLB);

// ---------------------------------------------------------------------------
// Seeded PRNG + Math Helpers
// ---------------------------------------------------------------------------
let _seed = 20261228;
function rand() {
  _seed = (_seed + 0x6d2b79f5) >>> 0;
  let t = Math.imul(_seed ^ (_seed >>> 15), 1 | _seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
function rrange(a, b) { return a + (b - a) * rand(); }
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
// PNG Encoder
// ---------------------------------------------------------------------------
const CRC_TABLE = new Uint32Array(256);
for (let n = 0; n < 256; n++) {
  let c = n;
  for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
  CRC_TABLE[n] = c >>> 0;
}
function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function pngChunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length, 0);
  const body = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body), 0);
  return Buffer.concat([len, body, crc]);
}
function encodePNG(w, h, data, channels = 4) {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8;
  ihdr[9] = channels === 4 ? 6 : 2;
  const stride = w * channels + 1;
  const raw = Buffer.alloc(h * stride);
  for (let y = 0; y < h; y++) {
    raw[y * stride] = 0;
    raw.set(data.subarray(y * w * channels, (y + 1) * w * channels), y * stride + 1);
  }
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    pngChunk('IHDR', ihdr),
    pngChunk('IDAT', zlib.deflateSync(raw, { level: 6 })),
    pngChunk('IEND', Buffer.alloc(0)),
  ]);
}

// ---------------------------------------------------------------------------
// 1. Procedural 1024x1024 Hair Strand Atlas (6 clean, non-pinching strips!)
// ---------------------------------------------------------------------------
function generateHairAtlas() {
  const W = 1024, H = 1024;
  const cols = 6;
  const colW = W / cols;

  const rgbR = new Float32Array(W * H).fill(0.11);
  const rgbG = new Float32Array(W * H).fill(0.075);
  const rgbB = new Float32Array(W * H).fill(0.052);
  const alpha = new Float32Array(W * H);
  const depth = new Float32Array(W * H);
  const nrmX = new Float32Array(W * H);
  const nrmY = new Float32Array(W * H);
  const rough = new Float32Array(W * H).fill(0.42);

  // Rich natural dark-chestnut espresso palette
  const palette = [
    [0.095, 0.064, 0.045], // deep espresso
    [0.145, 0.098, 0.068], // natural dark brown
    [0.205, 0.138, 0.093], // walnut brown
    [0.275, 0.186, 0.124], // warm chestnut
    [0.345, 0.236, 0.158], // sunlit strand glint
  ];

  // Note: fixed Col 4 pinch (clump reduced from 0.58 -> 0.24, taper 0.62 -> 0.42)
  const stripSpecs = [
    { count: 320, widthMin: 1.6, widthMax: 3.3, spread: 0.94, wave: 3.5,  taper: 0.14, lenMin: 0.78, lenMax: 0.99, clump: 0.08 }, // 0: ultra-dense base
    { count: 310, widthMin: 1.6, widthMax: 3.2, spread: 0.92, wave: 4.5,  taper: 0.18, lenMin: 0.74, lenMax: 0.99, clump: 0.12 }, // 1: dense base
    { count: 230, widthMin: 1.5, widthMax: 2.9, spread: 0.88, wave: 6.5,  taper: 0.26, lenMin: 0.68, lenMax: 0.98, clump: 0.16 }, // 2: medium clump A
    { count: 210, widthMin: 1.4, widthMax: 2.8, spread: 0.84, wave: 7.5,  taper: 0.30, lenMin: 0.64, lenMax: 0.98, clump: 0.20 }, // 3: medium clump B
    { count: 155, widthMin: 1.4, widthMax: 2.7, spread: 0.80, wave: 6.0,  taper: 0.42, lenMin: 0.60, lenMax: 0.98, clump: 0.24 }, // 4: tapered lock (fixed!)
    { count: 85,  widthMin: 1.2, widthMax: 2.4, spread: 0.84, wave: 9.0,  taper: 0.34, lenMin: 0.52, lenMax: 0.97, clump: 0.18 }, // 5: wispy flyaways
  ];

  for (let c = 0; c < cols; c++) {
    const spec = stripSpecs[c];
    const xStart = c * colW;
    const xCenter = xStart + colW * 0.5;
    const halfUsable = colW * 0.45 * spec.spread;

    for (let s = 0; s < spec.count; s++) {
      const uRand = (rand() + rand()) * 0.5 * 2 - 1;
      const baseX = xCenter + uRand * halfUsable;
      const tipShift = (rand() - 0.5) * 10.0 - uRand * halfUsable * spec.clump;
      const waveAmp = rrange(-spec.wave, spec.wave);
      const waveFreq = rrange(0.65, 1.7) * Math.PI;
      const wavePhase = rrange(0, Math.PI * 2);
      const strandLen = rrange(spec.lenMin, spec.lenMax);
      const rootW = rrange(spec.widthMin, spec.widthMax);
      const startY = c === 5 ? rrange(0.0, 0.08) : rrange(0.0, 0.03);
      const endY = Math.min(0.992, startY + strandLen);
      const strandDepth = rrange(0.15, 1.0);
      const pi = Math.min(palette.length - 1, Math.floor(Math.pow(rand(), 1.45) * palette.length));
      const baseCol = palette[pi];
      const jitter = rrange(0.80, 1.22);
      const rVar = rrange(-0.025, 0.04);
      const strandRough = clamp(0.36 + rand() * 0.22, 0.30, 0.58);

      const y0 = Math.floor(startY * (H - 1));
      const y1 = Math.ceil(endY * (H - 1));
      let prevX = baseX;

      for (let py = y0; py <= y1; py++) {
        const t = clamp((py / (H - 1) - startY) / Math.max(0.01, endY - startY), 0, 1);
        const cx =
          baseX +
          tipShift * Math.pow(t, 1.4) -
          uRand * halfUsable * spec.taper * Math.pow(t, 1.7) +
          Math.sin(t * waveFreq + wavePhase) * waveAmp * Math.sin(t * Math.PI);

        // Keep root FULL width for clean blending into hair cap, softly taper tip
        const tipFade = Math.pow(clamp(1.0 - t, 0, 1), 0.65);
        const halfW = Math.max(0.65, rootW * (0.34 + 0.66 * tipFade));
        const slopeX = py === y0 ? 0 : (cx - prevX);
        prevX = cx;

        const rootTipShade = lerp(0.58, 1.15, smoothRange(0.0, 0.62, t)) * lerp(1.0, 0.92, smoothRange(0.84, 1.0, t));
        const sr = clamp((baseCol[0] + rVar * 0.5) * jitter * rootTipShade, 0.03, 0.72);
        const sg = clamp((baseCol[1] + rVar * 0.35) * jitter * rootTipShade, 0.02, 0.58);
        const sb = clamp((baseCol[2] + rVar * 0.25) * jitter * rootTipShade, 0.015, 0.44);

        const ixMin = Math.max(Math.floor(xStart + 2), Math.floor(cx - halfW - 1.2));
        const ixMax = Math.min(Math.floor(xStart + colW - 3), Math.ceil(cx + halfW + 1.2));

        for (let px = ixMin; px <= ixMax; px++) {
          const dx = px - cx;
          const nd = Math.abs(dx) / halfW;
          if (nd >= 1.35) continue;
          const cov = clamp(1.30 - nd * 1.02, 0, 1) * smoothRange(1.0, 0.88, t);
          if (cov <= 0.02) continue;
          const k = py * W + px;
          const zVal = strandDepth * (1.0 - nd * 0.20);
          const aOld = alpha[k];
          if (zVal >= depth[k] - 0.14 || aOld < 0.25) {
            const wb = aOld < 0.05 ? 1.0 : clamp(cov * (zVal >= depth[k] ? 0.92 : 0.45), 0, 1);
            rgbR[k] = lerp(rgbR[k], sr, wb);
            rgbG[k] = lerp(rgbG[k], sg, wb);
            rgbB[k] = lerp(rgbB[k], sb, wb);
            const tubeX = clamp(dx / halfW, -1, 1);
            nrmX[k] = lerp(nrmX[k], tubeX * 0.68, wb);
            nrmY[k] = lerp(nrmY[k], clamp(-slopeX * 0.14, -0.25, 0.25), wb);
            rough[k] = lerp(rough[k], strandRough, wb);
            depth[k] = Math.max(depth[k], zVal);
          }
          alpha[k] = Math.max(aOld, cov);
        }
      }
    }
  }

  // RGB dilation (3 passes) -> ZERO white/black mipmap fringes
  for (let pass = 0; pass < 3; pass++) {
    const tR = Float32Array.from(rgbR), tG = Float32Array.from(rgbG), tB = Float32Array.from(rgbB), tA = Float32Array.from(alpha);
    for (let y = 1; y < H - 1; y++) {
      for (let x = 1; x < W - 1; x++) {
        const k = y * W + x;
        if (tA[k] > 0.18) continue;
        let sr = 0, sg = 0, sb = 0, sc = 0;
        for (const n of [k - 1, k + 1, k - W, k + W]) {
          if (tA[n] > 0.18) { sr += tR[n]; sg += tG[n]; sb += tB[n]; sc++; }
        }
        if (sc > 0) { rgbR[k] = sr / sc; rgbG[k] = sg / sc; rgbB[k] = sb / sc; }
      }
    }
  }

  const rgba = new Uint8Array(W * H * 4);
  const nrm = new Uint8Array(W * H * 3);
  const rgh = new Uint8Array(W * H * 3);
  for (let i = 0; i < W * H; i++) {
    rgba[i * 4]     = clamp(Math.round(rgbR[i] * 255), 0, 255);
    rgba[i * 4 + 1] = clamp(Math.round(rgbG[i] * 255), 0, 255);
    rgba[i * 4 + 2] = clamp(Math.round(rgbB[i] * 255), 0, 255);
    rgba[i * 4 + 3] = clamp(Math.round(clamp(alpha[i], 0, 1) * 255), 0, 255);

    const nx = nrmX[i], ny = nrmY[i], nz = Math.sqrt(Math.max(0.05, 1.0 - nx * nx - ny * ny));
    nrm[i * 3]     = clamp(Math.round((nx * 0.5 + 0.5) * 255), 0, 255);
    nrm[i * 3 + 1] = clamp(Math.round((ny * 0.5 + 0.5) * 255), 0, 255);
    nrm[i * 3 + 2] = clamp(Math.round((nz * 0.5 + 0.5) * 255), 0, 255);

    rgh[i * 3] = 255;
    rgh[i * 3 + 1] = clamp(Math.round(rough[i] * 255), 0, 255);
    rgh[i * 3 + 2] = 0;
  }

  return {
    atlasPNG: encodePNG(W, H, rgba, 4),
    normalPNG: encodePNG(W, H, nrm, 3),
    roughPNG: encodePNG(W, H, rgh, 3),
  };
}

// Rich espresso-brown buzz/follicle scalp cap texture (matches card roots seamlessly!)
function generateHairCapTexture() {
  const S = 512;
  const rgba = new Uint8Array(S * S * 4);
  for (let y = 0; y < S; y++) {
    for (let x = 0; x < S; x++) {
      const h1 = Math.sin(x * 1.15 + Math.sin(y * 0.06) * 2.5) * 0.5 + 0.5;
      const h2 = Math.sin(x * 2.4 + y * 0.14) * 0.5 + 0.5;
      const n = ((Math.sin(x * 12.9898 + y * 78.233) * 43758.5453) % 1 + 1) % 1;
      const tone = 0.78 + 0.22 * h1 + 0.12 * h2 + 0.08 * (n - 0.5);
      const k = (y * S + x) * 4;
      rgba[k]     = clamp(Math.round(42 * tone), 0, 255);
      rgba[k + 1] = clamp(Math.round(28 * tone), 0, 255);
      rgba[k + 2] = clamp(Math.round(20 * tone), 0, 255);
      rgba[k + 3] = 255;
    }
  }
  return encodePNG(S, S, rgba, 4);
}

console.log('Generating refined hair strand atlas & scalp cap textures...');
const { atlasPNG, normalPNG, roughPNG } = generateHairAtlas();
const capPNG = generateHairCapTexture();
fs.writeFileSync(path.join(TEX_DIR, 'hair_atlas_rgba.png'), atlasPNG);
fs.writeFileSync(path.join(TEX_DIR, 'hair_normal.png'), normalPNG);
fs.writeFileSync(path.join(TEX_DIR, 'hair_roughness.png'), roughPNG);
fs.writeFileSync(path.join(TEX_DIR, 'hair_cap_rgba.png'), capPNG);

// ---------------------------------------------------------------------------
// 2. Load Base Skinned GLB & Extract Skull Triangles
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

const joints = gltf.skins[0].joints.map((j) => gltf.nodes[j].name);
const HEAD_JNT = joints.indexOf('head');
const NECK_JNT = joints.indexOf('neck');
const bodyPrim = gltf.meshes[0].primitives[0];
const bPos = readAccessor(bodyPrim.attributes.POSITION);
const bNrm = readAccessor(bodyPrim.attributes.NORMAL);
const bIdx = readAccessor(bodyPrim.indices);
const jntIsU16 = gltf.accessors[bodyPrim.attributes.JOINTS_0].componentType === 5123;

const SKULL_CENTER = [0.0, 1.586, 0.036];
const isEarPoint = (x, y, z) => (
  Math.abs(x) > 0.080 && y > 1.525 && y < 1.598 && z > 0.014 && z < 0.052
);

const skullTris = [];
const skullVerts = new Set();
for (let i = 0; i < bIdx.length; i += 3) {
  const a = bIdx[i], b = bIdx[i + 1], c = bIdx[i + 2];
  const cy = (bPos[a * 3 + 1] + bPos[b * 3 + 1] + bPos[c * 3 + 1]) / 3;
  if (cy < 1.468) continue;
  const cx = (bPos[a * 3] + bPos[b * 3] + bPos[c * 3]) / 3;
  const cz = (bPos[a * 3 + 2] + bPos[b * 3 + 2] + bPos[c * 3 + 2]) / 3;
  if (isEarPoint(cx, cy, cz)) continue;
  skullTris.push([a, b, c]);
  skullVerts.add(a); skullVerts.add(b); skullVerts.add(c);
}
const skullVertArr = Array.from(skullVerts);

function snapToSkull(pt) {
  let bestD2 = Infinity;
  let bestV = skullVertArr[0];
  for (let i = 0; i < skullVertArr.length; i++) {
    const v = skullVertArr[i];
    const dx = pt[0] - bPos[v * 3];
    const dy = pt[1] - bPos[v * 3 + 1];
    const dz = pt[2] - bPos[v * 3 + 2];
    const d2 = dx * dx + dy * dy + dz * dz;
    if (d2 < bestD2) { bestD2 = d2; bestV = v; }
  }
  return {
    p: [bPos[bestV * 3], bPos[bestV * 3 + 1], bPos[bestV * 3 + 2]],
    n: vNorm([bNrm[bestV * 3], bNrm[bestV * 3 + 1], bNrm[bestV * 3 + 2]]),
  };
}

function skullVolumeNormal(p) {
  return vNorm([
    (p[0] - SKULL_CENTER[0]) / 0.082,
    (p[1] - (SKULL_CENTER[1] + 0.006)) / 0.110,
    (p[2] - SKULL_CENTER[2]) / 0.096,
  ]);
}

// ---------------------------------------------------------------------------
// 3. SMOOTH, CONTINUOUS Male Hairline Curve (ZERO discontinuities or bald bands!)
//    Parameterize cleanly around the head using azimuth angle from back (-Z=0)
//    to front (+Z=PI)!!
// ---------------------------------------------------------------------------
function hairlineMinY(x, z) {
  const ax = Math.abs(x);
  // Azimuth around skull vertical axis: 0 = front (+Z), PI/2 = ear/side (+X), PI = back (-Z)
  const dz = z - SKULL_CENTER[2];
  const ang = Math.atan2(ax, dz); // 0 = exact forehead center, ~1.57 = ear, PI = exact back nape

  // Smooth anatomical control curve (radians -> minimum Y height):
  //   Front forehead (0.00): 1.638
  //   Soft M corner  (0.42): 1.644
  //   Temple sweep   (0.75): 1.615
  //   Front-of-ear / sideburn (1.12): 1.560
  //   Ear helix arch (1.52): 1.628  <-- cleanly clears top of ear (1.6266)!
  //   Behind ear     (1.90): 1.552
  //   Nape edge      (2.45): 1.520
  //   Nape center    (3.14): 1.502
  const keys = [
    [0.00, 1.644],
    [0.36, 1.647],
    [0.64, 1.626],
    [0.95, 1.590],
    [1.16, 1.564], // clean sideburn tapering right in front of ear
    [1.36, 1.588], // hugs tightly in front of ear root!
    [1.52, 1.598], // tight natural arch directly above ear helix (ZERO bald slit!)
    [1.66, 1.596],
    [1.82, 1.572], // sweeps seamlessly behind ear!
    [2.02, 1.544], // behind-ear neckline
    [2.48, 1.522],
    [3.15, 1.508],
  ];

  let baseY = keys[keys.length - 1][1];
  for (let i = 0; i < keys.length - 1; i++) {
    const [a0, y0] = keys[i];
    const [a1, y1] = keys[i + 1];
    if (ang >= a0 && ang <= a1) {
      const t = smoothRange(a0, a1, ang);
      baseY = lerp(y0, y1, t);
      break;
    }
  }
  return baseY;
}

function hairlineValue(x, y, z) {
  if (isEarPoint(x, y, z)) return -1.0;
  // Never go forward onto cheekbones/eyes
  if (z > 0.130 && y < 1.634) return -1.0;
  return y - hairlineMinY(x, z);
}

// ---------------------------------------------------------------------------
// 4. Layer 0 — Smooth Seamless HairCap (eliminates ALL bald skin gaps!)
// ---------------------------------------------------------------------------
const capPos = [], capNrm = [], capUV = [], capCol = [], capJnt = [], capWgt = [], capIdx = [];
const capMap = new Map();

function addCapVert(bi) {
  const hit = capMap.get(bi);
  if (hit !== undefined) return hit;
  const id = capPos.length / 3;
  capMap.set(bi, id);

  const x = bPos[bi * 3], y = bPos[bi * 3 + 1], z = bPos[bi * 3 + 2];
  const nx = bNrm[bi * 3], ny = bNrm[bi * 3 + 1], nz = bNrm[bi * 3 + 2];
  const off = 0.0014;
  capPos.push(x + nx * off, y + ny * off, z + nz * off);
  const vn = skullVolumeNormal([x, y, z]);
  capNrm.push(vn[0], vn[1], vn[2]);
  capUV.push(Math.atan2(x, z) / (Math.PI * 2) * 4.0 + 0.5, (y - 1.48) * 6.0);

  // Subtle warm-brown root tone matching HairCards (never dead black!)
  const hv = hairlineValue(x, y, z);
  const tone = lerp(0.95, 0.72, smoothRange(0.0, 0.07, hv));
  capCol.push(tone * 1.05, tone * 0.96, tone * 0.88);

  const neckW = smoothRange(1.522, 1.490, y) * 0.25;
  capJnt.push(HEAD_JNT, NECK_JNT, 0, 0);
  capWgt.push(1.0 - neckW, neckW, 0, 0);
  return id;
}

for (const [a, b, c] of skullTris) {
  const ha = hairlineValue(bPos[a * 3], bPos[a * 3 + 1], bPos[a * 3 + 2]);
  const hb = hairlineValue(bPos[b * 3], bPos[b * 3 + 1], bPos[b * 3 + 2]);
  const hc = hairlineValue(bPos[c * 3], bPos[c * 3 + 1], bPos[c * 3 + 2]);
  if (ha > 0.002 && hb > 0.002 && hc > 0.002) {
    capIdx.push(addCapVert(a), addCapVert(b), addCapVert(c));
  }
}
console.log(`HairCap built: ${capPos.length / 3} verts, ${capIdx.length / 3} tris`);

// ---------------------------------------------------------------------------
// 5. CONTINUOUS Growth Flow Field (ZERO sudden flips or crown cracks!)
//    Smoothly transitions from crown whorl -> forward/side sweep on top ->
//    downward/tapered hugging flow on sides, back, and nape!
// ---------------------------------------------------------------------------
const CROWN_WHORL = [0.010, 1.660, -0.028];

function getFlowDir(p, n, jitter = 0) {
  const [x, y, z] = p;

  // Weight 1: top swept-forward-and-left direction (smoothly peaks above y=1.635, z>-0.03)
  const wTop = smoothRange(1.615, 1.660, y) * smoothRange(-0.055, 0.030, z);
  // Slight rightward/leftward stylish side sweep (toward character's left +X)
  const topDir = vNorm([0.36, 0.14, 0.92]);

  // Weight 2: radial whorl outward from crown (fills the back-of-crown transition SEAMLESSLY!)
  const fromW = vNorm(vSub(p, CROWN_WHORL));
  const swirl = vNorm(vCross([0, 1, 0], fromW));
  const crownDir = vNorm(vAdd(vScale(fromW, 0.80), vScale(swirl, 0.22)));

  // Weight 3: smooth gravity fall downward around sides/back/nape
  const sideBackDir = vNorm([
    -x * 0.28,
    -0.95,
    z < 0.02 ? -0.18 : 0.12,
  ]);

  const wCrown = smoothRange(1.595, 1.655, y) * (1.0 - wTop * 0.72);
  const wSide = Math.max(0.05, 1.0 - Math.max(wTop, wCrown) * 0.85);

  let raw = vAdd(
    vAdd(vScale(topDir, wTop), vScale(crownDir, wCrown)),
    vScale(sideBackDir, wSide)
  );
  // Project mostly tangent to skull so EVERY card hugs the head smoothly!
  raw = vSub(raw, vScale(n, vDot(raw, n) * 0.90));
  let res = vNorm(raw);
  if (jitter > 0) {
    res = vNorm([
      res[0] + rrange(-jitter, jitter),
      res[1] + rrange(-jitter * 0.5, jitter * 0.5),
      res[2] + rrange(-jitter, jitter),
    ]);
  }
  return res;
}

// ---------------------------------------------------------------------------
// 6. Smooth V-Cambered Curved Hair Card Builder
//    Clamps every card STRICTLY to the hairline & ear clearance — ZERO cheek curtains!
// ---------------------------------------------------------------------------
const hcPos = [], hcNrm = [], hcTan = [], hcUV = [], hcCol = [], hcJnt = [], hcWgt = [], hcIdx = [];
const ATLAS_COLS = 6;
let cardCount = 0;

function addHairCard(opts) {
  const {
    root, width, length, liftStart, liftPeak, curlDown,
    colIdx, segs = 5, camber = 0.0020, twistDeg = 0,
    layerAO = 1.0, flipU = false, flowOverride = null,
    skullBlend = 0.84, lockTint = [1.0, 1.0, 1.0],
    allowPastHairline = 0.006, // how far wispy tips may feather past hairline
  } = opts;

  const snap = snapToSkull(root);
  const rPos = snap.p;
  const rNrm = snap.n;
  if (isEarPoint(rPos[0], rPos[1], rPos[2])) return;
  if (hairlineValue(rPos[0], rPos[1], rPos[2]) < -0.004) return;

  const dir0 = flowOverride || getFlowDir(rPos, rNrm, 0.06);
  let side0 = vNorm(vCross(dir0, rNrm));
  if (vLen(side0) < 0.1) side0 = [1, 0, 0];

  const baseIdx = hcPos.length / 3;
  const u0 = (colIdx + 0.03) / ATLAS_COLS;
  const u1 = (colIdx + 0.97) / ATLAS_COLS;
  const uL = flipU ? u1 : u0;
  const uR = flipU ? u0 : u1;
  const uM = (uL + uR) * 0.5;

  let curP = vAdd(rPos, vScale(rNrm, liftStart));
  let curDir = dir0;
  const stepLen = length / segs;

  // Limit how far down a side/temple card can march past its hairline (no messy curtains over face!)
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    const arch = Math.sin(t * Math.PI * 0.88) * liftPeak;
    const drop = Math.pow(t, 2.0) * curlDown;

    let spineP;
    const sPt = snapToSkull(curP);
    const localN = sPt.n;

    if (i === 0) {
      spineP = vAdd(rPos, vScale(rNrm, liftStart));
    } else {
      const targetOff = liftStart + arch;
      const onSkull = vAdd(sPt.p, vScale(localN, targetOff));
      // Keep tight hug along scalp (especially sides/back!)
      const isTop = sPt.p[1] > 1.638 && sPt.p[2] > -0.035;
      const freeFactor = isTop ? clamp(liftPeak * 18.0 * t, 0.08, 0.42) : 0.06;
      spineP = vLerp(onSkull, curP, freeFactor);
      spineP[1] -= drop * (isTop ? 1.0 : 0.35);

      // Push cleanly outside ear pinna (exact protruding ear shell only!)
      if (Math.abs(spineP[0]) > 0.079 && spineP[1] > 1.525 && spineP[1] < 1.598 && spineP[2] > 0.014 && spineP[2] < 0.052) {
        spineP[1] = 1.598;
      }
      // Organic asymmetric forehead fringe curve (reveals forehead cleanly with subtle sweep!)
      if (spineP[2] > 0.112) {
        const wave = Math.sin(spineP[0] * 115.0) * 0.0045 + Math.cos(spineP[0] * 210.0) * 0.0025;
        const sweepLift = smoothRange(-0.04, 0.05, spineP[0]) * 0.010;
        const fringeFloor = 1.622 + sweepLift + wave - allowPastHairline * 0.55;
        if (spineP[1] < fringeFloor) {
          spineP[1] = fringeFloor;
        }
      }
      // Keep temple/side cards from spilling onto cheeks!
      if (spineP[2] > 0.065 && spineP[2] <= 0.115 && Math.abs(spineP[0]) > 0.055 && spineP[1] < hairlineMinY(spineP[0], spineP[2]) - allowPastHairline) {
        spineP[1] = hairlineMinY(spineP[0], spineP[2]) - allowPastHairline;
      }

      // Never penetrate inside skull!
      const chk = snapToSkull(spineP);
      const distOut = vDot(vSub(spineP, chk.p), chk.n);
      if (distOut < 0.0014) {
        spineP = vAdd(chk.p, vScale(chk.n, 0.0014));
      }
    }

    const tw = (twistDeg * Math.PI / 180) * t;
    const ct = Math.cos(tw), st = Math.sin(tw);
    let side = vNorm(vCross(curDir, localN));
    if (vLen(side) < 0.1) side = side0;
    const sideTw = vNorm(vAdd(vScale(side, ct), vScale(localN, st)));
    const ribbonN = vNorm(vCross(sideTw, curDir));

    const wProf = width * (0.90 + 0.18 * Math.sin(t * Math.PI * 0.85)) * lerp(1.0, 0.78, Math.pow(t, 2.0));
    const halfW = wProf * 0.5;
    const archH = camber * (1.0 - 0.5 * t);

    const pL = vSub(spineP, vScale(sideTw, halfW));
    const pM = vAdd(spineP, vScale(ribbonN, archH));
    const pR = vAdd(spineP, vScale(sideTw, halfW));

    const volN = skullVolumeNormal(spineP);
    const nL = vNorm(vLerp(ribbonN, volN, skullBlend));
    const nM = vNorm(vLerp(ribbonN, volN, skullBlend * 0.94));
    const nR = vNorm(vLerp(ribbonN, volN, skullBlend));

    const tanV = vNorm(vSub(curDir, vScale(nM, vDot(curDir, nM))));

    const rootAO = lerp(0.55, 1.08, smoothRange(0.0, 0.75, t)) * layerAO;
    const cr = clamp(rootAO * lockTint[0], 0.24, 1.24);
    const cg = clamp(rootAO * lockTint[1], 0.22, 1.20);
    const cb = clamp(rootAO * lockTint[2], 0.20, 1.16);
    const neckW = smoothRange(1.525, 1.488, spineP[1]) * 0.28;

    const vRow = lerp(0.01, 0.99, t);
    const pts = [pL, pM, pR], nms = [nL, nM, nR], uus = [uL, uM, uR];
    for (let j = 0; j < 3; j++) {
      hcPos.push(pts[j][0], pts[j][1], pts[j][2]);
      hcNrm.push(nms[j][0], nms[j][1], nms[j][2]);
      hcTan.push(tanV[0], tanV[1], tanV[2], 1.0);
      hcUV.push(uus[j], vRow);
      hcCol.push(cr, cg, cb);
      hcJnt.push(HEAD_JNT, NECK_JNT, 0, 0);
      hcWgt.push(1.0 - neckW, neckW, 0, 0);
    }

    curP = vAdd(spineP, vScale(curDir, stepLen));
    curDir = vNorm(vLerp(curDir, getFlowDir(curP, localN, 0.0), 0.44));
  }

  for (let i = 0; i < segs; i++) {
    const r0 = baseIdx + i * 3;
    const r1 = baseIdx + (i + 1) * 3;
    hcIdx.push(r0, r1, r0 + 1, r0 + 1, r1, r1 + 1);
    hcIdx.push(r0 + 1, r1 + 1, r0 + 2, r0 + 2, r1 + 1, r1 + 2);
  }
  cardCount++;
}

// ---------------------------------------------------------------------------
// 7. Groom All 3 Layers Uniformly Across ENTIRE Scalp (ZERO BALD SPOTS!)
// ---------------------------------------------------------------------------
function sampleZoneRoots(filterFn, count) {
  const cands = [];
  for (const bi of skullVertArr) {
    const x = bPos[bi * 3], y = bPos[bi * 3 + 1], z = bPos[bi * 3 + 2];
    if (hairlineValue(x, y, z) < 0.002) continue;
    if (filterFn(x, y, z)) cands.push([x, y, z]);
  }
  for (let i = cands.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [cands[i], cands[j]] = [cands[j], cands[i]];
  }
  const picked = [];
  for (const minD of [0.014, 0.010, 0.007, 0.004]) {
    const md2 = minD * minD;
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

const randomTint = (amt = 0.12) => {
  const v = rrange(1 - amt, 1 + amt);
  const w = rrange(-0.035, 0.04);
  return [v + w, v, v - w * 0.6];
};

// LAYER 1 — Full-Coverage Dense Base Layer (UNIFORM across 100% of scalp!)
for (const root of sampleZoneRoots(() => true, 280)) {
  const isTop = smoothRange(1.622, 1.662, root[1]) * smoothRange(-0.040, 0.055, root[2]);
  const isLowNape = smoothRange(1.56, 1.50, root[1]);
  const isSide = Math.abs(root[0]) > 0.052 && root[1] < 1.635;
  addHairCard({
    root,
    width: lerp(0.024, 0.036, Math.max(isTop, 1.0 - isLowNape * 0.6)) * rrange(0.92, 1.12),
    length: lerp(0.024, 0.046, isTop) * (isSide ? 0.80 : 1.0) * rrange(0.90, 1.12),
    liftStart: 0.0024,
    liftPeak: lerp(0.0025, 0.011, isTop),
    curlDown: lerp(0.001, 0.004, isTop),
    colIdx: rand() < 0.5 ? 0 : 1,
    segs: 5,
    twistDeg: rrange(-10, 10),
    layerAO: 0.85,
    flipU: rand() < 0.5,
    lockTint: randomTint(0.10),
    allowPastHairline: isSide ? 0.002 : 0.005,
  });
}

// LAYER 1B — Extra Seamless Crown Bridge (specifically guarantees ZERO crack at back-top!)
for (const root of sampleZoneRoots((x, y, z) => y > 1.605 && y < 1.675 && z < 0.045 && z > -0.065, 90)) {
  addHairCard({
    root,
    width: rrange(0.026, 0.038),
    length: rrange(0.034, 0.050),
    liftStart: 0.0032,
    liftPeak: rrange(0.005, 0.010),
    curlDown: 0.003,
    colIdx: rand() < 0.5 ? 0 : 1,
    segs: 5,
    twistDeg: rrange(-12, 12),
    layerAO: 0.88,
    flipU: rand() < 0.5,
    lockTint: randomTint(0.10),
  });
}

// LAYER 2 — Textured Mid-Layer Clumps (smooth sculptural fullness & clump breakup!)
for (const root of sampleZoneRoots((x, y, z) => y >= 1.622, 130)) {
  const isTopFront = smoothRange(-0.03, 0.11, root[2]) * smoothRange(1.630, 1.668, root[1]);
  // Taper lift smoothly down to zero near the sides & back so NO porcupine stubs stick out!
  const edgeFade = smoothRange(0.078, 0.025, Math.abs(root[0])) * smoothRange(-0.04, 0.04, root[2]);
  addHairCard({
    root,
    width: rrange(0.019, 0.029),
    length: lerp(0.036, 0.058, isTopFront) * rrange(0.90, 1.12),
    liftStart: 0.0044,
    liftPeak: lerp(0.004, 0.017, isTopFront * (0.45 + 0.55 * edgeFade)),
    curlDown: lerp(0.002, 0.007, isTopFront),
    colIdx: rand() < 0.5 ? 2 : 3,
    segs: 6,
    camber: 0.0026,
    twistDeg: rrange(-20, 20),
    layerAO: 1.00,
    flipU: rand() < 0.5,
    lockTint: randomTint(0.13),
    allowPastHairline: 0.008,
  });
}

// Mid-layer sides & back breakup (tight tapered hugging locks)
for (const root of sampleZoneRoots((x, y, z) => y < 1.628 && y > 1.515, 110)) {
  addHairCard({
    root,
    width: rrange(0.018, 0.026),
    length: rrange(0.022, 0.036),
    liftStart: 0.0032,
    liftPeak: rrange(0.002, 0.006),
    curlDown: 0.0015,
    colIdx: rand() < 0.5 ? 2 : 3,
    segs: 4,
    camber: 0.0020,
    twistDeg: rrange(-14, 14),
    layerAO: 0.96,
    flipU: rand() < 0.5,
    lockTint: randomTint(0.12),
    allowPastHairline: 0.003,
  });
}

// Extra tight ear-arch blend cards so sides flow seamlessly right around top of ear!
for (const root of sampleZoneRoots((x, y, z) => Math.abs(x) > 0.056 && y > 1.572 && y < 1.635 && z > 0.002 && z < 0.078, 70)) {
  addHairCard({
    root,
    width: rrange(0.020, 0.028),
    length: rrange(0.022, 0.032),
    liftStart: 0.0022,
    liftPeak: rrange(0.002, 0.005),
    curlDown: 0.001,
    colIdx: rand() < 0.5 ? 0 : 2,
    segs: 4,
    twistDeg: rrange(-10, 10),
    layerAO: 0.90,
    flipU: rand() < 0.5,
    lockTint: randomTint(0.10),
    allowPastHairline: 0.002,
  });
}

// LAYER 3A — Sculpted Soft Top & Swept Fringe (smooth forward-left locks, NO sticks over eyes!)
for (const root of sampleZoneRoots((x, y, z) => y > 1.644 && z > -0.020 && z < 0.118 && Math.abs(x) < 0.056, 52)) {
  const flow = vNorm([0.42 + rrange(-0.16, 0.18), 0.16 + rrange(-0.08, 0.14), 0.88 + rrange(-0.08, 0.08)]);
  addHairCard({
    root,
    width: rrange(0.016, 0.024),
    length: rrange(0.038, 0.058),
    liftStart: 0.0058,
    liftPeak: rrange(0.011, 0.019),
    curlDown: rrange(0.003, 0.008),
    colIdx: rand() < 0.5 ? 4 : 3,
    segs: 6,
    camber: 0.0028,
    twistDeg: rrange(-22, 22),
    layerAO: 1.09,
    flipU: rand() < 0.5,
    flowOverride: flow,
    skullBlend: 0.78,
    lockTint: randomTint(0.15),
    allowPastHairline: 0.010,
  });
}

// LAYER 3B — Delicate Feathered Front Hairline & Temple Softener
for (let i = 0; i < 36; i++) {
  const x = lerp(-0.064, 0.064, i / 35);
  const z = 0.122 - smoothRange(0.028, 0.068, Math.abs(x)) * 0.044;
  const y = hairlineMinY(x, z) + 0.008;
  const sweep = Math.abs(x) > 0.048
    ? vNorm([Math.sign(x) * 0.10, -0.76, 0.52])
    : vNorm([0.52 + rrange(-0.16, 0.20), 0.12 + rrange(-0.08, 0.10), 0.80]);
  addHairCard({
    root: [x, y, z],
    width: rrange(0.012, 0.018),
    length: rrange(0.018, 0.028),
    liftStart: 0.0024,
    liftPeak: rrange(0.003, 0.007),
    curlDown: 0.002,
    colIdx: 5,
    segs: 4,
    twistDeg: rrange(-12, 12),
    layerAO: 1.04,
    flipU: rand() < 0.5,
    flowOverride: sweep,
    lockTint: randomTint(0.10),
    allowPastHairline: 0.006,
  });
}

// LAYER 3C — Fine Silhouette Wisps (tight controlled texture breakup!)
for (const root of sampleZoneRoots((x, y, z) => y > 1.560, 48)) {
  const isTop = root[1] > 1.640;
  addHairCard({
    root,
    width: rrange(0.012, 0.019),
    length: isTop ? rrange(0.032, 0.048) : rrange(0.022, 0.034),
    liftStart: 0.0052,
    liftPeak: isTop ? rrange(0.008, 0.015) : rrange(0.003, 0.007),
    curlDown: 0.003,
    colIdx: 5,
    segs: 5,
    twistDeg: rrange(-20, 20),
    layerAO: 1.10,
    flipU: rand() < 0.5,
    skullBlend: 0.72,
    lockTint: randomTint(0.16),
    allowPastHairline: 0.005,
  });
}

console.log(`HairCards built: ${cardCount} cards, ${hcPos.length / 3} verts, ${hcIdx.length / 3} tris`);

// ---------------------------------------------------------------------------
// 8. Append HairCap & HairCards to GLB (with refined anisotropic sheen!)
// ---------------------------------------------------------------------------
const chunks = [srcBin];
let cursor = srcBin.length;
function pad4() {
  const r = cursor % 4;
  if (r) { const p = Buffer.alloc(4 - r); chunks.push(p); cursor += p.length; }
}
function appendBV(buf, target) {
  pad4();
  const bv = { buffer: 0, byteOffset: cursor, byteLength: buf.length };
  if (target) bv.target = target;
  const idx = gltf.bufferViews.length;
  gltf.bufferViews.push(bv);
  chunks.push(buf);
  cursor += buf.length;
  return idx;
}
function boundsOf(arr, comps) {
  const min = new Array(comps).fill(Infinity), max = new Array(comps).fill(-Infinity);
  for (let i = 0; i < arr.length; i += comps) {
    for (let k = 0; k < comps; k++) {
      if (arr[i + k] < min[k]) min[k] = arr[i + k];
      if (arr[i + k] > max[k]) max[k] = arr[i + k];
    }
  }
  return { min, max };
}
function addAcc(bv, compType, count, type, extra = {}) {
  const idx = gltf.accessors.length;
  gltf.accessors.push({ bufferView: bv, componentType: compType, count, type, ...extra });
  return idx;
}

const bvAtlas = appendBV(atlasPNG);
const bvHNorm = appendBV(normalPNG);
const bvHRgh  = appendBV(roughPNG);
const bvCap   = appendBV(capPNG);

gltf.samplers = gltf.samplers || [];
const hairSampler = gltf.samplers.push({ magFilter: 9729, minFilter: 9987, wrapS: 33071, wrapT: 33071 }) - 1;
const capSampler  = gltf.samplers.push({ magFilter: 9729, minFilter: 9987, wrapS: 10497, wrapT: 10497 }) - 1;

const texAtlas = gltf.textures.push({ sampler: hairSampler, source: gltf.images.push({ name: 'hair_atlas', mimeType: 'image/png', bufferView: bvAtlas }) - 1, name: 'hair_atlas' }) - 1;
const texHNorm = gltf.textures.push({ sampler: hairSampler, source: gltf.images.push({ name: 'hair_normal', mimeType: 'image/png', bufferView: bvHNorm }) - 1, name: 'hair_normal' }) - 1;
const texHRgh  = gltf.textures.push({ sampler: hairSampler, source: gltf.images.push({ name: 'hair_roughness', mimeType: 'image/png', bufferView: bvHRgh }) - 1, name: 'hair_roughness' }) - 1;
const texCap   = gltf.textures.push({ sampler: capSampler,  source: gltf.images.push({ name: 'hair_cap', mimeType: 'image/png', bufferView: bvCap }) - 1, name: 'hair_cap' }) - 1;

const matHairCap = gltf.materials.push({
  name: 'MAT_HairCap',
  doubleSided: false,
  pbrMetallicRoughness: {
    baseColorFactor: [1.0, 1.0, 1.0, 1.0],
    baseColorTexture: { index: texCap, texCoord: 0 },
    metallicFactor: 0.0,
    roughnessFactor: 0.78,
  },
}) - 1;

const matHairCards = gltf.materials.push({
  name: 'MAT_HairCards',
  doubleSided: true,
  alphaMode: 'MASK',
  alphaCutoff: 0.34,
  pbrMetallicRoughness: {
    baseColorFactor: [1.0, 1.0, 1.0, 1.0],
    baseColorTexture: { index: texAtlas, texCoord: 0 },
    metallicFactor: 0.0,
    roughnessFactor: 1.0,
    metallicRoughnessTexture: { index: texHRgh, texCoord: 0 },
  },
  normalTexture: { index: texHNorm, texCoord: 0, scale: 0.65 },
  extensions: {
    KHR_materials_anisotropy: {
      anisotropyStrength: 0.55,
      anisotropyRotation: 0.0,
    },
    KHR_materials_sheen: {
      sheenColorFactor: [0.16, 0.095, 0.055],
      sheenRoughnessFactor: 0.44,
    },
  },
}) - 1;
gltf.extensionsUsed = Array.from(new Set([...(gltf.extensionsUsed || []), 'KHR_materials_anisotropy', 'KHR_materials_sheen']));

function makeSkinnedMesh(name, pos, nrm, tan, uv, col, jnt, wgt, idx, matIdx) {
  const pA = new Float32Array(pos), nA = new Float32Array(nrm), uA = new Float32Array(uv), cA = new Float32Array(col);
  const jA = jntIsU16 ? new Uint16Array(jnt) : new Uint8Array(jnt), wA = new Float32Array(wgt), iA = new Uint32Array(idx);
  const vc = pA.length / 3;
  const attrs = {
    POSITION:   addAcc(appendBV(Buffer.from(pA.buffer), 34962), 5126, vc, 'VEC3', boundsOf(pA, 3)),
    NORMAL:     addAcc(appendBV(Buffer.from(nA.buffer), 34962), 5126, vc, 'VEC3'),
    TEXCOORD_0: addAcc(appendBV(Buffer.from(uA.buffer), 34962), 5126, vc, 'VEC2'),
    COLOR_0:    addAcc(appendBV(Buffer.from(cA.buffer), 34962), 5126, vc, 'VEC3'),
    JOINTS_0:   addAcc(appendBV(Buffer.from(jA.buffer), 34962), jntIsU16 ? 5123 : 5121, vc, 'VEC4'),
    WEIGHTS_0:  addAcc(appendBV(Buffer.from(wA.buffer), 34962), 5126, vc, 'VEC4'),
  };
  if (tan) {
    const tA = new Float32Array(tan);
    attrs.TANGENT = addAcc(appendBV(Buffer.from(tA.buffer), 34962), 5126, vc, 'VEC4');
  }
  const meshIdx = gltf.meshes.push({
    name,
    primitives: [{ attributes: attrs, indices: addAcc(appendBV(Buffer.from(iA.buffer), 34963), 5125, iA.length, 'SCALAR'), material: matIdx }],
  }) - 1;
  const bodyNodeIdx = gltf.nodes.findIndex((n) => n.mesh === 0 && n.skin === 0);
  const nodeIdx = gltf.nodes.push({ name, mesh: meshIdx, skin: 0 }) - 1;
  let attached = false;
  for (const n of gltf.nodes) {
    if (n.children && n.children.includes(bodyNodeIdx)) { n.children.push(nodeIdx); attached = true; break; }
  }
  if (!attached && gltf.scenes[gltf.scene || 0]) gltf.scenes[gltf.scene || 0].nodes.push(nodeIdx);
}

makeSkinnedMesh('GEO-hair_cap', capPos, capNrm, null, capUV, capCol, capJnt, capWgt, capIdx, matHairCap);
makeSkinnedMesh('GEO-hair_cards', hcPos, hcNrm, hcTan, hcUV, hcCol, hcJnt, hcWgt, hcIdx, matHairCards);

pad4();
const finalBin = Buffer.concat(chunks);
gltf.buffers[0].byteLength = finalBin.length;
let jsonBuf = Buffer.from(JSON.stringify(gltf), 'utf8');
const jPad = (4 - (jsonBuf.length % 4)) % 4;
if (jPad) jsonBuf = Buffer.concat([jsonBuf, Buffer.alloc(jPad, 0x20)]);
const totalLen = 12 + 8 + jsonBuf.length + 8 + finalBin.length;
const hdr = Buffer.alloc(12); hdr.writeUInt32LE(0x46546c67, 0); hdr.writeUInt32LE(2, 4); hdr.writeUInt32LE(totalLen, 8);
const jh = Buffer.alloc(8); jh.writeUInt32LE(jsonBuf.length, 0); jh.writeUInt32LE(0x4e4f534a, 4);
const bh = Buffer.alloc(8); bh.writeUInt32LE(finalBin.length, 0); bh.writeUInt32LE(0x004e4942, 4);
fs.writeFileSync(OUT_GLB, Buffer.concat([hdr, jh, jsonBuf, bh, finalBin]));
console.log(`SUCCESS: ${OUT_GLB} (${(totalLen / (1024 * 1024)).toFixed(2)} MB)`);
