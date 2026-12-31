#!/usr/bin/env python3
"""Blender-compatible CLI shim backed by the PyPI ``bpy`` module.

The sandbox has no Blender executable and no apt network access, but the
``bpy`` wheel from PyPI provides the exact same headless ``bpy`` API.  This
shim accepts the subset of the Blender command line used by
``blender_vision`` (and by hand) and dispatches it into the embedded Blender:

    blender --background --factory-startup --python-exit-code 1 \
            --python script.py -- arg1 arg2
    blender --background --factory-startup --python-expr "..."
    blender --version

It is generated/owned by scripts/setup_blender_bpy.sh so the whole toolchain
is reproducible from the repository alone.
"""

from __future__ import annotations

import os
import runpy
import sys


def _find_option(argv: list[str], name: str) -> tuple[int, str] | None:
    for i, a in enumerate(argv):
        if a == name and i + 1 < len(argv):
            return i, argv[i + 1]
        if a.startswith(name + "="):
            return i, a.split("=", 1)[1]
    return None


def main(argv: list[str]) -> int:
    # Make the bundled Blender shared libraries resolvable.
    import bpy  # noqa: F401  (importing it here validates the environment)

    script = _find_option(argv, "--python")
    expr = _find_option(argv, "--python-expr")

    # Emulate `--version` / `--version-only` probes used by blender-vision doctor.
    if any(a in ("--version", "--version-only", "-v") for a in argv):
        print(f"Blender {bpy.app.version_string} (bpy module)")
        return 0

    if script is not None and expr is not None:
        sys.stderr.write("bpy shim: pass either --python or --python-expr, not both\n")
        return 2

    if expr is not None:
        try:
            exec(compile(expr[1], "<bpy-expr>", "exec"), {"__name__": "__main__", "bpy": bpy})
        except Exception:
            import traceback

            traceback.print_exc()
            sys.stderr.write("bpy shim: --python-expr failed\n")
            return 1
        return 0

    if script is not None:
        script_path = os.path.abspath(script[1])
        if not os.path.isfile(script_path):
            sys.stderr.write(f"bpy shim: script not found: {script_path}\n")
            return 2
        # Blender keeps the full argv visible to scripts (harness reads the `--`
        # separator), so leave sys.argv untouched.
        try:
            runpy.run_path(script_path, run_name="__main__")
        except SystemExit as exc:
            return int(exc.code or 0)
        except Exception:
            import traceback

            traceback.print_exc()
            return 1
        return 0

    sys.stderr.write(
        "bpy shim: nothing to do. Expected --python <script> or --python-expr <code>.\n"
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
