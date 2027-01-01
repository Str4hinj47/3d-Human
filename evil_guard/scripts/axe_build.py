"""Stage 1: build the poleaxe into the shipped armature.

Placement is solved in the fist's own grip frame, then pushed through
rest @ posed^-1 so that after skinning (jointMatrix * invBind * P) the axe lands
exactly where it was drawn at frame 1 of the carry pose - the difference between a
weapon that is held and a weapon that floats.
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, '/home/user/work')
from axe_design import build as build_axe

CARRY = '/home/user/work/export/carry_v2.glb'
OUT_BLEND = '/home/user/work/axe_stage1.blend'
probe = json.load(open('/home/user/work/export/grip_probe.json'))
GRIP_L = np.append(np.array(probe['grip_local']), 1.0)
AXIS_L = np.array(probe['axis_local'])


def frame_for(arm, pb):
    """Axe frame in Blender world space from the posed hand bone."""
    W1 = arm.matrix_world @ pb.matrix
    g = W1 @ Vector(GRIP_L[:3])
    z = (W1.to_3x3() @ Vector(AXIS_L)).normalized()
    r0 = Vector((-0.92, -0.39, 0.0)).normalized()        # outward + forward: edge cant
    x = (r0 - r0.dot(z) * z).normalized()
    y = z.cross(x).normalized()
    M = Matrix(((x.x, y.x, z.x, g.x),
                (x.y, y.y, z.y, g.y),
                (x.z, y.z, z.z, g.z),
                (0, 0, 0, 1)))
    return g, z, M, W1


def make_object(Mframe, name='EvilGuard_Axe'):
    for old in list(bpy.data.objects):
        if old.name.startswith(name):
            bpy.data.objects.remove(old, do_unlink=True)
    for old in list(bpy.data.meshes):
        if old.name.startswith(name):
            bpy.data.meshes.remove(old)
    P = build_axe()
    v, f, uv, mat, tags, wear = P.merge()
    # into the world at frame 1 of the carry pose; bind_and_place then pre-compensates
    homo = np.hstack([v, np.ones((len(v), 1))])
    v = (np.array(Mframe) @ homo.T).T[:, :3]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(q) for q in v], [], [tuple(pp) for pp in f])
    me.update()
    uvl = me.uv_layers.new(name='UVMap')
    vi = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get('vertex_index', vi)
    uvl.data.foreach_set('uv', np.asarray(uv, dtype=np.float32)[vi].ravel())
    # per-vertex scalars the shaders read: 0 = forged scale / grind shadow,
    # 1 = polished working edge. Kept as mesh attributes so the bake and the
    # live shader see the same thing.
    wear = np.nan_to_num(np.asarray(wear, dtype=float), nan=0.0, posinf=1.0, neginf=0.0)
    wear = np.clip(wear, 0.0, 1.0)
    lay = me.attributes.new('wear', 'FLOAT', 'POINT')
    for i, val in enumerate(wear):
        lay.data[i].value = float(val)
    print('   wear attribute: min %.3f max %.3f mean %.3f' % (wear.min(), wear.max(), wear.mean()))
    me.materials.clear()
    for nm in ('Axe_Steel', 'Axe_Iron', 'Axe_Wood'):
        me.materials.append(bpy.data.materials.get(nm) or bpy.data.materials.new(nm))
    # `mat` is per vertex; faces need the material of their first vertex
    fi = np.empty(len(me.polygons), dtype=np.int32)
    first = np.asarray([tuple(pl.vertices)[0] for pl in me.polygons], dtype=np.int64)
    mface = np.asarray(mat, dtype=np.int32)[first]
    for pl, m in zip(me.polygons, mface):
        pl.material_index = int(m)
    print('   material slots', [m.name for m in me.materials], 'faces per slot',
          np.bincount(mface, minlength=3).tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, mat, tags, v


SMOOTH_PARTS = {'haft', 'socket', 'ferrule', 'spike', 'beak', 'langet', 'rivet'}


def shade(ob, tags):
    """Tubes smooth, the blade flat: averaging normals across the blade's edge band is
    what made it render as a leaf with veins."""
    vert_tag = np.array(tags, dtype=object)
    for pl in ob.data.polygons:
        pl.use_smooth = bool(vert_tag[pl.vertices[0]]) if False else (vert_tag[pl.vertices[0]] in SMOOTH_PARTS)
    ob.data.update()


def bind_and_place(ob, arm, W0, W1):
    M = W0 @ W1.inverted()          # undo the carry pose: skinning re-applies it
    n = len(ob.data.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    ob.data.vertices.foreach_get('co', co)
    co = co.reshape(n, 3)
    homo = np.hstack([co, np.ones((n, 1))])
    out = (np.array(M) @ homo.T).T[:, :3]
    for i, p in enumerate(out):
        ob.data.vertices[i].co = Vector(p)
    ob.matrix_world = Matrix.Identity(4)
    vg = ob.vertex_groups.new(name='hand.R')
    vg.add(list(range(n)), 1.0, 'REPLACE')
    mod = ob.modifiers.new('Armature', 'ARMATURE')
    mod.object = arm
    me = ob.data
    return out


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=CARRY)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    act = next(a for a in bpy.data.actions if a.name.split('.')[0] == 'Idle')
    arm.animation_data.action = act
    try:
        arm.animation_data.action_slot = act.slots[0]
    except Exception:
        pass
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    pb = arm.pose.bones['hand.R']
    W0 = arm.matrix_world @ arm.data.bones['hand.R'].matrix_local
    W1 = arm.matrix_world @ pb.matrix
    g, z, Mframe, _ = frame_for(arm, pb)
    print('grip world', np.round(np.array(g), 3).tolist(), 'shaft axis', np.round(np.array(z), 3).tolist())
    ob, mat, tags, v = make_object(Mframe)
    placed = bind_and_place(ob, arm, W0, W1)
    shade(ob, tags)
    print('axe verts', len(placed), 'placed world bounds')
    print('   min', np.round(placed.min(0), 3).tolist())
    print('   max', np.round(placed.max(0), 3).tolist())
    # the mesh data is pre-compensated, so the real test is the evaluated result
    deps = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    W = np.array(ev.matrix_world)
    me_eval = ev.to_mesh()
    pts = np.array([np.array(W @ Vector((*vv.co, 1.0)))[:3] for vv in me_eval.vertices])
    print('   evaluated world bounds min', np.round(pts.min(0), 3).tolist())
    print('   evaluated world bounds max', np.round(pts.max(0), 3).tolist())
    print('   lowest point z', round(float(pts[:, 2].min()), 4))
    want = np.asarray(v)[:, :3]      # already in world after make_object
    dev = np.abs(pts - want).max()
    print('   max deviation from the intended carry-pose frame: %.5f m' % dev)
    ev.to_mesh_clear()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print('saved', OUT_BLEND)
