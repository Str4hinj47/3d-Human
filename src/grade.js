import * as THREE from 'three';

/** AgX keeps bright cloth and skin from burning out but is flat on its own: add contrast, colour and a white balance. */
export function grade({ contrast = 1.24, colour = 1.08, balance = [1, 1, 1] } = {}) {
  const f = (x) => x.toFixed(4);
  THREE.ShaderChunk.tonemapping_pars_fragment = THREE.ShaderChunk.tonemapping_pars_fragment
    .replace(
      'color = agxDefaultContrastApprox( color );',
      `color = agxDefaultContrastApprox( color );
  color = pow( color, vec3( ${f(contrast)} ) );
  color = max( vec3( 0.0 ), mix( vec3( dot( color, vec3( 0.2126, 0.7152, 0.0722 ) ) ), color, ${f(colour)} ) );`,
    )
    .replace(/(vec3 AgXToneMapping\( vec3 color \) \{)/, `$1\n  color *= vec3( ${balance.map(f).join(', ')} );`);
}
