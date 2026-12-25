"""Builds the castle yard in Blender (5.x) and bakes its light.

    blender -b -P tools/castle/build.py -- <Poly Haven assets folder> <sky.hdr> <out folder> [samples]

Writes room.glb (raw), shell.npy and props.npy (light from the sky and light the sun throws back; the app
draws the sun's own beam), probe.npy, outside.exr and view.png. tools/room/light.py and tools/castle/pack.mjs
turn those into the app's files. Axes here: the gate is at +Y, up is +Z, metres.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ASSETS, SKY, OUT = map(os.path.abspath, sys.argv[sys.argv.index('--') + 1:][:3])
SAMPLES = int((sys.argv[sys.argv.index('--') + 1:] + ['32'])[3])
os.makedirs(OUT, exist_ok=True)
SUN = Vector((-0.52, -0.47, 0.72)).normalized()  # towards the sun: over the shoulder of someone facing the gate
E = 14.0  # the walls' inner faces

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
c = scene.cycles
c.device = 'CPU'


def load(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f'{ASSETS}/{name}/1k/{name}_1k.gltf')
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        o.data and o.data.name
    return {o.name.split('.')[0].replace('_LOD0', ''): o for o in new if o.type == 'MESH'}


fort = load('modular_fort_01')
shell, props = [], []


def put(source, at, turn=0.0, scale=1.0, into=shell):
    o = source.copy()
    o.data = source.data.copy()
    o.parent = None
    o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Diagonal((*([scale] * 3), 1))
    scene.collection.objects.link(o)
    into.append(o)
    return o


def wall(piece, side, start, flip=False):
    """Lays a piece along one side, from `start` onwards, with its foot on the yard's edge. Pieces run along -Y, 0 thick at x = 0."""
    s = fort['modular_fort_01_' + piece]
    lo = Vector([min(v[i] for v in s.bound_box) for i in range(3)])
    hi = Vector([max(v[i] for v in s.bound_box) for i in range(3)])
    # `inner` brings the face that looks into the yard to x = 0 and the piece to y >= 0
    inner = Matrix.Translation((-hi.x, -lo.y, 0)) if flip else Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation((-lo.x, -hi.y, 0))
    frame = {'n': Matrix(((0, 1, 0, 0), (-1, 0, 0, E), (0, 0, 1, 0), (0, 0, 0, 1))), 'e': Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation((-E, 0, 0)),
             'w': Matrix.Translation((-E, 0, 0)), 's': Matrix(((0, -1, 0, 0), (1, 0, 0, -E), (0, 0, 1, 0), (0, 0, 0, 1)))}[side]
    o = put(s, (0, 0, 0))
    o.matrix_world = frame @ Matrix.Translation((0, start - 0.03, 0)) @ Matrix.Diagonal((1, 1.009, 1, 1)) @ inner
    return o


L = 7.41
for a, piece in ((-1.5 * L + 0.14, 'wall_thin_straight_03'), (-0.5 * L, 'wall_thin_gate_01'), (0.5 * L, 'wall_thin_straight_04')):
    wall(piece, 'n', a)
for a, piece in ((-1.5 * L, 'wall_thin_straight_02'), (0.5 * L, 'wall_thin_straight_04')):
    wall(piece, 'e', a)
for a, piece in ((-1.5 * L, 'wall_thin_straight_01'), (0.5 * L, 'wall_thin_straight_04')):
    wall(piece, 'w', a)
for a, piece in ((-1.5 * L, 'wall_thin_straight_04'), (-0.5 * L, 'wall_thin_straight_02')):
    wall(piece, 's', a)
tower = fort['modular_fort_01_tower_round']
for x, y, t in ((16.6, 16.6, 20), (-16.6, 16.6, 110), (16.6, -16.6, 200), (-16.6, -16.6, 290)):
    put(tower, (x, y, 0), t)
put(tower, (37.5, 5, 0), 60, 1.75)  # the keep, looking over the east wall, clear of the road to the gate
put(tower, (43, -14, 0), 60, 1.45)
for o in fort.values():
    bpy.data.objects.remove(o)


def image(path, color):
    i = bpy.data.images.load(path, check_existing=True)
    i.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
    return i


def scanned(name, texture):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    stem = f'{ASSETS}/{texture}/2k/{texture}'
    n1, n2, n3 = (t.nodes.new('ShaderNodeTexImage') for _ in range(3))
    n1.image, n2.image, n3.image = image(stem + '_diff_2k.jpg', True), image(stem + '_nor_gl_2k.jpg', False), image(stem + '_arm_2k.jpg', False)
    nm, sp = t.nodes.new('ShaderNodeNormalMap'), t.nodes.new('ShaderNodeSeparateColor')
    t.links.new(n1.outputs[0], b.inputs['Base Color'])
    t.links.new(n2.outputs[0], nm.inputs[1])
    t.links.new(nm.outputs[0], b.inputs['Normal'])
    t.links.new(n3.outputs[0], sp.inputs[0])
    t.links.new(sp.outputs[1], b.inputs['Roughness'])
    return m


def plane(name, size, material, repeat):
    me = bpy.data.meshes.new(name)
    n = 12
    v = [((i / n * 2 - 1) * size, (j / n * 2 - 1) * size, 0) for j in range(n + 1) for i in range(n + 1)]
    me.from_pydata(v, [], [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)])
    uv = me.uv_layers.new(name='UVMap').uv
    for l in me.loops:
        uv[l.index].vector = (v[l.vertex_index][0] / repeat, v[l.vertex_index][1] / repeat)
    me.materials.append(material)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


ground = plane('ground', 17.5, scanned('ground', 'grassy_cobblestone'), 2.8)
shell.append(ground)

# what stands about
door = load('large_castle_door')
for o in door.values():
    p = put(o, o.location, into=props)
    which = 1 if 'left' in o.name else 2 if 'right' in o.name else 0
    p.data.attributes.new('leaf', 'INT', 'FACE').data.foreach_set('value', [which] * len(p.data.polygons))
    p.matrix_world = Matrix.Translation((0.05, E + 0.75, 0)) @ Matrix.Diagonal((1.98, 1.5, 2.08, 1)) @ o.matrix_world
for o in door.values():
    bpy.data.objects.remove(o)
for name, at, turn, scale in (('stone_fire_pit', (-8.4, 8.6, 0.24), 20, 1.5), ('stone_fire_pit', (8.6, 8.4, 0.24), 200, 1.5),
                              ('gothic_statue', (-12.4, -3.2, 1.0), 90, 1.25), ('gothic_statue', (12.4, 3.2, 1.0), -90, 1.25)):
    got = load(name)
    for o in got.values():
        flat = o.data.transform(o.matrix_world) or o
        put(flat, at if name != 'gothic_statue' else (at[0], at[1], 0.0), turn, scale, props)
        if 'statue' in name:
            m = props[-1].modifiers.new('d', 'DECIMATE')
            m.ratio = 0.3
            z = min(v.co.z for v in props[-1].data.vertices) * scale
            props[-1].location.z += 0.55 - z
        bpy.data.objects.remove(o)
stone = next(m for m in bpy.data.materials if m.name.startswith('modular_fort_01_trim'))


def block(x, y, z, w, d, h):
    v = [(x + i * w / 2, y + j * d / 2, z + k * h) for i in (-1, 1) for j in (-1, 1) for k in (0, 1)]
    me = bpy.data.meshes.new('plinth')
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3)])
    uv = me.uv_layers.new(name='UVMap').uv
    for p in me.polygons:
        k = max(range(3), key=lambda i: abs(p.normal[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][k]
        for l in p.loop_indices:
            q = v[me.loops[l].vertex_index]
            uv[l].vector = (q[a] / 2.6, q[b] / 2.6)
    me.materials.append(next(m for m in bpy.data.materials if m.name.startswith('modular_fort_01_wall')))
    o = bpy.data.objects.new('plinth', me)
    scene.collection.objects.link(o)
    props.append(o)


for x, y in ((-12.4, -3.2), (12.4, 3.2)):
    block(x, y, 0, 2.3, 2.3, 0.28)
    block(x, y, 0.28, 1.9, 1.9, 0.30)


def join(objects, name):
    dep = bpy.context.evaluated_depsgraph_get()
    for o in objects:
        if o.modifiers:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dep))
            o.modifiers.clear()
            o.data = me
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        while len(o.data.uv_layers) > 1:
            o.data.uv_layers.remove(o.data.uv_layers[-1])
        o.data.uv_layers[0].name = 'UVMap'
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o = objects[0]
    o.name = o.data.name = name
    done = {}
    for i, m in enumerate(o.data.materials):  # the copies of one scan are one material
        key = m.name.split('.')[0]
        o.data.materials[i] = done.setdefault(key, m)
    return o


bpy.context.view_layer.update()
room, thing = join(shell, 'shell'), join(props, 'props')
for o in list(bpy.data.objects):
    if o.type == 'EMPTY':
        bpy.data.objects.remove(o)

# faces that nobody in the yard can see get no baked light
tree = BVHTree.FromPolygons([v.co for v in room.data.vertices], [p.vertices for p in room.data.polygons])
eyes = [Vector((x, y, z)) for x in (-12, -6, 0, 6, 12) for y in (-12, -6, 0, 6, 12) for z in (0.5, 2.5, 5.0) if math.hypot(abs(x) - 16.6, abs(y) - 16.6) > 8.4]
unseen = []
for p in room.data.polygons:
    spots = [p.center + p.normal * 0.02] + [(p.center * 0.15 + room.data.vertices[i].co * 0.85) + p.normal * 0.02 for i in p.vertices]
    seen = False
    for e in eyes:
        if (e - p.center).dot(p.normal) <= 0:
            continue
        for s in spots:
            d = s - e
            hit = tree.ray_cast(e, d.normalized(), d.length - 0.01)
            if hit[0] is None or hit[2] == p.index:
                seen = True
                break
        if seen:
            break
    if not seen:
        unseen.append(p.index)
print('YARD faces', len(room.data.polygons), 'never seen', len(unseen))
unseen = set(unseen)
hidden = room.copy()
hidden.data = room.data.copy()
scene.collection.objects.link(hidden)
for o, gone in ((room, lambda i: i in unseen), (hidden, lambda i: i not in unseen)):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if gone(f.index)], context='FACES')
    bm.to_mesh(o.data)
    bm.free()
hidden.name = 'outer'  # what a man in the yard cannot see: no baked light, drawn for those who come from outside
bm = bmesh.new()
bm.from_mesh(hidden.data)
earth = [i for i, m in enumerate(hidden.data.materials) if m.name.startswith('ground')]
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in earth], context='FACES')
bm.to_mesh(hidden.data)
bm.free()

for o, margin in ((room, 0.002), (thing, 0.003)):
    o.data.uv_layers.new(name='Light')
    o.data.uv_layers.active = o.data.uv_layers['Light']
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=margin, area_weight=0.0, correct_aspect=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    o.data.uv_layers.active = o.data.uv_layers['UVMap']

# ---------------------------------------------------------------- light

sky = bpy.data.images.load(SKY)
w, h = sky.size
px = np.empty(w * h * 4, np.float32)
sky.pixels.foreach_get(px)
px = px.reshape(h, w, 4)
bright = np.unravel_index(px[..., :3].sum(2).argmax(), (h, w))
print('YARD sky', w, h, 'sun row', bright[0] / h, 'column', bright[1] / w, 'mean', px[h // 2:, :, :3].mean((0, 1)))
px[..., :3] = np.minimum(px[..., :3], 12)  # without the sun's disc: the lamp does that
# turned so that the brightest part of the sky is where the sun is
want = (0.5 - math.atan2(SUN.y, SUN.x) / (2 * math.pi)) % 1  # Blender's panorama: u = 0.5 - angle / 2pi
px = np.roll(px, int(round((want - bright[1] / w) * w)), 1)
# below the horizon: far meadows, dimmer than the sky and running into haze
rows = np.linspace(-0.5, 0.5, h)[:, None, None]
low = np.clip(-rows / 0.02, 0, 1)
haze = px[int(h * 0.505):int(h * 0.53), :, :3].mean((0, 1))
px[..., :3] = px[..., :3] * (1 - low) + low * (haze * np.array([0.42, 0.45, 0.30]) * 0.8 + 0.0)
clean = bpy.data.images.new('sky', w, h, float_buffer=True)
clean.colorspace_settings.name = 'Linear Rec.709'
clean.pixels.foreach_set(px.ravel())
clean.filepath_raw, clean.file_format = os.path.join(OUT, 'outside.exr'), 'OPEN_EXR'
clean.save()
world = bpy.data.worlds.new('w')
scene.world = world
world.use_nodes = True
t = world.node_tree
bg = t.nodes['Background']
env = t.nodes.new('ShaderNodeTexEnvironment')
env.image = clean
t.links.new(env.outputs[0], bg.inputs[0])
lamp = bpy.data.lights.new('sun', 'SUN')
lamp.energy, lamp.color, lamp.angle = 9.0, (1.0, 0.89, 0.74), math.radians(0.6)
sun = bpy.data.objects.new('sun', lamp)
sun.rotation_mode = 'QUATERNION'
sun.rotation_quaternion = SUN.to_track_quat('Z', 'Y')
scene.collection.objects.link(sun)
scene.view_settings.view_transform = 'AgX'
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 6, 5, 2, 16
c.sample_clamp_indirect = 8
c.caustics_reflective = c.caustics_refractive = False
c.use_adaptive_sampling = False


def camera(at, look=None, angle=60):
    d = bpy.data.cameras.new('cam')
    o = bpy.data.objects.new('cam', d)
    o.location = at
    if look:
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = (Vector(look) - Vector(at)).to_track_quat('-Z', 'Y')
        d.angle = math.radians(angle)
    else:
        d.type, d.panorama_type = 'PANO', 'EQUIRECTANGULAR'
        o.rotation_euler = (math.pi / 2, 0, 0)
    scene.collection.objects.link(o)
    return o


def picture(name, cam, w, h, samples, kind='OPEN_EXR'):
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = w, h
    c.samples, c.use_denoising = samples, True
    scene.render.image_settings.file_format = kind
    scene.render.filepath = os.path.join(OUT, name + ('.exr' if kind == 'OPEN_EXR' else '.png'))
    bpy.ops.render.render(write_still=True)
    c.use_denoising = False
    if kind == 'OPEN_EXR':
        i = bpy.data.images.load(scene.render.filepath)
        i.colorspace_settings.name = 'Non-Color'
        px = np.empty(w * h * 4, np.float32)
        i.pixels.foreach_get(px)
        np.save(os.path.join(OUT, name + '.npy'), px.reshape(h, w, 4)[::-1, :, :3])


picture('view', camera((3, -10, 1.8), (-1, 6, 2.6), 70), 960, 540, 24, 'PNG')
picture('view2', camera((-3, 9, 1.8), (-9, -6, 2.6), 70), 960, 540, 24, 'PNG')


def bake(o, size, name):
    total = None
    target = bpy.data.images.new(name, size, size, float_buffer=True, alpha=False)
    target.colorspace_settings.name = 'Non-Color'
    for m in {*o.data.materials}:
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
    for m in {*o.data.materials}:
        for n in [n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == target]:
            m.node_tree.nodes.remove(n)
    np.save(os.path.join(OUT, name + '.npy'), total)


if SAMPLES:
    picture('probe', camera((0, 0, 1.4)), 1024, 512, 96)
    bake(room, 2048, 'shell')
    bake(thing, 1024, 'props')
# the two leaves of the door come off, each turning about its own hinge
def only(o, keep):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    leaf = bm.faces.layers.int['leaf']
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[leaf] != keep], context='FACES')
    bm.to_mesh(o.data)
    bm.free()


leaves = []
for which, name, x in ((1, 'leaf_left', -1.904), (2, 'leaf_right', 1.824)):
    o = thing.copy()
    o.data = thing.data.copy()
    o.name = o.data.name = name
    scene.collection.objects.link(o)
    only(o, which)
    print('YARD leaf', name, len(o.data.polygons), x)
    leaves.append(o)
only(thing, 0)
bpy.ops.object.select_all(action='DESELECT')
for o in (room, thing, hidden, *leaves):
    o.hide_render = False
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'room.glb'), export_format='GLB', use_selection=True, export_animations=False, export_yup=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'yard.blend'), relative_remap=False)
print('YARD triangles', {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in (room, thing, hidden)})
