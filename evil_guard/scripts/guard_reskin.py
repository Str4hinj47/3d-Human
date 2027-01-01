"""
Re-bind the Evil Guard skin with armour rules instead of raw bone heat.

Measured diagnosis of the bone-heat pass (probe over the shipped weights):
  * breastplate dominated by shoulder.L/R (33%+32%) instead of the spine -> the
    torso stretches every time an arm moves;
  * helmet 86% on `neck`, 10% on `head` -> the head turns inside its own helm;
  * the plume's tail down the back bound to spine_03/shoulders while only the top
    knot follows `plume` -> the crest reads as slumped rather than upright;
  * pauldrons 73% on `upper_arm` -> the shoulder cop slides off the chest;
  * skirt panels leaking onto forearm.R; blend bands far too wide at the elbows.

This script keeps bone heat as the fallback everywhere else and hardens the
regions above. Run it on the bone-heat backup so it is idempotent.
"""
import bpy, numpy as np, json, os, shutil
from collections import Counter

from fingers import DIGITS, FINGER_TOP, FINGER_INNER_X, ROW_ORIGIN, ROW_AXIS, THUMB_T

BLEND = "/home/user/work/evil_guard_rigged.blend"
BACKUP = "/home/user/work/evil_guard_rigged_boneheat.blend"
OUT = "/home/user/work/export"
UNITS = 128

# rest-pose joint centres, straight from the armature (armature space == mesh space)
COP_X = float(os.environ.get("COP_X", 0.250))
COP_Z = float(os.environ.get("COP_Z", 1.260))
COP_R = float(os.environ.get("COP_R", 0.115))
COP_W = float(os.environ.get("COP_W", 1.00))
D_COP_LO = float(os.environ.get("D_COP_LO", 0.09))
JOINT = {
    "L": {"shoulder": (0.270, 0.025, 1.360), "elbow": (0.378, -0.03, 1.105),
          "wrist": (0.505, -0.105, 0.925), "hand": (0.548, -0.128, 0.868)},
    "R": {"shoulder": (-0.270, 0.025, 1.360), "elbow": (-0.378, -0.03, 1.105),
          "wrist": (-0.505, -0.105, 0.925), "hand": (-0.548, -0.128, 0.868)},
}


def read_W(ob, names):
    """Blender 5.0: v.groups carries (group index, weight); map by vg.index."""
    col = {g.index: i for i, g in enumerate(ob.vertex_groups) if g.name in names}
    W = np.zeros((len(ob.data.vertices), len(names)), dtype=np.float32)
    for v in ob.data.vertices:
        for g in v.groups:
            j = col.get(g.group)
            if j is not None:
                W[v.index, j] = g.weight
    return W


def write_W(ob, names, W, max_inf=4):
    """VertexGroup.add() is scalar-only in 5.0 -> one call per (bone, level) bucket."""
    for g in list(ob.vertex_groups):
        ob.vertex_groups.remove(g)
    n = W.shape[0]
    Q = np.zeros((n, len(names)), dtype=np.int16)
    for i in range(n):
        row = W[i]
        if row.sum() <= 0:
            continue
        sel = np.flatnonzero(row > 0.02)[:max_inf]
        if len(sel) == 0:
            sel = np.array([int(np.argmax(row))])
        raw = row[sel] / row[sel].sum()
        q = np.maximum(np.floor(raw * UNITS).astype(np.int16), 1)
        q[int(np.argmax(q))] += UNITS - int(q.sum())
        if (q < 0).any():
            q = np.zeros(len(sel), dtype=np.int16); q[0] = UNITS
        Q[i, sel] = q
    vg = {nm: ob.vertex_groups.new(name=nm) for nm in names}
    calls = 0
    for j, nm in enumerate(names):
        nz = np.flatnonzero(Q[:, j] > 0)
        if not len(nz):
            continue
        vals = Q[nz, j].astype(np.float32) / UNITS
        buckets = {}
        for k, w in zip(nz.tolist(), vals.tolist()):
            buckets.setdefault(round(w, 6), []).append(k)
        for w, ids in buckets.items():
            vg[nm].add(ids, w, "REPLACE")
            calls += 1
    return calls


def dseg(P, A, B, plane="xz"):
    """distance in a 2-D plane (default x,z) from points P to segment A-B."""
    i, j = (0, 2) if plane == "xz" else (0, 1)
    p = P[:, [i, j]].astype(np.float64)
    a = np.array([A[i], A[j]], dtype=np.float64)
    b = np.array([B[i], B[j]], dtype=np.float64)
    ab = b - a
    L2 = float(ab @ ab) or 1e-12
    t = np.clip(((p - a) @ ab) / L2, 0.0, 1.0)[:, None]
    return np.linalg.norm(p - (a + t * ab), axis=1)


def main():
    src = BACKUP if os.path.exists(BACKUP) else BLEND
    print("source of original skin:", src)
    bpy.ops.wm.open_mainfile(filepath=src)
    ob = bpy.data.objects["EvilGuard"]
    me, rig = ob.data, bpy.data.objects["EvilGuard_Rig"]
    n = len(me.vertices)
    V = np.empty(n * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3)

    names = [g.name for g in ob.vertex_groups]
    before = read_W(ob, names)
    col = {nm: i for i, nm in enumerate(names)}
    live = before.sum(1) > 0.01
    print(f"bones {len(names)} | verts {n} | weighted {int(live.sum())} | "
          f"avg influences {float((before > 0.02).sum(1)[live].mean()):.2f}")

    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    ax = np.abs(x)
    after = before.copy()
    stamp = {}
    taken = np.zeros(n, bool)          # first rule wins, so shells never split

    REGION_LABELS = []
    region = np.full(n, -1, np.int16)      # true part membership, for validation

    def bind(mask, weights, label):
        m = mask & ~taken
        taken[m] = True
        idx = np.flatnonzero(m)
        if label not in REGION_LABELS:
            REGION_LABELS.append(label)
        region[idx] = REGION_LABELS.index(label)
        if not len(idx):
            return
        after[idx] = 0.0
        for nm, w in weights.items():
            if nm in col:
                after[idx, col[nm]] = w
        stamp[label] = int(len(idx))

    # ---- 1. crest: top knot + the tail that hangs down the back -> plume bone
    plume_top = (z > 1.700) & (ax < 0.14)
    tail_col = (y > 0.085) & (ax < 0.135) & (z > 1.18) & (z <= 1.700)
    bind(plume_top, {"plume": 1.0}, "plume_top")
    bind(tail_col & (z > 1.52), {"plume": 0.94, "head": 0.06}, "plume_tail_upper")
    bind(tail_col & (z > 1.38) & (z <= 1.52), {"plume": 0.74, "spine_03": 0.26}, "plume_tail_mid")
    bind(tail_col & (z <= 1.38), {"plume": 0.45, "spine_03": 0.55}, "plume_tail_low")

    # ---- 2. helm rides the head
    bind((z > 1.575) & (ax < 0.30) & (np.abs(y) < 0.22) & ~plume_top,
         {"head": 0.92, "neck": 0.08}, "helm")
    bind((z > 1.48) & (z <= 1.575) & (ax < 0.20), {"head": 0.60, "neck": 0.40}, "jaw_neck")

    # ---- 3. arms, distance to the joint chain in the x/z plane
    #       (mirror by |x| for BOTH sides, and mirror the joint centres too)
    XZc = np.column_stack([ax, y, z])
    for side in ("L", "R"):
        J = {k: (abs(v[0]), v[1], v[2]) for k, v in JOINT[side].items()}
        # Distances below are measured in the mirrored frame (XZc uses |x|), which is
        # what makes one code path serve both arms. It must NOT be used for the binding
        # masks themselves: without this side test the L pass claims the whole right arm
        # too, so hand.R / upper_arm.R end up with no verts and the right gauntlet is
        # skinned to the LEFT arm's bones (that was the "fingers sliding off the hand").
        this = (x * (1.0 if side == "L" else -1.0)) > 0
        out = (ax > 0.250) & this        # inside that is torso, not arm
        d_hand = dseg(XZc, J["wrist"], J["hand"])
        d_up = dseg(XZc, J["shoulder"], J["elbow"])
        d_fn = dseg(XZc, J["elbow"], J["wrist"])
        # capsule along the outer ridge of the cop plate, anchored to the joint
        Js, Je = J["shoulder"], J["elbow"]
        d_cop = dseg(XZc, (Js[0] - 0.03, 0.01, Js[2] + 0.06),
                          (Js[0] + D_COP_LO, 0.0, Js[2] - D_COP_LO))
        hand = out & (d_hand < 0.078) & (z < 0.95)
        cop = this & (ax > COP_X) & (z > COP_Z) & (d_cop < COP_R)
        up = out & (d_up < 0.140) & (z > 1.04)   # stop the band dead at the elbow
        fn = out & (d_fn < 0.130)
        # ---- fingers first: lateral bands from the mesh, axial blend knuckle -> tip.
        #        bound before `hand` so the first-wins mask keeps the digits theirs.
        # t = position along the knuckle row (the axis the digits sit on). Computed in
        # the character-left frame (|x|) so it is identical for both hands: the row has
        # no z component and mirroring x is what .R is.
        tt = (ax - ROW_ORIGIN[0]) * ROW_AXIS[0] + (y - ROW_ORIGIN[1]) * ROW_AXIS[1]
        sgn = 1.0 if side == "L" else -1.0
        # THIS IS THE SIDE MASK. The row coordinate is built from |x| on purpose (it must
        # match between hands), but that also makes the band symmetric: without x*sgn>0
        # the L pass claims the right hand's digits too and they end up skinned to the
        # left hand's finger bones - which is what made the fingers slide off the hand.
        this = (x * sgn) > 0
        for dn, (tb0, tb1), mcp, pip, tip in DIGITS:
            band = this & (ax >= FINGER_INNER_X) & (tt >= tb0 - 0.006) & (tt < tb1 + 0.006) \
                   & (z < FINGER_TOP) & (z > (0.895 if dn == "thumb" else 0.80))
            n01, n02 = f"{dn}_01.{side}", f"{dn}_02.{side}"
            j0 = np.array([abs(mcp[0]), mcp[1], mcp[2]]); j2 = np.array([abs(tip[0]), tip[1], tip[2]])
            dv = j2 - j0; L = float(np.linalg.norm(dv)); dv = dv / max(L, 1e-6)
            m = band & ~taken
            idx = np.flatnonzero(m)
            if not len(idx):
                continue
            taken[idx] = True
            after[idx] = 0.0
            # XZc, not V: the joints below are given in the mirrored (|x|) frame, so the
            # projection has to use it too. With V, every .R vert projects against a .L
            # joint set and saturates - index_01.R / index_02.R ended up with no verts
            # at all and the other .R digits collapsed entirely onto their distal bone.
            t = ((XZc[idx] - j0) @ dv) / L                    # 0 at knuckle, 1 at fingertip
            def _s(x):
                x = np.clip(x, 0.0, 1.0); return x * x * (3 - 2 * x)
            w_dist = _s((t - 0.38) / 0.34)
            w_hand = 1.0 - _s((t + 0.02) / 0.12)
            w_prox = (1.0 - w_hand) * (1.0 - w_dist)
            after[idx, col[n01]] = w_prox
            after[idx, col[n02]] = (1.0 - w_hand) * w_dist
            after[idx, col[f"hand.{side}"]] = w_hand
            if f"finger.{dn}.{side}" not in REGION_LABELS:
                REGION_LABELS.append(f"finger.{dn}.{side}")
            region[idx] = REGION_LABELS.index(f"finger.{dn}.{side}")
            stamp[f"finger.{dn}.{side}"] = int(len(idx))
        bind(hand, {f"hand.{side}": 1.0}, f"hand.{side}")
        bind(cop, {f"shoulder.{side}": COP_W, f"upper_arm.{side}": round(1 - COP_W, 2)}, f"pauldron.{side}")
        bind(up & (z >= 1.13) & ~cop, {f"upper_arm.{side}": 0.86, f"shoulder.{side}": 0.14},
             f"upper_arm.{side}")
        bind(up & ~cop, {f"upper_arm.{side}": 0.62, f"forearm.{side}": 0.38}, f"elbow.{side}")
        bind(fn & (d_fn < 0.090), {f"forearm.{side}": 0.93, f"hand.{side}": 0.07}, f"forearm.{side}")
        bind(fn, {f"forearm.{side}": 0.55, f"upper_arm.{side}": 0.20, f"hand.{side}": 0.25},
             f"forearm_edge.{side}")

    # ---- 4. torso armour belongs to the spine
    torso = ax < 0.245
    bind(torso & (z >= 1.30) & (z < 1.52), {"spine_03": 0.82, "spine_02": 0.18}, "chest_hi")
    bind(torso & (z >= 1.16) & (z < 1.30), {"spine_02": 0.78, "spine_03": 0.22}, "chest_mid")
    bind(torso & (z >= 1.02) & (z < 1.16), {"spine_01": 0.72, "spine_02": 0.28}, "waist")
    back = (ax >= 0.245) & (ax < 0.34) & (y > 0.02) & (z >= 1.16) & (z < 1.52)
    bind(back, {"spine_03": 0.55, "shoulder.L": 0.20, "shoulder.R": 0.25}, "back_slab")
    bind((ax < 0.32) & (z >= 0.92) & (z < 1.02), {"hips": 0.82, "spine_01": 0.18}, "belt")

    # ---- 5. tassets / skirt: their own leg, never an arm
    bind((ax < 0.14) & (z >= 0.58) & (z < 0.95), {"hips": 0.72, "thigh.L": 0.14, "thigh.R": 0.14}, "skirt_c")
    bind((x >= 0.14) & (ax < 0.44) & (z >= 0.52) & (z < 0.95), {"thigh.L": 0.88, "hips": 0.12}, "skirt_L")
    bind((x <= -0.14) & (ax < 0.44) & (z >= 0.52) & (z < 0.95), {"thigh.R": 0.88, "hips": 0.12}, "skirt_R")

    # ---- 6. legs
    for side in ("L", "R"):
        hip_k = (0.098 if side == "L" else -0.098, 0.005, 1.005)
        kn = (0.143 if side == "L" else -0.143, -0.02, 0.531)
        an = (0.158 if side == "L" else -0.158, 0.025, 0.096)
        toe = (0.185 if side == "L" else -0.185, -0.208, 0.032)
        sgn = 1 if side == "L" else -1
        xs = V.copy(); xs[:, 0] = sgn * x
        p = xs[xs[:, 0] > 0.0]
        d_th = dseg(V, hip_k, kn); d_sh2 = dseg(V, kn, an); d_ft = dseg(V, an, toe)
        side_m = sgn * x > 0.0
        foot = side_m & (d_ft < 0.13) & (z < 0.20)
        shin = side_m & (ax < 0.36) & (d_sh2 < 0.14) & (z >= 0.18) & (z < 0.60)
        knee = side_m & (ax < 0.36) & (z >= 0.48) & (z < 0.62) & ~shin
        bind(foot, {f"foot.{side}": 0.82, f"toe.{side}": 0.10, f"shin.{side}": 0.08}, f"boot.{side}")
        bind(knee, {f"shin.{side}": 0.50, f"thigh.{side}": 0.50}, f"knee.{side}")
        bind(shin, {f"shin.{side}": 0.94, f"thigh.{side}": 0.06}, f"greave.{side}")
        bind(side_m & (ax < 0.36) & (z >= 0.62) & (z < 0.98) & ~knee,
             {f"thigh.{side}": 0.92, f"hips": 0.08}, f"thigh.{side}")

    print("region verts:", json.dumps(stamp, indent=0).replace("\n", " "))

    # normalise, drop stragglers, cap influences
    after[after < 0.06] = 0.0
    after = after / np.maximum(after.sum(1, keepdims=True), 1e-6)
    after[after.sum(1) == 0] = 0.0
    drop = np.argsort(-after, axis=1)[:, 4:]
    after[np.arange(n)[:, None], drop] = 0.0
    after = after / np.maximum(after.sum(1, keepdims=True), 1e-6)

    calls = write_W(ob, names, after)
    chk = read_W(ob, names)
    good = chk.sum(1) > 0.5
    print(f"written via {calls} add() calls | weighted {int(good.sum())}/{n} | "
          f"avg influences {float((chk > 0.02).sum(1)[good].mean()):.2f} | "
          f"max deviation {float(np.abs(chk - after).max()):.4f}")

    dom = chk.argmax(1)
    for lbl, m in [("helmet", (z > 1.60) & (ax < 0.26) & ~plume_top),
                   ("breastplate", (ax < 0.22) & (z > 1.16) & (z < 1.44)),
                   ("pauldron L", (x > 0.24) & (x < 0.44) & (z > 1.26) & (z < 1.44)),
                   ("upper arm L", (x > 0.30) & (x < 0.44) & (z > 1.06) & (z < 1.20)),
                   ("forearm L", (x > 0.40) & (z > 0.90) & (z < 1.06)),
                   ("plume top", plume_top),
                   ("plume tail", tail_col & (z < 1.52)),
                   ("skirt", (ax < 0.36) & (z > 0.60) & (z < 0.92)),
                   ("greave L", (x > 0.0) & (x < 0.34) & (z > 0.20) & (z < 0.55))]:
        if m.sum():
            t = Counter(dom[np.flatnonzero(m)].tolist()).most_common(3)
            print("  %-12s n=%6d -> %s" % (lbl, m.sum(),
                  " ".join(f"{names[i]}:{c/m.sum()*100:.0f}%" for i, c in t)))

    json.dump({"source": src, "regions": stamp,
               "weighted": int(good.sum()), "verts": n,
               "avg_influences": round(float((chk > 0.02).sum(1)[good].mean()), 2)},
              open(f"{OUT}/reskin_report.json", "w"), indent=1)
    np.savez(f"{os.path.dirname(BLEND)}/export/regions.npz",
             region=region, labels=np.array(REGION_LABELS))
    print(f"region map saved: {len(REGION_LABELS)} parts, unassigned {int((region<0).sum())} verts")
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    print("saved", BLEND)


if __name__ == "__main__":
    main()
