/**
 * Procedural PBR Skin Texture Generator + Binary GLB Embedder
 *
 * Zero external dependencies (pure Node.js + zlib PNG encoder).
 * Outputs:
 *   - assets/textures/skin_albedo.png     (1024x1024 seamless sRGB skin color + pores/freckles/capillaries)
 *   - assets/textures/skin_normal.png     (1024x1024 seamless tangent-space dermal micro-grain normal map)
 *   - assets/textures/skin_roughness.png  (1024x1024 seamless glTF metallicRoughness: G=roughness, B=0)
 *   - Updates assets/human_male_rigged.glb with:
 *       * Seam-split uniform-scale triplanar TEXCOORD_0 (zero stretching anywhere on body/limbs/face)
 *       * Anatomical COLOR_0 linear tint + geometric concavity AO (lips, eyes, brows, cheeks, ears,
 *         subtle jaw stubble, nose warmth, collarbone/pectoral/navel/armpit/joint depth, knuckles/heels)
 *       * Embedded baseColorTexture, metallicRoughnessTexture, and normalTexture on MAT_Skin
 *       * All 55 bones, skin weights, eye meshes, and all 5 animations preserved 100% intact
 */

import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const TEX_DIR = path.join(ROOT, 'assets/textures');
const IN_GLB = path.join(ROOT, 'assets/human_male_rigged.glb');
const OUT_GLB = path.join(ROOT, 'assets/human_male_rigged.glb');
const BACKUP_GLB = path.join(ROOT, 'assets/.human_male_rigged_base.glb');

fs.mkdirSync(TEX_DIR, { recursive: true });

// Keep a clean pre-texture source copy so this script is 100% idempotent!
const srcPath = fs.existsSync(BACKUP_GLB) ? BACKUP_GLB : IN_GLB;
if (!fs.existsSync(BACKUP_GLB)) {
  fs.copyFileSync(IN_GLB, BACKUP_GLB);
}

// ---------------------------------------------------------------------------
// 1. Minimal pure-Node PNG encoder (RGBA / RGB, 8-bit)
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
  const tag = Buffer.from(type, 'ascii');
  const body = Buffer.concat([tag, data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body), 0);
  return Buffer.concat([len, body, crc]);
}
function encodePNG(width, height, rgb) {
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;

  const stride = width * 3 + 1;
  const raw = Buffer.alloc(height * stride);
  for (let y = 0; y < height; y++) {
    raw[y * stride] = 0; // filter None
    raw.set(rgb.subarray(y * width * 3, (y + 1) * width * 3), y * stride + 1);
  }
  const idat = zlib.deflateSync(raw, { level: 6 });
  return Buffer.concat([sig, pngChunk('IHDR', ihdr), pngChunk('IDAT', idat), pngChunk('IEND', Buffer.alloc(0))]);
}

// ---------------------------------------------------------------------------
// 2. Tileable procedural noise (value fBm + Worley/Voronoi cellular pores)
// ---------------------------------------------------------------------------
function hash2i(ix, iy, seed) {
  let h = Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041);
  h = (h ^ (h >>> 13)) >>> 0;
  h = Math.imul(h, 1274126177) >>> 0;
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}
function smoothstep(t) { return t * t * (3 - 2 * t); }
function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
function lerp(a, b, t) { return a + (b - a) * t; }
function smoothRange(edge0, edge1, x) {
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

function tileValueNoise(u, v, period, seed) {
  const x = u * period;
  const y = v * period;
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = smoothstep(x - ix);
  const fy = smoothstep(y - iy);
  const x0 = ((ix % period) + period) % period;
  const x1 = (x0 + 1) % period;
  const y0 = ((iy % period) + period) % period;
  const y1 = (y0 + 1) % period;
  const a = hash2i(x0, y0, seed);
  const b = hash2i(x1, y0, seed);
  const c = hash2i(x0, y1, seed);
  const d = hash2i(x1, y1, seed);
  return lerp(lerp(a, b, fx), lerp(c, d, fx), fy);
}

function tileFbm(u, v, basePeriod, octaves, seed) {
  let sum = 0, amp = 0.5, norm = 0;
  let p = basePeriod;
  for (let o = 0; o < octaves; o++) {
    sum += amp * tileValueNoise(u, v, p, seed + o * 31);
    norm += amp;
    amp *= 0.5;
    p *= 2;
  }
  return sum / norm;
}

// Fast tileable Voronoi returning F1 (distance to nearest cell center) & F2-F1 (ridge!)
function tileWorley(u, v, period, seed) {
  const x = u * period;
  const y = v * period;
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  let f1 = 9, f2 = 9;
  for (let dy = -1; dy <= 1; dy++) {
    for (let dx = -1; dx <= 1; dx++) {
      const cx = (((ix + dx) % period) + period) % period;
      const cy = (((iy + dy) % period) + period) % period;
      const px = ix + dx + 0.15 + 0.7 * hash2i(cx, cy, seed);
      const py = iy + dy + 0.15 + 0.7 * hash2i(cx, cy, seed + 17);
      const d = Math.hypot(x - px, y - py);
      if (d < f1) { f2 = f1; f1 = d; }
      else if (d < f2) { f2 = d; }
    }
  }
  return [f1, f2 - f1];
}

// Generate 1024x1024 seamless PBR skin maps
// Generate 1536x1536 ultra-fine photographic PBR skin maps (tiled every 8.5cm!)
const SIZE = 1536;
console.log(`Generating ${SIZE}x${SIZE} ultra-fine seamless PBR skin maps...`);
const t0 = Date.now();
const heightField = new Float32Array(SIZE * SIZE);
const albedoRGB = new Uint8Array(SIZE * SIZE * 3);
const roughRGB = new Uint8Array(SIZE * SIZE * 3);
const normalRGB = new Uint8Array(SIZE * SIZE * 3);

// Natural warm fair-medium skin base (sRGB 0..255)
const BASE_R = 216, BASE_G = 171, BASE_B = 143;

for (let y = 0; y < SIZE; y++) {
  const v = y / SIZE;
  for (let x = 0; x < SIZE; x++) {
    const u = x / SIZE;
    const idx = y * SIZE + x;

    // Multi-scale organic skin variation (NO big reptile/Voronoi cracks!)
    const melanin = tileFbm(u, v, 4, 4, 11);       // broad warm/golden skin tone mottling
    const capillary = tileFbm(u, v, 10, 4, 73);    // delicate reddish vascular micro-flush
    const microTone = tileFbm(u, v, 36, 4, 151);   // fine pigment grain
    const nanoGrain = tileValueNoise(u, v, 384, 401);
    const warpU = (tileFbm(u, v, 12, 2, 557) - 0.5) * 0.012;
    const warpV = (tileFbm(u, v, 12, 2, 673) - 0.5) * 0.012;

    // Real dermatological micro-pore scale (8.5cm tile / 145 = 0.58mm; / 260 = 0.32mm!)
    const poreMid  = tileWorley(u, v, 145, 211);
    const poreTiny = tileWorley(u, v, 260, 307);
    const poreDimple = Math.pow(clamp(1.0 - poreMid[0] * 3.1, 0, 1), 3.8) * 0.65
                     + Math.pow(clamp(1.0 - poreTiny[0] * 3.2, 0, 1), 4.0) * 0.45;

    // Extremely soft organic dermal micro-weave (zero harsh cracked lines!)
    const wA = Math.sin((u + warpU + v + warpV) * Math.PI * 2 * 130) * 0.5 + 0.5;
    const wB = Math.sin((u - warpV - v + warpU) * Math.PI * 2 * 130) * 0.5 + 0.5;
    const microWeave = (wA * wB) * (0.4 + 0.6 * microTone);

    // Velvety photographic human skin heightfield
    const h =
      0.16 * microTone +
      0.11 * nanoGrain +
      0.045 * microWeave -
      0.20 * poreDimple;
    heightField[idx] = h;

    // Rare subtle micro-freckles
    const freckleNoise = tileValueNoise(u, v, 28, 509);
    const freckleMask = smoothRange(0.79, 0.90, freckleNoise);
    const freckleDot = Math.pow(clamp(1.0 - tileWorley(u, v, 96, 613)[0] * 4.2, 0, 1), 2.8);
    const freckle = freckleMask * freckleDot * 0.42;

    // Compose rich sRGB albedo
    const m = (melanin - 0.5) * 2.0;
    const c = (capillary - 0.5) * 2.0;
    const t = (microTone - 0.5) * 2.0;

    let r = BASE_R + m * 8 + c * 9 + t * 5 - poreDimple * 7 + microWeave * 2 - freckle * 32;
    let g = BASE_G + m * 4 - c * 6 + t * 4 - poreDimple * 8 + microWeave * 1.5 - freckle * 40;
    let b = BASE_B - m * 3 - c * 7 + t * 3 - poreDimple * 7 + microWeave * 1 - freckle * 36;

    const p3 = idx * 3;
    albedoRGB[p3]     = clamp(Math.round(r), 0, 255);
    albedoRGB[p3 + 1] = clamp(Math.round(g), 0, 255);
    albedoRGB[p3 + 2] = clamp(Math.round(b), 0, 255);

    // glTF metallicRoughnessTexture: G=roughness (0.38..0.64), B=metallic (0)
    const rough = clamp(0.49 + m * 0.06 - c * 0.05 + poreDimple * 0.09 - (microTone - 0.5) * 0.05, 0.36, 0.65);
    roughRGB[p3]     = 255;
    roughRGB[p3 + 1] = Math.round(rough * 255);
    roughRGB[p3 + 2] = 0;
  }
}

// Sobel filter -> seamless tangent-space normal map (crisp fine human micro-pores!)
const NORMAL_STRENGTH = 0.52;
for (let y = 0; y < SIZE; y++) {
  const ym = (y - 1 + SIZE) % SIZE;
  const yp = (y + 1) % SIZE;
  for (let x = 0; x < SIZE; x++) {
    const xm = (x - 1 + SIZE) % SIZE;
    const xp = (x + 1) % SIZE;

    const hL = heightField[ym * SIZE + xm] + 2 * heightField[y * SIZE + xm] + heightField[yp * SIZE + xm];
    const hR = heightField[ym * SIZE + xp] + 2 * heightField[y * SIZE + xp] + heightField[yp * SIZE + xp];
    const hU = heightField[ym * SIZE + xm] + 2 * heightField[ym * SIZE + x] + heightField[ym * SIZE + xp];
    const hD = heightField[yp * SIZE + xm] + 2 * heightField[yp * SIZE + x] + heightField[yp * SIZE + xp];

    let nx = (hL - hR) * NORMAL_STRENGTH;
    let ny = (hU - hD) * NORMAL_STRENGTH;
    let nz = 1.0;
    const inv = 1.0 / Math.hypot(nx, ny, nz);
    nx *= inv; ny *= inv; nz *= inv;

    const p3 = (y * SIZE + x) * 3;
    normalRGB[p3]     = clamp(Math.round((nx * 0.5 + 0.5) * 255), 0, 255);
    normalRGB[p3 + 1] = clamp(Math.round((ny * 0.5 + 0.5) * 255), 0, 255);
    normalRGB[p3 + 2] = clamp(Math.round((nz * 0.5 + 0.5) * 255), 0, 255);
  }
}

const albedoPNG = encodePNG(SIZE, SIZE, albedoRGB);
const normalPNG = encodePNG(SIZE, SIZE, normalRGB);
const roughPNG = encodePNG(SIZE, SIZE, roughRGB);

fs.writeFileSync(path.join(TEX_DIR, 'skin_albedo.png'), albedoPNG);
fs.writeFileSync(path.join(TEX_DIR, 'skin_normal.png'), normalPNG);
fs.writeFileSync(path.join(TEX_DIR, 'skin_roughness.png'), roughPNG);
console.log(`Maps generated in ${((Date.now() - t0) / 1000).toFixed(2)}s — albedo=${(albedoPNG.length / 1024).toFixed(0)}K, normal=${(normalPNG.length / 1024).toFixed(0)}K, rough=${(roughPNG.length / 1024).toFixed(0)}K`);

// ---------------------------------------------------------------------------
// 3. Parse source GLB
// ---------------------------------------------------------------------------
const srcBuf = fs.readFileSync(srcPath);
const jsonLen = srcBuf.readUInt32LE(12);
const gltf = JSON.parse(srcBuf.toString('utf8', 20, 20 + jsonLen));
const srcBinStart = 20 + jsonLen + 8;
const srcBinLen = srcBuf.readUInt32LE(20 + jsonLen);
const srcBin = Buffer.from(srcBuf.subarray(srcBinStart, srcBinStart + srcBinLen));

function readAccessor(accIdx) {
  const a = gltf.accessors[accIdx];
  const bv = gltf.bufferViews[a.bufferView];
  const start = (bv.byteOffset || 0) + (a.byteOffset || 0);
  const comps = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[a.type];
  const count = a.count * comps;
  const raw = srcBin.buffer.slice(srcBin.byteOffset + start, srcBin.byteOffset + start + count * (a.componentType === 5126 || a.componentType === 5125 ? 4 : a.componentType === 5123 ? 2 : 1));
  if (a.componentType === 5126) return new Float32Array(raw);
  if (a.componentType === 5125) return new Uint32Array(raw);
  if (a.componentType === 5123) return new Uint16Array(raw);
  if (a.componentType === 5121) return new Uint8Array(raw);
  throw new Error(`Unsupported componentType ${a.componentType}`);
}

const bodyPrim = gltf.meshes[0].primitives[0];
const origPos = readAccessor(bodyPrim.attributes.POSITION);
const origNrm = readAccessor(bodyPrim.attributes.NORMAL);
const origJnt = readAccessor(bodyPrim.attributes.JOINTS_0);
const origWgt = readAccessor(bodyPrim.attributes.WEIGHTS_0);
const origIdx = readAccessor(bodyPrim.indices);
const origVertCount = origPos.length / 3;
const jntIsU16 = gltf.accessors[bodyPrim.attributes.JOINTS_0].componentType === 5123;

// ---------------------------------------------------------------------------
// 4. Compute anatomical vertex color tint (COLOR_0, linear RGB multiplier)
//    Centered around ~[1.0, 1.0, 1.0] so skin_albedo.png shines cleanly!
// ---------------------------------------------------------------------------
function gauss2(dx, dy, sx, sy) {
  return Math.exp(-0.5 * ((dx * dx) / (sx * sx) + (dy * dy) / (sy * sy)));
}
function gauss3(dx, dy, dz, sx, sy, sz) {
  return Math.exp(-0.5 * ((dx * dx) / (sx * sx) + (dy * dy) / (sy * sy) + (dz * dz) / (sz * sz)));
}

// Compute simple neighbor-normal concavity AO across mesh vertices (1-ring!)
const adjSum = new Float32Array(origVertCount * 3);
const adjCnt = new Uint16Array(origVertCount);
for (let i = 0; i < origIdx.length; i += 3) {
  const a = origIdx[i], b = origIdx[i + 1], c = origIdx[i + 2];
  const pairs = [[a, b], [b, c], [c, a]];
  for (const [p, q] of pairs) {
    adjSum[p * 3]     += origPos[q * 3];
    adjSum[p * 3 + 1] += origPos[q * 3 + 1];
    adjSum[p * 3 + 2] += origPos[q * 3 + 2];
    adjCnt[p]++;
    adjSum[q * 3]     += origPos[p * 3];
    adjSum[q * 3 + 1] += origPos[p * 3 + 1];
    adjSum[q * 3 + 2] += origPos[p * 3 + 2];
    adjCnt[q]++;
  }
}

const origCol = new Float32Array(origVertCount * 3);
for (let i = 0; i < origVertCount; i++) {
  const x = origPos[i * 3];
  const y = origPos[i * 3 + 1];
  const z = origPos[i * 3 + 2];
  const nx = origNrm[i * 3];
  const ny = origNrm[i * 3 + 1];
  const nz = origNrm[i * 3 + 2];
  const ax = Math.abs(x);

  // Subtle geometric concavity AO from 1-ring mean offset dotted with normal
  let ao = 1.0;
  if (adjCnt[i] > 0) {
    const mx = adjSum[i * 3] / adjCnt[i] - x;
    const my = adjSum[i * 3 + 1] / adjCnt[i] - y;
    const mz = adjSum[i * 3 + 2] / adjCnt[i] - z;
    const convex = mx * nx + my * ny + mz * nz; // >0 means concave crease/fold
    ao = clamp(1.0 - Math.max(0, convex) * 28.0, 0.72, 1.0);
  }

  // Start neutral tint around 1.0 (linear space!)
  let r = 1.00, g = 0.99, b = 0.98;

  // Sun-kissed subtle upper-surface warmth (top of shoulders, forearms, forehead, nose bridge)
  const sun = clamp(ny * 0.5 + 0.5, 0, 1) * smoothRange(0.75, 1.65, y);
  r *= 1.0 + sun * 0.035;
  g *= 1.0 + sun * 0.015;
  b *= 1.0 - sun * 0.030;

  // Slight cooler/darker tone on lower legs & ankles
  const legCool = smoothRange(0.65, 0.05, y);
  r *= 1.0 - legCool * 0.05;
  g *= 1.0 - legCool * 0.04;
  b *= 1.0 - legCool * 0.02;

  // Warm subsurface flush helper (adds soft healthy rose!)
  const addFlush = (amt) => {
    r *= 1.0 + amt * 0.14;
    g *= 1.0 - amt * 0.12;
    b *= 1.0 - amt * 0.14;
  };
  // Darken/tint helper
  const mixColor = (tr, tg, tb, amt) => {
    r = lerp(r, tr, clamp(amt, 0, 1));
    g = lerp(g, tg, clamp(amt, 0, 1));
    b = lerp(b, tb, clamp(amt, 0, 1));
  };

  // --- FACE (exact measured landmarks!) ---
  if (y > 1.43) {
    const front = smoothRange(0.02, 0.11, z);
    // Rosy cheeks
    const cheek = gauss3(ax - 0.043, y - 1.552, z - 0.126, 0.024, 0.018, 0.028) * front;
    addFlush(cheek * 0.52);

    // Nose tip & bridge warmth
    const noseTip = gauss3(x, y - 1.545, z - 0.160, 0.013, 0.013, 0.018);
    addFlush(noseTip * 0.45);
    const nostril = gauss3(ax - 0.010, y - 1.534, z - 0.148, 0.008, 0.006, 0.014);
    mixColor(0.50, 0.30, 0.26, nostril * 0.35);

    // Ears rosy flush
    const ear = gauss3(ax - 0.088, y - 1.578, z - 0.028, 0.016, 0.032, 0.026);
    addFlush(ear * 0.55);

    // Subtle warm-brown eye socket & eyelid depth around (±0.033, 1.579, 0.121)
    const eyeSocket = gauss2(ax - 0.033, y - 1.579, 0.021, 0.012) * smoothRange(0.10, 0.132, z);
    mixColor(0.68, 0.48, 0.42, eyeSocket * 0.34);

    // Subtle upper lash line right along the eyelid rim (anchors the eyes naturally!)
    const lashLine =
      gauss2(y - 1.5845, z - 0.128, 0.0019, 0.018) *
      smoothRange(0.017, 0.024, ax) *
      smoothRange(0.050, 0.043, ax) *
      smoothRange(0.112, 0.124, z);
    mixColor(0.18, 0.13, 0.11, lashLine * 0.72);

    // Sharp, natural, subtly lower masculine eyebrow arc (tapered outward)
    const browT = clamp((ax - 0.013) / 0.051, 0, 1);
    const browArchY = 1.5945 + 0.0042 * Math.sin(browT * Math.PI * 0.85) - 0.0018 * browT;
    const browSigmaY = lerp(0.0038, 0.0022, browT);
    const brow =
      gauss2(y - browArchY, z - 0.133, browSigmaY, 0.024) *
      smoothRange(0.011, 0.018, ax) *
      smoothRange(0.068, 0.054, ax) *
      smoothRange(0.105, 0.126, z);
    mixColor(0.22, 0.16, 0.12, brow * 0.78);

    // Crisp, natural muted-rose lips (tight upper/lower vermilion borders — no halo!)
    const lipWidthFade = smoothRange(0.027, 0.010, ax);
    const lipUpper = gauss2(y - 1.5112, z - 0.153, 0.0035, 0.020) * lipWidthFade;
    const lipLower = gauss2(y - 1.5015, z - 0.152, 0.0046, 0.020) * lipWidthFade;
    const lipSeam = gauss2(y - 1.5070, z - 0.152, 0.0018, 0.020) * smoothRange(0.029, 0.012, ax);
    const lipAmt = clamp(Math.max(lipUpper * 0.76, lipLower * 0.82), 0, 0.78);
    mixColor(0.75, 0.39, 0.36, lipAmt);
    mixColor(0.30, 0.13, 0.13, lipSeam * 0.62);

    // Very subtle masculine 5-o'clock jaw/chin/upper-lip shadow
    const jawMask =
      gauss2(y - 1.490, ax * 0.9, 0.036, 0.058) *
      smoothRange(0.05, 0.125, z) *
      (1.0 - clamp(lipAmt * 1.4, 0, 1)) *
      smoothRange(1.535, 1.515, y);
    mixColor(0.68, 0.66, 0.64, jawMask * 0.24);

    // Forehead slightly warmer golden-yellow
    const forehead = gauss2(ax, y - 1.638, 0.055, 0.032) * smoothRange(0.07, 0.12, z);
    r *= 1.0 + forehead * 0.04;
    g *= 1.0 + forehead * 0.02;
    b *= 1.0 - forehead * 0.04;

    // Gentle scalp/hairline shadow near top/back of cranium so head silhouette reads grounded!
    const scalp = smoothRange(1.648, 1.682, y) + smoothRange(0.02, -0.06, z) * smoothRange(1.52, 1.62, y) * 0.45;
    mixColor(0.74, 0.66, 0.60, clamp(scalp, 0, 1) * 0.24);
  }

  // --- TORSO, NECK & LIMBS ---
  // Under-chin / neck hollow shadow
  const neckShadow = gauss2(ax, y - 1.445, 0.055, 0.028) * smoothRange(-0.02, 0.09, z);
  ao *= 1.0 - neckShadow * 0.16;

  // Collarbone & pectoral gentle warm blush
  const pec = gauss3(ax - 0.082, y - 1.235, z - 0.132, 0.058, 0.052, 0.045);
  addFlush(pec * 0.22);

  // Subtle natural male areolae at measured chest peak region (gentle, realistic!)
  const areola = gauss3(ax - 0.096, y - 1.224, z - 0.132, 0.013, 0.012, 0.025) * smoothRange(0.11, 0.132, z);
  mixColor(0.62, 0.38, 0.32, areola * 0.55);

  // Navel dip at measured (0, 1.020, 0.1246)
  const navel = gauss3(x, y - 1.020, z - 0.126, 0.013, 0.013, 0.024) * smoothRange(0.09, 0.122, z);
  mixColor(0.45, 0.32, 0.26, navel * 0.48);

  // Subtle armpit occlusion
  const armpit = gauss3(ax - 0.165, y - 1.245, z - 0.01, 0.042, 0.065, 0.065);
  ao *= 1.0 - armpit * 0.16;

  // Elbows & knees subtle warm vascular blush
  const elbow = gauss2(ax - 0.265, y - 1.08, 0.045, 0.055) * smoothRange(0.02, -0.06, z);
  addFlush(elbow * 0.34);
  const knee = gauss2(ax - 0.095, y - 0.47, 0.048, 0.055) * smoothRange(0.01, 0.08, z);
  addFlush(knee * 0.32);

  // Hands: slightly warmer knuckles & fingertips, soft palm tint
  const handMask = smoothRange(0.34, 0.40, ax) * smoothRange(0.90, 0.72, y);
  addFlush(handMask * 0.28);

  // Feet / heels / toes subtle rosy warmth
  const footMask = smoothRange(0.09, 0.01, y);
  addFlush(footMask * 0.35);

  // Apply gentle concavity AO (keep luminous, never muddy!)
  r *= lerp(1.0, ao, 0.78);
  g *= lerp(1.0, ao, 0.84);
  b *= lerp(1.0, ao, 0.88);

  // Clamp safely into linear range
  origCol[i * 3]     = clamp(r, 0.15, 1.15);
  origCol[i * 3 + 1] = clamp(g, 0.12, 1.12);
  origCol[i * 3 + 2] = clamp(b, 0.10, 1.10);
}

// ---------------------------------------------------------------------------
// 5. Seam-split uniform-scale triplanar UVs (ZERO distortion or stretching!)
//    Each triangle gets the dominant box face (0..5) of its face normal.
//    Vertices shared across triangles with different face axes are cleanly
//    duplicated so there is NEVER a smeared UV triangle anywhere!
// ---------------------------------------------------------------------------
const UV_SCALE = 1.0 / 0.085; // 1 full 1536x1536 tile = 8.5 cm (real photographic human pore scale!)
const newPos = [];
const newNrm = [];
const newUV  = [];
const newCol = [];
const newJnt = [];
const newWgt = [];
const newIdx = [];
const vertMap = new Map();

function getOrAddVert(origV, axis) {
  const key = origV * 6 + axis;
  const hit = vertMap.get(key);
  if (hit !== undefined) return hit;

  const id = newPos.length / 3;
  vertMap.set(key, id);

  const px = origPos[origV * 3];
  const py = origPos[origV * 3 + 1];
  const pz = origPos[origV * 3 + 2];
  newPos.push(px, py, pz);
  newNrm.push(origNrm[origV * 3], origNrm[origV * 3 + 1], origNrm[origV * 3 + 2]);
  newCol.push(origCol[origV * 3], origCol[origV * 3 + 1], origCol[origV * 3 + 2]);
  for (let k = 0; k < 4; k++) {
    newJnt.push(origJnt[origV * 4 + k]);
    newWgt.push(origWgt[origV * 4 + k]);
  }

  let u = 0, v = 0;
  switch (axis) {
    case 0: u = -pz; v = py; break; // +X
    case 1: u =  pz; v = py; break; // -X
    case 2: u =  px; v = -pz; break; // +Y
    case 3: u =  px; v =  pz; break; // -Y
    case 4: u =  px; v = py; break; // +Z (front)
    case 5: u = -px; v = py; break; // -Z (back)
  }
  newUV.push(u * UV_SCALE, v * UV_SCALE);
  return id;
}

for (let i = 0; i < origIdx.length; i += 3) {
  const a = origIdx[i], b = origIdx[i + 1], c = origIdx[i + 2];
  // Compute triangle face normal from rest positions
  const abx = origPos[b * 3] - origPos[a * 3];
  const aby = origPos[b * 3 + 1] - origPos[a * 3 + 1];
  const abz = origPos[b * 3 + 2] - origPos[a * 3 + 2];
  const acx = origPos[c * 3] - origPos[a * 3];
  const acy = origPos[c * 3 + 1] - origPos[a * 3 + 1];
  const acz = origPos[c * 3 + 2] - origPos[a * 3 + 2];
  const fnx = aby * acz - abz * acy;
  const fny = abz * acx - abx * acz;
  const fnz = abx * acy - aby * acx;
  const anx = Math.abs(fnx), any = Math.abs(fny), anz = Math.abs(fnz);
  let axis;
  if (anx >= any && anx >= anz) axis = fnx >= 0 ? 0 : 1;
  else if (any >= anx && any >= anz) axis = fny >= 0 ? 2 : 3;
  else axis = fnz >= 0 ? 4 : 5;

  newIdx.push(getOrAddVert(a, axis), getOrAddVert(b, axis), getOrAddVert(c, axis));
}

const newVertCount = newPos.length / 3;
console.log(`Triplanar UV split: ${origVertCount} -> ${newVertCount} verts (${((newVertCount / origVertCount - 1) * 100).toFixed(1)}% seam verts)`);

// ---------------------------------------------------------------------------
// 6. Append new geometry buffers + embedded PNGs to GLB BIN chunk
// ---------------------------------------------------------------------------
const chunks = [srcBin];
let cursor = srcBin.length;

function pad4() {
  const rem = cursor % 4;
  if (rem) {
    const pad = Buffer.alloc(4 - rem);
    chunks.push(pad);
    cursor += pad.length;
  }
}

function appendBufferView(buf, target) {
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
  const min = new Array(comps).fill(Infinity);
  const max = new Array(comps).fill(-Infinity);
  for (let i = 0; i < arr.length; i += comps) {
    for (let k = 0; k < comps; k++) {
      const val = arr[i + k];
      if (val < min[k]) min[k] = val;
      if (val > max[k]) max[k] = val;
    }
  }
  return { min, max };
}

const posArr = new Float32Array(newPos);
const nrmArr = new Float32Array(newNrm);
const uvArr  = new Float32Array(newUV);
const colArr = new Float32Array(newCol);
const jntArr = jntIsU16 ? new Uint16Array(newJnt) : new Uint8Array(newJnt);
const wgtArr = new Float32Array(newWgt);
const idxArr = new Uint32Array(newIdx);

const bvPos = appendBufferView(Buffer.from(posArr.buffer), 34962);
const bvNrm = appendBufferView(Buffer.from(nrmArr.buffer), 34962);
const bvUV  = appendBufferView(Buffer.from(uvArr.buffer),  34962);
const bvCol = appendBufferView(Buffer.from(colArr.buffer), 34962);
const bvJnt = appendBufferView(Buffer.from(jntArr.buffer), 34962);
const bvWgt = appendBufferView(Buffer.from(wgtArr.buffer), 34962);
const bvIdx = appendBufferView(Buffer.from(idxArr.buffer), 34963);

const pb = boundsOf(posArr, 3);
const addAcc = (bv, compType, count, type, extra = {}) => {
  const idx = gltf.accessors.length;
  gltf.accessors.push({ bufferView: bv, componentType: compType, count, type, ...extra });
  return idx;
};

bodyPrim.attributes = {
  POSITION:   addAcc(bvPos, 5126, newVertCount, 'VEC3', pb),
  NORMAL:     addAcc(bvNrm, 5126, newVertCount, 'VEC3'),
  TEXCOORD_0: addAcc(bvUV,  5126, newVertCount, 'VEC2'),
  COLOR_0:    addAcc(bvCol, 5126, newVertCount, 'VEC3'),
  JOINTS_0:   addAcc(bvJnt, jntIsU16 ? 5123 : 5121, newVertCount, 'VEC4'),
  WEIGHTS_0:  addAcc(bvWgt, 5126, newVertCount, 'VEC4'),
};
bodyPrim.indices = addAcc(bvIdx, 5125, idxArr.length, 'SCALAR');

// Embed PNG textures
const bvAlbedo = appendBufferView(albedoPNG);
const bvNormal = appendBufferView(normalPNG);
const bvRough  = appendBufferView(roughPNG);

gltf.samplers = gltf.samplers || [];
const samplerIdx = gltf.samplers.length;
gltf.samplers.push({
  magFilter: 9729, // LINEAR
  minFilter: 9987, // LINEAR_MIPMAP_LINEAR
  wrapS: 10497,    // REPEAT
  wrapT: 10497,    // REPEAT
});

gltf.images = gltf.images || [];
const imgAlbedo = gltf.images.push({ name: 'skin_albedo', mimeType: 'image/png', bufferView: bvAlbedo }) - 1;
const imgNormal = gltf.images.push({ name: 'skin_normal', mimeType: 'image/png', bufferView: bvNormal }) - 1;
const imgRough  = gltf.images.push({ name: 'skin_roughness', mimeType: 'image/png', bufferView: bvRough }) - 1;

gltf.textures = gltf.textures || [];
const texAlbedo = gltf.textures.push({ sampler: samplerIdx, source: imgAlbedo, name: 'skin_albedo' }) - 1;
const texNormal = gltf.textures.push({ sampler: samplerIdx, source: imgNormal, name: 'skin_normal' }) - 1;
const texRough  = gltf.textures.push({ sampler: samplerIdx, source: imgRough, name: 'skin_roughness' }) - 1;

// Update MAT_Skin with full PBR maps + subtle warm specular sheen!
const skinMat = gltf.materials[0];
skinMat.pbrMetallicRoughness = {
  baseColorFactor: [1.0, 1.0, 1.0, 1.0],
  baseColorTexture: { index: texAlbedo, texCoord: 0 },
  metallicFactor: 0.0,
  roughnessFactor: 1.0,
  metallicRoughnessTexture: { index: texRough, texCoord: 0 },
};
skinMat.normalTexture = { index: texNormal, texCoord: 0, scale: 0.38 };
skinMat.extensions = {
  KHR_materials_specular: {
    specularFactor: 0.42,
    specularColorFactor: [1.0, 0.94, 0.90],
  },
};
gltf.extensionsUsed = Array.from(new Set([...(gltf.extensionsUsed || []), 'KHR_materials_specular']));

// Slightly enrich iris color so eyes sparkle vividly next to realistic skin!
const irisMat = gltf.materials.find((m) => m.name === 'MAT_Eye_Iris');
if (irisMat) {
  irisMat.pbrMetallicRoughness.baseColorFactor = [0.16, 0.34, 0.52, 1.0];
  irisMat.pbrMetallicRoughness.roughnessFactor = 0.05;
}

// Assemble binary GLB (4-byte aligned JSON & BIN chunks)
pad4();
const finalBin = Buffer.concat(chunks);
gltf.buffers[0].byteLength = finalBin.length;

let jsonBuf = Buffer.from(JSON.stringify(gltf), 'utf8');
const jPad = (4 - (jsonBuf.length % 4)) % 4;
if (jPad) jsonBuf = Buffer.concat([jsonBuf, Buffer.alloc(jPad, 0x20)]); // space-pad JSON chunk per spec

const totalLen = 12 + 8 + jsonBuf.length + 8 + finalBin.length;
const header = Buffer.alloc(12);
header.writeUInt32LE(0x46546c67, 0); // 'glTF'
header.writeUInt32LE(2, 4);          // version 2
header.writeUInt32LE(totalLen, 8);

const jHdr = Buffer.alloc(8);
jHdr.writeUInt32LE(jsonBuf.length, 0);
jHdr.writeUInt32LE(0x4e4f534a, 4);   // 'JSON'

const bHdr = Buffer.alloc(8);
bHdr.writeUInt32LE(finalBin.length, 0);
bHdr.writeUInt32LE(0x004e4942, 4);   // 'BIN\0'

const outBuf = Buffer.concat([header, jHdr, jsonBuf, bHdr, finalBin]);
fs.writeFileSync(OUT_GLB, outBuf);
console.log(`SUCCESS: wrote ${OUT_GLB} (${(outBuf.length / (1024 * 1024)).toFixed(2)} MB)`);
console.log(`  Textures embedded: ${gltf.textures.length} (albedo, normal, metallicRoughness)`);
console.log(`  Skin joints: ${gltf.skins[0].joints.length}, Animations: ${gltf.animations.map((a) => a.name).join(', ')}`);
