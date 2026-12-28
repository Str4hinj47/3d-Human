#!/usr/bin/env python3
"""Minimal `blender` CLI shim backed by the PyPI `bpy` wheel (Blender-as-a-module).
Supports exactly what blender-vision's runner uses:
  blender --version
  blender --background --factory-startup --python-expr "<expr>"
  blender --background --factory-startup --python-exit-code 1 --python script.py -- args...
"""
import runpy
import sys
import traceback


def main(argv):
    if argv == ["--version"]:
        print("Blender 4.2.0")
        print("    build date: 2024-07-16 (bpy wheel shim for blender-vision)")
        return 0

    python_expr = None
    python_file = None
    rest_args = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--":
            rest_args = argv[i + 1:]
            break
        elif a == "--python-expr" and i + 1 < len(argv):
            python_expr = argv[i + 1]
            i += 2
        elif a == "--python" and i + 1 < len(argv):
            python_file = argv[i + 1]
            i += 2
        elif a == "--python-exit-code" and i + 1 < len(argv):
            i += 2
        elif a in ("--background", "-b", "--factory-startup", "--window-border",
                   "--noaudio", "--disable-depsgraph-on-conversion"):
            i += 1
        elif a.startswith("--python-text"):
            i += 1
        else:
            i += 1

    import bpy  # noqa: F401  (initialise Blender embedded Python)

    exit_code = 0
    try:
        if python_expr is not None:
            code = compile(python_expr, "<python-expr>", "exec")
            exec(code, {"__name__": "__main__", "__file__": "<python-expr>"})
        if python_file is not None:
            # Preserve full blender-style argv so harness `--` parsing works.
            sys.argv = [python_file] + argv[argv.index("--"):] if "--" in argv else [python_file]
            runpy.run_path(python_file, run_name="__main__")
    except SystemExit as exc:
        exit_code = int(exc.code or 0) if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    except Exception:
        traceback.print_exc()
        exit_code = 1
    return exit_code


if __name__ == "__main__":
    import os

    _code = main(sys.argv[1:])
    # bpy-as-module can segfault during interpreter teardown (Blender cleanup
    # assumes a real blender binary lifecycle). All work is already flushed to
    # disk by Blender ops at this point, so hard-exit with the intended code.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(int(_code))
