"""Step: discover. Look at what art actually exists, and suggest it for the manifest slots.

This step NEVER invents a path. It only reports what it found, and auto-fills a
slot when exactly one asset in the whole project matches that slot's pattern.
"""

import os

from . import ue

TYPE_TO_CLASS = {
    "skeletal_mesh": "SkeletalMesh",
    "anim_instance_class": "AnimBlueprint",
    "static_mesh": "StaticMesh",
    "anim_montage": "AnimMontage",
}


def _candidates(slot, buckets):
    wanted = TYPE_TO_CLASS.get(slot.get("type"))
    if not wanted:
        return []
    found = []
    for path in buckets.get(wanted, []):
        if ue.name_matches(path, slot.get("match")):
            found.append(path)
    return sorted(found)


def run():
    ue.log("engine {} - project {}".format(ue.engine_version(), ue.project_dir()))
    manifest = ue.load_manifest()
    buckets = ue.list_assets_of("/Game")

    counts = ", ".join("{}={}".format(k, len(v)) for k, v in sorted(buckets.items()) if v)
    ue.log("assets under /Game: {}".format(counts or "nothing yet"))

    filled, ambiguous, missing = [], [], []

    for name, slot in manifest.get("slots", {}).items():
        if slot.get("resolved"):
            ue.log("slot {:<22} already set  -> {}".format(name, slot["resolved"]))
            continue

        found = _candidates(slot, buckets)
        if len(found) == 1:
            slot["resolved"] = found[0]
            filled.append(name)
            ue.log("slot {:<22} auto-filled  -> {}".format(name, found[0]))
        elif len(found) == 0:
            missing.append(name)
            ue.log("slot {:<22} nothing matched /{}".format(name, slot.get("match", "")))
        else:
            ambiguous.append((name, found))
            ue.log("slot {:<22} {} candidates, left empty on purpose:".format(name, len(found)))
            for path in found[:6]:
                ue.log("        {}".format(path))
            if len(found) > 6:
                ue.log("        ... and {} more".format(len(found) - 6))

    manifest["discovered"] = {
        "engine": ue.engine_version(),
        "buckets": {k: v for k, v in buckets.items() if v},
    }
    ue.save_manifest(manifest)

    report = os.path.join(ue.out_dir(), "discovered.json")
    import json

    with open(report, "w", encoding="utf-8") as handle:
        json.dump(manifest["discovered"], handle, indent=2)

    ue.log("--- discover summary ---")
    ue.log("auto-filled: {}".format(", ".join(filled) if filled else "none"))
    ue.log("needs a human decision (several candidates): {}".format(
        ", ".join(name for name, _ in ambiguous) if ambiguous else "none"))
    ue.log("empty (game still runs, greybox placeholders used): {}".format(
        ", ".join(missing) if missing else "none"))
    if ambiguous:
        ue.warn("To fill a slot: right click the asset in the Content Browser -> "
                "Copy Reference, then paste the /Game/... part into asset_manifest.json "
                "under that slot's \"resolved\" field, and re-run the config step.")
    return True
