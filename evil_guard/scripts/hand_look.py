"""Close-up of the hand at rest, so the grip is designed against the geometry and not a guess."""
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

GLB = sys.argv[sys.argv.index('--glb') + 1] if '--glb' in sys.argv else '/home/user/work/export/evil_guard_final.glb'
FRAME = int(sys.argv[sys.argv.index('--frame') + 1]) if '--frame' in sys.argv else 1
TAG = sys.argv[sys.argv.index('--tag') + 1] if '--tag' in sys.argv else 'rest'

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
w = scene.world or bpy.data.worlds.new('W')
scene.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get('Background')
bg.inputs[0].default_value = (0.62, 0.66, 0.72, 1.0)
bg.inputs[1].default_value = 1.5
bpy.ops.import_scene.gltf(filepath=GLB)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
act = next(a for a in bpy.data.actions if a.name.split('.')[0] == 'Idle')
arm.animation_data.action = act
try:
    arm.animation_data.action_slot = act.slots[0]
except Exception:
    pass
scene.frame_set(FRAME)
bpy.context.view_layer.update()

mw = arm.matrix_world @ arm.pose.bones['hand.R'].matrix
palm = mw @ Vector((0.0, 0.03, 0.0))
print('hand.R world', np.round(np.array(mw.translation), 3).tolist(), 'palm target',
      np.round(np.array(palm), 3).tolist())
# report the hand's extent so the crop is right
hs = [o for o in bpy.data.objects if o.type == 'MESH'][0]
deps = bpy.context.evaluated_depsgraph_get()
ev = hs.evaluated_get(deps)
co = np.empty(len(ev.data.vertices) * 3)
ev.data.vertices.foreach_get('co', co)
co = co.reshape(-1, 3)
# verts dominated by the hand are near the wrist target; just bound everything within 25 cm of it
sel = co[np.linalg.norm(co - np.array(palm), axis=1) < 0.22]
print('skin near the fist:', len(sel), 'extent', np.round(sel.min(0), 3).tolist(), np.round(sel.max(0), 3).tolist())

scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.cycles.device = 'CPU'
scene.render.resolution_x = scene.render.resolution_y = 720
scene.render.film_transparent = False
for nm, rot, en in (('k', (math.radians(55), 0, math.radians(30)), 4.0),
                    ('f', (math.radians(95), 0, math.radians(-20)), 2.2),
                    ('r', (math.radians(-25), 0, math.radians(150)), 1.4)):
    L = bpy.data.lights.new(nm, 'SUN')
    L.energy, L.angle = en, 0.5
    lo = bpy.data.objects.new(nm, L)
    scene.collection.objects.link(lo)
    lo.rotation_euler = rot

views = (('out', (0.55, -0.62, 0.35)), ('in', (-0.55, 0.62, 0.25)),
         ('top', (0.15, -0.25, 0.96)), ('side', (-0.98, -0.12, 0.15)))
for name, d in views:
    cd = bpy.data.cameras.new('C')
    cd.type = 'ORTHO'
    cd.ortho_scale = 0.24
    cd.clip_end = 40
    o = bpy.data.objects.new('CAM', cd)
    scene.collection.objects.link(o)
    dv = Vector(d).normalized()
    o.location = palm + dv * 1.2
    o.rotation_euler = (math.pi / 2 - math.asin(dv.z), 0, math.atan2(dv.x, -dv.y))
    scene.camera = o
    p = f'/home/user/work/renders/hand_{TAG}_{name}.png'
    scene.render.filepath = p
    bpy.ops.render.render(write_still=True)
    print('saved', p)
    bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.cameras.remove(cd)
