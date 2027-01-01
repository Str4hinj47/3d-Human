"""A few extra correction passes on the clips that still dip."""
import json, os, subprocess, sys
W, OUT, BV = "/home/user/work", "/home/user/work/export", "/home/user/blender_vision"
env = dict(os.environ, LD_LIBRARY_PATH="/home/user/stublibs:/usr/local/lib/python3.11/dist-packages/bpy/lib",
           BLENDER_USER_RESOURCES="/tmp/bres", TEST_SHIFT="0")
aud = dict(env, PYTHONPATH=BV, BLENDER_PATH=f"{BV}/blender")
def export(clip):
    subprocess.run([sys.executable, f"{W}/guard_anim.py"], cwd=W, env=dict(env, ONLY_CLIP=clip),
                   check=True, capture_output=True, text=True, timeout=900)
def audit(clip, n):
    subprocess.run([sys.executable, f"{BV}/animation_vision.py", f"{OUT}/evil_guard_{clip.lower()}.glb",
                    "--clip", clip, "--frames", f"1:{n}:1", "--no-render", "--ground", "0",
                    "--output", f"{W}/renders/pol_{clip}"], cwd=BV, env=aud, check=True,
                   capture_output=True, text=True, timeout=900)
    s = json.load(open(f"{W}/renders/pol_{clip}/animation_report.json"))
    s = s.get("frames") or s["samples"]
    return [x["model_min_z"] for x in s]
for clip, n in [("Slash", 48), ("Walk", 48)]:
    tp = f"{OUT}/root_offset_{clip.lower()}.json"
    for it in range(4):
        export(clip)
        ys = audit(clip, n)
        tab = json.load(open(tp))
        worst = max(abs(y) for y in ys)
        print(f"{clip} pass{it}: worst {worst*1000:.2f} mm  (float {max(ys)*100:+.3f} / sink {min(ys)*100:+.3f} cm)")
        if worst * 1000 < 1.2:
            break
        json.dump([t - y / 3.0 for t, y in zip(tab, ys)], open(tp, "w"))
subprocess.run([sys.executable, f"{W}/merge_glb.py", f"{OUT}/evil_guard_idle.glb", f"{OUT}/evil_guard_walk.glb",
                f"{OUT}/evil_guard_wave.glb", f"{OUT}/evil_guard_slash.glb", f"{OUT}/evil_guard_final.glb"],
               cwd=W, check=True)
