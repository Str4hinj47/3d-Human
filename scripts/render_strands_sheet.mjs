/**
 * 2x Supersampled Multi-View Software Marschner Hair Strand Renderer
 *
 * Renders the ACTUAL assets/human_male_rigged.glb head + ALL 17,887 REAL 3D hair
 * strands from assets/hair_strands.bin with:
 *   - Exact z-buffer occlusion against the actual skull, face, & ears
 *   - True sub-pixel anti-aliased strand alpha coverage (2x SSAA!)
 *   - Dual-lobe Marschner / Kajiya-Kay specular highlights (R + TRT) + TT rim glow
 *   - Root-to-tip melanin gradient & per-strand thickness tapering
 */

import fs from 'node:fs';
import zlib from 'node:zlib';

function decodePNG(buf) {
  let off = 8, w = 0, h = 0, ct = 0; const idat = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off), type = buf.toString('ascii', off + 4, off + 8);
    const data = buf.subarray(off + 8, off + 8 + len);
    if (type === 'IHDR') { w = data.readUInt32BE(0); h = data.readUInt32BE(4); ct = data[9]; }
    else if (type === 'IDAT') idat.push(data);
    else if (type === 'IEND') break;
    off += 12 + len;
  }
  const ch = ct === 6 ? 4 : 3;
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const out = new Uint8Array(w * h * ch);
  for (let y = 0; y < h; y++) out.set(raw.subarray(y * (w * ch + 1) + 1, (y + 1) * (w * ch + 1)), y * w * ch);
  return { w, h, ch, data: out };
}

const CRC = new Uint32Array(256);
for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1); CRC[n] = c >>> 0; }
const crc32 = (b) => { let c = 0xffffffff; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
const pngChunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const b = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc32(b)); return Buffer.concat([l, b, c]); };
function savePNG(file, W, H, rgb) {
  const ih = Buffer.alloc(13); ih.writeUInt32BE(W, 0); ih.writeUInt32BE(H, 4); ih[8] = 8; ih[9] = 2;
  const raw = Buffer.alloc(H * (W * 3 + 1));
  for (let y = 0; y < H; y++) raw.set(rgb.subarray(y * W * 3, (y + 1) * W * 3), y * (W * 3 + 1) + 1);
  fs.writeFileSync(file, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), pngChunk('IHDR', ih), pngChunk('IDAT', zlib.deflateSync(raw, { level: 5 })), pngChunk('IEND', Buffer.alloc(0))]));
}

// Load GLB
const glb = fs.readFileSync('assets/human_male_rigged.glb');
const jl = glb.readUInt32LE(12);
const g = JSON.parse(glb.toString('utf8', 20, 20 + jl));
const bs = 20 + jl + 8;
const acc = (i) => {
  const a = g.accessors[i], bv = g.bufferViews[a.bufferView];
  const off = bs + (bv.byteOffset || 0) + (a.byteOffset || 0);
  const cc = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[a.type];
  const bsz = (a.componentType === 5126 || a.componentType === 5125) ? 4 : (a.componentType === 5123 ? 2 : 1);
  const raw = glb.buffer.slice(glb.byteOffset + off, glb.byteOffset + off + a.count * cc * bsz);
  if (a.componentType === 5126) return new Float32Array(raw);
  if (a.componentType === 5125) return new Uint32Array(raw);
  if (a.componentType === 5123) return new Uint16Array(raw);
  return new Uint8Array(raw);
};
const skinTex = (() => {
  const ti = g.materials[0].pbrMetallicRoughness.baseColorTexture.index;
  const bv = g.bufferViews[g.images[g.textures[ti].source].bufferView];
  return decodePNG(glb.subarray(bs + (bv.byteOffset || 0), bs + (bv.byteOffset || 0) + bv.byteLength));
})();
const sampleSkin = (u, v) => {
  const uu = ((u % 1) + 1) % 1, vv = ((v % 1) + 1) % 1;
  const k = (Math.floor(vv * (skinTex.h - 1)) * skinTex.w + Math.floor(uu * (skinTex.w - 1))) * skinTex.ch;
  return [Math.pow(skinTex.data[k] / 255, 2.2), Math.pow(skinTex.data[k + 1] / 255, 2.2), Math.pow(skinTex.data[k + 2] / 255, 2.2)];
};

// Load hair_strands.bin
const hbin = fs.readFileSync('assets/hair_strands.bin');
const magic = hbin.readUInt32LE(0);
if (magic !== 0x31545348) throw new Error('Bad HST1 magic');
const strandCount = hbin.readUInt32LE(4);
const PTS = hbin.readUInt32LE(8);
let off = 16;
const sPos = new Float32Array(hbin.buffer, hbin.byteOffset + off, strandCount * PTS * 3); off += sPos.byteLength;
const sCol = new Uint8Array(hbin.buffer, hbin.byteOffset + off, strandCount * 3); off += sCol.byteLength;
const sMeta = new Uint8Array(hbin.buffer, hbin.byteOffset + off, strandCount * 4);

function renderView(OW, OH, yawDeg, pitchDeg, cx, cy, cz, scale) {
  const SS = 2;
  const W = OW * SS, H = OH * SS;
  const sc = scale * SS;
  const colF = new Float32Array(W * H * 3);
  const zbuf = new Float32Array(W * H).fill(-1e9);

  // Clean studio gradient background (linear space)
  for (let y = 0; y < H; y++) {
    const t = y / H;
    const br = Math.pow((32 + (1 - t) * 26) / 255, 2.2);
    const bg = Math.pow((38 + (1 - t) * 28) / 255, 2.2);
    const bb = Math.pow((48 + (1 - t) * 32) / 255, 2.2);
    for (let x = 0; x < W; x++) {
      const k = (y * W + x) * 3;
      colF[k] = br; colF[k + 1] = bg; colF[k + 2] = bb;
    }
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
  const norm = (a) => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const Lk = norm([0.46, 0.62, 0.63]);
  const Lf = norm([-0.68, 0.25, 0.44]);
  const Lb = norm([-0.28, 0.55, -0.78]);
  const Hk = norm([Lk[0], Lk[1], Lk[2] + 1.0]);

  // 1) Rasterize head/neck/eyes triangles into z-buffer
  for (let mi = 0; mi < g.meshes.length; mi++) {
    for (const p of g.meshes[mi].primitives) {
      const isSkin = g.materials[p.material].name === 'MAT_Skin';
      const bf = g.materials[p.material].pbrMetallicRoughness.baseColorFactor || [1, 1, 1, 1];
      const pos = acc(p.attributes.POSITION), nrm = acc(p.attributes.NORMAL);
      const uv = p.attributes.TEXCOORD_0 !== undefined ? acc(p.attributes.TEXCOORD_0) : null;
      const vcol = p.attributes.COLOR_0 !== undefined ? acc(p.attributes.COLOR_0) : null;
      const idx = acc(p.indices);
      for (let i = 0; i < idx.length; i += 3) {
        const i0 = idx[i], i1 = idx[i + 1], i2 = idx[i + 2];
        if (isSkin && pos[i0 * 3 + 1] < 1.38 && pos[i1 * 3 + 1] < 1.38 && pos[i2 * 3 + 1] < 1.38) continue;
        const p0 = xf(pos[i0 * 3], pos[i0 * 3 + 1], pos[i0 * 3 + 2]);
        const p1 = xf(pos[i1 * 3], pos[i1 * 3 + 1], pos[i1 * 3 + 2]);
        const p2 = xf(pos[i2 * 3], pos[i2 * 3 + 1], pos[i2 * 3 + 2]);
        const area = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p2[0] - p0[0]) * (p1[1] - p0[1]);
        if (Math.abs(area) < 1e-4) continue;
        const n0 = xfD(nrm[i0 * 3], nrm[i0 * 3 + 1], nrm[i0 * 3 + 2]);
        const n1 = xfD(nrm[i1 * 3], nrm[i1 * 3 + 1], nrm[i1 * 3 + 2]);
        const n2 = xfD(nrm[i2 * 3], nrm[i2 * 3 + 1], nrm[i2 * 3 + 2]);
        if ((n0[2] + n1[2] + n2[2]) < -0.5) continue;
        const minX = Math.max(0, Math.floor(Math.min(p0[0], p1[0], p2[0])));
        const maxX = Math.min(W - 1, Math.ceil(Math.max(p0[0], p1[0], p2[0])));
        const minY = Math.max(0, Math.floor(Math.min(p0[1], p1[1], p2[1])));
        const maxY = Math.min(H - 1, Math.ceil(Math.max(p0[1], p1[1], p2[1])));
        const invA = 1 / area;
        for (let py = minY; py <= maxY; py++) {
          for (let px = minX; px <= maxX; px++) {
            const w0 = ((p1[0] - px) * (p2[1] - py) - (p2[0] - px) * (p1[1] - py)) * invA;
            const w1 = ((p2[0] - px) * (p0[1] - py) - (p0[0] - px) * (p2[1] - py)) * invA;
            const w2 = 1 - w0 - w1;
            if (w0 < 0 || w1 < 0 || w2 < 0) continue;
            const z = w0 * p0[2] + w1 * p1[2] + w2 * p2[2];
            const k = py * W + px;
            if (z <= zbuf[k]) continue;
            zbuf[k] = z;
            let cr = bf[0], cg = bf[1], cb = bf[2];
            if (isSkin && uv) {
              const s = sampleSkin(w0 * uv[i0 * 2] + w1 * uv[i1 * 2] + w2 * uv[i2 * 2], w0 * uv[i0 * 2 + 1] + w1 * uv[i1 * 2 + 1] + w2 * uv[i2 * 2 + 1]);
              cr *= s[0]; cg *= s[1]; cb *= s[2];
            }
            if (vcol) {
              cr *= w0 * vcol[i0 * 3] + w1 * vcol[i1 * 3] + w2 * vcol[i2 * 3];
              cg *= w0 * vcol[i0 * 3 + 1] + w1 * vcol[i1 * 3 + 1] + w2 * vcol[i2 * 3 + 1];
              cb *= w0 * vcol[i0 * 3 + 2] + w1 * vcol[i1 * 3 + 2] + w2 * vcol[i2 * 3 + 2];
            }
            let nx = w0 * n0[0] + w1 * n1[0] + w2 * n2[0];
            let ny = w0 * n0[1] + w1 * n1[1] + w2 * n2[1];
            let nz = w0 * n0[2] + w1 * n1[2] + w2 * n2[2];
            const nl = Math.hypot(nx, ny, nz) || 1; nx /= nl; ny /= nl; nz /= nl;
            const nk = Math.max(0, nx * Lk[0] + ny * Lk[1] + nz * Lk[2]);
            const nf = Math.max(0, nx * Lf[0] + ny * Lf[1] + nz * Lf[2]);
            const rim = Math.pow(Math.max(0, 1 - Math.abs(nz)), 2.6) * 0.08;
            colF[k * 3] = cr * (0.28 + 0.78 * nk + 0.28 * nf) + rim * 0.85;
            colF[k * 3 + 1] = cg * (0.28 + 0.76 * nk + 0.30 * nf) + rim * 0.90;
            colF[k * 3 + 2] = cb * (0.29 + 0.72 * nk + 0.34 * nf) + rim * 1.0;
          }
        }
      }
    }
  }

  // 2) Rasterize EVERY SINGLE REAL 3D HAIR STRAND with Marschner/Kajiya-Kay shading!
  const SC = [0.0, 1.59, 0.036];
  for (let s = 0; s < strandCount; s++) {
    const cr = Math.pow(sCol[s * 3] / 255, 2.2);
    const cg = Math.pow(sCol[s * 3 + 1] / 255, 2.2);
    const cb = Math.pow(sCol[s * 3 + 2] / 255, 2.2);
    const wBase = (0.36 + 0.44 * (sMeta[s * 4] / 255)) * 0.001 * sc; // true sub-mm width in SS pixels!
    const ao = 0.55 + 0.45 * (sMeta[s * 4 + 1] / 255);
    const shift = (sMeta[s * 4 + 2] / 255 - 0.5) * 0.16;

    const base = s * PTS * 3;
    for (let i = 0; i < PTS - 1; i++) {
      const a0 = base + i * 3, a1 = base + (i + 1) * 3;
      const wx0 = sPos[a0], wy0 = sPos[a0 + 1], wz0 = sPos[a0 + 2];
      const wx1 = sPos[a1], wy1 = sPos[a1 + 1], wz1 = sPos[a1 + 2];
      const p0 = xf(wx0, wy0, wz0), p1 = xf(wx1, wy1, wz1);
      const txW = wx1 - wx0, tyW = wy1 - wy0, tzW = wz1 - wz0;
      const tV = norm(xfD(txW, tyW, tzW));
      const mx = (wx0 + wx1) * 0.5 - SC[0], my = (wy0 + wy1) * 0.5 - SC[1], mz = (wz0 + wz1) * 0.5 - SC[2];
      const nV = norm(xfD(mx, my, mz));

      const tMid = (i + 0.5) / (PTS - 1);
      const radPx = Math.max(0.55, wBase * (1.0 - 0.68 * Math.pow(tMid, 1.35)));
      const rootTip = 0.48 + 0.72 * Math.min(1, tMid / 0.72);
      const ndlK = Math.max(0, nV[0] * Lk[0] + nV[1] * Lk[1] + nV[2] * Lk[2]);
      const ndlF = Math.max(0, nV[0] * Lf[0] + nV[1] * Lf[1] + nV[2] * Lf[2]);
      const ndlB = Math.max(0, nV[0] * Lb[0] + nV[1] * Lb[1] + nV[2] * Lb[2]);

      // Marschner / Kajiya-Kay dual lobes (shifted R primary + shifted TRT warm secondary!)
      const shiftR = tV[0] + nV[0] * (-0.08 + shift);
      const dotR = Math.max(-1, Math.min(1, (tV[0] + nV[0] * (-0.08 + shift)) * Hk[0] + (tV[1] + nV[1] * (-0.08 + shift)) * Hk[1] + (tV[2] + nV[2] * (-0.08 + shift)) * Hk[2]));
      const sinR = Math.sqrt(Math.max(0, 1 - dotR * dotR));
      const specR = Math.pow(sinR, 64) * 0.14 * (0.2 + 0.8 * ndlK);

      const dotT = Math.max(-1, Math.min(1, (tV[0] + nV[0] * (0.12 + shift)) * Hk[0] + (tV[1] + nV[1] * (0.12 + shift)) * Hk[1] + (tV[2] + nV[2] * (0.12 + shift)) * Hk[2]));
      const sinT = Math.sqrt(Math.max(0, 1 - dotT * dotT));
      const specTRT = Math.pow(sinT, 24) * 0.08 * (0.2 + 0.8 * ndlK);
      const rim = Math.pow(Math.max(0, 1 - Math.abs(nV[2])), 2.6) * (0.04 + 0.22 * ndlB);

      const diff = (0.30 + 0.85 * ndlK + 0.30 * ndlF) * ao * rootTip;
      const lr = cr * diff + specR * 1.0 + specTRT * (cr * 3.0 + 0.05) + rim * cr * 2.2;
      const lg = cg * diff + specR * 0.88 + specTRT * (cg * 2.4 + 0.02) + rim * cg * 1.6;
      const lb = cb * diff + specR * 0.72 + specTRT * (cb * 1.7 + 0.01) + rim * cb * 1.1;

      const dx = p1[0] - p0[0], dy = p1[1] - p0[1];
      const segPx = Math.hypot(dx, dy);
      const steps = Math.max(1, Math.ceil(segPx));
      for (let st = 0; st <= steps; st++) {
        const u = st / steps;
        const px = p0[0] + dx * u, py = p0[1] + dy * u, pz = p0[2] + (p1[2] - p0[2]) * u;
        const ix0 = Math.max(0, Math.floor(px - radPx)), ix1 = Math.min(W - 1, Math.ceil(px + radPx));
        const iy0 = Math.max(0, Math.floor(py - radPx)), iy1 = Math.min(H - 1, Math.ceil(py + radPx));
        for (let yy = iy0; yy <= iy1; yy++) {
          for (let xx = ix0; xx <= ix1; xx++) {
            const d = Math.hypot(xx - px, yy - py);
            if (d > radPx + 0.4) continue;
            const k = yy * W + xx;
            if (pz < zbuf[k] - 0.0005) continue;
            const cov = Math.min(1, Math.max(0, (radPx + 0.35 - d) / Math.max(0.45, radPx)));
            if (cov > 0.35) zbuf[k] = Math.max(zbuf[k], pz);
            colF[k * 3] = colF[k * 3] * (1 - cov) + lr * cov;
            colF[k * 3 + 1] = colF[k * 3 + 1] * (1 - cov) + lg * cov;
            colF[k * 3 + 2] = colF[k * 3 + 2] * (1 - cov) + lb * cov;
          }
        }
      }
    }
  }

  // Box-downsample 2x2 SSAA -> crisp anti-aliased OW x OH
  const out = new Uint8Array(OW * OH * 3);
  const toS = (v) => Math.min(255, Math.max(0, Math.round(Math.pow(Math.max(0, v), 1 / 2.2) * 255)));
  for (let y = 0; y < OH; y++) {
    for (let x = 0; x < OW; x++) {
      let sr = 0, sg = 0, sb = 0;
      for (let dy = 0; dy < SS; dy++) for (let dx = 0; dx < SS; dx++) {
        const k = ((y * SS + dy) * W + (x * SS + dx)) * 3;
        sr += colF[k]; sg += colF[k + 1]; sb += colF[k + 2];
      }
      const inv = 1 / (SS * SS);
      const o = (y * OW + x) * 3;
      out[o] = toS(sr * inv); out[o + 1] = toS(sg * inv); out[o + 2] = toS(sb * inv);
    }
  }
  return out;
}

fs.mkdirSync('renders/hair_strands_check', { recursive: true });
const PW = 400, PH = 400;
const views = [
  { name: '01_front',   yaw: 0,    pitch: 4,   cy: 1.59, cz: 0.04, scale: 1450 },
  { name: '02_threeq',  yaw: 38,   pitch: 8,   cy: 1.59, cz: 0.04, scale: 1450 },
  { name: '03_side_r',  yaw: -90,  pitch: 2,   cy: 1.59, cz: 0.04, scale: 1450 },
  { name: '04_back',    yaw: 180,  pitch: 4,   cy: 1.59, cz: 0.04, scale: 1450 },
  { name: '05_top',     yaw: 0,    pitch: 84,  cy: 1.61, cz: 0.04, scale: 1550 },
  { name: '06_closeup', yaw: -32,  pitch: 10,  cy: 1.60, cz: 0.06, scale: 1900 },
];

const sheetW = PW * 3, sheetH = PH * 2;
const sheet = new Uint8Array(sheetW * sheetH * 3);
views.forEach((v, idx) => {
  const img = renderView(PW, PH, v.yaw, v.pitch, 0.0, v.cy, v.cz, v.scale);
  savePNG(`renders/hair_strands_check/${v.name}.png`, PW, PH, img);
  const col = idx % 3, row = Math.floor(idx / 3);
  for (let y = 0; y < PH; y++) sheet.set(img.subarray(y * PW * 3, (y + 1) * PW * 3), ((row * PH + y) * sheetW + col * PW) * 3);
});
savePNG('renders/hair_strands_check/strands_sheet.png', sheetW, sheetH, sheet);
console.log('Saved renders/hair_strands_check/strands_sheet.png!');
