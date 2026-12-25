"""Step: build. Write the DataAssets from the manifest, then greybox the courtyard.

Everything created here is tagged KKGenerated, so re-running this step rebuilds the level
from scratch instead of stacking duplicates.
"""

import math
import random

import unreal

from . import ue

PRESET_SLOTS = {
    "player": {"mesh": "player.mesh", "anim": "player.anim_class", "weapon": "player.weapon_mesh"},
    "enemy": {"mesh": "enemy.mesh", "anim": "enemy.anim_class", "weapon": "player.weapon_mesh"},
    "boss": {"mesh": "enemy.mesh", "anim": "enemy.anim_class", "weapon": "player.weapon_mesh"},
}

TEAM = {"player": "PLAYER", "enemy": "ENEMY", "boss": "ENEMY"}
ASSET_NAMES = {"player": "DA_Player", "enemy": "DA_Enemy", "boss": "DA_Boss"}

STAT_KEYS = [
    "max_health", "max_stamina", "walk_speed", "incoming_damage_multiplier",
    "aggro_radius", "attack_range", "attack_cooldown", "aggression_chance",
]

FLOOR_TOP = 0.0
BOSS_DAIS_TOP = 70.0
CAPSULE_HALF_HEIGHT = 88.0


# ------------------------------------------------------------------ configs ---
def _config_class():
    cls = getattr(unreal, "KnightConfig", None)
    if cls is not None:
        return cls

    cls = unreal.load_class(None, ue.CONFIG_CLASS_PATH)
    if cls is not None:
        return cls

    raise RuntimeError(
        "KnightConfig is not exposed to Python. The KnightCore plugin compiled without being "
        "loaded: check Edit > Plugins > KnightCore is enabled, then restart the editor. "
        "(Looked for '{}'.)".format(ue.CONFIG_CLASS_PATH)
    )


def _knight_class():
    cls = getattr(unreal, "KnightCharacter", None)
    if cls is not None:
        return cls
    cls = unreal.load_class(None, "/Script/KnightCore.KnightCharacter")
    if cls is not None:
        return cls
    raise RuntimeError(
        "KnightCharacter is not exposed to Python. Enable the KnightCore plugin and restart, "
        "or rebuild the project modules if the plugin never compiled."
    )


def _combo(manifest):
    steps = []
    anims = ["anims.attack_1", "anims.attack_2", "anims.attack_3"]
    for index, raw in enumerate(manifest.get("tuning", {}).get("combo", [])):
        step = unreal.AttackStep()
        step.set_editor_property("step_name", raw.get("name", "Step{}".format(index)))
        step.set_editor_property("impact_delay", float(raw.get("impact_delay", 0.26)))
        step.set_editor_property("total_length", float(raw.get("total_length", 0.62)))
        step.set_editor_property("reach", float(raw.get("reach", 200.0)))
        step.set_editor_property("half_angle_degrees", float(raw.get("half_angle", 75.0)))
        step.set_editor_property("damage", float(raw.get("damage", 18.0)))
        step.set_editor_property("stamina_cost", float(raw.get("stamina_cost", 14.0)))
        step.set_editor_property("knockback_impulse", float(raw.get("knockback", 260.0)))
        step.set_editor_property("b_chainable", True)

        montage = ue.slot_path(manifest, anims[index]) if index < len(anims) else None
        if montage:
            ue.set_soft(step, "montage", montage)
        steps.append(step)
    return steps


def _apply_preset(asset, preset, manifest):
    slots = PRESET_SLOTS[preset]
    tuning = manifest.get("tuning", {}).get(preset, {})

    asset.modify()

    asset.set_editor_property("display_name", str(tuning.get("display_name", preset.title())))
    asset.set_editor_property("team", getattr(unreal.KnightTeam, TEAM[preset]))
    asset.set_editor_property("b_is_boss", preset == "boss")

    ue.set_soft(asset, "mesh", ue.slot_path(manifest, slots["mesh"]))
    ue.set_soft(asset, "anim_class", ue.slot_path(manifest, slots["anim"]), soft_class=True)
    ue.set_soft(asset, "weapon_mesh", ue.slot_path(manifest, slots["weapon"]))

    for key in STAT_KEYS:
        if key in tuning:
            asset.set_editor_property(key, float(tuning[key]))

    asset.set_editor_property("combo", _combo(manifest))
    ue.save_asset(asset)
    return asset


def build_data_assets(manifest):
    cls = _config_class()
    ue.MISSING.clear()

    made = {}
    for preset in ("player", "enemy", "boss"):
        asset = ue.ensure_asset(ASSET_NAMES[preset], ue.KNIGHT_CONTENT, cls)
        if asset is None:
            continue
        made[preset] = _apply_preset(asset, preset, manifest)

        combo = manifest.get("tuning", {}).get("combo", [])
        montages = sum(1 for i in range(len(combo)) if ue.slot_path(manifest, "anims.attack_{}".format(i + 1)))
        ue.log("{}/{}  team={}  hp={}  swings={}  animated={}".format(
            ue.KNIGHT_CONTENT, ASSET_NAMES[preset], TEAM[preset],
            manifest.get("tuning", {}).get(preset, {}).get("max_health", "?"),
            len(combo), montages))

    if ue.MISSING:
        ue.warn("{} manifest paths could not be loaded (see warnings above). "
                "The build continues with placeholders.".format(len(ue.MISSING)))
    return made


# -------------------------------------------------------------------- level ---
def _clear_generated(actors):
    removed = 0
    for actor in actors.get_all_level_actors():
        try:
            tags = [str(t) for t in actor.get_editor_property("tags")]
        except Exception:  # noqa: BLE001
            continue
        if ue.TAG in tags:
            actors.destroy_actor(actor)
            removed += 1
    if removed:
        ue.log("cleared {} previously generated actors".format(removed))


def _spawn_box(actors, cube, label, location_cm, size_cm):
    """Spawn one greybox cube. Every step after the spawn is optional: a single unexpected
    API refusal must not abort a 30-actor level build half way through."""
    try:
        actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, location_cm, unreal.Rotator(0, 0, 0))
    except Exception as exc:  # noqa: BLE001
        ue.warn("could not spawn {}: {}".format(label, exc))
        return None

    if actor is None:
        ue.warn("could not spawn {} - skipping".format(label))
        return None

    try:
        actor.set_editor_property("tags", [ue.TAG, "KKBox"])
        actor.set_actor_label(label)
    except Exception as exc:  # noqa: BLE001
        ue.warn("{}: could not tag/label ({})".format(label, exc))

    try:
        component = actor.static_mesh_component
        component.set_editor_property("static_mesh", cube)
        actor.set_actor_scale3d(unreal.Vector(size_cm[0] / 100.0, size_cm[1] / 100.0, size_cm[2] / 100.0))
    except Exception as exc:  # noqa: BLE001
        ue.warn("{}: spawned but could not set its mesh/size ({})".format(label, exc))

    # Purely cosmetic (avoids a static-lighting build prompt). Never fatal.
    try:
        actor.static_mesh_component.set_mobility(unreal.ComponentMobility.STATIC)
    except Exception:  # noqa: BLE001
        pass

    return actor


def _greybox(actors, cube, layout):
    size = ue.metres(layout.get("courtyard_size_m", 44))
    wall_h = ue.metres(layout.get("wall_height_m", 6))
    wall_t = ue.metres(layout.get("wall_thickness_m", 1.2))
    half = size / 2.0
    gate = ue.metres(6)

    floor = _spawn_box(actors, cube, "KK_Floor", unreal.Vector(0, 0, -25), (size, size, 50))
    if floor is None:
        raise RuntimeError("could not create the floor slab, so the level is not usable. "
                           "Is /Engine/BasicShapes/Cube.Cube intact and the level writable?")

    _spawn_box(actors, cube, "KK_Wall_South", unreal.Vector(-half, 0, wall_h / 2), (wall_t, size, wall_h))
    _spawn_box(actors, cube, "KK_Wall_West", unreal.Vector(0, -half, wall_h / 2), (size, wall_t, wall_h))
    _spawn_box(actors, cube, "KK_Wall_East", unreal.Vector(0, half, wall_h / 2), (size, wall_t, wall_h))

    segment = max(ue.metres(1), (size - gate) / 2.0)
    _spawn_box(actors, cube, "KK_Wall_North_W",
               unreal.Vector(half, -(gate / 2.0 + segment / 2.0), wall_h / 2), (wall_t, segment, wall_h))
    _spawn_box(actors, cube, "KK_Wall_North_E",
               unreal.Vector(half, (gate / 2.0 + segment / 2.0), wall_h / 2), (wall_t, segment, wall_h))

    _spawn_box(actors, cube, "KK_Dais", unreal.Vector(0, 0, 20), (ue.metres(14), ue.metres(14), 40))
    _spawn_box(actors, cube, "KK_Dais_Top", unreal.Vector(0, 0, 55), (ue.metres(10), ue.metres(10), 30))

    for index in range(int(layout.get("pillars", 8))):
        angle = (index / max(1, int(layout.get("pillars", 8)))) * 2.0 * math.pi
        radius = size * 0.36
        _spawn_box(actors, cube, "KK_Pillar_{:02d}".format(index),
                   unreal.Vector(radius * math.cos(angle), radius * math.sin(angle), wall_h * 0.5),
                   (ue.metres(1.6), ue.metres(1.6), wall_h))


def _ensure_player_start(actors, layout):
    if not layout.get("spawn_player_start", True):
        return
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.PlayerStart):
            ue.log("PlayerStart already in the level - left alone")
            return

    size = ue.metres(layout.get("courtyard_size_m", 44))
    start = actors.spawn_actor_from_class(
        unreal.PlayerStart, unreal.Vector(-size * 0.4, 0, FLOOR_TOP + CAPSULE_HALF_HEIGHT + 10),
        unreal.Rotator(0, 0, 0))
    if start:
        start.set_editor_property("tags", [ue.TAG])
        start.set_actor_label("KK_PlayerStart")
        ue.log("spawned a PlayerStart")


def _ensure_lights(actors):
    """Only adds lights to a level that has none. Each piece is independent and optional."""
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.DirectionalLight):
            ue.log("a DirectionalLight already exists - no lights added")
            return

    added = []

    try:
        sun = actors.spawn_actor_from_class(
            unreal.DirectionalLight, unreal.Vector(0, 0, ue.metres(20)), unreal.Rotator(-48, 35, 0))
        if sun:
            sun.set_editor_property("tags", [ue.TAG])
            sun.set_actor_label("KK_Sun")
            for component in sun.get_components_by_class(unreal.LightComponentBase):
                component.set_mobility(unreal.ComponentMobility.MOVABLE)
            added.append("sun")
    except Exception as exc:  # noqa: BLE001
        ue.warn("could not add a DirectionalLight: {}".format(exc))

    try:
        sky = actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, ue.metres(10)), unreal.Rotator(0, 0, 0))
        if sky:
            sky.set_editor_property("tags", [ue.TAG])
            sky.set_actor_label("KK_SkyLight")
            for component in sky.get_components_by_class(unreal.SkyLightComponent):
                component.set_mobility(unreal.ComponentMobility.MOVABLE)
                component.set_editor_property("real_time_capture", True)
            added.append("skylight")
    except Exception as exc:  # noqa: BLE001
        ue.warn("could not add a SkyLight: {}".format(exc))

    try:
        if actors.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)):
            added.append("atmosphere")
    except Exception as exc:  # noqa: BLE001
        ue.warn("could not add SkyAtmosphere: {}".format(exc))

    if added:
        ue.log("added lights to an empty level: {}".format(", ".join(added)))
    else:
        ue.warn("no lights added. If the level looks black, add a DirectionalLight by hand.")


def _spawn_one_enemy(actors, knight_class, enemy_config, index, count, radius, rng):
    """Spawn, tag and configure one guard. Returns 1 on success, 0 if it had to be removed."""
    angle = (index / max(1, count)) * 2.0 * math.pi + rng.uniform(-0.12, 0.12)
    location = unreal.Vector(radius * math.cos(angle), radius * math.sin(angle),
                             FLOOR_TOP + CAPSULE_HALF_HEIGHT + 5)
    actor = actors.spawn_actor_from_class(knight_class, location, unreal.Rotator(0, rng.uniform(0, 360), 0))
    if actor is None:
        ue.warn("could not spawn enemy {}".format(index))
        return 0

    try:
        # Without this the pawn falls back to DA_Player's config and becomes a *player*,
        # so nobody ever fights. Treat failure as fatal for this actor.
        actor.set_editor_property("config", enemy_config)
    except Exception as exc:  # noqa: BLE001
        ue.warn("enemy {}: could not assign DA_Enemy ({}); removing it rather than leaving "
                "a friendly guard behind".format(index, exc))
        actors.destroy_actor(actor)
        return 0

    actor.set_editor_property("tags", [ue.TAG, "KKEnemy"])
    actor.set_actor_label("KK_Enemy_{:02d}".format(index))
    return 1


def _spawn_enemies(actors, manifest, configs):
    layout = manifest.get("layout", {})
    rng = random.Random(int(layout.get("seed", 1337)))
    size = ue.metres(layout.get("courtyard_size_m", 44))
    count = int(layout.get("enemies", 8))
    knight_class = _knight_class()

    enemy_config = configs.get("enemy")
    if enemy_config is None:
        ue.warn("no DA_Enemy exists - skipping enemy placement")
        return 0

    radius = size * 0.28
    placed = 0
    for index in range(count):
        try:
            placed += _spawn_one_enemy(actors, knight_class, enemy_config, index, count, radius, rng)
        except Exception as exc:  # noqa: BLE001
            ue.warn("enemy {} failed ({}); continuing with the rest".format(index, exc))

    if layout.get("boss", True) and configs.get("boss"):
        boss = actors.spawn_actor_from_class(
            knight_class, unreal.Vector(0, 0, BOSS_DAIS_TOP + CAPSULE_HALF_HEIGHT + 5), unreal.Rotator(0, -90, 0))
        if boss is None:
            ue.warn("could not spawn the boss")
        else:
            try:
                boss.set_editor_property("config", configs["boss"])
                boss.set_editor_property("tags", [ue.TAG, "KKBoss"])
                boss.set_actor_label("KK_Boss")
                ue.log("boss placed on the dais")
            except Exception as exc:  # noqa: BLE001
                # A boss without a config falls back to being a *player*, which silently
                # breaks the fight. Remove it instead of leaving a bug in the level.
                ue.warn("could not configure the boss ({}); removing it".format(exc))
                actors.destroy_actor(boss)

    ue.log("placed {} roaming enemies".format(placed))
    return placed


def build_level(manifest, configs):
    actors, _world = ue.editor_subsystems()

    package, saved = ue.level_state()
    if not saved:
        ue.warn("the open level ({}) is not saved yet. Building anyway, but nothing will be "
                "kept unless you press Ctrl+S and save it as /Game/Maps/Courtyard.".format(package))

    cube = unreal.load_asset("/Engine/BasicShapes/Cube.Cube")
    if cube is None:
        raise RuntimeError("/Engine/BasicShapes/Cube.Cube is missing - the engine content "
                           "folder is not installed correctly.")

    layout = manifest.get("layout", {})
    _clear_generated(actors)
    _greybox(actors, cube, layout)
    _ensure_player_start(actors, layout)
    _ensure_lights(actors)
    _spawn_enemies(actors, manifest, configs)

    if saved:
        try:
            unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
            ue.log("level saved: {}".format(package))
        except Exception as exc:  # noqa: BLE001
            ue.warn("could not save the level automatically ({}). Press Ctrl+S.".format(exc))
    else:
        ue.warn("skipped the automatic save because the level has no name yet. "
                "Press Ctrl+S, save as /Game/Maps/Courtyard, then run the level step again.")


def run():
    manifest = ue.load_manifest()
    ue.log("--- data assets ---")
    configs = build_data_assets(manifest)
    ue.log("--- courtyard ---")
    build_level(manifest, configs)
    ue.log("--- build done ---")
    return True
