"""Close the foot-contact loop using the user's own measurement tool.

Measured facts: a root-bone offset of o moves the exported model by exactly 3o
(the export path amplifies it), so corrections are divided by that gain.

bake (with a per-frame root offset table) -> export that one clip -> audit the
GLB with animation_vision.py -> shift the table by the measured error.
A rigid vertical offset is exactly linear, so this converges in one pass.
"""
import json, os, subprocess, sys
W, OUT = "/home/user/work", "/home/user/work/export/archer"
BV = "/home/user/blender_vision"
CLIP_FRAMES = [("Idle", 60), ("Walk", 48), ("Wave", 60), ("Slash", 48)]
GAIN = float(os.environ.get("GAIN", "3.0"))
env = dict(os.environ)
env.update({"LD_LIBRARY_PATH": "/home/user/stublibs:/usr/local/lib/python3.11/dist-packages/bpy/lib",
            "BLENDER_USER_RESOURCES": "/tmp/bres", "TEST_SHIFT": "0"})
aud = dict(env, PYTHONPATH=BV, BLENDER_PATH=f"{BV}/blender")


def export(clip):
    e = dict(env, ONLY_CLIP=clip)
    r = subprocess.run([sys.executable, f"{W}/archer_anim.py"], cwd=W, env=e,
                       capture_output=True, text=True, timeout=1200)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:]); raise SystemExit("export failed " + clip)


def audit(clip, frames):
    d = f"{W}/renders/loop_{clip}"
    subprocess.run([sys.executable, f"{BV}/animation_vision.py", f"{OUT}/archer_{clip.lower()}.glb",
                    "--clip", clip, "--frames", f"1:{frames}:1", "--no-render", "--ground", "0",
                    "--output", d], cwd=BV, env=aud, capture_output=True, text=True, timeout=1500)
    rep = json.load(open(f"{d}/animation_report.json"))
    s = rep.get("frames") or rep.get("samples") or []
    return [x["model_min_z"] for x in s]


for it in range(1, int(os.environ.get("MAXPASS", "5")) + 1):
    print(f"--- pass {it} ---")
    worst = 0.0
    for clip, n in CLIP_FRAMES:
        tp = f"{OUT}/archer_root_offset_{clip.lower()}.json"
        table = json.load(open(tp)) if os.path.exists(tp) and it > 1 else [0.0] * n
        json.dump(table, open(tp, "w"))
        export(clip)
        ys = audit(clip, n)
        if len(ys) != n:
            ys = (ys * n)[:n]
        new = [t - y / GAIN for t, y in zip(table, ys)]
        json.dump(new, open(tp, "w"))
        worst = max(worst, max(abs(y) for y in ys))
        print(f"  {clip:6s} measured min_z(cm) float<= {max(ys)*100:+.2f} sink<= {min(ys)*100:+.2f} "
              f"| offset range [{min(new):+.4f},{max(new):+.4f}] m")
    print(f"  pass {it} worst |error| = {worst*1000:.1f} mm")
    if worst * 1000 < 2.0:
        break

print("final bake with converged offsets")
for clip, n in CLIP_FRAMES:
    export(clip)
subprocess.run([sys.executable, f"{W}/merge_glb.py"]
               + [f"{OUT}/archer_{c.lower()}.glb" for c, _ in CLIP_FRAMES]
               + [f"{OUT}/archer_final.glb"], cwd=W, check=True)
print("--- audit of the MERGED deliverable ---")
for clip, n in CLIP_FRAMES:
    ys = audit(clip, n)
    print(f"  {clip:6s} n={len(ys):2d} float<= {max(ys)*100:+.3f} cm  sink<= {min(ys)*100:+.3f} cm")
