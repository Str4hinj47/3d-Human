"""Measure the right fist's grip frame and its travel through every clip.

Work is done in Blender space (z-up, as the shipped GLB imports): the fist's grip
hole axis comes from the measured metacarpal row in fingers.py, expressed in
hand.R's rest-local frame so it survives every keyframe. Whatever the numbers say
is what the axe shaft has to follow - guessing from the reference photo is how you
get a poleaxe floating outside a closed gauntlet.
"""
import bpy
import json
import math
import sys

import numpy as np
from mathutils import Vector

sys.path.insert(0, '/home/user/work')
from fingers import ROW_ORIGIN, ROW_AXIS, DIGITS

GLB = '/home/user/work/export/evil_guard_final.glb'
CLIPS = {'Idle': 60, 'Walk': 48, 'Wave': 60, 'Slash': 48}
SKELETON = (-0.270, 0.025, 1.360)      # measured right shoulder joint (x mirrored later)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')

# ---- grip frame in hand.R rest-local space -------------------------------------
rb = arm.data.bones['hand.R']
rest_world = arm.matrix_world @ rb.matrix_local
grip_world = np.array(ROW_ORIGIN, dtype=float)          # already at the knuckle row
grip_world = np.array([-1 * ROW_ORIGIN[0], ROW_ORIGIN[1], ROW_ORIGIN[2]])
axis_world = np.array([-1 * ROW_AXIS[0], ROW_AXIS[1], ROW_AXIS[2]], dtype=float)
axis_world /= np.linalg.norm(axis_world)

grip_local = np.array(rest_world.inverted() @ Vector(grip_world))
al = np.array(rest_world.to_3x3().inverted() @ Vector(axis_world))
axis_local = al / np.linalg.norm(al)
fd = np.array(rest_world.to_3x3().inverted() @ Vector((0, 0, -1.0)))   # finger dir in bone space

print('hand.R rest world', np.round(rest_world.translation, 4))
print('grip centre world', np.round(grip_world, 4), ' local', np.round(grip_local, 4))
print('grip axis  world', np.round(axis_world, 4), ' local', np.round(axis_local, 4))
print('bone local axes: x', np.round(np.array(rest_world.to_3x3() @ Vector((1, 0, 0))), 3),
      'y', np.round(np.array(rest_world.to_3x3() @ Vector((0, 1, 0))), 3),
      'z', np.round(np.array(rest_world.to_3x3() @ Vector((0, 0, 1))), 3))

out = {'grip_local': grip_local.tolist(), 'axis_local': axis_local.tolist(),
       'finger_dir_world': [0, 0, -1]}

# ---- where does the fist actually go, and which way does the hole point --------
pb = arm.pose.bones['hand.R']
for clip in CLIPS:
    act = next(a for a in bpy.data.actions if a.name.split('.')[0] == clip)
    arm.animation_data.action = act
    try:
        if len(act.slots):
            arm.animation_data.action_slot = act.slots[0]
    except Exception:
        pass
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    rows = []
    for f in range(f0, f1 + 1):
        bpy.context.scene.frame_set(f)
        bpy.context.view_layer.update()
        mw = arm.matrix_world @ pb.matrix
        rows.append((np.array(mw.translation), np.array(mw @ Vector(grip_local)),
                     np.array((mw.to_3x3() @ Vector(axis_local)).normalized()),
                     np.array(arm.matrix_world @ arm.data.bones['upper_arm.R'].matrix_local.translation),
                     np.array(arm.matrix_world @ arm.pose.bones['forearm.R'].head)))
    T = np.array([r[0] for r in rows]); G = np.array([r[1] for r in rows])
    A = np.array([r[2] for r in rows]); S = np.array([r[3] for r in rows])
    # angle of the grip axis away from vertical, and away from horizontal
    v = np.degrees(np.arccos(np.clip(A @ np.array([0, 0, 1.0]), -1, 1)))
    # how far the axis swings within the clip
    mean = A.mean(0); mean /= np.linalg.norm(mean)
    spread = np.degrees(np.arccos(np.clip(A @ mean, -1, 1)))
    out[clip] = {
        'grip_z': [round(float(G[:, 2].min()), 3), round(float(G[:, 2].max()), 3)],
        'grip_xy': [[round(float(G[:, 0].min()), 3), round(float(G[:, 0].max()), 3)],
                    [round(float(G[:, 1].min()), 3), round(float(G[:, 1].max()), 3)]],
        'axis_from_vertical_deg': [round(float(v.min()), 1), round(float(v.max()), 1)],
        'axis_mean': np.round(mean, 3).tolist(),
        'axis_swing_deg': round(float(spread.max()), 1),
        'shoulder_z': [round(float(S[:, 2].min()), 3), round(float(S[:, 2].max()), 3)],
        'grip_path_len': round(float(np.linalg.norm(np.diff(G, axis=0), axis=1).sum()), 3),
        'grip_speed_peak_mps': round(float(np.linalg.norm(np.diff(G, axis=0), axis=1).max() * 24), 2),
    }
    print(clip, json.dumps(out[clip]))

with open('/home/user/work/export/grip_probe.json', 'w') as fh:
    json.dump(out, fh, indent=1)
print('wrote export/grip_probe.json')
