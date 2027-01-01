"""Measure the archer's gauntlet and EMIT archer_digit_table.py (fingers.py's twin).

What this model's hand actually is (from the close-up renders and the leather segmentation): a
brown leather gauntlet whose fingers are sculpted as ONE fused mitten plus a forward lobe, hanging
7.2 cm from a knuckle line at z 0.865, spanning y -0.140 (front) to -0.035 (back). It is not five
separate digits, so the chains are laid along the measured SURFACE FLOW: five bands across the
knuckle row (front = thumb side, because a left hand hanging palm-inward puts the thumb forward),
each band's own verts giving MCP / PIP / TIP.

The skeleton stays identical to the first guard (5 digits x 2 phalanges x 2 hands) so animation
clips and the game's retarget contract carry over 1:1; the chains are placed where this mesh's
surface actually is, and every chain is validated to lie inside the leather.

  python3 archer_mkfingers.py            # writes /home/user/work/archer_digit_table.py
"""
import json
import os

import bpy
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

FBXD = '/home/user/work/archer/Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture_fbx'
FBX = os.path.join(FBXD, 'Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.fbx')
TEX = os.path.join(FBXD, 'Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.png')
OUT = '/home/user/work/archer_digit_table.py'

NAMES = ['thumb', 'index', 'middle', 'ring', 'pinky']   # front (-y) to back (+y) of a left hand

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
me = ob.data
MW = np.array(ob.matrix_world)
c = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', c)
P = c.reshape(-1, 3).astype(np.float64) @ MW[:3, :3].T + MW[:3, 3]
P[:, 2] -= P[:, 2].min()

uvl = me.uv_layers.active.data
lu = np.empty(len(uvl) * 2, dtype=np.float32)
uvl.foreach_get('uv', lu)
lu = lu.reshape(-1, 2)
li = np.empty(len(me.loops), dtype=np.int32)
me.loops.foreach_get('vertex_index', li)
arr = np.asarray(Image.open(TEX).convert('RGB'), dtype=np.float64) / 255.0
Hi, Wi = arr.shape[0], arr.shape[1]
col = np.zeros((len(P), 3))
cnt = np.zeros(len(P), dtype=int)
np.add.at(col, li, arr[np.clip((1 - lu[:, 1] % 1.0) * (Hi - 1), 0, Hi - 1).astype(int),
                       np.clip((lu[:, 0] % 1.0) * (Wi - 1), 0, Wi - 1).astype(int)])
np.add.at(cnt, li, 1)
col /= np.maximum(cnt, 1)[:, None]
r, g, b = col[:, 0], col[:, 1], col[:, 2]
leather = (cnt > 0) & (r > b + 0.045) & (r > 0.10) & (r < 0.52) & (g > b) & (g < 0.36) & (b < 0.30)
BOX = (P[:, 0] > 0.22) & (P[:, 0] < 0.40) & (P[:, 1] > -0.20) & (P[:, 1] < 0.02) & \
      (P[:, 2] > 0.76) & (P[:, 2] < 0.98)
A = P[np.where(BOX & leather)[0]]
print('gauntlet leather verts %d  x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f' % (
    len(A), A[:, 0].min(), A[:, 0].max(), A[:, 1].min(), A[:, 1].max(), A[:, 2].min(), A[:, 2].max()))

PLATE_Z = 0.905
FINGER_TOP = 0.870            # at/above this a vert is cuff or back of hand, not a digit
plate = A[A[:, 2] > PLATE_Z]
c0 = plate.mean(0)
_, sv, vt = np.linalg.svd(plate - c0, full_matrices=False)
ROW = np.array([vt[0][0], vt[0][1], 0.0])
if ROW[1] < 0:                       # the row must run front (-y) to back (+y)
    ROW = -ROW
ROW /= np.linalg.norm(ROW)
t = (A - c0) @ ROW
hang = A[:, 2] < FINGER_TOP
t0, t1 = float(t[hang].min()), float(t[hang].max())
print('plate n %d centre %s  ROW %s  hanging t %+.3f..%+.3f' % (
    len(plate), np.round(c0, 4).tolist(), np.round(ROW, 4).tolist(), t0, t1))

edges = np.linspace(t0, t1, len(NAMES) + 1)
DIGITS, HINGE, report = [], {}, []
for i, nm in enumerate(NAMES):
    ta, tb = float(edges[i]), float(edges[i + 1])
    tc = 0.5 * (ta + tb)
    m = hang & (t >= ta - 0.004) & (t < tb + 0.004)
    Q = A[m]
    if len(Q) < 12:
        print('  %-6s SKIP: only %d verts in band' % (nm, len(Q)))
        continue
    zs = np.argsort(Q[:, 2])
    k = max(3, len(Q) // 8)
    mcp = Q[zs[-k:]].mean(0)
    tip = Q[zs[:k]].mean(0)
    mid = Q[zs[len(Q) // 4: len(Q) // 2]].mean(0)
    # hinge = perpendicular to both the digit direction and the way the tip curls
    d = tip - mcp
    d /= max(np.linalg.norm(d), 1e-6)
    inner = np.array([A[:, 0].min(), tc + c0[1], 0.0]) - mcp      # toward the palm hollow
    inner = inner - np.dot(inner, d) * d
    if np.linalg.norm(inner) < 1e-5:
        inner = np.array([-1.0, 0.0, 0.0]) - np.dot([-1.0, 0.0, 0.0], d) * d
    inner /= np.linalg.norm(inner)
    h = np.cross(d, inner)
    h /= max(np.linalg.norm(h), 1e-6)
    if h[1] < 0:
        h = -h
    # validation: the three joints must sit in the leather
    tree = cKDTree(A)
    dd = [float(tree.query(j)[0]) for j in (mcp, mid, tip)]
    DIGITS.append((nm, (ta, tb), mcp, mid, tip))
    HINGE[nm] = h
    report.append((nm, len(Q), float(np.linalg.norm(tip - mcp)), dd))
    print('  %-6s n %4d band %+.3f..%+.3f  mcp %s pip %s tip %s  len %.1f cm  dist-to-leather %s' % (
        nm, len(Q), ta, tb, np.round(mcp, 4).tolist(), np.round(mid, 4).tolist(),
        np.round(tip, 4).tolist(), np.linalg.norm(tip - mcp) * 100, [round(x * 1000) for x in dd]))

FINGER_INNER_X = float(A[:, 0].min())
THUMB_T = (DIGITS[0][1][0], DIGITS[0][1][1])
bad = [n for n, _, _, dd in report if max(dd) > 0.022]
print('\nchains off the leather by >22 mm:', bad or 'none')
print('knuckle-row span %.1f cm, digit length %.1f..%.1f cm  (guard #1: 6.6 cm span, ~2.7 cm)' % (
    (t1 - t0) * 100, min(r[2] for r in report) * 100, max(r[2] for r in report) * 100))

# ---------------------------------------------------------------- emit module
def fmt(v, n=4):
    return ', '.join('%+.*f' % (n, x) for x in v)


lines = ['"""Finger layout for the Evil Kings Guard ARCHER gauntlet, measured from its surface.',
         '',
         'Generated by archer_mkfingers.py from the archer FBX - not copied from the first guard.',
         'Coordinates are character-left; mirror x for .R. The sculpt fuses the fingers into one',
         'gauntlet lobe, so the five chains ride the measured surface flow across the knuckle row',
         '(front = thumb side); HINGE keeps each bone\'s local X on the measured flexion axis, and',
         'the fold direction is closed-loop calibrated in archer_flex_sign.json.',
         '"""', '',
         'ROW_ORIGIN = (%s)' % fmt(c0),
         'ROW_AXIS = (%s)' % fmt(ROW),
         'PLATE_Z = %.4f' % PLATE_Z,
         'FINGER_TOP = %.4f' % FINGER_TOP,
         'FINGER_INNER_X = %.4f' % FINGER_INNER_X,
         'THUMB_T = (%.4f, %.4f)' % THUMB_T, '',
         'DIGITS = [',
         '    # name      band along ROW (m)   MCP                     PIP                     TIP']
for nm, (ta, tb), mcp, pip, tip in DIGITS:
    lines.append('    ("%s", (%.4f, %.4f), (%s), (%s), (%s)),' % (
        nm, ta, tb, fmt(mcp), fmt(pip), fmt(tip)))
lines.append(']')
lines.append('')
lines.append('# Hinge (roll) axis per digit: perpendicular to the digit and to the direction of')
lines.append('# flexion, so rotating about it folds the tip toward the grip instead of swinging it')
lines.append('# sideways. .R mirrors as (hx, -hy, -hz).')
lines.append('HINGE = {')
for nm in HINGE:
    lines.append('    "%s": (%s),' % (nm, fmt(HINGE[nm])))
lines.append('}')
_frag = open('/home/user/work/fingers.py').read()
_frag = 'import json as _json' + _frag.split('import json as _json', 1)[1].split('def t_of(p):')[0]
_frag = _frag.replace('"finger_flex_sign.json"', '"archer_flex_sign.json"').rstrip() + '\n'
lines.append(_frag)
lines.append('''
def t_of(p):
    """Signed position along the knuckle row (the axis the digits are arranged on)."""
    return (p[0] - ROW_ORIGIN[0]) * ROW_AXIS[0] + (p[1] - ROW_ORIGIN[1]) * ROW_AXIS[1]


def finger_bones():
    """(bone_name, spec) for both hands, ready to merge into the rig's BONES dict.

    `roll` is handed to the rig as an axis to align the bone's local X with, so a rotation
    about local X is exactly a rotation about the measured hinge. For .R the x component of a
    position mirrors, and an axial vector mirrors the *other* two components: h_R = (hx, -hy, -hz).
    """
    out = []
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        for nm, tb, mcp, pip, tip in DIGITS:
            h = HINGE[nm]
            b1, b2 = f"{nm}_01.{side}", f"{nm}_02.{side}"
            roll = (h[0], h[1] * sgn, h[2] * sgn)
            out.append((b1, dict(head=(mcp[0] * sgn, mcp[1], mcp[2]),
                                 tail=(pip[0] * sgn, pip[1], pip[2]),
                                 parent=f"hand.{side}", connect=False, deform=True, roll=roll)))
            out.append((b2, dict(head=(pip[0] * sgn, pip[1], pip[2]),
                                 tail=(tip[0] * sgn, tip[1], tip[2]),
                                 parent=b1, connect=True, deform=True, roll=roll)))
    return out


def curl(amount, side_scale=None):
    """{finger bone: (rx, ry, rz)} in degrees about the measured hinge axis.

    Positive `amount` folds the tip toward the grip hollow. The thumb flexes less (short,
    wide digit), the pinky 0.75x, and the distal phalanx follows the proximal at 0.8x.
    """
    d = {}
    for nm, tb, mcp, pip, tip in DIGITS:
        k = 0.6 if nm == "thumb" else (0.75 if nm == "pinky" else 1.0)
        for side in ("L", "R"):
            s = (1.0 if side_scale is None else side_scale.get(side, 1.0)) * CURL_SIGN.get(f"{nm}.{side}", 1.0)
            d[f"{nm}_01.{side}"] = (amount * k * s, 0.0, 0.0)
            d[f"{nm}_02.{side}"] = (amount * 0.8 * k * s, 0.0, 0.0)
    return d
''')
open(OUT, 'w').write('\n'.join(lines))
print('\nwrote', OUT)
json.dump(dict(row_origin=c0.tolist(), row_axis=ROW.tolist(), bands=[(d[0], d[1]) for d in DIGITS],
               lengths=[r[2] for r in report], off_leather=[r[3] for r in report]),
          open('/home/user/work/archer_digit_report.json', 'w'), indent=1)
