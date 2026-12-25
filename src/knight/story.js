import { route } from './carts.js';
import { GREEN, CROWN, WATCH, HALL, KING, GOLD, REBELS } from './coats.js';

// The rebellion: deeds done alone — robberies, rescues, duels and towns set free — each of which brings men to the cause,
// and the storming of the king's castle with all of them.
// A mission has `at` (where its sign stands), `near` (how close starts it), `begin` and `update`; update returns 'won' or a line of
// text that says why it failed. `g` is the game, see main.js.

export const KING_NAME = 'King Edric';
const far = (a, b) => Math.hypot(b.x - a.x, b.z - a.z);
const point = ([x, z]) => ({ x, z });
const JUNCTION = [-34, -140];
const GATE = [15, -372];

/** Drive the king's watch (and any spearmen he has lent the town) out of the square, then raise the green banner there. */
const townMission = ({ id, title, line, look, after, men, news, town, spoils, guards = [] }) => ({
  id, title, line, look, after, men, news,
  near: 40,
  at(g) {
    const pl = g.towns.places.find((p) => p.name === town);
    return point([pl.x, pl.z]);
  },
  begin(g) {
    this.centre = this.at(g);
    this.square = g.spot(this.centre.x, this.centre.z);
    this.raised = false;
    this.met = false;
    this.last = -1;
    guards.forEach((kind, i) => {
      const x = this.centre.x + (i % 2 ? 3.4 : -3.4), z = this.centre.z + 2.6;
      g.troop.add(kind, { at: g.spot(x, z), face: Math.atan2(g.player.position.x - x, g.player.position.z - z), tag: 'towncrew' });
    });
    this.say(g);
  },
  left(g) {
    return g.troop.with('townwatch').filter((s) => far(s.f.position, this.centre) < 130).length + g.troop.with('towncrew').length;
  },
  say(g) {
    const left = this.left(g);
    g.goal(left ? `Drive out the king’s watch in ${town} — ${left} to go` : `Raise the green banner in ${town} square`, () => this.square);
  },
  update(g) {
    const left = this.left(g);
    if (left) this.met = true;
    if (left !== this.last) {
      this.last = left;
      this.say(g);
    }
    if (this.raised) return 'won';
    return far(g.player.position, this.centre) > 240 ? `You left ${town} to the king’s watch.` : null;
  },
  deeds(g) {
    if (this.raised || !this.met || this.left(g)) return [];
    return [{ at: this.square, reach: 2.4, text: 'Raise the green banner', hold: 2.5, run: () => { this.raised = true; g.earn(spoils); g.sound.play('bell', { gain: 0.8, rate: 0.9 }); } }];
  },
});

export const MISSIONS = [
  {
    id: 'toll',
    title: 'The king’s toll',
    line: 'A chariot carries the valley’s silver to the king. Stop it and take the chest.',
    look: CROWN,
    after: 0,
    men: 3,
    news: 'Three farmers take up arms for you.',
    near: 60,
    at: (g) => nearest(g.land.roads[5], [90, -200]),
    begin(g) {
      const way = route(g.land.roads, [[5, [352, -296], JUNCTION], [0, JUNCTION, GATE]]);
      // it comes from up the road, so that he can hear it before it is there
      const meet = way.reduce((b, p, i) => (far(p, g.player.position) < far(way[b], g.player.position) ? i : b), 0);
      let from = meet;
      while (from > 0 && far(way[from], way[meet]) < 110) from--;
      const { cart } = g;
      cart.set('chariot', way.slice(from), 0.4, g.height); // at a walking pace, not a canter
      const seat = (kind, seat, more) => Object.assign(g.troop.add(kind, { at: cart.on(seat), face: cart.heading, tag: 'crew', ...more }), { cart, seat });
      this.driver = seat('watchman', [0, 0.8], { health: 40 });
      seat('archer', [-0.36, 0.05]);
      seat('guard', [0.36, 0.05]);
      this.done = false;
      g.goal('Stop the chariot: shoot the driver, or get in front of the horse', () => cart.position);
    },
    update(g) {
      const { cart } = g;
      if (!cart.stopped) {
        const who = g.rider.riding ? g.steed.position : g.player.position;
        if (this.driver.f.dead || cart.blockedBy(who)) cart.stopped = true;
        if (cart.arrived) return 'The chariot reached the king’s city. The next one will take the same road.';
        if (far(cart.position, g.player.position) > 260) return 'The chariot got away. The next one will take the same road.';
        return null;
      }
      if (cart.steed.speed < 0.5 && !this.off) {
        this.off = true;
        g.alight(cart);
        g.goal('Beat the escort', () => cart.position);
      }
      const left = g.troop.with('crew').length;
      if (!left && !this.done) g.goal('Take the silver from the chest', () => cart.position);
      if (far(cart.position, g.player.position) > 120) return 'You left the chariot behind.';
      return this.done ? 'won' : null;
    },
    deeds(g) {
      const { cart } = g;
      if (!cart.stopped || this.done || g.troop.with('crew').length) return [];
      return [{ at: cart.on([0, -1.2]), reach: 1.9, text: 'Break open the chest', hold: 1.6, run: () => ((cart.chest.open = 1), (this.done = true), g.earn(180)) }];
    },
    end: (g, m) => (m.off = false),
  },
  {
    id: 'godric',
    title: 'Godric the Green',
    line: 'He serves the king out of habit. Beat him in a fair fight, and he may serve you.',
    look: GREEN,
    after: 1,
    men: 4,
    news: 'Godric yields, and brings his men over to you.',
    near: 11,
    at: (g) => point(g.land.sites[0]),
    /** He waits at his place from the start. */
    stage(g) {
      const at = this.at(g);
      this.man = g.troop.add('hallguard', { at: g.spot(at.x, at.z), look: GREEN, health: 150, name: 'Godric the Green', tag: 'godric', face: Math.atan2(g.player.position.x - at.x, g.player.position.z - at.z) });
      Object.assign(this.man, { duel: true, holds: true });
      this.man.f.yields = true;
    },
    begin(g) {
      if (!this.man?.alive) this.stage(g);
      this.man.holds = this.man.duel = false;
      g.troop.rouse(this.man, g.player.position, true);
      g.goal('Beat Godric in single combat', () => this.man.f.position);
    },
    update(g) {
      const { f } = this.man;
      if (f.yielded) {
        this.man.side = this.man.f.side = 'rebel'; // he has chosen his side now
        f.wear(g.troop.setOf(REBELS[3]), 'none', { hide: [['Armour', 'steel']] }); // and he dresses like them: patched clothes, bare head
        this.man.holds = this.man.duel = true;
        this.man.state = 'calm';
        this.man.foe = null;
        return 'won';
      }
      return far(f.position, g.player.position) > 45 ? 'You left the fight. Godric waits at the same place.' : null;
    },
  },
  {
    id: 'cage',
    title: 'The prison cart',
    line: 'Rebels in a cage on the small forest road, on their way to the king’s dungeon. Four guards walk beside them.',
    look: WATCH,
    after: 1,
    men: 5,
    news: 'The prisoners are free, and they have friends.',
    near: 70,
    at: (g) => nearest(g.land.roads[2], [-330, -30]),
    begin(g) {
      const { cart, land } = g;
      const [site] = land.sites;
      const way = route(land.roads, [[2, [-452, 150], site], [1, site, JUNCTION], [0, JUNCTION, GATE]]);
      const at = this.at(g);
      let from = way.reduce((b, p, i) => (far(p, at) < far(way[b], at) ? i : b), 0);
      while (from > 0 && far(way[from], at) < 25) from--;
      cart.set('cage', way.slice(from), 0.4, g.height);
      [['guard', 1.9, 1.4], ['halberdier', -1.9, 1.4], ['watchman', 1.9, -1.6], ['archer', -1.9, -1.6]].forEach(([kind, x, z]) => {
        const s = g.troop.add(kind, { at: cart.on([x, z]), face: cart.heading, tag: 'crew' });
        s.f.position.y = g.height(s.f.position.x, s.f.position.z);
        s.escort = { cart, x, z };
      });
      this.captives = [[-0.35, 0.55], [0.35, 0.1], [-0.3, -0.6]].map((seat) => {
        const s = g.troop.add('rebel', { at: cart.on(seat), face: cart.heading, tag: 'captive' });
        s.side = s.f.side = 'rebel';
        s.held = true; // in the cage: still a rebel, but he cannot fight or be fought yet
        s.f.object.scale.setScalar(0.84); // they stoop under the bars
        return Object.assign(s, { cart, seat });
      });
      this.open = 0;
      g.goal('Beat the four guards of the prison cart', () => cart.position);
    },
    update(g, dt) {
      const { cart } = g;
      const crew = g.troop.with('crew');
      if (!crew.length && !this.open) {
        cart.stopped = true;
        g.goal('Open the cage', () => cart.position);
      }
      if (cart.arrived) return 'The prison cart reached the king’s city. There will be others.';
      if (far(cart.position, g.player.position) > 170) return 'You lost the prison cart. There will be others.';
      return this.open && (this.open += dt) > 2.5 ? 'won' : null;
    },
    /** The horse stands still while its guards fight. */
    waits: (g) => g.troop.with('crew').some((s) => s.state !== 'calm'),
    deeds(g) {
      const { cart } = g;
      if (!cart.stopped || this.open) return [];
      return [{ at: cart.on([0, -1.3]), reach: 2, text: 'Open the cage', hold: 1.8, run: () => {
        this.open = 0.01;
        this.captives.forEach((s, i) => {
          s.held = false;
          s.f.object.scale.setScalar(1);
          s.cart = null;
          const p = cart.on([(i - 1) * 1.1, -2.6 - i * 0.4]);
          s.f.position.set(p.x, g.height(p.x, p.z), p.z);
          s.home.copy(s.f.position);
          s.homeFace = Math.atan2(g.player.position.x - p.x, g.player.position.z - p.z);
        });
      } }];
    },
  },
  {
    id: 'tax',
    title: 'The tax house',
    line: 'Three chests of taxes stand in the king’s city. Rob them, and get out alive.',
    look: WATCH,
    after: 2,
    men: 4,
    news: 'You give the silver back, and the city begins to whisper your name.',
    near: 40,
    at: (g) => g.king.out(-104, 0, 192),
    begin(g) {
      this.taken = 0;
      const { chest: spots } = g.king.spots;
      this.chests = spots.slice(0, 3).map(([x, , z, face]) => g.chest(g.king.out(x, 0, z), face));
      this.say(g);
    },
    say(g) {
      const next = () => this.chests.filter((c) => !c.open).sort((a, b) => far(a.position, g.player.position) - far(b.position, g.player.position))[0];
      if (this.taken < 3) g.goal(`Rob the chests, ${this.taken} of 3. Walk, and stay behind the watchmen`, () => next()?.position);
      else g.goal('Leave the city', () => g.king.out(-130, 0, 192));
    },
    update(g) {
      const p = g.king.here(g.player.position);
      if (this.taken === 3 && (Math.abs(p.x) > 100 || p.z > 285)) return 'won';
      return far(g.player.position, g.king.out(0, 0, 192)) > 230 ? 'You left the city without the silver.' : null;
    },
    deeds(g) {
      return this.chests.filter((c) => !c.open).map((c) => ({ at: c.position, reach: 1.7, text: 'Rob the chest', hold: 1.4, run: () => ((c.open = 1), this.taken++, g.earn(120), this.say(g)) }));
    },
    end: (g, m) => g.unchest(m.chests),
  },
  townMission({
    id: 'aldmere',
    title: 'Aldmere stands up',
    line: 'The king’s watch holds Aldmere’s square, and the town pays his toll in silence. Drive them out, and raise the green banner in the square.',
    look: GREEN,
    after: 2,
    men: 4,
    news: 'Aldmere rings its church bell for you. Twenty households send a man.',
    town: 'Aldmere',
    spoils: 90,
  }),
  {
    id: 'pellinor',
    title: 'Ser Pellinor the Pale',
    line: 'The king’s champion holds the east road by Hightown. Beat him in a fair fight — though his brother Tam will not watch idly.',
    look: GOLD,
    after: 2,
    men: 4,
    news: 'Pellinor yields, and Tam lays down his halberd beside him. Two champions for the cause.',
    near: 11,
    at: (g) => point(g.land.sites[3]),
    /** He waits at his place from the start, like Godric. */
    stage(g) {
      const at = this.at(g);
      this.man = g.troop.add('hallguard', { at: g.spot(at.x, at.z), look: GOLD, health: 170, name: 'Ser Pellinor the Pale', tag: 'champion', face: Math.atan2(g.player.position.x - at.x, g.player.position.z - at.z) });
      Object.assign(this.man, { duel: true, holds: true });
      this.man.f.yields = true;
      this.brother = null;
    },
    begin(g) {
      if (!this.man?.alive) this.stage(g);
      this.man.holds = this.man.duel = false;
      g.troop.rouse(this.man, g.player.position, true);
      g.goal('Beat Ser Pellinor in single combat', () => this.man.f.position);
    },
    update(g) {
      const { f } = this.man;
      if (!this.brother && f.health < f.full * 0.55) {
        // Tam has watched his brother get the worst of it: now he comes, halberd and all
        const at = this.at(g);
        const x = at.x + 6, z = at.z + 4;
        this.brother = g.troop.add('halberdier', { at: g.spot(x, z), name: 'Tam, his brother', tag: 'second', face: Math.atan2(g.player.position.x - x, g.player.position.z - z) });
        g.troop.rouse(this.brother, g.player.position, true);
        g.goal('Beat Pellinor — and Tam, who will not watch him fall', () => this.brother.f.position);
      }
      if (f.yielded) {
        this.man.side = this.man.f.side = 'rebel';
        f.wear(g.troop.setOf(REBELS[1]), 'none', { hide: [['Armour', 'steel']] });
        this.man.holds = this.man.duel = true;
        this.man.state = 'calm';
        this.man.foe = null;
        if (this.brother?.alive) {
          this.brother.side = this.brother.f.side = 'rebel';
          this.brother.f.wear(g.troop.setOf(REBELS[2]), 'none', { hide: [['Armour', 'steel']] });
          this.brother.holds = true;
          this.brother.state = 'calm';
          this.brother.foe = null;
        }
        return 'won';
      }
      return far(f.position, g.player.position) > 45 ? 'You left the fight. Pellinor waits at the same place.' : null;
    },
  },
  {
    id: 'towers',
    title: 'Silence the towers',
    line: 'Archers on the corner towers and the gatehouse will shoot your army down like crows. Slip in by the postern and silence them.',
    look: HALL,
    after: 3,
    men: 3,
    news: 'The towers are mute. When the horn sounds, no bowman will be waiting above the gate.',
    near: 26,
    thin: true, // fewer archers look down that night
    at: (g) => g.king.out(114, 0, 30),
    begin(g) {
      this.step = 0;
      this.last = -1;
      const { tower, gatetower } = g.king.spots;
      this.men = [tower[0], tower[2], gatetower[0], gatetower[1]].map(([x, y, z, face]) => g.troop.add('archer', { at: g.king.out(x, y, z), face: face ?? 0, tag: 'bows' }));
      g.goal('Open the postern in the east wall', () => g.king.out(86, 0, 30));
    },
    say(g) {
      const left = this.men.filter((s) => s.alive).length;
      g.goal(`Silence the archers on the towers — ${left} left`, () => this.men.filter((s) => s.alive).sort((a, b) => far(a.f.position, g.player.position) - far(b.f.position, g.player.position))[0]?.f.position);
    },
    update(g) {
      const alive = this.men.filter((s) => s.alive).length;
      if (alive !== this.last) {
        this.last = alive;
        if (alive) this.say(g);
      }
      if (!alive && this.step < 2) {
        this.step = 2;
        g.goal('Get out of the castle by the postern', () => g.king.out(86, 0, 30));
      }
      if (this.step === 2 && !g.king.walled(g.player.position)) return 'won';
      const p = g.king.here(g.player.position);
      return Math.hypot(p.x, p.z) > 230 ? 'You left the castle with the towers still manned.' : null;
    },
    deeds(g) {
      if (g.king.gates.postern.to >= 1) return [];
      return [{ at: g.king.out(85, 0, 30), reach: 2.2, text: 'Force the postern', hold: 2, run: () => g.king.move('postern', true) }];
    },
    end: (g) => g.king.move('postern', false, true),
  },
  {
    id: 'dungeon',
    title: 'The undercroft',
    line: 'Rebels who would not bow are kept in iron cages in the inner ward, under the eyes of the king’s household guard. Slip in by the postern, cut them loose, and see them out the same way.',
    look: HALL,
    after: 5,
    men: 6,
    news: 'Three freed rebels, and word of the rescue brings three more to your banner.',
    near: 26,
    thin: true, // fewer archers look down that night
    at: (g) => g.king.out(114, 0, 30),
    begin(g) {
      this.step = 0;
      this.freed = false;
      this.escaped = 0;
      this.lastEsc = -1;
      this.cages = [[18, -13], [18, -18.5]].map(([x, z]) => g.cage(g.king.out(x, 0, z), Math.PI));
      this.captives = [];
      const put = (x, z) => {
        const s = g.troop.add('rebel', { at: g.king.out(x, 0, z), face: 0, tag: 'captive' });
        s.side = s.f.side = 'rebel';
        s.held = true; // in the cage: a rebel, but he cannot fight or be fought yet
        s.f.object.scale.setScalar(0.84); // they stoop under the bars
        s.f.position.y = g.height(s.f.position.x, s.f.position.z);
        this.captives.push(s);
      };
      put(17.4, -13.4);
      put(18.7, -13.2);
      put(18.1, -18.6);
      const guard = (kind, x, z) => {
        const s = g.troop.add(kind, { at: g.king.out(x, 0, z), face: Math.PI, tag: 'crew' });
        s.f.position.y = g.height(s.f.position.x, s.f.position.z);
      };
      guard('hallguard', 15, -16);
      guard('hallguard', 20.5, -16.5);
      guard('halberdier', 18, -10.5);
      guard('watchman', 22, -20);
      g.troop.allowed = 99; // the prisoners' march (see march in soldiers.js) may run the whole path
      g.goal('Open the postern in the east wall', () => g.king.out(86, 0, 30));
    },
    update(g) {
      if (this.step === 0 && !g.troop.with('crew').length) {
        this.step = 1;
        g.goal('Cut the prisoners loose', () => this.cages[0]?.position);
      }
      if (this.freed) {
        const landing = g.king.out(120, 0, 30);
        for (const s of [...this.captives]) {
          if (s.alive && far(s.f.position, landing) < 6) {
            this.captives.splice(this.captives.indexOf(s), 1);
            this.escaped++;
            g.troop.dismiss((o) => o === s); // away through the postern, gone into the dark
          }
        }
        if (this.captives.some((s) => s.f.dead)) return 'A prisoner was cut down before he reached the postern.';
        if (this.escaped !== this.lastEsc) {
          this.lastEsc = this.escaped;
          g.goal(`See the prisoners out of the postern — ${this.escaped} of 3 away`, () => landing);
        }
        if (this.escaped >= 3) return 'won';
      }
      const p = g.king.here(g.player.position);
      return Math.hypot(p.x, p.z) > 230 ? 'You left the castle with the prisoners still in their cages.' : null;
    },
    deeds(g) {
      const list = [];
      if (g.king.gates.postern.to < 1) {
        list.push({ at: g.king.out(85, 0, 30), reach: 2.2, text: 'Force the postern', hold: 2, run: () => g.king.move('postern', true) });
      }
      if (this.step === 1 && !this.freed) {
        list.push({ at: this.cages[0].position, reach: 7, text: 'Cut the prisoners loose', hold: 2.2, run: () => {
          this.freed = true;
          g.uncage(this.cages);
          this.cages = [];
          const path = [[26, -6], [44, 10], [70, 24], [86, 30], [104, 30], [122, 30]].map(([x, z]) => {
            const v = g.king.out(x, 0, z);
            return { x: v.x, z: v.z, wide: 1.6 };
          });
          this.captives.forEach((s, i) => {
            s.held = false;
            s.f.object.scale.setScalar(1);
            s.path = path;
            s.leg = 0;
            const p = g.king.out(18 + (i - 1) * 1.6, 0, -10 - i);
            s.f.position.set(p.x, g.height(p.x, p.z), p.z);
            s.home.copy(s.f.position);
          });
          g.goal('See the prisoners safely out of the postern', () => g.king.out(104, 0, 30));
        } });
      }
      return list;
    },
    end: (g, m) => {
      g.king.move('postern', false, true);
      if (m.cages?.length) g.uncage(m.cages);
    },
  },
  townMission({
    id: 'hightown',
    title: 'Hightown holds its gate',
    line: 'The king has lent Hightown two of his own guards, and they bar the way to the keep. Clear the square of watch and spearmen alike, and raise the banner.',
    look: WATCH,
    after: 4,
    men: 5,
    news: 'Hightown’s gate stands open to you, and its strongbox with it.',
    town: 'Hightown',
    spoils: 160,
    guards: ['guard', 'guard'],
  }),
  {
    id: 'winch',
    title: 'The drawbridge',
    line: 'No army gets in while the bridge is up. Slip in by the postern, and cut the rope of the winch above the gate.',
    look: HALL,
    after: 4,
    men: 3,
    news: 'The bridge hangs by a thread. Everyone who can hold a sword is on the way to you.',
    near: 30,
    at: (g) => g.king.out(118, 0, 30),
    thin: true, // fewer archers look down that night
    begin(g) {
      this.step = 0;
      g.goal('Open the postern in the east wall', () => g.king.out(86, 0, 30));
    },
    update(g) {
      const p = g.king.here(g.player.position);
      if (this.step === 1 && p.y > 11) {
        this.step = 2;
        g.goal('Cut the rope of the winch', () => g.king.out(24, 13, 85));
      }
      if (this.step === 3 && !g.king.walled(g.player.position)) return 'won';
      return Math.hypot(p.x, p.z) > 220 ? 'You left the castle. The rope still holds.' : null;
    },
    deeds(g) {
      const { king } = g;
      const list = [];
      if (king.gates.postern.to < 1) {
        list.push({ at: king.out(85, 0, 30), reach: 2.2, text: 'Force the postern', hold: 2, run: () => {
          king.move('postern', true);
          if (this.step) return;
          this.step = 1;
          g.goal('Take the stairs behind the gatehouse to the top of the wall', () => king.out(38.8, 0, 81.8));
        } });
      }
      if (this.step === 1 || this.step === 2) {
        list.push({ at: king.out(24, 13, 84.6), reach: 2, text: 'Cut the rope', hold: 2.6, run: () => {
          this.step = 3;
          g.sound.play('clash', { at: g.player.position, gain: 1.6, rate: 0.7 });
          g.goal('Get out of the castle by the postern', () => king.out(86, 0, 30));
        } });
      }
      return list;
    },
    end: (g) => g.king.move('postern', false, true),
  },
  {
    id: 'storm',
    title: 'The king’s castle',
    line: 'The city has opened its gates, and your army stands before the bridge. Sound the horn.',
    look: KING,
    after: 7,
    men: 0,
    near: 34,
    at: (g) => g.king.out(0, 0, 150),
    army: true,
    begin(g) {
      const { king, troop } = g;
      this.step = 0;
      this.rebels = [];
      const n = Math.min(18, Math.max(8, g.story.men));
      for (let i = 0; i < n; i++) {
        const at = king.out(((i % 4) - 1.5) * 1.6, 0, 132 + Math.floor(i / 4) * 1.7);
        at.y = g.height(at.x, at.z);
        g.queue('rebel', { at, face: Math.PI, tag: 'army' }, (s) => {
          s.path = [[0, 119], [0, 107, 0.8], [0, 97, 0.8], [0, 80], [0, 52], [0, 12, 2], [0, -7, 1], [0, -20, 2]].map(([x, z, wide]) => ({ ...point([king.out(x, 0, z).x, king.out(x, 0, z).z]), wide }));
          s.leg = 0;
        });
      }
      troop.allowed = 0;
      const put = (kind, x, z, more = {}) => g.queue(kind, { at: king.out(x, more.y ?? 0, z), face: 0, tag: 'defence', ...more }, more.then);
      for (const [x, z] of [[-3, 76], [0, 73], [3, 76]]) put('halberdier', x, z);
      for (const [x, z] of [[-6, 60], [6, 60], [-3, 48], [3, 48], [-12, 40], [12, 40], [-5, 30], [5, 30], [-9, 22], [9, 22]]) put('guard', x, z);
      put('hallguard', 0, 26, { name: 'Captain Varr', health: 170, then: (s) => (this.captain = s) });
      for (const [x, y, z] of [...king.spots.gatetower.slice(0, 2), ...king.spots.tower.slice(2, 4)]) put('archer', x, z, { y, tag: 'bows' });
      for (const [x, , z] of king.spots.kingsguard) put('hallguard', x, z, { tag: 'court' });
      const [x, y, z] = king.spots.king[0];
      put('king', x, z, { y, name: KING_NAME, tag: 'court', then: (s) => Object.assign((this.king = s), { holds: true }) });
      g.goal('Sound the horn before the bridge', () => king.out(0, 0, 121));
    },
    update(g) {
      const { king, troop } = g;
      const p = king.here(g.player.position);
      if (this.step === 1 && king.gates.bridge.at === 1) {
        this.step = 2;
        troop.allowed = 5;
        g.goal('Storm the gate, and beat Captain Varr: he has the key to the inner ward', () => this.captain?.f.position);
      }
      if (this.step === 2 && this.captain?.f.dead) {
        this.step = 3;
        king.move('port2', true);
        troop.allowed = 7;
        troop.dismiss((s) => s.tag === 'bows'); // the outer walls are lost
        g.goal('Into the inner ward', () => king.out(0, 0, -10));
      }
      if (this.step === 3 && (this.champion?.f.dead || p.z < -14)) {
        this.step = 4;
        g.goal(`Bring down ${KING_NAME}`, () => this.king.f.position);
        this.king.holds = false;
      }
      if (this.king?.f.dead) return 'won';
      return Math.hypot(p.x, p.z) > 260 ? 'You left the battle, and your men with you.' : null;
    },
    deeds(g) {
      if (this.step) return [];
      return [{ at: g.king.out(0, 0, 119), reach: 5, text: 'Sound the horn', hold: 1.2, run: () => {
        this.step = 1;
        g.horn();
        g.king.move('bridge', true);
        g.king.move('port1', true);
        g.goal('The bridge is coming down', () => g.king.out(0, 0, 100));
      } }];
    },
    end(g) {
      for (const n of ['bridge', 'port1', 'port2']) g.king.move(n, false, true);
    },
  },
];

function nearest(road, [x, z]) {
  return point(road.reduce((b, p) => (Math.hypot(p[0] - x, p[1] - z) < Math.hypot(b[0] - x, b[1] - z) ? p : b)));
}

/** What is kept between visits. */
export class Story {
  constructor() {
    const saved = JSON.parse(localStorage.getItem('story') ?? 'null');
    Object.assign(this, { done: [], men: 0, silver: 0, time: 0, falls: 0 }, saved);
  }
  save() {
    const { done, men, silver, time, falls } = this;
    localStorage.setItem('story', JSON.stringify({ done, men, silver, time, falls }));
  }
  clear() {
    Object.assign(this, { done: [], men: 0, silver: 0, time: 0, falls: 0 });
    this.save();
  }
  get open() {
    return MISSIONS.filter((m) => !this.done.includes(m.id) && this.done.length >= m.after);
  }
  finish(m) {
    this.done.push(m.id);
    this.men += m.men;
    this.save();
  }
}
