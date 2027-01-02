"""elbow_probe.py -- Cycles close-up of one elbow of a shipped GLB.

    GLB=<file.glb> CLIP=Walk FRAME=18 SIDE=R OUT=/path/prefix blender --background --python elbow_probe.py

The camera is aimed at the `forearm.R/L` head (the elbow joint of this rig) from the outside
and slightly in front, 85 mm lens, so a torn sleeve or a black hatch ring is impossible to miss.
"""
import os, math
import bpy
from mathutils import Vector

GLB = os.environ["GLB"]
CLIP = os.environ.get("CLIP", "Walk")
REST = os.environ.get("REST", "") == "1"
FRAME = int(os.environ.get("FRAME", "18"))
SIDE = os.environ.get("SIDE", "R").upper()
OUT = os.environ.get("OUT", "/home/user/work/renders/elbow")
RES = int(os.environ.get("RES", "560"))
SPP = int(os.environ.get("SPP", "16"))
LENS = int(os.environ.get("LENS", "85"))
DIST = float(os.environ.get("DIST", "0.62"))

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

rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
if not REST:
    rig.animation_data_create().action = {a.name: a for a in bpy.data.actions}[CLIP]
sc.frame_set(FRAME)
bpy.context.view_layer.update()
# the POSED joint, not the rest one: at Slash f17 the arm is raised 50 cm above its rest
# position, and a camera aimed at the rest joint frames the hip instead of the elbow.
joint = rig.matrix_world @ rig.pose.bones["forearm.%s" % SIDE].head.copy()
sgn = -1.0 if SIDE == "R" else 1.0
# the view direction follows the upper arm, so the camera stays on the same side of the joint
# however the clip swings it: the rest-space direction is carried through the bone's rest->pose
# transform instead of being used in world space (at Slash f17 the arm is 50 cm up and a fixed
# world direction looks at the hip).
_pb = rig.pose.bones["upper_arm.%s" % SIDE]
_rest = rig.data.bones["upper_arm.%s" % SIDE].matrix_local.copy()
_M = (rig.matrix_world @ _pb.matrix) @ (rig.matrix_world @ _rest).inverted()
d = (_M.to_3x3() @ Vector((sgn * 0.80, -0.58, 0.15))).normalized()

cd = bpy.data.cameras.new("c")
cd.lens = LENS
cam = bpy.data.objects.new("c", cd)
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = joint + d * DIST
cam.rotation_euler = (joint - cam.location).to_track_quat("-Z", "Y").to_euler()

os.makedirs(os.path.dirname(OUT), exist_ok=True)
sc.render.filepath = "%s_%s_%s_f%d.png" % (OUT, os.path.basename(GLB).split(".")[0], SIDE, FRAME)
bpy.ops.render.render(write_still=True)
print("elbow probe:", sc.render.filepath, "joint", tuple(round(v, 3) for v in joint))
