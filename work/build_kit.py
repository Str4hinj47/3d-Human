#!/usr/bin/env python3
"""Dress the rig: cut real garments out of the body surface, so they deform with it.

The point of extracting from the body mesh (rather than parenting primitives to bones) is
that the kit then follows every joint exactly, with the same weights, and can never
intersect the skin at the shoulder or knee. Each garment is a copy of the body faces in a
region, solidified outwards, skinned by the copy of the vertex groups it inherited.

Also applies Neymar's build: the asset is a generic 1.705 m male; he is 1.75 m and much
slimmer through the chest and hips, so the whole character is scaled 1.028 in Z and 0.94
in X/Y, which reads as a leaner athlete at the right height without editing 40k vertices.

Run beside a baked .blend:
  LD_LIBRARY_PATH=/tmp/bpystubs python work/build_kit.py --in a.blend --out b.blend
"""
import argparse
from pathlib import Path

import bpy
from mathutils import Vector

BODY = 'GEO-body_male_realistic'
ARM = 'Human_Rig'


def mat(name, rgb, rough=0.55, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*rgb, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    return m


def dominant_groups(body):
    names = [g.name for g in body.vertex_groups]
    dom = {}
    for v in body.data.vertices:
        best, bw = -1, 0.0
        for g in v.groups:
            if g.weight > bw:
                best, bw = g.group, g.weight
        dom[v.index] = names[best] if best >= 0 else ''
    return dom


def make_garment(body, name, pred, thickness, offset=0.0, smooth_iter=4, inflate=0.012, cuts=()):
    """Copy the faces of `body` whose vertices satisfy pred into a new solid object."""
    import bmesh
    me = body.data.copy()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.matrix_world = body.matrix_world.copy()
    for g in body.vertex_groups:
        ob.vertex_groups.new(name=g.name) if g.name not in ob.vertex_groups else None
    for m in body.modifiers:
        if m.type == 'ARMATURE':
            nm = ob.modifiers.new('Armature', 'ARMATURE')
            nm.object = m.object
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    kill = [f for f in bm.faces if not all(pred(me, v.index, v.co) for v in f.verts)]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    # trim the hem/cuff with real planes: a weight-based boundary is a zig-zag of
    # triangles that reads as a scalloped edge no matter how much you smooth it
    for z, clear_outer in cuts:
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=(0, 0, z),
                               plane_no=(0, 0, 1), clear_outer=clear_outer,
                               clear_inner=not clear_outer)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    # push the shell off the skin along its own normals: without this the body surface
    # renders *through* the kit (the copy sits exactly on the skin, z-fighting everywhere,
    # and only the seams show). Solidify then gives the cloth thickness on both sides.
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * inflate
    bm.to_mesh(me)
    bm.free()
    if len(me.polygons) == 0:
        bpy.data.objects.remove(ob, do_unlink=True)
        raise SystemExit(f'garment {name}: no faces matched')
    sol = ob.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = thickness
    sol.offset = offset
    sol.use_even_offset = False
    sub = ob.modifiers.new('Smooth', 'SMOOTH') if smooth_iter else None
    if sub:
        sub.iterations = smooth_iter
        sub.factor = 0.45
    for p in me.polygons:
        p.use_smooth = True
    bpy.context.view_layer.objects.active = ob
    return ob


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', default='work/outputs/neymar_subject.blend')
    ap.add_argument('--out', default='work/outputs/neymar_kit.blend')
    ap.add_argument('--height', type=float, default=1.75)
    ap.add_argument('--slim', type=float, default=0.94)
    a = ap.parse_args()

    bpy.ops.wm.open_mainfile(filepath=a.inp)
    body = bpy.data.objects[BODY]
    arm = bpy.data.objects[ARM]
    dom = dominant_groups(body)
    mw = body.matrix_world
    head = {b.name: (arm.matrix_world @ b.head_local) for b in arm.data.bones}
    tail = {b.name: (arm.matrix_world @ b.tail_local) for b in arm.data.bones}

    def wco(co):
        return mw @ co

    EXCLUDE_HEAD = {'head', 'neck', 'eye.L', 'eye.R'}
    ARM_DISTAL = {'forearm.L', 'forearm.R', 'hand.L', 'hand.R'}
    FINGERS = {n for n in [g.name for g in body.vertex_groups] if any(
        n.startswith(k) for k in ('thumb', 'index', 'middle', 'ring', 'pinky'))}

    def jersey(me, i, co):
        """A closed shirt: hem at the hips, collar at the neck, sleeves to mid upper arm.

        Cutting on the dominant bone group alone leaves ragged holes wherever two bones
        share vertices (the middle of the back, the top of the shoulder), so the region is
        defined by a height band plus an exclusion list instead.
        """
        p = wco(co)
        if not (0.935 <= p.z <= 1.385):
            return False
        if p.z > 1.335 and (p.x ** 2 + p.y ** 2) ** 0.5 < 0.075:
            return False          # keep the neck out of the shirt: that is the collar
        d = dom[i]
        if d in EXCLUDE_HEAD or d in ARM_DISTAL or d in FINGERS:
            return False
        if d in ('clavicle.L', 'clavicle.R'):
            return True          # the clavicle owns most of the upper chest: excluding it
                                 # tears a hole straight down the middle of the shirt
        if d in ('upper_arm.L', 'upper_arm.R'):
            side = 'L' if d.endswith('.L') else 'R'
            sh = head['upper_arm.' + side]
            axis = (tail['upper_arm.' + side] - sh).normalized()
            return (p - sh).dot(axis) < 0.115      # a short sleeve, cut square to the arm
        return True

    def shorts(me, i, co):
        p = wco(co)
        if not (0.545 <= p.z <= 0.955):
            return False
        d = dom[i]
        if d in EXCLUDE_HEAD or d in ARM_DISTAL or d in FINGERS:
            return False
        if d in ('thigh.L', 'thigh.R'):
            side = 'L' if d.endswith('.L') else 'R'
            return (p - head['thigh.' + side]).length < 0.215
        if d in ('shin.L', 'shin.R', 'foot.L', 'foot.R', 'toe.L', 'toe.R'):
            return False
        return True

    def socks(me, i, co):
        p = wco(co)
        if not (0.075 <= p.z <= 0.455):
            return False
        return dom[i] in ('shin.L', 'shin.R') or (dom[i] in ('foot.L', 'foot.R') and p.z > 0.14)

    def boots(me, i, co):
        p = wco(co)
        if p.z > 0.145:
            return False
        return dom[i] in ('foot.L', 'foot.R', 'toe.L', 'toe.R')

    navy = mat('MAT_Jersey_Navy', (0.030, 0.055, 0.150), 0.55)
    navy2 = mat('MAT_Shorts_Navy', (0.045, 0.075, 0.190), 0.60)
    white = mat('MAT_Trim_White', (0.80, 0.80, 0.82), 0.45)
    sockm = mat('MAT_Sock_Navy', (0.035, 0.060, 0.165), 0.70)
    bootm = mat('MAT_Boot_Neon', (0.55, 0.95, 0.10), 0.35)
    sole = mat('MAT_Boot_Sole', (0.02, 0.02, 0.02), 0.65)

    made = {}
    for name, pred, th, mats in (
            ('KIT_Jersey', jersey, 0.010, [navy]),
            ('KIT_Shorts', shorts, 0.012, [navy2]),
            ('KIT_Socks', socks, 0.008, [sockm, white]),
            ('KIT_Boots', boots, 0.014, [bootm, sole])):
        ob = make_garment(body, name, pred, th,
                          inflate={'KIT_Jersey': 0.030, 'KIT_Shorts': 0.026,
                                   'KIT_Socks': 0.016, 'KIT_Boots': 0.022}[name],
                          cuts={'KIT_Jersey': ((0.935, False), (1.386, True)),
                                'KIT_Shorts': ((0.545, False), (0.955, True)),
                                'KIT_Socks': ((0.078, False), (0.452, True)),
                                'KIT_Boots': ((0.142, True),)}[name])
        # the copied mesh inherits the body's MAT_Skin slot, so every face would keep
        # rendering as bare skin; wipe it before adding the cloth materials
        ob.data.materials.clear()
        for m in mats:
            ob.data.materials.append(m)
        # second slot = trim: sock cuff at the top, boot sole at the bottom
        if name == 'KIT_Socks':
            for p in ob.data.polygons:
                z = (ob.matrix_world @ Vector(p.center)).z
                p.material_index = 1 if z > 0.437 else 0
        elif name == 'KIT_Boots':
            for p in ob.data.polygons:
                z = (ob.matrix_world @ Vector(p.center)).z
                p.material_index = 1 if z < 0.022 else 0
        made[name] = ob
        print(f'{name}: {len(ob.data.polygons)} faces')

    # ---- build: 1.75 m and leaner -------------------------------------------
    bb = [body.matrix_world @ Vector(c) for c in body.bound_box]
    h = max(v.z for v in bb) - min(v.z for v in bb)
    sz = a.height / h
    print(f'body height {h:.3f} m -> scale z {sz:.4f}, xy {a.slim:.2f}')
    for ob in [arm, body] + list(made.values()):
        ob.scale = (a.slim, a.slim, sz)
    bpy.context.view_layer.update()
    # eyes follow the body
    for nm in ('GEO-body_male_realistic.eye.L', 'GEO-body_male_realistic.eye.R'):
        if nm in bpy.data.objects:
            bpy.data.objects[nm].scale = (a.slim, a.slim, sz)

    bpy.ops.wm.save_as_mainfile(filepath=a.out)
    print('WROTE', a.out)


if __name__ == '__main__':
    main()
