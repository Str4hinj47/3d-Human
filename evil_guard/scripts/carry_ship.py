"""Patch chosen carry params into shippable test GLBs, then render them with a proxy
shaft so the pose can be judged by eye, and cross-check Blender's own evaluation of
the patched file against the numpy prediction.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb
from rig_eval import Rig
from weapon_glb import patch_rotations, write_glb

SRC = '/home/user/work/export/evil_guard_final.glb'
BONES = ('upper_arm.R', 'forearm.R', 'hand.R', 'shoulder.R')


def patch(params, out_path):
    glb, bc, blob = read_glb(SRC)
    bc = bytearray(bc)
    bc, n = patch_rotations(glb, bc, params)
    write_glb(out_path, glb, bytes(bc))
    return glb, bc, n


def numpy_report(glb, bc):
    probe = json.load(open('/home/user/work/export/grip_probe.json'))
    grip = np.append(np.array(probe['grip_local']), 1.0)
    axis = np.array(probe['axis_local'])
    target = np.array([0.0, 1.0, 0.0])
    rig = Rig(glb, bc)
    h = rig.idx['hand.R']
    out = {}
    for clip in ('Idle', 'Walk', 'Wave', 'Slash'):
        ts = rig.frame_times(clip)
        A, G = [], []
        for t in ts:
            W = rig.world(clip, float(t))
            A.append(W[h][:3, :3] @ axis)
            G.append(W[h] @ grip)
        A = np.array(A); G = np.array(G)
        A = A / np.linalg.norm(A, axis=1, keepdims=True)
        m = A.mean(0); m /= np.linalg.norm(m)
        out[clip] = {'align_deg': round(float(np.degrees(np.arccos(np.clip(abs(np.dot(m, target)), 0, 1)))), 1),
                     'grip_y': [round(float(G[:, 1].min()), 3), round(float(G[:, 1].max()), 3)],
                     'grip_mean': np.round(G.mean(0), 3).tolist()}
    return out


def set_shaft(obj, g, a, below=1.16, above=0.78, radius=0.021):
    """Cylinder along the grip axis through the fist: shows where a 1.9 m haft sits."""
    p0 = g - a * below
    p1 = g + a * above
    n = 12
    old = obj.data
    me = bpy.data.meshes.new('TEST_SHAFT')
    ring = lambda z: [(radius * math.cos(2 * math.pi * i / n), radius * math.sin(2 * math.pi * i / n), z)
                      for i in range(n)]
    verts = ring(0) + ring(1)
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple(range(n, 2 * n)))
    me.from_pydata(verts, [], faces)
    me.update()
    obj.data = me
    if old is not None and old.users == 0:
        bpy.data.meshes.remove(old)
    d = (p1 - p0)
    zax = d.normalized()
    xax = zax.cross(Vector((0, 0, 1)))
    if xax.length < 1e-4:
        xax = Vector((1, 0, 0))
    xax.normalize()
    yax = zax.cross(xax).normalized()
    xax = yax.cross(zax).normalized()
    M = __import__('mathutils').Matrix(((xax.x, yax.x, zax.x, ((p0 + p1) / 2).x),
                                        (xax.y, yax.y, zax.y, ((p0 + p1) / 2).y),
                                        (xax.z, yax.z, zax.z, ((p0 + p1) / 2).z),
                                        (0, 0, 0, 1)))
    for r in range(3):
        M[r][2] *= d.length
    obj.matrix_world = M
    return p0, p1


def render_set(path, tag, frames=(1, 16, 40), views=(('front', (0, -1, 0.04)),
                                                     ('side', (-1, -0.10, 0.04)),
                                                     ('three', (-0.72, -0.70, 0.12)))):
    scene = bpy.context.scene
    for o in list(bpy.data.objects):
        if o.name.startswith(('EvilGuard', 'hires_', 'TEST_SHAFT')) or o.type in ('MESH', 'ARMATURE'):
            bpy.data.objects.remove(o, do_unlink=True)
    # the importer reuses same-named data-blocks, so three imports in one session would all
    # animate with the FIRST candidate's baked keys - purge them between sets
    for coll in (bpy.data.actions, bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
                 bpy.data.images, bpy.data.node_groups):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    act = next(a for a in bpy.data.actions if a.name.split('.')[0] == 'Idle')
    arm.animation_data.action = act
    try:
        arm.animation_data.action_slot = act.slots[0]
    except Exception:
        pass
    pb = arm.pose.bones['hand.R']
    probe = json.load(open('/home/user/work/export/grip_probe.json'))
    grip = Vector(probe['grip_local'])
    axis = Vector(probe['axis_local'])
    shaft = bpy.data.objects.get('TEST_SHAFT')
    if shaft is None:
        me = bpy.data.meshes.new('TEST_SHAFT')
        shaft = bpy.data.objects.new('TEST_SHAFT', me)
        scene.collection.objects.link(shaft)
    shaft.display_type = 'WIRE'
    outs = []
    for f in frames:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        mw = arm.matrix_world @ pb.matrix
        g = mw @ grip
        a = (mw.to_3x3() @ axis).normalized()
        p0, p1 = set_shaft(shaft, g, a)
        print(f'   [blender f{f:02d}] grip {np.round(np.array(g), 3).tolist()} axis {np.round(np.array(a), 3).tolist()} '
              f'butt z={p0.z:.3f} x={p0.x:.3f} tip z={p1.z:.3f}')
        for name, d in views:
            cd = bpy.data.cameras.new('TC'); cd.type = 'ORTHO'; cd.ortho_scale = 2.30; cd.clip_end = 60
            o = bpy.data.objects.new('TCAM', cd); scene.collection.objects.link(o)
            dv = Vector(d).normalized()
            o.location = Vector((0, 0, 0.95)) + dv * 4.0
            o.rotation_euler = (math.pi / 2 - math.asin(dv.z), 0, math.atan2(dv.x, -dv.y))
            scene.camera = o
            p = f'/home/user/work/renders/carry_{tag}_{name}_f{f:02d}.png'
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            outs.append(p)
            bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.cameras.remove(cd)
    return outs


if __name__ == '__main__':
    sets = json.load(open(sys.argv[1]))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    w = scene.world or bpy.data.worlds.new('W'); scene.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.30, 0.32, 0.35, 1)
    for nm, rot, en in (('k', (math.radians(50), 0, math.radians(35)), 3.0),
                        ('f', (math.radians(105), 0, math.radians(-25)), 1.4),
                        ('r', (math.radians(-30), 0, math.radians(160)), 1.0)):
        L = bpy.data.lights.new(nm, 'SUN'); L.energy = en; L.angle = 0.4
        lo = bpy.data.objects.new(nm, L); scene.collection.objects.link(lo)
        lo.rotation_euler = rot
    scene.render.engine = 'CYCLES'; scene.cycles.samples = 10; scene.cycles.device = 'CPU'
    scene.render.resolution_x = scene.render.resolution_y = 640
    for entry in sets:
        tag = entry['tag']
        params = {b: entry['params'][b] for b in BONES if b in entry['params']}
        path = f'/home/user/work/export/carry_{tag}.glb'
        glb, bc, n = patch(params, path)
        rep = numpy_report(glb, bc)
        print(f'== {tag}: patched {n} keys')
        for clip, r in rep.items():
            print(f'   [numpy {clip:6}] align {r["align_deg"]:5.1f}  grip_y {r["grip_y"]}  mean {r["grip_mean"]}')
        render_set(path, tag)
