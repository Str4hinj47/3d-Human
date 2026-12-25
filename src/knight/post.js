import * as THREE from 'three';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { shared } from './land.js';

// What happens to the picture after the scene is drawn: dust in the air with the sun coming through it,
// darker creases where things meet, and a glow round whatever is very bright.
//
//   high    all of it, and the puddles mirror the yard
//   medium  the same with fewer samples, and no mirror
//   low     none of it: straight to the screen
export const QUALITIES = ['high', 'medium', 'low'];
const LEVELS = 6; // of glow, each half the size of the one before

const vertexShader = 'varying vec2 at; void main() { at = uv; gl_Position = vec4( position.xy, 0.0, 1.0 ); }';
const quadOf = (fragmentShader, uniforms, more = {}) =>
  new FullScreenQuad(new THREE.ShaderMaterial({ vertexShader, fragmentShader, uniforms, depthTest: false, depthWrite: false, toneMapped: false, ...more }));

// Half size. Red: sunlight thrown back by the dust; green: how much of the scene comes through it;
// blue: how open a spot is; alpha: distance.
const AIR = `
  uniform highp sampler2D depths; uniform highp sampler2DShadow shade;
  uniform mat4 toWorld, toSun, unproject; uniform vec3 eye, sun; uniform vec2 texel; uniform float time, tall, base;
  uniform mediump sampler2DShadow treeShade; uniform mat4 treeAt;
  varying vec2 at;
  float hash( vec2 p ) { p = fract( p * vec2( 123.34, 345.45 ) ); p += dot( p, p + 34.345 ); return fract( p.x * p.y ); }
  float noise( vec2 p ) { vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f );
    return mix( mix( hash( i ), hash( i + vec2( 1, 0 ) ), f.x ), mix( hash( i + vec2( 0, 1 ) ), hash( i + 1.0 ), f.x ), f.y ); }
  vec3 spot( vec2 uv ) { vec4 p = unproject * vec4( vec3( uv, texture2D( depths, uv ).r ) * 2.0 - 1.0, 1.0 ); return p.xyz / p.w; }
  void main() {
    float raw = texture2D( depths, at ).r;
    vec3 p = spot( at );
    float far = length( p );
    // a pattern that a 4 x 4 blur takes away again
    vec2 cell = mod( floor( gl_FragCoord.xy ), 4.0 );
    float jitter = ( mod( cell.x * 5.0 + cell.y * 9.0 + floor( cell.x * 0.5 ) * 3.0, 16.0 ) + 0.5 ) / 16.0;

    float open = 1.0;
    #if CREASES > 0
    if ( raw < 1.0 && - p.z < 46.0 ) {
      vec3 l = p - spot( at - vec2( texel.x, 0.0 ) ), r = spot( at + vec2( texel.x, 0.0 ) ) - p;
      vec3 d = p - spot( at - vec2( 0.0, texel.y ) ), u = spot( at + vec2( 0.0, texel.y ) ) - p;
      vec3 n = normalize( cross( abs( l.z ) < abs( r.z ) ? l : r, abs( d.z ) < abs( u.z ) ? d : u ) );
      // two scales of occlusion from the depth alone: tight samples ground contact (feet, sills, kerbs),
      // wide samples darken the broader hollows (wall bases, arch mouths, lanes between houses)
      float sum = 0.0;
      for ( int i = 0; i < CREASES; i ++ ) {
        bool wide = i >= CREASES / 2;
        float reach = wide ? 2.3 : 0.45;
        float k = ( float( i % max( CREASES / 2, 1 ) ) + jitter ) / float( max( CREASES / 2, 1 ) );
        float a = ( float( i ) * 2.4 + jitter * 6.2832 );
        float size = min( 0.3, reach * tall / - p.z ); // on the screen
        vec3 v = spot( at + vec2( cos( a ) * texel.x / texel.y, sin( a ) ) * size * k ) - p;
        float vv = dot( v, v );
        sum += ( wide ? 0.55 : 1.0 ) * max( 0.0, dot( v, n ) - 0.012 + p.z * 0.0012 ) / ( vv + 0.012 ) * smoothstep( reach * reach, 0.0, vv );
      }
      open = clamp( 1.0 - sum * 0.42 / ( float( CREASES ) * 0.78 ), 0.0, 1.0 );
    }
    #endif

    vec3 way = normalize( ( toWorld * vec4( p, 0.0 ) ).xyz );
    float end = min( raw < 1.0 ? far : 60.0, 46.0 );
    float stride = end / float( STEPS );
    float through = 1.0, lit = 0.0;
    for ( int i = 0; i < STEPS; i ++ ) {
      vec3 q = eye + way * stride * ( float( i ) + jitter );
      float dust = exp( - max( 0.0, q.y - base ) / 5.5 );
      dust *= 0.45 + 1.1 * noise( q.xz * 0.33 + vec2( time * 0.11, q.y * 0.5 - time * 0.05 ) );
      float thick = 0.0036 * dust * stride;
      vec4 s = toSun * vec4( q, 1.0 );
      float sunny = s.x > 0.0 && s.x < 1.0 && s.y > 0.0 && s.y < 1.0 ? texture( shade, vec3( s.xy, s.z - 0.0006 ) ) : 1.0;
      s = treeAt * vec4( q, 1.0 );
      if ( s.x > 0.0 && s.x < 1.0 && s.y > 0.0 && s.y < 1.0 ) sunny *= texture( treeShade, s.xyz );
      lit += through * thick * sunny;
      through *= 1.0 - thick;
    }
    // dust throws most of the light onwards: far brighter when looking towards the sun
    float c = dot( way, sun ), g = 0.6;
    lit *= 0.006 + 0.17 * ( 1.0 - g * g ) / pow( 1.0 + g * g - 2.0 * g * c, 1.5 );
    gl_FragColor = vec4( lit, through, open, min( far, 100.0 ) );
  }`;

const SMOOTH = `
  uniform sampler2D air; uniform vec2 texel; varying vec2 at;
  void main() {
    float d = texture2D( air, at ).a;
    vec4 sum = vec4( 0.0 );
    for ( int x = 0; x < 4; x ++ ) for ( int y = 0; y < 4; y ++ ) {
      vec4 t = texture2D( air, at + ( vec2( x, y ) - 1.5 ) * texel );
      sum += vec4( t.rgb, 1.0 ) * ( exp( - abs( t.a - d ) * 9.0 / ( 0.3 + d * 0.12 ) ) + 0.0001 );
    }
    gl_FragColor = vec4( sum.rgb / sum.a, d );
  }`;

// 13 taps on the way down; the first time also keeps only what is bright and tames single hot dots
const DOWN = `
  uniform sampler2D from; uniform vec2 texel; uniform bool first; varying vec2 at;
  vec3 tap( float x, float y ) { return min( texture2D( from, at + vec2( x, y ) * texel ).rgb, vec3( 24.0 ) ); }
  vec4 calm( vec3 c ) { float w = first ? 1.0 / ( 1.0 + max( c.r, max( c.g, c.b ) ) ) : 1.0; return vec4( c, 1.0 ) * w; }
  void main() {
    vec3 a = tap( -2.0, 2.0 ), b = tap( 0.0, 2.0 ), c = tap( 2.0, 2.0 ), d = tap( -2.0, 0.0 ), e = tap( 0.0, 0.0 ), f = tap( 2.0, 0.0 );
    vec3 g = tap( -2.0, -2.0 ), h = tap( 0.0, -2.0 ), i = tap( 2.0, -2.0 );
    vec4 s = calm( ( tap( -1.0, 1.0 ) + tap( 1.0, 1.0 ) + tap( -1.0, -1.0 ) + tap( 1.0, -1.0 ) ) * 0.25 ) * 0.5;
    s += ( calm( ( a + b + d + e ) * 0.25 ) + calm( ( b + c + e + f ) * 0.25 ) + calm( ( d + e + g + h ) * 0.25 ) + calm( ( e + f + h + i ) * 0.25 ) ) * 0.125;
    vec3 o = s.rgb / s.a;
    if ( first ) { float m = max( o.r, max( o.g, o.b ) ); o *= smoothstep( 1.3, 3.6, m ); }
    gl_FragColor = vec4( o, 1.0 );
  }`;
const UP = `
  uniform sampler2D from; uniform vec2 texel; uniform float gain; varying vec2 at;
  void main() {
    vec3 s = texture2D( from, at ).rgb * 4.0;
    for ( int i = 0; i < 4; i ++ ) {
      vec2 k = vec2( i < 2 ? -1.0 : 1.0, i % 2 == 0 ? -1.0 : 1.0 );
      s += texture2D( from, at + k * texel ).rgb + texture2D( from, at + ( i < 2 ? vec2( k.y, 0.0 ) : vec2( 0.0, k.y ) ) * texel ).rgb * 2.0;
    }
    gl_FragColor = vec4( s / 16.0 * gain, 1.0 );
  }`;

const LAST = `
  uniform sampler2D view, air, glow; uniform highp sampler2D depths; uniform mat4 unproject; uniform vec2 half_; uniform vec3 sunColour, skyColour;
  varying vec2 at;
  #include <common>
  void main() {
    vec3 c = texture2D( view, at ).rgb;
    vec4 p = unproject * vec4( vec3( at, texture2D( depths, at ).r ) * 2.0 - 1.0, 1.0 );
    float d = min( length( p.xyz / p.w ), 100.0 );
    // from half size to full, without running over edges
    vec2 g = at * half_ - 0.5, f = fract( g ), o = ( floor( g ) + 0.5 ) / half_;
    vec4 sum = vec4( 0.0 );
    for ( int i = 0; i < 4; i ++ ) {
      vec2 k = vec2( i % 2, i / 2 );
      vec4 t = texture2D( air, o + k / half_ );
      vec2 b = mix( 1.0 - f, f, k );
      sum += vec4( t.rgb, 1.0 ) * ( b.x * b.y + 0.001 ) * ( exp( - abs( t.a - d ) * 9.0 / ( 0.3 + d * 0.12 ) ) + 0.0001 );
    }
    vec3 a = sum.rgb / sum.a;
    c *= mix( a.b, 1.0, 0.45 * smoothstep( 0.35, 1.6, luminance( c ) ) ); // the sun reaches into creases, the sky does not
    c = c * a.g + sunColour * a.r + skyColour * ( 1.0 - a.g );
    c = max( vec3( 0.0 ), c - 0.004 );
    c += texture2D( glow, at ).rgb;
    vec2 v = at - 0.5;
    c *= 1.0 - dot( v, v ) * 0.38;
    gl_FragColor = vec4( c, 1.0 );
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    gl_FragColor.rgb += ( rand( gl_FragCoord.xy ) - 0.5 ) / 255.0; // hides steps in the sky
  }`;

export function createPost(renderer, scene, camera, { sun, setMirror, touch }) {
  let quality = 'low';
  let t = null; // everything that depends on the size
  const size = new THREE.Vector2();
  const at = (w, h, o) => new THREE.WebGLRenderTarget(Math.max(1, Math.round(w)), Math.max(1, Math.round(h)), { type: THREE.HalfFloatType, depthBuffer: false, ...o });
  const v2 = () => ({ value: new THREE.Vector2() });
  const unproject = { value: camera.projectionMatrixInverse };
  const depths = { value: null };
  const air = quadOf(AIR, {
    depths, unproject, shade: { value: null }, toWorld: { value: camera.matrixWorld }, toSun: { value: sun.shadow.matrix }, eye: { value: camera.position },
    sun: { value: sun.position.clone().normalize() }, texel: v2(), time: { value: 0 }, tall: { value: 1 }, base: { value: 0 }, treeShade: shared.treeShade, treeAt: shared.treeAt,
  }, { defines: { STEPS: 20, CREASES: 0 } });
  const smooth = quadOf(SMOOTH, { air: { value: null }, texel: v2() });
  const down = quadOf(DOWN, { from: { value: null }, texel: v2(), first: { value: true } });
  const up = quadOf(UP, { from: { value: null }, texel: v2(), gain: { value: 1 } }, { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor });
  const last = quadOf(LAST, {
    view: { value: null }, depths, unproject, air: { value: null }, glow: { value: null }, half_: v2(),
    sunColour: { value: sun.color.clone().multiplyScalar(sun.intensity) }, skyColour: { value: new THREE.Color(0.07, 0.075, 0.085) },
  }, { toneMapped: true });

  function free() {
    if (!t) return;
    t.view.depthTexture.dispose();
    for (const x of [t.view, t.air, t.calm, ...t.glow]) x.dispose();
    t = null;
  }
  function build() {
    free();
    if (quality === 'low') return;
    renderer.getDrawingBufferSize(size);
    const { x: w, y: h } = size;
    t = {
      view: at(w, h, { samples: touch ? 2 : 4, depthBuffer: true, depthTexture: new THREE.DepthTexture(w, h, THREE.UnsignedIntType) }),
      air: at(w / 2, h / 2),
      calm: at(w / 2, h / 2),
      glow: Array.from({ length: LEVELS }, (_, i) => at(w / 2 ** (i + 1), h / 2 ** (i + 1))),
    };
  }
  function pass(quad, target) {
    renderer.setRenderTarget(target);
    quad.render(renderer);
  }

  return {
    get quality() {
      return quality;
    },
    set quality(q) {
      quality = q;
      const high = q === 'high';
      Object.assign(air.material.defines, { STEPS: high ? 24 : 12, CREASES: high ? 16 : 8 });
      air.material.needsUpdate = true;
      setMirror(high);
      build();
    },
    resize: build,
    /** The target the scene is drawn into: shaders compiled ahead have to be compiled for it. */
    get target() {
      return t?.view ?? null;
    },
    render(time, base = 0) {
      if (!t) {
        renderer.setRenderTarget(null);
        return renderer.render(scene, camera);
      }
      renderer.setRenderTarget(t.view);
      renderer.render(scene, camera);

      const clear = renderer.autoClear;
      renderer.autoClear = false;
      depths.value = t.view.depthTexture;
      let u = air.material.uniforms;
      u.shade.value = sun.shadow.map.depthTexture;
      u.time.value = time;
      u.base.value = base;
      u.texel.value.set(1 / t.air.width, 1 / t.air.height);
      u.tall.value = camera.projectionMatrix.elements[5] / 2;
      pass(air, t.air);
      u = smooth.material.uniforms;
      u.air.value = t.air.texture;
      u.texel.value.set(1 / t.air.width, 1 / t.air.height);
      pass(smooth, t.calm);

      let from = t.view;
      u = down.material.uniforms;
      for (const to of t.glow) {
        u.first.value = from === t.view;
        u.from.value = from.texture;
        u.texel.value.set(1 / from.width, 1 / from.height);
        pass(down, to);
        from = to;
      }
      u = up.material.uniforms;
      for (let i = LEVELS - 1; i > 0; i--) {
        u.from.value = t.glow[i].texture;
        u.texel.value.set(1 / t.glow[i].width, 1 / t.glow[i].height);
        u.gain.value = i === 1 ? 0.3 : 0.85;
        // the first level holds the bright spots themselves: only a hint of them is added again
        if (i === 1) {
          renderer.setRenderTarget(t.glow[0]);
          renderer.clearColor();
        }
        pass(up, t.glow[i - 1]);
      }

      u = last.material.uniforms;
      u.view.value = t.view.texture;
      u.air.value = t.calm.texture;
      u.glow.value = t.glow[0].texture;
      u.half_.value.set(t.air.width, t.air.height);
      pass(last, null);
      renderer.autoClear = clear;
    },
  };
}

/** What the puddles see: the scene from below the ground, at half size. */
export function createMirror(renderer, scene, camera, ground, hidden) {
  const target = new THREE.WebGLRenderTarget(16, 16, { type: THREE.HalfFloatType, samples: 2 });
  const eye = new THREE.PerspectiveCamera();
  const size = new THREE.Vector2();
  const forward = new THREE.Vector3();
  const plane = new THREE.Plane();
  const clip = new THREE.Vector4();
  const q = new THREE.Vector4();
  const matrix = new THREE.Matrix4();
  const HALF = new THREE.Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
  return {
    texture: target.texture,
    matrix,
    render() {
      renderer.getDrawingBufferSize(size).multiplyScalar(0.5).round();
      target.setSize(size.x, size.y);
      camera.getWorldDirection(forward);
      eye.position.copy(camera.position);
      eye.position.y *= -1;
      eye.up.setFromMatrixColumn(camera.matrixWorld, 1);
      eye.up.y *= -1;
      eye.up.negate();
      forward.y *= -1;
      eye.lookAt(forward.add(eye.position));
      eye.updateMatrixWorld();
      eye.projectionMatrix.copy(camera.projectionMatrix);
      matrix.copy(HALF).multiply(eye.projectionMatrix).multiply(eye.matrixWorldInverse);
      // nothing from under the ground: its plane becomes the near plane (Lengyel)
      plane.normal.set(0, 1, 0);
      plane.constant = 0;
      plane.applyMatrix4(eye.matrixWorldInverse);
      clip.set(plane.normal.x, plane.normal.y, plane.normal.z, plane.constant);
      const e = eye.projectionMatrix.elements;
      q.set((Math.sign(clip.x) + e[8]) / e[0], (Math.sign(clip.y) + e[9]) / e[5], -1, (1 + e[10]) / e[14]);
      clip.multiplyScalar(2 / clip.dot(q));
      e[2] = clip.x;
      e[6] = clip.y;
      e[10] = clip.z + 1;
      e[14] = clip.w;
      eye.projectionMatrixInverse.copy(eye.projectionMatrix).invert();

      ground.visible = false;
      const shown = hidden.filter((o) => o.visible);
      for (const o of shown) o.visible = false;
      const auto = renderer.shadowMap.autoUpdate;
      renderer.shadowMap.autoUpdate = false;
      renderer.setRenderTarget(target);
      renderer.render(scene, eye);
      renderer.shadowMap.autoUpdate = auto;
      ground.visible = true;
      for (const o of shown) o.visible = true;
    },
  };
}
