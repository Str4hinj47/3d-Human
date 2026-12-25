// Expressions and mouth shapes, as weights of the 51 ARKit face shapes.
const pair = (name, w) => ({ [`${name}Left`]: w, [`${name}Right`]: w });

export const EXPRESSIONS = {
  neutral: {},
  happy: { ...pair('mouthSmile', 0.72), ...pair('cheekSquint', 0.55), ...pair('eyeSquint', 0.35), ...pair('mouthUpperUp', 0.18), ...pair('mouthDimple', 0.2), jawOpen: 0.06 },
  sad: { browInnerUp: 0.85, ...pair('mouthFrown', 0.7), ...pair('browDown', 0.12), mouthShrugLower: 0.4, ...pair('eyeSquint', 0.25), ...pair('eyeLookDown', 0.2) },
  angry: { ...pair('browDown', 1), ...pair('eyeSquint', 0.45), ...pair('noseSneer', 0.45), ...pair('mouthPress', 0.5), ...pair('mouthFrown', 0.35), jawForward: 0.2 },
  surprised: { browInnerUp: 0.8, ...pair('browOuterUp', 0.9), ...pair('eyeWide', 0.75), jawOpen: 0.32, mouthFunnel: 0.22 },
  afraid: { browInnerUp: 1, ...pair('browDown', 0.3), ...pair('eyeWide', 0.85), ...pair('mouthStretch', 0.6), jawOpen: 0.14, ...pair('mouthFrown', 0.25) },
  disgusted: { ...pair('noseSneer', 0.9), ...pair('mouthUpperUp', 0.5), ...pair('browDown', 0.55), ...pair('eyeSquint', 0.5), ...pair('mouthFrown', 0.35), mouthShrugLower: 0.35 },
};

export const VOWELS = [
  { jawOpen: 0.42, ...pair('mouthLowerDown', 0.25), ...pair('mouthUpperUp', 0.12) }, // ah
  { jawOpen: 0.2, ...pair('mouthStretch', 0.3), ...pair('mouthLowerDown', 0.35), ...pair('mouthUpperUp', 0.2) }, // eh
  { jawOpen: 0.1, ...pair('mouthSmile', 0.25), ...pair('mouthLowerDown', 0.35), ...pair('mouthUpperUp', 0.2) }, // ee
  { jawOpen: 0.28, mouthFunnel: 0.55 }, // oh
  { jawOpen: 0.12, mouthPucker: 0.7 }, // oo
];
export const CONSONANTS = [
  { mouthClose: 0.05, ...pair('mouthPress', 0.5), mouthRollLower: 0.25 }, // m, b, p
  { jawOpen: 0.08, mouthRollLower: 0.35, ...pair('mouthUpperUp', 0.25) }, // f, v
  { jawOpen: 0.05, ...pair('mouthStretch', 0.2), ...pair('mouthLowerDown', 0.35) }, // s, t
];
