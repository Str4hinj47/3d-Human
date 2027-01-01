"""Coordinate-descent refinement of the carry pose: shaft vertical, fist out at the
side, elbow inside anatomical range, and the pose stable through Idle.

Widened bounds and a much harder weight on shaft verticality than the first pass,
because the axe butt has to land near the foot - every degree of lean costs
centimetres at the ground over a 1.85 m shaft.
"""
import json
import sys

import numpy as np

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb
from carry_pose import TARGET_DIR, TARGET_XZ, TARGET_Y, offsets
from carry_search import Chain, quick

BONES = ['upper_arm.R', 'forearm.R', 'hand.R', 'shoulder.R']
VEC = 12


def unpack(v):
    p = {}
    for k, b in enumerate(BONES):
        e = [float(v[3 * k]), float(v[3 * k + 1]), float(v[3 * k + 2])]
        if any(abs(x) > 0.4 for x in e):
            p[b] = e
    return p


def measure(ch, v, clips=('Idle',)):
    off = offsets(ch, unpack(v))
    out = {}
    for c in clips:
        out[c] = quick(ch, c, off, nf=8)
    return out


def cost(ch, v):
    m = measure(ch, v)
    q = m['Idle']
    g = q['grip']
    c = q['align'] * 4.0
    c += abs(g[0] - TARGET_XZ[0]) * 900
    c += abs(g[2] - TARGET_XZ[1]) * 500
    c += abs(g[1] - TARGET_Y) * 120
    if not 55.0 <= q['elbow'] <= 130.0:
        c += min(abs(q['elbow'] - 55), abs(q['elbow'] - 130)) * 6.0
    c += abs(q['swing'] - 3.0) * 1.5
    c += float(np.abs(v).sum()) * 0.010          # prefer the smallest bend that works
    return c


if __name__ == '__main__':
    glb, bc, blob = read_glb('/home/user/work/export/evil_guard_final.glb')
    ch = Chain(glb, bc)
    seeds = []
    for row in json.load(open('/home/user/work/export/carry_candidates.json'))[:12]:
        p = row[1]
        v = np.zeros(VEC)
        for k, b in enumerate(BONES):
            if b in p:
                v[3 * k:3 * k + 3] = p[b]
        seeds.append(v)
    seeds.insert(0, np.zeros(VEC))
    rng = np.random.default_rng(11)
    best = None
    for si, seed in enumerate(seeds):
        v = seed.copy()
        f = cost(ch, v)
        step = 24.0
        while step > 1.4:
            order = list(range(VEC))
            rng.shuffle(order)
            improved = False
            for i in order:
                for s in (step, -step, 2 * step, -2 * step):
                    w = v.copy(); w[i] += s
                    w[i] = float(np.clip(w[i], -130, 130))
                    fw = cost(ch, w)
                    if fw < f - 1e-6:
                        v, f, improved = w, fw, True
            if not improved:
                step *= 0.5
        for _ in range(1200):                       # polish with paired random moves
            w = v + rng.normal(0, 6, VEC)
            w = np.clip(w, -130, 130)
            fw = cost(ch, w)
            if fw < f:
                v, f = w, fw
        q = measure(ch, v)['Idle']
        print('seed %2d cost %6.1f align %5.1f grip %s elbow %.0f swing %.1f' % (
            si, f, q['align'], np.round(q['grip'], 3).tolist(), q['elbow'], q['swing']))
        if best is None or f < best[0]:
            best = (f, v.copy(), q)
    f, v, q = best
    params = unpack(v)
    print('\nBEST cost %.1f' % f)
    for b in BONES:
        if b in params:
            print('   %-12s %s' % (b, [round(x, 1) for x in params[b]]))
    print('   grip', np.round(q['grip'], 3).tolist(), 'axis', np.round(q['axis'], 3).tolist(),
          'align %.1f' % q['align'], 'elbow %.0f' % q['elbow'])
    json.dump({'cost': f, 'params': params,
               'idle': {k: (val.tolist() if isinstance(val, np.ndarray) else val) for k, val in q.items()}},
              open('/home/user/work/export/carry_best.json', 'w'), indent=1)
    print('wrote export/carry_best.json')
