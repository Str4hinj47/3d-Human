shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, specular_schlick_ggx;

// EMBERFALL grass cards (MultiMesh): alpha-scissored blade texture, wind sway
// travelling waves phased by world position, root-to-tip gradient and a
// per-instance tint hash. Technique adapted from the MIT-licensed
// SimpleGrassTextured project (IcterusGames, 2023) and the per-blade
// wind/clumping approach of 2Retr0/GodotGrass (MIT) — see docs/OPEN_WORLD.md.

uniform sampler2D blade_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform float alpha_threshold = 0.42;
uniform float wind_strength = 0.30;
uniform float wind_speed = 1.15;
uniform vec3 root_tint = vec3(0.62, 0.66, 0.55);
uniform vec3 tip_tint = vec3(1.18, 1.12, 0.92);

varying float v_hash;
varying float v_h;

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void vertex() {
	v_h = 1.0 - UV.y;
	v_hash = hash12(floor(NODE_POSITION_WORLD.xz * 3.7));
	float bend = v_h * v_h;
	float ph = dot(NODE_POSITION_WORLD.xz, vec2(0.11, 0.16));
	float gust = sin(TIME * wind_speed + ph) * 0.6 +
			sin(TIME * wind_speed * 2.17 + ph * 1.71) * 0.28 +
			sin(TIME * wind_speed * 0.43 + ph * 0.37) * 0.45;
	VERTEX.x += gust * wind_strength * bend * 0.55;
	VERTEX.z += cos(TIME * wind_speed * 0.83 + ph * 1.31) * wind_strength * bend * 0.38;
	VERTEX.y -= abs(gust) * wind_strength * bend * 0.12;
}

void fragment() {
	vec4 tex = texture(blade_tex, UV);
	if (tex.a < alpha_threshold) {
		discard;
	}
	vec3 graded = mix(root_tint, tip_tint, v_h * v_h);
	float tint_mix = 0.82 + v_hash * 0.36;
	ALBEDO = tex.rgb * graded * tint_mix;
	ROUGHNESS = 0.92;
	SPECULAR = 0.18;
}
