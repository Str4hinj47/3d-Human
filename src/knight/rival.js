// How a rival fights. `skill` from 0 to 1 sets how often he sees a cut coming and how long he goes on.

const between = (a, b) => a + Math.random() * (b - a);

export class Rival {
  constructor(fighter, skill) {
    this.f = fighter;
    this.skill = skill;
    this.wait = between(0.2, 0.9); // until his next attack
    this.side = Math.random() < 0.5 ? 1 : -1;
    this.turnabout = 2;
    this.gap = 2.7;
    this.guardFor = 0;
    this.reaction = 0;
    this.shots = null; // arrows let go at him so far
    this.more = 0; // cuts still to come in this attack
  }

  /** `mayStrike`: only one rival comes in at a time. Returns true while he is on the attack. */
  think(dt, foe, mayStrike, others) {
    const { f } = this;
    const { reach } = f;
    const dx = foe.position.x - f.position.x;
    const dz = foe.position.z - f.position.z;
    const d = Math.hypot(dx, dz) || 1;
    const ux = dx / d;
    const uz = dz / d;
    f.want.face = Math.atan2(ux, uz);
    f.want.x = f.want.z = 0;
    f.lunge = Math.min(1.7, Math.max(0.2, (d - reach + 0.97) / 0.6));
    if (f.dead) return false;
    if (foe.dead) {
      f.guard(false);
      this.more = 0;
      return false;
    }
    this.wait -= dt;
    this.turnabout -= dt;
    this.guardFor -= dt;
    this.reaction -= dt;

    // sees a cut coming: surer of it when he has just been hit
    if (!foe.threatening || d > foe.reach + 0.9) this.answered = false;
    else if (!this.answered) {
      this.answered = true;
      if (f.free && Math.random() < 0.22 + this.skill * 0.42 + Math.min(0.5, f.beaten * 0.17)) {
        if (Math.random() < this.skill * 0.3 && f.stamina > 45) f.dodge(uz * this.side - ux, -ux * this.side - uz);
        else {
          this.reaction = between(0.05, 0.2 - this.skill * 0.08);
          this.guardFor = this.reaction + between(0.6, 1.1);
        }
      }
    }
    // a drawn bow: up with the shield, and when the string goes perhaps out of the way
    const { bow } = foe;
    if (!bow?.aiming || d < reach + 0.6) this.watched = false;
    else if (!this.watched && bow.drawn > 0.35) {
      this.watched = true;
      if (Math.random() < 0.3 + this.skill * 0.45 + Math.min(0.2, d * 0.01)) {
        this.reaction = between(0.1, 0.45 - this.skill * 0.25);
        this.guardFor = this.reaction + between(0.8, 1.7);
      }
    }
    if (bow && bow.shots !== this.shots) {
      const first = this.shots === null;
      this.shots = bow.shots;
      this.watched = false;
      if (!first && d > 4 && f.free && this.guardFor <= 0 && f.stamina > 45 && Math.random() < this.skill * 0.35) f.dodge(uz * this.side, -ux * this.side);
    }
    if (f.beaten >= 2 && f.free && d < reach + 1.5) {
      // enough: out from under the blows
      f.beaten = 0;
      if (f.stamina > 20) f.dodge(-ux, -uz);
      this.reaction = 0.4;
      this.guardFor = 0.9;
    }
    const covering = this.guardFor > 0 && this.reaction <= 0 && !f.swing;
    f.guard(covering);

    if (f.shot?.name === 'wind') {
      this.hold -= dt;
      if (Math.random() < this.skill * 0.3 && f.feint()) return true; // now and then the big swing is only a feint
      if (this.hold <= 0) f.release();
      return true;
    }
    if (f.swing) {
      f.beaten = 0;
      if (this.more > 0 && f.frame > 12 && !f.queued && d < reach + 0.6) {
        this.more--;
        f.attack();
      }
      return true;
    }
    if (f.helpless) {
      this.more = 0;
      this.wait = Math.min(this.wait, 0.35); // and wants to pay it back
      return false;
    }
    if (!f.free) return false;

    // a long shaft keeps its man at a distance
    if (this.wait <= 0 && mayStrike && f.stamina > 28 && !covering) {
      if (d > reach + 0.25) {
        const v = d > 9 ? 4.4 : d > 4 ? 3.2 : 1.75;
        f.want.x = ux * v;
        f.want.z = uz * v;
        return true;
      }
      if (Math.random() < 0.16 + this.skill * 0.14) {
        this.hold = between(0.45, 0.85);
        f.heavy();
      } else if (d > reach - 0.2 && Math.random() < 0.25 + this.skill * 0.2) {
        f.thrust(); // the point reaches a little further than the edge
      } else {
        this.more = Math.floor(Math.random() * (1.5 + this.skill * 1.9));
        f.attack();
      }
      this.wait = between(1.4, 3 - this.skill * 1.2);
      return true;
    }

    // circles at a distance
    if (this.turnabout <= 0) {
      this.turnabout = between(1.2, 3.4);
      this.side = Math.random() < 0.4 ? 0 : Math.random() < 0.5 ? 1 : -1;
      this.gap = mayStrike ? between(reach + 0.3, reach + 1) : between(reach + 1.1, reach + 2.1);
    }
    const off = d - this.gap;
    const v = off > 6 ? 4.4 : off > 2 ? 3 : Math.max(-1.35, Math.min(1.5, off * 1.6));
    let x = ux * v + uz * this.side * 0.95;
    let z = uz * v - ux * this.side * 0.95;
    for (const o of others) {
      if (o === f || o.dead || !o.object.visible) continue;
      const ox = f.position.x - o.position.x;
      const oz = f.position.z - o.position.z;
      const near = Math.hypot(ox, oz);
      if (near > 2.4 || near < 0.01) continue;
      x += (ox / near) * (2.4 - near);
      z += (oz / near) * (2.4 - near);
    }
    if (Math.hypot(x, z) > 0.35) {
      f.want.x = x;
      f.want.z = z;
    }
    return false;
  }
}
