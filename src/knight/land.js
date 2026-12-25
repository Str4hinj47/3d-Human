import * as THREE from 'three';
import { download, json, loadWith } from '../download.js';

// The valley round the castle: hills, lake and mountains. tools/land/build.py makes the heights and says where
// roads, water and woods are; this file draws the ground and knows how high it is anywhere. Metres, castle at 0.

const BASE = `${import.meta.env.BASE_URL}land/`;
const HAZE = 5.2e-4; // per metre at the valley floor: wet air, a short view
const { clamp } = THREE.MathUtils;

// ---- air: everything far away takes on the colour of the sky behind it

THREE.ShaderChunk.fog_pars_vertex = '#ifdef USE_FOG\n varying vec3 vToEye;\n#endif';
THREE.ShaderChunk.fog_vertex = '#ifdef USE_FOG\n vToEye = mvPosition.xyz;\n#endif';
THREE.ShaderChunk.fog_pars_fragment = `
  #ifdef USE_FOG
    varying vec3 vToEye;
    uniform vec3 fogColor;
    vec3 throughAir( vec3 color, vec3 seen, vec3 eye ) {
      float d = length( seen );
      if ( d < 25.0 ) return color;
      vec3 way = seen / d;
      float low = exp( - ( eye.y + 27.0 ) / 420.0 ), rise = way.y * d / 420.0;
      float thick = ${HAZE} * d * low * ( abs( rise ) < 0.001 ? 1.0 : ( 1.0 - exp( - rise ) ) / rise );
      vec3 through = exp( - thick * vec3( 0.82, 0.92, 1.05 ) );
      float sunward = max( 0.0, dot( way, normalize( vec3( -0.52, 0.72, 0.47 ) ) ) );
      vec3 air = fogColor * ( 1.0 + 0.45 * sunward * sunward ) + vec3( 0.30, 0.32, 0.35 ) * pow( sunward, 8.0 );
      return color * through + air * ( 1.0 - through );
    }
  #endif`;
THREE.ShaderChunk.fog_fragment = '';
// before the picture is turned into screen colours, not after
THREE.ShaderChunk.opaque_fragment += `
  #ifdef USE_FOG
    gl_FragColor.rgb = throughAir( gl_FragColor.rgb, ( vec4( vToEye, 0.0 ) * viewMatrix ).xyz, cameraPosition );
  #endif`;
// what the land does to the sun: `outdoors` is set by outdoor() below
THREE.ShaderChunk.lights_fragment_begin = THREE.ShaderChunk.lights_fragment_begin.replace(
  /(getDirectionalLightInfo\( directionalLight, directLight \);)/,
  `$1
  #if defined( OUTDOORS ) && ( UNROLLED_LOOP_INDEX == 0 )
    directLight.color *= outdoors;
  #endif`,
);

// ---- shared by everything that stands on the land

export const shared = {
  heights: { value: null },
  landLight: { value: null }, // sun, open sky, cover of trees
  marks: { value: null }, // road, water, steepness
  grid: { value: new THREE.Vector2() }, // cells across, size of a cell
  lake: { value: 0 },
  time: { value: 0 },
  treeShade: { value: null },
  treeAt: { value: new THREE.Matrix4() },
  kingShade: { value: null }, // the king's castle and his city
  kingAt: { value: new THREE.Matrix4() },
  viewer: { value: new THREE.Vector3() }, // the camera, also while something else is drawn
  steps: { value: Array.from({ length: 9 }, () => new THREE.Vector4(0, -99, 0, 0)) }, // feet and bodies near the ground
};

export const LAND = `
  uniform highp sampler2D heights; uniform sampler2D landLight, marks; uniform vec2 grid; uniform float lake, time; uniform vec3 viewer;
  float hash21( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
  float lump( vec2 p ) {
    vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f );
    return mix( mix( hash21( i ), hash21( i + vec2( 1, 0 ) ), f.x ), mix( hash21( i + vec2( 0, 1 ) ), hash21( i + 1.0 ), f.x ), f.y );
  }
  vec2 onLand( vec2 p ) { return p / ( grid.x * grid.y ) + 0.5; }
  /** Slope in x and z, and height: a smooth surface through the grid (cubic B-spline). */
  vec3 ground( vec2 p ) {
    vec2 g = clamp( p / grid.y + grid.x * 0.5 - 0.5, vec2( 1.0 ), vec2( grid.x - 3.0 ) );
    ivec2 i = ivec2( floor( g ) );
    vec2 f = fract( g ), e = 1.0 - f;
    vec4 wx = vec4( e.x * e.x * e.x, 4.0 - 6.0 * f.x * f.x + 3.0 * f.x * f.x * f.x, 4.0 - 6.0 * e.x * e.x + 3.0 * e.x * e.x * e.x, f.x * f.x * f.x ) / 6.0;
    vec4 wy = vec4( e.y * e.y * e.y, 4.0 - 6.0 * f.y * f.y + 3.0 * f.y * f.y * f.y, 4.0 - 6.0 * e.y * e.y + 3.0 * e.y * e.y * e.y, f.y * f.y * f.y ) / 6.0;
    vec4 dx = vec4( - e.x * e.x, 3.0 * f.x * f.x - 4.0 * f.x, 4.0 * e.x - 3.0 * e.x * e.x, f.x * f.x ) * 0.5;
    vec4 dy = vec4( - e.y * e.y, 3.0 * f.y * f.y - 4.0 * f.y, 4.0 * e.y - 3.0 * e.y * e.y, f.y * f.y ) * 0.5;
    vec4 row = vec4( 0.0 ), run = vec4( 0.0 );
    for ( int k = 0; k < 4; k ++ ) {
      ivec2 q = i + ivec2( -1, k - 1 );
      vec4 h = vec4( texelFetch( heights, q, 0 ).r, texelFetch( heights, q + ivec2( 1, 0 ), 0 ).r, texelFetch( heights, q + ivec2( 2, 0 ), 0 ).r, texelFetch( heights, q + ivec2( 3, 0 ), 0 ).r );
      row[ k ] = dot( h, wx ); run[ k ] = dot( h, dx );
    }
    return vec3( dot( run, wy ) / grid.y, dot( row, dy ) / grid.y, dot( row, wy ) );
  }
  float shore( vec2 p ) { return 1.0 - smoothstep( 300.0, 340.0, length( p - vec2( 330.0, 470.0 ) ) ); }
  /** What lies here: x bare rock, y track, z snow, w floor of a wood. The rest is meadow. */
  vec4 cover( vec2 p, vec3 g ) {
    vec4 m = texture2D( marks, onLand( p ) );
    float wood = texture2D( landLight, onLand( p ) ).b;
    float rough = lump( p * 0.021 ) * 0.5 + lump( p * 0.09 ) * 0.3 + lump( p * 0.43 ) * 0.2;
    float slope = length( g.xy );
    float rock = smoothstep( 0.62, 0.86, slope + ( rough - 0.5 ) * 0.5 + smoothstep( 180.0, 420.0, g.z ) * 0.22 );
    float fine = lump( p * 1.7 );
    float track = 1.0 - smoothstep( 0.85, 2.35, m.r * 32.0 + ( rough - 0.5 ) * 2.4 + ( fine - 0.5 ) * 1.3 );
    track = max( track, ( 1.0 - smoothstep( 0.35, 1.1, g.z - lake + ( fine - 0.5 ) * 0.5 ) ) * shore( p ) );
    float yard = max( abs( p.x ), abs( p.y ) );
    track = max( track, ( 1.0 - smoothstep( 24.0, 31.0, length( p - vec2( 0.0, -14.0 ) ) + ( rough - 0.5 ) * 22.0 ) ) * step( p.y, -12.0 ) * 0.9 ); // trodden before the gate
    vec2 k = p - vec2( 15.0, -660.0 ); // the king's yards are trodden bare, and his town's ground between the houses
    float ward = max( abs( k.x ), abs( k.y ) );
    track = max( track, 1.0 - smoothstep( 39.0, 40.5, max( abs( k.x ), abs( k.y + 41.0 ) + 3.0 ) ) );
    track = max( track, ( 1.0 - smoothstep( 80.0, 83.0, ward ) ) * smoothstep( 0.34, 0.52, rough + 0.16 * smoothstep( 42.0, 6.0, abs( k.x ) ) ) );
    track = max( track, ( 1.0 - smoothstep( 82.0, 90.0, abs( k.x ) ) ) * step( 114.0, k.y ) * ( 1.0 - smoothstep( 268.0, 276.0, k.y ) ) * smoothstep( 0.3, 0.42, rough ) );
    vec2 e = abs( k );
    if ( ( e.x < 5.0 && k.y > 72.0 && k.y < 116.0 ) || ( abs( k.y - 30.0 ) < 2.5 && k.x > 80.0 && k.x < 117.0 ) || ( e.x < 4.5 && k.y > 266.0 && k.y < 278.0 ) || ( abs( k.y - 192.0 ) < 4.5 && k.x > -96.0 && k.x < -82.0 ) ) track = 1.0; // under the gates
    // the towns, and the capital's outer ward: trodden bare between the houses, as in the king's city above
    if ( ( p.x > -285.0 && p.x < -85.0 && p.y > -252.0 && p.y < -92.0 ) ||
         ( p.x > 90.0 && p.x < 280.0 && p.y > 205.0 && p.y < 375.0 ) ||
         ( p.x > 190.0 && p.x < 380.0 && p.y > -355.0 && p.y < -195.0 ) ||
         ( p.x > -150.0 && p.x < 180.0 && p.y > -550.0 && p.y < -105.0 ) ) track = max( track, 0.85 );
    // the lanes the towns' gates open onto (see roads.js): trodden, but still grass at the edges
    if ( ( p.x > -5.0 && p.x < 95.0 && p.y > 262.0 && p.y < 318.0 ) ||
         ( p.x > 138.0 && p.x < 205.0 && p.y > -288.0 && p.y < -232.0 ) ||
         ( p.x > -178.0 && p.x < 12.0 && p.y > -318.0 && p.y < -238.0 ) ||
         ( p.x > 168.0 && p.x < 202.0 && p.y > -368.0 && p.y < -268.0 ) ||
         ( p.x > -222.0 && p.x < -158.0 && p.y > -368.0 && p.y < -242.0 ) ) track = max( track, 0.55 );
    float snow = smoothstep( 370.0, 540.0, g.z + ( rough - 0.5 ) * 190.0 ) * ( 1.0 - smoothstep( 1.0, 1.5, slope + ( fine - 0.5 ) * 0.3 ) );
    return vec4( rock * ( 1.0 - snow ), track * ( 1.0 - rock ), snow, smoothstep( 0.18, 0.62, wood + ( rough - 0.5 ) * 0.35 ) );
  }
  vec3 meadow( vec2 p ) {
    float a = lump( p * 0.013 + 3.0 ), b = lump( p * 0.06 ), c = lump( p * 0.31 );
    vec3 k = mix( vec3( 0.04, 0.052, 0.022 ), vec3( 0.075, 0.085, 0.033 ), smoothstep( 0.25, 0.85, a * 0.6 + b * 0.4 ) );
    return k * ( 0.78 + 0.42 * c );
  }`;

/** For fragments: how much sun gets past mountains and trees. */
const SHADE = `
  uniform mediump sampler2DShadow treeShade; uniform mat4 treeAt;
  uniform highp sampler2DShadow kingShade; uniform highp mat4 kingAt;
  float sunPast( vec3 at ) {
    vec4 far = texture2D( landLight, onLand( at.xz ) );
    float sun = smoothstep( 0.05, 0.95, far.r );
    vec4 q = treeAt * vec4( at, 1.0 );
    vec2 edge = abs( q.xy * 2.0 - 1.0 );
    float out_ = smoothstep( 0.84, 0.97, max( edge.x, edge.y ) );
    float near = 1.0;
    if ( out_ < 1.0 ) {
      float s = 1.1 / 2048.0;
      near = ( texture( treeShade, vec3( q.xy + vec2( -s, -0.4 * s ), q.z ) ) + texture( treeShade, vec3( q.xy + vec2( 0.4 * s, -s ), q.z ) )
        + texture( treeShade, vec3( q.xy + vec2( s, 0.4 * s ), q.z ) ) + texture( treeShade, vec3( q.xy + vec2( -0.4 * s, s ), q.z ) ) ) * 0.25;
    }
    vec3 k = ( kingAt * vec4( at, 1.0 ) ).xyz;
    if ( all( greaterThan( k, vec3( 0.002 ) ) ) && all( lessThan( k, vec3( 0.998 ) ) ) ) {
      float s = 0.75 / float( textureSize( kingShade, 0 ).x );
      sun *= ( texture( kingShade, k + vec3( -s, -0.4 * s, 0.0 ) ) + texture( kingShade, k + vec3( 0.4 * s, -s, 0.0 ) )
        + texture( kingShade, k + vec3( s, 0.4 * s, 0.0 ) ) + texture( kingShade, k + vec3( -0.4 * s, s, 0.0 ) ) ) * 0.25;
    }
    return sun * mix( near, 1.0 - far.b * SHADED, out_ );
  }`;

/** For whoever walks there: mountains and trees take the sun off him, and some of the sky. */
export function wanderer(material) {
  if (material.isMeshStandardMaterial && !material.userData.outdoor) {
    material.userData.outdoor = true;
    outdoor(material, {
      key: 'walks',
      fragment(shader) {
        shader.fragmentShader = shader.fragmentShader.replace('#include <lights_fragment_maps>', `#include <lights_fragment_maps>
          { float under = 1.0 - 0.6 * texture2D( landLight, onLand( spot.xz ) ).b; irradiance *= under; radiance *= under; }`);
      },
    });
  }
  return material;
}

/** Puts a material out on the land: `vertex` and `fragment` change its shader further. */
export function outdoor(material, { key, vertex, fragment, shaded = 0.0 } = {}) {
  const before = material.onBeforeCompile;
  const beforeKey = Object.hasOwn(material, 'customProgramCacheKey') ? material.customProgramCacheKey() : '';
  material.onBeforeCompile = (shader, renderer) => {
    before?.call(material, shader, renderer);
    Object.assign(shader.uniforms, shared);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>\n${LAND}`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n#define OUTDOORS\n#define SHADED ${shaded.toFixed(2)}\n${LAND}\n${SHADE}\nfloat outdoors;`)
      .replace(
        '#include <lights_physical_fragment>',
        `#include <lights_physical_fragment>
        vec3 spot = cameraPosition - ( vec4( vViewPosition, 0.0 ) * viewMatrix ).xyz;
        outdoors = sunPast( spot );`,
      );
    vertex?.(shader);
    fragment?.(shader);
  };
  material.customProgramCacheKey = () => `${beforeKey}outdoor-${key ?? ''}${shaded}`;
  return material;
}

// ---- loading

async function unzip(file) {
  const bytes = await (await download(BASE + file)).arrayBuffer();
  if (new Uint8Array(bytes)[0] !== 0x1f) return bytes; // the server unpacked it already
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}

/** Square pictures below each other, as layers of one texture. */
async function layers(file, renderer, { srgb, size = 1024 }) {
  const bitmap = await createImageBitmap(await download(BASE + file), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
  const count = bitmap.height / bitmap.width;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const g = canvas.getContext('2d', { willReadFrequently: true });
  const data = new Uint8Array(size * size * 4 * count);
  for (let i = 0; i < count; i++) {
    g.drawImage(bitmap, 0, i * bitmap.width, bitmap.width, bitmap.width, 0, 0, size, size);
    data.set(g.getImageData(0, 0, size, size).data, i * size * size * 4);
  }
  bitmap.close();
  const t = new THREE.DataArrayTexture(data, size, size, count);
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  t.needsUpdate = true;
  return t;
}

export async function loadLand(renderer, { touch }) {
  const picture = async (file) => {
    const t = await loadWith(new THREE.TextureLoader(), BASE + file);
    t.flipY = false;
    t.generateMipmaps = false;
    t.minFilter = THREE.LinearFilter;
    return t;
  };
  const [info, packed, plants, light, marks, colours, bumps] = await Promise.all([
    json(`${BASE}land.json`),
    unzip('height.bin'),
    unzip('plants.bin'),
    picture('light.webp'),
    picture('marks.webp'),
    layers('ground.webp', renderer, { srgb: true, size: touch ? 512 : 1024 }),
    layers('ground-n.webp', renderer, { size: touch ? 512 : 1024 }),
  ]);
  const { n, cell, low, high } = info;
  const bytes = new Uint8Array(packed);
  const heights = new Float32Array(n * n);
  // every value was stored as the difference from what its neighbours lead one to expect
  const q = new Uint16Array(n * n);
  for (let y = 0, i = 0; y < n; y++) {
    for (let x = 0; x < n; x++, i++) {
      const guess = x && y ? q[i - 1] + q[i - n] - q[i - n - 1] : x ? q[i - 1] : y ? q[i - n] : 0;
      q[i] = guess + (bytes[i] | (bytes[i + n * n] << 8));
      heights[i] = low + (q[i] / 65535) * (high - low);
    }
  }
  const map = new THREE.DataTexture(heights, n, n, THREE.RedFormat, THREE.FloatType);
  map.needsUpdate = true;
  shared.heights.value = map;
  shared.landLight.value = light;
  shared.marks.value = marks;
  shared.grid.value.set(n, cell);
  shared.lake.value = info.lake;

  const w = (f) => {
    const e = 1 - f;
    return [(e * e * e) / 6, (4 - 6 * f * f + 3 * f * f * f) / 6, (4 - 6 * e * e + 3 * e * e * e) / 6, (f * f * f) / 6];
  };
  return {
    ...info,
    plantData: new Int16Array(plants),
    colours,
    bumps,
    /** The same surface the graphics chip draws. */
    height(x, z) {
      const gx = clamp(x / cell + n / 2 - 0.5, 1, n - 3);
      const gz = clamp(z / cell + n / 2 - 0.5, 1, n - 3);
      const i = Math.floor(gx);
      const j = Math.floor(gz);
      const wx = w(gx - i);
      const wz = w(gz - j);
      let sum = 0;
      for (let b = 0; b < 4; b++) for (let a = 0; a < 4; a++) sum += heights[(j + b - 1) * n + i + a - 1] * wx[a] * wz[b];
      return sum;
    },
  };
}

// ---- the ground: square patches, smaller near the camera, that melt into the next size without a step

const PATCH = 32; // squares along a patch
const LEAST = 32; // metres
const REACH = 3; // a patch is used up to this many times its size away

export function createTerrain(scene, land, { environment }) {
  const size = land.n * land.cell;
  const at = [];
  const index = [];
  for (let z = 0; z <= PATCH; z++) for (let x = 0; x <= PATCH; x++) at.push(x, 0, z);
  for (let z = 0; z < PATCH; z++) {
    for (let x = 0; x < PATCH; x++) {
      const i = z * (PATCH + 1) + x;
      index.push(i, i + PATCH + 1, i + 1, i + 1, i + PATCH + 1, i + PATCH + 2);
    }
  }
  const geometry = new THREE.InstancedBufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(at, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(at.map((_, i) => +(i % 3 === 1)), 3));
  geometry.setIndex(index);
  const patches = new THREE.InstancedBufferAttribute(new Float32Array(1200 * 3), 3).setUsage(THREE.DynamicDrawUsage);
  geometry.setAttribute('patchAt', patches);

  const material = outdoor(new THREE.MeshStandardMaterial({ roughness: 1, envMap: environment }), {
    key: 'land', shaded: 0.72,
    vertex(shader) {
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nattribute vec3 patchAt; varying vec3 vSpot;')
        .replace(
          '#include <beginnormal_vertex>',
          `float across = patchAt.z / ${PATCH}.0;
          vec2 p = patchAt.xy + position.xz * across;
          float reach = patchAt.z * ${REACH}.0;
          float melt = smoothstep( 0.72, 0.97, distance( p, viewer.xz ) / reach );
          p -= fract( position.xz * 0.5 ) * 2.0 * across * melt;
          vec3 g = ground( p );
          vSpot = vec3( p.x, g.z, p.y );
          vec3 objectNormal = normalize( vec3( - g.x, 1.0, - g.y ) );`,
        )
        .replace('#include <begin_vertex>', 'vec3 transformed = vSpot;');
    },
    fragment(shader) {
      shader.uniforms.colours = { value: land.colours };
      shader.uniforms.bumps = { value: land.bumps };
      shader.fragmentShader = shader.fragmentShader
        .replace(
          'float outdoors;',
          `float outdoors; varying vec3 vSpot;
          uniform mediump sampler2DArray colours, bumps; uniform vec4 steps[ 9 ];
          // each layer twice, at sizes that never line up, so no pattern shows
          vec3 lay( vec2 p, float layer, float far ) {
            vec3 a = texture( colours, vec3( p, layer ) ).rgb, b = texture( colours, vec3( p.yx * 0.17 + 0.3, layer ) ).rgb;
            return mix( a, b, 0.35 + 0.5 * far );
          }
          vec3 bump( vec2 p, float layer, float far ) {
            vec3 a = texture( bumps, vec3( p, layer ) ).rgb * 2.0 - 1.0, b = texture( bumps, vec3( p.yx * 0.17 + 0.3, layer ) ).rgb * 2.0 - 1.0;
            return mix( a, vec3( b.yx, b.z ), 0.35 + 0.5 * far );
          }`,
        )
        .replace(
          '#include <map_fragment>',
          `// the yard has a floor of its own
          vec2 yard = abs( vSpot.xz );
          if ( ( max( yard.x, yard.y ) < 14.5 ) || ( yard.x < 1.9 && vSpot.z < 0.0 && vSpot.z > -17.4 ) ) discard;
          vec2 p = vSpot.xz;
          vec3 g = ground( p );
          vec4 c = cover( p, g );
          float away = length( vViewPosition );
          float far = smoothstep( 25.0, 260.0, away );
          vec3 up = normalize( vec3( - g.x, 1.0, - g.y ) );
          vec3 bent = up;

          vec3 grassy = meadow( p );
          vec3 blades = lay( p * 0.42, 0.0, far );
          float tone = dot( blades, vec3( 0.33 ) ) / 0.22;
          vec3 color = grassy * mix( clamp( tone, 0.3, 1.9 ) * 0.78, 0.92, far );
          vec3 litter = lay( p * 0.38, 1.0, far ) * vec3( 0.42, 0.38, 0.3 );
          color = mix( color, mix( litter, vec3( 0.018, 0.024, 0.012 ), 0.55 * far ), c.w );
          vec3 n = mix( bump( p * 0.42, 0.0, far ), bump( p * 0.38, 1.0, far ), c.w ) * vec3( 0.8, 0.8, 1.0 );
          float rough = 1.0;

          if ( c.y > 0.004 ) {
            vec3 path = lay( p * 0.3, 3.0, far ) * mix( vec3( 1.0 ), vec3( 0.62, 0.60, 0.56 ), 1.0 - smoothstep( 0.2, 0.9, g.z - lake ) );
            // stones first, then the grass creeps in between; on a wet road the mud wins
            float k = smoothstep( 0.35, 0.65, c.y + ( dot( path, vec3( 0.33 ) ) - 0.22 ) * 1.1 * c.y * ( 1.0 - c.y ) * 4.0 );
            color = mix( color, path * vec3( 0.38, 0.35, 0.30 ), k );
            n = mix( n, bump( p * 0.3, 3.0, far ), k );
            rough = mix( rough, 0.55, k );
          }
          if ( c.x > 0.004 ) {
            // rock from two sides, so that nothing is drawn out on cliffs
            float side = smoothstep( 0.35, 0.65, abs( up.x ) / ( abs( up.x ) + abs( up.z ) + 1e-4 ) );
            float s = 0.13;
            vec3 a = lay( vec2( vSpot.z, vSpot.y ) * s, 2.0, far ), b = lay( vec2( vSpot.x, vSpot.y ) * s, 2.0, far );
            vec3 stone = mix( b, a, side ) * 0.62;
            // layers in the rock, tilted, each its own grey
            float bed = vSpot.y * 0.035 + dot( p, vec2( 0.006, -0.0045 ) ) + lump( p * 0.012 ) * 1.8;
            stone = mix( vec3( dot( stone, vec3( 0.33 ) ) ), stone, 0.6 ) * vec3( 0.95, 0.97, 1.0 );
            stone *= ( 0.74 + 0.5 * lump( vec2( bed * 3.0, 0.5 ) ) ) * ( 0.8 + 0.4 * lump( p * 0.05 ) );
            vec3 na = bump( vec2( vSpot.z, vSpot.y ) * s, 2.0, far ), nb = bump( vec2( vSpot.x, vSpot.y ) * s, 2.0, far );
            vec3 wn = normalize( mix( vec3( nb.x, nb.y, 0.0 ), vec3( 0.0, na.y, na.x ), side ) * 0.9 + up );
            color = mix( color, stone, c.x );
            bent = normalize( mix( up, wn, c.x ) );
            n = mix( n, vec3( 0.0, 0.0, 1.0 ), c.x );
          }
          color = mix( color, lay( p * 0.21, 4.0, far ) * vec3( 0.58, 0.63, 0.70 ), c.z );
          n = mix( n, vec3( 0.0, 0.0, 1.0 ), c.z * 0.5 );
          // rain has been at the whole valley: dark wet patches wherever the ground is not bare rock
          float dampPatch = lump( p * 0.045 ) * 0.55 + lump( p * 0.27 + 9.0 ) * 0.3 + lump( p * 0.9 + 4.0 ) * 0.15;
          float dampness = smoothstep( 0.52, 0.82, dampPatch ) * ( 1.0 - c.x );
          color *= mix( 1.0, 0.62, dampness );
          rough = mix( rough, 0.62, dampness );
          // wet at the water's edge, dark under it
          float wet = ( 1.0 - smoothstep( 0.05, 0.5, g.z - lake ) ) * shore( p );
          color *= mix( 1.0, 0.42, wet );
          rough = mix( rough, 0.42, wet );
          diffuseColor.rgb = color;
          bent = normalize( bent + vec3( n.x, 0.0, - n.y ) * 0.9 * ( 1.0 - 0.6 * far ) );`,
        )
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = rough;')
        .replace('#include <normal_fragment_begin>', 'float faceDirection = 1.0;\nvec3 normal = normalize( mat3( viewMatrix ) * bent );\nvec3 nonPerturbedNormal = normal;')
        .replace(
          '#include <lights_fragment_maps>',
          `#include <lights_fragment_maps>
          vec4 open = texture2D( landLight, onLand( p ) );
          float hidden = open.g * ( 1.0 - 0.45 * open.b );
          hidden *= mix( 1.0, 0.62, ( 1.0 - c.x ) * ( 1.0 - c.y ) * ( 1.0 - c.z ) * ( 1.0 - c.w ) * ( 1.0 - far ) ); // between the blades
          for ( int i = 0; i < 9; i ++ ) {
            vec3 d = vSpot - steps[ i ].xyz;
            hidden *= 1.0 - steps[ i ].w * exp( - dot( d, d ) / ( i % 3 == 2 ? 0.22 : 0.014 ) );
          }
          irradiance *= hidden; radiance *= hidden * hidden * 0.6;`,
        );
    },
  });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.frustumCulled = false;
  mesh.receiveShadow = true;
  mesh.name = 'land';
  scene.add(mesh);

  // how high each patch reaches, to leave out what is not in view
  const spans = new Map();
  const span = (x, z, s) => {
    const key = `${x},${z},${s}`;
    if (!spans.has(key)) {
      let lowest = 1e9;
      let highest = -1e9;
      for (let a = 0; a <= 8; a++) for (let b = 0; b <= 8; b++) {
        const h = land.height(x + (s * a) / 8, z + (s * b) / 8);
        lowest = Math.min(lowest, h);
        highest = Math.max(highest, h);
      }
      const spare = s * 0.12;
      spans.set(key, [lowest - spare, highest + spare]);
    }
    return spans.get(key);
  };
  const box = new THREE.Box3();
  return {
    mesh,
    update(camera, frustum) {
      const { x: ex, z: ez } = camera.position;
      let count = 0;
      const visit = (x, z, s) => {
        const [low, high] = span(x, z, s);
        box.min.set(x, low, z);
        box.max.set(x + s, high, z + s);
        if (!frustum.intersectsBox(box)) return;
        const dx = Math.max(x - ex, ex - x - s, 0);
        const dz = Math.max(z - ez, ez - z - s, 0);
        if (s > LEAST && Math.hypot(dx, dz) < (s / 2) * REACH) {
          const h = s / 2;
          for (const [a, b] of [[0, 0], [h, 0], [0, h], [h, h]]) visit(x + a, z + b, h);
        } else if (count < 1200) patches.setXYZ(count++, x, z, s);
      };
      visit(-size / 2, -size / 2, size);
      geometry.instanceCount = count;
      patches.needsUpdate = true;
    },
  };
}

// ---- the lake

export function createLake(scene, land, { sky, gain, sunColour }) {
  const material = new THREE.ShaderMaterial({
    fog: true,
    uniforms: {
      ...THREE.UniformsUtils.clone(THREE.UniformsLib.fog),
      ...shared,
      sky: { value: sky }, gain: { value: gain }, sunColour: { value: sunColour },
    },
    vertexShader: `varying vec3 at;
      #include <common>
      #include <fog_pars_vertex>
      void main() { at = position; vec4 mvPosition = viewMatrix * vec4( position, 1.0 ); gl_Position = projectionMatrix * mvPosition;
        #include <fog_vertex>
      }`,
    fragmentShader: `varying vec3 at; uniform sampler2D sky; uniform float gain; uniform vec3 sunColour;
      #include <common>
      ${LAND}
      #include <fog_pars_fragment>
      float rough( vec2 p ) { return texelFetch( heights, ivec2( clamp( p / grid.y + grid.x * 0.5, vec2( 0.0 ), vec2( grid.x - 1.0 ) ) ), 0 ).r; }
      vec2 wave( vec2 p, float t ) {
        vec2 s = vec2( 0.0 );
        float k = 1.0, a = 0.5;
        for ( int i = 0; i < 5; i ++ ) {
          vec2 q = p * k + vec2( t * 0.31, t * 0.23 ) * sqrt( k ) * ( i % 2 == 0 ? 1.0 : -1.0 );
          float c = lump( q );
          s += vec2( lump( q + vec2( 0.12, 0.0 ) ) - c, lump( q + vec2( 0.0, 0.12 ) ) - c ) * a * k / 0.12;
          k *= 2.1; a *= 0.44; p = mat2( 0.8, 0.6, -0.6, 0.8 ) * p;
        }
        return s;
      }
      void main() {
        float deep = lake - ground( at.xz ).z;
        if ( deep < -0.05 ) discard;
        vec3 seen = at - cameraPosition;
        float d = length( seen );
        vec3 way = seen / d;
        float gust = 0.35 + 0.9 * lump( at.xz * 0.018 + time * 0.03 );
        vec2 w = wave( at.xz * 0.55, time ) * 0.052 * gust / ( 1.0 + d * 0.004 );
        vec3 n = normalize( vec3( - w.x, 1.0, - w.y ) );
        vec3 back = reflect( way, n );
        back.y = abs( back.y ) + 0.004;
        vec2 uv = vec2( 0.5 + atan( back.z, back.x ) / 6.2831853, 0.5 - asin( back.y ) / 3.14159265 );
        vec3 seenSky = textureLod( sky, uv, 0.0 ).rgb * gain;
        vec3 mirror = mix( vec3( dot( seenSky, vec3( 0.299, 0.587, 0.114 ) ) ), seenSky, 0.16 ) * vec3( 0.72, 0.76, 0.82 );
        // walks along the reflected ray until a wood or a mountain is in the way
        float t = 6.0;
        for ( int i = 0; i < 44; i ++ ) {
          vec3 q = at + back * t;
          vec4 l = texture2D( landLight, onLand( q.xz ) );
          float h = rough( q.xz ) + l.b * 11.0;
          if ( q.y < h ) {
            vec3 g = ground( q.xz );
            vec4 c = cover( q.xz, g );
            vec3 k = mix( meadow( q.xz ), vec3( 0.03, 0.045, 0.016 ), smoothstep( 0.1, 0.5, l.b ) );
            k = mix( mix( k, vec3( 0.2, 0.19, 0.17 ), c.x ), vec3( 0.75 ), c.z );
            float face = max( 0.0, dot( normalize( vec3( - g.x, 1.0, - g.y ) ), normalize( vec3( -0.52, 0.72, 0.47 ) ) ) );
            mirror = throughAir( k * ( sunColour * face * l.r * 0.3183 + vec3( 0.36, 0.45, 0.6 ) * l.g ), back * t, at );
            break;
          }
          t = t * 1.11 + 2.5;
          if ( q.y > 1000.0 ) break;
        }
        float fresnel = 0.02 + 0.98 * pow( 1.0 - max( 0.0, dot( - way, n ) ), 5.0 );
        vec4 here = texture2D( landLight, onLand( at.xz ) );
        vec3 bed = texture2D( landLight, onLand( at.xz ) ).g * ( vec3( 0.045, 0.075, 0.06 ) + vec3( 0.16, 0.13, 0.08 ) * exp( - deep * 1.6 ) );
        vec3 color = mix( bed * ( 0.5 + here.r ), mirror, fresnel );
        vec3 h = normalize( normalize( vec3( -0.52, 0.72, 0.47 ) ) - way );
        color += sunColour * here.r * pow( max( 0.0, dot( h, n ) ), 900.0 ) * 3.0 * fresnel;
        gl_FragColor = vec4( throughAir( color, seen, cameraPosition ), smoothstep( -0.05, 0.35, deep ) );
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
    transparent: true,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(760, 760).rotateX(-Math.PI / 2).translate(330, land.lake, 470), material);
  mesh.name = 'lake';
  scene.add(mesh);
  return mesh;
}
