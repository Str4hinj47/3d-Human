"""Digit chains of the archer's gauntlet, measured from the leather-only hand mass.

Same method that produced the first guard's finger table: PCA of the metacarpal plate gives the
knuckle-row axis, the mass hanging below it is binned along that axis into digit bands, and each
band's own vertices give MCP / PIP / TIP from three height slices.

Difference from the raw mesh: this time the hand is the *colour-segmented* leather (the render
shows the fingers fused into two lobes -- a thumb and a bundled finger mass -- so the bands have
to be read from the silhouette of the leather, and any band that is pure palm is rejected by
length). Bounding boxes alone kept collecting the steel tassets, which came out as 15 cm digits.
"""
import json
import os
import sys

import bpy
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

FBXD = '/home/user/work/archer/Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture_fbx'
FBX = os.path.join(FBXD, 'Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.fbx')
TEX = os.path.join(FBXD, 'Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.png')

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
Wi, Hi = arr.shape[1], arr.shape[0]
xs = np.clip((lu[:, 0] % 1.0) * (Wi - 1), 0, Wi - 1).astype(int)
ys = np.clip((1.0 - lu[:, 1] % 1.0) * (Hi - 1), 0, Hi - 1).astype(int)
col = np.zeros((len(P), 3))
cnt = np.zeros(len(P), dtype=int)
np.add.at(col, li, arr[ys, xs])
np.add.at(cnt, li, 1)
col /= np.maximum(cnt, 1)[:, None]
r, g, b = col[:, 0], col[:, 1], col[:, 2]
leather = (cnt > 0) & (r > b + 0.045) & (r > 0.10) & (r < 0.52) & (g > b) & (g < 0.36) & (b < 0.30)

BOX = (P[:, 0] > 0.22) & (P[:, 0] < 0.40) & (P[:, 1] > -0.20) & (P[:, 1] < 0.02) & \
      (P[:, 2] > 0.76) & (P[:, 2] < 0.98)
hand = np.where(BOX & leather)[0]
A = P[hand]
print('hand leather verts %d (box + colour)   x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f' % (
    len(A), A[:, 0].min(), A[:, 0].max(), A[:, 1].min(), A[:, 1].max(), A[:, 2].min(), A[:, 2].max()))

# how much of the box is leather vs steel?
for nm, m in (('leather', BOX & leather), ('steel', BOX & ~leather)):
    q = P[m]
    if len(q):
        print('  %-8s n %5d  x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f' % (
            nm, len(q), q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max(), q[:, 2].min(), q[:, 2].max()))

# --- plate = upper hand, row axis = its dominant horizontal direction ----
PLATE_Z = 0.905
plate = A[A[:, 2] > PLATE_Z]
c0 = plate.mean(0)
_, sv, vt = np.linalg.svd(plate - c0, full_matrices=False)
ROW = np.array([vt[0][0], vt[0][1], 0.0])
if ROW[0] < 0:
    ROW = -ROW
ROW /= np.linalg.norm(ROW)
print('\nplate n %d centre %s  sv %s  ROW %s' % (len(plate), np.round(c0, 3).tolist(),
                                                 np.round(sv, 3).tolist(), np.round(ROW, 3).tolist()))
# the arm runs roughly vertical here, so the row is the axis ACROSS the knuckles: report both
print('plate extent along ROW %.3f m, along normal %.3f m' % (
    (plate - c0).dot(ROW).ptp(), (plate - c0).dot([ROW[1], -ROW[0], 0]).ptp()))

t = (A - c0) @ ROW
HANG_Z = PLATE_Z - 0.035
th = t[A[:, 2] < HANG_Z]
print('hanging mass z<%.3f: n %d, t %+.3f..%+.3f' % (HANG_Z, len(th), th.min(), th.max()))
hist, edges = np.histogram(th, bins=34)
print('\nt (mm)  hist  profile')
for h, e0, e1 in zip(hist, edges, edges[1:]):
    print('%+6.0f..%+6.0f %4d %s' % (e0 * 1000, e1 * 1000, h, '#' * min(50, h // 3)))

peaks = [i for i in range(1, len(hist) - 1) if hist[i] >= 20 and hist[i] >= hist[i - 1] and hist[i] > hist[i + 1]]
bands = []
for i in peaks:
    tc = float((edges[i] + edges[i + 1]) / 2)
    if bands and abs(tc - bands[-1]) < 0.014:
        continue
    bands.append(tc)
print('\n%d bands along ROW (mm): %s' % (len(bands), [round(b * 1000) for b in bands]))

dig = {}
for k, bc in enumerate(bands):
    m = (A[:, 2] < HANG_Z) & (np.abs(t - bc) < 0.013)
    if m.sum() < 10:
        continue
    Q = A[m]
    zs = np.argsort(Q[:, 2])
    n12 = max(3, len(Q) // 10)
    mcp = Q[zs[-n12:]].mean(0)
    tip = Q[zs[:n12]].mean(0)
    mid = Q[zs[len(Q) // 4: len(Q) // 2]].mean(0) if len(Q) > 24 else (mcp + tip) / 2
    L = float(np.linalg.norm(tip - mcp))
    dig[k] = dict(t=bc, n=int(m.sum()), mcp=mcp.tolist(), pip=mid.tolist(), tip=tip.tolist(), length=L)
    print('band %d t %+5.0f mm n %4d  mcp %s pip %s tip %s  len %.1f cm' % (
        k, bc * 1000, m.sum(), np.round(mcp, 3).tolist(), np.round(mid, 3).tolist(),
        np.round(tip, 3).tolist(), L * 100))

print('\ndigit count by 3-D clustering of the hanging mass (gap 25 mm):')
Q = A[A[:, 2] < HANG_Z]
tr = cKDTree(Q)
par = np.arange(len(Q))


def find(i):
    while par[i] != i:
        par[i] = par[par[i]]
        i = par[i]
    return i


for i, j in tr.query_pairs(0.025, output_type='ndarray'):
    a, b_ = find(i), find(j)
    if a != b_:
        par[a] = b_
gs = {}
for i in range(len(Q)):
    gs.setdefault(find(i), []).append(i)
for k, idx in sorted(gs.items(), key=lambda kv: -len(kv[1])):
    G = Q[np.array(idx)]
    print('  lobe n %4d  centre %s  x %.3f..%.3f  y %+.3f..%+.3f  z %.3f..%.3f  (drop %.1f cm)' % (
        len(idx), np.round(G.mean(0), 3).tolist(), G[:, 0].min(), G[:, 0].max(), G[:, 1].min(),
        G[:, 1].max(), G[:, 2].min(), G[:, 2].max(), (G[:, 2].max() - G[:, 2].min()) * 100))

json.dump(dict(row=ROW.tolist(), origin=c0.tolist(), plate_z=PLATE_Z, hang_z=HANG_Z, digits=dig,
               hand_box=[A.min(0).tolist(), A.max(0).tolist()], n_hand=int(len(A))),
          open('/home/user/work/archer_digits.json', 'w'), indent=1)
print('\n-> /home/user/work/archer_digits.json')
print('guard #1 reference: 5 bands over 66 mm, digit length ~2.7 cm, plate z 0.945, wrist (0.505,-0.105,0.925)')
