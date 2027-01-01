import bpy, math, numpy as np
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/user/work/evil_guard_rigged.blend')
ob = bpy.data.objects['EvilGuard']; scene = bpy.context.scene
w = scene.world or bpy.data.worlds.new('W'); scene.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.25, 0.27, 0.30, 1)
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 4.0; sun.angle = math.radians(8)
so = bpy.data.objects.new('sun', sun); scene.collection.objects.link(so)
so.rotation_euler = (math.radians(45), math.radians(-18), math.radians(25))
scene.render.engine = 'CYCLES'; scene.cycles.samples = 24; scene.cycles.device = 'CPU'
scene.render.resolution_x = scene.render.resolution_y = 900
for tag, rot in (('front', 0.0), ('side', math.radians(80)), ('top', math.radians(28))):
    cd = bpy.data.cameras.new('c'+tag); cd.type = 'ORTHO'; cd.ortho_scale = 0.20
    o = bpy.data.objects.new('c'+tag, cd); scene.collection.objects.link(o)
    d = Vector((math.sin(rot), -math.cos(rot), 0.28)).normalized()
    o.location = Vector((0.535, -0.12, 0.885)) + d * 1.2
    o.rotation_euler = (Vector((math.atan2(d.z, math.hypot(d.x, d.y)))-math.radians(90) if False else math.pi/2 - math.asin(d.z), 0, 0)).to_tuple() if False else (math.pi/2 - math.asin(d.z), 0, math.atan2(d.x, -d.y))
    scene.camera = o
    scene.render.filepath = f'/home/user/work/renders/hand_{tag}.png'
    bpy.ops.render.render(write_still=True)
    print('rendered', tag)
