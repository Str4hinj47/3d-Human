"""A/B render at one fixed camera, so two builds of the file can be put side by side.

The framing is hard-coded rather than derived from each file's bounds: if the camera moved, the
comparison would be worth nothing. Runs one Blender process per file (callers pass --glb twice
by invoking the script twice) and writes renders/ab_<tag>_<view>.png.

  blender -b --background -P ab_rend.py -- --glb <file.glb> --tag old
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]


def val(name, dflt=None):
    return argv[argv.index(name) + 1] if name in argv else dflt


GLB = val('--glb')
TAG = val('--tag', 'x')
FRAME = int(val('--frame', '1'))
OUT = '/home/user/work/renders'
assert GLB and os.path.exists(GLB), GLB

# One camera for every build: full body, aimed at the chest, 4.4 m back along the reference
# viewing direction. Same for both files, so any difference on screen is the model.
TARGET = (-0.06, -0.10, 1.02)
DIRS = (('front', (-0.10, -1.0, 0.12)), ('three', (-0.78, -0.62, 0.16)))
DIST = 4.4

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene
for o in list(bpy.data.objects):
    if o.type == 'MESH' and not o.name.startswith('EvilGuard'):
        bpy.data.objects.remove(o, do_unlink=True)

arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
act = next(a for a in bpy.data.actions if a.name.split('.')[0] == 'Idle')
arm.animation_data.action = act
try:
    arm.animation_data.action_slot = act.slots[0]
except Exception:
    pass
sc.render.engine = 'CYCLES'
sc.cycles.samples = 48
sc.cycles.device = 'CPU'
sc.cycles.use_denoising = True
sc.render.resolution_x = sc.render.resolution_y = 900
w = bpy.data.worlds.get('World') or bpy.data.worlds.new('World')
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes['Background']
bg.inputs[0].default_value = (0.19, 0.22, 0.28, 1)
bg.inputs[1].default_value = 1.6
for nm, rot, en in (('key', (math.radians(48), math.radians(-18), math.radians(35)), 5.5),
                    ('fill', (math.radians(70), math.radians(35), math.radians(215)), 1.8),
                    ('rim', (math.radians(28), math.radians(160), math.radians(-30)), 3.2)):
    L = bpy.data.lights.new(nm, 'SUN')
    L.energy, L.angle = en, 0.25
    o = bpy.data.objects.new('L' + nm, L)
    sc.collection.objects.link(o)
    o.rotation_euler = rot

names = [o.name for o in bpy.data.objects if o.type == 'MESH']
print('meshes in file:', names)
sc.frame_set(FRAME)
T = Vector(TARGET)
for vn, d in DIRS:
    cd = bpy.data.cameras.new('C')
    cd.lens = 60
    o = bpy.data.objects.new('C', cd)
    sc.collection.objects.link(o)
    o.location = T + Vector(d).normalized() * DIST
    o.rotation_euler = (T - o.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o
    sc.render.filepath = '%s/ab_%s_%s.png' % (OUT, TAG, vn)
    bpy.ops.render.render(write_still=True)
    print('rendered', TAG, vn, sc.render.filepath)
    bpy.data.objects.remove(o, do_unlink=True)
