"""Probe the bone-heat result on the archer: what the head/plume geometry is, and which bone
dominates each armour region.

guard_reskin.py's whole point was that raw bone heat binds the breastplate to the shoulders and
the helmet to the neck. Before I clone that hardening for this mesh I need two things:

  * the archer's own head geometry: the plume is offset to +x here (guard #1's crest was centred),
    so the 'above z, near the axis' rule has to be re-derived or it will eat the helm crown.
  * the dominant bone per region on the CURRENT skin, so the fix is aimed at what is actually
    wrong instead of at what was wrong on the other model.
"""
import numpy as np
import bpy
from collections import Counter
from scipy.spatial import cKDTree

bpy.ops.wm.open_mainfile(filepath='/home/user/work/archer_rigged.blend')
ob = bpy.data.objects['Archer']
rig = bpy.data.objects['Archer_Rig']
me = ob.data
V = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', V)
V = V.reshape(-1, 3).astype(np.float64)
names = [g.name for g in ob.vertex_groups]
col = {n: i for i, n in enumerate(names)}
W = np.zeros((len(V), len(names)), dtype=np.float32)
for v in me.vertices:
    for g in v.groups:
        j = col.get(ob.vertex_groups[g.group].name)
        if j is not None:
            W[v.index, j] = g.weight
dom = W.argmax(1)
x, y, z = V[:, 0], V[:, 1], V[:, 2]
ax = np.abs(x)
print('verts %d  bones %d  weighted %d' % (len(V), len(names), int((W.sum(1) > 0.5).sum())))

print('\nHEAD REGION: clusters of the upper mesh (gap 30 mm, xy only)')
for z0 in np.arange(1.70, 1.90, 0.04):
    m = (z >= z0) & (z < z0 + 0.04) & (ax < 0.25)
    if m.sum() < 5:
        print('  z %.2f..%.2f: %d verts' % (z0, z0 + 0.04, m.sum()))
        continue
    Q = V[np.where(m)[0]]
    tr = cKDTree(Q[:, :2])
    par = np.arange(len(Q))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for i, j in tr.query_pairs(0.030, output_type='ndarray'):
        a, b = find(i), find(j)
        if a != b:
            par[a] = b
    gs = {}
    for i in range(len(Q)):
        gs.setdefault(find(i), []).append(i)
    txt = []
    for k, idx in sorted(gs.items(), key=lambda kv: -len(kv[1]))[:3]:
        G = Q[np.array(idx)]
        txt.append('n%d c(%.3f,%+.3f) x%.3f..%.3f y%+.3f..%+.3f' % (
            len(idx), G[:, 0].mean(), G[:, 1].mean(), G[:, 0].min(), G[:, 0].max(),
            G[:, 1].min(), G[:, 1].max()))
    print('  z %.2f..%.2f  n %5d  %d cluster(s): %s' % (z0, z0 + 0.04, m.sum(), len(gs), ' | '.join(txt)))

print('\nplume candidates: z>1.785 split by |x| and y')
for m, lbl in (((z > 1.785) & (ax < 0.10), 'ax<0.10'), ((z > 1.785) & (ax >= 0.10) & (ax < 0.20), '0.10..0.20'),
               ((z > 1.785) & (y > 0.02), 'y>0.02'), ((z > 1.785) & (y < -0.02), 'y<-0.02')):
    if m.sum():
        print('  %-12s n %5d  x %+.3f..%+.3f y %+.3f..%+.3f z %.3f..%.3f -> %s' % (
            lbl, m.sum(), V[m, 0].min(), V[m, 0].max(), V[m, 1].min(), V[m, 1].max(),
            V[m, 2].min(), V[m, 2].max(),
            ' '.join('%s:%d%%' % (names[i], c / m.sum() * 100) for i, c in Counter(dom[np.flatnonzero(m)]).most_common(3))))

print('\nDOMINANT BONE PER REGION (the bone-heat result, before hardening)')
REG = [('helm', (z > 1.60) & (ax < 0.26) & (z < 1.79)),
       ('helm crown', (z > 1.79) & (ax < 0.26)),
       ('plume tuft', (z > 1.785) & (ax < 0.12) & (y > 0.0)),
       ('jaw/aventail', (z > 1.48) & (z <= 1.60) & (ax < 0.22)),
       ('breastplate', (ax < 0.24) & (z > 1.16) & (z < 1.46)),
       ('back slab', (ax >= 0.24) & (ax < 0.34) & (y > 0.02) & (z >= 1.16) & (z < 1.50)),
       ('belt', (ax < 0.34) & (z >= 0.92) & (z < 1.04)),
       ('pauldron L', (x > 0.14) & (x < 0.36) & (z > 1.24) & (z < 1.50)),
       ('pauldron R', (x < -0.14) & (x > -0.36) & (z > 1.24) & (z < 1.50)),
       ('upper arm L', (x > 0.18) & (x < 0.34) & (z > 1.10) & (z < 1.28)),
       ('elbow cop L', (x > 0.20) & (x < 0.36) & (z > 1.02) & (z < 1.20)),
       ('forearm L', (x > 0.20) & (z > 0.90) & (z < 1.06)),
       ('hand L', (x > 0.20) & (z > 0.78) & (z < 0.95) & (y < 0.0)),
       ('skirt front', (ax < 0.40) & (z >= 0.55) & (z < 0.95) & (y < 0.0)),
       ('skirt back', (ax < 0.40) & (z >= 0.55) & (z < 0.95) & (y >= 0.0)),
       ('thigh L', (x > 0.0) & (x < 0.36) & (z >= 0.55) & (z < 0.95)),
       ('greave L', (x > 0.0) & (x < 0.34) & (z > 0.20) & (z < 0.58)),
       ('boot L', (x > 0.0) & (z <= 0.20))]
for lbl, m in REG:
    if m.sum() == 0:
        print('  %-14s EMPTY' % lbl)
        continue
    t = Counter(dom[np.flatnonzero(m)].tolist()).most_common(4)
    print('  %-14s n=%6d  %s' % (lbl, m.sum(), '  '.join('%s:%.0f%%' % (names[i], c / m.sum() * 100) for i, c in t)))

print('\narm silhouette check: outer x of the +x arm column per band (bone axis vs geometry)')
for zz in np.arange(0.93, 1.42, 0.04):
    m = (z > zz - 0.02) & (z < zz + 0.02) & (x > 0.15)
    if m.sum() < 30:
        continue
    print('  z %.2f  n %5d  x up to %.3f  y %.3f..%.3f  dom %s' % (
        zz, m.sum(), V[m, 0].max(), V[m, 1].min(), V[m, 1].max(),
        ' '.join('%s:%.0f%%' % (names[i], c / m.sum() * 100) for i, c in Counter(dom[np.flatnonzero(m)]).most_common(2))))
print('\nJoints for reference: shoulder (0.200,0.028,1.352) elbow (0.265,0.000,1.125) wrist (0.304,-0.074,0.930)')
