"""
archer_rip_lip.py -- finish pass for the rev-4 "rip, don't cut" seam split.

archer_rip_seam.py gives every face the bones of its own side by duplicating the vertices
that used to be shared, so the sleeve follows the arm and the cuirass stays put. Two things
look wrong in Cycles once the arm is raised (checked at 560x560, Wave f18):

  * a few tiny face islands are left floating in the armpit (the seam cuts a couple of
    one-face slivers free of both shells),
  * the split leaves an open ragged boundary, so the silhouette reads as torn cloth.

This pass
  1. drops connected components that are pure debris (small face count AND small area),
  2. relaxes each open boundary ring (jagged weld line -> smooth armhole edge),
  3. extrudes every boundary ring 6 mm inward along the surface normal, pulled 30 % toward
     the ring centre, so both shells are closed again and the gap reads as a sleeve opening
     with a dark lining instead of a tear.

Run after archer_rip_seam.py:  blender --background --python archer_rip_lip.py
"""
import os, json
import bpy, bmesh, numpy as np

BLEND = os.environ.get("BLEND_OVERRIDE", "/home/user/work/archer_rigged.blend")
INNER = float(os.environ.get("LIP_INNER", "0.006"))
PULL = float(os.environ.get("LIP_PULL", "0.30"))
DROP_FACES = int(os.environ.get("DROP_FACES", "20"))
DROP_AREA = float(os.environ.get("DROP_AREA", "0.0005"))

bpy.ops.wm.open_mainfile(filepath=BLEND)
ob = bpy.data.objects["Archer"]
me = ob.data
names = [g.name for g in ob.vertex_groups]

P = np.empty(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get("co", P)
P = P.reshape(-1, 3).astype(np.float64)
faces = [list(p.vertices) for p in me.polygons]
mats = [p.material_index for p in me.polygons]
smooth = [p.use_smooth for p in me.polygons]
uvl = me.uv_layers[0]
uvs = np.empty(len(me.loops) * 2, np.float32)
uvl.data.foreach_get("uv", uvs)
uvs = uvs.reshape(-1, 2)
n_orig = len(P)
orig_faces = [list(f) for f in faces]
orig_off = 0
orig_uv = []
for f in orig_faces:
    orig_uv.append(uvs[orig_off:orig_off + len(f)])
    orig_off += len(f)

W = np.zeros((n_orig, len(names)), np.float32)
for v in me.vertices:
    for g in v.groups:
        W[v.index, g.group] = g.weight

print("in: %d verts %d faces" % (len(P), len(faces)))

# ---------------------------------------------------------------- 1. debris islands
parent = list(range(len(P)))


def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a


def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb:
        parent[rb] = ra


for f in faces:
    for k in range(1, len(f)):
        union(f[0], f[k])

comp_faces = {}
comp_area = {}
for fi, f in enumerate(faces):
    r = find(f[0])
    comp_faces[r] = comp_faces.get(r, 0) + 1
    a, b, c = P[f[0]], P[f[1]], P[f[2]]
    comp_area[r] = comp_area.get(r, 0.0) + 0.5 * np.linalg.norm(np.cross(b - a, c - a))

order = sorted(comp_faces, key=lambda r: -comp_faces[r])
print("islands: %d | sizes %s" % (len(order), [comp_faces[r] for r in order[:8]]))
bad = {r for r in comp_faces
       if comp_faces[r] < DROP_FACES and comp_area[r] < DROP_AREA}
print("debris islands dropped: %d (%d faces)" %
      (len(bad), sum(comp_faces[r] for r in bad)))
keep = [k for k, f in enumerate(faces) if find(f[0]) not in bad]
faces = [faces[k] for k in keep]
mats = [mats[k] for k in keep]
smooth = [smooth[k] for k in keep]
face_uv = [orig_uv[k] for k in keep]

# ---------------------------------------------------------------- 1b. small islands follow
# whatever surface they touch, so a cut-free sliver can never be left hanging in the air
from mathutils import kdtree
isl = {}
for fi, f in enumerate(faces):
    isl.setdefault(find(f[0]), []).append(fi)
big = [r for r in isl if len(isl[r]) >= 500]
small = [r for r in isl if len(isl[r]) < 500]
kds = None
big_verts = None
if small and big:
    big_verts = sorted({vi for r in big for fi in isl[r] for vi in faces[fi]})
    kds = kdtree.KDTree(len(big_verts))
    for k, vi in enumerate(big_verts):
        kds.insert(P[vi], k)
    kds.balance()
fixed = 0
for r in small:
    vs = sorted({vi for fi in isl[r] for vi in faces[fi]})
    c = P[vs].mean(axis=0)
    co, k, dist = kds.find(c)
    row = W[big_verts[k]].copy()
    for vi in vs:
        W[vi] = row
    fixed += 1
    print("  small island %4d faces centre %6.3f %6.3f %6.3f -> nearest %5.3f m  %s" %
          (len(isl[r]), c[0], c[1], c[2], dist,
           names[int(row.argmax())] if row.sum() > 0 else "-"))
print("small islands re-bound: %d" % fixed)

# ---------------------------------------------------------------- 1c. fused contact follows the sleeve
# Where the armpit was fused, a thin band of the cuirass side (the pauldron strap, the inner
# gusset) used to be one surface with the sleeve; weighted to the torso it stays behind and
# dangles in the gap. Anything on the torso side within 7 mm of the sleeve takes the sleeve's
# weights instead, so it travels with the arm and tucks under the pauldron.
ARM_CH = ("upper_arm", "forearm", "hand", "elbow")
arm_cols1 = [c for c, n in enumerate(names) if n.startswith(ARM_CH) or "_01." in n or "_02." in n]
torso_cols1 = [c for c in range(len(names)) if c not in arm_cols1]
tot = W.sum(axis=1)
afrac = np.where(tot > 0, W[:, arm_cols1].sum(axis=1) / np.maximum(tot, 1e-9), 0.0)
arm_v = np.flatnonzero(afrac > 0.5)
tor_v = np.flatnonzero(afrac <= 0.5)
CONTACT = float(os.environ.get("LIP_CONTACT", "0"))
moved = 0
if len(arm_v) and len(tor_v):
    kd = kdtree.KDTree(len(arm_v))
    for k, vi in enumerate(arm_v):
        kd.insert(P[vi], k)
    kd.balance()
    for vi in tor_v:
        _, k, dist = kd.find(P[vi])
        if dist <= CONTACT:
            W[vi] = W[arm_v[k]]
            moved += 1
print("fused contact re-bound to the sleeve: %d verts (<= %.1f mm)" % (moved, CONTACT * 1000))

# ---------------------------------------------------------------- 2. boundary rings
edge_owner = {}                    # (a, b) sorted -> (face idx, directed pair)
for fi, f in enumerate(faces):
    for k in range(len(f)):
        a, b = f[k], f[(k + 1) % len(f)]
        key = (a, b) if a < b else (b, a)
        edge_owner.setdefault(key, []).append((fi, (a, b)))
boundary = {k: v[0] for k, v in edge_owner.items() if len(v) == 1}
print("open boundary edges: %d" % len(boundary))

SHAVE = int(os.environ.get("LIP_SHAVE", "1"))
PEEL = float(os.environ.get("LIP_PEEL", "0"))

if PEEL > 0:
    # peel the tucked part of the cuirass side away from the sleeve: those are the faces that
    # used to be one surface with the arm and now dangle in the armhole (the pauldron strap
    # remnant). The hole is closed again by the shave + lip below.
    from mathutils import kdtree as _kd
    _arm = [c for c, n in enumerate(names)
            if n.startswith(("upper_arm", "forearm", "hand", "elbow")) or "_01." in n or "_02." in n]
    _tot = W.sum(axis=1)
    _af = np.where(_tot > 0, W[:, _arm].sum(axis=1) / np.maximum(_tot, 1e-9), 0.0)
    _av = np.flatnonzero(_af > 0.5)
    tree = _kd.KDTree(len(_av))
    for k, vi in enumerate(_av):
        tree.insert(P[vi], k)
    tree.balance()
    peel = []
    for fi, f in enumerate(faces):
        if any(_af[vi] > 0.5 for vi in f):
            continue
        c = P[list(f)].mean(axis=0)
        if tree.find(c)[2] <= PEEL:
            peel.append(fi)
    ps = set(peel)
    print("cuirass faces peeled back: %d" % len(ps))
    keep0 = [k for k in range(len(faces)) if k not in ps]
    faces = [faces[k] for k in keep0]
    mats = [mats[k] for k in keep0]
    smooth = [smooth[k] for k in keep0]
    face_uv = [face_uv[k] for k in keep0]
    edge_owner = {}
    for fi, f in enumerate(faces):
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            key = (a, b) if a < b else (b, a)
            edge_owner.setdefault(key, []).append((fi, (a, b)))
    boundary = {k: v[0] for k, v in edge_owner.items() if len(v) == 1}
    print("open boundary edges after peel: %d" % len(boundary))
for _shave in range(SHAVE):
    # the split leaves a one-face hem of long slivers along the seam; erode that ring so the
    # silhouette is the mesh's own triangulation instead of protruding teeth, then re-derive
    # the boundary and let the lip close it again
    seam_faces = {fi for key, (fi, _) in boundary.items()}
    if not seam_faces:
        break
    keep2 = [k for k in range(len(faces)) if k not in seam_faces]
    print("hem shaved: %d faces" % len(seam_faces))
    faces = [faces[k] for k in keep2]
    mats = [mats[k] for k in keep2]
    smooth = [smooth[k] for k in keep2]
    face_uv = [face_uv[k] for k in keep2]
    edge_owner = {}
    for fi, f in enumerate(faces):
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            key = (a, b) if a < b else (b, a)
            edge_owner.setdefault(key, []).append((fi, (a, b)))
    boundary = {k: v[0] for k, v in edge_owner.items() if len(v) == 1}
    print("open boundary edges after shave: %d" % len(boundary))

nb = {}
for (a, b) in boundary:
    nb.setdefault(a, set()).add(b)
    nb.setdefault(b, set()).add(a)

rings = []
seen = set()
for start in nb:
    if start in seen:
        continue
    ring = [start]
    seen.add(start)
    prev, cur = None, start
    while True:
        nxt = [x for x in nb[cur] if x != prev and x not in seen]
        if not nxt:
            break
        prev, cur = cur, nxt[0]
        ring.append(cur)
        seen.add(cur)
    if len(ring) >= 5:
        rings.append(ring)
print("boundary rings: %d | lengths %s" % (len(rings), sorted((len(r) for r in rings), reverse=True)[:10]))

# relax each ring in place
for ring in rings:
    idx = np.array(ring)
    Q = P[idx].copy()
    n = len(idx)
    for _ in range(8):
        prev = np.roll(Q, 1, axis=0)
        nxt = np.roll(Q, -1, axis=0)
        Q = 0.5 * Q + 0.25 * (prev + nxt)
    P[idx] = Q

# relax the second ring too: the sawtooth silhouette came from the faces one step inside the
# boundary still carrying the jagged weld line
ring_verts = {vi for ring in rings for vi in ring}
band = set()
for f in faces:
    if any(vi in ring_verts for vi in f):
        band.update(vi for vi in f if vi not in ring_verts)
adj_band = {}
for f in faces:
    vs = [vi for vi in f if vi in band]
    for a in vs:
        for b in f:
            if b != a:
                adj_band.setdefault(a, set()).add(b)
for _ in range(4):
    upd = {}
    for vi, ns in adj_band.items():
        if not ns:
            continue
        upd[vi] = 0.5 * P[vi] + 0.5 * np.mean([P[n] for n in ns], axis=0)
    for vi, p in upd.items():
        P[vi] = p
print("second ring relaxed: %d verts" % len(band))

# vertex normals over the whole mesh (needed for the lip and for the torso-side recess)
face_n = np.zeros((len(faces), 3))
for fi, f in enumerate(faces):
    a, b, c = P[f[0]], P[f[1]], P[f[2]]
    nv = np.cross(b - a, c - a)
    l = np.linalg.norm(nv)
    if l > 1e-14:
        face_n[fi] = nv / l
nrm = np.zeros((len(P), 3))
for fi, f in enumerate(faces):
    for vi in f:
        nrm[vi] += face_n[fi]
ln = np.linalg.norm(nrm, axis=1)
ln[ln < 1e-12] = 1.0
nrm /= ln[:, None]

# ---- torso-side armholes: push the ragged seam band back under the cuirass -----------
ARM_CHARS = ("upper_arm", "forearm", "hand", "elbow")
arm_cols = [c for c, n in enumerate(names)
            if n.startswith(ARM_CHARS) or "_01." in n or "_02." in n]
RECESS = float(os.environ.get("LIP_RECESS", "0.012"))
ring_side = {}
all_ring_verts = {vi for ring in rings for vi in ring}
for ring in rings:
    w = W[np.array(ring)].sum(axis=0)
    af = w[arm_cols].sum() / max(w.sum(), 1e-9)
    ring_side[tuple(ring)] = "arm" if af > 0.5 else "torso"
print("ring sides:", {k: v for k, v in ring_side.items()} and
      [ring_side[tuple(r)] for r in rings].count("torso"), "torso /",
      [ring_side[tuple(r)] for r in rings].count("arm"), "arm")
recessed = 0
for ring in rings:
    if ring_side[tuple(ring)] != "torso":
        continue
    ringset = set(ring)
    band_r = set()
    for f in faces:
        if any(vi in ringset for vi in f):
            band_r.update(vi for vi in f if vi not in all_ring_verts)
    for vi in band_r:
        P[vi] = P[vi] - nrm[vi] * RECESS
        recessed += 1
print("torso seam band recessed: %d verts (%.1f mm)" % (recessed, RECESS * 1000))

inner_of = {}
newP = []
newW = []
newUV = {}

for ring in rings:
    centre = P[np.array(ring)].mean(axis=0)
    for vi in ring:
        p = P[vi] - nrm[vi] * INNER
        p = p + (centre - P[vi]) * PULL
        inner_of[vi] = n_orig + len(newP)
        newP.append(p)
        newW.append(W[vi].copy())

def uv_for(vi, fi):
    return face_uv[fi][faces[fi].index(vi)]

# ---------------------------------------------------------------- 3. lip quads
lip_faces = []
lip_mat = []
lip_smooth = []
lip_uv = []
for key, (fi, directed) in boundary.items():
    a, b = key
    if a not in inner_of or b not in inner_of:
        continue
    # the owning face traverses (x -> y); the lip must traverse (y -> x -> x_in -> y_in)
    x, y = directed
    lip_faces.append([y, x, inner_of[x], inner_of[y]])
    lip_mat.append(mats[fi])
    lip_smooth.append(True)
    lip_uv.append([uv_for(y, fi), uv_for(x, fi), uv_for(x, fi), uv_for(y, fi)])

print("lip quads: %d (%d new verts)" % (len(lip_faces), len(newP)))

# ---------------------------------------------------------------- rebuild
Pn = np.vstack([P, np.array(newP)]) if newP else P
Wn = np.vstack([W, np.array(newW)]) if newW else W
all_faces = faces + lip_faces
all_mats = mats + lip_mat
all_smooth = smooth + lip_smooth

me2 = bpy.data.meshes.new(me.name + "_lip")
me2.from_pydata([list(v) for v in Pn], [], all_faces)
me2.name = "Archer"          # the node name the viewer and tap_test expect
me2.update()
for m in me.materials:
    me2.materials.append(m)
for pn, mi, sm in zip(me2.polygons, all_mats, all_smooth):
    pn.material_index = mi
    pn.use_smooth = sm

nl = me2.uv_layers.new(name=uvl.name)
base_uv = np.array([u for q in face_uv for u in q]).reshape(-1, 2)
src_uv = np.vstack([base_uv, np.array([u for q in lip_uv for u in q])]) if lip_uv else base_uv
for ln, uv in zip(nl.data, src_uv):
    ln.uv = uv

ob.data = me2
me = me2

for name in list(names):
    if name in ob.vertex_groups:
        ob.vertex_groups.remove(ob.vertex_groups[name])
for c, name in enumerate(names):
    grp = ob.vertex_groups.new(name=name)
    for j in np.flatnonzero(Wn[:, c] > 0.004):
        grp.add([int(j)], float(Wn[j, c]), "REPLACE")

tot = Wn.sum(1)
print("out: %d verts %d faces | weights min %.4f max %.4f | unweighted %d" %
      (len(me.vertices), len(me.polygons), tot.min(), tot.max(), int((tot < 0.5).sum())))
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print("saved", BLEND)
