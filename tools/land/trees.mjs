// Grows the trees with ez-tree (MIT) and packs them with the scanned rocks:
//   node tools/land/trees.mjs <Poly Haven assets folder> <app folder>
// Meshes come out as t<kind>_<detail> and r<n>_<detail>; kinds are the ones build.py plants.
import { Document, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, simplifyPrimitive, weldPrimitive } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';

const [assets, out] = process.argv.slice(2);
globalThis.document = { createElementNS: () => ({ addEventListener() {}, removeEventListener() {} }) }; // ez-tree wants to load pictures
const { Tree } = await import('@dgreenheck/ez-tree');
const pictures = join(dirname(fileURLToPath(import.meta.resolve('@dgreenheck/ez-tree'))), '../src/lib/assets');
await Promise.all([MeshoptEncoder.ready, MeshoptSimplifier.ready]);

const KINDS = [
  { preset: 'Pine Medium', scale: 0.32, bark: 'pine', leaf: 'pine', keep: [0.62, 0.2], grow: [1.28, 2.1] },
  { preset: 'Pine Large', scale: 0.33, bark: 'pine', leaf: 'pine', keep: [0.8, 0.26], grow: [1.25, 2.1] },
  { preset: 'Oak Medium', scale: 0.215, bark: 'oak', leaf: 'oak', keep: [0.6, 0.16], grow: [1.25, 2.3] },
  { preset: 'Ash Medium', scale: 0.2, bark: 'oak', leaf: 'ash', keep: [0.6, 0.16], grow: [1.3, 2.4] },
  { preset: 'Aspen Medium', scale: 0.2, bark: 'birch', leaf: 'aspen', keep: [1, 0.36], grow: [1.25, 2.0] },
  { preset: 'Bush 2', scale: 0.07, bark: 'oak', leaf: 'ash', keep: [1, 0.4], grow: [1.2, 1.8] },
  { preset: 'Bush 3', scale: 0.1, bark: 'oak', leaf: 'oak', keep: [1, 0.4], grow: [1.2, 1.8] },
];

const doc = new Document();
const buffer = doc.createBuffer();
const scene = doc.createScene();
const accessor = (type, array, normalized = false) => doc.createAccessor().setType(type).setArray(array).setNormalized(normalized).setBuffer(buffer);
async function texture(name, image) {
  return doc.createTexture(name).setImage(await image.toBuffer()).setMimeType('image/webp');
}
async function material(name, colour, normal, size, { alpha, tint, nq = 84 } = {}) {
  const m = doc.createMaterial(name).setRoughnessFactor(1).setMetallicFactor(0);
  let c = sharp(colour).resize(size, size);
  if (tint) c = c.modulate(tint);
  m.setBaseColorTexture(await texture(name, c.webp({ quality: 82, alphaQuality: 90 })));
  if (normal) m.setNormalTexture(await texture(`${name}-n`, sharp(normal).resize(size, size).webp({ quality: nq })));
  if (alpha) m.setAlphaMode('MASK').setDoubleSided(true);
  return m;
}
const skins = {};
for (const b of ['pine', 'oak', 'birch']) skins[`bark-${b}`] = await material(`bark-${b}`, `${pictures}/bark/${b}_color_1k.jpg`, `${pictures}/bark/${b}_normal_1k.jpg`, 512);
const tints = { aspen: { hue: 32, saturation: 0.72, brightness: 0.86 }, oak: { saturation: 0.72, brightness: 0.82 }, ash: { saturation: 0.72, brightness: 0.95 }, pine: { saturation: 0.72, brightness: 0.95 } };
for (const l of ['pine', 'oak', 'ash', 'aspen']) skins[`leaf-${l}`] = await material(`leaf-${l}`, `${pictures}/leaves/${l}_color.png`, null, 512, { alpha: true, tint: tints[l] });

function add(name, parts) {
  const mesh = doc.createMesh(name);
  let triangles = 0;
  for (const { position, normal, uv, colour, index, skin } of parts) {
    const p = doc.createPrimitive().setMaterial(skin).setIndices(accessor('SCALAR', index));
    p.setAttribute('POSITION', accessor('VEC3', position)).setAttribute('NORMAL', accessor('VEC3', normal)).setAttribute('TEXCOORD_0', accessor('VEC2', uv));
    if (colour) p.setAttribute('COLOR_0', accessor('VEC4', colour, true));
    mesh.addPrimitive(p);
    triangles += index.length / 3;
  }
  scene.addChild(doc.createNode(name).setMesh(mesh));
  return { mesh, triangles };
}
function thin(primitive, ratio, error) {
  weldPrimitive(primitive);
  simplifyPrimitive(primitive, { simplifier: MeshoptSimplifier, ratio, error });
  return primitive.getIndices().getCount() / 3;
}

for (const [kind, k] of KINDS.entries()) {
  const tree = new Tree();
  tree.loadPreset(k.preset);
  const wood = tree.branchesMesh.geometry;
  const leaves = tree.leavesMesh.geometry;
  const lp = leaves.attributes.position.array;
  // how far out in the crown a spot is: leaves inside get less light
  const box = [Infinity, -Infinity, Infinity, -Infinity, Infinity, -Infinity];
  for (let i = 0; i < lp.length; i++) (box[(i % 3) * 2] = Math.min(box[(i % 3) * 2], lp[i])), (box[(i % 3) * 2 + 1] = Math.max(box[(i % 3) * 2 + 1], lp[i]));
  const middle = [0, 1, 2].map((a) => (box[a * 2] + box[a * 2 + 1]) / 2);
  const half = [0, 1, 2].map((a) => (box[a * 2 + 1] - box[a * 2]) / 2);
  const cone = k.leaf === 'pine';
  const outward = (x, y, z) => {
    const up = (y - box[2]) / (box[3] - box[2]);
    const d = [(x - middle[0]) / half[0], (y - middle[1]) / half[1], (z - middle[2]) / half[2]];
    if (!cone) return [d, Math.hypot(...d)];
    const wide = Math.max(0.12, 1.02 - up);
    const r = Math.hypot(d[0], d[2]) / wide;
    return [[d[0] / wide, 0.35 + 0.5 * up, d[2] / wide], r];
  };
  for (const detail of [0, 1]) {
    const position = [];
    const normal = [];
    const uv = [];
    const colour = [];
    const index = [];
    const each = 24; // two crossed cards
    for (let l = 0, n = 0; l < lp.length; l += each, n++) {
      if (((n * 0.61803399) % 1) > k.keep[detail]) continue;
      const c = [0, 1, 2].map((a) => [0, 1, 2, 3, 4, 5, 6, 7].reduce((s, v) => s + lp[l + v * 3 + a], 0) / 8);
      const base = position.length / 3;
      for (let v = 0; v < 8; v++) {
        const q = [0, 1, 2].map((a) => c[a] + (lp[l + v * 3 + a] - c[a]) * k.grow[detail]);
        position.push(...q.map((x) => x * k.scale));
        const [d, r] = outward(...q);
        const f = [0, 1, 2].map((a) => leaves.attributes.normal.array[l + v * 3 + a] * 0.3 + (d[a] / (Math.hypot(...d) || 1)) * 0.9 + (a === 1 ? 0.25 : 0));
        const size = Math.hypot(...f);
        normal.push(...f.map((x) => x / size));
        uv.push(leaves.attributes.uv.array[((l / 3) + v) * 2], 1 - leaves.attributes.uv.array[((l / 3) + v) * 2 + 1]);
        const open = Math.max(0.22, Math.min(1, 0.2 + 0.85 * r ** 1.6));
        colour.push(open * 255, ((n * 0.37) % 1) * 255, 255, 255);
      }
      for (const o of [0, 4]) index.push(base + o, base + o + 1, base + o + 2, base + o, base + o + 2, base + o + 3);
    }
    const wn = wood.attributes.position.count;
    const wc = new Uint8Array(wn * 4).fill(255);
    const wu = wood.attributes.uv.array.slice();
    for (let i = 0; i < wn; i++) {
      const [x, y, z] = [0, 1, 2].map((a) => wood.attributes.position.array[i * 3 + a]);
      wc[i * 4] = 255 * Math.max(0.3, y > box[2] ? Math.min(1, 0.25 + 0.6 * outward(x, y, z)[1]) : 0.85);
      wu[i * 2 + 1] *= k.bark === 'pine' ? 1 : 0.4;
    }
    const { mesh, triangles } = add(`t${kind}_${detail}`, [
      { position: wood.attributes.position.array.map((x) => x * k.scale), normal: wood.attributes.normal.array.slice(), uv: wu, colour: wc, index: new Uint32Array(wood.index.array), skin: skins[`bark-${k.bark}`] },
      { position: new Float32Array(position), normal: new Float32Array(normal), uv: new Float32Array(uv), colour: new Uint8Array(colour), index: new Uint32Array(index), skin: skins[`leaf-${k.leaf}`] },
    ]);
    const left = thin(mesh.listPrimitives()[0], detail ? 0.09 : 0.4, detail ? 0.03 : 0.004);
    console.log(k.preset, detail, 'wood', left, 'leaves', index.length / 3, 'height', (box[3] * k.scale).toFixed(1), 'was', triangles);
  }
}

// ---- scans
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
const scan = async (name) => [await io.read(`${assets}/${name}/1k/${name}_1k.gltf`), (part) => `${assets}/${name}/1k/textures/${name}_${part}_1k.jpg`];
const take = (source, name) => {
  const p = source.getRoot().listNodes().find((n) => n.getName() === name).getMesh().listPrimitives()[0];
  const get = (s) => p.getAttribute(s).getArray().slice();
  return { position: get('POSITION'), normal: get('NORMAL'), uv: get('TEXCOORD_0'), index: new Uint32Array(p.getIndices().getArray()) };
};
{
  const [source, file] = await scan('rock_moss_set_02');
  const skin = await material('rock', file('diff'), file('nor_gl'), 1024);
  for (const [i, id] of ['08', '09', '12', '10', '11', '07'].entries()) {
    for (const detail of [0, 1]) {
      const { mesh } = add(`r${i}_${detail}`, [{ ...take(source, `rock_moss_set_02_rock${id}`), skin }]);
      console.log('rock', id, thin(mesh.listPrimitives()[0], detail ? 0.03 : 0.22, 0.05));
    }
  }
}
await doc.transform(dedup(), prune({ keepAttributes: true }), meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 14, quantizeNormal: 8, quantizeTexcoord: 12 }));
writeFileSync(`${out}/plants.scene`, await io.writeBinary(doc));
