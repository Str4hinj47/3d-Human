import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { CONSONANTS, EXPRESSIONS, VOWELS } from './faces.js';
import { dressPerson } from './materials.js';

const { clamp, damp } = THREE.MathUtils;
const BASE = import.meta.env.BASE_URL;
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

// Below `to` (m/s) the gait is used; above it the next one takes over.
const GAITS = [
  { clip: 'walk', to: 2.0 },
  { clip: 'run', to: 4.0 },
  { clip: 'sprint', to: Infinity },
];
const HYSTERESIS = 0.25;
const ONCE = new Set(['wave', 'laugh', 'cheer', 'angry', 'look']);

const wait = (ms) => new Promise((done) => setTimeout(done, ms));

async function download(file, { onProgress, signal }) {
  let response;
  try {
    response = await fetch(`${BASE}people/${file}.person`, { signal });
  } catch (error) {
    signal?.throwIfAborted();
    throw new Error('the server did not answer', { cause: error });
  }
  if (!response.ok || response.headers.get('content-type')?.includes('text/html')) {
    throw Object.assign(new Error(`people/${file}.person is missing (HTTP ${response.status})`), { final: response.status < 500 });
  }
  const size = Number(response.headers.get('content-length'));
  const chunks = [];
  let loaded = 0;
  for (const reader = response.body.getReader(); ; ) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    loaded += value.length;
    if (size) onProgress?.(Math.min(1, loaded / size));
  }
  const bytes = await new Blob(chunks).arrayBuffer();
  // a GLB says how long it is, which shows a download that was cut off
  if (bytes.byteLength < 12 || new DataView(bytes).getUint32(8, true) !== bytes.byteLength) throw new Error('the download was cut off');
  return bytes;
}

/** Loads a person with their clips. `onProgress` gets 0 to 1. */
export async function loadPerson(file, options = {}) {
  const { signal } = options;
  let bytes;
  for (let attempt = 1; !bytes; attempt++) {
    try {
      bytes = await download(file, options);
    } catch (error) {
      if (signal?.aborted || error.final || attempt === 3) throw error;
      await wait(attempt * 800);
    }
  }
  const gltf = await loader.parseAsync(bytes, '');
  const person = new Person(gltf, options.dye);
  if (signal?.aborted) {
    person.dispose();
    signal.throwIfAborted();
  }
  return person;
}

class Person {
  constructor(gltf, dye) {
    this.object = new THREE.Group();
    this.object.add(gltf.scene);
    dressPerson(gltf.scene, dye);
    this.shapes = new Map(); // face shape name to every mesh that has it
    let speeds = {};
    gltf.scene.traverse((o) => {
      if (o.userData.speeds) speeds = JSON.parse(o.userData.speeds);
      if (o.name === 'head') this.head = o;
      if (o.name === 'ball_l' || o.name === 'ball_r') (this.feet ??= []).push(o);
      if (!o.isMesh) return;
      o.frustumCulled = false; // it is always the thing on screen, and its bounds move with the clip
      for (const [name, index] of Object.entries(o.morphTargetDictionary ?? {})) {
        if (!this.shapes.has(name)) this.shapes.set(name, []);
        this.shapes.get(name).push([o.morphTargetInfluences, index]);
      }
    });
    this.clips = new Map(gltf.animations.map((c) => [c.name, c]));
    this.mixer = new THREE.AnimationMixer(gltf.scene);
    this.current = null;
    this.gaits = GAITS.map((g) => ({ ...g, ground: speeds[g.clip] }));

    this.speed = 0;
    this.heading = 0;
    this.gait = null;
    this.move = null;
    this.mood = 'neutral';
    this.attentive = false; // stands still and looks at the camera
    this.sinceIdle = 0;
    this.expression = {}; // eased weights
    this.target = EXPRESSIONS.neutral;
    this.nextBlink = 1.5;
    this.blink = -1;
    this.mouth = { shape: null, vowel: false, t: 0, length: 0.1, peak: 0 };
    this.gaze = { x: 0, y: 0, toX: 0, toY: 0, wait: 1 };
    this.play('idle', { fade: 0 });
    this.mixer.update(0);
  }

  play(name, { fade = 0.3, phase = 0 } = {}) {
    const before = this.current;
    const clip = this.clips.get(name);
    let action = this.mixer.clipAction(clip);
    // starting over a clip that is still on: blend from a copy of it
    if (action === before) action = this.mixer.clipAction((this.copies ??= new Map()).get(name) ?? this.copies.set(name, clip.clone()).get(name));
    action.reset();
    action.setLoop(ONCE.has(name) ? THREE.LoopOnce : THREE.LoopRepeat);
    action.clampWhenFinished = true;
    action.time = phase * clip.duration;
    action.play();
    if (before && fade) {
      action.crossFadeFrom(before, fade, false);
    } else before?.stop();
    this.clipName = name;
    this.current = action;
    return action;
  }

  /** Starts a move from MOVES; it ends by itself, or when the person walks off. */
  perform(move) {
    this.endMove(false);
    this.move = move;
    this.gait = null;
    this.play(move.clip, { fade: 0.35 });
    if (move.face) this.target = EXPRESSIONS[move.face];
  }

  endMove(toIdle = true) {
    if (!this.move) return;
    this.target = EXPRESSIONS[this.mood];
    this.move = null;
    this.sinceIdle = 0;
    if (toIdle) this.play('idle', { fade: 0.45 });
  }

  setMood(name) {
    this.mood = name;
    this.target = EXPRESSIONS[name];
  }

  /** `velocity` is the wanted ground velocity, `position` is moved and then handed to `collide`. */
  update(dt, velocity, collide, eye) {
    const wanted = velocity.length();
    if (wanted > 0.05) {
      this.endMove(false);
      const target = Math.atan2(velocity.x, velocity.z);
      const turn = Math.atan2(Math.sin(target - this.heading), Math.cos(target - this.heading));
      this.heading += turn * (1 - Math.exp(-(this.speed > 3 ? 7 : 9) * dt));
      // slow down for sharp turns instead of skating sideways
      const facing = clamp(Math.cos(turn), 0.15, 1);
      this.speed = approach(this.speed, wanted * facing, (wanted > this.speed ? 4.5 : 8) * dt);
    } else {
      this.speed = approach(this.speed, 0, 9 * dt);
    }

    const position = this.object.position;
    const fromX = position.x;
    const fromZ = position.z;
    position.x += Math.sin(this.heading) * this.speed * dt;
    position.z += Math.cos(this.heading) * this.speed * dt;
    collide(position);
    if (dt > 0 && this.speed > 0.2) {
      // walking into a wall: the legs follow the distance really covered
      const covered = Math.hypot(position.x - fromX, position.z - fromZ) / dt;
      if (covered < this.speed * 0.7) this.speed = damp(this.speed, covered, 10, dt);
    }
    this.object.rotation.y = this.heading;

    this.animate(dt);
    this.mixer.update(dt);
    this.updateFace(dt, eye);
  }

  animate(dt) {
    if (this.move) {
      if (ONCE.has(this.move.clip) && this.current.time > this.current.getClip().duration - 0.45) this.endMove();
      return;
    }
    if (this.speed < 0.15) {
      if (this.gait || !['idle', 'look'].includes(this.clipName)) {
        this.gait = null;
        this.sinceIdle = 0;
        this.play('idle');
      }
      this.sinceIdle += dt;
      // look around now and then while standing
      if (this.clipName === 'idle' && this.sinceIdle > 9 && !this.attentive) {
        this.sinceIdle = 0;
        this.play('look', { fade: 0.8 });
      } else if (this.clipName === 'look' && (this.attentive || this.sinceIdle > this.current.getClip().duration - 0.8)) {
        this.sinceIdle = 0;
        this.play('idle', { fade: 0.8 });
      }
      return;
    }
    let index = this.gait ? this.gaits.indexOf(this.gait) : 0;
    while (this.speed > this.gaits[index].to + HYSTERESIS) index++;
    while (index > 0 && this.speed < this.gaits[index - 1].to - HYSTERESIS) index--;
    const next = this.gaits[index];
    if (next !== this.gait) {
      // keep left and right in step across the change of gait
      const phase = this.gait ? this.current.time / this.current.getClip().duration : 0;
      this.play(next.clip, { fade: this.gait ? 0.22 : 0.18, phase });
      this.gait = next;
    }
    this.current.timeScale = clamp(this.speed / next.ground, 0.55, 1.7);
  }

  updateFace(dt, eye) {
    const w = {};
    const add = (table, k) => {
      for (const name in table) w[name] = (w[name] ?? 0) + table[name] * k;
    };
    // expression, eased towards its target
    for (const name of new Set([...Object.keys(this.expression), ...Object.keys(this.target)])) {
      const value = damp(this.expression[name] ?? 0, this.target[name] ?? 0, 9, dt);
      if (value < 0.001 && !this.target[name]) delete this.expression[name];
      else this.expression[name] = value;
    }
    add(this.expression, 1);

    this.nextBlink -= dt;
    if (this.nextBlink <= 0) {
      this.blink = 0;
      this.nextBlink = 1.8 + Math.random() * 3.6;
    }
    if (this.blink >= 0) {
      this.blink += dt / 0.19;
      if (this.blink >= 1) this.blink = -1;
      else add({ eyeBlinkLeft: 1, eyeBlinkRight: 1 }, Math.sin(Math.PI * this.blink) ** 0.7);
    }

    this.speak(dt, add);
    this.look(dt, eye, add);
    for (const [name, targets] of this.shapes) {
      const value = clamp(w[name] ?? 0, 0, 1);
      for (const [influences, index] of targets) influences[index] = value;
    }
  }

  // There is no voice here, so the lips run through random syllables with pauses.
  speak(dt, add) {
    const m = this.mouth;
    if (!this.move?.mouth && !m.shape) return;
    m.t += dt;
    if (m.t >= m.length) {
      m.t = 0;
      m.shape = null;
      if (!this.move?.mouth) return;
      m.vowel = !m.vowel;
      const list = m.vowel ? VOWELS : CONSONANTS;
      const pause = Math.random() < 0.06;
      m.shape = list[Math.floor(Math.random() * list.length)];
      m.length = pause ? 0.45 : m.vowel ? 0.12 + Math.random() * 0.1 : 0.08 + Math.random() * 0.04;
      m.peak = pause ? 0 : m.vowel ? 0.6 + Math.random() * 0.4 : 0.7;
    }
    add(m.shape, m.peak * Math.sin((Math.PI * m.t) / m.length));
  }

  // Eyes never hold still: they jump between nearby points, or settle on the camera.
  look(dt, eye, add) {
    const g = this.gaze;
    g.wait -= dt;
    if (g.wait <= 0) {
      const wander = this.attentive ? 0.035 : 0.22;
      g.toX = (Math.random() - 0.5) * 2 * wander;
      g.toY = (Math.random() - 0.5) * wander;
      g.wait = 0.5 + Math.random() * 2.2;
    }
    let x = g.toX;
    let y = g.toY;
    if (this.attentive && eye && this.head) {
      this.head.getWorldPosition(_at);
      _at.y += 0.07;
      _to.subVectors(eye, _at).normalize();
      // the head's own forward, from how far it has turned since the rest pose
      this.rest ??= this.head.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(this.object.quaternion);
      _q.copy(this.object.quaternion).invert();
      _to.applyQuaternion(_q);
      const yaw = Math.atan2(_to.x, _to.z);
      const pitch = Math.asin(clamp(_to.y, -1, 1));
      this.head.getWorldQuaternion(_h);
      _f.set(0, 0, 1).applyQuaternion(this.rest).applyQuaternion(_h).applyQuaternion(_q);
      x += clamp(yaw - Math.atan2(_f.x, _f.z), -0.5, 0.5);
      y += clamp(pitch - Math.asin(clamp(_f.y, -1, 1)), -0.35, 0.35);
    }
    g.x = damp(g.x, x, 28, dt);
    g.y = damp(g.y, y, 28, dt);
    const side = g.x / 0.6; // to the person's left is positive
    const up = g.y / 0.5;
    add({ eyeLookOutLeft: Math.max(0, side), eyeLookInRight: Math.max(0, side), eyeLookInLeft: Math.max(0, -side), eyeLookOutRight: Math.max(0, -side) }, 1);
    add({ eyeLookUpLeft: Math.max(0, up), eyeLookUpRight: Math.max(0, up), eyeLookDownLeft: Math.max(0, -up), eyeLookDownRight: Math.max(0, -up) }, 1);
  }

  dispose() {
    this.object.removeFromParent();
    this.mixer.stopAllAction();
    this.mixer.uncacheRoot(this.mixer.getRoot());
    this.object.traverse((o) => {
      if (!o.isMesh) return;
      o.geometry.dispose();
      o.skeleton?.dispose();
      for (const value of Object.values(o.material)) if (value?.isTexture) value.dispose();
      o.material.dispose();
    });
  }
}

const _at = new THREE.Vector3();
const _to = new THREE.Vector3();
const _f = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _h = new THREE.Quaternion();

function approach(value, target, step) {
  return value < target ? Math.min(target, value + step) : Math.max(target, value - step);
}
