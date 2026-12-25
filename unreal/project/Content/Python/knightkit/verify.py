"""Step: verify. One question: can I press Play and fight something?

Every check here exists because the corresponding mistake is silent in the editor.
"""

import unreal

from . import ue

EXPECTED_TEAM = {"DA_Player": "PLAYER", "DA_Enemy": "ENEMY", "DA_Boss": "ENEMY"}


def _count_generated(actors):
    counts = {}
    for actor in actors.get_all_level_actors():
        try:
            tags = [str(t) for t in actor.get_editor_property("tags")]
        except Exception:  # noqa: BLE001
            continue
        for tag in tags:
            if tag in ("KKEnemy", "KKBoss", "KKBox"):
                counts[tag] = counts.get(tag, 0) + 1
    return counts


def _skeleton_path(obj):
    """Skeleton behind a SkeletalMesh or an Anim Blueprint. None if it cannot be read."""
    if obj is None:
        return None
    for prop in ("skeleton", "target_skeleton"):
        try:
            value = obj.get_editor_property(prop)
            if value is not None:
                return value.get_path_name()
        except Exception:  # noqa: BLE001
            pass
    try:
        return obj.get_skeleton().get_path_name()
    except Exception:  # noqa: BLE001
        return None


def _asset_path_of(obj):
    if obj is None:
        return None
    try:
        return obj.get_path_name()
    except Exception:  # noqa: BLE001
        return None


def run():
    manifest = ue.load_manifest()
    problems = []
    notes = []

    # ---------------------------------------------------------------- slots ---
    ue.log("--- manifest slots ---")
    for name, slot in sorted(manifest.get("slots", {}).items()):
        resolved = ue.slot_path(manifest, name)
        if not resolved:
            ue.log("{:<22} --   empty, greybox placeholder used".format(name))
            continue
        obj = ue.load_any(resolved if slot.get("type") != "anim_instance_class" else ue.anim_class_path(resolved))
        if obj is None:
            problems.append("{} -> {} does not load".format(name, resolved))
            ue.log("{:<22} BAD  {}".format(name, resolved))
        else:
            ue.log("{:<22} OK   {}".format(name, resolved))

    # ------------------------------------------------------- skeleton match ---
    # A mesh and an Anim Blueprint from different packs is the most expensive silent art bug:
    # everything looks assigned, and the character simply never animates.
    ue.log("--- mesh / animation pairing ---")
    mesh_skeleton = _skeleton_path(ue.load_any(ue.slot_path(manifest, "player.mesh") or ""))
    anim_skeleton = _skeleton_path(ue.load_any(ue.slot_path(manifest, "player.anim_class") or ""))
    if mesh_skeleton and anim_skeleton:
        if mesh_skeleton == anim_skeleton:
            ue.log("player mesh and anim blueprint share a skeleton: {}".format(mesh_skeleton))
        else:
            problems.append("player.mesh and player.anim_class use different skeletons, so the "
                            "mesh will not animate. mesh={} anim={}".format(mesh_skeleton, anim_skeleton))
    elif mesh_skeleton or anim_skeleton:
        ue.log("only one side of the mesh/anim pair is set - that is fine for now")

    if mesh_skeleton:
        for index in (1, 2, 3):
            montage = ue.load_any(ue.slot_path(manifest, "anims.attack_{}".format(index)) or "")
            montage_skeleton = _skeleton_path(montage)
            if montage_skeleton and montage_skeleton != mesh_skeleton:
                notes.append("anims.attack_{} is on a different skeleton than the mesh - that "
                             "montage will not play".format(index))

    # ---------------------------------------------------------- data assets ---
    ue.log("--- data assets ---")
    config_cls = getattr(unreal, "KnightConfig", None) or unreal.load_class(None, ue.CONFIG_CLASS_PATH)
    if config_cls is None:
        problems.append("KnightCore plugin classes are not exposed to Python (plugin not loaded)")
    else:
        for asset_name in ("DA_Player", "DA_Enemy", "DA_Boss"):
            path = "{}/{}".format(ue.KNIGHT_CONTENT, asset_name)
            if not unreal.EditorAssetLibrary.does_asset_exist(path):
                problems.append("{} is missing - run the config step".format(path))
                continue

            asset = unreal.EditorAssetLibrary.load_asset(path)
            team = asset.get_editor_property("team")
            health = asset.get_editor_property("max_health")
            combo = asset.get_editor_property("combo")
            mesh = asset.get_editor_property("mesh")

            team_name = str(team).split(".")[-1].upper()
            expected = EXPECTED_TEAM[asset_name]
            if team_name != expected:
                problems.append("{}.team is {} but should be {} - nobody would ever fight".format(
                    asset_name, team_name, expected))

            montages = sum(1 for step in combo if step.get_editor_property("montage"))
            ue.log("{:<9} team={:<6} hp={:<6} swings={} animated={} mesh={}".format(
                asset_name, team_name, health, len(combo), montages,
                _asset_path_of(mesh) or "placeholder"))

            if len(combo) == 0:
                problems.append("{} has no combo steps - that knight cannot swing".format(asset_name))
            if asset_name != "DA_Player" and montages == 0:
                notes.append("{}: swings are timer-driven only (no montage). Fine, just unanimated.".format(asset_name))

    # ----------------------------------------------------------------- level ---
    ue.log("--- level ---")
    actors, world = ue.editor_subsystems()
    package, saved = ue.level_state()
    counts = _count_generated(actors)
    ue.log("level {}, greybox pieces={} enemies={} boss={}".format(
        package, counts.get("KKBox", 0), counts.get("KKEnemy", 0), counts.get("KKBoss", 0)))

    if not saved:
        problems.append("the open level has no file yet - press Ctrl+S, save as /Game/Maps/Courtyard")
    if counts.get("KKBox", 0) == 0:
        problems.append("no greybox geometry - run the level step")
    if counts.get("KKEnemy", 0) == 0:
        problems.append("no enemies in the level - run the level step")

    has_start = any(isinstance(a, unreal.PlayerStart) for a in actors.get_all_level_actors())
    if not has_start:
        problems.append("no PlayerStart - the GameMode has nowhere to spawn you")

    has_light = any(isinstance(a, (unreal.DirectionalLight, unreal.SkyLight))
                    for a in actors.get_all_level_actors())
    if not has_light:
        problems.append("no lights - the level will render black")

    for wiring in ue.wiring_problems():
        problems.append(wiring)

    # --------------------------------------------------------------- verdict ---
    ue.log("--- verdict ---")
    for note in notes:
        ue.log(note)

    if problems:
        ue.err("NOT READY ({} problem(s)):".format(len(problems)))
        for item in problems:
            ue.err("  - " + item)
        return False

    ue.log("READY. Press Play: WASD move, mouse look, left click swings (3-hit chain), Space jumps.")
    ue.log("First Play after a fresh project compiles shaders and can take a few minutes. "
           "It is a one-time cost; the second Play is fast.")
    ue.log("Console command knight.DebugDraw 0 hides the melee sweep spheres.")
    ue.log("Optional last step: kk(\"smoke\") boots the game in the editor and checks what spawned.")
    ue.log("Art order of impact: 1) player.mesh+anim_class  2) anims.attack_1..3  3) enemy.mesh")
    return True
