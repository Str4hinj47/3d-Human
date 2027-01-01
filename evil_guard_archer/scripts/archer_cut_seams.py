"""Cut the arm/torso seam triangles that Meshy welded into one island.

The archer's arms rest against the cuirass, so Meshy fused a handful of triangles
across the armpit and waist (967 faces at rest, 3-8 mm wide). Those triangles are
invisible in the rest pose, but they have one end on the spine and the other on the
arm: when the right arm raises they become 100-400x stretched slabs running from the
gauntlet to the belt - the "armour stuck to the hand" defect. Removing the bridge
faces separates the two rigid surfaces; the surfaces overlap and the material is
double-sided, so no hole appears. Any orphaned fleck (<100 faces) left by the cut is
removed too. Run once per reskin, before archer_ground.py.
"""
import os

import bmesh
import bpy
import numpy as np

BLEND = os.environ.get("BLEND_OVERRIDE", "/home/user/work/archer_rigged.blend")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=BLEND)
ob = bpy.data.objects["Archer"]
me = ob.data

names = [g.name for g in ob.vertex_groups]
cmap = {g.index: c for c, g in enumerate(ob.vertex_groups)}
W = np.zeros((len(me.vertices), len(names)), np.float32)
for v in me.vertices:
    for g in v.groups:
        if g.group in cmap:
            W[v.index, cmap[g.group]] = g.weight
arm = [c for c, n in enumerate(names)
       if n.startswith(("upper_arm", "forearm", "hand", "shoulder", "elbow"))
       or "_01." in n or "_02." in n]
afrac = W[:, arm].sum(1)

bm = bmesh.new()
bm.from_mesh(me)
kill = [f for f in bm.faces
        if max(afrac[v.index] for v in f.verts) - min(afrac[v.index] for v in f.verts) > 0.5]
print("arm/torso bridge faces removed:", len(kill), "of", len(bm.faces))
bmesh.ops.delete(bm, geom=kill, context="FACES_ONLY")

# tiny detached flecks (the cut can leave a 8- or 17-face scrap floating at the seam)
seen = set()
flecks = []
for f in bm.faces:
    if f in seen:
        continue
    q = [f]
    seen.add(f)
    comp = []
    while q:
        g = q.pop()
        comp.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h not in seen:
                    seen.add(h)
                    q.append(h)
    if len(comp) < 100:
        flecks.extend(comp)
if flecks:
    print("orphaned fleck faces removed:", len(flecks))
    bmesh.ops.delete(bm, geom=flecks, context="FACES_ONLY")

bm.to_mesh(me)
bm.free()
print("remaining faces:", len(me.polygons), "verts:", len(me.vertices))
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
