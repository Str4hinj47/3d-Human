"""Acceptance test for the rebuilt finger rig, run on the .blend before exporting.

Checks, in the order the failure modes matter:
  1. bone head/tail == the measured chain (placement)
  2. the verts weighted to a digit hug that digit's chain (segmentation)
  3. a positive curl moves each tip TOWARD the grip hollow, not sideways (hinge)
  4. a curl leaves the palm and the rest of the body exactly where they were (leak)
"""
import bpy, numpy as np, sys
from mathutils import Vector
sys.path.insert(0, '/home/user/work')
from fingers import DIGITS, ROW_ORIGIN, ROW_AXIS

bpy.ops.wm.open_mainfile(filepath='/home/user/work/evil_guard_rigged.blend')
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
me = ob.data
co = np.empty(len(me.vertices) * 3, dtype=np.float32)
me.vertices.foreach_get('co', co)
co = co.reshape(-1, 3).astype(np.float64)
names = [g.name for g in ob.vertex_groups]
gi = {n: k for k, n in enumerate(names)}
W = np.zeros((len(co), len(names)), dtype=np.float32)
for v in me.vertices:
    for gv in v.groups:
        W[v.index, gv.group] = gv.weight

bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
pb = arm.pose.bones


def chain_of(nm, side):
    for d, tb, mcp, pip, tip in DIGITS:
        if d == nm:
            s = 1.0 if side == 'L' else -1.0
            return [np.array([mcp[0] * s, mcp[1], mcp[2]]), np.array([pip[0] * s, pip[1], pip[2]]),
                    np.array([tip[0] * s, tip[1], tip[2]])]


def dchain(Q, seg):
    d = []
    for k in range(len(seg) - 1):
        a, b = seg[k], seg[k + 1]
        ab = b - a
        u = np.clip((Q - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
        d.append(np.linalg.norm(Q - (a + u[:, None] * ab), axis=1))
    return np.minimum.reduce(d) * 1000


print("1) placement: bone head/tail vs measured chain (mm)")
bad = 0
for side in ('L', 'R'):
    for d, tb, mcp, pip, tip in DIGITS:
        seg = chain_of(d, side)
        for k, want in ((1, (seg[0], seg[1])), (2, (seg[1], seg[2]))):
            bn = f'{d}_0{k}.{side}'
            if bn not in pb:
                print(f"   MISSING BONE {bn}"); bad += 1; continue
            b = arm.data.bones[bn]
            h = np.array(arm.matrix_world @ b.head_local)
            t = np.array(arm.matrix_world @ b.tail_local)
            for lbl, got, wnt in (("head", h, want[0]), ("tail", t, want[1])):
                e = np.linalg.norm(got - wnt) * 1000
                if e > 0.5:
                    print(f"   {bn:14s} {lbl} off by {e:.1f} mm"); bad += 1
print(f"   {'OK - all 40 joints match' if bad == 0 else str(bad) + ' mismatches'}")

print("\n2) segmentation: verts dominated by each digit's bones, distance to that chain")
for side in ('L',):
    for d, tb, mcp, pip, tip in DIGITS:
        seg = chain_of(d, side)
        ids = np.where((W[:, gi[f'{d}_01.{side}']] > 0.5) | (W[:, gi[f'{d}_02.{side}']] > 0.5))[0]
        if not len(ids):
            print(f"   {d:7s} no dominant verts"); continue
        dd = dchain(co[ids], seg)
        print(f"   {d:7s} n={len(ids):4d}  med {np.median(dd):5.1f}  p95 {np.percentile(dd,95):5.1f}  max {dd.max():5.1f} mm")

print("\n3+4) hinge direction and leak, at curl(52)")
palm_ids = np.where((W[:, gi['hand.L']] > 0.6) & (co[:, 2] > 0.945))[0]
body_ids = np.where((W[:, gi['chest.L' if 'chest.L' in gi else 'spine_03']] > 0.8))[0]


def tips():
    out = {}
    for side in ('L', 'R'):
        for d, tb, mcp, pip, tip in DIGITS:
            bn = f'{d}_02.{side}'
            out[bn] = np.array(arm.matrix_world @ (pb[bn].matrix @ Vector((0, pb[bn].bone.length, 0))))
    return out


def palmpos():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    c = np.empty(len(ev.data.vertices) * 3, dtype=np.float32)
    ev.data.vertices.foreach_get('co', c)
    c = c.reshape(-1, 3).astype(np.float64)
    M = np.array(ev.matrix_world, dtype=np.float64)
    c = c @ M[:3, :3].T + M[:3, 3]
    return c


for p in pb:
    if p.name.split('_')[0] in [d[0] for d in DIGITS]:
        p.rotation_mode = 'XYZ'
        p.rotation_euler = Vector((0, 0, 0))
bpy.context.view_layer.update()
rest = tips()
restp = palmpos()
from fingers import curl
for k, v in curl(52).items():
    pb[k].rotation_mode = 'XYZ'
    pb[k].rotation_euler = Vector(v)
bpy.context.view_layer.update()
moved = tips()
movedp = palmpos()

HOLLOW = np.array([ROW_ORIGIN[0] - 0.030 * ROW_AXIS[0], ROW_ORIGIN[1] - 0.030 * ROW_AXIS[1], 0.930])
print(f"   {'digit':16s} travel  flex-dir cos   toward-hollow?")
for bn in sorted(moved):
    mv = moved[bn] - rest[bn]
    L = np.linalg.norm(mv) * 1000
    dirn = mv / max(np.linalg.norm(mv), 1e-12)
    d, side = bn.split('_')[0], bn.split('.')[-1]
    seg = chain_of(d, side)
    sgn = 1.0 if side == 'L' else -1.0
    to_h = np.array([HOLLOW[0] * sgn, HOLLOW[1], HOLLOW[2]]) - seg[0]
    axd = seg[2] - seg[0]; axd /= np.linalg.norm(axd)
    to_h = to_h - np.dot(to_h, axd) * axd
    to_h /= max(np.linalg.norm(to_h), 1e-12)

    cos = float(np.dot(dirn, to_h))
    print(f"   {bn:16s} {L:6.1f} mm   {cos:+.2f}     {'OK folds in' if cos > 0.4 else 'WRONG WAY' if cos < -0.4 else 'sideways'}")
dp = np.linalg.norm(movedp - restp, axis=1) * 1000
print(f"\n   palm (plate) verts n={len(palm_ids)}: mean {dp[palm_ids].mean():.3f} mm, max {dp[palm_ids].max():.3f} mm")
rest_of_body = np.setdiff1d(np.arange(len(co)), np.union1d(palm_ids, np.array([], dtype=int)))
other = np.where(W.max(1) > 0)
nonlocal_ids = np.where((W[:, [gi[n] for n in names if n.split('_')[0] not in
                               ('thumb', 'index', 'middle', 'ring', 'pinky')]].sum(1) > 0.995))[0]
print(f"   non-finger verts n={len(nonlocal_ids)}: mean {dp[nonlocal_ids].mean():.3f} mm, max {dp[nonlocal_ids].max():.3f} mm"
      f"   <- must be ~0, this is the 'nothing else moved' control")
