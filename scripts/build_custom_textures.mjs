#!/usr/bin/env node
/**
 * Generate crisp procedural PBR texture sets for the bespoke from-scratch medieval outfit:
 *   - quilted_oxblood (1024x1024 diamond-quilted burgundy linen gambeson)
 *   - slate_wool      (512x512 dark warm charcoal twill hose)
 *   - pine_cloak      (512x512 deep forest-pine felted wool mantle)
 *   - espresso_leather(512x512 rich dark oiled leather riding boots)
 *   - cognac_belt     (512x512 warm chestnut saddle leather belt & pouch)
 */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const OUT = path.join(process.cwd(), 'assets/textures/medieval/custom');
fs.mkdirSync(OUT, { recursive: true });

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c ^= buf[i];
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
  }
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(t, d) {
  const len = Buffer.alloc(4); len.writeUInt32BE(d.length, 0);
  const tag = Buffer.from(t, 'ascii');
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(Buffer.concat([tag, d])), 0);
  return Buffer.concat([len, tag, d, crc]);
}
function savePNG(filePath, w, h, rgb) {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; ihdr[9] = 2; // RGB8
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) {
    const ro = y * (w * 3 + 1);
    raw[ro] = 0;
    rgb.copy(raw, ro + 1, y * w * 3, (y + 1) * w * 3);
  }
  const idat = zlib.deflateSync(raw, { level: 6 });
  fs.writeFileSync(filePath, Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk('IHDR', ihdr), chunk('IDAT', idat), chunk('IEND', Buffer.alloc(0)),
  ]));
}

const hash = (x, y) => {
  const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return n - Math.floor(n);
};
// Tileable value noise on period P
function tnoise(x, y, p) {
  const ix = Math.floor(x), iy = Math.floor(y);
  const fx = x - ix, fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
  const m = (v) => ((v % p) + p) % p;
  const a = hash(m(ix), m(iy)), b = hash(m(ix + 1), m(iy));
  const c = hash(m(ix), m(iy + 1)), d = hash(m(ix + 1), m(iy + 1));
  return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy;
}
function tfbm(u, v, baseFreq) {
  let s = 0, a = 0.5, f = baseFreq;
  for (let i = 0; i < 4; i++) {
    s += a * tnoise(u * f, v * f, f);
    f *= 2; a *= 0.5;
  }
  return s;
}
const clamp = (x, lo = 0, hi = 1) => (x < lo ? lo : x > hi ? hi : x);
const u8 = (x) => clamp(Math.round(x * 255), 0, 255);

function heightToNormal(hMap, w, h, strength) {
  const out = Buffer.alloc(w * h * 3);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const l = hMap[y * w + ((x - 1 + w) % w)];
      const r = hMap[y * w + ((x + 1) % w)];
      const u = hMap[((y - 1 + h) % h) * w + x];
      const d = hMap[((y + 1) % h) * w + x];
      let nx = (l - r) * strength;
      let ny = (u - d) * strength;
      let nz = 1.0;
      const len = Math.hypot(nx, ny, nz);
      nx /= len; ny /= len; nz /= len;
      const o = (y * w + x) * 3;
      out[o] = u8(nx * 0.5 + 0.5);
      out[o + 1] = u8(ny * 0.5 + 0.5);
      out[o + 2] = u8(nz * 0.5 + 0.5);
    }
  }
  return out;
}

function writeSet(name, size, evalFn, normalStrength) {
  const alb = Buffer.alloc(size * size * 3);
  const rgh = Buffer.alloc(size * size * 3);
  const hMap = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const res = evalFn(u, v);
      const o = (y * size + x) * 3;
      alb[o] = u8(res.r); alb[o + 1] = u8(res.g); alb[o + 2] = u8(res.b);
      const rv = u8(res.rough);
      rgh[o] = rv; rgh[o + 1] = rv; rgh[o + 2] = rv;
      hMap[y * size + x] = res.h;
    }
  }
  const nrm = heightToNormal(hMap, size, size, normalStrength);
  savePNG(path.join(OUT, `${name}_albedo.png`), size, size, alb);
  savePNG(path.join(OUT, `${name}_roughness.png`), size, size, rgh);
  savePNG(path.join(OUT, `${name}_normal.png`), size, size, nrm);
  console.log(`Generated ${name} (${size}x${size})`);
}

// 1. Quilted Oxblood Gambeson (1024x1024 — crisp padded diamond quilting + subtle linen weave!)
writeSet('quilted_oxblood', 1024, (u, v) => {
  const freq = 10;
  const du = Math.abs((((u + v) * freq) % 1 + 1) % 1 - 0.5) * 2;
  const dv = Math.abs((((u - v) * freq) % 1 + 1) % 1 - 0.5) * 2;
  // Smooth pillowed diamond puff height (0 at seam, 1 at center)
  const dEdge = Math.min(du, dv);
  const puff = Math.pow(clamp(dEdge / 0.92), 0.45);
  // Subtle stitch groove & thread dashes right along seam
  const seam = dEdge < 0.055 ? 1 - dEdge / 0.055 : 0;
  const dash = (((u * freq * 16) % 1) < 0.55) ? 1 : 0;
  const stitch = dEdge < 0.025 ? dash : 0;

  // Fine woven linen threads
  const weave = 0.5 + 0.25 * Math.sin(u * Math.PI * 2 * 160) * Math.sin(v * Math.PI * 2 * 160);
  const mottle = tfbm(u, v, 8);
  const ao = 0.62 + 0.38 * puff - 0.16 * seam;

  // Rich oxblood / burgundy dye
  let r = (0.39 + 0.09 * mottle + 0.03 * weave) * ao;
  let g = (0.105 + 0.028 * mottle + 0.01 * weave) * ao;
  let b = (0.115 + 0.025 * mottle + 0.01 * weave) * ao;
  // Subtle dark linen thread stitch
  if (stitch > 0.5) { r *= 0.62; g *= 0.60; b *= 0.58; }

  return { r, g, b, rough: 0.78 + 0.14 * (1 - puff), h: puff * 0.85 + weave * 0.06 - seam * 0.22 };
}, 5.5);

// 2. Slate-Charcoal Wool Twill (512x512)
writeSet('slate_wool', 512, (u, v) => {
  const twill = 0.5 + 0.5 * Math.sin((u * 96 + v * 96) * Math.PI * 2);
  const cross = 0.5 + 0.5 * Math.sin((u * 96 - v * 96) * Math.PI * 2);
  const n = tfbm(u, v, 10);
  const base = 0.16 + 0.04 * twill + 0.015 * cross + 0.045 * n;
  return { r: base * 1.02, g: base * 0.99, b: base * 0.95, rough: 0.84 + 0.10 * n, h: twill * 0.35 + cross * 0.15 + n * 0.4 };
}, 3.2);

// 3. Deep Forest-Pine Felted Wool Cloak (512x512)
writeSet('pine_cloak', 512, (u, v) => {
  const twill = 0.5 + 0.5 * Math.sin((u * 72 + v * 72) * Math.PI * 2);
  const n = tfbm(u, v, 8);
  const n2 = tfbm(u + 0.31, v + 0.17, 16);
  const f = 0.80 + 0.24 * n + 0.10 * twill + 0.08 * n2;
  return { r: 0.115 * f, g: 0.205 * f, b: 0.145 * f, rough: 0.86 + 0.10 * n2, h: twill * 0.30 + n * 0.40 + n2 * 0.25 };
}, 3.6);

// 4. Espresso Oiled Leather Riding Boots (512x512)
writeSet('espresso_leather', 512, (u, v) => {
  const grain = tfbm(u, v, 16);
  const cell = tfbm(u + 0.13, v + 0.41, 32);
  const f = 0.72 + 0.36 * grain + 0.16 * cell;
  return { r: 0.165 * f, g: 0.105 * f, b: 0.072 * f, rough: 0.36 + 0.24 * cell, h: grain * 0.55 + cell * 0.35 };
}, 4.0);

// 5. Cognac Saddle Leather Belt & Pouch (512x512)
writeSet('cognac_belt', 512, (u, v) => {
  const grain = tfbm(u, v, 14);
  const cell = tfbm(u + 0.22, v + 0.67, 28);
  const f = 0.76 + 0.32 * grain + 0.14 * cell;
  return { r: 0.34 * f, g: 0.195 * f, b: 0.105 * f, rough: 0.40 + 0.22 * cell, h: grain * 0.50 + cell * 0.35 };
}, 3.8);

console.log('ALL custom medieval PBR textures built in', OUT);
