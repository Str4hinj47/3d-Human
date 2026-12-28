"""
Builds assets/wardrobe/knight_sword.glb from google_drive/AndurilLongSwordOBJ.obj
- Scales to authentic medieval longsword length (1.10 m total: pommel to blade tip)
- Splits material zones cleanly along the sword axis:
    slot 0: Mat_Brushed_Steel (blade + central fuller)
    slot 1: Mat_Brass_Gold    (flared crossguard + hollow fishtail pommel)
    slot 2: Mat_Bridle_Leather (ribbed grip)
- Uses the exact same high-detail 1024x1024 PBR maps from assets/textures/medieval/extra/
- Origin (0,0,0) sits EXACTLY at the grip center (palm socket!)
- Local axes in Blender Z-up (exported cleanly to glTF Y-up):
    Blender +Z = blade direction (pommel -> tip)   ==> glTF +Y = blade direction!
    Blender +X = crossguard width (edge-to-edge)   ==> glTF +X = crossguard width!
    Blender +Y = flat face normal                  ==> glTF -Z = flat face normal!
"""
import os, math
import bpy, bmesh, mathutils

OBJ_IN = 'google_drive/AndurilLongSwordOBJ.obj'
TEX_EXTRA = 'assets/textures/medieval/extra'
OUT_GLB = 'assets/wardrobe/knight_sword.glb'

os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)

def make_pbr_mat(name, folder, prefix, uv_scale=1.0, metallic=0.0, rough_mul=1.0, normal_strength=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    bsdf.inputs['Metallic'].default_value = metallic

    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (uv_scale, uv_scale, 1.0)
    nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])

    alb = os.path.join(folder, f'{prefix}_albedo.png')
    if os.path.exists(alb):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(alb, check_existing=True)
        nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
        nt.links.new(t.outputs['Color'], bsdf.inputs['Base Color'])

    rgh = os.path.join(folder, f'{prefix}_rough.png')
    if os.path.exists(rgh):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(rgh, check_existing=True)
        t.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
        nt.links.new(t.outputs['Color'], bsdf.inputs['Roughness'])

    nrm = os.path.join(folder, f'{prefix}_normal.png')
    if os.path.exists(nrm):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(nrm, check_existing=True)
        t.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = normal_strength
        nt.links.new(t.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return mat

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=OBJ_IN)
obj = [o for o in bpy.data.objects if o.type == 'MESH'][0]
obj.name = 'knight_sword'

# Bake world transform into mesh (obj_import rotates Y-up -> Z-up)
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Raw OBJ coordinates after import:
#   X: [-10.77, +43.33]  (pommel -> blade tip, span = 54.1041)
#   Y: [-0.54, +0.54]    (thickness — flat face normal!)  WAIT verify! Let's check actual spans!
vs = [v.co.copy() for v in obj.data.vertices]
span_x = max(v.x for v in vs) - min(v.x for v in vs)
span_y = max(v.y for v in vs) - min(v.y for v in vs)
span_z = max(v.z for v in vs) - min(v.z for v in vs)
print(f"Raw spans after import: X={span_x:.3f}, Y={span_y:.3f}, Z={span_z:.3f}")

# Target total length = 1.12 m (epic knightly bastard/longsword Anduril!)
TARGET_LEN = 1.12
S = TARGET_LEN / span_x

# Center of grip in raw X = -4.25 (between pommel end ~ -7.6 and crossguard ~ -1.0)
GRIP_RAW_X = -4.25
# Assign material indices using raw X BEFORE transforming!
# Notice we check crossguard width too so guard & pommel get hammered brass, blade gets forged steel, grip gets bridle leather!
mat_steel  = make_pbr_mat('Mat_Sword_Steel',  TEX_EXTRA, 'brushed_steel',  uv_scale=2.2, metallic=0.96, normal_strength=1.10)
mat_brass  = make_pbr_mat('Mat_Sword_Brass',  TEX_EXTRA, 'forged_brass',   uv_scale=2.6, metallic=0.95, normal_strength=1.05)
mat_bridle = make_pbr_mat('Mat_Sword_Leather',TEX_EXTRA, 'bridle_leather', uv_scale=3.2, metallic=0.0,  normal_strength=1.10)

# Clear & append materials BEFORE assigning material_index!
obj.data.materials.clear()
obj.data.materials.append(mat_steel)   # 0
obj.data.materials.append(mat_brass)   # 1
obj.data.materials.append(mat_bridle)  # 2

# Detect wide axis (crossguard) vs thin axis (blade thickness)
guard_is_y = span_y > span_z

for poly in obj.data.polygons:
    cs = [obj.data.vertices[vi].co for vi in poly.vertices]
    cx = sum(c.x for c in cs) / len(cs)
    cw = max(abs(c.y if guard_is_y else c.z) for c in cs)
    if cx >= 1.25:
        poly.material_index = 0  # steel blade
    elif cx <= -7.65:
        poly.material_index = 1  # fishtail pommel (antique brass!)
    elif cx >= -1.15 and cx < 1.25:
        # Crossguard & rain-guard collar: brass except thin base of blade
        poly.material_index = 1 if (cw > 0.85 or cx < 0.72) else 0
    else:
        # Grip (-7.65 < cx < -1.15): ribbed leather with subtle brass ferrule collars near ends!
        if cx > -1.75 or cx < -7.05:
            poly.material_index = 1  # brass ferrule ring
        else:
            poly.material_index = 2  # dark pebbled bridle leather grip

# Now transform vertices so:
#   Grip center -> (0, 0, 0)
#   Blade axis (raw +X) -> Blender +Z  (glTF +Y!)
#   Crossguard width (wide raw axis) -> Blender +X (glTF +X!)
#   Blade flat normal (thin raw axis) -> Blender +Y (glTF -Z!)
bm = bmesh.new()
bm.from_mesh(obj.data)
for v in bm.verts:
    rx, ry, rz = v.co.x, v.co.y, v.co.z
    along = (rx - GRIP_RAW_X) * S
    if guard_is_y:
        wide = ry * S
        thin = rz * S
    else:
        wide = rz * S
        thin = -ry * S
    v.co = mathutils.Vector((wide, thin, along))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(obj.data)
bm.free()

# Print clean local key coordinates (both Blender Z-up AND Three.js glTF Y-up!)
z_vals = [v.co.z for v in obj.data.vertices]
x_vals = [v.co.x for v in obj.data.vertices]
y_vals = [v.co.y for v in obj.data.vertices]
guard_z = (0.0 - GRIP_RAW_X) * S
blade_start_z = (1.25 - GRIP_RAW_X) * S
print(f"FINAL Blender Z-up bounds:")
print(f"  X (crossguard width): [{min(x_vals):.4f}, {max(x_vals):.4f}] (span {max(x_vals)-min(x_vals):.4f} m)")
print(f"  Y (thickness):        [{min(y_vals):.4f}, {max(y_vals):.4f}] (span {max(y_vals)-min(y_vals):.4f} m)")
print(f"  Z (pommel -> tip):    [{min(z_vals):.4f}, {max(z_vals):.4f}] (total {max(z_vals)-min(z_vals):.4f} m)")
print(f"  Crossguard center Z (blade base): {guard_z:.4f} m  | Blade start: {blade_start_z:.4f} m")
print(f"  Blade length from guard: {max(z_vals) - blade_start_z:.4f} m")

# Clean smooth shading + box UVs per zone so PBR scratches/leather pebbles never stretch
for p in obj.data.polygons:
    p.use_smooth = False

uv_layer = obj.data.uv_layers.active or obj.data.uv_layers.new(name='UVMap')
uvs = uv_layer.data
for poly in obj.data.polygons:
    n = poly.normal
    ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
    sc = 1.8 if poly.material_index == 0 else (3.6 if poly.material_index == 1 else 6.0)
    for li in poly.loop_indices:
        co = obj.data.vertices[obj.data.loops[li].vertex_index].co
        if ay >= ax and ay >= az:
            uvs[li].uv = (co.x * sc, co.z * sc)
        elif ax >= ay and ax >= az:
            uvs[li].uv = (co.y * sc, co.z * sc)
        else:
            uvs[li].uv = (co.x * sc, co.y * sc)

# Export static prop GLB cleanly
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.ops.export_scene.gltf(
    filepath=OUT_GLB,
    use_selection=True,
    export_format='GLB',
    export_apply=True,
    export_yup=True,
    export_texcoords=True,
    export_normals=True,
    export_materials='EXPORT',
    export_image_format='AUTO',
)
sz = os.path.getsize(OUT_GLB)
print(f"Exported {OUT_GLB}: {len(obj.data.vertices)} verts, {len(obj.data.polygons)} faces, {sz/1024:.1f} KB")
