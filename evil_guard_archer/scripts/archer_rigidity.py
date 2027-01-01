"""Do the armour plates stay rigid? Measured on the shipped GLB, per part, worst frame.

For every region archer_reskin.py stamped (pauldron, chest, helm, crest, greave, boot, skirt, the
finger chains...), each frame of each clip is posed by Blender's own armature modifier and the
region's vertices are compared with the best-fit rigid motion of that region: the residual is how
many millimetres the plate failed to move as a plate. A breastplate that 'breathes' when an arm
swings shows up here as centimetres, and a pauldron that slides shows up as a non-rigid cop.

Part membership comes from the .blend that owns the region map (positions, not indices: the glTF
importer permutes vertices), which is the same trick rigidity_true.py used for the first guard.

  python3 archer_rigidity.py   -> /home/user/work/export/archer/archer_rigidity.json
"""
import json
import sys

import numpy as np

sys.path.insert(0, '/home/user/work')
import bpy
from archer_reskin import read_W

BLEND = '/home/user/work/archer_rigged.blend'
GLB = '/home/user/work/export/archer/archer_final.glb'
OUT = '/home/user/work/export/archer/archer_rigidity.json'
KEEP_KEYS = ("pauldron", "upper_arm", "elbow", "forearm", "hand", "finger", "helm", "jaw_neck",
             "plume_top", "chest", "waist", "belt", "greave", "boot", "skirt", "back_slab")

R = np.load('/home/user/work/export/regions.npz', allow_pickle=True)
reg_src, labels = R['region'], [str(l) for l in R['labels']]

# The rev-4 seam split rebuilds the mesh through from_pydata, so the .blend's vertex order is
# no longer the order regions.npz was stamped in. Read the table from the pre-split blend,
# which still is in the authored order.
TABLE_BLEND = '/home/user/work/archer_rigged_nocut.blend'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=TABLE_BLEND)
ob0 = next(o for o in bpy.data.objects if o.type == 'MESH')
P0s = np.empty(len(ob0.data.vertices) * 3)
ob0.data.vertices.foreach_get('co', P0s)
P0s = P0s.reshape(-1, 3)
if len(P0s) < len(reg_src):
    raise SystemExit('table blend has %d verts, region map needs %d' % (len(P0s), len(reg_src)))
if len(P0s) != len(reg_src):
    # rev 4 splits the arm/torso seam: the blend carries duplicated seam vertices and the
    # armhole lip on top of the 89 587 authored ones, so only the first len(reg_src) indices
    # have labels. Everything else is matched (or not) by position further down.
    print("blend verts %d vs region map %d (+%d seam copies/lip)"
          % (len(P0s), len(reg_src), len(P0s) - len(reg_src)))
tab = {}
for i, r in enumerate(reg_src):
    if r >= 0:
        tab.setdefault(np.round(P0s[i], 4).astype(np.float32).tobytes(), int(r))
print('region table: %d unique positions, %d parts' % (len(tab), len(labels)))


def rigid(A, B):
    """max |B - best_fit_rigid(A)| in mm: 0 means the part moved exactly as a plate."""
    ca, cb = A.mean(0), B.mean(0)
    Hm = (A - ca).T @ (B - cb)
    U, S, Vt = np.linalg.svd(Hm)
    Rm = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
    return float(np.abs(B - ((A - ca) @ Rm.T + cb)).max()) * 1000


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
names = [g.name for g in ob.vertex_groups]
P0 = np.empty(len(ob.data.vertices) * 3)
ob.data.vertices.foreach_get('co', P0)
P0 = P0.reshape(-1, 3)
Q4 = np.round(P0, 4).astype(np.float32)
rid = np.array([tab.get(Q4[i].tobytes(), -1) for i in range(len(Q4))], np.int16)
matched = int((rid >= 0).sum())
keep = [l for l in labels if any(k in l for k in KEEP_KEYS)]

# The rev-4 split re-assigns the seam: seven interior gussets that the region map calls
# `waist` ride with the sleeve, and the seam copies carry one side's bones. Those verts can
# not be rigid with the plate they were labelled with, so the plate test skips every vertex
# whose bones disagree with its label. They are counted, not hidden.
ARM_CHARS0 = ("upper_arm", "forearm", "hand", "elbow")
arm_c0 = [k for k, n in enumerate(names)
          if n.startswith(ARM_CHARS0) or "_01." in n or "_02." in n]
Wg = np.zeros((len(P0), len(names)), np.float32)
for v in ob.data.vertices:
    for g in v.groups:
        Wg[v.index, g.group] = g.weight
arm_frac = Wg[:, arm_c0].sum(axis=1) if len(arm_c0) else np.zeros(len(P0))
arm_label = np.array([("upper_arm" in labels[r]) or ("forearm" in labels[r]) or
                      ("hand" in labels[r]) or ("elbow" in labels[r]) or ("finger" in labels[r])
                      if r >= 0 else False for r in rid])
side_clash = (arm_frac > 0.5) != arm_label
print("verts skipped: label and bones disagree (seam re-assignment) %d of %d"
      % (int(side_clash.sum()), len(P0)))
dg = bpy.context.evaluated_depsgraph_get()
act = {a.name: a for a in bpy.data.actions}
print('GLB verts %d | matched to a part %d (%.1f%%) | parts tested %d | clips %s' % (
    len(P0), matched, matched / len(P0) * 100, len(keep), sorted(act)))

out = {}
for clip in sorted(act):
    rig.animation_data.action = act[clip]
    peak = {l: 0.0 for l in keep}
    for f in range(1, int(act[clip].frame_range[1]) + 1):
        bpy.context.scene.frame_set(f)
        dg.update()
        e = ob.evaluated_get(dg)
        E = np.empty(len(e.data.vertices) * 3)
        e.data.vertices.foreach_get('co', E)
        E = E.reshape(-1, 3)
        for l in keep:
            m = (rid == labels.index(l)) & ~side_clash
            if m.sum() > 40:
                peak[l] = max(peak[l], rigid(P0[m], E[m]))
    out[clip] = peak

print('\nmax deviation from a rigid motion, mm (worst frame of the clip)')
print('  %-18s' % 'part' + ''.join('%9s' % c for c in out))
worst = {}
for l in keep:
    vals = [out[c][l] for c in out]
    worst[l] = max(vals)
    print('  %-18s' % l + ''.join('%9.2f' % out[c][l] for c in out))
# a plate should move as a plate; cloth, limbs and fingers are *meant* to flex
ARMOUR = ('helm', 'jaw_neck', 'plume', 'pauldron', 'chest_hi', 'chest_mid', 'waist', 'belt',
          'back_slab', 'bracer', 'greave', 'boot', 'forearm_edge')
arm = [l for l in keep if any(a in l for a in ('pauldron', 'greave', 'boot', 'helm', 'chest',
       'waist', 'belt', 'back_slab', 'bracer', 'jaw'))]
art = [l for l in keep if l not in arm]
wa = max(arm, key=lambda l: worst[l])
wc = max(art, key=lambda l: worst[l])
print('\nARMOUR PLATES worst deviation: %s at %.2f mm' % (wa, worst[wa]))
print('  ' + ', '.join('%s %.1f' % (l, worst[l]) for l in sorted(arm)))
print('articulating parts (cloth, limbs, fingers) worst: %s at %.2f mm' % (wc, worst[wc]))
json.dump({'metric_mm': 'max deviation from a best-fit rigid motion per part, worst frame, '
                       'evaluated by Blender on the shipped GLB',
           'glb': GLB, 'verts_matched': matched, 'verts_total': int(len(P0)),
           'parts': worst, 'per_clip': out,
           'armour_parts': arm, 'worst_armour_mm': worst[wa],
           'worst_armour_part': wa}, open(OUT, 'w'), indent=1)
print('->', OUT)
