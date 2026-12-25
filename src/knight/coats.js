// What each man wears. COATS are the player's to choose from; the rest belong to his rivals.
export const COATS = [
  { name: 'Blue with a gold lily', field: '#1f3f86', metal: '#d9a93a', device: 'lily' },
  { name: 'White with a red cross', field: '#d8d2c2', metal: '#9c1f1c', device: 'cross' },
  { name: 'Green and white quarters', field: '#1f5a3a', metal: '#d8d2c2', device: 'quarters' },
  { name: 'Red with three gold lilies', field: '#8e1c1e', metal: '#d9a93a', device: 'lilies' },
];
export const RED = { field: '#7f1d1a', metal: '#d3ccba', device: 'saltire', steel: '#a9a9a8' };
export const GREEN = { field: '#2c4a2c', metal: '#cda23c', device: 'chevrons', steel: '#b0ada6' };
export const GOLD = { field: '#c9962e', metal: '#191714', device: 'bars', steel: '#8d8d90' };
export const SABLE = { ...GOLD, field: '#191714', metal: '#c9962e' };
export const BLACK = { field: '#131214', metal: '#a81f1c', device: 'cross', steel: '#3b3b40', trim: '#8c6a34', mail: '#55565b', leather: '#1f1713' };
// the king's men, the guard of his own hall, the king himself; and the rebels in whatever they could find
export const CROWN = { field: '#43204a', metal: '#c99a35', device: 'chevrons', steel: '#8b8d92', mail: '#8d8f95', leather: '#3a281b' };
export const WATCH = { ...CROWN, field: '#54475c', metal: '#b9a47a', device: 'bars', steel: '#9a9a98' };
export const HALL = { ...CROWN, field: '#1c1420', metal: '#d2a23c', device: 'cross', steel: '#3e3d44', trim: '#a87c34', mail: '#5b5c63', leather: '#1f1713' };
export const KING = { field: '#5b1420', metal: '#e0b04a', device: 'lilies', steel: '#c9a254', trim: '#8c6a34', mail: '#a9a6a0', leather: '#2a1a12' };
// The rebels are farmers who have had enough: patched cloth, old leather, a plain board for a shield, a cloth hood instead of a helm.
// `peasant` tells look.js to build clothes instead of armour; `device: 'none'` keeps any heraldry off the cloth.
export const REBEL = { field: '#6d5a3a', metal: '#8a7a5c', device: 'none', steel: '#776557', mail: '#6a6052', leather: '#4a3524', peasant: true, hood: true, seed: 3 };
export const REBELS = [
  REBEL,
  { ...REBEL, field: '#5d5340', mail: '#5f5748', leather: '#3f2d20', seed: 11 },
  { ...REBEL, field: '#74513d', mail: '#6d5b4c', leather: '#4c3828', seed: 23 },
  { ...REBEL, field: '#55624f', mail: '#5d6552', leather: '#413222', seed: 37 },
];
// What the player starts in: the same poverty, tinted by the banner he chose for his horse. The coat itself is not worn
// until he has armour of his own — at the start he has none, which is why the king's men are so dangerous.
const STARTER_FIELDS = ['#46536b', '#7d7466', '#55624f', '#6e4a44'];
export const STARTERS = COATS.map((look, i) => ({
  name: 'Patched clothes', field: STARTER_FIELDS[i], metal: '#8a7a5c', device: 'none', steel: '#776557', mail: '#6a6052', leather: '#4a3524', peasant: true, hood: true, seed: 5 + i * 7,
}));
export const starterFor = (look) => STARTERS[COATS.indexOf(look)] ?? STARTERS[0];
