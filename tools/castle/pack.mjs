// Packs the castle yard for the app: node tools/castle/pack.mjs <build.py's out folder> <app folder>
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, textureCompress, weld } from '@gltf-transform/functions';
import { MeshoptEncoder } from 'meshoptimizer';
import { readFileSync, writeFileSync } from 'node:fs';
import sharp from 'sharp';

const [work, out] = process.argv.slice(2);
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(`${work}/room.glb`);
const root = doc.getRoot();
for (const material of root.listMaterials()) {
  for (const extension of material.listExtensions()) extension.dispose();
  material.setOcclusionTexture(null);
}
for (const node of root.listNodes()) if (/^grass/.test(node.getName())) node.dispose();
// the outside has no baked light, so it needs no second set of texture coordinates
for (const node of root.listNodes()) {
  if (!node.getName().startsWith('outer')) continue;
  for (const p of node.getMesh().listPrimitives()) p.setAttribute('TEXCOORD_1', null);
}
await doc.transform(
  dedup(),
  prune({ keepAttributes: true }),
  weld(),
  textureCompress({ encoder: sharp, targetFormat: 'webp', pattern: /fire_pit/, resize: [512, 512], quality: 82 }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^(?!normalTexture)/, quality: 84 }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^normalTexture/, quality: 86 }),
  meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 16, quantizeNormal: 10, quantizeTexcoord: 16 }),
);
writeFileSync(`${out}/yard.scene`, await io.writeBinary(doc));

// numpy pictures from tools/room/light.py
function npy(file) {
  const b = readFileSync(file);
  const n = b.readUInt16LE(8);
  const [h, w] = /\((\d+), (\d+)/.exec(b.toString('latin1', 10, 10 + n)).slice(1).map(Number);
  return sharp(b.subarray(10 + n), { raw: { width: w, height: h, channels: 3 } });
}
await npy(`${work}/shell_8.npy`).webp({ quality: 92, smartSubsample: true }).toFile(`${out}/shell.webp`);
await npy(`${work}/props_8.npy`).webp({ quality: 90, smartSubsample: true }).toFile(`${out}/props.webp`);
await npy(`${work}/outside_8.npy`).webp({ quality: 84 }).toFile(`${out}/outside.webp`);
