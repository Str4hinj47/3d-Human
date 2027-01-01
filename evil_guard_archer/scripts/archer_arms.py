"""Arm chain of the archer, found by peak detection in the x-histogram of each slice.

The arms hang against the cuirass, so a gap-based cluster split finds nothing (it returned zero
rows). Instead each band's x distribution is histogrammed at 8 mm and its local maxima are the
body lobes: the inner peak is the torso, the outer peak is the arm. Tracking the outer peak up
the body gives shoulder -> elbow -> wrist, and the peak's own width gives the limb thickness.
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
co = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', co)
MW = np.array(ob.matrix_world)
P = co.reshape(-1, 3).astype(np.float64) @ MW[:3, :3].T + MW[:3, 3]
P[:, 2] -= P[:, 2].min()
H = float(P[:, 2].max())
SIDE = 1.0            # character-left = +x


def peaks(z, w=0.030, bin_=0.008, side=SIDE):
    m = (P[:, 2] > z - w) & (P[:, 2] < z + w)
    xs = P[m, 0] * side
    if len(xs) < 40:
        return []
    lo, hi = xs.min(), xs.max()
    nb = max(8, int((hi - lo) / bin_))
    hist, edges = np.histogram(xs, bins=nb, range=(lo, hi))
    ctr = (edges[:-1] + edges[1:]) / 2
    out = []
    for i in range(1, len(hist) - 1):
        if hist[i] >= 3 and hist[i] >= hist[i - 1] and hist[i] >= hist[i + 1] and hist[i] > hist.max() * 0.10:
            # mass within +-1.5 cm of this peak
            s = m & (np.abs(P[:, 0] * side - ctr[i]) < 0.016)
            if s.sum() >= 12:
                out.append(dict(x=float(P[s, 0].mean() * side), y=float(P[s, 1].mean()),
                                n=int(s.sum()), h=int(hist[i])))
    # merge peaks closer than 12 mm, keep the heavier
    out.sort(key=lambda d: -d['x'])
    keep = []
    for p in out:
        if not keep or keep[-1]['x'] - p['x'] > 0.012:
            keep.append(p)
    return sorted(keep, key=lambda d: d['x'])


print('band  peaks (x, y, n, histheight)                     outer arm x')
rows = []
for z in np.arange(0.78, 1.46, 0.02):
    ps = peaks(float(z))
    arm = ps[-1] if ps else None
    rows.append((float(z), ps))
    print('%.2f  %s' % (z, '  '.join('(%.3f,%.3f,%4d,%3d)' % (p['x'], p['y'], p['n'], p['h']) for p in ps)))

# The arm lobe: the outermost peak whose vertical run reaches above the wrist band.
arm_pts = []
for z, ps in rows:
    if ps:
        p = ps[-1]
        arm_pts.append((z, p['x'], p['y'], p['n']))
A = np.array([(a[0], a[1]) for a in arm_pts])
print('\narm outer x profile:', ' '.join('%.2f:%.3f' % (a[0], a[1]) for a in arm_pts))
dx = np.gradient(A[:, 1], A[:, 0])
print('gradient of x vs z:', ' '.join('%.2f:%+.2f' % (A[i, 0], dx[i]) for i in range(len(dx))))
# shoulder: top of the arm run; wrist: bottom of the arm run
z_top, x_top = A[-1]
z_bot, x_bot = A[0]
# elbow: where x stops widening downward (the widest point of the forearm->arm transition)
imax = int(np.argmax(A[:, 1]))
row_at_imax = [a for a in arm_pts if abs(a[0] - A[imax, 0]) < 1e-9][0]
elbow = (float(row_at_imax[1]), float(row_at_imax[2]), float(A[imax, 0]))
print('\narm run: z %.2f (x %.3f) up to z %.2f (x %.3f); widest x at z %.2f' % (z_bot, x_bot, z_top, x_top, A[imax, 0]))

# hand: peaks below the wrist band
for z in (0.80, 0.84, 0.88, 0.92):
    ps = peaks(z, w=0.025)
    print('hand band %.2f peaks: %s' % (z, [(round(p['x'], 3), round(p['y'], 3), p['n']) for p in ps]))

json.dump({'arm_pts': [list(map(float, a)) for a in arm_pts], 'H': H}, open('/home/user/work/archer_arms.json', 'w'), indent=1)
print('\n-> /home/user/work/archer_arms.json')
