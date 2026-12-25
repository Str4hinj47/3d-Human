"""Turns one of the MetaHuman samples into a knight: armour made to measure, sword and shield moves.

    blender -b -P tools/knight/build.py -- <id> <source.glb> <sword pack .blend> <UAL .gltf> <out.glb>

The skeleton, skin and texture work is the same as for the people of the loft, so those parts of
tools/people/build.py are run as they are; only its clothes are swapped and its clips are not used.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

PERSON, SOURCE, SWORDS, LIBRARY, OUT = sys.argv[sys.argv.index('--') + 1:][:5]
FOLDER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, FOLDER)
import armour  # noqa: E402

PEOPLE = os.path.join(FOLDER, '..', 'people', 'build.py')
code = open(PEOPLE).read()
body, rest_of_it = code.split('# skin that is always under cloth goes away')
clips = rest_of_it.split('# ---------------------------------------------------------------- clips')[1].split('def transfer(')[0]
shared = {'__name__': '__main__', '__file__': PEOPLE}
sys.argv = ['blender', '--', PERSON, SOURCE, '', OUT]
exec(compile(body, PEOPLE, 'exec'), shared)
rig = shared['rig']

# ---------------------------------------------------------------- armour

# plain colours for ordinary viewers; the app has its own (src/knight/look.js)
COLOURS = {'mail': (0.30, 0.30, 0.32, 1, 0.45), 'leather': (0.09, 0.045, 0.025, 0, 0.6), 'belt': (0.07, 0.03, 0.018, 0, 0.5), 'brass': (0.6, 0.4, 0.14, 1, 0.35),
           'steel': (0.55, 0.56, 0.58, 1, 0.3), 'darksteel': (0.22, 0.22, 0.23, 1, 0.42), 'dark': (0.002, 0.002, 0.002, 0, 1), 'surcoat': (0.03, 0.06, 0.25, 0, 0.85),
           'blade': (0.68, 0.69, 0.71, 1, 0.18), 'wood': (0.2, 0.11, 0.05, 0, 0.7), 'shield': (0.04, 0.07, 0.27, 0, 0.55)}
made = {}
for n, (red, green, blue, metal, rough) in COLOURS.items():
    m = made[n] = bpy.data.materials.new('k-' + n)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (red, green, blue, 1)
    b.inputs['Metallic'].default_value, b.inputs['Roughness'].default_value = metal, rough
    m.use_backface_culling = n not in ('surcoat', 'steel', 'mail')
fit = armour.Fitting(rig, [m for m, _ in shared['parts']], made)
for piece in 'mail shoes gloves cuffs surcoat strap coif nasal great poleyns sword shield'.split():
    o = getattr(fit, piece)()
    print(f'  {piece}: {sum(len(p.vertices) - 2 for p in o.data.polygons)} triangles')
m = fit.skin.modifiers.new('d', 'DECIMATE')
m.ratio = 0.42
fit.skin.modifiers.move(len(fit.skin.modifiers) - 1, 0)
bpy.context.view_layer.objects.active = fit.skin
bpy.ops.object.modifier_apply(modifier='d')


def join(objects, name):
    for o in objects:
        while len(o.data.uv_layers) > 1:
            o.data.uv_layers.remove(o.data.uv_layers[-1])
        o.data.uv_layers[0].name = 'UVMap'
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    objects[0].name = objects[0].data.name = name
    return objects[0]


hair = next(o for o in bpy.data.objects if o.name == 'Hair')
bpy.data.objects.remove(hair)
join([o for o in fit.made if o.name in ('Mail', 'Shoes', 'Gloves', 'Cuffs', 'Belt', 'Buckle', 'Coif', 'Poleyns')], 'Armour')
# the few face shapes a fighter needs
SHAPES = ('Basis', 'eyeBlinkLeft', 'eyeBlinkRight', 'eyeSquintLeft', 'eyeSquintRight', 'browDownLeft', 'browDownRight', 'jawOpen', 'mouthStretchLeft', 'mouthStretchRight',
          'noseSneerLeft', 'noseSneerRight', 'eyeWideLeft', 'eyeWideRight')
for o in bpy.data.objects:
    if o.type == 'MESH' and o.data.shape_keys:
        for k in [k for k in o.data.shape_keys.key_blocks if k.name not in SHAPES and k != o.data.shape_keys.reference_key]:
            o.shape_key_remove(k)
        print('  shapes', o.name, [k.name for k in o.data.shape_keys.key_blocks])
shared['parts'][:] = [(o, None) for o in bpy.data.objects if o.type == 'MESH' and o.parent == rig]
if 'weights' in shared['face']:
    del shared['face']['weights']
exec(compile(clips, PEOPLE, 'exec'), shared)
ORDER, PARENT, TWIST, FINGERS, REST_P, REST_Q, SOLE, roll = (shared[k] for k in 'ORDER PARENT TWIST FINGERS REST_P REST_Q SOLE roll'.split())

# ---------------------------------------------------------------- hands and the shield arm

grip = {}  # finger bone: turn from the open hand to the fist, in the space of the body at rest
for s in 'lr':
    _, up, palm = fit.grip(s)
    along = (REST_P[f'middle_01_{s}'] - REST_P[f'hand_{s}']).normalized()
    hinge = along.cross(palm).normalized()
    for f in FINGERS:
        for j, bend in enumerate((22, 34, 30) if f == 'thumb' else (62, 82, 48)):
            axis = hinge
            if f == 'thumb':  # comes across the front of the fingers
                d = (REST_P[f'thumb_03_{s}'] - REST_P[f'thumb_02_{s}']).normalized()
                axis = d.cross((palm * 0.6 - up).normalized()).normalized()
            turn = Quaternion(axis, math.radians(bend))
            before = grip.get(f'{f}_0{j}_{s}', Quaternion())
            grip[f'{f}_0{j + 1}_{s}'] = turn @ before
# where the sword points when the hand rests
_, up, palm = fit.grip('r')
edge0 = up.cross(palm).normalized()
long0 = (up + edge0 * 0.16).normalized()
edge0 = (edge0 - long0 * edge0.dot(long0)).normalized()


def frame(a, b):
    """A rotation whose x is a and whose y is b, as near as it goes."""
    a = Vector(a).normalized()
    b = Vector(b)
    b = (b - a * b.dot(a)).normalized()
    return Matrix((a, b, a.cross(b))).transposed().to_quaternion()


low0 = (REST_P['hand_l'] - REST_P['lowerarm_l']).normalized()
up0 = (REST_P['lowerarm_l'] - REST_P['upperarm_l']).normalized()
out0 = Vector(fit.shieldat[1])


def shield_arm(upper, lower, out):
    """Turns for the left arm, in the space of the chest: where each half points and which way the shield faces."""
    return up0.rotation_difference(Vector(upper).normalized()), frame(lower, out) @ frame(low0, out0).inverted()


CARRY = shield_arm((0.34, -0.12, -0.93), (-0.22, -0.95, 0.02), (0.93, -0.30, 0.0))
BLOCK = shield_arm((0.18, -0.62, -0.76), (-0.90, -0.42, 0.18), (-0.05, -1.0, 0.10))

# ---------------------------------------------------------------- clips from other skeletons


def names(spine, limbs):
    table = {'pelvis': (spine[0],), 'spine_01': (spine[1],), 'spine_02': (spine[1], spine[2], 0.5), 'spine_03': (spine[2],), 'spine_04': (spine[2], spine[3], 0.5),
             'spine_05': (spine[3],), 'neck_01': (spine[4],), 'neck_02': (spine[4], spine[5], 0.5), 'head': (spine[5],)}
    aim = {}
    for s in 'lr':
        S = s.upper()
        for mine, theirs in zip(('clavicle', 'upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot', 'ball'), limbs):
            table[f'{mine}_{s}'] = (f'{theirs}.{S}',)
        l = [f'{x}.{S}' for x in limbs]
        aim.update({f'upperarm_{s}': (f'lowerarm_{s}', l[1], l[2]), f'lowerarm_{s}': (f'hand_{s}', l[2], l[3]),
                    f'thigh_{s}': (f'calf_{s}', l[4], l[5]), f'calf_{s}': (f'foot_{s}', l[5], l[6])})
    return table, aim


CORE = names(['spine', 'spine.001', 'spine.002', 'spine.003', 'spine.004', 'spine.006'], ['shoulder', 'upper_arm', 'forearm', 'hand', 'thigh', 'shin', 'foot', 'toe'])
UAL = names(['DEF-hips', 'DEF-spine.001', 'DEF-spine.002', 'DEF-spine.003', 'DEF-neck', 'DEF-head'],
            ['DEF-shoulder', 'DEF-upper_arm', 'DEF-forearm', 'DEF-hand', 'DEF-thigh', 'DEF-shin', 'DEF-foot', 'DEF-toe'])
scene = bpy.context.scene
speeds, travel = {}, {}


def transfer(src, tables, action, name, first, last, seconds, sword=None, root=None, loop=False, arm=0.85, pose=None):
    """Bakes frames `first` to `last` of a clip as `name`, at 30 a second. `arm` is how far the left arm obeys the shield."""
    table, aim = tables
    bones = src.data.bones
    q0 = {b.name: b.matrix_local.to_quaternion() for b in bones}
    p0 = {b.name: b.matrix_local.translation.copy() for b in bones}
    align = {}
    for n in ORDER:
        base = align.get(PARENT[n], Quaternion())
        if n in aim:
            child, a, b = aim[n]
            d = (base @ (REST_P[child] - REST_P[n])).normalized()
            align[n] = d.rotation_difference((p0[b] - p0[a]).normalized()) @ base
        elif n.startswith(('upperarm', 'lowerarm', 'hand')) or n in grip:
            align[n] = base
        else:
            align[n] = Quaternion()
    leg = lambda p, a, b, c: (p[a] - p[b]).length + (p[b] - p[c]).length
    limbs = [table[k + '_l'][0] for k in ('thigh', 'calf', 'foot')]
    scale = leg(REST_P, 'thigh_l', 'calf_l', 'foot_l') / leg(p0, *limbs)
    src.animation_data_create()
    for t in src.animation_data.nla_tracks:
        t.mute = True
    src.animation_data.action = action
    src.animation_data.action_slot = action.slots[0]
    frames = max(1, int(round(seconds * 30))) + (1 if pose is None else 0)
    turn = {n: np.empty((frames, 4), np.float32) for n in ORDER}
    place, moved, low_target, low_source, feet = np.empty((frames, 3), np.float32), np.zeros((frames, 2)), [], [], []
    flip = None
    for f in range(frames):
        t = first + (last - first) * (f / max(1, frames - 1))
        scene.frame_set(int(t), subframe=t % 1)
        q = {b.name: b.matrix.to_quaternion() @ q0[b.name].inverted() for b in src.pose.bones}
        p = {b.name: b.matrix.translation.copy() for b in src.pose.bones}
        world = {}
        for n in ORDER:
            if n in TWIST:
                continue
            m = table.get(n)
            if m:
                d = (q[m[0]] if len(m) == 1 else q[m[0]].slerp(q[m[1]], m[2])) @ align[n]
            elif n in grip:
                d = world['hand_' + n[-1]] @ REST_Q['hand_' + n[-1]].inverted() @ grip[n]
            else:
                parent = PARENT[n]
                d = world[parent] @ REST_Q[parent].inverted() if parent else Quaternion()
            chest = lambda: world['spine_05'] @ REST_Q['spine_05'].inverted()
            if n == 'upperarm_l':
                d = d.slerp(chest() @ (pose or CARRY)[0], 1 if pose else arm)
            elif n == 'lowerarm_l':
                d = d.slerp(chest() @ (pose or CARRY)[1], 1 if pose else arm)
            elif n == 'hand_l':
                d = world['lowerarm_l'] @ REST_Q['lowerarm_l'].inverted()
            elif n == 'hand_r':
                if sword:
                    m3 = sword.matrix_world.to_3x3().normalized()
                    long, edge = m3.col[2].copy(), m3.col[0].copy()
                    own = world['lowerarm_r'] @ REST_Q['lowerarm_r'].inverted()
                    if flip is None:  # both edges are the same, so take the one that spares the wrist
                        flip = 1 if (own @ edge0).dot(edge) > 0 else -1
                    d = frame(long, edge * flip) @ frame(long0, edge0).inverted()
                else:
                    d = world['lowerarm_r'] @ REST_Q['lowerarm_r'].inverted()
            world[n] = d @ REST_Q[n]
        for n, (part, a, b, k) in TWIST.items():
            own = world[a] @ REST_Q[a].inverted()
            axis = (REST_P[b] - REST_P[a]).normalized()
            if part in ('lowerarm', 'calf'):
                angle = roll(own.inverted() @ world[b] @ REST_Q[b].inverted(), axis) * k
            else:
                up = 'clavicle_' + n[-1] if part == 'upperarm' else 'pelvis'
                angle = -roll((world[up] @ REST_Q[up].inverted()).inverted() @ own, axis) * (1 - k)
            world[n] = Quaternion(own @ axis, angle) @ own @ REST_Q[n]
        if root:
            moved[f] = p[root].xy - p0[root].xy
        hips = p[table['pelvis'][0]].copy()
        hips.xy -= Vector(moved[f])
        moved[f] *= scale
        source_hip = (p0[table['thigh_l'][0]] + p0[table['thigh_r'][0]]) / 2
        hips = hips * scale + (REST_P['thigh_l'] + REST_P['thigh_r']) / 2 - source_hip * scale
        pelvis = hips - (REST_P['thigh_l'] + REST_P['thigh_r']) / 2 + REST_P['pelvis'] + (source_hip - p0[table['pelvis'][0]]) * scale
        joint = {}
        for n in ORDER:
            parent = PARENT[n]
            if parent is None:
                joint[n] = pelvis
                local = REST_Q[n].inverted() @ world[n]
            else:
                joint[n] = joint[parent] + world[parent] @ (REST_Q[parent].inverted() @ (REST_P[n] - REST_P[parent]))
                local = (REST_Q[parent].inverted() @ REST_Q[n]).inverted() @ (world[parent].inverted() @ world[n])
            local.normalize()
            if f and np.dot(turn[n][f - 1], local) < 0:
                local.negate()
            turn[n][f] = local
        place[f] = pelvis
        lows = {s: min(joint[f'{b}_{s}'].z - REST_P[f'{b}_{s}'].z for b in ('foot', 'ball')) for s in 'lr'}
        low_target.append(min(lows.values()))
        low_source.append(min(p[table[f'{b}_{s}'][0]].z - p0[table[f'{b}_{s}'][0]].z for b in ('foot', 'ball') for s in 'lr'))
        feet.append((lows, {s: joint[f'ball_{s}'].copy() for s in 'lr'}))
    low = np.array(low_source) * scale
    low -= min(0, np.percentile(low, 20))
    k = min(5, frames - 1)
    fix = low - np.array(low_target)
    if k:
        pad = np.concatenate([fix[-k - 1:-1], fix, fix[1:k + 1]]) if loop else np.pad(fix, k, 'edge')
        fix = np.convolve(pad, np.ones(2 * k + 1) / (2 * k + 1), 'valid')
    place[:, 2] += fix - SOLE
    if loop:  # how fast the ground must pass: the speed of whichever foot is down
        steps = []
        for (la, a), (_, b) in zip(feet, feet[1:]):
            s = min(la, key=la.get)
            steps.append((b[s].xy - a[s].xy).length * 30)
        speeds[name] = round(float(np.median(steps)), 3)
        for n in ORDER:  # last frame equals the first
            turn[n][-1] = turn[n][0] if np.dot(turn[n][-1], turn[n][0]) > 0 else -turn[n][0]
        place[-1] = place[0]
    if root and np.abs(moved).max() > 0.02:
        travel[name] = [[round(float(-y), 3), round(float(x), 3)] for x, y in moved]
    out = bpy.data.actions.new('new ' + name)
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
            curve(f'pose.bones["{n}"].rotation_quaternion', i, turn[n][:, i])
    inv = REST_Q['pelvis'].inverted()
    local = np.array([inv @ (Vector(x) - REST_P['pelvis']) for x in place], np.float32)
    for i in range(3):
        curve('pose.bones["pelvis"].location', i, local[:, i])
    out.use_fake_user = True
    rig.animation_data.action = None
    baked.append((out, name))
    print(f'  {name}: {frames} frames, {speeds.get(name, "")}{" travels" if name in travel else ""}, feet corrected by up to {np.abs(fix).max() * 100:.1f} cm')


for b in rig.pose.bones:
    b.rotation_mode = 'QUATERNION'
baked = []
mine = set(bpy.data.objects)
with bpy.data.libraries.load(SWORDS) as (there, here):
    here.objects = ['Human', 'Longsword']
    here.actions = [a for a in there.actions if a.startswith(('Idle', 'Walk', 'Sprint', 'Death', 'Damage', 'SS_Main'))]
human, longsword = here.objects
for o in (human, longsword):
    scene.collection.objects.link(o)
acts = {a.name: a for a in here.actions}
for name, action, a, b, seconds, loop, arm in (
        ('idle', 'Idle', 1, 143, 4.7, True, 0.9),
        ('walk', 'Walk_F', 1, 32, 1.0, True, 0.9), ('back', 'Walk_B', 1, 32, 1.0, True, 0.9), ('left', 'Walk_L', 1, 32, 1.0, True, 0.9), ('right', 'Walk_R', 1, 32, 1.0, True, 0.9),
        ('run', 'Sprint', 1, 27, 0.72, True, 0.75),
        ('cut1', 'SS_Main_Light_Attack_01', 1, 65, 1.07, False, 0.8), ('cut2', 'SS_Main_Light_Attack_02', 1, 64, 1.05, False, 0.8), ('cut3', 'SS_Main_Light_Attack_03', 1, 67, 1.1, False, 0.8),
        ('wind', 'SS_Main_Charge01_Start', 1, 25, 0.42, False, 0.8), ('heavy', 'SS_Main_Charge01_Heavy', 2, 65, 1.05, False, 0.8), ('charge', 'SS_Main_Run_Attack', 1, 60, 0.98, False, 0.7),
        ('hit1', 'DamageReact_M_F1', 1, 15, 0.5, False, 0.7), ('hit2', 'DamageReact_M_F2', 1, 15, 0.5, False, 0.7), ('jolt', 'DamageReact_L_F', 1, 14, 0.45, False, 0.9),
        ('death', 'Death', 1, 32, 1.25, False, 0.5)):
    transfer(human, CORE, acts[action], name, a, b, seconds, longsword, 'Root', loop, arm)
transfer(human, CORE, acts['Idle'], 'block', 1, 1, 0, longsword, None, False, 1, BLOCK)
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=LIBRARY)
other = next(o for o in bpy.data.objects if o not in before and o.type == 'ARMATURE')
transfer(other, UAL, bpy.data.actions['Roll'], 'roll', 0, 35, 1.0, None, None, False, 0.35)
for o in [o for o in bpy.data.objects if o not in mine]:
    bpy.data.objects.remove(o)
for a in [a for a in bpy.data.actions if a not in [b for b, _ in baked]]:
    bpy.data.actions.remove(a)
for a, name in baked:
    a.name = name

rig['knight'] = json.dumps({'speeds': speeds, 'travel': travel, 'blade': fit.blade, 'shield': fit.shieldat})
for b in rig.pose.bones:
    b.matrix_basis = Matrix()
scene.frame_set(0)
bpy.ops.wm.save_as_mainfile(filepath=OUT.replace('.glb', '.blend'), relative_remap=False)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_animation_mode='ACTIONS', export_morph_normal=True, export_extras=True,
                          export_force_sampling=False, export_optimize_animation_size=False, export_image_format='AUTO', export_yup=True,
                          export_vertex_color='NONE')
print(f'{PERSON}: {len(ORDER)} bones, {os.path.getsize(OUT) / 1e6:.1f} MB')
