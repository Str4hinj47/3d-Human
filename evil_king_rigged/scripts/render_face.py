import bpy, sys, os
from mathutils import Vector
argv = sys.argv[sys.argv.index("--") + 1:]
src, outpng = argv[0], argv[1]
pose = argv[2] if len(argv) > 2 else "rest"
bpy.ops.wm.open_mainfile(filepath=src)
scene = bpy.context.scene
if pose != "rest":
    arm = bpy.data.objects.get("EvilKing_Armature")
    if arm:
        import math
        pb = arm.pose.bones
        pb["neck"].rotation_mode = "XYZ"; pb["head"].rotation_mode = "XYZ"
        pb["neck"].rotation_euler = (0, math.radians(18), 0)
        pb["head"].rotation_euler = (math.radians(8), math.radians(28), 0)
for o in list(scene.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)
cam_data = bpy.data.cameras.new("FaceCam"); cam_data.lens = 100
cam = bpy.data.objects.new("FaceCam", cam_data); scene.collection.objects.link(cam)
cam.location = (0.18, -0.85, 1.80)
target = Vector((0.0, -0.02, 1.70))
cam.rotation_euler = (target - Vector(cam.location)).to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam
def add_light(name, loc, energy, size=1.0):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.shape='DISK'; ld.size=size
    lo = bpy.data.objects.new(name, ld); scene.collection.objects.link(lo); lo.location = loc
    lo.rotation_euler = (Vector((0,0,1.55)) - Vector(loc)).to_track_quat('-Z','Y').to_euler()
add_light("Key", (0.9,-1.6,2.4), 220, 1.4)
add_light("Fill", (-1.1,-1.3,1.8), 90, 1.2)
add_light("Rim", (0.3,1.2,2.4), 160, 1.0)
world = scene.world
if world:
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg: bg.inputs[0].default_value = (0.16,0.16,0.16,1); bg.inputs[1].default_value = 0.45
scene.view_settings.exposure = -0.6
scene.render.engine = "CYCLES"; scene.cycles.samples = 32
scene.cycles.use_denoising = True
try: scene.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
scene.cycles.device = "CPU"
scene.render.resolution_x = 768; scene.render.resolution_y = 768
scene.render.filepath = outpng
bpy.ops.render.render(write_still=True)
print("RENDERED", outpng)
