"""First look at the archer scan: what pose is it in, where are the limbs.

Renders front + side with the baked texture, and prints a horizontal-slice analysis so the
joint positions can be MEASURED rather than copied from the previous model. Slices report, per
height band, the connected x-clusters of vertices: the torso is one wide cluster and a hanging
or raised arm shows up as a second cluster on each side, whose centre traces the arm chain.

  python3 archer_look.py [fbx path]
"""
import math
import os
import sys

import bpy
import numpy as np

FBX = sys.argv[1] if len(sys.argv) > 1 else (
    '/home/user/work/archer/Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture_fbx/'
    'Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.fbx')
OUT = '/home/user/work/renders'
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
me = ob.data
co = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', co)
P = co.reshape(-1, 3)
M = np.array(ob.matrix_world)
P = P @ M[:3, :3].T + M[:3, 3]
z0 = P[:, 2].min()
P[:, 2] -= z0                      # soles at Z=0, same convention as the previous model
H = P[:, 2].max()
print('verts %d  bbox x %.3f..%.3f  y %.3f..%.3f  z 0..%.3f (height %.3f m)' % (
    len(P), P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max(), H, H))


def clusters(mask, gap=0.045):
    """1-D clustering of the x positions of a slice; returns (n, [(cx, lo, hi, cy, npts)])."""
    xs = np.sort(P[mask, 0])
    if not len(xs):
        return []
    groups, cur = [], [xs[0]]
    for a, b in zip(xs, xs[1:]):
        if b - a > gap:
            groups.append(np.array(cur)); cur = [b]
        else:
            cur.append(b)
    groups.append(np.array(cur))
    out = []
    for g in groups:
        sel = mask & (np.abs(P[:, 0] - g.mean()) <= (g.max() - g.min()) / 2 + 0.02)
        out.append((float(P[sel, 0].mean()), float(g.min()), float(g.max()),
                    float(P[sel, 1].mean()), int(sel.sum())))
    return sorted(out, key=lambda t: t[0])


print('\nheight  frac   clusters (x, xlo..xhi, y, n)      width   depth')
for f in np.arange(0.06, 1.02, 0.04):
    z = f * H
    mask = (P[:, 2] > z - 0.035) & (P[:, 2] < z + 0.035)
    if mask.sum() < 40:
        print('%.2f  %5.2f   (empty)' % (z, f))
        continue
    cl = clusters(mask)
    xs = P[mask, 0]
    print('%.2f  %5.2f   %d cluster(s) w=%.3f  %s' % (
        z, f, len(cl), xs.max() - xs.min(),
        ' | '.join('x%.3f[%.2f..%.2f]y%.3f n%d' % c for c in cl[:4])))

print('\nfront-back extremes per band (which way is the chest, where is a bow):')
for f in np.arange(0.1, 1.02, 0.1):
    z = f * H
    mask = (P[:, 2] > z - 0.05) & (P[:, 2] < z + 0.05)
    if mask.sum() < 40:
        continue
    ys = P[mask, 1]
    print('  z %.2f  y %.3f..%.3f  (%.3f deep)  mean %.3f' % (z, ys.min(), ys.max(), ys.max() - ys.min(), ys.mean()))

# --- renders -------------------------------------------------------------
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = 24
sc.cycles.device = 'CPU'
sc.render.resolution_x = 760
sc.render.resolution_y = 900
w = bpy.data.worlds.get('World') or bpy.data.worlds.new('World')
sc.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.16, 0.18, 0.22, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = 1.0
for nm, rot, en in (('key', (math.radians(35), math.radians(-12), math.radians(20)), 4.0),
                    ('fill', (math.radians(60), math.radians(30), math.radians(200)), 1.4)):
    L = bpy.data.lights.new(nm, 'SUN')
    L.energy, L.angle = en, 0.3
    o = bpy.data.objects.new('L' + nm, L)
    sc.collection.objects.link(o)
    o.rotation_euler = rot
T = np.array([0.0, 0.0, H * 0.52])
for vn, d in (('front', (0.0, -1.0, 0.06)), ('side', (-1.0, -0.06, 0.05)), ('three', (-0.72, -0.70, 0.10))):
    cd = bpy.data.cameras.new('C' + vn)
    cd.lens = 60
    o = bpy.data.objects.new('C' + vn, cd)
    sc.collection.objects.link(o)
    dv = np.array(d, dtype=float)
    dv = dv / np.linalg.norm(dv)
    o.location = T + dv * 3.5
    aim = T - np.array(o.location)
    from mathutils import Vector
    o.rotation_euler = Vector(aim).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o
    sc.render.filepath = '%s/archer_raw_%s.png' % (OUT, vn)
    bpy.ops.render.render(write_still=True)
    print('rendered', vn)
