class_name Enemy
extends Humanoid
## Ashen Knight AI: approach/strafe, 3-hit combos, sporadic heavies, shield
## dash (captain), spell casts at range, reactive blocking with guard-break
## stagger, poise-based hit reactions.

enum State { DORMANT, APPROACH, CAST, STRIKE, RECOVER, BLOCK, HITSTUN, STAGGER, DEAD }

const LIGHT_CLIPS: Array[String] = ["Sword_Regular_A", "Sword_Regular_B", "Sword_Regular_C"]
const LIGHT_DAMAGE: Array[float] = [10.0, 12.0, 16.0]
const WALK_SPEED := 3.1
const JOG_SPEED := 4.6
const SPRINT_SPEED := 6.0

var state: int = State.DORMANT
var state_time: float = 0.0
var ai_enabled: bool = true
var hold_pose: bool = false
var target: Player = null
var is_boss: bool = false
var block_skill: float = 0.35

var _poise: float = 100.0
var _guard: float = 100.0
var _poise_regen_delay: float = 0.0
var _atk_cd: float = 1.0
var _cast_cd: float = 5.0
var _combo_stage: int = 0
var _hit_done: bool = false
var _strafe_dir: float = 0.0
var _strafe_timer: float = 0.0
var _state_dur: float = 0.0
var _cast_spawned: bool = false
var _dash_hit_done: bool = false
var _recover_dir: Vector3 = Vector3.ZERO


func _ready() -> void:
	add_to_group("enemies")
	collision_layer = 4
	collision_mask = 1


func _physics_process(delta: float) -> void:
	if not alive:
		return
	state_time += delta
	_atk_cd -= delta
	_cast_cd -= delta
	_poise_regen_delay -= delta
	if _poise_regen_delay <= 0.0:
		_poise = minf(_poise + 10.0 * delta, 100.0)
	_guard = minf(_guard + 7.0 * delta, 100.0)
	knockback_velocity = knockback_velocity.move_toward(Vector3.ZERO, 12.0 * delta)

	if ai_enabled and target != null and is_instance_valid(target) and target.alive:
		_think(delta)
	else:
		velocity.x = move_toward(velocity.x, 0.0, 30.0 * delta)
		velocity.z = move_toward(velocity.z, 0.0, 30.0 * delta)

	velocity.x += knockback_velocity.x
	velocity.z += knockback_velocity.z
	if state == State.DORMANT:
		# Dormant knights may stand far outside the dynamic-collision
		# radius (no terrain page there): rest exactly at spawn height
		# instead of sinking through the world. Gravity resumes the
		# frame they wake (dist < 55 m => collision page exists).
		velocity.y = 0.0
	elif not is_on_floor():
		velocity.y -= gravity_amount * delta
	elif velocity.y < 0.0:
		velocity.y = -0.6
	move_and_slide()
	_clamp_to_arena()
	if not hold_pose and state != State.STRIKE and state != State.CAST and state != State.HITSTUN:
		var sp := Vector2(velocity.x, velocity.z).length()
		if state == State.DORMANT and clip_length("Idle_FoldArms_Loop") > 0.0:
			play_anim("Idle_FoldArms_Loop", 0.2)
		else:
			update_locomotion_animation(sp, is_on_floor(), velocity.y)


func _dir_to_player() -> Vector3:
	var d: Vector3 = target.global_position - global_position
	d.y = 0.0
	return d


func _think(delta: float) -> void:
	var to_p := _dir_to_player()
	var dist := to_p.length()
	var dir_p := to_p.normalized() if dist > 0.01 else facing_vector()
	# reactive block: if the player is winding up a swing, raise the guard
	if (state == State.APPROACH or state == State.RECOVER) and dist < 3.6:
		if target.is_winding_up_attack() and facing_vector().dot(dir_p) > 0.2:
			if randf() < block_skill:
				state = State.BLOCK
				state_time = 0.0
				_state_dur = randf_range(0.55, 0.95)
				play_anim("Sword_Block", 0.06)
				return
	match state:
		State.DORMANT:
			if dist < 55.0 or hp < max_hp:
				state = State.APPROACH
				state_time = 0.0
			else:
				velocity.x = move_toward(velocity.x, 0.0, 30.0 * delta)
				velocity.z = move_toward(velocity.z, 0.0, 30.0 * delta)
		State.APPROACH:
			face_direction(dir_p, delta, 8.0 if dist < 3.5 else 11.0)
			var move_dir := dir_p
			var spd := JOG_SPEED
			if dist > 7.0:
				spd = SPRINT_SPEED
			elif dist < 3.4:
				spd = WALK_SPEED
			_strafe_timer -= delta
			if _strafe_timer <= 0.0:
				_strafe_timer = randf_range(0.7, 1.6)
				_strafe_dir = [-1.0, 0.0, 0.0, 1.0][randi() % 4]
			if dist < 3.6 and dist > 2.3 and _strafe_dir != 0.0:
				var side := Vector3(-dir_p.z, 0, dir_p.x) * _strafe_dir
				move_dir = (dir_p * 0.35 + side).normalized()
				spd = 1.7
			var sep := _separation()
			velocity.x = move_toward(velocity.x, (move_dir * spd + sep).x, 30.0 * delta)
			velocity.z = move_toward(velocity.z, (move_dir * spd + sep).z, 30.0 * delta)
			if dist < 3.6 and _cast_cd <= 0.0 and dist > 4.2 and randf() < 0.3:
				pass  # cast handled below by distance band
			if dist > 4.2 and dist < 8.5 and _cast_cd <= 0.0 and randf() < delta * 0.35:
				_start_cast()
			elif dist < 2.15 and _atk_cd <= 0.0:
				_choose_attack(dist)
		State.CAST:
			velocity.x = move_toward(velocity.x, 0.0, 20.0 * delta)
			velocity.z = move_toward(velocity.z, 0.0, 20.0 * delta)
			face_direction(dir_p, delta, 6.0)
			var clen := clip_length("Spell_Simple_Shoot")
			if not _cast_spawned and clen > 0.0 and state_time >= clen * 0.45:
				_cast_spawned = true
				_cast_cd = randf_range(5.0, 8.0)
				_spawn_spell()
			if clen > 0.0 and state_time >= clen:
				_enter_recover(0.7)
		State.STRIKE:
			_update_strike(delta, dist)
		State.RECOVER:
			velocity.x = move_toward(velocity.x, _recover_dir.x * 1.1, 20.0 * delta)
			velocity.z = move_toward(velocity.z, _recover_dir.z * 1.1, 20.0 * delta)
			face_direction(dir_p, delta, 7.0)
			if state_time >= _state_dur:
				state = State.APPROACH
				state_time = 0.0
		State.BLOCK:
			velocity.x = move_toward(velocity.x, 0.0, 25.0 * delta)
			velocity.z = move_toward(velocity.z, 0.0, 25.0 * delta)
			face_direction(dir_p, delta, 9.0)
			if state_time >= _state_dur:
				state = State.APPROACH
				state_time = 0.0
				_atk_cd = randf_range(0.2, 0.7)
		State.HITSTUN:
			velocity.x = move_toward(velocity.x, 0.0, 26.0 * delta)
			velocity.z = move_toward(velocity.z, 0.0, 26.0 * delta)
			if state_time >= _state_dur:
				state = State.APPROACH
				state_time = 0.0
		State.STAGGER:
			velocity.x = move_toward(velocity.x, 0.0, 20.0 * delta)
			velocity.z = move_toward(velocity.z, 0.0, 20.0 * delta)
			if state_time >= _state_dur:
				state = State.APPROACH
				state_time = 0.0
				_poise = 70.0


func _separation() -> Vector3:
	var push := Vector3.ZERO
	for node in get_tree().get_nodes_in_group("enemies"):
		var e := node as Enemy
		if e == null or e == self or not e.alive:
			continue
		var d: Vector3 = global_position - e.global_position
		d.y = 0.0
		var l := d.length()
		if l > 0.01 and l < 1.25:
			push += d.normalized() * (1.25 - l) * 2.2
	return push


func _clamp_to_arena() -> void:
	var p := global_position
	var flat := Vector2(p.x, p.z)
	if flat.length() > 555.0:
		flat = flat.normalized() * 555.0
		global_position = Vector3(flat.x, p.y, flat.y)


func _choose_attack(dist: float) -> void:
	var roll := randf()
	if is_boss and _dash_hit_done == false and dist > 3.0 and dist < 5.5 and roll < 0.3:
		state = State.STRIKE
		_combo_stage = 3  # shield dash marker
		state_time = 0.0
		_hit_done = false
		_dash_hit_done = true
		play_anim("Shield_Dash", 0.08)
		FX.play("swing", global_position + Vector3.UP, -4.0, 0.7)
		return
	if roll < (0.22 if is_boss else 0.14):
		_combo_stage = 4  # heavy marker
		state = State.STRIKE
		state_time = 0.0
		_hit_done = false
		face_direction(_dir_to_player(), 0.1, 30.0)
		play_anim("Sword_Heavy_Combo", 0.06)
		FX.play("swing", global_position + Vector3.UP * 1.3, -3.0, 0.8)
	else:
		_combo_stage = 0
		state = State.STRIKE
		state_time = 0.0
		_hit_done = false
		face_direction(_dir_to_player(), 0.1, 30.0)
		play_anim(LIGHT_CLIPS[0], 0.05, 1.02)
		FX.play("swing", global_position + Vector3.UP * 1.3, -5.0, randf_range(0.9, 1.05))


func _start_cast() -> void:
	state = State.CAST
	state_time = 0.0
	_cast_spawned = false
	play_anim("Spell_Simple_Shoot", 0.08)
	FX.play("spell_cast", global_position + Vector3.UP * 1.4, -6.0, 0.9)


func _spawn_spell() -> void:
	var from := get_bone_global_position("hand_r") + Vector3.UP * 0.1
	var aim: Vector3 = target.chest_position() - from
	aim = aim.normalized()
	Spell.spawn(get_parent(), from, aim, false, 16.0, Color(0.55, 0.5, 1.0))


func _update_strike(delta: float, dist: float) -> void:
	var clip := ""
	var hit_frac := 0.4
	if _combo_stage >= 4:
		clip = "Sword_Heavy_Combo"
		hit_frac = 0.48
	elif _combo_stage == 3:
		clip = "Shield_Dash"
		hit_frac = 0.45
	else:
		clip = LIGHT_CLIPS[_combo_stage]
		hit_frac = [0.38, 0.42, 0.42][_combo_stage]
	var clen := clip_length(clip)
	if clen <= 0.0:
		_enter_recover(0.5)
		return
	var frac := state_time / clen
	var fwd := facing_vector()
	var lunge := 0.0
	if _combo_stage == 3:
		lunge = 8.5 if frac < 0.55 else 2.0
	elif frac > 0.12 and frac < 0.5:
		lunge = 3.2 if _combo_stage >= 4 else 2.2
	velocity.x = fwd.x * lunge
	velocity.z = fwd.z * lunge
	if not _hit_done and frac >= hit_frac:
		_hit_done = true
		_apply_hit(_combo_stage)
	if frac >= 1.0:
		if _combo_stage >= 0 and _combo_stage < 2 and dist < 2.9 and randf() < 0.62:
			_combo_stage += 1
			state_time = 0.0
			_hit_done = false
			play_anim(LIGHT_CLIPS[_combo_stage], 0.04, 1.08)
			FX.play("swing", global_position + Vector3.UP * 1.3, -5.0, 1.05)
		else:
			_dash_hit_done = false
			_enter_recover(randf_range(0.55, 1.15))


func _apply_hit(kind_stage: int) -> void:
	if target == null or not is_instance_valid(target) or not target.alive:
		return
	var to_p := _dir_to_player()
	var dist := to_p.length()
	var reach := 2.05
	var dmg := 10.0
	var kind := "light"
	if kind_stage >= 4:
		reach = 2.3
		dmg = 22.0
		kind = "heavy"
	elif kind_stage == 3:
		reach = 1.7
		dmg = 15.0
		kind = "heavy"
	else:
		dmg = LIGHT_DAMAGE[kind_stage]
	if dist <= reach + 0.35 and (dist < 0.9 or facing_vector().dot(to_p.normalized()) > 0.25):
		target.call("take_damage", dmg, global_position, kind)


func _enter_recover(dur: float) -> void:
	state = State.RECOVER
	state_time = 0.0
	_state_dur = dur
	_atk_cd = randf_range(0.5, 1.1) * (0.7 if is_boss else 1.0)
	_recover_dir = -facing_vector()


func take_damage(amount: float, from_pos: Vector3, kind: String) -> float:
	if not alive:
		return 0.0
	var to_atk := from_pos - global_position
	to_atk.y = 0.0
	var atk_dir := to_atk.normalized() if to_atk.length() > 0.01 else -facing_vector()
	var chest := get_bone_global_position("spine_03")
	# damage is also reported upward (smoke test / stats)
	damaged.emit(amount, from_pos, kind)
	var heavy := kind == "heavy" or kind == "spell"
	var poise_dmg := 34.0 if kind == "heavy" else (20.0 if kind == "spell" else 12.0)
	_poise -= poise_dmg
	_poise_regen_delay = 2.0

	if state == State.BLOCK and facing_vector().dot(atk_dir) > 0.15:
		var guard_cost := amount * (1.8 if kind == "heavy" else 1.0)
		_guard = maxf(_guard - guard_cost, 0.0)
		var chip := amount * 0.18
		hp -= chip
		FX.play("block", chest, -4.0, randf_range(0.9, 1.05))
		FX.sparks(chest, Color(1.0, 0.8, 0.4), 10, 3.4)
		FX.damage_number(chest + Vector3.UP * 0.3, str(int(chip)), Color(0.85, 0.85, 0.9))
		knockback_velocity = -atk_dir * (4.5 if kind == "heavy" else 2.5)
		if _guard <= 0.0:
			_guard = 35.0
			FX.damage_number(chest + Vector3.UP * 0.3, "GUARD BREAK", Color(1.0, 0.8, 0.3))
			FX.play("clash", chest, -2.0, 0.65)
			state = State.STAGGER
			state_time = 0.0
			_state_dur = 1.5
			play_anim("Hit_Knockback", 0.05)
		if hp <= 0.0:
			hp = 0.0
			_die_now()
		return chip

	hp -= amount
	FX.play("heavy_hit" if heavy else "flesh_hit", chest, -4.0,
			randf_range(0.94, 1.05) * (0.92 if is_boss else 1.0))
	FX.sparks(chest, Color(1.0, 0.5, 0.3), 14 if heavy else 10, 4.2)
	var num_col := Color(1.0, 0.75, 0.3) if heavy else Color(0.95, 0.92, 0.85)
	if kind == "spell":
		num_col = Color(0.65, 0.75, 1.0)
	FX.damage_number(chest + Vector3.UP * 0.3, str(int(amount)), num_col)

	var interrupted := false
	if _poise <= 0.0:
		_poise = 100.0
		interrupted = true
	elif heavy and (state == State.APPROACH or state == State.CAST):
		interrupted = true
	elif not heavy and state != State.STRIKE:
		interrupted = true
	if interrupted and hp > 0.0:
		state = State.HITSTUN
		state_time = 0.0
		_state_dur = 0.62 if heavy else (0.5 if kind == "spell" else 0.42)
		var clip := "Hit_Knockback" if kind == "heavy" else ("Hit_Head" if kind == "spell" else "Hit_Chest")
		play_anim(clip, 0.05)
		knockback_velocity = -atk_dir * (6.5 if kind == "heavy" else 3.5)
	if hp <= 0.0:
		hp = 0.0
		_die_now()
	return amount


func _die_now() -> void:
	state = State.DEAD
	FX.play("death", global_position + Vector3.UP, -4.0, randf_range(0.85, 1.0))
	FX.sparks(get_bone_global_position("spine_03"), Color(0.85, 0.6, 0.25), 22, 4.5)
	_die()
	# corpse settles, then sinks into the ashen ground
	var tw := create_tween()
	tw.tween_interval(5.0)
	tw.tween_property(visual, "position:y", -1.7, 1.6)
	tw.tween_callback(func() -> void: queue_free())


func is_winding_up() -> bool:
	return state == State.STRIKE and not _hit_done
