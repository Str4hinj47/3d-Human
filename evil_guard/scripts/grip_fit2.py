"""Find the bore of the fist from the skin, instead of assuming it.

grip_probe.json's axis came from a PCA of the metacarpal row, which says where the knuckles
are but not which way a 40 mm haft can pass through the hand without punching through skin.
Pushing that guessed axis vertical is what bent the wrist 127 deg: the arm had to compensate
for a hole the hand does not have.

This measures the hole. Take the hand's own vertices in hand.R space, propose an axis and a
centre, and ask: is there skin all the way around the shaft at about shaft radius, and is
there almost no skin inside it? Twelve angular bins around the candidate axis must all be
filled - a real bore is enclosed, an open palm is not.
"""
import json
import sys

import numpy as np

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb, accessor

SHAFT_R = 0.021          # radius the redesigned haft will have at the fist
BINS = 14
OLD = json.load(open('/home/user/work/export/grip_probe.json'))


def hand_verts(glb, bc, curled=None):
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
    digits = [j_of[b] for b in names if b.startswith(('thumb_', 'index_', 'middle_', 'ring_', 'pinky_'))
              and b.endswith('.R')]
    sel = (dom == hand) | np.isin(dom, digits)
    pts = np.hstack([P[sel], np.ones((int(sel.sum()), 1))]) @ ibm[hand].T
    if curled is not None:                     # measure the CLOSED fist, not the open one
        return curled, int((dom == hand).sum()), int(np.isin(dom, digits).sum())
    return pts[:, :3], int((dom == hand).sum()), int(np.isin(dom, digits).sum())


def dirs():
    """Directions on a band around the current guess, dense enough to trust."""
    base = np.array(OLD['axis_local'], dtype=float)
    base /= np.linalg.norm(base)
    up = np.array([0.0, 1.0, 0.0])
    if abs(np.dot(base, up)) > 0.9:
        up = np.array([1.0, 0.0, 0.0])
    e1 = up - np.dot(up, base) * base
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(base, e1)
    out = []
    for tilt in (0.0, 12, 24, 36, 50, 64):
        n = 1 if tilt == 0 else 6 + tilt // 8
        for k in range(n):
            ph = 2 * np.pi * k / n
            t = np.radians(tilt)
            d = np.cos(t) * base + np.sin(t) * (np.cos(ph) * e1 + np.sin(ph) * e2)
            out.append(d / np.linalg.norm(d))
    return np.array(out)


def score(P, a, c):
    """Negative cost; -1 means rejected (not enclosed)."""
    v = P - c
    along = v @ a
    if np.any(np.abs(along) > 0.062):        # keep the bore inside the hand's length
        pass
    v = v[np.abs(along) < 0.062]
    if len(v) < 40:
        return -1.0, 0.0, 0.0
    perp = v - np.outer(v @ a, a)
    r = np.linalg.norm(perp, axis=1)
    keep = (r > 1e-4) & (r < 0.075)
    r, perp = r[keep], perp[keep]
    if len(r) < 40:
        return -1.0, 0.0, 0.0
    e1 = np.array([1.0, 0, 0]) - np.dot(a, [1.0, 0, 0]) * a
    if np.linalg.norm(e1) < 0.2:
        e1 = np.array([0, 1.0, 0]) - np.dot(a, [0, 1.0, 0]) * a
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(a, e1)
    ang = np.arctan2(perp @ e2, perp @ e1)
    idx = np.floor((ang + np.pi) / (2 * np.pi) * BINS).astype(int) % BINS
    cost = 0.0
    filled = 0
    for b in range(BINS):
        rr = r[idx == b]
        if not len(rr):
            return -1.0, 0.0, 0.0
        rm = float(rr.min())
        filled += 1
        snug = SHAFT_R + 0.004                          # skin resting on the haft
        cost += abs(rm - snug) * 340.0                    # prefer a snug bore, not a loose one
        if rm < SHAFT_R * 0.70:
            cost += (SHAFT_R * 0.70 - rm) * 2600.0        # skin inside the shaft
    return -cost, float(np.median(r[idx == 0])) if filled else 0.0, cost


def sweep(P):
    """Largest shaft radius this fist can still enclose - the number the haft is built to."""
    print('radius sweep on the curled fist (shaft radius -> best cost, enclosed centres)')
    best = None
    for R in (0.009, 0.0105, 0.012, 0.0135, 0.015, 0.0165, 0.018, 0.0195, 0.021):
        globals()['SHAFT_R'] = R
        cs = np.array([[x, y, z] for x in np.linspace(-0.05, 0.04, 8)
                       for y in np.linspace(0.004, 0.052, 7) for z in np.linspace(-0.05, 0.04, 8)])
        res = []
        for a in dirs():
            if abs(float(np.dot(a, FINGER_DIR))) > 0.42:
                continue
            for c in cs:
                sc, _, cost = score(P, a, c)
                if sc < -0.5:
                    continue
                res.append((cost, a.copy(), c.copy()))
        res.sort(key=lambda t: t[0])
        print('  r %5.1f mm  enclosed %6d  best cost %s' % (R * 1000, len(res),
              ('%.2f' % res[0][0]) if res else 'none'))
        if res:
            best = (R, res[0][1], res[0][2])
    return best


FINGER_DIR = np.array([0.158, 0.977, 0.141])
FINGER_DIR = FINGER_DIR / np.linalg.norm(FINGER_DIR)


if __name__ == '__main__':
    glb, bc, blob = read_glb('/home/user/work/export/evil_guard_final.glb')
    CURLED = '--curled' in sys.argv
    SWEEP = '--sweep' in sys.argv
    P, n_hand, n_dig = (json.load(open('/home/user/work/export/grip_curl.json'))['curled_pts'], 0, 0) \
        if CURLED else hand_verts(glb, bc)
    P = np.array(P, dtype=float)
    print('mode:', 'CLOSED fist (curled)' if CURLED else 'open hand as shipped')
    print(f'fist skin: {len(P)} verts ({n_hand} on hand.R, {n_dig} on digits) in hand.R space')
    print('  bounds', np.round(P.min(0), 3).tolist(), np.round(P.max(0), 3).tolist())
    # a fist bore sits in the palm, not in the wrist: hand local +Y runs to the knuckles
    if SWEEP:
        b = sweep(P)
        if b:
            R, a, c = b
            out = {'grip_local': [round(float(v), 5) for v in c], 'axis_local': [round(float(v), 5) for v in a],
                   'shaft_r': round(float(R), 4), 'shaft_d_mm': round(float(R) * 2000, 1),
                   'note': 'largest bore the curled fist encloses; grip_curl.py produced the pose',
                   'source': 'curled'}
            json.dump(out, open('/home/user/work/export/grip_bore.json', 'w'), indent=1)
            print('wrote export/grip_bore.json: shaft d = %.1f mm, axis %s, centre %s'
                  % (R * 2000, np.round(a, 3).tolist(), np.round(c, 3).tolist()))
        sys.exit(0)
    cs = []
    for x in np.linspace(-0.05, 0.04, 8):
        for y in np.linspace(0.004, 0.052, 7):
            for z in np.linspace(-0.05, 0.04, 8):
                cs.append([x, y, z])
    cs = np.array(cs)
    FINGER = np.array([0.158, 0.977, 0.141]); FINGER /= np.linalg.norm(FINGER)
    D = dirs()
    print(f'searching {len(D)} axes x {len(cs)} centres')
    best = []
    for a in D:
        if abs(float(np.dot(a, FINGER))) > 0.42:      # a bore is across the fingers, not along them
            continue
        for c in cs:
            s, med, cost = score(P, a, c)
            if s < -0.5:                     # -1.0 = rejected: not enclosed all the way round
                continue
            best.append((cost, a.copy(), c.copy(), med))
    best.sort(key=lambda t: t[0])
    print(f'enclosed candidates: {len(best)}')
    old_a = np.array(OLD['axis_local']); old_a /= np.linalg.norm(old_a)
    old_c = np.array(OLD['grip_local'])
    so, _, co = score(P, old_a, old_c)
    print('CURRENT grip_probe axis: enclosed=%s  cost %.1f' % (so > -0.5, co if so > -0.5 else float('nan')))
    shown = []
    for cost, a, c, med in best:
        if any(np.linalg.norm(a - s) < 0.12 for s in shown):
            continue
        shown.append(a)
        print('  cost %6.1f  axis %s  centre %s' % (cost, np.round(a, 3).tolist(), np.round(c, 3).tolist()))
        if len(shown) >= 6:
            break
    if best:
        cost, a, c, _ = best[0]
        v = P - c
        along = v @ a
        perp = v - np.outer(along, a)
        keep = np.abs(along) < 0.062
        r = np.linalg.norm(perp[keep], axis=1)
        e1 = np.array([1.0, 0, 0]) - np.dot(a, [1.0, 0, 0]) * a
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(a, e1)
        ang = np.arctan2(perp[keep] @ e2, perp[keep] @ e1)
        idx = np.floor((ang + np.pi) / (2 * np.pi) * BINS).astype(int) % BINS
        print('  bore proof, min skin radius per 25.7 deg sector (mm), shaft r = %.0f mm:' % (SHAFT_R * 1000))
        print('   ', [round(float(r[idx == b].min()) * 1000, 1) if (idx == b).any() else None
                      for b in range(BINS)])
        print('    verts strictly inside the haft cylinder: %d of %d in the grip span' %
              (int((r < SHAFT_R).sum()), len(r)))
        out = {'grip_local': [round(float(v), 5) for v in c], 'axis_local': [round(float(v), 5) for v in a],
               'bore_cost': round(float(cost), 2), 'shaft_r': SHAFT_R,
               'note': 'bore measured from the fist skin; see grip_fit2.py',
               'n_skin': int(len(P))}
        tag = 'grip_probe_v2_curled.json' if CURLED else 'grip_probe_v2.json'
        json.dump(out, open('/home/user/work/export/' + tag, 'w'), indent=1)
        print('wrote export/' + tag)
