"""Runs once when the editor starts, so the commands are visible without reading a README."""

try:
    import sys

    import unreal

    def kk(steps=None):
        """Run the Knight Kit. kk() runs everything, kk('verify') runs one step."""
        for name in [m for m in list(sys.modules) if m == "assemble" or m.startswith("knightkit")]:
            del sys.modules[name]
        import assemble

        return assemble.main(steps)

    import builtins

    builtins.kk = kk

    unreal.log("[KK] Knight Kit loaded. In the Python console: kk() runs every step, "
               "kk('verify') runs one, kk('smoke') boots the game and checks it.")
except Exception as exc:  # noqa: BLE001
    try:
        import unreal as _u

        _u.log_warning("[KK] init_unreal.py failed: {}".format(exc))
    except Exception:  # noqa: BLE001
        pass
