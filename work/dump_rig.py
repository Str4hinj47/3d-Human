#!/usr/bin/env python3
"""Dump the rig's rest skeleton (bone heads/tails/parents) plus mesh bounds to JSON.

Used by the numpy solver in retarget_v2.py so pose fitting never needs Blender.
"""
import json, sys
from pathlib import Path
import bpy

model = sys.argv[1]
out = sys.argv[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(Path(model).resolve()))
arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
bones = []
for b in arm.data.bones:
    bones.append(dict(name=b.name, parent=b.parent.name if b.parent else None,
                      head=list(b.head_local), tail=list(b.tail_local),
                      length=b.length))
zmin, zmax = 1e9, -1e9
yfaces = []
for o in bpy.context.scene.objects:
    if o.type != 'MESH':
        continue
    for v in o.data.vertices:
        w = o.matrix_world @ v.co
        zmin, zmax = min(zmin, w.z), max(zmax, w.z)
        yfaces.append(w.y)
meta = dict(armature=arm.name, bones=bones, mesh_z_min=zmin, mesh_z_max=zmax,
            mesh_y_min=min(yfaces), mesh_y_max=max(yfaces))
Path(out).write_text(json.dumps(meta))
print('WROTE', out, 'bones', len(bones), 'z', round(zmin, 4), round(zmax, 4))
