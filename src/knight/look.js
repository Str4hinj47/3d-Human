import * as THREE from 'three';
import { blade, caparison, coat, eye, fringe, hide, locks, plainShield, shield, tunic } from './heraldry.js';
import { dressPerson } from '../materials.js';
import { loadWith } from '../download.js';

// What each part of the armour is made of. The model only says which part is which ("k-mail", "k-steel", ...).

const BASE = `${import.meta.env.BASE_URL}castle/armour/`;
const maps = {};

export async function loadLooks() {
  const loader = new THREE.TextureLoader();
  await Promise.all(
    ['mail_n', 'mail_d', 'steel_n', 'steel_d', 'steel_r', 'leather_n', 'leather_d', 'leather_r', 'linen_n', 'linen_d'].map(async (name) => {
      const t = (maps[name] = await loadWith(loader, `${BASE}${name}.webp`));
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.anisotropy = 8;
      if (name.endsWith('_d')) t.colorSpace = THREE.SRGBColorSpace;
    }),
  );
}

export function tile(name, repeat) {
  const key = `${name}@${repeat}`;
  if (!maps[key]) {
    maps[key] = maps[name].clone();
    maps[key].repeat.setScalar(repeat);
  }
  return maps[key];
}

/**
 * What wear does to armour. `soil`: mud thrown up from the ground, thick on the shoes and gone at the knee; it stays where it
 * was in the rest pose, so it moves with the leg. `rings`: where the skin of a moving arm is pulled long, the picture is
 * repeated more often, so that mail gets more rings and not longer ones.
 * `folds`: cloth is darker down in its folds and rubbed pale along their tops.
 */
function worn(material, { soil = 0, top = 0.56, dirt = '0.095, 0.066, 0.040', rings = false, folds = false, fur = false, strands = false, bare = 0, hood = false } = {}) {
  material.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec3 rest;\nattribute float fold;\nvarying vec3 vRest;\nvarying float vFold;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = rest + vec3( 0.0, 2.0, 0.0 ); // things without it count as 2 m up: clean\nvFold = fold;');
    let f = shader.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 vRest;
      varying float vFold;
      float mudHash( vec3 p ) { p = fract( p * 0.3183 + 0.1 ); p *= 17.0; return fract( p.x * p.y * p.z * ( p.x + p.y + p.z ) ); }
      float mudNoise( vec3 x ) {
        vec3 i = floor( x ), f = fract( x ); f = f * f * ( 3.0 - 2.0 * f );
        return mix( mix( mix( mudHash( i ), mudHash( i + vec3( 1, 0, 0 ) ), f.x ), mix( mudHash( i + vec3( 0, 1, 0 ) ), mudHash( i + vec3( 1, 1, 0 ) ), f.x ), f.y ),
          mix( mix( mudHash( i + vec3( 0, 0, 1 ) ), mudHash( i + vec3( 1, 0, 1 ) ), f.x ), mix( mudHash( i + vec3( 0, 1, 1 ) ), mudHash( i + vec3( 1, 1, 1 ) ), f.x ), f.y ), f.z );
      }`);
    if (rings) {
      f = f
        .replace('#include <map_fragment>', `
          // metres on the man for one metre of the pattern, along and across it
          vec2 ringX = dFdx( vMapUv ), ringY = dFdy( vMapUv );
          vec3 seenX = dFdx( vViewPosition ), seenY = dFdy( vViewPosition );
          float turned = ringX.x * ringY.y - ringY.x * ringX.y;
          vec2 pull = abs( turned ) < 1e-12 ? vec2( 1.0 ) : vec2( length( seenX * ringY.y - seenY * ringX.y ), length( seenY * ringX.x - seenX * ringY.x ) ) / abs( turned ) * RINGS;
          vec2 more = clamp( log2( max( pull, 1.0 ) * 0.8 ), 0.0, 3.0 );
          vec2 step1 = exp2( floor( more ) );
          vec2 part = smoothstep( 0.35, 0.65, fract( more ) );
          vec2 ring1 = vMapUv * step1, ring2 = vMapUv * step1 * ( 1.0 + step( 0.5, part ) );
          float ringMix = max( abs( part.x - 0.5 ), abs( part.y - 0.5 ) ) > 0.49 ? 1.0 : 0.5 + max( abs( part.x - 0.5 ), abs( part.y - 0.5 ) );
          diffuseColor *= mix( texture2D( map, ring1 ), texture2D( map, ring2 ), ringMix );`)
        .replace('#include <normal_fragment_maps>', `
          vec3 mapN = mix( texture2D( normalMap, ring1 ).xyz, texture2D( normalMap, ring2 ).xyz, ringMix ) * 2.0 - 1.0;
          mapN.xy *= normalScale;
          normal = normalize( tbn * mapN );`)
        .replaceAll('RINGS', (13.5).toFixed(1));
    }
    if (folds) {
      f = f.replace('#include <map_fragment>', `#include <map_fragment>
          float thread = mudNoise( vec3( vMapUv * vec2( 900.0, 60.0 ), 1.0 ) ) + mudNoise( vec3( vMapUv * vec2( 60.0, 700.0 ), 5.0 ) );
          float tone = mudNoise( vRest * 9.0 ) + 0.5 * mudNoise( vRest * 31.0 );
          diffuseColor.rgb *= ( 0.86 + 0.14 * thread ) * ( 0.80 + 0.22 * tone );
          diffuseColor.rgb *= gl_FrontFacing ? 1.0 - 0.72 * smoothstep( 0.0, 1.0, vFold ) + 0.22 * smoothstep( 0.0, 1.0, -vFold ) : 0.55;`);
    }
    if (fur) {
      // short hair that lies back and down over the body and down the legs: too fine for the picture, so it is made here
      f = f
        .replace('#include <dithering_pars_fragment>', `#include <dithering_pars_fragment>
          float furAt( vec3 p, vec3 n, out float far ) {
            // seen from the side, or from above on the back
            vec2 q = abs( n.x ) > abs( n.y ) * 1.2 || p.y < 0.9 ? vec2( abs( n.x ) > abs( n.z ) ? p.z : p.x, p.y ) : p.zx;
            q += 0.012 * ( vec2( mudNoise( p * 11.0 ), mudNoise( p * 11.0 + 40.0 ) ) - 0.5 );
            far = max( length( dFdx( p ) ), length( dFdy( p ) ) );
            vec2 body = vec2( q.x * 0.81 + q.y * 0.58, q.y * 0.81 - q.x * 0.58 ), down = q.yx;
            float leg = smoothstep( 1.0, 0.75, p.y );
            float fine = mix( mudNoise( vec3( body * vec2( 95.0, 1050.0 ), 3.0 ) ), mudNoise( vec3( down * vec2( 95.0, 1050.0 ), 3.0 ) ), leg ) - 0.5;
            float clump = mix( mudNoise( vec3( body * vec2( 34.0, 260.0 ), 9.0 ) ), mudNoise( vec3( down * vec2( 34.0, 260.0 ), 9.0 ) ), leg ) - 0.5;
            return fine * smoothstep( 0.0011, 0.0004, far ) + clump * 0.8 * smoothstep( 0.0042, 0.0015, far );
          }`)
        .replace('#include <map_fragment>', `#include <map_fragment>
          float furFar;
          float furHere = furAt( vRest, normalize( cross( dFdx( vRest ), dFdy( vRest ) ) ), furFar );
          diffuseColor.rgb *= 1.0 + 0.34 * furHere;
          float hoof = smoothstep( 0.092, 0.07, vRest.y );
          diffuseColor.rgb = mix( diffuseColor.rgb, vec3( 0.085, 0.066, 0.05 ) * ( 0.7 + 0.6 * mudNoise( vRest * vec3( 30.0, 260.0, 30.0 ) ) ), hoof );`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          {
            vec3 px = dFdx( -vViewPosition ), py = dFdy( -vViewPosition );
            vec3 rx = cross( py, normal ), ry = cross( normal, px );
            float det = dot( px, rx );
            vec3 grad = sign( det ) * ( dFdx( furHere ) * rx + dFdy( furHere ) * ry ) * 0.0007;
            normal = normalize( abs( det ) * normal - grad * ( 1.0 - hoof ) );
          }`)
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix( roughnessFactor * ( 0.92 - 0.25 * furHere ), 0.5, hoof );');
    }
    if (strands) {
      f = f
        .replace('#include <map_fragment>', `#include <map_fragment>
          diffuseColor.a = min( 1.0, diffuseColor.a * ( 1.0 + 0.5 * max( 0.0, log2( max( length( dFdx( vMapUv ) ), length( dFdy( vMapUv ) ) ) * 1024.0 ) ) ) );
          diffuseColor.rgb *= 0.82 + 0.30 * mudNoise( vRest * vec3( 26.0, 9.0, 26.0 ) );`)
        // hair lets light through, so no side of a lock goes fully dark
        .replace('#include <lights_physical_pars_fragment>', THREE.ShaderChunk.lights_physical_pars_fragment.replace(
          'reflectedLight.directDiffuse += irradiance * diffuseBRDF * ( 1.0 - F );',
          'reflectedLight.directDiffuse += ( 0.22 + 0.8 * dotNL ) * directLight.color * diffuseBRDF;',
        ))
        .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.indirectSpecular *= 0.35;\nreflectedLight.directSpecular *= 0.4;');
    }
    if (soil) {
      f = f
        .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
          float mudAt = mudNoise( vRest * 21.0 ) * 0.55 + mudNoise( vRest * 63.0 ) * 0.3 + mudNoise( vRest * 170.0 ) * 0.15;
          float mud = smoothstep( 0.42, 0.72, mudAt + 0.62 * smoothstep( ${top.toFixed(2)}, 0.0, vRest.y ) - 0.14 ) * ${soil.toFixed(2)} * step( vRest.y, ${(top + 0.06).toFixed(2)} );
          diffuseColor.rgb = mix( diffuseColor.rgb, vec3( ${dirt} ) * ( 0.6 + 0.6 * mudAt ), mud );
          roughnessFactor = mix( roughnessFactor, 0.95, mud );`)
        .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>\nmetalnessFactor *= 1.0 - mud;');
    }
    if (bare) {
      // No coif under a peasant's bare head: in the rest pose the head is the part above the neck and near the body's axis,
      // while shoulders and raised arms rest wide or low, so only that cylinder is thrown away and the collar stays.
      f = f.replace('#include <map_fragment>', `#include <map_fragment>\n          if ( vRest.y > ${bare.toFixed(3)} && length( vRest.xz ) < 0.17 ) discard;`);
    }
    if (hood) {
      // A cloth hood instead: the coif stays to cover the back of the head, darkened to old cloth in the rest pose's
      // head cylinder, so it reads as a hood and not as the mail coif it was modelled as.
      f = f.replace('#include <map_fragment>', `#include <map_fragment>\n          float hoodZone = smoothstep( 1.46, 1.56, vRest.y ) * ( 1.0 - smoothstep( 0.16, 0.21, length( vRest.xz ) ) );\n          diffuseColor.rgb *= mix( 1.0, 0.5, hoodZone );`);
    }
    shader.fragmentShader = f;
  };
  material.customProgramCacheKey = () => `worn ${soil} ${top} ${dirt} ${bare} ${hood} ${rings} ${folds} ${fur} ${strands}`;
  return material;
}

/** How deep each point lies in a fold: 1 at the bottom, -1 on a ridge. A point is in a hollow if its surroundings lie in front of it. */
function hollows(g, rest) {
  const n = rest.length / 3;
  // points that the file keeps twice, because the picture has a seam there, are one
  const ids = new Map();
  const same = Uint32Array.from({ length: n }, (_, i) => {
    const key = [0, 1, 2].map((k) => Math.round(rest[i * 3 + k] * 20000)).join();
    return ids.get(key) ?? (ids.set(key, ids.size), ids.size - 1);
  });
  const m = ids.size;
  const at = new Float32Array(m * 3);
  const out = new Float32Array(m * 3);
  const [a, b, c, ab, ac] = Array.from({ length: 5 }, () => new THREE.Vector3());
  same.forEach((j, i) => at.set(rest.subarray(i * 3, i * 3 + 3), j * 3));
  const index = g.index.array;
  const pairs = [];
  for (let t = 0; t < index.length; t += 3) {
    const [i, j, k] = [same[index[t]], same[index[t + 1]], same[index[t + 2]]];
    pairs.push(i, j, j, k, k, i);
    a.fromArray(at, i * 3), b.fromArray(at, j * 3), c.fromArray(at, k * 3);
    ab.subVectors(b, a).cross(ac.subVectors(c, a));
    for (const v of [i, j, k]) for (const [q, x] of [ab.x, ab.y, ab.z].entries()) out[v * 3 + q] += x;
  }
  const depth = new Float32Array(m);
  let smooth = at.slice();
  for (let round = 1; round <= 24; round++) {
    const sum = smooth.slice();
    const count = new Float32Array(m).fill(1);
    for (let e = 0; e < pairs.length; e += 2) {
      const [i, j] = [pairs[e], pairs[e + 1]];
      for (let q = 0; q < 3; q++) sum[i * 3 + q] += smooth[j * 3 + q], sum[j * 3 + q] += smooth[i * 3 + q];
      count[i]++, count[j]++;
    }
    for (let i = 0; i < m * 3; i++) sum[i] /= count[(i / 3) | 0];
    smooth = sum;
    if (round !== 5 && round !== 24) continue;
    for (let i = 0; i < m; i++) {
      a.fromArray(out, i * 3).normalize();
      b.fromArray(smooth, i * 3).sub(c.fromArray(at, i * 3));
      depth[i] += a.dot(b) / (round === 5 ? 0.0028 : 0.009);
    }
  }
  return Float32Array.from(same, (j) => THREE.MathUtils.clamp(depth[j], -1, 1));
}

/** Notes for each point where it is on the standing man or horse, in metres. */
export function measure(mesh) {
  const g = mesh.geometry;
  if (g.attributes.rest) return;
  const n = g.attributes.position.count;
  const rest = new Float32Array(n * 3);
  const p = new THREE.Vector3();
  if (mesh.isSkinnedMesh) {
    mesh.skeleton.update();
    for (let i = 0; i < n; i++) mesh.getVertexPosition(i, p).applyMatrix4(mesh.matrixWorld).toArray(rest, i * 3);
    for (let i = 1; i < n * 3; i += 3) rest[i] -= 2;
  }
  g.setAttribute('rest', new THREE.BufferAttribute(rest, 3));
  g.setAttribute('fold', new THREE.BufferAttribute(/surcoat|cloth/.test(mesh.material.name) ? hollows(g, rest) : new Float32Array(n), 1));
}

const standard = (name, o) => new THREE.MeshStandardMaterial({ name, ...o });

/** `look`: field, metal, device, and `steel` / `trim` / `mail` tints. A `peasant` look gets clothes instead of armour:
 * coarse linen where the mail was, wood and old leather where the steel was, a patched tunic and a plain plank shield. */
export function armour(look) {
  const poor = !!look.peasant;
  const steel = new THREE.Color(look.steel ?? '#b9bcc2');
  const scratched = (color, rough, repeat = 1) => ({
    color, metalness: 1, roughness: rough, map: tile('steel_d', repeat), normalMap: tile('steel_n', repeat), normalScale: new THREE.Vector2(0.5, 0.5), roughnessMap: tile('steel_r', repeat),
  });
  const leather = (color, repeat) => ({ color, map: tile('leather_d', repeat), normalMap: tile('leather_n', repeat), roughnessMap: tile('leather_r', repeat), roughness: 1 });
  const dull = (color) => ({ color, metalness: 0.08, roughness: 0.92, map: tile('leather_d', 1), normalMap: tile('linen_n', 2) });
  const cloth = worn(new THREE.MeshPhysicalMaterial({
    name: 'surcoat', map: poor ? tunic(look) : coat(look), normalMap: tile('linen_n', 7), normalScale: new THREE.Vector2(1.3, 1.3), roughness: 1, side: THREE.DoubleSide,
    sheen: 0.15, sheenRoughness: 0.7, sheenColor: new THREE.Color(0.35, 0.35, 0.35),
  }), { folds: true });
  return {
    mail: poor
      ? worn(standard('mail', { color: look.mail ?? '#6a6052', metalness: 0, roughness: 1, map: tile('linen_d', 7), normalMap: tile('linen_n', 7), normalScale: new THREE.Vector2(0.9, 0.9), side: THREE.DoubleSide }), { soil: 1, ...(look.hood ? { hood: true } : { bare: 1.5 }) })
      : worn(standard('mail', { color: look.mail ?? '#b4b6ba', metalness: 0.92, roughness: 0.42, map: tile('mail_d', 13.5), normalMap: tile('mail_n', 13.5), normalScale: new THREE.Vector2(1.3, 1.3), side: THREE.DoubleSide }), { soil: 0.8, rings: true }),
    leather: worn(standard('leather', leather(look.leather ?? '#5b3a22', 1)), { soil: poor ? 0.95 : 0.6 }),
    belt: standard('belt', leather(poor ? '#54402c' : '#3d2415', 1)),
    brass: standard('brass', poor ? dull('#5d4a34') : scratched('#c89a4b', 0.62)),
    steel: Object.assign(standard('steel', poor ? dull('#6f5a43') : scratched(steel, 0.72)), { side: THREE.DoubleSide }),
    darksteel: standard('darksteel', poor ? { ...dull('#46392c'), metalness: 0.18 } : scratched(look.trim ?? '#4a4b50', 0.8)),
    dark: standard('dark', { color: 0x000000, roughness: 1 }),
    blade: standard('blade', poor ? { color: '#a89f92', metalness: 0.72, roughness: 0.52, map: blade() } : { metalness: 1, roughness: 0.3, map: blade() }),
    wood: standard('wood', poor ? { ...dull('#77593a'), roughness: 0.95 } : { color: '#6d4d30', roughness: 0.85, map: tile('leather_d', 1), normalMap: tile('linen_n', 2) }),
    shield: standard('shield', { map: poor ? plainShield(look) : shield(look), roughness: poor ? 0.9 : 0.62, normalMap: tile('leather_n', 2), normalScale: new THREE.Vector2(poor ? 0.35 : 0.5, poor ? 0.35 : 0.5) }),
    surcoat: cloth,
  };
}

/** The horse's own coat: the pictures come from the file, the single hairs and the mud from here. */
export function hairy(coat) {
  coat.color.setScalar(0.8); // a white horse in full sun keeps its dapples
  coat.vertexColors = true;
  return worn(coat, { fur: true, soil: 0.85, top: 0.6, dirt: '0.105, 0.078, 0.052' });
}

const own = {}; // what does not depend on whose horse it is
/** What the horse wears, with its loose hair and its eyes. */
export function tack(look) {
  const leather = (name, color, repeat) => standard(name, { color, map: tile('leather_d', repeat), normalMap: tile('leather_n', repeat), roughnessMap: tile('leather_r', repeat), roughness: 0.9 });
  const sewn = (name, repeat, w, h, o) => standard(name, { map: hide(maps.leather_d.image, w, h, o), normalMap: tile('leather_n', repeat), normalScale: new THREE.Vector2(0.8, 0.8), roughnessMap: tile('leather_r', repeat), roughness: 0.82 });
  const metal = (name, color, rough) => standard(name, { color, metalness: 1, roughness: rough, roughnessMap: tile('steel_r', 1), normalMap: tile('steel_n', 1), normalScale: new THREE.Vector2(0.3, 0.3) });
  own.saddle ??= sewn('saddle', 3, 1.2, 0.34, { colour: '#a87850', inset: 0.012, seams: 2, tooled: true });
  own.seat ??= sewn('seat', 2, 0.42, 0.5, { colour: '#b98a5e', inset: 0.016, seams: 2 });
  own.belt ??= sewn('belt', 1, 0.03, 0.2, { colour: '#7b5236', inset: 0.0042, strap: true });
  own.rein ??= leather('rein', '#3d2415', 1);
  own.trim ??= metal('trim', '#c89a4b', 0.6);
  own.steel ??= metal('steel', '#a9acb2', 0.7);
  own.hair ??= worn(standard('hair', { color: '#f4f2ee', map: locks(), roughness: 0.62, side: THREE.DoubleSide, vertexColors: true, alphaTest: 0.42, alphaToCoverage: true }), { strands: true });
  own.eye ??= new THREE.MeshPhysicalMaterial({ name: 'eye', map: eye(), roughness: 0.35, clearcoat: 1, clearcoatRoughness: 0.03 });
  return {
    ...own,
    cloth: worn(new THREE.MeshPhysicalMaterial({
      name: 'cloth', map: caparison(look), normalMap: tile('linen_n', 9), normalScale: new THREE.Vector2(1.3, 1.3), roughness: 1,
      sheen: 0.15, sheenRoughness: 0.7, sheenColor: new THREE.Color(0.35, 0.35, 0.35),
    }), { folds: true }),
    fringe: standard('fringe', { map: fringe(look), roughness: 0.95, side: THREE.DoubleSide, alphaTest: 0.5 }),
  };
}

/** Puts armour on everything under `root` and gives the face its skin, eyes and hair. */
export function dress(root, look) {
  const set = armour(look);
  dressPerson(root);
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    if (!o.isMesh) return;
    const part = /^k-(\w+)/.exec(o.material.name)?.[1];
    if (part) {
      measure(o);
      o.material = set[part];
    }
    o.frustumCulled = false;
  });
  return set;
}
