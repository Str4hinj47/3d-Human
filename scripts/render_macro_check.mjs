/**
 * Ultra-macro 3-panel visual verification sheet:
 *   1. Extreme hairline strand macro (exact area of user's image-1.png)
 *   2. Ultra-fine 1536x1536 skin texture macro (albedo + normal)
 *   3. Mathematical GLSL Physical Eye Shader exact mirror render (zero jagged edges!)
 */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const OUT = path.join(ROOT, 'renders/hair_strands_check/macro_fixes.png');

// Minimal PNG encoder
const CRC = new Uint32Array(256);
for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1); CRC[n] = c >>> 0; }
const crc32 = (b) => { let c = 0xffffffff; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const b = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc32(b)); return Buffer.concat([l, b, c]); };
const savePNG = (file, W, H, rgb) => {
  const ih = Buffer.alloc(13); ih.writeUInt32BE(W, 0); ih.writeUInt32BE(H, 4); ih[8] = 8; ih[9] = 2;
  const st = W * 3 + 1, raw = Buffer.alloc(H * st);
  for (let y = 0; y < H; y++) raw.set(rgb.subarray(y * W * 3, (y + 1) * W * 3), y * st + 1);
  fs.writeFileSync(file, Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw, { level: 6 })), chunk('IEND', Buffer.alloc(0))]));
};

// Minimal PNG decoder for RGB 8-bit
function decodePNG(buf) {
  let off = 8, W = 0, H = 0, idats = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off), type = buf.toString('ascii', off + 4, off + 8);
    if (type === 'IHDR') { W = buf.readUInt32BE(off + 8); H = buf.readUInt32BE(off + 12); }
    else if (type === 'IDAT') idats.push(buf.subarray(off + 8, off + 8 + len));
    else if (type === 'IEND') break;
    off += 12 + len;
  }
  const raw = zlib.inflateSync(Buffer.concat(idats));
  const rgb = new Uint8Array(W * H * 3);
  const st = W * 3 + 1;
  for (let y = 0; y < H; y++) {
    rgb.set(raw.subarray(y * st + 1, y * st + 1 + W * 3), y * W * 3);
  }
  return { W, H, rgb };
}

const skinAlb = decodePNG(fs.readFileSync(path.join(ROOT, 'assets/textures/skin_albedo.png')));
const skinNrm = decodePNG(fs.readFileSync(path.join(ROOT, 'assets/textures/skin_normal.png')));

const glb = fs.readFileSync(path.join(ROOT, 'assets/human_male_rigged.glb'));
const jLen = glb.readUInt32LE(12);
const g = JSON.parse(glb.subarray(20, 20 + jLen).toString('utf8'));
const bin = glb.subarray(28 + jLen);
const acc = (i) => {
  const a = g.accessors[i], bv = g.bufferViews[a.bufferView];
  const off = (bv.byteOffset || 0) + (a.byteOffset || 0);
  const n = a.count * ({ SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[a.type]);
  if (a.componentType === 5126) return new Float32Array(bin.buffer, bin.byteOffset + off, n);
  if (a.componentType === 5125) return new Uint32Array(bin.buffer, bin.byteOffset + off, n);
  return new Uint16Array(bin.buffer, bin.byteOffset + off, n);
};

const hb = fs.readFileSync(path.join(ROOT, 'assets/hair_strands.bin'));
const hdr = new Uint32Array(hb.buffer, hb.byteOffset, 4);
const strandCount = hdr[1], PTS = hdr[2];
const sPos = new Float32Array(hb.buffer, hb.byteOffset + 16, strandCount * PTS * 3);
const sCol = new Uint8Array(hb.buffer, hb.byteOffset + 16 + strandCount * PTS * 12, strandCount * 3);
const sMeta = new Uint8Array(hb.buffer, hb.byteOffset + 16 + strandCount * PTS * 12 + strandCount * 3, strandCount * 4);

const PW = 480, PH = 380;
const sheet = new Uint8Array(PW * 3 * PH * 3);
const blit = (px0, py0, rgb) => {
  for (let y = 0; y < PH; y++) {
    for (let x = 0; x < PW; x++) {
      const si = (y * PW + x) * 3, di = ((py0 + y) * PW * 3 + (px0 + x)) * 3;
      sheet[di] = rgb[si]; sheet[di + 1] = rgb[si + 1]; sheet[di + 2] = rgb[si + 2];
    }
  }
};

// --- PANEL 1: EXTREME HAIRLINE MACRO (zoomed directly onto forehead/temple edge!) ---
function renderHairMacro() {
  const SS = 2, W = PW * SS, H = PH * SS;
  const colF = new Float32Array(W * H * 3), zbuf = new Float32Array(W * H);
  colF.fill(0.06); zbuf.fill(-1e9);
  const cx = 0.042, cy = 1.622, cz = 0.112, sc = 12500 * SS; // ~4cm macro frame!
  const yaw = -24 * Math.PI / 180, pit = -10 * Math.PI / 180;
  const cyw = Math.cos(yaw), syw = Math.sin(yaw), cpt = Math.cos(pit), spt = Math.sin(pit);
  const xf = (x, y, z) => {
    const dx = x - cx, dy = y - cy, dz = z - cz;
    const x1 = dx * cyw + dz * syw, z1 = -dx * syw + dz * cyw;
    return [W * 0.5 + x1 * sc, H * 0.5 - (dy * cpt - z1 * spt) * sc, dy * spt + z1 * cpt];
  };
  const xfD = (x, y, z) => {
    const x1 = x * cyw + z * syw, z1 = -x * syw + z * cyw;
    return [x1, y * cpt - z1 * spt, y * spt + z1 * cpt];
  };
  const norm = (a) => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const Lk = norm([0.46, 0.62, 0.63]), Lf = norm([-0.68, 0.25, 0.44]), Hk = norm([Lk[0], Lk[1], Lk[2] + 1]);
  const sampleSkin = (u, v) => {
    const uu = ((u % 1) + 1) % 1, vv = ((v % 1) + 1) % 1;
    const ix = Math.floor(uu * (skinAlb.W - 1)), iy = Math.floor(vv * (skinAlb.H - 1));
    const k = (iy * skinAlb.W + ix) * 3;
    return [Math.pow(skinAlb.rgb[k] / 255, 2.2), Math.pow(skinAlb.rgb[k + 1] / 255, 2.2), Math.pow(skinAlb.rgb[k + 2] / 255, 2.2)];
  };

  // Skin mesh
  const p = g.meshes[0].primitives[0];
  const pos = acc(p.attributes.POSITION), nrm = acc(p.attributes.NORMAL), uv = acc(p.attributes.TEXCOORD_0), vc = acc(p.attributes.COLOR_0), idx = acc(p.indices);
  for (let i = 0; i < idx.length; i += 3) {
    const i0 = idx[i], i1 = idx[i + 1], i2 = idx[i + 2];
    if (pos[i0 * 3 + 1] < 1.56 || pos[i0 * 3] < -0.02) continue;
    const p0 = xf(pos[i0 * 3], pos[i0 * 3 + 1], pos[i0 * 3 + 2]);
    const p1 = xf(pos[i1 * 3], pos[i1 * 3 + 1], pos[i1 * 3 + 2]);
    const p2 = xf(pos[i2 * 3], pos[i2 * 3 + 1], pos[i2 * 3 + 2]);
    const area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1]);
    if (Math.abs(area) < 1e-4) continue;
    const minX = Math.max(0, Math.floor(Math.min(p0[0], p1[0], p2[0]))), maxX = Math.min(W - 1, Math.ceil(Math.max(p0[0], p1[0], p2[0])));
    const minY = Math.max(0, Math.floor(Math.min(p0[1], p1[1], p2[1]))), maxY = Math.min(H - 1, Math.ceil(Math.max(p0[1], p1[1], p2[1])));
    if (maxX < 0 || minX >= W || maxY < 0 || minY >= H) continue;
    const n0 = xfD(nrm[i0 * 3], nrm[i0 * 3 + 1], nrm[i0 * 3 + 2]);
    const n1 = xfD(nrm[i1 * 3], nrm[i1 * 3 + 1], nrm[i1 * 3 + 2]);
    const n2 = xfD(nrm[i2 * 3], nrm[i2 * 3 + 1], nrm[i2 * 3 + 2]);
    const invA = 1 / area;
    for (let py = minY; py <= maxY; py++) for (let px = minX; px <= maxX; px++) {
      const w0 = ((p1[0] - px) * (p2[1] - py) - (p2[0] - px) * (p1[1] - py)) * invA;
      const w1 = ((p2[0] - px) * (p0[1] - py) - (p0[0] - px) * (p2[1] - py)) * invA;
      const w2 = 1 - w0 - w1;
      if (w0 < 0 || w1 < 0 || w2 < 0) continue;
      const z = w0 * p0[2] + w1 * p1[2] + w2 * p2[2], k = py * W + px;
      if (z <= zbuf[k]) continue;
      zbuf[k] = z;
      const s = sampleSkin(w0 * uv[i0 * 2] + w1 * uv[i1 * 2] + w2 * uv[i2 * 2], w0 * uv[i0 * 2 + 1] + w1 * uv[i1 * 2 + 1] + w2 * uv[i2 * 2 + 1]);
      const cr = s[0] * (w0 * vc[i0 * 3] + w1 * vc[i1 * 3] + w2 * vc[i2 * 3]);
      const cg = s[1] * (w0 * vc[i0 * 3 + 1] + w1 * vc[i1 * 3 + 1] + w2 * vc[i2 * 3 + 1]);
      const cb = s[2] * (w0 * vc[i0 * 3 + 2] + w1 * vc[i1 * 3 + 2] + w2 * vc[i2 * 3 + 2]);
      const nl = norm([w0 * n0[0] + w1 * n1[0] + w2 * n2[0], w0 * n0[1] + w1 * n1[1] + w2 * n2[1], w0 * n0[2] + w1 * n1[2] + w2 * n2[2]]);
      const nk = Math.max(0, nl[0] * Lk[0] + nl[1] * Lk[1] + nl[2] * Lk[2]);
      const nf = Math.max(0, nl[0] * Lf[0] + nl[1] * Lf[1] + nl[2] * Lf[2]);
      colF[k * 3] = cr * (0.28 + 0.78 * nk + 0.28 * nf);
      colF[k * 3 + 1] = cg * (0.28 + 0.76 * nk + 0.30 * nf);
      colF[k * 3 + 2] = cb * (0.29 + 0.72 * nk + 0.34 * nf);
    }
  }

  // Smooth connected PTS=12 silky hair strands (matching viewer shader!)
  const SC = [0, 1.59, 0.036];
  for (let s = 0; s < strandCount; s++) {
    const base = s * PTS * 3;
    if (sPos[base] < -0.015 || sPos[base + 1] < 1.58 || sPos[base + 2] < 0.05) continue;
    const cr = Math.pow(sCol[s * 3] / 255, 2.2), cg = Math.pow(sCol[s * 3 + 1] / 255, 2.2), cb = Math.pow(sCol[s * 3 + 2] / 255, 2.2);
    const wBase = (0.40 + 0.44 * (sMeta[s * 4] / 255)) * 0.001 * sc;
    const ao = 0.56 + 0.44 * (sMeta[s * 4 + 1] / 255);
    const shift = (sMeta[s * 4 + 2] / 255 - 0.5) * 0.14;
    for (let i = 0; i < PTS - 1; i++) {
      const iPrev = Math.max(0, i - 1), iNext = Math.min(PTS - 1, i + 1);
      const tV = norm(xfD(sPos[base + iNext * 3] - sPos[base + iPrev * 3], sPos[base + iNext * 3 + 1] - sPos[base + iPrev * 3 + 1], sPos[base + iNext * 3 + 2] - sPos[base + iPrev * 3 + 2]));
      const p0 = xf(sPos[base + i * 3], sPos[base + i * 3 + 1], sPos[base + i * 3 + 2]);
      const p1 = xf(sPos[base + (i + 1) * 3], sPos[base + (i + 1) * 3 + 1], sPos[base + (i + 1) * 3 + 2]);
      if (Math.max(p0[0], p1[0]) < -20 || Math.min(p0[0], p1[0]) > W + 20 || Math.max(p0[1], p1[1]) < -20 || Math.min(p0[1], p1[1]) > H + 20) continue;
      const nV = norm(xfD(sPos[base + i * 3] - SC[0], sPos[base + i * 3 + 1] - SC[1], sPos[base + i * 3 + 2] - SC[2]));
      const tMid = (i + 0.5) / (PTS - 1);
      const radPx = Math.max(0.65, wBase * (1.0 - 0.85 * Math.pow(tMid, 1.45)));
      const ndlK = Math.max(0, nV[0] * Lk[0] + nV[1] * Lk[1] + nV[2] * Lk[2]);
      const ndlF = Math.max(0, nV[0] * Lf[0] + nV[1] * Lf[1] + nV[2] * Lf[2]);
      const dotR = Math.max(-1, Math.min(1, (tV[0] + nV[0] * (-0.08 + shift)) * Hk[0] + (tV[1] + nV[1] * (-0.08 + shift)) * Hk[1] + (tV[2] + nV[2] * (-0.08 + shift)) * Hk[2]));
      const specR = Math.pow(Math.sqrt(Math.max(0, 1 - dotR * dotR)), 42) * 0.11 * (0.25 + 0.75 * ndlK);
      const dotT = Math.max(-1, Math.min(1, (tV[0] + nV[0] * (0.12 + shift)) * Hk[0] + (tV[1] + nV[1] * (0.12 + shift)) * Hk[1] + (tV[2] + nV[2] * (0.12 + shift)) * Hk[2]));
      const specTRT = Math.pow(Math.sqrt(Math.max(0, 1 - dotT * dotT)), 18) * 0.095 * (0.22 + 0.78 * ndlK);
      const diff = (0.30 + 0.88 * ndlK + 0.28 * ndlF) * ao * (0.50 + 0.66 * Math.min(1, tMid / 0.68));
      const lr = cr * diff + specR * (cr * 1.56 + 0.467) + specTRT * (cr * 2.8 + 0.045);
      const lg = cg * diff + specR * (cg * 1.56 + 0.393) + specTRT * (cg * 2.8 + 0.022);
      const lb = cb * diff + specR * (cb * 1.56 + 0.318) + specTRT * (cb * 2.8 + 0.010);

      const dx = p1[0] - p0[0], dy = p1[1] - p0[1], steps = Math.max(1, Math.ceil(Math.hypot(dx, dy)));
      for (let st = 0; st <= steps; st++) {
        const u = st / steps, px = p0[0] + dx * u, py = p0[1] + dy * u, pz = p0[2] + (p1[2] - p0[2]) * u;
        for (let yy = Math.max(0, Math.floor(py - radPx)); yy <= Math.min(H - 1, Math.ceil(py + radPx)); yy++) {
          for (let xx = Math.max(0, Math.floor(px - radPx)); xx <= Math.min(W - 1, Math.ceil(px + radPx)); xx++) {
            const d = Math.hypot(xx - px, yy - py);
            if (d > radPx + 0.35) continue;
            const k = yy * W + xx;
            if (pz < zbuf[k] - 0.0005) continue;
            const cov = Math.min(1, (radPx + 0.35 - d) / Math.max(0.5, radPx));
            if (cov > 0.35) zbuf[k] = Math.max(zbuf[k], pz);
            colF[k * 3] = colF[k * 3] * (1 - cov) + lr * cov;
            colF[k * 3 + 1] = colF[k * 3 + 1] * (1 - cov) + lg * cov;
            colF[k * 3 + 2] = colF[k * 3 + 2] * (1 - cov) + lb * cov;
          }
        }
      }
    }
  }
  const out = new Uint8Array(PW * PH * 3);
  const toS = (v) => Math.min(255, Math.max(0, Math.round(Math.pow(Math.max(0, v), 1 / 2.2) * 255)));
  for (let y = 0; y < PH; y++) for (let x = 0; x < PW; x++) {
    let r = 0, gg = 0, b = 0;
    for (let dy = 0; dy < SS; dy++) for (let dx = 0; dx < SS; dx++) {
      const k = ((y * SS + dy) * W + (x * SS + dx)) * 3;
      r += colF[k]; gg += colF[k + 1]; b += colF[k + 2];
    }
    const o = (y * PW + x) * 3;
    out[o] = toS(r * 0.25); out[o + 1] = toS(gg * 0.25); out[o + 2] = toS(b * 0.25);
  }
  return out;
}

// --- PANEL 2: SKIN TEXTURE MACRO (left=albedo crop, right=normal relief!) ---
function renderSkinMacro() {
  const out = new Uint8Array(PW * PH * 3);
  for (let y = 0; y < PH; y++) for (let x = 0; x < PW; x++) {
    const o = (y * PW + x) * 3;
    const isRight = x >= PW / 2;
    const src = isRight ? skinNrm : skinAlb;
    const sx = (x % (PW / 2)) * 2, sy = y * 2;
    const k = (Math.min(src.H - 1, sy) * src.W + Math.min(src.W - 1, sx)) * 3;
    out[o] = src.rgb[k]; out[o + 1] = src.rgb[k + 1]; out[o + 2] = src.rgb[k + 2];
  }
  return out;
}

// --- PANEL 3: EXACT MATH GLSL PHYSICAL EYE SHADER PREVIEW ---
function renderEyeMacro() {
  const out = new Uint8Array(PW * PH * 3);
  const clamp = (x, a, b) => x < a ? a : x > b ? b : x;
  const smooth = (e0, e1, x) => { const t = clamp((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t); };
  const mix = (a, b, t) => a + (b - a) * t;
  const hash21 = (x, y) => {
    let px = ((x * 123.34) % 1 + 1) % 1, py = ((y * 456.21) % 1 + 1) % 1;
    const d = px * (px + 45.32) + py * (py + 45.32);
    px += d; py += d;
    return (((px * py) % 1) + 1) % 1;
  };
  const vnoise = (x, y) => {
    const ix = Math.floor(x), iy = Math.floor(y);
    let fx = x - ix, fy = y - iy; fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
    return mix(mix(hash21(ix, iy), hash21(ix + 1, iy), fx), mix(hash21(ix, iy + 1), hash21(ix + 1, iy + 1), fx), fy);
  };
  const fbm = (x, y) => { let s = 0, a = 0.5; for (let i = 0; i < 4; i++) { s += a * vnoise(x, y); x *= 2.07; y *= 2.07; a *= 0.5; } return s; };
  const norm = (a) => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const Lk = norm([0.46, 0.62, 0.63]), Lf = norm([-0.68, 0.25, 0.44]), V = [0, 0, 1];
  const Hk = norm([Lk[0], Lk[1], Lk[2] + 1]), Hf = norm([Lf[0], Lf[1], Lf[2] + 1]);
  const toS = (v) => Math.min(255, Math.max(0, Math.round(Math.pow(Math.max(0, v), 1 / 2.2) * 255)));

  for (let py = 0; py < PH; py++) for (let px = 0; px < PW; px++) {
    const nx = (px - PW * 0.5) / (PH * 0.44), ny = (PH * 0.5 - py) / (PH * 0.44);
    const o = (py * PW + px) * 3;
    const d2 = nx * nx + ny * ny;
    if (d2 > 1.0) { out[o] = 32; out[o + 1] = 36; out[o + 2] = 44; continue; }
    const nz = Math.sqrt(1 - d2);
    const r = Math.hypot(nx, ny), ang = Math.atan2(ny, nx);
    const v1 = fbm(ang * 5.2, r * 18.0 + 0.7), v2 = fbm(ang * 9.5 + 2.3, r * 24.0);
    const cap1 = (1 - smooth(0.0, 0.022, Math.abs(v1 - 0.50))) * smooth(0.56, 0.88, r);
    const cap2 = (1 - smooth(0.0, 0.015, Math.abs(v2 - 0.50))) * smooth(0.64, 0.94, r);
    const veinThin = clamp(cap1 * 0.55 + cap2 * 0.45, 0, 1);
    let sr = mix(0.93, 0.76, veinThin * 0.30), sg = mix(0.91, 0.34, veinThin * 0.30), sb = mix(0.88, 0.32, veinThin * 0.30);
    const cm = smooth(0.66, 0.95, Math.abs(nx)) * 0.16;
    sr = mix(sr, 0.86, cm); sg = mix(sg, 0.62, cm); sb = mix(sb, 0.60, cm);
    const lidAO = (smooth(0.72, 0.14, ny) * 0.42 + 0.58) * mix(0.80, 1.0, smooth(-0.62, -0.10, ny));

    const f1 = fbm(ang * 14.0, r * 9.0 + 1.3), f2 = fbm(ang * 32.0 + 4.1, r * 18.0);
    const rs = 0.5 + 0.5 * Math.sin(ang * 42.0 + f1 * 5.0), cr = smooth(0.32, 0.62, f2);
    const it = clamp((r - 0.15) / (0.415 - 0.15), 0, 1);
    let ir = mix(0.14, 0.06, smooth(0.55, 0.98, it)), ig = mix(0.34, 0.16, smooth(0.55, 0.98, it)), ib = mix(0.52, 0.30, smooth(0.55, 0.98, it));
    const lt = (rs * 0.58 + f1 * 0.42) * (1 - it * 0.55) * 0.72;
    ir = mix(ir, 0.30, lt) * (0.72 + 0.38 * cr); ig = mix(ig, 0.54, lt) * (0.72 + 0.38 * cr); ib = mix(ib, 0.68, lt) * (0.72 + 0.38 * cr);
    const col = Math.exp(-Math.pow((it - 0.22) * 5.8, 2)) * (0.40 + 0.40 * f1);
    ir = mix(ir, 0.46, col); ig = mix(ig, 0.39, col); ib = mix(ib, 0.24, col);
    const limb = smooth(0.345, 0.415, r) * (1 - smooth(0.415, 0.460, r)) * 0.88;
    ir = mix(ir, 0.035, limb); ig = mix(ig, 0.06, limb); ib = mix(ib, 0.11, limb);
    const iShade = 0.68 + 0.32 * smooth(0.36, -0.18, ny);
    const caust = Math.pow(Math.max(0, (-Lk[0] * nx - Lk[1] * ny) / (Math.hypot(Lk[0], Lk[1]) * (r + 1e-5))), 3) * (1 - it * 0.5) * 0.26;
    ir = ir * iShade + 0.30 * caust; ig = ig * iShade + 0.54 * caust; ib = ib * iShade + 0.68 * caust;

    const iMask = smooth(0.452, 0.405, r), pMask = 1 - smooth(0.145, 0.168, r);
    let er = mix(sr, ir, iMask), eg = mix(sg, ig, iMask), eb = mix(sb, ib, iMask);
    er = mix(er, 0.012, pMask); eg = mix(eg, 0.014, pMask); eb = mix(eb, 0.020, pMask);
    const ndlK = Math.max(0, nx * Lk[0] + ny * Lk[1] + nz * Lk[2]), ndlF = Math.max(0, nx * Lf[0] + ny * Lf[1] + nz * Lf[2]);
    const diff = (0.28 + 0.88 * ndlK + 0.24 * ndlF) * lidAO;
    const specK = Math.pow(Math.max(0, nx * Hk[0] + ny * Hk[1] + nz * Hk[2]), 360) * 1.65;
    const specF = Math.pow(Math.max(0, nx * Hf[0] + ny * Hf[1] + nz * Hf[2]), 220) * 0.45;
    const fres = Math.pow(1 - nz, 4) * 0.18;
    out[o] = toS(er * diff + specK + specF * 0.66 + fres * 0.85);
    out[o + 1] = toS(eg * diff + specK * 0.96 + specF * 0.78 + fres * 0.92);
    out[o + 2] = toS(eb * diff + specK * 0.90 + specF + fres);
  }
  return out;
}

blit(0, 0, renderHairMacro());
blit(PW, 0, renderSkinMacro());
blit(PW * 2, 0, renderEyeMacro());
savePNG(OUT, PW * 3, PH, sheet);
console.log(`Saved ${OUT}!`);
