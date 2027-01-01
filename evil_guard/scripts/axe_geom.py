"""Geometry for the guard's poleaxe: parametric lofted parts with deterministic UVs.

Axe frame: +Z along the shaft from butt to spike, +X toward the cutting edge, +Y the
blade's flat normal, origin at the centre of the fist's grip hole. Sizes come from the
reference scaled to this model's 1.897 m height: 1.91 m overall, blade 0.20 m reach by
0.33 m tall, a 0.30 m top spike, a curved back beak, riveted langets, chisel ferrule.

Parts are swept loops or a layered blade shell, so (u, v) falls out of the construction
parameters: no smart-project step, no overlapping islands, and texel density is chosen
per part. The edge bevel is real geometry (a 4-6 mm band), because a normal map alone
reads as a knife made of paper.
"""
import numpy as np

TWO_PI = 2.0 * np.pi


def rot_axis(axis, angle):
    ax = np.asarray(axis, dtype=float)
    ax = ax / np.linalg.norm(ax)
    x, y, z = ax
    c, s = np.cos(angle), np.sin(angle)
    C = 1.0 - c
    return np.array([
        [c + x * x * C, x * y * C - z * s, x * z * C + y * s],
        [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
        [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


def ellipse(n, rx, ry, phase=0.0):
    a = phase + np.linspace(0, TWO_PI, n, endpoint=False)
    return np.stack([rx * np.cos(a), ry * np.sin(a)], axis=1)


def superellipse(n, rx, ry, power=2.0, phase=0.0):
    """power 2 round, 3.5 boxy, 1.2 diamond - one knob for haft/collar/rivet character."""
    a = phase + np.linspace(0, TWO_PI, n, endpoint=False)
    c, s = np.cos(a), np.sin(a)
    p = power
    return np.stack([rx * np.sign(c) * np.abs(c) ** (2.0 / p),
                     ry * np.sign(s) * np.abs(s) ** (2.0 / p)], axis=1)


def loft(path, prof_fn, uv_box, cap_end=False, cap_start=False, twist=0.0):
    """Sweep a closed profile along a polyline with parallel transport frames.

    path     (K,3) axe-frame stations
    prof_fn  f(t, k) -> (M,2) loop; t is arc fraction 0..1
    returns  verts (V,3), faces (F,3), uv (V,2)
    """
    P = np.asarray(path, dtype=float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    up = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(T[0], up))) > 0.98:
        up = np.array([0.0, 1.0, 0.0])
    n = np.cross(T[0], up)
    frames, verts = [], []
    for k in range(len(P)):
        if k:
            ax = np.cross(T[k - 1], T[k])
            an = np.arctan2(float(np.linalg.norm(ax)), float(np.dot(T[k - 1], T[k])))
            if np.linalg.norm(ax) > 1e-12:
                n = rot_axis(ax, an) @ n
        n = n - np.dot(n, T[k]) * T[k]
        if np.linalg.norm(n) < 1e-9:
            n = np.cross(T[k], up)
        n = n / np.linalg.norm(n)
        frames.append((n, np.cross(T[k], n)))
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    s = s / s[-1]
    uvs, rings = [], []
    for k in range(len(P)):
        nm, bm = frames[k]
        prof = np.asarray(prof_fn(float(s[k]), k), dtype=float)
        if twist:
            a = TWO_PI * twist * float(s[k])
            prof = prof @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
        base = len(verts)
        for (u, v) in prof:
            verts.append(P[k] + u * nm + v * bm)
            uvs.append((u, v))
        rings.append((base, len(prof)))
    faces = []
    for k in range(len(rings) - 1):
        a0, na = rings[k]
        b0, _nb = rings[k + 1]
        if na != _nb:
            raise ValueError('profile point count changed along the loft')
        span = max(float(np.linalg.norm(np.array(verts)[a0:a0 + na] - np.array(verts)[a0]).max()), 1e-9)
        if span < 1e-6:
            continue
        for i in range(na):
            j = (i + 1) % na
            faces.append((a0 + i, a0 + j, b0 + j, b0 + i))
    u0, v0, u1, v1 = uv_box
    uv = np.zeros((len(verts), 2))
    for k, (base, m) in enumerate(rings):
        fr = k / max(1, len(rings) - 1)
        for i in range(m):
            uv[base + i] = (u0 + (u1 - u0) * (i / m), v0 + (v1 - v0) * fr)
    verts = np.array(verts, dtype=float)
    uv = np.array(uv, dtype=float)
    for side, flag, ring, vf in (('start', cap_start, rings[0], v0), ('end', cap_end, rings[-1], v1)):
        if not flag:
            continue
        a0, na = ring
        c = verts[a0:a0 + na].mean(0)
        ci = len(verts)
        verts = np.vstack([verts, c[None, :]])
        uv = np.vstack([uv, [uv[a0][0], vf]])
        for i in range(na):
            j = (i + 1) % na
            faces.append((ci, a0 + i, a0 + j) if side == 'end' else (ci, a0 + j, a0 + i))
    tris = []
    for f in faces:
        if len(f) == 4:
            tris += [(f[0], f[1], f[2]), (f[0], f[2], f[3])]
        else:
            tris.append(tuple(f))
    # per-vertex profile size, normalised: where a section pinches, the metal was
    # ground to a working edge, and that is exactly where it polishes bright.
    sizes = []
    for (base, m) in rings:
        span = float(np.linalg.norm(np.array(verts)[base:base + m] - np.array(verts)[base], axis=1).max())
        sizes.extend([span] * m)
    sizes = np.array(sizes, dtype=float)
    mx = sizes.max() if len(sizes) and sizes.max() > 0 else 1.0
    capsz = np.array([0.0] * (len(verts) - len(sizes)))
    sizes = np.concatenate([sizes, capsz]) if len(capsz) else sizes
    return verts, np.array(tris, dtype=np.int64).reshape(-1, 3), uv, sizes / mx


def triangulate_poly(pts2d):
    """Ear clipping for a simple (possibly non-convex) polygon. Returns index triples.

    Needed because an axe outline is a crescent: a centroid fan would flip triangles
    across the waist of the blade, which is what made the first blade read as a leaf.
    """
    P = np.asarray(pts2d, dtype=float)
    n = len(P)
    if n < 3:
        return []
    area = 0.0
    for i in range(n):
        j = (i + 1) % n
        area += P[i, 0] * P[j, 1] - P[j, 0] * P[i, 1]
    idx = list(range(n))
    if area > 0:                      # want clockwise for the sign test below
        idx = idx[::-1]

    def cross(a, b, c):
        return ((P[b, 0] - P[a, 0]) * (P[c, 1] - P[a, 1]) -
                (P[b, 1] - P[a, 1]) * (P[c, 0] - P[a, 0]))

    def inside(p, a, b, c):
        d1 = cross(a, b, p); d2 = cross(b, c, p); d3 = cross(c, a, p)
        has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
        has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
        return not (has_neg and has_pos)

    tris, guard = [], 0
    while len(idx) > 3 and guard < 4 * n + 40:
        guard += 1
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cross(a, b, c) >= 0:
                continue
            if any(inside(p, a, b, c) for p in idx if p not in (a, b, c)):
                continue
            tris.append((a, b, c))
            idx.pop(k)
            break
        else:
            tris.append(tuple(idx[:3]))
            idx.pop(1)
    if len(idx) == 3:
        tris.append(tuple(idx))
    if area > 0:
        tris = [(t[0], t[2], t[1]) for t in tris]
    return tris


def blade_solid(outline, half_thick, uv_box, dome=0.16):
    """Blade as silhouette polygon + a real edge band.

    Front and back faces are ear-clip filled at y = -/+h(s), joined by a rim band whose
    width is the local thickness - so the poll is an 11 mm wall, the cutting edge a
    5 mm bevel, and the outline stays exactly the shape I drew (an earlier nested-loop
    version shrank toward the centroid and turned the crescent into a leaf).
    """
    O = np.asarray(outline, dtype=float)
    H = np.maximum(np.asarray(half_thick, dtype=float), 0.0008)
    N = len(O)
    xs = np.array([blend(h, 0.0022, 0.010) for h in H])      # thick places get a face dome
    front, back = [], []
    for i in range(N):
        front.append((O[i, 0], -H[i] * (1.0 - dome * xs[i]), O[i, 1]))
        back.append((O[i, 0], +H[i], O[i, 1]))
    verts = np.array(front + back, dtype=float)
    tris2d = triangulate_poly(O)
    faces = []
    for (a, b, c) in tris2d:
        faces.append((a, c, b))                              # front, -Y normal
        faces.append((N + a, N + b, N + c))                  # back, +Y normal
    for i in range(N):
        j = (i + 1) % N
        faces.append((i, j, N + j, N + i))                   # rim / bevel band
    u0, v0, u1, v1 = uv_box
    xa, za = O[:, 0].min(), O[:, 1].min()
    w = max(1e-6, O[:, 0].max() - xa)
    hgt = max(1e-6, O[:, 1].max() - za)
    uv = np.zeros((len(verts), 2))
    for i in range(N):
        fx = (O[i, 0] - xa) / w
        fz = (O[i, 1] - za) / hgt
        uv[i] = (u0 + (u1 - u0) * 0.47 * fx, v0 + (v1 - v0) * (0.03 + 0.94 * fz))
        uv[N + i] = (u0 + (u1 - u0) * (0.53 + 0.47 * fx), v0 + (v1 - v0) * (0.03 + 0.94 * fz))
    tris = []
    for f in faces:
        if len(set(int(x) for x in f)) < 3:
            continue
        if len(f) == 4:
            tris += [(f[0], f[1], f[2]), (f[0], f[2], f[3])]
        else:
            tris.append(tuple(f))
    wear = np.zeros(len(verts))
    for i in range(N):
        w = float(np.clip((0.0126 - H[i]) / 0.0098, 0.0, 1.0))
        wear[i] = w
        wear[N + i] = w
    return verts, np.array(tris, dtype=np.int64).reshape(-1, 3), uv, wear


def resample_closed(pts, n):
    """Arc-length resample of a closed 2D polyline to exactly n points."""
    p = np.asarray(pts, dtype=float)
    q = np.vstack([p, p[:1]])
    seg = np.linalg.norm(np.diff(q, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])], axis=1)


def blend(x, a, b):
    """Smoothstep 0..1 as x goes a..b."""
    t = np.clip((np.asarray(x, dtype=float) - a) / max(1e-9, (b - a)), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Parts:
    def __init__(self):
        self.wear = []
        self.v = []
        self.f = []
        self.uv = []
        self.mat = []
        self.tags = []
        self.n = 0

    def add(self, verts, faces, uv, mat, tag, wear=None):
        off = self.n
        self.v.append(verts)
        self.f.append(faces + off)
        self.uv.append(uv)
        self.mat.extend([mat] * len(verts))
        self.tags.extend([tag] * len(verts))
        w = np.zeros(len(verts)) if wear is None else np.asarray(wear, dtype=float)
        self.wear.extend(w.tolist())
        self.n += len(verts)

    def merge(self):
        return (np.vstack(self.v), np.vstack(self.f), np.vstack(self.uv),
                np.array(self.mat, dtype=np.int64), self.tags, np.array(self.wear, dtype=float))

    def bounds(self):
        v = np.vstack(self.v)
        return v.min(0), v.max(0)
