#!/usr/bin/env bash
set -euo pipefail

if command -v blender >/dev/null 2>&1 && command -v blender-vision >/dev/null 2>&1; then
  if python3 -c "import bpy, numpy, PIL" >/dev/null 2>&1; then
    exit 0
  fi
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

echo "[1/4] Installing bpy==4.3.0, Pillow, numpy<2, and blender-vision..."
sudo python3 -m pip install --break-system-packages --no-cache-dir \
  "bpy==4.3.0" "Pillow>=10.0" "numpy<2" -e "${REPO_ROOT}/tools/blender_vision"

echo "[2/4] Compiling headless X11/OpenGL/xkb shared-library stubs for bpy..."
STUB_DIR="/usr/local/lib/bpy-headless-stubs"
sudo mkdir -p "${STUB_DIR}"

sudo python3 - <<'PY'
import glob
import os
import subprocess

site_dirs = [p for p in os.sys.path if "dist-packages" in p or "site-packages" in p]
so_files = []
for sd in site_dirs:
    so_files.extend(glob.glob(os.path.join(sd, "bpy", "*.so*")))
    so_files.extend(glob.glob(os.path.join(sd, "bpy", "lib", "*.so*")))

syms = set()
prefixes = (
    "X", "_X", "glX", "gl", "egl", "xkb_", "SM", "ICE", "Smc", "Ice",
)
for so in so_files:
    try:
        out = subprocess.check_output(["nm", "-D", "--undefined-only", so], text=True, stderr=subprocess.DEVNULL)
    except Exception:
        continue
    for line in out.splitlines():
        parts = line.split()
        if not parts:
            continue
        sym = parts[-1].split("@")[0]
        if sym.startswith(prefixes):
            syms.add(sym)

c_src = ["void* __bpy_stub_zero(void) { return 0; }"]
for s in sorted(syms):
    if s.isidentifier():
        c_src.append(f"void* {s}(void) {{ return 0; }}")

stub_c = "/tmp/bpy_x11_gl_stubs.c"
with open(stub_c, "w") as f:
    f.write("\n".join(c_src) + "\n")

needed_sonames = [
    "libX11.so.6",
    "libXext.so.6",
    "libXi.so.6",
    "libXxf86vm.so.1",
    "libXfixes.so.3",
    "libXrender.so.1",
    "libXinerama.so.1",
    "libXrandr.so.2",
    "libXcursor.so.1",
    "libSM.so.6",
    "libICE.so.6",
    "libxkbcommon.so.0",
    "libGL.so.1",
    "libGLX.so.0",
    "libOpenGL.so.0",
    "libEGL.so.1",
]
for soname in needed_sonames:
    out_so = os.path.join("/usr/local/lib/bpy-headless-stubs", soname)
    subprocess.check_call([
        "gcc", "-shared", "-fPIC", "-O2",
        f"-Wl,-soname,{soname}",
        stub_c, "-o", out_so,
    ])
print(f"Built {len(needed_sonames)} headless stub libraries covering {len(syms)} symbols.")
PY

echo "/usr/local/lib/bpy-headless-stubs" | sudo tee /etc/ld.so.conf.d/bpy-headless-stubs.conf >/dev/null
sudo ldconfig

echo "[3/4] Installing /usr/local/bin/blender CLI wrapper..."
sudo tee /usr/local/bin/blender >/dev/null <<'WRAP'
#!/usr/bin/env python3
import os
import runpy
import sys
import bpy

argv = sys.argv[1:]
if "--version" in argv or "-v" in argv:
    print(f"Blender {bpy.app.version_string}")
    sys.exit(0)

if "--factory-startup" in argv:
    bpy.ops.wm.read_factory_settings(use_empty=False)

# Locate blend file (if any positional arg before '--'), '--python' / '-P' script, or '--python-expr'
pre_dash = argv[: argv.index("--")] if "--" in argv else argv
script_path = None
py_expr = None
blend_path = None
i = 0
while i < len(pre_dash):
    a = pre_dash[i]
    if a in ("-P", "--python") and i + 1 < len(pre_dash):
        script_path = pre_dash[i + 1]
        i += 2
        continue
    if a == "--python-expr" and i + 1 < len(pre_dash):
        py_expr = pre_dash[i + 1]
        i += 2
        continue
    if a in ("-b", "--background", "--factory-startup", "-noaudio"):
        i += 1
        continue
    if a.startswith("-"):
        i += 1
        continue
    if a.endswith(".blend") and os.path.exists(a):
        blend_path = a
    i += 1

if blend_path:
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend_path))

if script_path:
    abs_script = os.path.abspath(script_path)
    script_dir = os.path.dirname(abs_script)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    runpy.run_path(abs_script, run_name="__main__")

if py_expr:
    exec(compile(py_expr, "<python-expr>", "exec"), {"__name__": "__main__", "bpy": bpy})
WRAP
sudo chmod +x /usr/local/bin/blender

echo "[4/4] Verifying blender-vision doctor..."
blender-vision doctor
