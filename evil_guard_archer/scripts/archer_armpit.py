"""
archer_armpit.py -- Cycles close-ups of the shoulder/armpit seam for every clip.

The proof sheet samples six frames of each clip and the rigidity report only covers labelled
plates, so neither of them can catch a 2 cm torn sleeve or a floating fleck: the rev-2 "plank"
and the rev-3 specks both shipped through those gates. This probe renders the seam area at
3-4 frames per clip on the *exported* GLB, which is what the game actually loads.

    blender --background --python archer_armpit.py            # all clips
    CLIPS=Wave blender --background --python archer_armpit.py
"""
import os, math
import bpy
from mathutils import Vector

GLB = os.environ.get("GLB", "/home/user/work/export/archer/archer_final.glb")
OUT = os.environ.get("OUT", "/home/user/work/renders/archer")
CLIPS = os.environ.get("CLIPS", "Idle,Walk,Wave,Slash").split(",")
FRAMES = {"Idle": (0, 30), "Walk": (6, 18, 30), "Wave": (18, 30, 45), "Slash": (8, 16, 22)}
RES = int(os.environ.get("RES", "520"))
SPP = int(os.environ.get("SPP", "14"))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SPP
sc.render.resolution_x = RES
sc.render.resolution_y = RES
sc.render.fps = 24
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.86, 0.9, 1)
L = bpy.data.lights.new("k", "SUN")
L.energy = 3.0
lo = bpy.data.objects.new("k", L)
sc.collection.objects.link(lo)
lo.rotation_euler = (math.radians(45), math.radians(-10), math.radians(25))
cd = bpy.data.cameras.new("c")
cd.lens = 85
cam = bpy.data.objects.new("c", cd)
sc.collection.objects.link(cam)
sc.camera = cam
loc = Vector((-0.62, -1.25, 1.30))
tgt = Vector((-0.30, 0.0, 1.24))
cam.location = loc
cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()

rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
acts = {a.name: a for a in bpy.data.actions}
for clip in CLIPS:
    if clip not in acts:
        print("missing clip", clip)
        continue
    rig.animation_data_create().action = acts[clip]
    for f in FRAMES.get(clip, (0,)):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(OUT, "probe_%s_f%d.png" % (clip, f))
        bpy.ops.render.render(write_still=True)
        print("probe", clip, f, sc.render.filepath)
