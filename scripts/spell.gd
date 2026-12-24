class_name Spell
extends Area3D
## Soul-bolt projectile: glowing core + light + particle trail. Hit detection
## is manual (distance to opposing characters / pillar markers) to avoid
## collision-layer coupling between the exported scenes.

var dir: Vector3 = Vector3.FORWARD
var speed: float = 18.0
var damage: float = 22.0
var from_player: bool = true
var color: Color = Color(1.0, 0.55, 0.18)
var life: float = 3.0
var _dead: bool = false
var _trail: GPUParticles3D


static func spawn(parent: Node, from: Vector3, direction: Vector3,
		p_from_player: bool, p_damage: float, p_color: Color) -> void:
	var s := Spell.new()
	s.dir = direction.normalized()
	s.from_player = p_from_player
	s.damage = p_damage
	s.color = p_color
	s.global_position = from
	parent.add_child(s)


func _ready() -> void:
	collision_layer = 0
	collision_mask = 0
	monitoring = false
	monitorable = false
	var core := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.085
	sm.height = 0.17
	sm.radial_segments = 14
	sm.rings = 8
	core.mesh = sm
	core.material_override = Humanoid.glowing_mat(color, 3.0)
	add_child(core)
	var glow := Sprite3D.new()
	glow.texture = FX.glow_texture
	glow.pixel_size = 0.006
	glow.scale = Vector3.ONE * 0.85
	glow.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	glow.modulate = Color(color.r, color.g, color.b, 0.85)
	glow.shaded = false
	glow.no_depth_test = false
	add_child(glow)
	var light := OmniLight3D.new()
	light.light_color = color
	light.light_energy = 2.4
	light.omni_range = 5.0
	light.shadow_enabled = false
	add_child(light)
	_trail = GPUParticles3D.new()
	_trail.amount = 30
	_trail.lifetime = 0.42
	_trail.preprocess = 0.2
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	pm.emission_sphere_radius = 0.05
	pm.direction = Vector3.ZERO
	pm.spread = 180.0
	pm.gravity = Vector3.ZERO
	pm.initial_velocity_min = 0.1
	pm.initial_velocity_max = 0.7
	pm.scale_min = 0.5
	pm.scale_max = 1.1
	var grad := Gradient.new()
	grad.set_color(0, Color(color.r, color.g, color.b, 0.9))
	grad.set_color(1, Color(color.r, color.g, color.b, 0.0))
	var gt := GradientTexture1D.new()
	gt.gradient = grad
	pm.color_ramp = gt
	_trail.process_material = pm
	var qm := SphereMesh.new()
	qm.radius = 0.045
	qm.height = 0.09
	qm.radial_segments = 6
	qm.rings = 4
	var mm := StandardMaterial3D.new()
	mm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mm.vertex_color_use_as_albedo = true
	mm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	qm.material = mm
	_trail.draw_pass_1 = qm
	add_child(_trail)


func _physics_process(delta: float) -> void:
	if _dead:
		return
	life -= delta
	global_position += dir * speed * delta
	# characters
	var group_name := "enemies" if from_player else "players"
	for node in get_tree().get_nodes_in_group(group_name):
		var c := node as Humanoid
		if c == null or not c.alive:
			continue
		var center: Vector3 = c.global_position + Vector3.UP * 1.05
		if global_position.distance_to(center) < 0.95:
			c.call("take_damage", damage, global_position - dir * 2.0, "spell")
			_impact(c.global_position + Vector3.UP * 1.1)
			return
	# pillars (markers placed by the arena builder)
	for node in get_tree().get_nodes_in_group("pillars"):
		var m := node as Node3D
		if m and global_position.distance_to(m.global_position + Vector3.UP * 1.4) < 1.15:
			_impact(global_position)
			return
	var flat := Vector2(global_position.x, global_position.z)
	if life <= 0.0 or global_position.y < 0.08 or flat.length() > 24.6:
		_impact(global_position)


func _impact(at_pos: Vector3) -> void:
	if _dead:
		return
	_dead = true
	FX.sparks(at_pos, color, 26, 6.0, 0.045)
	FX.play("spell_hit", at_pos, -3.0, randf_range(0.92, 1.08))
	queue_free()
