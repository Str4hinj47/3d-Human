import bpy
bpy.ops.wm.open_mainfile(filepath='work/outputs/neymar_subject.blend')
body = bpy.data.objects['GEO-body_male_realistic']
print('materials:', [m.name if m else None for m in body.data.materials])
for m in body.data.materials:
    if not m: continue
    print('  mat', m.name, 'nodes', [n.type for n in m.node_tree.nodes][:6] if m.use_nodes else None)
print('vgroups:', [g.name for g in body.vertex_groups])
# weight coverage helper
import numpy as np
n=len(body.data.vertices)
W=np.zeros((n, len(body.vertex_groups)))
for v in body.data.vertices:
    for g in v.groups:
        W[v.index, g.group]=g.weight
tot=W.sum(1); dom=W.argmax(1)
names=[g.name for g in body.vertex_groups]
import collections
c=collections.Counter(names[d] for d in dom)
print('dominant group counts:', dict(sorted(c.items(), key=lambda kv:-kv[1])[:20]))
print('zero-weight verts', int((tot<1e-6).sum()))
