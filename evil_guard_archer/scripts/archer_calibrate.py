"""Closed-loop calibration of the ARCHER's finger flex sign.

The roll axis puts each phalanx's local X on the measured hinge up to a sign, and that sign cannot
be derived from the axis - it depends on which way the sculpt's mitten actually folds. So: apply
+curl to the built rig, measure where each distal tip went in the real skin, and score it against
'toward the palm hollow'. Store +1/-1 per digit so archer_digit_table.curl() always folds inward.

Hollow for THIS hand: the fingers hang at x 0.26..0.36 and curl inward (toward smaller x), so the
grip hollow is inside the knuckle row, not along it. The first guard's formula walked along
ROW_AXIS, which on this mesh is nearly +Y and would have pointed at the wrist instead.

  python3 archer_calibrate.py        -> /home/user/work/archer_flex_sign.json
"""
import json
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, '/home/user/work')
import archer_digit_table as fingers
from archer_digit_table import DIGITS, ROW_ORIGIN, ROW_AXIS, FINGER_INNER_X

BLEND = '/home/user/work/archer_rigged.blend'
CAL = '/home/user/work/archer_flex_sign.json'
# palm centre of the archer's gauntlet, from the leather cluster: the digit mass spans
# x 0.255..0.356 / y -0.140..-0.035 / z 0.798..0.870, so the hollow it folds into is just inside
# and above that box. FINGER_INNER_X - 0.055 would put the point inside the torso instead.
HOLLOW = (0.278, -0.070, 0.845)

bpy.ops.wm.open_mainfile(filepath=BLEND)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
pb = arm.pose.bones
print('rig', arm.name, '| bones', len(arm.data.bones), '| pose bones', len(pb))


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


def measure():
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
c1 = measure()
print('pass 1 (all signs +1):  cos with the fold-inward direction')
for k in sorted(c1):
    print('   %-14s %+.2f' % (k, c1[k]))
signs = {k: (1.0 if v >= 0 else -1.0) for k, v in c1.items()}
json.dump(signs, open(CAL, 'w'), indent=1, sort_keys=True)
fingers.CURL_SIGN = signs
c2 = measure()
print('\npass 2 (with calibrated signs):')
bad = 0
for k in sorted(c2):
    ok = c2[k] > 0.25
    bad += 0 if ok else 1
    print('   %-14s %+.2f  %s' % (k, c2[k], 'OK' if ok else 'STILL WRONG'))
print('\n%d digits, %d still folding the wrong way; wrote %s' % (len(c2), bad, CAL))
zero()                       # do not leave the saved blend holding a 52-degree curl
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print('restored to rest pose and re-saved', BLEND)
