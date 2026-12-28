import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const OUT = path.resolve('assets/textures/medieval');
fs.mkdirSync(OUT, { recursive: true });

// Minimal dependency-free PNG writer (RGB 8-bit)
function crc32(buf) {
  let c = -1;
  for (let i = 0; i < buf.length; i++) {
    c ^= buf[i];
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
  }
  return (c ^ -1) >>> 0;
}
function chunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length, 0);
  const t = Buffer.from(type, 'ascii');
  const c = Buffer.alloc(4);
  c.writeUInt32BE(crc32(Buffer.concat([t, data])), 0);
  return Buffer.concat([len, t, data, c]);
}
function writePng(filePath, w, h, rgb) {
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) {
    raw[y * (w * 3 + 1)] = 0;
    rgb.copy(raw, y * (w * 3 + 1) + 1, y * w * 3, (y + 1) * w * 3);
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const png = Buffer.concat([sig, chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw, { level: 6 })), chunk('IEND', Buffer.alloc(0))]);
  fs.writeFileSync(filePath, png);
}

// Tileable value noise + fBM
function hash2(ix, iy, p, seed) {
  const x = ((ix % p) + p) % p;
  const y = ((iy % p) + p) % p;
  let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(seed, 2246822519);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967295;
}
function vnoise(u, v, p, seed) {
  const x = u * p, y = v * p;
  const ix = Math.floor(x), iy = Math.floor(y);
  const fx = x - ix, fy = y - iy;
  const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
  const a = hash2(ix, iy, p, seed);
  const b = hash2(ix + 1, iy, p, seed);
  const c = hash2(ix, iy + 1, p, seed);
  const d = hash2(ix + 1, iy + 1, p, seed);
  return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
}
function fbm(u, v, baseP, octaves, seed) {
  let s = 0, a = 0.5, norm = 0, p = baseP;
  for (let i = 0; i < octaves; i++) {
    s += a * vnoise(u, v, p, seed + i * 31);
    norm += a; a *= 0.5; p *= 2;
  }
  return s / norm;
}

const clamp01 = (x) => (x < 0 ? 0 : x > 1 ? 1 : x);
const u8 = (x) => Math.max(0, Math.min(255, Math.round(x * 255)));

function heightToNormal(height, w, h, strength) {
  const out = Buffer.alloc(w * h * 3);
  const at = (x, y) => height[((y + h) % h) * w + ((x + w) % w)];
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const dx = (at(x + 1, y) - at(x - 1, y)) * strength;
      const dy = (at(x, y + 1) - at(x, y - 1)) * strength;
      const inv = 1 / Math.sqrt(dx * dx + dy * dy + 1);
      const i = (y * w + x) * 3;
      out[i]     = u8((-dx * inv) * 0.5 + 0.5);
      out[i + 1] = u8(( dy * inv) * 0.5 + 0.5);
      out[i + 2] = u8((inv) * 0.5 + 0.5);
    }
  }
  return out;
}

function saveSet(prefix, w, h, albedo, rough, height, normalStrength) {
  writePng(path.join(OUT, `${prefix}_albedo.png`), w, h, albedo);
  writePng(path.join(OUT, `${prefix}_roughness.png`), w, h, rough);
  writePng(path.join(OUT, `${prefix}_normal.png`), w, h, heightToNormal(height, w, h, normalStrength));
  console.log(`Generated ${prefix} (${w}x${h})`);
}

const S = 512;

// 1) LINEN — soft pale warm heather-stone / unbleached medieval shirt (matches image-12.png!)
// Fine velvety micro-weave (±4% contrast!), natural soft creasing & subtle worn shading — NO heavy black grid!
{
  const alb = Buffer.alloc(S * S * 3);
  const rgh = Buffer.alloc(S * S * 3);
  const hgt = new Float32Array(S * S);
  for (let y = 0; y < S; y++) {
    const v = y / S;
    for (let x = 0; x < S; x++) {
      const u = x / S;
      const warp = Math.sin(u * Math.PI * 2 * 192) * 0.5 + 0.5;
      const weft = Math.sin(v * Math.PI * 2 * 192) * 0.5 + 0.5;
      const weave = 0.5 + (warp - 0.5) * 0.08 + (weft - 0.5) * 0.08;
      const slubX = fbm(u * 0.25, v * 2.0, 16, 3, 11);
      const slubY = fbm(u * 2.0, v * 0.25, 16, 3, 23);
      const blotch = fbm(u, v, 6, 4, 37);
      const grain = vnoise(u, v, 128, 41);
      // Soft natural linen tone (warm stone gray-ivory #b9b3a7)
      const mod = 0.90 + (weave - 0.5) * 0.14 + (slubX - 0.5) * 0.05 + (slubY - 0.5) * 0.05 + (blotch - 0.5) * 0.12 + (grain - 0.5) * 0.04;
      const dirt = blotch < 0.22 ? (0.22 - blotch) * 0.45 : 0.0;
      const i = (y * S + x) * 3;
      alb[i]     = u8((0.725 * mod) * (1 - dirt) + 0.34 * dirt);
      alb[i + 1] = u8((0.702 * mod) * (1 - dirt) + 0.31 * dirt);
      alb[i + 2] = u8((0.658 * mod) * (1 - dirt) + 0.27 * dirt);
      const rv = clamp01(0.88 + (grain - 0.5) * 0.08 - (weave - 0.5) * 0.05);
      rgh[i] = rgh[i + 1] = rgh[i + 2] = u8(rv);
      hgt[y * S + x] = 0.5 + (weave - 0.5) * 0.35 + (slubX + slubY - 1.0) * 0.15 + (grain - 0.5) * 0.15;
    }
  }
  saveSet('linen', S, S, alb, rgh, hgt, 1.35);
}

// 2) WOOL — rich dark espresso-umber matte felted trousers (NO diagonal striping!)
{
  const alb = Buffer.alloc(S * S * 3);
  const rgh = Buffer.alloc(S * S * 3);
  const hgt = new Float32Array(S * S);
  for (let y = 0; y < S; y++) {
    const v = y / S;
    for (let x = 0; x < S; x++) {
      const u = x / S;
      const felt = fbm(u, v, 32, 4, 101);
      const blotch = fbm(u, v, 8, 4, 113);
      const fiber = vnoise(u, v, 192, 127);
      const warp = Math.sin(u * Math.PI * 2 * 160) * 0.03;
      const weft = Math.sin(v * Math.PI * 2 * 160) * 0.03;
      const mod = 0.85 + (felt - 0.5) * 0.24 + (blotch - 0.5) * 0.18 + (fiber - 0.5) * 0.12 + warp + weft;
      const i = (y * S + x) * 3;
      alb[i]     = u8(0.265 * mod);
      alb[i + 1] = u8(0.215 * mod);
      alb[i + 2] = u8(0.175 * mod);
      const rv = clamp01(0.92 + (fiber - 0.5) * 0.08);
      rgh[i] = rgh[i + 1] = rgh[i + 2] = u8(rv);
      hgt[y * S + x] = felt * 0.55 + fiber * 0.30 + (warp + weft) * 1.2;
    }
  }
  saveSet('wool', S, S, alb, rgh, hgt, 1.5);
}

// 3) LEATHER — rich oiled cognac-chestnut belt & boots (matches image-12.png & image-13.png!)
{
  const alb = Buffer.alloc(S * S * 3);
  const rgh = Buffer.alloc(S * S * 3);
  const hgt = new Float32Array(S * S);
  for (let y = 0; y < S; y++) {
    const v = y / S;
    for (let x = 0; x < S; x++) {
      const u = x / S;
      const grain = fbm(u, v, 40, 3, 211);
      const macro = fbm(u, v, 6, 4, 223);
      const pores = vnoise(u, v, 160, 229);
      const crease = Math.abs(fbm(u * 0.5, v * 2.5, 10, 3, 239) - 0.5);
      const mod = 0.80 + (macro - 0.5) * 0.34 + (grain - 0.5) * 0.14 + (crease < 0.04 ? -0.16 : 0.0);
      const i = (y * S + x) * 3;
      alb[i]     = u8(0.365 * mod);
      alb[i + 1] = u8(0.228 * mod);
      alb[i + 2] = u8(0.142 * mod);
      const rv = clamp01(0.46 + (1.0 - macro) * 0.18 + (pores - 0.5) * 0.10 + (crease < 0.04 ? 0.14 : 0));
      rgh[i] = rgh[i + 1] = rgh[i + 2] = u8(rv);
      hgt[y * S + x] = grain * 0.45 + pores * 0.25 + (crease < 0.04 ? -0.35 : 0);
    }
  }
  saveSet('leather', S, S, alb, rgh, hgt, 1.8);
}

// 4) TUNIC — rich muted olive-moss heavy medieval wool (matches image-13.png!)
{
  const alb = Buffer.alloc(S * S * 3);
  const rgh = Buffer.alloc(S * S * 3);
  const hgt = new Float32Array(S * S);
  for (let y = 0; y < S; y++) {
    const v = y / S;
    for (let x = 0; x < S; x++) {
      const u = x / S;
      const warp = Math.sin(u * Math.PI * 2 * 180) * 0.5 + 0.5;
      const weft = Math.sin(v * Math.PI * 2 * 180) * 0.5 + 0.5;
      const weave = 0.5 + (warp - 0.5) * 0.09 + (weft - 0.5) * 0.09;
      const felt = fbm(u, v, 24, 4, 307);
      const blotch = fbm(u, v, 6, 4, 313);
      const grain = vnoise(u, v, 160, 331);
      const mod = 0.86 + (weave - 0.5) * 0.16 + (felt - 0.5) * 0.20 + (blotch - 0.5) * 0.16 + (grain - 0.5) * 0.06;
      const i = (y * S + x) * 3;
      // Authentic medieval olive-moss wool (#686b35)
      alb[i]     = u8(0.415 * mod);
      alb[i + 1] = u8(0.425 * mod);
      alb[i + 2] = u8(0.205 * mod);
      const rv = clamp01(0.89 + (grain - 0.5) * 0.07);
      rgh[i] = rgh[i + 1] = rgh[i + 2] = u8(rv);
      hgt[y * S + x] = felt * 0.45 + (weave - 0.5) * 0.35 + grain * 0.20;
    }
  }
  saveSet('tunic', S, S, alb, rgh, hgt, 1.4);
}

// 5) TRIM — ornate cream/beige woven medieval embroidery stripe for Outfit-fbx tunic (matches image-13.png!)
{
  const alb = Buffer.alloc(S * S * 3);
  const rgh = Buffer.alloc(S * S * 3);
  const hgt = new Float32Array(S * S);
  for (let y = 0; y < S; y++) {
    const v = y / S;
    for (let x = 0; x < S; x++) {
      const u = x / S;
      // Subtle geometric diamond braid repeating vertically along V, framed by thin borders along U
      const ux = (u * 8) % 1;
      const vy = (v * 16) % 1;
      const dx = Math.abs(ux - 0.5);
      const dy = Math.abs(vy - 0.5);
      const diamond = Math.abs((dx + dy) - 0.36) < 0.075 || (dx + dy < 0.14);
      const border = ux < 0.09 || ux > 0.91 || (ux > 0.14 && ux < 0.18) || (ux > 0.82 && ux < 0.86);
      const grain = vnoise(u, v, 160, 419);
      const felt = fbm(u, v, 20, 3, 421);
      const isDark = diamond || border;
      const baseR = isDark ? 0.44 : 0.78;
      const baseG = isDark ? 0.42 : 0.74;
      const baseB = isDark ? 0.33 : 0.62;
      const mod = 0.92 + (felt - 0.5) * 0.12 + (grain - 0.5) * 0.08;
      const i = (y * S + x) * 3;
      alb[i]     = u8(baseR * mod);
      alb[i + 1] = u8(baseG * mod);
      alb[i + 2] = u8(baseB * mod);
      rgh[i] = rgh[i + 1] = rgh[i + 2] = u8(clamp01(0.84 + (grain - 0.5) * 0.08));
      hgt[y * S + x] = (isDark ? 0.68 : 0.44) + grain * 0.15;
    }
  }
  saveSet('trim', S, S, alb, rgh, hgt, 1.8);
}

// 6) STEEL — authentic brushed hammered weathered steel for all 3 helmets
{
  const alb = Buffer.alloc(S * S * 3);
  const rgh = Buffer.alloc(S * S * 3);
  const hgt = new Float32Array(S * S);
  for (let y = 0; y < S; y++) {
    const v = y / S;
    for (let x = 0; x < S; x++) {
      const u = x / S;
      const hammer = fbm(u, v, 14, 3, 503);
      const brush = fbm(u * 6.0, v * 0.4, 18, 3, 509);
      const speck = vnoise(u, v, 128, 521);
      const wear = fbm(u, v, 5, 4, 523);
      const mod = 0.84 + (wear - 0.5) * 0.24 + (brush - 0.5) * 0.12 + (speck - 0.5) * 0.05;
      const i = (y * S + x) * 3;
      alb[i]     = u8(0.64 * mod);
      alb[i + 1] = u8(0.65 * mod);
      alb[i + 2] = u8(0.68 * mod);
      const rv = clamp01(0.30 + (1.0 - wear) * 0.18 + (hammer - 0.5) * 0.12);
      rgh[i] = rgh[i + 1] = rgh[i + 2] = u8(rv);
      hgt[y * S + x] = hammer * 0.45 + brush * 0.35 + speck * 0.20;
    }
  }
  saveSet('steel', S, S, alb, rgh, hgt, 1.15);
}

console.log('ALL 6 MEDIEVAL PBR TEXTURE SETS GENERATED CLEANLY!');
