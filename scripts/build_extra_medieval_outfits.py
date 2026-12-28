"""
Extra Bespoke Medieval Outfits + Fixed Over-Shoulder Cloak Builder
==================================================================
1. Rebuilds `custom_cloak.glb` so the pine-green cape wraps smoothly OVER both shoulders
   (molded directly over the collarbone, traps & deltoids + continuous sweeping pleated cape!).
2. Builds Outfit #2: KNIGHT / MAN-AT-ARMS (4 pieces):
   - knight_cuirass.glb : Fluted brushed steel breastplate & backplate over dark chainmail
                          + steel gorget + articulated shoulder pauldrons + waist faulds & brass trim!
   - knight_greaves.glb : Dark chainmail chausses + steel knee poleyns + shin greaves + sabatons!
   - knight_belt.glb    : Heavy oxblood knight's sword belt + diagonal baldric + forged brass buckle!
   - knight_cape.glb    : Royal crimson wool mantle molded OVER shoulders/pauldrons + gold clasps!
3. Builds Outfit #3: RANGER / WOODSMAN (5 pieces):
   - ranger_coat.glb    : Weathered moss wool & oiled leather riding coat + flared split tails
                          + dark fur-trim collar + leather forearm bracers + brass lacing!
   - ranger_pants.glb   : Earthy walnut twill wool trousers with dark leather knee patches!
   - ranger_belt.glb    : Rugged leather utility belt + chest bandolier strap + twin hip pouches!
   - ranger_boots.glb   : Tall mud-espresso tracker boots with folded cuff & ankle straps!
   - ranger_cloak.glb   : Storm-charcoal wool over-shoulder cape + sculpted rested cowl/hood + bronze clasp!
"""
import bpy
import bmesh
import math
import mathutils
import os

ROOT = '/home/user/3d-Human'
TEX_CUSTOM = os.path.join(ROOT, 'assets/textures/medieval/custom')
TEX_EXTRA = os.path.join(ROOT, 'assets/textures/medieval/extra')
OUT_DIR = os.path.join(ROOT, 'assets/wardrobe')
os.makedirs(OUT_DIR, exist_ok=True)


def make_pbr_mat(name, folder, prefix, uv_scale=1.0, metallic=0.0, rough_mul=1.0, normal_strength=0.5, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Metallic'].default_value = metallic
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    img_a = bpy.data.images.load(os.path.join(folder, f'{prefix}_albedo.png'), check_existing=True)
    img_a.colorspace_settings.name = 'sRGB'
    tex_a = nt.nodes.new('ShaderNodeTexImage'); tex_a.image = img_a
    nt.links.new(tex_a.outputs['Color'], bsdf.inputs['Base Color'])

    # Support both _roughness.png (custom/) and _rough.png (extra/)
    rpath = os.path.join(folder, f'{prefix}_rough.png')
    if not os.path.exists(rpath):
        rpath = os.path.join(folder, f'{prefix}_roughness.png')
    img_r = bpy.data.images.load(rpath, check_existing=True)
    img_r.colorspace_settings.name = 'Non-Color'
    tex_r = nt.nodes.new('ShaderNodeTexImage'); tex_r.image = img_r
    if abs(rough_mul - 1.0) > 0.01:
        mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.use_clamp = True
        mul.inputs[1].default_value = rough_mul
        nt.links.new(tex_r.outputs['Color'], mul.inputs[0])
        nt.links.new(mul.outputs['Value'], bsdf.inputs['Roughness'])
    else:
        nt.links.new(tex_r.outputs['Color'], bsdf.inputs['Roughness'])

    img_n = bpy.data.images.load(os.path.join(folder, f'{prefix}_normal.png'), check_existing=True)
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


def add_box(bm, center, size, mat_idx=0, rot_euler=(0.0, 0.0, 0.0)):
    rot = mathutils.Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    mat = mathutils.Matrix.Translation(center) @ rot @ mathutils.Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    for v in ret['verts']:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_uv_sphere(bm, center, radius, sx=1.0, sy=1.0, sz=1.0, mat_idx=0, segs=14, rings=10):
    mat = mathutils.Matrix.Translation(center) @ mathutils.Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius, matrix=mat)
    for v in ret['verts']:
        for f in v.link_faces:
            f.material_index = mat_idx


def duplicate_region(body, name, keep_face_fn, offset_fn, smooth_iters=14, smooth_factor=0.45, solidify=0.004):
    dup = body.copy()
    dup.data = body.data.copy()
    dup.name = name
    bpy.context.scene.collection.objects.link(dup)

    bm = bmesh.new()
    bm.from_mesh(dup.data)
    bm.faces.ensure_lookup_table()
    to_del = [f for f in bm.faces if not keep_face_fn(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=to_del, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    for v in bm.verts:
        off = offset_fn(v.co)
        v.co += v.normal * off
    for _ in range(smooth_iters):
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=smooth_factor, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bm.to_mesh(dup.data)
    bm.free()
    dup.data.update()

    if solidify > 0:
        sol = dup.modifiers.new('Sol', 'SOLIDIFY')
        sol.thickness = solidify
        sol.offset = 0.0
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier=sol.name)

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


def transfer_and_export(obj, body, arm, out_path, skirt_cfg=None, rigid_fauld_z=None):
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

    if rigid_fauld_z is not None:
        # Solid forged-steel waist faulds / metal skirt: RIGID `hips` weighting (ZERO thigh/leg bend!)
        # CRITICAL: only widen to |x|<0.300 BELOW z<=0.895 so we NEVER catch inner forearm/wrist cuff verts!
        vg_hips = obj.vertex_groups.get('hips') or obj.vertex_groups.new(name='hips')
        vg_spine = obj.vertex_groups.get('spine') or obj.vertex_groups.new(name='spine')
        all_vgs = list(obj.vertex_groups)
        for v in obj.data.vertices:
            co = v.co
            in_skirt = (co.z <= 0.895 and abs(co.x) < 0.300) or (co.z <= rigid_fauld_z + 0.025 and abs(co.x) < 0.220)
            if in_skirt:
                for vg in all_vgs:
                    if vg.name not in ('hips', 'spine'):
                        try:
                            vg.remove([v.index])
                        except RuntimeError:
                            pass
                if co.z <= rigid_fauld_z:
                    try:
                        vg_spine.remove([v.index])
                    except RuntimeError:
                        pass
                    vg_hips.add([v.index], 1.0, 'REPLACE')
                else:
                    t = (co.z - rigid_fauld_z) / 0.025
                    t = t * t * (3.0 - 2.0 * t)
                    vg_hips.add([v.index], 1.0 - t * 0.45, 'REPLACE')
                    vg_spine.add([v.index], t * 0.45, 'REPLACE')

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


def export_cape_clean_skin(obj, arm, out_path):
    """
    Rig over-shoulder capes cleanly to upper torso ONLY (`chest` + `neck` collar blend).
    Eliminates leg/shin/thigh/forearm/hand/pinky/head nearest-vertex weight bleed so the cape
    NEVER bends around the knees, gets grabbed by fingers, or lifts up while walking!
    """
    obj.vertex_groups.clear()
    vg_chest = obj.vertex_groups.new(name='chest')
    vg_neck = obj.vertex_groups.new(name='neck')

    for v in obj.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        r_neck = math.hypot(x, y + 0.01)
        # Smooth neck-to-chest blend strictly on the tall skin-tight standing collar
        if z >= 1.425 and r_neck < 0.115:
            t = max(0.0, min(1.0, (z - 1.425) / 0.070))
            t = t * t * (3.0 - 2.0 * t)
            wn = 0.85 * t
            if wn > 1e-4:
                vg_neck.add([v.index], wn, 'REPLACE')
            vg_chest.add([v.index], 1.0 - wn, 'REPLACE')
        else:
            # Entire shoulder mantle, clasps, hood & hanging pleated back curtain anchor to `chest`
            vg_chest.add([v.index], 1.0, 'REPLACE')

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
    print(f"Exported {os.path.basename(out_path):22s} [clean cape rig]: {len(obj.data.vertices):6d} verts, {tris:6d} tris, {kb:7.1f} KB")
    bpy.data.objects.remove(obj, do_unlink=True)


def waist_ring_at_z(body, z_target, z_tol=0.025, n_ang=56):
    pts = [v.co for v in body.data.vertices if abs(v.co.z - z_target) < z_tol and abs(v.co.x) < 0.22]
    cy = sum(p.y for p in pts) / len(pts)
    radii = [0.0] * n_ang
    for p in pts:
        ang = math.atan2(p.y - cy, p.x)
        idx = int(((ang + math.pi) / (2 * math.pi)) * n_ang) % n_ang
        r = math.hypot(p.x, p.y - cy)
        if r > radii[idx]:
            radii[idx] = r
    for _ in range(5):
        nr = [0.0] * n_ang
        for i in range(n_ang):
            nr[i] = 0.25 * radii[(i - 1) % n_ang] + 0.50 * radii[i] + 0.25 * radii[(i + 1) % n_ang]
        radii = nr
    return 0.0, cy, radii


def dist_along_forearm(c):
    s = 1.0 if c.x >= 0 else -1.0
    p0 = mathutils.Vector((s * 0.295, 0.002, 1.095))
    p1 = mathutils.Vector((s * 0.376, -0.063, 0.890))
    v = p1 - p0
    return (c - p0).dot(v) / (v.length * v.length)


def assign_cape_cyl_uvs(obj, scale_u=2.4, scale_v=1.8):
    """Seamless cylindrical UVs around torso/neck center so zero box-projection seams show on shoulders!"""
    uv_layer = obj.data.uv_layers.active or obj.data.uv_layers.new(name='UVMap')
    for p in obj.data.polygons:
        for li in p.loop_indices:
            co = obj.data.vertices[obj.data.loops[li].vertex_index].co
            ang = math.atan2(co.x, max(1e-4, co.y) if abs(co.y) < 1e-4 else co.y)
            u = (ang / (2.0 * math.pi) + 0.5) * scale_u
            v = co.z * scale_v
            uv_layer.data[li].uv = (u, v)


def add_rolled_collar(bm, center_y=0.026, z_base=1.422, rx=0.082, ry=0.092, tube_r=0.024, segs=36, rings=12, mat_idx=0):
    """Continuous smooth rolled wool collar wrapping the neck base (zero jagged teeth or peeking coat collars!)."""
    ring_vs = []
    for i in range(segs):
        a = (2.0 * math.pi * i) / segs
        dip = -0.018 * max(0.0, -math.sin(a)) ** 2
        cx = math.cos(a) * rx
        cy = center_y + math.sin(a) * ry
        cz = z_base + dip
        nx, ny = math.cos(a), math.sin(a)
        sub = []
        for j in range(rings):
            b = (2.0 * math.pi * j) / rings
            cr = math.cos(b) * tube_r
            cz_off = math.sin(b) * tube_r * 0.90
            sub.append(bm.verts.new((cx + nx * cr, cy + ny * cr, cz + cz_off)))
        ring_vs.append(sub)
    for i in range(segs):
        inext = (i + 1) % segs
        for j in range(rings):
            jnext = (j + 1) % rings
            f = bm.faces.new((ring_vs[i][j], ring_vs[inext][j], ring_vs[inext][jnext], ring_vs[i][jnext]))
            f.material_index = mat_idx


def add_rested_hood(bm, z_top=1.424, back_y0=0.106, depth=0.145, drop=0.175, width=0.128, mat_idx=0):
    """
    Smooth folded rested wool hood anchored directly into the rolled collar ring!
    Includes gentle center drapery folds so it reads as heavy folded cloth, not a rigid triangle.
    """
    ROWS = 16
    SEGS = 24
    grid = []
    for ir in range(ROWS):
        t = ir / (ROWS - 1)
        cz = z_top - drop * (t ** 1.08) + 0.014 * math.sin(t * math.pi)
        cy = back_y0 + depth * (t ** 0.72) + 0.016 * math.sin(t * math.pi)
        rad_x = width * math.sin(max(0.10, (1.0 - t * 0.86)) * math.pi * 0.50)
        rad_z = 0.032 * (1.0 - 0.55 * (t ** 1.3)) + 0.010 * math.sin(t * math.pi)
        rad_y = 0.022 * (1.0 - 0.50 * t)
        row = []
        for j in range(SEGS):
            b = (2.0 * math.pi * j) / SEGS
            x = math.cos(b) * rad_x
            s = math.sin(b)
            # Soft natural longitudinal cloth folds down the hood back
            fold = math.cos(b * 3.0) * 0.0065 * math.sin(t * math.pi)
            y = cy + (s * rad_y + fold if s > 0 else s * rad_y * 0.25)
            z = cz + s * rad_z * 0.50 + 0.008 * (1.0 - t) * (math.cos(b) ** 2)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for ir in range(ROWS - 1):
        for j in range(SEGS):
            jnext = (j + 1) % SEGS
            f = bm.faces.new((grid[ir][j], grid[ir + 1][j], grid[ir + 1][jnext], grid[ir][jnext]))
            f.material_index = mat_idx
    tip_center = bm.verts.new((0.0, back_y0 + depth + 0.008, z_top - drop - 0.006))
    last = grid[-1]
    for j in range(SEGS):
        jnext = (j + 1) % SEGS
        f = bm.faces.new((last[j], tip_center, last[jnext]))
        f.material_index = mat_idx


def add_top_collar_seal(bm, center_y=0.016, inner_rx=0.080, inner_ry=0.090, outer_rx=0.195, outer_ry=0.165, z_inner=1.418, z_outer=1.352, segs=40, mat_idx=0):
    """
    Solid curved wool shoulder yoke skirt sealing the ENTIRE gap between the neck collar
    and the outer shoulder mantle — 100% ZERO hole when viewed straight down from above!
    """
    r_in, r_mid, r_out = [], [], []
    for i in range(segs):
        a = (2.0 * math.pi * i) / segs
        ca, sa = math.cos(a), math.sin(a)
        front_dip = -0.022 * (max(0.0, -sa) ** 2)
        side_drop = -0.018 * (ca ** 2)
        r_in.append(bm.verts.new((ca * inner_rx, center_y + sa * inner_ry, z_inner + front_dip)))
        r_mid.append(bm.verts.new((ca * (0.52 * inner_rx + 0.48 * outer_rx),
                                  center_y + sa * (0.52 * inner_ry + 0.48 * outer_ry),
                                  0.55 * z_inner + 0.45 * z_outer + 0.010 + front_dip + side_drop * 0.5)))
        r_out.append(bm.verts.new((ca * outer_rx, center_y + sa * outer_ry, z_outer + front_dip * 1.15 + side_drop)))
    for i in range(segs):
        inext = (i + 1) % segs
        f1 = bm.faces.new((r_in[i], r_mid[i], r_mid[inext], r_in[inext]))
        f2 = bm.faces.new((r_mid[i], r_out[i], r_out[inext], r_mid[inext]))
        f1.material_index = mat_idx
        f2.material_index = mat_idx


def add_box_sharp(bm, center, size, mat_idx=0, rot_euler=(0.0, 0.0, 0.0)):
    """Add a beveled bar that shades cleanly as forged metal without diagonal twist artifacts."""
    existing = set(bm.faces)
    rot = mathutils.Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    mat = mathutils.Matrix.Translation(center) @ rot @ mathutils.Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    edges = list({e for v in ret['verts'] for e in v.link_edges})
    bmesh.ops.bevel(bm, geom=edges, offset=min(size) * 0.16, segments=1, affect='EDGES', clamp_overlap=True)
    for f in bm.faces:
        if f not in existing:
            f.material_index = mat_idx


def build_over_shoulder_cape(
    body, arm, name, out_path,
    mat_cloth, mat_clasp, mat_strap,
    mantle_offset=0.028, mantle_z_low=1.225, mantle_x_max=0.285,
    cape_len=1.02, cape_top_w=0.282, cape_bot_w=0.470,
    back_y_base=0.168, with_hood=False, mat_trim=None, deltoid_extra=0.014,
    collar_outer_rx=0.195, collar_outer_ry=0.165, clasp_x=0.092
):
    """
    SINGLE-MESH WATERTIGHT OVER-SHOULDER CAPE BUILDER (v4):
    Literally ONE continuous cloth surface radiating directly from the MEASURED human neck ring
    -> rounded upright wool collar -> molded collarbone/trap/deltoid mantle -> sweeping pleated back cape!
    Uses exact body vertex + BVH clearance so ZERO skin, ZERO armor, and ZERO holes can appear
    from ANY angle (top-down, rear-3/4, close-up back, side, OR front!).
    """
    from mathutils.bvhtree import BVHTree
    deps = bpy.context.evaluated_depsgraph_get()
    body_eval = body.evaluated_get(deps)
    mesh_eval = body_eval.to_mesh()
    bvh = BVHTree.FromPolygons([v.co.copy() for v in mesh_eval.vertices], [p.vertices[:] for p in mesh_eval.polygons])
    # Also cache upper-body vertices for fast vertical ray clearance
    neck_vs = [v.co.copy() for v in body.data.vertices if 1.38 <= v.co.z <= 1.44 and abs(v.co.x) < 0.095]
    body_eval.to_mesh_clear()

    # Exact radial clearance helper: push any vertex strictly outside the body surface along ray from (0, cy_ref, z)
    def push_outside_body(x, y, z, pad):
        p = mathutils.Vector((x, y, z))
        hit_loc, hit_nrm, _, hit_dist = bvh.find_nearest(p, 0.25)
        if hit_loc is not None:
            # Check if point is inside body (dot(p - hit, normal) < pad)
            to_p = p - hit_loc
            signed = to_p.dot(hit_nrm)
            if signed < pad:
                p = hit_loc + hit_nrm * pad
        return p

    # Step 1: Measure the REAL cylindrical neck column at z = 1.455..1.485 (exclude chin y < -0.088!)
    neck_vs = [v.co.copy() for v in body.data.vertices if 1.448 <= v.co.z <= 1.492 and abs(v.co.x) < 0.082 and v.co.y > -0.088]
    SEGS = 64
    neck_cy = -0.032
    neck_pts_raw = [0.0] * SEGS
    for v in neck_vs:
        if 1.455 <= v.z <= 1.488:
            ang = math.atan2(v.y - neck_cy, v.x)
            idx = int(((ang + math.pi) / (2.0 * math.pi)) * SEGS) % SEGS
            r = math.hypot(v.x, v.y - neck_cy)
            if r > neck_pts_raw[idx]:
                neck_pts_raw[idx] = r
    for _ in range(6):
        nr = [0.0] * SEGS
        for i in range(SEGS):
            vals = [neck_pts_raw[(i - 1) % SEGS], neck_pts_raw[i], neck_pts_raw[(i + 1) % SEGS]]
            nr[i] = max(0.052, min(0.072, 0.25 * vals[0] + 0.50 * vals[1] + 0.25 * vals[2]))
        neck_pts_raw = nr

    # Step 2: Build ONE continuous watertight radial-to-drape cloth grid with HIGH SKIN-TIGHT STANDING COLLAR!
    bm = bmesh.new()
    mantle_rad_x = collar_outer_rx + 0.072
    mantle_rad_y_front = 0.148
    mantle_rad_y_back = max(back_y_base + 0.015, 0.175)

    MANTLE_RINGS = 13
    grid = []
    for ir in range(MANTLE_RINGS):
        t = ir / (MANTLE_RINGS - 1)
        row = []
        for ia in range(SEGS):
            ang = -math.pi + (2.0 * math.pi * ia) / SEGS
            ca, sa = math.cos(ang), math.sin(ang)
            front_w = max(0.0, -sa)
            back_w = max(0.0, sa)
            side_w = abs(ca)

            # High skin-tight standing collar profile (reaches z=1.504 back/sides, hugs neck tightly!)
            top_collar_z = 1.504 - 0.034 * (front_w ** 1.5) + 0.004 * back_w
            base_collar_z = 1.434 - 0.018 * (front_w ** 1.4) + 0.004 * back_w
            outer_z = 1.335 * front_w + 1.258 * (side_w ** 1.4) + 1.320 * (back_w ** 1.6)
            wsum = max(1e-4, front_w + (side_w ** 1.4) + (back_w ** 1.6))
            outer_z /= wsum

            if ir == 0:
                # Top lip hugs skin-tight high on the upper neck!
                r = neck_pts_raw[ia] + 0.0018
                x = ca * r
                y = neck_cy + sa * r
                z = top_collar_z
                p = push_outside_body(x, y, z, 0.002)
            elif ir == 1:
                # Mid standing collar band hugging snugly
                r = neck_pts_raw[ia] + 0.0032
                x = ca * r
                y = neck_cy + sa * r
                z = top_collar_z * 0.56 + base_collar_z * 0.44
                p = push_outside_body(x, y, z, 0.003)
            elif ir == 2:
                # Base of standing collar turning cleanly out onto traps/shoulders
                r = neck_pts_raw[ia] + 0.012
                x = ca * r
                y = neck_cy + sa * r
                z = base_collar_z + 0.004
                p = push_outside_body(x, y, z, 0.0055)
            else:
                # Continuous shoulder mantle draping smoothly over collarbone/deltoids
                tm = (ir - 2) / (MANTLE_RINGS - 3)
                r_in = neck_pts_raw[ia] + 0.012
                r_out = math.hypot(ca * mantle_rad_x, sa * (mantle_rad_y_back if sa >= 0 else mantle_rad_y_front))
                t_r = tm ** 0.92
                r = r_in * (1.0 - t_r) + r_out * t_r
                x = ca * r
                y = (neck_cy * (1.0 - t_r) + 0.004 * t_r) + sa * r
                z = base_collar_z * (1.0 - tm ** 1.15) + outer_z * (tm ** 1.15)
                z += 0.012 * math.sin(tm * math.pi) * (0.4 + 0.6 * side_w)
                pad = mantle_offset + deltoid_extra * math.exp(-((abs(x) - 0.195) ** 2) / 0.010)
                if back_w > 0.1:
                    pad += 0.010 * back_w
                p = push_outside_body(x, y, z, pad)
                if ir == 3:
                    p.z = max(p.z, base_collar_z - 0.008)
            row.append(bm.verts.new(p))
        grid.append(row)

    # Connect continuous watertight mantle rings (ZERO seam, ZERO hole from ANY angle!)
    for ir in range(MANTLE_RINGS - 1):
        for ia in range(SEGS):
            inext = (ia + 1) % SEGS
            f = bm.faces.new((grid[ir][ia], grid[ir + 1][ia], grid[ir + 1][inext], grid[ir][inext]))
            f.material_index = 0

    # Gentle Laplacian smooth across interior mantle rings ONLY (keeps exact collar lip & outer edge crisp!)
    interior_vs = [v for r in grid[2:-1] for v in r]
    for _ in range(4):
        bmesh.ops.smooth_vert(bm, verts=interior_vs, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Step 3: Stitch the sweeping pleated rear cape curtain DIRECTLY onto the BACK arc of the outer mantle ring!
    # Zero disconnected floating top edge — literally shares the exact same vertices with the shoulder mantle!
    back_indices = [ia for ia in range(SEGS) if math.sin(-math.pi + (2.0 * math.pi * ia) / SEGS) >= -0.06]
    # Order LEFT (-X) -> RIGHT (+X) matching `s = -1 -> +1` so ZERO bowtie twist!!
    back_indices.sort(key=lambda ia: math.cos(-math.pi + (2.0 * math.pi * ia) / SEGS))

    CAPE_ROWS = 18
    cape_grid = [[grid[-1][ia] for ia in back_indices]]
    n_cols = len(back_indices)
    top_pts = [v.co.copy() for v in cape_grid[0]]
    for ir in range(1, CAPE_ROWS):
        t = ir / (CAPE_ROWS - 1)
        row = []
        for ic in range(n_cols):
            u = ic / (n_cols - 1)
            s = (u - 0.5) * 2.0
            p0 = top_pts[ic]
            target_x = s * (cape_top_w + (cape_bot_w - cape_top_w) * (t ** 0.85))
            x = p0.x * (1.0 - t ** 0.72) + target_x * (t ** 0.72)
            # Continuous smooth drop directly off outer shoulder edge (zero sharp corner jump!)
            z = p0.z - t * (p0.z - (1.402 - cape_len))
            pleat = math.sin(s * math.pi * 5.0) * (0.006 + 0.022 * (t ** 0.90)) * (t ** 0.85)
            y = p0.y + 0.072 * math.sin(min(1.0, t * 1.35) * math.pi * 0.5) + 0.055 * t + pleat
            row.append(bm.verts.new((x, y, z)))
        cape_grid.append(row)

    for ir in range(CAPE_ROWS - 1):
        for ic in range(n_cols - 1):
            f = bm.faces.new((cape_grid[ir][ic], cape_grid[ir + 1][ic], cape_grid[ir + 1][ic + 1], cape_grid[ir][ic + 1]))
            f.material_index = 3 if (mat_trim is not None and ir == CAPE_ROWS - 2) else 0

    # Smooth folded rested hood pouch on upper back (Ranger only!)
    if with_hood:
        add_rested_hood(bm, z_top=1.418, back_y0=0.106, depth=0.145, drop=0.175, width=0.128, mat_idx=0)

    # Step 4: Pin BOTH gleaming clasps directly INTO the front cape wool with stitched cloth tabs!
    clasp_positions = []
    front_ring_vs = [v.co for r in grid[4:] for v in r if v.co.y < -0.05]
    for side in (-1.0, 1.0):
        target = mathutils.Vector((side * clasp_x, -0.140, 1.356))
        cands = [p for p in front_ring_vs if abs(p.x - side * clasp_x) < 0.040 and 1.310 < p.z < 1.395]
        if cands:
            anchor = min(cands, key=lambda p: (abs(p.x - target.x) * 2.0 + abs(p.z - target.z) * 1.5, p.y))
            pos = mathutils.Vector((anchor.x, anchor.y - 0.002, anchor.z))
        else:
            pos = target
        clasp_positions.append(pos)
        add_uv_sphere(bm, pos + mathutils.Vector((0.0, 0.006, 0.0)), 0.027, sx=1.08, sy=0.35, sz=1.08, mat_idx=0, segs=16, rings=8)
        add_uv_sphere(bm, pos, 0.022, sx=1.0, sy=0.45, sz=1.0, mat_idx=1, segs=18, rings=10)

    mid = (clasp_positions[0] + clasp_positions[1]) * 0.5
    span = (clasp_positions[1] - clasp_positions[0]).length
    add_box(bm, mid + mathutils.Vector((0.0, -0.006, 0.0)), (span, 0.009, 0.013), mat_idx=2)

    mantle = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    bpy.context.scene.collection.objects.link(mantle)
    mantle.data.materials.append(mat_cloth)  # slot 0
    mantle.data.materials.append(mat_clasp)  # slot 1
    mantle.data.materials.append(mat_strap)  # slot 2
    if mat_trim is not None:
        mantle.data.materials.append(mat_trim)  # slot 3

    bm.to_mesh(mantle.data)
    bm.free()
    mantle.data.update()

    # Solidify for rich heavy wool thickness with rounded edges
    sol = mantle.modifiers.new('Sol', 'SOLIDIFY')
    sol.thickness = 0.006
    sol.offset = 0.0
    bpy.context.view_layer.objects.active = mantle
    bpy.ops.object.modifier_apply(modifier=sol.name)

    recalc_normals(mantle)
    set_smooth(mantle)
    assign_cape_cyl_uvs(mantle, scale_u=2.6, scale_v=1.9)
    export_cape_clean_skin(mantle, arm, out_path)


print("\n=== Rebuilding Custom Noble Over-Shoulder Cloak + Building Knight & Ranger Outfits ===")
arm, body = load_base()

# Materials
mat_pine       = make_pbr_mat('Mat_Pine_Cloak2',     TEX_CUSTOM, 'pine_cloak',      uv_scale=1.0, metallic=0.0, normal_strength=0.45, double_sided=True)
mat_cognac     = make_pbr_mat('Mat_Cognac_Strap',    TEX_CUSTOM, 'cognac_belt',     uv_scale=1.0, metallic=0.0, normal_strength=0.40)
mat_espresso   = make_pbr_mat('Mat_Espresso_Boots',  TEX_CUSTOM, 'espresso_leather',uv_scale=1.0, metallic=0.0, normal_strength=0.45)

mat_steel      = make_pbr_mat('Mat_Brushed_Steel',   TEX_EXTRA,  'brushed_steel',   uv_scale=1.25, metallic=0.93, rough_mul=1.0, normal_strength=1.18)
mat_mail       = make_pbr_mat('Mat_Chainmail',       TEX_EXTRA,  'chainmail',       uv_scale=2.05, metallic=0.84, rough_mul=1.0, normal_strength=1.42)
mat_crimson    = make_pbr_mat('Mat_Crimson_Cape',    TEX_EXTRA,  'crimson_cape',    uv_scale=1.35, metallic=0.0,  normal_strength=1.08, double_sided=True)
mat_bridle     = make_pbr_mat('Mat_Bridle_Leather',  TEX_EXTRA,  'bridle_leather',  uv_scale=1.90, metallic=0.0,  normal_strength=1.15)
mat_oxblood_lt = make_pbr_mat('Mat_Oxblood_Leather', TEX_CUSTOM, 'quilted_oxblood', uv_scale=1.0,  metallic=0.0,  normal_strength=0.45)

mat_moss       = make_pbr_mat('Mat_Ranger_Moss',     TEX_EXTRA,  'ranger_moss',     uv_scale=1.25, metallic=0.0, normal_strength=0.88)
mat_rleather   = make_pbr_mat('Mat_Ranger_Leather',  TEX_EXTRA,  'ranger_leather',  uv_scale=1.50, metallic=0.0, normal_strength=0.95)
mat_walnut     = make_pbr_mat('Mat_Walnut_Wool',     TEX_EXTRA,  'walnut_wool',     uv_scale=1.25, metallic=0.0, normal_strength=0.82)
mat_charcoal   = make_pbr_mat('Mat_Charcoal_Cloak',  TEX_EXTRA,  'charcoal_cloak',  uv_scale=1.25, metallic=0.0, normal_strength=0.88, double_sided=True)

mat_brass      = make_pbr_mat('Mat_Brass_Gold',      TEX_EXTRA,  'forged_brass',    uv_scale=2.10, metallic=0.95, rough_mul=1.0, normal_strength=1.05)
mat_bronze     = make_solid_mat('Mat_Aged_Bronze', (0.58, 0.42, 0.22, 1.0), metallic=0.88, roughness=0.34)
mat_fur        = make_solid_mat('Mat_Dark_Fur', (0.20, 0.16, 0.13, 1.0), metallic=0.0, roughness=0.94)


# ---------------------------------------------------------------------------
# 1. REBUILD `custom_cloak.glb` — Molded pine-green wool mantle OVER shoulders!
# ---------------------------------------------------------------------------
build_over_shoulder_cape(
    body, arm, 'custom_cloak', os.path.join(OUT_DIR, 'custom_cloak.glb'),
    mat_cloth=mat_pine, mat_clasp=mat_brass, mat_strap=mat_cognac,
    mantle_offset=0.028, mantle_z_low=1.225, mantle_x_max=0.285,
    cape_len=1.03, cape_top_w=0.282, cape_bot_w=0.470,
    back_y_base=0.168, with_hood=False, deltoid_extra=0.014,
    collar_outer_rx=0.195, collar_outer_ry=0.165, clasp_x=0.092,
)


# ---------------------------------------------------------------------------
# 2. KNIGHT OUTFIT — Brushed steel plate + chainmail + pauldrons + crimson cape!
# ---------------------------------------------------------------------------
# 2a. knight_cuirass.glb: chainmail sleeves/underlayer + steel breastplate, gorget, pauldrons & waist faulds
def keep_cuirass_base(c):
    ax = abs(c.x)
    if 1.385 < c.z <= 1.418 and ax < 0.086 and c.y > -0.088:
        return True  # internal steel gorget tucked cleanly beneath the tall skin-tight cape collar (zero gold poke-through!)
    if 0.905 <= c.z <= 1.385 and ax < 0.215:
        return True  # torso cuirass
    if 1.075 <= c.z <= 1.375 and 0.16 <= ax <= 0.345:
        return True  # upper arm chainmail
    if ax > 0.22 and c.z < 1.135:
        return dist_along_forearm(c) <= 0.94  # chainmail forearm & steel vambraces!
    return False

def offset_cuirass_base(co):
    ax = abs(co.x)
    if co.z > 1.380 and ax < 0.105:
        return 0.018  # thick rounded steel gorget
    if ax > 0.22:
        return 0.014 if co.z < 1.07 else 0.016  # mail sleeve + snug steel vambrace
    # Barrel-chested sculpted medieval breastplate bulge!
    chest = math.exp(-((co.z - 1.24) ** 2) / 0.016) * (0.014 if co.y < -0.02 else 0.008)
    return 0.022 + chest

cuir = duplicate_region(body, 'knight_cuirass', keep_cuirass_base, offset_cuirass_base, smooth_iters=18, smooth_factor=0.50, solidify=0.005)
decimate_clean(cuir, 18000)
cuir.data.materials.clear()
cuir.data.materials.append(mat_steel)  # slot 0
cuir.data.materials.append(mat_mail)   # slot 1
cuir.data.materials.append(mat_brass)  # slot 2

bm_k = bmesh.new()
bm_k.from_mesh(cuir.data)
for f in bm_k.faces:
    c = f.calc_center_median()
    ax = abs(c.x)
    # Upper arms & elbow crease show dark interlocking chainmail (slot 1), tucked cleanly ABOVE brass elbow cuff!
    if ax > 0.205 and c.z > 1.045:
        if c.z < 1.295 and dist_along_forearm(c) < 0.255:
            f.material_index = 1
        elif c.z >= 1.295:
            f.material_index = 0
        else:
            f.material_index = 0
    elif ax > 0.22 and c.z <= 1.045 and dist_along_forearm(c) < 0.255:
        f.material_index = 1
    # Subtle brass rim trim ONLY along hidden internal gorget top
    elif c.z > 1.416 and ax < 0.115:
        f.material_index = 2
    else:
        f.material_index = 0

# Sculpted layered rigid steel waist faulds / hip tassets flared cleanly for Walk clearance (ZERO leg bending!)
for tier in range(3):
    zt = 0.940 - tier * 0.048
    zb = zt - 0.052
    _, cy_t, r_t = waist_ring_at_z(body, zt, 0.025, 48)
    _, cy_b, r_b = waist_ring_at_z(body, zb, 0.025, 48)
    fl_t = 0.034 + tier * 0.020
    fl_b = 0.048 + tier * 0.026
    ring_t, ring_b = [], []
    for ia in range(48):
        ang = -math.pi + (2 * math.pi * ia) / 48
        rr_t = r_t[ia] + fl_t
        rr_b = r_b[ia] + fl_b
        ring_t.append(bm_k.verts.new((math.cos(ang) * rr_t, cy_t + math.sin(ang) * rr_t, zt)))
        ring_b.append(bm_k.verts.new((math.cos(ang) * rr_b, cy_b + math.sin(ang) * rr_b, zb)))
    for ia in range(48):
        inext = (ia + 1) % 48
        f = bm_k.faces.new((ring_t[ia], ring_b[ia], ring_b[inext], ring_t[inext]))
        f.material_index = 0  # all 3 articulated faulds in brushed dark steel!
    # Thin forged-brass lower rim piping + subtle rivets on each lame (authentic gothic plate!)
    if tier == 2:
        b_ring_pts = [ring_b[ia].co.copy() for ia in range(48)] + [ring_b[0].co.copy()]
        for ia in range(48):
            p_a, p_b = b_ring_pts[ia], b_ring_pts[ia + 1]
            mid_p = (p_a + p_b) * 0.5
            seg_v = p_b - p_a
            if seg_v.length > 1e-4:
                rot = mathutils.Vector((0, 0, 1)).rotation_difference(seg_v.normalized()).to_matrix().to_4x4()
                ret = bmesh.ops.create_cone(bm_k, cap_ends=False, segments=6, radius1=0.0065, radius2=0.0065, depth=seg_v.length * 1.08, matrix=mathutils.Matrix.Translation(mid_p) @ rot)
                for v_r in ret['verts']:
                    for f_r in v_r.link_faces:
                        f_r.material_index = 2
    for ia in range(0, 48, 6):
        rp = ring_t[ia].co.lerp(ring_b[ia].co, 0.50)
        rn = mathutils.Vector((rp.x, rp.y - cy_t, 0.0)).normalized()
        add_uv_sphere(bm_k, rp + rn * 0.003, 0.0055, mat_idx=2, segs=7, rings=5)

# Articulated domed steel shoulder pauldrons (tucked cleanly beneath crimson cape!)
for side in (1.0, -1.0):
    add_uv_sphere(bm_k, mathutils.Vector((side * 0.190, 0.012, 1.318)), 0.058, sx=0.92, sy=1.05, sz=0.78, mat_idx=0, segs=18, rings=12)
    add_uv_sphere(bm_k, mathutils.Vector((side * 0.210, 0.014, 1.272)), 0.054, sx=0.88, sy=1.00, sz=0.60, mat_idx=0, segs=16, rings=10)
    add_uv_sphere(bm_k, mathutils.Vector((side * 0.196, -0.048, 1.325)), 0.011, mat_idx=2, segs=10, rings=8)

# Crisp beveled forged brass center breastplate keel (tapul ridge hugging REAL chest curve!)
def sample_front_y(verts, x0, z0, x_tol=0.018, z_tol=0.016, default_y=-0.155):
    sub = [v.y for v in verts if abs(v.x - x0) <= x_tol and abs(v.z - z0) <= z_tol and v.y < -0.04]
    return min(sub) if sub else default_y

cuir_vs = [v.co.copy() for v in bm_k.verts]
# Helper to sweep a slim rounded/chamfered tube along polyline pts
def add_poly_tube(bm_t, pts, rad, segs=8, mat_idx=0):
    rings = []
    for idx, p in enumerate(pts):
        if idx == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[idx + 1] - pts[idx - 1]).normalized()
        ref = mathutils.Vector((1, 0, 0)) if abs(tan.x) < 0.85 else mathutils.Vector((0, 0, 1))
        n1 = tan.cross(ref).normalized()
        n2 = tan.cross(n1).normalized()
        row = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            row.append(bm_t.verts.new(p + (n1 * math.cos(a) + n2 * math.sin(a)) * rad))
        rings.append(row)
    for idx in range(len(rings) - 1):
        for s in range(segs):
            ns = (s + 1) % segs
            f = bm_t.faces.new((rings[idx][s], rings[idx][ns], rings[idx + 1][ns], rings[idx + 1][s]))
            f.material_index = mat_idx
    for cap, rev in ((rings[0], True), (rings[-1], False)):
        f = bm_t.faces.new(list(reversed(cap)) if rev else cap)
        f.material_index = mat_idx

# 1) Sculpted medial breastplate keel following exact curved chest contour (zero floating bottom!)
keel_pts = []
for zk in [0.955, 0.995, 1.035, 1.075, 1.115, 1.155, 1.195, 1.235, 1.275, 1.315, 1.348]:
    fy = sample_front_y(cuir_vs, 0.0, zk, 0.012, 0.014, -0.155)
    keel_pts.append(mathutils.Vector((0.0, fy - 0.002, zk)))
add_poly_tube(bm_k, keel_pts, 0.0072, segs=6, mat_idx=2)

# 2) Subtle curved brass plackart articulation band hugging exact ribcage front (terminates cleanly at side rivets!)
band_pts = []
for ix in range(-14, 15):
    bx = ix * (0.108 / 14.0)
    bz = 1.105 - 0.014 * (1.0 - (bx / 0.108) ** 2)
    fy = sample_front_y(cuir_vs, bx, bz, 0.008, 0.014, -0.140)
    band_pts.append(mathutils.Vector((bx, fy - 0.0052, bz)))
add_poly_tube(bm_k, band_pts, 0.0050, segs=6, mat_idx=2)

# 3) Upper-chest curved V-collar brass piping framing the breastplate cleanly
for side in (-1.0, 1.0):
    vp = []
    for k in range(7):
        t = k / 6.0
        vx = side * (0.012 + t * 0.105)
        vz = 1.342 - 0.022 * math.sin(t * math.pi * 0.5)
        fy = sample_front_y(cuir_vs, vx, vz, 0.010, 0.014, -0.125)
        vp.append(mathutils.Vector((vx, fy - 0.001, vz)))
    add_poly_tube(bm_k, vp, 0.0046, segs=6, mat_idx=2)

# 4) Flush brass breastplate rivets sampled directly onto actual surface!
for rz in [1.29, 1.19, 1.06, 0.985]:
    for side in (-1.0, 1.0):
        rx = side * (0.105 if rz > 1.10 else 0.095)
        ry = sample_front_y(cuir_vs, rx, rz, 0.012, 0.014, -0.135)
        add_uv_sphere(bm_k, mathutils.Vector((rx, ry - 0.001, rz)), 0.0068, sx=1.0, sy=0.65, sz=1.0, mat_idx=2, segs=8, rings=6)

# 5) Crisp 3D sculpted forearm brass vambrace rims + elbow couter bosses (STRICT per-angle local forearm radius — ZERO hula-hoop!)
for side in (-1.0, 1.0):
    p0 = mathutils.Vector((side * 0.295, 0.002, 1.095))
    p1 = mathutils.Vector((side * 0.376, -0.063, 0.890))
    axis = (p1 - p0).normalized()
    ref = mathutils.Vector((0, 1, 0))
    n1 = axis.cross(ref).normalized()
    n2 = axis.cross(n1).normalized()
    for d_cuff, r_pipe, mat_c in ((0.27, 0.0062, 2), (0.93, 0.0056, 2)):
        cw = p0.lerp(p1, d_cuff)
        ring_vs = []
        for v in cuir_vs:
            dv = v - cw
            proj = dv.dot(axis)
            perp = dv - axis * proj
            if abs(proj) < 0.016 and perp.length < 0.072:
                ring_vs.append(perp)
        n_seg = 24
        r_ang = [0.0] * n_seg
        for perp in ring_vs:
            ang = math.atan2(perp.dot(n2), perp.dot(n1))
            idx = int(((ang + math.pi) / (2.0 * math.pi)) * n_seg) % n_seg
            rl = perp.length
            if rl > r_ang[idx]:
                r_ang[idx] = rl
        # Fallback for any empty bin from neighbor average
        for _ in range(3):
            nr = []
            for i in range(n_seg):
                v0 = r_ang[i]
                nb = [x for x in (r_ang[(i - 1) % n_seg], r_ang[(i + 1) % n_seg]) if x > 0.01]
                nr.append(v0 if v0 > 0.01 else (sum(nb) / len(nb) if nb else 0.045))
            r_ang = nr
        for _ in range(2):
            r_ang = [0.25 * r_ang[(i - 1) % n_seg] + 0.50 * r_ang[i] + 0.25 * r_ang[(i + 1) % n_seg] for i in range(n_seg)]
        c_pts = []
        for i in range(n_seg + 1):
            a = -math.pi + (2.0 * math.pi * (i % n_seg)) / n_seg
            rr = r_ang[i % n_seg] + 0.0022
            c_pts.append(cw + (n1 * math.cos(a) + n2 * math.sin(a)) * rr)
        add_poly_tube(bm_k, c_pts, r_pipe, segs=7, mat_idx=mat_c)
    # Rounded steel elbow couter shell + brass boss on outer elbow
    el_c = p0.lerp(p1, 0.06) + mathutils.Vector((side * 0.026, 0.026, 0.008))
    add_uv_sphere(bm_k, el_c, 0.036, sx=0.85, sy=0.95, sz=0.92, mat_idx=0, segs=12, rings=8)
    add_uv_sphere(bm_k, el_c + mathutils.Vector((side * 0.018, 0.020, 0.0)), 0.011, sx=0.6, sy=0.9, sz=0.9, mat_idx=2, segs=8, rings=6)

# Save finished cuirass waist vertices for millimeter-tight sword belt fitting!
cuir_waist_vs = [v.co.copy() for v in bm_k.verts if 0.910 <= v.co.z <= 0.990 and abs(v.co.x) < 0.215]

bm_k.to_mesh(cuir.data)
bm_k.free()
cuir.data.update()
recalc_normals(cuir)
set_smooth(cuir)
assign_box_uvs(cuir, scale=2.2)
transfer_and_export(cuir, body, arm, os.path.join(OUT_DIR, 'knight_cuirass.glb'), rigid_fauld_z=0.938)

# 2b. knight_greaves.glb: chainmail thighs + steel knee poleyns + shin greaves + ARTICULATED STEEL SABATONS!
import sys
sys.path.insert(0, os.path.abspath('scripts'))
from boot_last_helper import add_sculpted_boot_foot

def keep_greaves(c):
    return 0.108 <= c.z <= 0.96  # leg/shin shaft only — feet replaced with sculpted gothic steel sabatons!

def offset_greaves(co):
    if 0.40 <= co.z <= 0.50:
        return 0.022  # knee poleyn bulge
    if co.z < 0.40:
        return 0.017  # steel shin greave
    return 0.013      # fitted mail thigh

grv = duplicate_region(body, 'knight_greaves', keep_greaves, offset_greaves, smooth_iters=14, smooth_factor=0.46, solidify=0.005)
decimate_clean(grv, 14000)
grv.data.materials.clear()
grv.data.materials.append(mat_steel)  # slot 0
grv.data.materials.append(mat_mail)   # slot 1
grv.data.materials.append(mat_brass)  # slot 2

bm_g = bmesh.new()
bm_g.from_mesh(grv.data)
for f in bm_g.faces:
    c = f.calc_center_median()
    if c.z > 0.512:
        f.material_index = 1  # dark chainmail thighs, tucked cleanly above brass collar!
    else:
        f.material_index = 0  # gleaming steel greaves!

# Sculpted gothic articulated steel sabatons + curved knee poleyn shells + fan wing guards + brass cuffs!
for side in (-1.0, 1.0):
    add_sculpted_boot_foot(bm_g, side, 'knight', mat_upper=0, mat_sole=0, mat_accent=2)
    # Measure exact knee center & radius from greave mesh
    pts_k = [v.co for v in bm_g.verts if 0.42 < v.co.z < 0.50 and v.co.x * side > 0.04]
    if pts_k:
        kx = sum(p.x for p in pts_k) / len(pts_k)
        ky = sum(p.y for p in pts_k) / len(pts_k)
        rk_front = max(abs(p.y - ky) for p in pts_k if p.y < ky) + 0.005
        rk_side = max(abs(p.x - kx) for p in pts_k) + 0.005
        # Anatomically curved 160-deg Gothic poleyn knee shell (replaces clunky egg sphere!)
        P_ROWS, P_COLS = 7, 13
        p_grid = []
        for ir in range(P_ROWS):
            vt = ir / (P_ROWS - 1)
            zz = 0.504 - vt * 0.092
            bulge = 0.015 * math.sin(vt * math.pi)
            row = []
            for ic in range(P_COLS):
                ut = (ic / (P_COLS - 1)) * 2.0 - 1.0
                ang = ut * (math.pi * 0.46)  # sweeps smoothly front-left to front-right
                ridge = 0.008 * math.exp(-((ut) ** 2) / 0.14) * math.sin(vt * math.pi)
                rx = rk_side + bulge * 0.7
                ry = rk_front + bulge + ridge
                px = kx + math.sin(ang) * rx
                py = ky - math.cos(ang) * ry
                row.append(bm_g.verts.new((px, py, zz)))
            p_grid.append(row)
        for ir in range(P_ROWS - 1):
            for ic in range(P_COLS - 1):
                f = bm_g.faces.new((p_grid[ir][ic], p_grid[ir + 1][ic], p_grid[ir + 1][ic + 1], p_grid[ir][ic + 1]))
                f.material_index = 0
        # Slim forged-brass upper & lower poleyn border rims
        add_poly_tube(bm_g, [v.co.copy() for v in p_grid[0]], 0.0046, segs=6, mat_idx=2)
        add_poly_tube(bm_g, [v.co.copy() for v in p_grid[-1]], 0.0046, segs=6, mat_idx=2)
        # Sleek angled fan-shaped outer knee wing guard (classic 15th-century knight silhouette!)
        wing_c = mathutils.Vector((kx + side * (rk_side + 0.010), ky - 0.008, 0.458))
        add_uv_sphere(bm_g, wing_c, 0.036, sx=0.28, sy=1.18, sz=0.92, mat_idx=0, segs=12, rings=8)
        add_uv_sphere(bm_g, wing_c + mathutils.Vector((side * 0.008, 0.0, 0.0)), 0.009, sx=0.55, sy=1.0, sz=1.0, mat_idx=2, segs=8, rings=6)

    # Crisp 3D forged-brass upper greave cuff collar (per-angle real thigh contour — ZERO loose oval!)
    pts_top = [v.co for v in bm_g.verts if 0.494 < v.co.z < 0.518 and v.co.x * side > 0.04]
    if pts_top:
        tx_c = sum(p.x for p in pts_top) / len(pts_top)
        ty_c = sum(p.y for p in pts_top) / len(pts_top)
        n_seg = 28
        r_ang = [0.0] * n_seg
        for p in pts_top:
            ang = math.atan2(p.y - ty_c, p.x - tx_c)
            idx = int(((ang + math.pi) / (2.0 * math.pi)) * n_seg) % n_seg
            rl = math.hypot(p.x - tx_c, p.y - ty_c)
            if rl > r_ang[idx]:
                r_ang[idx] = rl
        for _ in range(3):
            nr = []
            for i in range(n_seg):
                v0 = r_ang[i]
                nb = [x for x in (r_ang[(i - 1) % n_seg], r_ang[(i + 1) % n_seg]) if x > 0.02]
                nr.append(v0 if v0 > 0.02 else (sum(nb) / len(nb) if nb else 0.068))
            r_ang = nr
        for _ in range(3):
            r_ang = [0.25 * r_ang[(i - 1) % n_seg] + 0.50 * r_ang[i] + 0.25 * r_ang[(i + 1) % n_seg] for i in range(n_seg)]
        ring_pts = []
        for i in range(n_seg + 1):
            a = -math.pi + (2.0 * math.pi * (i % n_seg)) / n_seg
            rr = r_ang[i % n_seg] + 0.0018
            ring_pts.append(mathutils.Vector((tx_c + math.cos(a) * rr, ty_c + math.sin(a) * rr, 0.506)))
        add_poly_tube(bm_g, ring_pts, 0.0048, segs=6, mat_idx=2)

    # Crisp vertical brushed-steel shin keel ridge down front of greave into sabaton!
    shin_pts = []
    for zs in [0.415, 0.365, 0.310, 0.255, 0.200, 0.145]:
        s_vs = [v.co for v in bm_g.verts if abs(v.co.z - zs) < 0.018 and v.co.x * side > 0.04]
        if s_vs:
            sx_c = sum(p.x for p in s_vs) / len(s_vs)
            sy_f = min(p.y for p in s_vs)
            shin_pts.append(mathutils.Vector((sx_c, sy_f - 0.003, zs)))
    if len(shin_pts) >= 2:
        add_poly_tube(bm_g, shin_pts, 0.0048, segs=6, mat_idx=2)

bm_g.to_mesh(grv.data)
bm_g.free()
grv.data.update()
recalc_normals(grv)
set_smooth(grv)
assign_box_uvs(grv, scale=2.6)
transfer_and_export(grv, body, arm, os.path.join(OUT_DIR, 'knight_greaves.glb'))

# 2c. knight_belt.glb: rich dark oiled bridle leather + hollow beveled brass frame buckle + studs + sword frog!
cw_cy = sum(p.y for p in cuir_waist_vs) / len(cuir_waist_vs)
r_cw = [0.0] * 52
for p in cuir_waist_vs:
    ang = math.atan2(p.y - cw_cy, p.x)
    idx = int(((ang + math.pi) / (2 * math.pi)) * 52) % 52
    rr = math.hypot(p.x, p.y - cw_cy)
    if rr > r_cw[idx]:
        r_cw[idx] = rr
for _ in range(4):
    r_cw = [max(0.08, 0.25 * r_cw[(i - 1) % 52] + 0.5 * r_cw[i] + 0.25 * r_cw[(i + 1) % 52]) for i in range(52)]

bm_kb = bmesh.new()
BELT_R = []
for iz, dz in enumerate([-0.028, 0.028]):
    row = []
    for ia in range(52):
        ang = -math.pi + (2 * math.pi * ia) / 52
        rr = r_cw[ia] + 0.005
        row.append(bm_kb.verts.new((math.cos(ang) * rr, cw_cy + math.sin(ang) * rr, 0.946 + dz)))
    BELT_R.append(row)
for ia in range(52):
    inext = (ia + 1) % 52
    f = bm_kb.faces.new((BELT_R[0][ia], BELT_R[0][inext], BELT_R[1][inext], BELT_R[1][ia]))
    f.material_index = 0

# Hollow 4-bar beveled forged-brass buckle frame + central tongue prong + keeper loop!
fy_kb = min(v.co.y for v in bm_kb.verts if abs(v.co.x) < 0.025 and v.co.y < 0)
bk_y = fy_kb - 0.011
add_box_sharp(bm_kb, mathutils.Vector((0.0, bk_y, 0.946 + 0.031)), (0.072, 0.013, 0.011), mat_idx=1)
add_box_sharp(bm_kb, mathutils.Vector((0.0, bk_y, 0.946 - 0.031)), (0.072, 0.013, 0.011), mat_idx=1)
add_box_sharp(bm_kb, mathutils.Vector((-0.031, bk_y, 0.946)), (0.011, 0.013, 0.072), mat_idx=1)
add_box_sharp(bm_kb, mathutils.Vector((+0.031, bk_y, 0.946)), (0.011, 0.013, 0.072), mat_idx=1)
add_box_sharp(bm_kb, mathutils.Vector((0.0, bk_y - 0.004, 0.946)), (0.008, 0.009, 0.062), mat_idx=1)  # central tongue prong
add_box_sharp(bm_kb, mathutils.Vector((-0.056, fy_kb - 0.009, 0.946)), (0.012, 0.014, 0.064), mat_idx=1)  # brass keeper loop

# 10 embossed brass belt medallions spaced cleanly around the waist!
for ia in range(52):
    if ia % 5 == 2:
        ang = -math.pi + (2 * math.pi * ia) / 52
        if abs(ang + math.pi * 0.5) < 0.32:
            continue
        rr = r_cw[ia] + 0.014
        add_uv_sphere(bm_kb, mathutils.Vector((math.cos(ang) * rr, cw_cy + math.sin(ang) * rr, 0.946)), 0.010, sx=0.95, sy=0.95, sz=0.95, mat_idx=1, segs=10, rings=6)

# Hanging curved leather belt tail + forged brass chape end-cap (right-front hip, flush against faulds!)
tail_ang = -math.pi * 0.5 + 0.36
tail_x = math.cos(tail_ang) * (r_cw[int(((tail_ang + math.pi) / (2 * math.pi)) * 52) % 52] + 0.014)
tail_y = cw_cy + math.sin(tail_ang) * (r_cw[int(((tail_ang + math.pi) / (2 * math.pi)) * 52) % 52] + 0.014)
add_box_sharp(bm_kb, mathutils.Vector((tail_x, tail_y - 0.005, 0.865)), (0.036, 0.010, 0.135), mat_idx=0)
add_box_sharp(bm_kb, mathutils.Vector((tail_x, tail_y - 0.006, 0.790)), (0.039, 0.012, 0.026), mat_idx=1)

# ==============================================================================
# UPGRADED LEFT-HIP (+X) SWORD HOLDER: double-strap bridle-leather frog, brass
# suspension rings + buckles, AND full sculpted fitted leather scabbard w/ hollow
# mouth, brass locket collar, mid-bands & chape tip — matched to Anduril 1.12m!
# ==============================================================================
scab_mouth_B = mathutils.Vector((0.238, -0.052, 0.868))
scab_dir_B   = mathutils.Vector((0.265, 0.305, -0.915)).normalized()  # mouth -> tip (steep outward-down, clears cape & knee 100%!)
# Crossguard axis orthogonal to blade dir, pitched cleanly along hip tangent
scab_up_ref  = mathutils.Vector((0.0, 0.0, 1.0))
scab_right_B = mathutils.Vector((1.0, 0.0, 0.0))
# Make flat blade face outward-ish (normal roughly along +X so wide crossguard sweeps front-to-back!)
scab_flat_B  = (scab_right_B - scab_dir_B * scab_right_B.dot(scab_dir_B)).normalized()
scab_edge_B  = scab_dir_B.cross(scab_flat_B).normalized()

def scab_pt(along, edge, flat):
    return scab_mouth_B + scab_dir_B * along + scab_edge_B * edge + scab_flat_B * flat

# Sculpted fitted leather scabbard body (length 0.905 m — diamond-oval profile, hollow dark mouth!)
SCAB_LEN = 0.905
SCAB_SEGS = 12
scab_prof = [
    (0.000, 0.032, 0.0145, 0),
    (0.045, 0.031, 0.0140, 0),
    (0.280, 0.029, 0.0132, 0),
    (0.540, 0.026, 0.0120, 0),
    (0.760, 0.022, 0.0108, 0),
    (0.845, 0.018, 0.0095, 0),
    (0.905, 0.010, 0.0060, 0),
]
prev_ring = None
scab_faces_start = len(bm_kb.faces)
for idx_p, (al, ew, fw, mi) in enumerate(scab_prof):
    ring = []
    for k in range(SCAB_SEGS):
        a = (2.0 * math.pi * k) / SCAB_SEGS
        # Slightly pinched edges like authentic diamond-core wooden scabbard wrapped in leather
        ca, sa = math.cos(a), math.sin(a)
        pe = ew * ca
        pf = fw * math.copysign(abs(sa) ** 0.85, sa)
        ring.append(bm_kb.verts.new(scab_pt(al, pe, pf)))
    if prev_ring is not None:
        for k in range(SCAB_SEGS):
            nk = (k + 1) % SCAB_SEGS
            f = bm_kb.faces.new((prev_ring[k], prev_ring[nk], ring[nk], ring[k]))
            f.material_index = mi
    prev_ring = ring
# Inner dark throat wall at mouth so the blade slides visibly INTO a real hollow cavity!
inner_lip = [bm_kb.verts.new(scab_pt(0.002, ew * 0.72 * math.cos(2*math.pi*k/SCAB_SEGS), fw * 0.65 * math.sin(2*math.pi*k/SCAB_SEGS))) for k in range(SCAB_SEGS) for ew, fw in [(0.032, 0.0145)]]
inner_bot = [bm_kb.verts.new(scab_pt(0.075, ew * 0.68 * math.cos(2*math.pi*k/SCAB_SEGS), fw * 0.60 * math.sin(2*math.pi*k/SCAB_SEGS))) for k in range(SCAB_SEGS) for ew, fw in [(0.031, 0.0140)]]
outer_top_ring = bm_kb.verts[-(SCAB_SEGS * 2 + SCAB_SEGS * len(scab_prof)):-(SCAB_SEGS * 2 + SCAB_SEGS * (len(scab_prof)-1))] if False else None
# Build cleanly by grabbing top profile verts directly
tip_v = bm_kb.verts.new(scab_pt(SCAB_LEN + 0.016, 0.0, 0.0))
for k in range(SCAB_SEGS):
    nk = (k + 1) % SCAB_SEGS
    f = bm_kb.faces.new((prev_ring[k], prev_ring[nk], tip_v))
    f.material_index = 1  # forged brass chape tip!
    f2 = bm_kb.faces.new((inner_lip[k], inner_bot[k], inner_bot[nk], inner_lip[nk]))
    f2.material_index = 0

# Forged antique-brass locket collar (mouth), 2 mid-scabbard bands, and chape collar!
for (al0, al1, ew, fw) in [
    (-0.006, 0.056, 0.0355, 0.0172),  # brass locket mouth collar!
    (0.175,  0.205, 0.0328, 0.0158),  # upper suspension band
    (0.460,  0.486, 0.0298, 0.0142),  # mid reinforcement band
    (0.790,  0.905, 0.0225, 0.0115),  # brass chape body!
]:
    r0, r1 = [], []
    for k in range(SCAB_SEGS):
        a = (2.0 * math.pi * k) / SCAB_SEGS
        ca, sa = math.cos(a), math.sin(a)
        pf = math.copysign(abs(sa) ** 0.85, sa)
        t_end = 0.62 if al1 >= 0.90 else 1.0
        r0.append(bm_kb.verts.new(scab_pt(al0, ew * ca, fw * pf)))
        r1.append(bm_kb.verts.new(scab_pt(al1, ew * t_end * ca, fw * t_end * pf)))
    for k in range(SCAB_SEGS):
        nk = (k + 1) % SCAB_SEGS
        f = bm_kb.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
        f.material_index = 1

# Forged brass locket top rim + 2 antique brass suspension rings!
for (r_al, r_rad) in [(0.028, 0.019), (0.190, 0.018)]:
    rc = scab_pt(r_al, -0.044, -0.004)
    ring_pts = [rc + scab_dir_B * (math.cos(2*math.pi*i/14)*r_rad) + scab_edge_B * (math.sin(2*math.pi*i/14)*r_rad) for i in range(15)]
    add_poly_tube(bm_kb, ring_pts, 0.0048, segs=6, mat_idx=1)

# Double angled bridle-leather hanger straps connecting waist belt (+X left hip!) directly to both suspension rings!
belt_ang_f = -0.18
belt_ang_b = +0.26
for (b_ang, r_al) in [(belt_ang_f, 0.028), (belt_ang_b, 0.190)]:
    bi = int(((b_ang + math.pi) / (2 * math.pi)) * 52) % 52
    top_p = mathutils.Vector((math.cos(b_ang) * (r_cw[bi] + 0.013), cw_cy + math.sin(b_ang) * (r_cw[bi] + 0.013), 0.946))
    bot_p = scab_pt(r_al, -0.036, -0.004)
    mid_p = (top_p + bot_p) * 0.5 + mathutils.Vector((0.020, 0.0, 0.0))
    add_poly_tube(bm_kb, [top_p, mid_p, bot_p], 0.0115, segs=6, mat_idx=0)
    # Brass keeper rivet / buckle clasp where strap meets belt & ring!
    add_uv_sphere(bm_kb, top_p + mathutils.Vector((0.008, 0.0, 0.0)), 0.012, sx=0.8, sy=1.1, sz=1.1, mat_idx=1, segs=8, rings=6)
    add_uv_sphere(bm_kb, bot_p + mathutils.Vector((0.008, 0.0, 0.0)), 0.010, sx=0.8, sy=1.0, sz=1.0, mat_idx=1, segs=8, rings=6)

# Print exact glTF Y-up hips-local socket math for viewer/index.html!
hips_head_B = mathutils.Vector((0.0, -0.015, 0.845))
def b2t(v):  # Blender Z-up -> Three.js Y-up
    return mathutils.Vector((v.x, v.z, -v.y))
m_rel_T = b2t(scab_mouth_B - hips_head_B)
d_rel_T = b2t(scab_dir_B).normalized()
e_rel_T = b2t(scab_edge_B).normalized()
f_rel_T = b2t(scab_flat_B).normalized()
print(f"=== SCABBARD SOCKET (hips-local Three.js Y-up) ===")
print(f"  MOUTH: ({m_rel_T.x:.4f}, {m_rel_T.y:.4f}, {m_rel_T.z:.4f})")
print(f"  BLADE_DIR (mouth->tip): ({d_rel_T.x:.4f}, {d_rel_T.y:.4f}, {d_rel_T.z:.4f})")
print(f"  EDGE_DIR (crossguard):  ({e_rel_T.x:.4f}, {e_rel_T.y:.4f}, {e_rel_T.z:.4f})")
print(f"  FLAT_DIR (normal):      ({f_rel_T.x:.4f}, {f_rel_T.y:.4f}, {f_rel_T.z:.4f})")
print(f"  GRIP_ORIGIN (0.114m back from mouth): ({(m_rel_T - d_rel_T*0.114).x:.4f}, {(m_rel_T - d_rel_T*0.114).y:.4f}, {(m_rel_T - d_rel_T*0.114).z:.4f})")

mesh_kb = bpy.data.meshes.new('knight_belt')
mesh_kb.materials.append(mat_bridle)    # slot 0 — pebbled full-grain dark bridle leather!
mesh_kb.materials.append(mat_brass)     # slot 1 — forged brass buckle & hardware!
bm_kb.to_mesh(mesh_kb)
bm_kb.free()
kb_obj = bpy.data.objects.new('knight_belt', mesh_kb)
bpy.context.scene.collection.objects.link(kb_obj)
sol_kb = kb_obj.modifiers.new('Sol', 'SOLIDIFY'); sol_kb.thickness = 0.005
bpy.context.view_layer.objects.active = kb_obj; bpy.ops.object.modifier_apply(modifier=sol_kb.name)
recalc_normals(kb_obj); set_smooth(kb_obj); assign_box_uvs(kb_obj, scale=2.8)
# Weight the ENTIRE sword belt + rigid leather scabbard cleanly to `hips` (NO thigh bending/rubber scabbard!)
kb_obj.vertex_groups.clear()
vg_hips_kb = kb_obj.vertex_groups.new(name='hips')
vg_hips_kb.add([v.index for v in kb_obj.data.vertices], 1.0, 'REPLACE')
kb_obj.parent = arm
kb_obj.matrix_parent_inverse = arm.matrix_world.inverted()
am_kb = kb_obj.modifiers.new('Armature', 'ARMATURE'); am_kb.object = arm
bpy.ops.object.select_all(action='DESELECT')
arm.select_set(True); kb_obj.select_set(True); bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.gltf(
    filepath=os.path.join(OUT_DIR, 'knight_belt.glb'),
    use_selection=True, export_format='GLB', export_apply=True,
    export_yup=True, export_texcoords=True, export_normals=True,
    export_materials='EXPORT', export_image_format='AUTO',
    export_skins=True, export_def_bones=False,
)
print(f"Exported knight_belt.glb       [rigid hips + left scabbard]: {len(kb_obj.data.vertices):6d} verts, {os.path.getsize(os.path.join(OUT_DIR, 'knight_belt.glb'))/1024:7.1f} KB")

# 2d. knight_cape.glb: royal crimson wool mantle molded OVER shoulders & pauldrons + gold trim/clasps!
build_over_shoulder_cape(
    body, arm, 'knight_cape', os.path.join(OUT_DIR, 'knight_cape.glb'),
    mat_cloth=mat_crimson, mat_clasp=mat_brass, mat_strap=mat_brass, mat_trim=mat_brass,
    mantle_offset=0.048, mantle_z_low=1.230, mantle_x_max=0.295,
    cape_len=1.04, cape_top_w=0.292, cape_bot_w=0.510,
    back_y_base=0.180, with_hood=False, deltoid_extra=0.016,
    collar_outer_rx=0.220, collar_outer_ry=0.175, clasp_x=0.095,
)


# ---------------------------------------------------------------------------
# 3. RANGER / WOODSMAN OUTFIT — Moss coat + fur collar + bracers + hooded charcoal cloak!
# ---------------------------------------------------------------------------
# 3a. ranger_coat.glb
def keep_rcoat(c):
    ax = abs(c.x)
    if 1.385 < c.z <= 1.474 and ax < 0.088 and c.y > -0.088:
        return True
    if 0.945 <= c.z <= 1.385 and ax < 0.215:
        return True
    if 1.075 <= c.z <= 1.375 and 0.16 <= ax <= 0.345:
        return True
    if ax > 0.22 and c.z < 1.135:
        return dist_along_forearm(c) <= 1.035
    return False

def offset_rcoat(co):
    ax = abs(co.x)
    if co.z > 1.378 and ax < 0.105:
        return 0.019  # plush fur collar
    if ax > 0.22 and co.z < 1.08:
        return 0.016  # thick leather bracers
    if ax > 0.21:
        return 0.012
    return 0.016

rcoat = duplicate_region(body, 'ranger_coat', keep_rcoat, offset_rcoat, smooth_iters=14, smooth_factor=0.45, solidify=0.004)
decimate_clean(rcoat, 20000)
rcoat.data.materials.clear()
rcoat.data.materials.append(mat_moss)      # slot 0
rcoat.data.materials.append(mat_rleather)  # slot 1
rcoat.data.materials.append(mat_fur)       # slot 2
rcoat.data.materials.append(mat_bronze)    # slot 3

bm_rc = bmesh.new()
bm_rc.from_mesh(rcoat.data)
for f in bm_rc.faces:
    c = f.calc_center_median()
    ax = abs(c.x)
    if c.z > 1.392 and ax < 0.115:
        f.material_index = 2  # dark shearling fur collar!
    elif ax > 0.24 and c.z < 1.075:
        f.material_index = 1  # strapped oiled-leather forearm bracers!
    elif 1.24 < c.z < 1.385 and ax < 0.068 and c.y < -0.05:
        f.material_index = 1  # leather chest yoke
    else:
        f.material_index = 0

# Long tailored split riding coat tails hugging REAL hip/thigh contour (ZERO hollow hoop-skirt gap!)
SK_R = 16
skirt = []
for ir in range(SK_R):
    t = ir / (SK_R - 1)
    z = 0.955 - t * 0.445
    _, cy_z, r_z = waist_ring_at_z(body, z, 0.028, 56)
    ease = 0.022 + 0.048 * (t ** 1.15)  # natural free-hanging split riding coat drape!
    row = []
    for ia in range(56):
        ang = -math.pi + (2 * math.pi * ia) / 56
        pleat = math.sin(ang * 9.0) * 0.005 * (t ** 1.1)
        rr = r_z[ia] + ease + pleat
        row.append(bm_rc.verts.new((math.cos(ang) * rr, cy_z + math.sin(ang) * rr, z)))
    skirt.append(row)
for ir in range(SK_R - 1):
    for ia in range(56):
        inext = (ia + 1) % 56
        ang = -math.pi + (2 * math.pi * ia) / 56
        # Dramatic front + rear riding slits on lower half of coat!
        if ir >= 6 and (abs(ang + math.pi * 0.5) < 0.14 or abs(ang - math.pi * 0.5) < 0.08):
            continue
        f = bm_rc.faces.new((skirt[ir][ia], skirt[ir + 1][ia], skirt[ir + 1][inext], skirt[ir][inext]))
        f.material_index = 1 if ir == SK_R - 2 else 0

# Bronze toggle clasps down coat chest
for zb in [1.33, 1.26, 1.19, 1.12, 1.05]:
    fpts = [v.co for v in bm_rc.verts if abs(v.co.z - zb) < 0.022 and abs(v.co.x) < 0.03 and v.co.y < -0.05]
    if fpts:
        add_uv_sphere(bm_rc, mathutils.Vector((0.0, min(p.y for p in fpts) - 0.004, zb)), 0.009, sx=1.2, sy=0.55, sz=0.85, mat_idx=3, segs=10, rings=8)

bm_rc.to_mesh(rcoat.data)
bm_rc.free()
rcoat.data.update()
recalc_normals(rcoat); set_smooth(rcoat); assign_box_uvs(rcoat, scale=2.1)
transfer_and_export(rcoat, body, arm, os.path.join(OUT_DIR, 'ranger_coat.glb'), skirt_cfg=dict(z_top=0.955, z_bot=0.510, half_w=0.135, max_leg=0.92, split_below_z=0.80))

# 3b. ranger_pants.glb: walnut wool trousers + leather knee patches
def keep_rpants(c):
    return 0.25 <= c.z <= 0.96

rpants = duplicate_region(body, 'ranger_pants', keep_rpants, lambda co: 0.009, smooth_iters=14, smooth_factor=0.45, solidify=0.0035)
decimate_clean(rpants, 16000)
rpants.data.materials.clear()
rpants.data.materials.append(mat_walnut)   # slot 0
rpants.data.materials.append(mat_rleather) # slot 1
bm_rp = bmesh.new(); bm_rp.from_mesh(rpants.data)
for f in bm_rp.faces:
    c = f.calc_center_median()
    if 0.42 < c.z < 0.53 and c.y < -0.015:
        f.material_index = 1  # reinforced tracker knee patches!
    else:
        f.material_index = 0
bm_rp.to_mesh(rpants.data); bm_rp.free(); rpants.data.update()
recalc_normals(rpants); set_smooth(rpants); assign_box_uvs(rpants, scale=2.6)
transfer_and_export(rpants, body, arm, os.path.join(OUT_DIR, 'ranger_pants.glb'))

# 3c. ranger_belt.glb: utility belt + twin hip pouches + diagonal scout bandolier!
_, cy_rb, r_rb = waist_ring_at_z(body, 0.948, 0.03, 52)
bm_rb = bmesh.new()
rb_r = []
for dz in (-0.028, 0.028):
    row = []
    for ia in range(52):
        ang = -math.pi + (2 * math.pi * ia) / 52
        rr = r_rb[ia] + 0.036
        row.append(bm_rb.verts.new((math.cos(ang) * rr * 1.05, cy_rb + math.sin(ang) * rr * 1.03, 0.948 + dz)))
    rb_r.append(row)
for ia in range(52):
    inext = (ia + 1) % 52
    f = bm_rb.faces.new((rb_r[0][ia], rb_r[0][inext], rb_r[1][inext], rb_r[1][ia]))
    f.material_index = 0
fy_rb = min(v.co.y for v in bm_rb.verts if abs(v.co.x) < 0.03 and v.co.y < 0)
add_box(bm_rb, mathutils.Vector((0.0, fy_rb - 0.011, 0.948)), (0.064, 0.016, 0.068), mat_idx=1)
# Twin saddle-leather hip pouches (left + right!)
for side in (-1.0, 1.0):
    add_box(bm_rb, mathutils.Vector((side * 0.205, cy_rb - 0.015, 0.875)), (0.056, 0.095, 0.110), mat_idx=0)
    add_uv_sphere(bm_rb, mathutils.Vector((side * 0.232, cy_rb - 0.015, 0.892)), 0.010, mat_idx=1, segs=8, rings=6)
# Diagonal scout chest bandolier strap from right shoulder to left hip!
for i in range(14):
    t = i / 13.0
    bx = -0.145 + t * 0.305
    bz = 1.365 - t * 0.405
    # Measure torso front Y at bz
    pts_b = [v.co.y for v in body.data.vertices if abs(v.co.z - bz) < 0.03 and abs(v.co.x - bx) < 0.04 and v.co.y < -0.02]
    by = (min(pts_b) if pts_b else -0.115) - 0.028
    add_box(bm_rb, mathutils.Vector((bx, by, bz)), (0.048, 0.012, 0.055), mat_idx=0, rot_euler=(0.0, 0.65, 0.0))

mesh_rb = bpy.data.meshes.new('ranger_belt')
mesh_rb.materials.append(mat_rleather) # slot 0
mesh_rb.materials.append(mat_bronze)   # slot 1
bm_rb.to_mesh(mesh_rb); bm_rb.free()
rb_obj = bpy.data.objects.new('ranger_belt', mesh_rb)
bpy.context.scene.collection.objects.link(rb_obj)
sol_rb = rb_obj.modifiers.new('Sol', 'SOLIDIFY'); sol_rb.thickness = 0.008
bpy.context.view_layer.objects.active = rb_obj; bpy.ops.object.modifier_apply(modifier=sol_rb.name)
recalc_normals(rb_obj); set_smooth(rb_obj); assign_box_uvs(rb_obj, scale=2.8)
transfer_and_export(rb_obj, body, arm, os.path.join(OUT_DIR, 'ranger_belt.glb'))

# 3d. ranger_boots.glb: tall cobbler-lasted tracker boots with bronze cuff buckles!
def keep_rboots(c):
    return 0.108 <= c.z <= 0.395  # calf shaft only — feet replaced with sculpted rugged tracker boot last!

def offset_rboots(co):
    if co.z > 0.335: return 0.016 + 0.020 * ((co.z - 0.335) / 0.060)
    return 0.014

rboots = duplicate_region(body, 'ranger_boots', keep_rboots, offset_rboots, smooth_iters=14, smooth_factor=0.45, solidify=0.005)
decimate_clean(rboots, 10000)
rboots.data.materials.clear()
rboots.data.materials.append(mat_espresso) # slot 0 — dark leather upper
rboots.data.materials.append(mat_rleather) # slot 1 — saddle leather cuff, toe cap & sole
rboots.data.materials.append(mat_bronze)   # slot 2 — bronze cuff buckles
bm_rb2 = bmesh.new(); bm_rb2.from_mesh(rboots.data)
for f in bm_rb2.faces:
    f.material_index = 0  # clean seamless dark espresso leather shaft!
for side in (-1.0, 1.0):
    add_sculpted_boot_foot(bm_rb2, side, 'ranger', mat_upper=0, mat_sole=1, mat_accent=1)
    # Clean smooth sculpted saddle-leather top cuff ring & ankle wrap strap (zero jagged face coloring!)
    for z_ring, r_pad in [(0.362, 0.004), (0.165, 0.003)]:
        rvs = [v.co for v in bm_rb2.verts if abs(v.co.z - z_ring) < 0.018 and v.co.x * side > 0.08]
        if rvs:
            cx_r = sum(p.x for p in rvs) / len(rvs)
            cy_r = sum(p.y for p in rvs) / len(rvs)
            rx_r = max(abs(p.x - cx_r) for p in rvs) + r_pad
            ry_r = max(abs(p.y - cy_r) for p in rvs) + r_pad
            add_uv_sphere(bm_rb2, mathutils.Vector((cx_r, cy_r, z_ring)), 1.0, sx=rx_r, sy=ry_r, sz=0.016, mat_idx=1, segs=22, rings=6)
    cvs = [v.co for v in bm_rb2.verts if 0.34 < v.co.z < 0.37 and v.co.x * side > 0.14]
    if cvs:
        ox = max(v.x * side for v in cvs) * side
        oy = sum(v.y for v in cvs) / len(cvs)
        add_box(bm_rb2, mathutils.Vector((ox + side * 0.005, oy, 0.362)), (0.012, 0.034, 0.025), mat_idx=2)
bm_rb2.to_mesh(rboots.data); bm_rb2.free(); rboots.data.update()
recalc_normals(rboots); set_smooth(rboots); assign_box_uvs(rboots, scale=3.0)
transfer_and_export(rboots, body, arm, os.path.join(OUT_DIR, 'ranger_boots.glb'))

# 3e. ranger_cloak.glb: storm-charcoal hooded cloak draped cleanly OVER both shoulders!
build_over_shoulder_cape(
    body, arm, 'ranger_cloak', os.path.join(OUT_DIR, 'ranger_cloak.glb'),
    mat_cloth=mat_charcoal, mat_clasp=mat_bronze, mat_strap=mat_rleather,
    mantle_offset=0.030, mantle_z_low=1.225, mantle_x_max=0.285,
    cape_len=1.06, cape_top_w=0.282, cape_bot_w=0.485,
    back_y_base=0.170, with_hood=True, deltoid_extra=0.016,
    collar_outer_rx=0.198, collar_outer_ry=0.168, clasp_x=0.094,
)

print("\nALL OVER-SHOULDER CAPES + KNIGHT + RANGER OUTFITS EXPORTED SUCCESSFULLY!")
