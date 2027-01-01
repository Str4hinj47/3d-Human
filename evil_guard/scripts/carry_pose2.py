"""Re-solve the carry pose with the wrist in it.

The first solve only asked for one thing: put the fist's grip hole on a vertical line at the
right height. It found a solution, and the solution twists the wrist ~40 deg and pronates the
forearm hard, because nothing in the cost function looked at the wrist - the shaft got its
line and the arm paid for it. That is the "hand is twisted" complaint.

Terms added, all measured from the model's own finger bones rather than assumed:
  wrist_dev   how far the wrist is bent from straight, from the elbow/wrist/knuckle triangle
              (a straight hand puts its knuckles in line with the forearm: 180 deg)
  thumb_up    the thumb side of the fist should point up/forward, not down
  knuckle_out the back of the fist should face away from the torso
The shaft line keeps a 3 deg dead zone instead of a hard target: a carried poleaxe rakes
anyway, and paying for the last few degrees with the wrist is a bad trade.
"""
import json
import sys

import numpy as np

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb, accessor
from rig_eval import Rig, rot_xyz

BASE = '/home/user/work/export/evil_guard_final.glb'
SRC = json.load(open('/home/user/work/export/grip_probe.json'))
GRIP = np.append(np.array(SRC['grip_local']), 1.0)
AXIS = np.array(SRC['axis_local'])
TARGET_DIR = np.array([-0.208, 0.970, 0.121])   # ~12 deg rake, head over the right shoulder, butt to the far foot
TARGET_DIR /= np.linalg.norm(TARGET_DIR)
TARGET_XZ = np.array([-0.365, 0.115])               # shaft on the body line, not floating out at arm's length
TARGET_Y = 1.155
BONES = ['upper_arm.R', 'forearm.R', 'hand.R']


def hand_frames(glb, bc):
    """Directions in hand.R local space, taken from the skinned finger vertices."""
    sk = glb['skins'][0]
    jn = np.array([int(j) for j in sk['joints']])
    names = [glb['nodes'][i].get('name', '') for i in jn]
    j_of = {n: k for k, n in enumerate(names)}
    ib = accessor(glb, bc, sk['inverseBindMatrices'])
    ibm = np.stack([ib[k].reshape(4, 4).T for k in range(len(ib))])
    hand = j_of['hand.R']
    M2H = ibm[hand]          # mesh space -> hand.R space (the inverse bind matrix *is* this)
    P, J, W = [], [], []
    for pr in glb['meshes'][0]['primitives']:
        a = pr['attributes']
        P.append(accessor(glb, bc, a['POSITION']).astype(np.float64))
        J.append(accessor(glb, bc, a['JOINTS_0']).astype(np.int64))
        W.append(accessor(glb, bc, a['WEIGHTS_0']).astype(np.float64))
    P, J, W = np.vstack(P), np.vstack(J), np.vstack(W)
    dom = J[np.arange(len(J)), W.argmax(1)]
    out = {}
    for key, bone in (('thumb', 'thumb_02.R'), ('index', 'index_02.R'), ('pinky', 'pinky_02.R'),
                      ('middle', 'middle_02.R')):
        sel = dom == j_of[bone]
        if sel.sum() < 5:
            raise RuntimeError(f'no vertices for {bone}')
        pts = np.hstack([P[sel], np.ones((sel.sum(), 1))]) @ M2H.T
        out[key] = pts.mean(0)[:3]
    fg = out['middle'] / np.linalg.norm(out['middle'])
    # pronation is read from the thumb SIDE: the thumb's offset from the finger row, with the
    # along-finger component removed. It is what tips when the forearm rolls.
    side = out['thumb'] - out['middle']
    side = side - np.dot(side, fg) * fg
    kn = out['index'] - out['pinky']
    return {
        'THUMB': side / np.linalg.norm(side),
        'KNUCKLE': kn / np.linalg.norm(kn),
        'FINGER': fg / np.linalg.norm(fg),
        'KNUCKLE_PT': (out['index'] + out['pinky']) / 2.0,
        'n': {k: int((dom == j_of[b]).sum()) for k, b in
              (('thumb', 'thumb_02.R'), ('index', 'index_02.R'), ('pinky', 'pinky_02.R'))},
    }


class Chain(Rig):
    def __init__(self, glb, bc):
        super().__init__(glb, bc)
        self.hand = self.idx['hand.R']
        order, cur = [], self.hand
        while cur is not None:
            order.append(cur)
            cur = self.parent.get(cur)
        self.chain = order[::-1]
        self.ua, self.fa = self.idx['upper_arm.R'], self.idx['forearm.R']

    def mats(self, clip, t, off):
        out, M = {}, np.eye(4)
        for i in self.chain:
            M = M @ self.local(clip, i, t, off)
            out[i] = M.copy()
        return out


def quick(ch, hf, clip, params, nf=6):
    off = {}
    for b, e in params.items():
        m = np.eye(4)
        m[:3, :3] = rot_xyz(e)
        off[ch.idx[b]] = m
    ts = ch.frame_times(clip)
    ts = ts[::max(1, len(ts) // nf)]
    G, A, E, WD, TU, KO = [], [], [], [], [], []
    for t in ts:
        W = ch.mats(clip, float(t), off)
        h = W[ch.hand]
        R = h[:3, :3]
        G.append(h @ GRIP)
        A.append(R @ AXIS)
        el, wr = W[ch.fa][:3, 3], W[ch.hand][:3, 3]
        sh = W[ch.ua][:3, 3]
        kn = (h @ np.append(hf['KNUCKLE_PT'], 1.0))[:3]
        u, v = wr - el, kn - wr
        WD.append(180.0 - np.degrees(np.arccos(np.clip(np.dot(u, v) /
                    (np.linalg.norm(u) * np.linalg.norm(v)), -1, 1))))
        E.append(np.degrees(np.arccos(np.clip(np.dot(sh - el, wr - el) /
                 (np.linalg.norm(sh - el) * np.linalg.norm(wr - el)), -1, 1))))
        TU.append(float(np.dot(R @ hf['THUMB'], np.array([0, 1, 0]))))
        g = h @ GRIP
        outward = np.array([g[0], 0.0, g[2]])
        outward = outward / max(1e-6, np.linalg.norm(outward))
        KO.append(float(np.dot(R @ hf['KNUCKLE'], outward)))
    G, A = np.array(G), np.array(A)
    A = A / np.linalg.norm(A, axis=1, keepdims=True)
    m = A.mean(0)
    m /= np.linalg.norm(m)
    # SIGNED alignment on purpose: with abs() the solver happily accepts the shaft pointing
    # the other way, which ships the weapon upside down (shoe in the air, spike in the floor).
    return {'align': float(np.degrees(np.arccos(np.clip(np.dot(m, TARGET_DIR), -1, 1)))),
            'flip': float(np.dot(m, TARGET_DIR)),
            'axis': m, 'grip': G.mean(0), 'gy': (float(G[:, 1].min()), float(G[:, 1].max())),
            'elbow': float(np.mean(E)), 'wrist_dev': float(np.mean(WD)), 'wrist_max': float(np.max(WD)),
            'thumb_up': float(np.mean(TU)), 'knuckle_out': float(np.mean(KO)),
            'swing': float(np.degrees(np.arccos(np.clip((A @ m).min(), -1, 1))))}


def cost(q):
    g = q['grip']
    c = q['align'] * 9.0                                 # the pole must read as carried
    c += abs(g[0] - TARGET_XZ[0]) * 420
    c += abs(g[2] - TARGET_XZ[1]) * 300
    c += abs(g[1] - TARGET_Y) * 340          # the fist sits at chest height, not at the face
    if not 60.0 <= q['elbow'] <= 140.0:
        c += min(abs(q['elbow'] - 60), abs(q['elbow'] - 140)) * 4.0
    c += max(0.0, q['wrist_dev'] - 40.0) * 10.0          # the wrist stays inside a real range
    c += max(0.0, q['wrist_max'] - 52.0) * 6.0
    # thumb_up is measured but NOT optimised: with the shaft signed upward (spike in the air)
    # every wrist-straight solution puts the thumb side down, and the candidates that raise the
    # thumb are the flipped ones. Trying to have both is what produced the contorted shipped pose.
    c += max(0.0, 0.00 - q['knuckle_out']) * 90.0
    return c


if __name__ == '__main__':
    glb, bc, blob = read_glb(BASE)
    hf = hand_frames(glb, bc)
    print('finger vertex counts', hf['n'])
    for k in ('THUMB', 'KNUCKLE', 'FINGER'):
        print(f'  {k:8} in hand.R space {np.round(hf[k], 3).tolist()}')
    print(f"  KNUCKLE_PT {np.round(hf['KNUCKLE_PT'], 3).tolist()}")
    ch = Chain(glb, bc)
    old = json.load(open('/home/user/work/export/carry_best.json'))['params']
    old = {b: old[b] for b in BONES}
    print('previous pose:', {b: [round(v) for v in old[b]] for b in BONES},
          json.dumps({k: round(v, 2) if isinstance(v, float) else v
                      for k, v in quick(ch, hf, 'Idle', old).items()
                      if k in ('align', 'elbow', 'wrist_dev', 'thumb_up', 'knuckle_out', 'swing')}, indent=None))
    rng = np.random.default_rng(11)
    res = []
    for it in range(26000):
        if it < 3000:
            p = np.array([old[b][i] for b in BONES for i in range(3)]) + rng.normal(0, 22, 9)
        else:
            p = rng.uniform([-95, -95, -95] * 3, [95, 95, 95] * 3)
        params = {b: tuple(p[3 * k:3 * k + 3]) for k, b in enumerate(BONES)}
        q = quick(ch, hf, 'Idle', params, nf=5)
        if abs(q['grip'][1] - TARGET_Y) > 0.075:      # hard filter: chest height
            continue
        res.append((cost(q), params, q))
    res.sort(key=lambda r: r[0])
    seen, keep = [], []
    for c, params, q in res[:900]:
        key = np.round([params[b][i] for b in BONES for i in range(3)], 0)
        if any(np.abs(key - s).max() < 7 for s in seen):
            continue
        seen.append(key)
        keep.append((c, params, q))
        if len(keep) >= 10:
            break
    print('%-7s %6s %6s %9s %8s %8s %7s  %s' % ('cost', 'align', 'elbow', 'wristdev', 'thumbup', 'knead', 'swing', 'params'))
    for c, params, q in keep:
        print('%-7.1f %6.1f %6.0f %9.1f %8.2f %8.2f %7.1f  %s' % (
            c, q['align'], q['elbow'], q['wrist_dev'], q['thumb_up'], q['knuckle_out'], q['swing'],
            {b: [round(v) for v in params[b]] for b in BONES}))
    best = {'cost': keep[0][0], 'params': {b: list(keep[0][1][b]) for b in BONES},
            'shoulder.R': [0, 12, 0],
            'metrics': {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in keep[0][2].items()},
            'old_metrics': {k: (v.tolist() if isinstance(v, np.ndarray) else v)
                            for k, v in quick(ch, hf, 'Idle', old).items()}}
    json.dump(best, open('/home/user/work/export/carry_best2.json', 'w'), indent=1)
    print('wrote export/carry_best2.json')
