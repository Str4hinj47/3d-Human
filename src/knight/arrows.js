import * as THREE from 'three';
import { ARROW, arrow } from './bow.js';

// Arrows in the air, and where they end up: in the ground, a tree, a shield or a man, or broken off a stone.

const MOST = 40;
export const GRAVITY = 9.8;
const V = () => new THREE.Vector3();
const [_a, _b, _c, _d, _e] = Array.from({ length: 5 }, V);
const AHEAD = new THREE.Vector3(0, 0, 1);

/** The direction in which an arrow at `speed` gets from `from` to `to`, by the low way. */
export function lob(from, to, speed, out) {
  const x = Math.hypot(to.x - from.x, to.z - from.z);
  const y = to.y - from.y;
  const v2 = speed * speed;
  const root = v2 * v2 - GRAVITY * (GRAVITY * x * x + 2 * y * v2);
  const angle = root > 0 && x > 0.01 ? Math.atan((v2 - Math.sqrt(root)) / (GRAVITY * x)) : root > 0 ? Math.sign(y) * 1.5 : Math.PI / 4;
  const k = Math.cos(angle) / (x || 1);
  return out.set((to.x - from.x) * k, Math.sin(angle), (to.z - from.z) * k);
}

/** Where the way from p to q comes within `r` of the bone from a to b: 0 to 1 along it, or nothing. */
function meets(p, q, a, b, r) {
  // both are short: a few steps are exact enough
  const n = Math.max(2, Math.ceil(p.distanceTo(q) / 0.04));
  for (let i = 0; i <= n; i++) {
    _e.lerpVectors(p, q, i / n);
    _c.subVectors(b, a);
    const k = Math.min(1, Math.max(0, _d.subVectors(_e, a).dot(_c) / _c.lengthSq()));
    if (_d.copy(a).addScaledVector(_c, k).distanceTo(_e) < r) return i / n;
  }
  return null;
}
const BODY = [['neck_02', 'head', 0.13, 'head'], ['pelvis', 'spine_05', 0.21, 'body'], ['thigh_l', 'calf_l', 0.1, 'leg'], ['thigh_r', 'calf_r', 0.1, 'leg'], ['calf_l', 'foot_l', 0.08, 'leg'], ['calf_r', 'foot_r', 0.08, 'leg']];

/** Does the way from p to q hit this man? Gives how far along it, the part and its bone. */
export function touches(f, p, q) {
  if (Math.hypot(f.position.x - q.x, f.position.z - q.z) > 1.6 + p.distanceTo(q)) return null;
  let best = null;
  for (const [from, to, r, part] of BODY) {
    _a.setFromMatrixPosition(f.bones[from].matrixWorld);
    _b.setFromMatrixPosition(f.bones[to].matrixWorld);
    if (part === 'head') _b.y += 0.1;
    const k = meets(p, q, _a, _b, r);
    if (k !== null && (!best || k < best.k)) best = { k, part, bone: f.bones[from === 'pelvis' ? 'spine_03' : from === 'neck_02' ? 'head' : from], a: _a.clone(), b: _b.clone() };
  }
  return best;
}

/** `world.solid(from, to)`: what stands in the way, as { point, kind: 'earth' | 'wood' | 'stone' } or null. */
export class Arrows {
  constructor(scene) {
    this.scene = scene;
    this.list = [];
    this.spare = [];
  }

  /** `side`: whose arrow it is; it goes past his own men. */
  loose(from, way, speed, damage, side) {
    const object = this.spare.pop() ?? arrow();
    this.scene.add(object);
    if (this.list.length >= MOST) this.drop(this.list[0]);
    const a = { object, state: 'air', p: from.clone(), v: way.clone().multiplyScalar(speed), damage, speed, side, t: 0, spin: V() };
    this.list.push(a);
    this.lay(a);
    return a;
  }

  /** Point at `p`, along its flight. */
  lay({ object, p, v }) {
    object.quaternion.setFromUnitVectors(AHEAD, _a.copy(v).normalize());
    object.position.copy(p).addScaledVector(_a, -ARROW);
  }

  drop(a) {
    a.object.removeFromParent();
    this.spare.push(a.object);
    this.list.splice(this.list.indexOf(a), 1);
  }
  /** Without `man`: all of them. */
  clear(man) {
    for (const a of [...this.list]) if (!man || a.man === man) this.drop(a);
  }

  /** Leaves usable arrows on the ground around `at` — what spills from a dead archer's quiver. */
  spill(at, height, n = 8) {
    let placed = 0;
    for (let i = 0; i < n; i++) {
      while (this.list.length >= MOST) this.drop(this.list[0]);
      const object = this.spare.pop() ?? arrow();
      this.scene.add(object);
      const around = i * 2.399 + Math.random() * 0.6; // a golden-angle scatter, so they do not lie in a ring
      const radius = 0.25 + 0.6 * Math.sqrt((i + 0.5) / n);
      const tail = new THREE.Vector3(at.x + Math.cos(around) * radius, 0, at.z + Math.sin(around) * radius);
      const yaw = Math.random() * Math.PI * 2;
      const tip = tail.clone().add(_a.set(Math.sin(yaw), 0, Math.cos(yaw)).multiplyScalar(ARROW));
      tail.y = height(tail.x, tail.z, at.y) + 0.03;
      tip.y = height(tip.x, tip.z, at.y) + 0.03;
      const v = tip.sub(tail).normalize();
      object.position.copy(tail);
      object.quaternion.setFromUnitVectors(AHEAD, v);
      object.updateMatrixWorld(true);
      this.list.push({ object, state: 'still', p: tail.clone().addScaledVector(v, ARROW), v, damage: 0, speed: 0, side: undefined, t: 0, spin: V(), loot: true });
      placed++;
    }
    return placed;
  }

  /** Those he can reach; takes them. */
  gather(who, up) {
    let n = 0;
    for (const a of [...this.list]) {
      if (a.state !== 'still' || (a.man && !a.man.dead)) continue;
      a.object.getWorldPosition(_a);
      const h = _a.y - who.y;
      if (Math.hypot(_a.x - who.x, _a.z - who.z) > up.reach || h > up.high || h < -1) continue;
      this.drop(a);
      if (++n >= up.most) break;
    }
    return n;
  }

  /** `men`: who can be hit. `on.hit(man, part, arrow, way)` tells whether it stays in the shield or the body; `on.land(kind, point)`. */
  update(dt, world, men, on) {
    for (const a of [...this.list]) {
      if (a.state === 'air') {
        a.t += dt;
        const from = _p.copy(a.p);
        a.v.y -= GRAVITY * dt;
        a.p.addScaledVector(a.v, dt);
        let hit = null;
        for (const f of men) {
          if (a.side && f.side === a.side) continue;
          const h = touches(f, from, a.p);
          if (h && (!hit || h.k < hit.k)) hit = { ...h, f };
        }
        const stop = world.solid(from, hit ? _q.lerpVectors(from, a.p, hit.k) : a.p);
        if (stop) {
          a.p.copy(stop.point);
          on.land(stop.kind, stop.point, a);
          if (stop.kind === 'stone') {
            // off the stone it goes, end over end
            a.state = 'fall';
            a.v.multiplyScalar(-0.1);
            a.v.x += Math.random() - 0.5;
            a.v.y = 1.5 + Math.random();
            a.v.z += Math.random() - 0.5;
            a.spin.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize();
            a.object.position.lerp(from, 0.5);
            this.lay({ ...a, p: a.p, v: _b.subVectors(a.p, from) });
          } else {
            a.state = 'still';
            a.p.addScaledVector(_b.copy(a.v).normalize(), stop.kind === 'wood' ? 0.07 : 0.16);
            this.lay(a);
          }
        } else if (hit) {
          a.p.lerpVectors(from, a.p, hit.k);
          const way = Math.atan2(a.v.x, a.v.z);
          const blocked = on.hit(hit.f, hit.part, a, way);
          const bone = blocked ? hit.f.arm : hit.bone;
          // into the middle of what it hit, so that it does not hang beside him
          if (blocked) hit.f.arm.getWorldPosition(a.p).addScaledVector(_b.copy(a.v).normalize(), 0.02).add(_c.set((Math.random() - 0.5) * 0.25, (Math.random() - 0.3) * 0.35, 0));
          else a.p.addScaledVector(_b.copy(a.v).normalize(), 0.13);
          this.lay(a);
          a.object.updateMatrixWorld(true);
          bone.attach(a.object);
          a.man = hit.f;
          a.state = 'still';
        } else {
          this.lay(a);
          if (a.t > 8) this.drop(a);
        }
      } else if (a.state === 'fall') {
        a.v.y -= GRAVITY * dt;
        const o = a.object;
        o.position.addScaledVector(a.v, dt);
        o.rotateOnWorldAxis(a.spin, 11 * dt);
        const floor = world.height(o.position.x, o.position.z) + 0.012;
        if (o.position.y < floor) {
          o.position.y = floor;
          _a.copy(AHEAD).applyQuaternion(o.quaternion).setY(0).normalize();
          o.quaternion.setFromUnitVectors(AHEAD, _a);
          const end = world.height(o.position.x + _a.x * ARROW, o.position.z + _a.z * ARROW) + 0.012;
          o.quaternion.setFromUnitVectors(AHEAD, _a.setY((end - floor) / ARROW).normalize());
          a.state = 'still';
        }
      }
    }
  }
}
const _p = V();
const _q = V();
