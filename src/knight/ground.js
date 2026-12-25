import * as THREE from 'three';
import { outdoor } from './land.js';

// The town floors, painted at run time. Medieval streets were never one surface: the busy way got rounded river
// cobbles or pitched setts set on edge in sand, a square got worn slabs, a side street gravel or flint, a yard beaten
// earth, a wet place boards, a forge cinders. Each picture here is drawn with its own height (for the normal) and the
// roughness is read off that height: stone tops smoother, sandy joints rough. One tile covers 3.6 m of street.

function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const grey = (v) => `rgb(${v | 0},${v | 0},${v | 0})`;
const pick = (r, arr) => arr[(r() * arr.length) | 0];

function pair(size, bg, bgH) {
  const mk = () => { const c = document.createElement('canvas'); c.width = c.height = size; return [c, c.getContext('2d')]; };
  const [colorCanvas, c] = mk();
  const [heightCanvas, h] = mk();
  c.fillStyle = bg; c.fillRect(0, 0, size, size);
  h.fillStyle = grey(bgH); h.fillRect(0, 0, size, size);
  return { size, c, h, colorCanvas, heightCanvas };
}

/** Draws fn(ctx) at the nine tile offsets, so the picture wraps without a seam. */
function wrapped(p, fn) {
  for (const dx of [-p.size, 0, p.size])
    for (const dy of [-p.size, 0, p.size]) {
      fn(p.c, dx, dy, 'c');
      fn(p.h, dx, dy, 'h');
    }
}
function both(p, color, hgt, alpha, path) {
  wrapped(p, (ctx, dx, dy, role) => {
    ctx.save();
    ctx.translate(dx, dy);
    ctx.globalAlpha = alpha;
    ctx.fillStyle = role === 'c' ? color : grey(hgt);
    path(ctx);
    ctx.fill();
    ctx.restore();
  });
}
const ellipse = (p, x, y, rx, ry, rot, color, hgt, alpha = 1) =>
  both(p, color, hgt, alpha, (ctx) => { ctx.beginPath(); ctx.ellipse(x, y, rx, ry, rot, 0, Math.PI * 2); });
const poly = (p, pts, color, hgt, alpha = 1) =>
  both(p, color, hgt, alpha, (ctx) => {
    ctx.beginPath();
    pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.closePath();
  });
const rect = (p, x, y, w, h, color, hgt, alpha = 1) =>
  both(p, color, hgt, alpha, (ctx) => { ctx.beginPath(); ctx.rect(x, y, w, h); });

function stroke(p, pts, color, width, alpha = 1) {
  wrapped(p, (ctx, dx, dy, role) => {
    if (role !== 'c') return;
    ctx.save();
    ctx.translate(dx, dy);
    ctx.globalAlpha = alpha;
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.lineCap = 'round';
    ctx.beginPath();
    pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.stroke();
    ctx.restore();
  });
}
function blotches(p, r, n, colors, maxR, alpha) {
  for (let i = 0; i < n; i++)
    ellipse(p, r() * p.size, r() * p.size, maxR * (0.4 + r()), maxR * (0.3 + r() * 0.7), r() * 3, pick(r, colors), 90 + r() * 60, alpha * (0.5 + r() * 0.5));
}
function speckle(p, r, n, colors, h0, h1, maxR = 3) {
  for (let i = 0; i < n; i++)
    ellipse(p, r() * p.size, r() * p.size, 0.8 + r() * maxR, 0.8 + r() * maxR * 0.7, r() * 3, pick(r, colors), h0 + r() * (h1 - h0), 0.5 + r() * 0.5);
}

function cobble(seed) {
  const p = pair(1024, '#65523c', 66); // sand and earth joints
  const r = rng(seed);
  blotches(p, r, 60, ['#5a4832', '#716047', '#4e3f2c'], 150, 0.35);
  const shades = ['#8d8577', '#7b7466', '#9a9080', '#6f6a60', '#857c6e', '#948a78', '#7d7264', '#8f8374', '#756c5e', '#6b6f6b'];
  const arcPts = (x, y, rx, ry, rot, a0, a1, n = 8) => Array.from({ length: n }, (_, i) => {
    const a = a0 + ((a1 - a0) * i) / (n - 1), u = Math.cos(a) * rx, v = Math.sin(a) * ry;
    return [x + u * Math.cos(rot) - v * Math.sin(rot), y + u * Math.sin(rot) + v * Math.cos(rot)];
  });
  // laid stone by stone down wandering rows: sizes, spacing and turns all vary, or the eye finds the grid
  let y = -60, rowIdx = 0;
  while (y < p.size + 70) {
    const rowH = 64 + r() * 34;
    let x = -80 - r() * 50 - (rowIdx++ % 2) * 42;
    while (x < p.size + 80) {
      const cell = 72 + r() * 58;
      const sx = x + cell / 2 + (r() - 0.5) * 15, sy = y + rowH / 2 + (r() - 0.5) * 17;
      const rx = cell * (0.35 + r() * 0.11), ry = rx * (0.5 + r() * 0.42), rot = (r() - 0.5) * 0.8;
      x += cell;
      if (r() < 0.05) { ellipse(p, sx, sy, rx * 0.92, ry * 0.92, rot, '#5d4c36', 68, 0.9); continue; } // a stone long taken up: a worn hollow of sand
      const hgt = 178 + r() * 55;
      ellipse(p, sx, sy, rx, ry, rot, pick(r, shades), hgt);
      const ca = r() * Math.PI * 2; // the polished crown sits where feet actually fall, not always top-left
      ellipse(p, sx + Math.cos(ca) * rx * 0.24, sy + Math.sin(ca) * ry * 0.24, rx * (0.4 + r() * 0.25), ry * (0.36 + r() * 0.22), rot, pick(r, ['#b7ad9c', '#a99f8e', '#c0b5a2']), hgt + 24, 0.16 + r() * 0.16);
      stroke(p, arcPts(sx, sy, rx * 0.97, ry * 0.97, rot, 0.3, 2.85), '#4a453d', 3.5, 0.16 + r() * 0.14); // shade under the lee edge
      if (r() < 0.12) ellipse(p, sx + (r() - 0.5) * rx, sy + (r() - 0.5) * ry, rx * (0.2 + r() * 0.2), ry * 0.24, rot, '#57524a', hgt - 60, 0.3); // a chipped, darker patch
      if (r() < 0.3) stroke(p, [[sx - rx * 0.45, sy - 4], [sx + 2, sy + 3], [sx + rx * 0.5, sy - 2]], '#575148', 2, 0.45);
    }
    y += rowH;
  }
  for (let i = 0; i < 110; i++) ellipse(p, r() * p.size, r() * p.size, 8 + r() * 24, 5 + r() * 13, r() * 3, '#55603c', 80, 0.16 + r() * 0.22); // moss in the joints
  for (let i = 0; i < 46; i++) { // grass tufts in the wider joints
    const gx = r() * p.size, gy2 = r() * p.size;
    for (let b = 0; b < 4; b++) stroke(p, [[gx, gy2], [gx + (r() - 0.5) * 16, gy2 - 7 - r() * 12]], pick(r, ['#5c6b3a', '#6d7a44', '#4d5c33']), 2, 0.55);
  }
  speckle(p, r, 2800, ['#8a7355', '#57452f', '#a08b6d', '#6e5c44'], 60, 120, 3);
  return p;
}

function sett(seed) {
  const p = pair(1024, '#71604a', 58); // sand bed
  const r = rng(seed);
  blotches(p, r, 45, ['#63523d', '#7d6a50'], 130, 0.3);
  const shades = ['#8a877f', '#7c7a72', '#98938a', '#6e6e68', '#85817a', '#918a80', '#7a766e', '#8d8478'];
  let y = -30, rowIdx = 0;
  while (y < p.size + 40) {
    const bh = 68 + r() * 22;
    let x = -160 - r() * 120 - (rowIdx++ % 2) * 60;
    while (x < p.size + 160) {
      const bw = 104 + r() * 62, j = () => (r() - 0.5) * 17, skew = (r() - 0.5) * 13;
      const pts = [[x + 7 + j(), y + 8 + j()], [x + bw - 7 + j(), y + 7 + j()], [x + bw - 8 + j(), y + bh - 8 + j()], [x + 8 + j(), y + bh - 7 + j()]];
      if (r() < 0.18) { pts[0][0] += skew; pts[1][0] += skew; } // knocked askew by years of cartwheels
      x += bw;
      const hgt = 192 + r() * 48;
      if (r() < 0.03) { poly(p, pts, '#65533d', 62, 0.9); continue; } // lifted: a pocket of sand
      poly(p, pts, pick(r, shades), hgt);
      const ix = 13 + r() * 9, iy = 10 + r() * 7, cxm = x - bw / 2, cym = y + bh / 2;
      poly(p, pts.map(([a, b]) => [a + (a > cxm ? -ix : ix), b + (b > cym ? -iy : iy)]), pick(r, ['#b5b0a6', '#a8a396', '#bcb6aa']), hgt + 18, 0.16 + r() * 0.2); // the flat top, set on edge
      stroke(p, [[pts[0][0] + 5, pts[0][1] + 5], [pts[1][0] - 6, pts[1][1] + 4]], '#e2ddd2', 3, 0.2 + r() * 0.2);
      stroke(p, [[pts[3][0] + 4, pts[3][1] - 3], [pts[2][0] - 5, pts[2][1] - 4]], '#4c4842', 3.5, 0.22); // shade at the foot
      if (r() < 0.2) ellipse(p, cxm, cym, bw * 0.32, bh * 0.24, (r() - 0.5) * 0.4, pick(r, ['#55524c', '#5d564c']), hgt - 55, 0.24 + r() * 0.12); // a dark, wet stone
      if (r() < 0.25) ellipse(p, x - bw + bw * (0.3 + r() * 0.4), y + bh * (0.3 + r() * 0.4), bw * 0.16, bh * 0.14, 0, '#8a7a63', hgt - 30, 0.18); // a warm, sandy stone
    }
    y += bh;
  }
  speckle(p, r, 2400, ['#937c5c', '#5d4b35', '#a89274'], 55, 110, 3);
  return p;
}

function flags(seed) {
  const p = pair(1024, '#4a3f31', 52); // earth joints
  const r = rng(seed);
  blotches(p, r, 50, ['#41372a', '#584a38'], 160, 0.4);
  const shades = ['#97907f', '#8a8474', '#a29a89', '#7f7a6d', '#8f887b'];
  const n = 3, cell = p.size / n;
  for (let gy = 0; gy < n; gy++)
    for (let gx = 0; gx < n; gx++) {
      const x0 = gx * cell, y0 = gy * cell, j = () => (r() - 0.5) * 26;
      const inset = 13;
      const pts = [
        [x0 + inset + j(), y0 + inset + j()], [x0 + cell - inset + j(), y0 + inset + j()],
        [x0 + cell - inset + j(), y0 + cell - inset + j()], [x0 + inset + j(), y0 + cell - inset + j()],
      ];
      const hgt = 190 + r() * 35;
      poly(p, pts, pick(r, shades), hgt);
      poly(p, pts.map(([a, b]) => [a + (a > x0 + cell / 2 ? -26 : 26), b + (b > y0 + cell / 2 ? -26 : 26)]), '#bcb5a6', hgt + 14, 0.22);
      // cracks and a patched corner
      let cxp = x0 + cell * (0.3 + r() * 0.4), cyp = y0 + inset + 6;
      const crack = [[cxp, cyp]];
      for (let s = 0; s < 5; s++) { cxp += (r() - 0.5) * 70; cyp += cell * 0.16; crack.push([cxp, cyp]); }
      stroke(p, crack, '#4d483f', 3.5, 0.75);
      if (r() < 0.45) {
        const px2 = x0 + inset + 12, py2 = y0 + cell - inset - 92;
        rect(p, px2, py2, 92, 80, pick(r, shades), hgt - 25, 0.95);
        stroke(p, [[px2, py2], [px2 + 92, py2], [px2 + 92, py2 + 80], [px2, py2 + 80], [px2, py2]], '#57534a', 4, 0.8);
      }
      for (let i = 0; i < 5; i++) ellipse(p, x0 + r() * cell, y0 + r() * cell, 18 + r() * 44, 12 + r() * 30, r() * 3, pick(r, ['#6f6a5e', '#7c7668']), hgt - 45, 0.25);
    }
  speckle(p, r, 2400, ['#6b6252', '#57503f', '#a89f8e'], 60, 140, 3);
  return p;
}

function gravel(seed) {
  const p = pair(512, '#6a5a44', 80);
  const r = rng(seed);
  blotches(p, r, 70, ['#5c4d39', '#77654c', '#84755e'], 80, 0.4);
  const shades = ['#9a917f', '#847a68', '#aaa08d', '#756b5c', '#8f8672', '#6d675c'];
  for (let i = 0; i < 3000; i++) {
    const big = r() < 0.1;
    ellipse(p, r() * p.size, r() * p.size, big ? 9 + r() * 13 : 3 + r() * 7, big ? 6 + r() * 9 : 2 + r() * 5, r() * 3, pick(r, shades), 130 + r() * 70, 0.9);
  }
  speckle(p, r, 1800, ['#8a775c', '#54432f', '#a08c6e'], 60, 120, 2.4);
  return p;
}

function earth(seed) {
  const p = pair(512, '#59432e', 88);
  const r = rng(seed);
  blotches(p, r, 90, ['#4a3826', '#6b543a', '#52402e', '#3f3122'], 90, 0.45);
  speckle(p, r, 3200, ['#6f5a40', '#42301f', '#7d684c', '#33271a'], 60, 130, 2.6);
  for (let i = 0; i < 260; i++) { // straw trodden in
    const x = r() * p.size, y = r() * p.size, a = r() * Math.PI, l = 7 + r() * 17;
    stroke(p, [[x, y], [x + Math.cos(a) * l, y + Math.sin(a) * l]], pick(r, ['#a68c5c', '#8a744e']), 2, 0.55);
  }
  for (let i = 0; i < 130; i++) ellipse(p, r() * p.size, r() * p.size, 3 + r() * 7, 2 + r() * 5, r() * 3, pick(r, ['#8d8474', '#776f60']), 120 + r() * 60, 0.8);
  return p;
}

function ash(seed) {
  const p = pair(512, '#38342f', 82);
  const r = rng(seed);
  blotches(p, r, 70, ['#2e2b27', '#45413b', '#504a40'], 80, 0.5);
  const shades = ['#5d5952', '#4c4842', '#6b6660', '#3d3a35', '#575046'];
  for (let i = 0; i < 650; i++) {
    const x = r() * p.size, y = r() * p.size, s2 = 4 + r() * 13, a = r() * Math.PI;
    const pts = [];
    for (let k = 0; k < 5; k++) { const t = (k / 5) * Math.PI * 2 + a; pts.push([x + Math.cos(t) * s2 * (0.6 + r() * 0.5), y + Math.sin(t) * s2 * (0.6 + r() * 0.5)]); }
    poly(p, pts, pick(r, shades), 120 + r() * 85, 0.95);
  }
  for (let i = 0; i < 26; i++) ellipse(p, r() * p.size, r() * p.size, 2 + r() * 4, 1.5 + r() * 3, r() * 3, '#8a4a2c', 110, 0.7); // cold embers
  speckle(p, r, 1600, ['#8f8a80', '#242220', '#a49d90'], 60, 130, 2.4);
  return p;
}

function brick(seed) {
  const p = pair(512, '#77644c', 62);
  const r = rng(seed);
  const shades = ['#9a6a55', '#8b5d4c', '#a2765f', '#7d5546', '#93705d'];
  const bw = 148, bh = 62;
  for (let row = 0; row * bh < p.size + bh; row++) {
    const off = (row % 2) * bw * 0.5;
    for (let col = -1; col * bw < p.size + bw; col++) {
      const x = col * bw + off + 4, y = row * bh + 4;
      rect(p, x, y, bw - 8, bh - 8, pick(r, shades), 175 + r() * 40);
      rect(p, x + 6, y + 5, bw - 20, 9, '#c09a83', 210, 0.35);
      if (r() < 0.3) ellipse(p, x + bw / 2, y + bh / 2, bw * 0.3, bh * 0.24, 0, '#5d463d', 120, 0.28);
    }
  }
  speckle(p, r, 1500, ['#8a7358', '#5d4b36', '#a89274'], 55, 110, 2.6);
  return p;
}

function planks(seed) {
  const p = pair(512, '#2e2317', 45);
  const r = rng(seed);
  const shades = ['#7a6248', '#6a5540', '#857052', '#5f4c38', '#77644e'];
  const bh = 86;
  for (let row = 0; row * bh < p.size + bh; row++) {
    const y = row * bh;
    rect(p, 0, y + 3, p.size, bh - 6, pick(r, shades), 165 + r() * 35);
    const seam = r() * p.size;
    stroke(p, [[seam, y + 3], [seam, y + bh - 3]], '#332619', 5, 0.8);
    for (let i = 0; i < 9; i++) { // grain
      const gy = y + 10 + r() * (bh - 20), bend = (r() - 0.5) * 9;
      stroke(p, [[0, gy], [p.size * 0.35, gy + bend], [p.size * 0.7, gy - bend], [p.size, gy + bend * 0.5]], pick(r, ['#4c3a27', '#937a5a']), 2.5, 0.4);
    }
    if (r() < 0.75) { const kx = r() * p.size, ky = y + bh / 2 + (r() - 0.5) * 30; ellipse(p, kx, ky, 8 + r() * 7, 5 + r() * 5, 0, '#46321f', 120, 0.8); }
    for (const nx of [14, p.size - 14]) ellipse(p, nx, y + bh / 2, 3.4, 3.4, 0, '#2b2622', 90, 0.9); // nails (also at the wrap)
  }
  blotches(p, r, 36, ['#8f8a7c', '#5c5348'], 60, 0.16); // weathering
  return p;
}

/** Normal and roughness read off the height picture, wrapped at the edges so tiles meet. */
function heightMaps(p, strength = 2.2) {
  const s = p.size;
  const src = p.h.getImageData(0, 0, s, s).data;
  const at = (x, y) => src[((((y + s) % s) * s) + ((x + s) % s)) * 4] / 255;
  const nc = document.createElement('canvas'); nc.width = nc.height = s;
  const rc = document.createElement('canvas'); rc.width = rc.height = s;
  const nx = nc.getContext('2d'), rx = rc.getContext('2d');
  const ni = nx.createImageData(s, s), ri = rx.createImageData(s, s);
  for (let y = 0; y < s; y++)
    for (let x = 0; x < s; x++) {
      const dx = (at(x + 1, y) - at(x - 1, y)) * strength;
      const dy = (at(x, y + 1) - at(x, y - 1)) * strength;
      const inv = 1 / Math.hypot(dx, dy, 1);
      const i = (y * s + x) * 4;
      ni.data[i] = (-dx * inv * 0.5 + 0.5) * 255;
      ni.data[i + 1] = (dy * inv * 0.5 + 0.5) * 255;
      ni.data[i + 2] = inv * 255;
      ni.data[i + 3] = 255;
      const rough = Math.max(150, Math.min(255, 265 - at(x, y) * 115)); // joints rough, stone tops a little smoother
      ri.data[i] = ri.data[i + 1] = ri.data[i + 2] = rough;
      ri.data[i + 3] = 255;
    }
  nx.putImageData(ni, 0, 0);
  rx.putImageData(ri, 0, 0);
  return { normalCanvas: nc, roughCanvas: rc };
}

function texture(canvas, srgb = false) {
  const t = new THREE.CanvasTexture(canvas);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.flipY = false;
  t.anisotropy = 8;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export function createTownGround(environment) {
  const make = (name, p, { bump = 1.15, env = 0.32 } = {}) => {
    const { normalCanvas, roughCanvas } = heightMaps(p);
    const m = new THREE.MeshStandardMaterial({
      name,
      map: texture(p.colorCanvas, true),
      normalMap: texture(normalCanvas),
      normalScale: new THREE.Vector2(bump, -bump),
      roughnessMap: texture(roughCanvas),
      roughness: 1,
      metalness: 0,
      vertexColors: true,
      envMap: environment,
    });
    m.envMapIntensity = env;
    return outdoor(m, { key: 'town' });
  };
  const cobble = make('town-cobbles', cobbleGround(7), { bump: 1.25 });
  const wet = make('town-wet-cobbles', cobbleGround(8), { bump: 1.25, env: 0.75 });
  wet.color.set('#8a847b'); // darker and slick: gutters, well aprons, the low side of a square
  wet.roughness = 0.55;
  return {
    cobble,
    wet,
    sett: make('town-setts', settGround(19), { bump: 1.2 }),
    flags: make('town-flags', flagsGround(31), { bump: 1.0 }),
    gravel: make('town-gravel', gravelGround(43), { bump: 0.8 }),
    earth: make('town-earth', earthGround(53), { bump: 0.45 }),
    ash: make('town-ash', ashGround(67), { bump: 0.9 }),
    brick: make('town-brick', brickGround(79), { bump: 1.0 }),
    planks: make('town-boards', planksGround(97), { bump: 0.9 }),
  };
}

// the painters, under their working names (the exports above are the surfaces)
function cobbleGround(s) { return cobble(s); }
function settGround(s) { return sett(s); }
function flagsGround(s) { return flags(s); }
function gravelGround(s) { return gravel(s); }
function earthGround(s) { return earth(s); }
function ashGround(s) { return ash(s); }
function brickGround(s) { return brick(s); }
function planksGround(s) { return planks(s); }
