import * as THREE from 'three';

// Dynamic flames for every lamp, hearth and forge mouth in the towns (anchors collected in towns.js).
// One merged geometry, cylindrically billboarded in the vertex shader so each flame always faces the
// player while staying upright, turbulence and flicker in the fragment shader, and a small pool of
// point lights that the nearest street lamps and forges borrow, guttering as they go.

const KIND = { lamp: 0, shop: 1, forge: 2 };
const LIGHTING = {
  lamp: { base: 9, dist: 17, color: new THREE.Color('#ffb46b') },
  forge: { base: 30, dist: 13, color: new THREE.Color('#ff7a26') },
};

const NOISE = `
  float hash( vec2 p ) { p = fract( p * vec2( 123.34, 345.45 ) ); p += dot( p, p + 34.345 ); return fract( p.x * p.y ); }
  float noise( vec2 p ) { vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f );
    return mix( mix( hash( i ), hash( i + vec2( 1.0, 0.0 ) ), f.x ), mix( hash( i + vec2( 0.0, 1.0 ) ), hash( i + vec2( 1.0, 1.0 ) ), f.x ), f.y ); }
  float fbm( vec2 p ) { return noise( p ) * 0.55 + noise( p * 2.13 ) * 0.3 + noise( p * 4.7 ) * 0.15; }`;

const vertexShader = `
  attribute vec2 aScale;
  attribute float aPhase;
  attribute float aKind;
  uniform float uTime;
  varying vec2 vUv;
  varying float vPhase;
  varying float vKind;
  varying float vFlick;
  void main() {
    vUv = uv;
    vPhase = aPhase;
    vKind = aKind;
    float t = uTime;
    float fl = 0.86 + 0.14 * sin( t * 12.0 + aPhase * 29.0 ) + 0.08 * sin( t * 23.0 + aPhase * 47.0 );
    vFlick = fl;
    vec3 toCam = cameraPosition - position;
    toCam.y = 0.0;
    vec3 right = toCam.x * toCam.x + toCam.z * toCam.z > 0.001 ? normalize( vec3( - toCam.z, 0.0, toCam.x ) ) : vec3( 1.0, 0.0, 0.0 );
    float sway = ( sin( t * 2.2 + aPhase * 17.0 ) * 0.7 + sin( t * 4.7 + aPhase * 9.0 ) * 0.35 ) * 0.05 * uv.y; // a breath of air through the street
    float sx = ( 0.94 + 0.12 * sin( t * 9.0 + aPhase * 31.0 ) ) * aScale.x;
    float sy = ( 0.92 + 0.16 * sin( t * 11.0 + aPhase * 23.0 + 1.7 ) ) * aScale.y;
    vec3 wp = position + right * ( ( uv.x - 0.5 ) * sx + sway * aScale.x ) + vec3( 0.0, uv.y * sy, 0.0 );
    gl_Position = projectionMatrix * viewMatrix * vec4( wp, 1.0 );
  }`;

const fragmentShader = `
  uniform float uTime;
  varying vec2 vUv;
  varying float vPhase;
  varying float vKind;
  varying float vFlick;
  ${NOISE}
  void main() {
    vec2 p = vec2( vUv.x * 2.0 - 1.0, vUv.y );
    float t = uTime * ( vKind > 1.5 ? 1.15 : 1.7 ) + vPhase * 39.0;
    float n = fbm( vec2( p.x * 2.0 + vPhase * 11.0, p.y * 2.6 - t * 1.35 ) );
    float n2 = noise( vec2( p.x * 5.0 - vPhase * 7.0, p.y * 5.5 - t * 2.6 ) );
    float turb = vKind > 1.5 ? 0.85 : 0.42; // a hearth licks and bends; a lantern flame stands nearly straight
    p.x += ( ( n - 0.5 ) * turb + ( n2 - 0.5 ) * 0.25 ) * p.y; // turbulence grows with height, as in a real flame
    float prof = vKind > 1.5 ? mix( 0.68, 0.08, pow( p.y, 0.75 ) ) : vKind > 0.5 ? mix( 0.58, 0.22, pow( p.y, 1.1 ) ) : mix( 0.62, 0.28, pow( p.y, 1.0 ) );
    float body = 1.0 - smoothstep( prof * 0.3, prof * 0.92, abs( p.x ) );
    float heat = clamp( body * ( 1.35 - p.y * 1.15 ) - ( 1.0 - n ) * 0.5, 0.0, 1.0 );
    heat *= smoothstep( 0.0, 0.12, vUv.y ) * ( 1.0 - smoothstep( 0.75, 1.0, p.y ) * 0.35 );
    vec3 col = mix( vec3( 0.85, 0.18, 0.02 ), vec3( 1.0, 0.5, 0.12 ), smoothstep( 0.05, 0.45, heat ) );
    col = mix( col, vec3( 1.0, 0.82, 0.42 ), smoothstep( 0.45, 0.8, heat ) );
    col = mix( col, vec3( 1.0, 0.95, 0.8 ), smoothstep( 0.8, 1.0, heat ) * ( vKind > 1.5 ? 0.45 : 1.0 ) );
    if ( vKind < 1.5 ) col = mix( col, vec3( 0.3, 0.45, 1.0 ), ( 1.0 - smoothstep( 0.0, 0.08, vUv.y ) ) * body * 0.3 ); // the blue root of a candle flame
    float gain = vKind > 1.5 ? 3.4 : vKind > 0.5 ? 5.0 : 7.0;
    gl_FragColor = vec4( col * heat * gain * vFlick, 1.0 );
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`;

const flickerAt = (seed, t) => THREE.MathUtils.clamp(0.82 + 0.18 * Math.sin(t * 12 + seed * 21) * Math.sin(t * 7.1 + seed * 13) + 0.1 * Math.sin(t * 27 + seed * 41), 0.55, 1.15);

export class Flames {
  /** `anchors`: [{ x, y, z, w, h, kind }] with kind 'lamp' | 'shop' | 'forge'. Shop flames burn but borrow no light (the shop lamp light in main.js does that). */
  constructor(scene, anchors = []) {
    this.time = 0;
    this.anchors = anchors.filter((a) => a && Number.isFinite(a.x)).map((a) => ({ ...a, kind: a.kind ?? 'lamp', seed: a.seed ?? a.x * 0.37 + a.z * 0.91 }));
    this.lit = this.anchors.filter((a) => a.kind !== 'shop');
    this.pool = [];
    for (let i = 0; i < 5; i++) {
      const light = new THREE.PointLight('#ffb46b', 0, 17, 2);
      scene.add(light);
      this.pool.push(light);
    }
    if (!this.anchors.length) return;
    const pos = [], uv = [], scale = [], phase = [], kind = [], index = [];
    this.anchors.forEach((a, i) => {
      const base = i * 4;
      for (const [u, v] of [[0, 0], [1, 0], [1, 1], [0, 1]]) {
        pos.push(a.x, a.y, a.z);
        uv.push(u, v);
        scale.push(a.w ?? 0.3, a.h ?? 0.36);
        phase.push(a.seed);
        kind.push(KIND[a.kind] ?? 0);
      }
      index.push(base, base + 1, base + 2, base, base + 2, base + 3);
    });
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    geo.setAttribute('aScale', new THREE.Float32BufferAttribute(scale, 2));
    geo.setAttribute('aPhase', new THREE.Float32BufferAttribute(phase, 1));
    geo.setAttribute('aKind', new THREE.Float32BufferAttribute(kind, 1));
    geo.setIndex(index);
    this.material = new THREE.ShaderMaterial({
      uniforms: { uTime: { value: 0 } },
      vertexShader,
      fragmentShader,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide, // the billboard's turn decides the winding; a flame must burn from every side
      blending: THREE.AdditiveBlending,
    });
    this.mesh = new THREE.Mesh(geo, this.material);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 6;
    this.mesh.castShadow = this.mesh.receiveShadow = false;
    scene.add(this.mesh);
  }

  /** Advances the flames and lends the nearest street lamps and forges their lights. */
  update(dt, camPos) {
    this.time += dt;
    if (this.material) this.material.uniforms.uTime.value = this.time;
    if (!camPos || !this.lit.length) return;
    const near = this.lit
      .map((a) => ({ a, d: (a.x - camPos.x) ** 2 + (a.z - camPos.z) ** 2 }))
      .filter((e) => e.d < 45 * 45)
      .sort((p, q) => p.d - q.d);
    const k = 1 - Math.exp(-10 * dt);
    this.pool.forEach((light, i) => {
      const hit = near[i];
      if (!hit) {
        light.intensity = THREE.MathUtils.damp(light.intensity, 0, 8, dt);
        return;
      }
      const { a } = hit, spec = LIGHTING[a.kind] ?? LIGHTING.lamp;
      light.color.lerp(spec.color, 0.2);
      light.distance = spec.dist;
      light.position.x += (a.x - light.position.x) * k;
      light.position.y += (a.y + (a.h ?? 0.36) * 0.55 - light.position.y) * k;
      light.position.z += (a.z - light.position.z) * k;
      const want = spec.base * flickerAt(a.seed, this.time) * (1 - Math.sqrt(hit.d) / 60);
      light.intensity = THREE.MathUtils.damp(light.intensity, Math.max(0, want), 14, dt);
    });
  }
}
