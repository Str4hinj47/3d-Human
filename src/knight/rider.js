import * as THREE from 'three';
import { aim, place, reach, turn } from './limbs.js';

// The knight in the saddle. There is no recorded riding here: his hips are put on the moving saddle and his
// arms and legs reach for the reins and the stirrups, so he follows whatever the horse does. Getting on and off
// is the same thing with the targets on their way there.

const { clamp, damp, lerp, smoothstep } = THREE.MathUtils;
const MOUNT = 1.25; // seconds
const HIPS = 0.085; // from the seat to the hip bone
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

const q1 = new THREE.Quaternion();
const q2 = new THREE.Quaternion();
const V = () => new THREE.Vector3();
const [a, b, c] = Array.from({ length: 3 }, V);

const keys = (list, t, out) => {
  let i = 1;
  while (i < list.length - 1 && t > list[i][0]) i++;
  const [t0, p0] = list[i - 1];
  const [t1, p1] = list[i];
  const k = smoothstep(t, t0, t1);
  return out.set(lerp(p0[0], p1[0], k), lerp(p0[1], p1[1], k), lerp(p0[2], p1[2], k));
};

export class Rider {
  constructor(man, steed) {
    this.man = man;
    this.steed = steed;
    this.state = 'off'; // off, on, up, down
    this.t = 0; // 0 on the ground, 1 in the saddle
    this.side = 1; // 1: from the horse's left
    this.lean = 0;
    const bone = {};
    man.body.traverse((o) => o.isBone && (bone[o.name] = o));
    this.bone = bone;
    const limb = (s, ...names) => names.map((n) => bone[`${n}_${s}`]);
    this.legs = { 1: limb('l', 'thigh', 'calf', 'foot', 'ball'), '-1': limb('r', 'thigh', 'calf', 'foot', 'ball') };
    this.arms = { 1: limb('l', 'upperarm', 'lowerarm', 'hand'), '-1': limb('r', 'upperarm', 'lowerarm', 'hand') };
  }

  get riding() {
    return this.state !== 'off';
  }
  get seated() {
    return this.state === 'on';
  }

  /** Close enough to get on? */
  get near() {
    const { position: p } = this.man;
    const { position: s, heading } = this.steed;
    const along = clamp((p.x - s.x) * Math.sin(heading) + (p.z - s.z) * Math.cos(heading), -0.6, 0.7);
    return Math.hypot(p.x - s.x - Math.sin(heading) * along, p.z - s.z - Math.cos(heading) * along) < 1.75;
  }

  getOn() {
    const { man, steed } = this;
    const x = man.position.x - steed.position.x;
    const z = man.position.z - steed.position.z;
    this.side = x * Math.cos(steed.heading) - z * Math.sin(steed.heading) >= 0 ? 1 : -1;
    this.from = man.position.clone();
    this.fromHeading = man.heading;
    this.state = 'up';
    this.t = 0;
    man.guard(false);
    man.speed = 0;
    man.velocity.set(0, 0, 0);
    man.push.set(0, 0, 0);
    steed.called = false;
  }

  getOff(side = 1) {
    this.side = side;
    this.from = null;
    this.state = 'down';
  }

  /** Straight into the saddle. */
  sit() {
    this.state = 'on';
    this.t = 1;
    this.lean = 0;
  }

  /** Lets go of the horse at once, for a new start. */
  leave() {
    this.state = 'off';
    this.t = 0;
    this.man.object.rotation.set(0, this.man.heading, 0);
  }

  update(dt, world) {
    const { man, steed, side: s, bone } = this;
    if (this.state === 'up' && (this.t += dt / MOUNT) >= 1) {
      this.t = 1;
      this.state = 'on';
    }
    if (this.state === 'down' && (this.t -= dt / (MOUNT * 0.85)) <= 0) {
      this.t = 0;
      this.leave();
      const spot = this.beside(s, 0.86, a);
      man.position.set(spot.x, 0, spot.z);
      world.collide(man.position, man.radius);
      man.position.y = world.height(man.position.x, man.position.z);
      man.speed = 0;
      man.velocity.set(0, 0, 0);
      man.want.face = man.heading;
      return;
    }
    const { t } = this;
    const { seat, foot } = steed.data;

    // the body underneath: standing at ease, breathing, the shield up if asked for
    man.shot = null;
    man.speed = 0;
    man.pose(dt);
    man.play(dt);
    man.express(dt);

    // hips to where they belong
    const over = smoothstep(t, 0.45, 0.92);
    const facing = steed.heading - s * (1 - over) * 1.45;
    man.heading = this.from && t < 0.25 ? this.fromHeading + wrap(facing - this.fromHeading) * smoothstep(t, 0, 0.25) : facing;
    const hips = V();
    const stand = 0.93 / 1.08;
    keys([[0, [s * 0.68, stand, -0.06]], [0.3, [s * 0.6, stand + 0.03, -0.08]], [0.66, [s * 0.44, 1.5, -0.1]], [0.86, [s * 0.1, 1.68, -0.1]], [1, [0, seat[1] + HIPS, seat[2]]]], t, a);
    steed.at(a.toArray(), 'spine_04', hips);
    // on the ground he stands on the ground, whatever the horse does
    const low = 1 - smoothstep(t, 0.25, 0.5);
    if (low > 0) {
      this.beside(s, 0.68 * 1.08, b);
      if (this.from) b.lerpVectors(this.from, b, smoothstep(t, 0, 0.25));
      b.y = world.height(b.x, b.z) + 0.93;
      hips.lerp(b, low);
    }
    // the knees take up some of the gallop
    const fast = clamp((steed.speed - 5) / 7, 0, 1) * over;
    this.lean = damp(this.lean, 0.03 + fast * 0.36 + clamp(-steed.pitch, 0, 0.4) * 0.6 + (steed.leap !== null ? 0.2 : 0), 6, dt);
    hips.y += fast * 0.05;

    steed.tilt.getWorldQuaternion(q1);
    q2.setFromEuler(new THREE.Euler(0, -steed.heading, 0));
    q1.multiply(q2); // the tilt alone, in world space
    q1.slerp(new THREE.Quaternion(), 1 - over * 0.7); // keeps himself fairly upright
    man.object.quaternion.setFromAxisAngle(a.set(0, 1, 0), man.heading).premultiply(q1);
    man.object.position.set(0, 0, 0);
    man.object.updateMatrixWorld(true);

    // square to the horse: the resting pose stands half sideways
    const ahead = V().set(0, 0, 1).applyQuaternion(man.object.quaternion);
    const left = V().set(1, 0, 0).applyQuaternion(man.object.quaternion);
    const up = V().set(0, 1, 0).applyQuaternion(man.object.quaternion);
    const square = (what, one, two, k) => {
      place(one, a);
      place(two, b);
      a.sub(b);
      a.addScaledVector(up, -a.dot(up));
      q1.setFromAxisAngle(up, clamp(Math.atan2(a.dot(ahead), a.dot(left)), -1, 1) * k);
      turn(what, q1);
    };
    const eased = smoothstep(t, 0.4, 0.9);
    square(bone.pelvis, this.legs[1][0], this.legs[-1][0], eased);
    q1.setFromAxisAngle(left, this.lean * 0.5 * eased);
    turn(bone.spine_01, q1);
    turn(bone.spine_03, q1);
    square(bone.spine_03, this.arms[1][0], this.arms[-1][0], eased);
    place(bone.head, a);
    q1.setFromAxisAngle(left, -this.lean * 0.7 * eased);
    turn(bone.neck_01, q1);

    place(bone.pelvis, a);
    man.object.position.copy(hips).sub(a);
    man.object.updateMatrixWorld(true);

    // feet: the near one into the stirrup first, the other over the horse's back
    const down = V().copy(up).negate();
    for (const which of [s, -s]) {
      const [thigh, calf, ankle, ball] = this.legs[which];
      const rest = [which * foot[0], foot[1] + 0.105, foot[2] - 0.075];
      const goal = V();
      let k;
      if (which === s) k = smoothstep(t, 0.06, 0.3);
      else {
        k = smoothstep(t, 0.36, 0.5);
        keys([[0.36, [s * 0.62, 0.35, -0.25]], [0.56, [s * 0.55, 1.05, -0.62]], [0.76, [0, 1.78, -0.62]], [0.9, [-s * 0.42, 1.25, -0.3]], [1, rest]], t, a);
      }
      steed.at(which === s ? rest : a.toArray(), 'spine_04', goal);
      const pole = V().copy(ahead).addScaledVector(left, which * 0.62 * over).addScaledVector(up, 0.25);
      reach([thigh, calf, ankle], goal, pole, k);
      // toes forward and a little out, heels down
      place(ankle, a);
      place(ball, b);
      c.copy(ahead).addScaledVector(left, which * 0.24).addScaledVector(down, 0.14);
      aim(ankle, b.sub(a), c, k * (which === s ? 1 : over));
    }

    // the left hand holds the reins, unless it is behind the raised shield; the right carries the sword upright
    const hold = smoothstep(t, 0.12, 0.35);
    const free = hold * (1 - man.guardUp);
    const hand = V();
    steed.at([0.05, seat[1] + 0.31 - fast * 0.03, seat[2] + 0.3 + fast * 0.08], 'spine_04', hand);
    const elbow = V().copy(left).multiplyScalar(0.75).addScaledVector(ahead, -0.6).addScaledVector(up, -0.6);
    reach(this.arms[1], hand, elbow, free);
    const grip = V();
    place(this.arms[-1][0], grip);
    grip.addScaledVector(ahead, 0.25).addScaledVector(left, -0.1).addScaledVector(up, -0.36);
    elbow.copy(left).multiplyScalar(-0.5).addScaledVector(ahead, -0.7).addScaledVector(up, -0.6);
    reach(this.arms[-1], grip, elbow, eased);
    man.bladeAt(0, a);
    man.bladeAt(1, b);
    c.copy(up).addScaledVector(ahead, -0.18).addScaledVector(left, -0.16);
    aim(man.hand, b.sub(a), c, eased);

    place(this.arms[1][2], hand);
    this.held = free;
    this.hand = hand;
    man.speed = steed.speed;
    man.velocity.copy(steed.velocity);
  }

  /** The ground beside the saddle. */
  beside(s, away, out) {
    const { position: p, heading } = this.steed;
    return out.set(p.x + Math.cos(heading) * s * away - Math.sin(heading) * 0.06, p.y, p.z - Math.sin(heading) * s * away - Math.cos(heading) * 0.06);
  }
}
