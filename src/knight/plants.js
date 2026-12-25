import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { outdoor, shared } from './land.js';
import { SUN } from './yard.js';
import { loadWith } from '../download.js';

// Everything that grows: trees as models near by and as painted cards further off, rocks, and grass that is made
// blade by blade on the graphics chip round wherever the camera is.

const BASE = `${import.meta.env.BASE_URL}land/`;
const TREES = 7; // kinds 0 to 6; 8 to 13 are rocks
const VIEWS = 8; // painted sides of a tree
const CELL = 32;
const SHADOW = 96; // metres across the shadow map of the trees
const TURN = 'mat2( cos( a ), - sin( a ), sin( a ), cos( a ) )';
const hash = (i) => {
  const x = Math.sin(i * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

// fades one detail into the next in a fine dot pattern
const MELT = `
  float dots( vec2 p ) { return fract( 52.9829189 * fract( dot( p, vec2( 0.06711056, 0.00583715 ) ) ) ); }`;
// light through leaves, and less of it inside the crown
const LEAVES = `
  #include <lights_fragment_end>
  {
    vec3 L = directionalLights[ 0 ].direction;
    float open = vShade.r;
    reflectedLight.indirectDiffuse *= open;
    reflectedLight.indirectSpecular *= open * 0.4;
    reflectedLight.directDiffuse *= 0.3 + 0.7 * open;
    float glow = max( 0.0, - dot( normal, L ) ) * 0.4 + 0.1 + 0.5 * pow( max( 0.0, dot( - geometryViewDir, L ) ), 4.0 );
    reflectedLight.directDiffuse += diffuseColor.rgb * vec3( 1.0, 1.15, 0.45 ) * directionalLights[ 0 ].color * outdoors * RECIPROCAL_PI * glow * open;
  }`;

export async function createPlants(scene, land, renderer, { environment, touch, clear = [] }) {
  const [gltf, small] = await Promise.all([
    loadWith(new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), `${BASE}plants.scene`),
    loadWith(new THREE.TextureLoader(), `${BASE}small.webp`),
  ]);

  // ---- where they stand
  const total = land.plants;
  const plant = Array.from({ length: total }, (_, i) => {
    const x = land.plantData[i] / 9;
    const z = land.plantData[i + total] / 9;
    const kind = land.plantData[i + total * 3];
    return { x, z, kind, y: land.height(x, z), size: land.plantData[i + total * 2] / 1000, yaw: hash(i) * 6.283 };
  }).filter((p) => !clear.some((c) => Math.hypot(p.x - c.x, p.z - c.z) < c.r)); // the towns and the capital's new wards are cleared ground
  const cells = new Map();
  const cellOf = (x, z) => Math.floor(x / CELL) * 4096 + Math.floor(z / CELL);
  for (const p of plant) {
    const key = cellOf(p.x, p.z);
    if (!cells.has(key)) cells.set(key, []);
    cells.get(key).push(p);
  }
  const around = (x, z, reach, visit) => {
    for (let a = Math.floor((x - reach) / CELL); a <= Math.floor((x + reach) / CELL); a++) {
      for (let b = Math.floor((z - reach) / CELL); b <= Math.floor((z + reach) / CELL); b++) {
        for (const p of cells.get(a * 4096 + b) ?? []) visit(p);
      }
    }
  };
  const matrixOf = (() => {
    const q = new THREE.Quaternion();
    const s = new THREE.Vector3();
    const v = new THREE.Vector3();
    const up = new THREE.Vector3(0, 1, 0);
    return (p, m) => {
      const rock = p.kind >= 8;
      const size = rock ? p.size * 1.7 : p.size;
      return m.compose(v.set(p.x, p.y - (rock ? 0.22 : 0.12) * size, p.z), q.setFromAxisAngle(up, p.yaw), s.setScalar(size));
    };
  })();

  // ---- models
  const parts = {};
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const [, name] = /^([tr]\d+_\d)/.exec(o.name) ?? /^([tr]\d+_\d)/.exec(o.parent.name);
    const geometry = o.geometry.clone();
    // the packer stores positions as small whole numbers and puts the size on the node
    const holder = o.parent.name === name ? o.parent : o;
    const place = new THREE.Matrix4().compose(holder.position, holder.quaternion, holder.scale);
    const position = new THREE.Float32BufferAttribute(new Float32Array(geometry.attributes.position.count * 3), 3);
    const v = new THREE.Vector3();
    for (let i = 0; i < position.count; i++) {
      v.fromBufferAttribute(o.geometry.attributes.position, i).applyMatrix4(place);
      position.setXYZ(i, v.x, v.y, v.z);
    }
    geometry.setAttribute('position', position);
    if (geometry.attributes.color) {
      geometry.setAttribute('shade', geometry.attributes.color);
      geometry.deleteAttribute('color');
    }
    (parts[name] ??= []).push({ geometry, from: o.material, leaf: /^leaf/.test(o.material.name) });
  });

  const seen = []; // one per model, detail and part
  const inShade = new THREE.Scene(); // what throws the shadow of the woods
  const NEAR = { high: 26, medium: 18, low: 0 };
  const FAR = { high: 74, medium: 54, low: 40 };
  const ranges = [{ value: new THREE.Vector4() }, { value: new THREE.Vector4() }, { value: new THREE.Vector4() }];
  const wind = `
    float gust = lump( root.xz * 0.02 + time * 0.22 );
    float sway = ( 0.25 + gust ) * position.y * position.y * 0.0011;
    transformed.xz += vec2( sin( time * 0.9 + root.x ), cos( time * 0.75 + root.z ) ) * sway;`;

  function skin({ from, leaf }, detail, rock) {
    const m = outdoor(
      new THREE.MeshStandardMaterial({
        map: from.map, normalMap: from.normalMap, roughness: rock ? 0.95 : 1, envMap: environment, side: leaf ? THREE.DoubleSide : THREE.FrontSide,
        alphaTest: leaf ? 0.4 : 0, color: rock ? '#b9b7ae' : '#ffffff',
      }),
      {
        key: `tree-${leaf}-${rock}`, shaded: 0.5,
        vertex(shader) {
          shader.uniforms.range = ranges[detail];
          shader.vertexShader = shader.vertexShader
            .replace('#include <common>', '#include <common>\nattribute vec4 shade; varying vec4 vShade; varying vec2 vRoot; varying float vAway;')
            .replace(
              '#include <begin_vertex>',
              `#include <begin_vertex>
              vec3 root = instanceMatrix[ 3 ].xyz;
              vRoot = root.xz; vAway = distance( root.xz, viewer.xz );
              vShade = ${rock ? 'vec4( 1.0 )' : 'shade'};
              ${rock ? '' : wind}
              ${leaf ? 'transformed += normal * ( lump( position.xz * 3.0 + time * 1.3 + root.xz ) - 0.5 ) * 0.05;' : ''}`,
            );
        },
        fragment(shader) {
          shader.uniforms.range = ranges[detail];
          shader.fragmentShader = shader.fragmentShader
            .replace('float outdoors;', `float outdoors; varying vec4 vShade; varying vec2 vRoot; varying float vAway; uniform vec4 range; ${MELT}`)
            .replace(
              '#include <map_fragment>',
              `float dot_ = dots( gl_FragCoord.xy );
              if ( dot_ > smoothstep( range.x, range.y, vAway ) || dot_ < smoothstep( range.z, range.w, vAway ) ) discard;
              #include <map_fragment>
              ${leaf ? `vec2 texels = vMapUv * 512.0;
              diffuseColor.a *= 1.0 + 0.3 * max( 0.0, 0.5 * log2( max( dot( dFdx( texels ), dFdx( texels ) ), dot( dFdy( texels ), dFdy( texels ) ) ) ) );
              float own = hash21( vRoot );
              diffuseColor.rgb *= mix( vec3( 0.82, 0.92, 0.8 ), vec3( 1.2, 1.08, 0.9 ), own ) * ( 0.8 + 0.4 * vShade.g );` : ''}
              ${rock ? `vec3 spotR = cameraPosition - ( vec4( vViewPosition, 0.0 ) * viewMatrix ).xyz;
              diffuseColor.rgb *= 0.55 + 0.5 * smoothstep( -0.1, 0.5, spotR.y - ground( spotR.xz ).z );` : ''}`,
            );
          if (leaf) {
            shader.fragmentShader = shader.fragmentShader
              .replace('#include <normal_fragment_begin>', 'float faceDirection = 1.0;\nvec3 normal = normalize( vNormal );\nvec3 nonPerturbedNormal = normal;')
              .replace('#include <lights_fragment_end>', LEAVES);
          } else if (!rock) {
            shader.fragmentShader = shader.fragmentShader.replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.indirectDiffuse *= vShade.r;\nreflectedLight.indirectSpecular *= 0.3 * vShade.r;');
          }
        },
      },
    );
    return m;
  }
  const lists = {}; // by "t0_1": the instanced meshes that share a set of places
  const MOST = { t0: 160, t1: 1100, r: 760 };
  for (const [name, list] of Object.entries(parts)) {
    const [, letter, , detail] = /^(.)(\d+)_(\d)/.exec(name);
    const most = letter === 'r' ? MOST.r : MOST[`t${detail}`];
    lists[name] = list.map((part) => {
      const mesh = new THREE.InstancedMesh(part.geometry, skin(part, +detail, letter === 'r'), most);
      mesh.frustumCulled = false;
      mesh.receiveShadow = true;
      mesh.count = 0;
      mesh.name = name;
      scene.add(mesh);
      seen.push(mesh);
      return mesh;
    });
    for (const mesh of lists[name].slice(1)) mesh.instanceMatrix = lists[name][0].instanceMatrix;
    if (detail === '0') continue;
    lists[`${name}s`] = list.map((part) => {
      const mesh = new THREE.InstancedMesh(part.geometry, new THREE.MeshBasicMaterial({ map: part.leaf ? part.from.map : null, alphaTest: part.leaf ? 0.3 : 0, side: THREE.DoubleSide, colorWrite: false }), 700);
      mesh.frustumCulled = false;
      mesh.count = 0;
      inShade.add(mesh);
      return mesh;
    });
    for (const mesh of lists[`${name}s`].slice(1)) mesh.instanceMatrix = lists[`${name}s`][0].instanceMatrix;
  }

  // ---- cards: every tree seen from eight sides
  const cards = paint(renderer, parts);
  {
    const list = plant.filter((p) => p.kind < TREES);
    const geometry = new THREE.InstancedBufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute([-0.5, 0, 0, 0.5, 0, 0, 0.5, 1, 0, -0.5, 1, 0], 3));
    geometry.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1], 3));
    geometry.setIndex([0, 1, 2, 0, 2, 3]);
    geometry.setAttribute('tree', new THREE.InstancedBufferAttribute(new Float32Array(list.flatMap((p) => [p.x, p.y - 0.12 * p.size, p.z, p.yaw])), 4));
    geometry.setAttribute('sort', new THREE.InstancedBufferAttribute(new Float32Array(list.flatMap((p) => [p.kind, p.size * cards.sizes[p.kind], p.kind > 4 ? 260 : 9000])), 3));
    geometry.instanceCount = list.length;
    const material = outdoor(new THREE.MeshStandardMaterial({ roughness: 1, envMap: environment, side: THREE.DoubleSide }), {
      key: 'card', shaded: 0.35,
      vertex(shader) {
        shader.uniforms.range = ranges[2];
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', '#include <common>\nattribute vec4 tree; attribute vec3 sort; uniform vec4 range; varying vec2 vCard; varying float vYaw, vOwn, vAway;')
          .replace(
            '#include <beginnormal_vertex>',
            `vec3 objectNormal = vec3( 0.0, 1.0, 0.0 );
            vec2 way = viewer.xz - tree.xz;
            vAway = length( way );
            way /= max( vAway, 0.001 );
            float side = mod( floor( ( atan( way.x, way.y ) - tree.w ) / 6.2831853 * ${VIEWS}.0 + 0.5 ), ${VIEWS}.0 );
            vCard = vec2( ( side + position.x * 0.98 + 0.5 ) / ${VIEWS}.0, ( sort.x + position.y * 0.98 + 0.01 ) / ${TREES}.0 );
            vYaw = tree.w; vOwn = hash21( tree.xz );`,
          )
          .replace(
            '#include <begin_vertex>',
            `vec3 transformed = tree.xyz + ( vec3( way.y, 0.0, - way.x ) * position.x + vec3( 0.0, position.y, 0.0 ) ) * sort.y;
            if ( vAway < range.x || vAway > sort.z ) transformed = vec3( 0.0, -9e4, 0.0 );`,
          );
      },
      fragment(shader) {
        shader.uniforms.range = ranges[2];
        shader.uniforms.look = { value: cards.target.textures[0] };
        shader.uniforms.turned = { value: cards.target.textures[1] };
        shader.fragmentShader = shader.fragmentShader
          .replace('float outdoors;', `float outdoors; varying vec2 vCard; varying float vYaw, vOwn, vAway; uniform vec4 range; uniform sampler2D look, turned; vec4 vShade; ${MELT}`)
          .replace(
            '#include <map_fragment>',
            `if ( dots( gl_FragCoord.xy ) > smoothstep( range.x, range.y, vAway ) ) discard;
            vec4 l = texture2D( look, vCard );
            vec2 texels = vCard * vec2( ${VIEWS * 256}.0, ${TREES * 256}.0 );
            float mip = max( 0.0, 0.5 * log2( max( dot( dFdx( texels ), dFdx( texels ) ), dot( dFdy( texels ), dFdy( texels ) ) ) ) );
            if ( l.a * ( 1.0 + 0.22 * mip ) < 0.4 ) discard;
            diffuseColor.rgb = l.rgb / l.a * 0.74 * mix( vec3( 0.82, 0.92, 0.8 ), vec3( 1.2, 1.08, 0.9 ), vOwn );
            vec4 t = texture2D( turned, vCard ) / l.a;
            vShade = vec4( clamp( t.a, 0.0, 1.0 ) );
            vec3 wn = t.xyz * 2.0 - 1.0;
            float a = - vYaw;
            wn.xz = ${TURN} * wn.xz;`,
          )
          .replace('#include <normal_fragment_begin>', 'float faceDirection = 1.0;\nvec3 normal = normalize( mat3( viewMatrix ) * normalize( wn ) );\nvec3 nonPerturbedNormal = normal;')
          .replace('#include <lights_fragment_end>', LEAVES);
      },
    });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.frustumCulled = false;
    mesh.name = 'cards';
    scene.add(mesh);
  }

  // ---- the woods' own shadow map
  const shade = new THREE.WebGLRenderTarget(2048, 2048, { depthTexture: new THREE.DepthTexture(2048, 2048, THREE.UnsignedIntType), minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
  Object.assign(shade.depthTexture, { compareFunction: THREE.LessEqualCompare, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
  shared.treeShade.value = shade.depthTexture;
  const light = new THREE.OrthographicCamera(-SHADOW / 2, SHADOW / 2, SHADOW / 2, -SHADOW / 2, 1, 260);
  const cast = new THREE.Vector3(1e9, 0, 0); // where the map was last drawn
  const m4 = new THREE.Matrix4();
  function castShade(at) {
    if (Math.hypot(at.x - cast.x, at.z - cast.z) < 7) return;
    cast.set(at.x, land.height(at.x, at.z), at.z);
    light.position.copy(cast).addScaledVector(SUN, 130);
    light.up.set(0, 1, 0);
    light.lookAt(cast);
    light.updateMatrixWorld();
    // whole texels only, so that edges stand still
    const step = SHADOW / 2048;
    m4.copy(light.matrixWorldInverse);
    const o = new THREE.Vector3().applyMatrix4(m4);
    const x = o.x - Math.round(o.x / step) * step;
    const y = o.y - Math.round(o.y / step) * step;
    light.position.add(new THREE.Vector3(x, y, 0).transformDirection(light.matrixWorld).multiplyScalar(Math.hypot(x, y)));
    light.updateMatrixWorld();
    const count = {};
    around(at.x, at.z, 84, (p) => {
      const name = `${p.kind < TREES ? 't' : 'r'}${p.kind % 8}_1s`;
      const i = (count[name] ??= 0);
      if (i >= 700) return;
      lists[name][0].instanceMatrix.array.set(matrixOf(p, m4).elements, i * 16);
      count[name]++;
    });
    for (const name in lists) {
      if (!name.endsWith('s')) continue;
      for (const mesh of lists[name]) mesh.count = count[name] ?? 0;
      lists[name][0].instanceMatrix.needsUpdate = true;
    }
    const before = renderer.getRenderTarget();
    renderer.setRenderTarget(shade);
    renderer.clear();
    renderer.render(inShade, light);
    renderer.setRenderTarget(before);
    shared.treeAt.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5 - 0.0009, 0, 0, 0, 1).multiply(light.projectionMatrix).multiply(light.matrixWorldInverse);
  }

  // ---- grass and flowers
  const lawns = createGrass(scene, land, { environment, small, touch });

  let quality = 'high';
  const setQuality = (q) => {
    quality = q;
    const near = NEAR[q];
    const far = FAR[q];
    ranges[0].value.set(-2, -1, near - 5, near);
    ranges[1].value.set(near ? near - 5 : -2, near || -1, far - 10, far);
    ranges[2].value.set(far - 10, far, 0, 0);
    lawns.setQuality(q);
  };
  setQuality(quality);

  const ball = new THREE.Sphere();
  const wide = new THREE.Vector3();
  return {
    setQuality,
    /** Is there a trunk or a rock at `p`? 'wood', 'stone' or nothing. */
    solid(p) {
      let what;
      around(p.x, p.z, 4, (t) => {
        if (what || t.kind === 5 || t.kind === 6) return;
        const rock = t.kind >= 8;
        const up = p.y - land.height(t.x, t.z);
        const r = rock ? 1.1 * t.size * Math.sqrt(Math.max(0, 1 - (up / (1.2 * t.size)) ** 2)) : up < 9 * t.size ? 0.26 * t.size * (1 - up * 0.05) : 0;
        if (Math.hypot(p.x - t.x, p.z - t.z) < r) what = rock ? 'stone' : 'wood';
      });
      return what;
    },
    /** Pushes a circle at `p` out of trunks and rocks; `flying`: over the smaller rocks. */
    collide(p, radius, flying = false) {
      around(p.x, p.z, 4, (t) => {
        if (t.kind === 5 || t.kind === 6 || (flying && t.kind >= 8 && t.size < 1.1)) return;
        const r = radius + (t.kind < 5 ? 0.34 * t.size : 1.25 * t.size);
        const dx = p.x - t.x;
        const dz = p.z - t.z;
        const d = Math.hypot(dx, dz);
        if (d >= r || d < 1e-5) return;
        p.x = t.x + (dx / d) * r;
        p.z = t.z + (dz / d) * r;
      });
    },
    update(camera, frustum) {
      castShade(camera.position);
      const count = {};
      const near = NEAR[quality];
      const far = FAR[quality];
      const { x, z } = camera.position;
      const put = (name, p) => {
        const i = (count[name] ??= 0);
        const mesh = lists[name][0];
        if (i >= mesh.instanceMatrix.count) return;
        matrixOf(p, m4).toArray(mesh.instanceMatrix.array, i * 16);
        count[name]++;
      };
      around(x, z, 260, (p) => {
        const d = Math.hypot(p.x - x, p.z - z);
        const rock = p.kind >= 8;
        if (d > (rock ? 260 : far)) return;
        const tall = rock ? 3 : 14 * p.size;
        ball.set(wide.set(p.x, p.y + (rock ? 0 : tall * 0.6), p.z), tall);
        if (!frustum.intersectsSphere(ball)) return;
        const name = `${rock ? 'r' : 't'}${p.kind % 8}`;
        if (rock) return put(`${name}_${d < 22 ? 0 : 1}`, p);
        if (d < near) put(`${name}_0`, p);
        if (d > near - 5) put(`${name}_1`, p);
      });
      for (const name in lists) {
        if (name.endsWith('s')) continue;
        for (const mesh of lists[name]) mesh.visible = (mesh.count = count[name] ?? 0) > 0;
        lists[name][0].instanceMatrix.needsUpdate = true;
      }
      lawns.update(camera, frustum);
    },
  };
}

/** Draws every kind of tree from eight sides: its colours in one picture, the way its leaves face in another. */
function paint(renderer, parts) {
  const size = 256;
  const target = new THREE.WebGLRenderTarget(size * VIEWS, size * TREES, { count: 2, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter });
  for (const t of target.textures) t.anisotropy = 4;
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 100);
  const sizes = [];
  const materials = [];
  target.scissorTest = true;
  const auto = renderer.autoClear;
  const colour = renderer.getClearColor(new THREE.Color());
  const alpha = renderer.getClearAlpha();
  renderer.setClearColor(0x000000, 0);
  renderer.autoClear = true;
  for (let kind = 0; kind < TREES; kind++) {
    scene.clear();
    const box = new THREE.Box3();
    for (const { geometry, from, leaf } of parts[`t${kind}_0`]) {
      geometry.computeBoundingBox();
      box.union(geometry.boundingBox);
      const material = new THREE.ShaderMaterial({
        glslVersion: THREE.GLSL3, side: THREE.DoubleSide, uniforms: { map: { value: from.map } },
        vertexShader: 'in vec4 shade; out vec4 s; out vec2 at; out vec3 n; void main() { s = shade; at = uv; n = normal; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }',
        fragmentShader: `layout( location = 0 ) out vec4 look; layout( location = 1 ) out vec4 turned;
          uniform sampler2D map; in vec4 s; in vec2 at; in vec3 n;
          void main() {
            vec4 c = texture( map, at );
            ${leaf ? 'if ( c.a < 0.35 ) discard; c.rgb *= 0.8 + 0.4 * s.g;' : ''}
            look = vec4( c.rgb, 1.0 ); turned = vec4( normalize( n ) * 0.5 + 0.5, s.r );
          }`,
      });
      materials.push(material);
      scene.add(Object.assign(new THREE.Mesh(geometry, material), { frustumCulled: false }));
    }
    const half = Math.max(box.max.y / 2, box.max.x, -box.min.x, box.max.z, -box.min.z);
    sizes.push(half * 2);
    Object.assign(camera, { left: -half, right: half, top: half * 2, bottom: 0 });
    camera.updateProjectionMatrix();
    for (let v = 0; v < VIEWS; v++) {
      const a = (v / VIEWS) * 2 * Math.PI;
      camera.position.set(Math.sin(a) * 50, 0, Math.cos(a) * 50);
      camera.lookAt(0, 0, 0);
      target.viewport.set(v * size, kind * size, size, size);
      target.scissor.copy(target.viewport);
      renderer.setRenderTarget(target);
      renderer.render(scene, camera);
    }
  }
  renderer.setRenderTarget(null);
  renderer.setClearColor(colour, alpha);
  renderer.autoClear = auto;
  for (const m of materials) m.dispose();
  return { target, sizes };
}

// Three rings of grass. Each is one square of blades, laid down again and again wherever there is something to see.
//   size: metres along the square; many: blades per square metre; from/to: metres from the camera
const RINGS = [
  { size: 5, many: 150, segments: 3, width: 0.0075, from: [-2, -1], to: [11, 17] },
  { size: 10, many: 32, segments: 2, width: 0.017, from: [10, 16], to: [34, 48] },
  { size: 30, many: 4.6, segments: 1, width: 0.05, from: [32, 46], to: [105, 150] },
];

function createGrass(scene, land, { environment, small, touch }) {
  let seed = 77;
  const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const share = { value: 1 };
  small.colorSpace = THREE.SRGBColorSpace;
  small.anisotropy = 4;

  const rings = RINGS.map((ring, r) => {
    const n = Math.round(ring.size ** 2 * ring.many * (touch ? 0.5 : 1));
    const geometry = new THREE.InstancedBufferGeometry();
    const rows = ring.segments;
    const at = [];
    const blade = [];
    const index = [];
    for (let i = 0; i < n; i++) {
      const own = [random(), random(), random(), random()];
      const base = at.length / 3;
      for (let k = 0; k <= rows; k++) {
        for (const s of k === rows ? [0] : [-1, 1]) {
          at.push(s * (1 - (k / rows) ** 2 * 0.7), k / rows, i / n);
          blade.push(...own);
        }
        if (k === rows) index.push(base + k * 2 - 2, base + k * 2 - 1, base + k * 2);
        else if (k) index.push(base + k * 2 - 2, base + k * 2 - 1, base + k * 2, base + k * 2 - 1, base + k * 2 + 1, base + k * 2);
      }
    }
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(at, 3));
    geometry.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(at.length), 3));
    geometry.setAttribute('blade', new THREE.Float32BufferAttribute(blade, 4));
    geometry.setIndex(index);
    const material = outdoor(new THREE.MeshStandardMaterial({ roughness: 0.75, envMap: environment, side: THREE.DoubleSide }), {
      key: `grass${r}`, shaded: 0.6,
      vertex(shader) {
        Object.assign(shader.uniforms, { share });
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', '#include <common>\nattribute vec3 squareAt; attribute vec4 blade; uniform vec4 steps[ 9 ]; uniform float share; varying vec4 vShade; varying vec3 vTint;')
          .replace(
            '#include <beginnormal_vertex>',
            `vec2 q = blade.xy - 0.5;
            float a = squareAt.z;
            vec2 p = squareAt.xy + ( ${TURN} * q + 0.5 ) * ${ring.size.toFixed(1)};
            float away = distance( p, viewer.xz );
            float keep = smoothstep( ${ring.from.map((x) => x.toFixed(1))}, away ) * ( 1.0 - smoothstep( ${ring.to.map((x) => x.toFixed(1))}, away ) );
            vec3 g = ground( p );
            vec4 c = cover( p, g );
            float grows = ( 1.0 - smoothstep( 0.1, 0.6, c.x ) ) * ( 1.0 - smoothstep( 0.05, 0.55, c.y ) ) * ( 1.0 - c.z ) * ( 1.0 - 0.86 * c.w );
            if ( max( abs( p.x ), abs( p.y ) ) < 14.8 ) grows = 0.0;
            float tuft = lump( p * 2.3 );
            float stands = step( position.z, share * keep * grows * ( 0.55 + 0.75 * tuft ) );
            float t = position.y;
            float high = ( 0.17 + 0.21 * lump( p * 0.16 + 9.0 ) + 0.16 * tuft ) * ( 0.55 + 0.75 * blade.z ) * ( 0.45 + 0.55 * grows );
            float spin = blade.w * 6.2831853;
            vec2 lean = vec2( cos( spin * 5.0 + tuft * 4.0 ), sin( spin * 5.0 + tuft * 4.0 ) ) * ( 0.18 + 0.5 * blade.z );
            float gust = lump( p * 0.055 - vec2( time * 0.85, time * 0.5 ) );
            lean += vec2( 0.75, 0.42 ) * ( gust * gust * 0.95 + 0.06 * sin( time * 3.4 + blade.w * 20.0 + p.x ) );
            for ( int i = 2; i < 9; i += 3 ) {
              vec2 d = p - steps[ i ].xz;
              float k = exp( - dot( d, d ) * 5.0 ) * step( -90.0, steps[ i ].y );
              lean += normalize( d + 0.001 ) * k * 1.7;
              high *= 1.0 - 0.45 * k;
            }
            float bow = t * t;
            float drop = 1.0 / sqrt( 1.0 + dot( lean, lean ) * t * t );
            vec2 across = vec2( cos( spin ), sin( spin ) );
            vec3 rib = vec3( 0.0, t * drop, 0.0 ) + vec3( lean.x, 0.0, lean.y ) * bow * drop;
            // never thinner than a dot on the screen
            float wide = max( ${ring.width.toFixed(4)} * ( 0.7 + 0.6 * blade.x ), away * 0.00042 );
            vec3 spotG = vec3( p.x, g.z - 0.02, p.y ) + rib * high * stands + vec3( across.x, 0.0, across.y ) * position.x * wide * stands;
            vec3 up = normalize( vec3( - g.x, 1.0, - g.y ) );
            vec3 face = normalize( cross( vec3( across.x, 0.0, across.y ), vec3( lean.x * t, 1.0, lean.y * t ) ) );
            if ( dot( face, viewer - spotG ) < 0.0 ) face = - face;
            vec3 objectNormal = normalize( up * 1.1 + face * 0.55 + vec3( across.x, 0.0, across.y ) * position.x * 0.35 );
            vShade = vec4( mix( 0.32, 1.0, t ), t, blade.w, 1.0 );
            vTint = meadow( p ) * mix( 0.62, 1.42, t ) * mix( vec3( 0.86, 0.95, 0.8 ), vec3( 1.2, 1.1, 1.05 ), blade.w );
            vTint = mix( vTint, vec3( 0.26, 0.21, 0.1 ), step( 0.93, blade.x ) * 0.7 * t );`,
          )
          .replace('#include <begin_vertex>', 'vec3 transformed = spotG;');
      },
      fragment(shader) {
        shader.fragmentShader = shader.fragmentShader
          .replace('float outdoors;', 'float outdoors; varying vec4 vShade; varying vec3 vTint;')
          .replace('#include <map_fragment>', 'diffuseColor.rgb = vTint;')
          .replace('#include <normal_fragment_begin>', 'float faceDirection = 1.0;\nvec3 normal = normalize( vNormal );\nvec3 nonPerturbedNormal = normal;')
          .replace('#include <lights_fragment_end>', LEAVES);
      },
    });
    return field(scene, geometry, material, ring.size, ring.to[1], `grass${r}`);
  });

  // ---- flowers in the meadow, dry stalks, and ferns under the trees
  {
    const size = 8;
    const at = [];
    const uv = [];
    const root = [];
    const sort = [];
    const index = [];
    const add = (x, z, cell, order, corners, rows) => {
      const base = at.length / 3;
      for (const [a, b, c, s, t] of corners) {
        at.push(a, b, c);
        uv.push((cell + 0.5 + s * 0.48) / 4, 0.01 + t * 0.98);
        root.push(x, z, order);
        sort.push(cell);
      }
      for (let k = 0; k < rows; k++) {
        const i = base + k * 2;
        index.push(i, i + 1, i + 2, i + 1, i + 3, i + 2);
      }
    };
    const patchy = touch ? 0.5 : 1;
    for (let i = 0; i < 170 * patchy; i++) {
      const cell = i % 12 === 0 ? 3 : 1 + (i % 2);
      const [x, z, order, turn] = [random(), random(), random(), random() * 3];
      const h = cell === 3 ? 0.4 + random() * 0.2 : 0.2 + random() * 0.16;
      for (const a of [turn, turn + 1.57]) {
        const [c, s] = [Math.cos(a) * h * 0.27, Math.sin(a) * h * 0.27];
        add(x, z, cell, order, [[-c, 0, -s, -1, 0], [c, 0, s, 1, 0], [-c, h, -s, -1, 1], [c, h, s, 1, 1]], 1);
      }
    }
    for (let i = 0; i < 26 * patchy; i++) {
      const [x, z, order] = [random(), random(), random()];
      const reach = 0.42 + random() * 0.4;
      const fronds = 7;
      for (let f = 0; f < fronds; f++) {
        const a = (f / fronds) * 6.283 + random();
        const up = 0.7 + random() * 0.35;
        const corners = [];
        for (let k = 0; k <= 4; k++) {
          const t = k / 4;
          const out = Math.sin(t * 1.35) * reach;
          const y = (Math.sin(t * 2.3) * 0.62 + t * 0.06) * reach * up;
          const w = reach * 0.17;
          for (const s of [-1, 1]) corners.push([Math.cos(a) * out - Math.sin(a) * w * s, y, Math.sin(a) * out + Math.cos(a) * w * s, s, t]);
        }
        add(x, z, 0, order, corners, 4);
      }
    }
    const geometry = new THREE.InstancedBufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(at, 3));
    geometry.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(at.length), 3));
    geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    geometry.setAttribute('root', new THREE.Float32BufferAttribute(root, 3));
    geometry.setAttribute('sort', new THREE.Float32BufferAttribute(sort, 1));
    geometry.setIndex(index);
    const material = outdoor(new THREE.MeshStandardMaterial({ map: small, alphaTest: 0.4, roughness: 0.9, envMap: environment, side: THREE.DoubleSide }), {
      key: 'small', shaded: 0.6,
      vertex(shader) {
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', '#include <common>\nattribute vec3 squareAt, root; attribute float sort; varying vec4 vShade;')
          .replace(
            '#include <beginnormal_vertex>',
            `vec2 q = root.xy - 0.5;
            float a = squareAt.z;
            vec2 p = squareAt.xy + ( ${TURN} * q + 0.5 ) * ${size}.0;
            float away = distance( p, viewer.xz );
            vec3 g = ground( p );
            vec4 c = cover( p, g );
            float free = ( 1.0 - step( 0.3, c.x ) ) * ( 1.0 - step( 0.25, c.y ) ) * ( 1.0 - c.z );
            float here = sort < 0.5 ? smoothstep( 0.35, 0.8, c.w ) * smoothstep( 0.4, 0.65, lump( p * 0.11 + 5.0 ) )
              : ( 1.0 - smoothstep( 0.0, 0.5, c.w ) ) * smoothstep( 0.5, 0.75, lump( p * 0.07 + sort * 17.0 ) ) * 0.9;
            if ( max( abs( p.x ), abs( p.y ) ) < 14.8 ) here = 0.0;
            here *= free * ( 1.0 - smoothstep( 34.0, 50.0, away ) );
            float stands = step( root.z + 0.001, here );
            vec3 objectNormal = normalize( vec3( - g.x, 1.0, - g.y ) + vec3( position.x, 0.0, position.z ) * 0.5 );
            float t = clamp( position.y / 0.4, 0.0, 1.0 );
            vShade = vec4( mix( 0.4, 1.0, t ), root.z, 1.0, 1.0 );`,
          )
          .replace(
            '#include <begin_vertex>',
            `float gust = lump( p * 0.055 - vec2( time * 0.85, time * 0.5 ) );
            vec3 transformed = vec3( p.x, g.z - 0.01, p.y ) + position * stands;
            transformed.xz += vec2( 0.75, 0.42 ) * ( gust * gust * 0.5 + 0.05 * sin( time * 3.0 + p.x * 3.0 ) ) * position.y * position.y * 1.5 * stands;`,
          );
      },
      fragment(shader) {
        shader.fragmentShader = shader.fragmentShader
          .replace('float outdoors;', 'float outdoors; varying vec4 vShade;')
          .replace('#include <normal_fragment_begin>', 'float faceDirection = 1.0;\nvec3 normal = normalize( vNormal );\nvec3 nonPerturbedNormal = normal;')
          .replace('#include <color_fragment>', 'if ( vMapUv.x > 0.75 ) diffuseColor.rgb *= vec3( 0.5, 0.46, 0.4 );')
          .replace('#include <lights_fragment_end>', LEAVES);
      },
    });
    rings.push(field(scene, geometry, material, size, 50, 'small'));
  }

  /** Lays squares of `geometry` over everything in view up to `reach`. */
  function field(scene, geometry, material, size, reach, name) {
    const most = Math.ceil((Math.PI * (reach + size * 1.5) ** 2) / size ** 2) + 20;
    const squares = new THREE.InstancedBufferAttribute(new Float32Array(most * 3), 3).setUsage(THREE.DynamicDrawUsage);
    geometry.setAttribute('squareAt', squares);
    const mesh = new THREE.Mesh(geometry, material);
    mesh.frustumCulled = false;
    mesh.receiveShadow = true;
    mesh.name = name;
    scene.add(mesh);
    const heights = new Map();
    const box = new THREE.Box3();
    return {
      mesh,
      update({ x, z }, frustum) {
        let count = 0;
        const n = Math.ceil(reach / size);
        const cx = Math.floor(x / size);
        const cz = Math.floor(z / size);
        if (heights.size > 9000) heights.clear();
        for (let a = cx - n; a <= cx + n; a++) {
          for (let b = cz - n; b <= cz + n; b++) {
            const dx = Math.max(a * size - x, x - (a + 1) * size, 0);
            const dz = Math.max(b * size - z, z - (b + 1) * size, 0);
            if (dx * dx + dz * dz > reach * reach || count >= most) continue;
            const key = a * 8192 + b;
            if (!heights.has(key)) {
              const h = [[0, 0], [1, 0], [0, 1], [1, 1], [0.5, 0.5]].map(([i, j]) => land.height((a + i) * size, (b + j) * size));
              heights.set(key, [Math.min(...h) - 0.8, Math.max(...h) + 1.2]);
            }
            const [low, high] = heights.get(key);
            box.min.set(a * size - 0.5, low, b * size - 0.5);
            box.max.set((a + 1) * size + 0.5, high, (b + 1) * size + 0.5);
            if (!frustum.intersectsBox(box)) continue;
            // turned by quarters, so the squares do not repeat
            squares.setXYZ(count++, a * size, b * size, (Math.abs(a * 7 + b * 13) % 4) * (Math.PI / 2));
          }
        }
        geometry.instanceCount = count;
        mesh.visible = count > 0;
        squares.needsUpdate = true;
      },
    };
  }

  return {
    setQuality(q) {
      share.value = { high: 1, medium: 0.6, low: 0.35 }[q];
    },
    update(camera, frustum) {
      for (const r of rings) r.update(camera.position, frustum);
    },
  };
}
