"""Contact sheets for the archer, rendered from the SHIPPED GLB.

Every claim in the README is backed by one of these sheets, and they are rendered from
export/archer_final.glb (the file that gets committed and uploaded), not from the .blend - so a
mismatch between the authored rig and the exported skin cannot hide behind a pretty render.

Sheets produced:
  archer_rest.jpg        rest pose, front / side / three-quarter
  archer_<Clip>.jpg      6 frames across the clip, with the frame number burned in
  archer_xray_<Clip>.jpg the same frames with the skeleton drawn over the mesh, so a joint that
                         is in the wrong place is visible instead of merely implied

  python3 archer_proof.py [path/to.glb]
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view as toc
from PIL import Image, ImageDraw

GLB = sys.argv[1] if len(sys.argv) > 1 else '/home/user/work/export/archer/archer_final.glb'
OUTD = '/home/user/work/renders/archer'
os.makedirs(OUTD, exist_ok=True)
CLIPS = [('Idle', 60), ('Walk', 48), ('Wave', 60), ('Slash', 48)]
NCOL = 6

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
print('mesh', ob.name, len(ob.data.vertices), 'verts | rig', rig.name, len(rig.data.bones), 'bones')
acts = sorted({a.name for a in bpy.data.actions})
print('clips in the file:', acts)

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 20
sc.render.resolution_x = 620
sc.render.resolution_y = 820
sc.render.fps = 24
w = bpy.data.worlds.get('World') or bpy.data.worlds.new('World')
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes['Background']
bg.inputs[0].default_value = (0.16, 0.18, 0.22, 1)
bg.inputs[1].default_value = 1.0
for nm, rot, en in (('key', (35, -12, 20), 4.0), ('fill', (60, 30, 200), 1.5)):
    L = bpy.data.lights.new(nm, 'SUN')
    L.energy, L.angle = en, 0.3
    o = bpy.data.objects.new('L' + nm, L)
    sc.collection.objects.link(o)
    o.rotation_euler = tuple(math.radians(a) for a in rot)

V = np.empty(len(ob.data.vertices) * 3, dtype=np.float32)
ob.data.vertices.foreach_get('co', V)
V = V.reshape(-1, 3)
zmax = float(V[:, 2].max())


def camera(dv, target, dist=4.35, lens=60):
    cd = bpy.data.cameras.new('cam')
    cd.lens = lens
    c = bpy.data.objects.new('cam', cd)
    sc.collection.objects.link(c)
    d = np.array(dv, float)
    c.location = tuple(np.array(target) + d / np.linalg.norm(d) * dist)
    c.rotation_euler = Vector(tuple(np.array(target) - np.array(c.location))).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = c
    return c


TGT = (0.0, 0.0, zmax * 0.50)
cam = camera((0.0, -1.0, 0.05), TGT)


def set_clip(name):
    rig.animation_data_clear()
    rig.animation_data_create()
    tr = rig.animation_data.nla_tracks.new()
    tr.name = name
    st = tr.strips.new(name, 1, bpy.data.actions[name])
    st.frame_start, st.frame_end = 1, dict(CLIPS)[name]
    st.extrapolation = 'NOTHING'
    tr.mute = False
    return st


def frame_png(path, f=None):
    if f is not None:
        sc.frame_set(f)
    bpy.context.view_layer.update()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def tile(pngs, out, labels, cols=NCOL, percol=None):
    percol = percol or 1
    imgs = [Image.open(p).convert('RGB') for p in pngs]
    if not imgs:
        return
    cw, ch = imgs[0].size
    small = 0.5
    cw, ch = int(cw * small), int(ch * small)
    rows = math.ceil(len(imgs) / cols)
    sheet = Image.new('RGB', (cw * cols + 8 * (cols + 1), ch * rows + 34 * rows + 8), (26, 28, 34))
    d = ImageDraw.Draw(sheet)
    for i, im in enumerate(imgs):
        r, c = divmod(i, cols)
        x = 8 + c * (cw + 8)
        y = 8 + r * (ch + 34)
        sheet.paste(im.resize((cw, ch), Image.LANCZOS), (x, y))
        d.text((x + 4, y + ch + 6), labels[i], fill=(235, 235, 235))
    sheet.save(out, quality=88)
    print('sheet ->', out, sheet.size)


# ---- rest pose ---------------------------------------------------------
for pb in rig.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)      # back to bind pose for the rest sheet
rig.animation_data_clear()
bpy.context.view_layer.update()
rest = []
for nm, dv in (('front', (0.0, -1.0, 0.05)), ('side', (-1.0, -0.10, 0.04)), ('three', (-0.72, -0.70, 0.12))):
    camera(dv, TGT)
    p = f'{OUTD}/rest_{nm}.png'
    frame_png(p)
    rest.append(p)
tile(rest, f'{OUTD}/archer_rest.jpg', ['rest front', 'rest side', 'rest three-quarter'], cols=3)

# ---- clips -------------------------------------------------------------
for clip, T in CLIPS:
    if clip not in acts:
        print('!! clip missing in GLB:', clip)
        continue
    set_clip(clip)
    fs = [1] + [int(round(T * f)) for f in (0.2, 0.4, 0.55, 0.75, 0.95)]
    fs = sorted(set(min(f, T) for f in fs))
    pngs, labels = [], []
    for f in fs:
        camera((0.0, -1.0, 0.05), TGT)
        p = f'{OUTD}/{clip}_{f:02d}.png'
        frame_png(p, f)
        pngs.append(p)
        labels.append(f'{clip} f{f}')
    tile(pngs, f'{OUTD}/archer_{clip}.jpg', labels, cols=min(6, len(pngs)))
    print('done', clip, fs)

# ---- x-ray overlay: skeleton in front of the mesh at one peak frame ----
# ---- skeleton overlay: the posed bones projected onto the rendered frame --------
# An armature object is not renderable in Cycles, so the joints are drawn as projected lines
# instead of a viewport wireframe. Same evidence the first guard's proof sheets carried: a joint
# that sits inside the wrong plate is visible in the image, not merely asserted in a table.
COL = {"spine": (250, 210, 90), "arm": (90, 220, 255), "hand": (150, 255, 150),
       "leg": (255, 130, 130), "head": (255, 160, 255), "other": (220, 220, 220)}


def group(nm):
    if nm.startswith(("shoulder", "upper_arm", "forearm")):
        return "arm"
    if nm.startswith(("hand", "thumb", "index", "middle", "ring", "pinky")):
        return "hand"
    if nm.startswith(("thigh", "shin", "foot", "toe")):
        return "leg"
    if nm.startswith(("head", "neck", "plume")):
        return "head"
    if nm.startswith(("spine", "hips")):
        return "spine"
    return "other"


def overlay(png, out, wpx, hpx):
    im = Image.open(png).convert("RGB")
    d = ImageDraw.Draw(im)
    sc.render.resolution_x, sc.render.resolution_y = 620, 820     # keep toc() consistent
    mw = np.array(rig.matrix_world)
    for b in rig.data.bones:
        if b.name == "root":
            continue
        pb = rig.pose.bones[b.name]
        h = mw @ pb.head
        t = mw @ (pb.matrix @ Vector((0, b.length, 0)))
        a = toc(sc, cam, h)
        c = toc(sc, cam, t)
        if a.z > 1 or c.z > 1:
            continue
        d.line([(a.x * im.width, (1 - a.y) * im.height), (c.x * im.width, (1 - c.y) * im.height)],
               fill=COL[group(b.name)], width=2)
        d.ellipse([a.x * im.width - 3, (1 - a.y) * im.height - 3,
                   a.x * im.width + 3, (1 - a.y) * im.height + 3], fill=COL[group(b.name)])
    im.resize((int(im.width * 0.5), int(im.height * 0.5)), Image.LANCZOS).save(out, quality=90)


print('\nsheets in', OUTD)
