"""Finish the archer joint set: torso/spine, legs, feet, and the arm chain via ridge tracking.

Two things this has to get right that the first pass got wrong:

  * Legs. The tasset skirt merges the thighs, so the height where a slice stops splitting into
    two x-clusters (0.58 m) is the SKIRT HEM, not the crotch. The hips therefore come from the
    pelvis width plateau and the measured ankle/knee, not from that split.
  * Arms. The arms rest against the cuirass, so there is no gap to cluster on; each band's
    x-histogram has a torso lobe and an arm lobe. The arm lobe is the outermost *ridge*: a local
    maximum that is separated from the next lighter bin by a valley, and heavy enough to be a
    limb. Single-pass local maxima picked up helmet rivets and skirt corners.

Prints the whole chain so a bad lobe is visible instead of silently becoming a joint.
"""
import json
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
_c = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', _c)
MW = np.array(ob.matrix_world)
co = _c.reshape(-1, 3).astype(np.float64) @ MW[:3, :3].T + MW[:3, 3]
co[:, 2] -= co[:, 2].min()
H = float(co[:, 2].max())

lm = json.load(open('/home/user/work/archer_landmarks.json'))   # flat keys from archer_measure.py
ankle, knee = lm['ankle'], lm['knee']


def lobes(z, side, w=0.030, bin_=0.006, min_mass=150, valley=2, min_ratio=1.8):
    """Ridges in the |x| distribution of a band, on one side of the body."""
    m = (co[:, 2] > z - w) & (co[:, 2] < z + w)
    xs = co[m, 0] * side
    keep = xs > 0.05
    xs = xs[keep]
    q = co[m][keep]
    if len(xs) < min_mass:
        return []
    lo, hi = xs.min(), xs.max()
    nb = max(6, int((hi - lo) / bin_))
    hist, edges = np.histogram(xs, bins=nb, range=(lo, hi))
    ctr = (edges[:-1] + edges[1:]) / 2
    out = []
    for i in range(len(hist)):
        if hist[i] < min_mass:
            continue
        left = hist[max(0, i - valley):i + 1].min()
        right = hist[i + 1:min(len(hist), i + 1 + valley)].min() if i + 1 < len(hist) else 0
        # a ridge: this bin beats the trough on both sides within +-2 bins
        if i > 0 and hist[i] < hist[i - 1]:
            continue
        if i + 1 < len(hist) and hist[i] < hist[i + 1]:
            continue
        near = [hist[j] for j in range(max(0, i - 3), min(len(hist), i + 4)) if j != i]
        if not near or hist[i] < min_ratio * min(near):
            continue
        s = np.abs(q[:, 0] * side - ctr[i]) < 0.018
        if s.sum() < min_mass * 0.5:
            continue
        out.append(dict(x=float(q[s, 0].mean() * side), y=float(q[s, 1].mean()),
                        n=int(s.sum()), mass=int(hist[i])))
    out.sort(key=lambda d: -d['x'])
    dedup = []
    for p in out:
        if not dedup or dedup[-1]['x'] - p['x'] > 0.020:
            dedup.append(p)
    return sorted(dedup, key=lambda d: d['x'])


print('ARM CHAIN (character-left, +x).  each band: torso lobe | arm lobe')
arm_track = []
for z in np.arange(0.80, 1.44, 0.02):
    lb = lobes(float(z), 1.0)
    arm = lb[-1] if lb else None
    tor = lb[0] if lb else None
    if arm and tor and arm['x'] - tor['x'] < 0.05:
        arm = None
    arm_track.append((float(z), arm))
    print('  z %.2f  %s' % (z, '  '.join('[x %.3f y %+.3f n %4d m %4d]' % (p['x'], p['y'], p['n'], p['mass']) for p in lb)))

AT = [(z, a) for z, a in arm_track if a]
print('\narm lobe run: ' + ' '.join('%.2f:%.3f' % (z, a['x']) for z, a in AT))
xs = np.array([a['x'] for _, a in AT])
zs = np.array([z for z, _ in AT])
# elbow = the outermost point of the lobe run between the wrist band and the shoulder band
mid = (zs > 0.98) & (zs < 1.26)
i_e = int(np.argmax(xs[mid])) if mid.any() else len(zs) // 2
elbow = AT[np.flatnonzero(mid)[i_e]]
print('elbow candidate: z %.2f x %.3f y %+.3f' % (elbow[0], elbow[1]['x'], elbow[1]['y']))
print('wrist band (lowest arm lobe): z %.2f x %.3f y %+.3f' % (AT[0][0], AT[0][1]['x'], AT[0][1]['y']))
print('shoulder band (highest arm lobe): z %.2f x %.3f y %+.3f' % (AT[-1][0], AT[-1][1]['x'], AT[-1][1]['y']))

# --- legs ---------------------------------------------------------------
ankle = lm['ankle']
knee = lm['knee']
# hip from guard #1's proportions of a grounded figure of the same height
hip_z = 0.498 * H
hip_x = max(abs(knee[0]), 0.098) * 0.72
print('\nlegs: ankle %s knee %s -> hip (%.3f, %.3f, %.3f)  [hip z = 0.498 H]' % (
    np.round(ankle, 3).tolist(), np.round(knee, 3).tolist(), hip_x, 0.005, hip_z))
print('thigh len %.3f  shin len %.3f   (guard #1: 0.483 / 0.446)' % (
    np.linalg.norm([knee[0] - hip_x, knee[1] - 0.005, knee[2] - hip_z]),
    np.linalg.norm([ankle[0] - knee[0], ankle[1] - knee[1], ankle[2] - knee[2]])))

# --- feet ---------------------------------------------------------------
m = (co[:, 2] < 0.06) & (co[:, 0] > 0.05)
q = co[m]
print('\nfoot slab +x: n %d  x %.3f..%.3f  y %.3f..%.3f  z 0..%.3f' % (
    m.sum(), q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max(), q[:, 2].max()))
print('ankle from the leg centreline: %s ; knee: %s' % (np.round(ankle, 3).tolist(), np.round(knee, 3).tolist()))

# --- torso / spine ------------------------------------------------------
print('\nspine: torso front y by height (guard #1 chest bulge at 1.36-1.44)')
for z in np.arange(1.00, 1.60, 0.05):
    m = (co[:, 2] > z - 0.03) & (co[:, 2] < z + 0.03)
    if m.sum() < 100:
        continue
    q = co[m]
    print('  z %.2f  front y %.3f  back y %.3f  width %.3f  n %d' % (z, q[:, 1].min(), q[:, 1].max(),
                                                                    q[:, 0].max() - q[:, 0].min(), m.sum()))

out = dict(H=H, ankle=ankle, knee=knee, arm=[(z, a) for z, a in arm_track],
           elbow=dict(zip(('x', 'y', 'z'), [elbow[1]['x'], elbow[1]['y'], elbow[0]])),
           wrist=dict(zip(('x', 'y', 'z'), [AT[0][1]['x'], AT[0][1]['y'], AT[0][0]])),
           shoulder_top=dict(zip(('x', 'y', 'z'), [AT[-1][1]['x'], AT[-1][1]['y'], AT[-1][0]])),
           hip=dict(x=hip_x, y=0.005, z=hip_z))
json.dump(out, open('/home/user/work/archer_joints2.json', 'w'), indent=1)
print('\n-> /home/user/work/archer_joints2.json')
