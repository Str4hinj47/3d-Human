"""Rip the arm/torso seam instead of cutting it: keep every triangle, split every vertex.

Meshy exported the archer as one watertight statue with the arm fused to the cuirass and
to the belt over a band 3-8 mm wide. Two things follow, and both are geometric:

  * a triangle with one end on the arm and the other on the belt becomes rev 2's
    100-400x "armour stuck to the hand" slab when the arm rises, and
  * deleting those triangles (rev 3) opens the sleeve, so the arm reads as ripped off.

Neither stretching nor deleting is right. This pass *rips* the mesh: every face picks a
side (arm or torso) by majority vote, every vertex it needs from the other side is
duplicated, and each copy carries only its own side's bones. No triangle is removed, so
sleeve and cuirass stay exactly as sculpted - they slide over each other instead of
dragging each other. UVs, materials and smooth flags are copied over loop by loop.

Run after archer_reskin.py, instead of archer_cut_seams.py.
"""
import os

import bpy
import numpy as np

BLEND = os.environ.get("BLEND_OVERRIDE", "/home/user/work/archer_rigged.blend")
REGIONS = "/home/user/work/export/regions.npz"
ARM_PARTS = ("upper_arm", "forearm", "elbow", "hand", "finger", "forearm_edge")
# the glTF exporter merges vertices whose position, normal and UV all match, which would
# re-weld the rip: the copies are nudged 0.2 mm into their own side (invisible at 1.9 m)
OFF = float(os.environ.get("RIP_OFFSET", "0.0002"))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=BLEND)
ob = bpy.data.objects["Archer"]
me = ob.data
names = [g.name for g in ob.vertex_groups]
cmap = {g.index: c for c, g in enumerate(ob.vertex_groups)}
Wraw = np.zeros((len(me.vertices), len(names)), np.float32)
for v in me.vertices:
    for g in v.groups:
        if g.group in cmap:
            Wraw[v.index, cmap[g.group]] = g.weight
n_orig = len(me.vertices)
P = np.empty(n_orig * 3, np.float32)
me.vertices.foreach_get("co", P)
P = P.reshape(-1, 3)
N = np.empty(n_orig * 3, np.float32)
me.vertices.foreach_get("normal", N)
N = N.reshape(-1, 3)

# the arm side is the arm's own bones only: `shoulder` belongs to the cuirass side, so
# arm geometry never keeps a shoulder weight (that 3 mm shoulder/upper_arm step was the
# last tear: 78x at the pauldron edge), and the pauldron's strapping keeps its shoulder
ARM_COLS = np.array([c for c, n in enumerate(names)
                     if n.startswith(("upper_arm", "forearm", "hand", "elbow"))
                     or "_01." in n or "_02." in n])
TORSO_COLS = np.array([c for c in range(len(names)) if c not in ARM_COLS])

reg = np.load(REGIONS, allow_pickle=True)
labels = [str(x) for x in reg["labels"]]
part = np.array([labels[i] if i >= 0 else "" for i in reg["region"]])
is_arm = np.array([p.startswith(ARM_PARTS) for p in part])
if os.environ.get("SIDE_FROM", "weights") == "weights":
    # the region map calls the sleeve's underside `chest sidewall`, which strands it with the
    # cuirass and opens a slit in Walk; the reskin's own weights follow the arm there
    _tot = Wraw.sum(1)
    _frac = np.where(_tot > 0, Wraw[:, ARM_COLS].sum(1) / np.maximum(_tot, 1e-9), 0.0)
    is_arm = _frac > float(os.environ.get("SIDE_THRESH", "0.5"))
    print("side from weights: %d arm verts (labels said %d)"
          % (int(is_arm.sum()), int(np.array([p.startswith(ARM_PARTS) for p in part]).sum())))

faces_old = [tuple(p.vertices) for p in me.polygons]
mats = [p.material_index for p in me.polygons]
smooth = [p.use_smooth for p in me.polygons]
uv_layers = list(me.uv_layers)
uvs = [[l.uv.copy() for l in uvl.data] for uvl in uv_layers]

# ---- decide a side for every face, and allocate the vertices each side needs ----------
new_id = {}                       # (original vertex, side) -> new vertex index
verts_new = []
side_of_new = []


def add_vertex(i, side):
    key = (i, side)
    if key in new_id:
        return new_id[key]
    if side == is_arm[i]:          # the original vertex already belongs to this side
        co = P[i]
    else:                          # copy, nudged into this side so the exporter keeps it
        n = N[i]
        ln = np.linalg.norm(n)
        n = n / ln if ln > 1e-9 else np.array([0.0, 0.0, 1.0])
        co = P[i] - n * OFF
    new_id[key] = len(verts_new)
    verts_new.append(tuple(co))
    side_of_new.append(bool(side))
    return new_id[key]


faces_new = []
mixed = 0
for f in faces_old:
    labs = is_arm[list(f)]
    if labs.all():
        side = True
    elif not labs.any():
        side = False
    else:
        mixed += 1
        side = labs.sum() * 2 >= len(labs)      # majority; a tie keeps the sleeve
    faces_new.append(tuple(add_vertex(i, side) for i in f))
print("faces spanning both sides:", mixed, "of", len(faces_old))
print("vertices: %d originals + %d copies = %d" % (n_orig, len(verts_new) - n_orig, len(verts_new)))

# ---- rebuild the mesh, copying materials, smooth flags and UVs loop by loop ----------
me2 = bpy.data.meshes.new(me.name + "_ripped")
me2.from_pydata([list(v) for v in verts_new], [], [list(f) for f in faces_new])
me2.name = "Archer"          # the node name the viewer and tap_test expect
me2.update()
for m in me.materials:
    me2.materials.append(m)
for pn, mi, sm in zip(me2.polygons, mats, smooth):
    pn.material_index = mi
    pn.use_smooth = sm
for k, uvl in enumerate(uv_layers):
    nl = me2.uv_layers.new(name=uvl.name)
    for ln, uv in zip(nl.data, uvs[k]):
        ln.uv = uv
print("uv layers copied:", [l.name for l in me2.uv_layers])
ob.data = me2
me = me2

# ---- weights: every vertex carries only its own side's bones -------------------------
W = np.zeros((len(me.vertices), len(names)), np.float32)


def side_row(row, cols):
    w = np.zeros(len(names), np.float32)
    w[cols] = row[cols]
    s = w.sum()
    if s > 0:
        w /= s
    return w, s


side_row_cache = {}
def rows_for(i):
    if i not in side_row_cache:
        side_row_cache[i] = side_row(Wraw[i], ARM_COLS), side_row(Wraw[i], TORSO_COLS)
    return side_row_cache[i]

orig_of = {}
for (i, side), j in new_id.items():
    orig_of[j] = (i, side)

pending = []
for j, (i, side) in orig_of.items():
    (arm_row, a_ok), (torso_row, t_ok) = rows_for(i)
    row, ok = (arm_row, a_ok) if side else (torso_row, t_ok)
    if ok <= 0:
        pending.append((j, side))
        W[j] = 0.0
        continue
    W[j] = row

print("vertices with no weight for their own side:", len(pending))
for j, side in pending:
    W[j] = 0.0
for _pass in range(6):                     # borrow from the faces around them
    todo = 0
    for f in faces_new:
        for j in f:
            if W[j].sum() >= 0.5:
                continue
            pool = [k for k in f if k != j and W[k].sum() > 0.5]
            if pool:
                W[j] = np.mean([W[k] for k in pool], axis=0)
                W[j] /= max(W[j].sum(), 1e-6)
                todo += 1
    if not todo:
        break
empty = np.flatnonzero(W.sum(1) < 0.5)
if len(empty):
    Pn = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", Pn)
    Pn = Pn.reshape(-1, 3)
    src = np.flatnonzero(W.sum(1) >= 0.5)
    d = np.linalg.norm(Pn[src][:, None, :] - Pn[empty][None, :, :], axis=2)
    for k, j in enumerate(empty):
        W[j] = W[src[d[:, k].argmin()]]
print("vertices repaired from a neighbour:", len(empty))
W[W < 0.004] = 0.0
W = W / np.maximum(W.sum(1)[:, None], 1e-6)

for name in names:
    if name in ob.vertex_groups:
        ob.vertex_groups.remove(ob.vertex_groups[name])
for c, name in enumerate(names):
    grp = ob.vertex_groups.new(name=name)
    for j in np.flatnonzero(W[:, c] > 0.004):
        grp.add([int(j)], float(W[j, c]), "REPLACE")
tot = W.sum(1)
print("weight rows: min %.4f max %.4f | verts %d | faces %d | unweighted %d" %
      (tot.min(), tot.max(), len(me.vertices), len(me.polygons), int((tot < 0.5).sum())))
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
