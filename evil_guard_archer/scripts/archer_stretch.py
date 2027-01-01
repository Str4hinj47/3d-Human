"""Where does the surface stretch instead of moving rigidly?

For every triangle, compare its posed edge lengths with its rest edge lengths,
frame by frame, over the whole clip.  Armour, a bow and a quiver are stiff: a
triangle in them that grows 60 % longer than it was is the skin doing what only
cloth should do.  The worst faces name the geometry, and their vertex groups
name the bone that is to blame.

  python3 archer_stretch.py [Clip]  -> /home/user/work/export/archer/archer_stretch.json
"""
import json
import sys

import numpy as np

import bpy

import os
GLB = os.environ.get('GLB_OVERRIDE', '/home/user/work/export/archer/archer_final.glb')
OUTD = '/home/user/work/export/archer'
CLIP = sys.argv[-1] if sys.argv[-1].endswith(('Idle', 'Walk', 'Wave', 'Slash')) else 'Wave'

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
me = ob.data
n = len(me.vertices)
P = np.empty(n * 3)
me.vertices.foreach_get('co', P)
P = P.reshape(-1, 3)

polys = np.fromiter((v for p in me.polygons for v in p.vertices[:3]), np.int32, count=len(me.polygons) * 3)
polys = polys.reshape(-1, 3)
tri = polys
def edgelens(X):
    return np.stack([np.linalg.norm(X[tri[:, 0]] - X[tri[:, 1]], axis=1),
                     np.linalg.norm(X[tri[:, 1]] - X[tri[:, 2]], axis=1),
                     np.linalg.norm(X[tri[:, 2]] - X[tri[:, 0]], axis=1)], 1)


rest = edgelens(P)
nf = len(tri)
ratio = np.zeros(nf, np.float32)
per = []
who = np.zeros(nf, np.int32)

groups = list(ob.vertex_groups)
col_of_gid = {g.index: c for c, g in enumerate(groups)}
name_of_col = [g.name for g in groups]
W = np.zeros((n, len(groups)), np.float32)
for v in me.vertices:
    for g in v.groups:
        if g.group in col_of_gid:
            W[v.index, col_of_gid[g.group]] = g.weight

rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
act = {a.name: a for a in bpy.data.actions}
assert CLIP in act, ('clips available', sorted(act))
print('clip %s of %s | faces %d | verts %d' % (CLIP, sorted(act), nf, n))
bpy.context.scene.frame_set(1)
T = int(act[CLIP].frame_range[1])
dg = bpy.context.evaluated_depsgraph_get()
for f in range(1, T + 1):
    rig.animation_data.action = act[CLIP]
    bpy.context.scene.frame_set(f)
    dg.update()
    eob = ob.evaluated_get(dg)
    Q = np.empty(len(eob.data.vertices) * 3)
    eob.data.vertices.foreach_get('co', Q)
    Q = Q.reshape(-1, 3)
    cur = edgelens(Q)
    r = (cur / np.maximum(rest, 1e-6)).max(1)
    upd = r > ratio
    ratio[upd] = r[upd]
    who[upd] = f
    if f in (1, 9, 10, 11, 12, 13, 15, 18, 30, 45, 60):
        per.append((f, float(r.max()), int((r > 1.6).sum()), int((r > 3).sum())))

order = np.argsort(ratio)[::-1]
print('\nworst-stretched faces (%s):' % CLIP)
for i in order[:14]:
    idx = tri[i]
    c = P[idx].mean(0)
    bones = W[idx].sum(0)
    bones = [(name_of_col[t], bones[t] / (bones.sum() or 1)) for t in np.argsort(bones)[::-1][:4] if bones[t] > 0]
    print('  f%-7d frame %3d  x%.2f y%.2f z%.2f  edge x%.2f  %s' % (
        i, who[i], c[0], c[1], c[2], ratio[i], ', '.join('%s %.2f' % b for b in bones)))

print('\nper-frame max stretch / >1.6x / >3x faces:')
for row in per:
    print('  f%-3d max %7.2f  >1.6 %5d  >3 %5d' % row)

CUTS = {}
for cut in (3.0, 2.0, 1.6, 1.3):
    m = ratio > cut
    if not m.sum():
        continue
    V = np.unique(tri[m])
    bb = P[V]
    print('\nfaces stretched >%.1fx: %d (frames %s)  verts %d' % (cut, int(m.sum()), sorted(set(who[m]))[:6], len(V)))
    print('  bbox x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f' % (
        bb[:, 0].min(), bb[:, 0].max(), bb[:, 1].min(), bb[:, 1].max(), bb[:, 2].min(), bb[:, 2].max()))
    tot = W[V].sum(0)
    s = tot.sum() or 1
    print('  bones: %s' % ', '.join('%s %.2f' % (name_of_col[t], tot[t] / s)
                                    for t in np.argsort(tot)[::-1][:8] if tot[t] > 0))
    if cut == 1.6:
        np.savez(f'{OUTD}/archer_stretch_verts.npz', verts=V, ratio=ratio[m], frame=who[m], faces=tri[m], P=P)
    if cut == 3.0:
        C = P[np.unique(tri[m])]
        print('  >3x verts by height:', [(f'{lo:.2f}-{hi:.2f}', int(((C[:,2]>=lo)&(C[:,2]<hi)).sum())) for lo,hi in [(0,.7),(.7,.95),(.95,1.2),(1.2,1.5),(1.5,1.9)]])
    if cut in (3.0, 1.6):
        print('  >%.1fx regions:' % cut)
        # which reskin region stamped these?  positions, not indices: the exporter permutes verts
        R = np.load('/home/user/work/export/regions.npz', allow_pickle=True)
        reg_src, labels = R['region'], [str(l) for l in R['labels']]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.open_mainfile(filepath='/home/user/work/archer_rigged.blend')
        ob2 = next(o for o in bpy.data.objects if o.type == 'MESH')
        P2 = np.empty(len(ob2.data.vertices) * 3)
        ob2.data.vertices.foreach_get('co', P2)
        P2 = P2.reshape(-1, 3)
        tab = {}
        for i2, r in enumerate(reg_src):
            if r >= 0:
                tab.setdefault(np.round(P2[i2], 4).astype(np.float32).tobytes(), int(r))
        import collections
        cnt = collections.Counter()
        for i2 in V:
            k = tab.get(np.round(P[i2], 4).astype(np.float32).tobytes(), -1)
            cnt[labels[k] if k >= 0 else 'UNLABELLED'] += 1
        CUTS[cut] = cnt
        print('\nregion labels of the >%.1fx verts:' % cut)
        for lab, c in cnt.most_common(12):
            print('  %-20s %5d' % (lab, c))
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=GLB)
json.dump({'clip': CLIP, 'faces': int(nf), 'worst': [
    {'face': int(i), 'frame': int(who[i]), 'ratio': round(float(ratio[i]), 3),
     'centre': [round(float(x), 3) for x in P[tri[i]].mean(0)]} for i in order[:40]]},
    open(f'{OUTD}/archer_stretch.json', 'w'), indent=1)
print('\n-> %s/archer_stretch.json, archer_stretch_verts.npz' % OUTD)
