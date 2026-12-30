#!/usr/bin/env python3
"""Diagnose the solved leg motion (yaw-invariant, wrap-free).

Knee flexion and hip flexion are measured geometrically from FK, with the sign
convention calibrated against the rig itself: a neutral pose with shin=+60 must
read +60 (heel toward the butt) and thigh=+60 must read +60 (knee forward).

Usage: work/.venv/bin/python work/check_legs.py [npz] [--every N]
"""
import argparse
import sys

import numpy as np

sys.path.insert(0, 'work')
from rig_fk import Rig, PIDX, NPOSE  # noqa: E402


def measure(rig, pose):
    Q, H = rig.fk_batch(pose)
    out = {}
    for side in 'LR':
        ip = rig.index[f'thigh.{side}']
        t = H[:, rig.index[f'shin.{side}']] - H[:, ip]
        s = H[:, rig.index[f'foot.{side}']] - H[:, rig.index[f'shin.{side}']]
        axis = Q[:, ip] @ np.array([1.0, 0.0, 0.0])          # thigh hinge axis
        knee = np.degrees(np.arctan2((np.cross(t, s) * axis).sum(1), (t * s).sum(1)))
        hips = Q[:, rig.index['hips']]
        dn = hips @ np.array([0.0, 0.0, -1.0])
        rt = hips @ np.array([1.0, 0.0, 0.0])
        hip = np.degrees(np.arctan2((np.cross(t, dn) * rt).sum(1), (t * dn).sum(1)))
        out[side] = (hip, knee)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('npz', nargs='?', default='work/outputs/pose_solved.npz')
    ap.add_argument('--every', type=int, default=4)
    ap.add_argument('--yaw', type=float, default=180.0)
    a = ap.parse_args()
    rig = Rig('work/outputs/rig_rest.json', yaw_deg=a.yaw)

    # calibrate the sign conventions on the rig itself
    p = np.zeros(NPOSE)
    p[PIDX['shin.L'][0]] = np.radians(60)
    k = measure(rig, p[None])['L'][1][0]
    p = np.zeros(NPOSE)
    p[PIDX['thigh.L'][0]] = np.radians(60)
    h = measure(rig, p[None])['L'][0][0]
    if k < 0 or h < 0:
        print(f'!! calibration flipped (knee {k:.1f} hip {h:.1f}) -- signs unknown')
    else:
        print(f'calibration ok: shin +60 -> knee {k:.1f}, thigh +60 -> hip {h:.1f}')

    d = np.load(a.npz)
    feat = d['feat']
    T = len(feat)
    m = measure(rig, feat[:, 2:])
    sp = np.r_[0.0, np.linalg.norm(np.diff(feat[:, :2], axis=0), axis=1) * 30]
    print(f'\n{"f":>4} {"m/s":>5} | {"hipL":>6} {"kneeL":>6} | {"hipR":>6} {"kneeR":>6} | {"thL":>5} {"thR":>5} {"shL":>5} {"shR":>5}')
    for t in range(0, T, a.every):
        print(f'{t + 1:4d} {sp[t]:5.1f} | {m["L"][0][t]:6.1f} {m["L"][1][t]:6.1f} | '
              f'{m["R"][0][t]:6.1f} {m["R"][1][t]:6.1f} | '
              f'{np.degrees(feat[t, 2 + PIDX["thigh.L"][0]]):5.0f} {np.degrees(feat[t, 2 + PIDX["thigh.R"][0]]):5.0f} '
              f'{np.degrees(feat[t, 2 + PIDX["shin.L"][0]]):5.0f} {np.degrees(feat[t, 2 + PIDX["shin.R"][0]]):5.0f}')
    print('\nflexion range (deg, [min med max])')
    for side in 'LR':
        for k2, nm in ((0, 'hip '), (1, 'knee')):
            v = np.percentile(m[side][k2], [0, 50, 100])
            print(f'  {side} {nm}: {v[0]:7.1f} {v[1]:7.1f} {v[2]:7.1f}'
                  f'   hyperextended frames: {(m[side][k2] < -8).sum()}/{T}')


if __name__ == '__main__':
    main()
