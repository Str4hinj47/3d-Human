"""Step: wire. Point the project at the plugin's GameMode and make sure the keys are mapped.

Text surgery on three small files, with .kk.bak backups. No gameplay logic here.
"""

import glob
import json
import os

from . import ue

GAMEMODE_CLASS = "/Script/KnightCore.KnightGameMode"
SECTION = "[/Script/EngineSettings.GameMapsSettings]"
INPUT_SECTION = "[/Script/Engine.InputSettings]"

INPUT_CLASS_LINES = [
    'DefaultPlayerInputClass=/Script/Engine.PlayerInput',
    'DefaultInputComponentClass=/Script/Engine.InputComponent',
]

INPUT_LINES = [
    '+AxisMappings=(AxisName="MoveForward",Scale=1.000000,Key=W)',
    '+AxisMappings=(AxisName="MoveForward",Scale=-1.000000,Key=S)',
    '+AxisMappings=(AxisName="MoveRight",Scale=1.000000,Key=D)',
    '+AxisMappings=(AxisName="MoveRight",Scale=-1.000000,Key=A)',
    '+AxisMappings=(AxisName="Turn",Scale=1.000000,Key=MouseX)',
    '+AxisMappings=(AxisName="LookUp",Scale=-1.000000,Key=MouseY)',
    '+ActionMappings=(ActionName="Attack",bShift=False,bCtrl=False,bAlt=False,bCmd=False,Key=LeftMouseButton)',
    '+ActionMappings=(ActionName="Jump",bShift=False,bCtrl=False,bAlt=False,bCmd=False,Key=SpaceBar)',
]


def _backup(path):
    backup = path + ".kk.bak"
    if not os.path.isfile(backup):
        with open(path, "r", encoding="utf-8") as src, open(backup, "w", encoding="utf-8") as dst:
            dst.write(src.read())


def _ensure_uproject_plugin(project):
    matches = glob.glob(os.path.join(project, "*.uproject"))
    if not matches:
        ue.err("no .uproject found in {} - is this the project root?".format(project))
        return False

    uproject = matches[0]
    with open(uproject, "r", encoding="utf-8") as handle:
        data = json.load(handle)

    plugins = data.setdefault("Plugins", [])
    for entry in plugins:
        if entry.get("Name") == "KnightCore":
            entry["Enabled"] = True
            break
    else:
        plugins.append({"Name": "KnightCore", "Enabled": True})

    if not data.get("Modules"):
        ue.warn("this .uproject has no C++ Modules list: create the project as a C++ project, "
                "not a Blueprint project, or the plugin cannot compile.")

    _backup(uproject)
    with open(uproject, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)
        handle.write("\n")
    ue.log("uproject: KnightCore plugin enabled ({})".format(os.path.basename(uproject)))
    return True


def _ensure_ini_key(project, relative, section, key, value):
    path = os.path.join(project, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)

    lines = []
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.read().splitlines()

    # Already present? Leave it alone, but report the difference.
    for line in lines:
        if line.strip().startswith(key + "="):
            current = line.split("=", 1)[1].strip()
            if current != value:
                ue.warn("{} already sets {}={} (expected {}). Left untouched - "
                        "check Project Settings > Maps & Modes.".format(
                            relative, key, current, value))
            else:
                ue.log("{}: {} already correct".format(relative, key))
            return True

    if section in lines:
        lines.insert(lines.index(section) + 1, "{}={}".format(key, value))
    else:
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend([section, "{}={}".format(key, value)])

    if os.path.isfile(path):
        _backup(path)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    ue.log("{}: added {}={}".format(relative, key, value))
    return True


def _ensure_input(project):
    path = os.path.join(project, "Config", "DefaultInput.ini")
    os.makedirs(os.path.dirname(path), exist_ok=True)

    lines = []
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.read().splitlines()

    blob = "\n".join(lines)
    if 'ActionName="Attack"' in blob:
        ue.log("DefaultInput.ini: Attack is already mapped")
        return True

    marker = "; --- knight prototype mappings (added by knightkit wire) ---"
    block = [marker] + INPUT_LINES

    if INPUT_SECTION in lines:
        at = lines.index(INPUT_SECTION) + 1
        lines[at:at] = block
    else:
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend([INPUT_SECTION] + block)

    if os.path.isfile(path):
        _backup(path)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    ue.log("DefaultInput.ini: added {} legacy mappings".format(len(INPUT_LINES)))
    return True


def _ensure_input_classes(project):
    """Force the classic input classes.

    Enhanced Input is the engine default, and this kit binds legacy axis/action names.
    Leaving the default classes in place makes "which system owns the key" ambiguous;
    pinning them makes input deterministic without creating a single asset.
    """
    path = os.path.join(project, "Config", "DefaultInput.ini")
    os.makedirs(os.path.dirname(path), exist_ok=True)

    lines = []
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.read().splitlines()

    blob = "\n".join(lines)
    missing = [line for line in INPUT_CLASS_LINES if line.split("=")[0] + "=" not in blob]
    if not missing:
        ue.log("DefaultInput.ini: classic input classes already pinned")
        return True

    if INPUT_SECTION in lines:
        at = lines.index(INPUT_SECTION) + 1
        lines[at:at] = missing
    else:
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend([INPUT_SECTION] + missing)

    if os.path.isfile(path):
        _backup(path)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    ue.log("DefaultInput.ini: pinned {} legacy input class line(s)".format(len(missing)))
    return True


def _point_at_map(project):
    """If the courtyard map exists, make it the default/startup map. Harmless if it does not."""
    import unreal

    if not unreal.EditorAssetLibrary.does_asset_exist("/Game/Maps/Courtyard"):
        ue.log("no /Game/Maps/Courtyard yet - default map left alone (save your level there)")
        return

    _ensure_ini_key(project, os.path.join("Config", "DefaultEngine.ini"), SECTION,
                    "GameDefaultMap", "/Game/Maps/Courtyard")
    _ensure_ini_key(project, os.path.join("Config", "DefaultEngine.ini"), SECTION,
                    "EditorStartupMap", "/Game/Maps/Courtyard")


def run():
    project = ue.project_dir()
    ue.log("wiring project at {}".format(project))

    ok = _ensure_uproject_plugin(project)
    if not ok:
        return False

    _ensure_ini_key(project, os.path.join("Config", "DefaultEngine.ini"),
                    SECTION, "GlobalDefaultGameMode", GAMEMODE_CLASS)
    _ensure_input(project)
    _ensure_input_classes(project)
    _point_at_map(project)

    ue.log("--- wire done ---")
    ue.log("Restart the editor once so the plugin module and the new GameMode load.")
    return True
