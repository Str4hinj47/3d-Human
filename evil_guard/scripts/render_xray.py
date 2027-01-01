"""X-ray render: skin at partial alpha with an emissive bone proxy drawn inside it.
Usage: XRAY_BLEND=<blend> XRAY_TAG=<prefix> python3 render_xray.py
"""
import bpy, math, os
from mathutils import Vector

SRC = os.environ.get('XRAY_BLEND', '/home/user/work/evil_guard_rigged.blend')
TAGP = os.environ.get('XRAY_TAG', 'new')
OUT = '/home/user/work/renders'

bpy.ops.wm.open_mainfile(filepath=SRC)
ob = bpy.data.objects['EvilGuard']
rig = bpy.data.objects['EvilGuard_Rig']
scene = bpy.context.scene

GROUPS = [
    ('spine',    (0.30, 0.90, 0.45), ('hips', 'spine_01', 'spine_02', 'spine_03')),
    ('headneck', (0.30, 0.90, 0.45), ('neck', 'head')),
    ('plume',    (1.00, 0.30, 0.30), ('plume',)),
    ('clavicle', (0.15, 0.90, 1.00), ('shoulder.L', 'shoulder.R')),
    ('arm',      (1.00, 0.62, 0.10), ('upper_arm.L', 'forearm.L', 'hand.L',
                                      'upper_arm.R', 'forearm.R', 'hand.R')),
    ('leg',      (0.45, 0.55, 1.00), ('thigh.L', 'shin.L', 'foot.L', 'toe.L',
                                       'thigh.R', 'shin.R', 'foot.R', 'toe.R')),
]
gidx = {}
for i, (g, _, names) in enumerate(GROUPS):
    for n in names:
        gidx[n] = i

# ---- skin becomes semi-transparent so the bones inside are visible
mat = ob.data.materials[0]
b = mat.node_tree.nodes.get('Principled BSDF')
b.inputs['Alpha'].default_value = 0.34
mat.blend_method = 'BLEND'
mat.use_backface_culling = False

verts, faces, fmats = [], [], []

def add_cyl(p0, p1, r, mi, rings=10):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    if L < 1e-6:
        return
    d = d / L
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))
    x = ref.cross(d).normalized()
    y = d.cross(x)
    base = len(verts)
    for k in range(rings):                       # two rings of verts, alternating ends
        a = 2 * math.pi * k / rings
        off = x * (r * math.cos(a)) + y * (r * math.sin(a))
        verts.append(tuple(p0 + off))
        verts.append(tuple(p1 + off))
    for k in range(rings):
        i0 = base + 2 * k
        i1 = base + 2 * ((k + 1) % rings)
        faces.append((i0, i1, i1 + 1, i0 + 1))   # side quad
        fmats.append(mi)
    faces.append(tuple(range(base, base + rings, 2)))            # cap at p0
    fmats.append(mi)
    faces.append(tuple(range(base + rings, base + 2 * rings, 2))[::-1])  # cap at p1
    fmats.append(mi)

def add_marker(p, r, mi):
    """octahedron joint marker"""
    p = Vector(p)
    base = len(verts)
    for v in ((r, 0, 0), (-r, 0, 0), (0, r, 0), (0, -r, 0), (0, 0, r), (0, 0, -r)):
        verts.append(tuple(p + Vector(v)))
    for a, b_, c in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4),
                     (0, 2, 5), (2, 1, 5), (1, 3, 5), (3, 0, 5)):
        faces.append((base + a, base + b_, base + c))
        fmats.append(mi)

for nb, b in enumerate(rig.data.bones):
    if b.name == 'root' or b.name not in gidx:
        continue
    mi = gidx[b.name]
    thick = 0.022 if b.name.startswith(('hips', 'spine', 'neck', 'head')) else 0.014
    if b.name == 'plume':
        thick = 0.018
    add_cyl(b.head_local, b.tail_local, thick, mi)
    if b.name.startswith(('shoulder', 'upper_arm', 'forearm', 'thigh', 'shin')):
        add_marker(b.head_local, 0.034, mi)

me = bpy.data.meshes.new('BoneProxy')
me.from_pydata(verts, [], faces)
me.update()
for i, (gname, col, _) in enumerate(GROUPS):
    m = bpy.data.materials.new('bp_' + gname)
    m.use_nodes = True
    n = m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Emission Color'].default_value = (*col, 1)
    n.inputs['Emission Strength'].default_value = 1.6
    n.inputs['Base Color'].default_value = (*col, 1)
    me.materials.append(m)
bo = bpy.data.objects.new('BoneProxy', me)
scene.collection.objects.link(bo)
for i, v in enumerate(fmats):
    me.polygons[i].material_index = v

scene.render.engine = 'CYCLES'
scene.cycles.samples = 12
scene.cycles.device = 'CPU'
scene.render.film_transparent = False
w = scene.world or bpy.data.worlds.new('W')
scene.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.055, 0.065, 0.085, 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0


def cam(name, rot_z, scale, tz, pitch=0.04):
    cd = bpy.data.cameras.new(name)
    cd.type = 'ORTHO'
    cd.ortho_scale = scale
    o = bpy.data.objects.new(name, cd)
    scene.collection.objects.link(o)
    o.location = (math.sin(rot_z) * 4.0, -math.cos(rot_z) * 4.0, tz + 4.0 * math.tan(pitch))
    o.rotation_euler = (math.pi / 2 - pitch, 0.0, rot_z)
    return o


scene.render.resolution_x, scene.render.resolution_y = 760, 960
for tag, rot, scale, tz in (('shoulder_front', 0.0, 0.80, 1.30),
                            ('shoulder_34', math.radians(34), 0.80, 1.30),
                            ('full_front', 0.0, 2.15, 0.95)):
    scene.camera = cam(tag, rot, scale, tz)
    scene.render.filepath = f'{OUT}/xray_{TAGP}_{tag}.png'
    bpy.ops.render.render(write_still=True)
    print('rendered', tag)
