"""Measure how a root-bone offset in Blender maps to the model height in the GLB."""
import json, os, subprocess, sys
W, OUT, BV = "/home/user/work", "/home/user/work/export", "/home/user/blender_vision"
env = dict(os.environ, LD_LIBRARY_PATH="/home/user/stublibs:/usr/local/lib/python3.11/dist-packages/bpy/lib",
           BLENDER_USER_RESOURCES="/tmp/bres", TEST_SHIFT="0")
aud = dict(env, PYTHONPATH=BV, BLENDER_PATH=f"{BV}/blender")

def run(clip, table):
    json.dump(table, open(f"{OUT}/root_offset_{clip.lower()}.json", "w"))
    subprocess.run([sys.executable, f"{W}/guard_anim.py"], cwd=W,
                   env=dict(env, ONLY_CLIP=clip), check=True, capture_output=True, text=True, timeout=900)
    d = f"{W}/renders/cal_{clip}"
    subprocess.run([sys.executable, f"{BV}/animation_vision.py", f"{OUT}/evil_guard_{clip.lower()}.glb",
                    "--clip", clip, "--frames", f"1:{len(table)}:1", "--no-render", "--ground", "0",
                    "--output", d], cwd=BV, env=aud, check=True, capture_output=True, text=True, timeout=900)
    rep = json.load(open(f"{d}/animation_report.json"))
    return [x["model_min_z"] for x in (rep.get("frames") or rep.get("samples"))]

for clip, n in [("Walk", 48), ("Slash", 48), ("Idle", 60)]:
    e0 = run(clip, [0.0] * n)
    while len(e0) < n: e0.append(e0[-1])
    c = 0.05
    e1 = run(clip, [c] * n)
    while len(e1) < n: e1.append(e1[-1])
    g = [(b - a) / c for a, b in zip(e0, e1)]
    print(f"{clip}: baseline min_z(cm) {[round(v*100,1) for v in e0[:10]]}...")
    print(f"{clip}: shifted  min_z(cm) {[round(v*100,1) for v in e1[:10]]}...")
    print(f"{clip}: gain (dError/dOffset) min {min(g):.2f} max {max(g):.2f} mean {sum(g)/len(g):.2f}\n")
