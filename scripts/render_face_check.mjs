/**
 * Close-up visual verification of:
 *   1. Real 3D eyebrows (2,900 strands) + eyelashes (350 strands) + both realistic eyes
 *   2. Extreme macro of single eyeball (branching sclera vessels, socket shadows, wet meniscus!)
 */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const OUT = path.join(ROOT, 'renders/hair_strands_check/eyes_brows_lashes.png');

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

function decodePNG(buf) {
  let off = 8, W = 0, H = 0, idats = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off), type = buf.toString('ascii', off + 4, off + 8);
    if (type === 'IHDR') { W = buf.readUInt32BE(off + 8); H = buf.readUInt32BE(off + 12); }
    else if (type === 'IDAT') idats.push(buf.subarray(off + 8, off + 8 + len));
    else if (type === 'IEND') break;
    off += 12 + len;
  }
  const raw = zlib.inflateSync(Buffer.concat(idats)), rgb = new Uint8Array(W * H * 3), st = W * 3 + 1;
  for (let y = 0; y < H; y++) rgb.set(raw.subarray(y * st + 1, y * st + 1 + W * 3), y * W * 3);
  return { W, H, rgb };
}

const clamp = (x, a, b) => x < a ? a : x > b ? b : x;
const smooth = (e0, e1, x) => { const t = clamp((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t); };
const mix = (a, b, t) => a + (b - a) * t;
const fract = (x) => x - Math.floor(x);
const hash21 = (x, y) => {
  let px = fract(x * 123.34), py = fract(y * 456.21);
  const d = px * (px + 45.32) + py * (py + 45.32);
  px += d; py += d;
  return fract(px * py);
};
const vnoise = (x, y) => {
  const ix = Math.floor(x), iy = Math.floor(y);
  let fx = x - ix, fy = y - iy; fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
  return mix(mix(hash21(ix, iy), hash21(ix + 1, iy), fx), mix(hash21(ix, iy + 1), hash21(ix + 1, iy + 1), fx), fy);
};
const fbm = (x, y) => { let s = 0, a = 0.5; for (let i = 0; i < 4; i++) { s += a * vnoise(x, y); x *= 2.07; y *= 2.07; a *= 0.5; } return s; };
const norm = (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const Lk = norm([0.46, 0.62, 0.63]), Lf = norm([-0.68, 0.25, 0.44]);
const Hk = norm([Lk[0], Lk[1], Lk[2] + 1]), Hf = norm([Lf[0], Lf[1], Lf[2] + 1]);

function shadeEye(lx, ly, lz) {
  const r = Math.hypot(lx, ly), ang = Math.atan2(ly, lx);
  const m1 = fbm(lx * 11 + 2.1, ly * 11 - 1.3), m2 = fbm(lx * 26 - 3.7, ly * 26 + 4.2);
  const yTint = smooth(0.45, 0.90, Math.abs(lx)) * (0.4 + 0.6 * m1);
  let sr = 0.76 * (0.90 + 0.16 * m1), sg = 0.72 * (0.90 + 0.16 * m1), sb = 0.68 * (0.90 + 0.16 * m1);
  sr = mix(sr, 0.72, yTint * 0.28); sg = mix(sg, 0.64, yTint * 0.28); sb = mix(sb, 0.56, yTint * 0.28);
  const lh = Math.exp(-Math.pow((r - 0.47) * 14, 2)) * 0.32;
  sr = mix(sr, 0.46, lh); sg = mix(sg, 0.50, lh); sb = mix(sb, 0.54, lh);

  const sideDist = Math.max(0, (Math.abs(lx) - 0.28) / 0.62);
  const vMask = smooth(0.04, 0.50, sideDist) * smooth(0.42, 0.52, r);
  const rA = 1 - smooth(0, 0.060, Math.abs(fbm(ang * 3.4 + (m1 - 0.5) * 1.15, r * 11 + (m2 - 0.5) * 0.85) - 0.5));
  const rB = 1 - smooth(0, 0.048, Math.abs(fbm(ang * 6.8 + (m2 - 0.5) * 1.45, r * 20 + 3.1) - 0.5));
  const rC = 1 - smooth(0, 0.036, Math.abs(fbm(ang * 13.5 + 1.7 + m1 * 1.6, r * 32 - 1.4) - 0.5));
  const vessels = clamp(rA * 0.60 + rB * 0.48 + rC * 0.30, 0, 1) * vMask;
  const dv = smooth(0.48, 0.66, fbm((ang * 3.4) * 0.7 + 4, r * 7.7 + 4)) * vMask * 0.32;
  sr = mix(sr, 0.58, dv); sg = mix(sg, 0.24, dv); sb = mix(sb, 0.24, dv);
  sr = mix(sr, 0.64, vessels * 0.62); sg = mix(sg, 0.14, vessels * 0.62); sb = mix(sb, 0.14, vessels * 0.62);

  const ep = smooth(0.56, 0.90, Math.abs(lx)) * (0.45 + 0.55 * smooth(0.32, 0, Math.abs(ly))) * 0.42;
  sr = mix(sr, 0.68, ep); sg = mix(sg, 0.34, ep); sb = mix(sb, 0.32, ep);
  const bp = smooth(-0.28, -0.62, ly) * 0.22;
  sr = mix(sr, 0.68, bp); sg = mix(sg, 0.42, bp); sb = mix(sb, 0.40, bp);

  const uSh = mix(0.28, 1.0, smooth(0.38, -0.06, ly + 0.12 * lx * lx));
  const lSh = mix(0.58, 1.0, smooth(-0.56, -0.18, ly));
  const cAO = mix(0.52, 1.0, smooth(0.92, 0.42, Math.abs(lx)));
  const sAO = uSh * lSh * cAO;

  const f1 = fbm(ang * 14, r * 9 + 1.3), f2 = fbm(ang * 32 + 4.1, r * 18);
  const rs = 0.5 + 0.5 * Math.sin(ang * 42 + f1 * 5), cr = smooth(0.32, 0.62, f2);
  const it = clamp((r - 0.15) / 0.265, 0, 1);
  let ir = mix(0.12, 0.05, smooth(0.55, 0.98, it)), ig = mix(0.31, 0.14, smooth(0.55, 0.98, it)), ib = mix(0.49, 0.27, smooth(0.55, 0.98, it));
  const lt = (rs * 0.58 + f1 * 0.42) * (1 - it * 0.55) * 0.72;
  ir = mix(ir, 0.28, lt) * (0.72 + 0.38 * cr); ig = mix(ig, 0.52, lt) * (0.72 + 0.38 * cr); ib = mix(ib, 0.66, lt) * (0.72 + 0.38 * cr);
  const col = Math.exp(-Math.pow((it - 0.22) * 5.8, 2)) * (0.42 + 0.40 * f1);
  ir = mix(ir, 0.45, col); ig = mix(ig, 0.36, col); ib = mix(ib, 0.20, col);
  const limb = smooth(0.345, 0.415, r) * (1 - smooth(0.415, 0.460, r)) * 0.90;
  ir = mix(ir, 0.028, limb); ig = mix(ig, 0.05, limb); ib = mix(ib, 0.09, limb);
  const iSh = 0.56 + 0.44 * smooth(0.36, -0.18, ly);
  const caust = Math.pow(Math.max(0, (-Lk[0] * lx - Lk[1] * ly) / (Math.hypot(Lk[0], Lk[1]) * (r + 1e-5))), 2.8) * (1 - it * 0.5) * 0.36;
  ir = ir * iSh + 0.28 * caust; ig = ig * iSh + 0.52 * caust; ib = ib * iSh + 0.66 * caust;

  const iMask = smooth(0.452, 0.405, r), pMask = 1 - smooth(0.142, 0.165, r);
  let er = mix(sr, ir, iMask), eg = mix(sg, ig, iMask), eb = mix(sb, ib, iMask);
  er = mix(er, 0.008, pMask); eg = mix(eg, 0.010, pMask); eb = mix(eb, 0.016, pMask);

  const ndlK = Math.max(0, lx * Lk[0] + ly * Lk[1] + lz * Lk[2]);
  const ndlF = Math.max(0, lx * Lf[0] + ly * Lf[1] + lz * Lf[2]);
  const wrapK = Math.max(0, (lx * Lk[0] + ly * Lk[1] + lz * Lk[2] + 0.25) / 1.25);
  const amb = 0.16, kI = 0.69, fI = 0.21;
  let lr = er * (amb + kI * (0.14 + 0.95 * wrapK) + fI * (0.10 + 0.65 * ndlF)) * sAO;
  let lg = eg * (amb + kI * (0.14 + 0.95 * wrapK) + fI * (0.10 + 0.65 * ndlF)) * sAO;
  let lb = eb * (amb + kI * (0.14 + 0.95 * wrapK) + fI * (0.10 + 0.65 * ndlF)) * sAO;

  const ry = -2 * lz * ly;
  const envT = smooth(-0.1, 0.4, ry);
  const fres = (0.04 + 0.42 * Math.pow(1 - lz, 3.6)) * mix(0.55, 1.0, sAO);
  const specK = Math.pow(Math.max(0, lx * Hk[0] + ly * Hk[1] + lz * Hk[2]), 480) * 2.15 * mix(0.4, 1.0, uSh);
  const specF = Math.pow(Math.max(0, lx * Hf[0] + ly * Hf[1] + lz * Hf[2]), 260) * 0.62 * mix(0.5, 1.0, uSh);
  const men = Math.exp(-Math.pow((ly + 0.40) * 28, 2)) * smooth(0.75, 0.15, Math.abs(lx)) * (0.12 + 0.35 * ndlK) * 0.32;
  lr += mix(0.16, 0.45, envT) * fres * 0.7 + kI * specK * 1.45 + fI * specF * 0.8 + men * 0.95;
  lg += mix(0.14, 0.56, envT) * fres * 0.7 + kI * specK * 1.40 + fI * specF * 0.95 + men * 0.96;
  lb += mix(0.13, 0.72, envT) * fres * 0.7 + kI * specK * 1.32 + fI * specF * 1.15 + men;
  return [lr, lg, lb];
}

const skinAlb = decodePNG(fs.readFileSync(path.join(ROOT, 'assets/textures/skin_albedo.png')));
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

const fb = fs.readFileSync(path.join(ROOT, 'assets/face_hair.bin'));
const fhdr = new Uint32Array(fb.buffer, fb.byteOffset, 4);
const fCount = fhdr[1], fPTS = fhdr[2];
const fPos = new Float32Array(fb.buffer, fb.byteOffset + 16, fCount * fPTS * 3);
const fCol = new Uint8Array(fb.buffer, fb.byteOffset + 16 + fCount * fPTS * 12, fCount * 3);
const fMeta = new Uint8Array(fb.buffer, fb.byteOffset + 16 + fCount * fPTS * 12 + fCount * 3, fCount * 4);

const PW = 640, PH = 420;
const sheet = new Uint8Array(PW * 2 * PH * 3);
const toS = (v) => Math.min(255, Math.max(0, Math.round(Math.pow(Math.max(0, v), 1 / 2.2) * 255)));

// --- PANEL 1: BOTH EYES + REAL 3D EYEBROWS + REAL 3D EYELASHES ---
{
  const SS = 2, W = PW * SS, H = PH * SS;
  const colF = new Float32Array(W * H * 3), zbuf = new Float32Array(W * H);
  colF.fill(0.05); zbuf.fill(-1e9);
  const cx = 0.0, cy = 1.588, cz = 0.130, sc = 4800 * SS;
  const xf = (x, y, z) => [W * 0.5 + (x - cx) * sc, H * 0.5 - (y - cy) * sc, z - cz];
  const sampleSkin = (u, v) => {
    const uu = ((u % 1) + 1) % 1, vv = ((v % 1) + 1) % 1;
    const k = (Math.floor(vv * (skinAlb.H - 1)) * skinAlb.W + Math.floor(uu * (skinAlb.W - 1))) * 3;
    return [Math.pow(skinAlb.rgb[k] / 255, 2.2), Math.pow(skinAlb.rgb[k + 1] / 255, 2.2), Math.pow(skinAlb.rgb[k + 2] / 255, 2.2)];
  };

  // Skin mesh
  const p = g.meshes[0].primitives[0];
  const pos = acc(p.attributes.POSITION), nrm = acc(p.attributes.NORMAL), uv = acc(p.attributes.TEXCOORD_0), vc = acc(p.attributes.COLOR_0), idx = acc(p.indices);
  for (let i = 0; i < idx.length; i += 3) {
    const i0 = idx[i], i1 = idx[i + 1], i2 = idx[i + 2];
    if (pos[i0 * 3 + 1] < 1.54 || pos[i0 * 3 + 1] > 1.64 || pos[i0 * 3 + 2] < 0.09) continue;
    const p0 = xf(pos[i0 * 3], pos[i0 * 3 + 1], pos[i0 * 3 + 2]);
    const p1 = xf(pos[i1 * 3], pos[i1 * 3 + 1], pos[i1 * 3 + 2]);
    const p2 = xf(pos[i2 * 3], pos[i2 * 3 + 1], pos[i2 * 3 + 2]);
    const area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1]);
    if (Math.abs(area) < 1e-4) continue;
    const minX = Math.max(0, Math.floor(Math.min(p0[0], p1[0], p2[0]))), maxX = Math.min(W - 1, Math.ceil(Math.max(p0[0], p1[0], p2[0])));
    const minY = Math.max(0, Math.floor(Math.min(p0[1], p1[1], p2[1]))), maxY = Math.min(H - 1, Math.ceil(Math.max(p0[1], p1[1], p2[1])));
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
      const nl = norm([w0 * nrm[i0 * 3] + w1 * nrm[i1 * 3] + w2 * nrm[i2 * 3], w0 * nrm[i0 * 3 + 1] + w1 * nrm[i1 * 3 + 1] + w2 * nrm[i2 * 3 + 1], w0 * nrm[i0 * 3 + 2] + w1 * nrm[i1 * 3 + 2] + w2 * nrm[i2 * 3 + 2]]);
      const nk = Math.max(0, nl[0] * Lk[0] + nl[1] * Lk[1] + nl[2] * Lk[2]), nf = Math.max(0, nl[0] * Lf[0] + nl[1] * Lf[1] + nl[2] * Lf[2]);
      colF[k * 3] = cr * (0.28 + 0.78 * nk + 0.28 * nf); colF[k * 3 + 1] = cg * (0.28 + 0.76 * nk + 0.30 * nf); colF[k * 3 + 2] = cb * (0.29 + 0.72 * nk + 0.34 * nf);
    }
  }

  // Realistic procedural spheres for both eyes!
  const ER = 0.01205;
  for (const ex of [-0.0329, 0.0329]) {
    const ey = 1.5793, ez = 0.1212;
    const [sx, sy] = xf(ex, ey, ez);
    const rp = ER * sc;
    for (let py = Math.max(0, Math.floor(sy - rp)); py <= Math.min(H - 1, Math.ceil(sy + rp)); py++) {
      for (let px = Math.max(0, Math.floor(sx - rp)); px <= Math.min(W - 1, Math.ceil(sx + rp)); px++) {
        const lx = (px - sx) / rp, ly = (sy - py) / rp, d2 = lx * lx + ly * ly;
        if (d2 > 1) continue;
        const lz = Math.sqrt(1 - d2), z = ez + lz * ER - cz, k = py * W + px;
        if (z <= zbuf[k]) continue;
        zbuf[k] = z;
        const c = shadeEye(lx, ly, lz);
        colF[k * 3] = c[0]; colF[k * 3 + 1] = c[1]; colF[k * 3 + 2] = c[2];
      }
    }
  }

  // Rasterize ALL 3,250 real 3D eyebrow & eyelash strands!
  for (let s = 0; s < fCount; s++) {
    const cr = Math.pow(fCol[s * 3] / 255, 2.2), cg = Math.pow(fCol[s * 3 + 1] / 255, 2.2), cb = Math.pow(fCol[s * 3 + 2] / 255, 2.2);
    const wBase = fMeta[s * 4] * 1.15e-6 * sc;
    const ao = 0.55 + 0.45 * (fMeta[s * 4 + 1] / 255);
    const base = s * fPTS * 3;
    for (let i = 0; i < fPTS - 1; i++) {
      const p0 = xf(fPos[base + i * 3], fPos[base + i * 3 + 1], fPos[base + i * 3 + 2]);
      const p1 = xf(fPos[base + (i + 1) * 3], fPos[base + (i + 1) * 3 + 1], fPos[base + (i + 1) * 3 + 2]);
      const radPx = Math.max(0.55, wBase * (1 - 0.80 * Math.pow((i + 0.5) / (fPTS - 1), 1.4)));
      const dx = p1[0] - p0[0], dy = p1[1] - p0[1], steps = Math.max(1, Math.ceil(Math.hypot(dx, dy)));
      for (let st = 0; st <= steps; st++) {
        const u = st / steps, px = p0[0] + dx * u, py = p0[1] + dy * u, pz = p0[2] + (p1[2] - p0[2]) * u;
        for (let yy = Math.max(0, Math.floor(py - radPx)); yy <= Math.min(H - 1, Math.ceil(py + radPx)); yy++) {
          for (let xx = Math.max(0, Math.floor(px - radPx)); xx <= Math.min(W - 1, Math.ceil(px + radPx)); xx++) {
            const d = Math.hypot(xx - px, yy - py);
            if (d > radPx + 0.35) continue;
            const k = yy * W + xx;
            if (pz < zbuf[k] - 0.00025) continue;
            const cov = Math.min(1, (radPx + 0.35 - d) / Math.max(0.45, radPx));
            if (cov > 0.35) zbuf[k] = Math.max(zbuf[k], pz);
            const lr = cr * ao * 0.92, lg = cg * ao * 0.92, lb = cb * ao * 0.92;
            colF[k * 3] = colF[k * 3] * (1 - cov) + lr * cov;
            colF[k * 3 + 1] = colF[k * 3 + 1] * (1 - cov) + lg * cov;
            colF[k * 3 + 2] = colF[k * 3 + 2] * (1 - cov) + lb * cov;
          }
        }
      }
    }
  }

  for (let y = 0; y < PH; y++) for (let x = 0; x < PW; x++) {
    let r = 0, gg = 0, b = 0;
    for (let dy = 0; dy < SS; dy++) for (let dx = 0; dx < SS; dx++) {
      const k = ((y * SS + dy) * W + (x * SS + dx)) * 3;
      r += colF[k]; gg += colF[k + 1]; b += colF[k + 2];
    }
    const o = (y * PW * 2 + x) * 3;
    sheet[o] = toS(r * 0.25); sheet[o + 1] = toS(gg * 0.25); sheet[o + 2] = toS(b * 0.25);
  }
}

// --- PANEL 2: EXTREME MACRO SINGLE EYEBALL ---
for (let py = 0; py < PH; py++) for (let px = 0; px < PW; px++) {
  const lx = (px - PW * 0.5) / (PH * 0.44), ly = (PH * 0.5 - py) / (PH * 0.44);
  const o = (py * PW * 2 + (PW + px)) * 3;
  const d2 = lx * lx + ly * ly;
  if (d2 > 1) { sheet[o] = 28; sheet[o + 1] = 32; sheet[o + 2] = 40; continue; }
  const c = shadeEye(lx, ly, Math.sqrt(1 - d2));
  sheet[o] = toS(c[0]); sheet[o + 1] = toS(c[1]); sheet[o + 2] = toS(c[2]);
}

savePNG(OUT, PW * 2, PH, sheet);
console.log(`Saved ${OUT}!`);
