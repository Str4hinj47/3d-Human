"""Builds one app-ready person in Blender (5.x) from a MetaHuman GLB.

    blender -b -P tools/people/build.py -- <id> <source.glb> <clips folder> <out.glb>

The source files come with 3 to 5 separate skeletons, helper joints that nothing
here drives, and no body animation. This merges them into one skeleton, bakes
hair, eye and cloth textures from their parts, and transfers the Rocketbox
clips onto the result.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

PERSON, SOURCE, CLIPS, OUT = sys.argv[sys.argv.index('--') + 1:][:4]
HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = json.load(open(os.path.join(HERE, 'people.json')))[PERSON]
SIDECAR = os.path.dirname(SOURCE)
WORK = os.path.join(os.path.dirname(os.path.abspath(OUT)), 'tex-' + PERSON)
os.makedirs(WORK, exist_ok=True)

scene = bpy.context.scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path, bone_heuristic='BLENDER')
    new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.name.startswith('Icosphere')]:
        new.remove(o)
        bpy.data.objects.remove(o)
    return new


# ---------------------------------------------------------------- textures

def pixels(name, size=None):
    image = bpy.data.images.load(os.path.join(SIDECAR, 'textures', name + '.png'), check_existing=False)
    image.colorspace_settings.name = 'Non-Color'
    if size and image.size[0] != size:
        image.scale(size, size)
    w, h = image.size
    data = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(data)
    bpy.data.images.remove(image)
    return data.reshape(h, w, 4)[::-1]  # row 0 is the top, like glTF


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def linear(hex_color):
    c = np.array([int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def save(name, rgb, alpha=None, color=True):
    h, w = rgb.shape[:2]
    data = np.ones((h, w, 4), np.float32)
    data[..., :3] = srgb(rgb) if color else rgb
    if alpha is not None:
        data[..., 3] = np.clip(alpha, 0, 1)
    image = bpy.data.images.new(name, w, h, alpha=alpha is not None)
    image.alpha_mode = 'CHANNEL_PACKED' if alpha is not None else 'NONE'
    image.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
    image.pixels.foreach_set(data[::-1].ravel())
    image.filepath_raw = os.path.join(WORK, name + '.png')
    image.file_format = 'PNG'
    image.save()
    return image


def file_image(name, color=False):
    image = bpy.data.images.load(os.path.join(SIDECAR, 'textures', name + '.png'))
    image.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
    return image


def material(mat, name, base=None, color=(1, 1, 1), normal=None, rough=0.6, alpha=False, strength=1.0):
    mat.name = name
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    bsdf = tree.nodes.new('ShaderNodeBsdfPrincipled')
    tree.links.new(bsdf.outputs[0], out.inputs[0])
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    if base:
        t = tree.nodes.new('ShaderNodeTexImage')
        t.image = base
        tree.links.new(t.outputs[0], bsdf.inputs['Base Color'])
        if alpha:
            tree.links.new(t.outputs[1], bsdf.inputs['Alpha'])
    if normal:
        t = tree.nodes.new('ShaderNodeTexImage')
        t.image = normal
        n = tree.nodes.new('ShaderNodeNormalMap')
        n.inputs[0].default_value = strength
        tree.links.new(t.outputs[0], n.inputs[1])
        tree.links.new(n.outputs[0], bsdf.inputs['Normal'])
    mat.use_backface_culling = False


def bake_hair(mat, name, spec, conf):
    stem = spec['params']['alpha_stem']
    atlas = pixels(stem, 2048 if name == 'hair' else 1024)
    cover, root, seed = atlas[..., 0], atlas[..., 1], atlas[..., 2]
    tone = (0.5 + 0.5 * root) * (1 + (seed - 0.5) * 0.8)
    rgb = linear(conf['color'])[None, None] * tone[..., None]
    material(mat, name, save(f'{name}-{stem[:12]}', rgb, cover * conf['density']), rough=0.5, alpha=True)


def bake_cloth(mat, name, spec, conf):
    p, t = spec['params'], spec['textures']
    stem = lambda k: os.path.basename(t[k])[:-4]
    mask = pixels(stem('mask'))[..., :1]
    colors = [linear(c) for c in conf['colors']] if 'colors' in conf else [np.array(p['diffuse_color_1'][:3]), np.array(p['diffuse_color_2'][:3])]
    rgb = colors[0] * (1 - mask) + colors[1] * mask
    if 'macro_overlay' in t:
        macro = pixels(stem('macro_overlay'), mask.shape[0])[..., :1]
        n = max(1, round(p['macro_tiling']))
        i = (np.arange(mask.shape[0]) * n) % mask.shape[0]
        macro = macro[i][:, i]
        rgb = rgb * (1 + (macro - macro.mean()) * 0.6)
    ao = pixels(stem('ao'))[..., :1]
    rgb = rgb * (1 - p['ao_amount'] * (1 - ao))
    material(mat, name, save(name, rgb), normal=file_image(stem('normal')), rough=conf.get('rough', 0.78))


def bake_eye(mat, name, spec):
    p = spec['params']
    size = 1024
    v, u = np.mgrid[0:size, 0:size].astype(np.float32) / size + 0.5 / size
    pu, pv = p['eye_pole_uv']
    iris = pixels(os.path.basename(spec['textures']['basecolor'])[:-4])
    n = iris.shape[0]
    look = lambda c, o: np.clip((0.5 + (c - o) * p['uv_scale']) * n, 0, n - 1).astype(int)
    texel = iris[look(v, pv), look(u, pu)]
    r = np.hypot(u - pu, v - pv)
    step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    fibre = 0.55 + 0.9 * np.clip((texel[..., 0] - 0.25) / 0.5, 0, 1)
    limbus = np.clip((texel[..., 2] - 0.095) / 0.905, 0, 1)
    color = np.array(CONFIG['iris'])
    rgb = color * fibre[..., None]
    rgb = rgb * (1 - limbus[..., None]) + color * 0.15 * limbus[..., None]
    out = step(p['iris_radius_in'] - 0.006, p['iris_radius_out'], r)[..., None]
    # the white of an eye is not white: warmer and redder towards the corners
    white = np.array([0.62, 0.56, 0.52]) * (1 - np.clip((r[..., None] - 0.15) * 1.3, 0, 0.45) * np.array([0.35, 0.8, 0.85]))
    rgb = rgb * (1 - out) + white * out
    rgb = rgb * step(p['pupil_radius_in'], p['pupil_radius_out'], r)[..., None] + 0.004
    material(mat, name, save(name, rgb), rough=0.08)


def bake_shade(mat):
    v, u = np.mgrid[0:256, 0:256].astype(np.float32) / 255 - 0.5
    a = np.clip((np.hypot(u, v) - 0.12) / 0.42, 0, 1) ** 1.4 * 0.85
    material(mat, 'eyeshade', save('eyeshade', np.full((256, 256, 3), (0.05, 0.02, 0.012)), a), rough=0.9, alpha=True)


def bake_lash(mat, spec):
    cover = pixels(os.path.basename(spec['textures']['alpha'])[:-4], 1024)[..., 0]
    material(mat, 'lash', save('lash', np.full((*cover.shape, 3), (0.008, 0.006, 0.005)), cover * 1.6), rough=0.7, alpha=True)


def dress(mesh):
    """Gives every material its final look and name; returns names of slots to delete."""
    specs = {m['material_name']: m for m in json.load(open(os.path.join(SIDECAR, 'mh_materials.json')))['materials']}
    drop = []
    for index, mat in enumerate(mesh.data.materials):
        name = mat.name.split('.0')[0] if mat.name not in specs else mat.name
        low = name.lower()
        spec = specs.get(name)
        kind = (spec or {}).get('face_slot') or (spec or {}).get('kind')
        if kind == 'hair':
            part = next((k for k in ('brow', 'beard', 'goatee', 'mustache') if k in low), 'hair')
            bake_hair(mat, part, spec, CONFIG['hair'][part])
        elif kind == 'cloth':
            part = next(k for k in CONFIG['cloth'] if k in low)
            bake_cloth(mat, 'cloth-' + part, spec, CONFIG['cloth'][part])
        elif kind == 'eye_refractive':
            bake_eye(mat, 'eye-l' if 'left' in low else 'eye-r', spec)
        elif kind == 'eyelashes' or 'lashmat' in low:
            bake_lash(mat, spec)
        elif kind == 'eye_occlusion' or 'eyeshell' in low:
            bake_shade(mat)
        elif kind == 'teeth':
            material(mat, 'teeth', file_image('T_Teeth_BaseColor_Baked', True), normal=file_image('T_Teeth_Normal_Baked'), rough=0.35)
        elif kind == 'cartilage':
            material(mat, 'tearduct', color=(0.42, 0.13, 0.1), rough=0.25)
        elif 'hide' in low or 'saliva' in low:
            drop.append(index)
        elif 'eyeedge' in low or 'lacrimal' in low:
            material(mat, 'wet', color=(1, 1, 1), rough=0.05)
        elif kind in ('skin', 'head_skin') or 'skin' in low or 'body_baked' in low:
            mat.name = 'skin-head' if 'face' in low else 'skin-body'
        elif 'teeth' in low:
            mat.name = 'teeth'
        elif 'eyel' in low or 'eyer' in low:
            mat.name = 'eye-l' if 'eyel' in low else 'eye-r'
        else:
            mat.name = 'cloth-' + low.split('_mh_')[-1].split('_bodyshape')[-1]
        mat.use_backface_culling = False
    return drop


# ---------------------------------------------------------------- one skeleton

SIDES = ('l', 'r')
TOPS = ('jacket', 'shirt', 'hoodie')
BOTTOMS = ('pants', 'short_', 'jeans', 'slacks')
FINGERS = ('thumb', 'index', 'middle', 'ring', 'pinky')
KEEP = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05', 'neck_01', 'neck_02', 'head']
for s in SIDES:
    KEEP += [f'{b}_{s}' for b in ('clavicle', 'upperarm', 'upperarm_twist_01', 'upperarm_twist_02', 'lowerarm', 'lowerarm_twist_01',
                                  'lowerarm_twist_02', 'hand', 'thigh', 'thigh_twist_01', 'thigh_twist_02', 'calf', 'calf_twist_01',
                                  'calf_twist_02', 'foot', 'ball')]
    KEEP += [f'{f}_0{i}_{s}' for f in FINGERS for i in (1, 2, 3)]


def kept_ancestor(bone):
    while bone and bone.name not in KEEP:
        bone = bone.parent
    return bone.name if bone else 'pelvis'


def merge(objects):
    rigs = [o for o in objects if o.type == 'ARMATURE']
    meshes = [o for o in objects if o.type == 'MESH']
    full = max((r for r in rigs if 'hand_l' in r.data.bones), key=lambda r: len(r.data.bones))
    parents = {}
    for rig in rigs:
        for bone in rig.data.bones:
            parents.setdefault(bone.name, kept_ancestor(bone))

    data = bpy.data.armatures.new('Skeleton')
    rig = bpy.data.objects.new('Skeleton', data)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name in KEEP:
        source = full.data.bones[name]
        m = full.matrix_world @ source.matrix_local
        rot = m.to_quaternion().to_matrix().to_4x4()
        bone = data.edit_bones.new(name)
        bone.length = 0.05
        bone.matrix = Matrix.Translation(m.translation) @ rot
        p = source.parent
        while p and p.name not in KEEP:
            p = p.parent
        if p:
            bone.parent = data.edit_bones[p.name]
    bpy.ops.object.mode_set(mode='OBJECT')

    strings(full if False else rigs, meshes)
    for mesh in meshes:
        world = mesh.matrix_world.copy()
        mesh.parent = None
        mesh.modifiers.clear()
        mesh.data.transform(world, shape_keys=True)
        mesh.matrix_world = Matrix()
        weights = []
        names = {g.index: parents.get(g.name) for g in mesh.vertex_groups}
        for v in mesh.data.vertices:
            w = {}
            for g in v.groups:
                b = names.get(g.group)
                if b and g.weight > 0:
                    w[b] = w.get(b, 0) + g.weight
            weights.append(w)
        mesh['weights'] = 0
        mesh.vertex_groups.clear()
        yield mesh, weights
    for r in rigs:
        bpy.data.objects.remove(r)


def strings(rigs, meshes):
    """Lets hoodie drawstrings hang down the chest: they are exported sticking straight out."""
    for mesh in meshes:
        groups = {g.index: g.name for g in mesh.vertex_groups}
        rig = next((m.object for m in mesh.modifiers if m.type == 'ARMATURE'), None)
        for s in SIDES:
            first = rig and rig.data.bones.get(f'dyn_string_{s}_joint01')
            if not first:
                continue
            last = rig.data.bones.get(f'dyn_string_{s}_joint05')
            inv = mesh.matrix_world.inverted()
            a = inv @ (rig.matrix_world @ first.head_local)
            b = inv @ (rig.matrix_world @ last.head_local)
            hang = (inv.to_3x3() @ Vector((0, -0.2, -1))).normalized()
            turn = (b - a).normalized().rotation_difference(hang)
            for v in mesh.data.vertices:
                w = sum(g.weight for g in v.groups if groups[g.group].startswith(f'dyn_string_{s}_joint0'))
                if w > 0:
                    v.co = v.co.lerp(a + turn @ (v.co - a), min(1, w))


def smooth(mesh, weights, rounds):
    """Evens out weights over the surface. Some outfits come with neighbouring points
    tied to unrelated joints, which tears the cloth as soon as it moves."""
    spot, of = {}, []
    for v in mesh.data.vertices:  # points on a seam count as one
        of.append(spot.setdefault(tuple(round(c, 4) for c in v.co), len(spot)))
    column = {n: i for i, n in enumerate(KEEP)}
    w = np.zeros((len(spot), len(KEEP)))
    count = np.zeros((len(spot), 1))
    for i, table in enumerate(weights):
        count[of[i]] += 1
        for n, x in table.items():
            w[of[i], column[n]] += x
    w /= np.maximum(count, 1)
    edges = np.array([(of[a], of[b]) for a, b in (e.vertices for e in mesh.data.edges) if of[a] != of[b]])
    ends = np.concatenate([edges, edges[:, ::-1]])
    degree = np.bincount(ends[:, 0], minlength=len(spot))[:, None]
    for _ in range(rounds):
        around = np.zeros_like(w)
        np.add.at(around, ends[:, 0], w[ends[:, 1]])
        w = np.where(degree > 0, 0.4 * w + 0.6 * around / np.maximum(degree, 1), w)
    return [{KEEP[j]: float(w[k, j]) for j in np.nonzero(w[k] > 1e-3)[0]} for k in of]


def hang(mesh, slot, weights):
    """Bends the trunk of a top evenly along the spine. Its own weights change from one joint
    to the next within a few centimetres, which folds a belly at a hard line."""
    chain = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05']
    height = [rig.data.bones[n].head_local.z for n in chain]
    height = [height[0] - 0.02, *height[1:]]
    for i in {i for p in mesh.data.polygons if p.material_index == slot for i in p.vertices}:
        w = weights[i]
        trunk = sum(w.get(n, 0) for n in chain)
        if not trunk:
            continue
        z = mesh.data.vertices[i].co.z
        share = np.interp(z, height, range(len(chain)))
        new = {n: x for n, x in w.items() if n not in chain}
        for k in {int(share), min(int(share) + 1, len(chain) - 1)}:
            new[chain[k]] = max(0.0, 1 - abs(share - k)) * trunk
        weights[i] = new


def drape(mesh, slot, weights, bottoms, reach):
    """Lets the hem of a top move with what it hangs over, so a raised thigh lifts it instead of poking through."""
    under = KDTree(sum(len(m.data.vertices) for m, _, _ in bottoms))
    table = []
    for m, below, w in bottoms:
        for i in {i for p in m.data.polygons if p.material_index == below for i in p.vertices}:
            under.insert(m.data.vertices[i].co, len(table))
            table.append(w[i])
    under.balance()
    mine = {i for p in mesh.data.polygons if p.material_index == slot for i in p.vertices}
    arm = lambda w: sum(x for n, x in w.items() if n.startswith(('upperarm', 'lowerarm', 'hand')) or n[:-5] in FINGERS)
    mine = [i for i in mine if arm(weights[i]) < 0.02]
    hem = min(mesh.data.vertices[i].co.z for i in mine)
    for i in mine:
        co = mesh.data.vertices[i].co
        k = np.clip(1 - (co.z - hem) / reach, 0, 1)
        k = k * k * (3 - 2 * k)
        if k <= 0:
            continue
        near = under.find_n(co - Vector((0, 0, 0.05 * k)), 12)
        mixed = {n: x * (1 - k) for n, x in weights[i].items()}
        for _, j, _ in near:
            for n, x in table[j].items():
                mixed[n] = mixed.get(n, 0) + x * k / len(near)
        weights[i] = mixed


def bind(mesh, weights):
    groups = {n: mesh.vertex_groups.new(name=n) for n in KEEP}
    for i, w in enumerate(weights):
        top = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        total = sum(x for _, x in top) or 1
        for n, x in top:
            groups[n].add([i], x / total, 'REPLACE')
    mesh.parent = rig
    mesh.modifiers.new('Skeleton', 'ARMATURE').object = rig


def delete_slots(mesh, slots):
    if not slots:
        return
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in slots], context='FACES')
    bm.to_mesh(mesh.data)
    bm.free()


source = load(SOURCE)
meshes = [o for o in source if o.type == 'MESH']
for m in meshes:
    delete_slots(m, dress(m))
parts = list(merge(source))
for m, _ in parts:
    if m.data.materials[0].name.startswith('cloth'):  # some seams end in faces without any area
        bm = bmesh.new()
        bm.from_mesh(m.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-9], context='FACES_ONLY')
        bm.to_mesh(m.data)
        bm.free()
rig = bpy.data.objects['Skeleton']

face, face_weights = next((m, w) for m, w in parts if 'FaceMesh' in m.name)
tree = KDTree(len(face.data.vertices))
for v in face.data.vertices:
    tree.insert(v.co, v.index)
tree.balance()
ready = []
for mesh, weights in parts:
    low = mesh.name.lower()
    if not any(weights):
        # hair is not skinned: the head carries it, facial hair follows the skin under it
        if low.startswith('hair'):
            weights = [{'head': 1.0}] * len(mesh.data.vertices)
        else:
            weights = [face_weights[tree.find(v.co)[1]] for v in mesh.data.vertices]
    if mesh.data.materials[0].name.startswith('cloth'):
        # a top hangs from the hips; some come tied to the legs, which folds the belly at each step
        for slot, mat in enumerate(mesh.data.materials):
            if any(k in mat.name for k in TOPS):
                for i in {i for p in mesh.data.polygons if p.material_index == slot for i in p.vertices}:
                    w = weights[i] = dict(weights[i])
                    legs = sum(w.pop(n) for n in list(w) if n.startswith(('thigh', 'calf')))
                    if legs:
                        w['pelvis'] = w.get('pelvis', 0) + legs
        weights = smooth(mesh, weights, CONFIG.get('smooth', 2))
    elif mesh.data.materials[0].name == 'skin-body' and 'smooth' in CONFIG:
        weights = smooth(mesh, weights, 6)  # the same fault tears the hands
    ready.append((mesh, weights))
cloth = [(m, i, w, mat.name) for m, w in ready for i, mat in enumerate(m.data.materials) if mat.name.startswith('cloth')]
bottoms = [(m, i, w) for m, i, w, name in cloth if any(k in name for k in BOTTOMS)]
for m, i, w, name in cloth:
    if 'hem' in CONFIG and any(k in name for k in TOPS):
        hang(m, i, w)
        drape(m, i, w, bottoms, CONFIG['hem'])
for mesh, weights in ready:
    if 'hem' in CONFIG and any(m is mesh and any(k in name for k in TOPS) for m, _, _, name in cloth):
        weights = smooth(mesh, weights, 4)
    bind(mesh, weights)
    mesh.name = 'Face' if mesh is face else mesh.data.materials[0].name.split('-')[0].title()
    if mesh is face:
        mesh.data.name = 'Face'


def covered(verts, tree, reach):
    """Which vertices have a surface of `tree` just outside or right on top of them."""
    out = np.zeros(len(verts), bool)
    for v in verts:
        hit = tree.ray_cast(v.co - v.normal * 0.004, v.normal, reach)
        out[v.index] = hit[0] is not None
    return out


def ring(mesh, mask, rounds):
    """Shrinks the marked area by some rings of vertices."""
    ends = np.array([e.vertices[:] for e in mesh.edges])
    for _ in range(rounds):
        bare = ~mask
        edge = bare[ends[:, 0]] | bare[ends[:, 1]]
        mask = mask.copy()
        mask[ends[edge].ravel()] = False
    return mask


def surface(chosen):
    """One BVH over the faces of (mesh, slot) pairs."""
    points, faces = [], []
    for mesh, slot in chosen:
        base = len(points)
        points += [v.co.copy() for v in mesh.vertices]
        faces += [[base + i for i in p.vertices] for p in mesh.polygons if p.material_index == slot]
    return BVHTree.FromPolygons(points, faces)


def spread(mesh, mask, rounds):
    """Softens a yes/no mask over the surface, without reaching outside it."""
    ends = np.array([e.vertices[:] for e in mesh.edges])
    ends = np.concatenate([ends, ends[:, ::-1]])
    degree = np.maximum(np.bincount(ends[:, 0], minlength=len(mask)), 1)
    x = mask.astype(float)
    for _ in range(rounds):
        x = (0.5 * x + 0.5 * np.bincount(ends[:, 0], x[ends[:, 1]], len(x)) / degree) * mask
    return x


def tuck(mesh, slot, cover, reach, depth):
    """Pulls what lies under a layer inwards and lets it move with that layer."""
    data = mesh.data
    mine = {i for p in data.polygons if p.material_index == slot for i in p.vertices}
    tree = surface([(m.data, i) for m, i in cover])
    under = covered(data.vertices, tree, reach)
    soft = spread(data, under, 4)
    points = KDTree(sum(len(m.data.vertices) for m, _ in cover))
    where = []
    for m, slot_above in cover:
        used = {i for p in m.data.polygons if p.material_index == slot_above for i in p.vertices}
        table = [{m.vertex_groups[g.group].name: g.weight for g in v.groups} for v in m.data.vertices]
        for i in used:
            points.insert(m.data.vertices[i].co, len(where))
            where.append(table[i])
    points.balance()
    push = {}
    for i in mine:
        k = soft[i]
        if k <= 0:
            continue
        v = data.vertices[i]
        own = {mesh.vertex_groups[g.group].name: g.weight for g in v.groups}
        above = {}
        for _, j, d in points.find_n(v.co, 4):
            for n, x in where[j].items():
                above[n] = above.get(n, 0) + x / 4
        mixed = {n: own.get(n, 0) * (1 - k) + above.get(n, 0) * k for n in set(own) | set(above)}
        top = sorted(mixed.items(), key=lambda kv: -kv[1])[:4]
        total = sum(x for _, x in top)
        for g in mesh.vertex_groups:
            g.remove([i])
        for n, x in top:
            mesh.vertex_groups[n].add([i], x / total, 'REPLACE')
        push[i] = v.normal * depth * k
    keys = data.shape_keys.key_blocks if data.shape_keys else [None]
    for key in keys:
        for i, d in push.items():
            (key.data if key else data.vertices)[i].co -= d
    return under


# skin that is always under cloth goes away, and what is left near an edge moves with the cloth
layers = [(m, i) for m, _ in parts for i, mat in enumerate(m.data.materials) if mat.name.startswith('cloth')]
label = lambda layer: layer[0].data.materials[layer[1]].name
tops = [l for l in layers if any(k in label(l) for k in TOPS)]
print('  layers', [label(l) for l in layers])
lowers = [l for l in layers if any(k in label(l) for k in BOTTOMS)]
if CONFIG.get('tucked'):  # the shirt is worn inside the trousers
    for layer in tops:
        tuck(*layer, lowers, 0.03, 0.003)
else:
    for layer in layers:
        if layer not in tops and tops and not any(k in label(layer) for k in ('shoe', 'flat')):
            tuck(*layer, tops, 0.06, 0.016)
skin = next(m for m, _ in parts if m.data.materials[0].name == 'skin-body')
gone = ring(skin.data, tuck(skin, 0, layers, 0.06, 0.008), 2)
neck = next(i for i, m in enumerate(face.data.materials) if m.name == 'skin-head')
tuck(face, neck, layers, 0.05, 0.008)
bm = bmesh.new()
bm.from_mesh(skin.data)
doomed = [f for f in bm.faces if all(gone[v.index] for v in f.verts)]
print(f'  {len(doomed)} hidden skin faces removed')
bmesh.ops.delete(bm, geom=doomed, context='FACES')
bm.to_mesh(skin.data)
bm.free()

# the scalp takes the colour of the hair where hair grows, so gaps do not look bald
for mesh, _ in parts:
    while mesh.data.color_attributes:
        mesh.data.color_attributes.remove(mesh.data.color_attributes[0])
hair_mesh = next(m for m, _ in parts if m.data.materials[0].name == 'hair')
near = KDTree(len(hair_mesh.data.loops))
strands = next(n.image for n in hair_mesh.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE')
size = strands.size[0]
alpha = np.empty(size * size * 4, np.float32)
strands.pixels.foreach_get(alpha)
alpha = alpha.reshape(size, size, 4)[..., 3]
uv = hair_mesh.data.uv_layers[0].uv
for loop in hair_mesh.data.loops:
    u, v = uv[loop.index].vector
    y, x = int(v % 1 * size), int(u % 1 * size)
    if alpha[max(0, y - 6):y + 7, max(0, x - 6):x + 7].mean() > 0.25:
        near.insert(hair_mesh.data.vertices[loop.vertex_index].co, loop.vertex_index)
near.balance()
shade = np.zeros(len(face.data.vertices))
for v in face.data.vertices:
    found = near.find_n(v.co, 24)
    shade[v.index] = np.clip((0.013 - found[-1][2]) / 0.006, 0, 1)
ends = np.array([e.vertices[:] for e in face.data.edges])
ends = np.concatenate([ends, ends[:, ::-1]])
degree = np.maximum(np.bincount(ends[:, 0], minlength=len(shade)), 1)
for _ in range(4):
    shade = 0.5 * shade + 0.5 * np.bincount(ends[:, 0], shade[ends[:, 1]], len(shade)) / degree
tint = np.clip(linear(CONFIG['hair']['hair']['color']) * 2.2 / 0.3, 0.05, 1)
colors = np.ones((len(shade), 4), np.float32)
amount = (shade * CONFIG.get('scalp', 0.9))[:, None]
colors[:, :3] = 1 - amount + amount * tint
layer = face.data.color_attributes.new('Scalp', 'FLOAT_COLOR', 'POINT')
layer.data.foreach_set('color', colors.ravel())
face.data.color_attributes.active_color = layer
face.data.color_attributes.render_color_index = 0


# ---------------------------------------------------------------- clips

# the feet are placed by their joints; shoes add a sole under them
SOLE = min(v.co.z for m, _ in parts for v in m.data.vertices)
print(f'  soles {SOLE * 100:.1f} cm')

rest = {b.name: rig.data.bones[b.name].matrix_local.copy() for b in rig.data.bones}
REST_Q = {n: m.to_quaternion() for n, m in rest.items()}
REST_P = {n: m.translation.copy() for n, m in rest.items()}

# target bone: (source bones, blend between them, source child, target child)
# A child pair lines the limb up with the source's rest pose first.
MAP = {
    'pelvis': ('Pelvis',), 'spine_01': ('Spine',), 'spine_02': ('Spine', 'Spine1', 0.5), 'spine_03': ('Spine1',),
    'spine_04': ('Spine1', 'Spine2', 0.5), 'spine_05': ('Spine2',), 'neck_01': ('Neck',), 'neck_02': ('Neck', 'Head', 0.5), 'head': ('Head',),
}
AIM = {}
for s, S in (('l', 'L'), ('r', 'R')):
    MAP.update({f'clavicle_{s}': (f'{S} Clavicle',), f'upperarm_{s}': (f'{S} UpperArm',), f'lowerarm_{s}': (f'{S} Forearm',),
                f'hand_{s}': (f'{S} Hand',), f'thigh_{s}': (f'{S} Thigh',), f'calf_{s}': (f'{S} Calf',), f'foot_{s}': (f'{S} Foot',),
                f'ball_{s}': (f'{S} Toe0',)})
    AIM.update({f'upperarm_{s}': (f'lowerarm_{s}', f'{S} UpperArm', f'{S} Forearm'), f'lowerarm_{s}': (f'hand_{s}', f'{S} Forearm', f'{S} Hand'),
                f'hand_{s}': (f'middle_01_{s}', f'{S} Hand', f'{S} Finger2'),
                f'thigh_{s}': (f'calf_{s}', f'{S} Thigh', f'{S} Calf'), f'calf_{s}': (f'foot_{s}', f'{S} Calf', f'{S} Foot')})
    for i, f in enumerate(FINGERS):
        names = [f'{S} Finger{i}', f'{S} Finger{i}1', f'{S} Finger{i}2']
        for j in range(3):
            MAP[f'{f}_0{j + 1}_{s}'] = (names[j],)
            if j < 2:
                AIM[f'{f}_0{j + 1}_{s}'] = (f'{f}_0{j + 2}_{s}', names[j], names[j + 1])

ORDER = [b.name for b in rig.data.bones]  # parents first
PARENT = {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
TWIST = {}
for s in SIDES:
    for part, a, b in (('upperarm', f'upperarm_{s}', f'lowerarm_{s}'), ('lowerarm', f'lowerarm_{s}', f'hand_{s}'),
                       ('thigh', f'thigh_{s}', f'calf_{s}'), ('calf', f'calf_{s}', f'foot_{s}')):
        axis = REST_P[b] - REST_P[a]
        for i in (1, 2):
            n = f'{part}_twist_0{i}_{s}'
            TWIST[n] = (part, a, b, max(0, min(1, (REST_P[n] - REST_P[a]).dot(axis) / axis.length_squared)))


def roll(q, axis):
    """The part of q that turns about axis, as an angle."""
    angle = 2 * math.atan2(Vector((q.x, q.y, q.z)).dot(axis), q.w)
    return (angle + math.pi) % (2 * math.pi) - math.pi


def transfer(path, name):
    new = load(path)
    src = next(o for o in new if o.type == 'ARMATURE')
    bones = src.data.bones
    q0 = {b.name[6:]: b.matrix_local.to_quaternion() for b in bones}
    p0 = {b.name[6:]: b.matrix_local.translation.copy() for b in bones}

    # rest alignment, worked down each chain so roll is carried along
    align = {}
    for n in ORDER:
        base = align.get(PARENT[n], Quaternion())
        if n in AIM:
            child, a, b = AIM[n]
            d = (base @ (REST_P[child] - REST_P[n])).normalized()
            align[n] = d.rotation_difference((p0[b] - p0[a]).normalized()) @ base
            if n.startswith('hand'):  # and lay the palm the same way up
                s, S = n[-1], n[-1].upper()
                across = align[n] @ (REST_P[f'index_01_{s}'] - REST_P[f'pinky_01_{s}'])
                want = p0[f'{S} Finger1'] - p0[f'{S} Finger4']
                axis = (p0[b] - p0[a]).normalized()
                flat = lambda v: (v - axis * v.dot(axis)).normalized()
                align[n] = flat(across).rotation_difference(flat(want)) @ align[n]
        elif n.startswith(('upperarm', 'lowerarm')) or n[:-5] in FINGERS:
            align[n] = base
        else:
            align[n] = Quaternion()

    leg = lambda p, a, b, c: (p[a] - p[b]).length + (p[b] - p[c]).length
    scale = leg(REST_P, 'thigh_l', 'calf_l', 'foot_l') / leg(p0, 'L Thigh', 'L Calf', 'L Foot')
    action = src.animation_data.action
    action.name = 'source'  # leaves the name free for the new clip
    frames = int(round(action.frame_range[1])) + 1
    count = {n: np.empty((frames, 4), np.float32) for n in ORDER}
    place = np.empty((frames, 3), np.float32)
    low_target, low_source = [], []
    for f in range(frames):
        scene.frame_set(f)
        q, p = {}, {}
        for b in src.pose.bones:
            q[b.name[6:]] = b.matrix.to_quaternion() @ q0[b.name[6:]].inverted()
            p[b.name[6:]] = b.matrix.translation.copy()
        world = {}
        for n in ORDER:
            if n not in MAP:
                continue
            m = MAP[n]
            d = q[m[0]] if len(m) == 1 else q[m[0]].slerp(q[m[1]], m[2])
            if n.startswith('upperarm') and '_twist' not in n:  # room for a wider chest than the source's
                side = 1 if n.endswith('_l') else -1
                spread = math.radians(CONFIG['armsOut']) * side
                chest = q['Spine2']
                down = max(0.0, (d @ (p0[n[-1].upper() + ' Forearm'] - p0[n[-1].upper() + ' UpperArm'])).normalized().dot(chest @ Vector((0, 0, -1))))
                d = Quaternion(chest @ Vector((0, -1, 0)), spread * down) @ d
                extra = d @ (q[m[0]].inverted())
                world['spread_' + n[-1]] = extra
            elif n.startswith('lowerarm') or n.startswith('hand') or n[:-5] in FINGERS:
                d = world['spread_' + n[-1]] @ d
            world[n] = d @ align[n] @ REST_Q[n]
        for n, (part, a, b, t) in TWIST.items():
            parent = world[a]
            base = parent @ (REST_Q[a].inverted() @ REST_Q[n])
            axis_rest = (REST_P[b] - REST_P[a]).normalized()
            if part in ('lowerarm', 'calf'):
                other = world[b] @ REST_Q[b].inverted() @ align[b].inverted()
                own = parent @ REST_Q[a].inverted() @ align[a].inverted()
                axis = align[a] @ axis_rest
                angle = roll(own.inverted() @ other, axis) * t
            else:
                up = world['clavicle_' + n[-1] if part == 'upperarm' else 'pelvis']
                upq = up @ REST_Q['clavicle_' + n[-1] if part == 'upperarm' else 'pelvis'].inverted()
                own = parent @ REST_Q[a].inverted() @ align[a].inverted()
                axis = align[a] @ axis_rest
                angle = -roll(upq.inverted() @ own, axis) * (1 - t)
            now = parent @ REST_Q[a].inverted() @ axis_rest
            world[n] = Quaternion(now, angle) @ base
        # the hips keep the source's motion, scaled to these legs
        thighs = lambda P: (P['thigh_l'] + P['thigh_r']) / 2
        hips = p['Pelvis'] * scale
        src_hip = (p0['L Thigh'] + p0['R Thigh']) / 2
        offset = thighs(REST_P) - src_hip * scale
        pelvis = hips + offset - (thighs(REST_P) - REST_P['pelvis'])
        joint = {}
        for n in ORDER:
            parent = PARENT[n]
            if parent is None:
                joint[n] = pelvis
                local = REST_Q[n].inverted() @ world[n]
            else:
                rel = REST_Q[parent].inverted() @ REST_Q[n]
                joint[n] = joint[parent] + world[parent] @ (REST_Q[parent].inverted() @ (REST_P[n] - REST_P[parent]))
                local = rel.inverted() @ (world[parent].inverted() @ world[n])
            local.normalize()
            if f and np.dot(count[n][f - 1], local) < 0:
                local.negate()
            count[n][f] = local
        place[f] = pelvis
        low_target.append(min(joint[f'{b}_{s}'].z - REST_P[f'{b}_{s}'].z for b in ('foot', 'ball') for s in SIDES))
        low_source.append(min(p[f'{S} {b}'].z - p0[f'{S} {b}'].z for b in ('Foot', 'Toe0') for S in 'LR'))

    # plant the feet: lift or lower the hips by the difference in the lowest foot, smoothed
    fix = np.array(low_source) * scale - np.array(low_target)
    k = 5
    pad = np.concatenate([fix[-k - 1:-1], fix, fix[1:k + 1]]) if name in ('walk', 'run', 'sprint') else np.pad(fix, k, 'edge')
    place[:, 2] += np.convolve(pad, np.ones(2 * k + 1) / (2 * k + 1), 'valid')
    place[:, 2] -= SOLE
    # stay on the spot: take the steady travel out and remember how fast it was
    travel = place[-1] - place[0]
    speed = float(np.hypot(travel[0], travel[1]) / ((frames - 1) / 30))
    place[:, :2] -= np.linspace(0, 1, frames)[:, None] * travel[:2]
    if name in ('walk', 'run', 'sprint'):
        place[:, :2] -= place[:, :2].mean(0) - np.array(REST_P['pelvis'][:2])

    out = bpy.data.actions.new(name)
    rig.animation_data_create()
    rig.animation_data.action = out
    times = np.arange(frames, dtype=np.float32)

    def curve(path, index, values):
        c = out.fcurve_ensure_for_datablock(rig, path, index=index)
        c.keyframe_points.add(frames)
        c.keyframe_points.foreach_set('co', np.stack([times, values], 1).ravel())
        c.keyframe_points.foreach_set('interpolation', [1] * frames)
        c.update()

    for n in ORDER:
        for i in range(4):
            curve(f'pose.bones["{n}"].rotation_quaternion', i, count[n][:, i])
    inv = REST_Q['pelvis'].inverted()
    local = np.array([inv @ (Vector(x) - REST_P['pelvis']) for x in place], np.float32)
    for i in range(3):
        curve('pose.bones["pelvis"].location', i, local[:, i])
    out.use_fake_user = True
    rig.animation_data.action = None
    for o in new:
        a = o.animation_data and o.animation_data.action
        bpy.data.objects.remove(o)
        if a:
            bpy.data.actions.remove(a)
    print(f'  {name}: {frames} frames, {speed:.2f} m/s, feet corrected by up to {np.abs(fix).max() * 100:.1f} cm')
    return round(speed, 3)


speeds = {}
for file in sorted(os.listdir(CLIPS)):
    if file.endswith('.glb'):
        name = file[:-4]
        if any(c['name'] == name for c in json.load(open(os.path.join(HERE, '..', 'clips.json')))['clips']):
            speeds[name] = transfer(os.path.join(CLIPS, file), name)
rig['speeds'] = json.dumps({k: v for k, v in speeds.items() if k in ('walk', 'run', 'sprint')})

for b in rig.pose.bones:
    b.rotation_mode = 'QUATERNION'
    b.matrix_basis = Matrix()
if 'weights' in face:
    for m, _ in parts:
        if 'weights' in m:
            del m['weights']
tris = sum(len(p.vertices) - 2 for m, _ in parts for p in m.data.polygons)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_animation_mode='ACTIONS', export_morph_normal=True, export_extras=True,
                          export_force_sampling=False, export_optimize_animation_size=False, export_image_format='AUTO', export_yup=True,
                          export_vertex_color='ACTIVE', export_active_vertex_color_when_no_material=False)
print(f'{PERSON}: {tris} triangles, {len(ORDER)} bones, {os.path.getsize(OUT) / 1e6:.1f} MB')
