"""
Bespoke From-Scratch Medieval Outfit Builder (Tailored directly onto GEO-body_male_realistic!)
===============================================================================================
Builds 5 100%-original, millimeter-fitted medieval garments with ZERO borrowed assets:
  1. custom_gambeson.glb : Diamond-quilted oxblood linen arming doublet, standing collar,
                           flared pleated skirt, dark leather collar/cuff trim, brass buttons!
  2. custom_trousers.glb : Tailored slate-charcoal twill wool hose (pelvis -> lower calf)
  3. custom_belt.glb     : Wide cognac saddle-leather waist belt, forged brass buckle,
                           hanging strap tongue & stitched right-hip leather pouch!
  4. custom_boots.glb    : Knee-high espresso leather riding boots with flat sole/heel & folded cuffs!
  5. custom_cloak.glb    : Deep forest-pine wool shoulder mantle & sweeping pleated back cape
                           with twin burnished-brass collar clasps & chest strap!

Every piece uses exact 55-bone Human_Rig weights & outward FrontSide normals.
"""
import bpy
import bmesh
import math
import mathutils
import os

ROOT = '/home/user/3d-Human'
TEX_DIR = os.path.join(ROOT, 'assets/textures/medieval/custom')
OUT_DIR = os.path.join(ROOT, 'assets/wardrobe')
os.makedirs(OUT_DIR, exist_ok=True)


def make_pbr_mat(name, prefix, uv_scale=1.0, metallic=0.0, rough_mul=1.0, normal_strength=0.45, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Metallic'].default_value = metallic
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    img_a = bpy.data.images.load(os.path.join(TEX_DIR, f'{prefix}_albedo.png'), check_existing=True)
    img_a.colorspace_settings.name = 'sRGB'
    tex_a = nt.nodes.new('ShaderNodeTexImage'); tex_a.image = img_a
    nt.links.new(tex_a.outputs['Color'], bsdf.inputs['Base Color'])

    img_r = bpy.data.images.load(os.path.join(TEX_DIR, f'{prefix}_roughness.png'), check_existing=True)
    img_r.colorspace_settings.name = 'Non-Color'
    tex_r = nt.nodes.new('ShaderNodeTexImage'); tex_r.image = img_r
    if abs(rough_mul - 1.0) > 0.01:
        mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.use_clamp = True
        mul.inputs[1].default_value = rough_mul
        nt.links.new(tex_r.outputs['Color'], mul.inputs[0])
        nt.links.new(mul.outputs['Value'], bsdf.inputs['Roughness'])
    else:
        nt.links.new(tex_r.outputs['Color'], bsdf.inputs['Roughness'])

    img_n = bpy.data.images.load(os.path.join(TEX_DIR, f'{prefix}_normal.png'), check_existing=True)
    img_n.colorspace_settings.name = 'Non-Color'
    tex_n = nt.nodes.new('ShaderNodeTexImage'); tex_n.image = img_n
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = normal_strength
    nt.links.new(tex_n.outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

    if abs(uv_scale - 1.0) > 0.01:
        uv = nt.nodes.new('ShaderNodeUVMap')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (uv_scale, uv_scale, 1.0)
        nt.links.new(uv.outputs['UV'], mp.inputs['Vector'])
        for t in (tex_a, tex_r, tex_n):
            nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
    return mat


def make_solid_mat(name, rgba, metallic=0.0, roughness=0.35, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = rgba
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    return mat


def load_base():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'assets/human_male_rigged.blend'))
    arm = bpy.data.objects['Human_Rig']
    body = bpy.data.objects['GEO-body_male_realistic']
    for o in list(bpy.data.objects):
        if o not in (arm, body):
            bpy.data.objects.remove(o, do_unlink=True)
    return arm, body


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
    uv_layer = obj.data.uv_layers.active or obj.data.uv_layers.new(name='UVMap')
    for p in obj.data.polygons:
        n = p.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in p.loop_indices:
            co = obj.data.vertices[obj.data.loops[li].vertex_index].co
            if ay >= ax and ay >= az:
                u, v = co.x * scale, co.z * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.y * scale
            uv_layer.data[li].uv = (u, v)


def duplicate_region(body, name, keep_face_fn, offset_fn, smooth_iters=14, smooth_factor=0.45, solidify=0.0038):
    """Extract a clean body-surface shell, inflate smoothly, Laplacian-smooth, and solidify."""
    dup = body.copy()
    dup.data = body.data.copy()
    dup.name = name
    bpy.context.scene.collection.objects.link(dup)

    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bm.faces.ensure_lookup_table()
    to_del = [f for f in bm.faces if not keep_face_fn(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=to_del, context='FACES')
    # Clean stray orphan verts
    stray = [v for v in bm.verts if not v.link_faces]
    if stray:
        bmesh.ops.delete(bm, geom=stray, context='VERTS')
    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()

    # Smooth outward inflation (garment ease) before smoothing so folds drape organically
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    for v in bm.verts:
        off = offset_fn(v.co)
        v.co += v.normal * off
    # Gentle Laplacian smoothing (keeps open borders crisp!)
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
        mod.offset = 1.0  # strictly outward!
        mod.use_rim = True
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier=mod.name)

    recalc_normals(dup)
    set_smooth(dup)
    return dup


def add_cylinder_part(bm, p0, p1, r0, r1, segs=16, mat_idx=0):
    vec = p1 - p0
    length = vec.length
    if length < 1e-5:
        return
    mid = (p0 + p1) * 0.5
    rot = mathutils.Vector((0, 0, 1)).rotation_difference(vec.normalized()).to_matrix().to_4x4()
    xform = mathutils.Matrix.Translation(mid) @ rot
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=length, matrix=xform)
    for v in ret['verts']:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_uv_sphere(bm, center, radius, sx=1.0, sy=1.0, sz=1.0, mat_idx=0, segs=12, rings=8):
    mat = mathutils.Matrix.Translation(center) @ mathutils.Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius, matrix=mat)
    for v in ret['verts']:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_box(bm, center, size_xyz, rot_euler=(0, 0, 0), mat_idx=0):
    rot = mathutils.Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    scale = mathutils.Matrix.Diagonal((size_xyz[0], size_xyz[1], size_xyz[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mathutils.Matrix.Translation(center) @ rot @ scale)
    for v in ret['verts']:
        for f in v.link_faces:
            f.material_index = mat_idx


def transfer_and_export(obj, body, arm, out_path, skirt_cfg=None):
    # Ensure exact materials & clean vertex groups
    obj.vertex_groups.clear()
    for vg in body.vertex_groups:
        obj.vertex_groups.new(name=vg.name)

    dt = obj.modifiers.new('DataTransfer', 'DATA_TRANSFER')
    dt.object = body
    dt.use_vert_data = True
    dt.data_types_verts = {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'
    bpy.context.view_layer.objects.active = obj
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


def decimate_clean(obj, target_tris):
    cur = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if cur <= target_tris:
        return
    m = obj.modifiers.new('Dec', 'DECIMATE')
    m.ratio = max(0.12, target_tris / float(cur))
    m.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=m.name)


print("\n=== Building BESPOKE FROM-SCRATCH Medieval Outfit ===")
arm, body = load_base()

mat_oxblood  = make_pbr_mat('Mat_Quilted_Oxblood', 'quilted_oxblood', uv_scale=1.0, metallic=0.0, normal_strength=0.65)
mat_slate    = make_pbr_mat('Mat_Slate_Wool',      'slate_wool',      uv_scale=1.0, metallic=0.0, normal_strength=0.35)
mat_pine     = make_pbr_mat('Mat_Pine_Cloak',      'pine_cloak',      uv_scale=1.0, metallic=0.0, normal_strength=0.40, double_sided=True)
mat_espresso = make_pbr_mat('Mat_Espresso_Leather','espresso_leather',uv_scale=1.0, metallic=0.0, normal_strength=0.42)
mat_cognac   = make_pbr_mat('Mat_Cognac_Belt',     'cognac_belt',     uv_scale=1.0, metallic=0.0, normal_strength=0.40)
mat_brass    = make_solid_mat('Mat_Brass', (0.76, 0.58, 0.24, 1.0), metallic=0.92, roughness=0.28)


def waist_ring_at_z(z_target, z_tol=0.025, n_ang=48):
    """Measure exact outer torso ellipse radius at height z_target from body mesh."""
    pts = [v.co for v in body.data.vertices if abs(v.co.z - z_target) < z_tol and abs(v.co.x) < 0.22]
    cx = 0.0
    cy = sum(p.y for p in pts) / len(pts)
    radii = [0.0] * n_ang
    for p in pts:
        ang = math.atan2(p.y - cy, p.x - cx)
        idx = int(((ang + math.pi) / (2 * math.pi)) * n_ang) % n_ang
        r = math.hypot(p.x - cx, p.y - cy)
        if r > radii[idx]:
            radii[idx] = r
    # Smooth radii circularly & fill any tiny gaps
    for _ in range(4):
        nr = [0.0] * n_ang
        for i in range(n_ang):
            nr[i] = 0.25 * radii[(i - 1) % n_ang] + 0.50 * radii[i] + 0.25 * radii[(i + 1) % n_ang]
        radii = nr
    return cx, cy, radii


# ---------------------------------------------------------------------------
# 1. CUSTOM GAMBESON — Diamond-quilted oxblood doublet + flared skirt + leather trim + brass buttons
# ---------------------------------------------------------------------------
def dist_along_forearm(c):
    # Exact projection along forearm -> hand vector so wrist cuffs are PERFECT perpendicular circles!
    s = 1.0 if c.x >= 0 else -1.0
    p0 = mathutils.Vector((s * 0.295, 0.002, 1.095))
    p1 = mathutils.Vector((s * 0.376, -0.063, 0.890))
    v = p1 - p0
    L = v.length
    t = (c - p0).dot(v) / (L * L)
    return t

def keep_gambeson(c):
    ax = abs(c.x)
    # High skin-tight standing collar up the neck (exclude chin!)
    if 1.385 < c.z <= 1.484 and ax < 0.088 and c.y > -0.088:
        return True
    # Torso & shoulders (stop cleanly at waist z=0.948 tucked under belt — zero skirt z-fighting!)
    if 0.948 <= c.z <= 1.385 and ax < 0.215:
        return True
    # Upper arm (shoulder -> elbow)
    if 1.075 <= c.z <= 1.375 and 0.16 <= ax <= 0.345:
        return True
    # Forearm: clean perpendicular wrist cut extending RIGHT TO THE START OF THE HAND (hand head t=1.0)!
    if ax > 0.22 and c.z < 1.135:
        return dist_along_forearm(c) <= 1.045
    return False

def offset_gambeson(co):
    ax = abs(co.x)
    if co.z > 1.385 and ax < 0.10:
        return 0.0045  # skin-tight high standing collar hugging the neck!
    if ax > 0.21:
        return 0.011  # tailored fitted sleeve
    return 0.016      # padded quilted chest/shoulders/torso

gamb = duplicate_region(body, 'custom_gambeson', keep_gambeson, offset_gambeson, smooth_iters=14, smooth_factor=0.45, solidify=0.004)
decimate_clean(gamb, 20000)

# Clear & append materials BEFORE assigning material_index in bmesh!
gamb.data.materials.clear()
gamb.data.materials.append(mat_oxblood)   # slot 0
gamb.data.materials.append(mat_espresso)  # slot 1
gamb.data.materials.append(mat_brass)     # slot 2

# Build TAILORED hip-hugging pleated skirt following REAL body/thigh contour (ZERO hollow gap!)
bm = bmesh.new()
bm.from_mesh(gamb.data)
for f in bm.faces:
    f.material_index = 0

SKIRT_RINGS = 16
N_ANG = 56
skirt_grid = []
for ir in range(SKIRT_RINGS):
    t = ir / (SKIRT_RINGS - 1)
    z = 0.968 - t * 0.333
    cx_z, cy_z, r_z = waist_ring_at_z(z, 0.028, N_ANG)
    ease = 0.022 + 0.042 * (t ** 1.15)  # natural free-hanging medieval A-line doublet skirt!
    ring_vs = []
    for ia in range(N_ANG):
        ang = -math.pi + (2 * math.pi * ia) / N_ANG
        pleat = math.sin(ang * 10.0) * 0.0045 * (t ** 1.15)
        r = r_z[ia] + ease + pleat
        ring_vs.append(bm.verts.new((cx_z + math.cos(ang) * r, cy_z + math.sin(ang) * r, z)))
    skirt_grid.append(ring_vs)

for ir in range(SKIRT_RINGS - 1):
    for ia in range(N_ANG):
        inext = (ia + 1) % N_ANG
        ang = -math.pi + (2 * math.pi * ia) / N_ANG
        if ir >= 9 and abs(ang + math.pi * 0.5) < 0.09:
            continue
        f = bm.faces.new((skirt_grid[ir][ia], skirt_grid[ir + 1][ia], skirt_grid[ir + 1][inext], skirt_grid[ir][inext]))
        f.material_index = 1 if ir == SKIRT_RINGS - 2 else 0

# Subtle espresso leather collar rim (slot 1)
bm.faces.ensure_lookup_table()
for f in bm.faces:
    c = f.calc_center_median()
    if c.z > 1.454 and abs(c.x) < 0.095:
        f.material_index = 1

# Smooth, crisp, straight sculpted dark-espresso leather wrist cuff bands right at start of hands (NO sawtooth!)
for side in (1.0, -1.0):
    p0 = mathutils.Vector((side * 0.295, 0.002, 1.095))
    p1 = mathutils.Vector((side * 0.376, -0.063, 0.890))
    axis = (p1 - p0).normalized()
    # Collect sleeve boundary vertices near wrist
    sleeve_vs = [v.co.copy() for v in bm.verts if v.co.x * side > 0.28 and 0.96 <= dist_along_forearm(v.co) <= 1.06]
    if sleeve_vs:
        # Build orthonormal frame perpendicular to forearm axis
        up_ref = mathutils.Vector((0, 0, 1)) if abs(axis.z) < 0.9 else mathutils.Vector((0, 1, 0))
        u_ax = axis.cross(up_ref).normalized()
        v_ax = axis.cross(u_ax).normalized()
        center_wrist = p0 + (p1 - p0) * 1.005
        # Measure exact sleeve cross-section radius
        CSEGS = 32
        r_cuff = [0.0] * CSEGS
        for sv in sleeve_vs:
            d = sv - center_wrist
            du, dv = d.dot(u_ax), d.dot(v_ax)
            ang = math.atan2(dv, du)
            idx = int(((ang + math.pi) / (2.0 * math.pi)) * CSEGS) % CSEGS
            r = math.hypot(du, dv)
            if r > r_cuff[idx]:
                r_cuff[idx] = r
        for _ in range(4):
            nr = [0.0] * CSEGS
            for i in range(CSEGS):
                nr[i] = max(0.030, 0.25 * r_cuff[(i - 1) % CSEGS] + 0.50 * r_cuff[i] + 0.25 * r_cuff[(i + 1) % CSEGS])
            r_cuff = nr
        # Loft thick rolled leather cuff (inner lip -> outer raised collar -> tapered upper edge)
        cuff_prof = [(-0.018, -0.002), (-0.018, 0.0042), (-0.004, 0.0048), (0.016, 0.0048), (0.020, 0.0030), (0.020, -0.002)]
        rings = []
        for s_off, r_off in cuff_prof:
            ring = []
            for i in range(CSEGS):
                ang = -math.pi + (2.0 * math.pi * i) / CSEGS
                rr = r_cuff[i] + r_off
                pt = center_wrist + axis * s_off + u_ax * (math.cos(ang) * rr) + v_ax * (math.sin(ang) * rr)
                ring.append(bm.verts.new(pt))
            rings.append(ring)
        for ri in range(len(rings)):
            rn = (ri + 1) % len(rings)
            for i in range(CSEGS):
                j = (i + 1) % CSEGS
                f = bm.faces.new((rings[ri][i], rings[ri][j], rings[rn][j], rings[rn][i]))
                f.material_index = 1
        # Seat the brass wrist cuff stud FLUSH directly on the outer leather cuff surface (zero floating!)
        outer_ring = rings[2]
        best_v = max(outer_ring, key=lambda v: v.co.x * side)
        out_dir = (best_v.co - center_wrist)
        out_dir = out_dir - axis * out_dir.dot(axis)
        if out_dir.length > 1e-4:
            out_dir.normalize()
        stud_p = best_v.co + out_dir * 0.0012
        add_uv_sphere(bm, stud_p, 0.0052, sx=0.75, sy=0.9, sz=0.9, mat_idx=2, segs=10, rings=6)

# 6 burnished brass front toggle buttons down chest placket (slot 2)!
for zb in [1.33, 1.27, 1.21, 1.15, 1.09, 1.03]:
    front_vs = [v.co for v in bm.verts if abs(v.co.z - zb) < 0.022 and abs(v.co.x) < 0.025 and v.co.y < -0.05]
    if front_vs:
        fy = min(p.y for p in front_vs)
        add_uv_sphere(bm, mathutils.Vector((0.0, fy - 0.004, zb)), 0.0095, sx=1.0, sy=0.55, sz=1.0, mat_idx=2, segs=12, rings=8)

# Measure exact finished outer gambeson waist ring BEFORE freeing bm (guarantees ZERO belt clipping!)
gamb_waist_vs = [v.co.copy() for v in bm.verts if 0.925 <= v.co.z <= 0.995 and abs(v.co.x) < 0.25]

bm.to_mesh(gamb.data)
bm.free()
gamb.data.update()
recalc_normals(gamb)
set_smooth(gamb)
assign_box_uvs(gamb, scale=2.2)
transfer_and_export(gamb, body, arm, os.path.join(OUT_DIR, 'custom_gambeson.glb'), skirt_cfg=dict(z_top=0.968, z_bot=0.635, half_w=0.140, max_leg=0.88))


# ---------------------------------------------------------------------------
# 2. CUSTOM TROUSERS — Tailored slate-charcoal twill wool hose (Z=0.18..0.98)
# ---------------------------------------------------------------------------
def keep_trousers(c):
    return 0.175 <= c.z <= 0.985 and abs(c.x) < 0.25

def offset_trousers(co):
    return 0.011 if co.z > 0.50 else 0.009

trousers = duplicate_region(body, 'custom_trousers', keep_trousers, offset_trousers, smooth_iters=14, smooth_factor=0.45, solidify=0.0032)
decimate_clean(trousers, 18000)
assign_box_uvs(trousers, scale=2.6)
trousers.data.materials.clear()
trousers.data.materials.append(mat_slate)
transfer_and_export(trousers, body, arm, os.path.join(OUT_DIR, 'custom_trousers.glb'))


# ---------------------------------------------------------------------------
# 3. CUSTOM BELT — Continuous measured saddle-leather strap + forged brass buckle + artisan gusseted pouch!
# ---------------------------------------------------------------------------
def add_box_mat(bm, center, size_xyz, rot_euler=(0, 0, 0), mat_idx=0):
    existing = set(bm.faces)
    rot = mathutils.Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    scale = mathutils.Matrix.Diagonal((size_xyz[0], size_xyz[1], size_xyz[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mathutils.Matrix.Translation(center) @ rot @ scale)
    new_edges = list({e for v in ret['verts'] for e in v.link_edges})
    # Subtle bevel so forged brass buckle corners catch crisp real highlights (zero smooth-normal pinch!)
    bmesh.ops.bevel(bm, geom=new_edges, offset=min(size_xyz) * 0.16, segments=1, affect='EDGES', clamp_overlap=True)
    for f in bm.faces:
        if f not in existing:
            f.material_index = mat_idx

def add_uv_sphere_mat(bm, center, radius, sx=1.0, sy=1.0, sz=1.0, mat_idx=0, segs=12, rings=8):
    existing = set(bm.faces)
    mat = mathutils.Matrix.Translation(center) @ mathutils.Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius, matrix=mat)
    for f in bm.faces:
        if f not in existing:
            f.material_index = mat_idx

def add_torus_ring(bm, center, major_r, minor_r, rot_euler=(0, 0, 0), maj_seg=20, min_seg=10, mat_idx=1):
    existing = set(bm.faces)
    xf = mathutils.Matrix.Translation(center) @ mathutils.Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    rings = []
    for i in range(maj_seg):
        a = (2.0 * math.pi * i) / maj_seg
        ca, sa = math.cos(a), math.sin(a)
        row = []
        for j in range(min_seg):
            b = (2.0 * math.pi * j) / min_seg
            rr = major_r + minor_r * math.cos(b)
            pt = xf @ mathutils.Vector((ca * rr, sa * rr, minor_r * math.sin(b)))
            row.append(bm.verts.new(pt))
        rings.append(row)
    for i in range(maj_seg):
        ni = (i + 1) % maj_seg
        for j in range(min_seg):
            nj = (j + 1) % min_seg
            f = bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
            f.material_index = mat_idx

def add_rounded_box_grid(bm, center, rot_mat, half_x, half_y, half_z, bulge_x=0.0, taper_top=0.0, flap_curve=0.0, nx=8, ny=12, nz=10, mat_idx=0):
    """Build a smooth rounded pillow/gusseted box (zero harsh brick corners!)."""
    # Superellipsoid-like smooth rounded leather body!
    ex = 0.42
    pts = []
    def super_p(val, e):
        return math.copysign(abs(val) ** e, val)
    # Build via clean UV sphere mapped to rounded box with subtle bottom belly & gusset pinch!
    existing = set(bm.faces)
    ret = bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=1.0)
    for v in ret['verts']:
        sx, sy, sz = v.co.x, v.co.y, v.co.z
        lx = super_p(sx, ex) * half_x
        ly = super_p(sy, 0.38) * half_y
        lz = super_p(sz, 0.44) * half_z
        # Slightly wider/plumper lower half, gently tapered upper neck under flap
        tn = (lz / max(half_z, 1e-4) + 1.0) * 0.5  # 0 bottom -> 1 top
        ly *= (1.0 - taper_top * tn)
        # Outward leather belly bulge on front (-X faces outward on right hip!)
        if lx < 0:
            belly = math.sin(max(0.0, min(1.0, (1.0 - tn) * 1.15)) * math.pi) * (1.0 - (ly / max(half_y, 1e-4)) ** 2 * 0.45)
            lx -= bulge_x * max(0.0, belly)
        else:
            # Slightly flatter back pressing naturally against hip skirt
            lx *= 0.72
        # Subtle gusset pinch near front/back waist sides
        if flap_curve != 0.0:
            lz -= flap_curve * (1.0 - (ly / max(half_y, 1e-4)) ** 2)
        v.co = center + rot_mat @ mathutils.Vector((lx, ly, lz))
    for f in bm.faces:
        if f not in existing:
            f.material_index = mat_idx

# Measure EXACT finished gambeson waist ring (zero red cloth poking through front belt!)
BELT_N = 64
cx_b = 0.0
cy_b = sum(p.y for p in gamb_waist_vs) / len(gamb_waist_vs)
r_b = [0.0] * BELT_N
for p in gamb_waist_vs:
    ang = math.atan2(p.y - cy_b, p.x - cx_b)
    idx = int(((ang + math.pi) / (2.0 * math.pi)) * BELT_N) % BELT_N
    r = math.hypot(p.x - cx_b, p.y - cy_b)
    if r > r_b[idx]:
        r_b[idx] = r
for _ in range(5):
    nr = [0.0] * BELT_N
    for i in range(BELT_N):
        nr[i] = max(0.09, 0.25 * r_b[(i - 1) % BELT_N] + 0.50 * r_b[i] + 0.25 * r_b[(i + 1) % BELT_N])
    r_b = nr

bm_b = bmesh.new()
BELT_H = 0.050
BELT_T = 0.011
z_bot = 0.946
outer_bot, outer_top, inner_bot, inner_top = [], [], [], []
belt_pts_outer = []
for i in range(BELT_N):
    ang = -math.pi + (2.0 * math.pi * i) / BELT_N
    # Wrap cleanly OUTSIDE the measured quilted gambeson (+0.004 ease -> ZERO clipping anywhere 360°!)
    r_in = r_b[i] + 0.0035
    r_out = r_in + BELT_T
    ca, sa = math.cos(ang), math.sin(ang)
    dip = -0.012 * max(0.0, -sa)
    inner_bot.append(bm_b.verts.new((cx_b + ca * r_in,  cy_b + sa * r_in,  z_bot + dip)))
    inner_top.append(bm_b.verts.new((cx_b + ca * r_in,  cy_b + sa * r_in,  z_bot + dip + BELT_H)))
    outer_bot.append(bm_b.verts.new((cx_b + ca * r_out, cy_b + sa * r_out, z_bot + dip)))
    outer_top.append(bm_b.verts.new((cx_b + ca * r_out, cy_b + sa * r_out, z_bot + dip + BELT_H)))
    belt_pts_outer.append((ang, r_in, r_out, z_bot + dip, z_bot + dip + BELT_H))

for i in range(BELT_N):
    j = (i + 1) % BELT_N
    for quad in [
        (outer_bot[i], outer_bot[j], outer_top[j], outer_top[i]),
        (inner_top[i], inner_top[j], inner_bot[j], inner_bot[i]),
        (outer_top[i], outer_top[j], inner_top[j], inner_top[i]),
        (inner_bot[i], inner_bot[j], outer_bot[j], outer_bot[i]),
    ]:
        f = bm_b.faces.new(quad)
        f.material_index = 0

# Helper to query exact belt radius & Z bounds at any angle
def sample_belt(ang):
    u = ((ang + math.pi) / (2.0 * math.pi)) * BELT_N
    i = int(u) % BELT_N
    _, ri, ro, zb, zt = belt_pts_outer[i]
    return ri, ro, zb, zt

# Forged brass buckle right at center front (-Y), with leather strap RUNNING CONTINUOUSLY THROUGH IT!
ri_f, ro_f, zb_f, zt_f = sample_belt(-math.pi * 0.5)
by_f = cy_b - ro_f - 0.0025
bz_f = (zb_f + zt_f) * 0.5
# Thick forged bevelled brass buckle frame (top, bottom, left, right + center roller bar + prong!)
add_box_mat(bm_b, mathutils.Vector((0.0, by_f, bz_f + 0.027)), (0.068, 0.015, 0.010), mat_idx=1)
add_box_mat(bm_b, mathutils.Vector((0.0, by_f, bz_f - 0.027)), (0.068, 0.015, 0.010), mat_idx=1)
add_box_mat(bm_b, mathutils.Vector((-0.029, by_f, bz_f)),      (0.011, 0.015, 0.062), mat_idx=1)
add_box_mat(bm_b, mathutils.Vector((+0.029, by_f, bz_f)),      (0.011, 0.015, 0.062), mat_idx=1)
add_box_mat(bm_b, mathutils.Vector((0.0, by_f + 0.001, bz_f)), (0.008, 0.013, 0.056), mat_idx=1)  # center pin bar
add_box_mat(bm_b, mathutils.Vector((0.006, by_f - 0.006, bz_f)), (0.032, 0.006, 0.007), mat_idx=1) # prong resting forward!
# Twin brass frame corner rivets on leather backing tab!
for sx in (-0.044, -0.058):
    add_uv_sphere_mat(bm_b, mathutils.Vector((sx, by_f + 0.003, bz_f + 0.012)), 0.0038, sx=1.0, sy=0.6, sz=1.0, mat_idx=1)
    add_uv_sphere_mat(bm_b, mathutils.Vector((sx, by_f + 0.003, bz_f - 0.012)), 0.0038, sx=1.0, sy=0.6, sz=1.0, mat_idx=1)

# Leather keeper loop wrapping cleanly over the outgoing strap just left of the buckle!
add_box_mat(bm_b, mathutils.Vector((+0.056, by_f - 0.002, bz_f)), (0.017, 0.022, 0.060), mat_idx=2)

# Hanging leather tongue curving cleanly OUTWARD in front of the pleated skirt (zero clipping!)
add_box_mat(bm_b, mathutils.Vector((0.060, by_f - 0.014, bz_f - 0.088)), (0.038, 0.010, 0.165), rot_euler=(-0.10, 0.0, 0.06), mat_idx=0)
add_box_mat(bm_b, mathutils.Vector((0.065, by_f - 0.024, bz_f - 0.172)), (0.041, 0.013, 0.026), rot_euler=(-0.10, 0.0, 0.06), mat_idx=1)
for k in range(3):
    ez = bz_f - 0.062 - k * 0.034
    ey = by_f - 0.016 - k * 0.0038
    ex = 0.058 + k * 0.0020
    add_torus_ring(bm_b, mathutils.Vector((ex, ey, ez)), 0.0046, 0.0017, rot_euler=(math.pi * 0.5 - 0.10, 0.0, 0.06), maj_seg=14, min_seg=6, mat_idx=1)

# ---------------------------------------------------------------------------
# HERO-QUALITY ARTISAN MEDIEVAL LEATHER BELT POUCH (Right hip, -X)
# ---------------------------------------------------------------------------
hip_ang = math.pi + 0.06  # slightly angled forward naturally along hip contour
ri_h, ro_h, zb_h, zt_h = sample_belt(-math.pi + 0.08)
belt_mid_z = (zb_h + zt_h) * 0.5
p_hip_r = ro_h
rot_p = mathutils.Euler((0.0, 0.16, 0.08), 'XYZ').to_matrix()
pouch_cx = -(p_hip_r + 0.026)
pouch_cy = cy_b - 0.020
pouch_cz = zb_h - 0.068
pouch_center = mathutils.Vector((pouch_cx, pouch_cy, pouch_cz))

# 1. TWO sculpted U-shaped leather belt loops wrapping PHYSICALLY around the ACTUAL belt (ZERO floating ears!)
for dy in (-0.034, +0.034):
    # Measure exact belt outer/inner radius at this loop's angle
    loop_ang = math.atan2((pouch_cy + dy) - cy_b, -p_hip_r)
    ri_l, ro_l, zb_l, zt_l = sample_belt(loop_ang)
    lx_in = -(ri_l - 0.002)
    lx_out = -(ro_l + 0.004)
    # Build smooth wrapped rectangular loop profile going OVER top, DOWN front, UNDER bottom, UP back!
    l_path = [
        (lx_in - 0.002, zt_l - 0.002),
        (lx_in - 0.001, zt_l + 0.004),
        (lx_out - 0.001, zt_l + 0.004),
        (lx_out - 0.003, belt_mid_z),
        (lx_out - 0.001, zb_l - 0.004),
        (lx_out - 0.004, pouch_cz + 0.040),
    ]
    w_half = 0.0095
    th_half = 0.0038
    loop_rings = []
    for ip in range(len(l_path)):
        px, pz = l_path[ip]
        # Simple tangent normal offset
        if ip < len(l_path) - 1:
            dx = l_path[ip + 1][0] - px
            dz = l_path[ip + 1][1] - pz
        else:
            dx = px - l_path[ip - 1][0]
            dz = pz - l_path[ip - 1][1]
        ll = max(1e-4, math.hypot(dx, dz))
        nx, nz = -dz / ll, dx / ll
        ring = [
            bm_b.verts.new((px + nx * th_half, pouch_cy + dy - w_half, pz + nz * th_half)),
            bm_b.verts.new((px + nx * th_half, pouch_cy + dy + w_half, pz + nz * th_half)),
            bm_b.verts.new((px - nx * th_half, pouch_cy + dy + w_half, pz - nz * th_half)),
            bm_b.verts.new((px - nx * th_half, pouch_cy + dy - w_half, pz - nz * th_half)),
        ]
        loop_rings.append(ring)
    for ip in range(len(loop_rings) - 1):
        for k in range(4):
            kn = (k + 1) % 4
            f = bm_b.faces.new((loop_rings[ip][k], loop_rings[ip + 1][k], loop_rings[ip + 1][kn], loop_rings[ip][kn]))
            f.material_index = 2  # dark espresso saddle leather loops
    # Twin burnished brass dome rivets anchoring loop to belt face & pouch top!
    add_uv_sphere_mat(bm_b, mathutils.Vector((lx_out - 0.006, pouch_cy + dy, belt_mid_z + 0.008)), 0.0038, sx=0.6, sy=1.0, sz=1.0, mat_idx=1)
    add_uv_sphere_mat(bm_b, mathutils.Vector((lx_out - 0.006, pouch_cy + dy, zb_l - 0.012)), 0.0038, sx=0.6, sy=1.0, sz=1.0, mat_idx=1)

# 2. Pillow-shaped rounded gusseted leather pouch body (warm cognac leather, slot 0)
add_rounded_box_grid(bm_b, pouch_center, rot_p, half_x=0.025, half_y=0.062, half_z=0.060, bulge_x=0.013, taper_top=0.14, mat_idx=0)

# 3. Contrasting dark-espresso leather seam piping rim framing the pouch perimeter (slot 2)
add_rounded_box_grid(bm_b, pouch_center + rot_p @ mathutils.Vector((0.003, 0.0, 0.0)), rot_p, half_x=0.021, half_y=0.065, half_z=0.063, bulge_x=0.006, taper_top=0.14, mat_idx=2)

# 4. Sculpted overlapping scalloped curved front flap draping down smoothly over pouch mouth!
flap_center = pouch_center + rot_p @ mathutils.Vector((-0.014, 0.0, 0.026))
add_rounded_box_grid(bm_b, flap_center, rot_p, half_x=0.020, half_y=0.064, half_z=0.042, bulge_x=0.008, taper_top=0.05, flap_curve=0.014, mat_idx=0)
# Dark espresso leather trim piping bordering the flap edge!
add_rounded_box_grid(bm_b, flap_center + rot_p @ mathutils.Vector((0.002, 0.0, -0.002)), rot_p, half_x=0.018, half_y=0.066, half_z=0.043, bulge_x=0.005, taper_top=0.05, flap_curve=0.014, mat_idx=2)

# 5. Center fastening leather strap tongue + miniature forged brass buckle + burnished brass dome stud!
strap_c = pouch_center + rot_p @ mathutils.Vector((-0.040, 0.0, 0.002))
add_box_mat(bm_b, strap_c, (0.007, 0.022, 0.066), rot_euler=(0.0, 0.16, 0.08), mat_idx=2)
# Miniature forged brass buckle keeper around strap!
add_torus_ring(bm_b, pouch_center + rot_p @ mathutils.Vector((-0.043, 0.0, -0.016)), 0.011, 0.0025, rot_euler=(0.0, math.pi * 0.5 + 0.16, 0.08), maj_seg=14, min_seg=6, mat_idx=1)
# Sculpted brass medallion stud + visible corner rivets pinned flush on the scalloped flap!
add_uv_sphere_mat(bm_b, pouch_center + rot_p @ mathutils.Vector((-0.044, 0.0, 0.004)), 0.0085, sx=0.55, sy=1.0, sz=1.0, mat_idx=1, segs=14, rings=8)
for dy in (-0.044, +0.044):
    add_uv_sphere_mat(bm_b, pouch_center + rot_p @ mathutils.Vector((-0.036, dy, 0.038)), 0.0040, sx=0.6, sy=1.0, sz=1.0, mat_idx=1)

# 6. Side brass D-ring seated snugly inside a stitched dark-leather tab along the front gusset!
tab_c = pouch_center + rot_p @ mathutils.Vector((-0.005, -0.064, 0.022))
add_box_mat(bm_b, tab_c, (0.012, 0.014, 0.024), rot_euler=(0.0, 0.16, 0.08), mat_idx=2)
add_torus_ring(bm_b, pouch_center + rot_p @ mathutils.Vector((-0.006, -0.069, 0.006)), 0.0105, 0.0024, rot_euler=(math.pi * 0.5, 0.0, 0.08), maj_seg=16, min_seg=6, mat_idx=1)

mesh_b = bpy.data.meshes.new('custom_belt')
mesh_b.materials.append(mat_cognac)    # slot 0 — warm cognac saddle leather
mesh_b.materials.append(mat_brass)     # slot 1 — burnished forged brass
mesh_b.materials.append(mat_espresso)  # slot 2 — dark espresso trim, loops & strap
bm_b.to_mesh(mesh_b)
bm_b.free()
belt_obj = bpy.data.objects.new('custom_belt', mesh_b)
bpy.context.scene.collection.objects.link(belt_obj)
recalc_normals(belt_obj)
set_smooth(belt_obj)
assign_box_uvs(belt_obj, scale=3.2)
transfer_and_export(belt_obj, body, arm, os.path.join(OUT_DIR, 'custom_belt.glb'))


# ---------------------------------------------------------------------------
# 4. CUSTOM BOOTS — Knee-high cobbler-lasted espresso leather riding boots (ZERO toe-shoe creases!)
# ---------------------------------------------------------------------------
import sys
sys.path.insert(0, os.path.abspath('scripts'))
from boot_last_helper import add_sculpted_boot_foot

def keep_boots(c):
    return 0.108 <= c.z <= 0.365  # calf shaft only — foot is replaced with sculpted almond-toe riding last!

def offset_boots(co):
    if co.z > 0.305:
        t = (co.z - 0.305) / 0.060
        return 0.015 + 0.019 * t  # flared folded riding cuff!
    return 0.013

boots = duplicate_region(body, 'custom_boots', keep_boots, offset_boots, smooth_iters=14, smooth_factor=0.45, solidify=0.005)
decimate_clean(boots, 10000)

# Attach materials BEFORE setting material_index so sole & brass buckles export cleanly!
boots.data.materials.clear()
boots.data.materials.append(mat_espresso)  # slot 0 — espresso saddle leather upper
boots.data.materials.append(mat_brass)     # slot 1 — burnished brass cuff buckles & heel spur
boots.data.materials.append(mat_cognac)    # slot 2 — stacked leather sole & welt

bm_bt = bmesh.new()
bm_bt.from_mesh(boots.data)
for f in bm_bt.faces:
    f.material_index = 0
for side in (1.0, -1.0):
    add_sculpted_boot_foot(bm_bt, side, 'noble', mat_upper=0, mat_sole=2, mat_accent=1)
    cuff_vs = [v.co for v in bm_bt.verts if 0.320 < v.co.z < 0.345 and v.co.x * side > 0.14]
    if cuff_vs:
        ox = max(v.x * side for v in cuff_vs) * side
        oy = sum(v.y for v in cuff_vs) / len(cuff_vs)
        add_box(bm_bt, mathutils.Vector((ox + side * 0.004, oy, 0.332)), (0.012, 0.036, 0.026), mat_idx=1)
bm_bt.to_mesh(boots.data)
bm_bt.free()
boots.data.update()
recalc_normals(boots)
set_smooth(boots)
assign_box_uvs(boots, scale=3.0)
transfer_and_export(boots, body, arm, os.path.join(OUT_DIR, 'custom_boots.glb'))


# ---------------------------------------------------------------------------
# 5. CUSTOM CLOAK — Draped deep pine-green wool shoulder mantle + pleated cape + brass clasps!
# ---------------------------------------------------------------------------
# NOTE: custom_cloak.glb is built by scripts/build_extra_medieval_outfits.py (watertight v4/v5 single-mesh builder).
# Skip legacy cloak export here so ?v=wardrobe25 pine cape is never overwritten!
if False:
    bm_c = bmesh.new()
    CAPE_ROWS = 22
    CAPE_COLS = 36
    cape_grid = []
    for ir in range(CAPE_ROWS):
        t = ir / (CAPE_ROWS - 1)
        z = 1.425 - t * 1.045
        half_w = 0.228 + 0.222 * (t ** 0.85)
        back_y = 0.130 + 0.095 * math.sin(min(1.0, t * 1.25) * math.pi * 0.5) + 0.060 * t
        row_vs = []
        for ic in range(CAPE_COLS):
            u = ic / (CAPE_COLS - 1)
            s = (u - 0.5) * 2.0
            wrap = math.cos(s * math.pi * 0.5)
            edge_curl = (1.0 - wrap) * (0.145 * (1.0 - 0.65 * t))
            pleat = math.sin(s * math.pi * 4.5) * 0.026 * (t ** 0.90)
            x = s * half_w
            y = back_y - edge_curl + pleat
            z_local = z - (0.028 * (1.0 - wrap) * (1.0 - t))
            row_vs.append(bm_c.verts.new((x, y, z_local)))
        cape_grid.append(row_vs)

    for ir in range(CAPE_ROWS - 1):
        for ic in range(CAPE_COLS - 1):
            f = bm_c.faces.new((cape_grid[ir][ic], cape_grid[ir + 1][ic], cape_grid[ir + 1][ic + 1], cape_grid[ir][ic + 1]))
            f.material_index = 0

    # Curved shoulder drape wings resting cleanly OVER gambeson shoulders (zero clipping!)
    for side in (1.0, -1.0):
        wing_rows = []
        for ir in range(9):
            t = ir / 8.0
            row_vs = []
            for ic in range(8):
                v = ic / 7.0
                rx = side * (0.070 + 0.158 * v)
                ry = 0.125 - 0.258 * t - 0.015 * math.sin(t * math.pi)
                rz = 1.400 + 0.068 * math.sin(t * math.pi) - 0.056 * v
                row_vs.append(bm_c.verts.new((rx, ry, rz)))
            wing_rows.append(row_vs)
        for ir in range(8):
            for ic in range(7):
                verts = (wing_rows[ir][ic], wing_rows[ir + 1][ic], wing_rows[ir + 1][ic + 1], wing_rows[ir][ic + 1])
                f = bm_c.faces.new(verts if side > 0 else tuple(reversed(verts)))
                f.material_index = 0

    # Twin gleaming burnished-brass collar clasp medallions (slot 1) + cognac leather chest strap (slot 2)!
    for side in (1.0, -1.0):
        add_uv_sphere(bm_c, mathutils.Vector((side * 0.098, -0.136, 1.372)), 0.024, sx=1.0, sy=0.38, sz=1.0, mat_idx=1, segs=18, rings=10)
    add_box(bm_c, mathutils.Vector((0.0, -0.142, 1.368)), (0.190, 0.009, 0.015), mat_idx=2)

    mesh_c = bpy.data.meshes.new('custom_cloak')
    mesh_c.materials.append(mat_pine)    # slot 0
    mesh_c.materials.append(mat_brass)   # slot 1
    mesh_c.materials.append(mat_cognac)  # slot 2
    bm_c.to_mesh(mesh_c)
    bm_c.free()
    cloak_obj = bpy.data.objects.new('custom_cloak', mesh_c)
    bpy.context.scene.collection.objects.link(cloak_obj)

    sol = cloak_obj.modifiers.new('Sol', 'SOLIDIFY')
    sol.thickness = 0.0045
    sol.offset = 0.0
    bpy.context.view_layer.objects.active = cloak_obj
    bpy.ops.object.modifier_apply(modifier=sol.name)

    recalc_normals(cloak_obj)
    set_smooth(cloak_obj)
    assign_box_uvs(cloak_obj, scale=1.8)
    transfer_and_export(cloak_obj, body, arm, os.path.join(OUT_DIR, 'custom_cloak.glb'))

print("\nCUSTOM NOBLE GAMBESON, TROUSERS, BELT & BOOTS EXPORTED (CLOAK PRESERVED)!")
