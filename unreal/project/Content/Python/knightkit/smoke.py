"""Step: smoke. Start Play In Editor, look at what actually spawned, stop again.

This is the only check that proves the game boots rather than merely compiles: GameMode,
default pawn, possession, AI controllers and HUD, observed in the running world.

The verdict arrives a few seconds after the step returns, because it has to wait for frames
to tick (Python cannot block the editor main thread and also be ticked by it).
"""

import unreal

from . import ue

SETTLE_SECONDS = 2.5
TIMEOUT_SECONDS = 240.0


def _knight_class():
    """The native class, whether or not this build exposes it as unreal.KnightCharacter."""
    cls = getattr(unreal, "KnightCharacter", None)
    if cls is not None:
        return cls
    for loader, args in (("load_class", (None, "/Script/KnightCore.KnightCharacter")),
                         ("load_object", (None, "/Script/KnightCore.KnightCharacter"))):
        try:
            found = getattr(unreal, loader, None)
            if found is not None:
                value = found(*args)
                if value is not None:
                    return value
        except Exception:  # noqa: BLE001
            pass
    return None


def _enum_name(value):
    return str(value).split(".")[-1].upper()


def _inspect(world):
    """Look at the running game. Returns (problems, notes)."""
    problems, notes = [], []
    knight_cls = _knight_class()

    try:
        pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
    except Exception as exc:  # noqa: BLE001
        pawn = None
        notes.append("could not query the player pawn ({})".format(exc))

    if pawn is None:
        problems.append("no player pawn was spawned: the GameMode is not KnightCore's, or the "
                        "level has no PlayerStart. Run kk('wire'), restart the editor, kk('level').")
        return problems, notes

    if knight_cls is not None and not isinstance(pawn, knight_cls):
        problems.append("the player pawn is a '{}', not a KnightCharacter - so Project Settings "
                        "are still using the default GameMode. Run kk('wire') and restart the "
                        "editor.".format(pawn.get_class().get_name()))
        return problems, notes

    try:
        controller = pawn.get_controller()
    except Exception:  # noqa: BLE001
        controller = None

    if controller is None:
        problems.append("the player pawn exists but is not possessed - input would do nothing")
    else:
        notes.append("player: {} possessed by {}".format(
            pawn.get_class().get_name(), controller.get_class().get_name()))

    try:
        notes.append("player health: {:.0f} / {:.0f}".format(
            pawn.get_health_component().get_health(),
            pawn.get_health_component().get_max_health()))
    except Exception:  # noqa: BLE001
        notes.append("could not read the player's health component")

    enemies, possessed, boss = 0, 0, 0
    if knight_cls is not None:
        try:
            for actor in unreal.GameplayStatics.get_all_actors_of_class(world, knight_cls):
                try:
                    if _enum_name(actor.get_team()) != "ENEMY":
                        continue
                except Exception:  # noqa: BLE001
                    continue
                enemies += 1
                try:
                    if actor.get_controller() is not None:
                        possessed += 1
                except Exception:  # noqa: BLE001
                    pass
                try:
                    if actor.get_config() and actor.get_config().get_editor_property("b_is_boss"):
                        boss += 1
                except Exception:  # noqa: BLE001
                    pass
        except Exception as exc:  # noqa: BLE001
            notes.append("could not enumerate enemies ({})".format(exc))

    notes.append("enemies alive: {} ({} possessed by an AI controller, {} boss)".format(
        enemies, possessed, boss))

    if enemies == 0:
        problems.append("no enemy knights in the running game - run kk('level')")
    elif possessed == 0:
        problems.append("no enemy has an AI controller, so they will stand still")

    try:
        hud = unreal.GameplayStatics.get_player_controller(world, 0).get_hud()
        notes.append("HUD: {}".format(hud.get_class().get_name() if hud else "none"))
        if hud is None:
            problems.append("no HUD - the health/stamina bars will be missing (is HUDClass set?)")
    except Exception:  # noqa: BLE001
        notes.append("could not read the HUD")

    return problems, notes


def run():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

    try:
        if les.is_in_play_in_editor():
            ue.warn("already in Play In Editor. Stop it, then run kk('smoke') again.")
            return False
    except Exception:  # noqa: BLE001
        pass

    state = {"elapsed": 0.0, "done": False, "handle": None}

    def finish(problems, notes):
        if state["done"]:
            return
        state["done"] = True

        try:
            if state["handle"] is not None:
                unreal.unregister_slate_post_tick_callback(state["handle"])
        except Exception:  # noqa: BLE001
            pass
        try:
            les.editor_request_end_play()
        except Exception as exc:  # noqa: BLE001
            ue.warn("could not stop Play In Editor automatically ({}) - press Stop.".format(exc))

        for note in notes:
            ue.log("  " + note)

        if problems:
            ue.err("SMOKE TEST FAILED ({} problem(s)):".format(len(problems)))
            for problem in problems:
                ue.err("  - " + problem)
        else:
            ue.log("SMOKE TEST PASSED: GameMode, pawn, possession, AI and HUD all came up. "
                   "Play it for real now.")

    def tick(delta_seconds):
        if state["done"]:
            return
        try:
            state["elapsed"] += max(0.0, float(delta_seconds or 0.0))
            if state["elapsed"] < SETTLE_SECONDS:
                return

            world = None
            try:
                world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            except Exception:  # noqa: BLE001
                world = None

            if world is None:
                if state["elapsed"] > TIMEOUT_SECONDS:
                    finish(["no game world appeared after {:.0f}s of editor time. Shader "
                            "compilation can be slow on the first Play; try again, or press Play "
                            "manually.".format(TIMEOUT_SECONDS)], [])
                return

            problems, notes = _inspect(world)
            finish(problems, notes)
        except Exception as exc:  # noqa: BLE001
            finish(["the smoke inspection itself crashed: {}".format(exc)], [])

    try:
        state["handle"] = unreal.register_slate_post_tick_callback(tick)
        les.editor_request_begin_play()
    except Exception as exc:  # noqa: BLE001
        try:
            if state["handle"] is not None:
                unreal.unregister_slate_post_tick_callback(state["handle"])
        except Exception:  # noqa: BLE001
            pass
        ue.err("could not start Play In Editor from a script: {}".format(exc))
        ue.err("Press Play manually instead; the [Knight] lines in the log tell the same story.")
        return False

    ue.log("Play In Editor started - the verdict appears in this log in a few seconds:")
    ue.log("  SMOKE TEST PASSED   or   SMOKE TEST FAILED: <reason>")
    return True
