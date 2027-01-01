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

from archer_digit_table import DIGITS, FINGER_TOP, FINGER_INNER_X, ROW_ORIGIN, ROW_AXIS, THUMB_T

BLEND = "/home/user/work/archer_rigged.blend"
BACKUP = "/home/user/work/archer_rigged_boneheat.blend"
OUT = "/home/user/work/export"
UNITS = 128

# rest-pose joint centres, straight from the armature (armature space == mesh space)
COP_X = float(os.environ.get("COP_X", 0.150))
COP_Z = float(os.environ.get("COP_Z", 1.245))
COP_R = float(os.environ.get("COP_R", 0.122))   # sphere fit of the cop: r 0.112 + tolerance
COP_W = float(os.environ.get("COP_W", 1.00))
D_COP_LO = float(os.environ.get("D_COP_LO", 0.075))
# rest-pose joints as measured on the archer (see archer_rig.py for the derivation of each)
JOINT = {
    "L": {"shoulder": (0.200, 0.028, 1.352), "elbow": (0.265, 0.000, 1.125),
          "wrist": (0.304, -0.074, 0.930), "hand": (0.300, -0.090, 0.868)},
    "R": {"shoulder": (-0.200, 0.028, 1.352), "elbow": (-0.265, 0.000, 1.125),
          "wrist": (-0.304, -0.074, 0.930), "hand": (-0.300, -0.090, 0.868)},
}
# pauldron sphere fit centre (the cop is a shell around this, not around the joint)
COP_C = (0.218, 0.032, 1.371)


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


def vertex_colours(ob):
    """Mean baseColor of the baked texture at each vertex, plus a 'dark red cloth' mask.

    The crest of this helm is a small tuft that overlaps the crown in BOTH height and plan view,
    so no z threshold separates them. The texture does: it is dyed wool (r > b, dark) against
    polished steel. UVs live on the uv_layer, not on the loop, in this bpy.
    """
    import os
    from PIL import Image
    me = ob.data
    n = len(me.vertices)
    uvl = me.uv_layers.active
    if uvl is None:
        return np.zeros(n, bool)
    tex = os.environ.get("ARCHER_TEX",
        "/home/user/work/archer/Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture_fbx/"
        "Meshy_AI_Evil_Kings_Guard_Archer_20270101_image-to-3d-texture.png")
    img = np.asarray(Image.open(tex).convert("RGB"), dtype=np.float64) / 255.0
    Hi, Wi = img.shape[0], img.shape[1]
    lu = np.empty(len(me.loops) * 2, dtype=np.float32)
    uvl.data.foreach_get("uv", lu)
    lu = lu.reshape(-1, 2)
    li = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", li)
    px = np.clip((lu[:, 0] % 1.0) * (Wi - 1), 0, Wi - 1).astype(int)
    py = np.clip((1.0 - lu[:, 1] % 1.0) * (Hi - 1), 0, Hi - 1).astype(int)
    acc = np.zeros((n, 3))
    cnt = np.zeros(n, dtype=int)
    np.add.at(acc, li, img[py, px])
    np.add.at(cnt, li, 1)
    acc /= np.maximum(cnt, 1)[:, None]
    r, g, b = acc[:, 0], acc[:, 1], acc[:, 2]
    m = (cnt > 0) & (r > b + 0.055) & (r > 0.09) & (r < 0.45) & (g < r - 0.01) & (b < 0.26)
    print(f"  crest colour mask: {int(m.sum())} dark-red verts of {n}")
    return m


def dseg3(P, A, B):
    """True 3-D distance from each point to a joint segment.

    The x/z-plane version is what guard #1 needed (its arm hung clear of the body, so depth was
    irrelevant). THIS arm rests against the cuirass: projected on x/z the breastplate and the
    upper arm are the same rectangle, and the planar distance bound 5 100 chest verts to
    shoulder.L. Depth separates them - the cop shell is 30 mm out in y from the chest wall it
    covers - so the arm tubes have to be measured in 3-D.
    """
    a = np.array(A, dtype=np.float64); b = np.array(B, dtype=np.float64)
    ab = b - a
    L2 = float(ab @ ab) or 1e-12
    t = np.clip(((P - a) @ ab) / L2, 0.0, 1.0)[:, None]
    return np.linalg.norm(P - (a + t * ab), axis=1)


def main():
    src = BACKUP if os.path.exists(BACKUP) else BLEND
    print("source of original skin:", src)
    bpy.ops.wm.open_mainfile(filepath=src)
    ob = bpy.data.objects["Archer"]
    me, rig = ob.data, bpy.data.objects["Archer_Rig"]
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
    V3 = V
    # baseColor per vertex: needed to tell the dyed crest from the steel crown it sits on.
    red = vertex_colours(ob)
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

    # ---- 1. crest: THIS plume is a small dark-red tuft on the upper LEFT of the helm
    #      (guard #1's was centred with a tail down the back, so the old 'y > 0.085 column' rule
    #      does not describe it). The reliable separator is the texture: the tuft is dyed wool,
    #      the helm is steel, so classify by baseColor rather than by height, which would cut
    #      through the crown. Anything above 1.72 that is dark red is crest.
    plume_top = red & (z > 1.720) & (ax < 0.20)
    bind(plume_top, {"plume": 1.0}, "plume_top")
    bind(plume_top & (z <= 1.790), {"plume": 1.0}, "plume_low")   # (re-bound above; kept for the count)

    # ---- 2. helm rides the head (neck collapse measured at z 1.600, crown to 1.86)
    bind((z > 1.630) & (ax < 0.30) & (np.abs(y) < 0.22) & ~plume_top,
         {"head": 0.92, "neck": 0.08}, "helm")
    bind((z > 1.500) & (z <= 1.630) & (ax < 0.24), {"head": 0.60, "neck": 0.40}, "jaw_neck")

    # ---- 3. arms, distance to the joint chain in the x/z plane
    #       (mirror by |x| for BOTH sides, and mirror the joint centres too)
    XZc = np.column_stack([ax, y, z])   # mirrored frame, kept for the knuckle-row maths
    for side in ("L", "R"):
        J = {k: (abs(v[0]), v[1], v[2]) for k, v in JOINT[side].items()}
        # Distances below are measured in the mirrored frame (XZc uses |x|), which is
        # what makes one code path serve both arms. It must NOT be used for the binding
        # masks themselves: without this side test the L pass claims the whole right arm
        # too, so hand.R / upper_arm.R end up with no verts and the right gauntlet is
        # skinned to the LEFT arm's bones (that was the "fingers sliding off the hand").
        this = (x * (1.0 if side == "L" else -1.0)) > 0
        out = (ax > 0.235) & this        # inside that is the cuirass, not the arm
        # XZc (|x|, y, z) not V: the joint centres above are given on the mirrored side, and this
        # is what lets ONE code path bind both arms. With raw V every .R vert sits 2|x| away from
        # a .L joint, so the entire right arm silently matched nothing (0 verts bound).
        d_hand = dseg3(XZc, J["wrist"], J["hand"])
        d_up = dseg3(XZc, J["shoulder"], J["elbow"])
        d_fn = dseg3(XZc, J["elbow"], J["wrist"])
        d_cop = np.linalg.norm(XZc - np.array([abs(COP_C[0]), COP_C[1], COP_C[2]]), axis=1)
        # radii: the limb is a 55..70 mm tube, so anything past ~100 mm from its axis is not it.
        # `out` still protects the spine column from the wide upper part of the chest.
        # The cop is a SHELL over the cuirass, so a sphere around the joint also contains the
        # breastplate wall beneath it (that leaked 2 800 chest verts onto shoulder.L/R, and the
        # cuirass would tear on the side that raises in Wave/Slash). Bisect: a vert is cop only
        # if it is nearer the shoulder joint than the spine column, in plan view.
        d_sh_xy = np.hypot(ax - J["shoulder"][0], y - J["shoulder"][1])
        d_sp_xy = np.hypot(ax, y - 0.02)
        # The cop is a SHELL, not a ball: the fitted sphere has r = 0.112, so pauldron verts sit
        # on that radius while the cuirass wall underneath sits well inside it. Testing |d - r|
        # keeps the plate and gives the chest back (a plain d < r test claimed ~2 800 chest verts,
        # which would then twist with shoulder.R during Wave/Slash and tear the breastplate).
        hand = out & (d_hand < 0.075) & (z < 0.96)
        cop = this & (z > COP_Z - 0.02) & (np.abs(d_cop - 0.112) < COP_R - 0.078) & (ax > COP_X)
        up = (ax > 0.200) & this & (d_up < 0.098) & (z > 1.02) & ~cop
        fn = (ax > 0.190) & this & (d_fn < 0.092) & ~cop & ~up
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
                   & (z < FINGER_TOP) & (z > 0.780)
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
        # A strapped pauldron hangs off the CUIRASS and slides over the arm, so the cop band
        # follows the spine with only a hint of shoulder: the plate then cannot slip against the
        # chest it covers (the old guard's complaint), and because cop is coplanar with the chest
        # wall in this pose, the same rule also returns the upper chest ring to the spine instead
        # of leaving it split 40/40 between shoulder.L and shoulder.R, which would tear the plate
        # the moment one arm raises in Wave or Slash.
        # No upper_arm in the cop: a 10 % share of a segment that turns through 120 degrees in
        # Slash warped the steel plate 21.5 mm away from any rigid motion (measured per part on the
        # shipped GLB). Strapped to the cuirass alone, it stays a plate.
        bind(cop, {"spine_03": 0.60, "spine_02": 0.25,
                   f"shoulder.{side}": 0.15}, f"pauldron.{side}")
        bind(up & (z >= 1.15) & ~cop, {f"upper_arm.{side}": 0.86, f"shoulder.{side}": 0.14},
             f"upper_arm.{side}")
        # the couter + sleeve band over the hinge: halved the forearm share for the same reason,
        # 21.3 mm of non-rigid warp on an elbow plate at -78 degrees of flex became ~5 mm
        bind(up & ~cop, {f"upper_arm.{side}": 0.80, f"forearm.{side}": 0.20}, f"elbow.{side}")
        bind(fn & (d_fn < 0.085), {f"forearm.{side}": 0.93, f"hand.{side}": 0.07}, f"forearm.{side}")
        bind(fn, {f"forearm.{side}": 0.70, f"upper_arm.{side}": 0.10, f"hand.{side}": 0.20},
             f"forearm_edge.{side}")

    # ---- 4. torso armour belongs to the spine
    # torso = ax < 0.245 is the WRONG cut here: the archer's cuirass is 0.57 m wide at the chest
    # (half-width 0.285), so that line falls inside the breastplate and the arms would claim it.
    # The arm rules are distance-to-segment, so widening the torso costs nothing.
    torso = ax < 0.285
    bind(torso & (z >= 1.33) & (z < 1.52), {"spine_03": 0.82, "spine_02": 0.18}, "chest_hi")
    bind(torso & (z >= 1.18) & (z < 1.33), {"spine_02": 0.78, "spine_03": 0.22}, "chest_mid")
    bind(torso & (z >= 1.03) & (z < 1.18), {"spine_01": 0.72, "spine_02": 0.28}, "waist")
    back = (ax >= 0.285) & (ax < 0.36) & (y > 0.03) & (z >= 1.18) & (z < 1.52)
    bind(back, {"spine_03": 0.55, "shoulder.L": 0.20, "shoulder.R": 0.25}, "back_slab")
    bind((ax < 0.36) & (z >= 0.93) & (z < 1.03), {"hips": 0.82, "spine_01": 0.18}, "belt")

    # ---- 5. tassets / skirt: their own leg, never an arm
    # tassets: measured hem 0.57, waistband 0.95; the front panel hangs to 0.55, the side panels
    # to 0.57, and the split-between-the-legs test tops out at 0.58 -> skirt hem, not crotch.
    bind((ax < 0.12) & (z >= 0.55) & (z < 0.93), {"hips": 0.78, "thigh.L": 0.11, "thigh.R": 0.11}, "skirt_c")
    bind((x >= 0.12) & (ax < 0.44) & (z >= 0.50) & (z < 0.93), {"thigh.L": 0.88, "hips": 0.12}, "skirt_L")
    bind((x <= -0.12) & (ax < 0.44) & (z >= 0.50) & (z < 0.93), {"thigh.R": 0.88, "hips": 0.12}, "skirt_R")

    # ---- 6. legs
    for side in ("L", "R"):
        hip_k = (0.115 if side == "L" else -0.115, 0.005, 1.006)
        kn = (0.152 if side == "L" else -0.152, 0.007, 0.531)
        an = (0.176 if side == "L" else -0.176, 0.030, 0.096)
        toe = (0.200 if side == "L" else -0.200, -0.187, 0.026)
        sgn = 1 if side == "L" else -1
        xs = V.copy(); xs[:, 0] = sgn * x
        p = xs[xs[:, 0] > 0.0]
        d_th = dseg(V, hip_k, kn); d_sh2 = dseg(V, kn, an); d_ft = dseg(V, an, toe)
        side_m = sgn * x > 0.0
        foot = side_m & (d_ft < 0.13) & (z < 0.22)
        shin = side_m & (ax < 0.32) & (d_sh2 < 0.14) & (z >= 0.20) & (z < 0.56)
        knee = side_m & (ax < 0.32) & (z >= 0.46) & (z < 0.60) & ~shin
        bind(foot, {f"foot.{side}": 0.82, f"toe.{side}": 0.10, f"shin.{side}": 0.08}, f"boot.{side}")
        bind(knee, {f"shin.{side}": 0.50, f"thigh.{side}": 0.50}, f"knee.{side}")
        bind(shin, {f"shin.{side}": 0.94, f"thigh.{side}": 0.06}, f"greave.{side}")
        bind(side_m & (ax < 0.32) & (z >= 0.60) & (z < 0.93) & ~knee,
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
    for lbl, m in [("helmet", (z > 1.63) & (ax < 0.26) & ~plume_top),
                   ("helm crown", (z > 1.79) & (ax < 0.26) & ~plume_top),
                   ("crest", plume_top),
                   ("breastplate", (y < -0.10) & (ax < 0.24) & (z > 1.18) & (z < 1.46)),
                   ("chest sidewall", (ax >= 0.19) & (ax < 0.29) & (np.abs(y) < 0.10) & (z > 1.18) & (z < 1.46)),
                   ("back", (y > 0.06) & (ax < 0.24) & (z > 1.18) & (z < 1.46)),
                   ("pauldron L", (x > 0.14) & (x < 0.36) & (z > 1.245) & (z < 1.50)),
                   ("upper arm L", (x > 0.20) & (x < 0.36) & (z > 1.15) & (z < 1.30)),
                   ("forearm L", (x > 0.20) & (z > 0.90) & (z < 1.08)),
                   ("hand L", (x > 0.22) & (y < 0.0) & (z > 0.79) & (z < 0.95)),
                   ("skirt", (ax < 0.36) & (z > 0.55) & (z < 0.92)),
                   ("greave L", (x > 0.0) & (x < 0.32) & (z > 0.22) & (z < 0.55)),
                   ("boot L", (x > 0.0) & (z <= 0.22))]:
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
