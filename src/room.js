import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

// The loft. tools/room builds it and bakes the light that bounces around in it; the sun's
// direct beam and everything the person does to the light are drawn live. Metres, windows at -x.

const HALF = new THREE.Vector3(7, 5, 11);
const SUN = new THREE.Vector3(-0.86, 0.34, 0.4).normalize();
const SKY = new THREE.Vector3(-0.8, 0.62, 0.3).normalize(); // where most of the window light comes from
const PROBE = new THREE.Vector3(-1.2, 1.5, 0); // where the surroundings were captured
const FILL = 1.7; // a camera would lift the shade like this; the sun is dimmed to match
const BASE = `${import.meta.env.BASE_URL}room/`;

// Three lights: 0 the sun, whose shadow map holds the room and is drawn once; 1 carries a close-fitting
// map of the person for that same sun; 2 the soft light of the windows on the person. The room has the
// window light baked in, so there light 2 only takes some of it away in the person's shadow.
const shadow = (i) =>
  `getShadow( directionalShadowMap[ ${i} ], directionalLightShadows[ ${i} ].shadowMapSize, directionalLightShadows[ ${i} ].shadowIntensity, directionalLightShadows[ ${i} ].shadowBias, directionalLightShadows[ ${i} ].shadowRadius, vDirectionalShadowCoord[ ${i} ] )`;
THREE.ShaderChunk.lights_fragment_begin = THREE.ShaderChunk.lights_fragment_begin
  .replace('IncidentLight directLight;', 'IncidentLight directLight;\nfloat skyShade = 1.0;')
  .replace(
    /(getDirectionalLightInfo\( directionalLight, directLight \);[\s\S]*?#endif)/,
    `$1
    #if defined( USE_SHADOWMAP ) && ( NUM_DIR_LIGHT_SHADOWS > 2 )
      #if UNROLLED_LOOP_INDEX == 0
        #ifdef HAIR
          directLight.color *= receiveShadow ? mix( 0.4, 1.0, ${shadow(1)} ) : 1.0; // light gets through hair
        #else
          directLight.color *= receiveShadow ? ${shadow(1)} : 1.0;
        #endif
      #endif
      #if UNROLLED_LOOP_INDEX == 2
        skyShade = receiveShadow ? ${shadow(2)} : 1.0;
        #ifdef ROOM
          directLight.color = vec3( 0.0 );
        #endif
      #endif
    #endif`,
  );
// what faces away from the windows, or lies in the shade of an arm, sees less of the room too
THREE.ShaderChunk.lights_fragment_maps = THREE.ShaderChunk.lights_fragment_maps.replace(
  'irradiance += getIBLIrradiance( geometryNormal );',
  `#ifndef ROOM
    irradiance += getIBLIrradiance( geometryNormal ) * mix( 0.62, 1.0, skyShade )
    #ifdef HAIR
      * 1.4
    #endif
    ;
  #elif ! defined( USE_LIGHTMAP )
    irradiance += getIBLIrradiance( geometryNormal ) * 0.8;
  #endif`,
);

const feet = { value: [new THREE.Vector4(0, -9, 0, 0), new THREE.Vector4(0, -9, 0, 0), new THREE.Vector4(0, -9, 0, 0)] };

/** Baked light, reflections that line up with the walls, and dark contact under the feet. */
function roomMaterial(m, light, scale) {
  m.defines = { ...m.defines, ROOM: '' };
  if (light) {
    m.lightMap = light;
    m.lightMapIntensity = Math.PI * scale * FILL;
  }
  m.onBeforeCompile = (shader) => {
    shader.uniforms.feet = feet;
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform vec4 feet[ 3 ];')
      .replace(
        '#include <envmap_physical_pars_fragment>',
        THREE.ShaderChunk.envmap_physical_pars_fragment.replace(
          'vec4 envMapColor = textureLod( envMap, envMapRotation * reflectVec, roughnessToMip( roughness ) );',
          `vec3 at = ( ( vec4( - vViewPosition, 1.0 ) - viewMatrix[ 3 ] ) * viewMatrix ).xyz;
          vec3 far = max( ( vec3( ${HALF.x}.0, ${HALF.y}.0, ${HALF.z}.0 ) - at ) / reflectVec, ( vec3( -${HALF.x}.0, 0.0, -${HALF.z}.0 ) - at ) / reflectVec );
          reflectVec = normalize( at + reflectVec * max( 0.01, min( far.x, min( far.y, far.z ) ) ) - vec3( ${PROBE.x}, ${PROBE.y}, 0.0 ) );
          vec4 envMapColor = textureLod( envMap, envMapRotation * reflectVec, roughnessToMip( roughness ) );`,
        ),
      )
      .replace(
        '#include <lights_fragment_maps>',
        `#include <lights_fragment_maps>
        vec3 ground = ( ( vec4( - vViewPosition, 1.0 ) - viewMatrix[ 3 ] ) * viewMatrix ).xyz;
        float contact = 1.0;
        for ( int i = 0; i < 3; i ++ ) {
          vec3 d = ground - feet[ i ].xyz;
          contact *= 1.0 - feet[ i ].w * exp( - dot( d, d ) / ( i == 2 ? 0.16 : 0.012 ) );
        }
        irradiance *= mix( 0.5, 1.0, skyShade ) * contact;
        #ifdef USE_LIGHTMAP
          // corners that get little light have little to reflect
          radiance *= contact * clamp( dot( lightMapIrradiance, vec3( 0.33 ) ) * 0.9, 0.12, 1.0 );
        #endif`,
      );
  };
  m.customProgramCacheKey = () => 'room';
  return m;
}

const colliders = [
  ...[-6.3, 0, 6.3].map((z) => ({ x: 3.6, z, hx: 0.12, hz: 0.12 })),
  { x: 5, z: -5.3, hx: 0.24, hz: 0.24 },
  { x: -3, z: -8.8, hx: 1.08, hz: 0.48 },
  { x: -3, z: -7.2, r: 0.5 },
  { x: -1.35, z: -7.05, r: 0.55 },
  { x: 1.7, z: -10.7, hx: 1.25, hz: 0.4 },
  { x: 6.2, z: -1.8, r: 0.28 },
  { x: 5.9, z: 4.5, hx: 0.38, hz: 0.48 },
  { x: -6.1, z: -9.9, r: 0.42 },
  { x: 0, z: -10.35, r: 0.4 },
  { x: 6.1, z: -9.8, r: 0.45 },
  { x: -6.35, z: 0.05, r: 0.36 },
  { x: -6.2, z: 8.4, r: 0.4 },
];

export async function buildRoom(scene, renderer, { shadowSize, onProgress }) {
  const parts = {};
  const progress = (key, whole) => (e) => {
    parts[key] = Math.min(1, e.loaded / whole);
    onProgress?.(Object.values(parts).reduce((a, b) => a + b, 0));
  };
  const textures = new THREE.TextureLoader();
  const texture = async (file, color = true) => {
    const t = await textures.loadAsync(BASE + file);
    if (color) t.colorSpace = THREE.SRGBColorSpace;
    t.flipY = false;
    return t;
  };
  const [gltf, probe, info, shellLight, propLight, view] = await Promise.all([
    new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(BASE + 'loft.scene', progress('room', 11e6)),
    new HDRLoader().loadAsync(BASE + 'probe.hdr'),
    fetch(BASE + 'light.json').then((r) => r.json()),
    texture('shell.webp'),
    texture('props.webp'),
    textures.loadAsync(BASE + 'outside.webp'),
  ]);

  probe.mapping = THREE.EquirectangularReflectionMapping;
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromEquirectangular(probe).texture;
  pmrem.dispose();
  probe.dispose();

  view.colorSpace = THREE.SRGBColorSpace;
  view.wrapS = THREE.RepeatWrapping;
  const outside = new THREE.Mesh(
    new THREE.SphereGeometry(200, 48, 24),
    new THREE.MeshBasicMaterial({ map: view, side: THREE.BackSide, depthWrite: false, color: new THREE.Color().setScalar(info.outside * 1.6) }),
  );
  // same way round as Blender drew it
  outside.geometry.attributes.uv.array.forEach((_, i, uv) => {
    if (i % 2) return;
    const p = outside.geometry.attributes.position;
    const u = Math.atan2(p.getZ(i / 2), p.getX(i / 2)) / (Math.PI * 2) + 0.5;
    uv[i] = u;
  });
  fixSeam(outside.geometry);
  scene.add(outside);

  const solid = []; // what the camera must not pass through
  for (const t of [shellLight, propLight]) {
    t.channel = 1;
    t.generateMipmaps = false;
    t.minFilter = THREE.LinearFilter;
  }
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const owner = /shell|props|plants/.exec(`${o.name} ${o.parent?.name}`)[0];
    const light = { shell: [shellLight, info.shell], props: [propLight, info.props] }[owner];
    const glass = /glass/.test(o.material.name);
    o.castShadow = !glass;
    o.receiveShadow = true;
    if (glass) {
      o.material = new THREE.MeshStandardMaterial({ name: 'glass', color: 0xffffff, roughness: 0.08, transparent: true, opacity: 0.16, depthWrite: false });
      roomMaterial(o.material);
    } else {
      roomMaterial(o.material, light?.[0], light?.[1]);
    }
    if (owner === 'plants') {
      Object.assign(o.material, { alphaTest: o.material.map ? 0.4 : 0, transparent: false, depthWrite: true, side: THREE.DoubleSide });
    }
    for (const map of [o.material.map, o.material.normalMap, o.material.roughnessMap]) if (map) map.anisotropy = 8;
    if (owner === 'shell') solid.push(o);
  });
  scene.add(gltf.scene);
  gltf.scene.updateMatrixWorld(true);

  // the walls have no outside, so the sun would slip through at their edges: solid blocks behind them, only for the shadow
  const blocker = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false, shadowSide: THREE.DoubleSide });
  const block = (x0, x1, y0, y1, z0, z1) => {
    const o = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), blocker);
    o.castShadow = true;
    scene.add(o);
  };
  block(-8, 8, 5.04, 5.6, -12, 12);
  block(-8, 8, -0.3, 5.5, 11.04, 11.6);
  block(-8, 8, -0.3, 5.5, -11.6, -11.04);
  block(-7.4, -7.05, -0.5, 0.42, -12, 12);
  block(-7.4, -7.05, 4.34, 5.5, -12, 12);
  for (let i = 0; i <= 5; i++) {
    const from = i ? (i - 3) * 4.2 + 1.59 : -12;
    const to = i < 5 ? (i - 2) * 4.2 - 1.59 : 12;
    block(-7.4, -7.05, 0, 5, from, to);
  }

  const sun = new THREE.DirectionalLight(new THREE.Color().setRGB(1, 0.8, 0.58), 7.5);
  sun.position.copy(SUN).multiplyScalar(30).add(new THREE.Vector3(0, 2, 0));
  sun.target.position.set(0, 2, 0);
  sun.castShadow = true;
  sun.shadow.mapSize.setScalar(shadowSize);
  Object.assign(sun.shadow.camera, { left: -13.2, right: 13.2, top: 6.2, bottom: -6.2, near: 8, far: 52 });
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.012;
  sun.shadow.radius = 2.2;
  sun.shadow.autoUpdate = false;

  const near = new THREE.DirectionalLight('#ffffff', 0);
  near.shadow.mapSize.setScalar(2048);
  Object.assign(near.shadow.camera, { left: -1.25, right: 1.25, top: 1.25, bottom: -1.25, near: 1, far: 26 });
  near.shadow.bias = -0.0006;
  near.shadow.normalBias = 0.004;
  near.shadow.radius = 2.5;

  const sky = new THREE.DirectionalLight(new THREE.Color().setRGB(...info.sky), 2.2);
  sky.shadow.mapSize.setScalar(512);
  Object.assign(sky.shadow.camera, { left: -1.7, right: 1.7, top: 1.7, bottom: -1.7, near: 1, far: 14 });
  sky.shadow.bias = -0.002;
  sky.shadow.normalBias = 0.02;
  sky.shadow.radius = 7;
  for (const light of [sun, near, sky]) {
    light.castShadow = true;
    scene.add(light, light.target);
  }

  let closeness = 0;
  return {
    solid,
    bounds: new THREE.Box3(new THREE.Vector3(0.12 - HALF.x, 0.2, 0.12 - HALF.z), new THREE.Vector3(HALF.x - 0.12, HALF.y - 0.5, HALF.z - 0.12)),
    /** Draws the room's own shadow; call before anyone is in it. */
    bakeShadow(camera) {
      sun.shadow.needsUpdate = true;
      renderer.render(scene, camera);
      scene.traverse((o) => (o.castShadow = o.isLight));
    },
    /** `camera` when it is close on the face: the light then comes round to it, like a reflector would. */
    follow(person, camera, dt = 1) {
      closeness = THREE.MathUtils.damp(closeness, camera?.close ? 1 : 0, 4, dt);
      const p = person.object.position;
      near.target.position.set(p.x, 0.95, p.z);
      near.position.copy(SUN).multiplyScalar(12).add(near.target.position);
      sky.target.position.set(p.x, 0.8, p.z);
      sky.position.copy(SKY);
      if (camera) {
        const side = camera.yaw + (Math.sin(camera.yaw - Math.atan2(SKY.x, SKY.z)) > 0 ? -0.75 : 0.75);
        sky.position.lerp(_v.set(Math.sin(side) * 0.85, 0.52, Math.cos(side) * 0.85), closeness).normalize();
      }
      sky.position.multiplyScalar(6).add(sky.target.position);
      // further from the windows there is less of their light
      const reach = THREE.MathUtils.clamp((p.x + HALF.x) / (HALF.x * 2), 0, 1);
      sky.intensity = info.key * THREE.MathUtils.lerp(1.5, 0.75, reach) * (1 + closeness * 0.9);
      scene.environmentIntensity = FILL * info.surround * THREE.MathUtils.lerp(1.2, 0.95, reach);
      person.feet?.forEach((bone, i) => {
        const f = feet.value[i];
        bone.getWorldPosition(_v);
        f.set(_v.x, 0, _v.z, 0.75 * THREE.MathUtils.clamp(1 - (_v.y - 0.06) / 0.16, 0, 1));
      });
      feet.value[2].set(p.x, 0, p.z, 0.35);
    },
    /** Pushes a circle at `position` out of everything solid. */
    collide(position, radius) {
      for (const c of colliders) {
        const dx = position.x - c.x;
        const dz = position.z - c.z;
        if (c.r) {
          const d = Math.hypot(dx, dz);
          const min = c.r + radius;
          if (d < min && d > 1e-5) {
            position.x = c.x + (dx / d) * min;
            position.z = c.z + (dz / d) * min;
          }
          continue;
        }
        const px = THREE.MathUtils.clamp(dx, -c.hx, c.hx);
        const pz = THREE.MathUtils.clamp(dz, -c.hz, c.hz);
        const ex = dx - px;
        const ez = dz - pz;
        const d = Math.hypot(ex, ez);
        if (d >= radius) continue;
        if (d > 1e-5) {
          position.x = c.x + px + (ex / d) * radius;
          position.z = c.z + pz + (ez / d) * radius;
        } else if (c.hx - Math.abs(dx) < c.hz - Math.abs(dz)) {
          position.x = c.x + Math.sign(dx || 1) * (c.hx + radius);
        } else {
          position.z = c.z + Math.sign(dz || 1) * (c.hz + radius);
        }
      }
      const edge = radius + 0.08;
      position.x = THREE.MathUtils.clamp(position.x, -HALF.x + edge, HALF.x - edge);
      position.z = THREE.MathUtils.clamp(position.z, -HALF.z + edge, HALF.z - edge);
    },
  };
}

const _v = new THREE.Vector3();

/** Triangles across the back of the sphere would otherwise run through the whole picture. */
function fixSeam(geometry) {
  const flat = geometry.toNonIndexed();
  const uv = flat.attributes.uv;
  for (let i = 0; i < uv.count; i += 3) {
    const u = [0, 1, 2].map((k) => uv.getX(i + k));
    const most = Math.max(...u);
    u.forEach((x, k) => most - x > 0.5 && uv.setX(i + k, x + 1));
  }
  geometry.setIndex(null);
  for (const name of ['position', 'normal', 'uv']) geometry.setAttribute(name, flat.attributes[name]);
}
