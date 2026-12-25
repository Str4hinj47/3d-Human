"""Builds the loft in Blender (5.x) and bakes its light.

    blender -b -P tools/room/build.py -- <Poly Haven assets folder> <out folder> [samples]

Writes room.glb (raw), shell.npy and props.npy (light arriving at each surface, without the
sun's direct beam, which the app draws live), probe.npy (what a person in the room sees all
round) and view.png, a reference picture. Axes here: windows at -X, camera looks along +Y.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

ASSETS, OUT = map(os.path.abspath, sys.argv[sys.argv.index('--') + 1:][:2])
SAMPLES = int((sys.argv[sys.argv.index('--') + 1:] + ['64'])[2])
os.makedirs(OUT, exist_ok=True)

X, Y, H = 7.0, 11.0, 5.0  # half width, half length, height
SILL, TOP = 0.45, 4.3
BAYS, BAY, PITCH = 5, 3.1, 4.2
SUN = Vector((-0.86, -0.40, 0.34)).normalized()  # towards the sun

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'


def image(path, color):
    i = bpy.data.images.load(path, check_existing=True)
    i.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
    return i


def surface(name, texture=None, paint=None, amount=0.0, color=(0.5, 0.5, 0.5), rough=0.6, gain=1.0):
    """A scanned Poly Haven material, optionally painted over."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value = rough
    b.inputs['Base Color'].default_value = (*color, 1)
    if texture:
        stem = os.path.join(ASSETS, texture, '2k', texture)
        base = image(stem + '_diff_2k.jpg', True)
        if paint or gain != 1:
            px = np.empty(base.size[0] * base.size[1] * 4, np.float32)
            base.pixels.foreach_get(px)
            px = px.reshape(-1, 4)
            rgb = px[:, :3] * gain
            if paint:
                rel = px[:, :3].mean(1, keepdims=True) / px[:, :3].mean()
                rgb = rgb * (1 - amount) + np.array(paint) * (0.72 + 0.28 * rel) * amount
            px[:, :3] = np.clip(rgb, 0, 1)
            new = bpy.data.images.new(name, *base.size)
            new.pixels.foreach_set(px.ravel())
            new.filepath_raw = os.path.join(OUT, name + '.png')
            new.file_format = 'PNG'
            new.save()
            base = new
        n1 = t.nodes.new('ShaderNodeTexImage'); n1.image = base
        n2 = t.nodes.new('ShaderNodeTexImage'); n2.image = image(stem + '_nor_gl_2k.jpg', False)
        n3 = t.nodes.new('ShaderNodeTexImage'); n3.image = image(stem + '_arm_2k.jpg', False)
        nm = t.nodes.new('ShaderNodeNormalMap')
        sp = t.nodes.new('ShaderNodeSeparateColor')
        t.links.new(n1.outputs[0], b.inputs['Base Color'])
        t.links.new(n2.outputs[0], nm.inputs[1])
        t.links.new(nm.outputs[0], b.inputs['Normal'])
        t.links.new(n3.outputs[0], sp.inputs[0])
        t.links.new(sp.outputs[1], b.inputs['Roughness'])
    return m


MAT = {
    'floor': surface('floor', 'plastered_wall_04', gain=0.86),
    'brick': surface('brick', 'brick_wall_09', paint=(0.88, 0.865, 0.83), amount=0.86),
    'plaster': surface('plaster', 'painted_plaster_wall', paint=(0.87, 0.85, 0.815), amount=0.75),
    'planks': surface('planks', 'weathered_planks', gain=1.5),
    'timber': surface('timber', 'rough_wood', gain=1.0),
    'steel': surface('steel', color=(0.018, 0.018, 0.02), rough=0.45),
    'stone': surface('stone', 'concrete_wall_008', paint=(0.6, 0.585, 0.56), amount=0.7),
    'skirt': surface('skirt', color=(0.6, 0.585, 0.55), rough=0.5),
    'rug': surface('rug', 'curly_teddy_natural', gain=0.95),
}
SCALE = {'floor': 3.6, 'brick': 1.9, 'plaster': 3.0, 'planks': 2.0, 'timber': 1.2, 'stone': 3.0, 'steel': 1, 'skirt': 1, 'rug': 0.6}
shell = []


def box(kind, lo, hi, skip='', along='z'):
    """A box with texture coordinates in metres. skip: faces nobody can see."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    faces = {'-x': (0, 1, 3, 2), '+x': (4, 6, 7, 5), '-y': (0, 4, 5, 1), '+y': (2, 3, 7, 6), '-z': (0, 2, 6, 4), '+z': (1, 5, 7, 3)}
    keep = {k: f for k, f in faces.items() if k not in skip.split()}
    me = bpy.data.meshes.new(kind)
    me.from_pydata(v, [], list(keep.values()))
    uv = me.uv_layers.new(name='UVMap').uv
    s = SCALE[kind]
    for poly, k in zip(me.polygons, keep):
        for li in poly.loop_indices:
            x, y, z = v[me.loops[li].vertex_index]
            a, b = {'x': (y, z), 'y': (x, z), 'z': (x, y)}[k[1]]
            if along == 'x':  # wood grain runs the length of the beam
                a, b = {'x': (y, z), 'y': (z, x), 'z': (y, x)}[k[1]]
            uv[li].vector = (a / s, b / s)
    me.materials.append(MAT[kind])
    o = bpy.data.objects.new(kind, me)
    scene.collection.objects.link(o)
    shell.append(o)
    return o


T = 0.42  # window wall
box('floor', (-X, -Y, -0.2), (X, Y, 0), '-x +x -y +y -z')
box('planks', (-X, -Y, H), (X, Y, H + 0.1), '-x +x -y +y +z')
box('plaster', (X, -Y, 0), (X + 0.2, Y, H), '+x -y +y -z +z')
box('brick', (-X, Y, 0), (X, Y + 0.2, H), '-x +x +y -z +z')
box('brick', (-X, -Y - 0.2, 0), (X, -Y, H), '-x +x -y -z +z')
box('plaster', (-X - T, -Y, 0), (-X, Y, SILL), '-x -y +y -z')
box('plaster', (-X - T, -Y, TOP), (-X, Y, H), '-x -y +y +z')
edges = [-Y]
centres = [(i - (BAYS - 1) / 2) * PITCH for i in range(BAYS)]
for c in centres:
    edges += [c - BAY / 2, c + BAY / 2]
edges.append(Y)
for a, b in zip(edges[::2], edges[1::2]):
    box('plaster', (-X - T, a, SILL), (-X, b, TOP), '-x -z +z')
for c in centres:
    box('stone', (-X - T, c - BAY / 2 - 0.04, SILL), (-X + 0.07, c + BAY / 2 + 0.04, SILL + 0.045), '-x')
    f = -X - 0.26  # steel window: frame, bars
    y0, y1, z0, z1 = c - BAY / 2, c + BAY / 2, SILL + 0.045, TOP
    for a in (y0, y1 - 0.06):
        box('steel', (f - 0.03, a, z0), (f + 0.03, a + 0.06, z1))
    for z in (z0, z1 - 0.06):
        box('steel', (f - 0.03, y0, z), (f + 0.03, y1, z + 0.06))
    for i in (1, 2, 3):
        a = y0 + (y1 - y0) * i / 4
        w = 0.022 if i == 2 else 0.013
        box('steel', (f - 0.02, a - w, z0), (f + 0.02, a + w, z1))
    for i in range(1, 5):
        z = z0 + (z1 - z0) * i / 5
        box('steel', (f - 0.02, y0, z - 0.013), (f + 0.02, y1, z + 0.013))
for i in range(11):  # joists across, on two steel girders
    y = -Y + 1.0 + i * 2.0
    box('timber', (-X, y - 0.07, H - 0.26), (X, y + 0.07, H), '-x +x +z', 'x')
for x in (3.6,):
    box('steel', (x - 0.09, -Y, H - 0.29), (x + 0.09, Y, H - 0.26), '-y +y')
    box('steel', (x - 0.012, -Y, H - 0.52), (x + 0.012, Y, H - 0.29), '-y +y')
    box('steel', (x - 0.09, -Y, H - 0.55), (x + 0.09, Y, H - 0.52), '-y +y')
    for y in (-6.3, 0, 6.3):
        box('steel', (x - 0.075, y - 0.09, 0), (x - 0.055, y + 0.09, H - 0.55), '-z +z')
        box('steel', (x + 0.055, y - 0.09, 0), (x + 0.075, y + 0.09, H - 0.55), '-z +z')
        box('steel', (x - 0.055, y - 0.008, 0), (x + 0.055, y + 0.008, H - 0.55), '-z +z')
        box('steel', (x - 0.15, y - 0.15, 0), (x + 0.15, y + 0.15, 0.02), '-z')
box('skirt', (X - 0.02, -Y, 0), (X, Y, 0.16), '+x -y +y -z')
box('skirt', (-X, Y - 0.02, 0), (X, Y, 0.16), '+y -x +x -z')
box('skirt', (-X, -Y, 0), (X, -Y + 0.02, 0.16), '-y -x +x -z')
box('skirt', (-X, -Y, 0), (-X + 0.02, Y, 0.16), '-x -y +y -z')
box('rug', (-4.9, 6.0, 0), (-1.1, 9.0, 0.022), '-z')
box('stone', (4.78, 5.08, 0), (5.22, 5.52, 1.05), '-z')

bpy.ops.object.select_all(action='DESELECT')
for o in shell:
    o.select_set(True)
bpy.context.view_layer.objects.active = shell[0]
bpy.ops.object.join()
room = shell[0]
room.name = 'shell'

# ---------------------------------------------------------------- furniture

props, plants = [], []


def place(name, at, turn=0, scale=1.0, plant=False, only=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, name, '1k', name + '_1k.gltf'))
    new = [o for o in bpy.data.objects if o not in before]
    m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Scale(scale, 4)
    for o in new:
        if o.type != 'MESH' or (only and only not in o.name):
            bpy.data.objects.remove(o)
            continue
        w = o.matrix_world.copy()
        if only:
            w.translation = (0, 0, 0)
        o.parent = None
        o.data = o.data.copy()
        o.data.transform(m @ w)
        o.matrix_world = Matrix()
        while len(o.data.uv_layers) > 1:
            o.data.uv_layers.remove(o.data.uv_layers[-1])
        o.data.uv_layers[0].name = 'UVMap'
        (plants if plant and any(k in o.name for k in ('leaves', 'plant_04_plant', 'stem', 'pachira')) else props).append(o)


def rest(x, y, top):
    """Height of the first surface below `top`, to stand things on."""
    bpy.context.view_layer.update()
    hit = scene.ray_cast(bpy.context.evaluated_depsgraph_get(), (x, y, top), (0, 0, -1))
    return hit[1].z


place('sofa_02', (-3.0, 8.75, 0.02), 0, 1.15)
place('mid_century_lounge_chair', (-1.35, 7.05, 0.02), -52)
place('industrial_coffee_table', (-3.0, 7.2, 0.02), 0)
place('steel_frame_shelves_03', (1.6, 10.68, 0), 0)
for name, x, top, turn, size in (('ceramic_vase_02', 1.0, 2.28, 0, 1), ('ceramic_vase_04', 2.4, 1.75, 40, 1), ('marble_bust_01', 2.45, 1.3, -20, 0.8),
                                 ('ceramic_vase_04', 1.25, 1.2, 0, 0.8), ('ceramic_vase_02', 2.5, 0.7, 0, 0.9)):
    place(name, (x, 10.66, rest(x, 10.66, top)), turn, size)
place('potted_plant_04', (2.1, 10.66, rest(2.1, 10.66, 2.28)), 0, 1.3, True)
place('potted_plant_04', (-2.9, 7.2, rest(-2.9, 7.2, 1.5)), 0, 1.0, True)
place('wooden_stool_01', (6.2, 1.8, 0), 20)
place('Ottoman_01', (5.9, -4.5, 0), 80)
place('marble_bust_01', (5.0, 5.3, 1.05), 60, 1.3)
place('potted_plant_02', (-6.1, 9.9, 0.0), 40, 1.6, True)
place('potted_plant_01', (0.0, 10.35, 0), 10, 1.5, True)
place('potted_plant_02', (6.1, 9.8, 0), 160, 1.7, True)
place('potted_plant_01', (-6.35, -0.05, 0), 90, 1.35, True)
place('potted_plant_02', (-6.2, -8.4, 0), 200, 1.4, True)
for y in (-4.2, 0, 4.2):
    place('hanging_industrial_lamp', (0.4, y, H - 0.92), 0, 0.72)
for o in props + plants:  # soil, pebbles and leaves carry far more detail than anyone can see here
    ratio = 0.06 if 'dirt' in o.name else 0.08 if 'pebbles' in o.name else 0.5 if '01_leaves' in o.name else 0.3 if 'bust' in o.name or 'coffee' in o.name else 1
    if ratio < 1:
        o.modifiers.new('less', 'DECIMATE').ratio = ratio
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier='less')

bpy.context.view_layer.update()
for o in props + plants:
    lo = [min(v.co[i] for v in o.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in o.data.vertices) for i in range(3)]
    print('PROP', o.name, [round(x, 2) for x in lo], [round(x, 2) for x in hi], len(o.data.polygons), [m.name for m in o.data.materials])


def join(objects, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    objects[0].name = name
    return objects[0]


props = join(props, 'props')
plants = join(plants, 'plants')


def unwrap(o, margin, angle):
    layer = o.data.uv_layers.new(name='Light')
    o.data.uv_layers.active = layer
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0, correct_aspect=False, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    o.data.uv_layers['UVMap'].active_render = True


unwrap(room, 0.0015, 40)
unwrap(props, 0.0015, 66)

# ---------------------------------------------------------------- light

world = scene.world = bpy.data.worlds.new('World')
world.use_nodes = True
sky = image(os.path.join(ASSETS, 'sky.exr'), False)
t = world.node_tree
bg = next(n for n in t.nodes if n.type == 'BACKGROUND')
env = t.nodes.new('ShaderNodeTexEnvironment')
env.image = sky
t.links.new(env.outputs[0], bg.inputs[0])
bg.inputs[1].default_value = 1.0
lamp = bpy.data.lights.new('sun', 'SUN')
lamp.energy = 12.0
lamp.color = (1.0, 0.80, 0.56)
lamp.angle = math.radians(1.2)
sun = bpy.data.objects.new('sun', lamp)
sun.rotation_mode = 'QUATERNION'
sun.rotation_quaternion = SUN.to_track_quat('Z', 'Y')
scene.collection.objects.link(sun)
for c in centres:  # tells Cycles where the sky comes in
    p = bpy.data.lights.new('portal', 'AREA')
    p.shape = 'RECTANGLE'
    p.size, p.size_y = TOP - SILL, BAY
    p.cycles.is_portal = True
    o = bpy.data.objects.new('portal', p)
    o.location = (-X - T, c, (TOP + SILL) / 2)
    o.rotation_euler = (0, -math.pi / 2, 0)
    scene.collection.objects.link(o)

c = scene.cycles
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 8, 6, 3, 32
c.sample_clamp_indirect = 6
c.caustics_reflective = c.caustics_refractive = False
c.use_adaptive_sampling = False
c.use_denoising = False


def picture(name, cam, w, h, samples):
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = w, h
    c.samples = samples
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.filepath = os.path.join(OUT, name + '.exr')
    bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(scene.render.filepath)
    i.colorspace_settings.name = 'Non-Color'
    px = np.empty(w * h * 4, np.float32)
    i.pixels.foreach_get(px)
    np.save(os.path.join(OUT, name + '.npy'), px.reshape(h, w, 4)[::-1, :, :3])
    c.use_denoising = False


def camera(at, look=None, angle=None):
    d = bpy.data.cameras.new('cam')
    o = bpy.data.objects.new('cam', d)
    o.location = at
    if look:
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = (Vector(look) - Vector(at)).to_track_quat('-Z', 'Y')
        d.angle = math.radians(angle)
    else:
        d.type = 'PANO'
        d.panorama_type = 'EQUIRECTANGULAR'
        o.rotation_euler = (math.pi / 2, 0, 0)
    scene.collection.objects.link(o)
    return o


picture('view', camera((-1.4, -6.5, 1.5), (-1.8, 3, 1.35), 55), 960, 540, 48)
if SAMPLES:
    picture('probe', camera((-1.2, 0.0, 1.5)), 1024, 512, 160)


def bake(o, size, name):
    total = None
    target = bpy.data.images.new(name, size, size, float_buffer=True, alpha=False)
    target.colorspace_settings.name = 'Non-Color'
    for m in {m for m in o.data.materials}:
        n = m.node_tree.nodes.new('ShaderNodeTexImage')
        n.image = target
        m.node_tree.nodes.active = n
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    o.data.uv_layers.active = o.data.uv_layers['Light']
    for source, passes in (('sky', {'DIRECT', 'INDIRECT'}), ('sun', {'INDIRECT'})):
        bg.inputs[1].default_value = 1.0 if source == 'sky' else 0.0
        sun.hide_render = source == 'sky'
        c.samples = SAMPLES
        bpy.ops.object.bake(type='DIFFUSE', pass_filter=passes, uv_layer='Light', margin=6, margin_type='EXTEND', use_clear=True)
        px = np.empty(size * size * 4, np.float32)
        target.pixels.foreach_get(px)
        px = px.reshape(size, size, 4)[::-1, :, :3].copy()
        total = px if total is None else total + px
        print('BAKED', name, source, float(px.mean()), float(px.max()))
    for m in {m for m in o.data.materials}:
        for n in [n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == target]:
            m.node_tree.nodes.remove(n)
    np.save(os.path.join(OUT, name + '.npy'), total)


if SAMPLES:
    bake(room, 2048, 'shell')
    bake(props, 1024, 'props')
bpy.ops.object.select_all(action='DESELECT')
for o in (room, props, plants):
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'room.glb'), export_format='GLB', use_selection=True, export_animations=False, export_yup=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'room.blend'), relative_remap=False)
print('done')
