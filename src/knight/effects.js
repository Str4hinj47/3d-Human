import * as THREE from 'three';

// Sparks off steel, dust off the ground, and the streak behind a fast blade.

const SPARKS = 160;
const DUST = 60;
const TRAIL = 14; // points along a streak
const LINGER = 0.13;

const live = (n, size) => new THREE.BufferAttribute(new Float32Array(n * size), size).setUsage(THREE.DynamicDrawUsage);

export function createEffects(scene) {
  // sparks: short lines along their own flight
  const line = new THREE.BufferGeometry();
  line.setAttribute('position', live(SPARKS * 2, 3));
  line.setAttribute('color', live(SPARKS * 2, 3));
  const at = line.attributes.position.array;
  const colour = line.attributes.color.array;
  const lines = new THREE.LineSegments(line, new THREE.LineBasicMaterial({ vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false }));
  lines.frustumCulled = false;
  const sparks = Array.from({ length: SPARKS }, () => ({ p: new THREE.Vector3(), v: new THREE.Vector3(), life: 0, full: 1 }));
  let nextSpark = 0;
  let floor = 0;
  const flash = new THREE.PointLight('#ffc27a', 0, 4, 2);
  scene.add(lines, flash);

  const soft = document.createElement('canvas');
  soft.width = soft.height = 64;
  const g = soft.getContext('2d');
  const fall = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  fall.addColorStop(0, 'rgba(255,255,255,.7)');
  fall.addColorStop(0.5, 'rgba(255,255,255,.25)');
  fall.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = fall;
  g.fillRect(0, 0, 64, 64);
  const cloud = new THREE.CanvasTexture(soft);
  const dust = Array.from({ length: DUST }, () => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: cloud, color: '#b39f82', transparent: true, depthWrite: false, opacity: 0 }));
    s.visible = false;
    scene.add(s);
    return { s, v: new THREE.Vector3(), life: 0, full: 1, size: 1 };
  });
  let nextDust = 0;

  const streak = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    vertexShader: 'attribute float alpha; varying float a; void main() { a = alpha; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }',
    fragmentShader: 'varying float a; void main() { gl_FragColor = vec4( 0.86, 0.9, 0.95, a * a * 0.09 ); }',
  });
  const trails = new Map();
  function trailOf(fighter) {
    if (!trails.has(fighter)) {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', live(TRAIL * 2, 3));
      geometry.setAttribute('alpha', live(TRAIL * 2, 1));
      const index = [];
      for (let i = 0; i < TRAIL - 1; i++) index.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
      geometry.setIndex(index);
      const mesh = new THREE.Mesh(geometry, streak);
      mesh.frustumCulled = false;
      scene.add(mesh);
      trails.set(fighter, { mesh, points: [], ...geometry.attributes });
    }
    return trails.get(fighter);
  }

  return {
    sparks(where, n = 22, force = 1, ground = 0) {
      floor = ground + 0.01;
      for (let i = 0; i < n; i++) {
        const s = sparks[(nextSpark = (nextSpark + 1) % SPARKS)];
        s.p.copy(where);
        s.v.set(Math.random() - 0.5, Math.random() * 0.8 - 0.1, Math.random() - 0.5).normalize().multiplyScalar((1.5 + Math.random() * 4.5) * force);
        s.life = s.full = 0.12 + Math.random() * 0.3;
      }
      flash.position.copy(where);
      flash.intensity = 5 * force;
    },
    dust(where, n = 3, size = 0.5, spread = 0.5) {
      for (let i = 0; i < n; i++) {
        const d = dust[(nextDust = (nextDust + 1) % DUST)];
        d.s.visible = true;
        d.s.position.set(where.x + (Math.random() - 0.5) * spread, where.y + 0.06, where.z + (Math.random() - 0.5) * spread);
        d.s.material.rotation = Math.random() * 6.28;
        d.v.set((Math.random() - 0.5) * 0.9, 0.12 + Math.random() * 0.35, (Math.random() - 0.5) * 0.9);
        d.size = size * (0.6 + Math.random() * 0.7);
        d.life = d.full = 0.6 + Math.random() * 0.6;
      }
    },
    update(dt, fighters) {
      sparks.forEach((s, i) => {
        const o = i * 6;
        if (s.life <= 0) return at.fill(0, o, o + 6);
        s.life -= dt;
        s.v.y -= 9.8 * dt;
        s.p.addScaledVector(s.v, dt);
        if (s.p.y < floor) {
          s.p.y = floor;
          s.v.y *= -0.35;
        }
        at.set([s.p.x, s.p.y, s.p.z, s.p.x - s.v.x * 0.018, s.p.y - s.v.y * 0.018, s.p.z - s.v.z * 0.018], o);
        const k = Math.max(0, s.life / s.full);
        colour.set([4 * k, 2.4 * k * k, 0.9 * k * k, 1.2 * k, 0.4 * k, 0.05 * k], o);
      });
      line.attributes.position.needsUpdate = line.attributes.color.needsUpdate = true;
      flash.intensity *= Math.exp(-16 * dt);
      for (const d of dust) {
        d.life -= dt;
        d.s.visible = d.life > 0;
        if (!d.s.visible) continue;
        d.v.multiplyScalar(Math.exp(-2.5 * dt));
        d.s.position.addScaledVector(d.v, dt);
        const k = 1 - d.life / d.full;
        d.s.scale.setScalar(d.size * (0.5 + k * 1.3));
        d.s.material.opacity = 0.3 * (1 - k) * Math.min(1, k * 8);
      }
      for (const f of fighters) {
        const { mesh, points, position, alpha } = trailOf(f);
        for (const q of points) q.age += dt;
        if (dt > 0 && f.swing && f.frame > f.swing.hit[0] - 1.5 && f.frame < f.swing.hit[1] + 1) {
          points.unshift({ a: f.bladeAt(0.45, new THREE.Vector3()), b: f.bladeAt(1, new THREE.Vector3()), age: 0 });
        }
        while (points.length > TRAIL || points.at(-1)?.age > LINGER) points.pop();
        mesh.visible = points.length > 2;
        if (!mesh.visible) continue;
        for (let i = 0; i < TRAIL; i++) {
          const q = points[Math.min(i, points.length - 1)];
          q.a.toArray(position.array, i * 6);
          q.b.toArray(position.array, i * 6 + 3);
          const k = Math.max(0, 1 - q.age / LINGER);
          alpha.array[i * 2] = k * 0.2;
          alpha.array[i * 2 + 1] = k;
        }
        position.needsUpdate = alpha.needsUpdate = true;
      }
    },
  };
}
