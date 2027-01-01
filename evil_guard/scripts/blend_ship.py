"""Rebuild the .blend deliverable straight from the shipping GLB so both agree byte for byte."""
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/user/work/export/evil_guard_axe.glb')
for o in list(bpy.data.objects):
    if o.type == 'MESH' and not o.name.startswith('EvilGuard'):
        bpy.data.objects.remove(o, do_unlink=True)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
print('objects', [o.name for o in bpy.data.objects])
print('actions', sorted({a.name.split('.')[0] for a in bpy.data.actions}))
print('materials', [m.name for m in bpy.data.materials])
bpy.ops.wm.save_as_mainfile(filepath='/home/user/work/export/evil_guard_axe.blend')
print('saved')
