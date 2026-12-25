import * as THREE from 'three';
import { hairy, measure } from './look.js';

// The player's horse: its gaits, how it gallops, turns, jumps and comes when called. Who sits on it is in rider.js.

const { clamp, damp, lerp } = THREE.MathUtils;
const SCALE = 1.08; // the model is a small horse for a man in mail
const FRONT = 0.72; // metres from the middle to the shoulders and to the hips
const REAR = -0.62;
const GIRTH = 0.4; // radius of the two circles it bumps into things with
const PACE = { walk: 1.8, canter: 6.6, gallop: 13 };
const LEAP = 0.8; // how fast the jump is played
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();

export class Steed {
  constructor(gltf, materials) {
    this.object = new THREE.Group();
    this.tilt = new THREE.Group(); // lies on the slope and leans into turns
    this.body = gltf.scene;
    this.body.scale.setScalar(SCALE);
    this.object.add(this.tilt.add(this.body));
    this.bones = {};
    this.object.updateMatrixWorld(true);
    this.body.traverse((o) => {
      if (o.userData.steed) this.data = JSON.parse(o.userData.steed);
      if (o.isBone) this.bones[o.name] = o;
      if (!o.isMesh) return;
      o.frustumCulled = false;
      o.castShadow = o.receiveShadow = true;
      measure(o);
      const own = materials[o.material.name];
      if (own) o.material = own;
      if (o.material.name === 'coat') this.coat = hairy(o.material);
      if (o.material.name === 'cloth') this.cloth = o;
      if (o.material.name === 'fringe') this.fringe = o;
    });
    // no bone is turned in the rest pose, so a point on the horse is a plain offset from any of them
    this.body.updateMatrixWorld(true);
    this.rest = {};
    for (const [name, bone] of Object.entries(this.bones)) this.rest[name] = this.body.worldToLocal(bone.getWorldPosition(new THREE.Vector3()));

    this.mixer = new THREE.AnimationMixer(this.body);
    this.gaits = {};
    for (const clip of gltf.animations) {
      const action = this.mixer.clipAction(clip);
      action.play();
      action.paused = true; // all times are set by hand
      this.gaits[clip.name] = { ...this.data.gaits[clip.name], action, length: clip.duration, weight: clip.name === 'idle' ? 1 : 0 };
      action.setEffectiveWeight(this.gaits[clip.name].weight);
    }
    const { bones: b } = this;
    const at = (z) => ({ position: new THREE.Vector3(), z });
    /** Its two ends, for the shadows under feet and body. */
    this.ends = [
      { ...at(FRONT), feet: [b.frontToeL, b.frontToeR], hips: b.chest },
      { ...at(REAR), feet: [b.rearToeL, b.rearToeR], hips: b.hips },
    ];
    this.hooves = [b.frontToeL, b.frontToeR, b.rearToeL, b.rearToeR];
    this.velocity = new THREE.Vector3();
    this.reins = this.makeReins(materials.rein);
    this.place(0, 0, 0, () => 0);
  }

  /** Changes the cloth on its back. */
  wear({ cloth, fringe }) {
    this.cloth.material = cloth;
    this.fringe.material = fringe;
  }

  get position() {
    return this.object.position;
  }

  place(x, z, heading, height) {
    this.position.set(x, height(x, z), z);
    this.heading = heading;
    this.speed = this.stride = this.turning = 0;
    this.wind = 100; // fresh-winded, until hard galloping takes it (see drive)
    this.pitch = this.roll = 0;
    this.gait = 'idle';
    this.leap = null;
    this.called = false;
    this.settle(0, height);
    this.object.updateMatrixWorld(true);
  }

  /** World position of a point on the horse at rest, carried along by `bone`. */
  at([x, y, z], bone, out) {
    const r = this.rest[bone];
    return this.bones[bone].localToWorld(out.set(x - r.x, y - r.y, z - r.z));
  }

  jump() {
    if (this.leap !== null || this.speed < 3) return false;
    this.leap = 0;
    return true;
  }
  get flying() {
    return this.leap !== null && this.leap > 0.15 && this.leap < 0.85;
  }

  /** `way`: where to go, `pace`: 0 to 1; below 0.45 it walks, above 0.7 it gallops. */
  drive(way, pace, dt, world) {
    const off = pace ? wrap(way - this.heading) : 0;
    let want = !pace ? 0 : pace < 0.45 ? PACE.walk : pace < 0.7 ? PACE.canter : PACE.gallop;
    if (Math.abs(off) > 0.5) want *= lerp(1, 0.25, clamp((Math.abs(off) - 0.5) / 1.4, 0, 1)); // slows down for a sharp turn
    const p = this.position;
    const sin = Math.sin(this.heading);
    const cos = Math.cos(this.heading);
    const climb = (world.height(p.x + sin * 2, p.z + cos * 2) - world.height(p.x, p.z)) / 2;
    want *= clamp(1 - Math.max(0, climb - 0.12) * 1.5, 0.3, 1);
    want *= this.shoeMul ?? 1; // new shoes from the smithy
    // wind: a long gallop blows the horse and pace falls away; walking, standing or a night in a stall brings it back
    this.wind = clamp(this.wind ?? 100, 0, 100);
    if (this.speed > 9.5) this.wind = Math.max(0, this.wind - 4.2 * dt);
    else if (this.speed > 5.5) this.wind = Math.max(0, this.wind - 1.1 * dt);
    else if (this.speed > 2.5) this.wind = Math.min(100, this.wind + 1.6 * dt);
    else this.wind = Math.min(100, this.wind + 7 * dt);
    want *= 0.82 + 0.18 * (this.wind / 100);
    if (this.leap !== null) want = Math.max(want, 7);
    this.speed += clamp(want - this.speed, -(pace ? 7 : 9) * dt, 4.6 * dt);

    const most = this.leap !== null ? 0.4 : lerp(2.5, 1.05, clamp(this.speed / PACE.gallop, 0, 1));
    this.turning = damp(this.turning, clamp(off * 3.5, -most, most), 8, dt);
    this.heading += this.turning * dt;

    // short steps, so it cannot jump through a trunk at a gallop
    const steps = Math.max(1, Math.ceil((this.speed * dt) / 0.12));
    const from = { x: p.x, z: p.z };
    for (let i = 0; i < steps; i++) {
      p.x += (Math.sin(this.heading) * this.speed * dt) / steps;
      p.z += (Math.cos(this.heading) * this.speed * dt) / steps;
      for (const end of [FRONT, REAR]) {
        _a.set(p.x + Math.sin(this.heading) * end, p.y, p.z + Math.cos(this.heading) * end);
        _b.copy(_a);
        world.collide(_a, GIRTH, this.flying);
        p.x += _a.x - _b.x;
        p.z += _a.z - _b.z;
      }
    }
    if (dt > 0) {
      const gone = ((p.x - from.x) * Math.sin(this.heading) + (p.z - from.z) * Math.cos(this.heading)) / dt;
      if (gone < this.speed - 0.5) this.speed = Math.max(0, gone, this.speed - 30 * dt);
    }
    this.velocity.set(Math.sin(this.heading) * this.speed, 0, Math.cos(this.heading) * this.speed);
    this.settle(dt, world.height);
    this.move(dt, world);
  }

  /** Comes to its master, who may be far away. Returns false once it is there. */
  come(to, dt, world, hidden) {
    const d = Math.hypot(to.x - this.position.x, to.z - this.position.z);
    this.stuck = this.speed < 0.7 && d > 4 ? (this.stuck ?? 0) + dt : 0;
    if (this.called && (d > 70 || this.stuck > 2)) {
      const spot = hidden(d > 70 ? 38 : 16);
      this.place(spot.x, spot.z, Math.atan2(to.x - spot.x, to.z - spot.z), world.height);
      this.called = true;
      this.stuck = 0;
    }
    if (d < 2.5) this.called = false;
    this.drive(Math.atan2(to.x - this.position.x, to.z - this.position.z), !this.called ? 0 : d > 22 ? 1 : d > 7 ? 0.6 : 0.4, dt, world);
  }

  /** Pushes a man out of the horse. */
  keepOut(p, radius) {
    for (const end of [FRONT, 0, REAR]) {
      const dx = p.x - this.position.x - Math.sin(this.heading) * end;
      const dz = p.z - this.position.z - Math.cos(this.heading) * end;
      const d = Math.hypot(dx, dz);
      const r = GIRTH + radius - 0.08;
      if (d >= r || d < 1e-4) continue;
      p.x += (dx / d) * (r - d);
      p.z += (dz / d) * (r - d);
    }
  }

  /** Lies on the ground under its front and hind feet. */
  settle(dt, height) {
    const p = this.position;
    const sin = Math.sin(this.heading);
    const cos = Math.cos(this.heading);
    const front = height(p.x + sin * FRONT, p.z + cos * FRONT);
    const rear = height(p.x + sin * REAR, p.z + cos * REAR);
    p.y = (front * -REAR + rear * FRONT) / (FRONT - REAR);
    const pitch = -Math.atan2(front - rear, FRONT - REAR);
    this.pitch = dt ? damp(this.pitch, pitch, 12, dt) : pitch;
    this.roll = damp(this.roll, clamp(-this.turning * this.speed * 0.022, -0.2, 0.2), 6, dt);
    this.object.rotation.y = this.heading;
    this.tilt.rotation.set(this.pitch, 0, this.roll);
    for (const end of this.ends) end.position.set(p.x + sin * end.z, end.z > 0 ? front : rear, p.z + cos * end.z);
  }

  move(dt, world) {
    const { gaits, speed } = this;
    const pace = Math.max(speed, Math.abs(this.turning) * 0.9); // steps round when it turns on the spot
    const up = { idle: [0.25, 'walk'], walk: [3.1, 'canter'], canter: [9.6, 'run'], run: [99] };
    const down = { idle: -1, walk: 0.15, canter: 2.5, run: 8.6 };
    if (pace > up[this.gait][0]) this.gait = up[this.gait][1];
    else if (pace < down[this.gait]) this.gait = { walk: 'idle', canter: 'walk', run: 'canter' }[this.gait];

    if (this.leap !== null) {
      this.leap += (dt * LEAP) / gaits.jump.length;
      if (this.leap >= 1) {
        this.leap = null;
        this.stride = 0;
        world.onLand?.(this);
      }
    }
    const now = this.leap !== null ? 'jump' : this.gait;
    let all = 0;
    for (const name in gaits) {
      const g = gaits[name];
      g.weight = damp(g.weight, name === now ? 1 : 0, name === 'jump' || now === 'jump' ? 22 : 9, dt);
      if (g.weight < 0.002) g.weight = 0;
      all += g.weight;
    }
    const gait = gaits[this.gait];
    if (gait.speed) {
      const before = this.stride;
      this.stride += (clamp(pace / (gait.speed * SCALE), 0.5, 1.5) * dt) / gait.length;
      if (this.leap === null) {
        gait.beats.forEach((beat, i) => {
          if (Math.floor(before - beat) !== Math.floor(this.stride - beat)) world.onHoof?.(this.hooves[i], this.speed, this.gait);
        });
      }
      this.stride %= 1;
    }
    let lift = 0;
    for (const name in gaits) {
      const g = gaits[name];
      const k = g.weight / all;
      if (name === 'idle') g.action.time = (g.action.time + dt) % g.length;
      else if (name === 'jump') g.action.time = (this.leap ?? 0.999) * g.length;
      else g.action.time = this.stride * g.length * 0.9999;
      g.action.setEffectiveWeight(k);
      lift += k * (name === 'jump' ? 0.05 : g.lift);
    }
    this.body.position.y = lift * SCALE;
    this.mixer.update(0);
  }

  /** Two leather reins from the bit past the neck to `hand`, or to the saddle when nobody holds them. */
  makeReins(material) {
    const N = 14;
    const SIDES = 5;
    const g = new THREE.BufferGeometry();
    const count = 2 * N * SIDES;
    const index = [];
    for (let r = 0; r < 2; r++) {
      for (let i = 0; i < N - 1; i++) {
        for (let k = 0; k < SIDES; k++) {
          const a = (r * N + i) * SIDES + k;
          const b = (r * N + i) * SIDES + ((k + 1) % SIDES);
          index.push(a, b, a + SIDES, b, b + SIDES, a + SIDES);
        }
      }
    }
    g.setIndex(index);
    for (const [name, size] of [['position', 3], ['normal', 3], ['uv', 2]]) g.setAttribute(name, new THREE.BufferAttribute(new Float32Array(count * size), size));
    const mesh = new THREE.Mesh(g, material);
    mesh.frustumCulled = false;
    mesh.castShadow = true;
    this.object.add(mesh);
    const curve = new THREE.CatmullRomCurve3([0, 1, 2, 3].map(() => new THREE.Vector3()), false, 'centripetal');
    const up = new THREE.Vector3(0, 1, 0);
    const side = new THREE.Vector3();
    const over = new THREE.Vector3();
    const along = new THREE.Vector3();
    const point = new THREE.Vector3();
    return (hand, held) => {
      const slack = 1 - held;
      for (let r = 0; r < 2; r++) {
        const s = r ? -1 : 1;
        const [a, b, c, d] = curve.points;
        this.at(this.data.bit[r], 'head', a);
        this.at([s * 0.2, 1.52 - slack * 0.1, 0.68], 'neck_01', b);
        this.at([s * (0.2 + slack * 0.05), 1.52 - slack * 0.04, 0.32], 'spine_05', c);
        this.at([s * 0.07, this.data.seat[1] + 0.17, 0.12], 'spine_04', d);
        if (hand) d.lerp(point.copy(hand), held);
        for (const p of curve.points) this.object.worldToLocal(p);
        for (let i = 0; i < N; i++) {
          curve.getPoint(i / (N - 1), point);
          curve.getTangent(i / (N - 1), along);
          side.crossVectors(along, up).normalize();
          over.crossVectors(side, along);
          for (let k = 0; k < SIDES; k++) {
            const t = (k / SIDES) * Math.PI * 2;
            const n = (r * N + i) * SIDES + k;
            const x = Math.cos(t);
            const y = Math.sin(t);
            g.attributes.normal.setXYZ(n, side.x * x + over.x * y, side.y * x + over.y * y, side.z * x + over.z * y);
            g.attributes.position.setXYZ(n, point.x + side.x * x * 0.0045 + over.x * y * 0.012, point.y + side.y * x * 0.0045 + over.y * y * 0.012, point.z + side.z * x * 0.0045 + over.z * y * 0.012);
            g.attributes.uv.setXY(n, k / SIDES / 8, i / 4);
          }
        }
      }
      for (const name of ['position', 'normal', 'uv']) g.attributes[name].needsUpdate = true;
    };
  }
}
