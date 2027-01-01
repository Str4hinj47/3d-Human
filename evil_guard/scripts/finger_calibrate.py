"""Closed-loop calibration of the finger flex direction.

For each digit and hand: apply +curl, measure where the distal tip actually went, and
compare with "toward the grip hollow" (the direction a gripping hand folds its digits).
Store +1/-1 per digit so fingers.py's curl() always folds inward. Two passes, because
the first is what tells you the sign; the second proves it.
"""
import bpy, json, os, sys, numpy as np
from mathutils import Vector
sys.path.insert(0, '/home/user/work')
import fingers
from fingers import DIGITS, ROW_ORIGIN, ROW_AXIS

BLEND = '/home/user/work/evil_guard_rigged.blend'
CAL = '/home/user/work/finger_flex_sign.json'
HOLLOW = np.array([ROW_ORIGIN[0] - 0.030 * ROW_AXIS[0], ROW_ORIGIN[1] - 0.030 * ROW_AXIS[1], 0.930])

bpy.ops.wm.open_mainfile(filepath=BLEND)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
pb = arm.pose.bones


def chain(nm, side):
    for d, tb, mcp, pip, tip in DIGITS:
        if d == nm:
            s = 1.0 if side == 'L' else -1.0
            return (np.array([mcp[0] * s, mcp[1], mcp[2]]), np.array([tip[0] * s, tip[1], tip[2]]))


def zero():
    for p in pb:
        if p.name.split('_')[0] in [d[0] for d in DIGITS]:
            p.rotation_mode = 'XYZ'
            p.rotation_euler = Vector((0, 0, 0))
    bpy.context.view_layer.update()


def tips():
    return {p.name: np.array(arm.matrix_world @ (p.matrix @ Vector((0, p.bone.length, 0))))
            for p in pb if p.name.split('_')[0] in [d[0] for d in DIGITS]}


def measure(signs):
    zero()
    a = tips()
    for k, v in fingers.curl(52).items():
        pb[k].rotation_mode = 'XYZ'
        pb[k].rotation_euler = Vector(v)
    bpy.context.view_layer.update()
    b = tips()
    out = {}
    for nm, side in [(d[0], s) for d in DIGITS for s in ('L', 'R')]:
        bn = f'{nm}_02.{side}'
        mv = b[bn] - a[bn]
        if np.linalg.norm(mv) < 1e-6:
            out[f'{nm}.{side}'] = 0.0
            continue
        dirn = mv / np.linalg.norm(mv)
        mcp, tip = chain(nm, side)
        axd = tip - mcp
        axd /= np.linalg.norm(axd)
        sgn = 1.0 if side == 'L' else -1.0
        hollow = np.array([HOLLOW[0] * sgn, HOLLOW[1], HOLLOW[2]])
        to_h = hollow - mcp
        to_h = to_h - np.dot(to_h, axd) * axd
        to_h /= max(np.linalg.norm(to_h), 1e-9)
        out[f'{nm}.{side}'] = float(np.dot(dirn, to_h))
    return out


fingers.CURL_SIGN = {}
c1 = measure(None)
print("pass 1 (all signs +1):  cos with fold-inward direction")
for k in sorted(c1):
    print(f"   {k:14s} {c1[k]:+.2f}")
signs = {k: (1.0 if v >= 0 else -1.0) for k, v in c1.items()}
json.dump(signs, open(CAL, 'w'), indent=1, sort_keys=True)
fingers.CURL_SIGN = signs
c2 = measure(None)
print("\npass 2 (with calibrated signs):")
bad = 0
for k in sorted(c2):
    ok = c2[k] > 0.25
    bad += 0 if ok else 1
    print(f"   {k:14s} {c2[k]:+.2f}  {'OK' if ok else 'STILL WRONG'}")
print(f"\n{len(c2)} digits, {bad} still folding the wrong way; wrote {CAL}")
