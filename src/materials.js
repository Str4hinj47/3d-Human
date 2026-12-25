import * as THREE from 'three';
import { loadWith } from './download.js';

// Shading for the people. Materials arrive from tools/people named by what they are.

/** Tileable normal map from a height function drawn on a canvas-sized grid. */
function normalTile(size, fill, strength) {
  const height = new Float32Array(size * size);
  fill(height, size);
  const data = new Uint8Array(size * size * 4);
  const at = (x, y) => height[((y + size) % size) * size + ((x + size) % size)];
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const dx = (at(x - 1, y) - at(x + 1, y)) * strength;
      const dy = (at(x, y - 1) - at(x, y + 1)) * strength;
      const l = Math.hypot(dx, dy, 1);
      data.set([(dx / l) * 127 + 128, (dy / l) * 127 + 128, (1 / l) * 127 + 128, height[y * size + x] * 255], (y * size + x) * 4);
    }
  const texture = new THREE.DataTexture(data, size, size);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.magFilter = THREE.LinearFilter;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.generateMipmaps = true;
  texture.anisotropy = 8;
  texture.needsUpdate = true;
  return texture;
}

// Skin: irregular cells with a furrow between them and a pit here and there.
function pores(height, size) {
  const cells = 34;
  const points = [];
  for (let j = 0; j < cells; j++)
    for (let i = 0; i < cells; i++) points.push([(i + 0.15 + Math.random() * 0.7) / cells, (j + 0.15 + Math.random() * 0.7) / cells, Math.random()]);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const v = y / size;
      const ci = Math.floor(u * cells);
      const cj = Math.floor(v * cells);
      let a = 9;
      let b = 9;
      let pit = 0;
      for (let dj = -1; dj <= 1; dj++)
        for (let di = -1; di <= 1; di++) {
          const [px, py, r] = points[((cj + dj + cells) % cells) * cells + ((ci + di + cells) % cells)];
          let dx = Math.abs(px - u);
          let dy = Math.abs(py - v);
          if (dx > 0.5) dx = 1 - dx;
          if (dy > 0.5) dy = 1 - dy;
          const d = Math.hypot(dx, dy) * cells;
          if (r > 0.72) pit = Math.max(pit, 1 - d / 0.3);
          if (d < a) {
            b = a;
            a = d;
          } else if (d < b) b = d;
        }
      height[y * size + x] = Math.min(1, (b - a) * 2.2) * 0.75 + 0.25 - Math.max(0, pit) * 0.7;
    }
}

// Clothes: scanned Poly Haven fabrics (tools/room/fabric.mjs). Red and green hold the
// normal, blue how light the thread is. `size` is how often the scan repeats over the outfit.
const FABRICS = {
  hoodie: ['jogging_melange', 7, 0.5, 0.9],
  jeans: ['denim_fabric_04', 7, 0.7, 0.9],
  slacks: ['poly_wool_herringbone', 7, 0.6, 0.7],
  shirt: ['cotton_jersey', 8, 0.6, 0.6],
  short: ['jogging_melange', 7, 0.5, 0.35],
  jacket: ['bi_stretch', 8, 0.6, 0.7],
  pants: ['denim_fabric_04', 8, 0.55, 0.8],
};
const scans = {};
export async function loadFabrics() {
  const loader = new THREE.TextureLoader();
  await Promise.all(
    [...new Set(Object.values(FABRICS).map((f) => f[0]))].map(async (name) => {
      const t = (scans[name] = await loadWith(loader, `${import.meta.env.BASE_URL}fabric/${name}.webp`));
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.anisotropy = 16;
      t.userData.keep = true;
    }),
  );
}

let shared;
const tiles = () => (shared ??= { pores: normalTile(512, pores, 2.2) });

/** Adds a repeating fine normal map on top of the material's own one. */
function detail(shader, texture, repeat, strength) {
  shader.uniforms.detailMap = { value: texture };
  shader.uniforms.detailInfo = { value: new THREE.Vector2(repeat, strength) };
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>', '#include <common>\nuniform sampler2D detailMap;\nuniform vec2 detailInfo;')
    .replace(
      '#include <normal_fragment_maps>',
      THREE.ShaderChunk.normal_fragment_maps.replace(
        'mapN.xy *= normalScale;',
        `mapN.xy *= normalScale;
        mapN.xy += ( texture2D( detailMap, vNormalMapUv * detailInfo.x ).xy * 2.0 - 1.0 ) * detailInfo.y;`,
      ),
    );
}

function physical(material) {
  if (material.isMeshPhysicalMaterial) return material;
  const next = new THREE.MeshPhysicalMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(next, material);
  next.name = material.name;
  return next;
}

// Light that enters skin comes out a few millimetres away, red furthest. So red
// follows the smooth shape of the face, blue the pores, and red reaches a
// little way past the edge of the shade.
const SKIN_DIFFUSE = `
  vec3 softNL = vec3(
    dot( normalize( mix( geometryNormal, smoothSkin, 0.85 ) ), directLight.direction ),
    dot( normalize( mix( geometryNormal, smoothSkin, 0.45 ) ), directLight.direction ),
    dot( normalize( mix( geometryNormal, smoothSkin, 0.2 ) ), directLight.direction ) );
  const vec3 reach = vec3( 0.17, 0.08, 0.055 );
  vec3 skinLight = saturate( ( softNL + reach ) / ( 1.0 + reach ) );
  skinLight *= mix( vec3( 1.0 ), skinLight, 0.35 );
  reflectedLight.directDiffuse += skinLight * directLight.color * diffuseBRDF * ( 1.0 - F );`;

function skin(material, head) {
  const m = physical(material);
  m.metalness = 0;
  m.roughness = 1;
  m.specularIntensity = 0.75;
  m.aoMapIntensity = 0.7;
  m.onBeforeCompile = (shader) => {
    detail(shader, tiles().pores, head ? 13 : 24, head ? 0.16 : 0.12);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nvec3 smoothSkin;')
      .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nsmoothSkin = normal;')
      .replace(
        '#include <lights_physical_pars_fragment>',
        THREE.ShaderChunk.lights_physical_pars_fragment.replace('reflectedLight.directDiffuse += irradiance * diffuseBRDF * ( 1.0 - F );', SKIN_DIFFUSE),
      )
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = clamp( roughnessFactor, 0.4, 0.75 );');
  };
  m.customProgramCacheKey = () => `skin-${head}`;
  return m;
}

function cloth(material) {
  const m = physical(material);
  const [scan, size, bump, fleck] = Object.entries(FABRICS).find(([part]) => material.name.includes(part))?.[1] ?? [];
  m.metalness = 0;
  if (!scan) return m; // shoes keep their own surface
  m.sheen = 0.3;
  m.sheenRoughness = 0.55;
  m.sheenColor.setScalar(0.3);
  m.onBeforeCompile = (shader) => {
    detail(shader, scans[scan], size, bump);
    shader.uniforms.fleck = { value: fleck };
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float fleck;')
      .replace('#include <map_fragment>', '#include <map_fragment>\ndiffuseColor.rgb *= 1.0 + ( texture2D( detailMap, vNormalMapUv * detailInfo.x ).b * 2.0 - 1.0 ) * fleck;')
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = max( roughnessFactor, 0.72 );');
  };
  m.customProgramCacheKey = () => 'cloth';
  return m;
}

function hair(material, part, fringe = false) {
  const m = physical(material);
  const scalp = part === 'hair';
  m.defines = { ...m.defines, HAIR: '' };
  m.metalness = 0;
  m.roughness = scalp ? 0.46 : 0.6;
  m.specularIntensity = scalp ? 0.8 : 0.4;
  m.side = THREE.DoubleSide;
  if (scalp) {
    m.transparent = false;
    m.depthWrite = true;
    m.alphaTest = 0.45;
    if (fringe) Object.assign(m, { transparent: true, depthWrite: false, alphaTest: 0.02, depthFunc: THREE.LessDepth });
  } else {
    m.transparent = true;
    m.depthWrite = false;
    m.alphaTest = 0.01;
    m.polygonOffset = true;
    m.polygonOffsetFactor = -2;
    m.polygonOffsetUnits = -8;
  }
  m.onBeforeCompile = (shader) => {
    // cards seen edge-on sit deep in the hair, so they get less light
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <map_fragment>',
      `#include <map_fragment>
      // smaller copies of a strand texture average to nothing; keep the hair as full from afar
      vec2 strandTexel = fwidth( vMapUv ) * vec2( textureSize( map, 0 ) );
      diffuseColor.a = min( 1.0, diffuseColor.a * ( 1.0 + max( 0.0, log2( max( strandTexel.x, strandTexel.y ) ) ) * ${scalp ? '0.55' : '0.12'} ) );
      diffuseColor.rgb *= mix( 0.72, 1.0, smoothstep( 0.05, 0.6, abs( dot( normalize( vNormal ), normalize( vViewPosition ) ) ) ) );`,
    );
    // strands are round and let light through, so no side of a card goes fully dark
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <lights_physical_pars_fragment>',
      THREE.ShaderChunk.lights_physical_pars_fragment.replace(
        'reflectedLight.directDiffuse += irradiance * diffuseBRDF * ( 1.0 - F );',
        'reflectedLight.directDiffuse += ( 0.2 + 0.65 * dotNL ) * directLight.color * diffuseBRDF;',
      ),
    );
    // cards are flat mirrors where real strands scatter: without this they pick up patches of sky
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <lights_fragment_end>',
      `#include <lights_fragment_end>\nreflectedLight.indirectSpecular *= ${scalp ? '0.3' : '0.6'};\nreflectedLight.directSpecular *= 0.4;`,
    );
  };
  m.customProgramCacheKey = () => `hair-${scalp}`;
  return m;
}

/** Replaces the materials under `root` and sets what casts and receives shadow. */
export function dressPerson(root, dye = {}) {
  const fringes = [];
  root.traverse((o) => {
    if (!o.isMesh) return;
    const name = o.material.name;
    const part = name.split('-')[0];
    o.castShadow = o.receiveShadow = true;
    if (part === 'skin') {
      o.material = skin(o.material, name === 'skin-head');
    } else if (part === 'cloth') {
      o.material = cloth(o.material);
      for (const [piece, color] of Object.entries(dye)) if (name.includes(piece)) o.material.color.set(color);
      o.material.side = THREE.DoubleSide;
    } else if (['hair', 'brow', 'beard', 'goatee', 'mustache'].includes(part)) {
      if (part === 'hair') {
        // the solid strands first, then their soft edges over whatever is behind
        const soft = new THREE.SkinnedMesh(o.geometry, hair(o.material.clone(), part, true));
        soft.bind(o.skeleton, o.bindMatrix);
        soft.position.copy(o.position);
        soft.quaternion.copy(o.quaternion);
        soft.scale.copy(o.scale);
        soft.receiveShadow = true;
        soft.renderOrder = 2;
        fringes.push([o.parent, soft]);
      }
      o.material = hair(o.material, part);
      o.castShadow = part === 'hair' || part === 'beard';
      o.renderOrder = part === 'hair' ? 0 : 2;
    } else if (part === 'eye') {
      const m = (o.material = physical(o.material));
      m.metalness = 0;
      m.roughness = 0.35;
      m.roughnessMap = m.metalnessMap = null;
      m.normalScale?.setScalar(0.3);
      m.clearcoat = 1;
      m.clearcoatRoughness = 0.02;
      // lids and brows block most of the sky; without this the iris turns milky. The sun's glint stays.
      m.onBeforeCompile = (shader) => {
        shader.fragmentShader = shader.fragmentShader.replace(
          '#include <lights_fragment_end>',
          '#include <lights_fragment_end>\nreflectedLight.indirectSpecular *= 0.15;\nclearcoatSpecularIndirect *= 0.2;',
        );
      };
      m.customProgramCacheKey = () => 'eye';
      o.castShadow = false;
    } else if (part === 'eyeshade') {
      Object.assign(o.material, { transparent: true, depthWrite: false, side: THREE.DoubleSide });
      o.material.envMapIntensity = 0;
      o.castShadow = false;
      o.renderOrder = 1;
    } else if (part === 'lash') {
      Object.assign(o.material, { transparent: true, depthWrite: false, side: THREE.DoubleSide, metalness: 0, opacity: 0.75 });
      o.castShadow = false;
      o.renderOrder = 3;
    } else if (part === 'wet') {
      // the thin line of tears on the lower lid: all shine, no colour
      o.material = new THREE.MeshPhysicalMaterial({ name, color: 0x000000, roughness: 0.05, transparent: true, opacity: 0.25, depthWrite: false });
      o.castShadow = false;
      o.renderOrder = 1;
    } else if (part === 'teeth') {
      o.material.metalness = 0;
      o.material.color.setScalar(0.75);
      o.castShadow = false;
    }
    for (const map of [o.material.map, o.material.normalMap]) if (map) map.anisotropy = 8;
  });
  for (const [parent, soft] of fringes) parent.add(soft);
}
