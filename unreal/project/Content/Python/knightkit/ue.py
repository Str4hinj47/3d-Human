"""Shared helpers for the Knight Kit editor scripts.

Rules enforced here come from the UE 5.9 Python behaviour, not from habits:

* A TSoftObjectPtr / TSoftClassPtr property takes a LOADED object or None in Python.
  Handing it an unreal.SoftObjectPath fails with "Cannot nativize 'SoftObjectPath' as 'Object'".
* Reading such a property loads the asset synchronously, so it is only done on purpose.
* save_loaded_asset() silently saves nothing when the package was never marked dirty,
  so every edit is preceded by modify() and every save forces only_if_is_dirty=False.
* Content/Python is on sys.path automatically; Nothing here depends on the working directory.
"""

import glob
import json
import os
import re
import traceback

import unreal

TAG = "KKGenerated"
KNIGHT_CONTENT = "/Game/Knight"
CONFIG_CLASS_PATH = "/Script/KnightCore.KnightConfig"

# Slots that pointed at something which could not be loaded. Filled during config, read by verify.
MISSING = []


# ---------------------------------------------------------------- logging ----
def log(msg):
    unreal.log("[KK] {}".format(msg))


def warn(msg):
    unreal.log_warning("[KK] {}".format(msg))


def err(msg):
    unreal.log_error("[KK] {}".format(msg))


def guard(label, fn, *args, **kwargs):
    """Run fn, convert any exception into a readable error. Returns (ok, result).

    A step that returns an explicit False is a failure, not a success: `verify` says NOT READY
    that way, and reporting that as success would send an agent past a broken build.
    """
    try:
        result = fn(*args, **kwargs)
        ok = bool(result) if isinstance(result, bool) else True
        return ok, result
    except Exception as exc:  # noqa: BLE001 - we want everything
        err("STEP FAILED - {}: {}".format(label, exc))
        for line in traceback.format_exc().splitlines()[-6:]:
            err("    " + line)
        return False, None


# ------------------------------------------------------------------ paths ----
def project_dir():
    return os.path.normpath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))


def manifest_path():
    return os.path.join(project_dir(), "asset_manifest.json")


def out_dir():
    path = os.path.join(project_dir(), "Saved", "KnightKit")
    os.makedirs(path, exist_ok=True)
    return path


def engine_version():
    try:
        return unreal.SystemLibrary.get_engine_version()
    except Exception:  # noqa: BLE001
        return "unknown"


def python_version():
    import sys

    return "{}.{}.{}".format(*sys.version_info[:3])


# -------------------------------------------------------------------- json ---
def load_manifest():
    path = manifest_path()
    if not os.path.isfile(path):
        raise RuntimeError("asset_manifest.json not found at {}".format(path))
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save_manifest(manifest):
    path = manifest_path()
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as src, open(path + ".bak", "w", encoding="utf-8") as dst:
            dst.write(src.read())
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
        handle.write("\n")
    log("manifest written: {}".format(path))


def slot_path(manifest, name, _seen=None):
    """Resolve a slot, following `fallback` links. Returns str or None."""
    slot = manifest.get("slots", {}).get(name)
    if not slot:
        return None
    if slot.get("resolved"):
        return slot["resolved"]
    fallback = slot.get("fallback")
    if fallback:
        _seen = _seen or set()
        if fallback in _seen:
            return None
        _seen.add(name)
        return slot_path(manifest, fallback, _seen)
    return None


# --------------------------------------------------------------- objects -----
def object_path(asset_path):
    """'/Game/A/B' -> '/Game/A/B.B'. Already-qualified paths are returned unchanged."""
    if not asset_path:
        return asset_path
    tail = asset_path.rsplit("/", 1)[-1]
    if "." in tail:
        return asset_path
    return "{}.{}".format(asset_path, tail)


def anim_class_path(asset_path):
    """Anim Blueprint asset path -> generated class object path.

    '/Game/X/ABP_Manny.ABP_Manny' -> '/Game/X/ABP_Manny.ABP_Manny_C'
    """
    return object_path(asset_path) + "_C"


def load_any(path):
    """Load an asset or a generated class by path. Returns None instead of raising."""
    if not path:
        return None
    candidates = [object_path(path)]
    if path.endswith("_C"):
        candidates.append(path)
    for candidate in candidates:
        try:
            obj = unreal.load_asset(candidate)
            if obj:
                return obj
        except Exception:  # noqa: BLE001
            pass
        try:
            obj = unreal.load_object(None, candidate)
            if obj:
                return obj
        except Exception:  # noqa: BLE001
            pass
    return None


def asset_class_name(asset_path):
    try:
        data = unreal.EditorAssetLibrary.find_asset_data(asset_path)
        if not data or not data.is_valid():
            return None
        return str(data.asset_class_path.asset_name)
    except Exception:  # noqa: BLE001
        return None


def list_assets_of(root="/Game"):
    """{'SkeletalMesh': [...], 'AnimBlueprint': [...], ...} for everything under root."""
    buckets = {}
    for path in unreal.EditorAssetLibrary.list_assets(root, recursive=True, include_folder=False):
        cls = asset_class_name(path)
        if cls:
            buckets.setdefault(cls, []).append(path)
    return buckets


def set_soft(holder, prop, asset_path, soft_class=False):
    """Assign a TSoftObjectPtr / TSoftClassPtr property from a /Game path.

    Python must be handed the loaded object, never a SoftObjectPath, so the asset is
    loaded here. A path that cannot be loaded is reported and left empty rather than
    silently writing something that looks like it worked.
    """
    if holder is None:
        return False
    if not asset_path:
        holder.set_editor_property(prop, None)
        return True

    wanted = anim_class_path(asset_path) if soft_class else object_path(asset_path)
    loaded = load_any(wanted)

    if loaded is None:
        if asset_path not in MISSING:
            MISSING.append(asset_path)
        warn("{} points at {} which the editor cannot load - field left empty "
             "(check the path in asset_manifest.json)".format(prop, asset_path))
        return False

    try:
        holder.set_editor_property(prop, loaded)
        return True
    except Exception as exc:  # noqa: BLE001
        warn("could not assign {} = {} ({})".format(prop, asset_path, exc))
        return False


def ensure_asset(name, package_path=KNIGHT_CONTENT, asset_class=None):
    """Load the asset if it exists, otherwise create it. Returns the UObject or None."""
    full = "{}/{}".format(package_path, name)
    if unreal.EditorAssetLibrary.does_asset_exist(full):
        return unreal.EditorAssetLibrary.load_asset(full)

    factory = unreal.DataAssetFactory()
    try:
        factory.set_editor_property("data_asset_class", asset_class)
    except Exception as exc:  # noqa: BLE001
        warn("DataAssetFactory would not take the class ({}); trying anyway".format(exc))

    asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        asset_name=name, package_path=package_path, asset_class=asset_class, factory=factory
    )
    if asset is None:
        err("could not create {}".format(full))
    return asset


def save_asset(asset):
    """modify() + forced save.

    A DataAsset edited through a path the editor does not track stays 'clean', and the
    default only_if_is_dirty=True then writes nothing while still returning True.
    That is the exact failure that makes a build look successful with default values.
    """
    if asset is None:
        return False
    try:
        asset.modify()
        saved = unreal.EditorAssetLibrary.save_loaded_asset(asset, False)
        if not saved:
            warn("save_loaded_asset returned False for {}".format(asset.get_name()))
        return bool(saved)
    except Exception as exc:  # noqa: BLE001
        name = asset.get_name() if hasattr(asset, "get_name") else str(asset)
        warn("could not save {}: {}".format(name, exc))
        return False


# ---------------------------------------------------------------- level ------
def editor_subsystems():
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    try:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    except Exception:  # noqa: BLE001
        world = unreal.EditorLevelLibrary.get_editor_world()
    return actors, world


def level_state():
    """(package_name, looks_saved).

    An untitled level would make save_current_level pop a modal Save-As dialog, which would
    freeze a script-driven session forever. So the caller checks this first.
    """
    try:
        _actors, world = editor_subsystems()
        if world is None:
            return "<no world>", False
        package = world.get_outer().get_name()
        unsaved = ("Temp" in package) or ("Untitled" in package) or (package == "/Engine/Transient")
        return package, not unsaved
    except Exception as exc:  # noqa: BLE001
        return "<unknown: {}>".format(exc), False


# ----------------------------------------------------- project wiring -------
def wiring_problems():
    """Files that decide whether the game runs at all. Cheap to check, expensive to miss."""
    problems = []
    project = project_dir()

    ini = os.path.join(project, "Config", "DefaultEngine.ini")
    text = ""
    if os.path.isfile(ini):
        with open(ini, "r", encoding="utf-8") as handle:
            text = handle.read()
    else:
        problems.append("Config/DefaultEngine.ini is missing")
    if "/Script/KnightCore.KnightGameMode" not in text:
        problems.append("Config/DefaultEngine.ini does not set GlobalDefaultGameMode to "
                        "/Script/KnightCore.KnightGameMode - run the wire step, then restart "
                        "the editor (Play would spawn a default pawn)")

    uprojects = glob.glob(os.path.join(project, "*.uproject"))
    if not uprojects:
        problems.append("no .uproject in {} - is this the project root?".format(project))
    else:
        try:
            with open(uprojects[0], "r", encoding="utf-8") as handle:
                data = json.load(handle)
            plugins = {entry.get("Name"): entry.get("Enabled", True) for entry in data.get("Plugins", [])}
            if "KnightCore" not in plugins:
                problems.append("{} does not list the KnightCore plugin - run the wire step".format(
                    os.path.basename(uprojects[0])))
            elif not plugins["KnightCore"]:
                problems.append("the KnightCore plugin is disabled in {} - run the wire step".format(
                    os.path.basename(uprojects[0])))
            if not data.get("Modules"):
                problems.append("the .uproject has no C++ Modules list - it cannot load a C++ plugin")
        except Exception as exc:  # noqa: BLE001
            problems.append("could not read the .uproject ({})".format(exc))

    return problems


# ---------------------------------------------------------------- maths ------
def metres(value):
    """Metres -> Unreal centimetres."""
    return float(value) * 100.0


def name_matches(asset_path, pattern):
    if not pattern:
        return False
    base = asset_path.split(".")[0].rsplit("/", 1)[-1]
    return re.search(pattern, base, re.IGNORECASE) is not None
