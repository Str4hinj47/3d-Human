"""Cleans the baked light and writes it for the app: blender -b -P tools/room/light.py -- <build.py's out folder> <sky.exr> <app folder>"""
import json
import os
import sys

import bpy
import numpy as np

WORK, SKY, OUT = sys.argv[sys.argv.index('--') + 1:][:3]
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def to_image(px, name):
    h, w = px.shape[:2]
    data = np.ones((h, w, 4), np.float32)
    data[..., :3] = px
    i = bpy.data.images.new(name, w, h, float_buffer=True)
    i.colorspace_settings.name = 'Non-Color'
    i.pixels.foreach_set(data[::-1].ravel())
    return i


def denoise(px, name):
    """Open Image Denoise, through Blender's compositor."""
    h, w = px.shape[:2]
    path = os.path.join(WORK, name + '_in.exr')
    i = to_image(px, name)
    i.filepath_raw, i.file_format = path, 'OPEN_EXR'
    i.save()
    tree = bpy.data.node_groups.new(name, 'CompositorNodeTree')
    tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    a = tree.nodes.new('CompositorNodeImage')
    a.image = bpy.data.images.load(path)
    a.image.colorspace_settings.name = 'Non-Color'
    d = tree.nodes.new('CompositorNodeDenoise')
    o = tree.nodes.new('NodeGroupOutput')
    tree.links.new(a.outputs[0], d.inputs[0])
    tree.links.new(d.outputs[0], o.inputs[0])
    scene.compositing_node_group = tree
    scene.render.use_compositing = True
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.camera = scene.camera or bpy.data.objects.new('c', bpy.data.cameras.new('c'))
    if scene.camera.name not in scene.collection.objects:
        scene.collection.objects.link(scene.camera)
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.filepath = os.path.join(WORK, name + '_out.exr')
    bpy.ops.render.render(write_still=True)
    r = bpy.data.images.load(scene.render.filepath)
    r.colorspace_settings.name = 'Non-Color'
    out = np.empty(w * h * 4, np.float32)
    r.pixels.foreach_get(out)
    return out.reshape(h, w, 4)[::-1, :, :3]


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def write(px, top, name):
    """Stored as an ordinary picture; the app multiplies by `top`."""
    i8 = srgb(px / top) * 255
    i8 = (i8 + np.random.default_rng(1).random(i8.shape)).clip(0, 255).astype(np.uint8)  # noise hides the steps
    np.save(os.path.join(WORK, name + '_8.npy'), i8)


info = {}
for name in ('shell', 'props'):
    raw = np.load(os.path.join(WORK, name + '.npy'))
    raw = np.minimum(raw, np.percentile(raw, 99.95))
    clean = denoise(raw, name)
    top = float(np.percentile(clean, 99.9))
    info[name] = round(top, 4)
    write(clean, top, name)
    print(name, 'mean', clean.mean((0, 1)), 'top', top)

probe = np.load(os.path.join(WORK, 'probe.npy'))
h, w = probe.shape[:2]
probe = np.roll(probe, -w // 4, 1)  # three.js starts its panoramas a quarter turn later
i = to_image(np.minimum(probe, 30), 'probe')
i.filepath_raw, i.file_format = os.path.join(OUT, 'probe.hdr'), 'HDR'
i.save()
# colour of the light from the window side
side = np.roll(probe, w // 2, 1)[h // 4:h // 2, w * 3 // 8:w * 5 // 8].mean((0, 1))
info['sky'] = [round(float(x), 3) for x in side / side.max()]
print('probe mean', probe.mean((0, 1)), 'window side', side)

s = bpy.data.images.load(SKY)
w, h = s.size
px = np.empty(w * h * 4, np.float32)
s.pixels.foreach_get(px)
px = px.reshape(h, w, 4)[::-1, :, :3]
top = float(np.percentile(px, 99.5))
info['outside'] = round(top, 3)
write(px, top, 'outside')
info.update(key=2.0, surround=1.0)
json.dump(info, open(os.path.join(OUT, 'light.json'), 'w'))
print(info)
