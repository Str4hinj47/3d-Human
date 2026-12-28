import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const OUT = path.resolve('assets/textures/medieval');
fs.mkdirSync(OUT, { recursive: true });

function crc32(buf) {
  let c = -1;
  for (let i = 0; i < buf.length; i++) { c ^= buf[i]; for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1)); }
  return (c ^ -1) >>> 0;
}
function chunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length, 0);
  const t = Buffer.from(type, 'ascii');
  const c = Buffer.alloc(4); c.writeUInt32BE(crc32(Buffer.concat([t, data])), 0);
  return Buffer.concat([len, t, data, c]);
}
function writePng(filePath, w, h, rgb) {
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) { raw[y * (w * 3 + 1)] = 0; rgb.copy(raw, y * (w * 3 + 1) + 1, y * w * 3, (y + 1) * w * 3); }
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 2;
  fs.writeFileSync(filePath, Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw, { level: 6 })), chunk('IEND', Buffer.alloc(0))]));
}
function hash2(ix, iy, p, seed) {
  const x = ((ix % p) + p) % p, y = ((iy % p) + p) % p;
  let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(seed, 2246822519);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967295;
}
function vnoise(u, v, p, seed) {
  const x = u * p, y = v * p, ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
  const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
  const a = hash2(ix, iy, p, seed), b = hash2(ix + 1, iy, p, seed);
  const c = hash2(ix, iy + 1, p, seed), d = hash2(ix + 1, iy + 1, p, seed);
  return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
}
function fbm(u, v, bp, oct, seed) {
  let s = 0, a = 0.5, n = 0, p = bp;
  for (let i = 0; i < oct; i++) { s += a * vnoise(u, v, p, seed + i * 31); n += a; a *= 0.5; p *= 2; }
  return s / n;
}
const clamp01 = (x) => (x < 0 ? 0 : x > 1 ? 1 : x);
const u8 = (x) => Math.max(0, Math.min(255, Math.round(x * 255)));

function heightToNormal(height, w, h, strength) {
  const out = Buffer.alloc(w * h * 3);
  const at = (x, y) => height[((y + h) % h) * w + ((x + w) % w)];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const dx = (at(x + 1, y) - at(x - 1, y)) * strength;
    const dy = (at(x, y + 1) - at(x, y - 1)) * strength;
    const inv = 1 / Math.sqrt(dx * dx + dy * dy + 1);
    const i = (y * w + x) * 3;
    out[i] = u8((-dx * inv) * 0.5 + 0.5);
    out[i + 1] = u8((dy * inv) * 0.5 + 0.5);
    out[i + 2] = u8(inv * 0.5 + 0.5);
  }
  return out;
}

// 1) Razor-sharp 1024x1024 olive-moss tunic atlas matching image-13.png EXACTLY!
//    UV matches Blender orthographic projection: x = (u * 0.70 - 0.35), z = (v * 0.96 + 0.56)
//    Two razor-sharp anti-aliased cream woven diamond-braid ribbons at |x| = 0.104 (width = 0.044)!
const W = 1024, H = 1024;
const alb = Buffer.alloc(W * H * 3);
const rgh = Buffer.alloc(W * H * 3);
const hgt = new Float32Array(W * H);

const BAND_CENTER = 0.104;
const BAND_HALF = 0.022;

for (let y = 0; y < H; y++) {
  const v = 1.0 - y / H; // V=1 top (shoulders), V=0 bottom (hem)
  for (let x = 0; x < W; x++) {
    const u = x / W;
    const wx = u * 0.70 - 0.35;
    const ax = Math.abs(wx);

    // Fine olive-moss wool base
    const warp = Math.sin(u * Math.PI * 2 * 360) * 0.5 + 0.5;
    const weft = Math.sin(v * Math.PI * 2 * 360) * 0.5 + 0.5;
    const weave = 0.5 + (warp - 0.5) * 0.08 + (weft - 0.5) * 0.08;
    const felt = fbm(u, v, 32, 4, 701);
    const blotch = fbm(u, v, 8, 4, 709);
    const grain = vnoise(u, v, 256, 719);
    const mod = 0.87 + (weave - 0.5) * 0.14 + (felt - 0.5) * 0.18 + (blotch - 0.5) * 0.14 + (grain - 0.5) * 0.05;

    let r = 0.420 * mod;
    let g = 0.428 * mod;
    let b = 0.205 * mod;
    let hval = felt * 0.45 + (weave - 0.5) * 0.30 + grain * 0.15;
    let rval = 0.89 + (grain - 0.5) * 0.06;

    // Subtle hem stitched border (bottom ~2%!)
    const hemDist = Math.abs(v - 0.075);
    if (hemDist < 0.008) {
      r *= 0.84; g *= 0.84; b *= 0.84;
      hval += 0.12;
    }

    // Razor-sharp anti-aliased cream woven embroidered vertical bands!
    const distFromBand = Math.abs(ax - BAND_CENTER) - BAND_HALF;
    // 1.5-pixel anti-alias transition
    const aa = clamp01(1.0 - (distFromBand / 0.0022));
    if (aa > 0.001) {
      const bu = clamp01((ax - (BAND_CENTER - BAND_HALF)) / (2 * BAND_HALF)); // 0..1 across ribbon
      const bv = (v * 26.0) % 1.0; // repeating diamond braid vertically
      const dx = Math.abs(bu - 0.5);
      const dy = Math.abs(bv - 0.5);
      // Authentic historic interlocking border + diamond/lozenge motif!
      const edgeLine = bu < 0.085 || bu > 0.915;
      const innerLine = (bu > 0.14 && bu < 0.19) || (bu > 0.81 && bu < 0.86);
      const d1 = Math.abs((dx * 1.45 + dy) - 0.42) < 0.085;
      const d2 = (dx * 1.45 + dy) < 0.14;
      const motif = edgeLine || innerLine || d1 || d2;
      const tmod = 0.93 + (felt - 0.5) * 0.10 + (grain - 0.5) * 0.06;
      const tr = (motif ? 0.44 : 0.79) * tmod;
      const tg = (motif ? 0.42 : 0.75) * tmod;
      const tb = (motif ? 0.34 : 0.63) * tmod;
      r = r * (1 - aa) + tr * aa;
      g = g * (1 - aa) + tg * aa;
      b = b * (1 - aa) + tb * aa;
      hval = hval * (1 - aa) + (motif ? 0.72 : 0.52) * aa;
      rval = rval * (1 - aa) + 0.84 * aa;
    }

    const i = (y * W + x) * 3;
    alb[i] = u8(r); alb[i + 1] = u8(g); alb[i + 2] = u8(b);
    rgh[i] = rgh[i + 1] = rgh[i + 2] = u8(clamp01(rval));
    hgt[y * W + x] = hval;
  }
}

writePng(path.join(OUT, 'tunic_atlas_albedo.png'), W, H, alb);
writePng(path.join(OUT, 'tunic_atlas_roughness.png'), W, H, rgh);
writePng(path.join(OUT, 'tunic_atlas_normal.png'), W, H, heightToNormal(hgt, W, H, 1.55));
console.log('Generated razor-sharp tunic_atlas (1024x1024)!');
