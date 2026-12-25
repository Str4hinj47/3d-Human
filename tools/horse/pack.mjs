// The horse for the game: node tools/horse/pack.mjs <arabian-horse-rigged.glb> <arabian-horse.glb> <tack.json> <app.steed>
//   the first has the skeleton, the second (the still copy) the sharper picture of the coat; tack.json comes from tack.py
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, resample, simplifyPrimitive, weldPrimitive } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import { readFileSync, writeFileSync } from 'node:fs';
import sharp from 'sharp';

const [rigged, still, tackFile, output] = process.argv.slice(2);
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(rigged);
const root = doc.getRoot();
const tack = JSON.parse(readFileSync(tackFile, 'utf8'));

const body = root.listMeshes()[0];
const [coat] = body.listPrimitives();
const shade = Float32Array.from(tack.shade.flatMap((x) => [x, x, x])); // darker under the loose hair
coat.setAttribute('COLOR_0', doc.createAccessor().setType('VEC3').setArray(shade).setBuffer(root.listBuffers()[0]));
weldPrimitive(coat);
const before = coat.getIndices().getCount() / 3;
simplifyPrimitive(coat, { simplifier: MeshoptSimplifier, ratio: 46000 / before, error: 0.004 });
const material = coat.getMaterial().setName('coat').setMetallicFactor(0).setDoubleSided(false);

const picture = (await io.read(still)).getRoot().listMaterials()[0].getBaseColorTexture().getImage();
const webp = async (texture, image, size, quality) => texture.setImage(await sharp(image).resize(size).webp({ quality }).toBuffer()).setMimeType('image/webp').setURI('');
await webp(material.getBaseColorTexture(), picture, 2048, 86);
await webp(material.getNormalTexture(), material.getNormalTexture().getImage(), 2048, 88);
await webp(material.getMetallicRoughnessTexture(), material.getMetallicRoughnessTexture().getImage(), 1024, 80);

const buffer = root.listBuffers()[0];
const skin = root.listSkins()[0];
const holder = root.listNodes().find((n) => n.getMesh() === body);
const made = new Map();
const accessor = (type, array) => doc.createAccessor().setType(type).setArray(array).setBuffer(buffer);
const grouped = Map.groupBy(tack.parts, (p) => p.name);
for (const [name, parts] of grouped) {
  const join = (key, Type) => Type.from(parts.flatMap((p) => p[key]));
  let base = 0;
  const index = parts.flatMap((p) => {
    const from = base;
    base += p.position.length / 3;
    return p.index.map((i) => i + from);
  });
  made.set(name, doc.createMaterial(name));
  const primitive = doc.createPrimitive().setMaterial(made.get(name)).setIndices(accessor('SCALAR', Uint32Array.from(index)))
      .setAttribute('POSITION', accessor('VEC3', join('position', Float32Array)))
      .setAttribute('NORMAL', accessor('VEC3', join('normal', Float32Array)))
      .setAttribute('TEXCOORD_0', accessor('VEC2', join('uv', Float32Array)))
      .setAttribute('JOINTS_0', accessor('VEC4', join('joint', Uint8Array)))
      .setAttribute('WEIGHTS_0', accessor('VEC4', join('weight', Float32Array)));
  if (parts[0].colour) primitive.setAttribute('COLOR_0', accessor('VEC3', join('colour', Float32Array)));
  const mesh = doc.createMesh(name).addPrimitive(primitive);
  holder.getParentNode().addChild(doc.createNode(name).setMesh(mesh).setSkin(skin));
}
root.listScenes()[0].listChildren()[0].setExtras({ steed: JSON.stringify({ gaits: tack.gaits, bit: tack.bit, seat: tack.seat, foot: tack.foot }) });
await doc.transform(dedup({ keepUniqueNames: true }), prune({ keepAttributes: true, keepExtras: true }), resample({ tolerance: 0.0002 }), meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 15, quantizeNormal: 10, quantizeTexcoord: 14 }));
const bytes = await io.writeBinary(doc);
writeFileSync(output, bytes);
console.log(`${output}: ${(bytes.length / 1e6).toFixed(1)} MB`, root.listMeshes().map((m) => `${m.getName()} ${m.listPrimitives().reduce((n, p) => n + p.getIndices().getCount() / 3, 0)}`).join(', '), `(coat was ${before})`);
