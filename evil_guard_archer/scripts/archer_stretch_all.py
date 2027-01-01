"""Run the surface-stretch audit on all four clips of the shipped GLB and keep one report.

archer_stretch.py does one clip (it re-imports the GLB, so it is cheap and self-contained);
this wrapper just drives it and folds the per-clip json into reports/archer_stretch.json.

  python3 archer_stretch_all.py  -> /home/user/work/export/archer/archer_stretch.json
"""
import json
import os
import subprocess
import sys

W = "/home/user/work"
OUTD = f"{W}/export/archer"
GLB = os.environ.get("GLB_OVERRIDE", f"{OUTD}/archer_final.glb")
env = dict(os.environ, GLB_OVERRIDE=GLB)

all_clips = {}
for clip in ("Idle", "Walk", "Wave", "Slash"):
    r = subprocess.run(["blender", "--background", "--python", f"{W}/archer_stretch.py", clip],
                       cwd=W, env=env, capture_output=True, text=True, timeout=1800)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        raise SystemExit("stretch audit failed on " + clip)
    print("\n".join(l for l in r.stdout.splitlines()
                    if l.startswith(("clip ", "  f")) or "stretched >" in l))
    all_clips[clip] = json.load(open(f"{OUTD}/archer_stretch.json"))

json.dump({"glb": GLB, "clips": all_clips}, open(f"{OUTD}/archer_stretch.json", "w"), indent=1)
print("\n->", f"{OUTD}/archer_stretch.json")
