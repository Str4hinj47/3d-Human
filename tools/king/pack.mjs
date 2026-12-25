// Makes the files the app loads: node tools/king/pack.mjs <folder with king.glb and king.json> <app folder>
// Also light versions of the knight and the four people, for crowds: their faces do not move and they have a tenth of the triangles.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, resample, simplifyPrimitive, textureCompress, weld } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
import { copyFileSync, renameSync, statSync } from 'node:fs';
import sharp from 'sharp';

const [input, output] = process.argv.slice(2);
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
const count = (root) => root.listMeshes().reduce((s, m) => s + m.listPrimitives().reduce((t, p) => t + p.getIndices().getCount() / 3, 0), 0);
const write = async (file, doc) => (await io.write(`${file}.glb`, doc), renameSync(`${file}.glb`, file));
const tell = (file, root) => console.log(file, Math.round(count(root)), 'triangles', (statSync(file).size / 1e6).toFixed(2), 'MB');

if (input !== '-') {
  const doc = await io.read(`${input}/king.glb`);
  await doc.transform(dedup({ keepUniqueNames: true }), weld(), prune({ keepAttributes: true }), meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 16, quantizeNormal: 8, quantizeTexcoord: 16, quantizeColor: 8 }));
  await write(`${output}/king.scene`, doc);
  tell(`${output}/king.scene`, doc.getRoot());
  copyFileSync(`${input}/king.json`, `${output}/king.json`);
}

/** `keep`: which clips; `share(name)`: what part of the triangles to keep, 0 to leave it out. */
async function light(file, out, keep, share, size) {
  const doc = await io.read(file);
  const root = doc.getRoot();
  for (const a of root.listAnimations()) {
    if (keep.includes(a.getName())) continue;
    for (const c of [...a.listChannels(), ...a.listSamplers()]) c.dispose();
    a.dispose();
  }
  for (const node of root.listNodes()) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    for (const p of mesh.listPrimitives()) {
      const name = `${node.getName()} ${mesh.getName()} ${p.getMaterial()?.getName()}`;
      if (!share(name)) {
        mesh.removePrimitive(p);
        continue;
      }
      for (const t of p.listTargets()) p.removeTarget(t);
    }
    mesh.setWeights([]);
    if (!mesh.listPrimitives().length) node.setMesh(null);
  }
  await doc.transform(prune({ keepAttributes: true, keepExtras: true }), weld());
  for (const node of root.listNodes()) {
    for (const p of node.getMesh()?.listPrimitives() ?? []) {
      const name = `${node.getName()} ${node.getMesh().getName()} ${p.getMaterial()?.getName()}`;
      const before = p.getIndices().getCount() / 3;
      simplifyPrimitive(p, { simplifier: MeshoptSimplifier, ratio: share(name), error: 0.02 });
      if (process.env.SAY) console.log(name, before, p.getIndices().getCount() / 3);
    }
  }
  await doc.transform(
    dedup({ keepUniqueNames: true }), prune({ keepAttributes: true, keepExtras: true }), resample(),
    ...(size ? [textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [size, size], quality: 82 })] : []),
    meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 14, quantizeNormal: 8, quantizeTexcoord: 13 }),
  );
  await write(out, doc);
  tell(out, root);
}

await light('models/knight.glb', `${output}/soldier.person`, [], (n) => (/Beard|Brow|Mustache/i.test(n) ? 0 : /mail/i.test(n) ? 0.12 : /Surcoat/i.test(n) ? 0.14 : 0.13), 256);
for (const name of ['ada', 'bo', 'bruce', 'taro']) {
  await light(`models/${name}.glb`, `${output}/${name}.person`, ['idle', 'walk', 'run', 'talk', 'look', 'wave', 'cheer'], (n) => (/lash|wet|teeth|eyeshade/i.test(n) ? 0 : /hair|brow|beard|goatee|mustache/i.test(n) ? 0.5 : /skin/i.test(n) ? 0.12 : 0.12), 512);
}
