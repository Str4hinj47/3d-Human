import * as THREE from 'three';
import { Archer, FULL } from './archer.js';
import { ARROW } from './bow.js';
import { lob } from './arrows.js';
import { CROWN, HALL, KING, REBEL, REBELS, WATCH } from './coats.js';
import { Fighter, REACH, strike } from './fighter.js';
import { Rival } from './rival.js';
import { hang } from './yard.js';

// The king's men and the rebels: who they are, what they see, and whom they fight. They are the same Fighters as the player's
// knight, in a lighter model. A man of the king's walks his beat until he has seen enough of an enemy; then he calls the others.

const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const between = (a, b) => a + Math.random() * (b - a);
const far = (a, b) => Math.hypot(b.x - a.x, b.z - a.z);
const V = () => new THREE.Vector3();
const [_a, _b, _c] = [V(), V(), V()];

/** `eyes`: how far he sees; `call`: how far his shout carries. */
export const KINDS = {
  watchman: { look: WATCH, helm: 'nasal', health: 55, skill: 0.12, tempo: 0.78, power: 0.6, eyes: 17, call: 22 },
  guard: { look: CROWN, helm: 'great', health: 85, skill: 0.35, tempo: 0.82, power: 0.7, eyes: 21, call: 28 },
  halberdier: { look: CROWN, helm: 'nasal', health: 80, skill: 0.3, tempo: 0.74, power: 0.95, eyes: 21, call: 28, halberd: true },
  archer: { look: CROWN, helm: 'nasal', health: 50, skill: 0.15, tempo: 0.8, power: 0.55, eyes: 62, call: 40, bow: true },
  hallguard: { look: HALL, helm: 'great', health: 130, skill: 0.6, tempo: 0.88, power: 0.85, eyes: 24, call: 30, steady: true },
  banner: { look: CROWN, helm: 'great', health: 90, skill: 0.35, tempo: 0.82, power: 0.7, eyes: 24, call: 0, banner: true },
  king: { look: KING, helm: 'great', health: 300, skill: 0.85, tempo: 0.95, power: 1, eyes: 30, call: 40, steady: true, crown: true },
  rebel: { look: REBEL, helm: 'none', health: 95, skill: 0.3, tempo: 0.82, power: 0.75, eyes: 16, call: 0, side: 'rebel' }, // farmers: no helm, patched clothes
};

function crown(gold) {
  const g = new THREE.Group();
  const add = (geometry) => {
    const n = geometry.attributes.position.count;
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(n * 3).fill(1), 3));
    const m = new THREE.Mesh(geometry, gold);
    m.castShadow = true;
    g.add(m);
  };
  add(new THREE.CylinderGeometry(0.128, 0.122, 0.045, 28, 1, true));
  add(new THREE.TorusGeometry(0.123, 0.007, 8, 28).rotateX(Math.PI / 2).translate(0, -0.022, 0));
  for (let i = 0; i < 8; i++) add(new THREE.ConeGeometry(0.024, 0.075, 4).translate(0, 0.05, 0.127).rotateY((i * Math.PI) / 4));
  return g;
}

/** What he carries besides sword and shield; men with the same gear take each other's place. */
const gearOf = (k) => (k.banner ? 'banner' : k.bow ? 'bow' : k.halberd ? 'halberd' : k.crown ? 'crown' : '');

class Soldier {
  /** `f`: a Fighter who has not moved yet. */
  constructor(f, gear, { king, wanderer, scene, time }) {
    this.f = f;
    this.gear = gear;
    this.eye = V();
    f.object.updateMatrixWorld(true);
    if (gear === 'bow') this.archer = new Archer(f);
    if (gear === 'halberd') {
      const hold = new THREE.Group();
      hold.position.copy(f.blade[0]);
      hold.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), V().subVectors(f.blade[1], f.blade[0]).normalize());
      hold.add(king.things.halberd.clone());
      f.hand.add(hold);
    }
    if (gear === 'crown') {
      const c = crown(king.looks.gold);
      f.bones.head.getWorldPosition(c.position).add(_a.set(0, 0.2, 0.015));
      f.object.add(c);
      f.object.updateMatrixWorld(true);
      f.bones.head.attach(c);
    }
    if (gear === 'banner') {
      const wood = new THREE.MeshStandardMaterial({ color: '#3d2a1a', roughness: 0.95 });
      wanderer(wood);
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.052, 4.7, 10).translate(0, 2.15, 0), wood);
      pole.position.set(-0.52, 0, 0.22);
      pole.castShadow = pole.receiveShadow = true;
      const cloth = hang(scene, CROWN, new THREE.Vector3(-0.52, 4.35, 0.22), time, { w: 1.05, h: 2.35, arms: false }); // not wanderer(): its wave already declares `time`
      this.banner = new THREE.Group();
      this.banner.add(pole, cloth);
      f.object.add(this.banner);
    }
    f.body.traverse((o) => o.isMesh && wanderer(o.material));
  }

  /** Dresses him and puts him at his post. */
  muster(kind, { at, face = 0, beat, tag, name, health, look, awake = false }, troop) {
    const k = (this.kind = { ...KINDS[kind], ...(health && { health }), ...(look && { look }) });
    if (kind === 'rebel' && !look) k.look = REBELS[Math.floor(Math.random() * REBELS.length)]; // no two farmers dressed alike
    const { f } = this;
    f.wear(troop.setOf(k.look), k.helm, k.look.peasant ? { hide: [['Armour', 'steel']] } : undefined);
    f.reset({ health: k.health, tempo: k.tempo, at, face });
    f.power = k.power;
    f.steady = k.steady;
    f.side = this.side = k.side ?? 'king';
    f.radius = 0.36;
    f.reach = k.halberd ? 2.7 : REACH;
    f.fallen = undefined;
    f.object.visible = this.here = true;
    this.name = name;
    this.tag = tag;
    this.home = at.clone();
    this.homeFace = face;
    this.beat = beat; // points he walks between
    this.leg = 0;
    this.rest = between(0, 3);
    this.state = awake ? 'fight' : 'calm'; // calm, look (has noticed something), fight
    this.seen = awake ? 1 : 0; // how sure he is
    this.lost = 0; // seconds since he last saw his foe
    this.last = V().copy(at);
    this.foe = null;
    this.mind = new Rival(f, k.skill);
    this.coming = false;
    this.path = null; // where the army goes
    this.owed = 0;
    this.next = Math.random() * 0.25;
    this.holds = false; // stays where he is told
    this.cart = this.escort = null;
    this.edge = k.bow ? troop.king.towerAt(at) : null; // an archer on a tower stands at its parapet, or he sees nothing below
    if (this.edge) {
      f.position.x = this.edge.x + Math.sin(face) * this.edge.r;
      f.position.z = this.edge.z + Math.cos(face) * this.edge.r;
      this.home.copy(f.position);
    }
    this.duel = false; // stands and waits for one man
    this.spilled = false; // a dead archer's arrows are still to be taken from beside him
    this.held = false; // a prisoner in the cage: a rebel, but he cannot fight yet
    if (this.banner) this.banner.visible = true;
    f.yields = f.yielded = false;
    f.object.scale.setScalar(1);

    if (k.bow) {
      this.archer.reset('bow');
      this.pause = between(0.3, 2);
    }
    if (k.halberd) f.body.traverse((o) => (o.userData.part === 'Sword' || o.userData.part === 'Shield') && (o.visible = false));
    if (this.gear === 'banner') f.body.traverse((o) => o.userData.part === 'Shield' && (o.visible = false));
    return this;
  }

  get alive() {
    return !this.f.dead && this.here;
  }
  get awake() {
    return this.alive && this.state === 'fight';
  }

  /** Walks to a point; returns true when there. */
  go(to, pace, near = 0.6) {
    const { f } = this;
    const dx = to.x - f.position.x;
    const dz = to.z - f.position.z;
    const d = Math.hypot(dx, dz);
    if (d < near) return true;
    f.want.face = Math.atan2(dx, dz);
    f.want.x = (dx / d) * pace;
    f.want.z = (dz / d) * pace;
    return false;
  }
}

export class Troop {
  /** `on`: what the rest of the game wants to know: blow, alarm, loose, fallen. */
  constructor({ model, scene, setOf, wanderer, world, king, arrows, on, time }) {
    Object.assign(this, { model, scene, setOf, wanderer, world, king, arrows, on, time });
    this.all = [];
    this.spare = [];
    this.turn = 0;
  }

  add(kind, options) {
    const gear = gearOf(KINDS[kind]);
    let s = this.spare.find((o) => o.gear === gear);
    if (s) this.spare.splice(this.spare.indexOf(s), 1);
    else {
      const f = new Fighter(this.model, this.setOf(KINDS[kind].look), KINDS[kind].helm);
      this.scene.add(f.object);
      s = new Soldier(f, gear, this);
    }
    s.muster(kind, options, this);
    this.all.push(s);
    return s;
  }

  /** Sends men away: all, or those for whom `which` is true. */
  dismiss(which = () => true) {
    this.all = this.all.filter((s) => {
      if (!which(s)) return true;
      this.arrows.clear(s.f);
      s.f.object.visible = s.here = false;
      s.foe = null;
      this.spare.push(s);
      return false;
    });
  }
  with(tag) {
    return this.all.filter((s) => s.tag === tag && s.alive);
  }
  /** The king's men who are after the player or his friends. */
  get hostile() {
    return this.all.filter((s) => s.side === 'king' && s.awake);
  }

  rouse(s, at, quiet) {
    if (!s.alive || s.state === 'fight' || s.held) return;
    s.state = 'fight';
    s.seen = 1;
    s.lost = 0;
    s.last.copy(at);
    if (quiet || s.side !== 'king') return;
    this.on.alarm(s);
    for (const o of this.all) {
      if (o === s || o.side !== s.side || !o.alive || o.state === 'fight' || far(o.f.position, s.f.position) > s.kind.call) continue;
      if (Math.abs(o.f.position.y - s.f.position.y) > 6 && !o.kind.bow) continue; // the guards on the walls stay there
      o.wake = between(0.4, 1.4);
      o.last.copy(at);
    }
  }

  /** How much of `who` this man sees at this moment, 0 to 1. */
  sight(s, who) {
    const { f, kind } = s;
    const d = far(f.position, who.position);
    if (d > kind.eyes) return 0;
    const off = Math.abs(wrap(Math.atan2(who.position.x - f.position.x, who.position.z - f.position.z) - f.heading));
    if (d > 2.6 && off > (s.cart || s.escort ? 3.2 : s.state === 'calm' ? 1.05 : 1.5)) return 0;
    s.eye.copy(f.position).y += 1.62;
    _a.copy(who.position).y += 1.25;
    if (!this.king.sees(s.eye, _a)) return 0;
    const near = 1 - d / kind.eyes;
    // someone who walks is much harder to notice than someone who runs or rides
    return (0.12 + near * near * 2.4) * (kind.bow && s.state === 'calm' ? 0.8 : 1) * (who.speed > 2.6 ? 1.5 : who.speed > 0.4 ? 0.7 : 0.5);
  }

  /** `player`: his Fighter, `hidden`: nobody may notice him. */
  update(dt, player, { camera, hidden, peace }) {
    this.turn++;
    const { all } = this;
    const eye = camera.position;
    // who fights whom, and whose turn it is to go at the player
    const against = all.filter((s) => s.foe === player && s.alive && !s.kind.bow);
    const busy = against.find((s) => s.coming);
    all.forEach((s, i) => {
      const { f } = s;
      const away = f.position.distanceTo(eye);
      f.object.visible = away < 190;
      s.owed += dt;
      // men far off move in fewer, longer steps
      const every = away < 32 || s.cart ? 1 : away < 75 ? 2 : away < 190 ? 4 : 12;
      if (this.turn % every !== i % every) return;
      const step = Math.min(0.12, s.owed);
      s.owed = 0;
      if (!f.dead) {
        f.want.x = f.want.z = 0;
        this.think(s, step, player, hidden, peace, !busy || busy === s);
      }
      if (s.cart) f.want.face = s.cart.heading; // he stands on it, see carts.js
      if (s.banner) s.banner.visible = !f.dead;
      f.update(step, s.cart ? s.cart.deck(s) : this.world);
      if (s.kind.bow && !f.dead) this.shoot(s, step);
      if (s.kind.bow && f.dead && !s.spilled) {
        // his quiver empties beside him: take the arrows before the next fight needs them
        s.spilled = true;
        this.arrows.spill(f.position, this.world.height, Math.floor(FULL / 2));
        s.archer?.quiver.show(0);
      }
      if (f.fallen !== undefined && (f.fallen += step) > 0.85) {
        f.fallen = undefined;
        this.on.fallen(f);
      }
    });
    this.part(player);
  }

  /** Nobody stands in another man. */
  part(player) {
    const men = [...this.all.filter((s) => s.alive && !s.cart).map((s) => s.f), ...(this.skipPlayer ? [] : [player])];
    for (let i = 0; i < men.length; i++) {
      for (let j = i + 1; j < men.length; j++) {
        const p = men[i].position;
        const q = men[j].position;
        const dx = q.x - p.x;
        const dz = q.z - p.z;
        if (Math.abs(dx) > 0.75 || Math.abs(dz) > 0.75 || Math.abs(p.y - q.y) > 1.5) continue;
        const d = Math.hypot(dx, dz) || 0.01;
        if (d >= 0.72) continue;
        const k = (0.72 - d) / d / 2;
        for (const [m, sign] of [[men[i], -1], [men[j], 1]]) {
          m.position.x += dx * k * sign;
          m.position.z += dz * k * sign;
          this.world.collide(m.position, m.radius);
        }
      }
    }
  }

  think(s, dt, player, hidden, peace, mayStrike) {
    const { f, kind } = s;
    if (s.held) {
      f.guard(false);
      if (s.cart) f.want.face = s.cart.heading;
      return;
    }
    if (s.duel) {
      f.guard(false);
      f.want.face = Math.atan2(player.position.x - f.position.x, player.position.z - f.position.z);
      return;
    }
    if (s.wake && (s.wake -= dt) <= 0) {
      s.wake = 0;
      this.rouse(s, s.last, true);
    }
    // whom does he see? Not every man at every step: looking past walls costs time
    s.next -= dt;
    if (s.next <= 0 && !peace) {
      s.next = 0.18 + Math.random() * 0.1;
      const foes = s.side === 'king' ? [...(player.dead || hidden ? [] : [player]), ...this.all.filter((o) => o.side === 'rebel' && !o.held && o.alive).map((o) => o.f)] : this.all.filter((o) => o.side === 'king' && o.alive && (!o.kind.bow || Math.abs(o.f.position.y - f.position.y) < 3)).map((o) => o.f);
      let best = null;
      let most = Infinity;
      for (const o of foes) {
        const d = far(f.position, o.position) + (o === s.foe ? -2.5 : 0) + (kind.bow ? 0 : Math.abs(o.position.y - f.position.y) * 6);
        if (d > kind.eyes || d > most) continue;
        const k = this.sight(s, o);
        if (!k) continue;
        most = d;
        best = [o, k];
      }
      if (best) {
        s.last.copy(best[0].position);
        s.lost = 0;
        if (s.state !== 'fight') {
          s.seen += best[1] * 0.23;
          if (s.state === 'calm' && s.seen > 0.3) {
            s.state = 'look';
            this.on.notice(s);
          }
          if (s.seen >= 1 || s.side === 'rebel') this.rouse(s, s.last);
        }
        if (s.state === 'fight') s.foe = best[0];
      } else {
        s.lost += 0.23;
        if (s.state !== 'fight') s.seen = Math.max(0, s.seen - 0.05);
        if (s.foe && (s.foe.dead || s.lost > (s.side === 'rebel' ? 1.5 : 9))) s.foe = null;
      }
    }
    f.guard(false);
    s.coming = false;

    if (s.state === 'fight') {
      const { foe } = s;
      if (foe && !foe.dead) {
        const d = far(f.position, foe.position);
        if (kind.bow && (d > 5 || Math.abs(foe.position.y - f.position.y) > 2)) {
          const way = Math.atan2(foe.position.x - f.position.x, foe.position.z - f.position.z);
          if (s.edge) {
            // along the parapet to where he can look down at him
            const a = Math.atan2(foe.position.x - s.edge.x, foe.position.z - s.edge.z);
            _c.set(s.edge.x + Math.sin(a) * s.edge.r, 0, s.edge.z + Math.cos(a) * s.edge.r);
            s.go(_c, 2.2, 0.5);
          }
          f.want.face = way - 0.62;
          return;
        }
        if (s.cart) return;
        const level = Math.abs(foe.position.y - f.position.y) < 2.5;
        if (s.lost > 0.6 || !level) {
          if (s.holds || !level) f.want.face = Math.atan2(s.last.x - f.position.x, s.last.z - f.position.z);
          else if (s.go(s.last, 3.4, 1)) s.lost += dt * 3;
          return;
        }
        const close = this.all.filter((o) => o !== s && o.alive && far(o.f.position, f.position) < 3).map((o) => o.f);
        s.coming = s.mind.think(dt, foe, foe === player ? mayStrike && !hidden : true, close);
        return;
      }
      if (s.side === 'king' && s.lost > 7) {
        s.state = 'look'; // gives up, but not at once
        s.seen = 0.55;
      } else if (s.side === 'king' && !kind.bow && !s.holds) s.go(s.last, 3, 1.5);
      if (s.side === 'rebel') s.state = 'calm';
      return;
    }

    if (s.side === 'rebel') return this.march(s);
    if (s.state === 'look') {
      f.want.face = Math.atan2(s.last.x - f.position.x, s.last.z - f.position.z);
      if (s.seen > 0.55 && !kind.bow && !s.holds) s.go(s.last, 1.5, 3);
      if (s.seen < 0.15) s.state = 'calm';
      return;
    }
    if (s.escort) {
      const { cart, x, z } = s.escort;
      s.go(cart.on([x, z], _c), far(f.position, _c) > 2 ? 3 : 1.9, 0.35);
      return;
    }
    // his beat, or his post
    if (s.rest > 0) {
      s.rest -= dt;
      f.want.face = (s.beat && s.leg !== undefined ? s.restFace ?? f.want.face : s.homeFace) + Math.sin(s.rest * 0.9) * (kind.bow ? 0.9 : 0.6);
      return;
    }
    if (!s.beat) {
      if (far(f.position, s.home) > 0.7) s.go(s.home, 1.6);
      else s.rest = 6;
      return;
    }
    const to = s.beat[s.leg % s.beat.length];
    if (s.go(to, 1.45, 0.8)) {
      s.leg++;
      s.rest = between(1.5, 4);
      s.restFace = f.heading;
    }
  }

  /** The rebels go along their way as far as they may, and stay together. */
  march(s) {
    const { f } = s;
    if (!s.path) {
      if (far(f.position, s.home) > 1) s.go(s.home, 1.9);
      else f.want.face = s.homeFace;
      return;
    }
    const goal = s.path[Math.min(s.leg, s.path.length - 1)];
    const i = this.all.indexOf(s);
    _c.set(goal.x + ((i % 3) - 1) * (goal.wide ?? 1.3), 0, goal.z + (Math.floor(i / 3) % 4) * 1.3);
    if (s.go(_c, far(f.position, _c) > 6 ? 4.1 : 2, 1.2) && s.leg < s.path.length - 1 && s.leg < this.allowed) s.leg++;
  }

  /** Draws and looses at his foe. */
  shoot(s, dt) {
    const { f, archer: a } = s;
    const foe = s.state === 'fight' && s.foe && !s.foe.dead ? s.foe : null;
    const near = foe && far(f.position, foe.position) < 5 && Math.abs(foe.position.y - f.position.y) < 2;
    if (near === a.armed && !a.swap && foe) a.change(); // sword out, or away again
    a.count = FULL;
    const speed = 44;
    f.chest.getWorldPosition(_a);
    if (foe) {
      foe.chest.getWorldPosition(_b);
      const d = _b.distanceTo(_a);
      _b.addScaledVector(foe.velocity, d / speed);
      if (a.armed && !a.swap && s.lost < 0.5 && !near && f.speed < 1) {
        if (!a.wanted && (s.pause -= dt) <= 0) {
          a.press();
          s.hold = between(0.95, 1.6);
          const off = 0.22 + d * 0.02;
          s.miss = [between(-off, off), between(-off, off) * 0.6, between(-off, off)];
        }
        if (a.state === 'draw' && a.drawn >= 1 && (s.hold -= dt) <= 0) a.lift();
      } else a.cancel();
      _b.add(_c.fromArray(s.miss ?? [0, 0, 0]));
      lob(_a, _b, speed, (s.way ??= V()));
    } else {
      a.cancel();
      (s.way ??= V()).set(Math.sin(f.heading), 0, Math.cos(f.heading));
    }
    a.think(dt, {
      nock() {},
      draw() {},
      swap() {},
      loose: () => {
        const from = a.along.clone().multiplyScalar(ARROW + (s.edge ? 1.5 : 0.5)).add(a.nockAt);
        this.arrows.loose(from, s.way, speed, 15, s.side);
        this.on.loose(f);
        s.pause = s.cart ? between(0.4, 1.2) : between(1, 2.8);
      },
    });
    if (a.armed || a.swap || a.up) a.pose(s.way, f.heading, dt, false);
    else a.arrow.visible = false;
  }

  /** Every blade that can land on someone. */
  blows(player, riding) {
    for (const s of this.all) {
      if (!s.f.swing || !s.foe || !s.alive || (s.foe === player && riding)) continue;
      const { heavy } = s.f.swing;
      // the rebels are farmers: against the king's soldiers they need the player, and against his captains even more
      const foe = this.of(s.foe);
      s.f.power = s.kind.power * (foe?.name ? 0.2 : foe?.side === 'king' ? 0.75 : foe ? (s.kind.steady ? 1.3 : 1.7) : 1);
      const result = strike(s.f, s.foe);
      if (result) this.on.blow(s.f, s.foe, result, heavy);
    }
    if (!player.swing || riding) return;
    for (const s of this.all) {
      if (s.side !== 'king' || !s.alive || far(s.f.position, player.position) > 3) continue;
      const heavy = player.swing?.heavy;
      const unaware = s.state !== 'fight';
      const { health } = s.f;
      if (unaware) s.f.health = Math.min(health, 12); // he never saw it coming
      const result = strike(player, s.f);
      if (!result) {
        s.f.health = health;
        continue;
      }
      s.foe = player;
      this.rouse(s, player.position, unaware && result === 'killed');
      this.on.blow(player, s.f, result, heavy);
    }
  }

  /** An arrow of the player's got to him. */
  struck(s, from) {
    if (s.held) return;
    this.rouse(s, from);
    s.last.copy(from);
  }
  of(f) {
    return this.all.find((s) => s.f === f);
  }
}
