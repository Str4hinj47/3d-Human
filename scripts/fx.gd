extends Node
## FX autoload: pooled 3D audio, floating damage numbers, spark bursts,
## hit-stop and camera trauma. All content is built in code.

var streams: Dictionary = {}
var players: Array[AudioStreamPlayer3D] = []
var player_idx: int = 0
var trauma: float = 0.0
var glow_texture: ImageTexture

var _numbers: Array[Label3D] = []
var _num_idx: int = 0
var _rng := RandomNumberGenerator.new()
var _hitstop_active: bool = false


func _ready() -> void:
	rng_seed()
	for name in ["swing", "clash", "block", "flesh_hit", "heavy_hit", "roll",
			"spell_cast", "spell_hit", "death", "ui_click", "victory"]:
		var p := "res://assets/audio/%s.wav" % name
		if ResourceLoader.exists(p):
			streams[name] = load(p)
	for i in 12:
		var pl := AudioStreamPlayer3D.new()
		pl.bus = "Master"
		pl.max_distance = 40.0
		pl.unit_size = 2.0
		add_child(pl)
		players.append(pl)
	var wind := AudioStreamPlayer3D.new()
	if ResourceLoader.exists("res://assets/audio/wind_loop.wav"):
		wind.stream = load("res://assets/audio/wind_loop.wav")
	add_child(wind)
	wind.global_position = Vector3.ZERO
	wind.play()
	glow_texture = _make_glow_texture()
	for i in 16:
		var lab := Label3D.new()
		lab.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		lab.font_size = 96
		lab.pixel_size = 0.006
		lab.outline_size = 18
		lab.outline_modulate = Color(0, 0, 0, 0.85)
		lab.no_depth_test = true
		lab.visible = false
		add_child(lab)
		_numbers.append(lab)


func rng_seed() -> void:
	_rng.randomize()


func _make_glow_texture() -> ImageTexture:
	var size := 128
	var img := Image.create(size, size, false, Image.FORMAT_RGBA8)
	var c := size * 0.5
	for y in size:
		for x in size:
			var d := Vector2(x - c, y - c).length() / c
			var a := clampf(1.0 - d, 0.0, 1.0)
			img.set_pixel(x, y, Color(1, 1, 1, a * a))
	return ImageTexture.create_from_image(img)


func play(sound_name: String, at_pos: Vector3 = Vector3.ZERO, volume_db: float = 0.0,
		pitch: float = 1.0) -> void:
	if not streams.has(sound_name):
		return
	var pl: AudioStreamPlayer3D = players[player_idx]
	player_idx = (player_idx + 1) % players.size()
	pl.stream = streams[sound_name]
	pl.global_position = at_pos
	pl.volume_db = volume_db
	pl.pitch_scale = pitch * _rng.randf_range(0.96, 1.04)
	pl.play()


func add_trauma(amount: float) -> void:
	trauma = minf(trauma + amount, 1.0)


func decay_trauma(dt: float) -> float:
	trauma = maxf(trauma - dt * 1.6, 0.0)
	return trauma * trauma


func hit_stop(duration: float = 0.055, scale: float = 0.08) -> void:
	if _hitstop_active or Engine.time_scale != 1.0:
		return
	_hitstop_active = true
	Engine.time_scale = scale
	await get_tree().create_timer(duration, true, false, true).timeout
	Engine.time_scale = 1.0
	_hitstop_active = false


func damage_number(world_pos: Vector3, text: String, color: Color) -> void:
	var lab: Label3D = _numbers[_num_idx]
	_num_idx = (_num_idx + 1) % _numbers.size()
	lab.text = text
	lab.modulate = color
	lab.global_position = world_pos + Vector3(_rng.randf_range(-0.25, 0.25),
			_rng.randf_range(0.0, 0.2), _rng.randf_range(-0.25, 0.25))
	lab.visible = true
	lab.scale = Vector3.ONE * _rng.randf_range(1.5, 1.9)
	var tw := create_tween()
	var start_y: float = lab.global_position.y
	tw.tween_property(lab, "global_position:y", start_y + 0.85, 0.75).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.parallel().tween_property(lab, "modulate:a", 0.0, 0.75).set_delay(0.15)
	tw.tween_callback(func() -> void: lab.visible = false)


func sparks(world_pos: Vector3, color: Color, count: int = 16,
		speed: float = 4.5, size: float = 0.035) -> void:
	var p := GPUParticles3D.new()
	p.amount = count
	p.lifetime = 0.55
	p.one_shot = true
	p.explosiveness = 0.9
	var mat := ParticleProcessMaterial.new()
	mat.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	mat.emission_sphere_radius = 0.08
	mat.direction = Vector3.ZERO
	mat.spread = 180.0
	mat.gravity = Vector3(0, -7.0, 0)
	mat.initial_velocity_min = speed * 0.4
	mat.initial_velocity_max = speed
	mat.damping_min = 1.5
	mat.damping_max = 3.0
	mat.scale_min = 0.6
	mat.scale_max = 1.4
	var grad := Gradient.new()
	grad.set_color(0, color)
	grad.set_color(1, Color(color.r, color.g, color.b, 0.0))
	var gt := GradientTexture1D.new()
	gt.gradient = grad
	mat.color_ramp = gt
	p.process_material = mat
	var mesh := SphereMesh.new()
	mesh.radius = size
	mesh.height = size * 2.0
	mesh.radial_segments = 6
	mesh.rings = 4
	var mm := StandardMaterial3D.new()
	mm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mm.vertex_color_use_as_albedo = true
	mesh.material = mm
	p.draw_pass_1 = mesh
	p.global_position = world_pos
	get_tree().current_scene.add_child(p)
	p.emitting = true
	p.finished.connect(func() -> void: p.queue_free())
