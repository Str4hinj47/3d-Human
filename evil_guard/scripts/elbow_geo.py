"""elbow_geo.py -- give the elbow enough geometry for linear blend skinning to bend it.

Measured on the shipped files, the elbow hinge runs through the original sculpt's coarse
triangles: inside a 90 mm box around the joint the edge lengths are 4.8 mm at the median but
9.1 mm at p90, 19.1 mm at p99 and 27 mm at the worst, and the edges that tear are exactly those
long ones -- a 27 mm edge straddling the hinge with a 0.28..0.52 weight difference across it.

Linear blend skinning can only spread a bend over the polygons it has: a vertex with weight
difference `df` from its neighbour lands `df * k` away from where a smooth surface would be, and
`k` measures ~94 mm per unit weight at this joint (50 degrees of flex, ~11 cm of lever). So on
this mesh the hinge either steps (a tear) or smears over a band so wide that the plates go
rubbery. Subdividing the long edges inside the hinge band cuts `df` per edge by 4-6x, which turns
a 2..5 cm tear into a couple of millimetres of stretch.

Runs inside the reskin, on the pristine mesh, before any weight is written -- so the region map
it saves is indexed against the refined mesh and every audit downstream stays consistent.
It is self-limiting (it only splits edges longer than `maxlen`), so re-running the reskin does
not keep subdividing the model.
"""
import numpy as np
import bmesh


def chain_coords(P, rig, side):
    """Signed position u along the arm (m, + below the joint) and distance to the chain."""
    b = rig.data.bones
    e = np.array(b["forearm.%s" % side].head_local)
    s = np.array(b["upper_arm.%s" % side].head_local)
    w = np.array(b["hand.%s" % side].head_local)
    vUA = (e - s) / max(float(np.linalg.norm(e - s)), 1e-9)
    vFA = (w - e) / max(float(np.linalg.norm(w - e)), 1e-9)
    d = P - e
    pu, pf = d @ vUA, d @ vFA
    u = 0.5 * (pu + pf)
    perp_u = np.linalg.norm(d - np.outer(pu, vUA), axis=1)
    perp_f = np.linalg.norm(d - np.outer(pf, vFA), axis=1)
    near = np.where(u < 0, perp_u, perp_f)
    return u, near


def refine(me, rig, band=0.055, radius=0.115, lengths=(0.012, 0.006), sides=("L", "R"), log=print):
    """Split, in place, every edge longer than `lengths[i]` inside the hinge band (i-th pass)."""
    split_total = 0
    for p, maxlen in enumerate(lengths):
        P = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", P)
        P = P.reshape(-1, 3)
        ok = np.zeros(len(P), bool)
        for side in sides:
            u, near = chain_coords(P, rig, side)
            ok |= (np.abs(u) < band) & (near < radius)
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        pick = [e for e in bm.edges
                if ok[e.verts[0].index] and ok[e.verts[1].index]
                and (e.verts[0].co - e.verts[1].co).length > maxlen]
        if not pick:
            bm.free()
            log("  elbow refine pass %d: nothing longer than %.1f mm" % (p + 1, maxlen * 1000))
            break
        bmesh.ops.subdivide_edges(bm, edges=pick, cuts=1, use_grid_fill=True)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.to_mesh(me)
        bm.free()
        me.update()
        split_total += len(pick)
        # report the result: median / p90 axial edge length left inside the band
        P = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", P)
        P = P.reshape(-1, 3)
        u, near = chain_coords(P, rig, sides[0])
        inb = (np.abs(u) < band) & (near < radius)
        E = np.array([list(e.vertices) for e in me.edges], np.int64)
        m = inb[E[:, 0]] & inb[E[:, 1]]
        L = np.linalg.norm(P[E[m, 0]] - P[E[m, 1]], axis=1) * 1000 if len(E) else np.zeros(0)
        log("  elbow refine pass %d: split %d edges > %.1f mm | verts %d | edges in band %d "
            "median %.1f mm p90 %.1f mm max %.1f mm"
            % (p + 1, len(pick), maxlen * 1000, len(P), int(m.sum()),
               np.median(L) if len(L) else 0, np.percentile(L, 90) if len(L) else 0,
               L.max() if len(L) else 0))
    return split_total


def hinge_weights(P, rig, side, names, W, band=(-0.055, 0.055), radius=0.115, gate=0.50,
                  sh_share=0.14):
    """The hinge field, applied to every arm-dominant vertex in the band.

    Runs LAST, after the reskin's bands, and overwrites their upper_arm / shoulder / forearm
    split with one smooth function of u. That matters because the bands leave holes: a vertex
    the masks missed keeps its bone-heat row, and a bone-heat row with 0 % shoulder next to a
    field row with 7 % shoulder tears 20 mm at the elbow (the shoulder bone is 28 cm away, so
    every 0.01 of shoulder weight is worth ~3 mm at 60 degrees of swing).

    The hand share is *kept* per vertex (hd) and the hinge split is applied to the remaining
    1 - hd, so this pass cannot move the wrist.

    Returns (mask, rows) where rows is a dict of column index -> per-vertex weight array.
    """
    col = {nm: i for i, nm in enumerate(names)}
    b = rig.data.bones
    e = np.array(b["forearm.%s" % side].head_local)
    s = np.array(b["upper_arm.%s" % side].head_local)
    w = np.array(b["hand.%s" % side].head_local)
    vUA = (e - s) / max(float(np.linalg.norm(e - s)), 1e-9)
    vFA = (w - e) / max(float(np.linalg.norm(w - e)), 1e-9)
    d = P - e
    pu, pf = d @ vUA, d @ vFA
    u = 0.5 * (pu + pf)
    perp_u = np.linalg.norm(d - np.outer(pu, vUA), axis=1)
    perp_f = np.linalg.norm(d - np.outer(pf, vFA), axis=1)
    near = np.where(u < 0, perp_u, perp_f)

    i_up, i_sh = col["upper_arm.%s" % side], col["shoulder.%s" % side]
    i_fa, i_hd = col["forearm.%s" % side], col["hand.%s" % side]
    tot = W.sum(1)
    armfrac = np.where(tot > 0, (W[:, i_up] + W[:, i_fa] + W[:, i_hd]) / np.maximum(tot, 1e-9), 0.0)
    this = (P[:, 0] * (1.0 if side == "L" else -1.0)) > 0.15
    mask = this & (armfrac > gate) & (near < radius) & (np.abs(u) < 0.10)

    def ss(x):
        x = np.clip(x, 0.0, 1.0)
        return x * x * (3 - 2 * x)

    f = ss((u - band[0]) / (band[1] - band[0]))
    hd = W[:, i_hd]
    rest = 1.0 - hd
    rows = {i_up: (1.0 - f) * (1.0 - sh_share) * rest,
            i_sh: (1.0 - f) * sh_share * rest,
            i_fa: f * rest,
            i_hd: hd.copy()}
    return mask, rows, u, f


def clamp_hinge(me, W, names, side, mask, dfmax=0.09, iters=8, sh_share=0.14):
    """Cap the per-edge hinge weight step instead of smoothing the whole field.

    Measured with the field applied: the median per-edge step in the band is 0.007 but the worst
    is 0.13, and the tears sit on exactly those outliers (the two bones disagree by 19..35 mm at
    the elbow, so 0.13 of weight step is several mm of stretch, and on the folded couter rim it
    compounds to 2..3 cm). A global Laplacian hides them only by flattening the whole field -- it
    pushed band vertices from 0.69 to 0.98 and rebuilt the same step a ring further out. This
    clamps only the edges that break the cap: both endpoints move to the mean, iterated until
    nothing violates, so the field keeps its shape everywhere else.

    Only vertices inside `mask` are touched -- the first cut of this function wrote its columns
    back for the whole mesh, and a torso row (spine_03 + upper_arm + shoulder + forearm) then had
    its arm split renormalised from the wrong remainder, and every vertex outside the band ended
    up with a full 1.0 of upper_arm on the *other* side.

    A vertex is described as hand share hd, forearm share f of the rest, and the rest split
    between upper_arm and shoulder in whatever ratio it already had.
    """
    col = {nm: i for i, nm in enumerate(names)}
    i_up, i_sh = col["upper_arm.%s" % side], col["shoulder.%s" % side]
    i_fa, i_hd = col["forearm.%s" % side], col["hand.%s" % side]
    idx = np.flatnonzero(mask)
    E = np.array([list(e.vertices) for e in me.edges], np.int64)
    inb = mask[E[:, 0]] & mask[E[:, 1]]
    a, b = E[inb, 0], E[inb, 1]
    W = W.copy()
    hd = W[idx, i_hd].copy()
    rest = np.maximum(1.0 - hd, 1e-6)
    f = np.clip(W[idx, i_fa] / rest, 0.0, 1.0)
    shpair = W[idx, i_up] + W[idx, i_sh]
    u_ratio = np.where(shpair > 1e-6, W[idx, i_up] / np.maximum(shpair, 1e-6), 1.0 - sh_share)
    pos = {int(v): k for k, v in enumerate(idx)}
    ae = np.array([pos[int(v)] for v in a], np.int64)
    be = np.array([pos[int(v)] for v in b], np.int64)
    clamped = 0
    for _ in range(iters):
        d = f[ae] - f[be]
        bad = np.abs(d) > dfmax
        if not bad.any():
            break
        clamped += int(bad.sum())
        m = d[bad] * 0.5
        f[ae[bad]] = np.clip(f[ae[bad]] - m, 0.0, 1.0)
        f[be[bad]] = np.clip(f[be[bad]] + m, 0.0, 1.0)
    W[idx, i_fa] = f * rest
    upper_rest = (1.0 - f) * rest
    W[idx, i_up] = upper_rest * np.clip(u_ratio, 0.0, 1.0)
    W[idx, i_sh] = upper_rest * (1.0 - np.clip(u_ratio, 0.0, 1.0))
    W[idx] = np.clip(W[idx], 0.0, None)
    ss = W[idx].sum(1)
    W[idx] /= np.maximum(ss, 1e-6)[:, None]
    return W, clamped


def relax_weights(me, W, mask, iters=12, damp=0.5):
    """Edge-Laplacian relaxation of the weight matrix over `mask` (returns a new array).

    Welds a folded rim: two layers of the couter edge 3..5 mm apart, joined by an edge, get
    different field shares; averaging over connected neighbours makes them agree. Renormalised
    each pass so rows stay a partition of unity. Measured: R 25.0 / L 17.9 mm (from 30.8/21.4).
    """
    W = W.copy()
    idx = np.flatnonzero(mask)
    pos = -np.ones(len(mask), np.int64)
    pos[idx] = np.arange(len(idx))
    E = np.array([list(e.vertices) for e in me.edges], np.int64)
    ok = mask[E[:, 0]] & mask[E[:, 1]]
    a, b = pos[E[ok, 0]], pos[E[ok, 1]]
    nb = np.zeros(len(idx))
    np.add.at(nb, a, 1.0)
    np.add.at(nb, b, 1.0)
    nb = np.maximum(nb, 1.0)
    X = W[idx].copy()
    for _ in range(iters):
        acc = np.zeros_like(X)
        np.add.at(acc, a, X[b])
        np.add.at(acc, b, X[a])
        X = (1 - damp) * X + damp * acc / nb[:, None]
        X /= np.maximum(X.sum(1), 1e-9)[:, None]
    W[idx] = X
    return W
