import bpy
import bmesh
import math
import mathutils
import os

BASE_BLEND = 'assets/human_male_rigged.blend'
TEX_DIR = os.path.abspath('assets/textures/medieval/peasant')
OUT_DIR = os.path.abspath('assets/wardrobe')
os.makedirs(OUT_DIR, exist_ok=True)


def load_base():
    bpy.ops.wm.open_mainfile(filepath=BASE_BLEND)
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    body = [o for o in bpy.data.objects if o.name == 'GEO-body_male_realistic'][0]
    return arm, body


def make_pbr_mat(name, prefix, uv_scale=1.0, metallic=0.0, normal_strength=0.55, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Metallic'].default_value = metallic
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    uv = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(uv.outputs['UV'], mp.inputs['Vector'])

    alb = nt.nodes.new('ShaderNodeTexImage')
    alb.image = bpy.data.images.load(os.path.join(TEX_DIR, f'{prefix}_albedo.png'))
    alb.image.colorspace_settings.name = 'sRGB'
    nt.links.new(mp.outputs['Vector'], alb.inputs['Vector'])
    nt.links.new(alb.outputs['Color'], bsdf.inputs['Base Color'])

    rgh = nt.nodes.new('ShaderNodeTexImage')
    rgh.image = bpy.data.images.load(os.path.join(TEX_DIR, f'{prefix}_roughness.png'))
    rgh.image.colorspace_settings.name = 'Non-Color'
    nt.links.new(mp.outputs['Vector'], rgh.inputs['Vector'])
    nt.links.new(rgh.outputs['Color'], bsdf.inputs['Roughness'])

    nrm_tex = nt.nodes.new('ShaderNodeTexImage')
    nrm_tex.image = bpy.data.images.load(os.path.join(TEX_DIR, f'{prefix}_normal.png'))
    nrm_tex.image.colorspace_settings.name = 'Non-Color'
    nt.links.new(mp.outputs['Vector'], nrm_tex.inputs['Vector'])
    nrm_node = nt.nodes.new('ShaderNodeNormalMap')
    nrm_node.inputs['Strength'].default_value = normal_strength
    nt.links.new(nrm_tex.outputs['Color'], nrm_node.inputs['Color'])
    nt.links.new(nrm_node.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_solid_mat(name, rgba, metallic=0.0, roughness=0.72):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = rgba
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    return mat


def set_smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True


def recalc_normals(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def assign_box_uvs(obj, scale=2.2):
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name='UVMap')
    uv_layer = mesh.uv_layers.active
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            uv_layer.data[li].uv = (u, v)


def duplicate_region(body, name, keep_face_fn, offset_fn, smooth_iters=14, smooth_factor=0.45, solidify=0.0038):
    dup = body.copy()
    dup.data = body.data.copy()
    dup.name = name
    bpy.context.scene.collection.objects.link(dup)

    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bm.faces.ensure_lookup_table()
    to_del = [f for f in bm.faces if not keep_face_fn(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=to_del, context='FACES')
    stray = [v for v in bm.verts if not v.link_faces]
    if stray:
        bmesh.ops.delete(bm, geom=stray, context='VERTS')
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()

    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * offset_fn(v.co)
    if smooth_iters > 0:
        inner = [v for v in bm.verts if not v.is_boundary]
        bmesh.ops.smooth_vert(bm, verts=inner, factor=smooth_factor, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        for _ in range(smooth_iters - 1):
            bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=smooth_factor * 0.7, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()

    if solidify > 0.0:
        mod = dup.modifiers.new('Solidify', 'SOLIDIFY')
        mod.thickness = solidify
        mod.offset = 1.0
        mod.use_rim = True
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier=mod.name)

    recalc_normals(dup)
    set_smooth(dup)
    return dup


def decimate_clean(obj, target_tris):
    cur = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if cur <= target_tris:
        return
    m = obj.modifiers.new('Dec', 'DECIMATE')
    m.ratio = max(0.12, target_tris / float(cur))
    m.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=m.name)


def add_tube_segment(bm, p0, p1, r0, r1=None, segs=10, mat_idx=0):
    if r1 is None:
        r1 = r0
    vec = p1 - p0
    L = vec.length
    if L < 1e-5:
        return
    existing = set(bm.faces)
    mid = (p0 + p1) * 0.5
    rot = mathutils.Vector((0, 0, 1)).rotation_difference(vec.normalized()).to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L, matrix=mathutils.Matrix.Translation(mid) @ rot)
    for f in bm.faces:
        if f not in existing:
            f.material_index = mat_idx


def add_sphere_mat(bm, center, radius, sx=1.0, sy=1.0, sz=1.0, mat_idx=0, segs=12, rings=8):
    existing = set(bm.faces)
    mat = mathutils.Matrix.Translation(center) @ mathutils.Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius, matrix=mat)
    for f in bm.faces:
        if f not in existing:
            f.material_index = mat_idx


def add_torus_mat(bm, center, major_r, minor_r, rot_euler=(0, 0, 0), maj_seg=18, min_seg=8, mat_idx=0):
    xf = mathutils.Matrix.Translation(center) @ mathutils.Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    rings = []
    for i in range(maj_seg):
        a = (2.0 * math.pi * i) / maj_seg
        ca, sa = math.cos(a), math.sin(a)
        row = []
        for j in range(min_seg):
            b = (2.0 * math.pi * j) / min_seg
            rr = major_r + minor_r * math.cos(b)
            row.append(bm.verts.new(xf @ mathutils.Vector((ca * rr, sa * rr, minor_r * math.sin(b)))))
        rings.append(row)
    for i in range(maj_seg):
        ni = (i + 1) % maj_seg
        for j in range(min_seg):
            nj = (j + 1) % min_seg
            f = bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
            f.material_index = mat_idx


def transfer_and_export(obj, body, arm, out_path, skirt_cfg=None):
    obj.vertex_groups.clear()
    for vg in body.vertex_groups:
        obj.vertex_groups.new(name=vg.name)
    dt = obj.modifiers.new('DataTransfer', 'DATA_TRANSFER')
    dt.object = body
    dt.use_vert_data = True
    dt.data_types_verts = {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.datalayout_transfer(modifier=dt.name)
    bpy.ops.object.modifier_apply(modifier=dt.name)

    if skirt_cfg is not None:
        import sys as _sys
        _sd = os.path.abspath('scripts')
        if _sd not in _sys.path:
            _sys.path.insert(0, _sd)
        from skirt_sim_helper import smooth_skirt_weights
        smooth_skirt_weights(obj, **skirt_cfg)

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)

    obj.parent = arm
    obj.matrix_parent_inverse = arm.matrix_world.inverted()
    am = obj.modifiers.new('Armature', 'ARMATURE')
    am.object = arm

    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        use_selection=True,
        export_format='GLB',
        export_yup=True,
        export_apply=False,
        export_skins=True,
        export_all_influences=False,
        export_animations=False,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
    )
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    kb = os.path.getsize(out_path) / 1024.0
    print(f"Exported {os.path.basename(out_path):22s}: {len(obj.data.vertices):6d} verts, {tris:6d} tris, {kb:7.1f} KB")
    bpy.data.objects.remove(obj, do_unlink=True)


def measure_ring(verts, z_lo, z_hi, n_ang=64):
    pts = [p for p in verts if z_lo <= p.z <= z_hi and abs(p.x) < 0.25]
    cy = sum(p.y for p in pts) / len(pts)
    radii = [0.0] * n_ang
    for p in pts:
        ang = math.atan2(p.y - cy, p.x)
        idx = int(((ang + math.pi) / (2.0 * math.pi)) * n_ang) % n_ang
        r = math.hypot(p.x, p.y - cy)
        if r > radii[idx]:
            radii[idx] = r
    for _ in range(5):
        nr = [0.0] * n_ang
        for i in range(n_ang):
            nr[i] = max(0.085, 0.25 * radii[(i - 1) % n_ang] + 0.50 * radii[i] + 0.25 * radii[(i + 1) % n_ang])
        radii = nr
    return cy, radii


def dist_along_forearm(c):
    s = 1.0 if c.x >= 0 else -1.0
    p0 = mathutils.Vector((s * 0.295, 0.002, 1.095))
    p1 = mathutils.Vector((s * 0.376, -0.063, 0.890))
    v = p1 - p0
    return (c - p0).dot(v) / v.length_squared


print("\n=== Building BESPOKE FROM-SCRATCH Medieval Peasant Outfit ===")
arm, body = load_base()

mat_linen   = make_pbr_mat('Mat_Peasant_Linen',   'oat_linen',    uv_scale=1.0, normal_strength=0.45)
mat_olive   = make_pbr_mat('Mat_Peasant_Olive',   'olive_jerkin', uv_scale=1.0, normal_strength=0.52)
mat_russet  = make_pbr_mat('Mat_Peasant_Russet',  'russet_wool',  uv_scale=1.0, normal_strength=0.52)
mat_hemp    = make_pbr_mat('Mat_Peasant_Hemp',    'hemp_rope',    uv_scale=1.0, normal_strength=0.72)
mat_rawhide = make_pbr_mat('Mat_Peasant_Rawhide', 'worn_rawhide', uv_scale=1.0, normal_strength=0.55)
mat_bone    = make_solid_mat('Mat_Peasant_Bone',  (0.84, 0.78, 0.65, 1.0), metallic=0.0, roughness=0.45)
mat_wood    = make_solid_mat('Mat_Peasant_Wood',  (0.38, 0.25, 0.14, 1.0), metallic=0.0, roughness=0.68)


# ---------------------------------------------------------------------------
# 1. PEASANT SHIRT — Homespun oatmeal linen tunic with laced V-neck & wrist-length rolled cuffs!
# ---------------------------------------------------------------------------
def keep_shirt(c):
    ax = abs(c.x)
    # High skin-tight standing collar at back & sides (open laced V-neck in front!)
    if 1.430 < c.z <= 1.456 and ax < 0.088 and c.y > -0.088:
        if c.y < -0.04 and ax < 0.036:
            return False  # clean open V-neck throat slit
        return True
    # FULL continuous trapezius, collarbone, torso & shoulders (connects collar seamlessly to shirt & sleeves!)
    if 0.948 <= c.z <= 1.438 and ax < 0.215:
        if c.z > 1.30 and c.y < -0.055:
            # Smooth V-neck placket tapering neatly into the front collar slit
            if c.z <= 1.385 and ax < 0.022 + (c.z - 1.30) * 0.26:
                return False
            if c.z > 1.385 and ax < 0.036:
                return False
        return True
    # Relaxed upper arm & shoulder cap + wrist-length forearm sleeves (right to start of hand!)
    if 1.075 <= c.z <= 1.402 and 0.16 <= ax <= 0.345:
        return True
    if ax > 0.22 and c.z < 1.135:
        return dist_along_forearm(c) <= 1.035
    return False

def offset_shirt(co):
    ax = abs(co.x)
    # Smoothly hug tight on the standing neckband (0.004) and blend cleanly into the shoulder yoke (0.013)
    if co.z > 1.390 and ax < 0.145:
        tz = max(0.0, min(1.0, (co.z - 1.390) / 0.048))
        tx = max(0.0, min(1.0, (0.145 - ax) / 0.060))
        t = tz * tx
        return 0.013 * (1.0 - t) + 0.004 * t
    if ax > 0.21:
        return 0.015  # relaxed billowy homespun linen sleeves
    if co.z < 1.06:
        return 0.014  # gently bloused waist above rope belt
    return 0.013

shirt = duplicate_region(body, 'peasant_shirt', keep_shirt, offset_shirt, smooth_iters=16, smooth_factor=0.48, solidify=0.0032)
decimate_clean(shirt, 20000)

shirt.data.materials.clear()
shirt.data.materials.append(mat_linen)    # slot 0 — unbleached oatmeal linen
shirt.data.materials.append(mat_hemp)     # slot 1 — hemp cord lacing
shirt.data.materials.append(mat_bone)     # slot 2 — tiny carved bone cuff buttons
shirt.data.materials.append(mat_rawhide)  # slot 3 — rawhide placket/hem trim

cy_sw, r_sw = measure_ring([v.co for v in body.data.vertices], 0.935, 0.975, 56)
bm = bmesh.new()
bm.from_mesh(shirt.data)
for f in bm.faces:
    f.material_index = 0

# Classic natural medieval A-line shirttail (free-hanging drape, NOT skin-tight & NOT a stiff barrel!)
body_all_vs = [v.co for v in body.data.vertices]
SKIRT_RINGS = 14
N_ANG = 56
skirt_grid = []
for ir in range(SKIRT_RINGS):
    t = ir / (SKIRT_RINGS - 1)
    z = 0.968 - t * 0.288
    cy_z, r_z = measure_ring(body_all_vs, z - 0.026, z + 0.026, N_ANG)
    ease = 0.026 + 0.040 * (t ** 1.15)  # natural free-hanging A-line peasant tunic drape!
    row = []
    for ia in range(N_ANG):
        ang = -math.pi + (2.0 * math.pi * ia) / N_ANG
        pleat = math.sin(ang * 9.0) * 0.007 * (t ** 1.15)
        r = r_z[ia] + ease + pleat
        row.append(bm.verts.new((math.cos(ang) * r, cy_z + math.sin(ang) * r, z)))
    skirt_grid.append(row)
for ir in range(SKIRT_RINGS - 1):
    for ia in range(N_ANG):
        jn = (ia + 1) % N_ANG
        # Side riding slits at bottom hem (authentic peasant tunic!)
        ang = -math.pi + (2.0 * math.pi * ia) / N_ANG
        if ir >= 9 and (abs(ang) < 0.07 or abs(abs(ang) - math.pi) < 0.07):
            continue
        f = bm.faces.new((skirt_grid[ir][ia], skirt_grid[ir + 1][ia], skirt_grid[ir + 1][jn], skirt_grid[ir][jn]))
        f.material_index = 3 if ir == SKIRT_RINGS - 2 else 0

# Sculpted smooth rolled linen wrist cuffs right at start of hands + tiny carved bone button!
for side in (1.0, -1.0):
    p0 = mathutils.Vector((side * 0.295, 0.002, 1.095))
    p1 = mathutils.Vector((side * 0.376, -0.063, 0.890))
    axis = (p1 - p0).normalized()
    sleeve_vs = [v.co.copy() for v in bm.verts if v.co.x * side > 0.28 and 0.95 <= dist_along_forearm(v.co) <= 1.05]
    if sleeve_vs:
        up_ref = mathutils.Vector((0, 0, 1))
        u_ax = axis.cross(up_ref).normalized()
        v_ax = axis.cross(u_ax).normalized()
        cw = p0 + (p1 - p0) * 1.000
        CSEGS = 28
        r_c = [0.0] * CSEGS
        for sv in sleeve_vs:
            d = sv - cw
            du, dv = d.dot(u_ax), d.dot(v_ax)
            idx = int(((math.atan2(dv, du) + math.pi) / (2.0 * math.pi)) * CSEGS) % CSEGS
            r = math.hypot(du, dv)
            if r > r_c[idx]:
                r_c[idx] = r
        for _ in range(4):
            r_c = [max(0.031, 0.25 * r_c[(i - 1) % CSEGS] + 0.50 * r_c[i] + 0.25 * r_c[(i + 1) % CSEGS]) for i in range(CSEGS)]
        prof = [(-0.016, -0.002), (-0.016, 0.0038), (0.014, 0.0038), (0.017, 0.0022), (0.017, -0.002)]
        rings = []
        for s_off, r_off in prof:
            rings.append([bm.verts.new(cw + axis * s_off + u_ax * (math.cos(-math.pi + 2 * math.pi * i / CSEGS) * (r_c[i] + r_off)) + v_ax * (math.sin(-math.pi + 2 * math.pi * i / CSEGS) * (r_c[i] + r_off))) for i in range(CSEGS)])
        for ri in range(len(rings)):
            rn = (ri + 1) % len(rings)
            for i in range(CSEGS):
                j = (i + 1) % CSEGS
                f = bm.faces.new((rings[ri][i], rings[ri][j], rings[rn][j], rings[rn][i]))
                f.material_index = 0
        best_v = max(rings[2], key=lambda v: v.co.x * side)
        od = best_v.co - cw
        od = (od - axis * od.dot(axis)).normalized()
        add_sphere_mat(bm, best_v.co + od * 0.0012, 0.0046, sx=0.75, sy=0.9, sz=0.9, mat_idx=2, segs=10, rings=6)

# Crisscrossing hemp lacing across the open V-neck placket!
lace_pts = []
for zk in [1.310, 1.335, 1.360, 1.382]:
    hw = 0.020 + (zk - 1.30) * 0.24
    sub = [v.co for v in bm.verts if abs(v.co.z - zk) < 0.016 and v.co.y < -0.06 and abs(v.co.x) < hw + 0.020]
    fy = min(p.y for p in sub) - 0.002 if sub else -0.105
    lace_pts.append((mathutils.Vector((-hw, fy, zk)), mathutils.Vector((+hw, fy, zk))))
for i in range(len(lace_pts) - 1):
    add_tube_segment(bm, lace_pts[i][0], lace_pts[i + 1][1], 0.0022, segs=6, mat_idx=1)
    add_tube_segment(bm, lace_pts[i][1], lace_pts[i + 1][0], 0.0022, segs=6, mat_idx=1)
for lp, rp in lace_pts:
    add_sphere_mat(bm, lp, 0.0032, mat_idx=3, segs=8, rings=5)
    add_sphere_mat(bm, rp, 0.0032, mat_idx=3, segs=8, rings=5)

shirt_waist_vs = [v.co.copy() for v in bm.verts if 0.915 <= v.co.z <= 1.005 and abs(v.co.x) < 0.26]
shirt_torso_vs = [v.co.copy() for v in bm.verts if 0.94 <= v.co.z <= 1.39 and abs(v.co.x) < 0.22]

bm.to_mesh(shirt.data)
bm.free()
shirt.data.update()
recalc_normals(shirt)
set_smooth(shirt)
assign_box_uvs(shirt, scale=2.6)
transfer_and_export(shirt, body, arm, os.path.join(OUT_DIR, 'peasant_shirt.glb'), skirt_cfg=dict(z_top=0.968, z_bot=0.680, half_w=0.140, max_leg=0.88))


# ---------------------------------------------------------------------------
# 2. PEASANT VEST / JERKIN — Weathered olive-umber sleeveless wool laced vest with rawhide trim!
# ---------------------------------------------------------------------------
def keep_vest(c):
    ax = abs(c.x)
    # Sleeveless torso wrapping down to waist/upper hip (z = 0.945..1.385)
    if 0.945 <= c.z <= 1.385 and ax < 0.175:
        # Scoop neckline opening in front so oatmeal linen V-neck & lacing show proudly!
        if c.y < -0.05 and c.z > 1.245 and ax < min(0.086, 0.055 + (c.z - 1.245) * 0.22):
            return False
        # Clean narrow center front split for lacing down chest
        if c.y < -0.08 and c.z > 0.97 and ax < 0.014:
            return False
        return True
    # FULL continuous shoulder straps wrapping completely OVER the top crest (connects front & back!)
    if 1.320 <= c.z <= 1.445 and 0.086 <= ax <= 0.172:
        return True
    return False

def offset_vest(co):
    return 0.025  # cleanly OUTSIDE the relaxed linen shirt (0.013 + 0.0032 = 0.0162 -> zero poke-through!)

vest = duplicate_region(body, 'peasant_vest', keep_vest, offset_vest, smooth_iters=14, smooth_factor=0.45, solidify=0.0040)
decimate_clean(vest, 14000)

vest.data.materials.clear()
vest.data.materials.append(mat_olive)    # slot 0 — weathered olive-umber wool
vest.data.materials.append(mat_rawhide)  # slot 1 — worn dark rawhide binding trim
vest.data.materials.append(mat_hemp)     # slot 2 — hemp lacing cord
vest.data.materials.append(mat_wood)     # slot 3 — tiny wooden toggle beads

bm = bmesh.new()
bm.from_mesh(vest.data)
for f in bm.faces:
    f.material_index = 0
bm.faces.ensure_lookup_table()

# Clean sculpted smooth rawhide lacing placket rails along front split (zero jagged polygon coloring!)
vl_pts = []
for zk in [0.98, 1.035, 1.09, 1.145, 1.20, 1.250]:
    sub = [v.co for v in bm.verts if abs(v.co.z - zk) < 0.018 and v.co.y < -0.08 and abs(v.co.x) < 0.055]
    fy = min(p.y for p in sub) - 0.002 if sub else -0.140
    vl_pts.append((mathutils.Vector((-0.024, fy, zk)), mathutils.Vector((+0.024, fy, zk))))
for i in range(len(vl_pts) - 1):
    add_tube_segment(bm, vl_pts[i][0], vl_pts[i + 1][0], 0.0065, segs=8, mat_idx=1)
    add_tube_segment(bm, vl_pts[i][1], vl_pts[i + 1][1], 0.0065, segs=8, mat_idx=1)
    add_tube_segment(bm, vl_pts[i][0], vl_pts[i + 1][1], 0.0026, segs=6, mat_idx=2)
    add_tube_segment(bm, vl_pts[i][1], vl_pts[i + 1][0], 0.0026, segs=6, mat_idx=2)
for lp, rp in vl_pts:
    add_sphere_mat(bm, lp, 0.0044, mat_idx=3, segs=8, rings=5)
    add_sphere_mat(bm, rp, 0.0044, mat_idx=3, segs=8, rings=5)

# Clean sculpted smooth rawhide hem cord along bottom of vest!
cy_vh, r_vh = measure_ring([v.co for v in bm.verts], 0.94, 0.975, 48)
hem_pts = [mathutils.Vector((math.cos(-math.pi + 2 * math.pi * i / 48) * (r_vh[i] + 0.001), cy_vh + math.sin(-math.pi + 2 * math.pi * i / 48) * (r_vh[i] + 0.001), 0.950)) for i in range(48)]
for i in range(48):
    add_tube_segment(bm, hem_pts[i], hem_pts[(i + 1) % 48], 0.0055, segs=8, mat_idx=1)

vest_waist_vs = [v.co.copy() for v in bm.verts if 0.925 <= v.co.z <= 1.005 and abs(v.co.x) < 0.26]

bm.to_mesh(vest.data)
bm.free()
vest.data.update()
recalc_normals(vest)
set_smooth(vest)
assign_box_uvs(vest, scale=2.4)
transfer_and_export(vest, body, arm, os.path.join(OUT_DIR, 'peasant_vest.glb'))


# ---------------------------------------------------------------------------
# 3. PEASANT PANTS — Earthy russet-brown coarse wool hose with stitched knee patches!
# ---------------------------------------------------------------------------
def keep_pants(c):
    return 0.145 <= c.z <= 0.945 and abs(c.x) < 0.25

def offset_pants(co):
    if co.z > 0.84:
        return 0.008  # tucked snugly inside the flared linen shirttail!
    return 0.012 if co.z > 0.50 else 0.010

pants = duplicate_region(body, 'peasant_pants', keep_pants, offset_pants, smooth_iters=14, smooth_factor=0.45, solidify=0.0032)
decimate_clean(pants, 18000)

pants.data.materials.clear()
pants.data.materials.append(mat_russet)   # slot 0 — russet coarse wool hose
pants.data.materials.append(mat_linen)    # slot 1 — smooth sewn homespun knee patches
pants.data.materials.append(mat_rawhide)  # slot 2 — ankle cuffs

bm = bmesh.new()
bm.from_mesh(pants.data)
for f in bm.faces:
    f.material_index = 0
bm.faces.ensure_lookup_table()
# Smooth flush stitched knee reinforcement pads (olive wool matching vest — subtle & authentic!)
for side in (1.0, -1.0):
    k_vs = [v.co for v in bm.verts if 0.445 <= v.co.z <= 0.515 and v.co.y < -0.02 and 0.06 <= v.co.x * side <= 0.145]
    if k_vs:
        kx = sum(p.x for p in k_vs) / len(k_vs)
        ky = min(p.y for p in k_vs)
        kz = 0.478
        add_sphere_mat(bm, mathutils.Vector((kx, ky + 0.002, kz)), 0.042, sx=0.78, sy=0.09, sz=1.05, mat_idx=2, segs=18, rings=10)

bm.to_mesh(pants.data)
bm.free()
pants.data.update()
recalc_normals(pants)
set_smooth(pants)
assign_box_uvs(pants, scale=2.6)
transfer_and_export(pants, body, arm, os.path.join(OUT_DIR, 'peasant_pants.glb'))


# ---------------------------------------------------------------------------
# 4. PEASANT BELT — Double-wrap twisted hemp rope belt SNUGLY FLUSH ON BODY/VEST (ZERO AIR GAP!)
# ---------------------------------------------------------------------------
# Measure ONLY the tight torso waist ring (|x| < 0.20, z = 0.955..0.990) — EXCLUDE forearms & flared skirt!
waist_only_vs = [p for p in vest_waist_vs if 0.952 <= p.z <= 0.995 and abs(p.x) < 0.205]
if len(waist_only_vs) < 40:
    waist_only_vs = [p for p in shirt_torso_vs if 0.952 <= p.z <= 0.995 and abs(p.x) < 0.205]
BELT_N = 64
cy_b, r_b = measure_ring(waist_only_vs, 0.952, 0.995, BELT_N)

bm_b = bmesh.new()
z_mid = 0.970
# Double-wrapped braided hemp rope pressed DIRECTLY AGAINST the olive vest / linen shirt (0 mm floating gap!)
for strand_idx, (z_off, r_bias, twist_phase) in enumerate([(+0.010, -0.001, 0.0), (-0.010, -0.001, math.pi * 0.65)]):
    R_MAJ = BELT_N
    R_MIN = 10
    rope_r = 0.0118
    rings = []
    for i in range(R_MAJ):
        ang = -math.pi + (2.0 * math.pi * i) / R_MAJ
        ca, sa = math.cos(ang), math.sin(ang)
        dip = -0.008 * max(0.0, -sa)
        wave = 0.002 * math.sin(ang * 4.0 + twist_phase)
        rr = r_b[i] + r_bias + rope_r * 0.55  # inner face rests snugly inside outer cloth fuzz!
        c_pt = mathutils.Vector((ca * rr, cy_b + sa * rr, z_mid + dip + z_off + wave))
        n_out = mathutils.Vector((ca, sa, 0.0))
        n_up = mathutils.Vector((0.0, 0.0, 1.0))
        row = []
        for j in range(R_MIN):
            b = (2.0 * math.pi * j) / R_MIN + i * 0.65 + twist_phase
            braid = rope_r * (1.0 + 0.14 * math.sin(b * 3.0))
            row.append(bm_b.verts.new(c_pt + n_out * (math.cos(b) * braid) + n_up * (math.sin(b) * braid)))
        rings.append(row)
    for i in range(R_MAJ):
        ni = (i + 1) % R_MAJ
        for j in range(R_MIN):
            nj = (j + 1) % R_MIN
            f = bm_b.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
            f.material_index = 0

# Sculpted rustic square reef knot seated FLUSH against front-left of rope belt!
front_idx = BELT_N // 4  # -pi/2
r_front = r_b[front_idx] + 0.012
ky_f = cy_b - r_front - 0.004
kz_f = z_mid - 0.008
knot_c = mathutils.Vector((0.022, ky_f, kz_f))
add_torus_mat(bm_b, knot_c + mathutils.Vector((-0.010, 0.0, 0.005)), 0.015, 0.0085, rot_euler=(0.4, 0.3, 0.2), mat_idx=0)
add_torus_mat(bm_b, knot_c + mathutils.Vector((+0.010, 0.0, -0.005)), 0.015, 0.0085, rot_euler=(-0.4, -0.3, -0.2), mat_idx=0)

# Two dangling natural hemp rope tails hanging gracefully down along the front A-line shirttail!
for side_t, dx0, dx1, tlen in [(-1, -0.012, -0.032, 0.215), (+1, +0.014, +0.044, 0.260)]:
    pts = []
    STEPS = 12
    for s in range(STEPS):
        tt = s / (STEPS - 1)
        px = knot_c.x + dx0 + (dx1 - dx0) * tt + 0.008 * math.sin(tt * math.pi * 1.8) * side_t
        py = knot_c.y - 0.004 - 0.018 * (tt ** 0.90)  # drapes cleanly right over front shirttail!
        pz = knot_c.z - 0.010 - tt * tlen
        pts.append(mathutils.Vector((px, py, pz)))
    for s in range(STEPS - 1):
        rr = 0.010 if s < STEPS - 2 else 0.0125
        add_tube_segment(bm_b, pts[s], pts[s + 1], rr, rr * 0.96, segs=10, mat_idx=0)
    add_sphere_mat(bm_b, pts[-1], 0.0125, sx=1.1, sy=0.9, sz=1.2, mat_idx=0, segs=8, rings=6)

# Artisan worn rawhide drawstring coin pouch hanging snugly against right hip rope belt!
hip_i = 0  # ang = -pi (-X)
r_hip = r_b[hip_i] + 0.012
px_p = -(r_hip + 0.024)
py_p = cy_b - 0.016
pz_p = z_mid - 0.088
p_center = mathutils.Vector((px_p, py_p, pz_p))

l_path = [
    (-(r_b[hip_i] - 0.004), z_mid + 0.024),
    (-(r_b[hip_i] + 0.018), z_mid + 0.026),
    (-(r_b[hip_i] + 0.024), z_mid),
    (-(r_b[hip_i] + 0.018), z_mid - 0.026),
    (px_p, pz_p + 0.044),
]
loop_rings = []
for ip, (lx, lz) in enumerate(l_path):
    dx, dz = (l_path[ip + 1][0] - lx, l_path[ip + 1][1] - lz) if ip < len(l_path) - 1 else (lx - l_path[ip - 1][0], lz - l_path[ip - 1][1])
    ll = max(1e-4, math.hypot(dx, dz))
    nx, nz = -dz / ll, dx / ll
    loop_rings.append([
        bm_b.verts.new((lx + nx * 0.0038, py_p - 0.011, lz + nz * 0.0038)),
        bm_b.verts.new((lx + nx * 0.0038, py_p + 0.011, lz + nz * 0.0038)),
        bm_b.verts.new((lx - nx * 0.0038, py_p + 0.011, lz - nz * 0.0038)),
        bm_b.verts.new((lx - nx * 0.0038, py_p - 0.011, lz - nz * 0.0038)),
    ])
for ip in range(len(loop_rings) - 1):
    for k in range(4):
        kn = (k + 1) % 4
        f = bm_b.faces.new((loop_rings[ip][k], loop_rings[ip + 1][k], loop_rings[ip + 1][kn], loop_rings[ip][kn]))
        f.material_index = 1

# Plump ROUND-BOTTOMED gathered leather coin sack with vertical neck pleats & flared mouth!
existing = set(bm_b.faces)
ret = bmesh.ops.create_uvsphere(bm_b, u_segments=28, v_segments=20, radius=1.0)
rot_p = mathutils.Euler((0.0, 0.14, 0.0), 'XYZ').to_matrix()
for v in ret['verts']:
    sx, sy, sz = v.co.x, v.co.y, v.co.z
    tn = (sz + 1.0) * 0.5  # 0 plump round bottom -> 1 ruffled mouth
    ang_s = math.atan2(sy, sx)
    pleat = 1.0 + 0.09 * math.sin(ang_s * 7.0) * max(0.0, (tn - 0.42) / 0.58)
    # Full rounded sack bottom (bellied coin pouch) -> pinched drawstring neck -> flared ruffled lip!
    if tn < 0.72:
        u = tn / 0.72
        prof_r = 0.052 * (math.sin(u * math.pi * 0.85) ** 0.55)
        prof_r = max(0.022, prof_r) if u > 0.55 else prof_r
    else:
        u = (tn - 0.72) / 0.28
        prof_r = 0.022 + 0.017 * (u ** 0.9)
    # Unit-sphere horizontal radius normalization so bottom stays smooth dome!
    hr = max(1e-4, math.hypot(sx, sy))
    lx = (sx / hr) * prof_r * 0.82 * pleat if hr > 1e-3 else 0.0
    ly = (sy / hr) * prof_r * 1.12 * pleat if hr > 1e-3 else 0.0
    lz = -0.056 + tn * 0.114
    v.co = p_center + rot_p @ mathutils.Vector((lx, ly, lz))
for f in bm_b.faces:
    if f not in existing:
        f.material_index = 1

# Wrapped hemp drawstring cinch cord around pouch neck + wooden toggle bead!
neck_c = p_center + rot_p @ mathutils.Vector((0.0, 0.0, 0.028))
add_torus_mat(bm_b, neck_c, 0.023, 0.0045, rot_euler=(0.0, 0.14, 0.0), maj_seg=18, min_seg=6, mat_idx=0)
add_sphere_mat(bm_b, neck_c + rot_p @ mathutils.Vector((-0.025, -0.006, -0.004)), 0.008, mat_idx=2, segs=10, rings=8)

mesh_b = bpy.data.meshes.new('peasant_belt')
mesh_b.materials.append(mat_hemp)     # slot 0 — twisted hemp rope
mesh_b.materials.append(mat_rawhide)  # slot 1 — worn rawhide drawstring pouch
mesh_b.materials.append(mat_wood)     # slot 2 — carved wooden toggle bead
bm_b.to_mesh(mesh_b)
bm_b.free()
belt_obj = bpy.data.objects.new('peasant_belt', mesh_b)
bpy.context.scene.collection.objects.link(belt_obj)
recalc_normals(belt_obj)
set_smooth(belt_obj)
assign_box_uvs(belt_obj, scale=4.0)
transfer_and_export(belt_obj, body, arm, os.path.join(OUT_DIR, 'peasant_belt.glb'))


# ---------------------------------------------------------------------------
# 5. PEASANT BOOTS — Rustic cobbler-lasted leather turnshoes (ZERO toe-shoe creases!)
# ---------------------------------------------------------------------------
import sys
sys.path.insert(0, os.path.abspath('scripts'))
from boot_last_helper import add_sculpted_boot_foot

def keep_boots(c):
    return 0.108 <= c.z <= 0.245  # ankle shaft only — foot is replaced with sculpted turnshoe last!

def offset_boots(co):
    if co.z > 0.205:
        return 0.016 + (co.z - 0.205) * 0.22
    return 0.013

boots = duplicate_region(body, 'peasant_boots', keep_boots, offset_boots, smooth_iters=14, smooth_factor=0.45, solidify=0.0045)
decimate_clean(boots, 8000)

boots.data.materials.clear()
boots.data.materials.append(mat_rawhide)  # slot 0 — scuffed rawhide leather upper
boots.data.materials.append(mat_hemp)     # slot 1 — hemp ankle wrap cords
boots.data.materials.append(mat_wood)     # slot 2 — dark stitched sole

bm_bt = bmesh.new()
bm_bt.from_mesh(boots.data)
for f in bm_bt.faces:
    f.material_index = 0

# Sculpted solid medieval turnshoe foot lasts (zero individual toes!)
for side in (1.0, -1.0):
    add_sculpted_boot_foot(bm_bt, side, 'peasant', mat_upper=0, mat_sole=2, mat_accent=None)

# Double-wrapped hemp ankle-tie cords around both boots + small front knot!
for side in (1.0, -1.0):
    ank_vs = [v.co for v in bm_bt.verts if 0.145 <= v.co.z <= 0.185 and v.co.x * side > 0.06]
    if ank_vs:
        ax_c = sum(p.x for p in ank_vs) / len(ank_vs)
        ay_c = sum(p.y for p in ank_vs) / len(ank_vs)
        r_ax = max(abs(p.x - ax_c) for p in ank_vs) + 0.002
        r_ay = max(abs(p.y - ay_c) for p in ank_vs) + 0.002
        for z_l in (0.155, 0.175):
            SEGS = 24
            pts = [mathutils.Vector((ax_c + math.cos(2 * math.pi * i / SEGS) * r_ax, ay_c + math.sin(2 * math.pi * i / SEGS) * r_ay, z_l)) for i in range(SEGS)]
            for i in range(SEGS):
                add_tube_segment(bm_bt, pts[i], pts[(i + 1) % SEGS], 0.0038, segs=6, mat_idx=1)
        add_sphere_mat(bm_bt, mathutils.Vector((ax_c, ay_c - r_ay - 0.002, 0.165)), 0.0075, mat_idx=1, segs=8, rings=6)

bm_bt.to_mesh(boots.data)
bm_bt.free()
boots.data.update()
recalc_normals(boots)
set_smooth(boots)
assign_box_uvs(boots, scale=3.2)
transfer_and_export(boots, body, arm, os.path.join(OUT_DIR, 'peasant_boots.glb'))

print("\nALL 5 BESPOKE FROM-SCRATCH PEASANT GARMENTS EXPORTED SUCCESSFULLY!")
