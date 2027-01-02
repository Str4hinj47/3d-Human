"""elbow_diag.py -- who tears at the elbow, measured on the shipped GLB.

    GLB=<file.glb> TABLE_BLEND=<pre-split blend> REGIONS=<npz> JOINT="forearm.R" CLIP=Walk \
        blender --background --python elbow_diag.py

Part labels come from the region map, matched by *position* (the glTF importer permutes vertices,
and the archer's blend was rebuilt by the seam split, so indices are not comparable anywhere).
For every face within BOX of the elbow joint it reports the worst absolute edge growth in cm over
the clip, together with the region labels and the summed weights of its corners, so the pair of
parts that pull the surface apart is visible instead of inferred.
"""
import os
import numpy as np
import bpy
from mathutils import kdtree

GLB = os.environ["GLB"]
TABLE_BLEND = os.environ.get("TABLE_BLEND", "/home/user/work/archer_rigged_nocut.blend")
REGIONS = os.environ.get("REGIONS", "/home/user/work/export/regions.npz")
JOINT = os.environ.get("JOINT", "forearm.R")
CLIP = os.environ.get("CLIP", "Walk")
RADIUS = float(os.environ.get("RADIUS", "0.075"))
TOP = int(os.environ.get("TOP", "12"))

# ---------------------------------------------------------------- part labels by position
R = np.load(REGIONS, allow_pickle=True)
reg_src, labels = R["region"], [str(x) for x in R["labels"]]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=TABLE_BLEND)
tb = next(o for o in bpy.data.objects if o.type == "MESH")
Pt = np.empty(len(tb.data.vertices) * 3)
tb.data.vertices.foreach_get("co", Pt)
Pt = Pt.reshape(-1, 3)
n = min(len(Pt), len(reg_src))
kd = kdtree.KDTree(n)
for i in range(n):
    kd.insert(Pt[i], i)
kd.balance()

# ---------------------------------------------------------------- the shipped file
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene
sc.render.fps = 24
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
ob = next(o for o in bpy.data.objects if o.type == "MESH")
names = [g.name for g in ob.vertex_groups]
P0 = np.empty(len(ob.data.vertices) * 3)
ob.data.vertices.foreach_get("co", P0)
P0 = P0.reshape(-1, 3)
lab = np.empty(len(P0), np.int16)
for i in range(len(P0)):
    _, k, _ = kd.find(P0[i])
    lab[i] = reg_src[k]
tri = np.array([list(p.vertices) for p in ob.data.polygons], np.int32)
W = np.zeros((len(P0), len(names)), np.float32)
for v in ob.data.vertices:
    for g in v.groups:
        W[v.index, g.group] = g.weight

joint = np.array(rig.data.bones[JOINT].head_local)
d = np.linalg.norm((P0 - joint), axis=1)
sel = np.flatnonzero(d < RADIUS)
sel_faces = np.flatnonzero(np.isin(tri[:, 0], sel))
print("== %s | clip %s | joint %s %s | faces within %.0f mm: %d"
      % (os.path.basename(GLB), CLIP, JOINT, tuple(round(v, 3) for v in joint), RADIUS * 1000,
         len(sel_faces)))

rest = np.linalg.norm(P0[tri[:, 0]] - P0[tri[:, 1]], axis=1)
rest2 = np.linalg.norm(P0[tri[:, 1]] - P0[tri[:, 2]], axis=1)
rest3 = np.linalg.norm(P0[tri[:, 2]] - P0[tri[:, 0]], axis=1)
rest_max = np.maximum(np.maximum(rest, rest2), rest3)

rig.animation_data_create().action = {a.name: a for a in bpy.data.actions}[CLIP]
dg = bpy.context.evaluated_depsgraph_get()
T = int(max(a.frame_range[1] for a in bpy.data.actions if a.name == CLIP))
worst = np.zeros(len(tri))
worst_f = np.zeros(len(tri), np.int32)
for f in range(1, T + 1):
    sc.frame_set(f)
    dg.update()
    e = ob.evaluated_get(dg)
    Q = np.empty(len(e.data.vertices) * 3)
    e.data.vertices.foreach_get("co", Q)
    Q = Q.reshape(-1, 3)
    a = np.linalg.norm(Q[tri[:, 0]] - Q[tri[:, 1]], axis=1)
    b = np.linalg.norm(Q[tri[:, 1]] - Q[tri[:, 2]], axis=1)
    c = np.linalg.norm(Q[tri[:, 2]] - Q[tri[:, 0]], axis=1)
    g = np.maximum(np.maximum(a - rest, b - rest2), c - rest3) * 1000.0   # mm growth
    upd = g > worst[sel_faces].max() * 0.0 + 0 if False else g[sel_faces] > worst[sel_faces]
    idx = sel_faces[upd]
    worst[idx] = g[idx]
    worst_f[idx] = f

order = sel_faces[np.argsort(worst[sel_faces])[::-1]][:TOP]
for fi in order:
    t = tri[fi]
    c = P0[t].mean(0)
    ls = sorted({labels[lab[i]] if lab[i] >= 0 else "-" for i in t})
    w = W[t].sum(0)
    top = [(names[g], w[g]) for g in np.argsort(w)[::-1][:4] if w[g] > 0.01]
    print("  f%-6d %6.1f mm @f%-3d centre %6.3f %6.3f %6.3f | %-34s | %s"
          % (fi, worst[fi], worst_f[fi], c[0], c[1], c[2], ",".join(ls),
             ", ".join("%s %.2f" % (n_, v_ / max(w.sum(), 1e-9)) for n_, v_ in top)))
