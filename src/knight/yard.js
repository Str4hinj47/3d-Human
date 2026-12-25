import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { banner } from './heraldry.js';
import { shared } from './land.js';
import { json, loadWith } from '../download.js';

// The castle yard. tools/castle builds it and bakes the light of the sky and what the sun throws back;
// the sun's own beam is drawn live. Metres; the gate is at -z and stands open to the land (land.js).

const BASE = `${import.meta.env.BASE_URL}castle/`;
export const SUN = new THREE.Vector3(-0.52, 0.72, 0.47).normalize();
const FILL = 0.76; // overcast: the baked sun and sky are both turned down
const EDGE = 13.5; // the walls from inside
const OUTER = 17.4; // and from outside
const GATE = 1.55; // half the way through
const FIRES = [new THREE.Vector3(-8.4, 0.35, -8.6), new THREE.Vector3(8.6, 0.35, -8.4)];
const FEET = 15;

// Light 0 is the sun with a shadow map of the castle, drawn once. Light 1 only carries a second map for that
// same sun: the fighters, drawn every frame.
const shadow = (i) =>
  `getShadow( directionalShadowMap[ ${i} ], directionalLightShadows[ ${i} ].shadowMapSize, directionalLightShadows[ ${i} ].shadowIntensity, directionalLightShadows[ ${i} ].shadowBias, directionalLightShadows[ ${i} ].shadowRadius, vDirectionalShadowCoord[ ${i} ] )`;
THREE.ShaderChunk.lights_fragment_begin = THREE.ShaderChunk.lights_fragment_begin.replace(
  /(getDirectionalLightInfo\( directionalLight, directLight \);[\s\S]*?#endif)/,
  `$1
  #if defined( USE_SHADOWMAP ) && ( NUM_DIR_LIGHT_SHADOWS > 1 ) && ( UNROLLED_LOOP_INDEX == 0 )
    directLight.color *= receiveShadow ? ${shadow(1)} : 1.0;
  #endif`,
);

const mirror = { mirror: { value: null }, mirrorAt: { value: new THREE.Matrix4() }, mirrored: { value: 0 } };
const feet = { value: Array.from({ length: FEET }, () => new THREE.Vector4(0, -9, 0, 0)) };

function baked(m, light, scale, ground) {
  if (light) {
    m.lightMap = light;
    m.lightMapIntensity = Math.PI * scale * FILL;
  }
  m.envMapIntensity = 0.7;
  m.onBeforeCompile = (shader) => {
    shader.uniforms.feet = feet;
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <lights_fragment_maps>',
      `#include <lights_fragment_maps>
      #ifdef USE_LIGHTMAP
        float lit = clamp( dot( lightMapIrradiance, vec3( 0.33 ) ) * 0.35, 0.05, 1.0 );
        radiance *= lit; // corners that get little light have little to reflect
        irradiance -= getIBLIrradiance( geometryNormal ); // the baked light has the sky in it
      #endif`,
    );
    if (!ground) return;
    Object.assign(shader.uniforms, mirror);
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
        uniform vec4 feet[ ${FEET} ];
        uniform sampler2D mirror; uniform mat4 mirrorAt; uniform float mirrored;
        float hash21( vec2 p ) { p = fract( p * vec2( 123.34, 345.45 ) ); p += dot( p, p + 34.345 ); return fract( p.x * p.y ); }
        float lump( vec2 p ) {
          vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f );
          return mix( mix( hash21( i ), hash21( i + vec2( 1, 0 ) ), f.x ), mix( hash21( i + vec2( 0, 1 ) ), hash21( i + 1.0 ), f.x ), f.y );
        }`,
      )
      .replace(
        '#include <map_fragment>',
        `#include <map_fragment>
        vec3 floorAt = ( ( vec4( - vViewPosition, 1.0 ) - viewMatrix[ 3 ] ) * viewMatrix ).xyz;
        // trodden earth over the stones, in patches, thicker along the walls
        float patchy = lump( floorAt.xz * 0.42 ) * 0.55 + lump( floorAt.xz * 1.3 + 7.0 ) * 0.3 + lump( floorAt.xz * 5.0 ) * 0.15;
        float rim = smoothstep( 8.5, 14.5, max( abs( floorAt.x ), abs( floorAt.z ) ) );
        float stoneTone = dot( diffuseColor.rgb, vec3( 0.33 ) );
        diffuseColor.rgb = mix( vec3( stoneTone ), diffuseColor.rgb, 0.55 ) * vec3( 0.86, 0.85, 0.80 ) * ( 0.62 + 0.5 * lump( floorAt.xz * 0.23 + 3.0 ) );
        float earth = smoothstep( 0.44, 0.66, patchy + rim * 0.3 - ( stoneTone - 0.2 ) * 0.7 );
        vec3 soil = vec3( 0.155, 0.118, 0.078 ) * ( 0.72 + 0.6 * lump( floorAt.xz * 22.0 ) ) * ( 0.8 + stoneTone );
        diffuseColor.rgb = mix( diffuseColor.rgb, soil, earth * 0.88 );
        // rain left in the hollows: water where they are deep, damp stone round it, the tops of stones dry first
        float hollow = lump( floorAt.xz * 0.31 + vec2( 11.3, 4.1 ) ) * 0.72 + lump( floorAt.xz * 0.95 + 2.7 ) * 0.28 + ( 0.25 - stoneTone ) * 0.16;
        float damp = smoothstep( 0.50, 0.66, hollow );
        float water = smoothstep( 0.655, 0.685, hollow );
        diffuseColor.rgb *= mix( 1.0, 0.5, damp ) * mix( 1.0, 0.62, water );`,
      )
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix( roughnessFactor, 0.97, earth );\nroughnessFactor = mix( mix( roughnessFactor, 0.36, damp * 0.8 ), 0.04, water );')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize( mix( normal, nonPerturbedNormal, max( earth * 0.6, water * 0.97 ) ) );')
      .replace(
        '#include <lights_fragment_maps>',
        `#include <lights_fragment_maps>
        for ( int i = 0; i < ${FEET}; i ++ ) {
          vec3 d = floorAt - feet[ i ].xyz;
          irradiance *= 1.0 - feet[ i ].w * exp( - dot( d, d ) / ( i % 3 == 2 ? 0.22 : 0.014 ) );
        }
        if ( mirrored > 0.5 && damp > 0.0 ) {
          vec4 there = mirrorAt * vec4( floorAt, 1.0 );
          vec2 bend = ( inverseTransformDirection( normal, viewMatrix ).xz ) * mix( 0.12, 0.35, 1.0 - water );
          vec3 seen = min( texture2D( mirror, there.xy / there.w + bend ).rgb, vec3( 12.0 ) );
          radiance = mix( radiance, seen, water );
        }`,
      );
  };
  m.customProgramCacheKey = () => `yard-${ground}`;
  return m;
}

const keeps = [{ x: 37.5, z: -5, r: 14.4 }, { x: 43, z: 14, r: 12 }];
const colliders = [
  ...[[1, 1], [-1, 1], [1, -1], [-1, -1]].map(([x, z]) => ({ x: 16.6 * x, z: 16.6 * z, r: 8.2 })),
  ...FIRES.map((f) => ({ x: f.x, z: f.z, r: 1.15 })),
  { x: -12.4, z: 3.2, r: 1.45 },
  { x: 12.4, z: -3.2, r: 1.45 },
  ...keeps,
];

export async function buildYard(scene, renderer, { shadowSize, onProgress, banners }) {
  const textures = new THREE.TextureLoader();
  const texture = async (file) => {
    const t = await loadWith(textures, BASE + file);
    t.colorSpace = THREE.SRGBColorSpace;
    t.flipY = false;
    return t;
  };
  const [gltf, probe, info, shellLight, propLight, view, grass] = await Promise.all([
    loadWith(new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), BASE + 'yard.scene', (e) => onProgress?.(Math.min(1, e.loaded / 8e6))),
    loadWith(new HDRLoader(), BASE + 'probe.hdr'),
    json(BASE + 'light.json'),
    texture('shell.webp'),
    texture('props.webp'),
    texture('outside.webp'),
    loadWith(textures, BASE + 'grass.webp'),
  ]);
  probe.mapping = THREE.EquirectangularReflectionMapping;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const within = pmrem.fromEquirectangular(probe).texture; // what surrounds a man in the yard
  scene.environmentIntensity = FILL;
  probe.dispose();
  const time = { value: 0 };

  // the sky, the same way round as Blender drew it, but covered over: grey cloud where the sun was
  const dome = new THREE.Mesh(
    new THREE.SphereGeometry(300, 32, 16),
    new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      depthTest: false,
      uniforms: { view: { value: view }, gain: { value: info.outside }, earth: { value: true }, time },
      vertexShader: 'varying vec3 way; void main() { way = position; gl_Position = projectionMatrix * vec4( mat3( viewMatrix ) * position, 1.0 ); }',
      fragmentShader: `uniform sampler2D view; uniform float gain, time; uniform bool earth; varying vec3 way;
        float hash( vec2 p ) { p = fract( p * vec2( 123.34, 345.45 ) ); p += dot( p, p + 34.345 ); return fract( p.x * p.y ); }
        float noise( vec2 p ) { vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f );
          return mix( mix( hash( i ), hash( i + vec2( 1, 0 ) ), f.x ), mix( hash( i + vec2( 0, 1 ) ), hash( i + 1.0 ), f.x ), f.y ); }
        float fbm( vec2 p ) { return noise( p ) * 0.55 + noise( p * 2.13 ) * 0.3 + noise( p * 4.7 ) * 0.15; }
        void main() {
          vec3 d = normalize( way );
          if ( earth && d.y < 0.0 ) { gl_FragColor = vec4( 0.085, 0.082, 0.068, 1.0 ); return; } // wet earth throws little back up
          vec2 at = vec2( 0.5 + atan( d.z, d.x ) / 6.2831853, 0.5 - asin( d.y ) / 3.14159265 );
          vec2 dx = dFdx( at ), dy = dFdy( at );
          dx.x -= floor( dx.x + 0.5 ); dy.x -= floor( dy.x + 0.5 ); // no seam where the ends meet
          vec3 seen = textureGrad( view, at, dx, dy ).rgb;
          float lum = clamp( dot( seen, vec3( 0.299, 0.587, 0.114 ) ), 0.0, 1.0 );
          vec2 cp = d.xz / ( abs( d.y ) + 0.28 );
          float cloud = smoothstep( 0.3, 0.78, fbm( cp * 2.1 + vec2( time * 0.018, time * 0.007 ) ) );
          vec3 overcast = mix( vec3( 0.105, 0.11, 0.115 ), vec3( 0.26, 0.27, 0.28 ), cloud );
          overcast *= 0.74 + 0.32 * lum;
          float sunward = pow( max( dot( d, normalize( vec3( -0.52, 0.72, 0.47 ) ) ), 0.0 ), 5.0 );
          overcast += sunward * vec3( 0.04, 0.045, 0.05 ); // a smudge where the sun hides
          overcast = mix( vec3( 0.124, 0.132, 0.142 ), overcast, smoothstep( -0.02, 0.3, d.y ) );
          gl_FragColor = vec4( overcast * gain, 1.0 );
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }),
  );
  view.wrapS = THREE.RepeatWrapping;
  dome.frustumCulled = false;
  dome.renderOrder = -10;
  const open = pmrem.fromScene(new THREE.Scene().add(dome), 0, 1, 1000).texture; // and out on the land
  pmrem.dispose();
  dome.material.uniforms.earth.value = false;
  scene.add(dome);

  for (const t of [shellLight, propLight]) {
    t.channel = 1;
    t.generateMipmaps = false;
    t.minFilter = THREE.LinearFilter;
  }
  const castle = new THREE.Box3();
  const walls = [];
  const ray = new THREE.Raycaster();
  const way_ = new THREE.Box3();
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    // the outer walls' parts are still called after the shell they were cut from: the parent decides
    const owner = o.parent?.name === 'outer' ? 'outer' : /shell|props|leaf/.exec(`${o.name} ${o.parent?.name}`)[0];
    o.castShadow = true;
    castle.expandByObject(o);
    walls.push(o);
    o.receiveShadow = true;
    o.material.shadowSide = THREE.DoubleSide;
    const ground = /ground/.test(o.material.name);
    o.material = o.material.clone(); // walls and plinths share a stone but not a light map
    if (owner === 'outer') Object.assign(o.material, { envMap: open, envMapIntensity: FILL });
    else {
      baked(o.material, ...(owner === 'shell' ? [shellLight, info.shell] : [propLight, info.props]), ground);
      Object.assign(o.material, { envMap: within, envMapIntensity: FILL });
    }
    for (const map of [o.material.map, o.material.normalMap, o.material.roughnessMap]) if (map) map.anisotropy = 8;
  });
  scene.add(gltf.scene);
  // the gate stands open
  for (const [name, hinge, way] of [['leaf_left', -1.904, -1], ['leaf_right', 1.824, 1]]) {
    const leaf = gltf.scene.getObjectByName(name);
    const pivot = new THREE.Group();
    pivot.position.set(hinge, 0, -14.7);
    leaf.parent.add(pivot);
    pivot.add(leaf);
    leaf.position.sub(pivot.position);
    pivot.rotation.y = way * 1.5;
  }
  gltf.scene.updateMatrixWorld(true);
  grow(scene, grass);

  const sun = new THREE.DirectionalLight(new THREE.Color(0.70, 0.76, 0.84), 4.6); // behind cloud: cold and weak
  sun.position.copy(SUN).multiplyScalar(60);
  sun.castShadow = true;
  sun.shadow.mapSize.setScalar(shadowSize);
  {
    // just large enough for the castle and what it shades close by
    const middle = castle.getCenter(new THREE.Vector3()).setY(6);
    sun.target.position.copy(middle);
    sun.position.copy(SUN).multiplyScalar(90).add(middle);
    const eye = new THREE.Object3D();
    eye.matrixWorld.lookAt(sun.position, middle, eye.up).setPosition(sun.position);
    const reach = castle.clone().applyMatrix4(eye.matrixWorld.invert());
    Object.assign(sun.shadow.camera, { left: reach.min.x, right: reach.max.x, top: reach.max.y, bottom: reach.min.y, near: 5, far: 200 });
  }
  sun.shadow.bias = -0.0006;
  sun.shadow.normalBias = 0.03;
  sun.shadow.radius = 3.2; // PCF softness (PCFSoftShadowMap is gone in new three; radius is the softness now)
  sun.shadow.intensity = 0.92; // never pitch black: the sky fills a real shadow
  sun.shadow.autoUpdate = false;
  const near = new THREE.DirectionalLight('#ffffff', 0);
  near.castShadow = true;
  near.shadow.mapSize.setScalar(2048);
  Object.assign(near.shadow.camera, { near: 2, far: 40 });
  near.shadow.bias = -0.0006;
  near.shadow.normalBias = 0.012;
  near.shadow.radius = 3.5;
  near.shadow.intensity = 0.9;
  scene.add(sun, sun.target, near, near.target);

  let ground;
  gltf.scene.traverse((o) => o.isMesh && /ground/.test(o.material.name) && (ground = o));
  const flames = FIRES.map((at) => fire(scene, at, time));
  banners.forEach((look, i) => {
    const side = i % 2 ? 1 : -1;
    hang(scene, look, new THREE.Vector3(side * (3.75 + Math.floor(i / 2) * 2.7), 6.4, -13.35), time);
  });

  return {
    time,
    fires: FIRES,
    sky: view,
    gain: info.outside * 0.32,
    environment: open,
    sun,
    ground,
    /** Gives the puddles a mirror (see post.js), or takes it away: they then show the baked surroundings. */
    setMirror(m) {
      mirror.mirrored.value = m ? 1 : 0;
      mirror.mirror.value = m?.texture ?? null;
      if (m) mirror.mirrorAt.value = m.matrix;
    },
    /** Draws the castle's own shadow; call before anyone is in it. */
    bakeShadow(camera) {
      sun.shadow.needsUpdate = true;
      renderer.render(scene, camera);
      scene.traverse((o) => o.isMesh && (o.castShadow = false));
    },
    /** Is this spot within the walls? */
    within: (p) => Math.max(Math.abs(p.x), Math.abs(p.z)) < 15.5,
    update(dt, all, camera) {
      scene.environment = this.within(all[0].position) ? within : open;
      const fighters = all.filter((f) => f === all[0] || Math.hypot(f.position.x - all[0].position.x, f.position.z - all[0].position.z) < 18);
      // the fighters' own shadow map covers just the men
      const xs = fighters.map((f) => f.position.x);
      const zs = fighters.map((f) => f.position.z);
      const middle = { x: (Math.min(...xs) + Math.max(...xs)) / 2, z: (Math.min(...zs) + Math.max(...zs)) / 2 };
      const half = Math.max(3, Math.hypot(Math.max(...xs) - middle.x, Math.max(...zs) - middle.z) + 1.9);
      Object.assign(near.shadow.camera, { left: -half, right: half, top: half, bottom: -half });
      near.shadow.camera.updateProjectionMatrix();
      time.value += dt;
      for (const f of flames) f.rotation.y = Math.atan2(camera.position.x - f.position.x, camera.position.z - f.position.z);
      near.target.position.set(middle.x, fighters.reduce((s, f) => s + f.position.y, 0) / fighters.length + 0.9, middle.z);
      near.position.copy(SUN).multiplyScalar(18).add(near.target.position);
      shared.steps.value = feet.value;
      for (let i = 0; i < FEET / 3; i++) {
        const who = fighters[i];
        for (let k = 0; k < 3; k++) {
          const f = feet.value[i * 3 + k];
          if (!who) {
            f.set(0, -99, 0, 0);
            continue;
          }
          if (k < 2) {
            who.feet[k].getWorldPosition(_v);
            f.set(_v.x, 0, _v.z, 0.72 * THREE.MathUtils.clamp(1 - (_v.y - who.position.y - 0.06) / 0.16, 0, 1));
          } else {
            who.hips.getWorldPosition(_v);
            f.set(_v.x, 0, _v.z, 0.5 * THREE.MathUtils.clamp(1.5 - _v.y + who.position.y, 0.4, 1));
          }
          f.y = who.position.y;
        }
      }
    },
    /** Where the straight way from `from` to `to` runs into the castle: { point, kind }, or null. */
    solid(from, to) {
      if (!castle.intersectsBox(way_.setFromPoints([from, to]))) return null;
      ray.set(from, _v.subVectors(to, from).normalize());
      ray.far = from.distanceTo(to);
      const hit = ray.intersectObjects(walls, false)[0];
      return hit ? { point: hit.point, kind: /door/.test(hit.object.material.name) ? 'wood' : /ground/.test(hit.object.material.name) ? 'earth' : 'stone' } : null;
    },
    /** Pushes a circle at `p` out of everything solid. */
    collide(p, radius) {
      for (const c of colliders) {
        const dx = p.x - c.x;
        const dz = p.z - c.z;
        const d = Math.hypot(dx, dz);
        if (d < c.r + radius && d > 1e-5) {
          p.x = c.x + (dx / d) * (c.r + radius);
          p.z = c.z + (dz / d) * (c.r + radius);
        }
      }
      const ax = Math.abs(p.x);
      const az = Math.abs(p.z);
      if (Math.max(ax, az) > OUTER + radius) return;
      const { clamp } = THREE.MathUtils;
      if (p.z < radius - EDGE && ax < GATE + 0.35) p.x = clamp(p.x, radius - GATE, GATE - radius); // under the gate
      else if (Math.max(ax, az) < (EDGE + OUTER) / 2) {
        p.x = clamp(p.x, radius - EDGE, EDGE - radius);
        p.z = clamp(p.z, radius - EDGE, EDGE - radius);
      } else if (ax > az) p.x = Math.sign(p.x) * (OUTER + radius);
      else p.z = Math.sign(p.z) * (OUTER + radius);
    },
  };
}

const _v = new THREE.Vector3();

/** A banner on a pole of its own, for a knight who waits out on the land. */
export function standard(scene, look, at, time) {
  const wood = new THREE.MeshStandardMaterial({ color: '#4a3220', roughness: 0.9 });
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.055, 5.6, 10).translate(0, 2.6, 0), wood);
  pole.position.copy(at);
  hang(scene, look, at.clone().add(new THREE.Vector3(0.68, 5.2, 0)), time, { w: 1.1, h: 2.6, arms: false });
  scene.add(pole);
}

/** Tufts along the foot of the walls, where nobody treads. */
function grow(scene, map) {
  let seed = 5;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const spots = [];
  for (let i = 0; i < 3000 && spots.length < 420; i++) {
    const along = (random() * 2 - 1) * 13.8;
    const off = 13.9 - random() ** 2.4 * 1.5;
    const [x, z] = [[along, off], [along, -off], [off, along], [-off, along]][i % 4];
    if (Math.abs(x) < 2.4 && z < 0) continue; // the way in
    if (Math.sin(along * 1.7) + Math.sin(along * 0.63 + i % 4) < -0.2) continue; // in patches
    if (Math.min(...[1, -1].flatMap((a) => [1, -1].map((b) => Math.hypot(x - 16.6 * a, z - 16.6 * b)))) < 7.95) continue; // towers
    spots.push([x, z]);
  }
  for (let i = 0; i < 260; i++) {
    // round the feet of the towers
    const r = 8.0 + random() ** 2 * 0.7;
    const [sx, sz] = [[1, 1], [-1, 1], [-1, -1], [1, -1]][i % 4];
    const way = Math.atan2(-sz, -sx) + (random() - 0.5) * 1.5;
    if (Math.sin(way * 9) > -0.4) spots.push([16.6 * sx + Math.cos(way) * r, 16.6 * sz + Math.sin(way) * r]);
  }
  // three crossed cards each, lit like the ground they stand on
  const at = [];
  const uv = [];
  const normal = [];
  const index = [];
  for (const [x, z] of spots) {
    const turn = random() * 3.14;
    const w = 0.24 + random() * 0.3;
    const h = w * (0.7 + random() * 0.5);
    const cell = Math.floor(random() * 5);
    for (let k = 0; k < 3; k++) {
      const a = turn + (k * Math.PI) / 3;
      const n = at.length / 3;
      for (const [s, t] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) {
        at.push(x + Math.cos(a) * s * w, t * h - 0.015, z + Math.sin(a) * s * w);
        uv.push((cell + 0.5 + s * 0.49) / 5, t * 0.98 + 0.01);
        normal.push(0, 1, 0);
      }
      index.push(n, n + 1, n + 2, n, n + 2, n + 3);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(at, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normal, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geometry.setIndex(index);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 4;
  const material = new THREE.MeshStandardMaterial({ map, alphaTest: 0.42, roughness: 1, side: THREE.DoubleSide, color: '#c9b277', envMapIntensity: 0.28 });
  // both faces of a card take the light from above
  material.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nnormal = normalize( vNormal );');
  };
  const mesh = new THREE.Mesh(geometry, material);
  mesh.receiveShadow = true;
  scene.add(mesh);
}

const NOISE = `
  float hash( vec2 p ) { p = fract( p * vec2( 123.34, 345.45 ) ); p += dot( p, p + 34.345 ); return fract( p.x * p.y ); }
  float noise( vec2 p ) { vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f );
    return mix( mix( hash( i ), hash( i + vec2( 1, 0 ) ), f.x ), mix( hash( i + vec2( 0, 1 ) ), hash( i + 1.0 ), f.x ), f.y ); }`;

export function fire(scene, at, time, { glow: lit = true, size = 1 } = {}) {
  const flame = new THREE.Mesh(
    new THREE.PlaneGeometry(1.7, 2.1).translate(0, 0.95, 0),
    new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide, // the billboard's turn decides the winding
      blending: THREE.AdditiveBlending,
      uniforms: { time, uSize: { value: size } },
      // cylindrical billboard: the flame turns to face whoever looks at it (mirror included), staying upright
      vertexShader: `uniform float uSize; varying vec2 at;
        void main() {
          at = uv;
          vec3 anchor = ( modelMatrix * vec4( 0.0, 0.0, 0.0, 1.0 ) ).xyz;
          vec3 toCam = cameraPosition - anchor; toCam.y = 0.0;
          vec3 right = dot( toCam.xz, toCam.xz ) > 0.001 ? normalize( vec3( - toCam.z, 0.0, toCam.x ) ) : vec3( 1.0, 0.0, 0.0 );
          vec3 wp = anchor + right * position.x * uSize + vec3( 0.0, position.y * uSize, 0.0 );
          gl_Position = projectionMatrix * viewMatrix * vec4( wp, 1.0 );
        }`,
      fragmentShader: `uniform float time; varying vec2 at; ${NOISE}
        void main() {
          vec2 p = vec2( at.x * 2.0 - 1.0, at.y );
          float t = time * 1.9;
          p.x += ( noise( vec2( p.x * 2.0, p.y * 3.0 - t * 1.4 ) ) - 0.5 ) * 0.7 * p.y;
          float n = noise( vec2( p.x * 4.0, p.y * 3.4 - t * 2.1 ) ) * 0.6 + noise( vec2( p.x * 9.0, p.y * 7.0 - t * 3.6 ) ) * 0.4;
          float shape = 1.0 - smoothstep( 0.0, 0.62 * ( 1.0 - p.y * 0.8 ), abs( p.x ) );
          float heat = clamp( shape * ( 1.25 - p.y * 1.25 ) - ( 1.0 - n ) * ( 0.32 + p.y * 0.85 ), 0.0, 1.0 ) * smoothstep( 0.0, 0.1, at.y );
          vec3 color = mix( vec3( 1.0, 0.16, 0.02 ), vec3( 1.0, 0.72, 0.28 ), smoothstep( 0.1, 0.6, heat ) );
          gl_FragColor = vec4( color * heat * 4.2, 1.0 );
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }),
  );
  flame.position.copy(at);
  flame.renderOrder = 5;
  scene.add(flame);
  if (lit) {
    const glow = new THREE.PointLight('#ff8a3c', 14, 5, 2);
    glow.position.copy(at).y += 0.8;
    scene.add(glow);
  }
  return flame;
}

/** `turn`: which way it faces, in radians. */
export function hang(scene, look, at, time, { w = 1.5, h = 4, arms: held = true, turn = 0 } = {}) {
  const group = new THREE.Group();
  group.position.copy(at);
  group.rotation.y = turn;
  const geometry = new THREE.PlaneGeometry(w, h, 10, 24).translate(0, -h / 2, 0);
  geometry.attributes.uv.array.forEach((v, i, a) => i % 2 && (a[i] = 1 - v)); // v runs down
  const material = new THREE.MeshStandardMaterial({ map: banner(look), side: THREE.DoubleSide, roughness: 0.95 });
  const wave = (shader) => {
    shader.uniforms.time = time;
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nuniform float time;').replace(
      '#include <beginnormal_vertex>',
      `float fall = uv.y;
      float swing = time * 1.3 + position.x * 1.6 + modelMatrix[ 3 ].x * 1.7;
      float bend = sin( swing + uv.y * 5.0 ) * 0.09 * fall + sin( swing * 0.53 + 1.0 ) * 0.14 * fall * fall + sin( position.x * 9.0 ) * 0.025;
      vec3 objectNormal = normalize( vec3( - cos( swing + uv.y * 5.0 ) * 0.15 * fall - cos( position.x * 9.0 ) * 0.22, cos( swing + uv.y * 5.0 ) * 0.11, 1.0 ) );`,
    ).replace('#include <begin_vertex>', 'vec3 transformed = position + vec3( 0.0, 0.0, bend + 0.1 * fall );');
  };
  material.onBeforeCompile = wave;
  material.customProgramCacheKey = () => 'banner';
  const cloth = new THREE.Mesh(geometry, material);
  cloth.castShadow = cloth.receiveShadow = true;
  const wood = new THREE.MeshStandardMaterial({ color: '#4a3220', roughness: 0.9 });
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, w + 0.36, 10).rotateZ(Math.PI / 2), wood);
  const arms = [-0.6, 0.6].map((x) => {
    const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 1.2, 8).rotateX(Math.PI / 2), wood);
    arm.position.set(x, 0.03, -0.55);
    return arm;
  });
  if (!held) arms.length = 0;
  for (const o of [pole, ...arms]) o.castShadow = o.receiveShadow = true;
  group.add(cloth, pole, ...arms);
  scene.add(group);
  return group;
}
