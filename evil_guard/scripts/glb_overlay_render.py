"""Render the SHIPPED GLB exactly as the preview renders it, with the joint lines the
preview draws (joint head -> tail in world space), so the mismatch is visible.

  XRAY2_SRC=<glb|blend> XRAY2_CLIP=Idle XRAY2_T=<frame> python3 glb_overlay_render.py

Outputs renders/xray2_<tag>_{hand,full}.png
"""
import bpy, os, math, sys
from mathutils import Vector

SRC = os.environ.get('XRAY2_SRC', '/home/user/work/export/evil_guard_final.glb')
CLIP = os.environ.get('XRAY2_CLIP', 'Idle')
FR = int(os.environ.get('XRAY2_T', '17'))
TAG = os.environ.get('XRAY2_TAG', 'glb')
OUT = '/home/user/work/renders'
SIDE = os.environ.get('XRAY2_SIDE', 'L')

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

if SRC.endswith('.glb'):
    bpy.ops.import_scene.gltf(filepath=SRC)
else:
    bpy.ops.wm.open_mainfile(filepath=SRC)

arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
obs = [o for o in bpy.data.objects if o.type == 'MESH']
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 60

# pick the clip
act = bpy.data.actions.get(CLIP)
if act is None and len(bpy.data.actions):
    act = list(bpy.data.actions)[0]
if act:
    arm.animation_data.action = act
    try:
        if len(act.slots):
            arm.animation_data.action_slot = act.slots[0]
    except Exception as e:
        print('slot:', e)
sc.frame_set(FR)
bpy.context.view_layer.update()
print(f"{TAG}: clip={act.name if act else None} frame={FR} meshes={[o.name for o in obs]}")

# ---- bone polyline, in world space, from the posed bones (same as three.js matrixWorld)
dg = bpy.context.evaluated_depsgraph_get()
ao = next(o for o in dg.objects if o.type == 'ARMATURE')
def emission_mat(name, col, strength):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (200, 0)
    em = nt.nodes.new('ShaderNodeEmission'); em.location = (-100, 0)
    em.inputs[0].default_value = (*col, 1)
    em.inputs[1].default_value = strength
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    return m


DIGCOL = {'thumb': (1.0, 0.18, 0.12), 'index': (1.0, 0.85, 0.05),
          'middle': (0.1, 0.95, 1.0), 'ring': (1.0, 0.25, 0.95), 'pinky': (1.0, 0.5, 0.02)}
cu = bpy.data.curves.new('bones', 'CURVE')
cu.dimensions = '3D'
cu.bevel_depth = 0.0026
cu.bevel_resolution = 2
cu.resolution_u = 6
cu.use_fill_caps = True
for pb in ao.pose.bones:
    M = ao.matrix_world @ pb.matrix
    h = M @ Vector((0, 0, 0))
    t = M @ Vector((0, pb.bone.length, 0))
    m = M @ Vector((0, pb.bone.length * 0.5, 0))
    d = pb.name.split('_')[0]
    sp = cu.splines.new('POLY')
    if d in DIGCOL:
        sp.points.add(2)
        for pt, v in zip(sp.points, (h, m, t)):
            pt.co = (v.x, v.y, v.z, 1)
    else:
        sp.points.add(1)
        sp.points[0].co = (h.x, h.y, h.z, 1)
        sp.points[1].co = (t.x, t.y, t.z, 1)
bo = bpy.data.objects.new('bones', cu)
sc.collection.objects.link(bo)
bo.data.materials.append(emission_mat('MB_body', (0.45, 0.5, 0.55), 2.0))
for k, c in DIGCOL.items():
    bo.data.materials.append(emission_mat(f'BONE_{k}', c, 3.0))
for sp in cu.splines:
    pass
i = 0
for pb, sp in zip(ao.pose.bones, cu.splines):
    d = pb.name.split('_')[0]
    sp.material_index = (list(DIGCOL).index(d) + 1) if d in DIGCOL else 0
bo.visible_shadow = False

# ---- mesh look
for o in obs:
    o.visible_shadow = False
    for ms in o.material_slots:
        m = ms.material
        if not m:
            continue
        bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        out = next((n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL'), None)
        if bsdf is None or out is None:
            o.material_slots.clear()
            continue
        bsdf.inputs['Roughness'].default_value = 0.55
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = 0.15
        m.node_tree.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

sc.render.engine = os.environ.get('XRAY2_ENGINE', 'CYCLES')
if hasattr(sc, 'cycles'):
    sc.cycles.samples = 24
sc.render.resolution_x = sc.render.resolution_y = 700
sc.display.shading.light = 'STUDIO'
sc.display.shading.color_type = 'MATERIAL'
sc.display.shading.show_backface_culling = False
w = sc.world or bpy.data.worlds.new('W')
sc.world = w
if not any(n.type == 'BACKGROUND' for n in w.node_tree.nodes):
    w.node_tree.nodes.clear()
    bg = w.node_tree.nodes.new('ShaderNodeBackground')
    li = w.node_tree.nodes.new('ShaderNodeOutputWorld')
    w.node_tree.links.new(bg.outputs[0], li.inputs['Surface'])
bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value = (0.55, 0.58, 0.62, 1)
bg.inputs[1].default_value = 1.6

sun = bpy.data.lights.new('sun', 'SUN')
sun.energy = 2.0
sun.angle = 0.3
so = bpy.data.objects.new('sun', sun)
sc.collection.objects.link(so)
so.rotation_euler = (math.radians(52), 0, math.radians(35))
for nm, rot, en in (('fill', (math.radians(110), 0, math.radians(-30)), 1.2),
                    ('rim', (math.radians(-35), 0, math.radians(160)), 0.9)):
    L = bpy.data.lights.new(nm, 'SUN'); L.energy = en; L.angle = 0.4
    o = bpy.data.objects.new(nm, L); sc.collection.objects.link(o); o.rotation_euler = rot
    o.visible_shadow = False


def shoot(name, target, direction, ortho_scale, path):
    cd = bpy.data.cameras.new(name)
    cd.type = 'ORTHO'
    cd.ortho_scale = ortho_scale
    cam = bpy.data.objects.new(name, cd)
    sc.collection.objects.link(cam)
    d = Vector(direction).normalized()
    cam.location = Vector(target) + d * 4.0
    up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Z').to_euler()
    sc.camera = cam
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print('wrote', path)


hand = None
for nm in (f'finger.index_01.{SIDE}', f'hand.{SIDE}'):
    if nm in ao.pose.bones:
        pb = ao.pose.bones[nm]
        hand = (ao.matrix_world @ pb.matrix) @ Vector((0, 0.5 * pb.bone.length, 0))
        print('hand target from', nm, tuple(round(v, 3) for v in hand))
        break
if hand is None:
    hand = Vector((0, 0, 0.9))
tgt = (hand.x, hand.y, hand.z)
shoot('c_hand', tgt, (0.55, -0.75, 0.22), 0.26, f'{OUT}/xray2_{TAG}_hand.png')
shoot('c_hand_in', tgt, (-0.75, -0.55, 0.10), 0.22, f'{OUT}/xray2_{TAG}_hand_inner.png')
shoot('c_hand_side', tgt, (0.05, -1.0, 0.08), 0.24, f'{OUT}/xray2_{TAG}_hand_side.png')
shoot('c_hand_top', tgt, (0.10, -0.15, 1.0), 0.22, f'{OUT}/xray2_{TAG}_hand_top.png')
shoot('c_full', (0, 0, 0.95), (0.55, -0.75, 0.18), 2.3, f'{OUT}/xray2_{TAG}_full.png')
if os.environ.get('XRAY2_SKELETAL'):
    for o in obs:
        o.hide_render = True
    shoot('c_skel_side', tgt, (0.05, -1.0, 0.08), 0.24, f'{OUT}/xray2_{TAG}_skel_side.png')
    shoot('c_skel_in', tgt, (-0.75, -0.55, 0.10), 0.22, f'{OUT}/xray2_{TAG}_skel_inner.png')
print('done')
