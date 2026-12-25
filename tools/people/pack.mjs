// Shrinks a GLB from build.py, twice: node tools/people/pack.mjs <in.glb> <any viewer.glb> <app.person>
//   any viewer: plain glTF with PNG and JPEG images, opens everywhere
//   app: Meshopt and WebP, less than half the size, but many viewers cannot open it, so it is not called .glb
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, quantize, resample, sparse, textureCompress, weld } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import { readFileSync, statSync, writeFileSync } from 'node:fs';
import sharp from 'sharp';

const [input, output, app] = process.argv.slice(2);
await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
async function clean() {
  const doc = await io.read(input);
  const root = doc.getRoot();

  // The materials get their final settings in src/materials.js; these maps are not used there.
  for (const material of root.listMaterials()) {
    for (const extension of material.listExtensions()) extension.dispose();
    if (/^(eye|hair|brow|beard|goatee|mustache|lash)/.test(material.getName())) material.setMetallicRoughnessTexture(null);
  }
  // armour has no pictures of its own, but the app needs to know where to put them
  const armoured = root.listMaterials().some((m) => m.getName().startsWith('k-'));
  await doc.transform(dedup(), prune({ keepAttributes: armoured, keepExtras: true }), weld(), resample({ tolerance: 0.0002 }));

  // For viewers without the app's shading. After prune(), which turns a plain roughness map into a number:
  // some skin comes as shiny as glass, and tears must be see-through.
  for (const material of root.listMaterials()) {
    if (/^skin/.test(material.getName()) && !material.getMetallicRoughnessTexture()) material.setRoughnessFactor(0.55);
    if (material.getName() === 'wet') material.setAlphaMode('BLEND').setBaseColorFactor([1, 1, 1, 0.12]);
  }

  // Face shapes barely move most of the points. Setting that noise to zero lets them be stored sparsely.
  for (const mesh of root.listMeshes()) for (const p of mesh.listPrimitives()) for (const target of p.listTargets()) {
    const move = target.getAttribute('POSITION').getArray();
    const turn = target.getAttribute('NORMAL')?.getArray();
    for (let i = 0; i < move.length; i += 3) {
      const still = Math.hypot(move[i], move[i + 1], move[i + 2]) < 0.00004; // metres
      if (still) move.fill(0, i, i + 3);
      if (turn && (still || Math.hypot(turn[i], turn[i + 1], turn[i + 2]) < 0.02)) turn.fill(0, i, i + 3);
    }
  }
  return doc;
}

const shapes = (r) => r.listMeshes().flatMap((m) => m.listPrimitives().flatMap((p) => p.listTargets().map((t) => t.getAttribute('POSITION').getArray().some((x) => x !== 0))));

const doc = await clean();
const root = doc.getRoot();
// Blended head hair is drawn in the wrong order by most viewers, so it is cut out. The low cutoff keeps
// it full from a distance. Brows and beards stay blended: cut out, they turn solid or vanish.
for (const material of root.listMaterials()) if (material.getName() === 'hair') material.setAlphaMode('MASK').setAlphaCutoff(0.12);
await doc.transform(quantize({ quantizePosition: 16, quantizeNormal: 10, quantizeTexcoord: 14 }), sparse({ ratio: 0.6 }));
// The writer reads sparse values as fractions and then rounds them to whole numbers, which
// erases them (glTF Transform 4). Give it the stored integers instead.
for (const accessor of root.listAccessors()) {
  if (!accessor.getSparse() || !accessor.getNormalized()) continue;
  const values = accessor.getArray();
  const size = accessor.getElementSize();
  accessor.getElement = (i, out) => {
    for (let j = 0; j < size; j++) out[j] = values[i * size + j];
    return out;
  };
}
const wanted = shapes(root);

for (const texture of root.listTextures()) {
  const image = sharp(texture.getImage());
  const opaque = (await image.stats()).isOpaque;
  texture.setImage(await (opaque ? image.flatten().jpeg({ quality: 92, chromaSubsampling: '4:4:4' }) : image.png({ compressionLevel: 9, palette: false })).toBuffer());
  texture.setMimeType(opaque ? 'image/jpeg' : 'image/png').setURI('');
}
await io.write(output, doc);

const small = await clean();
await small.transform(
  textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^(?!normalTexture)/, quality: 88 }),
  textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^normalTexture/, quality: 92 }),
  meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 16, quantizeNormal: 10, quantizeTexcoord: 14 }),
);
writeFileSync(app, await io.writeBinary(small));

for (const written of [await io.read(output), await io.readBinary(readFileSync(app))].map((d) => shapes(d.getRoot()))) {
  if (written.length !== wanted.length || written.some((x, i) => x !== wanted[i])) throw new Error('face shapes were lost while packing');
}
const triangles = root.listMeshes().flatMap((m) => m.listPrimitives()).reduce((n, p) => n + p.getIndices().getCount() / 3, 0);
console.log('needs:', root.listExtensionsRequired().map((e) => e.extensionName).join(', ') || 'nothing');
console.log(`${output}: ${triangles.toLocaleString('en')} triangles, ${(statSync(output).size / 1e6).toFixed(1)} MB, app ${(statSync(app).size / 1e6).toFixed(1)} MB`);
for (const m of root.listMeshes()) for (const p of m.listPrimitives()) console.log(' ', p.getMaterial()?.getName(), p.getIndices().getCount() / 3, p.listTargets().length, p.getMaterial()?.getAlphaMode());
