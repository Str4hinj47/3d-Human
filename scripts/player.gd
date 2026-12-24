class_name Player
extends Humanoid
## Third-person action controller: camera-relative WASD locomotion, 3-hit
## sword combo with input buffering, heavy attack, block, dodge-roll with
## i-frames, soul-bolt spell, jump, lock-on facing, stamina/mana economy.

enum State { NORMAL, ATTACK, HEAVY, BLOCK, CAST, ROLL, HITSTUN, DEAD }

const LIGHT_CLIPS: Array[String] = ["Sword_Regular_A", "Sword_Regular_B", "Sword_Regular_C"]
const LIGHT_DAMAGE: Array[float] = [12.0, 14.0, 20.0]
const LIGHT_HIT_FRAC: Array[float] = [0.38, 0.42, 0.42]
const HEAVY_HIT_FRAC := 0.48
const SPELL_HIT_FRAC := 0.45
const WALK_SPEED := 3.6
const SPRINT_SPEED := 6.4
const BLOCK_SPEED := 1.9

var state: int = State.NORMAL
var state_time: float = 0.0
var stamina: float = 100.0
var mana: float = 60.0
var control_enabled: bool = false
var hold_pose: bool = false
var cam_yaw_node: Node3D = null
var lock_target: Humanoid = null

var _combo_stage: int = 0
var _hit_done: bool = false
var _buffered: bool = false
var _cast_spawned: bool = false
var _roll_dir: Vector3 = Vector3.ZERO
var _roll_duration: float = 0.6
var _hitstun_duration: float = 0.4
var _attack_dir: Vector3 = Vector3.ZERO
var _stam_delay: float = 0.0
var _mana_delay: float = 0.0
var _was_grounded: bool = true
var _land_lock: float = 0.0
var _smoke_timer: float = 0.0
var _smoke_stall: float = 0.0
var _smoke_evade_t: float = 0.0
var _smoke_evade_side: float = 1.0
var _wish_dir: Vector3 = Vector3.ZERO
var _wish_speed: float = 0.0


func _ready() -> void:
	add_to_group("players")
	collision_layer = 2
	collision_mask = 1
	max_hp = 100.0
	hp = 100.0


func state_name() -> String:
	return State.keys()[state]


func is_winding_up_attack() -> bool:
	return (state == State.ATTACK or state == State.HEAVY) and not _hit_done


func chest_position() -> Vector3:
	return get_bone_global_position("spine_03") + Vector3.UP * 0.1


func _physics_process(delta: float) -> void:
	if not alive:
		velocity = Vector3.ZERO
		return
	state_time += delta
	_stam_delay -= delta
	_mana_delay -= delta
	if _stam_delay <= 0.0:
		stamina = minf(stamina + 26.0 * delta, 100.0)
	if _mana_delay <= 0.0:
		mana = minf(mana + 3.5 * delta, 100.0)
	knockback_velocity = knockback_velocity.move_toward(Vector3.ZERO, 14.0 * delta)

	var wish := Vector3.ZERO
	var sprinting := false
	if control_enabled and not hold_pose:
		var ix: float = Input.get_axis("move_left", "move_right")
		var iz: float = Input.get_axis("move_forward", "move_back")
		if cam_yaw_node:
			var basis := cam_yaw_node.global_transform.basis
			wish = (basis * Vector3(ix, 0, iz))
		else:
			wish = Vector3(ix, 0, iz)
		wish.y = 0.0
		if wish.length() > 1.0:
			wish = wish.normalized()
		sprinting = Input.is_action_pressed("sprint") and stamina > 1.0 and iz < 0.1
		_handle_actions(wish)
	elif _wish_speed > 0.0:
		wish = _wish_dir

	_update_state(delta, wish, sprinting)

	var grounded := is_on_floor()
	if grounded and not _was_grounded and not hold_pose:
		_land_lock = 0.22
		if state == State.NORMAL:
			play_anim("Jump_Land", 0.06)
	elif grounded:
		_land_lock -= delta
	_was_grounded = grounded
	if not hold_pose and state == State.NORMAL and _land_lock <= 0.0:
		update_locomotion_animation(Vector2(velocity.x, velocity.z).length(), grounded, velocity.y)


func _handle_actions(wish: Vector3) -> void:
	if Input.is_action_just_pressed("attack"):
		_buffered = true
		try_light()
	if Input.is_action_just_pressed("heavy"):
		try_heavy()
	if Input.is_action_just_pressed("spell"):
		try_cast()
	if Input.is_action_just_pressed("dodge"):
		try_roll(wish)
	if Input.is_action_just_pressed("jump") and state == State.NORMAL and is_on_floor():
		velocity.y = 8.4
		play_anim("Jump_Start", 0.05)
	if Input.is_action_pressed("block") and state == State.NORMAL and stamina > 0.0:
		state = State.BLOCK
		state_time = 0.0
		play_anim("Sword_Block", 0.08)
	elif state == State.BLOCK and not Input.is_action_pressed("block"):
		state = State.NORMAL
		state_time = 0.0


func _update_state(delta: float, wish: Vector3, sprinting: bool) -> void:
	var speed := WALK_SPEED
	if sprinting and state == State.NORMAL:
		speed = SPRINT_SPEED
		stamina = maxf(stamina - 14.0 * delta, 0.0)
		_stam_delay = 0.5
	match state:
		State.NORMAL:
			velocity.x = move_toward(velocity.x, wish.x * speed, 40.0 * delta)
			velocity.z = move_toward(velocity.z, wish.z * speed, 40.0 * delta)
			if lock_target != null and is_instance_valid(lock_target) and lock_target.alive:
				face_direction(_dir_to(lock_target), delta, 10.0)
			elif wish.length() > 0.1:
				face_direction(wish, delta, 12.0)
		State.BLOCK:
			velocity.x = move_toward(velocity.x, wish.x * BLOCK_SPEED, 40.0 * delta)
			velocity.z = move_toward(velocity.z, wish.z * BLOCK_SPEED, 40.0 * delta)
			if lock_target != null and is_instance_valid(lock_target) and lock_target.alive:
				face_direction(_dir_to(lock_target), delta, 10.0)
			elif wish.length() > 0.1:
				face_direction(wish, delta, 10.0)
		State.ATTACK:
			_update_attack(delta, false)
		State.HEAVY:
			_update_attack(delta, true)
		State.CAST:
			velocity.x = move_toward(velocity.x, wish.x * 1.3, 30.0 * delta)
			velocity.z = move_toward(velocity.z, wish.z * 1.3, 30.0 * delta)
			var clen := clip_length("Spell_Simple_Shoot")
			if not _cast_spawned and clen > 0.0 and state_time >= clen * SPELL_HIT_FRAC:
				_cast_spawned = true
				_spawn_spell()
			if clen > 0.0 and state_time >= clen:
				state = State.NORMAL
				state_time = 0.0
		State.ROLL:
			var frac := clampf(state_time / maxf(_roll_duration, 0.01), 0.0, 1.0)
			var rspeed := lerpf(8.0, 2.5, frac)
			velocity.x = _roll_dir.x * rspeed
			velocity.z = _roll_dir.z * rspeed
			if state_time >= _roll_duration:
				state = State.NORMAL
				state_time = 0.0
		State.HITSTUN:
			velocity.x = move_toward(velocity.x, 0.0, 30.0 * delta)
			velocity.z = move_toward(velocity.z, 0.0, 30.0 * delta)
			if state_time >= _hitstun_duration:
				state = State.NORMAL
				state_time = 0.0
	velocity.x += knockback_velocity.x
	velocity.z += knockback_velocity.z
	if not is_on_floor():
		velocity.y -= gravity_amount * delta
	elif velocity.y < 0.0:
		velocity.y = -0.6
	move_and_slide()
	_clamp_to_arena()


func _clamp_to_arena() -> void:
	var p := global_position
	var flat := Vector2(p.x, p.z)
	if flat.length() > 23.0:
		flat = flat.normalized() * 23.0
		global_position = Vector3(flat.x, p.y, flat.y)


func _dir_to(target: Node3D) -> Vector3:
	var d: Vector3 = target.global_position - global_position
	d.y = 0.0
	return d


func _update_attack(delta: float, heavy: bool) -> void:
	var clip: String = "Sword_Heavy_Combo" if heavy else LIGHT_CLIPS[_combo_stage]
	var clen := clip_length(clip)
	if clen <= 0.0:
		state = State.NORMAL
		return
	var frac := state_time / clen
	# forward lunge during the swing
	var lunge := 0.0
	if frac > 0.12 and frac < 0.5:
		lunge = 3.4 if heavy else 2.4
	if heavy and frac > 0.3 and frac < 0.55:
		lunge = 4.2
	velocity.x = _attack_dir.x * lunge
	velocity.z = _attack_dir.z * lunge
	var hit_frac := HEAVY_HIT_FRAC if heavy else LIGHT_HIT_FRAC[_combo_stage]
	if not _hit_done and frac >= hit_frac:
		_hit_done = true
		_apply_attack_hit(heavy)
	if frac >= 1.0:
		if not heavy and _buffered and _combo_stage < 2:
			_combo_stage += 1
			_start_light_stage(_combo_stage)
		else:
			state = State.NORMAL
			state_time = 0.0
			_buffered = false


func _start_light_stage(stage: int) -> void:
	_combo_stage = stage
	_hit_done = false
	_buffered = false
	state = State.ATTACK
	state_time = 0.0
	_attack_dir = _attack_facing()
	face_direction(_attack_dir, 0.1, 60.0)
	play_anim(LIGHT_CLIPS[stage], 0.05, 1.12 if stage == 2 else 1.05)
	FX.play("swing", global_position + Vector3.UP * 1.3, -4.0, randf_range(0.95, 1.1))


func _attack_facing() -> Vector3:
	if lock_target != null and is_instance_valid(lock_target) and lock_target.alive:
		return _dir_to(lock_target).normalized()
	if _wish_dir.length() > 0.1:
		return _wish_dir.normalized()
	return facing_vector()


func try_light() -> void:
	if not alive or hold_pose:
		return
	if state == State.ATTACK:
		_buffered = true
		return
	if state != State.NORMAL and state != State.HITSTUN:
		return
	if state == State.HITSTUN:
		return
	_wish_dir = _current_wish_dir()
	_start_light_stage(0)


func try_heavy() -> void:
	if not alive or hold_pose or state != State.NORMAL:
		return
	if stamina < 18.0:
		FX.damage_number(chest_position(), "NO STAMINA", Color(0.7, 0.8, 1.0))
		return
	stamina -= 18.0
	_stam_delay = 0.9
	_wish_dir = _current_wish_dir()
	state = State.HEAVY
	state_time = 0.0
	_hit_done = false
	_attack_dir = _attack_facing()
	face_direction(_attack_dir, 0.1, 60.0)
	play_anim("Sword_Heavy_Combo", 0.06)
	FX.play("swing", global_position + Vector3.UP * 1.3, -2.0, 0.8)


func try_cast() -> void:
	if not alive or hold_pose or state != State.NORMAL:
		return
	if mana < 30.0:
		FX.damage_number(chest_position(), "NO MANA", Color(0.6, 0.8, 1.0))
		return
	mana -= 30.0
	_mana_delay = 1.0
	_wish_dir = _current_wish_dir()
	state = State.CAST
	state_time = 0.0
	_cast_spawned = false
	face_direction(_attack_facing(), 0.1, 40.0)
	play_anim("Spell_Simple_Shoot", 0.08)
	FX.play("spell_cast", global_position + Vector3.UP * 1.4, -3.0)


func try_roll(wish: Vector3) -> void:
	if not alive or hold_pose or state == State.DEAD:
		return
	if state == State.ROLL:
		return
	if stamina < 22.0:
		FX.damage_number(chest_position(), "EXHAUSTED", Color(0.7, 0.8, 1.0))
		return
	stamina -= 22.0
	_stam_delay = 0.8
	_roll_dir = wish.normalized() if wish.length() > 0.1 else facing_vector()
	face_direction(_roll_dir, 0.1, 60.0)
	state = State.ROLL
	state_time = 0.0
	_roll_duration = maxf(clip_length("Roll"), 0.45)
	play_anim("Roll", 0.05)
	FX.play("roll", global_position + Vector3.UP * 0.8, -6.0)


func _current_wish_dir() -> Vector3:
	if cam_yaw_node:
		var ix: float = Input.get_axis("move_left", "move_right")
		var iz: float = Input.get_axis("move_forward", "move_back")
		var w: Vector3 = cam_yaw_node.global_transform.basis * Vector3(ix, 0, iz)
		w.y = 0.0
		if w.length() > 0.1:
			return w.normalized()
	return facing_vector()


func _apply_attack_hit(heavy: bool) -> void:
	var dmg := 26.0 if heavy else LIGHT_DAMAGE[_combo_stage]
	var reach := 2.35 if heavy else 2.15
	var fwd := facing_vector()
	var hit_any := false
	for node in get_tree().get_nodes_in_group("enemies"):
		var e := node as Humanoid
		if e == null or not e.alive:
			continue
		var to_e := _dir_to(e)
		var dist := to_e.length()
		if dist > reach + 0.35:
			continue
		if dist > 0.9 and fwd.dot(to_e.normalized()) < 0.30:
			continue
		var applied: float = e.call("take_damage", dmg, global_position,
				"heavy" if heavy else "light")
		if applied > 0.0:
			hit_any = true
	if hit_any:
		FX.hit_stop(0.09 if heavy else 0.045, 0.07)
		FX.add_trauma(0.32 if heavy else 0.14)
		FX.play("clash", global_position + fwd * 1.2 + Vector3.UP * 1.3, -3.0)
		mana = minf(mana + (8.0 if heavy else 5.0), 100.0)
		_mana_delay = 0.4


func _spawn_spell() -> void:
	var from := get_bone_global_position("hand_r")
	var dir := facing_vector()
	dir.y = 0.06
	Spell.spawn(get_parent(), from + dir * 0.3, dir.normalized(), true, 22.0,
			Color(1.0, 0.55, 0.18))


func take_damage(amount: float, from_pos: Vector3, kind: String) -> float:
	if not alive:
		return 0.0
	if state == State.ROLL and state_time < _roll_duration * 0.68:
		FX.damage_number(chest_position(), "DODGED", Color(0.55, 0.9, 1.0))
		return 0.0
	var to_atk := from_pos - global_position
	to_atk.y = 0.0
	var atk_dir := to_atk.normalized() if to_atk.length() > 0.01 else -facing_vector()
	var facing_dot := facing_vector().dot(atk_dir)
	var heavy := kind == "heavy" or kind == "spell"
	if state == State.BLOCK and facing_dot > 0.15:
		var guard_cost := amount * (1.7 if kind == "heavy" else 0.9)
		stamina = maxf(stamina - guard_cost, 0.0)
		_stam_delay = 0.9
		var chip := amount * 0.22
		hp -= chip
		FX.play("block", chest_position(), -2.0, randf_range(0.95, 1.08))
		FX.sparks(chest_position(), Color(1.0, 0.8, 0.35), 12, 3.6)
		knockback_velocity = -atk_dir * (5.0 if kind == "heavy" else 3.0)
		if stamina <= 0.0:
			FX.damage_number(chest_position(), "GUARD BREAK", Color(1.0, 0.85, 0.3))
			FX.play("clash", chest_position(), 0.0, 0.7)
			_enter_hitstun("Hit_Knockback", 1.25, atk_dir, 6.0)
		else:
			FX.damage_number(chest_position(), str(int(chip)), Color(0.85, 0.85, 0.9))
		if hp <= 0.0:
			hp = 0.0
			_die_now()
		return chip
	hp -= amount
	FX.play("heavy_hit" if heavy else "flesh_hit", chest_position(), -2.0)
	FX.sparks(chest_position(), Color(1.0, 0.45, 0.25), 16 if heavy else 12, 4.5)
	FX.damage_number(chest_position(), str(int(amount)), Color(1.0, 0.35, 0.3))
	FX.add_trauma(0.5 if heavy else 0.28)
	if kind == "spell":
		_enter_hitstun("Hit_Head", 0.55, atk_dir, 5.0)
	elif kind == "heavy":
		_enter_hitstun("Hit_Knockback", 0.7, atk_dir, 7.0)
	else:
		_enter_hitstun("Hit_Chest", 0.42, atk_dir, 4.0)
	if hp <= 0.0:
		hp = 0.0
		_die_now()
	return amount


func _enter_hitstun(clip: String, dur: float, atk_dir: Vector3, kb: float) -> void:
	state = State.HITSTUN
	state_time = 0.0
	_hitstun_duration = dur
	play_anim(clip, 0.05)
	knockback_velocity = -atk_dir * kb


func _die_now() -> void:
	state = State.DEAD
	FX.play("death", global_position + Vector3.UP, -2.0, 0.85)
	FX.sparks(chest_position(), Color(0.9, 0.3, 0.2), 26, 5.0)
	_die()


func smoke_control(delta: float, target: Node3D) -> void:
	_wish_speed = 0.0
	if target == null or not is_instance_valid(target) or not alive:
		return
	var to := _dir_to(target)
	var dist := to.length()
	if dist > 1.75:
		_wish_dir = to.normalized()
		_wish_speed = 6.4 if dist > 25.0 else 3.6
		face_direction(to, delta, 9.0)
		var hspeed := Vector2(velocity.x, velocity.z).length()
		if _smoke_evade_t > 0.0:
			_smoke_evade_t -= delta
			var perp := Vector3(-_wish_dir.z, 0.0, _wish_dir.x) * _smoke_evade_side
			_wish_dir = (_wish_dir + perp * 1.4).normalized()
		elif dist > 4.0 and hspeed < 0.6:
			_smoke_stall += delta
			if _smoke_stall > 1.1:
				_smoke_stall = 0.0
				_smoke_evade_t = 0.9
				_smoke_evade_side = -_smoke_evade_side
		else:
			_smoke_stall = 0.0
	else:
		face_direction(to, delta, 12.0)
	_smoke_timer -= delta
	if _smoke_timer <= 0.0:
		_smoke_timer = randf_range(0.45, 0.8)
		if state == State.NORMAL:
			if randf() < 0.22:
				try_heavy()
			elif randf() < 0.30:
				try_cast()
			else:
				try_light()
		elif state == State.BLOCK:
			state = State.NORMAL
