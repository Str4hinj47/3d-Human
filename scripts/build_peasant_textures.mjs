import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const OUT = 'assets/textures/medieval/peasant';
fs.mkdirSync(OUT, { recursive: true });

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c ^= buf[i];
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (c & 1 ? 0xedb88320 : 0);
  }
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length, 0);
  const td = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(td), 0);
  return Buffer.concat([len, td, crc]);
}
function savePng(file, W, H, rgb) {
  const raw = Buffer.alloc(H * (1 + W * 3));
  for (let y = 0; y < H; y++) {
    raw[y * (1 + W * 3)] = 0;
    rgb.copy(raw, y * (1 + W * 3) + 1, y * W * 3, (y + 1) * W * 3);
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(W, 0); ihdr.writeUInt32BE(H, 4);
  ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const out = Buffer.concat([sig, chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw, { level: 6 })), chunk('IEND', Buffer.alloc(0))]);
  fs.writeFileSync(file, out);
}

function hash2(ix, iy, seed) {
  let n = Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041);
  n = (n ^ (n >>> 13)) >>> 0;
  n = Math.imul(n, 1274126177) >>> 0;
  return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
}
function valueNoise(x, y, px, py, seed) {
  const x0 = Math.floor(x), y0 = Math.floor(y);
  const fx = x - x0, fy = y - y0;
  const u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy);
  const ix0 = ((x0 % px) + px) % px, ix1 = (ix0 + 1) % px;
  const iy0 = ((y0 % py) + py) % py, iy1 = (iy0 + 1) % py;
  const a = hash2(ix0, iy0, seed), b = hash2(ix1, iy0, seed);
  const c = hash2(ix0, iy1, seed), d = hash2(ix1, iy1, seed);
  return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v;
}
function fbm(u, v, baseFreq, octaves, seed) {
  let sum = 0, amp = 0.5, norm = 0;
  for (let i = 0; i < octaves; i++) {
    const f = baseFreq << i;
    sum += amp * valueNoise(u * f, v * f, f, f, seed + i * 31);
    norm += amp;
    amp *= 0.5;
  }
  return sum / norm;
}
function heightToNormal(Harr, W, H, strength) {
  const out = Buffer.alloc(W * H * 3);
  const at = (x, y) => Harr[(((y % H) + H) % H) * W + (((x % W) + W) % W)];
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const dx = (at(x + 1, y) - at(x - 1, y)) * strength;
      const dy = (at(x, y + 1) - at(x, y - 1)) * strength;
      let nx = -dx, ny = dy, nz = 1;
      const l = Math.hypot(nx, ny, nz);
      nx /= l; ny /= l; nz /= l;
      const i = (y * W + x) * 3;
      out[i] = Math.max(0, Math.min(255, Math.round((nx * 0.5 + 0.5) * 255)));
      out[i + 1] = Math.max(0, Math.min(255, Math.round((ny * 0.5 + 0.5) * 255)));
      out[i + 2] = Math.max(0, Math.min(255, Math.round((nz * 0.5 + 0.5) * 255)));
    }
  }
  return out;
}
function clamp01(x) { return Math.max(0, Math.min(1, x)); }

function buildSet(name, W, H, normalStrength, fn) {
  const alb = Buffer.alloc(W * H * 3);
  const rgh = Buffer.alloc(W * H * 3);
  const hgt = new Float32Array(W * H);
  for (let y = 0; y < H; y++) {
    const v = y / H;
    for (let x = 0; x < W; x++) {
      const u = x / W;
      const [r, g, b, rough, h] = fn(u, v);
      const i = (y * W + x) * 3;
      alb[i] = Math.round(clamp01(r) * 255);
      alb[i + 1] = Math.round(clamp01(g) * 255);
      alb[i + 2] = Math.round(clamp01(b) * 255);
      const rg = Math.round(clamp01(rough) * 255);
      rgh[i] = rg; rgh[i + 1] = rg; rgh[i + 2] = rg;
      hgt[y * W + x] = h;
    }
  }
  savePng(path.join(OUT, `${name}_albedo.png`), W, H, alb);
  savePng(path.join(OUT, `${name}_roughness.png`), W, H, rgh);
  savePng(path.join(OUT, `${name}_normal.png`), W, H, heightToNormal(hgt, W, H, normalStrength));
  console.log(`Generated ${name} (${W}x${H})`);
}

// 1. Homespun unbleached oatmeal linen (organic slubbed warp/weft + earthy wear)
buildSet('oat_linen', 512, 512, 3.2, (u, v) => {
  const warp = 0.5 + 0.5 * Math.sin((u * 96 + fbm(u, v, 8, 2, 11) * 0.5) * Math.PI * 2);
  const weft = 0.5 + 0.5 * Math.sin((v * 92 + fbm(u, v, 8, 2, 23) * 0.5) * Math.PI * 2);
  const slubX = fbm(u * 0.25, v * 3.0, 12, 2, 37);
  const slubY = fbm(u * 3.0, v * 0.25, 12, 2, 41);
  const cloud = fbm(u, v, 5, 4, 53);
  const weave = (warp * 0.5 + weft * 0.5) * 0.14 + (slubX * 0.06 + slubY * 0.05);
  const dirt = (cloud - 0.5) * 0.12;
  const r = 0.77 + dirt + (weave - 0.08) * 0.35;
  const g = 0.70 + dirt * 0.95 + (weave - 0.08) * 0.32;
  const b = 0.57 + dirt * 0.85 + (weave - 0.08) * 0.28;
  return [r, g, b, 0.90 - weave * 0.18, weave * 2.2 + cloud * 0.4];
});

// 2. Weathered olive-umber coarse wool jerkin/vest
buildSet('olive_jerkin', 512, 512, 3.5, (u, v) => {
  const n1 = fbm(u, v, 6, 4, 101);
  const n2 = fbm(u, v, 24, 3, 131);
  const twill = 0.5 + 0.5 * Math.sin(((u + v) * 84 + n1 * 1.4) * Math.PI * 2);
  const felt = n2 * 0.14 + twill * 0.05 + (n1 - 0.5) * 0.10;
  return [0.29 + felt * 0.42, 0.31 + felt * 0.42, 0.21 + felt * 0.30, 0.92, felt * 2.4 + n1 * 0.6];
});

// 3. Earthy russet-brown coarse wool hose/trousers
buildSet('russet_wool', 512, 512, 3.4, (u, v) => {
  const n1 = fbm(u, v, 6, 4, 211);
  const n2 = fbm(u, v, 28, 3, 223);
  const twill = 0.5 + 0.5 * Math.sin(((u - v) * 90 + n1 * 1.2) * Math.PI * 2);
  const h = n2 * 0.14 + twill * 0.055 + (n1 - 0.5) * 0.11;
  return [0.39 + h * 0.48, 0.28 + h * 0.34, 0.20 + h * 0.24, 0.92, h * 2.4 + n1 * 0.5];
});

// 4. Braided natural hemp rope belt & lacing
buildSet('hemp_rope', 512, 512, 4.8, (u, v) => {
  const twist = 0.5 + 0.5 * Math.sin(((u * 6 + v * 18) + fbm(u, v, 8, 2, 307) * 0.6) * Math.PI * 2);
  const fiber = fbm(u * 4, v * 0.6, 16, 3, 317);
  const grain = 0.5 + 0.5 * Math.sin((u * 48 + fiber * 3.0) * Math.PI * 2);
  const shade = twist * 0.22 + fiber * 0.12 + grain * 0.05 - 0.14;
  return [0.62 + shade * 0.55, 0.52 + shade * 0.46, 0.35 + shade * 0.34, 0.95, twist * 0.8 + fiber * 0.35 + grain * 0.12];
});

// 5. Worn oiled walnut rawhide leather (boots, trim & drawstring pouch)
buildSet('worn_rawhide', 512, 512, 3.6, (u, v) => {
  const n1 = fbm(u, v, 5, 4, 409);
  const pebble = fbm(u, v, 24, 3, 419);
  const scuff = Math.max(0, fbm(u * 2.0, v * 0.5, 10, 3, 431) - 0.55) * 0.35;
  const h = pebble * 0.22 + n1 * 0.15 - scuff * 0.2;
  const r = 0.27 + (n1 - 0.5) * 0.10 + pebble * 0.06 + scuff * 0.22;
  const g = 0.18 + (n1 - 0.5) * 0.08 + pebble * 0.04 + scuff * 0.16;
  const b = 0.12 + (n1 - 0.5) * 0.05 + pebble * 0.03 + scuff * 0.11;
  return [r, g, b, 0.62 + (1 - n1) * 0.22 + scuff * 0.15, h * 2.0];
});
