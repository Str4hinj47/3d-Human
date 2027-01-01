"""Rigidity per armour part, using the rebinder's own part boundaries.
Position->region table is built from the BLEND that owns those boundaries, then
looked up in each GLB (glTF import permutes/splits verts, so index order is meaningless)."""
import bpy, numpy as np, sys, json
sys.path.insert(0, '/home/user/work')
from guard_reskin import read_W

R = np.load('export/regions.npz', allow_pickle=True)
reg_src, labels = R['region'], [str(l) for l in R['labels']]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath='/home/user/work/evil_guard_rigged.blend')
ob0 = next(o for o in bpy.data.objects if o.type == 'MESH')
P0s = np.empty(len(ob0.data.vertices)*3); ob0.data.vertices.foreach_get('co', P0s); P0s = P0s.reshape(-1,3)
assert len(P0s) == len(reg_src), (len(P0s), len(reg_src))
tab = {}
for i, r in enumerate(reg_src):
    if r >= 0:
        tab.setdefault(np.round(P0s[i], 4).astype(np.float32).tobytes(), int(r))
print(f"region table: {len(tab)} unique positions, {len(labels)} parts")

def rigid(A, B):
    ca, cb = A.mean(0), B.mean(0); H = (A-ca).T @ (B-cb); U, S, Vt = np.linalg.svd(H)
    Rm = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
    return float(np.abs(B - ((A-ca) @ Rm.T + cb)).max()) * 1000

def test(path, tag):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    ob = next(o for o in bpy.data.objects if o.type == 'MESH')
    names = [g.name for g in ob.vertex_groups]
    P0 = np.empty(len(ob.data.vertices)*3); ob.data.vertices.foreach_get('co', P0); P0 = P0.reshape(-1,3)
    Q4 = np.round(P0, 4).astype(np.float32)
    rid = np.array([tab.get(Q4[i].tobytes(), -1) for i in range(len(Q4))], np.int16)
    matched = int((rid >= 0).sum())
    dg = bpy.context.evaluated_depsgraph_get(); act = {a.name: a for a in bpy.data.actions}
    keep = [l for l in labels if any(k in l for k in ("pauldron","upper_arm","elbow","forearm","hand","helm","plume_top","chest","waist","greave","boot","skirt","back_slab"))]
    out = {}
    for clip in sorted(act):
        rig.animation_data.action = act[clip]
        peak = {l: 0.0 for l in keep}
        for f in range(1, int(act[clip].frame_range[1])+1):
            bpy.context.scene.frame_set(f); dg.update()
            e = ob.evaluated_get(dg)
            E = np.empty(len(e.data.vertices)*3); e.data.vertices.foreach_get('co', E); E = E.reshape(-1,3)
            for l in keep:
                m = rid == labels.index(l)
                if m.sum() > 40:
                    peak[l] = max(peak[l], rigid(P0[m], E[m]))
        out[clip] = peak
    print(f"=== {tag} | {matched}/{len(rid)} verts matched to a part ===")
    print(f"  {'part':16s}" + "".join(f"{c:>9s}" for c in out))
    for l in keep:
        print(f"  {l:16s}" + "".join(f"{out[c][l]:9.2f}" for c in out))
    return out

a = test('/home/user/work/bak/evil_guard_final_shoulder-low.glb', 'BEFORE  joint z=1.255 (armpit)')
b = test('/home/user/work/export/evil_guard_final.glb', 'AFTER   joint z=1.360 (shoulder)')
json.dump({"metric_mm": "max deviation from best-fit rigid motion per part, worst frame",
           "before": a, "after": b}, open('export/rigidity_true.json', 'w'), indent=1)
