import * as THREE from 'three';

// Coats of arms, painted with a canvas. A device is drawn into a unit square: x and y from 0 to 1, y down.

const SIZE = 1024;

const shapes = {
  cross(g) {
    g.fillRect(0.42, 0, 0.16, 1);
    g.fillRect(0, 0.3, 1, 0.16);
  },
  chevrons(g) {
    for (const y of [0.18, 0.44, 0.7]) {
      g.beginPath();
      g.moveTo(0, y + 0.24);
      g.lineTo(0.5, y);
      g.lineTo(1, y + 0.24);
      g.lineTo(1, y + 0.36);
      g.lineTo(0.5, y + 0.12);
      g.lineTo(0, y + 0.36);
      g.fill();
    }
  },
  bars(g) {
    for (const x of [0.16, 0.44, 0.72]) g.fillRect(x, 0, 0.13, 1);
  },
  saltire(g) {
    g.save();
    g.translate(0.5, 0.42);
    for (const a of [Math.PI / 4, -Math.PI / 4]) {
      g.save();
      g.rotate(a);
      g.fillRect(-0.9, -0.075, 1.8, 0.15);
      g.restore();
    }
    g.restore();
  },
  quarters(g) {
    g.fillRect(0, 0, 0.5, 0.42);
    g.fillRect(0.5, 0.42, 0.5, 0.58);
  },
  // three lilies, two over one
  lilies(g) {
    for (const [x, y, s] of [[0.3, 0.24, 0.3], [0.7, 0.24, 0.3], [0.5, 0.6, 0.34]]) lily(g, x, y, s);
  },
  lily: (g) => lily(g, 0.5, 0.36, 0.52),
};

function lily(g, x, y, size) {
  g.save();
  g.translate(x, y);
  g.scale(size, size);
  g.beginPath(); // middle petal
  g.moveTo(0, -0.5);
  g.bezierCurveTo(0.2, -0.28, 0.17, -0.1, 0.07, 0.12);
  g.lineTo(-0.07, 0.12);
  g.bezierCurveTo(-0.17, -0.1, -0.2, -0.28, 0, -0.5);
  g.fill();
  for (const side of [1, -1]) {
    g.save();
    g.scale(side, 1);
    g.beginPath(); // side petal, curling out and down
    g.moveTo(0.09, 0.12);
    g.bezierCurveTo(0.1, -0.12, 0.24, -0.3, 0.38, -0.24);
    g.bezierCurveTo(0.52, -0.17, 0.5, 0.04, 0.36, 0.06);
    g.bezierCurveTo(0.42, -0.04, 0.37, -0.12, 0.31, -0.09);
    g.bezierCurveTo(0.22, -0.04, 0.24, 0.06, 0.21, 0.12);
    g.fill();
    g.beginPath(); // foot
    g.moveTo(0.02, 0.2);
    g.lineTo(0.09, 0.2);
    g.bezierCurveTo(0.11, 0.32, 0.2, 0.36, 0.27, 0.3);
    g.bezierCurveTo(0.25, 0.44, 0.1, 0.44, 0.05, 0.32);
    g.lineTo(0, 0.5);
    g.fill();
    g.restore();
  }
  g.fillRect(-0.25, 0.12, 0.5, 0.08);
  g.restore();
}

/** Cut out of other cloth and sewn on: a thin shadow all round. */
function sewn(g, paint) {
  g.save();
  g.shadowColor = 'rgba(12,8,4,.7)';
  g.shadowBlur = 5;
  paint();
  g.restore();
}

function device(g, look, x, y, w, h, flat = false) {
  g.save();
  g.beginPath();
  g.rect(x, y, w, h);
  g.clip();
  g.translate(x, y);
  g.scale(w, h);
  g.fillStyle = look.field;
  g.fillRect(0, 0, 1, 1);
  if (look.field2) {
    g.fillStyle = look.field2;
    g.fillRect(0.5, 0, 0.5, 1);
  }
  g.fillStyle = look.metal;
  const draw = shapes[look.device]; // 'none' (rebel and starter clothes) is plain cloth: field only
  if (draw) {
    if (flat) draw(g);
    else sewn(g, () => draw(g));
  }
  g.restore();
}

let grain; // blotches of dirt and wear, the same for everything
function wear(g, w, h, amount) {
  if (!grain) {
    grain = document.createElement('canvas');
    grain.width = grain.height = 256;
    const c = grain.getContext('2d');
    const px = c.createImageData(256, 256);
    let seed = 7;
    const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const waves = Array.from({ length: 60 }, (_, i) => [Math.round(random() * 14 - 7), Math.round(random() * 14 - 7), random() * 6.28, 1 / (1 + i * 0.03)]);
    for (let y = 0; y < 256; y++) {
      for (let x = 0; x < 256; x++) {
        let v = 0;
        for (const [a, b, p, k] of waves) v += Math.sin(((a * x + b * y) / 256) * 6.283 + p) * k;
        v = Math.max(0, v / 9 + (random() - 0.5) * 0.35);
        px.data.set([46, 36, 24, Math.min(255, v * 150)], (y * 256 + x) * 4);
      }
    }
    c.putImageData(px, 0, 0);
  }
  g.globalAlpha = amount;
  for (let y = 0; y < h; y += 512) for (let x = 0; x < w; x += 512) g.drawImage(grain, x, y, 512, 512);
  g.globalAlpha = 1;
}

function canvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return [c, c.getContext('2d')];
}

function texture(c) {
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.flipY = false; // like glTF: v runs down
  t.anisotropy = 8;
  return t;
}

/** Mud thrown up against the lower part of the coat. */
function splashes(g) {
  let seed = 23;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 520; i++) {
    const up = random() ** 2.2;
    const r = (1 + random() ** 3 * 7) * (1 - up * 0.6);
    g.fillStyle = `rgba(${44 + random() * 16},${31 + random() * 12},19,${0.25 + random() * 0.5})`;
    g.beginPath();
    g.ellipse(random() * SIZE, SIZE * (0.99 - up * 0.4), r, r * (1 + random()), 0, 0, 6.3);
    g.fill();
  }
}

/** Polished along its length, a little darker in the hollow, bright at the edges; 1 m by the width of the blade. */
export function blade() {
  const [c, g] = canvas(1024, 128);
  let seed = 5;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  g.fillStyle = '#b4b7bb';
  g.fillRect(0, 0, 1024, 128);
  for (let i = 0; i < 700; i++) {
    g.fillStyle = random() < 0.5 ? `rgba(255,255,255,${random() * 0.10})` : `rgba(40,42,48,${random() * 0.13})`;
    g.fillRect(random() * 1024 - 100, random() * 128, 60 + random() * 500, 0.6 + random() * 1.2);
  }
  const hollow = g.createLinearGradient(0, 40, 0, 88);
  for (const [at, a] of [[0, 0], [0.18, 0.34], [0.5, 0.2], [0.82, 0.34], [1, 0]]) hollow.addColorStop(at, `rgba(30,32,38,${a})`);
  g.fillStyle = hollow;
  g.fillRect(70, 40, 600, 48);
  for (let i = 0; i < 26; i++) {
    // old stains
    const [x, y, r] = [random() * 1024, random() * 128, 3 + random() * 12];
    const spot = g.createRadialGradient(x, y, 0, x, y, r);
    spot.addColorStop(0, `rgba(70,56,42,${0.12 + random() * 0.2})`);
    spot.addColorStop(1, 'rgba(70,56,42,0)');
    g.fillStyle = spot;
    g.fillRect(x - r, y - r, r * 2, r * 2);
  }
  g.fillStyle = 'rgba(255,255,255,.4)';
  g.fillRect(0, 0, 1024, 7);
  g.fillRect(0, 121, 1024, 7);
  const t = texture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}

/** The coat's flat pattern: front in the left half, back in the right, hem at the bottom. */
export function coat(look) {
  const [c, g] = canvas(SIZE, SIZE);
  for (const x of [0, SIZE / 2]) {
    g.fillStyle = look.field;
    g.fillRect(x, 0, SIZE / 2, SIZE);
    if (look.field2) {
      g.fillStyle = look.field2;
      g.fillRect(x + SIZE / 4, 0, SIZE / 4, SIZE);
    }
    // the chest is 26 cm wide on either side of the middle and starts 5 cm under the collar
    const px = SIZE / 1.52; // pixels per metre across
    const mid = x + SIZE / 4;
    if (['lily', 'lilies'].includes(look.device)) {
      g.save();
      g.translate(mid - 0.18 * px, SIZE * (x ? 0.2 : 0.14));
      g.scale(0.36 * px, SIZE * 0.3);
      g.fillStyle = look.metal;
      sewn(g, () => shapes.lily(g));
      g.restore();
    } else {
      g.save();
      g.beginPath();
      g.rect(x, 0, SIZE / 2, SIZE);
      g.clip();
      device(g, look, mid - 0.27 * px, 0, 0.54 * px, SIZE);
      g.restore();
      if (!look.field2) {
        // sides in the field's own colour
        g.fillStyle = look.field;
        g.fillRect(x, 0, mid - 0.27 * px - x, SIZE);
        g.fillRect(mid + 0.27 * px, 0, SIZE / 2, SIZE);
      }
    }
    // trimmed hem
    g.fillStyle = look.metal;
    g.fillRect(x, SIZE * 0.93, SIZE / 2, SIZE * 0.022);
  }
  wear(g, SIZE, SIZE, 0.6);
  // sun on the shoulders, grease and shade round the belt
  const sun = g.createLinearGradient(0, 0, 0, SIZE);
  for (const [at, c] of [[0, '214,200,176,.10'], [0.3, '214,200,176,.03'], [0.43, '30,20,10,0'], [0.478, '30,20,10,.38'], [0.53, '30,20,10,0'], [1, '30,20,10,.1']]) sun.addColorStop(at, `rgba(${c})`);
  g.fillStyle = sun;
  g.fillRect(0, 0, SIZE, SIZE);
  splashes(g);
  const mud = g.createLinearGradient(0, SIZE, 0, SIZE * 0.78);
  mud.addColorStop(0, 'rgba(52,37,22,.75)');
  mud.addColorStop(0.35, 'rgba(52,37,22,.34)');
  mud.addColorStop(1, 'rgba(52,37,22,0)');
  g.fillStyle = mud;
  g.fillRect(0, SIZE * 0.7, SIZE, SIZE * 0.3);
  return texture(c);
}

export function shield(look) {
  const [c, g] = canvas(640, 1024);
  device(g, look, 0, 0, 640, 1024);
  wear(g, 640, 1024, 0.45);
  let seed = 11;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 46; i++) {
    // cuts through the paint down to the wood
    const x = random() * 640;
    const y = random() * 1024;
    const a = random() * 3.14;
    const l = 14 + random() * 90;
    g.strokeStyle = random() < 0.5 ? 'rgba(150,120,82,.75)' : 'rgba(28,20,14,.6)';
    g.lineWidth = 1 + random() * 2.4;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l);
    g.stroke();
  }
  return texture(c);
}

/** A farmer's tunic, front in the left half and back in the right like the coat: coarse cloth, patches sewn on, mud at the hem. */
export function tunic(look) {
  const [c, g] = canvas(SIZE, SIZE);
  let seed = look.seed ?? 7;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (const x of [0, SIZE / 2]) {
    g.fillStyle = look.field;
    g.fillRect(x, 0, SIZE / 2, SIZE);
    for (let i = 0; i < 300; i++) {
      g.fillStyle = random() < 0.5 ? `rgba(0,0,0,${0.03 + random() * 0.07})` : `rgba(255,244,214,${0.02 + random() * 0.05})`;
      g.fillRect(x, random() * SIZE, SIZE / 2, 1 + random() * 3);
    }
    for (let i = 0; i < 5; i++) {
      const w = 50 + random() * 110;
      const h = 45 + random() * 110;
      const px = x + 24 + random() * (SIZE / 2 - w - 48);
      const py = 40 + random() * (SIZE - h - 100);
      g.fillStyle = random() < 0.5 ? 'rgba(28,20,12,.26)' : 'rgba(232,214,176,.15)';
      g.fillRect(px, py, w, h);
      g.strokeStyle = 'rgba(24,16,8,.6)';
      g.lineWidth = 3;
      g.setLineDash([10, 7]);
      g.strokeRect(px + 5, py + 5, w - 10, h - 10);
      g.setLineDash([]);
    }
    g.strokeStyle = 'rgba(20,14,8,.35)';
    g.lineWidth = 4;
    g.beginPath();
    g.moveTo(x + SIZE / 4, 0);
    g.lineTo(x + SIZE / 4, SIZE);
    g.stroke();
  }
  wear(g, SIZE, SIZE, 0.9);
  const sun = g.createLinearGradient(0, 0, 0, SIZE);
  for (const [at, col] of [[0, '226,212,184,.10'], [0.42, '30,20,10,0'], [0.478, '30,20,10,.42'], [0.53, '30,20,10,0'], [1, '30,20,10,.14']]) sun.addColorStop(at, `rgba(${col})`);
  g.fillStyle = sun;
  g.fillRect(0, 0, SIZE, SIZE);
  splashes(g);
  const mud = g.createLinearGradient(0, SIZE, 0, SIZE * 0.72);
  mud.addColorStop(0, 'rgba(52,37,22,.85)');
  mud.addColorStop(0.35, 'rgba(52,37,22,.4)');
  mud.addColorStop(1, 'rgba(52,37,22,0)');
  g.fillStyle = mud;
  g.fillRect(0, SIZE * 0.72, SIZE, SIZE * 0.28);
  return texture(c);
}

/** A plain board shield: bare planks, a breath of colour washed into them, and the king's men's sword-cuts. */
export function plainShield(look) {
  const [c, g] = canvas(640, 1024);
  g.fillStyle = '#6b4f33';
  g.fillRect(0, 0, 640, 1024);
  g.globalAlpha = 0.16;
  g.fillStyle = look.field;
  g.fillRect(0, 0, 640, 1024);
  g.globalAlpha = 1;
  let seed = (look.seed ?? 7) * 3 + 1;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let x = 0; x < 640; x += 128) {
    g.fillStyle = random() < 0.5 ? 'rgba(0,0,0,.13)' : 'rgba(255,230,190,.10)';
    g.fillRect(x, 0, 128, 1024);
    for (let i = 0; i < 26; i++) {
      g.strokeStyle = random() < 0.5 ? 'rgba(30,18,8,.28)' : 'rgba(230,200,150,.16)';
      g.lineWidth = 1 + random() * 1.6;
      const gx = x + 6 + random() * 116;
      g.beginPath();
      g.moveTo(gx, random() * 200);
      g.lineTo(gx + random() * 6 - 3, 300 + random() * 724);
      g.stroke();
    }
    g.fillStyle = 'rgba(18,10,4,.75)';
    g.fillRect(x, 0, 3, 1024);
    const kx = x + 24 + random() * 80;
    const ky = 120 + random() * 780;
    g.beginPath();
    g.ellipse(kx, ky, 7 + random() * 7, 10 + random() * 12, 0.3, 0, 6.3);
    g.fillStyle = 'rgba(34,20,10,.65)';
    g.fill();
  }
  for (let i = 0; i < 46; i++) {
    const x = random() * 640;
    const y = random() * 1024;
    const a = random() * 3.14;
    const l = 14 + random() * 90;
    g.strokeStyle = random() < 0.5 ? 'rgba(190,155,105,.8)' : 'rgba(28,20,14,.6)';
    g.lineWidth = 1 + random() * 2.4;
    g.beginPath();
    g.moveTo(x, y);
    g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l);
    g.stroke();
  }
  wear(g, 640, 1024, 0.7);
  const mud = g.createLinearGradient(0, 1024, 0, 760);
  mud.addColorStop(0, 'rgba(52,37,22,.7)');
  mud.addColorStop(1, 'rgba(52,37,22,0)');
  g.fillStyle = mud;
  g.fillRect(0, 760, 640, 264);
  return texture(c);
}

export function banner(look) {
  const [c, g] = canvas(384, 1024);
  device(g, look, 0, 0, 384, 1024);
  if (['lily', 'lilies'].includes(look.device)) {
    g.fillStyle = look.field;
    g.fillRect(0, 0, 384, 1024);
    g.fillStyle = look.metal;
    for (const y of [60, 360, 660]) {
      g.save();
      g.translate(62, y);
      g.scale(260, 360);
      shapes.lily(g);
      g.restore();
    }
  }
  wear(g, 384, 1024, 0.4);
  return texture(c);
}

/** For the menu: the device on a small shield, as a picture. */
export function badge(look) {
  const [c, g] = canvas(120, 144);
  g.beginPath();
  g.moveTo(4, 6);
  g.quadraticCurveTo(60, -4, 116, 6);
  g.bezierCurveTo(120, 78, 98, 118, 60, 141);
  g.bezierCurveTo(22, 118, 0, 78, 4, 6);
  g.clip();
  device(g, look, 0, 0, 120, 144, true);
  return c.toDataURL();
}

/** The cloth under the saddle: the horse's right side in the left half, its left side in the right half, tail end on top. */
/** The strands of the mane and tail: four locks side by side, from the root at the top to the tips. White, dyed by the material. */
export function locks() {
  const [c, g] = canvas(1024, 1024);
  let seed = 31;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  g.fillStyle = 'rgba(214,210,203,.004)'; // the gaps keep the colour of hair, so no dark rim in smaller copies
  g.fillRect(0, 0, 1024, 1024);
  g.lineCap = 'round';
  for (let k = 0; k < 4; k++) {
    g.save();
    g.beginPath();
    g.rect(k * 256 + 3, 0, 250, 1024);
    g.clip();
    const tufts = Array.from({ length: 5 + k }, () => [0.12 + random() * 0.76, 0.72 + random() * 0.27]);
    for (let i = 0; i < 430; i++) {
      const at = 0.05 + 0.9 * random();
      const [to, end] = tufts.reduce((a, b) => (Math.abs(b[0] - at) < Math.abs(a[0] - at) ? b : a));
      const length = 1024 * end * (random() < 0.25 ? 0.5 + 0.5 * random() : 0.88 + 0.12 * random());
      const x = (u) => (k + u) * 256;
      const bend = (random() - 0.5) * 0.12;
      const light = 160 + (i / 430) * 55 + random() * 38;
      g.strokeStyle = `rgb(${light},${light * 0.985},${light * 0.96})`;
      const wide = 1.4 + random() * 3.2;
      const N = 14;
      const root = random() ** 2 * 110; // they do not all start on one line
      let last = null;
      for (let j = 0; j <= N; j++) {
        const t = j / N;
        const u = at + (to - at) * 0.8 * t * t + bend * Math.sin(t * 5 + at * 9) * t;
        const here = [x(u), root + t * (length - root)];
        if (last) {
          g.lineWidth = wide * (1 - 0.75 * t ** 3) * Math.min(1, 0.4 + t * 6);
          g.beginPath();
          g.moveTo(...last);
          g.lineTo(...here);
          g.stroke();
        }
        last = here;
      }
    }
    g.restore();
  }
  return texture(c);
}

/** The eye of a horse: dark brown, with the pupil lying across it and the dark rim of the lids. */
export function eye() {
  const [c, g] = canvas(256, 256);
  g.fillStyle = '#0c0806';
  g.fillRect(0, 0, 256, 256);
  const iris = g.createRadialGradient(128, 128, 20, 128, 128, 104);
  for (const [at, colour] of [[0, '#2a1609'], [0.45, '#4a2811'], [0.8, '#38200f'], [1, '#0c0806']]) iris.addColorStop(at, colour);
  g.fillStyle = iris;
  g.beginPath();
  g.arc(128, 128, 106, 0, 6.3);
  g.fill();
  let seed = 11;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 220; i++) {
    const a = random() * 6.3;
    g.strokeStyle = `rgba(${random() < 0.5 ? '130,80,38' : '14,8,4'},${random() * 0.2})`;
    g.beginPath();
    g.moveTo(128 + Math.cos(a) * 40, 128 + Math.sin(a) * 30);
    g.lineTo(128 + Math.cos(a) * 98, 128 + Math.sin(a) * 98);
    g.stroke();
  }
  g.filter = 'blur(4px)';
  g.fillStyle = '#040303';
  g.beginPath();
  g.ellipse(128, 128, 56, 34, 0, 0, 6.3);
  g.fill();
  return texture(c);
}

/** Twisted threads that hang from the hem in bundles, 8 cm to a repeat. */
export function fringe(look) {
  const [c, g] = canvas(256, 256);
  let seed = 19;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const thread = (x, w, length, colour) => {
    g.fillStyle = colour;
    g.fillRect(x, 0, w, length);
  };
  for (let k = 0; k < 16; k++) {
    const x = k * 16;
    const length = 215 + random() * 40;
    thread(x + 1, 14, length, look.metal);
    for (let y = -10; y < length; y += 7) {
      g.strokeStyle = 'rgba(30,20,8,.45)';
      g.lineWidth = 1.6;
      g.beginPath();
      g.moveTo(x + 1, y);
      g.lineTo(x + 15, y + 9);
      g.stroke();
    }
    thread(x + 1, 3, length, 'rgba(30,20,8,.4)');
    thread(x + 12, 3, length, 'rgba(30,20,8,.4)');
  }
  g.globalCompositeOperation = 'source-atop';
  const mud = g.createLinearGradient(0, 60, 0, 256);
  mud.addColorStop(0, 'rgba(64,50,33,0)');
  mud.addColorStop(1, 'rgba(64,50,33,.6)');
  g.fillStyle = mud;
  g.fillRect(0, 0, 256, 256);
  const t = texture(c);
  t.wrapS = THREE.RepeatWrapping;
  return t;
}

/** Leather over the whole of a part, w by h metres, rubbed at the edge and with a seam `inset` metres from it. */
export function hide(leather, w, h, { colour, inset = 0.012, seams = 1, tooled = false, strap = false }) {
  const [W, H] = strap ? [128, 1024] : [1024, Math.round((1024 * h) / w / 4) * 4];
  const [c, g] = canvas(W, H);
  const px = W / w;
  const py = H / h;
  const tile = 0.35;
  for (let y = 0; y < h; y += tile) for (let x = 0; x < w; x += tile) g.drawImage(leather, x * px, y * py, tile * px + 1, tile * py + 1);
  g.globalCompositeOperation = 'multiply';
  g.fillStyle = colour;
  g.fillRect(0, 0, W, H);
  g.globalCompositeOperation = 'source-over';
  let seed = 3;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  // dark where hands and mud get at the edge
  for (let i = 0; i < 6; i++) {
    g.strokeStyle = 'rgba(16,8,3,.17)';
    g.lineWidth = inset * px * (0.25 + i * 0.3);
    if (strap) for (const x of [0, W]) g.beginPath(), g.moveTo(x, 0), g.lineTo(x, H), g.stroke();
    else g.strokeRect(0, 0, W, H);
  }
  const line = (x0, y0, x1, y1) => {
    const long = Math.hypot((x1 - x0) / px, (y1 - y0) / py);
    const n = Math.round(long / 0.0075);
    g.strokeStyle = 'rgba(12,6,2,.6)'; // the groove, then the thread in it
    g.lineWidth = Math.max(2, 0.0022 * px);
    g.beginPath(), g.moveTo(x0, y0), g.lineTo(x1, y1), g.stroke();
    g.strokeStyle = 'rgba(214,184,132,.95)';
    g.lineWidth = Math.max(1.5, 0.0014 * px);
    for (let i = 0; i < n; i++) {
      const at = (t) => [x0 + ((x1 - x0) * (i + t)) / n, y0 + ((y1 - y0) * (i + t)) / n];
      g.beginPath(), g.moveTo(...at(0.18)), g.lineTo(...at(0.78)), g.stroke();
    }
  };
  for (let k = 0; k < seams; k++) {
    const x = (inset + k * 0.007) * px;
    const y = (inset + k * 0.007) * py;
    line(x, strap ? 0 : y, x, strap ? H : H - y);
    line(W - x, strap ? 0 : y, W - x, strap ? H : H - y);
    if (!strap) line(x, y, W - x, y), line(x, H - y, W - x, H - y);
  }
  if (tooled) {
    // a pressed border of loops inside the seam
    for (const [dx, colour] of [[1.6, 'rgba(255,214,150,.22)'], [0, 'rgba(14,7,2,.62)']]) {
      g.strokeStyle = colour;
      g.lineWidth = 0.0016 * px;
      const step = 0.026;
      const d = 0.034;
      const loop = (x, y) => (g.beginPath(), g.ellipse(x * px + dx, y * py + dx, 0.011 * px, 0.011 * py, 0, 0, 6.3), g.stroke());
      for (let x = d; x <= w - d; x += step * 0.7) loop(x, d), loop(x, h - d);
      for (let y = d; y <= h - d; y += step * 0.7) loop(d, y), loop(w - d, y);
    }
  }
  for (let i = 0; i < (strap ? 60 : 260); i++) {
    g.strokeStyle = random() < 0.6 ? `rgba(20,10,4,${random() * 0.3})` : `rgba(230,180,120,${random() * 0.16})`;
    g.lineWidth = 0.6 + random();
    const [x, y, a, l] = [random() * W, random() * H, random() * 6.3, 5 + random() * 50];
    g.beginPath(), g.moveTo(x, y), g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l), g.stroke();
  }
  const t = texture(c);
  t.wrapT = THREE.RepeatWrapping;
  return t;
}

export function caparison(look) {
  const [c, g] = canvas(SIZE, SIZE);
  const wide = 0.66 / 0.74; // metres from tail end to front, against metres from the spine to the hem
  for (const left of [false, true]) {
    g.save();
    g.beginPath();
    g.rect(left ? SIZE / 2 : 0, 0, SIZE / 2, SIZE);
    g.clip();
    // as seen by someone beside the horse: x along the horse, y down from the spine
    if (left) g.setTransform(0, -SIZE, SIZE / 2, 0, SIZE / 2, SIZE);
    else g.setTransform(0, SIZE, -SIZE / 2, 0, SIZE / 2, 0);
    g.fillStyle = look.field;
    g.fillRect(0, 0, 1, 1);
    if (['lily', 'lilies'].includes(look.device)) {
      g.fillStyle = look.metal;
      const step = 0.25;
      for (let row = 0; row < 4; row++) {
        for (let k = -1; k < 5; k++) {
          g.save();
          g.translate((k + (row % 2) / 2) * step - 0.03, 0.17 + row * 0.2);
          g.scale(0.15, 0.15 * wide);
          shapes.lily(g);
          g.restore();
        }
      }
    } else device(g, look, 0, 0, 1, 1);
    g.fillStyle = look.metal;
    g.fillRect(0, 0.93, 1, 0.032);
    g.fillRect(0.035, 0, 0.032, 0.962);
    g.fillRect(0.933, 0, 0.032, 0.962);
    g.restore();
  }
  wear(g, SIZE, SIZE, 0.45);
  for (const x of [0, SIZE]) {
    const mud = g.createLinearGradient(x, 0, x ? SIZE * 0.86 : SIZE * 0.14, 0);
    mud.addColorStop(0, 'rgba(64,50,33,.5)');
    mud.addColorStop(1, 'rgba(64,50,33,0)');
    g.fillStyle = mud;
    g.fillRect(0, 0, SIZE, SIZE);
  }
  return texture(c);
}
