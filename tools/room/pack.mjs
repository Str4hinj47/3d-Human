// Packs the loft for the app: node tools/room/pack.mjs <build.py's out folder> <app folder>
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
for (const material of doc.getRoot().listMaterials()) {
  for (const extension of material.listExtensions()) extension.dispose();
  material.setOcclusionTexture(null);
}
await doc.transform(
  dedup(),
  prune({ keepAttributes: true }),
  weld(),
  // the big walls and floor keep 2k, what is overhead or small does not need it
  textureCompress({ encoder: sharp, targetFormat: 'webp', pattern: /planks|rough_wood|painted_plaster|stone|concrete|teddy|rug|_arm_2k/, resize: [1024, 1024], quality: 84 }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', pattern: /vase|bust|stool|Ottoman|shelves|lamp|potted_plant_04|_pot_/, resize: [512, 512], quality: 82 }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', pattern: /brick|plaster|floor|sofa|chair|table|leaves/, slots: /^(?!normalTexture)/, quality: 84 }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^normalTexture/, quality: 88 }),
  meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 16, quantizeNormal: 10, quantizeTexcoord: 16 }),
);
writeFileSync(`${out}/loft.scene`, await io.writeBinary(doc));

// numpy pictures from light.py
function npy(file) {
  const b = readFileSync(file);
  const n = b.readUInt16LE(8);
  const [h, w] = /\((\d+), (\d+)/.exec(b.toString('latin1', 10, 10 + n)).slice(1).map(Number);
  return sharp(b.subarray(10 + n), { raw: { width: w, height: h, channels: 3 } });
}
await npy(`${work}/shell_8.npy`).webp({ quality: 92, smartSubsample: true }).toFile(`${out}/shell.webp`);
await npy(`${work}/props_8.npy`).webp({ quality: 90, smartSubsample: true }).toFile(`${out}/props.webp`);
await npy(`${work}/outside_8.npy`).webp({ quality: 80 }).toFile(`${out}/outside.webp`);
