import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const OUT = 'assets/textures/medieval/extra';
fs.mkdirSync(OUT, { recursive: true });

// Minimal zero-dependency PNG writer (RGB 8-bit)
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

// Tileable hash & fBM noise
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

function buildSet(name, W, H, normalStrength, fn) {
  const alb = Buffer.alloc(W * H * 3);
  const rgh = Buffer.alloc(W * H * 3);
  const hgt = new Float32Array(W * H);
  for (let y = 0; y < H; y++) {
    const v = y / H;
    for (let x = 0; x < W; x++) {
      const u = x / W;
      const p = fn(u, v, x, y);
      const i = (y * W + x) * 3;
      alb[i] = Math.max(0, Math.min(255, Math.round(p.r)));
      alb[i + 1] = Math.max(0, Math.min(255, Math.round(p.g)));
      alb[i + 2] = Math.max(0, Math.min(255, Math.round(p.b)));
      const rv = Math.max(0, Math.min(255, Math.round(p.rough * 255)));
      rgh[i] = rv; rgh[i + 1] = rv; rgh[i + 2] = rv;
      hgt[y * W + x] = p.h;
    }
  }
  savePng(path.join(OUT, `${name}_albedo.png`), W, H, alb);
  savePng(path.join(OUT, `${name}_normal.png`), W, H, heightToNormal(hgt, W, H, normalStrength));
  savePng(path.join(OUT, `${name}_rough.png`), W, H, rgh);
  console.log(`Generated ${name} (${W}x${H})`);
}

// Tileable Voronoi / cellular distance (for hammer peen dimples & pebble leather grain!)
function voronoi(u, v, freq, seed) {
  const fu = u * freq, fv = v * freq;
  const cx = Math.floor(fu), cy = Math.floor(fv);
  let d1 = 9, d2 = 9, id = 0;
  for (let dy = -1; dy <= 1; dy++) {
    for (let dx = -1; dx <= 1; dx++) {
      const gx = ((cx + dx) % freq + freq) % freq;
      const gy = ((cy + dy) % freq + freq) % freq;
      const px = cx + dx + 0.14 + 0.72 * hash2(gx, gy, seed);
      const py = cy + dy + 0.14 + 0.72 * hash2(gx, gy, seed + 17);
      const d = Math.hypot(fu - px, fv - py);
      if (d < d1) { d2 = d1; d1 = d; id = hash2(gx, gy, seed + 53); }
      else if (d < d2) { d2 = d; }
    }
  }
  return { d1, d2, edge: d2 - d1, id };
}

// Precompute tileable battle/parry micro-scratches on a 1024x1024 grid
function buildScratchMap(W, H, count, seed, minLen = 18, maxLen = 135) {
  const arr = new Float32Array(W * H);
  for (let s = 0; s < count; s++) {
    let x = hash2(s, 1, seed) * W;
    let y = hash2(s, 2, seed) * H;
    const ang = hash2(s, 3, seed) * Math.PI * 2;
    const len = minLen + hash2(s, 4, seed) * (maxLen - minLen);
    const depth = 0.25 + 0.75 * hash2(s, 5, seed);
    const curv = (hash2(s, 6, seed) - 0.5) * 0.012;
    const steps = Math.ceil(len * 1.4);
    const dx = Math.cos(ang), dy = Math.sin(ang);
    for (let k = 0; k < steps; k++) {
      const t = k / steps;
      const env = Math.sin(t * Math.PI);
      const px = ((Math.round(x + (dx * t * len) + (-dy * curv * t * t * len * len)) % W) + W) % W;
      const py = ((Math.round(y + (dy * t * len) + ( dx * curv * t * t * len * len)) % H) + H) % H;
      const v = depth * env;
      const idx = py * W + px;
      if (v > arr[idx]) arr[idx] = v;
      // Subtle adjacent feather pixel
      const px2 = (px + 1) % W;
      if (v * 0.42 > arr[py * W + px2]) arr[py * W + px2] = v * 0.42;
    }
  }
  return arr;
}

// 1. 1024x1024 AAA hand-forged medieval steel plate (multi-scale peen + anvil grain + micro-pits + 680 gouges/dings w/ rolled gleaming lips + oil iridescence!)
const steelLong = buildScratchMap(1024, 1024, 340, 901, 18, 150);
const steelMicro = buildScratchMap(1024, 1024, 480, 947, 5, 36);
buildSet('brushed_steel', 1024, 1024, 7.6, (u, v, x, y) => {
  const idx = y * 1024 + x;
  const scL = steelLong[idx];
  const scM = steelMicro[idx];
  const sc = Math.max(scL, scM * 0.72);
  // Subtle rolled bright lip adjacent to deeper parry scratches
  const scEdge = steelLong[y * 1024 + ((x + 2) % 1024)];
  const lip = Math.max(0, scEdge - scL) * 0.85;
  // Multi-directional fine silky polish (no loud barcode stripes)
  const brushA = fbm(u * 0.9, v * 0.16, 36, 3, 11);
  const brushB = fbm(u * 0.18, v * 0.9, 32, 3, 19);
  const swirl = fbm(u + Math.sin(v * Math.PI * 2) * 0.06, v + Math.cos(u * Math.PI * 2) * 0.06, 20, 3, 29);
  // Three-scale blacksmith hammer peening & anvil facets
  const peen0 = voronoi(u, v, 8, 37);
  const peen1 = voronoi(u, v, 18, 41);
  const peen2 = voronoi(u, v, 38, 67);
  const dimple = (1 - Math.min(1, peen0.d1 * 1.38)) * 0.36
               + (1 - Math.min(1, peen1.d1 * 1.48)) * 0.42
               + (1 - Math.min(1, peen2.d1 * 1.60)) * 0.22;
  const facet = Math.max(0, peen1.edge - 0.12) * 0.55 + Math.max(0, peen0.edge - 0.10) * 0.35;
  // Forge scale pitting & dark oil soot speckles
  const forgePitRaw = fbm(u, v, 48, 4, 137);
  const microSpeck = hash2(x, y, 503);
  const sootPit = Math.max(0, 0.38 - forgePitRaw) * 2.4 + (microSpeck > 0.985 ? 0.45 : 0);
  const grime = fbm(u, v, 6, 5, 101);
  const oilHue = fbm(u, v, 5, 3, 163);
  const wear = Math.max(0, 0.46 - grime) * 1.55;
  const pat = 0.22 * brushA + 0.18 * brushB + 0.22 * swirl + 0.24 * forgePitRaw + 0.14 * grime;
  const base = 150 + (pat - 0.5) * 58 + facet * 32 - sootPit * 36 - wear * 44 - sc * 28 + lip * 78 + scM * 26;
  // Faint heat-temper cool steel-blue / warm oil-amber modulation
  const temper = (oilHue - 0.5) * 18;
  return {
    r: base * 0.94 + temper * 0.55 + wear * 6,
    g: base * 0.985 + temper * 0.12,
    b: base * 1.055 - temper * 0.48,
    rough: Math.max(0.13, Math.min(0.72, 0.18 + (1 - pat) * 0.26 + sootPit * 0.32 + wear * 0.24 - lip * 0.12 - scM * 0.08)),
    h: 0.56 - dimple * 0.22 + facet * 0.09 + brushA * 0.05 + swirl * 0.05 - sootPit * 0.16 - sc * 0.22 + lip * 0.11 - wear * 0.08,
  };
});

// 2. 1024x1024 AAA riveted 4-in-1 medieval chainmail (flattened beveled rings + deep AO + crisp stamped wedge rivets + oil/rust patina!)
buildSet('chainmail', 1024, 1024, 15.8, (u, v) => {
  const NX = 28, NY = 44;
  const fu = u * NX, fv = v * NY;
  let best = 0, rivet = 0, ringTint = 0.5, wireGrain = 0, seam = 0;
  for (let dr = -2; dr <= 2; dr++) {
    const rIdx = Math.floor(fv) + dr;
    const isOdd = (rIdx & 1) !== 0;
    const tilt = isOdd ? 0.58 : -0.58;
    const shift = isOdd ? 0.5 : 0.0;
    const ct = Math.cos(tilt), st = Math.sin(tilt);
    for (let dc = -1; dc <= 1; dc++) {
      const cIdx = Math.floor(fu - shift) + dc;
      const cx = cIdx + shift + 0.5;
      const cy = rIdx + 0.5;
      const lx = fu - cx;
      const ly = (fv - cy) * 0.58;
      const rx = lx * ct - ly * st;
      const ry = lx * st + ly * ct;
      const d = Math.hypot(rx * 1.07, ry * 1.15);
      const w = 1.0 - Math.abs(d - 0.50) / 0.152;
      if (w > 0) {
        // Double-beveled flattened iron ring crown with crisp specular center ridge
        const cw = Math.min(1, w);
        const crown = Math.sin(cw * Math.PI * 0.5) * 0.85 + Math.pow(cw, 3) * 0.22;
        const weaveBias = 0.64 + 0.36 * (isOdd ? (0.5 + ry) : (0.5 - ry));
        const zDepth = crown * Math.max(0.22, Math.min(1.0, weaveBias));
        if (zDepth > best) {
          best = zDepth;
          const ci = ((cIdx % NX) + NX) % NX, ri = ((rIdx % NY) + NY) % NY;
          ringTint = hash2(ci, ri, 211);
          const ang = Math.atan2(ry, rx);
          wireGrain = Math.sin(ang * 14 + ringTint * 24) * 0.04;
          // Crisp stamped wedge-rivet & overlapping lap seam
          const rd = Math.hypot(rx - 0.06, ry - 0.43);
          rivet = Math.max(0, 1 - rd / 0.092);
          seam = Math.exp(-Math.pow((ang - 1.42) / 0.07, 2)) * (d > 0.38 ? 1 : 0);
        }
      }
    }
  }
  const n = fbm(u, v, 20, 3, 53);
  const speck = fbm(u, v, 64, 3, 313);
  const rust = Math.max(0, fbm(u, v, 7, 4, 307) - 0.64) * 2.1;
  const spec = Math.min(1, best + rivet * 0.34);
  const ao = Math.pow(Math.min(1, best), 0.72);
  const base = 7 + ao * (152 + ringTint * 42 + n * 18 + (speck - 0.5) * 20) + rivet * 34 - seam * 38;
  return {
    r: base * 0.94 + rust * 54,
    g: base * 0.975 + rust * 20,
    b: base * 1.055 - rust * 18,
    rough: Math.max(0.16, Math.min(0.95, 0.22 + (1 - spec) * 0.66 + rust * 0.20 + (0.5 - speck) * 0.12 - rivet * 0.10)),
    h: Math.max(0, Math.min(1.0, spec * 0.88 + rivet * 0.18 + wireGrain - seam * 0.14)),
  };
});

// 3. 1024x1024 Opulent royal crimson silk-velvet damask brocade (micro-twill + gothic lozenge + fleur-de-lis rosette + fine gold-thread borders!)
buildSet('crimson_cape', 1024, 1024, 8.0, (u, v) => {
  const f1 = fbm(u, v, 8, 4, 71);
  const f2 = fbm(u, v, 32, 3, 83);
  const nap = fbm(u * 2.0, v * 0.8, 48, 3, 89);
  // Crisp warp/weft twill micro-weave + slubbed silk threads
  const warp = 0.5 + 0.5 * Math.sin((u * 360 + v * 360) * Math.PI * 2);
  const weft = 0.5 + 0.5 * Math.sin((v * 280) * Math.PI * 2);
  const slub = fbm(u * 0.4, v * 4.0, 24, 2, 93);
  const weave = warp * 0.58 + weft * 0.42;
  // Intricate gothic diamond lattice + inner acanthus rosette + tiny corner studs
  const du = ((u * 8) % 1) - 0.5;
  const dv = ((v * 8) % 1) - 0.5;
  const ad = Math.abs(du), av = Math.abs(dv);
  const dm = ad + av;
  const outerFrame = Math.exp(-Math.pow((dm - 0.46) / 0.022, 2));
  const innerFrame = Math.exp(-Math.pow((dm - 0.36) / 0.018, 2));
  const goldPiping = Math.exp(-Math.pow((dm - 0.41) / 0.010, 2));
  const core = Math.exp(-Math.pow(Math.hypot(du, dv) / 0.095, 2));
  const petal4 = Math.exp(-Math.pow((ad - 0.12), 2) / 0.0014 - Math.pow(dv, 2) / 0.008)
               + Math.exp(-Math.pow((av - 0.12), 2) / 0.0014 - Math.pow(du, 2) / 0.008);
  const petalDiag = Math.exp(-Math.pow((Math.abs(ad - av)), 2) / 0.0012 - Math.pow(dm - 0.22, 2) / 0.0022);
  const knot = Math.exp(-Math.pow(Math.hypot(ad - 0.5, av - 0.5) / 0.065, 2));
  const damask = Math.min(1.0, outerFrame * 0.80 + innerFrame * 0.62 + core * 0.78 + petal4 * 0.62 + petalDiag * 0.52 + knot * 0.82);
  // Subtle antique woven gold thread shimmer strictly along the lattice piping & rosette core!
  const goldThread = Math.min(1.0, goldPiping * 0.58 + core * 0.26 + knot * 0.32) * (0.65 + 0.35 * weave);
  const shade = 0.74 + 0.26 * f1 + 0.10 * (f2 - 0.5) + 0.10 * (weave - 0.5) + 0.06 * (slub - 0.5) + 0.06 * (nap - 0.5) + 0.22 * damask;
  return {
    r: (126 * shade) * (1 - goldThread * 0.45) + 196 * goldThread * 0.45,
    g: ((18 + damask * 8) * shade) * (1 - goldThread * 0.52) + 148 * goldThread * 0.52,
    b: ((22 + damask * 6) * shade) * (1 - goldThread * 0.40) + 56 * goldThread * 0.40,
    rough: Math.max(0.30, Math.min(0.95, 0.90 - damask * 0.22 - goldThread * 0.38 + (1 - weave) * 0.07)),
    h: 0.36 + f1 * 0.20 + f2 * 0.10 + weave * 0.14 + damask * 0.26 + goldThread * 0.14 + nap * 0.05,
  };
});

// 4. 1024x1024 AAA hammered antique forged brass (deep bronze patina hollows + bright gold ridges + subtle filigree engraving + trace verdigris!)
const brassScratches = buildScratchMap(1024, 1024, 260, 773, 8, 95);
buildSet('forged_brass', 1024, 1024, 7.4, (u, v, x, y) => {
  const sc = brassScratches[y * 1024 + x];
  const scLip = brassScratches[y * 1024 + ((x + 1) % 1024)];
  const lip = Math.max(0, scLip - sc) * 0.65;
  const p0 = voronoi(u, v, 10, 173);
  const p1 = voronoi(u, v, 20, 181);
  const p2 = voronoi(u, v, 42, 199);
  const hammer = (1 - Math.min(1, p0.d1 * 1.42)) * 0.32
               + (1 - Math.min(1, p1.d1 * 1.48)) * 0.44
               + (1 - Math.min(1, p2.d1 * 1.60)) * 0.24;
  const micro = fbm(u, v, 56, 3, 221);
  const patina = fbm(u, v, 8, 5, 251);
  const tarnish = Math.max(0, 0.49 - patina) * 1.85;
  // Tiny subtle verdigris teal-green oxidation trace inside deepest bronze recesses
  const verdi = Math.max(0, tarnish - 0.56) * fbm(u, v, 32, 2, 269) * 0.9;
  const glint = Math.max(0, p1.edge - 0.12) * 0.62 + Math.max(0, p0.edge - 0.12) * 0.30;
  // Pure organic antique hammered patina + micro-pitting + subtle trace verdigris (zero fake squiggle!)
  const pitRaw = fbm(u, v, 56, 3, 277);
  const pit = Math.max(0, 0.36 - pitRaw) * 2.0;
  const s = 0.86 + 0.24 * (micro - 0.5) - hammer * 0.17 + glint * 0.30 + lip * 0.34 - sc * 0.12 - pit * 0.26;
  return {
    r: (226 * s) * (1 - tarnish * 0.44) + 48 * verdi,
    g: (170 * s) * (1 - tarnish * 0.50) + 124 * verdi,
    b: (62 * s)  * (1 - tarnish * 0.36) + 104 * verdi,
    rough: Math.max(0.14, Math.min(0.68, 0.19 + tarnish * 0.32 + verdi * 0.28 + pit * 0.22 + (1 - micro) * 0.10 - lip * 0.10)),
    h: 0.56 - hammer * 0.23 + micro * 0.11 + glint * 0.10 - sc * 0.18 + lip * 0.09 - pit * 0.14 - tarnish * 0.10,
  };
});

// 5. 1024x1024 Master-saddler pebbled full-grain bridle leather (soft pebble domes + micro collagen pores + amber pull-up creases + tooling stipple!)
const leatherScuffs = buildScratchMap(1024, 1024, 210, 613, 10, 105);
buildSet('bridle_leather', 1024, 1024, 7.6, (u, v, x, y) => {
  const sc = leatherScuffs[y * 1024 + x];
  const g1 = voronoi(u, v, 86, 311);
  const g2 = voronoi(u, v, 152, 331);
  const p1 = Math.sin(Math.min(1, g1.edge * 2.2) * Math.PI * 0.5);
  const p2 = Math.sin(Math.min(1, g2.edge * 2.4) * Math.PI * 0.5);
  const pebble = p1 * 0.62 + p2 * 0.38;
  // Micro collagen pores inside pebble crowns
  const poreRaw = fbm(u, v, 96, 2, 337);
  const pore = Math.max(0, 0.32 - poreRaw) * 2.4;
  const mott = fbm(u, v, 7, 5, 347);
  const crease = fbm(u * 0.45, v * 1.9, 14, 4, 389);
  const fineCrease = Math.abs(fbm(u * 1.6, v * 0.7, 18, 3, 401) - 0.5) < 0.022 ? 0.22 : 0;
  // Subtle warm amber pull-up highlight on high grain ridges & scuff edges
  const pullUp = Math.max(0, pebble - 0.72) * 0.65 + sc * 0.38 + Math.max(0, crease - 0.62) * 0.45;
  const s = 0.66 + 0.38 * mott + 0.18 * (pebble - 0.5) - pore * 0.32 - fineCrease * 0.35 + pullUp * 0.32;
  return {
    r: 92 * s + pullUp * 26,
    g: 50 * s + pullUp * 12,
    b: 28 * s + pullUp * 4,
    rough: Math.max(0.30, Math.min(0.86, 0.56 - pebble * 0.12 - pullUp * 0.12 + (1 - mott) * 0.18 + pore * 0.16)),
    h: 0.40 + pebble * 0.28 + mott * 0.16 + crease * 0.10 - pore * 0.14 - fineCrease * 0.12 - sc * 0.11,
  };
});

// 6. 1024x1024 Ranger moss oiled wool jerkin (crisp diagonal twill weave + organic forest heather + slub fibers!)
buildSet('ranger_moss', 1024, 1024, 6.2, (u, v) => {
  const f1 = fbm(u, v, 8, 5, 97);
  const f2 = fbm(u, v, 36, 3, 103);
  const twill = 0.5 + 0.5 * Math.sin((u * 260 + v * 260) * Math.PI * 2);
  const weft = 0.5 + 0.5 * Math.sin((v * 220) * Math.PI * 2);
  const fiber = valueNoise(u * 140, v * 22, 140, 22, 107) * 0.5 + valueNoise(u * 22, v * 140, 22, 140, 109) * 0.5;
  const heather = fbm(u, v, 64, 2, 113) - 0.5;
  const s = 0.76 + 0.32 * f1 + 0.12 * (f2 - 0.5) + 0.08 * (twill * 0.6 + weft * 0.4 - 0.5) + 0.08 * heather;
  return { r: 60 * s, g: 76 * s, b: 46 * s, rough: 0.78 + (1 - fiber) * 0.16, h: f1 * 0.36 + f2 * 0.22 + twill * 0.22 + weft * 0.12 + fiber * 0.08 };
});

// 7. 1024x1024 Ranger weathered saddle-brown leather (fine pebbled hide + micro pores + creases + pull-up scuffs!)
const rLeatherScuffs = buildScratchMap(1024, 1024, 210, 619, 10, 95);
buildSet('ranger_leather', 1024, 1024, 7.2, (u, v, x, y) => {
  const sc = rLeatherScuffs[y * 1024 + x];
  const g1 = voronoi(u, v, 90, 131);
  const g2 = voronoi(u, v, 158, 167);
  const pebble = Math.sin(Math.min(1, g1.edge * 2.2) * Math.PI * 0.5) * 0.62
               + Math.sin(Math.min(1, g2.edge * 2.4) * Math.PI * 0.5) * 0.38;
  const n = fbm(u, v, 7, 5, 139);
  const poreRaw = fbm(u, v, 96, 2, 149);
  const pore = Math.max(0, 0.32 - poreRaw) * 2.2;
  const crease = fbm(u * 0.45, v * 1.9, 14, 3, 173);
  const pullUp = Math.max(0, pebble - 0.72) * 0.58 + sc * 0.36;
  const s = 0.70 + 0.36 * n + 0.16 * (pebble - 0.5) - pore * 0.28 + pullUp * 0.30;
  return { r: 98 * s + pullUp * 24, g: 60 * s + pullUp * 11, b: 36 * s + pullUp * 4, rough: Math.max(0.32, Math.min(0.84, 0.56 - pebble * 0.10 - pullUp * 0.10 + (1 - n) * 0.16 + pore * 0.14)), h: 0.40 + pebble * 0.26 + n * 0.18 + crease * 0.08 - pore * 0.12 - sc * 0.10 };
});

// 8. 1024x1024 Walnut earthy tweed wool trousers (seamless organic fine cross-twill — zero horizontal stripes!)
buildSet('walnut_wool', 1024, 1024, 5.6, (u, v) => {
  const f1 = fbm(u, v, 8, 5, 181);
  const f2 = fbm(u, v, 36, 3, 191);
  const warp = 0.5 + 0.5 * Math.sin((u * 300 + v * 300) * Math.PI * 2);
  const weft = 0.5 + 0.5 * Math.sin((u * 260 - v * 260) * Math.PI * 2);
  const fiber = valueNoise(u * 150, v * 24, 150, 24, 193) * 0.5 + valueNoise(u * 24, v * 150, 24, 150, 197) * 0.5;
  const fleck = (hash2(Math.floor(u * 512), Math.floor(v * 512), 203) - 0.5) * 0.12;
  const s = 0.78 + 0.28 * f1 + 0.10 * (f2 - 0.5) + 0.06 * (warp * 0.55 + weft * 0.45 - 0.5) + fleck;
  return { r: 78 * s, g: 66 * s, b: 54 * s, rough: 0.85 + (1 - fiber) * 0.11, h: f1 * 0.36 + f2 * 0.22 + warp * 0.16 + weft * 0.14 + fiber * 0.12 };
});

// 9. 1024x1024 Storm charcoal heavy cloak wool (fine brushed felt + soft weathered mottling — zero loud diagonal bands!)
buildSet('charcoal_cloak', 1024, 1024, 5.6, (u, v) => {
  const f1 = fbm(u, v, 6, 5, 211);
  const f2 = fbm(u, v, 32, 3, 223);
  const warp = 0.5 + 0.5 * Math.sin((u * 340 + v * 340) * Math.PI * 2);
  const weft = 0.5 + 0.5 * Math.sin((u * 320 - v * 320) * Math.PI * 2);
  const fiber = valueNoise(u * 160, v * 26, 160, 26, 227) * 0.5 + valueNoise(u * 26, v * 160, 26, 160, 229) * 0.5;
  const nap = fbm(u, v, 72, 2, 233);
  const s = 0.76 + 0.30 * f1 + 0.10 * (f2 - 0.5) + 0.04 * (warp * 0.5 + weft * 0.5 - 0.5) + 0.06 * (fiber - 0.5) + 0.05 * (nap - 0.5);
  return { r: 52 * s, g: 58 * s, b: 56 * s, rough: 0.87 + (1 - fiber) * 0.09, h: f1 * 0.34 + f2 * 0.22 + warp * 0.10 + weft * 0.10 + fiber * 0.14 + nap * 0.10 };
});
