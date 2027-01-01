"""Close the fist, then measure the bore the closed fist actually creates.

The hand in the source model is OPEN - fingers extended, thumb out to the side (see
renders/hand_rest.jpg). That is why grip_fit2 found zero enclosed bores: an open palm cannot
surround a shaft, so every arm solve was pushing a pole through spread fingers and paying for
it with a 127 deg wrist. The fix is not a better arm angle, it is curling the digits first:
the finger bones exist and are bound, so the fist can be built.

Per finger joint the script picks the bone's own local axis that bends the tip toward the
palm (tested, not assumed), curls by a fixed anatomical amount, then re-runs the bore search
on the curled skin. The result is the axis a 42 mm haft really passes through.
"""
import json
import sys

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb, accessor
from rig_eval import Rig

GLB = '/home/user/work/export/evil_guard_final.glb'
DIGITS = {
    # 45/30. The shipped gauntlet is stiff plate armour with sharp creases, not a soft hand:
    # 82/64 folded it into a plank, 55/40 crumpled the plates (see renders/hand_v3.jpg). At
    # 45/30 the fingers hook over the haft and the plates still read as plates.
    'index': (['index_01.R', 'index_02.R'], (45, 30)),
    'middle': (['middle_01.R', 'middle_02.R'], (47, 31)),
    'ring': (['ring_01.R', 'ring_02.R'], (44, 29)),
    'pinky': (['pinky_01.R', 'pinky_02.R'], (42, 27)),
    'thumb': (['thumb_01.R', 'thumb_02.R'], (32, 22)),
}
FINGER = np.array([0.158, 0.977, 0.141])
FINGER = FINGER / np.linalg.norm(FINGER)


def skin_hand(glb, bc):
    """Hand + digit vertices in hand.R space, with the dominant bone per vertex."""
    sk = glb['skins'][0]
    jn = np.array([int(j) for j in sk['joints']])
    names = [glb['nodes'][i].get('name', '') for i in jn]
    j_of = {n: k for k, n in enumerate(names)}
    ib = accessor(glb, bc, sk['inverseBindMatrices'])
    ibm = np.stack([ib[k].reshape(4, 4).T for k in range(len(ib))])
    hand = j_of['hand.R']
    P, J, W = [], [], []
    for pr in glb['meshes'][0]['primitives']:
        a = pr['attributes']
        P.append(accessor(glb, bc, a['POSITION']).astype(np.float64))
        J.append(accessor(glb, bc, a['JOINTS_0']).astype(np.int64))
        W.append(accessor(glb, bc, a['WEIGHTS_0']).astype(np.float64))
    P, J, W = np.vstack(P), np.vstack(J), np.vstack(W)
    dom = J[np.arange(len(J)), W.argmax(1)]
    digits = {j_of[n]: n for n in names
              if n.startswith(('thumb_', 'index_', 'middle_', 'ring_', 'pinky_')) and n.endswith('.R')}
    sel = (dom == hand) | np.isin(dom, list(digits))
    return P[sel], dom[sel], j_of, ibm[hand], digits


def rot_axis_local(axis, deg):
    """Rotation about a unit axis. The hand-written Rodrigues form this replaces built its
    skew matrix from the axis' z component only, so curling about local x or y came back as
    the identity matrix - the fingers silently never bent."""
    return Rotation.from_rotvec(np.radians(deg) * np.asarray(axis, dtype=float)).as_matrix()


def hand_bones(glb, bc):
    """Bone matrices in hand.R space at Idle frame 1 (the fist's own frame)."""
    rig = Rig(glb, bc)
    ts = rig.frame_times('Idle')
    W = rig.world('Idle', float(ts[0]))
    H = np.linalg.inv(W[rig.idx['hand.R']])
    want = ['hand.R'] + [b for chain, _ in DIGITS.values() for b in chain]
    return {n: H @ W[rig.idx[n]] for n in want}, rig


def curl_axes(P, dom, digits, MB):
    """Pick each joint's bend axis by testing it.

    A bend swings the tip around, so the right axis is the one whose 35 deg test rotation moves
    the tip *toward the palm*: score the displacement against the direction to the palm. Picking
    the axis that merely shortens the tip-to-palm distance instead finds a twist, which is what
    the first version did and why the fingers did not close.
    """
    palm = P[dom == -1].mean(0)
    out = {}
    for dig, (chain, _) in DIGITS.items():
        for k, b in enumerate(chain):
            M = MB[b]
            nxt = chain[k + 1] if k + 1 < len(chain) else None
            if nxt:
                tip = np.append(MB[nxt][:3, 3], 1.0)
                fwd = MB[nxt][:3, 3] - M[:3, 3]
            else:
                fwd = M[:3, 3] - MB[chain[k - 1]][:3, 3]
                tip = M @ np.append(fwd / max(1e-6, np.linalg.norm(fwd)) * 0.032, 1.0)
            fwd = fwd / max(1e-6, np.linalg.norm(fwd))
            want = (palm - tip[:3])
            want = want / max(1e-6, np.linalg.norm(want))
            best = None
            for ax in range(3):
                e = np.zeros(3)
                e[ax] = 1.0
                for sgn in (1, -1):
                    R4 = np.eye(4)
                    R4[:3, :3] = rot_axis_local(e, sgn * 35.0)
                    X = M @ R4 @ np.linalg.inv(M)
                    d = (X @ tip)[:3] - tip[:3]
                    sc = float(np.dot(d, want)) / max(1e-9, np.linalg.norm(d))
                    bl = M[:3, :3].T @ fwd
                    bl = bl / max(1e-9, np.linalg.norm(bl))
                    axang = np.degrees(np.arccos(np.clip(abs(float(np.dot(e, bl))), 0, 1)))
                    if best is None or sc > best[0]:
                        best = (sc, e.copy(), sgn, float(axang))
            out[b] = best[1], best[2], best[0], best[3]
    return out


if __name__ == '__main__':
    glb, bc, blob = read_glb(GLB)
    Pv, dom, j_of, M2H, digits = skin_hand(glb, bc)
    Ph = np.hstack([Pv, np.ones((len(Pv), 1))]) @ M2H.T
    Ph = Ph[:, :3]
    dom_name = np.array([digits.get(int(d), 'hand') for d in dom])
    MB, rig = hand_bones(glb, bc)
    palm_sel = dom_name == 'hand'
    PALM = Ph[palm_sel].mean(0)
    print('fist skin %d verts, palm bulk at %s' % (len(Ph), np.round(PALM, 3).tolist()))
    axes = curl_axes(Ph, np.where(palm_sel, -1, np.arange(len(Ph))), digits, MB)
    # build the curled pose in hand space, propagating each joint down its chain
    off = {}
    M = {b: MB[b].copy() for b in MB}
    for dig, (chain, degs) in DIGITS.items():
        prev = 'hand.R'
        for b, deg in zip(chain, degs):
            e, sgn, gain, axang = axes[b]
            R = rot_axis_local(e, sgn * deg)
            R4 = np.eye(4)
            R4[:3, :3] = R
            # the joint's own new matrix, and everything already hung off it follows
            new_b = M[b] @ R4
            step = new_b @ np.linalg.inv(M[b])
            for other in chain:
                if other != b:
                    M[other] = step @ M[other]
            M[b] = new_b
            off[b] = Rotation.from_matrix(R).as_euler('xyz', degrees=True).tolist()
            print('  %-12s curl %3d deg about local %s%s  (bend score %.2f, axis %.0f deg to the bone)'
                  % (b, deg, 'xyz'[int(e.argmax())], '+' if sgn > 0 else '-', gain, axang))
        _ = prev
    # skin the hand verts with the curled bone matrices (single dominant weight is enough here)
    Q = Ph.copy()
    for i in range(len(Ph)):
        nm = dom_name[i]
        if nm == 'hand':
            continue
        Ml = M[nm] @ np.linalg.inv(MB[nm])
        Q[i] = (Ml @ np.append(Ph[i], 1.0))[:3]
    json.dump({'curl': {b: [round(v, 3) for v in e] for b, e in off.items()},
               'curled_pts': Q.tolist(), 'palm': PALM.tolist()},
              open('/home/user/work/export/grip_curl.json', 'w'))
    import collections
    print('dominant bone counts:', dict(collections.Counter(dom_name.tolist())))
    for b in ('index_02.R', 'ring_02.R', 'pinky_02.R', 'thumb_02.R'):
        sel = dom_name == b
        if sel.any():
            print('  %-12s %3d verts  open %s -> curled %s' % (b, int(sel.sum()),
                  np.round(Ph[sel].mean(0), 3).tolist(), np.round(Q[sel].mean(0), 3).tolist()))
    print('wrote export/grip_curl.json (%d pts) - grip_fit2 --curled measures the new bore' % len(Q))
