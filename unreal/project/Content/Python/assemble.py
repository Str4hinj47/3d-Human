"""Knight Kit assembly entry point.

Normal use, in the editor's Output Log (switch the dropdown from Cmd to Python):

    import assemble; assemble.main()

If init_unreal.py loaded, a shortcut exists too:

    kk()
    kk("verify")

Steps: check | wire | discover | config | level | verify | smoke | all

`all` ends with `smoke`, which starts Play In Editor for a few seconds and checks that the
pawn, its controller, the enemy AI and the HUD actually came up. Its verdict appears in the
log a few seconds after the step returns. Run the steps individually to skip it.
"""

import os
import sys
import time

STEPS = ("check", "wire", "discover", "config", "level", "verify", "smoke")


def _ensure_import_path():
    """Content/Python is added to sys.path by the Python plugin; this is the belt to that brace."""
    try:
        import unreal  # noqa: F401

        content_python = os.path.join(
            unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Python")
        if os.path.isdir(content_python) and content_python not in sys.path:
            sys.path.insert(0, content_python)
    except Exception:  # noqa: BLE001
        pass


def _load_modules():
    _ensure_import_path()
    try:
        from knightkit import build, discover, smoke, ue, verify, wire

        return build, discover, smoke, ue, verify, wire
    except Exception as exc:  # noqa: BLE001
        print("[KK] Could not import the knightkit package: {}".format(exc))
        print("[KK] sys.path contains:")
        for entry in sys.path:
            print("[KK]    {}".format(entry))
        print("[KK] Expected the scripts in <Project>/Content/Python/knightkit/. "
              "If that folder is missing, unpack the project again.")
        return None


def check(ue):
    import unreal

    ue.log("=" * 64)
    ue.log("Knight Kit check")
    ue.log("engine : {}".format(ue.engine_version()))
    ue.log("python : {}".format(ue.python_version()))
    ue.log("project: {}".format(ue.project_dir()))
    ue.log("manifest: {} ({})".format(
        ue.manifest_path(), "found" if os.path.isfile(ue.manifest_path()) else "MISSING"))

    missing = [name for name in ("KnightCharacter", "KnightConfig", "KnightGameMode", "KnightHUD")
               if not hasattr(unreal, name)]
    for name in ("KnightCharacter", "KnightConfig", "KnightGameMode", "KnightHUD"):
        ue.log("{:<16} {}".format(name, "MISSING" if name in missing else "loaded"))

    package, saved = ue.level_state()
    ue.log("level  : {}{}".format(package, "" if saved else "   (not saved yet)"))

    wiring = ue.wiring_problems()
    for item in wiring:
        ue.err("  - " + item)

    ue.log("-" * 64)
    if missing:
        ue.err("FIX THIS FIRST: the KnightCore plugin is enabled but its classes are not loaded.")
        ue.err("  1. Edit > Plugins > search KnightCore > enable > restart the editor.")
        ue.err("  2. If it was already enabled, the module did not compile: in the editor use the")
        ue.err("     Compile button, or close the editor and build the project (VS 2022).")
        ue.err("  3. Re-run: import assemble; assemble.main([\"check\"])")
    else:
        ue.log("Environment OK. Next: assemble.main([\"wire\"]) then [\"discover\"] then [\"all\"].")
    ue.log("=" * 64)
    return not missing


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if isinstance(argv, str):
        argv = [argv]
    argv = [str(item).strip().lower() for item in list(argv) if str(item).strip()]
    if not argv:
        argv = ["all"]
    if "all" in argv:
        argv = list(STEPS)

    modules = _load_modules()
    if modules is None:
        return False

    build, discover, smoke, ue, verify, wire = modules
    started = time.time()
    ok = True

    for step in argv:
        step_started = time.time()
        ue.log(">> {}".format(step))

        if step == "check":
            ok = check(ue) and ok
        elif step == "wire":
            ok = ue.guard("wire", wire.run)[0] and ok
        elif step == "discover":
            ok = ue.guard("discover", discover.run)[0] and ok
        elif step == "config":
            ok = ue.guard("config", lambda: build.build_data_assets(ue.load_manifest()))[0] and ok
        elif step == "level":
            ok = ue.guard("level", lambda: build.build_level(
                ue.load_manifest(), build.build_data_assets(ue.load_manifest())))[0] and ok
        elif step == "verify":
            ok = ue.guard("verify", verify.run)[0] and ok
        elif step == "smoke":
            ok = ue.guard("smoke", smoke.run)[0] and ok
        elif step in ("help", "-h", "--help"):
            ue.log("steps: {}".format(" | ".join(STEPS)))
        else:
            ue.err("unknown step '{}'. steps: {}".format(step, " | ".join(STEPS)))
            ok = False

        ue.log("<< {} finished in {:.1f}s".format(step, time.time() - step_started))

    ue.log("done in {:.1f}s. success={}".format(time.time() - started, ok))
    if "smoke" in argv and ok:
        ue.log("the playtest verdict (SMOKE TEST PASSED / FAILED) prints in a few seconds - "
               "keep this log open.")
    return ok


if __name__ == "__main__":
    main()
