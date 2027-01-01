"""Render the shipped axe GLB: the file is the source of truth, not the working blend."""
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

GLB = sys.argv[sys.argv.index('--glb') + 1] if '--glb' in sys.argv else '/home/user/work/export/evil_guard_axe.glb'
CLIP = sys.argv[sys.argv.index('--clip') + 1] if '--clip' in sys.argv else 'Idle'
FRAMES = [int(x) for x in sys.argv[sys.argv.index('--frames') + 1:]] or [1]
OUT = '/home/user/work/renders'

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene
for o in list(bpy.data.objects):        # the factory icosphere sits on the origin
    if o.type == 'MESH' and not o.name.startswith('EvilGuard'):
        bpy.data.objects.remove(o, do_unlink=True)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
act = next(a for a in bpy.data.actions if a.name.split('.')[0] == CLIP)
arm.animation_data.action = act
try:
    arm.animation_data.action_slot = act.slots[0]
except Exception:
    pass
sc.render.engine = 'CYCLES'
sc.cycles.samples = 64
sc.cycles.device = 'CPU'
sc.cycles.use_denoising = True
sc.render.resolution_x = sc.render.resolution_y = 900
sc.render.film_transparent = False
w = bpy.data.worlds.get('World') or bpy.data.worlds.new('World')
sc.world = w
w.use_nodes = True
# a bright environment: a metal weapon in a black room is a black weapon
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

# frame the weapon + figure together from the mesh bounds, not from guesswork
deps = bpy.context.evaluated_depsgraph_get()
pts = []
for o in bpy.data.objects:
    if o.type == 'MESH':
        ev = o.evaluated_get(deps)
        m = ev.to_mesh()
        W = np.array(ev.matrix_world)
        q = np.empty(len(m.vertices) * 3, dtype=np.float32)
        m.vertices.foreach_get('co', q)
        q = q.reshape(-1, 3)
        pts.append((np.hstack([q, np.ones((len(q), 1))]) @ W.T)[:, :3])
        ev.to_mesh_clear()
P = np.vstack(pts)
centre = Vector((np.median(P[:, 0]), np.median(P[:, 1]), (P[:, 2].max() + P[:, 2].min()) / 2))
print('bounds min', np.round(P.min(0), 3).tolist(), 'max', np.round(P.max(0), 3).tolist())


def shoot(name, target, dist, ortho_scale=None, dirs=(('front', (-0.10, -1.0, 0.12)),
                                                      ('three', (-0.78, -0.62, 0.16)),
                                                      ('side', (-1.0, -0.05, 0.05)))):
    T = Vector(target)
    for vn, d in dirs:
        cd = bpy.data.cameras.new('C')
        dv = Vector(d).normalized()
        o = bpy.data.objects.new('C', cd)
        sc.collection.objects.link(o)
        o.location = T + dv * dist
        aim = (T - o.location)
        o.rotation_euler = aim.to_track_quat('-Z', 'Y').to_euler()
        if ortho_scale:
            cd.type = 'ORTHO'
            cd.ortho_scale = ortho_scale
        else:
            cd.lens = 60
        for f in FRAMES:
            sc.frame_set(f)
            sc.camera = o
            sc.render.filepath = '%s/final_%s_%s_f%03d.png' % (OUT, CLIP.lower(), vn, f)
            bpy.ops.render.render(write_still=True)
            print('rendered', CLIP, vn, f)
        bpy.data.objects.remove(o, do_unlink=True)


shoot('full', (float(centre.x), float(centre.y), float(centre.z)), 4.4)
head = [p for p in zip(P[:, 0], P[:, 2]) if p[1] > 1.35]
shoot('head', (float(np.median([q[0] for q in head])), -0.06, 1.62), 1.5, ortho_scale=0.85,
      dirs=(('head', (-0.45, -0.90, 0.28)), ('silh', (-0.05, -1.0, 0.02))))
g = np.array([-0.545, -0.139, 1.107])
shoot('grip', tuple(g), 0.62, ortho_scale=0.34, dirs=(('grip', (-0.55, -0.78, 0.30)),))
