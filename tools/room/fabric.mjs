// Turns Poly Haven fabrics into small detail maps: node tools/room/fabric.mjs <assets folder> <app folder> <names...>
import sharp from 'sharp';

const [assets, out, ...names] = process.argv.slice(2);
const N = 1024;
for (const name of names) {
  const read = (kind) => sharp(`${assets}/${name}/2k/${name}_${kind}_2k.jpg`).resize(N, N).removeAlpha();
  const normal = await read('nor_gl').raw().toBuffer();
  const tone = await read('diff').greyscale().raw().toBuffer({ resolveWithObject: true });
  // only the threads count: take out the average and any large blotches
  const soft = await sharp(tone.data, { raw: tone.info }).blur(40).raw().toBuffer();
  const step = tone.info.channels;
  const pixels = Buffer.alloc(N * N * 3);
  for (let i = 0; i < N * N; i++) {
    pixels[i * 3] = normal[i * 3];
    pixels[i * 3 + 1] = normal[i * 3 + 1];
    pixels[i * 3 + 2] = Math.max(0, Math.min(255, 127.5 * (tone.data[i * step] / Math.max(8, soft[i * step]))));
  }
  await sharp(pixels, { raw: { width: N, height: N, channels: 3 } }).webp({ quality: 88, smartSubsample: true }).toFile(`${out}/${name}.webp`);
}
