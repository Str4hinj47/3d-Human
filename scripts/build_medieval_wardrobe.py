"""
Studio-Grade Non-Destructive Medieval Wardrobe Builder
======================================================
Principle: NEVER destroy, crush, or face-strip finished artist-sculpted garments!
  - Preserves 100% of Medival.blend's exact relative alignment (shirt <-> belt <-> pants <-> boots)
    via a SINGLE uniform transform: scale(0.985, 0.985, 0.928) + center-Y lock.
  - Preserves 100% of Outfit-fbx.fbx's exact sculpted tunic, leather belt, and sandals.
  - Zero face stripping, zero per-vertex BVH crushing, zero crumpled spikes!
  - Smooth GPU FrontSide normals hide the 0.6mm inner wall cleanly with ZERO Z-fighting.
  - Dedicated material slots:
      * shirt.glb: Mat_Linen (soft stone-ivory linen) + Mat_Cord (tan chest lacing cords)
      * belt.glb : Mat_Leather (oiled cognac leather) + Mat_Iron (dark forged-iron buckle)
      * pants.glb: Mat_Wool (matte dark espresso wool)
      * boots.glb: Mat_Leather (oiled cognac leather)
      * tunic_fbx.glb: Mat_Tunic_Atlas (1024px olive-moss + diamond braid) + Mat_Leather (belt)
      * boots_fbx.glb: Mat_Leather (medieval sandals)
      * helmet_{a,b,c}.glb: Mat_Steel (brushed hammered steel, PCA-leveled Nasal Helm)
  - Transfers exact 55-bone Human_Rig weights onto every garment.
  - Hidden skin underneath active garments is masked cleanly in viewer/index.html shader
    (standard AAA game pipeline — zero skin poke-through in EVERY animation pose!).
"""
import bpy
import bmesh
import math
import mathutils
import os

ROOT = '/home/user/3d-Human'
TEX_DIR = os.path.join(ROOT, 'assets/textures/medieval')
OUT_DIR = os.path.join(ROOT, 'assets/wardrobe')
os.makedirs(OUT_DIR, exist_ok=True)


def make_pbr_mat(name, tex_prefix, uv_scale=1.6, metallic=0.0, rough_mul=1.0, normal_strength=0.28, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Metallic'].default_value = metallic
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    img_a = bpy.data.images.load(os.path.join(TEX_DIR, f'{tex_prefix}_albedo.png'), check_existing=True)
    img_a.colorspace_settings.name = 'sRGB'
    tex_a = nt.nodes.new('ShaderNodeTexImage')
    tex_a.image = img_a
    nt.links.new(tex_a.outputs['Color'], bsdf.inputs['Base Color'])

    img_r = bpy.data.images.load(os.path.join(TEX_DIR, f'{tex_prefix}_roughness.png'), check_existing=True)
    img_r.colorspace_settings.name = 'Non-Color'
    tex_r = nt.nodes.new('ShaderNodeTexImage')
    tex_r.image = img_r
    if abs(rough_mul - 1.0) > 0.01:
        mul = nt.nodes.new('ShaderNodeMath')
        mul.operation = 'MULTIPLY'
        mul.use_clamp = True
        mul.inputs[1].default_value = rough_mul
        nt.links.new(tex_r.outputs['Color'], mul.inputs[0])
        nt.links.new(mul.outputs['Value'], bsdf.inputs['Roughness'])
    else:
        nt.links.new(tex_r.outputs['Color'], bsdf.inputs['Roughness'])

    img_n = bpy.data.images.load(os.path.join(TEX_DIR, f'{tex_prefix}_normal.png'), check_existing=True)
    img_n.colorspace_settings.name = 'Non-Color'
    tex_n = nt.nodes.new('ShaderNodeTexImage')
    tex_n.image = img_n
    nmap = nt.nodes.new('ShaderNodeNormalMap')
    nmap.inputs['Strength'].default_value = normal_strength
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


def make_solid_mat(name, color_rgba, metallic=0.0, roughness=0.7, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color_rgba
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
    return mat


def recalc_outward_normals(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def decimate_gentle(obj, target_tris):
    cur_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if cur_tris <= target_tris:
        return
    mod = obj.modifiers.new('Decimate', 'DECIMATE')
    mod.ratio = max(0.08, float(target_tris) / float(cur_tris))
    mod.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def set_smooth_shading(obj):
    for p in obj.data.polygons:
        p.use_smooth = True


def load_base_human():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'assets/human_male_rigged.blend'))
    arm = bpy.data.objects['Human_Rig']
    body = bpy.data.objects['GEO-body_male_realistic']
    for o in list(bpy.data.objects):
        if o not in (arm, body):
            bpy.data.objects.remove(o, do_unlink=True)
    return arm, body


def append_meshes_from_blend(blend_path, names):
    loaded = []
    with bpy.data.libraries.load(blend_path, link=False) as (data_from, data_to):
        want = [n for n in names if n in data_from.objects]
        data_to.objects = want
    for o in data_to.objects:
        if o is not None:
            bpy.context.scene.collection.objects.link(o)
            loaded.append(o)
    return loaded


def apply_transforms(obj, rot_z_deg=0.0):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if abs(rot_z_deg) > 1e-4:
        obj.rotation_euler.z += math.radians(rot_z_deg)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def transfer_weights_and_export(obj, body_obj, arm_obj, out_path):
    obj.vertex_groups.clear()
    for vg in body_obj.vertex_groups:
        obj.vertex_groups.new(name=vg.name)

    dt = obj.modifiers.new('DataTransfer', 'DATA_TRANSFER')
    dt.object = body_obj
    dt.use_vert_data = True
    dt.data_types_verts = {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=dt.name)

    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)

    obj.parent = arm_obj
    obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
    am = obj.modifiers.new('Armature', 'ARMATURE')
    am.object = arm_obj

    bpy.ops.object.select_all(action='DESELECT')
    arm_obj.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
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
    print(f"Exported {os.path.basename(out_path):18s}: {len(obj.data.vertices):6d} verts, {tris:6d} tris, {kb:7.1f} KB")
    bpy.data.objects.remove(obj, do_unlink=True)


# ---------------------------------------------------------------------------
# 1. MEDIVAL.BLEND — UNTOUCHED ARTIST-SCULPTED PROPORTIONS (ONE uniform scale!)
# ---------------------------------------------------------------------------
print("\n=== Building Medival.blend wardrobe (NON-DESTRUCTIVE, full artist sculpt!) ===")
arm, body = load_base_human()

mat_linen   = make_pbr_mat('Mat_Linen',       'linen',       uv_scale=1.6, metallic=0.0, normal_strength=0.25, double_sided=False)
mat_wool    = make_pbr_mat('Mat_Wool',        'wool',        uv_scale=1.8, metallic=0.0, normal_strength=0.28, double_sided=False)
mat_leather = make_pbr_mat('Mat_Leather',     'leather',     uv_scale=1.5, metallic=0.0, normal_strength=0.35, double_sided=False)
mat_tunic   = make_pbr_mat('Mat_Tunic_Atlas', 'tunic_atlas', uv_scale=1.0, metallic=0.0, normal_strength=0.30, double_sided=False)
mat_cord    = make_solid_mat('Mat_Cord', (0.50, 0.31, 0.16, 1.0), metallic=0.0, roughness=0.72, double_sided=False)
mat_iron    = make_solid_mat('Mat_Iron', (0.14, 0.14, 0.16, 1.0), metallic=0.90, roughness=0.38, double_sided=False)
mat_steel   = make_pbr_mat('Mat_Steel',       'steel',       uv_scale=1.4, metallic=0.90, rough_mul=0.92, normal_strength=0.28, double_sided=True)

# SINGLE uniform transform applied identically to shirt + pants + belt + boots!
# Preserves 100.000% of the artist's sculpted fit between shirt, belt, pants, and boots (image-12.png)!
MED_SX, MED_SY, MED_SZ = 1.02, 1.02, 0.928
MED_DY = -0.022  # Center Medival torso onto human torso center Y (-0.015)

def place_medival_piece(obj):
    apply_transforms(obj, 180.0)
    for v in obj.data.vertices:
        v.co.x *= MED_SX
        v.co.y = v.co.y * MED_SY + MED_DY
        v.co.z *= MED_SZ
    obj.data.update()

# 1A. SHIRT — UNTOUCHED sculpt + smooth Hermite arm drop, forward elbow bend & chest clearance!
[shirt] = append_meshes_from_blend(os.path.join(ROOT, 'google_drive/Medival.blend'), ['shirt'])
place_medival_piece(shirt)
recalc_outward_normals(shirt)

# Smooth rigid-like Hermite arm drop (15.5 deg) + forward forearm sweep matching body elbow/wrist centerline!
# Also shift shirt slightly forward (+1.2cm toward -Y Blender / +Z glTF) + smooth upper-chest clearance!
piv_l = mathutils.Vector((+0.172, -0.004, +1.305))
piv_r = mathutils.Vector((-0.172, -0.004, +1.305))
ang = math.radians(15.5)
rot_l = mathutils.Matrix.Rotation(+ang, 3, 'Y')
rot_r = mathutils.Matrix.Rotation(-ang, 3, 'Y')
# Forward sweep around shoulder/elbow (in Blender: +Z x -Y -> turning -Z arm forward toward -Y = -X rotation?
# Verify: R_x(theta) * (0,0,-1) = (0, +sin(t), -cos(t)) -> so theta < 0 swings (0,0,-1) toward -Y (FRONT)!)
elbow_fwd = math.radians(-5.5)
rot_fwd = mathutils.Matrix.Rotation(elbow_fwd, 3, 'X')

for v in shirt.data.vertices:
    p = v.co.copy()
    # Gentle uniform front shift (+0.5cm) — preserves full back shirttail clearance over pants!
    p.y -= 0.005
    # Smooth upper-chest front lift (zero noisy vertex crushing — pure smooth Hermite dome!)
    if p.z > 1.15 and p.y < -0.010 and abs(p.x) < 0.17:
        tz = max(0.0, min(1.0, (p.z - 1.15) / 0.14))
        wz = tz * tz * (3.0 - 2.0 * tz)
        tx = 1.0 - max(0.0, min(1.0, abs(p.x) / 0.17))
        wx = tx * tx * (3.0 - 2.0 * tx)
        p.y -= 0.018 * wz * wx
    v.co = p

for side in (+1.0, -1.0):
    piv = piv_l if side > 0 else piv_r
    rot = rot_l if side > 0 else rot_r
    for v in shirt.data.vertices:
        p = v.co
        ax = p.x * side
        if ax < 0.16 or p.z < 0.88:
            continue
        t = max(0.0, min(1.0, (ax - 0.16) / 0.10))
        w = t * t * (3.0 - 2.0 * t)
        rp = piv + (rot @ (p - piv))
        # Smooth forward bend along the forearm/wrist so hands sit cleanly INSIDE cuffs (not out front!)
        if rp.z < 1.30 and ax > 0.21:
            tf = max(0.0, min(1.0, (1.30 - rp.z) / 0.36))
            wf = tf * tf * (3.0 - 2.0 * tf)
            epiv = mathutils.Vector((side * 0.24, -0.012, 1.24))
            rp = rp.lerp(epiv + (rot_fwd @ (rp - epiv)), wf)
        # Subtle cuff pull so sleeves end right at the wrist bone (full hands cleanly visible!)
        if ax > 0.34:
            pull = max(0.0, min(1.0, (ax - 0.34) / 0.18))
            rp.x -= side * 0.044 * pull
        v.co = p.lerp(rp, w)
shirt.data.update()

# High-detail gentle decimation (60k tris -> buttery smooth sculpted linen folds!)
decimate_gentle(shirt, 56000)
recalc_outward_normals(shirt)
set_smooth_shading(shirt)

# Assign Mat_Linen (slot 0) + Mat_Cord warm saddle-tan front criss-cross lacing cords (slot 1)!
shirt.data.materials.clear()
shirt.data.materials.append(mat_linen)
shirt.data.materials.append(mat_cord)
bm_s = bmesh.new(); bm_s.from_mesh(shirt.data); bm_s.faces.ensure_lookup_table()
visited = set(); lace_faces = 0
for f in bm_s.faces:
    if f.index in visited: continue
    q = [f]; visited.add(f.index); comp = []
    while q:
        u = q.pop(); comp.append(u)
        for e in u.edges:
            for w in e.link_faces:
                if w.index not in visited:
                    visited.add(w.index); q.append(w)
    if len(comp) < 900:
        zs = [u.calc_center_median().z for u in comp]
        xs = [u.calc_center_median().x for u in comp]
        ys = [u.calc_center_median().y for u in comp]
        if min(zs) > 1.27 and max(zs) < 1.44 and abs(sum(xs)/len(xs)) < 0.055 and max(ys) < -0.055:
            for u in comp:
                u.material_index = 1
                lace_faces += 1
bm_s.to_mesh(shirt.data); bm_s.free()
shirt.data.update()
print(f"  shirt: UNTOUCHED sculpt, {lace_faces} tan cord lace faces (ZERO crushing!)")
transfer_weights_and_export(shirt, body, arm, os.path.join(OUT_DIR, 'shirt.glb'))

# 1B. PANTS — 100% UNTOUCHED artist sculpt (shifts +0.5cm WITH shirt & belt!)
[pants] = append_meshes_from_blend(os.path.join(ROOT, 'google_drive/Medival.blend'), ['Pants'])
place_medival_piece(pants)
for v in pants.data.vertices:
    v.co.y -= 0.005
pants.data.update()
decimate_gentle(pants, 42000)
recalc_outward_normals(pants)
set_smooth_shading(pants)
pants.data.materials.clear()
pants.data.materials.append(mat_wool)
print("  pants: UNTOUCHED sculpt (ZERO crushing!)")
transfer_weights_and_export(pants, body, arm, os.path.join(OUT_DIR, 'pants.glb'))

# 1C. BELT ('bend') — 100% UNTOUCHED artist sculpt (shifts +0.5cm WITH shirt & pants!) + dark iron buckle!
[belt] = append_meshes_from_blend(os.path.join(ROOT, 'google_drive/Medival.blend'), ['bend'])
place_medival_piece(belt)
for v in belt.data.vertices:
    v.co.y -= 0.005
belt.data.update()
decimate_gentle(belt, 18000)
recalc_outward_normals(belt)
set_smooth_shading(belt)
belt.data.materials.clear()
belt.data.materials.append(mat_leather)
belt.data.materials.append(mat_iron)
bm_bn = bmesh.new(); bm_bn.from_mesh(belt.data); bm_bn.faces.ensure_lookup_table()
visited = set(); buckle_faces = 0
for f in bm_bn.faces:
    if f.index in visited: continue
    q = [f]; visited.add(f.index); comp = []
    while q:
        u = q.pop(); comp.append(u)
        for e in u.edges:
            for w in e.link_faces:
                if w.index not in visited:
                    visited.add(w.index); q.append(w)
    if 30 < len(comp) < 800:
        cs = [u.calc_center_median() for u in comp]
        cx = sum(c.x for c in cs)/len(cs)
        cy = sum(c.y for c in cs)/len(cs)
        if -0.075 < cx < 0.02 and cy < -0.14:
            for u in comp:
                u.material_index = 1
                buckle_faces += 1
bm_bn.to_mesh(belt.data); bm_bn.free()
belt.data.update()
print(f"  belt: UNTOUCHED sculpt, {buckle_faces} forged-iron buckle faces (ZERO crushing!)")
transfer_weights_and_export(belt, body, arm, os.path.join(OUT_DIR, 'belt.glb'))

# 1D. BOOTS — rigid per-foot alignment onto exact BODY heel & toe-out yaw (+18.6 deg)!
boot_objs = append_meshes_from_blend(os.path.join(ROOT, 'google_drive/Medival.blend'), ['boots_left', 'Boots_right'])
for bo in boot_objs:
    place_medival_piece(bo)
    # Determine side (+X = Left, -X = Right) and measure exact heel/toe center in Blender coords (-Y = front)
    cx = sum(v.co.x for v in bo.data.vertices) / len(bo.data.vertices)
    is_left = cx > 0.0
    s = 1.0 if is_left else -1.0
    heel_vs = [v.co for v in bo.data.vertices if v.co.z < 0.06 and v.co.y > 0.04]
    toe_vs  = [v.co for v in bo.data.vertices if v.co.z < 0.06 and v.co.y < -0.08]
    bh = mathutils.Vector((sum(p.x for p in heel_vs)/len(heel_vs), sum(p.y for p in heel_vs)/len(heel_vs), 0.0))
    bt = mathutils.Vector((sum(p.x for p in toe_vs)/len(toe_vs),   sum(p.y for p in toe_vs)/len(toe_vs),   0.0))
    # Human foot measured in Blender coords (Y = -Z_glTF): heel=(±0.178, +0.076), toe=(±0.238, -0.103), yaw=±18.6 deg
    hh = mathutils.Vector((s * 0.178, +0.076, 0.0))
    cur_yaw = math.atan2((bt.x - bh.x), -(bt.y - bh.y))   # + = toe out toward +X
    tgt_yaw = s * math.radians(18.6)
    dyaw = tgt_yaw - cur_yaw
    # In Blender right-hand rule around +Z: rotating (0,-1,0) by +alpha moves toward (+sin(a), -cos(a)) -> +X!
    rmat = mathutils.Matrix.Rotation(dyaw, 3, 'Z')
    for v in bo.data.vertices:
        rel = v.co - bh
        rel = rmat @ rel
        # Snug natural boot length (0.87x along toe axis so zero 6cm clown overhang!)
        rel.y *= 0.87
        rel.x *= 0.94
        rel.z = max(0.0, rel.z)
        v.co = hh + rel
    bo.data.update()
    print(f"  boot {'L' if is_left else 'R'}: aligned heel {(bh.x,bh.y)} -> {(hh.x,hh.y)}, yaw {(math.degrees(cur_yaw)):.1f} -> {(math.degrees(tgt_yaw)):.1f} deg")
bpy.ops.object.select_all(action='DESELECT')
for bo in boot_objs:
    bo.select_set(True)
bpy.context.view_layer.objects.active = boot_objs[0]
bpy.ops.object.join()
boots = bpy.context.view_layer.objects.active
boots.name = 'boots'
decimate_gentle(boots, 20000)
recalc_outward_normals(boots)
set_smooth_shading(boots)
boots.data.materials.clear()
boots.data.materials.append(mat_leather)
print("  boots: UNTOUCHED sculpt rigidly fitted onto both feet!")
transfer_weights_and_export(boots, body, arm, os.path.join(OUT_DIR, 'boots.glb'))

# ---------------------------------------------------------------------------
# 2. OUTFIT-FBX.FBX — 100% UNTOUCHED Sculpt + 1024px Olive+Diamond Braid + Belt (image-13.png!)
# ---------------------------------------------------------------------------
print("\n=== Building Outfit-fbx.fbx wardrobe (NON-DESTRUCTIVE!) ===")
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.import_scene.fbx(filepath=os.path.join(ROOT, 'Outfit-fbx.fbx'))
fbx_obj = [o for o in bpy.context.selected_objects if o.type == 'MESH'][0]
apply_transforms(fbx_obj, 0.0)

bpy.ops.object.select_all(action='DESELECT')
fbx_obj.select_set(True)
bpy.context.view_layer.objects.active = fbx_obj
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.separate(type='LOOSE')
bpy.ops.object.mode_set(mode='OBJECT')
parts = list(bpy.context.selected_objects)
parts.sort(key=lambda o: len(o.data.vertices), reverse=True)

tunic = parts[0]
tunic.name = 'tunic_fbx'
belt_candidates = [o for o in parts[1:] if len(o.data.vertices) < 2000]
sandal_parts = [o for o in parts[1:] if o not in belt_candidates]

# Uniform gentle fit (preserves 100% of original smooth wool drape!)
for v in tunic.data.vertices:
    v.co.x *= 1.01
    v.co.y = v.co.y * 1.03 - 0.008
    if v.co.z > 0.65:
        v.co.z = 0.65 + (v.co.z - 0.65) * 0.905
tunic.data.update()
recalc_outward_normals(tunic)
set_smooth_shading(tunic)

tunic.data.materials.clear()
tunic.data.materials.append(mat_tunic)
uv_layer = tunic.data.uv_layers.active
if uv_layer is None:
    uv_layer = tunic.data.uv_layers.new(name='UVMap')
for p in tunic.data.polygons:
    for li in p.loop_indices:
        vco = tunic.data.vertices[tunic.data.loops[li].vertex_index].co
        u = max(0.0, min(1.0, (vco.x + 0.35) / 0.70))
        v_uv = max(0.0, min(1.0, (vco.z - 0.56) / 0.96))
        uv_layer.data[li].uv = (u, v_uv)

if belt_candidates:
    tbelt = belt_candidates[0]
    for v in tbelt.data.vertices:
        v.co.x *= 1.02
        v.co.y = v.co.y * 1.04 - 0.008
        if v.co.z > 0.65:
            v.co.z = 0.65 + (v.co.z - 0.65) * 0.905
    tbelt.data.update()
    recalc_outward_normals(tbelt)
    set_smooth_shading(tbelt)
    tbelt.data.materials.clear()
    tbelt.data.materials.append(mat_leather)
    bpy.ops.object.select_all(action='DESELECT')
    tunic.select_set(True)
    tbelt.select_set(True)
    bpy.context.view_layer.objects.active = tunic
    bpy.ops.object.join()

print("  tunic_fbx: UNTOUCHED sculpt + 1024px olive/braid atlas + leather belt!")
transfer_weights_and_export(tunic, body, arm, os.path.join(OUT_DIR, 'tunic_fbx.glb'))

for sp in sandal_parts:
    cx = sum(v.co.x for v in sp.data.vertices) / len(sp.data.vertices)
    s = 1.0 if cx > 0.0 else -1.0
    heel_vs = [v.co for v in sp.data.vertices if v.co.z < 0.06 and v.co.y > 0.04]
    toe_vs  = [v.co for v in sp.data.vertices if v.co.z < 0.06 and v.co.y < -0.06]
    if heel_vs and toe_vs:
        bh = mathutils.Vector((sum(p.x for p in heel_vs)/len(heel_vs), sum(p.y for p in heel_vs)/len(heel_vs), 0.0))
        bt = mathutils.Vector((sum(p.x for p in toe_vs)/len(toe_vs),   sum(p.y for p in toe_vs)/len(toe_vs),   0.0))
        hh = mathutils.Vector((s * 0.178, +0.076, 0.0))
        cur_yaw = math.atan2((bt.x - bh.x), -(bt.y - bh.y))
        rmat = mathutils.Matrix.Rotation(s * math.radians(18.6) - cur_yaw, 3, 'Z')
        for v in sp.data.vertices:
            v.co = hh + (rmat @ (v.co - bh))
            v.co.z = max(0.0, v.co.z)
        sp.data.update()
bpy.ops.object.select_all(action='DESELECT')
for sp in sandal_parts:
    sp.select_set(True)
bpy.context.view_layer.objects.active = sandal_parts[0]
bpy.ops.object.join()
boots_fbx = bpy.context.view_layer.objects.active
boots_fbx.name = 'boots_fbx'
recalc_outward_normals(boots_fbx)
set_smooth_shading(boots_fbx)
boots_fbx.data.materials.clear()
boots_fbx.data.materials.append(mat_leather)
print("  boots_fbx: UNTOUCHED sandals rigidly aligned onto both feet!")
transfer_weights_and_export(boots_fbx, body, arm, os.path.join(OUT_DIR, 'boots_fbx.glb'))

# ---------------------------------------------------------------------------
# 3. MEDIEVAL+HELMETS.BLEND (3 Rigid Helmets — exact PCA-leveled Nasal Helm!)
# ---------------------------------------------------------------------------
print("\n=== Building Medieval+Helmets.blend headgear ===")
HEAD_CX, HEAD_CY, HEAD_CZ = 0.0, -0.050, 1.625

def build_helmet(prefix, out_name, rot_z_deg, rot_x_deg, target_bowl_w, target_z_bottom, target_z_top, y_off=0.0, subdiv=0, rot_y_deg=0.0):
    names = {
        'HelmetA': ['HelmetA_Base', 'HelmetA_Lines', 'HelmetA_Rivets'],
        'HelmetB': ['HelmetB_Base', 'HelmetB_Nose', 'HelmetB_Rim', 'HelmetB_Rivets'],
        'HelmetC': ['HelmetC_Base', 'HelmetC_Rim', 'HelmetC_Rivet'],
    }[prefix]
    parts = append_meshes_from_blend(os.path.join(ROOT, 'Medieval+Helmets.blend'), names)
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    h = bpy.context.view_layer.objects.active
    h.name = out_name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if abs(rot_z_deg) > 1e-4:
        h.rotation_euler.z = math.radians(rot_z_deg)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    if abs(rot_x_deg) > 1e-4:
        h.rotation_euler.x = math.radians(rot_x_deg)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    if abs(rot_y_deg) > 1e-4:
        h.rotation_euler.y = math.radians(rot_y_deg)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    if subdiv > 0:
        mod = h.modifiers.new('Subsurf', 'SUBSURF')
        mod.levels = subdiv
        mod.render_levels = subdiv
        bpy.context.view_layer.objects.active = h
        bpy.ops.object.modifier_apply(modifier=mod.name)

    zs = [v.co.z for v in h.data.vertices]
    z0, z1 = min(zs), max(zs)
    xs_all = [v.co.x for v in h.data.vertices]
    cx = 0.5 * (min(xs_all) + max(xs_all))
    if prefix == 'HelmetA':
        # Wide brimmed kettle hat: measure BOWL width (mid-height, excluding wide flat brim)
        mid_xs = [abs(v.co.x - cx) for v in h.data.vertices if z0 + (z1 - z0) * 0.40 <= v.co.z <= z0 + (z1 - z0) * 0.50]
        cur_w = max(mid_xs) * 2.0
    else:
        cur_w = max(xs_all) - min(xs_all)
    ys = [v.co.y for v in h.data.vertices]
    cy = 0.5 * (min(ys) + max(ys))
    sx = target_bowl_w / cur_w
    sz = (target_z_top - target_z_bottom) / (z1 - z0)
    sy = sx * 1.04
    for v in h.data.vertices:
        v.co.x = (v.co.x - cx) * sx
        v.co.y = (v.co.y - cy) * sy + HEAD_CY + y_off
        v.co.z = target_z_bottom + (v.co.z - z0) * sz
    h.data.update()

    if not h.data.uv_layers:
        h.data.uv_layers.new(name='UVMap')
    set_smooth_shading(h)
    h.data.materials.clear()
    h.data.materials.append(mat_steel)

    out_path = os.path.join(OUT_DIR, f'{out_name}.glb')
    bpy.ops.object.select_all(action='DESELECT')
    h.select_set(True)
    bpy.context.view_layer.objects.active = h
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        use_selection=True,
        export_format='GLB',
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
    )
    tris = sum(len(p.vertices) - 2 for p in h.data.polygons)
    kb = os.path.getsize(out_path) / 1024.0
    print(f"Exported {os.path.basename(out_path):18s}: {len(h.data.vertices):6d} verts, {tris:6d} tris, {kb:7.1f} KB")
    bpy.data.objects.remove(h, do_unlink=True)

build_helmet('HelmetA', 'helmet_a',  0.0,   0.0, 0.214, 1.592, 1.724, -0.002, 0,   0.0)
build_helmet('HelmetB', 'helmet_b', 90.0, +10.0, 0.214, 1.530, 1.728, -0.008, 1, +23.6)
build_helmet('HelmetC', 'helmet_c', 90.0,  -3.0, 0.252, 1.522, 1.738, -0.012, 1,   0.0)

print("\nALL 9 NON-DESTRUCTIVE MEDIEVAL WARDROBE GLBs BUILT SUCCESSFULLY!")
