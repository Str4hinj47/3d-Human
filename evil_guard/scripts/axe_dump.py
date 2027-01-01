"""Dump the axe in bind space + measure its floor clearance across every clip frame.

The mesh data in axe_stage1.blend is pre-compensated (W0 @ W1^-1 applied), which is exactly
glTF bind space, so these arrays can go straight into the skinned primitive.
"""
import sys
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, '/home/user/work')
bpy.ops.wm.open_mainfile(filepath='/home/user/work/axe_stage1.blend')
ob = bpy.data.objects['EvilGuard_Axe']
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
me = ob.data

n = len(me.vertices)
pos = np.empty(n * 3, dtype=np.float32); me.vertices.foreach_get('co', pos); pos = pos.reshape(n, 3)
# bind-space normals: the mesh is unposed, so Blender's own normals are already right
no = np.empty(n * 3, dtype=np.float32)
ln = np.empty(len(me.loops) * 3, dtype=np.float32)
me.loops.foreach_get('normal', ln)
vi = np.empty(len(me.loops), dtype=np.int32); me.loops.foreach_get('vertex_index', vi)
acc = np.zeros((n, 3)); cnt = np.zeros(n)
np.add.at(acc, vi, ln.reshape(-1, 3)); np.add.at(cnt, vi, 1.0)
no = acc / np.maximum(cnt, 1)[:, None]
no /= np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9)
uvl = me.uv_layers['UVMap']
lu = np.empty(len(me.loops) * 2, dtype=np.float32); uvl.data.foreach_get('uv', lu)
uv = np.zeros((n, 2)); np.add.at(uv, vi, lu.reshape(-1, 2)); uv /= np.maximum(cnt, 1)[:, None]
wear = np.empty(n, dtype=np.float32); me.attributes['wear'].data.foreach_get('value', wear)
idx = np.empty(len(me.polygons) * 3, dtype=np.uint32); me.polygons.foreach_get('vertices', idx)
matid = np.empty(len(me.polygons), dtype=np.int32); me.polygons.foreach_get('material_index', matid)
idx = idx.reshape(-1, 3)
tags = me.attributes.get('part')
print('bind verts', n, 'tris', len(idx), 'uv', np.round(uv.min(0), 3), np.round(uv.max(0), 3))
print('mat ids', np.unique(matid, return_counts=True))

# ---- clearance: evaluate the skinned axe over every frame of every clip -------
acts = {}
for a in bpy.data.actions:
    acts[a.name.split('.')[0]] = a
sc = bpy.context.scene
lowest = {}
ref = {}                       # evaluated world positions, a few frames per clip
PERM = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], dtype=np.float64)   # Blender z-up -> glTF y-up

for clip in ('Idle', 'Walk', 'Wave', 'Slash'):
    arm.animation_data.action = acts[clip]
    try:
        arm.animation_data.action_slot = acts[clip].slots[0]
    except Exception:
        pass
    fr = int(round(acts[clip].frame_range[1]))
    mins = []
    for f in range(1, fr + 1):
        sc.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(deps)
        m = ev.to_mesh()
        W = np.array(ev.matrix_world)
        q = np.empty(len(m.vertices) * 3, dtype=np.float32)
        m.vertices.foreach_get('co', q)
        q = q.reshape(-1, 3)
        homo = np.hstack([q, np.ones((len(q), 1))])
        pts = (homo @ W.T)[:, :3]
        mins.append(pts[:, 2].min())
        ev.to_mesh_clear()
    lowest[clip] = np.array(mins)
    for f in (1, max(2, fr // 2), fr):
        sc.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(deps); m = ev.to_mesh()
        q = np.empty(len(m.vertices) * 3, dtype=np.float32); m.vertices.foreach_get('co', q)
        W = np.array(ev.matrix_world)
        qq = q.reshape(-1, 3)
        pts = (np.hstack([qq, np.ones((len(qq), 1))]) @ W.T)[:, :3]
        ref['%s_%03d' % (clip, f)] = pts @ PERM.T      # Blender z-up -> glTF y-up
        ev.to_mesh_clear()
    print('%-6s frames %d  lowest axe point z: min %.4f  mean %.4f  (floor = 0)'
          % (clip, fr, lowest[clip].min(), lowest[clip].mean()))
np.savez_compressed('/home/user/work/export/axe_bind.npz', pos=pos, no=no, uv=uv, wear=wear,
                    idx=idx, matid=matid,
                    clr=np.array([lowest[c].min() for c in ('Idle', 'Walk', 'Wave', 'Slash')]),
                    **ref)
print('saved export/axe_bind.npz')
