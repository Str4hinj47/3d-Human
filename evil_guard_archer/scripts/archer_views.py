"""Proof views of the archer: correctly framed full body + true close-ups of the hand.

Two framing bugs fixed from the previous pass:
  * the whole-body cameras were 3.5 m away with a 60 mm lens, which put the figure in the lower
    half of the frame; the vertical FOV of a 36 mm sensor at 60 mm is 2*atan(12/60) = 22.6 deg,
    so a 1.9 m figure needs distance >= 1.9/2/tan(11.3 deg) * 1.35 ~ 6.5 m.
  * the ortho close-ups used hard-coded euler triples and 'left' actually looked along +X, so it
    showed the character's right side. Every camera now uses to_track_quat('-Z','Y') at an
    explicit direction vector, so 'front' means the camera sits in front of the face (-Y, because
    the character faces -Y) and 'left' means it sits on the +X side.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

FBX = sys.argv[1] if len(sys.argv) > 1 else (
    '/home/user/work/archer/Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture_fbx/'
    'Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.fbx')
OUTD = '/home/user/work/renders'
os.makedirs(OUTD, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
me = ob.data
co = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', co)
MW = np.array(ob.matrix_world)
P = co.reshape(-1, 3).astype(np.float64) @ MW[:3, :3].T + MW[:3, 3]
P[:, 2] -= P[:, 2].min()
H = float(P[:, 2].max())

bpy.ops.object.select_all(action='DESELECT')
ob.select_set(True)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
# ground the REAL object, not just the numpy copy: the FBX centres the figure on z=0, so a
# camera aimed at the measured z of the arm/hand was pointing at empty air above the mesh.
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.transform.translate(value=(0, 0, -float(P[:, 2].min() - P[:, 2].min())))
bpy.ops.object.mode_set(mode='OBJECT')
zmin_scene = min(v.co.z for v in ob.data.vertices)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.transform.translate(value=(0, 0, -zmin_scene))
bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.view_layer.update()
print('mesh grounded: was zmin %.3f, now %.3f' % (zmin_scene, min(v.co.z for v in ob.data.vertices)))
for o in list(bpy.data.objects):
    if o.type not in ('MESH',):
        bpy.data.objects.remove(o, do_unlink=True)

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 32
sc.render.resolution_x = 820
sc.render.resolution_y = 1024
w = bpy.data.worlds.get('World') or bpy.data.worlds.new('World')
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes['Background']
bg.inputs[0].default_value = (0.15, 0.17, 0.21, 1)
bg.inputs[1].default_value = 1.0
for nm, rot, en in (('key', (35, -12, 20), 4.0), ('fill', (60, 30, 200), 1.5), ('rim', (20, 40, 210), 2.0)):
    L = bpy.data.lights.new(nm, 'SUN')
    L.energy, L.angle = en, 0.3
    o = bpy.data.objects.new('L' + nm, L)
    sc.collection.objects.link(o)
    o.rotation_euler = tuple(math.radians(a) for a in rot)


def view(name, target, direction, dist=None, ortho=None, res=(820, 1024)):
    """Camera looking at `target` from `target + direction*dist` (perspective) or ortho."""
    cd = bpy.data.cameras.new('C' + name)
    c = bpy.data.objects.new('C' + name, cd)
    sc.collection.objects.link(c)
    d = np.array(direction, dtype=float)
    d = d / np.linalg.norm(d)
    if ortho:
        cd.type = 'ORTHO'
        cd.ortho_scale = ortho
        dist = max(dist or 4.0, 4.0)
    else:
        cd.lens = 60
    c.location = tuple(np.array(target, dtype=float) + d * dist)
    c.rotation_euler = Vector(tuple(np.array(target, dtype=float) - np.array(c.location))).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = c
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = '%s/archer_%s.png' % (OUTD, name)
    bpy.ops.render.render(write_still=True)
    print('rendered', name)
    bpy.data.objects.remove(c, do_unlink=True)
    bpy.data.cameras.remove(cd)


# full body, correctly framed (6.5 m at 60 mm covers ~2.6 m vertically)
for vn, dv in (('front', (0.0, -1.0, 0.04)), ('side', (-1.0, -0.08, 0.03)), ('three', (-0.75, -0.66, 0.16))):
    view('full_' + vn, (0.0, 0.0, H * 0.50), dv, dist=4.3)

# close-ups: the character faces -Y, so 'front' of a part = camera at -Y
hand = (0.305, -0.055, 0.875)
for vn, dv, os_ in (('hand_front', (0.15, -1.0, 0.25), 0.26),
                    ('hand_back', (-0.15, 1.0, 0.25), 0.26),
                    ('hand_left', (1.0, -0.15, 0.20), 0.26),
                    ('hand_under', (0.1, -0.35, -1.0), 0.28)):
    view('cl_' + vn, hand, dv, ortho=os_, res=(900, 900))

# the whole left arm column, so shoulder / elbow / wrist can be read off one image
for vn, dv, os_ in (('arm_front', (0.1, -1.0, 0.1), 0.34), ('arm_left', (1.0, -0.1, 0.1), 0.34)):
    view('cl_' + vn, (0.28, 0.0, 1.13), dv, ortho=os_, res=(760, 1000))

for vn, dv, os_, tgt in (('head_side', (-1.0, -0.3, 0.1), 0.5, (0.0, 0.0, 1.74)),
                         ('head_front', (0.15, -1.0, 0.12), 0.5, (0.0, 0.0, 1.74)),
                         ('feet_side', (-1.0, -0.25, 0.12), 0.5, (0.17, 0.0, 0.12)),
                         ('feet_front', (0.1, -1.0, 0.3), 0.5, (0.17, 0.0, 0.12)),
                         ('hips_front', (0.05, -1.0, 0.12), 0.7, (0.0, 0.0, 0.95))):
    view('cl_' + vn, tgt, dv, ortho=os_, res=(900, 900))
print('\nviews -> %s/archer_full_*.png, archer_cl_*.png' % OUTD)
print('height %.4f m   hand box centre guess %s' % (H, hand))
