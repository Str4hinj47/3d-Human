"""Does the haft actually pass through the fist, and do the fingers wrap it?"""
import sys
import bpy
import numpy as np
sys.path.insert(0, '/home/user/work')
bpy.ops.wm.open_mainfile(filepath='/home/user/work/axe_stage1.blend')
ob = bpy.data.objects['EvilGuard_Axe']
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
body = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name != 'EvilGuard_Axe')
act = next(a for a in bpy.data.actions if a.name.split('.')[0] == 'Idle')
arm.animation_data.action = act
try:
    arm.animation_data.action_slot = act.slots[0]
except Exception:
    pass
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()


def world_pts(o):
    ev = o.evaluated_get(deps); m = ev.to_mesh()
    q = np.empty(len(m.vertices) * 3, dtype=np.float32); m.vertices.foreach_get('co', q)
    W = np.array(ev.matrix_world)
    q = q.reshape(-1, 3)
    p = (np.hstack([q, np.ones((len(q), 1))]) @ W.T)[:, :3]
    ev.to_mesh_clear()
    return p


A = world_pts(ob)
B = world_pts(body)
# fingers only: right hand region, below the wrist, beyond the palm
h = np.array([-0.545, -0.139, 1.107])
d0 = np.linalg.norm(B - h, axis=1)
sel = d0 < 0.11
F = B[sel]
print('hand-region body verts', len(F))
from scipy.spatial import cKDTree
try:
    t = cKDTree(A)
    d, _ = t.query(F, k=1)
except Exception:
    d = np.array([np.linalg.norm(A - f, axis=1).min() for f in F[:4000]])
print('distance from hand skin to the weapon surface: median %.4f  p10 %.4f  min %.4f  max %.4f'
      % (np.median(d), np.percentile(d, 10), d.min(), d.max()))
print('hand verts inside the haft (contact) %.1f%%   interpenetrating < 2 mm: %.1f%%'
      % (100.0 * (d < 0.002).mean(), 100.0 * (d < 0.001).mean()))
# the haft radius at the grip: how many hand verts lie within the shaft cylinder
import json
probe = json.load(open('/home/user/work/export/grip_probe.json'))
W1 = np.array(arm.matrix_world @ arm.pose.bones['hand.R'].matrix)
g = (W1 @ np.append(probe['grip_local'], 1.0))[:3]
axis = np.array(np.array(W1[:3, :3]) @ np.array(probe['axis_local']), dtype=float)
axis /= np.linalg.norm(axis)
v = F - g
along = v @ axis
rad = np.linalg.norm(v - np.outer(along, axis), axis=1)
for rr in (0.020, 0.026, 0.034):
    print('hand verts within %.3f m of the shaft axis, -0.06..+0.10 m along it: %d'
          % (rr, int(((rad < rr) & (along > -0.06) & (along < 0.10)).sum())))
