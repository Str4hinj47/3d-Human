"""Carry pose v3: tighter placement, and the fingers actually curl around the haft.

Two things the first solve got wrong, both visible in the user's screenshots:

1. The fist sat 30 cm out from the body with an open hand, so the shaft looked like a
   separate object standing next to him. Placement is now pulled in to the hip/chest line
   and held there with a hard filter.
2. Nothing curled the fingers. The Meshy hand is open, so 'skinning the axe to hand.R'
   never produced a grip - the pole passed through an open palm. Each finger joint now gets
   a rotation about the shaft axis: wrapping a cylinder means bending about an axis parallel
   to that cylinder, so this is the curl a real fist makes, and it is derived from the shaft
   direction rather than hand-tuned angles.
"""
import json
import sys

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb
from rig_eval import Rig, rot_xyz
from carry_pose2 import Chain, hand_frames, quick, cost, TARGET_DIR, TARGET_XZ, TARGET_Y

SRC = json.load(open('/home/user/work/export/grip_probe.json'))
GRIP = np.append(np.array(SRC['grip_local']), 1.0)
AXIS = np.array(SRC['axis_local'])

FINGERS = {                      # proximal, distal per digit
    'index': ('index_01.R', 'index_02.R'),
    'middle': ('middle_01.R', 'middle_02.R'),
    'ring': ('ring_01.R', 'ring_02.R'),
    'pinky': ('pinky_01.R', 'pinky_02.R'),
}
WRAP = {'index': (58, 44), 'middle': (60, 46), 'ring': (56, 42), 'pinky': (50, 38)}


def solve_arm(glb, bc, hf):
    ch = Chain(glb, bc)
    old = {b: v for b, v in json.load(open('/home/user/work/export/carry_best.json'))['params'].items()
           if b in ('upper_arm.R', 'forearm.R', 'hand.R')}
    print('current shipped pose:', {k: [round(x) for x in v] for k, v in old.items()},
          {k: round(v, 1) if isinstance(v, float) else v for k, v in quick(ch, hf, 'Idle', old).items()
           if k in ('align', 'elbow', 'wrist_dev', 'thumb_up')})
    rng = np.random.default_rng(23)
    res = []
    for it in range(24000):
        p = (np.array([old[b][i] for b in ('upper_arm.R', 'forearm.R', 'hand.R') for i in range(3)])
             + rng.normal(0, 20, 9)) if it < 4000 else rng.uniform(-95, 95, 9)
        params = {b: tuple(p[3 * k:3 * k + 3]) for k, b in
                  enumerate(('upper_arm.R', 'forearm.R', 'hand.R'))}
        q = quick(ch, hf, 'Idle', params, nf=5)
        if abs(q['grip'][1] - TARGET_Y) > 0.055 or abs(q['grip'][0] - TARGET_XZ[0]) > 0.05:
            continue                                  # chest height, on the body line
        if not 65.0 <= q['elbow'] <= 125.0:
            continue
        res.append((cost(q), params, q))
    res.sort(key=lambda r: r[0])
    seen, keep = [], []
    for c, params, q in res:
        key = np.round([params[b][i] for b in ('upper_arm.R', 'forearm.R', 'hand.R') for i in range(3)], 0)
        if any(np.abs(key - s).max() < 8 for s in seen):
            continue
        seen.append(key)
        keep.append((c, params, q))
        if len(keep) >= 6:
            break
    for c, params, q in keep:
        print('cost %6.1f align %5.1f elbow %5.0f wristdev %5.1f thumb_up %5.2f grip %s  %s' % (
            c, q['align'], q['elbow'], q['wrist_dev'], q['thumb_up'],
            np.round(q['grip'], 3).tolist(), {b: [round(v) for v in params[b]] for b in params}))
    return keep[0][1], keep[0][2]


def curl(glb, bc, arm, clip='Idle', frame=0):
    """Rotation about the shaft axis, expressed as a constant local offset per finger joint."""
    rig = Rig(glb, bc)
    off = {}
    for b, e in arm.items():
        m = np.eye(4)
        m[:3, :3] = rot_xyz(e)
        off[rig.idx[b]] = m
    ts = rig.frame_times(clip)
    W = rig.world(clip, float(ts[frame]), off)
    H = W[rig.idx['hand.R']]
    a = H[:3, :3] @ AXIS
    a /= np.linalg.norm(a)
    g = (H @ GRIP)[:3]
    kn = (H @ np.append(hand_dirs()['KNUCKLE_PT'], 1.0))[:3]
    u1 = kn - g
    u1 = u1 - np.dot(u1, a) * a
    u1 /= np.linalg.norm(u1)
    u2 = np.cross(a, u1)

    def ang(p):
        v = p - g
        v = v - np.dot(v, a) * a
        return np.degrees(np.arctan2(np.dot(v, u2), np.dot(v, u1))), float(np.linalg.norm(v))

    print('shaft axis %s  grip %s' % (np.round(a, 3).tolist(), np.round(g, 3).tolist()))
    out, report = {}, []
    for dig, (b0, b1) in FINGERS.items():
        t0, t1 = WRAP[dig]
        p0, p1 = W[rig.idx[b1]][:3, 3], W[rig.idx[b0]][:3, 3]
        a_before, r_before = ang(p1)
        for b, deg in ((b0, t0), (b1, t1)):
            R_w = Rotation.from_rotvec(np.radians(deg) * a).as_matrix()
            M = W[rig.idx[b]][:3, :3]
            out[b] = Rotation.from_matrix(M.T @ R_w @ M).as_euler('xyz', degrees=True).tolist()
        # where the tip lands after both joints are curled (approximate: rigid about the axis)
        R_tot = Rotation.from_rotvec(np.radians(t0 + t1) * a).as_matrix()
        p_after = g + R_tot @ (p1 - g)
        a_after, r_after = ang(p_after)
        report.append((dig, r_before, r_after, a_before, a_after))
    # thumb: wrap, plus bring it across the fist
    for b, deg in (('thumb_01.R', 40.0), ('thumb_02.R', 34.0)):
        R_a = Rotation.from_rotvec(np.radians(deg) * a).as_matrix()
        kn_ax = (W[rig.idx['hand.R']][:3, :3] @ hand_dirs()['KNUCKLE'])
        kn_ax /= np.linalg.norm(kn_ax)
        R_k = Rotation.from_rotvec(np.radians(deg * 0.8) * kn_ax).as_matrix()
        M = W[rig.idx[b]][:3, :3]
        out[b] = Rotation.from_matrix(M.T @ (R_a @ R_k) @ M).as_euler('xyz', degrees=True).tolist()
    for dig, rb, ra, ab, aa in report:
        print('  %-7s tip radius %5.1f -> %5.1f cm   angle %+6.1f -> %+6.1f deg' %
              (dig, rb * 100, ra * 100, ab, aa))
    return out


_DIRS = {}


def hand_dirs():
    if not _DIRS:
        glb, bc, _ = read_glb('/home/user/work/export/evil_guard_final.glb')
        _DIRS.update(hand_frames(glb, bc))
    return _DIRS


if __name__ == '__main__':
    glb, bc, blob = read_glb('/home/user/work/export/evil_guard_final.glb')
    hf = hand_frames(glb, bc)
    print('targets: fist xz', TARGET_XZ.tolist(), 'height', TARGET_Y, 'shaft dir', np.round(TARGET_DIR, 3).tolist())
    arm, q = solve_arm(glb, bc, hf)
    fingers = curl(glb, bc, arm)
    params = {b: [round(v, 3) for v in e] for b, e in arm.items()}
    params['shoulder.R'] = [0.0, 12.0, 0.0]
    params.update({b: [round(v, 3) for v in e] for b, e in fingers.items()})
    json.dump({'params': params, 'arm_metrics': {k: (v.tolist() if isinstance(v, np.ndarray) else v)
               for k, v in q.items()}}, open('/home/user/work/export/carry_pose3.json', 'w'), indent=1)
    print('wrote export/carry_pose3.json with', len(params), 'bones')
