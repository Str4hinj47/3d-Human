#!/usr/bin/env node
/**
 * Build a standalone, clothes-free rigged GLB with EVERYTHING baked in:
 *   - Full 55-bone Human_Rig + all 5 animations (Idle, Walk, Wave, Squat, TPose)
 *   - Embedded 1536x1536 PBR skin textures (albedo, normal, roughness)
 *   - Smooth glossy blue-hazel eyes (512x512 procedural PNG albedo, weighted to eye.L / eye.R)
 *   - All 41,983 scalp hair strands baked as real tapered 3D ribbons (COLOR_0, weighted 100% to head)
 *   - All 5,090 eyebrow & eyelash strands baked as real tapered 3D ribbons (COLOR_0, weighted 100% to head)
 *   - ZERO clothes!
 *
 * Output: assets/human_male_rigged_with_hair.glb
 * Works directly in Blender, Unity, Unreal, Godot, and Three.js (no custom shaders required!).
 */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const ROOT = process.cwd();
const SRC_GLB = path.join(ROOT, 'assets/human_male_rigged.glb');
const HAIR_BIN = path.join(ROOT, 'assets/hair_strands.bin');
const FACE_BIN = path.join(ROOT, 'assets/face_hair.bin');
const OUT_GLB = path.join(ROOT, 'assets/human_male_rigged_with_hair.glb');

// ---- Pure Node PNG encoder (zero dependencies) ----
function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c ^= buf[i];
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
  }
  return (c ^ 0xffffffff) >>> 0;
}
function pngChunk(type, data) {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length, 0);
  const tag = Buffer.from(type, 'ascii');
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([tag, data])), 0);
  return Buffer.concat([len, tag, data, crc]);
}
function encodePNG(width, height, rgba) {
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  const raw = Buffer.alloc((width * 4 + 1) * height);
  for (let y = 0; y < height; y++) {
    const rowOff = y * (width * 4 + 1);
    raw[rowOff] = 0; // filter None
    rgba.copy(raw, rowOff + 1, y * width * 4, (y + 1) * width * 4);
  }
  const idat = zlib.deflateSync(raw, { level: 6 });
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    pngChunk('IHDR', ihdr),
    pngChunk('IDAT', idat),
    pngChunk('IEND', Buffer.alloc(0)),
  ]);
}

// ---- Deterministic hash & smooth noise for eye texture ----
function hash2(x, y) {
  const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return n - Math.floor(n);
}
function vnoise(x, y) {
  const ix = Math.floor(x), iy = Math.floor(y);
  const fx = x - ix, fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
  const a = hash2(ix, iy), b = hash2(ix + 1, iy);
  const c = hash2(ix, iy + 1), d = hash2(ix + 1, iy + 1);
  return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy;
}
function fbm(x, y) {
  let v = 0, a = 0.5;
  for (let i = 0; i < 4; i++) {
    v += a * vnoise(x, y);
    x *= 2.03; y *= 2.01; a *= 0.5;
  }
  return v;
}
const clamp = (x, lo, hi) => (x < lo ? lo : x > hi ? hi : x);
const mix = (a, b, t) => a + (b - a) * t;
const smoothstep = (e0, e1, x) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
};

// Generate crisp 512x512 equirectangular blue-hazel eye texture (+Z is center u=0.5, v=0.5)
function buildEyePNG(size = 512) {
  const rgba = Buffer.alloc(size * size * 4);
  for (let py = 0; py < size; py++) {
    const v = (py + 0.5) / size; // 0 top (+Y), 1 bottom (-Y)
    const theta = v * Math.PI; // 0 = +Y, pi = -Y
    const sinT = Math.sin(theta), cosT = Math.cos(theta);
    for (let px = 0; px < size; px++) {
      const u = (px + 0.5) / size;
      // Map u=0.5 -> +Z front (phi=0)
      const phi = (u - 0.5) * Math.PI * 2;
      const lx = sinT * Math.sin(phi);
      const ly = cosT;
      const lz = sinT * Math.cos(phi);

      const isFront = lz > 0 ? 1 : 0;
      const r = Math.hypot(lx, ly);
      const rI = r * 1.0;
      const ang = Math.atan2(ly, lx);

      // Sclera base + gentle mottle + subtle capillaries
      const m1 = fbm(lx * 10 + 1.2, ly * 10 + 2.4);
      const m2 = fbm(lx * 24 - 3.1, ly * 24 + 4.5);
      let sr = 0.80 * (0.91 + 0.14 * m1);
      let sg = 0.77 * (0.91 + 0.14 * m1);
      let sb = 0.74 * (0.91 + 0.14 * m1);
      const limbalHalo = Math.exp(-Math.pow((r - 0.47) * 14, 2));
      sr = mix(sr, 0.50, limbalHalo * 0.30);
      sg = mix(sg, 0.53, limbalHalo * 0.30);
      sb = mix(sb, 0.58, limbalHalo * 0.30);

      const sideDist = Math.max(0, (Math.abs(lx) - 0.28) / 0.62);
      const vesselMask = smoothstep(0.04, 0.50, sideDist) * smoothstep(0.42, 0.52, r) * isFront;
      const rA = 1 - smoothstep(0, 0.065, Math.abs(fbm(ang * 3.4 + (m1 - 0.5) * 1.1, r * 11 + (m2 - 0.5) * 0.8) - 0.5));
      const rB = 1 - smoothstep(0, 0.052, Math.abs(fbm(ang * 6.8 + (m2 - 0.5) * 1.4, r * 20 + 3.1) - 0.5));
      const vessels = clamp(rA * 0.55 + rB * 0.42, 0, 1) * vesselMask;
      sr = mix(sr, 0.66, vessels * 0.58);
      sg = mix(sg, 0.18, vessels * 0.58);
      sb = mix(sb, 0.18, vessels * 0.58);

      const edgePink = smoothstep(0.56, 0.90, Math.abs(lx)) * (0.45 + 0.55 * smoothstep(0.32, 0, Math.abs(ly))) * isFront;
      sr = mix(sr, 0.72, edgePink * 0.38);
      sg = mix(sg, 0.38, edgePink * 0.38);
      sb = mix(sb, 0.36, edgePink * 0.38);

      // Detailed blue-hazel iris
      const f1 = fbm(ang * 14, rI * 9 + 1.3);
      const f2 = fbm(ang * 32 + 4.1, rI * 18);
      const streak = 0.5 + 0.5 * Math.sin(ang * 42 + f1 * 5);
      const crypts = smoothstep(0.32, 0.62, f2);
      const irisT = clamp((rI - 0.15) / (0.415 - 0.15), 0, 1);

      let ir = mix(0.14, 0.06, smoothstep(0.55, 0.98, irisT));
      let ig = mix(0.34, 0.16, smoothstep(0.55, 0.98, irisT));
      let ib = mix(0.54, 0.31, smoothstep(0.55, 0.98, irisT));
      const lf = (streak * 0.58 + f1 * 0.42) * (1 - irisT * 0.55) * 0.72;
      ir = mix(ir, 0.32, lf); ig = mix(ig, 0.57, lf); ib = mix(ib, 0.72, lf);
      const cr = 0.72 + 0.38 * crypts;
      ir *= cr; ig *= cr; ib *= cr;
      const coll = Math.exp(-Math.pow((irisT - 0.22) * 5.8, 2)) * (0.42 + 0.40 * f1);
      ir = mix(ir, 0.50, coll); ig = mix(ig, 0.40, coll); ib = mix(ib, 0.23, coll);

      const limbal = smoothstep(0.345, 0.415, rI) * (1 - smoothstep(0.415, 0.460, rI));
      ir = mix(ir, 0.03, limbal * 0.90);
      ig = mix(ig, 0.06, limbal * 0.90);
      ib = mix(ib, 0.10, limbal * 0.90);

      const irisBlend = isFront ? smoothstep(0.452, 0.405, rI) : 0;
      const pupilBlend = isFront ? (1 - smoothstep(0.142, 0.165, rI)) : 0;
      let er = mix(sr, ir, irisBlend);
      let eg = mix(sg, ig, irisBlend);
      let eb = mix(sb, ib, irisBlend);
      er = mix(er, 0.015, pupilBlend);
      eg = mix(eg, 0.018, pupilBlend);
      eb = mix(eb, 0.025, pupilBlend);

      // Gentle upper-eyelid shading baked subtly into iris/top sclera
      const upShade = mix(0.70, 1.0, smoothstep(0.45, -0.05, ly + 0.12 * lx * lx));
      er *= upShade; eg *= upShade; eb *= upShade;

      // Linear -> sRGB byte
      const off = (py * size + px) * 4;
      rgba[off]     = clamp(Math.round(Math.pow(clamp(er, 0, 1), 1 / 2.2) * 255), 0, 255);
      rgba[off + 1] = clamp(Math.round(Math.pow(clamp(eg, 0, 1), 1 / 2.2) * 255), 0, 255);
      rgba[off + 2] = clamp(Math.round(Math.pow(clamp(eb, 0, 1), 1 / 2.2) * 255), 0, 255);
      rgba[off + 3] = 255;
    }
  }
  return encodePNG(size, size, rgba);
}

// Generate smooth UV sphere centered at (cx, cy, cz) with +Z mapped to u=0.5, v=0.5
function buildEyeSphere(cx, cy, cz, radius, jointIdx, segs = 36, rings = 24) {
  const vCount = (rings + 1) * (segs + 1);
  const pos = new Float32Array(vCount * 3);
  const nrm = new Float32Array(vCount * 3);
  const uv = new Float32Array(vCount * 2);
  const jnt = new Uint8Array(vCount * 4);
  const wgt = new Uint8Array(vCount * 4);
  const idx = new Uint16Array(rings * segs * 6);

  let vi = 0, ii = 0;
  for (let r = 0; r <= rings; r++) {
    const v = r / rings;
    const theta = v * Math.PI;
    const sinT = Math.sin(theta), cosT = Math.cos(theta);
    for (let s = 0; s <= segs; s++) {
      const u = s / segs;
      const phi = (u - 0.5) * Math.PI * 2;
      const nx = sinT * Math.sin(phi);
      const ny = cosT;
      const nz = sinT * Math.cos(phi);
      pos[vi * 3]     = cx + nx * radius;
      pos[vi * 3 + 1] = cy + ny * radius;
      pos[vi * 3 + 2] = cz + nz * radius;
      nrm[vi * 3]     = nx;
      nrm[vi * 3 + 1] = ny;
      nrm[vi * 3 + 2] = nz;
      uv[vi * 2]     = u;
      uv[vi * 2 + 1] = v;
      jnt[vi * 4] = jointIdx;
      wgt[vi * 4] = 255;
      vi++;
    }
  }
  const stride = segs + 1;
  for (let r = 0; r < rings; r++) {
    for (let s = 0; s < segs; s++) {
      const a = r * stride + s;
      const b = a + 1;
      const c = a + stride;
      const d = c + 1;
      idx[ii++] = a; idx[ii++] = c; idx[ii++] = b;
      idx[ii++] = b; idx[ii++] = c; idx[ii++] = d;
    }
  }
  return { pos, nrm, uv, jnt, wgt, idx };
}

// Deterministic hash for natural per-strand width/color/roll variation
function hash12(px, py) {
  let x = (px * 0.1031) % 1; if (x < 0) x += 1;
  let y = (py * 0.1031) % 1; if (y < 0) y += 1;
  let z = (px * 0.1031) % 1; if (z < 0) z += 1;
  const d = x * (y + 33.33) + y * (z + 33.33) + z * (x + 33.33);
  x += d; y += d; z += d;
  const r = (x + y) * z;
  return r - Math.floor(r);
}

/**
 * Bake a binary strand file (.bin HST1 or FHR1) into static 3D tapered ribbons
 * rigidly weighted 100% to headJointIdx, with linear RGB COLOR_0 & outward NORMAL!
 */
function bakeHairRibbons(binPath, headJointIdx, opts) {
  const buf = fs.readFileSync(binPath);
  const hdr = new Uint32Array(buf.buffer, buf.byteOffset, 4);
  const magic = hdr[0];
  const strandCount = hdr[1];
  const PTS = hdr[2];
  const posBytes = strandCount * PTS * 3 * 4;
  const colBytes = strandCount * 3;
  const metaBytes = strandCount * 4;

  const sPos = new Float32Array(buf.buffer, buf.byteOffset + 16, strandCount * PTS * 3);
  const sCol = new Uint8Array(buf.buffer, buf.byteOffset + 16 + posBytes, colBytes);
  const sMeta = new Uint8Array(buf.buffer, buf.byteOffset + 16 + posBytes + colBytes, metaBytes);

  const outPts = opts.outPts;
  const segs = outPts - 1;
  const copies = opts.crossRibbons ? 2 : 1; // 2 crossed angled ribbons for lush 360° scalp fullness!
  const vCount = strandCount * copies * outPts * 2;
  const iCount = strandCount * copies * segs * 6;

  const pos = new Float32Array(vCount * 3);
  const nrm = new Float32Array(vCount * 3);
  const col = new Uint8Array(vCount * 4);
  const jnt = new Uint8Array(vCount * 4);
  const wgt = new Uint8Array(vCount * 4);
  const idx = new Uint32Array(iCount);

  const hcx = 0.0, hcy = 1.59, hcz = 0.036;
  let vi = 0, ii = 0;

  const samplePt = (base, t, out) => {
    const ft = clamp(t, 0, 1) * (PTS - 1);
    const i0 = Math.floor(ft);
    const i1 = Math.min(PTS - 1, i0 + 1);
    const f = ft - i0;
    out[0] = sPos[base + i0 * 3]     + (sPos[base + i1 * 3]     - sPos[base + i0 * 3]) * f;
    out[1] = sPos[base + i0 * 3 + 1] + (sPos[base + i1 * 3 + 1] - sPos[base + i0 * 3 + 1]) * f;
    out[2] = sPos[base + i0 * 3 + 2] + (sPos[base + i1 * 3 + 2] - sPos[base + i0 * 3 + 2]) * f;
  };
  const pC = [0, 0, 0], pP = [0, 0, 0], pN = [0, 0, 0];

  for (let s = 0; s < strandCount; s++) {
    const base = s * PTS * 3;
    const h1 = hash12(s * 0.73 + 1.1, 3.7);
    const h2 = hash12(s * 1.91 + 5.3, 9.1);
    const ao = 0.56 + 0.44 * (sMeta[s * 4 + 1] / 255);

    // Base sRGB -> linear RGB
    let br = Math.pow(sCol[s * 3] / 255, 2.2);
    let bg = Math.pow(sCol[s * 3 + 1] / 255, 2.2);
    let bb = Math.pow(sCol[s * 3 + 2] / 255, 2.2);
    const jitter = 0.84 + 0.32 * h2;
    br *= jitter; bg *= jitter; bb *= jitter;

    const wBase = opts.widthFn(sMeta[s * 4], h1, h2);

    for (let copy = 0; copy < copies; copy++) {
      const sStart = vi;
      // Tilt ribbons ±38° around tangent so crossed ribbons look voluminous from every view angle!
      const rollAngle = opts.crossRibbons
        ? (copy === 0 ? 0.42 : -0.82) + (h1 - 0.5) * 0.25
        : (h1 - 0.5) * 0.30;
      const cosR = Math.cos(rollAngle), sinR = Math.sin(rollAngle);

      for (let i = 0; i < outPts; i++) {
        const t = i / segs;
        samplePt(base, t, pC);
        samplePt(base, Math.max(0, t - 0.08), pP);
        samplePt(base, Math.min(1, t + 0.08), pN);

        // Soft natural nape blend matching viewer/index.html exactly (scalp only!)
        if (opts.applyNapeBlend) {
          const napeAng = Math.atan2(Math.abs(pC[0]), pC[2] - hcz);
          if (napeAng > 1.78 && pC[1] < 1.595) {
            const uN = clamp((napeAng - 1.78) / (Math.PI - 1.78), 0, 1);
            const microErr = (h1 - 0.5) * 0.0056 + (h2 - 0.5) * 0.0032;
            const cutY = 1.522 + 0.054 * Math.pow(1 - uN, 3.8) + microErr;
            if (pC[1] < cutY) pC[1] = mix(pC[1], cutY, 0.48);
          }
        }

        // Tangent
        let tx = pN[0] - pP[0], ty = pN[1] - pP[1], tz = pN[2] - pP[2];
        const tl = Math.hypot(tx, ty, tz) || 1;
        tx /= tl; ty /= tl; tz /= tl;

        // Outward normal from head center
        let nx = pC[0] - hcx, ny = pC[1] - hcy, nz = pC[2] - hcz;
        const nl = Math.hypot(nx, ny, nz) || 1;
        nx /= nl; ny /= nl; nz /= nl;

        // Tangent-to-skull ribbon side vector (b1 = T x N), then rolled slightly
        let bx = ty * nz - tz * ny;
        let by = tz * nx - tx * nz;
        let bz = tx * ny - ty * nx;
        const bl = Math.hypot(bx, by, bz) || 1;
        bx /= bl; by /= bl; bz /= bl;

        // b2 = N_ortho = b1 x T
        let cx = by * tz - bz * ty;
        let cy = bz * tx - bx * tz;
        let cz = bx * ty - by * tx;
        const cl = Math.hypot(cx, cy, cz) || 1;
        cx /= cl; cy /= cl; cz /= cl;

        const rx = bx * cosR + cx * sinR;
        const ry = by * cosR + cy * sinR;
        const rz = bz * cosR + cz * sinR;

        // Taper from root to silky point tip
        const hw = wBase * (1.0 - opts.taperStrength * Math.pow(t, 1.35));

        // Root-to-tip melanin gradient & AO (matches viewer shader)
        const rootTip = opts.isFace ? (0.82 + 0.24 * t) : (0.58 + 0.56 * Math.min(1, t / 0.68));
        const shade = ao * rootTip;
        const lr = clamp(Math.round(clamp(br * shade, 0, 1) * 255), 0, 255);
        const lg = clamp(Math.round(clamp(bg * shade, 0, 1) * 255), 0, 255);
        const lb = clamp(Math.round(clamp(bb * shade, 0, 1) * 255), 0, 255);

        for (let side = -1; side <= 1; side += 2) {
          pos[vi * 3]     = pC[0] + rx * (side * hw);
          pos[vi * 3 + 1] = pC[1] + ry * (side * hw);
          pos[vi * 3 + 2] = pC[2] + rz * (side * hw);

          // Blend outward skull normal + tiny ribbon curl for soft cylindrical hair sheen
          let vnx = nx + rx * (side * 0.22);
          let vny = ny + ry * (side * 0.22);
          let vnz = nz + rz * (side * 0.22);
          const vnl = Math.hypot(vnx, vny, vnz) || 1;
          nrm[vi * 3]     = vnx / vnl;
          nrm[vi * 3 + 1] = vny / vnl;
          nrm[vi * 3 + 2] = vnz / vnl;

          col[vi * 4]     = lr;
          col[vi * 4 + 1] = lg;
          col[vi * 4 + 2] = lb;
          col[vi * 4 + 3] = 255;

          jnt[vi * 4] = headJointIdx;
          wgt[vi * 4] = 255;
          vi++;
        }
      }
      for (let i = 0; i < segs; i++) {
        const a = sStart + i * 2;
        idx[ii++] = a; idx[ii++] = a + 1; idx[ii++] = a + 2;
        idx[ii++] = a + 2; idx[ii++] = a + 1; idx[ii++] = a + 3;
      }
    }
  }

  // Exact min/max bounds for glTF validator
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < pos.length; i += 3) {
    if (pos[i] < min[0]) min[0] = pos[i]; if (pos[i] > max[0]) max[0] = pos[i];
    if (pos[i+1] < min[1]) min[1] = pos[i+1]; if (pos[i+1] > max[1]) max[1] = pos[i+1];
    if (pos[i+2] < min[2]) min[2] = pos[i+2]; if (pos[i+2] > max[2]) max[2] = pos[i+2];
  }

  console.log(`Baked ${path.basename(binPath)} (0x${magic.toString(16)}): ${strandCount}x${copies} strands -> ${vCount.toLocaleString()} verts, ${(iCount/3).toLocaleString()} tris`);
  return { pos, nrm, col, jnt, wgt, idx, min, max };
}

// ---- Read base rigged naked GLB ----
const srcBuf = fs.readFileSync(SRC_GLB);
const jsonLen = srcBuf.readUInt32LE(12);
const json = JSON.parse(srcBuf.subarray(20, 20 + jsonLen).toString('utf8'));
const binStart = 20 + jsonLen + 8;
const binLen = srcBuf.readUInt32LE(20 + jsonLen);
const chunks = [Buffer.from(srcBuf.subarray(binStart, binStart + binLen))];
let binCursor = chunks[0].length;

function pad4(buf) {
  const rem = buf.length % 4;
  return rem === 0 ? buf : Buffer.concat([buf, Buffer.alloc(4 - rem)]);
}
function appendBuffer(typedOrBuf, target) {
  const raw = Buffer.isBuffer(typedOrBuf)
    ? typedOrBuf
    : Buffer.from(typedOrBuf.buffer, typedOrBuf.byteOffset, typedOrBuf.byteLength);
  // 4-byte align cursor
  if (binCursor % 4 !== 0) {
    const pad = Buffer.alloc(4 - (binCursor % 4));
    chunks.push(pad);
    binCursor += pad.length;
  }
  const byteOffset = binCursor;
  const byteLength = raw.length;
  chunks.push(raw);
  binCursor += byteLength;
  const bv = { buffer: 0, byteOffset, byteLength };
  if (target) bv.target = target;
  json.bufferViews.push(bv);
  return json.bufferViews.length - 1;
}
function addAccessor(bvIdx, componentType, count, type, extra = {}) {
  const acc = { bufferView: bvIdx, componentType, count, type, ...extra };
  json.accessors.push(acc);
  return json.accessors.length - 1;
}

// Locate exact skin joint indices for head, eye.L, eye.R
const skinJoints = json.skins[0].joints;
const findJoint = (name) => {
  const idx = skinJoints.findIndex((ni) => json.nodes[ni].name === name);
  if (idx < 0) throw new Error(`Missing skin joint: ${name}`);
  return idx;
};
const headJoint = findJoint('head');
const eyeLJoint = findJoint('eye.L');
const eyeRJoint = findJoint('eye.R');
console.log(`Skin joints: head=${headJoint}, eye.L=${eyeLJoint}, eye.R=${eyeRJoint}`);

// Remove jagged low-poly eye meshes cleanly from nodes & scene (keep eye.L / eye.R bone nodes intact!)
const eyeNodeIndices = new Set();
json.nodes.forEach((n, i) => {
  if (/\.eye\.[LR]$/i.test(n.name || '')) {
    eyeNodeIndices.add(i);
    delete n.mesh;
    delete n.skin;
  }
});
for (const scene of json.scenes) {
  scene.nodes = scene.nodes.filter((i) => !eyeNodeIndices.has(i));
}
for (const n of json.nodes) {
  if (n.children) n.children = n.children.filter((i) => !eyeNodeIndices.has(i));
}

// Helper to find parent node (e.g. Human_Rig / scene root) matching GEO-body_male_realistic
const bodyNode = json.nodes.find((n) => n.name === 'GEO-body_male_realistic');
const attachToScene = (nodeIdx) => {
  // Attach directly alongside GEO-body_male_realistic (same parent node & skin!)
  let parentNode = null;
  const bodyIdx = json.nodes.indexOf(bodyNode);
  for (const n of json.nodes) {
    if (n.children && n.children.includes(bodyIdx)) { parentNode = n; break; }
  }
  if (parentNode) parentNode.children.push(nodeIdx);
  else json.scenes[0].nodes.push(nodeIdx);
};

// ---- 1. Bake Scalp Hair (41,983 x 2 crossed ribbons = 83,966 silky 3D ribbons!) ----
const scalp = bakeHairRibbons(HAIR_BIN, headJoint, {
  outPts: 5,
  crossRibbons: true,
  applyNapeBlend: true,
  isFace: false,
  taperStrength: 0.72,
  widthFn: (_w, h1, h2) => 0.00092 + 0.00042 * h2, // lush silky coverage (~0.92-1.34 mm half-width, zero temple/nape gaps!)
});
const matHairIdx = json.materials.length;
json.materials.push({
  name: 'Mat_Hair_Strands',
  doubleSided: true,
  pbrMetallicRoughness: {
    baseColorFactor: [1.0, 1.0, 1.0, 1.0],
    metallicFactor: 0.0,
    roughnessFactor: 0.48,
  },
});
const meshScalpIdx = json.meshes.length;
json.meshes.push({
  name: 'HAIR_Scalp_Strands',
  primitives: [{
    attributes: {
      POSITION:  addAccessor(appendBuffer(scalp.pos, 34962), 5126, scalp.pos.length / 3, 'VEC3', { min: scalp.min, max: scalp.max }),
      NORMAL:    addAccessor(appendBuffer(scalp.nrm, 34962), 5126, scalp.nrm.length / 3, 'VEC3'),
      COLOR_0:   addAccessor(appendBuffer(scalp.col, 34962), 5121, scalp.col.length / 4, 'VEC4', { normalized: true }),
      JOINTS_0:  addAccessor(appendBuffer(scalp.jnt, 34962), 5121, scalp.jnt.length / 4, 'VEC4'),
      WEIGHTS_0: addAccessor(appendBuffer(scalp.wgt, 34962), 5121, scalp.wgt.length / 4, 'VEC4', { normalized: true }),
    },
    indices: addAccessor(appendBuffer(scalp.idx, 34963), 5125, scalp.idx.length, 'SCALAR'),
    material: matHairIdx,
  }],
});
const nodeScalpIdx = json.nodes.length;
json.nodes.push({ name: 'HAIR_Scalp_Strands', mesh: meshScalpIdx, skin: 0 });
attachToScene(nodeScalpIdx);

// ---- 2. Bake Eyebrows & Eyelashes (5,090 individual fibers!) ----
const face = bakeHairRibbons(FACE_BIN, headJoint, {
  outPts: 5,
  crossRibbons: false,
  applyNapeBlend: false,
  isFace: true,
  taperStrength: 0.82,
  widthFn: (wByte) => Math.max(0.00014, wByte * 1.02e-6), // silky feathered brows & lashes matching viewer!
});
const matFaceHairIdx = json.materials.length;
json.materials.push({
  name: 'Mat_Face_Hair',
  doubleSided: true,
  pbrMetallicRoughness: {
    baseColorFactor: [1.0, 1.0, 1.0, 1.0],
    metallicFactor: 0.0,
    roughnessFactor: 0.50,
  },
});
const meshFaceIdx = json.meshes.length;
json.meshes.push({
  name: 'FACE_Brows_Lashes',
  primitives: [{
    attributes: {
      POSITION:  addAccessor(appendBuffer(face.pos, 34962), 5126, face.pos.length / 3, 'VEC3', { min: face.min, max: face.max }),
      NORMAL:    addAccessor(appendBuffer(face.nrm, 34962), 5126, face.nrm.length / 3, 'VEC3'),
      COLOR_0:   addAccessor(appendBuffer(face.col, 34962), 5121, face.col.length / 4, 'VEC4', { normalized: true }),
      JOINTS_0:  addAccessor(appendBuffer(face.jnt, 34962), 5121, face.jnt.length / 4, 'VEC4'),
      WEIGHTS_0: addAccessor(appendBuffer(face.wgt, 34962), 5121, face.wgt.length / 4, 'VEC4', { normalized: true }),
    },
    indices: addAccessor(appendBuffer(face.idx, 34963), 5125, face.idx.length, 'SCALAR'),
    material: matFaceHairIdx,
  }],
});
const nodeFaceIdx = json.nodes.length;
json.nodes.push({ name: 'FACE_Brows_Lashes', mesh: meshFaceIdx, skin: 0 });
attachToScene(nodeFaceIdx);

// ---- 3. Bake Smooth Glossy Blue-Hazel Eyes (512x512 embedded PNG!) ----
const eyePng = buildEyePNG(512);
const eyeImgBv = appendBuffer(eyePng);
const eyeImgIdx = json.images.length;
json.images.push({ name: 'eye_albedo', mimeType: 'image/png', bufferView: eyeImgBv });
const eyeSampIdx = (json.samplers = json.samplers || []).length;
json.samplers.push({ magFilter: 9729, minFilter: 9987, wrapS: 10497, wrapT: 33071 });
const eyeTexIdx = json.textures.length;
json.textures.push({ sampler: eyeSampIdx, source: eyeImgIdx });
const matEyeIdx = json.materials.length;
json.materials.push({
  name: 'Mat_Eyes_Glossy',
  pbrMetallicRoughness: {
    baseColorTexture: { index: eyeTexIdx },
    metallicFactor: 0.0,
    roughnessFactor: 0.08,
  },
});

for (const [label, cx, ji] of [['EYE_Left_HR', 0.0329, eyeLJoint], ['EYE_Right_HR', -0.0329, eyeRJoint]]) {
  const sp = buildEyeSphere(cx, 1.5793, 0.1212, 0.01205, ji, 36, 24);
  const emin = [cx - 0.01205, 1.5793 - 0.01205, 0.1212 - 0.01205];
  const emax = [cx + 0.01205, 1.5793 + 0.01205, 0.1212 + 0.01205];
  const mIdx = json.meshes.length;
  json.meshes.push({
    name: label,
    primitives: [{
      attributes: {
        POSITION:   addAccessor(appendBuffer(sp.pos, 34962), 5126, sp.pos.length / 3, 'VEC3', { min: emin, max: emax }),
        NORMAL:     addAccessor(appendBuffer(sp.nrm, 34962), 5126, sp.nrm.length / 3, 'VEC3'),
        TEXCOORD_0: addAccessor(appendBuffer(sp.uv,  34962), 5126, sp.uv.length / 2,  'VEC2'),
        JOINTS_0:   addAccessor(appendBuffer(sp.jnt, 34962), 5121, sp.jnt.length / 4, 'VEC4'),
        WEIGHTS_0:  addAccessor(appendBuffer(sp.wgt, 34962), 5121, sp.wgt.length / 4, 'VEC4', { normalized: true }),
      },
      indices: addAccessor(appendBuffer(sp.idx, 34963), 5123, sp.idx.length, 'SCALAR'),
      material: matEyeIdx,
    }],
  });
  const nIdx = json.nodes.length;
  json.nodes.push({ name: label, mesh: mIdx, skin: 0 });
  attachToScene(nIdx);
}

// ---- Finalize GLB container ----
const binBuf = pad4(Buffer.concat(chunks));
json.buffers[0].byteLength = binBuf.length;

const jsonRaw = Buffer.from(JSON.stringify(json), 'utf8');
const jsonPadLen = (4 - (jsonRaw.length % 4)) % 4;
const jsonBuf = jsonPadLen ? Buffer.concat([jsonRaw, Buffer.alloc(jsonPadLen, 0x20)]) : jsonRaw;

const totalLen = 12 + 8 + jsonBuf.length + 8 + binBuf.length;
const header = Buffer.alloc(12);
header.writeUInt32LE(0x46546c67, 0); // 'glTF'
header.writeUInt32LE(2, 4);          // v2
header.writeUInt32LE(totalLen, 8);

const jHdr = Buffer.alloc(8);
jHdr.writeUInt32LE(jsonBuf.length, 0);
jHdr.writeUInt32LE(0x4e4f534a, 4); // 'JSON'

const bHdr = Buffer.alloc(8);
bHdr.writeUInt32LE(binBuf.length, 0);
bHdr.writeUInt32LE(0x004e4942, 4); // 'BIN\0'

const finalBuf = Buffer.concat([header, jHdr, jsonBuf, bHdr, binBuf]);
fs.writeFileSync(OUT_GLB, finalBuf);
console.log(`\nDONE -> ${OUT_GLB} (${(finalBuf.length / (1024 * 1024)).toFixed(2)} MB)`);
console.log(`  Meshes: ${json.meshes.map((m) => m.name).join(', ')}`);
console.log(`  Textures embedded: ${json.images.map((i) => i.name).join(', ')}`);
console.log(`  Animations: ${json.animations.map((a) => a.name).join(', ')}`);
console.log(`  Rig bones: ${json.skins[0].joints.length}`);
