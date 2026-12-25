import '@fontsource-variable/instrument-sans';
import '@fontsource-variable/grenze-gotisch';
import './game.css';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { grade } from '../grade.js';
import { Archer, FULL } from './archer.js';
import { Arrows, lob, touches } from './arrows.js';
import { ARROW, materials } from './bow.js';
import { bay, Cart, chest } from './carts.js';
import { BLACK, COATS, CROWN, GREEN, RED, REBELS, STARTERS, starterFor } from './coats.js';
import { createControls } from './controls.js';
import { createEffects } from './effects.js';
import { Fighter, pierce } from './fighter.js';
import { Folk } from './folk.js';
import { badge } from './heraldry.js';
import { loadKing } from './king.js';
import { createMirror, createPost, QUALITIES } from './post.js';
import { createLake, createTerrain, loadLand, shared, wanderer } from './land.js';
import { armour, dress, loadLooks, tack } from './look.js';
import { createPlants } from './plants.js';
import { createRoads } from './roads.js';
import { CLEARINGS, createTowns } from './towns.js';
import { ITEMS, SHOP_TYPES } from './trades.js';
import { Flames } from './flames.js';
import { Rider } from './rider.js';
import { KINDS, Troop } from './soldiers.js';
import { Sound } from './sound.js';
import { Steed } from './steed.js';
import { KING_NAME, MISSIONS, Story } from './story.js';
import { buildYard, standard } from './yard.js';
import { loadWith } from '../download.js';

const { clamp, damp } = THREE.MathUtils;
const $ = (s) => document.querySelector(s);
const canvas = $('#view');
const touch = matchMedia('(pointer: coarse)').matches;
document.body.classList.toggle('touch', touch);

const WALK = 1.9;
const RUN = 4.1;
const JOURNEY = 5.7; // a run with nobody to fight

grade({ contrast: 1.24, colour: 0.72, balance: [0.95, 1.0, 1.08] }); // cold, drained, overcast

function fail(text, again) {
  $('#loading').classList.add('on', 'failed');
  $('#loading-text').textContent = text;
  $('#reload').hidden = !again;
}
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
} catch {
  fail('This browser could not start 3D graphics (WebGL 2).');
  throw new Error('WebGL 2 is not available');
}
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 0.82;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
canvas.addEventListener('webglcontextlost', () => fail('The graphics chip ran out of memory. Reload the page to go on.'));
canvas.addEventListener('webglcontextrestored', () => $('#loading').classList.remove('on', 'failed')); // three.js rebuilds its programs and pictures; lift the scare notice

const scene = new THREE.Scene();
const lens = new THREE.PerspectiveCamera(48, 1, 0.14, 9000);
let post; // what happens to the picture after it is drawn
let mirror;
let baseFov = 48;
let sharpness = Math.min(devicePixelRatio, touch ? 1.75 : 2);
function resize() {
  renderer.setPixelRatio(sharpness);
  renderer.setSize(innerWidth, innerHeight, false);
  lens.aspect = innerWidth / innerHeight;
  baseFov = lens.fov = lens.aspect < 0.8 ? 62 : 48;
  lens.updateProjectionMatrix();
  post?.resize();
}
addEventListener('resize', resize);
resize();

const sound = new Sound(lens);
const effects = createEffects(scene);

// ---- the match

let yard;
let land; // heights, places and roads
let terrain;
let plants;
let king; // his castle and his city
let towns; // the three towns of the valley and the capital's outer ward
let roads; // the valley's roads, from the start to the castle and between the towns
let troop; // his men, and the rebels
let folk;
let cart;
/** `y`: where the feet are; without it, for someone who stays on the ground. */
const heightAt = (x, z, y) => {
  if (Math.max(Math.abs(x), Math.abs(z)) < 16) return 0;
  const h = land.height(x, z);
  const g = Math.max(h, towns?.deck?.(x, z) ?? -Infinity); // a causeway deck over a wet hollow (Stoneford)
  return king ? king.height(x, z, y, g) : g;
};
const frustum = new THREE.Frustum();
let player;
let steed; // his horse
let rider; // the player as he sits on it
let archer; // the player with a bow in his hands
const arrows = new Arrows(scene);
let coat = clamp(Number(localStorage.getItem('coat')) || 0, 0, COATS.length - 1);
const sets = new Map(); // materials by look
const setOf = (look) => sets.get(look) ?? sets.set(look, armour(look)).get(look);
const cloths = new Map(); // the horse's, by look
const clothOf = (look) => {
  if (!cloths.has(look)) {
    const { cloth, fringe } = tack(look);
    cloths.set(look, { cloth: wanderer(cloth), fringe: wanderer(fringe) });
  }
  return cloths.get(look);
};
const ready = (set) => (Object.values(set).forEach(wanderer), set);

let mode = 'loading'; // menu, roam, lost, over
let paused = false;
const story = new Story();
let mission = null; // the one under way

// What he has bought in town (see trades.js): sword, shield, harness, bow, quiver and the rest, kept between visits.
const kit = { sword: 0, shield: 0, armour: 0, bow: 0, quiver: 0, boots: 0, cloak: 0, amulet: 0, tonic: 0, lantern: 0, shoes: 0 };
try { Object.assign(kit, JSON.parse(localStorage.getItem('holdgate-kit') ?? '{}')); } catch {}
let arrowMax = FULL + (kit.quiver ? 8 : 0);
let shopping = null; // the shop he is trading in now, if any
let shopLight = null;
let flames = null; // every burning lamp and hearth in the towns (see flames.js)
let lanternLight = null;
const saveKit = () => { try { localStorage.setItem('holdgate-kit', JSON.stringify(kit)); } catch {} };
// How sound his bought gear is (100 pristine): blows blunt the sword, held blows wear the board, wounds fray the
// harness, and shots strain the bow. The metal trades mend it, for silver (see MENDS below).
const condOf = (g) => Math.min(100, Math.max(0, kit.wear?.[g] ?? 100));
const blendOf = (g) => 0.35 + 0.65 * (condOf(g) / 100); // worn harness and shield turn less of a blow
const wornMul = (g) => 0.55 + 0.45 * (condOf(g) / 100); // a ruined edge or stave still does half its work
function wear(group, amt) {
  if (!(amt > 0)) return;
  kit.wear ??= {};
  kit.wear[group] = Math.max(0, condOf(group) - amt);
  saveKit();
  applyKit();
}

// What he carries to sell: plunder stripped from fallen soldiers, and salt pork from their packs (see spoil).
const pack = { spoils: 0, game: 0 };
try { Object.assign(pack, JSON.parse(localStorage.getItem('holdgate-pack') ?? '{}')); } catch {}
const savePack = () => { try { localStorage.setItem('holdgate-pack', JSON.stringify(pack)); } catch {} };
const GOODS = { spoils: 'Soldier’s plunder', game: 'Salt pork' };
// Who buys what, and at what price: butchers and innkeepers want pork, smiths pay for plunder's scrap, fletchers for arrows.
const SELLS = {
  butcher: [{ good: 'game', price: 9 }, { good: 'spoils', price: 5 }],
  inn: [{ good: 'game', price: 6 }],
  cooper: [{ good: 'game', price: 5 }],
  fletcher: [{ good: 'arrows', bundle: 4, price: 4 }],
  bowyer: [{ good: 'arrows', bundle: 4, price: 3 }],
  cutler: [{ good: 'spoils', price: 7 }, { good: 'arrows', bundle: 4, price: 4 }],
  smithy: [{ good: 'spoils', price: 8 }],
  armourer: [{ good: 'spoils', price: 8 }],
};
/** A man he has killed leaves picking: plunder always, salt pork often. */
function spoil() {
  pack.spoils++;
  if (Math.random() < 0.45) pack.game++;
  savePack();
}
let deal = null; // this visit's haggling: { pct, left }
const keeperHash = (name) => [...name].reduce((a, c) => a + c.charCodeAt(0), 0);
const dealPrice = (item) => Math.max(1, Math.round(item.price * (deal?.pct ?? 1)));
// Mending, at the metal trades: priced by how much is missing, and haggling cuts the price like anything else.
const MENDS = {
  smithy: [{ group: 'sword', base: 14, act: 'Grind & true your blade' }, { group: 'shield', base: 10, act: 'Rebind your shield' }],
  armourer: [{ group: 'armour', base: 16, act: 'Mend your harness' }, { group: 'shield', base: 10, act: 'Rebind your shield' }],
  cutler: [{ group: 'sword', base: 9, act: 'Grind your blade on the wheel' }],
  bowyer: [{ group: 'bow', base: 12, act: 'Re-tiller and reseat your bow' }],
};
const GEAR_NOUN = { sword: 'blade', shield: 'shield', armour: 'harness', bow: 'bow' };
const mendPrice = (row) => Math.max(1, Math.round(row.base * (1 - condOf(row.group) / 100) * (deal?.pct ?? 1)));
/** Puts the bought gear on him: better blades cut deeper and quicker, harness turns wounds, and so on. */
function applyKit() {
  if (!player) return;
  const sword = Math.min(4, kit.sword | 0);
  player.power = [1, 1.12, 1.3, 1.52, 1.75][sword] * wornMul('sword');
  player.tempo = [1, 1.04, 1.1, 1.16, 1.22][sword] * (0.86 + 0.14 * (condOf('sword') / 100));
  player.reach = 2.12 + sword * 0.12;
  player.guardMul = 1 - (1 - ([1, 0.78, 0.55][Math.min(2, kit.shield | 0)] ?? 1)) * blendOf('shield');
  let def = 1;
  if (kit.armour === 1) def *= 1 - 0.1 * blendOf('armour');
  else if (kit.armour >= 2 && player.heavyArmour) def *= 1 - (1 - [0, 0, 0.8, 0.68][kit.armour]) * blendOf('armour');
  if (kit.cloak) def *= 0.96;
  if (kit.amulet) def *= 0.93;
  player.defence = def;
  player.staminaRegen = 30 + (kit.boots ? 8 : 0) + (kit.amulet ? 4 : 0);
  player.full = 100 + (kit.tonic | 0) * 15;
  player.health = Math.min(player.health, player.full);
  arrowMax = FULL + (kit.quiver ? 8 : 0);
  if (archer) archer.count = Math.min(archer.count, arrowMax);
  if (steed) steed.shoeMul = kit.shoes ? 1.08 : 1;
  if (lanternLight) lanternLight.intensity = kit.lantern ? 7 : 0;
  const bladeCol = new THREE.Color(['#8f959c', '#aeb4bc', '#c9ced6', '#e6dfc4', '#ffe9a8'][sword]);
  bladeCol.lerp(new THREE.Color('#6f6a62'), (1 - condOf('sword') / 100) * 0.65); // a dull edge greys
  player.gearSet?.blade?.color?.copy(bladeCol);
}
const entered = new THREE.Vector3(); // where the player stood when it began
let clock = 0; // seconds in this mode
let target = null;
let slow = 1; // speed of time
let freeze = 0;
let shake = 0;

const between = (a, b) => Math.hypot(b.x - a.x, b.z - a.z);
const towards = (a, b) => Math.atan2(b.x - a.x, b.z - a.z);
/** The king's men who can be hit. */
const foes = () => troop.all.filter((s) => s.side === 'king' && s.alive && !s.duel).map((s) => s.f);
/** Those the player can cross swords with now. */
const alive = () => troop.hostile.map((s) => s.f).filter((f) => between(f.position, player.position) < 13 && Math.abs(f.position.y - player.position.y) < 2.5);
const show = (name) => (document.body.dataset.screen = name);

const spot = (x, z) => new THREE.Vector3(x, heightAt(x, z), z);

/** Stands the horse `away` metres from the player, in direction `way`, looking to `face`. */
function bring(way, away, face) {
  _a.set(player.position.x + Math.sin(way) * away, 0, player.position.z + Math.cos(way) * away);
  world.collide(_a, 0.8);
  steed.place(_a.x, _a.z, face, heightAt);
}
/** Says on the screen what he fights with. */
function inHand(bow) {
  document.body.classList.toggle('bow', bow);
  $('#weapon').textContent = bow ? 'Sword' : 'Bow';
  $('#attack').textContent = bow ? 'Shoot' : 'Attack';
}

function onFoot(weapon) {
  archer.reset(weapon, arrowMax);
  arrows.clear();
  inHand(archer.armed);
  if (rider.riding) rider.leave();
  document.body.classList.remove('riding');
}

function toMenu() {
  mode = 'menu';
  paused = false;
  document.body.classList.remove('paused');
  const [x, z] = land.start;
  onFoot();
  player.reset({ at: spot(x, z), face: Math.atan2(x, z) - 0.3 });
  bring(Math.atan2(-x, -z) - 0.5, 1.7, Math.atan2(x, z) + 1.15);
  player.mood = 0.25;
  target = null;
  controls.enable(false);
  $('#start').textContent = story.done.length ? 'Go on' : 'Set out';
  $('#anew').hidden = !story.done.length;
  clear();
  show('menu');
  view.menu();
}

/** Off along the road; with the men already won if there are any. */
function setOut() {
  clear();
  const [x, z] = land.start;
  onFoot();
  player.reset({ at: spot(x, z), face: Math.atan2(-x, -z) });
  bring(Math.atan2(-x, -z) - 0.55, 3.2, Math.atan2(-x, -z) - 0.25);
  view.behind(Math.atan2(x, z) + 0.12);
  roam();
  hint(`Follow the coats of arms to what has to be done. ${touch ? 'Tap Horse' : 'Press E beside your horse'} to ride.`, 8);
}

function roam() {
  mode = 'roam';
  clock = freeze = shake = 0;
  slow = 1;
  target = null;
  player.mood = 0.2;
  show('roam');
  controls.enable(true);
}

let halting = false; // the horse is being stopped to get off

/** E: does what there is to do here, or into the saddle, out of it, or a whistle for the horse. */
function ride() {
  if (mode !== 'roam' || paused) return;
  if (rider.seated) halting = true;
  else if (rider.riding || doing) return;
  else if (deed) {
    if (player.free) doing = { ...deed, t: 0 };
  } else if (rider.near) {
    if (!player.free) return;
    rider.getOn();
    halting = false;
    document.body.classList.add('riding');
    sound.play('chain', { at: player.position, gain: 1.2 });
    sound.play('snort', { at: player.position, gain: 0.9 });
  } else if (!steed.called) {
    steed.called = true;
    sound.whistle();
    setTimeout(() => sound.play('whinny', { at: steed.position, gain: 1.4 }), 1200); // the horse answers
  }
}

/** Out of the camera's sight, for a horse that comes from far away. */
function unseen(away) {
  for (let i = 0; i < 12; i++) {
    const way = view.yaw + (i % 2 ? 1 : -1) * i * 0.13;
    const k = away - i;
    _a.set(player.position.x + Math.sin(way) * k, 0, player.position.z + Math.cos(way) * k);
    _b.copy(_a);
    world.collide(_a, 0.9);
    if (_a.distanceTo(_b) < 0.05) break;
  }
  return _a;
}

// ---- the story: see story.js for the missions

/** Everyone and everything that is not there from the start goes. */
function clear() {
  if (shopping) closeShop();
  if (mission) mission.end?.(game, mission);
  mission = null;
  for (const m of MISSIONS) m.man = null;
  waiting.length = 0;
  garrisoned = false;
  watchPosted.clear();
  target = doing = deed = null;
  troop.dismiss();
  cart.hide();
  $('#goal').classList.remove('on');
}

const waiting = []; // men still to come, one in each frame
const chests = [];
const cages = []; // the dungeon mission's iron cages (see game.cage)
let aim_ = null; // what the goal's sign stands on
const game = {
  story, touch,
  get player() { return player; },
  get rider() { return rider; },
  get steed() { return steed; },
  get troop() { return troop; },
  get king() { return king; },
  get cart() { return cart; },
  get land() { return land; },
  get towns() { return towns; },
  sound,
  spot,
  height: (x, z, y) => heightAt(x, z, y),
  queue: (kind, options, then) => waiting.push([kind, options, then]),
  goal(text, at) {
    $('#goal span').textContent = text;
    aim_ = at;
  },
  earn(n) {
    story.silver += n;
    sound.play('chain', { at: player.position, gain: 1.5, rate: 1.4 });
    hint(`${n} silver`, 2);
  },
  chest(at, face) {
    const c = chest(king);
    c.position.copy(at);
    c.position.y = heightAt(at.x, at.z);
    c.rotation.y = face;
    scene.add(c);
    c.traverse((o) => o.isMesh && (o.castShadow = o.receiveShadow = true));
    chests.push(c);
    return c;
  },
  unchest(list) {
    for (const c of list) {
      c.removeFromParent();
      chests.splice(chests.indexOf(c), 1);
    }
  },
  /** An iron cage like the prison cart's, stood in the inner ward for the dungeon mission. */
  cage(at, face) {
    const c = king.things.cage.clone();
    c.position.copy(at);
    c.position.y = heightAt(at.x, at.z) - 0.56; // the cage body is built to sit on a cart bed; stood on the ground, its sill rests at his feet
    c.rotation.y = face;
    scene.add(c);
    c.traverse((o) => o.isMesh && (o.castShadow = o.receiveShadow = true));
    cages.push(c);
    return c;
  },
  uncage(list) {
    for (const c of list) {
      c.removeFromParent();
      cages.splice(cages.indexOf(c), 1);
    }
  },
  /** The men on a cart jump down. */
  alight(from) {
    troop.with('crew').forEach((s, i) => {
      s.cart = null;
      from.on([i % 2 ? 1.7 : -1.7, 0.6 - i * 0.7], _a);
      s.f.position.set(_a.x, heightAt(_a.x, _a.z), _a.z);
      troop.rouse(s, player.position, true);
    });
  },
  horn() {
    sound.play('bell', { gain: 1.2, rate: 0.45, spread: 0 });
    for (const s of troop.with('army')) setTimeout(() => sound.play('yell', { at: s.f.position, gain: 1.4, rate: 0.9 }), Math.random() * 1500);
    for (const s of troop.with('bows')) troop.rouse(s, player.position, true);
  },
};

let garrisoned = false;
let townsWatch = []; // the towns' posts: centre, radii, and the men for each (filled in on load, see below)
const watchPosted = new Set(); // which of those posts currently have their men
/** The towns' watch and the ward's guards: there while the player is near, gone when he has left, as the garrison is. */
function townWatch() {
  townsWatch.forEach((post, i) => {
    const d = Math.hypot(player.position.x - post.x, player.position.z - post.z);
    if (watchPosted.has(i) && d > post.drop) {
      watchPosted.delete(i);
      troop.dismiss((s) => s.tag === 'townwatch' && s.watchPost === i);
    }
    if (!watchPosted.has(i) && d < post.near && !mission?.army) {
      watchPosted.add(i);
      for (const [kind, options] of post.men) waiting.push([kind, options, (s) => (s.watchPost = i)]);
    }
  });
}
/** The men of the king's castle and city are there while the player is near. */
function garrison() {
  const d = between(king.out(0, 0, 90), player.position);
  if (garrisoned && d > 380) {
    garrisoned = false;
    waiting.length = 0;
    troop.dismiss((s) => ['town', 'castle'].includes(s.tag));
  }
  if (garrisoned || d > 300 || mission?.army) return;
  garrisoned = true;
  const { spots } = king;
  const thin = king && story.open.some((m) => m.thin);
  const put = (kind, x, y, z, more) => waiting.push([kind, { at: king.out(x, y, z), ...more }]);
  const walks = (kind, list, y, tag) => list.forEach(([x0, z0, x1, z1]) => put(kind, x0, y, z0, { tag, beat: [king.out(x1, y, z1), king.out(x0, y, z0)] }));
  walks('watchman', spots.watch.slice(0, 9), 0, 'town');
  walks('guard', spots.beat.slice(0, thin ? 4 : 6), 0, 'castle');
  walks('hallguard', spots.beat2.slice(0, 2), 0, 'castle');
  walks('halberdier', spots.walk.filter((_, i) => i % 3 === 0), 13, 'castle');
  for (const [x, y, z, face] of [...spots.gatetower.slice(0, 2), ...spots.tower.filter((_, i) => !thin || i % 2)]) put('archer', x, y, z, { face, tag: 'castle' });
}

const BANNER_POST = [-118, -92]; // one of the king's men, alone in the fields west of the small castle
/** The lone standard-bearer in the middle of nowhere. He keeps his post between missions. */
function bannerPost() {
  if (mission || troop.all.some((s) => s.tag === 'banner')) return;
  const [x, z] = BANNER_POST;
  const s = troop.add('banner', { at: spot(x, z), face: Math.atan2(land.start[0] - x, land.start[1] - z), tag: 'banner', name: 'King’s standard-bearer' });
  s.holds = true;
}

/** The rebels won so far keep the small castle. */
function camp() {
  const near = !mission && Math.hypot(player.position.x, player.position.z) < 110;
  const there = troop.all.some((s) => s.tag === 'home');
  if (near === there || !story.men) return;
  if (there) return troop.dismiss((s) => s.tag === 'home');
  for (let i = 0; i < Math.min(9, story.men); i++) {
    const a = (i / 9) * Math.PI * 2 + 0.3;
    const at = spot(Math.sin(a) * 4.6, Math.cos(a) * 4.6 + 2);
    troop.add('rebel', { at, face: a + Math.PI, tag: 'home', ...(i === 0 && story.done.includes('godric') && { look: REBELS[3] }) }); // Godric among his farmers, in their clothes
  }
}

let cardLeft = 0;
function card(small, big, line, seconds = 5) {
  $('#bout small').textContent = small;
  $('#bout b').textContent = big;
  $('#bout span').textContent = line;
  document.body.classList.add('card');
  cardLeft = seconds;
}

/** Which mission starts here? And how is the one under way? */
function tell(dt) {
  garrison();
  townWatch();
  bannerPost();
  camp();
  for (let i = 0; i < 1 && waiting.length; i++) {
    const [kind, options, then] = waiting.shift();
    const s = troop.add(kind, options);
    then?.(s);
  }
  if (!mission) {
    if (cart.there && between(cart.position, player.position) > 160) cart.hide();
    for (const m of story.open) {
      const d = between(m.at(game), player.position);
      if (m.stage && d < 170 && !m.man?.alive) m.stage(game);
      if (m.cool && d > m.near + 15) m.cool = false;
      if (d < m.near && !m.cool) return begin(m);
    }
    return;
  }
  const end = mission.update(game, dt);
  if (!end) return;
  const m = mission;
  if (end === 'won') {
    story.finish(m);
    archer.count = arrowMax;
    if (m.army) {
      mode = 'won';
      clock = 0;
      slow = 0.25;
      return;
    }
    m.end?.(game, m);
    mission = null;
    sound.play('bell', { gain: 0.7, rate: 0.85, spread: 0 });
    card('Done', m.title, m.news, 5);
  } else {
    m.end?.(game, m);
    mission = null;
    m.cool = true;
    m.man = null;
    troop.dismiss((s) => !['town', 'castle', 'townwatch'].includes(s.tag));
    hint(end, 6);
  }
  $('#goal').classList.remove('on');
}

function begin(m) {
  if (m.army) {
    waiting.length = 0;
    garrisoned = false;
    watchPosted.clear();
  }
  troop.dismiss((s) => m.army || !(['town', 'castle', 'townwatch'].includes(s.tag) || s === m.man));
  mission = m;
  entered.copy(player.position);
  $('#goal').classList.add('on');
  $('#hint').classList.remove('on');
  m.begin(game);
  card(`Part ${story.done.length + 1} of ${MISSIONS.length}`, m.title, m.line);
  sound.play('bell', { gain: 0.8, rate: 0.7, spread: 0 });
}

/** Straight to a mission: again after a defeat, or for a test. */
function again(m, at) {
  clear();
  m.man = null;
  onFoot(archer.man.armed);
  const to = m.at(game);
  player.reset({ at: at ? spot(at.x, at.z) : spot(to.x, to.z), face: at ? towards(at, to) : 0 });
  bring(towards(to, player.position) + 0.4, 5, player.heading);
  view.behind(player.heading + Math.PI);
  roam();
  begin(m);
}

// ---- what can be done here with E

let deed = null; // within reach now
let doing = null; // under way: { ...deed, t }
function deeds(dt) {
  deed = null;
  const list = mission?.deeds?.(game) ?? [];
  // the postern opens from the inside too, whatever he is there for; and a shop counter invites him to trade
  if (!rider.riding && !player.dead && !shopping) {
    let best = Infinity;
    for (const d of list) {
      const away = between(d.at, player.position);
      if (away > d.reach || away > best || Math.abs(d.at.y - player.position.y) > 2.2) continue;
      best = away;
      deed = d;
    }
    if (!deed && towns?.shops) {
      for (const s of towns.shops) {
        const away = between(s.counter, player.position);
        if (away > 2.6 || away > best || Math.abs(s.counter.y - player.position.y) > 2.4) continue;
        best = away;
        deed = { at: s.counter, reach: 2.6, text: `Trade with ${s.keeper}`, hold: 0.05, run: () => openShop(s) };
      }
    }
  }
  if (!doing) return;
  if (!deed || deed.text !== doing.text || !player.free || player.speed > 0.7) return void (doing = null);
  player.want.face = towards(player.position, doing.at);
  doing.t += dt;
  if (doing.t < doing.hold) return;
  const { run } = doing;
  doing = null;
  run();
}

// ---- trading in the towns' shops (built in towns.js, stocked in trades.js)

const owned = (item) => !!item.group && (kit[item.group] ?? 0) >= item.level;
function shopWhy(item) {
  if (owned(item)) return 'Yours already';
  if (story.silver < dealPrice(item)) return `Not enough silver — you have ${story.silver}`;
  if (item.kind === 'ammo' && archer.count >= arrowMax) return 'Your quiver is full';
  if (item.kind === 'horse' && steed && steed.wind >= 99) return 'Your horse is fresh-winded already';
  if (item.kind === 'eat' && player.health >= player.full && !item.stamina) return 'You are hale; buy food when hurt';
  if (item.kind === 'eat' && item.stamina && player.health >= player.full && player.stamina >= 100) return 'You are hale and rested';
  return '';
}
function buy(item) {
  const why = shopWhy(item);
  if (why) { $('#shop-note').textContent = why; return; }
  story.silver -= dealPrice(item);
  story.save();
  let msg = '';
  if (item.group) {
    kit[item.group] = item.level;
    if (['sword', 'shield', 'armour', 'bow'].includes(item.group)) (kit.wear ??= {})[item.group] = 100; // a new piece is pristine
    saveKit();
    if (item.group === 'shield') { player.shieldOn = true; applyKit(); dressed(); }
    else if (item.group === 'armour' && item.level >= 2) { player.heavyArmour = true; applyKit(); dressed(); }
    else applyKit();
    if (item.group === 'quiver') archer.count = arrowMax;
    if (item.group === 'tonic') player.health = Math.min(player.full, player.health + 15);
    sound.play('chain', { at: player.position, gain: 1.2 });
    msg = `${item.name} bought.` + (item.group === 'armour' && item.level >= 2 ? ' Heavy harness on — press H to take it off.' : item.group === 'shield' ? ' Shield up — press G to lay it down.' : '');
  } else if (item.kind === 'ammo') {
    archer.count = Math.min(arrowMax, archer.count + item.arrows);
    sound.play('quiver', { at: player.position, gain: 1 });
    msg = `${item.name} — your quiver holds ${archer.count}.`;
  } else if (item.kind === 'horse') {
    if (steed) steed.wind = 100;
    sound.play('quiver', { at: player.position, gain: 0.8 });
    msg = `${item.name} — your horse blows easy again.`;
  } else {
    player.health = Math.min(player.full, player.health + (item.heal ?? 0));
    if (item.stamina) player.stamina = Math.min(100, player.stamina + item.stamina);
    sound.play('quiver', { at: player.position, gain: 0.7 });
    msg = item.heal >= 999 ? `${item.name} — you wake whole.` : item.stamina ? `${item.name} — breath back${item.heal ? ', wounds eased (' + Math.round(player.health) + ')' : ''}.` : `${item.name} — wounds mended (${Math.round(player.health)} left).`;
  }
  renderShop(msg);
}
/** One try at beating the price down: win and everything drops fifteen in the hundred; lose and the keeper stands firmer. */
function haggle() {
  if (!shopping || !deal || deal.left <= 0 || deal.pct < 1) return;
  deal.left--;
  const first = shopping.keeper.split(' ')[0];
  const chance = 0.62 - (keeperHash(shopping.keeper) % 3) * 0.09; // some keepers drive a harder bargain than others
  if (Math.random() < chance) {
    deal.pct = 0.85;
    sound.play('chain', { at: player.position, gain: 0.8, rate: 1.4 });
    renderShop(`${first} weighs you up, then nods. “Fifteen in the hundred off — and not another word.”`);
  } else {
    if (deal.pct === 1) deal.pct = 1.1;
    sound.play('chain', { at: player.position, gain: 0.7, rate: 0.75 });
    renderShop(deal.left > 0 ? `${first} folds arms and shakes a head. “The guild sets the price.”` : `“Enough haggling.” ${first} turns back to work — dearer than before.`);
  }
}
/** Sells one bundle of plunder, pork or arrows at the counter's going rate. */
function sellGood(row) {
  const need = row.bundle ?? 1;
  if (row.good === 'arrows') {
    if (!archer || archer.count < need) return renderShop('You have no arrows to spare.');
    archer.count -= need;
  } else {
    if ((pack[row.good] ?? 0) < need) return renderShop(`No ${GOODS[row.good].toLowerCase()} to sell.`);
    pack[row.good] -= need;
    savePack();
  }
  story.silver += row.price;
  story.save();
  sound.play('chain', { at: player.position, gain: 0.9, rate: 1.25 });
  renderShop(`${row.good === 'arrows' ? `${need} arrows` : GOODS[row.good]} sold for ${row.price} silver.`);
}
function mend(row) {
  if (100 - condOf(row.group) < 2) return renderShop(`Your ${GEAR_NOUN[row.group]} is sound enough.`);
  const price = mendPrice(row);
  if (story.silver < price) return renderShop(`Not enough silver — you have ${story.silver}.`);
  story.silver -= price;
  story.save();
  (kit.wear ??= {})[row.group] = 100;
  saveKit();
  applyKit();
  sound.play('chain', { at: player.position, gain: 1.1, rate: 1.3 });
  sound.play('clash', { at: player.position, gain: 0.6, rate: 1.2 });
  renderShop(`${row.act} — done. Your ${GEAR_NOUN[row.group]} is sound as new (${price} silver).`);
}
function renderShop(note = '') {
  const s = shopping;
  if (!s) return;
  const type = SHOP_TYPES[s.trade];
  $('#shop-place').textContent = s.town || 'Town';
  $('#shop-title').textContent = s.title;
  $('#shop-keeper').textContent = `${s.keeper} · ${type.title.toLowerCase()}`;
  $('#shop-purse').textContent = `${story.silver} silver`;
  $('#shop-blurb').textContent = type.blurb;
  const stock = $('#shop-stock');
  stock.replaceChildren();
  type.stock.forEach((id) => {
    const item = ITEMS[id];
    if (!item) return;
    const b = document.createElement('button');
    b.type = 'button';
    const name = document.createElement('b');
    name.textContent = item.name;
    const price = document.createElement('span');
    price.className = 'price';
    price.textContent = owned(item) ? 'Owned' : `${dealPrice(item)} silver`;
    const desc = document.createElement('span');
    desc.className = 'desc';
    desc.textContent = item.desc;
    b.append(name, price, desc);
    const why = shopWhy(item);
    if (why) {
      b.disabled = true;
      const o = document.createElement('span');
      o.className = 'own';
      o.textContent = why;
      b.append(o);
    } else b.onclick = () => buy(item);
    stock.append(b);
  });
  const hb = $('#shop-haggle');
  hb.disabled = !deal || deal.left <= 0 || deal.pct < 1;
  hb.textContent = deal?.pct < 1 ? 'A bargain struck' : deal?.left > 0 ? `Beat the price down (${deal.left} ${deal.left === 1 ? 'try' : 'tries'} left)` : 'No more haggling';
  const sells = SELLS[s.trade] ?? [];
  $('#shop-sell-title').hidden = !sells.length;
  const sellBox = $('#shop-sell');
  sellBox.style.display = sells.length ? 'grid' : 'none';
  sellBox.replaceChildren();
  for (const row of sells) {
    const need = row.bundle ?? 1;
    const have = row.good === 'arrows' ? archer.count : (pack[row.good] ?? 0);
    const b = document.createElement('button');
    b.type = 'button';
    const name = document.createElement('b');
    name.textContent = row.good === 'arrows' ? `Sell ${need} arrows` : `Sell ${GOODS[row.good]}`;
    const price = document.createElement('span');
    price.className = 'price';
    price.textContent = `${row.price} silver`;
    const desc = document.createElement('span');
    desc.className = 'desc';
    desc.textContent = row.good === 'arrows' ? `From your quiver — you carry ${have}.` : `${GOODS[row.good]} in your pack: ${have}. Taken from the fallen.`;
    b.append(name, price, desc);
    if (have < need) {
      b.disabled = true;
      const o = document.createElement('span');
      o.className = 'own';
      o.textContent = 'None to sell';
      b.append(o);
    } else b.onclick = () => sellGood(row);
    sellBox.append(b);
  }
  const mends = MENDS[s.trade] ?? [];
  $('#shop-mend-title').hidden = !mends.length;
  const mendBox = $('#shop-mend');
  mendBox.style.display = mends.length ? 'grid' : 'none';
  mendBox.replaceChildren();
  for (const row of mends) {
    const cond = condOf(row.group);
    const noGear = (row.group === 'armour' && !kit.armour) || (row.group === 'shield' && !kit.shield);
    const price = mendPrice(row);
    const b = document.createElement('button');
    b.type = 'button';
    const name = document.createElement('b');
    name.textContent = row.act;
    const priceEl = document.createElement('span');
    priceEl.className = 'price';
    priceEl.textContent = `${price} silver`;
    const desc = document.createElement('span');
    desc.className = 'desc';
    desc.textContent = noGear ? `You carry no ${GEAR_NOUN[row.group]} to mend.` : `Your ${GEAR_NOUN[row.group]} is ${Math.round(cond)}% sound.`;
    b.append(name, priceEl, desc);
    if (noGear || cond > 97 || story.silver < price) {
      b.disabled = true;
      const o = document.createElement('span');
      o.className = 'own';
      o.textContent = noGear ? 'None to mend' : cond > 97 ? 'Sound enough' : 'Not enough silver';
      b.append(o);
    } else b.onclick = () => mend(row);
    mendBox.append(b);
  }
  if (note) $('#shop-note').textContent = note;
}
function openShop(s) {
  if (!s || shopping || mode !== 'roam' || paused || rider.riding || player.dead) return;
  shopping = s;
  deal = { pct: 1, left: keeperHash(s.keeper) % 3 === 2 ? 2 : 3 }; // two or three tries at beating the price down
  if (shopLight) { shopLight.position.copy(s.lamp); shopLight.intensity = 26; }
  paused = true;
  document.body.classList.add('shopping');
  controls.enable(false);
  $('#shop').classList.add('on');
  renderShop(`You carry ${story.silver} silver. Esc or Leave to go.`);
  sound.play('chain', { at: player.position, gain: 0.8, rate: 1.2 });
  $('#shop-leave').focus({ preventScroll: true });
}
function closeShop() {
  if (!shopping) return;
  shopping = null;
  deal = null;
  $('#shop').classList.remove('on');
  $('#shop-stock').replaceChildren();
  $('#shop-sell').replaceChildren();
  $('#shop-mend').replaceChildren();
  $('#shop-note').textContent = '';
  document.body.classList.remove('shopping');
  paused = false;
  if (mode === 'roam') controls.enable(true);
}
$('#shop-leave').addEventListener('click', closeShop);
$('#shop-haggle').addEventListener('click', haggle);
document.addEventListener('keydown', (e) => {
  if (!shopping) return;
  if (e.code === 'KeyE') return closeShop();
  if (e.code.startsWith('Digit')) {
    const id = SHOP_TYPES[shopping.trade].stock[Number(e.code.slice(5)) - 1];
    if (id) buy(ITEMS[id]);
  }
});

let hintLeft = 0;
function hint(text, seconds) {
  $('#hint').textContent = text;
  $('#hint').classList.add('on');
  hintLeft = seconds;
}

function finish(won) {
  mode = 'over';
  controls.enable(false);
  if (won) {
    const m = Math.round(story.time / 60);
    $('#over h2').textContent = `${KING_NAME} is dead`;
    $('#over p').textContent = `The valley is free. It took ${m < 2 ? 'a minute' : `${m} minutes`}, ${story.men} rebels and ${story.silver} silver of the king’s own.`;
    $('#again').textContent = 'Play again';
    $('#again').onclick = () => curtain(() => (story.clear(), setOut()));
  } else {
    story.falls++;
    const m = mission;
    $('#over h2').textContent = 'You have fallen';
    $('#over p').textContent = m ? 'The rebellion needs you. Try again, or ride somewhere else first.' : 'The king’s men are many. Go round them, or come back with friends.';
    $('#again').textContent = m ? 'Try this again' : 'Go on';
    $('#again').onclick = () => curtain(() => (m ? again(m, entered) : setOut()));
  }
  show('over');
  $('#again').focus({ preventScroll: true });
}

let drawing = false; // the black curtain is on its way
function curtain(then) {
  if (drawing) return;
  drawing = true;
  $('#curtain').classList.add('on');
  setTimeout(() => {
    then();
    drawing = false;
    $('#curtain').classList.remove('on');
  }, 420);
}

function pause(on = !paused) {
  if (!['roam', 'won', 'lost'].includes(mode) || on === paused || drawing) return;
  paused = on;
  document.body.classList.toggle('paused', on);
  controls.enable(!on);
  if (on) $('#resume').focus({ preventScroll: true });
}

// ---- the camera

const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _c = new THREE.Vector3();
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

const view = {
  yaw: 0, // direction from the player to the camera
  pitch: 0.12,
  sinceLook: 9,
  distance: 3.7,
  shown: 3.7,
  aim: 0, // 1: close behind his right shoulder, along the arrow
  snap: true,
  focus: new THREE.Vector3(),
  menu() {
    this.pitch = 0.02;
    this.snap = true;
  },
  behind(yaw) {
    this.yaw = yaw;
    this.pitch = 0.13;
    this.snap = true;
  },
  /** While a rival is there: the crosshair starts out on him. */
  sight(dt, to, sharp) {
    const x = to.x - this.focus.x;
    const z = to.z - this.focus.z;
    const k = 1 - Math.exp(-sharp * dt);
    this.yaw += wrap(Math.atan2(-x, -z) - this.yaw) * k;
    this.pitch += (Math.atan2(this.focus.y - to.y, Math.hypot(x, z)) - this.pitch) * k;
  },
  look(dx, dy) {
    const fine = 1 - 0.45 * this.aim;
    dx *= fine;
    dy *= fine;
    this.yaw -= dx * 0.0032;
    this.pitch = clamp(this.pitch + dy * 0.0022, this.aim > 0.3 ? -0.8 : -0.32, 0.9);
    this.sinceLook = 0;
  },
  update(dt) {
    const p = player.position;
    const tall = lens.aspect < 0.8;
    this.sinceLook += dt;
    let want = tall ? 4.7 : 3.7;
    if (mode === 'menu') {
      want = tall ? 3.6 : 2.7;
      this.yaw = Math.atan2(land.start[0], land.start[1]) + 0.12 + Math.sin(clock / 5) * 0.08; // the castle behind him
      // the panel takes the left of a wide screen and the bottom of a tall one
      const aside = tall ? 0 : Math.min(0.75, lens.aspect * 0.4);
      _a.set(p.x - Math.cos(this.yaw) * aside, p.y + (tall ? 0.85 : 1.36), p.z + Math.sin(this.yaw) * aside);
    } else {
      _a.set(p.x, p.y + (target ? 1.22 : 1.42), p.z);
      if (!target && mode === 'roam') {
        want += rider.riding ? 2.4 : 0.7;
        if (rider.riding) _a.y += 0.05;
        // swings round behind him by itself when the player leaves the camera alone
        const v = player.velocity;
        if (this.sinceLook > (rider.riding ? 1 : 1.6) && player.speed > 1.2) {
          const off = wrap(Math.atan2(-v.x, -v.z) - this.yaw);
          if (Math.abs(off) < 2.4) this.yaw += off * (1 - Math.exp(-(rider.riding ? 1.7 : 0.9) * dt));
        }
      }
      if (target && !player.dead && !archer.aiming) {
        const d = between(p, target.position);
        const k = Math.min(0.42, 1.3 / Math.max(d, 0.1));
        _a.x += (target.position.x - p.x) * k;
        _a.z += (target.position.z - p.z) * k;
        _a.y += (target.position.y - p.y) * k;
        want += clamp(d - 2.5, 0, 2.5) * 0.3 + (alive().length > 1 ? 0.7 : 0);
        // over the shoulder, so the other man is not hidden behind the player
        const off = wrap(towards(target.position, p) - this.yaw);
        const goal = off - Math.sign(off || 1) * 0.42;
        this.yaw += clamp(goal, -1.6, 1.6) * (1 - Math.exp(-(this.sinceLook > 0.8 ? 2.6 : 0.3) * dt));
      }
      if (mode === 'won') want -= 0.5;
    }
    this.aim = damp(this.aim, archer.aiming && mode !== 'menu' ? 1 : 0, 9, dt);
    if (this.aim < 0.01) this.aim = 0;
    if (!archer.aiming) this.pitch = Math.max(this.pitch, damp(this.pitch, -0.3, 4, dt));
    if (this.aim) {
      const side = rider.riding ? 0.95 : 0.88; // clear of his elbow
      _c.set(p.x + Math.cos(this.yaw) * side, p.y + (rider.riding ? 1.75 : 1.68), p.z - Math.sin(this.yaw) * side);
      _a.lerp(_c, this.aim);
      want += ((rider.riding ? 3.1 : 2.15) - want) * this.aim;
    }
    // at a gallop the camera keeps up, without the ups and downs
    const k = this.snap ? 1 : 1 - Math.exp(-(7 + this.aim * 13) * dt);
    if (rider.riding && !this.snap) this.focus.addScaledVector(player.velocity, dt);
    this.focus.lerp(_a, k);
    this.distance = this.snap ? want : damp(this.distance, want, 3 + this.aim * 6, dt);

    const c = Math.cos(this.pitch);
    _b.set(Math.sin(this.yaw) * c, Math.sin(this.pitch), Math.cos(this.yaw) * c);
    let far = this.distance; // stops short of the walls
    for (let d = 0.4; d < this.distance; d += 0.2) {
      _c.copy(this.focus).addScaledVector(_b, d);
      const { x, z } = _c;
      yard.collide(_c, 0.25);
      if (Math.hypot(_c.x - x, _c.z - z) < 0.01 && _c.y > heightAt(x, z, _c.y) + 0.2 && !king.full(_c, 0.22)) continue;
      far = Math.max(0.6, d - 0.2);
      break;
    }
    const wide = baseFov + clamp((player.speed - 6) / 7, 0, 1) * 7 * (1 - this.aim) - this.aim * (5 + 9 * archer.drawn);
    if (Math.abs(wide - lens.fov) > 0.01) {
      lens.fov = this.snap ? wide : damp(lens.fov, wide, 2.5 + this.aim * 4, dt);
      lens.updateProjectionMatrix();
    }
    this.shown = far < this.shown || this.snap ? far : damp(this.shown, far, 4, dt);
    this.snap = false;
    lens.position.copy(this.focus).addScaledVector(_b, this.shown);
    lens.position.y = Math.max(heightAt(lens.position.x, lens.position.z, lens.position.y) + 0.3, lens.position.y);
    if (shake > 0.001) {
      lens.position.x += Math.sin(clock * 71) * shake * 0.05;
      lens.position.y += Math.sin(clock * 83 + 1) * shake * 0.05;
      shake *= Math.exp(-9 * dt);
    }
    lens.lookAt(this.focus);
    lens.updateMatrixWorld();
  },
};

// ---- the player's hands

/** Where the keys or the stick point, on the ground. */
function wanted() {
  const m = controls.move();
  const sin = Math.sin(view.yaw);
  const cos = Math.cos(view.yaw);
  return { x: m.x * cos - m.y * sin, z: -m.x * sin - m.y * cos, pace: m.pace };
}
const fighting = () => mode === 'roam' && !paused && !rider.riding;
/** Taking up and laying down the shield (G) and the heavy armour (H). The shield covers him wide and cheap;
    without it he guards with the sword — a narrower guard that costs more. A shield slows his run, heavy armour
    slows everything, and shield and heavy armour together leave him no run at all. */
function dressed() {
  const hide = [...(player.shieldOn ? [] : ['Shield']), ...(player.heavyArmour ? [] : [['Armour', 'steel']])];
  player.wear(player.gearSet, 'none', { hide });
  archer.take(player.armed); // the stowed shield copy follows the thing itself
}
function shieldToggle() {
  if (paused || !(fighting() || (rider.seated && mode === 'roam')) || archer.swap) return;
  player.shieldOn = !player.shieldOn;
  dressed();
  applyKit();
  sound.play('chain', { at: player.position, gain: 1.1 });
  hint(player.shieldOn ? `Shield up. ${touch ? 'Hold Shield' : 'Hold guard'} to cover wide${player.heavyArmour ? ' — heavy armour and shield: no running at all.' : '.'}` : `Shield off. ${touch ? 'Hold Shield' : 'Hold guard'} to guard with the sword: narrower, costs more, and a thrust slips past it.`, 5);
}
function armourToggle() {
  if (paused || !(fighting() || (rider.seated && mode === 'roam')) || archer.swap) return;
  player.heavyArmour = !player.heavyArmour;
  dressed();
  applyKit(); // heavy harness only turns wounds while it is on
  sound.play('chain', { at: player.position, gain: 1.1 });
  hint(player.heavyArmour ? `Heavy armour on. Slower on foot${player.shieldOn ? ', and shield and armour together: no running at all.' : '.'}` : 'Heavy armour off.', 4);
}
const controls = createControls(canvas, { stick: $('#stick'), attack: $('#attack'), guard: $('#guard'), dodge: $('#dodge'), ride: $('#ride'), weapon: $('#weapon'), shield: $('#shield'), armour: $('#armour') }, {
  shield: shieldToggle,
  armour: armourToggle,
  thrust: () => fighting() && !archer.armed && !archer.swap && player.thrust(),
  backcut: () => fighting() && !archer.armed && !archer.swap && player.backcut(),
  feint: () => fighting() && !archer.armed && !archer.swap && player.feint(),
  attack: () => fighting() && !archer.armed && !archer.swap && player.attack(),
  heavy: () => fighting() && !archer.armed && !archer.swap && player.heavy(),
  press() {
    if (!archer.armed || paused || !(fighting() || (rider.seated && !halting && mode === 'roam'))) return;
    if (archer.press()) settling = target ? 0.5 : 0;
    else if (!archer.count) hint(touch ? 'No arrows left. Walk over them to pick them up.' : 'No arrows left. Walk over them to pick them up, or press F for your sword.', 4);
  },
  lift() {
    if (archer?.aiming && archer.blocked) hint('You cannot shoot to that side from the saddle. Turn your horse.', 3);
    archer?.lift();
  },
  drop: () => archer?.cancel(),
  aim: (dx, dy) => archer.armed && view.look(dx, dy),
  change() {
    if (paused || !(fighting() || (rider.seated && mode === 'roam')) || !archer.change()) return;
    sound.play('chain', { at: player.position, gain: 1.1 });
    if (!learnt && archer.swap.to === 'bow') {
      learnt = true;
      hint(HOW_TO_SHOOT(), 7);
    }
  },
  release: () => player.release(),
  ride,
  dodge() {
    if (rider.seated && !paused) {
      if (steed.jump()) sound.play('chain', { at: player.position, gain: 1.2 });
      return;
    }
    const w = wanted();
    if (!fighting() || !player.dodge(w.x * w.pace, w.z * w.pace)) return;
    sound.play('chain', { at: player.position, gain: 1.4 });
    effects.dust(player.position, 5, 0.7);
  },
  target() {
    const list = alive();
    if (list.length) target = list[(list.indexOf(target) + 1) % list.length];
  },
  pause: () => (shopping ? closeShop() : pause()),
  look: (dx, dy) => view.look(dx, dy),
});
document.addEventListener('pointerlockchange', () => {
  if (!document.pointerLockElement && (fighting() || (rider?.riding && !paused))) pause(true);
});
document.addEventListener('visibilitychange', () => document.hidden && pause(true));

const HOW_TO_SHOOT = () => (touch ? 'Hold Shoot to draw, drag to aim, let go to shoot.' : 'Hold left click to draw, aim with the mouse, let go to shoot. Right click lowers the bow.');
let learnt = false; // has been told how to shoot
let settling = 0; // the camera is still turning to the target

function drive() {
  controls.update();
  if (target && (target.dead || between(target.position, player.position) > 15 || !troop.of(target)?.awake)) target = null;
  if (!target) {
    const near = alive().filter((f) => between(f.position, player.position) < 9);
    target = near.sort((a, b) => between(a.position, player.position) - between(b.position, player.position))[0] ?? null;
  }
  const w = wanted();
  const can = fighting() || mode === 'won';
  const running = w.pace > 0.7;
  // What he carries decides how fast he can go: a shield costs him the top of his run, heavy armour costs him
  // everywhere, and the two together cost him the run entirely — he walks, and that is that.
  let paceMul = 1;
  let runMul = 1;
  if (player.heavyArmour) {
    paceMul *= 0.72;
    runMul *= 0.62;
  }
  if (player.shieldOn) {
    paceMul *= 0.9;
    runMul *= 0.74;
  }
  if (player.heavyArmour && player.shieldOn) runMul = 0;
  const walkV = WALK * Math.min(1, w.pace / 0.55) * paceMul;
  const v = can && w.pace ? (running && runMul > 0 ? Math.max(walkV, (target ? RUN : JOURNEY) * w.pace * runMul) : walkV) : 0;
  player.want.x = w.x * v;
  player.want.z = w.z * v;
  player.guard(can && controls.guarding);
  if (target) {
    const way = towards(player.position, target.position);
    const heading = Math.atan2(w.x, w.z);
    // fights facing his man, but turns to run
    const away = v > 2.6 && !player.guarding && Math.cos(heading - way) < 0.75;
    player.want.face = away ? heading : way;
    player.lunge = clamp((between(player.position, target.position) - 1.15) / 0.6, 0.2, 2.1);
  } else if (v) player.want.face = Math.atan2(w.x, w.z);
  if (!archer.armed) return;
  player.guard(false);
  if (controls.guarding) archer.cancel();
  if (!archer.aiming) return;
  // side-on, and no faster than a walk
  const slow = Math.min(1, 1.5 / Math.max(v, 0.01));
  player.want.x *= slow;
  player.want.z *= slow;
  player.want.face = view.yaw + Math.PI - 0.62;
}

// ---- the bow

/** Far along the middle of the picture. */
const ahead_ = (far, out) => out.set(0, 0, -1).transformDirection(lens.matrixWorld).multiplyScalar(far).add(lens.position);
const shotSpeed = (power) => 26 + 32 * power;

/** What lies under the crosshair, whoever or whatever it is. */
function sighted() {
  const from = ahead_(view.shown + 0.6, new THREE.Vector3());
  const to = new THREE.Vector3();
  const men = foes();
  const wall = yard.solid(from, ahead_(view.shown + 170, to))?.point; // once for the whole way: it is the slow part
  const near = wall ? wall.distanceTo(from) : Infinity;
  for (let d = 0; d < 170; d += 5) {
    ahead_(view.shown + 5.6 + d, to);
    let man = null;
    for (const f of men) {
      const h = touches(f, from, to);
      if (h) man = from.clone().lerp(to, h.k);
    }
    const stop = world.solid(from, to, true);
    if (man) return man;
    if (stop) return stop.point;
    if (near < d + 5) return wall;
    from.copy(to);
  }
  return to;
}

/** A thumb is not a mouse: an arrow that goes close to a rival goes to him, and to where he will be. */
function helped(point, speed) {
  if (!touch) return point;
  const way = _a.subVectors(point, lens.position).normalize().clone();
  let best = 0.075;
  for (const f of foes()) {
    const chest = f.chest.getWorldPosition(new THREE.Vector3());
    const off = _b.subVectors(chest, lens.position).angleTo(way);
    if (off > best) continue;
    best = off;
    point = chest.addScaledVector(f.velocity, chest.distanceTo(player.position) / speed);
  }
  return point;
}

const archery = {
  nock() {
    sound.play('quiver', { at: player.position, gain: 0.9 });
    setTimeout(() => sound.play('nock', { at: player.position, gain: 0.8 }), 380);
  },
  draw() {
    this.creak = sound.play('draw', { at: player.position, gain: 1.1 });
  },
  loose(power) {
    try {
      this.creak?.stop();
    } catch {}
    const speed = shotSpeed(power);
    const from = archer.along.clone().multiplyScalar(ARROW).add(archer.nockAt);
    const way = lob(from, helped(sighted(), speed), speed, new THREE.Vector3());
    arrows.loose(from, way, speed, (12 + 26 * power) * [1, 1.25, 1.5][Math.min(2, kit.bow | 0)] * wornMul('bow'), 'rebel').mine = true; // a bought bow strikes harder; a worn stave shoots softer
    wear('bow', 0.7);
    sound.play('loose', { at: player.position, gain: 0.8 + power * 0.5 });
    sound.play('pass', { at: player.position, gain: 0.5, rate: 1.15 });
  },
  swap(to) {
    inHand(to === 'bow');
    sound.play(to === 'bow' ? 'quiver' : 'metal', { at: player.position, gain: 0.6 });
  },

  /** An arrow gets to a man. Returns true if it stays in his shield. */
  hit(f, part, arrow, way) {
    const { mine } = arrow;
    let damage = arrow.damage * { head: 1.7, body: 1, leg: 0.7 }[part];
    _a.copy(arrow.p);
    if (f === player && rider.riding) return wounded(damage), false;
    const s = troop.of(f);
    if (mine && s?.state === 'calm') damage *= 2.4; // he never saw it coming
    const result = pierce(f, way, damage, part === 'head' && arrow.damage > 30);
    if (f === player && kit.armour && (result === 'hit' || result === 'killed')) wear('armour', part === 'head' ? 2 : 1.2);
    if (mine && s) troop.struck(s, player.position);
    if (f === player) flash();
    if (result === 'blocked' || result === 'broken') {
      sound.play('shield', { at: f.position, gain: 1.6, rate: 1.1 });
      if (result === 'broken') hint(f === player ? 'Your guard is broken' : 'His guard is broken', 1.4);
      return true;
    }
    effects.sparks(_a, 8, 0.6, f.position.y);
    sound.play('hit', { at: f.position, gain: 1.8, rate: 1.15 });
    sound.play('metal', { at: f.position, gain: 0.8, rate: 1.1 });
    if (part === 'head' && mine) hint('Hit in the head', 1);
    if (result === 'killed') {
      sound.play('die', { at: f.position, gain: 2, rate: 0.9 });
      if (mine && f !== player) spoil(); // his arrow, his plunder
    } else sound.play('grunt', { at: f.position, gain: 1.5, rate: 0.86 });
    return false;
  },
  land(kind, point) {
    if (kind === 'stone') {
      effects.sparks(point, 10, 0.7, heightAt(point.x, point.z));
      sound.play('metal', { at: point, gain: 1.2, rate: 1.35 });
    } else if (kind === 'wood') sound.play('shield', { at: point, gain: 1.6, rate: 1.3 });
    else {
      sound.play('thump', { at: point, gain: 0.7, rate: 2.2 });
      effects.dust(point, 2, 0.4, 0.1);
    }
  },
};

/** The bow, the arrow on it and those on their way; after everyone has been posed. */
function shoot(dt) {
  const { aiming } = archer;
  if (player.dead) archer.cancel();
  archer.think(dt, archery);
  if (aiming && target && (settling > 0 || (touch && view.sinceLook > 0.5))) {
    settling -= dt;
    view.sight(dt, target.chest.getWorldPosition(_a), settling > 0 ? 11 : 4);
  }
  // the way the arrow leaves, for a target some way off
  ahead_(view.shown + 40, _b);
  player.chest.getWorldPosition(_c);
  const way = lob(_c, _b, shotSpeed(1), _way);
  if (archer.armed || archer.swap || archer.up) archer.pose(way, rider.riding ? steed.heading : player.heading, dt, rider.riding);
  else archer.arrow.visible = false;
  arrows.update(dt, world, [player, ...troop.all.filter((s) => s.alive && !s.held && !s.duel).map((s) => s.f)].filter((f) => !f.dead), archery);
  if (!['menu', 'over'].includes(mode) && !rider.riding && !player.dead && archer.count < arrowMax) {
    const n = arrows.gather(player.position, { reach: 1.1, high: 2.4, most: arrowMax - archer.count });
    archer.count += n;
    if (n) sound.play('quiver', { at: player.position, gain: 0.9 });
  }
  player.bow = archer;
  const cross = $('#cross');
  document.body.classList.toggle('aiming', aiming && !player.dead);
  cross.style.setProperty('--open', `${(26 - 19 * archer.drawn).toFixed(1)}px`);
  cross.classList.toggle('full', archer.drawn >= 1);
  cross.classList.toggle('no', !!archer.blocked);
  $('#arrows b').textContent = archer.count;
}
const _way = new THREE.Vector3();

// ---- blows

const flash = () => {
  $('#hurt').getAnimations().forEach((a) => a.cancel());
  $('#hurt').animate([{ opacity: 0.85 }, { opacity: 0 }], { duration: 600, easing: 'ease-out' });
};
/** Struck in the saddle. */
function wounded(damage) {
  if (player.dead) return;
  flash();
  shake = Math.max(shake, 0.7);
  sound.play('hit', { at: player.position, gain: 1.2 });
  player.health = Math.max(0, player.health - damage);
  sound.play(player.health ? 'grunt' : 'die', { at: player.position });
  if (player.health) return;
  rider.leave();
  document.body.classList.remove('riding');
  player.position.y = heightAt(player.position.x, player.position.z);
  player.dead = true;
  player.suffer('death', player.heading + Math.PI, 1);
}
const theirs = (from, to) => from !== player && to !== player; // two others: less noise, and time goes on

/** Shows and sounds what `strike` did. */
function blow(from, to, result, heavy) {
  if (theirs(from, to) && to.position.distanceTo(lens.position) > 30) return;
  const held = freeze;
  const shaken = shake;
  show_(from, to, result, heavy);
  if (theirs(from, to)) (freeze = held), (shake = shaken);
}
function show_(from, to, result, heavy) {
  _b.subVectors(from.position, to.position).setY(0).normalize();
  if (['blocked', 'parried', 'broken'].includes(result)) {
    const big = result !== 'blocked';
    to.arm.getWorldPosition(_a).addScaledVector(_b, 0.2);
    effects.sparks(_a, big ? 40 : 16, big ? 1.4 : 0.8, to.position.y);
    sound.play('shield', { at: to.position, gain: heavy ? 1.3 : 1, rate: heavy ? 0.8 : 0.95 });
    sound.play(result === 'parried' ? 'clash' : 'metal', { at: to.position, gain: result === 'parried' ? 1.2 : 0.6 });
    freeze = result === 'parried' ? 0.11 : 0.04;
    shake = Math.max(shake, big ? 0.8 : 0.35);
    if (result === 'parried' && to === player) {
      hint('Parried', 1);
    }
    if (result === 'broken' && !theirs(from, to)) hint(to === player ? 'Your guard is broken' : 'His guard is broken', 1.4);
    if (to === player) wear(player.shieldOn && kit.shield ? 'shield' : 'sword', heavy ? 1.6 : 1.0); // a held blow still costs edge or board
    return;
  }
  to.chest.getWorldPosition(_a).addScaledVector(_b, 0.24);
  effects.sparks(_a, heavy ? 26 : 12, heavy ? 1 : 0.7, to.position.y);
  sound.play('hit', { at: to.position, gain: heavy ? 1.3 : 1 });
  sound.play(Math.random() < 0.5 ? 'clash' : 'metal', { at: to.position, gain: 0.7, rate: 0.85 });
  sound.play('chain', { at: to.position });
  freeze = heavy ? 0.09 : 0.055;
  shake = Math.max(shake, to === player ? 1.1 : heavy ? 0.8 : 0.4);
  if (to === player) flash();
  if (from === player) wear('sword', heavy ? 1.7 : 1.1); // his edge turns on flesh and steel alike
  if (to === player && kit.armour) wear('armour', heavy ? 2.2 : 1.5);
  if (result === 'killed') {
    sound.play('die', { at: to.position, gain: 1.3, rate: 0.9 });
    if (to !== player && from === player) spoil(); // stripped before the crows: plunder for his pack
    if (to === player || troop.of(to)?.name) {
      slow = 0.28;
      freeze = 0.12;
    }
  } else sound.play('grunt', { at: to.position, rate: to === player ? 1 : 0.86 });
}

const _s = new THREE.Vector3();
const world = {
  height: heightAt,
  /** Ground, trees, rocks and walls between two points close to each other. */
  solid(from, to, open) {
    const hit = (!open && yard.solid(from, to)) || king.solid(from, to) || towns?.solid(from, to);
    if (hit) return hit;
    const n = Math.max(1, Math.ceil(from.distanceTo(to) / 0.25));
    for (let i = 1; i <= n; i++) {
      _s.lerpVectors(from, to, i / n);
      const kind = _s.y < heightAt(_s.x, _s.z, -1e6) ? 'earth' : yard.within(_s) ? null : plants.solid(_s);
      if (kind) return { point: _s.clone(), kind };
    }
    return null;
  },
  collide(p, radius, flying) {
    yard.collide(p, radius);
    if (yard.within(p)) return;
    king.collide(p, radius);
    if (king.inside(p)) return;
    towns?.collide(p, radius);
    plants.collide(p, radius, flying);
    // not into the lake, and not up the cliffs (on a causeway deck the deck is the ground here, not the hollow below)
    const h = heightAt(p.x, p.z, p.y);
    const gx = (heightAt(p.x + 1, p.z, p.y) - h) || 0;
    const gz = (heightAt(p.x, p.z + 1, p.y) - h) || 0;
    const slope = Math.hypot(gx, gz);
    const deep = land.lake - 0.3 - h;
    if (deep > 0 && slope > 1e-3) {
      const k = Math.min(0.5, deep / slope) / slope;
      p.x += gx * k;
      p.z += gz * k;
    } else if (slope > 0.8) {
      const k = Math.min(0.4, (slope - 0.8) * 0.4) / slope;
      p.x -= gx * k;
      p.z -= gz * k;
    }
  },
  onStep(f, v) {
    sound.play('step', { at: f.position, gain: v > 2.4 ? 1.1 : 0.6 });
    if (v < 2.4) return;
    sound.play('chain', { at: f.position, gain: 0.35 });
    effects.dust(f.position, 1, 0.45, 0.3);
  },
  onHoof(hoof, v, gait) {
    const at = hoof.getWorldPosition(_c);
    // the drawbridge is wood, the yards and the king's castle and city are stone, the open land is grass and dirt
    const o = king.out(0, 0, 0);
    const wood = Math.abs(at.x - o.x) < 2.75 && at.z - o.z > 93.1 && at.z - o.z < 105.7;
    const stone = !wood && (yard.within(at) || king.inside(at));
    const k = gait === 'run' ? 1.3 : gait === 'canter' ? 1.1 : 0.8;
    sound.play(wood ? 'hoofwood' : stone ? (gait === 'run' ? 'hoofstonerun' : 'hoofstone') : gait === 'walk' ? 'hoof' : 'hoofrun', { at, gain: k * (stone ? 1.15 : 1) });
    if (gait === 'walk') return;
    at.y = heightAt(at.x, at.z);
    effects.dust(at, gait === 'run' ? 2 : 1, gait === 'run' ? 0.8 : 0.5, 0.35);
  },
  onLand(horse) {
    sound.play('thump', { at: horse.position, gain: 0.8, rate: 1.2 });
    sound.play('chain', { at: horse.position, gain: 1 });
    effects.dust(horse.ends[0].position, 8, 1, 0.8);
    shake = Math.max(shake, 0.5);
  },
  onSwing(f, { heavy }) {
    sound.play('swing', { at: f.position, gain: heavy ? 1.5 : 1, rate: heavy ? 0.75 : 1 });
    if (!heavy && Math.random() > 0.3) return;
    sound.play('yell', { at: f.position, gain: heavy ? 1 : 0.6, rate: f === player ? 1 : 0.86 });
    f.shout = 1;
  },
};

/** The horse, with or without the player on it. */
function mounted(dt) {
  if (rider.riding) {
    const w = rider.seated && !halting && mode === 'roam' ? wanted() : { x: 0, z: 0, pace: 0 };
    // with a drawn bow the camera no longer steers: left and right turn the horse, forward keeps it going
    const m = archer.aiming && w.pace ? controls.move() : null;
    if (m) steed.drive(steed.heading - m.x * 0.7, m.y > -0.3 ? m.pace : 0, dt, world);
    else steed.drive(Math.atan2(w.x, w.z), w.pace, dt, world);
    if (halting && steed.speed < 0.4 && rider.seated) {
      halting = false;
      rider.getOff(1);
    }
    steed.object.updateMatrixWorld(true);
    player.guard(rider.seated && controls.guarding && !archer.armed);
    rider.update(dt, world);
    if (!rider.riding) document.body.classList.remove('riding');
  } else {
    // it does not follow him into a castle
    if (mode !== 'roam' || king.walled(player.position) || (yard.within(player.position) && !yard.within(steed.position))) steed.called = false;
    steed.come(player.position, dt, world, unseen);
  }
  steed.object.updateMatrixWorld(true);
  steed.reins(rider.hand, rider.riding ? rider.held * (1 - archer.up) : 0);
  const near = !rider.riding && rider.near && player.free;
  $('#prompt').classList.toggle('on', !!(deed || near));
  $('#prompt').style.setProperty('--k', doing ? Math.min(1, doing.t / doing.hold) : 0);
  if (deed || near) $('#prompt span').textContent = deed ? deed.text : 'Ride';
  $('#ride').textContent = rider.riding ? 'Get off' : deed ? 'Use' : near ? 'Ride' : 'Horse';
  $('#dodge').textContent = rider.riding ? 'Jump' : 'Roll';
  $('#shield').textContent = player.shieldOn ? 'Shield off' : 'Shield on';
  $('#armour').textContent = player.heavyArmour ? 'Armour off' : 'Armour on';
}

function fallen(f) {
  f.fallen = undefined;
  sound.play('thump', { at: f.position, gain: 1.1 });
  effects.dust(f.position, 12, 1.1, 1.4);
}

function step(real) {
  if (mode === 'loading') return;
  if (paused) real = 0;
  clock += real;
  if (hintLeft > 0 && (hintLeft -= real) <= 0) $('#hint').classList.remove('on');
  slow = damp(slow, 1, 0.9, real);
  let dt = real * (slow > 0.97 ? 1 : slow);
  if (freeze > 0) {
    freeze -= real;
    dt *= 0.06;
  }
  if (cardLeft > 0 && (cardLeft -= real) <= 0) document.body.classList.remove('card');
  if (mode !== 'menu') drive();
  if (mode === 'roam') {
    story.time += dt;
    if (!player.dead) {
      deeds(dt);
      tell(dt);
    }
    if (!troop.hostile.length) player.health = Math.min(player.full, player.health + 5 * dt); // gets his breath back
  }
  mounted(dt);
  if (!rider.riding) {
    player.update(dt, world);
    if (!player.dead) {
      steed.keepOut(player.position, player.radius);
      cart.keepOut(player.position, player.radius);
    }
    if (player.fallen !== undefined && (player.fallen += dt) > 0.85) fallen(player);
  }
  cart.update(dt, world, mission?.waits?.(game));
  cart.keepOut(steed.position, 0.75);
  troop.skipPlayer = rider.riding || player.dead || player.rolling;
  troop.update(dt, player, { camera: lens, hidden: player.dead, peace: mode !== 'roam' });
  folk.update(dt, lens.position);
  flames?.update(dt, lens.position);
  if (shopLight && towns?.shops) { // the nearest shop's lamp lights its room: one light, moved where it is needed
    let nearShop = null, nearD = 22;
    for (const s of towns.shops) { const d = between(s.lamp, player.position); if (d < nearD) { nearD = d; nearShop = s; } }
    const lampAt = shopping ? shopping.lamp : nearShop?.lamp;
    if (lampAt) { shopLight.position.lerp(lampAt, 1 - Math.exp(-8 * dt)); shopLight.intensity = damp(shopLight.intensity, 26, 8, dt); }
    else shopLight.intensity = damp(shopLight.intensity, 0, 8, dt);
  }
  for (const c of chests) c.swing(dt);
  for (const name of king.update(dt, lens)) {
    if (name === 'bridge') sound.play('thump', { at: king.out(0, 0, 105), gain: 3, rate: 0.7 }), (shake = 1), effects.dust(king.out(0, 0.2, 105), 16, 1.6, 3);
  }
  shoot(dt);
  scene.updateMatrixWorld();
  troop.blows(player, rider.riding);
  if (rider.riding) {
    // a blade reaches a man in the saddle, but not well
    for (const { f, foe } of troop.hostile) {
      if (foe !== player || !f.swing || f.landed || f.frame < f.swing.hit[0] + 1.5 || f.frame > f.swing.hit[1] || between(f.position, player.position) > f.reach) continue;
      f.landed = true;
      wounded(f.swing.damage * f.power * 0.6);
    }
  }
  if (mode === 'roam' && player.dead) {
    mode = 'lost';
    clock = 0;
    $('#hint').classList.remove('on');
  } else if (mode === 'won' && clock > 4) finish(true);
  else if (mode === 'lost' && clock > 2.8) finish(false);

  const men = [player, ...troop.all.filter((s) => s.f.object.visible && between(s.f.position, player.position) < 18).map((s) => s.f).sort((a, b) => between(a.position, player.position) - between(b.position, player.position)).slice(0, 9)];
  view.update(real);
  yard.update(dt, rider.riding ? [player, ...steed.ends, ...men.slice(1)] : [...men, ...steed.ends], lens);
  shared.time.value += dt;
  shared.viewer.value.copy(lens.position);
  frustum.setFromProjectionMatrix(_m.multiplyMatrices(lens.projectionMatrix, lens.matrixWorldInverse));
  terrain.update(lens, frustum);
  plants.update(lens, frustum);
  sound.place(yard.within(player.position));
  sound.near(yard.fires);
  effects.update(dt, men);
  readout();
  if (mode === 'roam') signs();
}
const _m = new THREE.Matrix4();

// ---- what the player reads

const pct = (k) => `${Math.round(k * 200) / 2}%`;
function readout() {
  const life = (el, f) => {
    for (const bar of el.querySelectorAll('b, u')) bar.style.width = pct(f.health / f.full);
  };
  life($('#health'), player);
  $('#stamina b').style.width = pct(player.stamina / 100);
  $('#stamina').classList.toggle('low', player.stamina < 14);
  // the men with a name, while they fight
  const named = troop.hostile.filter((s) => s.name && between(s.f.position, player.position) < 40).slice(0, 2);
  const key = named.map((s) => s.name).join();
  const box = $('#rivals');
  if (box.dataset.key !== key) {
    box.dataset.key = key;
    box.replaceChildren(...named.map((s) => {
      const el = document.createElement('div');
      el.innerHTML = '<span></span><i class="bar"><u></u><b></b></i>';
      el.firstChild.textContent = s.name;
      return el;
    }));
  }
  [...box.children].forEach((el, i) => life(el, named[i].f));
  $('#purse').textContent = `${story.men} rebels, ${story.silver} silver${pack.spoils || pack.game ? ` · ${pack.spoils} plunder, ${pack.game} pork` : ''}`;
}

// where something is to be done: a coat of arms and how far it is, over the place or at the edge of the screen
const mark = (html) => {
  const el = document.createElement('div');
  el.innerHTML = html;
  el.hidden = true;
  $('#marks').append(el);
  return el;
};
const marks = MISSIONS.map((m) => [m, mark(`<img alt="" src="${badge(m.look)}"><span></span>`)]);
const goalMark = mark('<i></i><span></span>');
const eyes = Array.from({ length: 6 }, () => mark('<em>?</em>')); // over men who have noticed something
/** Puts it over a place; returns false if that is out of sight and `strict`. */
function put(el, at, high, strict, taken) {
  const d = between(at, player.position);
  _a.set(at.x, at.y + high, at.z).applyMatrix4(lens.matrixWorldInverse);
  const behind = _a.z > -0.1;
  const t = Math.tan(THREE.MathUtils.degToRad(lens.fov / 2));
  let sx = _a.x / (Math.max(0.1, Math.abs(_a.z)) * t * lens.aspect);
  let sy = _a.y / (Math.max(0.1, Math.abs(_a.z)) * t);
  if (strict && (behind || Math.abs(sx) > 1 || Math.abs(sy) > 1)) return false;
  if (behind) sx = Math.sign(sx || 1) * 9;
  const wide = innerWidth / 2 - 44;
  sx = clamp(sx * (innerWidth / 2), -wide, wide);
  sy = clamp(-sy * (innerHeight / 2), -innerHeight / 2 + 84, innerHeight * (strict ? 0.5 : 0.12));
  // at the edge of the screen they stand below each other
  while (taken?.some(([x_, y_]) => Math.abs(x_ - sx) < 60 && Math.abs(y_ - sy) < 60)) sy += 12;
  taken?.push([sx, sy]);
  el.style.transform = `translate(${(innerWidth / 2 + sx).toFixed(1)}px, ${(innerHeight / 2 + sy).toFixed(1)}px)`;
  if (!strict) el.lastChild.textContent = `${d < 100 ? Math.round(d) : Math.round(d / 10) * 10} m`;
  return true;
}
function signs() {
  const taken = [];
  const open = mission ? [] : story.open;
  for (const [m, el] of marks) {
    el.hidden = !open.includes(m);
    if (el.hidden) continue;
    const { x, z } = m.at(game);
    put(el, _c.set(x, heightAt(x, z), z), 5.5 + between({ x, z }, player.position) * 0.02, false, taken);
  }
  const at = mission && aim_?.();
  goalMark.hidden = !at;
  if (at) put(goalMark, _c.copy(at), 2.6, false, taken);
  const wary = troop.all.filter((s) => s.side === 'king' && s.alive && s.state !== 'fight' && s.seen > 0.08);
  eyes.forEach((el, i) => {
    const s = wary[i];
    el.hidden = !s || !put(el, s.f.position, 2.25, true);
    if (s) el.style.setProperty('--seen', Math.min(1, s.seen));
  });
}

COATS.forEach((look, i) => {
  const b = document.createElement('button');
  b.type = 'button';
  b.setAttribute('aria-label', look.name);
  b.setAttribute('aria-pressed', i === coat);
  b.innerHTML = `<img alt="" src="${badge(look)}">`;
  b.onclick = () => {
    coat = i;
    localStorage.setItem('coat', i);
    [...$('#coats').children].forEach((el, k) => el.setAttribute('aria-pressed', k === i));
    player?.wear(setOf(starterFor(look)), 'none', { hide: [['Armour', 'steel']] }); // he starts with patched clothes, whatever banner he chose
    steed?.wear(clothOf(look));
  };
  $('#coats').append(b);
});
$('#start').onclick = () => {
  sound.wake();
  curtain(setOut);
};
$('#anew').onclick = () => {
  sound.wake();
  curtain(() => (story.clear(), setOut()));
};
$('#resume').onclick = () => pause(false);
$('#pause').onclick = () => pause(true);
for (const el of document.querySelectorAll('.quit')) el.onclick = () => curtain(toMenu);
const label = () => ($('#sound').textContent = sound.on ? 'Turn sound off' : 'Turn sound on');
$('#sound').onclick = () => {
  sound.mute(sound.on);
  label();
};
label();
const setQuality = (q) => {
  post.quality = q;
  plants.setQuality(q);
  for (const el of document.querySelectorAll('.quality')) el.textContent = `Graphics: ${q}`;
};
for (const el of document.querySelectorAll('.quality')) {
  el.onclick = () => {
    const q = QUALITIES[(QUALITIES.indexOf(post.quality) + 1) % QUALITIES.length];
    localStorage.setItem('quality', q); // chosen by hand: no longer changed by itself
    setQuality(q);
  };
}
const HELP = touch
  ? [['Left thumb', 'walk, push further to run'], ['Attack', 'tap to cut, hold for a heavy blow'], ['Shield', 'hold to block, raise it late to parry'], ['Roll', 'slip under a blow'], ['Horse', 'ride, get off, call it, use what is here, or trade at a shop counter'], ['Bow', 'hold Shoot to draw, let go to shoot']]
  : [['WASD', 'walk or ride, with Shift to go faster'], ['Left click or J', 'cut, hold for a heavy blow'], ['Right click or K', 'block, raise it late to parry'], ['Space', 'roll, or jump on horseback'], ['E', 'use things, ride, whistle for your horse, or trade at a shop counter'], ['F', 'bow or sword. Hold left click to draw'], ['Q', 'face another man']];
$('#keys').innerHTML = HELP.map(([key, what]) => `<dt>${key}</dt><dd>${what}</dd>`).join('');

// ---- loading

async function load() {
  const done = { yard: 0, knight: 0, horse: 0, land: 0, king: 0 };
  const report = (what, k) => {
    done[what] = Math.min(1, k);
    $('#loading-bar').style.width = pct(done.yard * 0.24 + done.knight * 0.15 + done.horse * 0.1 + done.land * 0.25 + done.king * 0.26);
  };
  $('#loading').classList.add('on');
  scene.fog = new THREE.Fog(new THREE.Color(0.27, 0.29, 0.31)); // only its colour counts, see land.js
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const [built, gltf, , valley, horse, light] = await Promise.all([
    buildYard(scene, renderer, { shadowSize: touch ? 3072 : 4096, onProgress: (k) => report('yard', k), banners: [COATS[0], RED, GREEN, BLACK] }),
    loadWith(loader, `${import.meta.env.BASE_URL}castle/knight.person`, (e) => report('knight', e.loaded / 3.9e6)),
    loadLooks(),
    loadLand(renderer, { touch }).then((l) => (report('land', 0.7), l)),
    loadWith(loader, `${import.meta.env.BASE_URL}horse/arabian.steed`, (e) => report('horse', e.loaded / 3.4e6)),
    loadWith(loader, `${import.meta.env.BASE_URL}king/soldier.person`),
  ]);
  land = valley;
  yard = built;
  yard.bakeShadow(lens);
  const { environment } = yard;
  terrain = createTerrain(scene, land, { environment });
  const lake = createLake(scene, land, { sky: yard.sky, gain: yard.gain, sunColour: yard.sun.color.clone().multiplyScalar(yard.sun.intensity) });
  const before = new Set(scene.children);
  plants = await createPlants(scene, land, renderer, { environment, touch, clear: CLEARINGS });
  const castle = await loadKing(scene, land, renderer, { environment, time: yard.time, touch, onProgress: (k) => report('king', k * 0.8) }, loader);
  king = castle;
  towns = createTowns(scene, land, { environment, looks: king.looks, time: yard.time }); // built from the king's own pictures, once they are loaded
  roads = createRoads(scene, land, { environment, looks: king.looks });
  shopLight = new THREE.PointLight(0xffb46b, 0, 14, 1.8); // moved to the nearest shop's lamp, see step()
  scene.add(shopLight);
  flames = new Flames(scene, towns.flames ?? []); // the towns' lamps and hearths, burning
  const wild = [lake, ...scene.children.filter((o) => !before.has(o))];
  report('land', 1);
  {
    const [x, z] = land.sites[0];
    standard(scene, GREEN, spot(x - 6.5, z - 5), yard.time);
  }
  sets.set(starterFor(COATS[coat]), dress(gltf.scene, starterFor(COATS[coat])));
  const gearSet = setOf(starterFor(COATS[coat]));
  player = new Fighter(gltf, gearSet, 'none', { hide: [['Armour', 'steel']] });
  player.gearSet = gearSet; // so the shield and armour below can be taken off and put on again
  player.side = 'rebel';
  player.shieldOn = false; // he sets out with his sword only; G takes up the shield, G again leaves it
  player.heavyArmour = false; // H takes up a mail hauberk: safer, slower, and no run at all with the shield besides
  player.wear(gearSet, 'none', { hide: ['Shield', ['Armour', 'steel']] });
  scene.add(player.object);
  lanternLight = new THREE.PointLight(0xffc27a, 0, 9, 2); // lit only if he has bought one (see applyKit)
  lanternLight.position.set(0.3, 1.9, 0.5);
  player.object.add(lanternLight);
  applyKit(); // whatever he bought last visit, he carries still
  player.object.traverse((o) => o.isMesh && wanderer(o.material));
  dress(light.scene, CROWN);
  troop = new Troop({
    model: { scene: light.scene, animations: gltf.animations }, scene, setOf: (look) => ready(setOf(look)), wanderer, world, king, arrows, time: yard.time,
    on: {
      blow,
      fallen,
      notice: (s) => sound.play('chain', { at: s.f.position, gain: 1.2 }),
      alarm(s) {
        sound.play('yell', { at: s.f.position, gain: 2, rate: 0.84 });
        if (king.inside(s.f.position)) sound.play('bell', { gain: 0.35, rate: 1.1 });
      },
      loose: (f) => sound.play('loose', { at: f.position, gain: 1.2 }),
    },
  });
  const cartHorse = bay(horse, tack(CROWN));
  steed = new Steed(horse, tack(COATS[coat]));
  steed.wear(clothOf(COATS[coat]));
  rider = new Rider(player, steed);
  scene.add(steed.object);
  cartHorse.object.traverse((o) => o.isMesh && wanderer(o.material));
  cart = new Cart(scene, king, cartHorse);
  // the towns' own people: folk about the squares and streets now; the watch (below, at each post) is mustered by
  // townWatch() while the player is near, as the castle garrison is. Patrols keep clear of the bout sites.
  const faceTo = (x, z, tx, tz) => Math.atan2(tx - x, tz - z);
  const at3 = (x, z) => new THREE.Vector3(x, land.height(x, z), z);
  const watchPosts = [];
  const gateMan = (post, kind, g, side) => {
    const dx = Math.sin(g.face), dz = Math.cos(g.face);
    const x = g.x - dx * 4 + dz * side * 2.3, z = g.z - dz * 4 - dx * side * 2.3;
    post.men.push([kind, { at: at3(x, z), face: g.face, tag: 'townwatch' }]);
  };
  const extraFolk = [];
  for (const p of towns.places) {
    const alongX = p.gates[0].z === p.gates[1].z; // the two market-street gates share a street line
    const post = { x: p.x, z: p.z, near: 300, drop: 400, men: [] };
    watchPosts.push(post);
    for (const g of p.gates.slice(0, 2)) {
      gateMan(post, 'watchman', g, -1);
      gateMan(post, 'watchman', g, 1);
    }
    gateMan(post, 'watchman', p.gates[2], 1);
    // two watchmen walk the market street; Aldmere's beat is its eastern half only, clear of the site in its west end
    const beat = p.name === 'Aldmere'
      ? [[p.x - 30, p.z], [p.x + p.hw - 24, p.z]]
      : alongX
        ? [[p.x - p.hw + 24, p.z], [p.x + p.hw - 24, p.z]]
        : [[p.x, p.z - p.hd + 24], [p.x, p.z + p.hd - 24]];
    for (let i = 0; i < 2; i++) post.men.push(['watchman', { at: at3(...beat[i]), face: 0, beat: beat.map(([x, z]) => at3(x, z)), tag: 'townwatch' }]);
    if (p.name === 'Stoneford') post.men.push(['halberdier', { at: at3(p.hall.x, p.hall.z - 7), face: faceTo(p.hall.x, p.hall.z - 7, p.x, p.z), tag: 'townwatch' }]);
    if (p.keep) post.men.push(['guard', { at: at3(p.x + p.hw - 18, p.z + p.hd - 13), face: -Math.PI / 2, tag: 'townwatch' }]);
    const stand = (x, z) => extraFolk.push({ stand: [x, z], face: faceTo(x, z, p.x, p.z) });
    stand(p.x - 13, p.z - 9);
    stand(p.x + 14, p.z + 9);
    stand((p.church.x + p.x) / 2 + 6, (p.church.z + p.z) / 2);
    extraFolk.push({ walk: alongX ? [p.x - p.hw + 18, p.z - 2, p.x + p.hw - 18, p.z + 2] : [p.x - 2, p.z - p.hd + 18, p.x + 2, p.z + p.hd - 18] });
  }
  const cap = towns.capital;
  const wardPost = { x: 15, z: -340, near: 340, drop: 460, men: [] };
  watchPosts.push(wardPost);
  gateMan(wardPost, 'guard', cap.gates[0], -1);
  gateMan(wardPost, 'guard', cap.gates[0], 1);
  wardPost.men.push(['halberdier', { at: at3(cap.gates[0].x, cap.gates[0].z - 7), face: 0, tag: 'townwatch' }]);
  gateMan(wardPost, 'guard', cap.gates[1], 1);
  gateMan(wardPost, 'guard', cap.gates[2], -1);
  const avenueBeat = [[15, -370], [15, -215]];
  for (let i = 0; i < 2; i++) wardPost.men.push(['guard', { at: at3(...avenueBeat[i]), face: Math.PI, beat: avenueBeat.map(([x, z]) => at3(x, z)), tag: 'townwatch' }]);
  townsWatch = watchPosts;
  extraFolk.push(
    { stand: [5, -312], face: faceTo(5, -312, 15, -300) },
    { stand: [28, -310], face: faceTo(28, -310, 15, -300) },
    { stand: [15, -282], face: faceTo(15, -282, 15, -300) },
    { walk: [12, -368, 12, -218] },
    { walk: [-95, -266, 125, -266] },
  );
  for (const s of towns.shops ?? []) extraFolk.push({ stand: [s.keeperPos.x, s.keeperPos.z], face: s.face }); // a keeper behind every shop counter
  folk = new Folk(scene, king, world, wanderer);
  await folk.load(loader, import.meta.env.BASE_URL, extraFolk);
  report('king', 1);
  archer = new Archer(player);
  archer.count = arrowMax; // a bought quiver holds more
  player.wear(setOf(starterFor(COATS[coat])), 'none', { hide: [['Armour', 'steel']] });
  materials().forEach(wanderer);
  steed.object.traverse((o) => o.isMesh && wanderer(o.material));
  for (const m of [steed.coat, ...COATS.flatMap((c) => Object.values(clothOf(c)))]) for (const t of [m.map, m.normalMap, m.roughnessMap]) if (t) renderer.initTexture(t);
  // everything the fights need, ready before the first blow
  for (const look of [...COATS, ...STARTERS, GREEN, BLACK, ...REBELS, ...Object.values(KINDS).map((k) => k.look)]) {
    for (const m of Object.values(ready(setOf(look)))) for (const t of [m.map, m.normalMap, m.roughnessMap]) if (t) renderer.initTexture(t);
  }
  mirror = createMirror(renderer, scene, lens, yard.ground, wild);
  post = createPost(renderer, scene, lens, { sun: yard.sun, touch, setMirror: (on) => yard.setMirror(on ? mirror : null) });
  const chosen = localStorage.getItem('quality');
  setQuality(QUALITIES.includes(chosen) ? chosen : touch ? 'medium' : 'high');
  // one of each sort, so that their shaders are ready
  for (const kind of ['guard', 'halberdier', 'archer', 'banner', 'king']) troop.add(kind, { at: spot(...land.start) });
  toMenu();
  step(0);
  renderer.setRenderTarget(post.target);
  await renderer.compileAsync(scene, lens);
  $('#loading').classList.remove('on');
}

function draw() {
  if (post.quality === 'high' && Math.max(Math.abs(lens.position.x), Math.abs(lens.position.z)) < 22) mirror.render();
  post.render(performance.now() / 1000, player.position.y);
}

let before = performance.now();
let late = 0;
function keepUp(ms) {
  if (ms > 250 || document.hidden) return; // a pause, not a slow machine
  late = Math.max(0, late + (ms > 24 ? 1 : -1));
  if (late < 45) return;
  late = 0;
  if (post.quality !== 'low' && !localStorage.getItem('quality')) return setQuality(QUALITIES[QUALITIES.indexOf(post.quality) + 1]);
  if (sharpness <= 0.8) return;
  sharpness = Math.max(0.8, sharpness - 0.25);
  resize();
}
renderer.setAnimationLoop((now) => {
  if (mode === 'loading') return;
  keepUp(now - before);
  step(Math.min(0.05, (now - before) / 1000));
  before = now;
  draw();
});

load().catch((error) => {
  console.error(error);
  fail(`The game could not be loaded. ${error?.message ?? ''}`, true);
});

if (import.meta.env.DEV) {
  window.__app = {
    THREE, renderer, scene, lens, step, draw, setQuality, view, again, setOut, controls, MISSIONS, story, shared, game, foes,
    get land() { return land; },
    get person() { return mode !== 'loading' && player; },
    get steed() { return steed; },
    get rider() { return rider; },
    ride, arrows, sighted,
    get archer() { return archer; },
    get troop() { return troop; },
    get king() { return king; },
    get towns() { return towns; },
    get shops() { return towns?.shops ?? []; },
    get flames() { return flames; },
    get flameAnchors() { return towns?.flames ?? []; },
    get kit() { return kit; },
    get shopping() { return shopping; },
    openShop, closeShop, buyItem: (id) => buy(ITEMS[id]), ITEMS,
    get pack() { return pack; },
    get deal() { return deal; },
    haggle, sellRow: (trade, good) => sellGood((SELLS[trade] ?? []).find((r) => r.good === good)),
    mendRow: (trade, group) => mend((MENDS[trade] ?? []).find((r) => r.group === group)),
    get roads() { return roads; },
    get townWatch() { return troop?.with('townwatch') ?? []; },
    get cart() { return cart; },
    get folk() { return folk; },
    get mission() { return mission; },
    get deed() { return deed; },
    get target() { return target; },
    get mode() { return mode; },
  };
}
