"""Materials for the poleaxe, then bake them into one 2048 atlas.

Three procedural shaders - forged steel, worked iron, oiled hickory - each reading the
`wear` vertex attribute so the ground edges come out bright and smooth while the bodies
stay dark and rough. Everything is driven from UV space (not object space) because the
shipped mesh sits in bind space, where an object-space grain would run across the grain.

Baked maps, one atlas, glTF conventions:
  axe_base.png   baseColor
  axe_orm.png    R=occlusion  G=roughness  B=metallic
  axe_normal.png tangent-space normal
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, '/home/user/work')

BLEND = '/home/user/work/axe_stage1.blend'
OUT = '/home/user/work/export'
SIZE = 2048
MARGIN = 12


def nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (900, 0); out.name = 'OUT'
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled'); bsdf.location = (560, 0); bsdf.name = 'BSDF'
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    tgt = nt.nodes.new('ShaderNodeTexImage'); tgt.location = (560, -420); tgt.name = 'BAKE'
    tgt.image = None
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.location = (-1200, 0); uv.uv_map = 'UVMap'
    return nt, out, bsdf, tgt, uv


def attr(nt, name):
    n = nt.nodes.new('ShaderNodeAttribute'); n.attribute_name = name
    return n


# which node/socket carries each PBR channel of each shader, recorded as they are built
BAKE_SRC = {}


def remember(mat, kind, node, socket='Color'):
    """A DIFFUSE bake returns black for metallic=1 shaders, so base colour and roughness
    are pulled out through an Emission fed from the recorded socket instead."""
    node.name = node.name if node.name else kind
    BAKE_SRC.setdefault(mat.name, {})[kind] = (node.name, socket)


def noise(nt, x, y, scale, detail=4):
    n = nt.nodes.new('ShaderNodeTexNoise'); n.location = (x, y)
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = 0.62
    return n


def steel(bpy, mat):
    nt, out, bsdf, tgt, uv = nodes(mat)
    we = attr(nt, 'wear')
    grind = noise(nt, -900, 260, 190, 6)
    blotch = noise(nt, -900, 60, 22, 4)
    # dark forge scale -> bright ground edge
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-620, 240)
    ramp.color_ramp.elements[0].position = 0.32
    ramp.color_ramp.elements[0].color = (0.115, 0.118, 0.126, 1)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.335, 0.345, 0.360, 1)
    nt.links.new(grind.outputs['Fac'], ramp.inputs['Fac'])
    mixw = nt.nodes.new('ShaderNodeMixRGB'); mixw.location = (-320, 300); mixw.blend_type = 'MIX'
    mixw.inputs['Color2'].default_value = (0.560, 0.570, 0.585, 1)     # polished edge
    nt.links.new(we.outputs['Fac'], mixw.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], mixw.inputs['Color1'])
    tint = nt.nodes.new('ShaderNodeMixRGB'); tint.location = (-60, 300); tint.blend_type = 'MULTIPLY'
    tint.inputs['Fac'].default_value = 0.22
    tint.inputs['Color2'].default_value = (0.94, 0.96, 1.02, 1)
    nt.links.new(mixw.outputs['Color'], tint.inputs['Color1'])
    nt.links.new(tint.outputs['Color'], bsdf.inputs['Base Color'])
    tint.name = 'COL_OUT'; remember(mat, 'color', tint, 'Color')
    bsdf.inputs['Metallic'].default_value = 1.0
    # roughness: 0.06 polished edge -> 0.42 forged body, plus grind streaks
    r1 = nt.nodes.new('ShaderNodeMapRange'); r1.location = (-320, -60)
    r1.inputs['From Min'].default_value = 0.0; r1.inputs['From Max'].default_value = 1.0
    r1.inputs['To Min'].default_value = 0.44; r1.inputs['To Max'].default_value = 0.07
    nt.links.new(we.outputs['Fac'], r1.inputs['Value'])
    add = nt.nodes.new('ShaderNodeMath'); add.location = (-60, -60); add.operation = 'MULTIPLY_ADD'
    nt.links.new(blotch.outputs['Fac'], add.inputs[0])
    add.inputs[1].default_value = 0.14
    nt.links.new(r1.outputs['Result'], add.inputs[2])
    cl = nt.nodes.new('ShaderNodeClamp'); cl.location = (200, -60)
    cl.inputs['Min'].default_value = 0.05; cl.inputs['Max'].default_value = 0.62
    nt.links.new(add.outputs[0], cl.inputs['Value'])
    nt.links.new(cl.outputs['Result'], bsdf.inputs['Roughness'])
    cl.name = 'RGH_OUT'; remember(mat, 'rough', cl, 'Result')
    # bump: fine quench grain plus lengthwise grind lines
    wave = nt.nodes.new('ShaderNodeTexWave'); wave.location = (-900, -320)
    wave.inputs['Scale'].default_value = 46; wave.inputs['Distortion'].default_value = 6.5
    wave.inputs['Detail'].default_value = 2.0
    nt.links.new(uv.outputs['UV'], wave.inputs['Vector'])
    mixb = nt.nodes.new('ShaderNodeMixRGB'); mixb.location = (-620, -320)
    mixb.inputs['Fac'].default_value = 0.45
    nt.links.new(grind.outputs['Fac'], mixb.inputs['Color1'])
    nt.links.new(wave.outputs['Fac'], mixb.inputs['Color2'])
    bmp = nt.nodes.new('ShaderNodeBump'); bmp.location = (200, -320)
    bmp.inputs['Strength'].default_value = 0.05
    nt.links.new(mixb.outputs['Color'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])


def iron(bpy, mat):
    nt, out, bsdf, tgt, uv = nodes(mat)
    we = attr(nt, 'wear')
    mart = noise(nt, -900, 200, 130, 5)
    rust = noise(nt, -900, -40, 15, 6)
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-620, 220)
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.058, 0.056, 0.058, 1)
    ramp.color_ramp.elements[1].position = 0.82
    ramp.color_ramp.elements[1].color = (0.205, 0.205, 0.210, 1)
    nt.links.new(mart.outputs['Fac'], ramp.inputs['Fac'])
    rr = nt.nodes.new('ShaderNodeValToRGB'); rr.location = (-620, -60)
    rr.color_ramp.elements[0].position = 0.34
    rr.color_ramp.elements[1].position = 0.52
    nt.links.new(rust.outputs['Fac'], rr.inputs['Fac'])
    mixr = nt.nodes.new('ShaderNodeMixRGB'); mixr.location = (-320, 160); mixr.blend_type = 'MIX'
    mixr.inputs['Color2'].default_value = (0.145, 0.082, 0.052, 1)     # rust in the pits
    inv = nt.nodes.new('ShaderNodeMath'); inv.location = (-460, -160); inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(rr.outputs['Color'], inv.inputs[1])
    sc = nt.nodes.new('ShaderNodeMath'); sc.location = (-320, -160); sc.operation = 'MULTIPLY'
    sc.inputs[1].default_value = 0.55
    nt.links.new(inv.outputs[0], sc.inputs[0])
    nt.links.new(sc.outputs[0], mixr.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], mixr.inputs['Color1'])
    mixw = nt.nodes.new('ShaderNodeMixRGB'); mixw.location = (-60, 260)
    mixw.inputs['Color2'].default_value = (0.42, 0.42, 0.44, 1)
    nt.links.new(we.outputs['Fac'], mixw.inputs['Fac'])
    nt.links.new(mixr.outputs['Color'], mixw.inputs['Color1'])
    nt.links.new(mixw.outputs['Color'], bsdf.inputs['Base Color'])
    mixw.name = 'COL_OUT'; remember(mat, 'color', mixw, 'Color')
    bsdf.inputs['Metallic'].default_value = 1.0
    rgh = nt.nodes.new('ShaderNodeMapRange'); rgh.location = (-320, -320)
    rgh.inputs['To Min'].default_value = 0.62; rgh.inputs['To Max'].default_value = 0.20
    nt.links.new(we.outputs['Fac'], rgh.inputs['Value'])
    nt.links.new(rgh.outputs['Result'], bsdf.inputs['Roughness'])
    rgh.name = 'RGH_OUT'; remember(mat, 'rough', rgh, 'Result')
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.location = (-900, -520)
    vor.inputs['Scale'].default_value = 78
    nt.links.new(uv.outputs['UV'], vor.inputs['Vector'])
    bmp = nt.nodes.new('ShaderNodeBump'); bmp.location = (200, -420)
    bmp.inputs['Strength'].default_value = 0.09
    nt.links.new(vor.outputs['Distance'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])


def wood(bpy, mat):
    nt, out, bsdf, tgt, uv = nodes(mat)
    we = attr(nt, 'wear')
    mapg = nt.nodes.new('ShaderNodeMapping'); mapg.location = (-980, 120)
    # grain runs ALONG the haft: scaling u (which wraps the circumference) is what reeded the
    # shaft into a curtain pole in the shipped file
    mapg.inputs['Scale'].default_value = (1.5, 20.0, 1.0)
    nt.links.new(uv.outputs['UV'], mapg.inputs['Vector'])
    wave = nt.nodes.new('ShaderNodeTexWave'); wave.location = (-760, 160)
    wave.inputs['Scale'].default_value = 2.2
    wave.inputs['Distortion'].default_value = 4.5
    wave.inputs['Detail'].default_value = 2.0
    nt.links.new(mapg.outputs['Vector'], wave.inputs['Vector'])
    fine = noise(nt, -760, -80, 90, 4)
    nt.links.new(mapg.outputs['Vector'], fine.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.location = (-520, 200)
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.029, 0.018, 0.012, 1)
    ramp.color_ramp.elements[1].position = 0.86
    ramp.color_ramp.elements[1].color = (0.108, 0.065, 0.041, 1)
    nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
    mx = nt.nodes.new('ShaderNodeMixRGB'); mx.location = (-260, 220); mx.blend_type = 'MULTIPLY'
    mx.inputs['Fac'].default_value = 0.35
    nt.links.new(ramp.outputs['Color'], mx.inputs['Color1'])
    nt.links.new(fine.outputs['Fac'], mx.inputs['Color2'])
    oily = nt.nodes.new('ShaderNodeMixRGB'); oily.location = (-20, 260)
    oily.inputs['Color2'].default_value = (0.055, 0.033, 0.021, 1)  # handled wood darkens
    nt.links.new(we.outputs['Fac'], oily.inputs['Fac'])
    nt.links.new(mx.outputs['Color'], oily.inputs['Color1'])
    nt.links.new(oily.outputs['Color'], bsdf.inputs['Base Color'])
    oily.name = 'COL_OUT'; remember(mat, 'color', oily, 'Color')
    bsdf.inputs['Metallic'].default_value = 0.0
    rgh = nt.nodes.new('ShaderNodeMapRange'); rgh.location = (-260, -180)
    rgh.inputs['To Min'].default_value = 0.55; rgh.inputs['To Max'].default_value = 0.26
    nt.links.new(we.outputs['Fac'], rgh.inputs['Value'])
    nt.links.new(rgh.outputs['Result'], bsdf.inputs['Roughness'])
    rgh.name = 'RGH_OUT'; remember(mat, 'rough', rgh, 'Result')
    bmp = nt.nodes.new('ShaderNodeBump'); bmp.location = (200, -360)
    bmp.inputs['Strength'].default_value = 0.03
    nt.links.new(wave.outputs['Fac'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])


def bake(ob, image_name, btype, colorspace, samples, **kw):
    img = bpy.data.images.get(image_name)
    if img and img.size[0] != SIZE:
        bpy.data.images.remove(img); img = None
    if img is None:
        img = bpy.data.images.new(image_name, SIZE, SIZE, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.filepath_raw = os.path.join(OUT, image_name + '.png')
    img.file_format = 'PNG'
    for mat in ob.data.materials:
        nt = mat.node_tree
        tgt = nt.nodes['BAKE']
        tgt.image = img
        for n in nt.nodes:            # Cycles reads the *selected + active* texture node
            n.select = False          # of every material on the object, every bake call
        tgt.select = True
        nt.nodes.active = tgt
        # never assign ob.active_material here: it overwrites the slot's material
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.render.bake.margin = MARGIN
    sc.render.bake.use_selected_to_active = kw.get('s2a', False)
    sc.render.bake.use_pass_direct = False
    sc.render.bake.use_pass_indirect = False
    sc.render.bake.use_cage = False
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    kw2 = {'pass_filter': {'COLOR'}} if btype == 'DIFFUSE' else {}
    bpy.ops.object.bake(type=btype, **kw2)
    px = np.array(img.pixels[:]).reshape(-1, 4)
    nz = float((px[:, :3].sum(1) > 1e-4).mean())
    print('baked %-10s -> %-11s covered %.3f  mean %.4f' % (btype, image_name, nz, px[:, :3].mean()))
    assert nz > 0.05, 'bake produced an empty atlas'
    img.save()
    return img


METAL = {'Axe_Steel': 1.0, 'Axe_Iron': 1.0, 'Axe_Wood': 0.0}


def bake_channel(ob, image_name, kind):
    """Bake one PBR channel through a temporary Emission, then restore the Principled
    output. kind is 'color', 'rough' or 'metal'."""
    saved = []
    for mat in ob.data.materials:
        nt = mat.node_tree
        out, bsdf = nt.nodes['OUT'], nt.nodes['BSDF']
        em = nt.nodes.new('ShaderNodeEmission'); em.name = 'EMIT_BAKE'
        if kind == 'metal':
            em.inputs['Color'].default_value = (METAL[mat.name],) * 3 + (1.0,)
        else:
            nm, sock = BAKE_SRC[mat.name][kind]
            nt.links.new(nt.nodes[nm].outputs[sock], em.inputs['Color'])
        nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
        saved.append((mat.name, out.name, bsdf.name, em.name))
    cs = 'sRGB' if kind == 'color' else 'Non-Color'
    img = bake(ob, image_name, 'EMIT', cs, 4)
    for mname, outn, bsdfn, emn in saved:
        nt = bpy.data.materials[mname].node_tree
        nt.links.new(nt.nodes[bsdfn].outputs['BSDF'], nt.nodes[outn].inputs['Surface'])
        nt.nodes.remove(nt.nodes[emn])
    return img


if __name__ == '__main__':
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    ob = bpy.data.objects['EvilGuard_Axe']
    # the guard is hidden: he must not donate occlusion into the weapon's atlas
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.name != 'EvilGuard_Axe':
            o.hide_render = True
        if o.type == 'ARMATURE':
            o.hide_render = True
    mats = {m.name: m for m in ob.data.materials}
    steel(bpy, mats['Axe_Steel'])
    iron(bpy, mats['Axe_Iron'])
    wood(bpy, mats['Axe_Wood'])
    ob.active_material_index = 0
    bake_channel(ob, 'axe_base', 'color')
    bake_channel(ob, 'axe_rough', 'rough')
    bake_channel(ob, 'axe_metal', 'metal')
    bake(ob, 'axe_normal', 'NORMAL', 'Non-Color', 8)
    bake(ob, 'axe_ao', 'AO', 'Non-Color', 24)
    bpy.ops.wm.save_as_mainfile(filepath='/home/user/work/axe_mat.blend')
    print('saved axe_mat.blend')
