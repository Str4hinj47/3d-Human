/**
 * Software verification renderer for the complete fitted medieval wardrobe!
 * Renders 6 panels -> renders/wardrobe_check.png:
 *   0: Medival.blend full outfit (Front)
 *   1: Medival.blend full outfit (3/4 Side)
 *   2: Medival.blend full outfit (Back)
 *   3: Outfit-fbx tunic + boots + Medival pants (Front)
 *   4: Kettle Hat & Nasal Helm close-up on head
 *   5: Barbute Helm & Nasal Helm side close-up
 */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const OUT = path.join(ROOT, 'renders/wardrobe_check.png');

function savePNG(filePath, w, h, rgb) {
  const crcT = new Uint32Array(256);
  for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1); crcT[n] = c >>> 0; }
  const crc = (b) => { let c = 0xffffffff; for (let i = 0; i < b.length; i++) c = crcT[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const tb = Buffer.from(t); const cb = Buffer.alloc(4); cb.writeUInt32BE(crc(Buffer.concat([tb, d]))); return Buffer.concat([l, tb, d, cb]); };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 2;
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) { raw[y * (w * 3 + 1)] = 0; rgb.copy(raw, y * (w * 3 + 1) + 1, y * w * 3, (y + 1) * w * 3); }
  fs.writeFileSync(filePath, Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
}

function loadGLBAll(relPath) {
  const buf = fs.readFileSync(path.join(ROOT, relPath));
  const jLen = buf.readUInt32LE(12);
  const g = JSON.parse(buf.subarray(20, 20 + jLen).toString('utf8'));
  const bin = buf.subarray(28 + jLen);
  const acc = (i) => {
    const a = g.accessors[i], bv = g.bufferViews[a.bufferView];
    const off = (bv.byteOffset || 0) + (a.byteOffset || 0);
    const n = a.count * ({ SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[a.type]);
    if (a.componentType === 5126) return new Float32Array(bin.buffer, bin.byteOffset + off, n);
    if (a.componentType === 5125) return new Uint32Array(bin.buffer, bin.byteOffset + off, n);
    return new Uint16Array(bin.buffer, bin.byteOffset + off, n);
  };
  return g.meshes[0].primitives.map((prim) => ({
    matName: g.materials?.[prim.material]?.name || '',
    pos: acc(prim.attributes.POSITION),
    nrm: acc(prim.attributes.NORMAL),
    idx: acc(prim.indices),
  }));
}

function loadGLB(relPath) { return loadGLBAll(relPath)[0]; }

const body = loadGLB('assets/human_male_rigged.glb');
const shirtPrims = loadGLBAll('assets/wardrobe/shirt.glb');
const pants = loadGLB('assets/wardrobe/pants.glb');
const beltPrims = loadGLBAll('assets/wardrobe/belt.glb');
const boots = loadGLB('assets/wardrobe/boots.glb');
const tunicPrims = loadGLBAll('assets/wardrobe/tunic_fbx.glb');
const bootsF = loadGLB('assets/wardrobe/boots_fbx.glb');
const hA = loadGLB('assets/wardrobe/helmet_a.glb');
const hB = loadGLB('assets/wardrobe/helmet_b.glb');
const hC = loadGLB('assets/wardrobe/helmet_c.glb');

const PW = 300, PH = 420, NP = 6;
const sheet = Buffer.alloc(PW * NP * PH * 3);

function render(pi, layers, cam) {
  const zbuf = new Float32Array(PW * PH).fill(-1e9);
  const col = new Uint8Array(PW * PH * 3);
  for (let i = 0; i < PW * PH; i++) { col[i*3] = 38; col[i*3+1] = 44; col[i*3+2] = 55; }
  const { cx, cy, cz, scale, yawDeg } = cam;
  const yr = (yawDeg * Math.PI) / 180;
  const cyw = Math.cos(yr), syw = Math.sin(yr);
  // glTF is Y-up, front = +Z
  const xf = (x, y, z) => {
    const dx = x - cx, dy = y - cy, dz = z - cz;
    const rx = dx * cyw + dz * syw;
    const rz = -dx * syw + dz * cyw;
    return [PW / 2 + rx * scale, PH / 2 - dy * scale, rz];
  };
  for (const { m, rgb, metal = 0, maskFn = null } of layers) {
    const { pos, nrm, idx } = m;
    for (let i = 0; i < idx.length; i += 3) {
      const i0 = idx[i], i1 = idx[i + 1], i2 = idx[i + 2];
      if (maskFn) {
        const mx = (pos[i0*3] + pos[i1*3] + pos[i2*3]) / 3;
        const my = (pos[i0*3+1] + pos[i1*3+1] + pos[i2*3+1]) / 3;
        const mz = (pos[i0*3+2] + pos[i1*3+2] + pos[i2*3+2]) / 3;
        if (maskFn(mx, my, mz)) continue;
      }
      const a = xf(pos[i0*3], pos[i0*3+1], pos[i0*3+2]);
      const b = xf(pos[i1*3], pos[i1*3+1], pos[i1*3+2]);
      const c = xf(pos[i2*3], pos[i2*3+1], pos[i2*3+2]);
      const x0 = Math.max(0, Math.floor(Math.min(a[0], b[0], c[0])));
      const x1 = Math.min(PW - 1, Math.ceil(Math.max(a[0], b[0], c[0])));
      const y0 = Math.max(0, Math.floor(Math.min(a[1], b[1], c[1])));
      const y1 = Math.min(PH - 1, Math.ceil(Math.max(a[1], b[1], c[1])));
      const den = (b[1]-c[1])*(a[0]-c[0]) + (c[0]-b[0])*(a[1]-c[1]);
      if (Math.abs(den) < 1e-4) continue;
      // Average rotated normal for crisp shading
      let nx = (nrm[i0*3]+nrm[i1*3]+nrm[i2*3])/3;
      let ny = (nrm[i0*3+1]+nrm[i1*3+1]+nrm[i2*3+1])/3;
      let nz = (nrm[i0*3+2]+nrm[i1*3+2]+nrm[i2*3+2])/3;
      const rnx = nx*cyw + nz*syw, rnz = -nx*syw + nz*cyw;
      if (!metal && rnz < -0.05) continue; // FrontSide culling for cloth; DoubleSide for helmets!
      const ndl = metal ? Math.abs(rnx*0.42 + ny*0.55 + rnz*0.72) : Math.max(0, rnx*0.42 + ny*0.55 + rnz*0.72);
      const lit = Math.min(1.2, 0.28 + 0.78 * ndl + (metal ? Math.pow(ndl, 10) * 0.55 : 0));
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const w0 = ((b[1]-c[1])*(x-c[0]) + (c[0]-b[0])*(y-c[1])) / den;
        const w1 = ((c[1]-a[1])*(x-c[0]) + (a[0]-c[0])*(y-c[1])) / den;
        if (w0 < 0 || w1 < 0 || w0 + w1 > 1) continue;
        const z = w0*a[2] + w1*b[2] + (1-w0-w1)*c[2];
        const k = y*PW + x;
        if (z < zbuf[k]) continue;
        zbuf[k] = z;
        col[k*3]   = Math.min(255, rgb[0] * lit);
        col[k*3+1] = Math.min(255, rgb[1] * lit);
        col[k*3+2] = Math.min(255, rgb[2] * lit);
      }
    }
  }
  for (let y = 0; y < PH; y++) for (let x = 0; x < PW; x++) {
    const k = (y*PW + x)*3, o = (y*PW*NP + pi*PW + x)*3;
    sheet[o]=col[k]; sheet[o+1]=col[k+1]; sheet[o+2]=col[k+2];
  }
}

const maskFull = (x, y, z) => {
  const ax = Math.abs(x);
  const torso = y > 0.87 && y < 1.39 && ax < 0.21 && !(y > 1.33 && ax < 0.058 && z > 0.02);
  const sleeve = ax >= 0.16 && y > 0.90 && y < 1.36 && ax < 0.375;
  const pantsM = y > 0.33 && y < 0.97 && ax < 0.23;
  const bootsM = y < 0.115 && ax < 0.32;
  return torso || sleeve || pantsM || bootsM;
};
const maskFbx = (x, y, z) => {
  const ax = Math.abs(x);
  const tunicM = y > 0.63 && y < 1.39 && ax < 0.185;
  return tunicM;
};
const fullMed = [
  { m: body,  rgb: [212, 174, 146], maskFn: maskFull },
  ...shirtPrims.map((sp) => ({ m: sp, rgb: sp.matName.includes('Cord') ? [138, 86, 46] : [188, 182, 168] })),
  { m: pants, rgb: [72, 58, 46] },
  ...beltPrims.map((bp) => ({ m: bp, rgb: bp.matName.includes('Iron') ? [54, 56, 62] : [96, 58, 36], metal: bp.matName.includes('Iron') ? 1 : 0 })),
  { m: boots, rgb: [86, 52, 32] },
];
render(0, fullMed, { cx: 0, cy: 0.86, cz: 0, scale: 215, yawDeg: 0 });     // Front
render(1, fullMed, { cx: 0, cy: 0.86, cz: 0, scale: 215, yawDeg: 55 });    // 3/4 Side
render(2, fullMed, { cx: 0, cy: 0.86, cz: 0, scale: 215, yawDeg: 180 });   // Back

const fbxSet = [
  { m: body,   rgb: [212, 174, 146], maskFn: maskFbx },
  ...tunicPrims.map((tp) => ({
    m: tp,
    rgb: tp.matName.includes('Trim') ? [196, 186, 158] : tp.matName.includes('Leather') ? [96, 58, 36] : [106, 108, 54],
  })),
  { m: bootsF, rgb: [92, 58, 36] },
];
render(3, fbxSet, { cx: 0, cy: 0.86, cz: 0, scale: 215, yawDeg: 0 });      // Outfit-fbx front

// Helmets close-up on head!
render(4, [{ m: body, rgb: [212, 174, 146] }, { m: hA, rgb: [168, 174, 184], metal: 1 }], { cx: 0, cy: 1.59, cz: 0.04, scale: 880, yawDeg: 22 });  // Kettle hat
render(5, [{ m: body, rgb: [212, 174, 146] }, { m: hB, rgb: [176, 178, 186], metal: 1 }], { cx: 0, cy: 1.59, cz: 0.04, scale: 950, yawDeg: 26 });  // Nasal helm

savePNG(OUT, PW * NP, PH, sheet);
console.log(`Saved ${OUT}`);

// Also render a quick 3-helmet comparison (A, B, C front & side)
const sheetH = Buffer.alloc(PW * 3 * PH * 3);
function copyH(pi, layers, cam) {
  const zbuf = new Float32Array(PW * PH).fill(-1e9);
  const col = new Uint8Array(PW * PH * 3);
  for (let i = 0; i < PW * PH; i++) { col[i*3] = 38; col[i*3+1] = 44; col[i*3+2] = 55; }
  const { cx, cy, cz, scale, yawDeg } = cam;
  const yr = (yawDeg * Math.PI) / 180;
  const cyw = Math.cos(yr), syw = Math.sin(yr);
  const xf = (x, y, z) => [PW/2 + ((x-cx)*cyw+(z-cz)*syw)*scale, PH/2 - (y-cy)*scale, -(x-cx)*syw+(z-cz)*cyw];
  for (const { m, rgb, metal = 0 } of layers) {
    const { pos, nrm, idx } = m;
    for (let i = 0; i < idx.length; i += 3) {
      const i0=idx[i], i1=idx[i+1], i2=idx[i+2];
      const a=xf(pos[i0*3],pos[i0*3+1],pos[i0*3+2]), b=xf(pos[i1*3],pos[i1*3+1],pos[i1*3+2]), c=xf(pos[i2*3],pos[i2*3+1],pos[i2*3+2]);
      const x0=Math.max(0,Math.floor(Math.min(a[0],b[0],c[0]))), x1=Math.min(PW-1,Math.ceil(Math.max(a[0],b[0],c[0])));
      const y0=Math.max(0,Math.floor(Math.min(a[1],b[1],c[1]))), y1=Math.min(PH-1,Math.ceil(Math.max(a[1],b[1],c[1])));
      const den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
      if (Math.abs(den)<1e-4) continue;
      let nx=(nrm[i0*3]+nrm[i1*3]+nrm[i2*3])/3, ny=(nrm[i0*3+1]+nrm[i1*3+1]+nrm[i2*3+1])/3, nz=(nrm[i0*3+2]+nrm[i1*3+2]+nrm[i2*3+2])/3;
      const rnx=nx*cyw+nz*syw, rnz=-nx*syw+nz*cyw;
      const ndl=Math.abs(rnx*0.42+ny*0.55+rnz*0.72);
      const lit=Math.min(1.2,0.28+0.78*ndl+(metal?Math.pow(ndl,10)*0.55:0));
      for (let y=y0;y<=y1;y++) for (let x=x0;x<=x1;x++) {
        const w0=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/den;
        const w1=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/den;
        if (w0<0||w1<0||w0+w1>1) continue;
        const z=w0*a[2]+w1*b[2]+(1-w0-w1)*c[2];
        const k=y*PW+x; if (z<zbuf[k]) continue; zbuf[k]=z;
        col[k*3]=Math.min(255,rgb[0]*lit); col[k*3+1]=Math.min(255,rgb[1]*lit); col[k*3+2]=Math.min(255,rgb[2]*lit);
      }
    }
  }
  for (let y=0;y<PH;y++) for (let x=0;x<PW;x++) {
    const k=(y*PW+x)*3, o=(y*PW*3+pi*PW+x)*3;
    sheetH[o]=col[k]; sheetH[o+1]=col[k+1]; sheetH[o+2]=col[k+2];
  }
}
copyH(0, [{ m: body, rgb: [212, 174, 146] }, { m: hA, rgb: [168, 174, 184], metal: 1 }], { cx: 0, cy: 1.59, cz: 0.04, scale: 880, yawDeg: 22 });
copyH(1, [{ m: body, rgb: [212, 174, 146] }, { m: hB, rgb: [176, 178, 186], metal: 1 }], { cx: 0, cy: 1.59, cz: 0.04, scale: 950, yawDeg: 22 });
copyH(2, [{ m: body, rgb: [212, 174, 146] }, { m: hC, rgb: [168, 176, 186], metal: 1 }], { cx: 0, cy: 1.59, cz: 0.04, scale: 950, yawDeg: 22 });
savePNG(path.join(ROOT, 'renders/helmets_check.png'), PW * 3, PH, sheetH);
console.log('Saved renders/helmets_check.png');
