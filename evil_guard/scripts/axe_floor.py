"""Which part of the axe dips below the floor, in which frame, how far?"""
import sys
import bpy
import numpy as np
sys.path.insert(0, '/home/user/work')
bpy.ops.wm.open_mainfile(filepath='/home/user/work/axe_stage1.blend')
ob = bpy.data.objects['EvilGuard_Axe']
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
# the merge order is stable, so the design coordinates index-match the built mesh
from axe_design import build as build_axe
dv, df, duv, dmat, dtags, dwear = build_axe().merge()
dz = dv[:, 2]
tags = np.array([str(t) for t in dtags])
assert len(tags) == len(ob.data.vertices), (len(tags), len(ob.data.vertices))

sc = bpy.context.scene
acts = {a.name.split('.')[0]: a for a in bpy.data.actions}
for clip in ('Idle', 'Walk', 'Wave', 'Slash'):
    arm.animation_data.action = acts[clip]
    try:
        arm.animation_data.action_slot = acts[clip].slots[0]
    except Exception:
        pass
    fr = int(round(acts[clip].frame_range[1]))
    rows = []
    for f in range(1, fr + 1):
        sc.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(deps); m = ev.to_mesh()
        q = np.empty(len(m.vertices) * 3, dtype=np.float32); m.vertices.foreach_get('co', q)
        W = np.array(ev.matrix_world)
        qq = q.reshape(-1, 3)
        pts = (np.hstack([qq, np.ones((len(qq), 1))]) @ W.T)[:, :3]
        k = int(np.argmin(pts[:, 2]))
        rows.append((f, float(pts[k, 2]), {'blade': 1, 'spike': 1, 'beak': 1, 'socket': 1}.get(str(tags[k])) if tags[k] is not None else 0))
        ev.to_mesh_clear()
    r = np.array(rows)
    worst = r[np.argmin(r[:, 1])]
    wt = str(tags[int(np.argmin(r[:, 1]))])
    print('%-6s worst frame %3d  z %+.4f  part=%s' % (clip, int(worst[0]), worst[1], wt))
    tg = np.array([str(t) for t in tags])
    bad = [str(tags[int(np.argmin(rr[:, 1]))]) for rr in []]
    print('        frames below floor: %d / %d   deepest %.4f' % (int((r[:, 1] < 0).sum()), fr, r[:, 1].min()))
    # which part is the lowest vertex, frame by frame
    from collections import Counter
    print('        lowest-vertex parts:', dict(Counter(str(t) for t in tg)))
