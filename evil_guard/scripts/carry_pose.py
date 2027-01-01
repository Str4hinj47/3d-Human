"""Solve the right arm for a carry pose that puts the poleaxe shaft where a real
poleaxe has to be.

The fist's grip hole axis is fixed by the metacarpal row, so the only way to stand a
1.85 m shaft up is to rotate the arm until that axis is vertical. Offsets are applied
by post-multiplying each bone's animated local matrix, which is a constant bend in the
bone's own frame: loop points stay closed because the same offset hits every keyframe,
and the legs, hips and spine are untouched so the delivered grounding holds.
"""
import json
import sys

import numpy as np

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb
from rig_eval import Rig, rot_xyz

probe = json.load(open('/home/user/work/export/grip_probe.json'))
GRIP = np.append(np.array(probe['grip_local']), 1.0)
AXIS = np.array(probe['axis_local'])

# what a carried poleaxe has to look like: shaft near-vertical, fist out at the side,
# forward enough that the head clears the pauldron, high enough for the head to sit
# above the shoulder. Values from the reference image, scaled to this 1.897 m model.
TARGET_DIR = np.array([-0.045, 0.996, 0.083])      # glTF (x, up, fwd): ~2.6 deg out, ~4.8 deg forward (head in front, butt by the heel)
TARGET_DIR /= np.linalg.norm(TARGET_DIR)
TARGET_XZ = np.array([-0.545, 0.135])               # fist x, forward-z of the shaft line
TARGET_Y = 1.12                                     # fist height


def offsets(rig, params):
    o = {}
    for bone, e in params.items():
        if bone == 'none':
            continue
        i = rig.idx.get(bone)
        if i is None:
            raise KeyError(bone)
        o[i] = np.eye(4)
        o[i][:3, :3] = rot_xyz(e)
    return o


def evaluate(rig, params, clip='Idle', nf=None):
    off = offsets(rig, params)
    ts = rig.frame_times(clip)
    if nf:
        ts = ts[::max(1, len(ts) // nf)]
    hand, ua, fa = rig.idx['hand.R'], rig.idx['upper_arm.R'], rig.idx['forearm.R']
    G, A, E, W = [], [], [], []
    for t in ts:
        M = rig.world(clip, float(t), off)
        G.append(M[hand] @ GRIP)
        A.append(M[hand][:3, :3] @ AXIS)
        sh, el, wr = M[ua][:3, 3], M[fa][:3, 3], M[hand][:3, 3]
        E.append(np.degrees(np.arccos(np.clip(np.dot((sh - el) / np.linalg.norm(sh - el),
                                                     (wr - el) / np.linalg.norm(wr - el)), -1, 1))))
        W.append(M[hand][:3, 3])
    G = np.array(G); A = np.array(A)
    A = A / np.linalg.norm(A, axis=1, keepdims=True)
    m = A.mean(0); m /= np.linalg.norm(m)
    align = np.degrees(np.arccos(np.clip(abs(np.dot(m, TARGET_DIR)), 0, 1)))
    return {
        'align_deg': round(float(align), 1),
        'axis': np.round(m, 3).tolist(),
        'grip': np.round(G.mean(0), 3).tolist(),
        'grip_y_span': [round(float(G[:, 1].min()), 3), round(float(G[:, 1].max()), 3)],
        'xz_err': round(float(np.linalg.norm(G.mean(0)[[0, 2]] - TARGET_XZ)), 3),
        'y_err': round(float(abs(G.mean(0)[1] - TARGET_Y)), 3),
        'elbow_deg': [round(float(np.mean(E)), 1), round(float(np.max(E)), 1), round(float(np.min(E)), 1)],
        'axis_swing_deg': round(float(np.degrees(np.arccos(np.clip((A @ m).min(), -1, 1)))), 1),
    }


def score(r):
    return (r['align_deg'] * 1.0 + r['xz_err'] * 260 + r['y_err'] * 90
            + max(0.0, r['elbow_deg'][1] - 135.0) * 2.0)


if __name__ == '__main__':
    glb, bc, blob = read_glb('/home/user/work/export/evil_guard_final.glb')
    rig = Rig(glb, bc)
    base = evaluate(rig, {})
    print('rest  ', json.dumps(base))
    # which local axis of hand.R tilts the grip axis toward vertical at all?
    best = None
    for bone in ('upper_arm.R', 'forearm.R', 'hand.R'):
        for ax in range(3):
            for ang in (20, 45, 70, 90, 115, -20, -45, -70, -90, -115):
                e = [0, 0, 0]; e[ax] = ang
                r = evaluate(rig, {bone: e}, nf=8)
                if best is None or r['align_deg'] < best[0]:
                    best = (r['align_deg'], bone, ax, ang, r)
    print('best single-axis bend:', best[1], 'local axis', 'xyz'[best[2]], best[3],
          'deg -> align', best[0], 'deg', json.dumps(best[4]))
