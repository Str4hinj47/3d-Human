"""How much haft can hang below the fist without any clip frame punching the floor?

For each frame, the fist is at height h with the shaft axis a (unit, pointing from grip
toward the butt). The butt clears z=0 while L <= h / (downward component of a).
"""
import sys
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0, '/home/user/work')
bpy.ops.wm.open_mainfile(filepath='/home/user/work/axe_stage1.blend')
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
sc = bpy.context.scene
acts = {a.name.split('.')[0]: a for a in bpy.data.actions}
import json
probe = json.load(open('/home/user/work/export/grip_probe.json'))
AXIS_L = np.array(probe['axis_local'])          # grip -> head
MARGIN = 0.012                                   # ferrule corner + a mm of daylight
limit = np.inf
worst = None
for clip in ('Idle', 'Walk', 'Wave', 'Slash'):
    arm.animation_data.action = acts[clip]
    try:
        arm.animation_data.action_slot = acts[clip].slots[0]
    except Exception:
        pass
    fr = int(round(acts[clip].frame_range[1]))
    cmin = np.inf
    for f in range(1, fr + 1):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        pb = arm.pose.bones['hand.R']
        W1 = arm.matrix_world @ pb.matrix
        g = W1 @ Vector(probe['grip_local'])
        a = np.array(W1.to_3x3(), dtype=float) @ AXIS_L
        a /= np.linalg.norm(a)
        down = -a[2]                              # how much of the shaft points down
        L = np.inf if down <= 1e-6 else (g.z - 0.0) / down
        if L < cmin:
            cmin = L
            worst = (clip, f, float(g.z), float(down))
    print('%-6s max haft below grip before the floor: %.3f m' % (clip, cmin))
    limit = min(limit, cmin)
print('binding limit %.3f m -> with a %.3f m corner margin, keep the ferrule tip at -%.3f m'
      % (limit, MARGIN, limit - MARGIN))
print('worst frame', worst)
