"""Segment the archer's hands by MATERIAL COLOUR, then measure the digit lobes.

Bounding boxes failed twice: the gauntlet is brown leather while the surrounding cuirass,
vambrace and tassets are steel, but the fingers curl inward so far that any box containing them
also contains the skirt (that is what produced the three 15 cm 'digits' earlier), and any box
tight enough to exclude the skirt cut the fingers off.

The texture separates them cleanly: sample baseColor.png at each vertex's UV and keep the brown
leather. Then the hand mass is a real cluster, and its hanging lobes can be read off a histogram
along the knuckle row.
"""
import json
import os
import sys

import bpy
import numpy as np
from PIL import Image

FBXD = '/home/user/work/archer/Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture_fbx'
FBX = os.path.join(FBXD, 'Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.fbx')
# the base colour map has no _baseColor suffix in this export -- it is the bare -texture.png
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

# --- colour per vertex ---------------------------------------------------
uvl = me.uv_layers.active
uvl = uvl.data if uvl else None
print('uv layer verts/loops: %d loops, uv data %s' % (len(me.loops), len(uvl) if uvl is not None else 0))
img = Image.open(TEX).convert('RGB')
W, Hh = img.size
arr = np.asarray(img, dtype=np.float32) / 255.0
print('baseColor %s  %dx%d   uv layer: %s' % (os.path.basename(TEX), W, Hh, me.uv_layers.active.name if me.uv_layers.active else None))
col = np.zeros((len(P), 3), dtype=np.float64)
if uvl is not None:
    lu = np.empty(len(uvl) * 2, dtype=np.float32)
    uvl.foreach_get('uv', lu)
    lu = lu.reshape(-1, 2)
    li = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', li)
    xs = np.clip((lu[:, 0] % 1.0) * (W - 1), 0, W - 1).astype(int)
    ys = np.clip((1.0 - lu[:, 1] % 1.0) * (Hh - 1), 0, Hh - 1).astype(int)
    np.add.at(col, li, arr[ys, xs])
    cnt = np.zeros(len(P), dtype=int)
    np.add.at(cnt, li, 1)
    col /= np.maximum(cnt, 1)[:, None]
ok = cnt > 0
print('coloured verts %d / %d' % (ok.sum(), len(P)))
r, g, b = col[:, 0], col[:, 1], col[:, 2]
# brown leather: red clearly over blue, dark, low saturation difference between r and g
leather = ok & (r > b + 0.045) & (r > 0.10) & (r < 0.52) & (g > b) & (g < 0.36) & (b < 0.30)
print('brown-leather verts %d' % leather.sum())
Q = P[leather]
if len(Q):
    print('  x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f' % (Q[:, 0].min(), Q[:, 0].max(),
                                                           Q[:, 1].min(), Q[:, 1].max(),
                                                           Q[:, 2].min(), Q[:, 2].max()))
# split into hands: leather at +x is the character's left hand
for side, sgn in (('L', 1.0), ('R', -1.0)):
    m = leather & (P[:, 0] * sgn > 0.15)
    qs = P[m]
    if len(qs) < 20:
        print('  hand %s: only %d verts' % (side, m.sum()))
        continue
    print('  hand %s: n %d  x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f' % (
        side, m.sum(), qs[:, 0].min() * sgn, qs[:, 0].max() * sgn, qs[:, 1].min(), qs[:, 1].max(),
        qs[:, 2].min(), qs[:, 2].max()))

# --- cluster the left hand's leather into connected groups ---------------
from scipy.spatial import cKDTree
mL = np.where(leather & (P[:, 0] > 0.15))[0]
A = P[mL]
print('\nleft-hand leather verts %d' % len(A))

# vertical profile: the cuff top, the knuckle row, the finger tips
print('\nz       n     x-span            y-span       (leather only)')
for z in np.arange(0.98, 0.66, -0.02):
    s = (A[:, 2] <= z) & (A[:, 2] > z - 0.02)
    if s.sum() < 8:
        print('%.2f  %5d   -' % (z, s.sum()))
        continue
    q = A[s]
    print('%.2f  %5d   %.3f..%.3f (%.3f)  %+.3f..%+.3f' % (z, s.sum(), q[:, 0].min(), q[:, 0].max(),
                                                           q[:, 0].max() - q[:, 0].min(), q[:, 1].min(), q[:, 1].max()))

# lobes: cluster in the horizontal plane at the finger-tip band, and at the knuckle band
def bands(z0, z1, gap=0.022, label=''):
    s = (A[:, 2] <= z1) & (A[:, 2] > z0)
    q = A[s]
    if len(q) < 8:
        print('  %s z %.2f..%.2f: empty' % (label, z0, z1))
        return []
    t = cKDTree(q[:, :2])
    lab = t.query_pairs(gap, output_type='ndarray')
    par = np.arange(len(q))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for i, j in lab:
        a, bb = find(i), find(j)
        if a != bb:
            par[a] = bb
    groups = {}
    for i in range(len(q)):
        groups.setdefault(find(i), []).append(i)
    out = []
    for k, idx in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        G = q[np.array(idx)]
        out.append(dict(n=len(idx), c=G.mean(0).tolist(), x=[G[:, 0].min(), G[:, 0].max()],
                        y=[G[:, 1].min(), G[:, 1].max()], zmin=float(G[:, 2].min()), zmax=float(G[:, 2].max())))
    txt = []
    for o in out[:6]:
        txt.append('n%d c(%.3f,%+.3f,%.3f) x%.3f..%.3f z%.2f..%.2f' % (
            o['n'], o['c'][0], o['c'][1], o['c'][2], o['x'][0], o['x'][1], o['zmin'], o['zmax']))
    print('  %s z %.2f..%.2f -> %d cluster(s): %s' % (label, z0, z1, len(out), ' | '.join(txt)))
    return out


print('\nhorizontal clustering of the leather (a lobe = a digit or the palm):')
for z0 in np.arange(0.68, 0.94, 0.03):
    bands(z0, z0 + 0.03, label='band')

json.dump(dict(leather_count=int(leather.sum()),
               handL=mL.tolist()[:0], bbox=[P[mL].min(0).tolist(), P[mL].max(0).tolist()]),
          open('/home/user/work/archer_leather.json', 'w'), indent=1)
print('\n-> /home/user/work/archer_leather.json')
print('guard #1 reference: 5 digit bands over 66 mm, digit length ~2.7 cm, plate z 0.945')
