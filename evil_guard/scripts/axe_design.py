"""The poleaxe design: dimensions, outlines and UV atlas.

Numbers are set against the reference photo scaled to this model (1.897 m): 1.91 m
overall, blade 0.215 m reach, a 0.82 m spike above the fist, chisel ferrule landing
about a centimetre off the floor when he stands at ease.
"""
import numpy as np

from axe_geom import Parts, blade_solid, blend, ellipse, loft, superellipse

MAT_STEEL, MAT_IRON, MAT_WOOD = 0, 1, 2

# ---- UV atlas (2048), non-overlapping islands chosen per part ---------------------
UV = {
    'haft':    (0.000, 0.520, 0.115, 1.000),
    'wedge':   (0.120, 0.950, 0.162, 1.000),
    'blade':   (0.000, 0.250, 0.300, 0.515),
    'spike':   (0.305, 0.300, 0.402, 0.515),
    'beak':    (0.305, 0.520, 0.420, 0.700),
    'socket':  (0.425, 0.520, 0.620, 0.760),
    'ferrule': (0.000, 0.020, 0.160, 0.245),
    'langet':  (0.170, 0.020, 0.330, 0.245),
    'rivet':   (0.340, 0.020, 0.620, 0.245),
}

# The haft was shortened 80 mm below the fist: measured on the shipped clips, the butt
# dipped 13 mm (Walk) and 75 mm (Slash) through the floor, and a weapon that punches the
# ground in a swing is unreadable. It now clears every frame of every clip.
Z_BUTT_TIP, Z_BUTT_TOP = -1.025, -0.855
Z_SHAFT_BOT, Z_SHAFT_TOP = -0.982, 0.616
Z_BLADE_LO, Z_BLADE_HI = 0.300, 0.660
Z_SPIKE_TIP = 0.850


def shaft_radius(t):
    """t = 0 at the butt, 1 at the head. Hand-drawn: swell under the socket."""
    r = 0.0150 + 0.0042 * blend(t, 0.0, 0.55) + 0.0020 * blend(t, 0.55, 1.0)
    return r


def build():
    P = Parts()

    # ---------------- haft: hickory, faint oval, forged wobble ----------------
    zs = np.linspace(Z_SHAFT_BOT, Z_SHAFT_TOP, 46)
    path = np.stack([np.sin(zs * 6.1) * 0.0035, np.cos(zs * 4.7) * 0.0030, zs], axis=1)

    def prof_haft(t, k):
        r = shaft_radius(t)
        w = 1.0 + 0.011 * np.sin(6.2 * zs[k] + 1.1) + 0.006 * np.sin(19.0 * zs[k])
        return ellipse(22, r * w, r * w * 0.93)

    v, f, uv, _sz = loft(path, prof_haft, UV['haft'])
    # polished where the palm and the next hand ride, duller elsewhere
    zz = v[:, 2]
    wear = 0.30 * np.exp(-((zz - (-0.30)) / 0.22) ** 2) + 0.14 * np.exp(-((zz - 0.10) / 0.10) ** 2)
    P.add(v, f, uv, MAT_WOOD, 'haft', wear=wear)

    # ---------------- ferrule: banded, chisel-tipped --------------------------
    fz = np.array([Z_BUTT_TIP, -1.088, -1.062, -1.045, -1.030, -1.010, -0.985, -0.968, -0.952, Z_BUTT_TOP])
    fr = np.array([0.0035, 0.0090, 0.0188, 0.0204, 0.0182, 0.0186, 0.0206, 0.0188, 0.0196, 0.0176])
    fp = np.stack([np.zeros(len(fz)), np.zeros(len(fz)), fz], axis=1)
    v, f, uv, sz = loft(fp, lambda t, k: ellipse(20, fr[k], fr[k] * 0.95),
                        UV['ferrule'], cap_start=True, cap_end=True)
    P.add(v, f, uv, MAT_IRON, 'ferrule', wear=0.55 * (1.0 - sz) + 0.10)

    # ---------------- socket: oval sleeve with two collars --------------------
    sz = np.linspace(0.272, 0.620, 16)
    sr = 0.0288 + 0.0052 * np.exp(-((sz - 0.300) / 0.022) ** 2) + 0.0044 * np.exp(-((sz - 0.588) / 0.024) ** 2)
    sp = np.stack([np.zeros(len(sz)), np.zeros(len(sz)), sz], axis=1)
    v, f, uv, sz = loft(sp, lambda t, k: superellipse(20, sr[k], sr[k] * 0.86, 2.4),
                        UV['socket'], cap_start=True, cap_end=True)
    P.add(v, f, uv, MAT_STEEL, 'socket', wear=0.30 * (1.0 - sz))

    # ---------------- top spike: four-sided, with a shoulder collar ----------
    kz = np.linspace(0.585, Z_SPIKE_TIP, 16)
    kk = blend(kz, 0.585, Z_SPIKE_TIP)
    kr = 0.0265 * (1.0 - kk) ** 0.85 + 0.0012
    collar = np.array([0.570, 0.585, 0.600, 0.615])
    cr = np.array([0.0300, 0.0345, 0.0345, 0.0295])
    cp = np.stack([np.zeros(4), np.zeros(4), collar], axis=1)
    v1, f1, u1, s1 = loft(cp, lambda t, k: superellipse(16, cr[k], cr[k] * 0.92, 3.2),
                          UV['spike'], cap_start=True)
    kp = np.stack([np.zeros(len(kz)), np.zeros(len(kz)), kz], axis=1)
    v2, f2, u2, s2 = loft(kp, lambda t, k: superellipse(14, kr[k], kr[k] * 0.72, 1.55),
                          UV['spike'], cap_end=True)
    P.add(np.vstack([v1, v2]), np.vstack([f1, f2 + len(v1)]), np.vstack([u1, u2]), MAT_STEEL, 'spike',
          wear=np.concatenate([0.22 * (1 - s1), 0.85 * (1 - s2) ** 1.5]))

    # ---------------- blade: crescent, thick poll, ground edge ---------------
    # A poleaxe blade reads because of two corners: the point at the top front and the
    # beard at the bottom, with a concave waist curving back to the poll between them.
    # The previous attempt rounded both off and rendered as a leaf / shield.
    outline = [
        (-0.045, 0.580, 0.0126), (0.010, 0.612, 0.0112), (0.075, 0.638, 0.0098),
        (0.135, 0.655, 0.0082), (0.185, 0.662, 0.0062), (0.216, 0.645, 0.0042),
        # the two inset points are chips knocked out of the cutting edge: real silhouette
        # geometry, because a normal-map nick on an otherwise perfect outline is what gives
        # a weapon away as CG
        (0.228, 0.600, 0.0028), (0.219, 0.576, 0.0025), (0.222, 0.548, 0.0024), (0.200, 0.495, 0.0024),
        (0.163, 0.445, 0.0025), (0.148, 0.419, 0.0026), (0.118, 0.402, 0.0028), (0.070, 0.367, 0.0034),
        (0.028, 0.345, 0.0046), (-0.014, 0.362, 0.0070), (-0.040, 0.400, 0.0100),
        (-0.056, 0.452, 0.0128), (-0.058, 0.510, 0.0134), (-0.054, 0.552, 0.0132),
    ]
    ol = np.array([[o[0], o[1]] for o in outline])
    hh = np.array([o[2] for o in outline])
    v, f, uv, wear = blade_solid(ol, hh, UV['blade'], dome=0.16)
    P.add(v, f, uv, MAT_STEEL, 'blade', wear=wear)

    # ---------------- beak: broad back fluke, straight, chisel point ---------
    bp = np.array([[-0.040, 0.0, 0.585], [-0.098, 0.0, 0.606], [-0.152, 0.0, 0.611],
                   [-0.198, 0.0, 0.596], [-0.228, 0.0, 0.566]])
    tb = np.linspace(0, 1, len(bp))
    bw = 0.0145 * (1.0 - tb) + 0.0016            # along Y: thin
    bh = 0.0310 * (1.0 - tb ** 1.6) + 0.0028     # swing plane: broad at the socket
    v, f, uv, sz = loft(bp, lambda t, k: ellipse(14, bw[k], bh[k]), UV['beak'],
                        cap_start=True, cap_end=True)
    P.add(v, f, uv, MAT_STEEL, 'beak', wear=0.80 * (1.0 - sz) ** 1.4 + 0.08)

    # ---------------- langets + rivets ---------------------------------------
    lz = np.linspace(0.300, 0.020, 14)
    lw = 0.0135 * (1.0 - 0.28 * blend(lz, 0.07, 0.02))
    lh = 0.0048
    riv_v, riv_f, riv_uv = [], [], []
    for sgn in (-1, 1):
        lp = np.stack([np.zeros(len(lz)), np.full(len(lz), sgn * 0.0192), lz], axis=1)
        v, f, uv, sz = loft(lp, lambda t, k: superellipse(12, lw[k], lh, 5.5),
                            UV['langet'], cap_end=True, cap_start=True)
        P.add(v, f, uv, MAT_IRON, 'langet', wear=0.20 * (1.0 - sz))
        for zc in (0.245, 0.160, 0.075):
            rz = np.array([sgn * 0.0150, sgn * 0.0232, sgn * 0.0286, sgn * 0.0300])
            rr = np.array([0.0080, 0.0076, 0.0050, 0.0020]) * (1.0 if sgn > 0 else 1.0)
            rp = np.stack([np.zeros(4), rz, np.full(4, zc)], axis=1)
            v, f, uv, sz = loft(rp, lambda t, k: ellipse(12, rr[k], rr[k] * 0.9),
                                UV['rivet'], cap_start=True, cap_end=True)
            P.add(v, f, uv, MAT_IRON, 'rivet', wear=0.45 * (1.0 - sz))
    # two boss rivets through the socket front/back
    for zc in (0.505, 0.372):
        rp = np.stack([np.zeros(4), np.array([-0.030, -0.0335, -0.0355, -0.0360]), np.full(4, zc)], axis=1)
        rr = np.array([0.0072, 0.0070, 0.0046, 0.0018])
        v, f, uv, sz = loft(rp, lambda t, k: ellipse(12, rr[k], rr[k]), UV['rivet'],
                            cap_start=True, cap_end=True)
        P.add(v, f, uv, MAT_IRON, 'rivet', wear=0.45 * (1.0 - sz))

    return P


if __name__ == '__main__':
    P = build()
    v, f, uv, mat, tags, wear = P.merge()
    lo, hi = P.bounds()
    print('verts', len(v), 'tris', len(f), 'mat ids', sorted(set(mat.tolist())))
    print('bounds min', np.round(lo, 3), 'max', np.round(hi, 3))
    print('length along z', round(float(hi[2] - lo[2]), 3), 'm   reach in x', round(float(hi[0] - lo[0]), 3))
    print('uv range', np.round(uv.min(0), 3), np.round(uv.max(0), 3))
    for t in sorted(set(tags)):
        n = sum(1 for x in tags if x == t)
        print(f'   {t:9} {n:6} verts')
    # degenerate / duplicate face check
    uniq = {tuple(sorted(int(x) for x in fc)) for fc in f}
    print('unique tris', len(uniq), 'duplicates', len(f) - len(uniq))
    deg = sum(1 for fc in f if len(set(int(x) for x in fc)) < 3)
    print('degenerate', deg)
