"""Close-up inspection renders + tight hand-box profile of the archer.

The whole-body renders are too small to judge joints, and the first finger pass was contaminated:
a box of x 0.20..0.42 also contains the tassets, which produced three 15 cm 'digits' that are
actually skirt plates. So: render the hand, the foot and the head at high magnification, and print
the vertical profile of a much tighter hand box, in one pass.
"""
import sys

import bpy
import numpy as np

FBX = sys.argv[1] if len(sys.argv) > 1 else (
    '/home/user/work/archer/Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture_fbx/'
    'Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.fbx')
OUTD = '/home/user/work/renders'

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
me = ob.data
co = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', co)
co = co.reshape(-1, 3).astype(np.float64) @ np.array(ob.matrix_world)[:3, :3].T + np.array(ob.matrix_world)[:3, 3]
co[:, 2] -= co[:, 2].min()

# the FBX importer already wired the baked baseColor/normal/roughness maps into
# usable Principled materials, so render the imported mesh as-is (archer_look.py proved this).

for o in list(bpy.data.objects):
    if o.type not in ('MESH', 'ARMATURE'):
        bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.object.select_all(action='DESELECT')
ob.select_set(True)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
co[:, 2] -= co[:, 2].min()

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 48
w = bpy.data.worlds.get('World') or bpy.data.worlds.new('World')
sc.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.16, 0.18, 0.22, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = 1.0
sc.render.resolution_x = 900
sc.render.resolution_y = 900
sc.render.film_transparent = True
sun = bpy.data.lights.new('sun', 'SUN')
sun.energy = 4.0
sun.angle = 0.3
so = bpy.data.objects.new('sun', sun)
sc.collection.objects.link(so)
so.rotation_euler = (np.radians(35), np.radians(-8), np.radians(20))
fill = bpy.data.lights.new('fill', 'SUN')
fill.energy = 1.2
fo = bpy.data.objects.new('fill', fill)
sc.collection.objects.link(fo)
fo.rotation_euler = (np.radians(-50), np.radians(15), np.radians(170))


def closeup(name, centre, size, direction, sunrot):
    """Orthographic close-up. direction: 'front' looks along +y, 'back' -y, 'left' along -x."""
    cam = bpy.data.cameras.new(name)
    cam.type = 'ORTHO'
    cam.ortho_scale = size
    c = bpy.data.objects.new(name, cam)
    sc.collection.objects.link(c)
    d = dict(front=(0, -4, 0.05), back=(0, 4, 0.05), left=(-4, 0, 0.05), right=(4, 0, 0.05),
             under=(0, 0, -4))[direction]
    c.location = (centre[0] + d[0], centre[1] + d[1], centre[2] + d[2])
    if direction == 'front':
        c.rotation_euler = (np.radians(90), 0, 0)
    elif direction == 'back':
        c.rotation_euler = (np.radians(90), 0, np.radians(180))
    elif direction == 'left':
        c.rotation_euler = (np.radians(90), 0, np.radians(-90))
    elif direction == 'right':
        c.rotation_euler = (np.radians(90), 0, np.radians(90))
    else:
        c.rotation_euler = (np.radians(180), 0, 0)
    so.rotation_euler = tuple(np.radians(a) for a in sunrot)
    sc.camera = c
    sc.render.filepath = '%s/archer_%s.png' % (OUTD, name)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(c, do_unlink=True)
    bpy.data.cameras.remove(cam)


closeup('hand_L', (0.30, -0.05, 0.86), 0.24, 'front', (35, -8, 20))
closeup('hand_L_side', (0.30, -0.05, 0.86), 0.24, 'left', (35, -8, 20))
closeup('hand_L_under', (0.30, -0.05, 0.86), 0.26, 'under', (35, -8, 20))
closeup('foot', (0.16, -0.05, 0.10), 0.42, 'left', (35, -8, 20))
closeup('head', (0.0, 0.0, 1.76), 0.42, 'front', (35, -8, 20))
closeup('head_side', (0.0, 0.0, 1.76), 0.42, 'left', (35, -8, 20))
closeup('arm', (0.28, 0.0, 1.12), 0.34, 'front', (35, -8, 20))
print('\nrenders -> %s/archer_{hand_L,hand_L_side,hand_L_under,foot,head,head_side,arm}.png' % OUTD)

# tight hand box: exclude the tassets (x < 0.245) and the vambrace (z > 0.90)
BOX = (co[:, 0] > 0.245) & (co[:, 0] < 0.42) & (co[:, 1] > -0.20) & (co[:, 1] < 0.10) & \
      (co[:, 2] > 0.70) & (co[:, 2] < 0.95)
P = co[np.where(BOX)[0]]
print('\ntight hand box verts %d  x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f' % (
    len(P), P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max(), P[:, 2].min(), P[:, 2].max()))
print('\nz      n    x-span            y-span')
for z in np.arange(0.94, 0.69, -0.02):
    m = (P[:, 2] <= z) & (P[:, 2] > z - 0.02)
    if m.sum() < 12:
        print('%.2f  %5d   -' % (z, m.sum()))
        continue
    q = P[m]
    print('%.2f  %5d   %.3f..%.3f (%.3f)  %.3f..%.3f' % (z, len(q), q[:, 0].min(), q[:, 0].max(),
                                                          q[:, 0].max() - q[:, 0].min(), q[:, 1].min(), q[:, 1].max()))
print('\nfront-back split at each z (y<0 = the side the fingers point):')
for z in np.arange(0.90, 0.73, -0.02):
    m = P[:, 2] <= z
    q = P[m]
    if len(q) < 20:
        continue
    f = q[q[:, 1] < 0]
    b = q[q[:, 1] >= 0]
    print('  z<=%.2f  front n %4d x %.3f..%.3f  y %.3f..%.3f | back n %4d x %.3f..%.3f' % (
        z, len(f), (f[:, 0].min(), f[:, 0].max()) if len(f) else (0, 0),
        (f[:, 1].min(), f[:, 1].max()) if len(f) else (0, 0), len(b),
        (b[:, 0].min(), b[:, 0].max()) if len(b) else (0, 0)))
