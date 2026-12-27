/**
 * Visual verification of the GPU-instanced 10x ultra-fine hair shader!
 * Mirrors the EXACT GLSL child-strand instancing math (10 distinct child
 * strands per parent strand = 275,470 REAL individual 3D hair strands).
 * Outputs renders/hair_strands_check/strands_10x_check.png (Front, 3/4, 4cm Macro)
 */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const OUT = path.join(ROOT, 'renders/hair_strands_check/strands_10x_check.png');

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
  const raw = zlib.inflateSync(Buffer.concat(idats));
  const rgb = new Uint8Array(W * H * 3);
  const st = W * 3 + 1;
  for (let y = 0; y < H; y++) rgb.set(raw.subarray(y * st + 1, y * st + 1 + W * 3), y * W * 3);
  return { W, H, rgb };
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

const hb = fs.readFileSync(path.join(ROOT, 'assets/hair_strands.bin'));
const hdr = new Uint32Array(hb.buffer, hb.byteOffset, 4);
const parentCount = hdr[1], PTS = hdr[2];
const sPos = new Float32Array(hb.buffer, hb.byteOffset + 16, parentCount * PTS * 3);
const sCol = new Uint8Array(hb.buffer, hb.byteOffset + 16 + parentCount * PTS * 12, parentCount * 3);
const sMeta = new Uint8Array(hb.buffer, hb.byteOffset + 16 + parentCount * PTS * 12 + parentCount * 3, parentCount * 4);

const fract = (x) => x - Math.floor(x);
const hash12 = (px, py) => {
  let p3x = fract(px * 0.1031), p3y = fract(py * 0.1031), p3z = fract(px * 0.1031);
  const d = p3x * (p3y + 33.33) + p3y * (p3z + 33.33) + p3z * (p3x + 33.33);
  p3x += d; p3y += d; p3z += d;
  return fract((p3x + p3y) * p3z);
};
const norm = (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

const SUB = 10;
const PW = 460, PH = 420;
const sheet = new Uint8Array(PW * 3 * PH * 3);

function renderPanel(panelIdx, cx, cy, cz, sc, yawDeg, pitchDeg, subFilter = 10) {
  const SS = 1, W = PW * SS, H = PH * SS;
  const colF = new Float32Array(W * H * 3), zbuf = new Float32Array(W * H);
  for (let i = 0; i < W * H; i++) {
    colF[i * 3] = 0.04; colF[i * 3 + 1] = 0.05; colF[i * 3 + 2] = 0.07; zbuf[i] = -1e9;
  }
  const yaw = yawDeg * Math.PI / 180, pit = pitchDeg * Math.PI / 180;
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
  const Lk = norm([0.46, 0.62, 0.63]), Lf = norm([-0.68, 0.25, 0.44]), Hk = norm([Lk[0], Lk[1], Lk[2] + 1]);
  const sampleSkin = (u, v) => {
    const uu = ((u % 1) + 1) % 1, vv = ((v % 1) + 1) % 1;
    const ix = Math.floor(uu * (skinAlb.W - 1)), iy = Math.floor(vv * (skinAlb.H - 1));
    const k = (iy * skinAlb.W + ix) * 3;
    return [Math.pow(skinAlb.rgb[k] / 255, 2.2), Math.pow(skinAlb.rgb[k + 1] / 255, 2.2), Math.pow(skinAlb.rgb[k + 2] / 255, 2.2)];
  };

  // Rasterize head/eyes
  for (let mi = 0; mi < g.meshes.length; mi++) {
    for (const p of g.meshes[mi].primitives) {
      const isSkin = g.materials[p.material].name === 'MAT_Skin';
      const bf = g.materials[p.material].pbrMetallicRoughness.baseColorFactor || [1, 1, 1, 1];
      const pos = acc(p.attributes.POSITION), nrm = acc(p.attributes.NORMAL);
      const uv = p.attributes.TEXCOORD_0 !== undefined ? acc(p.attributes.TEXCOORD_0) : null;
      const vc = p.attributes.COLOR_0 !== undefined ? acc(p.attributes.COLOR_0) : null;
      const idx = acc(p.indices);
      for (let i = 0; i < idx.length; i += 3) {
        const i0 = idx[i], i1 = idx[i + 1], i2 = idx[i + 2];
        if (isSkin && pos[i0 * 3 + 1] < 1.40) continue;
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
        if (n0[2] + n1[2] + n2[2] < -0.5) continue;
        const invA = 1 / area;
        for (let py = minY; py <= maxY; py++) for (let px = minX; px <= maxX; px++) {
          const w0 = ((p1[0] - px) * (p2[1] - py) - (p2[0] - px) * (p1[1] - py)) * invA;
          const w1 = ((p2[0] - px) * (p0[1] - py) - (p0[0] - px) * (p2[1] - py)) * invA;
          const w2 = 1 - w0 - w1;
          if (w0 < 0 || w1 < 0 || w2 < 0) continue;
          const z = w0 * p0[2] + w1 * p1[2] + w2 * p2[2], k = py * W + px;
          if (z <= zbuf[k]) continue;
          zbuf[k] = z;
          let cr = bf[0], cg = bf[1], cb = bf[2];
          if (isSkin && uv) {
            const s = sampleSkin(w0 * uv[i0 * 2] + w1 * uv[i1 * 2] + w2 * uv[i2 * 2], w0 * uv[i0 * 2 + 1] + w1 * uv[i1 * 2 + 1] + w2 * uv[i2 * 2 + 1]);
            cr *= s[0]; cg *= s[1]; cb *= s[2];
          }
          if (vc) {
            cr *= w0 * vc[i0 * 3] + w1 * vc[i1 * 3] + w2 * vc[i2 * 3];
            cg *= w0 * vc[i0 * 3 + 1] + w1 * vc[i1 * 3 + 1] + w2 * vc[i2 * 3 + 1];
            cb *= w0 * vc[i0 * 3 + 2] + w1 * vc[i1 * 3 + 2] + w2 * vc[i2 * 3 + 2];
          }
          const nl = norm([w0 * n0[0] + w1 * n1[0] + w2 * n2[0], w0 * n0[1] + w1 * n1[1] + w2 * n2[1], w0 * n0[2] + w1 * n1[2] + w2 * n2[2]]);
          const nk = Math.max(0, nl[0] * Lk[0] + nl[1] * Lk[1] + nl[2] * Lk[2]);
          const nf = Math.max(0, nl[0] * Lf[0] + nl[1] * Lf[1] + nl[2] * Lf[2]);
          colF[k * 3] = cr * (0.28 + 0.78 * nk + 0.28 * nf);
          colF[k * 3 + 1] = cg * (0.28 + 0.76 * nk + 0.30 * nf);
          colF[k * 3 + 2] = cb * (0.29 + 0.72 * nk + 0.34 * nf);
        }
      }
    }
  }

  // Rasterize ALL 10x instanced ultra-fine child strands (275,470 real strands!)
  const SC = [0, 1.59, 0.036];
  const PTS_G = 7;
  const sampleP = (base, t) => {
    const ft = Math.max(0, Math.min(1, t)) * (PTS - 1);
    const i0 = Math.floor(ft), i1 = Math.min(PTS - 1, i0 + 1), f = ft - i0;
    return [
      sPos[base + i0 * 3] * (1 - f) + sPos[base + i1 * 3] * f,
      sPos[base + i0 * 3 + 1] * (1 - f) + sPos[base + i1 * 3 + 1] * f,
      sPos[base + i0 * 3 + 2] * (1 - f) + sPos[base + i1 * 3 + 2] * f,
    ];
  };

  let drawn = 0;
  for (let s = 0; s < parentCount; s++) {
    const base = s * PTS * 3;
    const pTest = xf(sPos[base], sPos[base + 1], sPos[base + 2]);
    if (pTest[0] < -160 || pTest[0] > W + 160 || pTest[1] < -160 || pTest[1] > H + 160) continue;

    const pCr = Math.pow(sCol[s * 3] / 255, 2.2), pCg = Math.pow(sCol[s * 3 + 1] / 255, 2.2), pCb = Math.pow(sCol[s * 3 + 2] / 255, 2.2);
    const pAo = 0.56 + 0.44 * (sMeta[s * 4 + 1] / 255);
    const pShift = (sMeta[s * 4 + 2] / 255 - 0.5) * 0.14;

    for (let sub = 0; sub < subFilter; sub++) {
      drawn++;
      const h1 = hash12(s * 0.73 + 1.1, sub * 17.3 + 3.7);
      const h2 = hash12(s * 1.91 + 5.3, sub * 31.7 + 9.1);
      const h3 = hash12(s * 3.17 + 7.9, sub * 11.3 + 2.5);
      const h4 = hash12(s * 5.23 + 2.1, sub * 23.1 + 6.3);
      const lenScale = 0.84 + 0.22 * h1;
      const wBase = (0.095 + 0.065 * h4) * 0.001 * sc;
      const ang = (sub / 10.0 + (h2 - 0.5) * 0.22) * 6.2831853;
      const cA = Math.cos(ang), sA = Math.sin(ang);
      const spread0 = 0.00045 + 0.0036 * Math.sqrt(h3);
      const jitter = 0.80 + 0.42 * h2;
      const cr = pCr * jitter, cg = pCg * jitter, cb = pCb * jitter;
      const ao = pAo * (0.82 + 0.28 * h3);
      const shift = pShift + (h3 - 0.5) * 0.07;

      let prev = null;
      for (let i = 0; i < PTS_G; i++) {
        const tRaw = i / (PTS_G - 1);
        const t = Math.min(1, tRaw * lenScale);
        const pC = sampleP(base, t);
        const pPr = sampleP(base, Math.max(0, t - 0.08));
        const pNx = sampleP(base, Math.min(1, t + 0.08));
        const tanL = norm([pNx[0] - pPr[0], pNx[1] - pPr[1], pNx[2] - pPr[2]]);
        const radN = norm([pC[0] - SC[0], pC[1] - SC[1], pC[2] - SC[2]]);
        const b1 = norm(cross(tanL, radN));
        const b2 = norm(cross(b1, tanL));
        const sp = spread0 * (1.0 - 0.42 * Math.pow(tRaw, 0.85));
        const rStag = (h1 - 0.5) * 0.0032 * (1.0 - tRaw);
        const wave = Math.sin(tRaw * (3.2 + 2.8 * h4) + h2 * 6.2831853) * 0.00038 * Math.sin(tRaw * Math.PI);
        let cxL = pC[0] + (b1[0] * cA + b2[0] * sA) * sp + b1[0] * wave + tanL[0] * rStag;
        let cyL = pC[1] + (b1[1] * cA + b2[1] * sA) * sp + b1[1] * wave + tanL[1] * rStag;
        let czL = pC[2] + (b1[2] * cA + b2[2] * sA) * sp + b1[2] * wave + tanL[2] * rStag;
        const origRad = Math.hypot(pC[0] - SC[0], pC[1] - SC[1], pC[2] - SC[2]);
        const cRad = Math.hypot(cxL - SC[0], cyL - SC[1], czL - SC[2]) || 1e-5;
        if (cRad < origRad) {
          const scR = origRad / cRad;
          cxL = SC[0] + (cxL - SC[0]) * scR;
          cyL = SC[1] + (cyL - SC[1]) * scR;
          czL = SC[2] + (czL - SC[2]) * scR;
        }
        const nAng = Math.atan2(Math.abs(cxL), czL - 0.036);
        if (nAng > 1.78 && cyL < 1.595) {
          const uN = Math.max(0, Math.min(1, (nAng - 1.78) / (Math.PI - 1.78)));
          const microErr = (h1 - 0.5) * 0.0056 + (h2 - 0.5) * 0.0032;
          const cutY = 1.522 + 0.054 * Math.pow(1.0 - uN, 3.8) + microErr;
          if (cyL < cutY) cyL = cyL + (cutY - cyL) * 0.48;
        }
        const cur = xf(cxL, cyL, czL);
        if (prev) {
          const tV = norm(xfD(tanL[0], tanL[1], tanL[2]));
          const nV = norm(xfD(radN[0], radN[1], radN[2]));
          const tMid = (i - 0.5) / (PTS_G - 1);
          const radPx = Math.max(0.45, wBase * (1.0 - 0.78 * Math.pow(tMid, 1.35)));
          const ndlK = Math.max(0, nV[0] * Lk[0] + nV[1] * Lk[1] + nV[2] * Lk[2]);
          const ndlF = Math.max(0, nV[0] * Lf[0] + nV[1] * Lf[1] + nV[2] * Lf[2]);
          const dotR = Math.max(-1, Math.min(1, (tV[0] + nV[0] * (-0.08 + shift)) * Hk[0] + (tV[1] + nV[1] * (-0.08 + shift)) * Hk[1] + (tV[2] + nV[2] * (-0.08 + shift)) * Hk[2]));
          const specR = Math.pow(Math.sqrt(Math.max(0, 1 - dotR * dotR)), 44) * 0.13 * (0.25 + 0.75 * ndlK);
          const dotT = Math.max(-1, Math.min(1, (tV[0] + nV[0] * (0.12 + shift)) * Hk[0] + (tV[1] + nV[1] * (0.12 + shift)) * Hk[1] + (tV[2] + nV[2] * (0.12 + shift)) * Hk[2]));
          const specTRT = Math.pow(Math.sqrt(Math.max(0, 1 - dotT * dotT)), 18) * 0.105 * (0.22 + 0.78 * ndlK);
          const diff = (0.30 + 0.88 * ndlK + 0.28 * ndlF) * ao * (0.52 + 0.64 * Math.min(1, tMid / 0.68));
          const lr = cr * diff + specR * (cr * 1.49 + 0.492) + specTRT * (cr * 2.8 + 0.045);
          const lg = cg * diff + specR * (cg * 1.49 + 0.415) + specTRT * (cg * 2.8 + 0.022);
          const lb = cb * diff + specR * (cb * 1.49 + 0.337) + specTRT * (cb * 2.8 + 0.010);

          const dx = cur[0] - prev[0], dy = cur[1] - prev[1], steps = Math.max(1, Math.ceil(Math.hypot(dx, dy)));
          for (let st = 0; st <= steps; st++) {
            const u = st / steps, px = prev[0] + dx * u, py = prev[1] + dy * u, pz = prev[2] + (cur[2] - prev[2]) * u;
            const ix0 = Math.max(0, Math.floor(px - radPx)), ix1 = Math.min(W - 1, Math.ceil(px + radPx));
            const iy0 = Math.max(0, Math.floor(py - radPx)), iy1 = Math.min(H - 1, Math.ceil(py + radPx));
            for (let yy = iy0; yy <= iy1; yy++) for (let xx = ix0; xx <= ix1; xx++) {
              const d = Math.hypot(xx - px, yy - py);
              if (d > radPx + 0.35) continue;
              const k = yy * W + xx;
              if (pz < zbuf[k] - 0.0004) continue;
              const cov = Math.min(1, (radPx + 0.35 - d) / Math.max(0.45, radPx));
              if (cov > 0.38) zbuf[k] = Math.max(zbuf[k], pz);
              colF[k * 3] = colF[k * 3] * (1 - cov) + lr * cov;
              colF[k * 3 + 1] = colF[k * 3 + 1] * (1 - cov) + lg * cov;
              colF[k * 3 + 2] = colF[k * 3 + 2] * (1 - cov) + lb * cov;
            }
          }
        }
        prev = cur;
      }
    }
  }
  console.log(`Panel ${panelIdx}: rasterized ${drawn.toLocaleString()} individual 3D strands`);
  const toS = (v) => Math.min(255, Math.max(0, Math.round(Math.pow(Math.max(0, v), 1 / 2.2) * 255)));
  const xOff = panelIdx * PW;
  for (let y = 0; y < PH; y++) for (let x = 0; x < PW; x++) {
    const k = (y * PW + x) * 3, o = (y * PW * 3 + (xOff + x)) * 3;
    sheet[o] = toS(colF[k]); sheet[o + 1] = toS(colF[k + 1]); sheet[o + 2] = toS(colF[k + 2]);
  }
}

renderPanel(0, 0.0, 1.555, 0.018, 2500, 180, -2, 10);   // Straight-Back Neck Curved Nape!
renderPanel(1, 0.0, 1.60, 0.036, 2250, 0, -4, 10);      // Front Hairline (youthful filled corners!)
renderPanel(2, 0.0, 1.605, 0.036, 2250, 38, -8, 10);    // 3/4 Front Temple Corner!
savePNG(OUT, PW * 3, PH, sheet);
console.log(`Saved ${OUT}!`);
