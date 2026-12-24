class_name Hud
extends CanvasLayer
## All 2D UI built in code: player bars, boss bar, wave banner, damage
## vignette, title / pause / end panels, crosshair, hints.

var hp_bar: ProgressBar
var st_bar: ProgressBar
var mp_bar: ProgressBar
var boss_box: VBoxContainer
var boss_bar: ProgressBar
var boss_name_label: Label
var wave_label: Label
var enemies_label: Label
var banner_label: Label
var banner_sub: Label
var vignette: ColorRect
var crosshair: ColorRect
var title_panel: Control
var pause_panel: Control
var end_panel: Control
var end_title: Label
var end_stats: Label
var hints: Label
var title_prompt: Label

var _hp_frac: float = 1.0
var _flashing: bool = false
var _time: float = 0.0
var _banner_tween: Tween


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	layer = 10
	_build_bars()
	_build_boss_bar()
	_build_top_labels()
	_build_banner()
	_build_vignette()
	_build_crosshair()
	_build_hints()
	_build_panels()


func _bar(fill_color: Color, height_px: float, width_px: float) -> ProgressBar:
	var b := ProgressBar.new()
	b.custom_minimum_size = Vector2(width_px, height_px)
	b.min_value = 0.0
	b.max_value = 100.0
	b.value = 100.0
	b.show_percentage = false
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0.05, 0.05, 0.06, 0.82)
	bg.corner_radius_top_left = 4
	bg.corner_radius_top_right = 4
	bg.corner_radius_bottom_left = 4
	bg.corner_radius_bottom_right = 4
	bg.border_color = Color(0.75, 0.68, 0.55, 0.5)
	bg.set_border_width_all(1)
	var fill := StyleBoxFlat.new()
	fill.bg_color = fill_color
	fill.corner_radius_top_left = 4
	fill.corner_radius_top_right = 4
	fill.corner_radius_bottom_left = 4
	fill.corner_radius_bottom_right = 4
	b.add_theme_stylebox_override("background", bg)
	b.add_theme_stylebox_override("fill", fill)
	b.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return b


func _small_label(text: String, size: int, color: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	l.add_theme_constant_override("shadow_offset_x", 2)
	l.add_theme_constant_override("shadow_offset_y", 2)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _build_bars() -> void:
	var box := VBoxContainer.new()
	box.anchor_left = 0.0
	box.anchor_top = 1.0
	box.anchor_right = 0.0
	box.anchor_bottom = 1.0
	box.offset_left = 26.0
	box.offset_top = -118.0
	box.offset_right = 370.0
	box.offset_bottom = -24.0
	box.add_theme_constant_override("separation", 6)
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(box)
	var name_row := HBoxContainer.new()
	name_row.add_theme_constant_override("separation", 8)
	name_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	name_row.add_child(_small_label("SIR ALDEN — ASHEN KNIGHT", 15, Color(0.92, 0.84, 0.66)))
	box.add_child(name_row)
	hp_bar = _bar(Color(0.72, 0.15, 0.11), 20.0, 340.0)
	box.add_child(hp_bar)
	st_bar = _bar(Color(0.45, 0.68, 0.25), 12.0, 340.0)
	box.add_child(st_bar)
	mp_bar = _bar(Color(0.25, 0.48, 0.85), 12.0, 340.0)
	box.add_child(mp_bar)


func _build_boss_bar() -> void:
	boss_box = VBoxContainer.new()
	boss_box.anchor_left = 0.5
	boss_box.anchor_right = 0.5
	boss_box.anchor_top = 0.0
	boss_box.anchor_bottom = 0.0
	boss_box.offset_left = -280.0
	boss_box.offset_right = 280.0
	boss_box.offset_top = 18.0
	boss_box.offset_bottom = 84.0
	boss_box.add_theme_constant_override("separation", 4)
	boss_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(boss_box)
	boss_name_label = _small_label("KNIGHT-CAPTAIN VEX", 18, Color(0.95, 0.7, 0.45))
	boss_name_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	boss_box.add_child(boss_name_label)
	boss_bar = _bar(Color(0.62, 0.12, 0.2), 16.0, 560.0)
	boss_box.add_child(boss_bar)
	boss_box.visible = false


func _build_top_labels() -> void:
	wave_label = _small_label("WAVE I", 20, Color(0.92, 0.84, 0.66))
	wave_label.anchor_left = 0.0
	wave_label.anchor_top = 0.0
	wave_label.offset_left = 26.0
	wave_label.offset_top = 18.0
	add_child(wave_label)
	enemies_label = _small_label("Enemies remain: 0", 16, Color(0.85, 0.82, 0.78))
	enemies_label.anchor_left = 0.0
	enemies_label.anchor_top = 0.0
	enemies_label.offset_left = 26.0
	enemies_label.offset_top = 46.0
	add_child(enemies_label)


func _build_banner() -> void:
	banner_label = _small_label("", 52, Color(0.94, 0.82, 0.55))
	banner_label.anchor_left = 0.0
	banner_label.anchor_right = 1.0
	banner_label.anchor_top = 0.28
	banner_label.anchor_bottom = 0.28
	banner_label.offset_top = -32.0
	banner_label.offset_bottom = 40.0
	banner_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	banner_label.modulate.a = 0.0
	add_child(banner_label)
	banner_sub = _small_label("", 22, Color(0.88, 0.82, 0.72))
	banner_sub.anchor_left = 0.0
	banner_sub.anchor_right = 1.0
	banner_sub.anchor_top = 0.28
	banner_sub.anchor_bottom = 0.28
	banner_sub.offset_top = 34.0
	banner_sub.offset_bottom = 70.0
	banner_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	banner_sub.modulate.a = 0.0
	add_child(banner_sub)


func show_banner(main_text: String, sub_text: String = "") -> void:
	banner_label.text = main_text
	banner_sub.text = sub_text
	if _banner_tween and _banner_tween.is_valid():
		_banner_tween.kill()
	_banner_tween = create_tween()
	banner_label.modulate.a = 0.0
	banner_sub.modulate.a = 0.0
	_banner_tween.tween_property(banner_label, "modulate:a", 1.0, 0.5)
	_banner_tween.parallel().tween_property(banner_sub, "modulate:a", 1.0, 0.5).set_delay(0.15)
	_banner_tween.tween_interval(2.0)
	_banner_tween.tween_property(banner_label, "modulate:a", 0.0, 0.7)
	_banner_tween.parallel().tween_property(banner_sub, "modulate:a", 0.0, 0.7)


func _build_vignette() -> void:
	vignette = ColorRect.new()
	vignette.color = Color(0.55, 0.02, 0.02, 0.0)
	vignette.set_anchors_preset(Control.PRESET_FULL_RECT)
	vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(vignette)


func _build_crosshair() -> void:
	crosshair = ColorRect.new()
	crosshair.color = Color(1, 1, 1, 0.65)
	crosshair.anchor_left = 0.5
	crosshair.anchor_right = 0.5
	crosshair.anchor_top = 0.5
	crosshair.anchor_bottom = 0.5
	crosshair.offset_left = -2.0
	crosshair.offset_right = 2.0
	crosshair.offset_top = -2.0
	crosshair.offset_bottom = 2.0
	crosshair.mouse_filter = Control.MOUSE_FILTER_IGNORE
	crosshair.visible = false
	add_child(crosshair)


func _build_hints() -> void:
	hints = _small_label(
			"WASD move · Mouse camera · LMB combo · E heavy · RMB hold block\n"
			+ "Q dodge roll · F soul bolt · Space jump · Shift sprint · Tab lock-on\n"
			+ "Wheel zoom · Esc pause", 14, Color(0.9, 0.88, 0.84))
	hints.anchor_left = 1.0
	hints.anchor_right = 1.0
	hints.anchor_top = 1.0
	hints.anchor_bottom = 1.0
	hints.offset_left = -470.0
	hints.offset_right = -24.0
	hints.offset_top = -84.0
	hints.offset_bottom = -20.0
	hints.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	hints.modulate.a = 0.85
	add_child(hints)


func _panel() -> Dictionary:
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var bg := ColorRect.new()
	bg.color = Color(0.02, 0.02, 0.04, 0.62)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(bg)
	var center := CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(center)
	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 14)
	vbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	center.add_child(vbox)
	root.visible = false
	add_child(root)
	return {"root": root, "box": vbox}


func _centered_label(text: String, size: int, color: Color, box: Container) -> Label:
	var l := _small_label(text, size, color)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.autowrap_mode = TextServer.AUTOWRAP_OFF
	box.add_child(l)
	return l


func _build_panels() -> void:
	var t := _panel()
	title_panel = t["root"]
	var tb: VBoxContainer = t["box"]
	_centered_label("EMBERFALL", 84, Color(0.94, 0.78, 0.45), tb)
	_centered_label("Ashen Knight of the Fallen Court", 22, Color(0.88, 0.82, 0.72), tb)
	_centered_label("The court is ash. The Captain still holds the gate.\nEnd the last war-band, or join the ashes.", 16, Color(0.75, 0.73, 0.7), tb)
	title_prompt = _centered_label("— Click to play —", 26, Color(0.95, 0.9, 0.8), tb)
	_centered_label("LMB combo · E heavy · RMB block · Q roll · F soul bolt · Tab lock-on", 15, Color(0.7, 0.7, 0.68), tb)
	var pulse := create_tween()
	pulse.set_loops()
	pulse.tween_property(title_prompt, "modulate:a", 0.3, 0.9)
	pulse.tween_property(title_prompt, "modulate:a", 1.0, 0.9)

	var p := _panel()
	pause_panel = p["root"]
	var pb: VBoxContainer = p["box"]
	_centered_label("PAUSED", 54, Color(0.92, 0.85, 0.7), pb)
	_centered_label("Esc — resume\nR — restart", 20, Color(0.85, 0.83, 0.8), pb)

	var e := _panel()
	end_panel = e["root"]
	var eb: VBoxContainer = e["box"]
	end_title = _centered_label("VICTORY", 72, Color(0.94, 0.78, 0.45), eb)
	end_stats = _centered_label("", 20, Color(0.88, 0.85, 0.8), eb)
	_centered_label("Press R to play again", 18, Color(0.75, 0.73, 0.7), eb)


func set_bars(hp_frac: float, st_frac: float, mp_frac: float) -> void:
	_hp_frac = hp_frac
	hp_bar.value = hp_frac * 100.0
	st_bar.value = st_frac * 100.0
	mp_bar.value = mp_frac * 100.0
	# stamina flashes red when empty
	var fill := st_bar.get_theme_stylebox("fill") as StyleBoxFlat
	if fill:
		fill.bg_color = Color(0.8, 0.25, 0.2) if st_frac <= 0.01 else Color(0.45, 0.68, 0.25)


func set_boss(frac: float, boss_name: String) -> void:
	boss_box.visible = frac > 0.0
	if frac > 0.0:
		boss_bar.value = frac * 100.0
		boss_name_label.text = boss_name


func set_wave(wave_name: String, enemies_left: int) -> void:
	wave_label.text = wave_name
	enemies_label.text = "Enemies remain: %d" % enemies_left


func flash_damage() -> void:
	if _flashing:
		return
	_flashing = true
	var tw := create_tween()
	vignette.color.a = 0.4
	tw.tween_property(vignette, "color:a", 0.0, 0.5)
	tw.tween_callback(func() -> void: _flashing = false)


func _process(delta: float) -> void:
	_time += delta
	if not _flashing:
		if _hp_frac < 0.3 and _hp_frac > 0.0:
			vignette.color.a = 0.14 + 0.1 * (0.5 + 0.5 * sin(_time * 4.5))
		else:
			vignette.color.a = 0.0
