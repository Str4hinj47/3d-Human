import * as THREE from 'three';
import { clone } from 'three/addons/utils/SkeletonUtils.js';
import { Steed } from './steed.js';

// The king's carts on the road: a fast chariot with the toll in a chest, and a slow cage with prisoners. A horse draws them along
// a list of points. They stop for good when the driver is dead or somebody gets in front of the horse.

const HITCH = 2.55; // metres from the axle to the middle of the horse
const DECK = 0.72;
const { damp } = THREE.MathUtils;
const _v = new THREE.Vector3();

/** A second horse from the same file, bay instead of grey. To be made before the file's own scene is used. */
export function bay(gltf, materials) {
  const scene = clone(gltf.scene);
  scene.traverse((o) => {
    if (o.isMesh && o.material.name === 'coat') o.material = o.material.clone();
  });
  const steed = new Steed({ scene, animations: gltf.animations }, materials);
  steed.coat.color.set('#6b4128');
  return steed;
}

export function chest(king) {
  const g = new THREE.Group();
  const lid = king.things.lid.clone();
  lid.position.set(0, 0.42, -0.3);
  g.add(king.things.chest.clone(), lid);
  g.lid = lid;
  g.open = 0; // 0 shut, 1 open
  g.swing = (dt) => {
    lid.rotation.x = damp(lid.rotation.x, -1.75 * g.open, 5, dt);
  };
  return g;
}

export class Cart {
  constructor(scene, king, steed) {
    this.steed = steed;
    this.object = new THREE.Group();
    this.bodies = { chariot: king.things.chariot.clone(), cage: king.things.cage.clone() };
    this.wheels = [-0.86, 0.86].map((x) => {
      const w = king.things.wheel.clone();
      w.position.set(x, 0.62, 0);
      return w;
    });
    this.chest = chest(king);
    this.chest.position.set(0, DECK, -0.85);
    this.chest.scale.setScalar(0.85);
    this.chest.rotation.y = Math.PI;
    this.object.add(...Object.values(this.bodies), ...this.wheels, this.chest);
    scene.add(this.object, steed.object);
    this.hide();
  }

  hide() {
    this.object.visible = this.steed.object.visible = false;
    this.route = null;
  }
  get there() {
    return this.object.visible;
  }
  get position() {
    return this.object.position;
  }

  /** `route`: points { x, z }; it starts at the first. */
  set(kind, route, pace, height) {
    this.kind = kind;
    this.route = route;
    this.pace = pace;
    this.leg = 1;
    this.stopped = this.arrived = false;
    this.object.visible = this.steed.object.visible = true;
    for (const [name, b] of Object.entries(this.bodies)) b.visible = name === kind;
    this.chest.visible = kind === 'chariot';
    this.chest.open = this.chest.lid.rotation.x = 0;
    const [a, b] = route;
    this.heading = Math.atan2(b.x - a.x, b.z - a.z);
    this.steed.place(a.x + Math.sin(this.heading) * HITCH, a.z + Math.cos(this.heading) * HITCH, this.heading, height);
    this.position.set(a.x, height(a.x, a.z), a.z);
    this.follow(0, height);
  }

  /** A place on the deck in the world. */
  on([x, z], out = new THREE.Vector3()) {
    return this.object.localToWorld(out.set(x, DECK, z));
  }
  /** The ground for a man who stands on it: he goes where it goes. */
  deck(s) {
    this.on(s.seat, _v);
    const { x, y, z } = _v;
    return { collide: (p) => ((p.x = x), (p.z = z), (p.y = y)), height: () => y };
  }

  /** Who stands in the horse's way? */
  blockedBy(p) {
    const { position: q, heading } = this.steed;
    const dx = p.x - q.x;
    const dz = p.z - q.z;
    const along = dx * Math.sin(heading) + dz * Math.cos(heading);
    return along > 0 && along < 8 && Math.abs(dx * Math.cos(heading) - dz * Math.sin(heading)) < 2.4;
  }

  update(dt, world, waits) {
    if (!this.there) return;
    const { steed, route } = this;
    let to = route[Math.min(this.leg, route.length - 1)];
    while (this.leg < route.length && Math.hypot(to.x - steed.position.x, to.z - steed.position.z) < 6) to = route[Math.min(++this.leg, route.length - 1)];
    if (this.leg >= route.length) this.arrived = true;
    const go = !this.stopped && !this.arrived && !waits;
    steed.drive(Math.atan2(to.x - steed.position.x, to.z - steed.position.z), go ? this.pace : 0, dt, world);
    this.follow(dt, world.height);
    steed.object.updateMatrixWorld(true);
    steed.reins(null, 0);
    this.chest.swing(dt);
  }

  follow(dt, height) {
    const p = this.position;
    const q = this.steed.position;
    const dx = q.x - p.x;
    const dz = q.z - p.z;
    const d = Math.hypot(dx, dz) || 1;
    this.heading = Math.atan2(dx, dz);
    const gone = d - HITCH;
    p.x += (dx / d) * gone;
    p.z += (dz / d) * gone;
    const y = height(p.x, p.z);
    p.y = dt ? damp(p.y, y, 14, dt) : y;
    this.object.rotation.set(-Math.atan2(q.y - p.y, HITCH), this.heading, 0, 'YXZ');
    for (const w of this.wheels) w.rotation.x += gone / 0.62;
    this.object.updateMatrixWorld(true);
  }

  /** Pushes a man out of the cart and the horse. */
  keepOut(p, radius) {
    if (!this.there || Math.hypot(p.x - this.position.x, p.z - this.position.z) > 7) return;
    this.steed.keepOut(p, radius);
    const s = Math.sin(this.heading);
    const c = Math.cos(this.heading);
    const dx = p.x - this.position.x;
    const dz = p.z - this.position.z;
    const x = dx * c - dz * s;
    const z = dx * s + dz * c;
    const hx = 0.98 + radius;
    const hz = 1.25 + radius;
    if (Math.abs(x) >= hx || Math.abs(z) >= hz) return;
    let [nx, nz] = [x, z];
    if (hx - Math.abs(x) < hz - Math.abs(z)) nx = Math.sign(x || 1) * hx;
    else nz = Math.sign(z || 1) * hz;
    p.x = this.position.x + nx * c + nz * s;
    p.z = this.position.z - nx * s + nz * c;
  }
}

/** A way along the roads: `parts` are [road, from, to], each point the one of that road closest to it; every `step` metres a point. */
export function route(roads, parts) {
  const out = [];
  for (const [n, from, to] of parts) {
    const road = roads[n];
    const near = ([x, z]) => road.reduce((best, p, i) => (Math.hypot(p[0] - x, p[1] - z) < Math.hypot(road[best][0] - x, road[best][1] - z) ? i : best), 0);
    const a = near(from);
    const b = near(to);
    for (let i = a; ; i += Math.sign(b - a)) {
      const p = { x: road[i][0], z: road[i][1] };
      const last = out.at(-1);
      if (!last || Math.hypot(last.x - p.x, last.z - p.z) > 3) out.push(p);
      if (i === b) break;
    }
  }
  return out;
}
