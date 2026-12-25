import * as THREE from 'three';

// Poses made on the spot: turning bones and reaching with arms and legs, on top of whatever clip is playing.

const { clamp } = THREE.MathUtils;
const q1 = new THREE.Quaternion();
const q2 = new THREE.Quaternion();
const q3 = new THREE.Quaternion();
const [a, b, c, d, e, f, g, h] = Array.from({ length: 8 }, () => new THREE.Vector3());

/** Turns a bone by a rotation given in world space. */
export function turn(bone, by) {
  bone.parent.getWorldQuaternion(q2);
  // parent⁻¹ · by · parent · own
  bone.quaternion.premultiply(q2).premultiply(by).premultiply(q2.invert());
  bone.updateMatrixWorld(true);
}
export const place = (bone, out) => out.setFromMatrixPosition(bone.matrixWorld);
export const aim = (bone, from, to, k = 1) => {
  q1.setFromUnitVectors(from.normalize(), to.normalize());
  if (k < 1) q1.slerp(new THREE.Quaternion(), 1 - k);
  turn(bone, q1);
};

/** Bends a limb so that its end is at `target`, the joint in the middle towards `pole`. */
export function reach([root, mid, end], target, pole, k) {
  if (k <= 0) return;
  place(root, a);
  place(mid, b);
  place(end, c);
  const l1 = a.distanceTo(b);
  const l2 = b.distanceTo(c);
  d.lerpVectors(c, target, k).sub(a);
  const far = clamp(d.length(), Math.abs(l1 - l2) + 0.01, (l1 + l2) * 0.997);
  d.normalize();
  const along = (l1 * l1 - l2 * l2 + far * far) / (2 * far);
  e.copy(pole).addScaledVector(d, -pole.dot(d)).normalize(); // straight away from the line
  if (k < 1) {
    f.subVectors(b, a);
    f.addScaledVector(d, -f.dot(d)).normalize();
    e.lerp(f, 1 - k).normalize();
  }
  const knee = f.copy(a).addScaledVector(d, along).addScaledVector(e, Math.sqrt(Math.max(0, l1 * l1 - along * along)));
  const goal = g.copy(a).addScaledVector(d, far);
  aim(root, b.sub(a), h.subVectors(knee, a));
  place(mid, b);
  place(end, c);
  aim(mid, c.sub(b), h.subVectors(goal, b));
}

/** How a fist holds a stick: where its middle is, and which way the stick (`up`: thumb side) and the knuckles point, all in the hand's own space. */
export function fist(bone, side) {
  const hand = bone[`hand_${side}`];
  const at = (n) => hand.worldToLocal(place(bone[`${n}_${side}`], new THREE.Vector3()));
  const middle = new THREE.Vector3();
  for (const f of ['index', 'middle', 'ring', 'pinky']) middle.add(at(`${f}_01`)).add(at(`${f}_03`));
  middle.divideScalar(8);
  const up = at('index_01').sub(at('pinky_01')).normalize();
  const ahead = at('middle_01');
  ahead.addScaledVector(up, -ahead.dot(up)).normalize();
  return { hand, middle, turned: basis(up, ahead, new THREE.Quaternion()) };
}

const _m = new THREE.Matrix4();
/** The rotation that takes y to `up` and z to `ahead`. */
export function basis(up, ahead, out) {
  e.copy(ahead).addScaledVector(up, -ahead.dot(up)).normalize();
  return out.setFromRotationMatrix(_m.makeBasis(f.crossVectors(up, e), up, e));
}

/** Turns a fist in the world: `turned` is where y (along the stick) and z (the knuckles) should go. */
export function hold({ hand, turned }, wanted, k) {
  if (k <= 0) return;
  hand.getWorldQuaternion(q1);
  q2.copy(wanted).multiply(q3.copy(turned).invert());
  q1.slerp(q2, k);
  hand.parent.getWorldQuaternion(q2);
  hand.quaternion.copy(q2.invert()).multiply(q1);
  hand.updateMatrixWorld(true);
}
