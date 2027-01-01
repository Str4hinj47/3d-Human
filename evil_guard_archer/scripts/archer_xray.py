"""Skeleton-over-mesh proof frames for the archer (the overlay half of archer_proof.py).

An armature is not renderable in Cycles, so the joints are drawn as lines projected through the
same camera that rendered the frame. This is the sheet that shows whether the joints are where the
armour says they should be: the shoulder dot must sit under the pauldron's hinge, the elbow dot in
the couter, the knee dot in the poleyn - and if a finger chain has drifted off the gauntlet, it
shows here rather than in a table nobody reads.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw
from bpy_extras.object_utils import world_to_camera_view as toc

GLB = '/home/user/work/export/archer/archer_final.glb'
OUTD = '/home/user/work/renders/archer'
CLIPS = [('Idle', 60, 22), ('Walk', 48, 15), ('Wave', 60, 22), ('Slash', 48, 15)]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 20
sc.render.resolution_x = 620
sc.render.resolution_y = 820
sc.render.fps = 24
w = bpy.data.worlds.get('World') or bpy.data.worlds.new('World')
sc.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.10, 0.11, 0.14, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = 1.0
for nm, rot, en in (('key', (35, -12, 20), 4.0), ('fill', (60, 30, 200), 1.6)):
    L = bpy.data.lights.new(nm, 'SUN')
    L.energy, L.angle = en, 0.3
    o = bpy.data.objects.new('L' + nm, L)
    sc.collection.objects.link(o)
    o.rotation_euler = tuple(math.radians(a) for a in rot)

V = np.empty(len(ob.data.vertices) * 3, dtype=np.float32)
ob.data.vertices.foreach_get('co', V)
zmax = float(V.reshape(-1, 3)[:, 2].max())
TGT = (0.0, 0.0, zmax * 0.50)

cd = bpy.data.cameras.new('cam')
cd.lens = 60
cam = bpy.data.objects.new('cam', cd)
sc.collection.objects.link(cam)
d = np.array([0.0, -1.0, 0.05])
cam.location = tuple(np.array(TGT) + d / np.linalg.norm(d) * 4.35)
cam.rotation_euler = Vector(tuple(np.array(TGT) - np.array(cam.location))).to_track_quat('-Z', 'Y').to_euler()
sc.camera = cam

COL = {'arm': (255, 190, 60), 'hand': (120, 255, 150), 'leg': (255, 110, 110),
       'head': (220, 150, 255), 'spine': (110, 200, 255), 'other': (230, 230, 230)}


def group(nm):
    if nm.startswith(('shoulder', 'upper_arm', 'forearm')):
        return 'arm'
    if nm.startswith(('hand', 'thumb', 'index', 'middle', 'ring', 'pinky')):
        return 'hand'
    if nm.startswith(('thigh', 'shin', 'foot', 'toe')):
        return 'leg'
    if nm.startswith(('head', 'neck', 'plume')):
        return 'head'
    if nm.startswith(('spine', 'hips')):
        return 'spine'
    return 'other'


def clips():
    return {a.name: a for a in bpy.data.actions}


AC = clips()
print('clips:', sorted(AC))
for clip, T, f in CLIPS:
    rig.animation_data_clear()
    rig.animation_data_create()
    tr = rig.animation_data.nla_tracks.new()
    tr.name = clip
    st = tr.strips.new(clip, 1, AC[clip])
    st.frame_start, st.frame_end = 1, T
    sc.frame_set(f)
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    # second pass: with the strip active the depsgraph needs the frame again
    sc.frame_set(f)
    bpy.context.view_layer.update()
    png = f'{OUTD}/xray_{clip}.png'
    sc.render.filepath = png
    bpy.ops.render.render(write_still=True)

    im = Image.open(png).convert('RGB')
    d2 = ImageDraw.Draw(im)
    n = 0
    for b in rig.data.bones:
        if b.name == 'root':
            continue
        pb = rig.pose.bones[b.name]
        a = toc(sc, cam, rig.matrix_world @ (pb.matrix @ Vector((0, 0, 0))))
        c = toc(sc, cam, rig.matrix_world @ (pb.matrix @ Vector((0, b.length, 0))))
        # toc() returns the view-space DEPTH (positive in front of the camera, ~4.4 m here), not a
        # 0..1 normalised value, so the usual "behind the far clip" test has to compare against the
        # clip range. Testing > 1 rejected all 43 bones and produced an overlay with nothing drawn.
        if a.z < 0.0 or c.z < 0.0 or a.z > cd.clip_end or c.z > cd.clip_end:
            continue
        col = COL[group(b.name)]
        d2.line([(a.x * im.width, (1 - a.y) * im.height), (c.x * im.width, (1 - c.y) * im.height)],
                fill=col, width=3)
        d2.ellipse([a.x * im.width - 4, (1 - a.y) * im.height - 4,
                    a.x * im.width + 4, (1 - a.y) * im.height + 4], outline=(255, 255, 255), width=2)
        n += 1
    out = f'{OUTD}/archer_xray_{clip}.jpg'
    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(out, quality=90)
    print('%-6s frame %2d: %d bones drawn -> %s' % (clip, f, n, out))

# a zoom on the gauntlet with the finger chains, from the rest pose of the same file
rig.animation_data_clear()
for pb in rig.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
cd2 = bpy.data.cameras.new('zoom')
cd2.type = 'ORTHO'
cd2.ortho_scale = 0.24
zc = bpy.data.objects.new('zoom', cd2)
sc.collection.objects.link(zc)
sc.render.resolution_x = 700
sc.render.resolution_y = 700
for nm, loc, rotz in (('front', (0.305, -0.42, 0.875), 90), ('side', (0.72, -0.075, 0.875), 0)):
    zc.location = loc
    zc.rotation_euler = (math.radians(90), 0, math.radians(rotz if nm == 'side' else 0))
    if nm == 'side':
        zc.rotation_euler = (math.radians(90), 0, math.radians(-90))
    sc.camera = zc
    p = f'{OUTD}/hand_{nm}.png'
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    im = Image.open(p).convert('RGB')
    d3 = ImageDraw.Draw(im)
    for b in rig.data.bones:
        if not b.name.startswith(('thumb', 'index', 'middle', 'ring', 'pinky', 'hand', 'forearm')):
            continue
        pb = rig.pose.bones[b.name]
        a = toc(sc, zc, rig.matrix_world @ (pb.matrix @ Vector((0, 0, 0))))
        c = toc(sc, zc, rig.matrix_world @ (pb.matrix @ Vector((0, b.length, 0))))
        d3.line([(a.x * im.width, (1 - a.y) * im.height), (c.x * im.width, (1 - c.y) * im.height)],
                fill=COL[group(b.name)], width=3)
        d3.ellipse([a.x * im.width - 4, (1 - a.y) * im.height - 4,
                    a.x * im.width + 4, (1 - a.y) * im.height + 4], outline=(255, 255, 255), width=2)
    im.save(f'{OUTD}/archer_hand_{nm}.jpg', quality=92)
    print('hand zoom', nm, '->', f'{OUTD}/archer_hand_{nm}.jpg')
print('\n-> %s/archer_xray_*.jpg, archer_hand_*.jpg' % OUTD)
