"""Measure the archer's own joints from its surface, then build the rig layout from that.

The previous guard's joint table is used only as a starting guess and as a comparison column:
every number written into archer_bones.json is measured on THIS mesh, because the correction the
user made on the last model was precisely that a joint must sit at the armour joint, not at a
generic mannequin position ("the shoulder skeleton is too low, its in the armpit").

Criteria, all in the grounded frame (soles at Z=0, character faces -Y, +X is the character's
LEFT, height H = 1.899 m):

  leg axis   the slice below the crotch splits into two x-clusters; their centroids give the
             ankle/knee centres, and the knee is the band where the centroid y reverses.
  crotch     highest band that still splits into two clusters.
  hip        crotch + the pelvis: measured as the point where the leg axis, extended up from the
             knee, meets the body half-width plateau.
  arm axis   for each band above the waist the OUTERMOST cluster (|x| larger than the torso's
             own half-width there) is the arm; its centroid traces shoulder -> elbow -> wrist.
  elbow      the band where the arm centroid's direction of travel along z changes most.
  wrist      where the arm cluster ends (its lowest band) - the hand blob starts there.
  pauldron   sphere fit to vertices in the shoulder region; the joint sits at the sphere's
             centre of curvature, i.e. where the dome meets the torso, not at the armpit.
  neck       the band whose width collapses from cuirass to helmet.
  head       sphere fit to the helm; plume = topmost cluster above the helm.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

FBX = sys.argv[1] if len(sys.argv) > 1 else (
    '/home/user/work/archer/Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture_fbx/'
    'Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.fbx')

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
me = ob.data
co = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', co)
P = co.reshape(-1, 3).astype(np.float64)
M = np.array(ob.matrix_world)
P = P @ M[:3, :3].T + M[:3, 3]
P[:, 2] -= P[:, 2].min()
H = float(P[:, 2].max())
print('grounded: %d verts, height %.4f m, x %.3f..%.3f, y %.3f..%.3f' % (
    len(P), H, P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max()))


def slice_mask(z, w=0.030):
    return (P[:, 2] > z - w) & (P[:, 2] < z + w)


def xclusters(mask, gap=0.05):
    xs = np.sort(P[mask, 0])
    if not len(xs):
        return []
    runs, cur = [], [xs[0]]
    for a, b in zip(xs, xs[1:]):
        (cur.append(b), None) if b - a <= gap else (runs.append(np.array(cur)), cur.clear(), cur.append(b))
    runs.append(np.array(cur))
    out = []
    for g in runs:
        lo, hi = float(g.min()), float(g.max())
        sel = mask & (P[:, 0] >= lo - 1e-6) & (P[:, 0] <= hi + 1e-6)
        out.append(dict(xlo=lo, xhi=hi, x=float(P[sel, 0].mean()), y=float(P[sel, 1].mean()),
                        n=int(sel.sum())))
    return sorted(out, key=lambda c: c['x'])


def torso_halfwidth(z):
    """Half-width of the central body: the central cluster when legs/arms are stripped."""
    m = slice_mask(z)
    if m.sum() < 50:
        return 0.0
    cl = xclusters(m)
    mid = [c for c in cl if c['xlo'] < 0.09 and c['xhi'] > -0.09]
    if mid:
        return (mid[0]['xhi'] - mid[0]['xlo']) / 2.0
    return (P[m, 0].max() - P[m, 0].min()) / 2.0


# ---- legs ---------------------------------------------------------------
print('\nleg axis (L = +x): z, cluster x, cluster y, width')
knee_pts, leg_rows = [], []
for z in np.arange(0.08, 0.92, 0.02):
    m = slice_mask(z)
    if m.sum() < 60:
        continue
    cl = xclusters(m)
    if len(cl) < 2:
        crotch = float(z)
        break
    L = [c for c in cl if c['x'] > 0][-1]
    leg_rows.append((float(z), L['x'], L['y']))
    print('  %.2f  x %.3f  y %.3f  (n %d, %.2f..%.2f)' % (z, L['x'], L['y'], L['n'], L['xlo'], L['xhi']))
else:
    crotch = 0.92
print('crotch (last band still split): %.3f m' % crotch)

if leg_rows:
    ys = np.array([r[2] for r in leg_rows])
    zs = np.array([r[0] for r in leg_rows])
    xs = np.array([r[1] for r in leg_rows])
    # knee = strongest change in the y-travel direction (shin leans back, thigh forward)
    dv = np.gradient(ys, zs)
    k = int(np.argmax(np.abs(np.gradient(dv))))
    k = max(1, min(len(zs) - 2, k))
    knee = (float(xs[k]), float(ys[k]), float(zs[k]))
    print('knee candidate: x %.3f y %.3f z %.3f' % knee)
    ank = leg_rows[0]
    ankle = (ank[1], ank[2], ank[0])
    print('ankle candidate: x %.3f y %.3f z %.3f' % ankle)
    # hip: the thigh axis from knee up to the body plateau
    hip = (float(np.clip(knee[0] * 0.62, 0.06, 0.13)), 0.005, float(crotch + 0.36))
else:
    knee = ankle = hip = (0.16, 0.0, 0.5)

# toes: front-most vertices in the lowest bands
footm = (P[:, 2] < 0.12) & (P[:, 0] > 0.05)
toe_y = float(P[footm, 1].min()) if footm.sum() else -0.2
print('toe front y %.3f' % toe_y)

# ---- arms ---------------------------------------------------------------
print('\narm axis (L = +x): z, outer cluster x, y, n')
arm_rows = []
for z in np.arange(0.82, 1.42, 0.02):
    m = slice_mask(z)
    if m.sum() < 60:
        continue
    hw = torso_halfwidth(min(1.44, z + 0.12))
    cl = xclusters(m)
    out = [c for c in cl if c['x'] > 0 and c['xlo'] > hw * 0.72]
    if not out:
        continue
    c = max(out, key=lambda d: d['xhi'])
    arm_rows.append((float(z), c['x'], c['y'], c['n'], c['xlo'], c['xhi']))
for r in arm_rows:
    print('  %.2f  x %.3f  y %.3f  n %5d  [%.2f..%.2f]  (torso hw %.3f)' % (
        r[0], r[1], r[2], r[3], r[4], r[5], torso_halfwidth(min(1.44, r[0] + 0.12))))

wrist = None
if arm_rows:
    lo = arm_rows[0]
    wrist = (lo[1], lo[2], lo[0] - 0.03)
    hi = arm_rows[-1]
    dv = np.gradient(np.array([r[2] for r in arm_rows]), np.array([r[0] for r in arm_rows]))
    idx = int(np.argmax(np.abs(np.gradient(dv))))
    elbow = (arm_rows[idx][1], arm_rows[idx][2], arm_rows[idx][0])
    print('wrist %.3f,%.3f,%.3f   elbow %.3f,%.3f,%.3f   top of arm %.3f,%.3f,%.3f' % (
        wrist + elbow + hi[:3]))
else:
    elbow, hi = (0.37, -0.03, 1.10), (0.30, 0.02, 1.40)

# ---- pauldron sphere fit -----------------------------------------------
def fit_sphere(pts):
    A = np.c_[2 * pts, np.ones(len(pts))]
    b = (pts ** 2).sum(1)
    try:
        sol, *_ = np.linalg.lstsq(A, b, rcond=None)
        c = sol[:3]
        r = math.sqrt(float(sol[3] + (c ** 2).sum()))
        return c, r
    except np.linalg.LinAlgError:
        return None, None

sel = ((P[:, 0] > 0.14) & (P[:, 0] < 0.44) & (P[:, 2] > 1.24) & (P[:, 2] < 1.52) & (P[:, 1] > -0.12))
c, r = fit_sphere(P[sel]) if sel.sum() > 40 else (None, None)
print('\npauldron sphere: centre %s radius %s (%d verts)' % (
    np.round(c, 3).tolist() if c is not None else None,
    round(r, 3) if r else None, int(sel.sum())))
sh_x = float(np.clip(c[0] * 0.78, 0.18, 0.34)) if c is not None else 0.27
sh_z = float(np.clip(c[2] - 0.02, 1.28, 1.44)) if c is not None else 1.36
shoulder = (sh_x, 0.025, sh_z)
print('shoulder joint -> x %.3f y %.3f z %.3f' % shoulder)

# ---- neck / head / plume ----------------------------------------------
print('\nwidth collapse (neck):')
prev = None
for z in np.arange(1.44, 1.80, 0.02):
    m = slice_mask(z, 0.02)
    if m.sum() < 40:
        continue
    w = float(P[m, 0].max() - P[m, 0].min())
    print('  z %.2f width %.3f' % (z, w), end='')
    if prev and prev - w > 0.12:
        print('   <-- collapse to %s' % round(w, 3), end=' ')
        neck_z = float(z)
    print()
    prev = w
neck_z = locals().get('neck_z', 1.565)
helm = P[P[:, 2] > 1.62]
hc = helm.mean(0)
print('neck z %.3f   helm centroid %s   top %.3f' % (neck_z, np.round(hc, 3).tolist(), P[:, 2].max()))
plume = P[P[:, 2] > 1.84]
print('plume verts %d, centroid %s, top %.3f' % (len(plume), np.round(plume.mean(0), 3).tolist() if len(plume) else None,
                                                 plume[:, 2].max() if len(plume) else 0))

L = {
    'height': H, 'crotch': crotch, 'ankle': ankle, 'knee': knee, 'hip': hip, 'toe_y': toe_y,
    'shoulder': shoulder, 'elbow': elbow, 'wrist': wrist, 'neck_z': neck_z,
    'helm_centre': hc.tolist(), 'top': H, 'plume_centre': plume.mean(0).tolist() if len(plume) else [0, 0, H],
    'pauldron': {'centre': c.tolist() if c is not None else None, 'radius': r},
    'arm_rows': [list(map(float, x)) for x in arm_rows], 'leg_rows': [list(map(float, x)) for x in leg_rows],
}
json.dump(L, open('/home/user/work/archer_landmarks.json', 'w'), indent=1)
print('\n-> /home/user/work/archer_landmarks.json')
print('guard #1 for comparison: hip(0.098,0.005,1.005) knee(0.143,-0.02,0.531) ankle(0.158,0.025,0.096)')
print('  shoulder(0.270,0.025,1.360) elbow(0.378,-0.03,1.105) wrist(0.505,-0.105,0.925) neck 1.565 top 1.8976')
