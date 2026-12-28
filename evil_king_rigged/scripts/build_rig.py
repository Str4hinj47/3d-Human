"""Build a full game-ready humanoid rig for the Meshy Armored King.

Run INSIDE Blender (bpy), e.g. via the blender shim:
  blender --background --python build_rig.py -- master
  blender --background --python build_rig.py -- game
  blender --background --python build_rig.py -- master --pose-test

- master: original high-poly mesh (194k tris), exports .blend
- game:   decimated mesh (~65-70k tris), exports .blend + .glb + .fbx

Rest pose = mesh pose (A-pose-ish arms). Feet grounded at Z=0, facing -Y, +X = character LEFT.
Skinning: compact distance-to-bone-segment weights + anatomical zone boosts +
mesh-graph Laplacian smoothing + top-4 influence limiting (game/glTF safe).
"""
import bpy
import json
import math
import os
import sys
from mathutils import Matrix, Vector

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RAW_FBX = os.path.join(
    HERE,
    "raw/Meshy_AI_Armored_King_20261228_image-to-3d-texture_fbx/"
    "Meshy_AI_Armored_King_20261228_image-to-3d-texture.fbx",
)
OUTDIR = os.path.join(HERE, "output")
GROUND_OFFSET = 0.951481  # bbox_min.z was -0.951481 -> lift feet to Z=0

# ---------------------------------------------------------------- skeleton
# name, head (x,y,z), tail, parent, radius(m), connect_to_parent
# Character faces -Y. +X = character's left.
BONES = [
    ("pelvis",      (0.000, 0.000, 0.990), (0.000, 0.000, 1.100), None,        0.240, False),
    ("spine",       (0.000, 0.000, 1.100), (0.000, 0.000, 1.260), "pelvis",    0.235, True),
    ("chest",       (0.000, 0.000, 1.260), (0.000, 0.002, 1.450), "spine",     0.265, True),
    ("neck",        (0.000, 0.002, 1.450), (0.000, 0.008, 1.610), "chest",     0.160, True),
    ("head",        (0.000, 0.008, 1.610), (0.000, -0.010, 1.860), "neck",     0.195, True),
    # left (+X)
    ("clavicle.L",  (0.055, 0.000, 1.460), (0.210, 0.000, 1.425), "chest",     0.135, False),
    ("upperarm.L",  (0.210, 0.000, 1.425), (0.455, -0.010, 1.185), "clavicle.L", 0.175, True),
    ("forearm.L",   (0.455, -0.010, 1.185), (0.550, -0.075, 1.025), "upperarm.L", 0.135, True),
    ("hand.L",      (0.550, -0.075, 1.025), (0.615, -0.095, 0.990), "forearm.L", 0.110, True),
    ("thigh.L",     (0.105, 0.000, 0.990), (0.150, -0.005, 0.520), "pelvis",   0.200, False),
    ("shin.L",      (0.150, -0.005, 0.520), (0.175, 0.020, 0.145), "thigh.L", 0.155, True),
    ("foot.L",      (0.175, 0.020, 0.145), (0.185, -0.130, 0.055), "shin.L",   0.120, True),
    ("toe.L",       (0.185, -0.130, 0.055), (0.190, -0.195, 0.032), "foot.L",  0.090, True),
    # right (-X, mirrored)
    ("clavicle.R",  (-0.055, 0.000, 1.460), (-0.210, 0.000, 1.425), "chest",   0.135, False),
    ("upperarm.R",  (-0.210, 0.000, 1.425), (-0.455, -0.010, 1.185), "clavicle.R", 0.175, True),
    ("forearm.R",   (-0.455, -0.010, 1.185), (-0.550, -0.075, 1.025), "upperarm.R", 0.135, True),
    ("hand.R",      (-0.550, -0.075, 1.025), (-0.615, -0.095, 0.990), "forearm.R", 0.110, True),
    ("thigh.R",     (-0.105, 0.000, 0.990), (-0.150, -0.005, 0.520), "pelvis",  0.200, False),
    ("shin.R",      (-0.150, -0.005, 0.520), (-0.175, 0.020, 0.145), "thigh.R", 0.155, True),
    ("foot.R",      (-0.175, 0.020, 0.145), (-0.185, -0.130, 0.055), "shin.R",  0.120, True),
    ("toe.R",       (-0.185, -0.130, 0.055), (-0.190, -0.195, 0.032), "foot.R", 0.090, True),
]
BONE_IDX = {b[0]: i for i, b in enumerate(BONES)}


def load_mesh(decimate_ratio=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=RAW_FBX)
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert len(mesh_objs) == 1, mesh_objs
    obj = mesh_objs[0]
    obj.name = "EvilKing"
    if obj.data:
        obj.data.name = "EvilKingMesh"
    # Ground the character: bake verts so feet rest at Z=0, origin at ground centre.
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for v in obj.data.vertices:
        v.co.z += GROUND_OFFSET
    obj.data.update()
    if decimate_ratio:
        mod = obj.modifiers.new("GameDecimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = decimate_ratio
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
        print(f"[decimate] applied ratio={decimate_ratio}")
    return obj


def build_armature():
    arm_data = bpy.data.armatures.new("EvilKingArmature")
    arm_obj = bpy.data.objects.new("EvilKing_Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = {}
    for name, head, tail, parent, _r, _c in BONES:
        eb = arm_data.edit_bones.new(name)
        eb.head = head
        eb.tail = tail
        ebones[name] = eb
    for name, head, tail, parent, _r, connect in BONES:
        eb = ebones[name]
        if parent:
            eb.parent = ebones[parent]
            eb.use_connect = bool(connect)
        # Coherent roll: bone Y along bone, Z ~ world forward (-Y) unless bone
        # points forward (foot/toe) where Z ~ world up. Local X flexion axis sideways.
        d = (Vector(tail) - Vector(head)).normalized()
        pref = Vector((0, 0, 1)) if name.startswith(("foot", "toe")) else Vector((0, -1, 0))
        z_axis = pref - d * pref.dot(d)
        if z_axis.length < 1e-4:
            z_axis = Vector((0, 0, 1)) - d * d.z
        z_axis.normalize()
        x_axis = d.cross(z_axis).normalized()
        z_axis = x_axis.cross(d).normalized()
        m = Matrix.Identity(4)
        m.col[0][:3] = x_axis
        m.col[1][:3] = d
        m.col[2][:3] = z_axis
        m.col[3][:3] = Vector(head)
        eb.matrix = m
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


# ---------------------------------------------------------------- skinning
def segment_distances(P, A, B):
    """P: Nx3, A/B: 3 -> (dist N, t N)"""
    AB = B - A
    denom = float(AB @ AB) or 1e-12
    t = np.clip(((P - A) @ AB) / denom, 0.0, 1.0)
    proj = A + t[:, None] * AB
    d = np.linalg.norm(P - proj, axis=1)
    return d, t


def compute_weights(obj):
    from scipy import sparse

    mesh = obj.data
    n = len(mesh.vertices)
    P = np.empty(n * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", P)
    P = P.reshape(-1, 3)
    nb = len(BONES)
    W = np.zeros((n, nb), dtype=np.float64)
    D = np.zeros((n, nb), dtype=np.float64)
    for i, (name, head, tail, _p, radius, _c) in enumerate(BONES):
        d, _t = segment_distances(P, np.array(head), np.array(tail))
        D[:, i] = d
        q = np.clip(1.0 - (d / radius) ** 2, 0.0, None)
        W[:, i] = q ** 1.5
    # sharpen dominance a little
    W = W ** 1.4

    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ax = np.abs(x)

    def boost(mask, bone, factor):
        W[mask, BONE_IDX[bone]] *= factor

    def damp(mask, bone, factor):
        W[mask, BONE_IDX[bone]] *= factor

    # --- head / crown / hair zone: z>1.56 near head axis -> head dominant
    radial = np.sqrt(x ** 2 + y ** 2)
    m = (z > 1.56) & (radial < 0.20)
    boost(m, "head", 7.0)
    damp(m, "neck", 0.35)
    damp(m, "chest", 0.15)
    # --- beard: front-centre below chin. Upper beard = head, tip blends to neck/chest
    beard = (y < -0.055) & (ax < 0.115) & (z > 1.40) & (z < 1.60)
    g = np.clip((z - 1.40) / 0.15, 0.0, 1.0)  # 0 at tip, 1 at chin
    W[beard, BONE_IDX["head"]] *= (1.0 + 9.0 * g[beard])
    W[beard, BONE_IDX["chest"]] *= (1.0 - 0.8 * g[beard])
    # --- neck/collar ring: keep neck, kill head a touch below jaw line at back/sides
    m = (z > 1.44) & (z < 1.58) & (radial < 0.17) & (y > -0.05)
    boost(m, "neck", 2.0)
    # --- axial spine bands: give pelvis/spine/chest/neck their anatomical height bands
    # (pure segment distance otherwise leaves spine & neck with no dominant verts)
    torso_core = (ax < 0.205) & (radial < 0.26)
    m = torso_core & (z >= 1.08) & (z <= 1.27)
    boost(m, "spine", 2.4)
    damp(m, "pelvis", 0.75)
    damp(m, "chest", 0.65)
    m = torso_core & (z > 1.27) & (z <= 1.47)
    boost(m, "chest", 1.9)
    damp(m, "spine", 0.6)
    m = torso_core & (z >= 0.90) & (z < 1.08)
    boost(m, "pelvis", 1.7)
    # neck band (sides/back of neck + collar; front beard handled by beard zone below)
    m = (ax < 0.175) & (z >= 1.46) & (z <= 1.60) & (y > -0.055)
    boost(m, "neck", 2.6)
    damp(m, "head", 0.55)
    damp(m, "chest", 0.6)
    # --- torso centre must not inherit arm weights (armpit bleed)
    m = (ax < 0.19) & (z > 1.26) & (z < 1.58)
    for b in ("upperarm.L", "upperarm.R", "forearm.L", "forearm.R", "hand.L", "hand.R"):
        damp(m, b, 0.22)
    # --- pauldrons: outer plates follow upperarm; inner spike follows clavicle
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        outer = (x * sgn > 0.20) & (z > 1.34) & (z < 1.62) & (D[:, BONE_IDX[f"upperarm.{side}"]] < 0.22)
        boost(outer, f"upperarm.{side}", 2.6)
        boost(outer, f"clavicle.{side}", 1.6)
        spike = (x * sgn > 0.12) & (x * sgn < 0.23) & (z > 1.50) & (z < 1.66) & (np.abs(y) < 0.10)
        boost(spike, f"clavicle.{side}", 3.0)
        damp(spike, f"upperarm.{side}", 0.45)
        damp(spike, "head", 0.25)
        damp(spike, "neck", 0.4)
    # --- pelvis centre / crotch must not inherit thigh weights
    m = (ax < 0.085) & (z > 0.80) & (z < 1.12)
    damp(m, "thigh.L", 0.30)
    damp(m, "thigh.R", 0.30)
    # --- fauld skirt plates (hanging outside thighs): upper = pelvis/spine,
    #     lower-front plates blend toward thigh so stride doesn't clip them rigidly
    radial_xz = np.sqrt(x ** 2 + y ** 2)
    fauld = (z > 0.74) & (z < 1.08) & (radial_xz > 0.155)
    lowfront = fauld & (z < 0.92) & (y < -0.03)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sm = lowfront & (x * sgn > 0.02)
        boost(sm, f"thigh.{side}", 2.2)
        damp(sm, "pelvis", 0.55)
    boost(fauld & (z > 0.96), "pelvis", 1.8)
    # --- feet: keep toe influence on toe cap only (boost toe near its segment tip area)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        m = (x * sgn > 0.10) & (z < 0.16) & (y < -0.10)
        boost(m, f"toe.{side}", 2.0)

    # zero-weight fallback: nearest bone segment
    s = W.sum(axis=1)
    zero = s <= 1e-9
    if zero.any():
        nearest = np.argmin(D[zero], axis=1)
        W[zero, nearest] = 1.0
        print(f"[weights] fallback nearest-bone verts: {int(zero.sum())}")

    # --- mesh-graph Laplacian smoothing (keeps transitions organic, fixes knife edges)
    edges = np.empty(len(mesh.edges) * 2, dtype=np.int64)
    mesh.edges.foreach_get("vertices", edges)
    edges = edges.reshape(-1, 2)
    rows = np.concatenate([edges[:, 0], edges[:, 1]])
    cols = np.concatenate([edges[:, 1], edges[:, 0]])
    A = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    deg = np.asarray(A.sum(axis=1)).ravel()
    deg[deg == 0] = 1.0
    # row-normalised adjacency
    A = sparse.diags(1.0 / deg) @ A
    W = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-12)
    for _ in range(5):
        W = 0.62 * W + 0.38 * (A @ W)
        W = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-12)

    # --- limit to top-4 influences (glTF / most engines), renormalise
    if nb > 4:
        idx = np.argpartition(-W, 4, axis=1)[:, :4]
        W4 = np.zeros_like(W)
        np.put_along_axis(W4, idx, np.take_along_axis(W, idx, axis=1), axis=1)
        W = W4
    W = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-12)
    return W


def apply_weights(obj, arm_obj, W):
    mesh = obj.data
    # clear any existing groups
    for g in list(obj.vertex_groups):
        obj.vertex_groups.remove(g)
    groups = [obj.vertex_groups.new(name=b[0]) for b in BONES]
    has_any = np.zeros(len(mesh.vertices), dtype=bool)
    for bi, grp in enumerate(groups):
        wcol = W[:, bi]
        idx = np.where(wcol > 0.003)[0]
        has_any[idx] = True
        add = grp.add
        for vi in idx:
            add([int(vi)], float(wcol[vi]), "REPLACE")
    # safety: every vertex must belong to at least one group (threshold may drop tiny weights)
    missing = np.where(~has_any)[0]
    if len(missing):
        print(f"[weights] verts with no group after threshold: {len(missing)} -> nearest bone fallback")
        # nearest by bone segment distance recomputed quickly on the subset
        P = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
        mesh.vertices.foreach_get("co", P)
        P = P.reshape(-1, 3)[missing]
        best = np.zeros(len(missing), dtype=np.int64)
        bestd = np.full(len(missing), 1e9)
        for bi, (_n, head, tail, _p, _r, _c) in enumerate(BONES):
            d, _t = segment_distances(P, np.array(head), np.array(tail))
            upd = d < bestd
            bestd[upd] = d[upd]
            best[upd] = bi
        for k, vi in enumerate(missing):
            groups[int(best[k])].add([int(vi)], 1.0, "REPLACE")
    # armature modifier + parenting
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True
    obj.parent = arm_obj


def stats(W):
    counts = (W > 0.003).sum(axis=1)
    print(f"[weights] verts={len(W)} avg influences={counts.mean():.2f} max={counts.max()}")
    for i, b in enumerate(BONES):
        assigned = int((W[:, i] > 0.5).sum())
        anys = int((W[:, i] > 0.003).sum())
        print(f"  {b[0]:12s} dominant={assigned:7d}  any={anys:7d}")


def save_and_export(obj, arm_obj, mode):
    os.makedirs(OUTDIR, exist_ok=True)
    # select only king + armature for export sanity
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    if mode == "master":
        path = os.path.join(OUTDIR, "EvilKing_Rigged_Master.blend")
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=path)
        print("[save]", path, os.path.getsize(path))
        return [path]

    outs = []
    blend_path = os.path.join(OUTDIR, "EvilKing_Game.blend")
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    outs.append(blend_path)

    glb_path = os.path.join(OUTDIR, "EvilKing_Game.glb")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        export_apply=True,
        export_yup=True,
        export_skins=True,
        export_all_influences=False,
        export_animations=False,
        export_cameras=False,
        export_lights=False,
    )
    outs.append(glb_path)

    fbx_path = os.path.join(OUTDIR, "EvilKing_Game.fbx")
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=False,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Y",
        axis_up="Z",
        bake_space_transform=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_subsurf=False,
        use_armature_deform_only=True,
        armature_nodetype="NULL",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="COPY",
        embed_textures=True,
    )
    outs.append(fbx_path)
    for p in outs:
        print("[save]", p, os.path.getsize(p) if os.path.exists(p) else "MISSING")
    return outs


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = argv[0] if argv else "master"
    assert mode in ("master", "game"), mode
    ratio = 0.36 if mode == "game" else None

    obj = load_mesh(decimate_ratio=ratio)
    arm_obj = build_armature()
    W = compute_weights(obj)
    stats(W)
    apply_weights(obj, arm_obj, W)

    # rest pose is the mesh pose; make sure no pose offsets sneak in
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)

    save_and_export(obj, arm_obj, mode)
    print("[done]", mode)


if __name__ == "__main__":
    main()
