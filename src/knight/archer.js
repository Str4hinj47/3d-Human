import * as THREE from 'three';
import { arrow, BRACE, Bow, DRAW, quiver, REST, scabbard } from './bow.js';
import { aim, basis, fist, hold, place, reach, turn } from './limbs.js';

// The bow in the player's hands. There is no recorded archery here: he turns side-on to where the camera looks, and
// his hands go to the grip and the string. The same arms work on foot and on top of the rider's pose.

const { clamp, damp, lerp, smoothstep } = THREE.MathUtils;
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
export const FULL = 16; // arrows
const NOCK = 0.55; // seconds from the quiver to the string
const PULL = 0.8; // to a full draw
const QUICK = 0.4; // how far a short tap draws
const SWAP = 0.6;
const SIDE = 1.5; // how far his chest is turned away from the target

const V = () => new THREE.Vector3();
const [_a, _b, _c, _d] = Array.from({ length: 4 }, V);
const q1 = new THREE.Quaternion();
const m1 = new THREE.Matrix4();
const NONE = new THREE.Quaternion();

/** Hangs `object`, which stands where `world` says beside a man at 0 who looks along z, on one of his bones. */
function hang(object, bone, world) {
  object.matrixAutoUpdate = false;
  object.matrix.copy(bone.matrixWorld).invert().multiply(world);
  bone.add(object);
}
const at = (x, y, z, up, ahead) => new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), basis(up.normalize(), ahead.normalize(), new THREE.Quaternion()), new THREE.Vector3(1, 1, 1));

/** The middle and the long and flat directions of a piece of armour that hangs on a single bone, in that bone's space. */
function measure(meshes, inBone) {
  const points = [];
  for (const m of meshes) {
    const { position } = m.geometry.attributes;
    for (let i = 0; i < position.count; i += 2) points.push(new THREE.Vector3().fromBufferAttribute(position, i).applyMatrix4(inBone));
  }
  const middle = points.reduce((s, p) => s.add(p), V()).divideScalar(points.length);
  // the direction with the largest spread, then the largest across it
  const spread = (without) => {
    let v = new THREE.Vector3(0.3, 0.5, 0.8);
    for (let i = 0; i < 60; i++) {
      const next = V();
      for (const p of points) {
        _a.subVectors(p, middle);
        next.addScaledVector(_a, _a.dot(v));
      }
      for (const w of without) next.addScaledVector(w, -next.dot(w));
      v = next.normalize();
    }
    return v;
  };
  const long = spread([]);
  const wide = spread([long]);
  return { points, middle, long, wide, flat: V().crossVectors(long, wide) };
}

export class Archer {
  /** `man`: a Fighter who has not moved yet. */
  constructor(man) {
    this.man = man;
    const { bones: b } = man;
    this.bone = b;
    man.object.updateMatrixWorld(true);
    this.face = V().set(0, 0, 1).applyQuaternion(b.head.getWorldQuaternion(q1).invert()); // ahead, for the head

    const parts = { Shield: [], Sword: [] };
    man.body.traverse((o) => o.isSkinnedMesh && parts[o.userData.part]?.push(o));
    this.held = [...parts.Shield, ...parts.Sword];
    this.heldShield = parts.Shield;
    this.heldSword = parts.Sword;

    // a second sword and shield for when his hands are full, out of the same shapes
    const stow = (meshes, bone) => {
      const s = meshes[0].skeleton;
      const inBone = s.boneInverses[s.bones.indexOf(bone)].clone().multiply(meshes[0].bindMatrix);
      const g = new THREE.Group();
      for (const m of meshes) {
        const o = new THREE.Mesh(m.geometry, m.material);
        o.userData = { ...m.userData, part: undefined };
        o.applyMatrix4(inBone);
        o.castShadow = o.receiveShadow = true;
        g.add(o);
      }
      const holder = new THREE.Group();
      holder.add(g);
      return { holder, g, ...measure(meshes, inBone) };
    };
    const own = (up, ahead, middle) => at(0, 0, 0, up.clone(), ahead.clone()).setPosition(middle).invert();

    const shield = stow(parts.Shield, b.lowerarm_l);
    // the boss side is out, the pointed end down: both are known from how he holds it at rest
    const out = shield.flat;
    if (out.dot(_a.copy(shield.middle)) < 0) out.negate();
    const top = shield.long;
    // more of a kite shield's edge is near its round top than near its point
    let skew = 0;
    for (const p of shield.points) skew += _a.subVectors(p, shield.middle).dot(top) ** 3;
    if (skew > 0) top.negate();
    shield.g.applyMatrix4(own(top, out, shield.middle));
    hang(shield.holder, b.spine_04, at(-0.02, 1.2, -0.215, V().set(0.12, 1, 0.09), V().set(0, 0.08, -1)));

    const sword = stow(parts.Sword, b.hand_r);
    const [near, far] = man.blade;
    const length = near.distanceTo(far);
    const point = V().subVectors(far, near).normalize();
    // the flat of the blade is the way it is thinnest
    let thin = Infinity;
    const flat = V();
    for (let i = 0; i < 24; i++) {
      const v = V().crossVectors(point, Math.abs(point.y) < 0.9 ? UP : X).normalize().applyAxisAngle(point, (i / 24) * Math.PI);
      const wide = Math.max(...sword.points.filter((p) => _a.subVectors(p, near).dot(point) > 0.1).map((p) => Math.abs(_a.subVectors(p, near).dot(v))));
      if (wide < thin) [thin] = [wide, flat.copy(v)];
    }
    sword.g.applyMatrix4(own(point.clone().negate(), flat, near));
    const hip = at(0.215, 0.965, 0.06, V().set(0.1, 0.86, 0.5), V().set(1, 0.05, 0));
    hang(sword.holder, b.pelvis, hip);
    const sheath = scabbard(length + 0.03, 0.05, 0.012);
    hang(sheath, b.pelvis, hip);
    this.stowed = [shield.holder, sword.holder];

    this.quiver = quiver();
    hang(this.quiver.object, b.pelvis, at(-0.235, 1.0, -0.06, V().set(-0.1, 1, 0.38), V().set(1, 0, 0)));

    this.bow = new Bow();
    this.inHand = new THREE.Group();
    b.hand_l.add(this.inHand);
    this.onBack = new THREE.Group();
    hang(this.onBack, b.spine_04, at(0.02, 1.2, -0.2, V().set(-0.55, 1, 0), V().set(0, 0, -1)));
    this.arrow = arrow();
    this.arrow.visible = false;
    man.object.add(this.arrow); // placed by hand each frame
    this.arrow.matrixAutoUpdate = false;
    this.nockAt = V();
    this.along = V();
    this.reset();
  }

  reset(what = 'sword', max = FULL) {
    this.count = max;
    this.shots = 0;
    this.swap = null;
    this.state = 'rest'; // rest, nock, ready (an arrow on the string), draw, loose
    this.t = 0;
    this.drawn = 0;
    this.wanted = false;
    this.up = 0; // how much of the pose is the archer's
    this.linger = 0;
    this.hum = 0;
    this.take(what);
  }

  /** What he has in his hands from now on. */
  take(what) {
    this.man.armed = what;
    const bow = what === 'bow';
    for (const o of this.heldSword) o.visible = !bow;
    for (const o of this.heldShield) o.visible = !bow && this.man.shieldOn !== false; // unequipped means unequipped, even stowed
    this.stowed[1].visible = bow; // sword
    this.stowed[0].visible = bow && this.man.shieldOn !== false; // shield
    (bow ? this.inHand : this.onBack).add(this.bow.object);
    this.bow.pull(null);
  }

  get armed() {
    return this.man.armed === 'bow';
  }
  /** Side-on, looking along the arrow. */
  get aiming() {
    return this.armed && (this.wanted || this.state === 'draw' || this.linger > 0);
  }
  get power() {
    return this.drawn ** 1.3;
  }

  /** Puts one away and takes the other. */
  change() {
    if (this.swap || !this.man.free) return false;
    this.cancel();
    this.linger = 0;
    this.swap = { t: 0, to: this.armed ? 'sword' : 'bow' };
    return true;
  }

  press() {
    if (!this.armed || this.swap || this.man.dead) return false;
    if (this.state === 'rest' && !this.count) return false;
    this.wanted = true;
    this.tap = false;
    return true;
  }
  /** Lets fly, as soon as there is something to let go. */
  lift() {
    if (!this.wanted) return;
    this.tap = true;
  }
  cancel() {
    this.wanted = this.tap = false;
    this.linger = 0;
    if (this.state === 'draw') this.state = 'ready';
    else if (this.state === 'nock') this.state = 'rest';
    this.t = 0;
  }

  /** The state of hands and string; poses nothing. Calls `on.nock`, `on.draw`, `on.loose(power)`. */
  think(dt, on) {
    const { man } = this;
    if (this.swap) {
      this.swap.t += dt / SWAP;
      if (this.swap.t >= 0.5 && man.armed !== this.swap.to) this.take(this.swap.to), on.swap(this.swap.to);
      if (this.swap.t >= 1) this.swap = null;
    }
    if (this.wanted && man.shot && !man.free) this.cancel(); // struck, or rolling away
    this.t += dt;
    this.linger = Math.max(0, this.linger - dt);
    this.hum = damp(this.hum, 0, 14, dt);
    if (this.state === 'loose' && this.t > 0.32) this.state = 'rest';
    if (this.state === 'rest' && this.armed && this.count && (this.wanted || this.linger > 0.3)) {
      this.state = 'nock';
      this.t = 0;
      on.nock();
    }
    if (this.state === 'nock' && this.t > NOCK) this.state = 'ready';
    if (this.state === 'ready' && this.wanted) {
      this.state = 'draw';
      this.t = 0;
      on.draw();
    }
    if (this.state === 'draw') {
      this.drawn = Math.min(1, this.drawn + dt / PULL);
      man.sinceEffort = 0;
      if (this.drawn >= 1) man.stamina = Math.max(0, man.stamina - 9 * dt);
      const tired = man.stamina <= 0;
      if ((this.tap || tired) && this.blocked) return this.cancel();
      if ((this.tap && this.drawn >= QUICK && this.up > 0.8) || tired) {
        on.loose(this.power);
        this.count--;
        this.shots++;
        man.effort(5);
        this.state = 'loose';
        this.t = this.drawn = 0;
        this.hum = 0.03;
        this.wanted = this.tap = false;
        this.linger = 1.1; // stays up for the next one
      }
    } else this.drawn = 0;
    this.up = damp(this.up, this.aiming ? 1 : 0, this.aiming ? 13 : 7, dt);
    if (this.up < 0.004) this.up = 0;
    this.quiver.show(this.count - (['nock', 'ready', 'draw'].includes(this.state) ? 1 : 0));
  }

  /** On top of the pose of this frame. `to`: a unit vector towards the target, `heading`: the way his hips face. */
  pose(to, heading, dt, riding) {
    const { bone: b, man, up: k } = this;
    if (!this.left) {
      const mine = (side) => fist(b, side);
      this.left = mine('l');
      this.right = mine('r');
      this.inHand.position.copy(this.left.middle);
      this.inHand.quaternion.copy(this.left.turned);
    }
    man.object.updateMatrixWorld(true);
    const up = V().set(0, 1, 0);
    const yaw = Math.atan2(to.x, to.z);
    const level = V().set(Math.sin(yaw), 0, Math.cos(yaw));
    const right = V().crossVectors(level, up); // his right when he looks at the target
    const arms = { 1: [b.upperarm_l, b.lowerarm_l, b.hand_l], '-1': [b.upperarm_r, b.lowerarm_r, b.hand_r] };

    // hands to back and hip while he changes weapons
    if (this.swap) {
      const s = Math.sin(Math.PI * Math.min(1, this.swap.t)) ** 0.7;
      const away = V().set(Math.sin(heading), 0, Math.cos(heading));
      const side = V().set(away.z, 0, -away.x); // his left
      place(b.pelvis, _a).addScaledVector(side, 0.17).addScaledVector(away, 0.2).addScaledVector(up, 0.12);
      reach(arms[-1], _a, _b.copy(side).multiplyScalar(-1).addScaledVector(up, -0.3), s);
      place(b.upperarm_l, _a).addScaledVector(side, 0.13).addScaledVector(away, -0.16).addScaledVector(up, 0.12);
      reach(arms[1], _a, _b.copy(side).addScaledVector(up, 0.6), s * 0.85);
    }

    if (this.armed && riding && k < 1) {
      // the bow lies across the saddle in the hand with the reins; the other rests on his thigh
      const away = V().set(Math.sin(heading), 0, Math.cos(heading));
      const side = V().set(away.z, 0, -away.x);
      hold(this.left, basis(_a.copy(side).multiplyScalar(0.9).addScaledVector(up, 0.44).normalize(), away, q1), 1);
      place(b.calf_r, _a).lerp(place(b.thigh_r, _b), 0.35).addScaledVector(up, 0.12);
      reach(arms[-1], _a, _b.copy(side).multiplyScalar(-1).addScaledVector(away, -0.4), 1);
    }

    if (k > 0) {
      // chest side-on, leaning into the slope of the shot
      const pitch = Math.asin(clamp(to.y, -1, 1));
      place(b.upperarm_l, _a).sub(place(b.upperarm_r, _b));
      const now = Math.atan2(-_a.z, _a.x); // the way the chest faces
      const most = wrap(yaw - SIDE - heading);
      const beside = wrap(yaw - heading);
      this.blocked = riding && beside < -1 && beside > -2.75; // the horse blocks his left, but straight behind (either side of the wrap) he twists round and shoots
      const want = heading + clamp(most, -1.5, 1.35);
      const off = wrap(want - now) * k;
      for (const [bone, share] of [[b.spine_01, 0.25], [b.spine_02, 0.25], [b.spine_03, 0.25], [b.spine_04, 0.25]]) turn(bone, q1.setFromAxisAngle(up, off * share));
      for (const bone of [b.spine_01, b.spine_03]) turn(bone, q1.setFromAxisAngle(right, pitch * 0.32 * k));
      // eyes on the target
      for (const [bone, share] of [[b.neck_01, 0.35], [b.neck_02, 0.4], [b.head, 1]]) {
        b.head.getWorldQuaternion(q1);
        aim(bone, _a.copy(this.face).applyQuaternion(q1), _b.copy(to), share * k);
      }

      // the string comes to the corner of the jaw, and the grip lies ahead of it along the shot
      const cant = riding ? 0.45 : 0.14;
      const top = V().crossVectors(right, to).normalize();
      if (top.y < 0) top.negate();
      top.applyAxisAngle(to, cant);
      const anchor = place(b.head, V()).addScaledVector(to, 0.045).addScaledVector(right, 0.055).addScaledVector(up, -0.045);
      const grip = V().copy(anchor).addScaledVector(to, DRAW).addScaledVector(top, -REST.y);
      const wanted = basis(top, to, new THREE.Quaternion());
      const kick = this.state === 'loose' ? Math.exp(-this.t * 9) : 0;
      grip.addScaledVector(to, kick * 0.025);
      const wrist = (f, middle, turned) => _d.copy(f.middle).applyQuaternion(q1.copy(turned).multiply(NONE.copy(f.turned).invert())).negate().add(middle);

      reach(arms[1], wrist(this.left, grip, wanted), V().copy(up).multiplyScalar(-0.8).addScaledVector(right, -0.5), k);
      hold(this.left, wanted, k);

      // the other hand: quiver, string, back to the jaw, and off it when he lets go
      const string = V();
      const pulled = lerp(BRACE, DRAW, 1 - (1 - this.drawn) ** 1.6);
      const onString = (d) => string.copy(grip).addScaledVector(top, REST.y).addScaledVector(to, -d);
      const mouth = this.quiver.object.localToWorld(_c.set(0, 0.2, 0));
      const { state, t } = this;
      onString(pulled);
      const turned = new THREE.Quaternion().copy(wanted);
      let fetch = 0;
      if (state === 'nock') {
        fetch = t < NOCK * 0.4 ? smoothstep(t, 0, NOCK * 0.36) : 1 - smoothstep(t, NOCK * 0.46, NOCK * 0.95);
        string.lerp(mouth, fetch);
        string.addScaledVector(right, Math.sin(Math.PI * clamp(t / NOCK, 0, 1)) * 0.05);
      } else if (state === 'rest') string.lerp(mouth, 0.35);
      else if (state === 'loose') {
        onString(DRAW).addScaledVector(to, -0.12 * smoothstep(t, 0, 0.12)).addScaledVector(right, 0.09 * smoothstep(t, 0, 0.14));
      }
      reach(arms[-1], wrist(this.right, string, turned), V().copy(to).multiplyScalar(-0.8).addScaledVector(up, -0.12).addScaledVector(right, 0.75), k);
      hold(this.right, turned, k * (1 - fetch * 0.8));
      this.nock(to, state === 'nock' ? 1 - fetch : 1);
    } else if (this.armed) this.nock(to, 1), (this.blocked = false);
    else {
      this.arrow.visible = false;
      this.bow.pull(null);
    }
  }

  /** The string and the arrow on it, from where the hands have ended up. */
  nock(to, set) {
    const { arrow: shaft, state, up: k } = this;
    this.bow.object.updateMatrixWorld(true);
    const fingers = this.right.hand.localToWorld(_a.copy(this.right.middle));
    const onIt = state === 'draw' && k > 0.5;
    const hand = this.bow.object.worldToLocal(_b.copy(fingers));
    hand.x = 0;
    hand.y = clamp(hand.y, REST.y - 0.03, REST.y + 0.03);
    this.bow.pull(onIt ? hand : null, this.hum * Math.cos(this.t * 90));
    shaft.visible = state === 'draw' || state === 'ready' || (state === 'nock' && this.t > NOCK * 0.4);
    if (!shaft.visible) return;
    if (state === 'nock') this.nockAt.copy(fingers);
    else this.bow.object.localToWorld(this.nockAt.copy(onIt ? hand : _b.set(0, REST.y, -BRACE)));
    // over the fist when it is on the string, out of the quiver before that
    this.along.copy(REST).setZ(0.02);
    this.bow.object.localToWorld(this.along).sub(this.nockAt).normalize();
    if (state === 'nock') this.along.lerp(_c.set(0, -1, 0).addScaledVector(to, 0.5), (1 - set) * 0.9).normalize();
    m1.lookAt(_c.copy(this.along), _d.set(0, 0, 0), UP).setPosition(this.nockAt);
    shaft.matrix.copy(this.man.object.matrixWorld).invert().multiply(m1);
    shaft.updateMatrixWorld(true);
  }
}
const UP = new THREE.Vector3(0, 1, 0);
const X = new THREE.Vector3(1, 0, 0);
