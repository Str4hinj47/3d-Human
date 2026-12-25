import * as THREE from 'three';
import { fire, hang } from './yard.js';
import { CROWN, KING } from './coats.js';

// The castle's furnished interiors, built in code over the keep's own shell (see king.js): the great hall with its
// dais, throne and hearth, the king's solar behind, and braziers where the guard stands. All in the castle's own
// metres (0,0 is the middle of the castle, the hall door to the south), hung under the group king.js keeps still.

function canvas(w, h, draw) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const x = c.getContext('2d');
  draw(x, w, h);
  // age: blotches and a darkened edge
  for (let i = 0; i < 90; i++) {
    x.globalAlpha = 0.05 + Math.random() * 0.07;
    x.fillStyle = Math.random() < 0.5 ? '#3a2a18' : '#14100a';
    x.beginPath(); x.ellipse(Math.random() * w, Math.random() * h, 8 + Math.random() * 42, 6 + Math.random() * 26, Math.random() * 3, 0, 7); x.fill();
  }
  x.globalAlpha = 1;
  const gr = x.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.36, w / 2, h / 2, Math.max(w, h) * 0.72);
  gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(20,12,4,0.42)');
  x.fillStyle = gr; x.fillRect(0, 0, w, h);
  return c;
}
const texOf = (c, rx = 1, ry = 1) => {
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(rx, ry);
  t.anisotropy = 4;
  return t;
};

function carpetCanvas(field, border, motif) {
  return canvas(512, 512, (x, w, h) => {
    x.fillStyle = field; x.fillRect(0, 0, w, h);
    x.strokeStyle = border; x.lineWidth = 34; x.strokeRect(26, 26, w - 52, h - 52);
    x.strokeStyle = motif; x.lineWidth = 5; x.strokeRect(58, 58, w - 116, h - 116);
    x.fillStyle = motif;
    for (let i = 0; i < 12; i++) { // lozenges in the border
      const px = 44 + i * 38;
      for (const py of [26, h - 26]) { x.beginPath(); x.moveTo(px, py - 12); x.lineTo(px + 12, py); x.lineTo(px, py + 12); x.lineTo(px - 12, py); x.fill(); }
    }
    x.lineWidth = 3; x.strokeStyle = motif; x.globalAlpha = 0.85;
    for (let i = -6; i < 14; i++) { // the diamond lattice
      x.beginPath(); x.moveTo(i * 64, 0); x.lineTo(i * 64 + h, h); x.stroke();
      x.beginPath(); x.moveTo(i * 64, 0); x.lineTo(i * 64 - h, h); x.stroke();
    }
    x.globalAlpha = 1;
    x.save(); x.translate(w / 2, h / 2); // the medallion
    x.strokeStyle = motif; x.lineWidth = 7;
    x.beginPath(); x.moveTo(0, -120); x.lineTo(88, 0); x.lineTo(0, 120); x.lineTo(-88, 0); x.closePath(); x.stroke();
    x.beginPath(); x.moveTo(0, -64); x.lineTo(48, 0); x.lineTo(0, 64); x.lineTo(-48, 0); x.closePath(); x.stroke();
    x.restore();
  });
}
const woodCanvas = () => canvas(256, 256, (x, w, h) => {
  x.fillStyle = '#6d5136'; x.fillRect(0, 0, w, h);
  for (let i = 0; i < 90; i++) {
    x.globalAlpha = 0.08 + Math.random() * 0.16;
    x.strokeStyle = Math.random() < 0.55 ? '#4a3520' : '#8a6c48';
    x.lineWidth = 1 + Math.random() * 3;
    const y = Math.random() * h;
    x.beginPath(); x.moveTo(0, y); x.bezierCurveTo(w * 0.3, y + Math.random() * 6 - 3, w * 0.7, y + Math.random() * 6 - 3, w, y); x.stroke();
  }
  x.globalAlpha = 1;
});
function paintingCanvas(kind) {
  return canvas(512, 384, (x, w, h) => {
    if (kind === 'king') {
      x.fillStyle = '#4a1620'; x.fillRect(0, 0, w, h);
      x.fillStyle = '#33101a'; x.fillRect(0, 0, 90, h); x.fillRect(w - 90, 0, 90, h);
      x.fillStyle = '#c9962e'; x.fillRect(70, 60, 372, 12); x.fillRect(70, h - 72, 372, 12);
      x.fillStyle = '#5b1420'; // the robe
      x.beginPath(); x.moveTo(w / 2 - 92, h - 40); x.lineTo(w / 2 - 58, 130); x.lineTo(w / 2 + 58, 130); x.lineTo(w / 2 + 92, h - 40); x.closePath(); x.fill();
      x.fillStyle = '#e8dcc0'; // ermine collar
      x.beginPath(); x.moveTo(w / 2 - 58, 130); x.lineTo(w / 2, 196); x.lineTo(w / 2 + 58, 130); x.lineTo(w / 2 + 30, 118); x.lineTo(w / 2, 168); x.lineTo(w / 2 - 30, 118); x.closePath(); x.fill();
      x.fillStyle = '#14100a';
      for (let i = 0; i < 8; i++) { x.beginPath(); x.ellipse(w / 2 - 34 + (i % 4) * 22, 132 + Math.floor(i / 4) * 18, 4, 6, 0.4, 0, 7); x.fill(); }
      x.fillStyle = '#c9962e'; // lilies on the robe
      for (const [lx, ly] of [[-52, 230], [0, 252], [52, 230], [-26, 292], [26, 292]]) {
        x.save(); x.translate(w / 2 + lx, ly); x.beginPath(); x.moveTo(0, -13); x.lineTo(6, 0); x.lineTo(2, 0); x.lineTo(2, 12); x.lineTo(-2, 12); x.lineTo(-2, 0); x.lineTo(-6, 0); x.closePath(); x.fill(); x.restore();
      }
      x.fillStyle = '#d9a987'; x.beginPath(); x.arc(w / 2, 92, 34, 0, 7); x.fill(); // the head
      x.fillStyle = '#8a8378'; x.fillRect(w / 2 - 36, 58, 72, 16); // grey hair
      x.strokeStyle = '#2c2418'; x.lineWidth = 3;
      x.beginPath(); x.arc(w / 2 - 12, 90, 3, 0, 7); x.stroke(); x.beginPath(); x.arc(w / 2 + 12, 90, 3, 0, 7); x.stroke();
      x.fillStyle = '#d9a441'; // the crown
      x.beginPath(); x.moveTo(w / 2 - 38, 62); x.lineTo(w / 2 - 38, 28); x.lineTo(w / 2 - 19, 48); x.lineTo(w / 2, 22); x.lineTo(w / 2 + 19, 48); x.lineTo(w / 2 + 38, 28); x.lineTo(w / 2 + 38, 62); x.closePath(); x.fill();
      x.strokeStyle = '#c9962e'; x.lineWidth = 6; // sceptre
      x.beginPath(); x.moveTo(w / 2 + 66, 150); x.lineTo(w / 2 + 84, 262); x.stroke();
      x.fillStyle = '#c9962e'; x.beginPath(); x.arc(w / 2 + 62, 142, 11, 0, 7); x.fill();
    } else if (kind === 'hunt') {
      const g = x.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0, '#c8a86a'); g.addColorStop(0.62, '#8a7a4a'); g.addColorStop(0.63, '#4c5a2e'); g.addColorStop(1, '#39441f');
      x.fillStyle = g; x.fillRect(0, 0, w, h);
      x.fillStyle = '#e8c87a'; x.beginPath(); x.arc(w - 92, 66, 30, 0, 7); x.fill();
      x.fillStyle = '#2e3d1e';
      for (let i = 0; i < 9; i++) { const tx = 20 + i * 56 + (i % 3) * 9; x.beginPath(); x.moveTo(tx, 240); x.lineTo(tx + 22, 150 + (i % 4) * 14); x.lineTo(tx + 44, 240); x.fill(); }
      const deer = (cx, cy, s, flip) => { // a hart at the gallop
        x.save(); x.translate(cx, cy); x.scale(flip * s, s);
        x.fillStyle = '#6b4a2a';
        x.beginPath(); x.ellipse(0, 0, 52, 24, 0, 0, 7); x.fill();
        x.beginPath(); x.moveTo(38, -8); x.lineTo(66, -38); x.lineTo(76, -34); x.lineTo(56, 2); x.closePath(); x.fill(); // neck and head
        x.strokeStyle = '#6b4a2a'; x.lineWidth = 9; x.lineCap = 'round';
        for (const [lx, ly] of [[-34, 16], [-22, 20], [28, 16], [40, 20]]) { x.beginPath(); x.moveTo(lx, ly); x.lineTo(lx + (lx < 0 ? -22 : 26), ly + 34); x.stroke(); }
        x.lineWidth = 4; x.beginPath(); x.moveTo(-50, -8); x.lineTo(-66, -22); x.stroke();
        x.lineWidth = 3;
        for (const a of [[70, -40, 84, -62], [74, -38, 96, -52], [68, -42, 74, -66]]) { x.beginPath(); x.moveTo(a[0], a[1]); x.lineTo(a[2], a[3]); x.stroke(); }
        x.restore();
      };
      deer(190, 238, 1.15, 1);
      deer(320, 272, 0.7, 1);
      x.fillStyle = '#3a2c1c'; // hounds
      for (const [hx, hy] of [[120, 292], [410, 300], [300, 322]]) {
        x.beginPath(); x.ellipse(hx, hy, 26, 11, 0, 0, 7); x.fill();
        x.beginPath(); x.arc(hx + 26, hy - 8, 8, 0, 7); x.fill();
        x.fillRect(hx - 24, hy + 6, 5, 16); x.fillRect(hx + 16, hy + 6, 5, 16);
      }
    } else if (kind === 'battle') {
      x.fillStyle = '#7a6a4a'; x.fillRect(0, 0, w, h * 0.66);
      x.fillStyle = '#5c5426'; x.fillRect(0, h * 0.66, w, h * 0.34);
      x.fillStyle = '#b8a888'; x.fillRect(0, h * 0.66 - 6, w, 6);
      for (const [px, col, met] of [[90, '#43204a', '#c99a35'], [392, '#7f1d1a', '#d3ccba']]) {
        x.fillStyle = '#3a2c1c'; x.fillRect(px - 3, 40, 6, 230);
        x.fillStyle = col; x.fillRect(px, 44, 96, 64);
        x.fillStyle = met; // chevrons and bars
        for (let i = 0; i < 3; i++) { x.save(); x.translate(px + 16 + i * 30, 76); x.rotate(Math.PI / 4); x.fillRect(-9, -3, 18, 6); x.restore(); }
      }
      x.strokeStyle = '#43331e'; x.lineWidth = 5; // crossed spears
      x.beginPath(); x.moveTo(120, 300); x.lineTo(300, 150); x.stroke();
      x.beginPath(); x.moveTo(392, 300); x.lineTo(226, 150); x.stroke();
      for (const [sx, sy, sc] of [[256, 246, '#43204a'], [200, 286, '#7f1d1a'], [318, 290, '#2c4a2c']]) { // shields
        x.fillStyle = sc;
        x.beginPath(); x.moveTo(sx - 26, sy - 24); x.lineTo(sx + 26, sy - 24); x.lineTo(sx + 26, sy + 6); x.quadraticCurveTo(sx + 26, sy + 34, sx, sy + 46); x.quadraticCurveTo(sx - 26, sy + 34, sx - 26, sy + 6); x.closePath(); x.fill();
        x.fillStyle = '#c9962e'; x.fillRect(sx - 4, sy - 24, 8, 56);
      }
    } else { // arms
      x.fillStyle = '#8d8578'; x.fillRect(0, 0, w, h);
      x.strokeStyle = '#6e675c'; x.lineWidth = 4;
      for (let i = 0; i < 8; i++) { x.beginPath(); x.moveTo(0, i * 56); x.lineTo(w, i * 56); x.stroke(); }
      x.save(); x.translate(w / 2, h / 2);
      x.fillStyle = '#43204a';
      x.beginPath(); x.moveTo(-110, -130); x.lineTo(110, -130); x.lineTo(110, 30); x.quadraticCurveTo(110, 120, 0, 170); x.quadraticCurveTo(-110, 120, -110, 30); x.closePath(); x.fill();
      x.strokeStyle = '#c99a35'; x.lineWidth = 10; x.stroke();
      x.fillStyle = '#c99a35';
      for (const cy of [-70, 0, 64]) { x.save(); x.translate(0, cy); x.rotate(Math.PI / 4); x.fillRect(-52, -11, 104, 20); x.restore(); }
      x.restore();
    }
  });
}

export function furnishCastle({ parent, scene, out, time, environment }) {
  const g = new THREE.Group();
  parent.add(g);
  const std = (o) => new THREE.MeshStandardMaterial({ envMap: environment, ...o });
  const woodTex = texOf(woodCanvas(), 2, 2);
  const MAT = {
    wood: std({ map: woodTex, roughness: 0.82 }),
    woodDark: std({ map: woodTex, color: '#7a6248', roughness: 0.9 }),
    iron: std({ color: '#3d3d40', metalness: 0.8, roughness: 0.55 }),
    steel: std({ color: '#b8bcc0', metalness: 0.9, roughness: 0.35 }),
    gold: std({ color: '#c9962e', metalness: 1, roughness: 0.38 }),
    stone: std({ color: '#8d8578', roughness: 0.95 }),
    stoneDark: std({ color: '#5e594f', roughness: 1 }),
    wax: std({ color: '#e8dcc0', roughness: 0.55 }),
    red: std({ color: '#6e1a16', roughness: 0.95 }),
    blue: std({ color: '#2c3e63', roughness: 0.95 }),
    cream: std({ color: '#d8cbb2', roughness: 0.9 }),
    leather: std({ color: '#5d4128', roughness: 0.85 }),
    sack: std({ color: '#8a7a5c', roughness: 1 }),
    soot: std({ color: '#0d0b09', roughness: 1 }),
    paper: std({ color: '#e6dcc2', roughness: 0.9 }),
  };
  const box = (w, h, d, m, x, y, z, ry = 0, p = g) => {
    const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
    o.position.set(x, y, z); o.rotation.y = ry;
    o.castShadow = o.receiveShadow = true;
    p.add(o);
    return o;
  };
  const cyl = (rt, rb, h, m, x, y, z, seg = 10, p = g) => {
    const o = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), m);
    o.position.set(x, y, z);
    o.castShadow = o.receiveShadow = true;
    p.add(o);
    return o;
  };
  const between = (a, b, r, m) => {
    const d = new THREE.Vector3().subVectors(b, a);
    const o = new THREE.Mesh(new THREE.CylinderGeometry(r, r, d.length(), 6), m);
    o.position.copy(a).addScaledVector(d, 0.5);
    o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize());
    o.castShadow = true;
    g.add(o);
    return o;
  };
  const flameAt = (x, y, z, size = 0.1) => fire(scene, out(x, y, z), time, { glow: false, size });
  const candle = (x, y, z, h = 0.24) => {
    cyl(0.021, 0.028, h, MAT.wax, x, y + h / 2, z, 8);
    flameAt(x, y + h, z, 0.12);
  };
  const lights = [];
  const glowAt = (x, y, z, base, dist, color = '#ffb46b') => {
    const l = new THREE.PointLight(color, base, dist, 1.8);
    l.position.set(x, y, z);
    g.add(l);
    lights.push({ l, base, seed: lights.length * 7.3 + 3, x, y, z });
    return l;
  };

  // ---- carpets (the runner runs from the door to the dais steps)
  const runnerTex = texOf(carpetCanvas('#6d1f1a', '#2c3e63', '#a8894e'), 1, 9);
  const fieldTexA = texOf(carpetCanvas('#2c3e63', '#6d1f1a', '#b39a5e'));
  const fieldTexB = texOf(carpetCanvas('#5c1a16', '#3a2c1c', '#a8894e'));
  const carpet = (w, l, x, y, z, t) => {
    const o = new THREE.Mesh(new THREE.PlaneGeometry(w, l), std({ map: t, roughness: 0.98 }));
    o.rotation.x = -Math.PI / 2;
    o.position.set(x, y, z);
    o.receiveShadow = true;
    g.add(o);
    return o;
  };
  carpet(5, 26, 0, 0.09, -19, runnerTex);
  carpet(6.4, 19, -13.5, 0.085, -21, runnerTex);
  carpet(6.4, 19, 13.5, 0.085, -21, runnerTex);
  carpet(9.6, 5.2, 0, 1.65, -39.5, fieldTexA);
  carpet(11, 10, -4, 0.09, -62, fieldTexB);

  // ---- great tie beams and wall pilasters
  for (const z of [-10, -18, -26, -34, -44, -58, -70]) box(81.5, 0.55, 0.7, MAT.woodDark, 0, 12.2, z);
  for (const sx of [-1, 1]) for (const z of [-12, -22, -32, -52, -64]) box(1.4, 11, 1.8, MAT.woodDark, sx * 39.4, 5.5, z);

  // ---- paintings and tapestries
  const painting = (kind, w, h, x, y, z, ry) => {
    const p = new THREE.Group();
    p.position.set(x, y, z); p.rotation.y = ry;
    g.add(p);
    box(w + 0.34, h + 0.34, 0.12, MAT.woodDark, 0, 0, 0, 0, p);
    box(w + 0.1, h + 0.1, 0.05, MAT.gold, 0, 0, 0.05, 0, p);
    const o = new THREE.Mesh(new THREE.PlaneGeometry(w, h), std({ map: texOf(paintingCanvas(kind)), roughness: 0.85 }));
    o.position.z = 0.09;
    o.receiveShadow = true;
    p.add(o);
  };
  painting('hunt', 5, 3.4, -40.02, 5.2, -27, Math.PI / 2);
  painting('battle', 5, 3.4, 40.02, 5.2, -27, -Math.PI / 2);
  painting('battle', 4.2, 3, -13, 4.8, -5.72, 0);
  painting('hunt', 4.2, 3, 13, 4.8, -5.72, 0);
  painting('king', 6.4, 4.8, 0, 5.6, -75.95, 0); // over the solar bed wall
  painting('hunt', 4.6, 3.2, -40.02, 5, -54, Math.PI / 2);
  painting('battle', 4.6, 3.2, 40.02, 5, -54, -Math.PI / 2);
  painting('arms', 3.2, 2.6, 0, 6.4, -39.85, 0); // over the hearth
  painting('king', 2.2, 2.8, 12, 4.6, -75.95, 0); // the altar triptych
  painting('hunt', 1.5, 2.8, 9.9, 4.6, -75.95, 0);
  painting('battle', 1.5, 2.8, 14.1, 4.6, -75.95, 0);
  for (const sx of [-1, 1]) { // woven hangings flanking the dais
    const t = hang(scene, CROWN, out(sx * 7.5, 8.6, -39.7), time, { w: 3, h: 7.2, turn: 0 });
    t.traverse((o) => (o.castShadow = false));
  }
  for (const sx of [-1, 1]) for (const z of [-17, -57]) { // side-wall tapestries
    const t = hang(scene, KING, out(sx * 40.0, 8.4, z), time, { w: 3.2, h: 7, turn: sx > 0 ? -Math.PI / 2 : Math.PI / 2 });
    t.traverse((o) => (o.castShadow = false));
  }

  // ---- chandeliers: two iron rings with candles, chained to the beams
  const chandelier = (x, z, y, r, tiers = 2) => {
    const ring = (rr, yy, n) => {
      const t = new THREE.Mesh(new THREE.TorusGeometry(rr, 0.055, 8, 30), MAT.iron);
      t.rotation.x = Math.PI / 2;
      t.position.set(x, yy, z);
      t.castShadow = true;
      g.add(t);
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2;
        cyl(0.05, 0.07, 0.07, MAT.iron, x + Math.cos(a) * rr, yy + 0.05, z + Math.sin(a) * rr, 8);
        candle(x + Math.cos(a) * rr, yy + 0.08, z + Math.sin(a) * rr, 0.24 + (i % 3) * 0.05);
      }
      return n;
    };
    ring(r, y, 10);
    const hub = new THREE.Vector3(x, y + 1.7, z);
    if (tiers > 1) {
      ring(r * 0.55, y + 0.95, 6);
      for (let i = 0; i < 3; i++) {
        const a = (i / 3) * Math.PI * 2 + 0.5;
        between(new THREE.Vector3(x + Math.cos(a) * r, y, z + Math.sin(a) * r), hub, 0.02, MAT.iron);
      }
    } else {
      for (let i = 0; i < 3; i++) {
        const a = (i / 3) * Math.PI * 2 + 0.5;
        between(new THREE.Vector3(x + Math.cos(a) * r, y, z + Math.sin(a) * r), hub, 0.02, MAT.iron);
      }
    }
    const hubRing = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.04, 8, 14), MAT.iron);
    hubRing.position.copy(hub);
    g.add(hubRing);
    between(hub, new THREE.Vector3(x, 12.1, z), 0.028, MAT.iron);
    glowAt(x, y + 0.5, z, 55, 26);
  };
  chandelier(0, -14, 7.2, 2.2);
  chandelier(0, -24, 7.2, 2.2);
  chandelier(0, -34, 7.2, 2.2);
  chandelier(0, -60, 6.4, 1.6, 1);

  // ---- wall sconces
  const sconce = (x, y, z, dir) => {
    between(new THREE.Vector3(x, y - 0.5, z), new THREE.Vector3(x + dir * 0.45, y, z), 0.03, MAT.iron);
    cyl(0.09, 0.05, 0.1, MAT.iron, x + dir * 0.45, y + 0.03, z, 8);
    candle(x + dir * 0.45, y + 0.08, z, 0.26);
  };
  for (const sx of [-1, 1]) for (const z of [-17, -27, -57]) sconce(sx * 38.8, 3.4, z, -sx);
  sconce(-4.4, 3.6, -39.8, 1); sconce(4.4, 3.6, -39.8, -1);
  sconce(-2.3, 2.6, -2.5, 0.001); sconce(2.3, 2.6, -2.5, -0.001); // the gatehouse passage

  // ---- standing candelabra flanking the aisle
  const candelabrum = (x, z) => {
    cyl(0.04, 0.06, 1.7, MAT.iron, x, 0.85, z, 8);
    cyl(0.3, 0.36, 0.08, MAT.iron, x, 0.04, z, 10);
    cyl(0.035, 0.035, 0.8, MAT.iron, x, 1.72, z, 8).rotation.z = Math.PI / 2;
    for (const dx of [-0.38, 0, 0.38]) candle(x + dx, dx === 0 ? 1.78 : 1.7, z, 0.3);
  };
  for (const sx of [-1, 1]) for (const z of [-20, -28]) candelabrum(sx * 5.5, z);

  // ---- long feast tables with benches and ware
  const longTable = (x, z0, z1) => {
    const len = z1 - z0, zc = (z0 + z1) / 2;
    box(1.6, 0.13, len, MAT.wood, x, 0.92, zc);
    for (let z = z0 + 1; z < z1; z += 4.2) for (const dx of [-0.62, 0.62]) box(0.16, 0.86, 0.16, MAT.woodDark, x + dx, 0.43, z);
    for (const dx of [-1.35, 1.35]) {
      box(0.5, 0.09, len - 0.6, MAT.wood, x + dx, 0.52, zc);
      for (let z = z0 + 1.4; z < z1; z += 4.2) for (const dz of [-0.18, 0.18]) box(0.12, 0.48, 0.12, MAT.woodDark, x + dx, 0.24, z + dz);
    }
    for (let z = z0 + 1.2; z < z1; z += 1.9) {
      const side = Math.round(z * 10) % 2 ? -0.42 : 0.42;
      cyl(0.17, 0.13, 0.035, MAT.steel, x + side, 1.0, z, 12);
      if (Math.round(z * 7) % 3 === 0) cyl(0.045, 0.06, 0.13, MAT.gold, x - side, 1.05, z + 0.5, 8);
      if (Math.round(z * 5) % 4 === 0) box(0.34, 0.03, 0.24, MAT.wood, x - side * 0.6, 0.995, z + 0.95);
    }
    for (let z = z0 + 3; z < z1; z += 6) { // candlesticks down the middle
      cyl(0.05, 0.09, 0.08, MAT.steel, x, 1.02, z, 8);
      candle(x, 1.06, z, 0.26);
    }
  };
  longTable(-13.5, -30, -12);
  longTable(13.5, -30, -12);

  // ---- the hearth, the throne and the high table on the dais
  box(4.6, 0.14, 1.8, MAT.stoneDark, 0, 1.7, -39.5); // hearth slab
  for (const sx of [-1, 1]) box(0.75, 3.3, 0.55, MAT.stone, sx * 1.95, 1.62 + 1.65, -39.8);
  box(4.7, 0.4, 0.65, MAT.woodDark, 0, 1.62 + 3.35, -39.8); // mantel beam
  box(4.7, 0.18, 0.5, MAT.stone, 0, 1.62 + 3.05, -39.85);
  box(3.2, 2.6, 0.12, MAT.soot, 0, 1.62 + 1.3, -39.98); // the dark throat
  for (const [lx, lz, ry] of [[-0.4, -39.8, 0.3], [0.3, -39.85, -0.2], [0, -39.7, 0.7]]) {
    const log = cyl(0.09, 0.11, 1.5, MAT.woodDark, lx, 1.85, lz, 7);
    log.rotation.set(Math.PI / 2, 0, ry);
  }
  flameAt(-1.15, 1.95, -39.85, 0.8);
  flameAt(1.15, 1.95, -39.85, 0.9);
  glowAt(0, 2.8, -37.9, 30, 20, '#ff8a3c');
  // cloth of estate over the throne
  for (const sx of [-1, 1]) cyl(0.05, 0.05, 3.6, MAT.woodDark, sx * 1.7, 1.62 + 1.8, -40.1, 8);
  box(3.6, 0.12, 1.7, MAT.red, 0, 1.62 + 3.65, -39.85);
  box(3.6, 0.5, 0.08, MAT.red, 0, 1.62 + 3.35, -39.02);
  // the throne itself
  const chair = (x, z, ry, w = 1.5, backH = 3.0, cushion = MAT.red, y = 0) => {
    const p = new THREE.Group();
    p.position.set(x, y, z); p.rotation.y = ry;
    g.add(p);
    box(w, 0.16, 1.25, MAT.woodDark, 0, 0.62, 0, 0, p);
    box(w - 0.2, 0.15, 1.05, cushion, 0, 0.76, 0.02, 0, p);
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) box(0.14, 0.62, 0.14, MAT.woodDark, sx * (w / 2 - 0.12), 0.31, sz * 0.5, 0, p);
    box(w + 0.1, backH, 0.18, MAT.woodDark, 0, 0.7 + backH / 2, -0.58, 0, p);
    box(w - 0.3, backH - 0.5, 0.08, cushion, 0, 0.85 + (backH - 0.5) / 2, -0.47, 0, p);
    for (const sx of [-1, 1]) box(0.2, 0.55, 1.15, MAT.woodDark, sx * (w / 2 + 0.05), 1.0, 0, 0, p);
    return p;
  };
  chair(0, -39.0, 0, 1.5, 3.0, MAT.red, 1.62);
  box(1.3, 0.3, 0.65, MAT.woodDark, 0, 1.62 + 0.15, -37.9); // footstool
  box(1.1, 0.12, 0.5, MAT.red, 0, 1.62 + 0.34, -37.9);
  // high table across the dais front, with the king's trencher and candles
  box(9, 0.14, 1.5, MAT.wood, 0, 1.62 + 0.98, -37.55);
  for (const sx of [-1, 1]) box(0.18, 0.95, 1.2, MAT.woodDark, sx * 4.1, 1.62 + 0.47, -37.55);
  chair(-3.1, -38.7, 0, 1.1, 1.7, MAT.blue, 1.62);
  chair(3.1, -38.7, 0, 1.1, 1.7, MAT.blue, 1.62);
  for (const dx of [-1.6, 0, 1.6]) {
    cyl(0.2, 0.15, 0.04, MAT.gold, dx, 1.62 + 1.07, -37.55, 12);
    cyl(0.05, 0.065, 0.14, MAT.gold, dx + 0.35, 1.62 + 1.12, -37.55, 8);
  }
  candle(-3.4, 1.62 + 1.05, -37.55, 0.34); candle(3.4, 1.62 + 1.05, -37.55, 0.34);
  candle(-3.55, 1.62 + 1.05, -37.55, 0.26); candle(3.55, 1.62 + 1.05, -37.55, 0.26);
  glowAt(0, 4.6, -38.2, 26, 15);

  // ---- barrels and spear racks by the doors
  const barrel = (x, z, y = 0) => {
    const pts = [[0.01, 0], [0.33, 0], [0.42, 0.45], [0.33, 0.9], [0.01, 0.9]].map(([a, b]) => new THREE.Vector2(a, b));
    const o = new THREE.Mesh(new THREE.LatheGeometry(pts, 12), MAT.wood);
    o.position.set(x, y, z);
    o.castShadow = o.receiveShadow = true;
    g.add(o);
    for (const by of [0.16, 0.74]) {
      const band = new THREE.Mesh(new THREE.TorusGeometry(by < 0.4 ? 0.37 : 0.36, 0.025, 6, 16), MAT.iron);
      band.rotation.x = Math.PI / 2;
      band.position.set(x, y + by, z);
      g.add(band);
    }
  };
  barrel(-36.5, -8.5); barrel(-35.4, -9.3); barrel(36.5, -8.5); barrel(37.4, -9.2);
  barrel(-37, -72); barrel(-35.8, -72.8); barrel(-36.4, -71);
  const spears = (x, z) => {
    for (let i = 0; i < 5; i++) {
      const s = cyl(0.025, 0.03, 3.4, MAT.wood, x + (i % 3 - 1) * 0.22, 1.65, z + Math.floor(i / 3) * 0.22, 7);
      s.rotation.z = (i % 3 - 1) * 0.05;
      const tip = new THREE.Mesh(new THREE.ConeGeometry(0.05, 0.34, 8), MAT.steel);
      tip.position.set(x + (i % 3 - 1) * 0.31, 3.5, z + Math.floor(i / 3) * 0.22);
      tip.castShadow = true;
      g.add(tip);
    }
  };
  spears(-5.2, -7); spears(5.2, -7);

  // ---- the solar behind the hearth: the king's bedchamber
  const bed = new THREE.Group();
  bed.position.set(-8, 0, -68);
  g.add(bed);
  box(2.5, 0.45, 3.5, MAT.woodDark, 0, 0.35, 0, 0, bed);
  box(2.3, 0.38, 3.3, MAT.cream, 0, 0.75, 0, 0, bed);
  box(2.34, 0.14, 2.1, MAT.blue, 0, 0.97, 0.42, 0, bed);
  box(2.5, 1.9, 0.14, MAT.woodDark, 0, 1.25, -1.72, 0, bed);
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) cyl(0.07, 0.07, 3.1, MAT.woodDark, sx * 1.18, 1.55, sz * 1.68, 8, bed);
  box(2.6, 0.1, 3.6, MAT.red, 0, 3.08, 0, 0, bed);
  box(2.6, 0.55, 0.06, MAT.red, 0, 2.78, 1.78, 0, bed);
  for (const sx of [-1, 1]) box(0.06, 0.55, 3.6, MAT.red, sx * 1.28, 2.78, 0, 0, bed);
  for (const px of [-0.55, 0.55]) {
    const pil = new THREE.Mesh(new THREE.SphereGeometry(0.42, 12, 9), MAT.cream);
    pil.scale.set(1.15, 0.42, 0.75);
    pil.position.set(px, 1.0, -1.25);
    pil.castShadow = pil.receiveShadow = true;
    bed.add(pil);
  }
  // bedside table with a candle
  box(0.9, 0.08, 0.7, MAT.wood, -5.9, 0.72, -69.2);
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) box(0.09, 0.7, 0.09, MAT.woodDark, -5.9 + sx * 0.34, 0.35, -69.2 + sz * 0.24);
  candle(-5.9, 0.76, -69.2, 0.3);
  // armchair and footstool by the bed
  chair(-14, -61, Math.PI * 0.78, 1.15, 1.9, MAT.blue);
  box(0.9, 0.32, 0.55, MAT.woodDark, -13.2, 0.16, -60.1, Math.PI * 0.78);
  // the altar against the back wall
  box(3.4, 1.1, 1.2, MAT.stone, 12, 0.55, -72.6);
  box(3.05, 0.95, 0.07, MAT.red, 12, 0.58, -71.96);
  box(3.05, 0.18, 0.09, MAT.gold, 12, 0.98, -71.95);
  box(3.5, 0.09, 1.35, MAT.cream, 12, 1.15, -72.6);
  box(0.09, 1.15, 0.09, MAT.gold, 12, 1.72, -72.95);
  box(0.62, 0.09, 0.09, MAT.gold, 12, 1.92, -72.95);
  cyl(0.05, 0.07, 0.5, MAT.steel, 10.7, 1.42, -72.2, 8); candle(10.7, 1.67, -72.2, 0.34);
  cyl(0.05, 0.07, 0.5, MAT.steel, 13.3, 1.42, -72.2, 8); candle(13.3, 1.67, -72.2, 0.34);
  glowAt(12, 2.6, -71.2, 16, 12);
  // a lectern with an open book
  cyl(0.06, 0.09, 1.35, MAT.woodDark, 9.3, 0.68, -70.2, 8);
  const lect = box(0.85, 0.06, 0.6, MAT.woodDark, 9.3, 1.42, -70.2);
  lect.rotation.x = -0.5;
  for (const sx of [-1, 1]) {
    const page = box(0.36, 0.03, 0.5, MAT.paper, 9.3 + sx * 0.18, 1.5, -70.05);
    page.rotation.set(-0.5, 0, sx * 0.16);
  }
  // writing desk, papers and books
  box(2.3, 0.1, 1.15, MAT.wood, 6, 0.78, -52);
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) box(0.11, 0.74, 0.11, MAT.woodDark, 6 + sx * 1.0, 0.37, -52 + sz * 0.45);
  box(0.62, 0.025, 0.45, MAT.paper, 5.7, 0.845, -52.1, 0.2);
  box(0.55, 0.025, 0.4, MAT.paper, 6.05, 0.85, -51.85, -0.3);
  cyl(0.05, 0.06, 0.09, MAT.iron, 6.45, 0.87, -52.3, 8);
  for (const [bx, bz, col] of [[5.2, -51.7, MAT.red], [5.2, -52.05, MAT.blue], [5.2, -51.85, MAT.leather]]) box(0.42, 0.09, 0.3, col, bx, 0.87, bz, bx * 0.1);
  candle(6.6, 0.83, -51.8, 0.28);
  box(0.55, 0.5, 0.55, MAT.woodDark, 6, 0.25, -50.9); // stool
  // wardrobes and coffer row along the back wall
  for (const wx of [-18, -21.6]) {
    box(3.1, 3.5, 1.0, MAT.woodDark, wx, 1.75, -75.2);
    box(3.3, 0.22, 1.15, MAT.wood, wx, 3.6, -75.2);
    box(0.06, 3.1, 0.05, MAT.iron, wx, 1.75, -74.68);
    for (const sx of [-1, 1]) cyl(0.035, 0.035, 0.3, MAT.iron, wx + sx * 0.28, 1.8, -74.62, 8).rotation.x = Math.PI / 2;
  }
  const chest = (x, z, ry = 0) => {
    const p = new THREE.Group();
    p.position.set(x, 0, z); p.rotation.y = ry;
    g.add(p);
    box(1.7, 0.55, 0.95, MAT.wood, 0, 0.28, 0, 0, p);
    const lid = cyl(0.5, 0.5, 1.7, MAT.wood, 0, 0.56, 0, 12, p);
    lid.rotation.z = Math.PI / 2; lid.scale.x = 0.55; // squashed in local x, which the turn makes world up
    for (const sx of [-1, 1]) box(0.09, 0.62, 1.0, MAT.iron, sx * 0.55, 0.3, 0, 0, p);
    box(0.22, 0.3, 0.06, MAT.gold, 0, 0.42, 0.5, 0, p);
  };
  chest(-4, -74.6); chest(-1.6, -74.6); chest(0.8, -74.6); chest(24, -74.8); chest(-30, -74.8);
  for (const [sx, sz] of [[-33, -66], [-31.8, -67.4], [-32.6, -64.8]]) { // grain sacks
    const s = new THREE.Mesh(new THREE.SphereGeometry(0.62, 10, 8), MAT.sack);
    s.scale.set(1, 0.78, 1);
    s.position.set(sx, 0.42, sz);
    s.castShadow = s.receiveShadow = true;
    g.add(s);
  }

  // ---- braziers where the guard stands: the winch platform, stair head, tower tops
  const brazier = (x, y, z, size = 0.55) => {
    cyl(0.045, 0.07, 1.25, MAT.iron, x, y + 0.62, z, 8);
    cyl(0.4, 0.16, 0.28, MAT.iron, x, y + 1.32, z, 10);
    cyl(0.34, 0.3, 0.1, MAT.soot, x, y + 1.47, z, 10);
    flameAt(x, y + 1.5, z, size);
  };
  brazier(20, 13, 82); brazier(28, 13, 88);
  brazier(38.5, 13, 81.8, 0.42);
  brazier(-10.5, 24, 88, 0.6); brazier(10.5, 24, 88, 0.6);
  brazier(-85, 21, 85, 0.6); brazier(85, 21, 85, 0.6);
  flameAt(80, 2.35, 30.55, 0.16); flameAt(90, 2.35, 29.45, 0.16); // the postern passage
  cyl(0.03, 0.03, 0.7, MAT.iron, 80, 2.15, 30.6, 6).rotation.x = 0.5;
  cyl(0.03, 0.03, 0.7, MAT.iron, 90, 2.15, 29.4, 6).rotation.x = -0.5;

  let t = 0;
  return {
    update(dt, camera) {
      t += dt;
      for (const L of lights) {
        const w = out(L.x, L.y, L.z);
        const d = camera ? Math.hypot(camera.position.x - w.x, camera.position.z - w.z) : 0;
        L.l.visible = d < 75;
        if (L.l.visible) L.l.intensity = L.base * (0.9 + 0.1 * Math.sin(t * 11 + L.seed) + 0.05 * Math.sin(t * 23 + L.seed * 2.1));
      }
    },
  };
}
