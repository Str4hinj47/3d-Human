class_name Humanoid
extends CharacterBody3D
## Base for player & enemies: builds a skinned CC0 human (Quaternius Universal
## Base Character), merges the CC0 Universal Animation Library clips onto its
## identical 65-joint skeleton, derives rest-facing / bone-space attachment
## offsets from the skeleton itself (no convention guessing), and equips gear
## (sword / shield / helmet / limb armour / cape) via bone followers that are
## children of the Skeleton3D, updated from bone_pose_changed + _process.

signal died(who: Humanoid)
signal damaged(amount: float, from_pos: Vector3, kind: String)

const UAL_PATHS: Array[String] = [
	"res://assets/models/ual1.glb",
	"res://assets/models/ual2.glb",
]
const WANTED_CLIPS: Array[String] = [
	"Idle_Loop", "Walk_Loop", "Walk_Formal_Loop", "Jog_Fwd_Loop", "Sprint_Loop",
	"Sword_Idle", "Sword_Attack", "Sword_Regular_A", "Sword_Regular_B",
	"Sword_Regular_C", "Sword_Regular_A_Rec", "Sword_Regular_B_Rec",
	"Sword_Regular_C_Rec", "Sword_Regular_Combo", "Sword_Heavy_Combo",
	"Sword_Block", "Sword_Dash", "Roll", "Hit_Chest", "Hit_Head",
	"Hit_Knockback", "Death01", "Punch_Jab", "Punch_Cross", "Melee_Hook",
	"Melee_Hook_Rec", "Shield_Dash", "Shield_OneShot", "Idle_Shield_Loop",
	"Idle_Shield_Break", "Spell_Simple_Enter", "Spell_Simple_Idle_Loop",
	"Spell_Simple_Shoot", "Spell_Simple_Exit", "Jump_Start", "Jump_Loop",
	"Jump_Land", "Crouch_Idle_Loop", "Crouch_Fwd_Loop", "Dance_Loop",
	"Idle_Torch_Loop", "Idle_FoldArms_Loop", "Idle_No_Loop", "Interact",
	"Zombie_Walk_Fwd_Loop", "Zombie_Idle_Loop", "Zombie_Scratch",
	"OverhandThrow", "NinjaJump_Start", "NinjaJump_Idle_Loop",
	"NinjaJump_Land", "LayToIdle",
]
const LOOP_CLIPS: Array[String] = [
	"Idle_Loop", "Walk_Loop", "Walk_Formal_Loop", "Jog_Fwd_Loop", "Sprint_Loop",
	"Sword_Idle", "Sword_Block", "Spell_Simple_Idle_Loop", "Crouch_Idle_Loop",
	"Crouch_Fwd_Loop", "Dance_Loop", "Idle_Torch_Loop", "Idle_FoldArms_Loop",
	"Idle_Shield_Loop", "Zombie_Walk_Fwd_Loop", "Zombie_Idle_Loop",
	"NinjaJump_Idle_Loop", "Jump_Loop",
]

static var _source_clips: Dictionary = {}

var max_hp: float = 100.0
var hp: float = 100.0
var alive: bool = true
var combat_stance: bool = true
var gravity_amount: float = 24.0
var knockback_velocity: Vector3 = Vector3.ZERO

var skeleton: Skeleton3D
var anim_player: AnimationPlayer
var visual: Node3D
var rest_facing: Vector3 = Vector3(0, 0, 1)
var display_name: String = ""

var _current_clip: String = ""
var _clip_lengths: Dictionary = {}
var _followers: Array[Dictionary] = []
var _hair_node: Node3D = null
var _hair_bone: int = -1
var _hair_bind_offset: Transform3D = Transform3D.IDENTITY
var _eyes_center_skel: Vector3 = Vector3.ZERO
var _diag_done: bool = false
var _bar_root: Node3D = null
var _hp_fg: Sprite3D = null
var _name_label: Label3D = null


# --------------------------------------------------------------- static utils
static func metal_mat(c: Color, rough: float = 0.38) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.metallic = 0.9
	m.roughness = rough
	return m


static func cloth_mat(c: Color, double_sided: bool = false) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 0.92
	m.metallic = 0.0
	if double_sided:
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


static func glowing_mat(c: Color, energy: float = 2.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.emission_enabled = true
	m.emission = c
	m.emission_energy_multiplier = energy
	return m


static func _find_animation_player(root: Node) -> AnimationPlayer:
	if root is AnimationPlayer:
		return root
	for ch in root.get_children():
		var r := _find_animation_player(ch)
		if r:
			return r
	return null


static func _collect_animation_players(n: Node, out: Array[AnimationPlayer]) -> void:
	if n is AnimationPlayer:
		out.append(n as AnimationPlayer)
	for ch in n.get_children():
		_collect_animation_players(ch, out)


static func _load_source_clips() -> void:
	if not _source_clips.is_empty():
		return
	for path in UAL_PATHS:
		if not ResourceLoader.exists(path):
			push_warning("Missing animation library: " + path)
			continue
		var ps: PackedScene = load(path)
		var inst: Node = ps.instantiate()
		var players: Array[AnimationPlayer] = []
		_collect_animation_players(inst, players)
		for ap in players:
			var libs: Array[String] = [""]
			if ap.has_method("get_animation_library_list"):
				var listed: PackedStringArray = ap.get_animation_library_list()
				if not listed.is_empty():
					libs.clear()
					for l in listed:
						libs.append(l)
			for lib_name in libs:
				if not ap.has_animation_library(lib_name):
					continue
				var lib: AnimationLibrary = ap.get_animation_library(lib_name)
				for clip in lib.get_animation_list():
					if not _source_clips.has(clip):
						_source_clips[clip] = lib.get_animation(clip)
		inst.free()


# --------------------------------------------------------------------- setup
func setup(model_path: String, hair_path: String, tint: Color,
		gear: Dictionary, p_display_name: String = "") -> void:
	display_name = p_display_name
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.38
	cap.height = 1.75
	cs.shape = cap
	cs.position = Vector3(0, 0.9, 0)
	add_child(cs)
	floor_snap_length = 0.7

	visual = (load(model_path) as PackedScene).instantiate() as Node3D
	add_child(visual)
	skeleton = _find_skeleton(visual)
	if skeleton == null:
		push_error("No Skeleton3D in " + model_path)
		return
	rest_facing = _compute_rest_facing()
	_load_source_clips()
	anim_player = AnimationPlayer.new()
	visual.add_child(anim_player)
	anim_player.add_animation_library("", _build_library())
	if tint != Color.WHITE:
		_apply_tint(tint)
	skeleton.bone_pose_changed.connect(_on_bone_pose_changed)
	if hair_path != "":
		_add_hair(hair_path)
	_build_gear(gear)
	_build_nameplate()
	_print_diagnostics()


func _build_nameplate() -> void:
	_bar_root = Node3D.new()
	_bar_root.position = Vector3(0, 2.08, 0)
	add_child(_bar_root)
	var img := Image.create(64, 10, false, Image.FORMAT_RGBA8)
	img.fill(Color.WHITE)
	var tex := ImageTexture.create_from_image(img)
	var bg := Sprite3D.new()
	bg.texture = tex
	bg.pixel_size = 0.0018
	bg.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	bg.shaded = false
	bg.no_depth_test = true
	bg.modulate = Color(0.08, 0.06, 0.06, 0.85)
	bg.render_priority = 1
	_bar_root.add_child(bg)
	_hp_fg = Sprite3D.new()
	_hp_fg.texture = tex
	_hp_fg.pixel_size = 0.0018
	_hp_fg.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_hp_fg.shaded = false
	_hp_fg.no_depth_test = true
	_hp_fg.centered = false
	_hp_fg.position = Vector3(-0.0575, 0, 0)
	_hp_fg.modulate = Color(0.78, 0.16, 0.12, 0.95)
	_hp_fg.render_priority = 2
	_bar_root.add_child(_hp_fg)
	if display_name != "":
		_name_label = Label3D.new()
		_name_label.text = display_name
		_name_label.font_size = 64
		_name_label.pixel_size = 0.0035
		_name_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		_name_label.modulate = Color(0.88, 0.85, 0.8)
		_name_label.outline_size = 12
		_name_label.outline_modulate = Color(0, 0, 0, 0.8)
		_name_label.no_depth_test = true
		_name_label.position = Vector3(0, 0.11, 0)
		_bar_root.add_child(_name_label)


func _skel_global() -> Transform3D:
	if skeleton.is_inside_tree():
		return skeleton.global_transform
	return Transform3D.IDENTITY


func _find_skeleton(root: Node) -> Skeleton3D:
	if root is Skeleton3D:
		return root
	for ch in root.get_children():
		var r := _find_skeleton(ch)
		if r:
			return r
	return null


func _find_named(root: Node, node_name: String) -> Node:
	if root.name == node_name:
		return root
	for ch in root.get_children():
		var r := _find_named(ch, node_name)
		if r:
			return r
	return null


func _compute_rest_facing() -> Vector3:
	var head_idx := skeleton.find_bone("Head")
	if head_idx < 0:
		return Vector3(0, 0, 1)
	var head_rest: Vector3 = skeleton.get_bone_rest(head_idx).origin
	_eyes_center_skel = head_rest
	var eyes := _find_named(visual, "Eyes") as MeshInstance3D
	if eyes and eyes.mesh:
		_eyes_center_skel = eyes.mesh.get_aabb().get_center()
	var off: Vector3 = _eyes_center_skel - head_rest
	off.y = 0.0
	if off.length() < 0.001:
		return Vector3(0, 0, 1)
	var facing_world: Vector3 = _skel_global().basis * off.normalized()
	facing_world.y = 0.0
	return facing_world.normalized()


func _build_library() -> AnimationLibrary:
	var lib := AnimationLibrary.new()
	var target_prefix: String = String(visual.get_path_to(skeleton))
	for clip in WANTED_CLIPS:
		if not _source_clips.has(clip):
			continue
		var src: Animation = _source_clips[clip]
		var anim: Animation = src.duplicate()
		for i in anim.get_track_count():
			var p := anim.track_get_path(i)
			if p.get_subname_count() > 0:
				var bone := String(p.get_subname(0))
				anim.track_set_path(i, NodePath(target_prefix + ":" + bone))
		if clip in LOOP_CLIPS:
			anim.loop_mode = Animation.LOOP_LINEAR
		lib.add_animation(clip, anim)
		_clip_lengths[clip] = anim.length
	var missing: Array[String] = []
	for clip in WANTED_CLIPS:
		if not lib.has_animation(clip):
			missing.append(clip)
	if not missing.is_empty():
		print("DIAG missing wanted clips: ", missing)
	return lib


## Recolour a subtree's materials (replace alpha channel too; used for hair).
func _tint_override(root: Node, col: Color) -> void:
	var cache: Dictionary = {}
	var stack: Array[Node] = [root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		if n is MeshInstance3D:
			var mi := n as MeshInstance3D
			if mi.mesh:
				for s in mi.mesh.get_surface_count():
					var orig: Material = mi.mesh.surface_get_material(s)
					if orig == null:
						continue
					if not cache.has(orig):
						var dup: Material = orig.duplicate()
						if dup is BaseMaterial3D:
							var bm := dup as BaseMaterial3D
							bm.albedo_color = col * Color(1, 1, 1, bm.albedo_color.a)
						cache[orig] = dup
					mi.set_surface_override_material(s, cache[orig])
		for ch in n.get_children():
			stack.append(ch)


func _apply_tint(tint: Color) -> void:
	var cache: Dictionary = {}
	var stack: Array[Node] = [visual]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		if n is MeshInstance3D:
			var mi := n as MeshInstance3D
			if mi.mesh:
				for s in mi.mesh.get_surface_count():
					var orig: Material = mi.mesh.surface_get_material(s)
					if orig == null:
						continue
					if not cache.has(orig):
						var dup: Material = orig.duplicate()
						if dup is BaseMaterial3D:
							var bm := dup as BaseMaterial3D
							bm.albedo_color = bm.albedo_color * tint
						cache[orig] = dup
					mi.set_surface_override_material(s, cache[orig])
		for ch in n.get_children():
			stack.append(ch)


# --------------------------------------------------------------- bone helpers
func _bone_chain_transform(idx: int, rest: bool) -> Transform3D:
	var t: Transform3D = skeleton.get_bone_rest(idx) if rest else skeleton.get_bone_pose(idx)
	var p: int = skeleton.get_bone_parent(idx)
	while p != -1:
		t = (skeleton.get_bone_rest(p) if rest else skeleton.get_bone_pose(p)) * t
		p = skeleton.get_bone_parent(p)
	return t


func bone_pose_in_skeleton(bone_name: String) -> Transform3D:
	var idx := skeleton.find_bone(bone_name)
	if idx < 0:
		return Transform3D.IDENTITY
	return _bone_chain_transform(idx, false)


func get_bone_global_position(bone_name: String) -> Vector3:
	if skeleton == null:
		return global_position + Vector3.UP * 1.4
	return _skel_global() * bone_pose_in_skeleton(bone_name).origin


func _skel_dir_to_bone(bone_idx: int, dir_skel: Vector3) -> Vector3:
	var rest := _bone_chain_transform(bone_idx, true)
	return (rest.basis.inverse() * dir_skel).normalized()


func _child_dir_bone_space(bone_name: String, child_name: String) -> Vector3:
	var bi := skeleton.find_bone(bone_name)
	var ci := skeleton.find_bone(child_name)
	if bi < 0 or ci < 0:
		return Vector3.RIGHT
	# NOTE: raw get_bone_rest origins live in PARENT-bone space, so diffing
	# them mixes spaces and produced garbage gear directions. Accumulate the
	# full rest chains for skeleton-space origins, then rotate into bone space.
	var rest_b := _bone_chain_transform(bi, true)
	var rest_c := _bone_chain_transform(ci, true)
	var dir_skel: Vector3 = (rest_c.origin - rest_b.origin).normalized()
	return (rest_b.basis.inverse() * dir_skel).normalized()


func yaw_for_direction(dir: Vector3) -> float:
	return atan2(dir.x, dir.z) - atan2(rest_facing.x, rest_facing.z)


func face_direction(dir: Vector3, delta: float, turn_rate: float = 10.0) -> void:
	if dir.length() < 0.001:
		return
	var target := yaw_for_direction(dir.normalized())
	var w := 1.0 - exp(-turn_rate * delta)
	rotation.y = lerp_angle(rotation.y, target, w)


func facing_vector() -> Vector3:
	return (global_transform.basis * rest_facing).normalized()


# ----------------------------------------------------------------- animation
func play_anim(clip: String, blend: float = 0.15, speed: float = 1.0) -> void:
	if anim_player == null or not anim_player.has_animation(clip):
		return
	if _current_clip == clip and anim_player.is_playing():
		anim_player.speed_scale = speed
		return
	_current_clip = clip
	anim_player.play(clip, blend, speed)


func stop_anim(blend: float = 0.12) -> void:
	if anim_player and anim_player.is_playing():
		anim_player.stop(blend)
		_current_clip = ""


func current_clip() -> String:
	return _current_clip


func clip_length(clip: String) -> float:
	return float(_clip_lengths.get(clip, 0.0))


func is_clip_playing(clip: String) -> bool:
	return _current_clip == clip and anim_player != null and anim_player.is_playing()


func anim_position() -> float:
	if anim_player == null:
		return 0.0
	return anim_player.current_animation_position


func seek_anim(clip: String, time: float) -> void:
	play_anim(clip, 0.0)
	if anim_player.has_animation(clip):
		anim_player.seek(time, true)
		_current_clip = clip


func _has_clip(clip: String) -> bool:
	return anim_player != null and anim_player.has_animation(clip)


func update_locomotion_animation(flat_speed: float, grounded: bool, vy: float) -> void:
	if not alive:
		return
	var clip := ""
	if not grounded:
		clip = "Jump_Loop"
	elif flat_speed < 0.3:
		clip = "Sword_Idle" if combat_stance else "Idle_Loop"
	elif flat_speed < 2.1:
		clip = "Walk_Loop"
	elif flat_speed < 4.4:
		clip = "Jog_Fwd_Loop"
	else:
		clip = "Sprint_Loop"
	# Fallback chain: a missing clip must never freeze the locomotion on
	# Idle while the body translates (gliding with stiff legs).
	if not _has_clip(clip):
		if clip == "Walk_Loop":
			clip = "Jog_Fwd_Loop" if _has_clip("Jog_Fwd_Loop") else "Walk_Formal_Loop"
		elif clip == "Jog_Fwd_Loop":
			clip = "Walk_Loop" if _has_clip("Walk_Loop") else "Sprint_Loop"
		elif clip == "Sprint_Loop":
			clip = "Jog_Fwd_Loop" if _has_clip("Jog_Fwd_Loop") else "Walk_Loop"
		elif clip == "Jump_Loop":
			clip = "Sword_Idle" if combat_stance else "Idle_Loop"
	var nominal := 3.2
	match clip:
		"Walk_Loop", "Walk_Formal_Loop":
			nominal = 1.6
		"Sprint_Loop":
			nominal = 5.0
	var spd := 1.0
	if flat_speed > 0.3:
		spd = clampf(flat_speed / nominal, 0.75, 1.75)
	play_anim(clip, 0.16, spd)


# ------------------------------------------------------------------- gearing
func _add_follower(node: Node3D, bone_name: String, offset: Transform3D,
		damp: float = 0.0) -> void:
	var idx := skeleton.find_bone(bone_name)
	if idx < 0:
		push_warning("Bone not found: " + bone_name)
		return
	node.transform = Transform3D.IDENTITY
	skeleton.add_child(node)
	_followers.append({"node": node, "bone": idx, "offset": offset,
			"damp": damp, "target": Transform3D.IDENTITY})
	_sync_follower(_followers[_followers.size() - 1], _followers.size() - 1, true)


func _sync_follower(f: Dictionary, _i: int = 0, force: bool = false) -> void:
	var node: Node3D = f["node"]
	if not is_instance_valid(node):
		return
	var target: Transform3D = _bone_chain_transform(int(f["bone"]), false) * f["offset"]
	f["target"] = target
	if force or float(f["damp"]) <= 0.0:
		node.transform = target


func _on_bone_pose_changed(_bone_idx: int) -> void:
	for f in _followers:
		if float(f["damp"]) <= 0.0:
			_sync_follower(f)


func _process(delta: float) -> void:
	if _hp_fg != null and is_instance_valid(_hp_fg) and max_hp > 0.0:
		_hp_fg.scale = Vector3(clampf(hp / max_hp, 0.0, 1.0), 1, 1)
	if skeleton == null:
		return
	if _hair_node != null and is_instance_valid(_hair_node) and _hair_bone >= 0:
		var pose := _bone_chain_transform(_hair_bone, false)
		var rest := _bone_chain_transform(_hair_bone, true)
		_hair_node.transform = pose * rest.affine_inverse() * _hair_bind_offset
	for i in _followers.size():
		var f: Dictionary = _followers[i]
		var node: Node3D = f["node"]
		if not is_instance_valid(node):
			continue
		var damp := float(f["damp"])
		if damp <= 0.0:
			continue
		var target: Transform3D = _bone_chain_transform(int(f["bone"]), false) * f["offset"]
		var w := 1.0 - exp(-damp * delta)
		var cur: Transform3D = node.transform
		node.transform = Transform3D(
				cur.basis.slerp(target.basis, w).orthonormalized(),
				cur.origin.lerp(target.origin, w))


func _add_hair(hair_path: String) -> void:
	if not ResourceLoader.exists(hair_path):
		push_warning("Missing hair: " + hair_path)
		return
	var hair: Node3D = (load(hair_path) as PackedScene).instantiate() as Node3D
	_tint_override(hair, Color(0.38, 0.29, 0.22))
	skeleton.add_child(hair)
	_hair_node = hair
	_hair_bone = skeleton.find_bone("Head")
	_hair_bind_offset = _skel_global().affine_inverse()


func _build_gear(gear: Dictionary) -> void:
	if bool(gear.get("sword", false)):
		_attach_sword(gear.get("sword_tint", Color(0.82, 0.85, 0.9)))
	if bool(gear.get("shield", false)):
		_attach_shield(gear.get("shield_tint", Color(0.35, 0.37, 0.42)))
	var helm: int = int(gear.get("helmet", 0))
	if helm > 0:
		_attach_helmet(helm == 2)
	var armor_col: Color = gear.get("armor", Color(0, 0, 0, 0))
	if armor_col.a > 0.01:
		_attach_limb_armor(armor_col)
		_attach_body_armor(armor_col)
	var cape_col: Color = gear.get("cape", Color(0, 0, 0, 0))
	if cape_col.a > 0.01:
		_attach_cape(cape_col)


func _attach_sword(tint: Color) -> void:
	var sword := _make_sword(tint)
	var hand_idx := skeleton.find_bone("hand_r")
	if hand_idx < 0:
		return
	var finger := _child_dir_bone_space("hand_r", "middle_01_r")
	var thumb := _child_dir_bone_space("hand_r", "thumb_01_r")
	var y_axis: Vector3 = finger
	var z_axis: Vector3 = thumb.cross(y_axis).normalized()
	if z_axis.length() < 0.1:
		z_axis = Vector3(0, 0, 1)
	var x_axis: Vector3 = y_axis.cross(z_axis).normalized()
	z_axis = x_axis.cross(y_axis).normalized()
	var roll := Basis(Vector3.UP, deg_to_rad(90.0))
	var offset := Transform3D(Basis(x_axis, y_axis, z_axis) * roll, finger * 0.075)
	_add_follower(sword, "hand_r", offset, 0.0)


func _attach_shield(tint: Color) -> void:
	var shield := _make_shield(tint)
	var arm_dir := _child_dir_bone_space("forearm_l", "hand_l")
	var thumb_skel := (skeleton.get_bone_rest(skeleton.find_bone("hand_l")).basis *
			_child_dir_bone_space("hand_l", "thumb_01_l"))
	var fi := skeleton.find_bone("forearm_l")
	if fi < 0:
		return
	var outward := _skel_dir_to_bone(fi, thumb_skel.normalized())
	var z_axis: Vector3 = outward
	var x_axis: Vector3 = arm_dir
	var y_axis: Vector3 = z_axis.cross(x_axis).normalized()
	x_axis = y_axis.cross(z_axis).normalized()
	var origin_bone: Vector3 = arm_dir * 0.15 + outward * 0.08
	_add_follower(shield, "forearm_l", Transform3D(Basis(x_axis, y_axis, z_axis), origin_bone), 0.0)


func _attach_helmet(boss: bool) -> void:
	var helm := _make_helmet(boss)
	var head_idx := skeleton.find_bone("Head")
	if head_idx < 0:
		return
	var rest := skeleton.get_bone_rest(head_idx)
	var inv_skel: Basis = _skel_global().basis.inverse()
	var face_skel: Vector3 = (inv_skel * rest_facing).normalized()
	var up_skel: Vector3 = (inv_skel * Vector3.UP).normalized()
	var face_b := _skel_dir_to_bone(head_idx, face_skel)
	var up_b := _skel_dir_to_bone(head_idx, up_skel)
	var z_axis: Vector3 = face_b
	var x_axis: Vector3 = up_b.cross(z_axis).normalized()
	var y_axis: Vector3 = z_axis.cross(x_axis).normalized()
	var rest_g := _bone_chain_transform(head_idx, true)
	var center_skel: Vector3 = rest_g.origin + up_skel * 0.085
	var center_bone: Vector3 = rest_g.affine_inverse() * center_skel
	_add_follower(helm, "Head", Transform3D(Basis(x_axis, y_axis, z_axis), center_bone), 0.0)


func _attach_limb_armor(col: Color) -> void:
	var mat := metal_mat(col, 0.58)
	var places := [
		["upperarm_l", "lowerarm_l", 0.055, 0.088, 0.0],
		["upperarm_r", "lowerarm_r", 0.055, 0.088, 0.0],
		["forearm_l", "hand_l", 0.15, 0.062, 0.26],
		["forearm_r", "hand_r", 0.15, 0.062, 0.26],
		["thigh_l", "calf_l", 0.30, 0.098, 0.34],
		["thigh_r", "calf_r", 0.30, 0.098, 0.34],
		["calf_l", "foot_l", 0.17, 0.072, 0.28],
		["calf_r", "foot_r", 0.17, 0.072, 0.28],
		["hand_l", "middle_01_l", 0.035, 0.054, 0.0],
		["hand_r", "middle_01_r", 0.035, 0.054, 0.0],
	]
	for pl in places:
		var bone_name: String = pl[0]
		var bi := skeleton.find_bone(bone_name)
		if bi < 0:
			continue
		var dir_b := _child_dir_bone_space(bone_name, pl[1])
		# Orient the piece along the limb: local +Y = toward the next bone.
		var y_ax: Vector3 = dir_b.normalized()
		var ref_ax: Vector3 = Vector3.UP if absf(y_ax.dot(Vector3.UP)) < 0.9 else Vector3.RIGHT
		var x_ax: Vector3 = ref_ax.cross(y_ax).normalized()
		var z_ax: Vector3 = x_ax.cross(y_ax).normalized()
		var node := Node3D.new()
		var mi := MeshInstance3D.new()
		if bone_name.begins_with("upperarm") or bone_name.begins_with("hand"):
			var sph := SphereMesh.new()
			sph.radius = float(pl[3])
			sph.height = float(pl[3]) * 2.0
			sph.radial_segments = 20
			sph.rings = 12
			mi.mesh = sph
			if bone_name.begins_with("hand"):
				mi.scale = Vector3(0.95, 1.3, 0.95)
			else:
				mi.scale = Vector3(1.05, 0.62, 1.05)
		else:
			var cyl := CylinderMesh.new()
			cyl.top_radius = float(pl[3]) * 0.92
			cyl.bottom_radius = float(pl[3])
			cyl.height = float(pl[4])
			cyl.radial_segments = 18
			mi.mesh = cyl
		mi.material_override = mat
		node.add_child(mi)
		_add_follower(node, bone_name, Transform3D(Basis(x_ax, y_ax, z_ax), dir_b * float(pl[2])), 0.0)


func _attach_body_armor(col: Color) -> void:
	var mat := metal_mat(col, 0.42)
	_body_shell("spine_02", "spine_03", mat, 0.20, 0.21, 0.38, 0.64, 0.02)
	_body_shell("pelvis", "spine_01", mat, 0.19, 0.245, 0.24, 0.72, -0.04)


func _body_shell(bone_name: String, child_name: String, mat: Material,
		r_top: float, r_bot: float, height: float, squash_z: float, along: float) -> void:
	var bi := skeleton.find_bone(bone_name)
	var ci := skeleton.find_bone(child_name)
	if bi < 0 or ci < 0:
		return
	var rest_g := _bone_chain_transform(bi, true)
	var rest_c := _bone_chain_transform(ci, true)
	var inv_skel: Basis = _skel_global().basis.inverse()
	var face_skel: Vector3 = (inv_skel * rest_facing).normalized()
	var y_skel: Vector3 = (rest_c.origin - rest_g.origin).normalized()
	var center_skel: Vector3 = rest_g.origin + y_skel * along
	var center_bone: Vector3 = rest_g.affine_inverse() * center_skel
	var y_b: Vector3 = (rest_g.basis.inverse() * y_skel).normalized()
	var z_b: Vector3 = (rest_g.basis.inverse() * face_skel).normalized()
	var x_b: Vector3 = y_b.cross(z_b).normalized()
	z_b = x_b.cross(y_b).normalized()
	var node := Node3D.new()
	var mi := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = r_top
	cyl.bottom_radius = r_bot
	cyl.height = height
	cyl.radial_segments = 24
	mi.mesh = cyl
	mi.scale = Vector3(1.0, 1.0, squash_z)
	mi.material_override = mat
	node.add_child(mi)
	_add_follower(node, bone_name, Transform3D(Basis(x_b, y_b, z_b), center_bone), 0.0)


func _attach_cape(col: Color) -> void:
	var cape := _make_cape(col)
	var idx := skeleton.find_bone("spine_03")
	if idx < 0:
		return
	var rest := skeleton.get_bone_rest(idx)
	var inv_skel: Basis = _skel_global().basis.inverse()
	var face_skel: Vector3 = (inv_skel * rest_facing).normalized()
	var up_skel: Vector3 = (inv_skel * Vector3.UP).normalized()
	var face_b := _skel_dir_to_bone(idx, face_skel)
	var up_b := _skel_dir_to_bone(idx, up_skel)
	var z_axis: Vector3 = -face_b  # cape normal points backward
	var x_axis: Vector3 = up_b.cross(z_axis).normalized()
	var y_axis: Vector3 = z_axis.cross(x_axis).normalized()
	var rest_g := _bone_chain_transform(idx, true)
	var origin_skel: Vector3 = rest_g.origin + up_skel * 0.17 - face_skel * 0.14
	var origin_bone: Vector3 = rest_g.affine_inverse() * origin_skel
	_add_follower(cape, "spine_03", Transform3D(Basis(x_axis, y_axis, z_axis), origin_bone), 7.0)


# ------------------------------------------------------------ gear mesh makers
func _make_sword(tint: Color) -> Node3D:
	var root := Node3D.new()
	root.name = "Sword"
	var steel := metal_mat(tint, 0.3)
	var gold := metal_mat(Color(0.72, 0.55, 0.22), 0.35)
	var leather := cloth_mat(Color(0.16, 0.1, 0.06))
	# blade: diamond-section prism along +Y, grip at origin
	var blade := MeshInstance3D.new()
	blade.mesh = _blade_mesh()
	blade.material_override = steel
	root.add_child(blade)
	var guard := MeshInstance3D.new()
	var gb := BoxMesh.new()
	gb.size = Vector3(0.24, 0.028, 0.05)
	guard.mesh = gb
	guard.position = Vector3(0, 0.135, 0)
	guard.material_override = gold
	root.add_child(guard)
	var grip := MeshInstance3D.new()
	var gc := CylinderMesh.new()
	gc.top_radius = 0.017
	gc.bottom_radius = 0.019
	gc.height = 0.17
	gc.radial_segments = 12
	grip.mesh = gc
	grip.position = Vector3(0, 0.04, 0)
	grip.material_override = leather
	root.add_child(grip)
	var pommel := MeshInstance3D.new()
	var ps := SphereMesh.new()
	ps.radius = 0.028
	ps.height = 0.056
	ps.radial_segments = 14
	ps.rings = 8
	pommel.mesh = ps
	pommel.position = Vector3(0, -0.055, 0)
	pommel.material_override = gold
	root.add_child(pommel)
	return root


func _blade_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rings := [
		[0.15, 0.030, 0.0085],
		[0.82, 0.027, 0.0075],
		[0.97, 0.020, 0.005],
		[1.06, 0.001, 0.001],
	]
	var ring_pts: Array = []
	for r in rings:
		var y: float = r[0]
		var hw: float = r[1]
		var ht: float = r[2]
		ring_pts.append([
			Vector3(-hw, y, 0), Vector3(0, y, ht),
			Vector3(hw, y, 0), Vector3(0, y, -ht)])
	for i in ring_pts.size() - 1:
		var a: Array = ring_pts[i]
		var b: Array = ring_pts[i + 1]
		for k in 4:
			var k2 := (k + 1) % 4
			st.add_vertex(a[k])
			st.add_vertex(a[k2])
			st.add_vertex(b[k2])
			st.add_vertex(a[k])
			st.add_vertex(b[k2])
			st.add_vertex(b[k])
	st.generate_normals()
	return st.commit()


func _make_shield(tint: Color) -> Node3D:
	var root := Node3D.new()
	root.name = "Shield"
	var mat := metal_mat(tint, 0.42)
	var disc := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.30
	cyl.bottom_radius = 0.33
	cyl.height = 0.035
	cyl.radial_segments = 28
	disc.mesh = cyl
	disc.rotation_degrees = Vector3(90, 0, 0)
	disc.material_override = mat
	root.add_child(disc)
	var boss_m := MeshInstance3D.new()
	var bs := SphereMesh.new()
	bs.radius = 0.085
	bs.height = 0.17
	bs.radial_segments = 16
	bs.rings = 10
	boss_m.mesh = bs
	boss_m.scale = Vector3(1, 1, 0.45)
	boss_m.position = Vector3(0, 0, 0.045)
	boss_m.material_override = metal_mat(Color(0.72, 0.55, 0.22), 0.3)
	root.add_child(boss_m)
	var rim := MeshInstance3D.new()
	var tor := TorusMesh.new()
	tor.inner_radius = 0.285
	tor.outer_radius = 0.335
	tor.rings = 28
	tor.ring_segments = 10
	rim.mesh = tor
	rim.material_override = metal_mat(Color(0.2, 0.2, 0.22), 0.4)
	root.add_child(rim)
	return root


func _make_helmet(boss: bool) -> Node3D:
	var root := Node3D.new()
	root.name = "Helmet"
	var mat := metal_mat(Color(0.30, 0.31, 0.35) if boss else Color(0.48, 0.5, 0.55), 0.42)
	var dome := MeshInstance3D.new()
	dome.mesh = _helmet_mesh()
	dome.material_override = mat
	root.add_child(dome)
	var nasal := MeshInstance3D.new()
	var nb := BoxMesh.new()
	nb.size = Vector3(0.028, 0.1, 0.014)
	nasal.mesh = nb
	nasal.position = Vector3(0, -0.045, 0.117)
	nasal.material_override = mat
	root.add_child(nasal)
	var plume_mat := cloth_mat(Color(0.45, 0.08, 0.08) if boss else Color(0.12, 0.12, 0.14))
	var plume := MeshInstance3D.new()
	var pb := BoxMesh.new()
	pb.size = Vector3(0.022, 0.075, 0.30)
	plume.mesh = pb
	plume.position = Vector3(0, 0.145, -0.03)
	plume.rotation_degrees = Vector3(-16, 0, 0)
	plume.material_override = plume_mat
	root.add_child(plume)
	if boss:
		for side in [-1.0, 1.0]:
			var horn := MeshInstance3D.new()
			var cone := CylinderMesh.new()
			cone.top_radius = 0.0
			cone.bottom_radius = 0.032
			cone.height = 0.30
			cone.radial_segments = 12
			horn.mesh = cone
			horn.position = Vector3(side * 0.17, 0.10, 0)
			horn.rotation_degrees = Vector3(0, 0, side * -58.0)
			horn.material_override = metal_mat(Color(0.55, 0.5, 0.42), 0.5)
			root.add_child(horn)
	return root


func _helmet_mesh() -> ArrayMesh:
	# Lathe dome around +Y, face opening toward +Z (theta 0 = +Z).
	var profile := [
		[-0.115, 0.120], [-0.05, 0.127], [0.02, 0.126],
		[0.085, 0.112], [0.135, 0.082], [0.168, 0.038], [0.182, 0.001],
	]
	var start := deg_to_rad(52.0)
	var end := deg_to_rad(308.0)
	var segs := 28
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rings_pts: Array = []
	for pr in profile:
		var y: float = pr[0]
		var r: float = pr[1]
		var row: Array = []
		for i in segs + 1:
			var th := start + (end - start) * float(i) / float(segs)
			row.append(Vector3(sin(th) * r, y, cos(th) * r))
		rings_pts.append(row)
	for j in rings_pts.size() - 1:
		var a: Array = rings_pts[j]
		var b: Array = rings_pts[j + 1]
		for i in segs:
			st.add_vertex(a[i])
			st.add_vertex(b[i])
			st.add_vertex(b[i + 1])
			st.add_vertex(a[i])
			st.add_vertex(b[i + 1])
			st.add_vertex(a[i + 1])
	st.generate_normals()
	return st.commit()


func _make_cape(col: Color) -> Node3D:
	var root := Node3D.new()
	root.name = "Cape"
	var mi := MeshInstance3D.new()
	mi.mesh = _cape_mesh()
	var m := cloth_mat(col, true)
	mi.material_override = m
	root.add_child(mi)
	return root


func _cape_mesh() -> ArrayMesh:
	# Grid in XY plane: origin at shoulder line, hangs toward -Y, flares to -Z(back).
	var cols := 6
	var rows := 9
	var w := 0.62
	var length := 0.72
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var pts: Array = []
	for j in rows + 1:
		var v := float(j) / float(rows)
		var row: Array = []
		for i in cols + 1:
			var u := float(i) / float(cols)
			var x := (u - 0.5) * w * (0.55 + 0.55 * v)
			var y := -v * v * length - v * 0.08
			var z := -0.05 - 0.05 * v - absf(u - 0.5) * 0.10 * v
			row.append(Vector3(x, y, z))
		pts.append(row)
	for j in rows:
		var a: Array = pts[j]
		var b: Array = pts[j + 1]
		for i in cols:
			st.add_vertex(a[i])
			st.add_vertex(b[i])
			st.add_vertex(b[i + 1])
			st.add_vertex(a[i])
			st.add_vertex(b[i + 1])
			st.add_vertex(a[i + 1])
	st.generate_normals()
	return st.commit()


# ------------------------------------------------------------------ defaults
func init_stats(p_max_hp: float) -> void:
	max_hp = p_max_hp
	hp = p_max_hp


func _die() -> void:
	if not alive:
		return
	alive = false
	play_anim("Death01", 0.08)
	set_collision_layer_value(2, false)
	set_collision_layer_value(3, false)
	var cs := get_node_or_null("CollisionShape3D") as CollisionShape3D
	if cs:
		cs.set_deferred("disabled", true)
	died.emit(self)


func _print_diagnostics() -> void:
	if _diag_done:
		return
	_diag_done = true
	print("DIAG rest_facing=", rest_facing)
	for bone in ["hand_r", "forearm_l", "Head", "spine_03"]:
		var bi := skeleton.find_bone(bone)
		if bi >= 0:
			var rest := skeleton.get_bone_rest(bi)
			print("DIAG bone=", bone, " rest_origin=", rest.origin,
					" basis_x=", rest.basis.x, " basis_y=", rest.basis.y,
					" basis_z=", rest.basis.z)
	print("DIAG clips=", _clip_lengths.keys().size(),
			" Sword_Regular_A_len=", _clip_lengths.get("Sword_Regular_A", -1),
			" Heavy_len=", _clip_lengths.get("Sword_Heavy_Combo", -1),
			" Roll_len=", _clip_lengths.get("Roll", -1),
			" SpellShoot_len=", _clip_lengths.get("Spell_Simple_Shoot", -1),
			" Death_len=", _clip_lengths.get("Death01", -1))
