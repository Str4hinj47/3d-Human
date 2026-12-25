import * as THREE from 'three';
import { clone } from 'three/addons/utils/SkeletonUtils.js';

// A knight: how he moves, swings, guards and takes a blow. Whoever drives him fills in `want` and calls the
// verbs (attack, heavy, dodge, guard); the player's hands and the rivals' heads use exactly the same ones.

const { clamp, damp, lerp } = THREE.MathUtils;
const FPS = 30;
const LOOPS = ['idle', 'walk', 'back', 'left', 'right', 'run'];
const PARTS = /^(Armour|Beard|Brow|Face|GreatHelm|Mustache|NasalHelm|Shield|Surcoat|Sword)/;
export const REACH = 2.12; // metres between two men at which a sword still lands; `reach` of a man may be longer

// `hit`: frames in which the edge can land; `chain`: the next cut may follow from here; `free`: may walk off.
// A swing may borrow another's clip (`clip`): thrust rides the charge, the backhand rides cut2 stepping back.
export const SWINGS = {
  cut1: { hit: [11, 17], chain: 18, free: 24, damage: 17, cost: 13, turn: 11 },
  cut2: { hit: [11, 17], chain: 18, free: 24, damage: 17, cost: 13, turn: 11 },
  cut3: { hit: [12, 18], chain: 24, free: 28, damage: 25, cost: 16, turn: 12 },
  heavy: { hit: [11, 18], chain: 26, free: 29, damage: 40, cost: 26, turn: 11, heavy: true },
  charge: { hit: [10, 18], chain: 24, free: 27, damage: 30, cost: 22, turn: 10, heavy: true },
  thrust: { clip: 'charge', hit: [10, 16], chain: 20, free: 25, damage: 24, cost: 18, turn: 8, reach: 2.75, lunge: 1.6, stab: true },
  backcut: { clip: 'cut2', hit: [10, 17], chain: 20, free: 26, damage: 19, cost: 15, turn: 14, back: true },
};
const NEXT = { cut1: 'cut2', cut2: 'cut3', cut3: 'cut1', thrust: 'cut1', backcut: 'cut2' };
const SHOTS = [...new Set([...Object.entries(SWINGS).map(([name, s]) => s.clip ?? name), 'wind', 'hit1', 'hit2', 'jolt', 'death', 'roll'])];

const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

export class Fighter {
  constructor(gltf, set, helm, opts) {
    this.armed = 'sword'; // or 'bow', see archer.js
    this.shieldOn = true; // without a shield he guards with the sword instead (see pose/strike)
    this.reach = REACH;
    this.fall = 0;
    this.object = new THREE.Group();
    this.body = clone(gltf.scene);
    this.object.add(this.body);
    this.shapes = new Map();
    const bones = {};
    this.body.traverse((o) => {
      if (o.userData.knight) this.data = JSON.parse(o.userData.knight);
      if (o.isBone) bones[o.name] = o;
      if (!o.isMesh) return;
      o.userData.part = (PARTS.exec(o.name) ?? PARTS.exec(o.parent.name))?.[1];
      o.frustumCulled = false;
      o.castShadow = o.receiveShadow = true;
      for (const [name, index] of Object.entries(o.morphTargetDictionary ?? {})) {
        if (!this.shapes.has(name)) this.shapes.set(name, []);
        this.shapes.get(name).push([o.morphTargetInfluences, index]);
      }
    });
    this.wear(set, helm, opts);
    this.feet = [bones.ball_l, bones.ball_r];
    this.hips = bones.pelvis;
    this.chest = bones.spine_04;
    this.hand = bones.hand_r;
    this.arm = bones.lowerarm_l;
    this.body.updateMatrixWorld(true);
    // two points on the blade, in the hand's own space (the file has them in Blender's axes)
    this.blade = this.data.blade.map(([x, y, z]) => this.hand.worldToLocal(new THREE.Vector3(x, z, -y)));

    this.bones = bones;
    this.recorded = new Map(Object.values(bones).map((o) => [o, o.quaternion.clone()]));
    this.mixer = new THREE.AnimationMixer(this.body);
    const clip = (name) => gltf.animations.find((c) => c.name === name);
    this.loops = LOOPS.map((name) => {
      const action = this.mixer.clipAction(clip(name));
      action.play();
      action.timeScale = 0; // all times are set by hand
      return { name, action, weight: name === 'idle' ? 1 : 0, length: clip(name).duration, ground: this.data.speeds[name] };
    });
    this.shots = {};
    for (const name of SHOTS) {
      const action = this.mixer.clipAction(clip(name));
      action.setLoop(THREE.LoopOnce);
      action.clampWhenFinished = true;
      this.shots[name] = { name, action, weight: 0, frames: Math.round(clip(name).duration * FPS) };
    }
    // the guard only holds the guarding arm; a large weight wins those bones over whatever the body does.
    // With a shield it is the left arm; with only a sword, the right arm raised across him.
    const guard = clip('block').clone();
    guard.tracks = guard.tracks.filter((t) => /^(clavicle|upperarm|lowerarm|hand|upperarm_twist_0\d|lowerarm_twist_0\d)_l\./.test(t.name));
    this.guardArm = this.mixer.clipAction(guard);
    this.guardArm.play();
    this.guardArm.setEffectiveWeight(0);
    const swordGuard = clip('block').clone();
    swordGuard.tracks = swordGuard.tracks.filter((t) => /^(clavicle|upperarm|lowerarm|hand|upperarm_twist_0\d|lowerarm_twist_0\d)_r\./.test(t.name));
    this.swordGuardArm = this.mixer.clipAction(swordGuard);
    this.swordGuardArm.play();
    this.swordGuardArm.setEffectiveWeight(0);

    this.radius = 0.36;
    this.velocity = new THREE.Vector3();
    this.push = new THREE.Vector3();
    this.want = { x: 0, z: 0, face: 0 }; // ground velocity and the way to face
    this.walked = 0; // how far through a pair of steps
    this.reset();
  }

  /** `hide`: [part, kind] pairs to leave off (a peasant has no steel knee-cops). They come back next time he is dressed. */
  wear(set, helm, { hide = [] } = {}) {
    const hidden = new Set(hide.map((h) => (Array.isArray(h) ? h.join(':') : h)));
    this.body.traverse((o) => {
      if (!o.isMesh) return;
      const { part } = o.userData;
      o.userData.kind ??= /^(?:k-)?(\w+)/.exec(o.material.name)?.[1]; // props hung on bones (a crown) have plain materials: leave them
      if (part === 'GreatHelm') o.visible = helm === 'great';
      else if (part === 'NasalHelm') o.visible = helm === 'nasal';
      else if (['Beard', 'Brow', 'Face', 'Mustache'].includes(part)) o.visible = helm !== 'great';
      if (hidden.has(part) || hidden.has(`${part}:${o.userData.kind}`)) o.visible = false; // a bare part ('Shield') leaves the whole part off
      else if (part === 'Armour') o.visible = true; // redressed men get their knee-cops back
      if (set[o.userData.kind]) o.material = set[o.userData.kind];
    });
  }

  reset({ health = 100, tempo = 1, at, face = 0 } = {}) {
    this.full = this.health = health;
    this.tempo = tempo;
    this.stamina = 100;
    this.sinceEffort = this.sinceGuard = 9;
    this.guarding = false;
    this.guardUp = 0;
    this.dead = false;
    this.fallen = undefined;
    this.beaten = 0; // blows taken in a row
    this.queued = null;
    this.speed = 0;
    this.velocity.set(0, 0, 0);
    this.push.set(0, 0, 0);
    if (at) this.position.copy(at);
    this.heading = this.want.face = this.object.rotation.y = face;
    this.want.x = this.want.z = 0;
    this.shot = null;
    for (const s of Object.values(this.shots)) {
      s.weight = 0;
      s.action.stop();
    }
    this.mood = this.shout = 0;
  }

  get position() {
    return this.object.position;
  }
  get frame() {
    return this.shot ? this.shot.action.time * FPS : 0;
  }
  get swing() {
    return this.shot?.swingName ? SWINGS[this.shot.swingName] : undefined;
  }
  /** Winding up or in the middle of a cut that can still land. */
  get threatening() {
    return this.shot?.name === 'wind' || !!(this.swing && this.frame < this.swing.hit[1]);
  }
  get rolling() {
    return this.shot?.name === 'roll' && this.frame > 1 && this.frame < 17;
  }
  get helpless() {
    return this.dead || ['hit1', 'hit2', 'jolt', 'death'].includes(this.shot?.name);
  }
  /** Nothing going on, or far enough through a move to begin another. */
  get free() {
    if (this.dead) return false;
    if (!this.shot) return true;
    if (this.swing) return this.frame >= this.swing.free;
    return this.shot.name === 'roll' && this.frame > 21;
  }

  start(name, { rate = 1, fade = 0.09, from = 0 } = {}) {
    const swing = SWINGS[name];
    const s = this.shots[swing?.clip ?? name];
    s.swingName = swing ? name : undefined;
    s.action.reset();
    s.action.time = from / FPS;
    s.action.play();
    s.rate = rate;
    this.fade = fade;
    this.shot = s;
    this.landed = this.whistled = false;
    this.travelled = null;
    this.queued = null;
  }

  effort(cost) {
    this.stamina = Math.max(0, this.stamina - cost);
    this.sinceEffort = 0;
  }

  /** Cuts, or asks for the next cut to follow the one under way. */
  attack() {
    if (this.dead || this.stamina < 6) return;
    if (this.free) {
      this.cut(this.speed > 3.2 ? 'charge' : (this.swing && NEXT[this.shot.swingName]) || 'cut1');
    } else if (this.swing) {
      if (this.frame > 7) this.queued = NEXT[this.shot.swingName] ?? 'cut1';
    } else if (this.shot.name === 'roll') this.queued = 'cut1';
  }

  /** A thrust or a backhand: now if free, or queued behind the swing under way. */
  special(name, least) {
    if (this.dead || this.stamina < least) return false;
    if (this.free) return this.cut(name), true;
    if (this.swing && this.frame > 7) return (this.queued = name), true;
    if (this.shot?.name === 'roll') return (this.queued = name), true;
    return false;
  }
  thrust() {
    return this.special('thrust', 12);
  }
  backcut() {
    return this.special('backcut', 9);
  }
  /** Drops the heavy wind-up into a quick cut: the feint. */
  feint() {
    if (this.shot?.name !== 'wind' || this.stamina < 8) return false;
    this.cut('cut1');
    return true;
  }

  cut(name) {
    const chained = this.swing;
    this.lunge = SWINGS[name].lunge ?? 1;
    this.start(name, { rate: 1.18 * this.tempo, fade: chained ? 0.12 : 0.08, from: name === 'heavy' ? 2 : chained ? 3 : 1 });
    this.effort(SWINGS[name].cost);
    return true;
  }

  /** Draws back for a heavy blow; `release` lets it go. */
  heavy() {
    if (!this.free || this.stamina < 14) return false;
    this.start('wind', { rate: 1.05 * this.tempo, fade: 0.12 });
    this.letGo = false;
    return true;
  }
  release() {
    this.letGo = true;
  }

  dodge(x, z) {
    const early = this.swing && this.frame < 8; // may still back out of a cut
    if (this.dead || this.stamina < 10 || !(this.free || early || this.shot.name === 'wind')) return false;
    if (Math.hypot(x, z) < 0.1) [x, z] = [-Math.sin(this.heading), -Math.cos(this.heading)];
    this.rollWay = Math.atan2(x, z);
    this.start('roll', { rate: 1.32, fade: 0.07 });
    this.effort(20);
    return true;
  }

  guard(on) {
    on &&= this.stamina > 4;
    if (on && !this.guarding) this.sinceGuard = 0;
    this.guarding = on;
  }
  get canCover() {
    return this.guarding && !this.dead && (!this.shot || this.shot.name === 'jolt');
  }
  /** The guard is really up, not just asked for: shield if he has one, sword if he has not. */
  get covered() {
    return this.canCover && this.guardUp > 0.45;
  }
  get shieldGuarding() {
    return this.covered && this.shieldOn !== false;
  }
  get swordGuarding() {
    return this.covered && this.shieldOn === false;
  }

  /** Knocks him about: `way` is the direction of the blow. */
  suffer(kind, way, force) {
    this.start(kind, { rate: kind === 'jolt' ? 1.35 : 1, fade: 0.05 });
    this.push.set(Math.sin(way), 0, Math.cos(way)).multiplyScalar(force);
  }

  update(dt, { collide, height, onStep, onSwing }) {
    this.sinceEffort += dt;
    this.sinceGuard += dt;
    if (this.sinceEffort > 0.55 && !this.dead) this.stamina = Math.min(100, this.stamina + (this.guarding ? 13 : (this.staminaRegen ?? 30)) * dt);
    const p = this.position;
    let turn = 9;
    let wantX = this.want.x;
    let wantZ = this.want.z;
    let rolling = false;

    if (this.shot) {
      const s = this.shot;
      s.action.time = Math.min(s.action.getClip().duration, s.action.time + dt * s.rate);
      const f = this.frame;
      const { swing } = this;
      wantX = wantZ = 0;
      turn = 0;
      if (swing) {
        turn = f < swing.hit[0] ? swing.turn : 0.8;
        if (!this.whistled && f > swing.hit[0] - 2) {
          this.whistled = true;
          onSwing?.(this, swing);
        }
        if (this.queued && f >= swing.chain) {
          if (this.stamina > 6) this.cut(this.queued);
          else this.queued = null;
        }
      } else if (s.name === 'wind') {
        turn = 7;
        if (f >= s.frames - 0.5 && this.letGo) this.cut('heavy');
      } else if (s.name === 'roll') {
        rolling = true;
        const k = f / s.frames;
        const pace = 5.4 * clamp(1 - (k - 0.62) / 0.3, 0, 1);
        wantX = Math.sin(this.rollWay) * pace;
        wantZ = Math.cos(this.rollWay) * pace;
        this.heading += wrap(this.rollWay - this.heading) * (1 - Math.exp(-24 * dt));
        if (this.queued && f > 20) this.cut(this.queued);
      }
      this.travel(p);
      const over = this.frame >= this.shot.frames - 0.6;
      const leaving = this.free && (Math.hypot(this.want.x, this.want.z) > 0.3 || this.guarding);
      if (!['death', 'wind'].includes(this.shot.name) && (over || leaving)) {
        this.shot = null;
        this.fade = 0.2;
      }
    }

    if (turn && !this.dead) this.heading += wrap(this.want.face - this.heading) * (1 - Math.exp(-turn * dt));
    const slow = this.canCover ? 0.62 : 1;
    this.velocity.x = damp(this.velocity.x, wantX * slow, rolling ? 30 : 9, dt);
    this.velocity.z = damp(this.velocity.z, wantZ * slow, rolling ? 30 : 9, dt);
    this.push.multiplyScalar(Math.exp(-7 * dt));
    p.addScaledVector(this.velocity, dt).addScaledVector(this.push, dt);
    collide(p, this.radius);
    const ground = height(p.x, p.z, p.y);
    if (ground < p.y - 0.5) p.y = Math.max(ground, p.y - (this.fall += 9.8 * dt) * dt);
    else {
      p.y = ground;
      this.fall = 0;
    }
    this.speed = Math.hypot(this.velocity.x, this.velocity.z);
    this.object.rotation.y = this.heading;
    this.pose(dt, onStep);
    this.play(dt);
    if (this.shapes.size) this.express(dt);
  }

  /** The mixer only writes bones whose recorded pose changes: whatever `limbs.js` turned since then is turned back first. */
  play(dt) {
    for (const [o, q] of this.recorded) o.quaternion.copy(q);
    this.mixer.update(dt);
    for (const [o, q] of this.recorded) q.copy(o.quaternion);
  }

  /** The ground a clip covers was taken out of it when it was made; it is given back here. */
  travel(p) {
    const path = this.data.travel[this.shot.name];
    if (!path) return;
    const i = clamp(Math.floor(this.frame), 0, path.length - 1);
    const j = Math.min(i + 1, path.length - 1);
    const gone = [0, 1].map((a) => lerp(path[i][a], path[j][a], this.frame - i));
    if (this.travelled) {
      let ahead = gone[0] - this.travelled[0];
      const side = gone[1] - this.travelled[1];
      if (ahead > 0 && this.swing) ahead *= this.swing.back ? -0.6 : this.lunge ?? 1; // further when the other man is just out of reach; a backhand steps away instead
      p.x += Math.sin(this.heading) * ahead + Math.cos(this.heading) * side;
      p.z += Math.cos(this.heading) * ahead - Math.sin(this.heading) * side;
    }
    this.travelled = gone;
  }

  /** Weighs all the clips against each other. */
  pose(dt, onStep) {
    const { x, z } = this.velocity;
    const sin = Math.sin(this.heading);
    const cos = Math.cos(this.heading);
    const ahead = x * sin + z * cos;
    const side = x * cos - z * sin; // to his left
    const moving = clamp((this.speed - 0.08) / 0.5, 0, 1);
    const share = moving / (Math.abs(ahead) + Math.abs(side) + 1e-6);
    const run = clamp((ahead - 1.9) / 0.9, 0, 1);
    const target = {
      idle: 1 - moving,
      walk: share * Math.max(0, ahead) * (1 - run),
      run: share * Math.max(0, ahead) * run,
      back: share * Math.max(0, -ahead),
      left: share * Math.max(0, side),
      right: share * Math.max(0, -side),
    };

    const shots = Object.values(this.shots);
    let sum = 0;
    for (const s of shots) {
      const step = dt / Math.max(0.02, this.fade ?? 0.1);
      const was = s.weight;
      s.weight = clamp(was + (s === this.shot ? step : -step), 0, 1);
      if (was > 0 && s.weight === 0) s.action.stop();
      sum += s.weight;
    }
    for (const s of shots) {
      if (!s.weight) continue;
      s.action.paused = true; // its time is set by hand
      s.action.setEffectiveWeight(s.weight / Math.max(1, sum));
    }

    let ground = 0;
    let length = 0;
    let walking = 0;
    let all = 0;
    for (const l of this.loops) {
      l.weight = damp(l.weight, target[l.name], 11, dt);
      all += l.weight;
      if (l.name === 'idle') continue;
      ground += l.ground * l.weight;
      length += l.length * l.weight;
      walking += l.weight;
    }
    if (walking > 0.01) {
      const before = this.walked;
      this.walked += (clamp(this.speed / (ground / walking), 0.5, 1.75) / (length / walking)) * dt;
      if (moving > 0.5 && !this.shot && Math.floor(before * 2) !== Math.floor(this.walked * 2)) onStep?.(this, this.speed);
      this.walked %= 1;
    }
    for (const l of this.loops) {
      l.action.time = l.name === 'idle' ? (l.action.time + dt) % l.length : this.walked * l.length;
      l.action.setEffectiveWeight((l.weight / (all || 1)) * Math.max(0, 1 - sum));
    }

    this.guardUp = damp(this.guardUp, this.canCover ? 1 : 0, this.canCover ? 22 : 14, dt);
    const g = this.guardUp;
    this.guardArm.setEffectiveWeight(0);
    this.swordGuardArm.setEffectiveWeight(0);
    (this.shieldOn === false ? this.swordGuardArm : this.guardArm).setEffectiveWeight(g < 0.01 ? 0 : g / Math.max(0.03, 1 - g));
  }

  /** The face under the open helm. */
  express(dt) {
    this.nextBlink = (this.nextBlink ?? 2) - dt;
    if (this.nextBlink < -0.16) this.nextBlink = 1.5 + Math.random() * 3;
    const blink = this.nextBlink < 0 ? Math.sin((Math.PI * -this.nextBlink) / 0.16) : 0;
    this.pain = damp(this.pain ?? 0, this.helpless && this.shot?.name !== 'jolt' ? 1 : 0, 14, dt);
    this.shout = damp(this.shout, 0, 5, dt);
    this.strain = damp(this.strain ?? 0, this.swing ? 0.8 : this.mood, 10, dt);
    const both = (name, value) => ({ [`${name}Left`]: value, [`${name}Right`]: value });
    const face = {
      ...both('eyeBlink', this.dead ? 1 : Math.max(blink, this.pain * 0.75)),
      ...both('eyeSquint', this.strain * 0.6),
      ...both('browDown', Math.max(this.strain, this.pain)),
      ...both('mouthStretch', this.pain * 0.6 + this.shout * 0.3),
      ...both('noseSneer', this.strain * 0.35 + this.pain * 0.4),
      jawOpen: Math.max(this.shout * 0.5, this.pain * 0.25),
    };
    for (const name in face) for (const [influences, index] of this.shapes.get(name) ?? []) influences[index] = clamp(face[name], 0, 1);
  }

  /** World position on the blade: 0 near the guard, 1 near the point. */
  bladeAt(k, out) {
    return this.hand.localToWorld(out.lerpVectors(this.blade[0], this.blade[1], k));
  }
}

const _way = new THREE.Vector3();

/** Lands the swing of `from` on `to`. Returns null, or what came of it: hit, blocked, parried, broken or killed. */
export function strike(from, to) {
  const { swing, frame } = from;
  if (!swing || from.landed || to.dead || to.rolling) return null;
  if (frame < swing.hit[0] + 1.5 || frame > swing.hit[1]) return null;
  _way.subVectors(to.position, from.position);
  const { y } = _way;
  _way.y = 0;
  const way = Math.atan2(_way.x, _way.z);
  if (_way.length() > (swing.reach ?? from.reach) || Math.abs(y) > 1.6 || Math.abs(wrap(way - from.heading)) > 0.95) return null;
  from.landed = true;

  // A shield covers a wide arc cheaply; a sword covers less, costs more to hold against a blow, and a thrust slips past it held — parry it late or not at all.
  if (to.covered && Math.abs(wrap(way + Math.PI - to.heading)) < (to.shieldOn === false ? 0.85 : 1.25)) {
    if (to.sinceGuard < (to.shieldOn === false ? 0.3 : 0.24)) {
      from.suffer('hit2', way + Math.PI, 1.6);
      from.effort(20);
      to.stamina = Math.min(100, to.stamina + 20);
      return 'parried';
    }
    if (to.shieldOn === false && swing.stab) return wound(to, way, swing.damage * 0.5, swing.heavy);
    to.effort(swing.damage * (swing.heavy ? (to.shieldOn === false ? 2.1 : 1.6) : to.shieldOn === false ? 1.3 : 1.05) * (to.shieldOn === false ? 1 : (to.guardMul ?? 1)));
    if (to.stamina <= 0) {
      to.suffer('hit2', way, 2.4);
      return 'broken';
    }
    to.suffer('jolt', way, swing.heavy ? 2.6 : 1.5);
    return 'blocked';
  }

  return wound(to, way, swing.damage * (from.power ?? 1) * (from.damageMul ?? 1), swing.heavy);
}

/** Takes the damage and shows it: `hit` or `killed`. */
function wound(to, way, damage, heavy) {
  damage *= to.defence ?? 1; // harness and gambeson bought in town
  to.health = Math.max(to.yields ? 1 : 0, to.health - damage);
  to.beaten++;
  if (to.yields && to.health <= 1) to.yielded = true; // a man who gives up instead of dying
  if (to.health <= 0) {
    to.dead = true;
    to.guarding = false;
    to.fallen = 0;
    to.heading = way + Math.PI;
    to.suffer('death', way, 1.4);
    return 'killed';
  }
  // a steady man swings through a light cut
  if (!(to.steady && to.swing && !heavy)) to.suffer(heavy ? 'hit2' : 'hit1', way, heavy ? 2.2 : 1.1);
  return 'hit';
}

/** An arrow flying in direction `way` gets to `to`. Returns what came of it, as `strike` does. */
export function pierce(to, way, damage, heavy) {
  if (to.shieldGuarding && Math.abs(wrap(way + Math.PI - to.heading)) < 1.1) { // a sword held up does not stop an arrow
    to.effort(damage * 0.55);
    if (to.stamina <= 0) {
      to.suffer('hit2', way, 1.6);
      return 'broken';
    }
    to.suffer('jolt', way, 0.8);
    return 'blocked';
  }
  return wound(to, way, damage, heavy);
}
