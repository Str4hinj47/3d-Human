"""Does the closed fist actually hold the haft? Measured on the shipped GLB.

Skin the hand and digit vertices with the shipped rig at a chosen frame, build the haft's axis
from the axe primitive, and report how much finger skin falls inside the shaft (that is
clipping) versus how far it sits from the wood (that is a floating grip).
"""
import sys

import numpy as np

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb, accessor
from rig_eval import Rig
from axe_design import build as build_axe, shaft_r_at_z


def skin(rig, t, glb, bc, want):
    """Verts whose dominant influence is in `want`, posed at time t."""
    sk = glb['skins'][0]
    jn = np.array([int(j) for j in sk['joints']])
    names = [glb['nodes'][i].get('name', '') for i in jn]
    P, J, W = [], [], []
    for pr in glb['meshes'][0]['primitives']:
        a = pr['attributes']
        P.append(accessor(glb, bc, a['POSITION']).astype(np.float64))
        J.append(accessor(glb, bc, a['JOINTS_0']).astype(np.int64))
        W.append(accessor(glb, bc, a['WEIGHTS_0']).astype(np.float64))
    P, J, W = np.vstack(P), np.vstack(J), np.vstack(W)
    dom = J[np.arange(len(J)), W.argmax(1)]
    keep = np.isin(dom, want)
    Wm = rig.world('Idle', t) if False else None
    return P[keep], J[keep], W[keep], names, jn, dom[keep]


def pose(Pv, Jv, Wv, Wm, jn):
    """Wm is keyed by node index; skin weights are joint indices into sk.joints."""
    Q = np.zeros((len(Pv), 3))
    for k in range(4):
        idx = Jv[:, k]
        ww = Wv[:, k]
        RR = np.stack([Wm[int(jn[int(i)])][:3, :3] for i in idx])
        TT = np.stack([Wm[int(jn[int(i)])][:3, 3] for i in idx])
        Q += ww[:, None] * (np.einsum('nij,nj->ni', RR, Pv) + TT)
    return Q


if __name__ == '__main__':
    glb = sys.argv[1] if len(sys.argv) > 1 else 'export/evil_guard_axe.glb'
    clip = sys.argv[2] if len(sys.argv) > 2 else 'Idle'
    fr = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    dv, _, _, _, dtags, _ = build_axe().merge()
    tags = np.array([str(t) for t in dtags])
    g, bc, blob = read_glb(glb)
    rig = Rig(g, bc)
    sk = g['skins'][0]
    jn = np.array([int(j) for j in sk['joints']])
    names = [g['nodes'][i].get('name', '') for i in jn]
    j_of = {n: k for k, n in enumerate(names)}
    ib = accessor(g, bc, sk['inverseBindMatrices'])
    ibm = np.stack([ib[k].reshape(4, 4).T for k in range(len(ib))])
    t = float(rig.frame_times(clip)[fr - 1])
    Wm = rig.world(clip, t)
    H = j_of['hand.R']
    M = Wm[H] @ ibm[H]

    P, J, W = [], [], []
    for pr in g['meshes'][0]['primitives']:
        a = pr['attributes']
        P.append(accessor(g, bc, a['POSITION']).astype(np.float64))
        J.append(accessor(g, bc, a['JOINTS_0']).astype(np.int64))
        W.append(accessor(g, bc, a['WEIGHTS_0']).astype(np.float64))
    P, J, W = np.vstack(P), np.vstack(J), np.vstack(W)
    dom = J[np.arange(len(J)), W.argmax(1)]
    digits = [j_of[n] for n in names
              if n.startswith(('thumb_', 'index_', 'middle_', 'ring_', 'pinky_')) and n.endswith('.R')]
    hw = ((J == H).astype(np.float64) * W).sum(1)
    sel = np.isin(dom, digits) | (hw > 0.5)
    fist = pose(P[sel], J[sel], W[sel], Wm, jn)
    dn = np.array([names[d] for d in dom[sel]])

    axe = accessor(g, bc, g['meshes'][1]['primitives'][0]['attributes']['POSITION']).astype(np.float64)
    A = axe @ M[:3, :3].T + M[:3, 3]
    o = A[tags == 'haft'].mean(0)
    a = M[:3, :3] @ np.array([0, 0, 1.0])
    a /= np.linalg.norm(a)
    v = fist - o
    along = v @ a
    perp = v - np.outer(along, a)
    r = np.linalg.norm(perp, axis=1)
    span = np.abs(along) < 0.10
    rr = r[span]
    rad = shaft_r_at_z(0.0)
    print('%s frame %d  shaft radius at the fist %.1f mm' % (clip, fr, rad * 1000))
    print('  fist skin in the grip span: %d verts, min radius %.1f mm, median %.1f mm'
          % (len(rr), rr.min() * 1000, np.median(rr) * 1000))
    print('  skin INSIDE the haft (clipping): %d verts, worst %.1f mm deep'
          % (int((rr < rad).sum()), (rad - rr.min()) * 1000 if rr.min() < rad else 0.0))
    print('  skin farther than 30 mm off the wood (floating): %d verts' % int((rr > 0.030).sum()))
    for b in ('index_02.R', 'middle_02.R', 'ring_02.R', 'pinky_02.R', 'thumb_02.R', 'hand.R'):
        m = dn == b
        if m.any():
            print('    %-12s mean radius off the axis %4.1f mm  along %+.1f cm  (n=%d)'
                  % (b, np.linalg.norm(perp[m], axis=1).mean() * 1000, along[m].mean() * 100, int(m.sum())))
    print('  axe lowest point %.3f m   fist skin y range %.3f..%.3f m'
          % (A[:, 1].min(), fist[:, 1].min(), fist[:, 1].max()))
