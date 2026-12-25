import * as THREE from 'three';

// The town trades, as the charters and guilds knew them: a craftsman made and sold under one roof, living above the
// shop, with a pictorial sign for those who could not read. Each stock list is small and useful in the game itself:
// better blades, shields and harness from the metal trades; bows and arrows from the bow trades; food, ale, lodging
// and wound care from the victuallers; cloth, leather and pots from the rest. Prices are in the story's silver.

export const ITEMS = {
  // blades
  sword1: { name: 'Good iron sword', price: 60, group: 'sword', level: 1, desc: 'A sharper, quicker blade than the one you carry.' },
  sword2: { name: 'Militia sword', price: 130, group: 'sword', level: 2, desc: 'Well balanced; cuts deeper and reaches a little farther.' },
  sword3: { name: "Knight's sword", price: 250, group: 'sword', level: 3, desc: 'A lordly blade of fine steel, fast in the hand.' },
  sword4: { name: 'Gilded war sword', price: 520, group: 'sword', level: 4, desc: 'The finest blade in the valley. It shows.' },
  // defence
  shield1: { name: 'Stout shield', price: 70, group: 'shield', level: 1, desc: 'Takes blows on a wide guard, and leaves you less winded. Press G to raise it.' },
  shield2: { name: 'Steel-bound shield', price: 190, group: 'shield', level: 2, desc: 'A rim of steel makes blocking far cheaper in breath.' },
  armour1: { name: 'Padded gambeson', price: 55, group: 'armour', level: 1, desc: 'Quilted cloth turns a cut; it does not slow you.' },
  armour2: { name: 'Mail hauberk', price: 175, group: 'armour', level: 2, desc: 'Heavy mail: much safer, and slower on foot. Press H to take it off.' },
  armour3: { name: 'Plate harness', price: 380, group: 'armour', level: 3, desc: 'The best harness money buys. Heavy, and worth it.' },
  jerkin: { name: 'Oak-tanned jerkin', price: 90, group: 'armour', level: 1, desc: 'Thick leather over a gambeson: a cut bites less.' },
  // missile weapons
  bow1: { name: 'Yew war bow', price: 110, group: 'bow', level: 1, desc: 'A stronger stave; your arrows strike harder.' },
  bow2: { name: "Lord's longbow", price: 270, group: 'bow', level: 2, desc: 'A great bow for a great arm. Arrows hit very hard.' },
  quiver1: { name: 'Big quiver', price: 85, group: 'quiver', level: 1, desc: 'Carry 24 arrows instead of 16.' },
  arrows8: { name: 'Eight arrows', price: 10, kind: 'ammo', arrows: 8, desc: 'Fletched and headed, ready for the string.' },
  // the man and the horse
  boots1: { name: 'Road boots', price: 55, group: 'boots', level: 1, desc: 'Good soles: you get your breath back faster.' },
  cloak1: { name: 'Heavy wool cloak', price: 45, group: 'cloak', level: 1, desc: 'A small turned edge against blades, and warm besides.' },
  amulet1: { name: 'Silver amulet', price: 170, group: 'amulet', level: 1, desc: 'Silver worked by a goldsmith: steadier breath, safer skin.' },
  tonic1: { name: 'Surgeon’s tonic I', price: 45, group: 'tonic', level: 1, desc: 'Bitter stuff. You can bear 15 more wounds.' },
  tonic2: { name: 'Surgeon’s tonic II', price: 120, group: 'tonic', level: 2, desc: 'Bitterer still. Another 15 wounds you can bear.' },
  lantern1: { name: 'Hand lantern', price: 40, group: 'lantern', level: 1, desc: 'A lit lantern at your belt, for dark shops and night roads.' },
  shoes1: { name: 'New horseshoes', price: 35, group: 'shoes', level: 1, desc: 'Set true by the smith: your horse goes surer and faster.' },
  // food, drink and care: eaten and drunk on the spot
  bread: { name: 'Loaf of bread', price: 6, kind: 'eat', heal: 35, desc: 'Warm from the oven. Mends 35 wounds.' },
  cheese: { name: 'Wedge of cheese', price: 5, kind: 'eat', heal: 28, desc: 'Hard cheese. Mends 28 wounds.' },
  sausage: { name: 'Sausage', price: 6, kind: 'eat', heal: 25, desc: 'Garlicky and hot. Mends 25 wounds.' },
  meat: { name: 'Hot meat pie', price: 10, kind: 'eat', heal: 48, desc: 'Fresh from the butcher’s oven. Mends 48 wounds.' },
  ale: { name: 'Tankard of ale', price: 4, kind: 'eat', heal: 8, stamina: 100, desc: 'Foaming ale: breath back, a few wounds eased.' },
  meal: { name: 'Inn meal', price: 12, kind: 'eat', heal: 70, stamina: 100, desc: 'Pottage, bread and bacon. Mends 70 wounds.' },
  bed: { name: 'A bed for the night', price: 15, kind: 'eat', heal: 999, stamina: 100, desc: 'A straw bed and quiet. You wake whole.' },
  stable: { name: 'Stabling, fodder & a rub-down', price: 8, kind: 'horse', desc: 'Hay and oats in a dry stall, legs rubbed down. Your horse gets its wind back.' },
  bandage: { name: 'Bandage and salve', price: 14, kind: 'eat', heal: 55, desc: 'Clean linen, bound tight. Mends 55 wounds.' },
  salve: { name: 'Pot of salve', price: 9, kind: 'eat', heal: 25, desc: 'Grease and herbs. Mends 25 wounds.' },
  waterskin: { name: 'Filled waterskin', price: 7, kind: 'eat', heal: 0, stamina: 100, desc: 'Cool water. Your breath comes back.' },
};

export const SHOP_TYPES = {
  smithy: { title: 'Smithy', blurb: 'The forge never goes out. Shoes for horses, edges for swords, iron for everything.', keepers: ['Tom the Smith', 'Hamlet Smith', 'Bryher the Smith'], stock: ['sword1', 'shield1', 'shoes1'], icon: 'hammer', floor: 'ash', ceiling: 3.1, wall: 'stone' },
  armourer: { title: 'Armourer', blurb: 'Helms, hauberks and shield-work, made and mended here.', keepers: ['Walter Armourer', 'Isabel Armourer', 'Hugh Armourer'], stock: ['shield1', 'shield2', 'armour2', 'armour3'], icon: 'shield', floor: 'flags', ceiling: 2.9, wall: 'stone' },
  cutler: { title: 'Cutler', blurb: 'Knives, daggers and sword blades ground on the wheel by the door.', keepers: ['Simon Cutler', 'Maud Cutler', 'Peter Cutler'], stock: ['sword1', 'sword2', 'sword3'], icon: 'sword', floor: 'flags', ceiling: 2.8, wall: 'plaster' },
  bowyer: { title: 'Bowyer', blurb: 'Bows of yew and ash, tillered by hand. Try the stave before you buy.', keepers: ['Robin Bowyer', 'Alice Bowyer', 'Will Bowyer'], stock: ['bow1', 'bow2', 'arrows8'], icon: 'bow', floor: 'planks', ceiling: 2.8, wall: 'timber' },
  fletcher: { title: 'Fletcher', blurb: 'Shafts cut straight, feathers trimmed, heads set with hot pitch.', keepers: ['Fae Fletcher', 'John Fletcher', 'Lucy Fletcher'], stock: ['arrows8', 'quiver1'], icon: 'arrow', floor: 'planks', ceiling: 2.7, wall: 'timber' },
  baker: { title: 'Bakery', blurb: 'Brown loaves and white rolls from the oven at the back. Nothing keeps till tomorrow.', keepers: ['Ralph Baker', 'Agnes Baker', 'Tom Baker'], stock: ['bread', 'cheese'], icon: 'loaf', floor: 'earth', ceiling: 2.8, wall: 'plaster' },
  inn: { title: 'Inn', blurb: 'Ale, a hot meal, a bed, and hay for a horse. The common room is through the door.', keepers: ['Marion Innkeeper', 'Giles Innkeeper', 'Rose Innkeeper'], stock: ['ale', 'meal', 'bed', 'stable', 'bread'], icon: 'barrel', floor: 'planks', ceiling: 3.0, wall: 'timber' },
  butcher: { title: 'Butcher’s shambles', blurb: 'Pies hot from the oven, sausages, and meat by the pound. Mind the flies.', keepers: ['Hugh Butcher', 'Berta Butcher', 'Colin Butcher'], stock: ['meat', 'sausage'], icon: 'meat', floor: 'flags', ceiling: 2.8, wall: 'stone' },
  surgeon: { title: 'Barber-surgeon', blurb: 'Bandages, salves and tonics. Bloodletting on feast days; payment first.', keepers: ['Master Piers', 'Mistress Joane', 'Master Alan'], stock: ['bandage', 'tonic1', 'tonic2', 'salve'], icon: 'mortar', floor: 'flags', ceiling: 2.7, wall: 'plaster' },
  draper: { title: 'Draper & tailor', blurb: 'Woollen cloth by the ell, cloaks made to measure, gambesons quilted here.', keepers: ['Alice Draper', 'Thomas Draper', 'Joane Draper'], stock: ['cloak1', 'armour1'], icon: 'cloth', floor: 'planks', ceiling: 2.7, wall: 'timber' },
  mercer: { title: 'Mercer & grocer', blurb: 'Linen, thread, cheese, spice and small things a house runs on.', keepers: ['Wymund Mercer', 'Isolde Mercer', 'Roger Mercer'], stock: ['cheese', 'bread', 'waterskin'], icon: 'scales', floor: 'planks', ceiling: 2.7, wall: 'plaster' },
  cordwainer: { title: 'Cordwainer', blurb: 'Shoes and boots cut from oak-tanned hide, pegged and waxed by hand.', keepers: ['Ned Cordwainer', 'Sybil Cordwainer', 'Jack Cordwainer'], stock: ['boots1', 'jerkin'], icon: 'shoe', floor: 'earth', ceiling: 2.6, wall: 'timber' },
  tanner: { title: 'Tanner', blurb: 'Hides soaked in bark and lime down by the water. Leather, jerkins and big quivers made here.', keepers: ['Burton Tanner', 'Mabel Tanner', 'Odo Tanner'], stock: ['jerkin', 'boots1', 'quiver1'], icon: 'hide', floor: 'earth', ceiling: 2.7, wall: 'timber' },
  potter: { title: 'Potter', blurb: 'Bowls, jugs and waterskins thrown on the wheel and fired at the back.', keepers: ['Clay Potter', 'Emma Potter', 'Adam Potter'], stock: ['waterskin', 'salve'], icon: 'pot', floor: 'earth', ceiling: 2.7, wall: 'plaster' },
  cooper: { title: 'Cooper', blurb: 'Barrels and buckets hooped tight; a wooden shield if you ask him twice.', keepers: ['Henry Cooper', 'Maud Cooper', 'Peter Cooper'], stock: ['waterskin', 'shield1', 'ale'], icon: 'barrel', floor: 'planks', ceiling: 2.8, wall: 'timber' },
  chandler: { title: 'Chandler & grocer', blurb: 'Tallow candles, lanterns, cheese and bread — light for after dark.', keepers: ['Luce Chandler', 'Bartholomew Chandler', 'Avis Chandler'], stock: ['lantern1', 'cheese', 'bread'], icon: 'candle', floor: 'planks', ceiling: 2.6, wall: 'timber' },
  goldsmith: { title: 'Goldsmith', blurb: 'Plate, jewels and sword-hilts of gilt silver. Nothing here is cheap, and nothing should be.', keepers: ['Master Goldsmith Reyner', 'Mistress Cecilia', 'Master Osbern'], stock: ['sword4', 'amulet1', 'armour3'], icon: 'gem', floor: 'flags', ceiling: 2.9, wall: 'stone' },
};

const signCache = new Map();

/** A painted hanging sign: for most townsfolk the picture is the words. */
export function shopSignTexture(icon) {
  if (signCache.has(icon)) return signCache.get(icon);
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 192;
  const x = c.getContext('2d');
  x.fillStyle = '#2a2016';
  x.fillRect(0, 0, 256, 192);
  x.fillStyle = '#3d2c1c';
  x.fillRect(10, 10, 236, 172);
  x.strokeStyle = '#c9a45c';
  x.lineWidth = 5;
  x.strokeRect(20, 20, 216, 152);
  x.strokeStyle = '#ecd9a8';
  x.fillStyle = '#ecd9a8';
  x.lineWidth = 11;
  x.lineCap = 'round';
  x.lineJoin = 'round';
  const line = (pts) => { x.beginPath(); x.moveTo(pts[0][0], pts[0][1]); for (const p of pts.slice(1)) x.lineTo(p[0], p[1]); x.stroke(); };
  const dot = (px, py, r) => { x.beginPath(); x.arc(px, py, r, 0, Math.PI * 2); x.fill(); };
  switch (icon) {
    case 'sword':
      line([[172, 36], [92, 116]]);
      line([[84, 96], [116, 128]]);
      line([[92, 116], [70, 138]]);
      dot(62, 146, 10);
      break;
    case 'hammer':
      line([[86, 150], [150, 84]]);
      x.save(); x.translate(158, 74); x.rotate(-0.7); x.strokeRect(-38, -22, 76, 44); x.restore();
      line([[188, 40], [170, 86]]);
      break;
    case 'shield':
      x.beginPath(); x.moveTo(128, 34); x.lineTo(188, 56); x.lineTo(188, 104); x.quadraticCurveTo(188, 146, 128, 164); x.quadraticCurveTo(68, 146, 68, 104); x.lineTo(68, 56); x.closePath(); x.stroke();
      line([[128, 52], [128, 148]]);
      break;
    case 'bow':
      x.beginPath(); x.arc(104, 96, 62, -1.15, 1.15); x.stroke();
      line([[104 + 62 * Math.cos(-1.15), 96 + 62 * Math.sin(-1.15)], [104 + 62 * Math.cos(1.15), 96 + 62 * Math.sin(1.15)]]);
      line([[78, 96], [178, 96]]);
      line([[178, 96], [150, 74]]);
      line([[178, 96], [150, 118]]);
      break;
    case 'arrow':
      line([[56, 138], [176, 52]]);
      line([[176, 52], [142, 60]]);
      line([[176, 52], [168, 88]]);
      line([[84, 112], [104, 128]]);
      line([[68, 128], [88, 144]]);
      break;
    case 'loaf':
      x.beginPath(); x.ellipse(128, 106, 68, 40, 0, 0, Math.PI * 2); x.stroke();
      line([[92, 88], [116, 106]]);
      line([[128, 82], [152, 100]]);
      line([[164, 88], [182, 104]]);
      break;
    case 'barrel':
      line([[84, 44], [84, 148]]);
      line([[172, 44], [172, 148]]);
      line([[84, 44], [172, 44]]);
      line([[84, 148], [172, 148]]);
      line([[80, 78], [176, 78]]);
      line([[80, 116], [176, 116]]);
      break;
    case 'meat':
      x.beginPath(); x.ellipse(112, 92, 46, 34, -0.5, 0, Math.PI * 2); x.stroke();
      line([[142, 112], [174, 140]]);
      dot(188, 128, 13); dot(198, 148, 13);
      break;
    case 'mortar':
      x.beginPath(); x.arc(118, 116, 48, 0.15 * Math.PI, 0.85 * Math.PI); x.stroke();
      line([[70, 116], [166, 116]]);
      line([[118, 116], [142, 62]]);
      line([[150, 88], [174, 104]]);
      line([[96, 44], [140, 44]]);
      line([[118, 36], [118, 52]]);
      break;
    case 'cloth':
      x.strokeRect(62, 62, 132, 70);
      x.beginPath(); x.ellipse(194, 97, 16, 35, 0, 0, Math.PI * 2); x.stroke();
      line([[92, 62], [92, 132]]);
      line([[122, 62], [122, 132]]);
      line([[152, 62], [152, 132]]);
      break;
    case 'scales':
      line([[128, 44], [128, 140]]);
      line([[66, 60], [190, 60]]);
      dot(128, 44, 9);
      line([[66, 60], [48, 104]]);
      line([[66, 60], [84, 104]]);
      line([[48, 104], [84, 104]]);
      line([[190, 60], [172, 104]]);
      line([[190, 60], [208, 104]]);
      line([[172, 104], [208, 104]]);
      break;
    case 'shoe':
      x.beginPath(); x.moveTo(64, 74); x.lineTo(64, 118); x.lineTo(150, 118); x.quadraticCurveTo(196, 118, 192, 92); x.lineTo(140, 92); x.quadraticCurveTo(112, 92, 104, 74); x.closePath(); x.stroke();
      line([[58, 134], [198, 134]]);
      break;
    case 'hide':
      x.beginPath(); x.moveTo(74, 60); x.quadraticCurveTo(128, 36, 182, 66); x.quadraticCurveTo(196, 112, 164, 140); x.quadraticCurveTo(112, 162, 72, 134); x.quadraticCurveTo(48, 96, 74, 60); x.closePath(); x.stroke();
      dot(104, 96, 7); dot(146, 84, 7); dot(132, 124, 7);
      break;
    case 'pot':
      x.beginPath(); x.moveTo(104, 48); x.lineTo(152, 48); x.quadraticCurveTo(168, 84, 160, 112); x.quadraticCurveTo(152, 142, 128, 144); x.quadraticCurveTo(104, 142, 96, 112); x.quadraticCurveTo(88, 84, 104, 48); x.stroke();
      line([[92, 84], [164, 84]]);
      break;
    case 'candle':
      x.strokeRect(108, 88, 40, 64);
      x.beginPath(); x.moveTo(128, 44); x.quadraticCurveTo(146, 66, 128, 84); x.quadraticCurveTo(110, 66, 128, 44); x.stroke();
      line([[128, 84], [128, 92]]);
      line([[88, 152], [168, 152]]);
      break;
    case 'gem':
      line([[128, 158], [70, 84], [98, 46], [158, 46], [186, 84], [128, 158]]);
      line([[70, 84], [186, 84]]);
      line([[98, 46], [112, 84], [128, 158]]);
      line([[158, 46], [144, 84], [128, 158]]);
      break;
    default:
      dot(128, 96, 26);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  signCache.set(icon, t);
  return t;
}
