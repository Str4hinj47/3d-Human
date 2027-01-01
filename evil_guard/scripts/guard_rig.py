"""
Evil Guard -> game-ready humanoid rig.

Joints are measured from the mesh itself (horizontal slice analysis), so the
skeleton fits this specific Meshy scan instead of a generic mannequin.

  rig : import FBX, ground it at Z=0, build armature, skin, save .blend
"""
import bpy, addon_utils, numpy as np, math, sys
from mathutils import Vector
from fingers import finger_bones

SRC_FBX = "/home/user/3d-Human/google_drive/Meshy_AI_Evil_Kings_Guard_20261228_image-to-3d-texture.fbx"
WORK    = "/home/user/work"
BLEND   = f"{WORK}/evil_guard_rigged.blend"

# sole of the boots = z 0, character faces -Y, +X is the character's LEFT side.
BONES = {
    "root":     dict(head=(0, 0, 0),          tail=(0.45, 0, 0),     parent=None,      connect=False, deform=False, roll=None),
    "hips":     dict(head=(0, 0.015, 0.945),  tail=(0, 0.015, 1.075), parent="root",   connect=False, deform=True,  roll=(1, 0, 0)),
    "spine_01": dict(head=(0, 0.015, 1.075),  tail=(0, 0.005, 1.235), parent="hips",   connect=True,  deform=True,  roll=(1, 0, 0)),
    "spine_02": dict(head=(0, 0.005, 1.235),  tail=(0, -0.005, 1.40), parent="spine_01", connect=True, deform=True, roll=(1, 0, 0)),
    "spine_03": dict(head=(0, -0.005, 1.40),  tail=(0, 0.0, 1.565),  parent="spine_02", connect=True, deform=True,  roll=(1, 0, 0)),
    "neck":     dict(head=(0, 0.0, 1.565),    tail=(0, 0.005, 1.675), parent="spine_03", connect=True, deform=True, roll=(1, 0, 0)),
    "head":     dict(head=(0, 0.005, 1.675),  tail=(0, 0.02, 1.80),  parent="neck",    connect=True,  deform=True,  roll=(1, 0, 0)),
    "plume":    dict(head=(0, 0.055, 1.755),  tail=(0, 0.045, 1.905), parent="head",   connect=False, deform=True,  roll=None),
}
for S, sgn in (("L", 1.0), ("R", -1.0)):
    BONES[f"shoulder.{S}"]  = dict(head=(0.055*sgn, 0.02, 1.40),   tail=(0.270*sgn, 0.025, 1.360), parent="spine_03",     connect=False, deform=True, roll=(-sgn, 0, 0))
    BONES[f"upper_arm.{S}"] = dict(head=(0.270*sgn, 0.025, 1.360), tail=(0.378*sgn, -0.03, 1.105),  parent=f"shoulder.{S}", connect=True, deform=True, roll=(-sgn, 0, 0))
    BONES[f"forearm.{S}"]   = dict(head=(0.378*sgn, -0.03, 1.105), tail=(0.505*sgn, -0.105, 0.925), parent=f"upper_arm.{S}", connect=True, deform=True, roll=(-sgn, 0, 0))
    BONES[f"hand.{S}"]      = dict(head=(0.505*sgn, -0.105, 0.925), tail=(0.548*sgn, -0.128, 0.868), parent=f"forearm.{S}", connect=True, deform=True, roll=(-sgn, 0, 0))
    BONES[f"thigh.{S}"]     = dict(head=(0.098*sgn, 0.005, 1.005), tail=(0.143*sgn, -0.02, 0.531),  parent="hips",       connect=False, deform=True, roll=(sgn, 0, 0))
    BONES[f"shin.{S}"]      = dict(head=(0.143*sgn, -0.02, 0.531), tail=(0.158*sgn, 0.025, 0.096),  parent=f"thigh.{S}",  connect=True,  deform=True, roll=(sgn, 0, 0))
    BONES[f"foot.{S}"]      = dict(head=(0.158*sgn, 0.025, 0.096), tail=(0.172*sgn, -0.155, 0.035), parent=f"shin.{S}",   connect=True,  deform=True, roll=None)
    BONES[f"toe.{S}"]       = dict(head=(0.172*sgn, -0.155, 0.035), tail=(0.185*sgn, -0.208, 0.032), parent=f"foot.{S}",  connect=True,  deform=True, roll=None)

for _nm, _d in finger_bones():          # 5 digits x 2 phalanges x 2 hands = 20 bones
    BONES[_nm] = _d


def world_verts(ob):
    me = ob.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    M = np.array(ob.matrix_world)
    return co @ M[:3, :3].T + M[:3, 3]


def face_span_map(me):
    """(face -> (loop_start, loop_total)) plus the loop->vertex index array."""
    n = len(me.polygons)
    ls = np.empty(n, dtype=np.int32); me.polygons.foreach_get("loop_start", ls)
    lt = np.empty(n, dtype=np.int32); me.polygons.foreach_get("loop_total", lt)
    pv = np.empty(len(me.loops), dtype=np.int32); me.loops.foreach_get("vertex_index", pv)
    return list(zip(ls.tolist(), lt.tolist())), pv


def load_mesh():
    addon_utils.enable("io_scene_fbx", default_set=True)
    addon_utils.enable("io_scene_gltf2", default_set=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=SRC_FBX)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(meshes) == 1, f"expected 1 mesh, got {[m.name for m in meshes]}"
    ob = meshes[0]
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    zmin = world_verts(ob)[:, 2].min()
    ob.location.z -= zmin                       # boots resting on Z = 0
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.name = "EvilGuard"
    ob.data.name = "EvilGuard"
    return ob, zmin


def build_armature():
    arm = bpy.data.armatures.new("EvilGuard_Rig")
    ob = bpy.data.objects.new("EvilGuard_Rig", arm)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for name, d in BONES.items():
        b = arm.edit_bones.new(name)
        b.head, b.tail, b.use_connect = Vector(d["head"]), Vector(d["tail"]), d["connect"]
        eb[name] = b
    for name, d in BONES.items():
        if d["parent"]:
            eb[name].parent = eb[d["parent"]]
    bpy.context.view_layer.update()
    for name, d in BONES.items():
        b = eb[name]
        if not d["roll"]:
            continue
        b.roll = 0.0
        bpy.context.view_layer.update()
        X0 = b.matrix.to_3x3().col[0].copy()
        dirv = (b.tail - b.head).normalized()
        a = Vector(d["roll"])
        a = a - a.dot(dirv) * dirv
        if a.length > 1e-5:
            a.normalize()
            b.roll = math.atan2(X0.cross(a).dot(dirv), X0.dot(a))
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in arm.bones:
        b.use_deform = BONES[b.name]["deform"]
    return ob


def bone_heat_proxy(mesh_ob, rig_ob, target_tris=20000):
    """Heat-weight a decimated proxy (fast, and heat diffusion needs few polys)."""
    tris = len(mesh_ob.data.polygons)
    proxy = mesh_ob.copy()
    proxy.data = mesh_ob.data.copy()
    proxy.name = "skin_proxy"
    bpy.context.collection.objects.link(proxy)
    dec = proxy.modifiers.new("dec", "DECIMATE")
    dec.ratio = max(0.02, min(1.0, target_tris / max(1, tris)))
    bpy.ops.object.select_all(action="DESELECT")
    proxy.select_set(True)
    bpy.context.view_layer.objects.active = proxy
    bpy.ops.object.modifier_apply(modifier=dec.name)
    for vg in list(proxy.vertex_groups):
        proxy.vertex_groups.remove(vg)
    bpy.ops.object.select_all(action="DESELECT")
    proxy.select_set(True)
    rig_ob.select_set(True)
    bpy.context.view_layer.objects.active = rig_ob
    ok = False
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        ok = len(proxy.vertex_groups) > 0
    except (RuntimeError, TypeError) as e:
        print("  bone heat failed:", repr(e))
    rep = {"proxy_tris": len(proxy.data.polygons), "bone_heat_ok": ok,
           "proxy_groups": len(proxy.vertex_groups)}
    return proxy, rep


def transfer_weights(proxy, mesh_ob):
    """Nearest-face transfer of the proxy's vertex groups onto the full mesh."""
    from scipy.spatial import cKDTree
    names = [g.name for g in proxy.vertex_groups]
    ncol = {n: i for i, n in enumerate(names)}
    pm, pv_idx = face_span_map(proxy.data)
    pv = world_verts(proxy)
    Wp = np.zeros((len(proxy.data.vertices), len(names)))
    for v in proxy.data.vertices:
        for g in v.groups:
            gname = proxy.vertex_groups[g.group].name
            j = ncol.get(gname)
            if j is not None:
                Wp[v.index, j] = g.weight
    F = np.zeros((len(pm), len(names)))
    fc = np.zeros((len(pm), 3))
    for fi, (s, t) in enumerate(pm):
        vids = pv_idx[s:s + t]
        F[fi] = Wp[vids].mean(axis=0)
        fc[fi] = pv[vids].mean(axis=0)
    mv = world_verts(mesh_ob)
    _, fidx = cKDTree(fc).query(mv)
    W = F[fidx]
    keep = np.zeros_like(W)
    rows = np.argsort(-W, axis=1)[:, :6]
    for i in range(W.shape[0]):
        sel = rows[i]
        sel = sel[W[i, sel] > 0.01]
        if len(sel) == 0:
            continue
        keep[i, sel] = W[i, sel] / W[i, sel].sum()
    return names, keep


def analytic_weights(mesh_ob, rig_ob):
    """Fallback: distance-to-bone-segment envelope weighting."""
    P = world_verts(mesh_ob)
    bones = [b for b in rig_ob.data.bones if b.use_deform and b.name != "root"]
    RM = np.array(rig_ob.matrix_world)
    seg = np.array([(np.array(b.head_local) @ RM[:3, :3].T + RM[:3, 3],
                     np.array(b.tail_local) @ RM[:3, :3].T + RM[:3, 3]) for b in bones])
    W = np.zeros((P.shape[0], len(bones)))
    for j, (h, t) in enumerate(seg):
        ab = t - h
        u = np.clip(((P - h) @ ab) / max(ab.dot(ab), 1e-9), 0.0, 1.0)
        d = np.linalg.norm(P - (h + np.outer(u, ab)), axis=1)
        W[:, j] = 1.0 / (d + 0.012) ** 4
    rows = np.argsort(-W, axis=1)[:, :4]
    keep = np.zeros_like(W)
    for i in range(W.shape[0]):
        s = rows[i]
        keep[i, s] = W[i, s] / W[i, s].sum()
    return [b.name for b in bones], keep


def weight_matrix(mesh_ob, rig_ob):
    names = [g.name for g in mesh_ob.vertex_groups if g.name in rig_ob.data.bones]
    idx = {n: i for i, n in enumerate(names)}
    W = np.zeros((len(mesh_ob.data.vertices), len(names)))
    for v in mesh_ob.data.vertices:
        for g in v.groups:
            j = idx.get(g.group)
            if j is not None:
                W[v.index, j] = g.weight
    return names, W


UNITS = 128


def set_weight_matrix(mesh_ob, names, W, max_inf=4):
    """Write a weight matrix as vertex groups.

    Blender 5.0's VertexGroup.add() only accepts a single scalar weight, so
    quantise every vertex to UNITS steps that sum to exactly 1.0 and issue one
    add() call per (bone, weight-level) bucket instead of one per vertex.
    """
    for vg in list(mesh_ob.vertex_groups):
        mesh_ob.vertex_groups.remove(vg)
    n_vert = W.shape[0]
    Q = np.zeros((n_vert, W.shape[1]), dtype=np.int16)
    skipped = 0
    for i in range(n_vert):
        row = W[i]
        if row.sum() <= 0:                  # no bone claim on this vertex
            skipped += 1
            continue
        sel = np.flatnonzero(row > 0.02)[:max_inf]
        if len(sel) == 0:
            sel = np.array([int(np.argmax(row))])
        raw = row[sel] / row[sel].sum()
        q = np.maximum(np.floor(raw * UNITS).astype(np.int16), 1)
        q[int(np.argmax(q))] += UNITS - int(q.sum())          # keep the sum exactly 1
        if (q < 0).any():                                     # rounding blew up, fall back
            q = np.zeros(len(sel), dtype=np.int16)
            q[0] = UNITS
        Q[i, sel] = q
    vg_of = {n: mesh_ob.vertex_groups.new(name=n) for n in names}
    calls = 0
    for j, n in enumerate(names):
        col = Q[:, j]
        nz = np.flatnonzero(col > 0)
        if len(nz) == 0:
            continue
        vals = col[nz].astype(np.int16)
        order = np.argsort(vals, kind="stable")
        nz_v, vals_s = nz[order], vals[order]
        cuts = np.flatnonzero(np.diff(vals_s)) + 1
        for lo, hi in zip(np.r_[0, cuts], np.r_[cuts, len(vals_s)]):
            vg_of[n].add(nz_v[lo:hi].tolist(), float(vals_s[lo]) / UNITS, "REPLACE")
            calls += 1
    return calls


def cleanup_weights(mesh_ob, rig_ob, names, W, iterations=4, max_inf=4):
    """Laplacian-smooth weights over the topology, then prune to 4 influences."""
    me = mesh_ob.data
    ev = np.empty(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    deg = np.bincount(ev.ravel(), minlength=W.shape[0]).astype(float)
    deg[deg == 0] = 1.0
    for _ in range(iterations):
        acc = np.zeros_like(W)
        np.add.at(acc, ev[:, 0], W[ev[:, 1]])
        np.add.at(acc, ev[:, 1], W[ev[:, 0]])
        W = (W + acc / deg[:, None]) / 2.0
    W = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-9)
    W[W.sum(axis=1) == 0] = 0.0
    rows = np.argsort(-W, axis=1)[:, :max_inf]
    keep = np.zeros_like(W)
    for i in range(W.shape[0]):
        sel = rows[i]
        sel = sel[W[i, sel] > 0.02]
        if len(sel) == 0:
            continue
        keep[i, sel] = W[i, sel] / W[i, sel].sum()
    calls = set_weight_matrix(mesh_ob, names, keep, max_inf)
    covered = keep.sum(1) > 0
    return {"groups": len(names), "weighted_verts": int(covered.sum()),
            "unweighted_verts": int((~covered).sum()),
            "avg_influences": round(float((keep > 0).sum(1)[covered].mean()), 2),
            "add_calls": calls}


def dump_materials():
    for m in bpy.data.materials:
        if not getattr(m, "use_nodes", True):
            print(f"material {m.name}: no nodes")
            continue
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            print(f"material {m.name}: no principled bsdf")
            continue
        print(f"material {m.name}:")
        for sock in ("Base Color", "Metallic", "Roughness", "Normal", "Normal Map"):
            if sock in bsdf.inputs:
                lk = bsdf.inputs[sock].links
                print(f"   {sock:12s} <- {lk[0].from_node.type}:{lk[0].from_node.name}.{lk[0].from_socket.name}"
                      if lk else f"   {sock:12s} <- (none) value={getattr(bsdf.inputs[sock],'default_value','')}")
        for n in nt.nodes:
            if n.type == "TEX_IMAGE":
                print(f"   texture node {n.name}: {n.image.name if n.image else None}")


def main():
    ob, zmin = load_mesh()
    print(f"imported: {len(ob.data.polygons)} tris | sole offset {zmin:.3f} -> grounded at Z=0")
    print("images:", [(i.name, i.source, i.size[:], bool(i.has_data)) for i in bpy.data.images])
    dump_materials()
    rig = build_armature()
    print(f"armature: {len(rig.data.bones)} bones "
          f"({sum(1 for b in rig.data.bones if b.use_deform)} deformable)")
    proxy, rep = bone_heat_proxy(ob, rig)
    print("bone heat:", rep)
    if rep["bone_heat_ok"]:
        names, W = transfer_weights(proxy, ob)
        src = "bone-heat proxy"
    else:
        names, W = analytic_weights(ob, rig)
        src = "analytic envelope"
    bpy.data.objects.remove(proxy, do_unlink=True)
    print(f"weights source: {src}")
    print("weights:", cleanup_weights(ob, rig, names, W))
    ob.parent = rig
    ob.parent_type = "ARMATURE"
    ob.matrix_parent_inverse = rig.matrix_world.inverted()
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    mod.use_vertex_groups = True
    mod.use_bone_envelopes = False
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    rig.data.bones.active = rig.data.bones["root"]
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    print(f"armature modifier live | evaluated verts: {len(ev.data.vertices)}")
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    print("saved:", BLEND)


if __name__ == "__main__":
    sys.argv = sys.argv[:1]
    main()
