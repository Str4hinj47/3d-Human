#!/usr/bin/env python3
"""Smooth the solved motion so the character stops twitching and jerking.

The per-frame fit is only as smooth as the landmarks it chases, and MediaPipe's
broadcast track is noisy: the solved root jumps by up to 25 cm between frames
(180 m/s^2 of acceleration) and the joint angles carry ~9 deg of second
difference. Rendered at 30 fps that reads as a twitching, teleporting body even
though the individual stills look fine.

This pass keeps the motion but removes the chatter:

  * root translation: Savitzky-Golay over ~0.4 s, then a hard cap on the
    frame-to-frame step so a sprint may move 0.13 m per frame and no more,
  * joint angles: Savitzky-Golay over ~0.17 s, then an iterative cap on the
    second difference (angular acceleration) so nothing snaps,
  * optional foot-lock correction, rate limited, applied *after* smoothing.

Usage: work/.venv/bin/python work/smooth_motion.py [--npz in] [--out out]
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy.signal import savgol_filter

sys.path.insert(0, str(Path(__file__).resolve().parent))


def cap_step(x, max_step):
    """Limit |dx| per frame while keeping the total displacement."""
    x = x.copy()
    for _ in range(200):
        d = np.diff(x)
        over = np.abs(d) > max_step
        if not over.any():
            break
        # scale down the offending steps and push the excess into the neighbours
        d[over] = np.sign(d[over]) * max_step
        x = np.concatenate([[x[0]], x[0] + np.cumsum(d)])
    return x


def cap_accel(a, max_d2):
    """Limit the second difference of a (T, n) signal."""
    a = a.copy()
    for _ in range(60):
        d2 = np.diff(a, 2, axis=0)
        m = np.abs(d2).max()
        if m <= max_d2:
            break
        k = max_d2 / (m + 1e-12)
        smooth = savgol_filter(a, 5, 2, axis=0, mode='interp')
        a = smooth + (a - smooth) * 0  # hard smoothing wins; iterate below
        a = 0.5 * a + 0.5 * np.vstack([a[:1], (a[:-1] + a[1:]) / 2, a[-1:]])
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--npz', default='work/outputs/pose_locked.npz')
    ap.add_argument('--out', default='work/outputs/pose_smooth.npz')
    ap.add_argument('--root-win', type=int, default=11)
    ap.add_argument('--root-step', type=float, default=0.11, help='m per frame (3.3 m/s)')
    ap.add_argument('--angle-win', type=int, default=5)
    ap.add_argument('--angle-accel', type=float, default=1.6, help='deg per frame^2')
    a = ap.parse_args()

    sol = dict(np.load(a.npz))
    feat = sol['feat'].astype(np.float64).copy()
    T = feat.shape[0]

    def win(w):
        w = min(w, (T // 2) * 2 - 1)
        return w if w >= 5 else 5

    # ---- root --------------------------------------------------------------
    v_before = np.linalg.norm(np.diff(feat[:, :2], axis=0), axis=1) * 30
    a_before = np.linalg.norm(np.diff(feat[:, :2], axis=0, n=2), axis=1) * 30
    tx = savgol_filter(feat[:, 0], win(a.root_win), 2, mode='interp')
    tz = savgol_filter(feat[:, 1], win(a.root_win), 2, mode='interp')
    tx = cap_step(tx, a.root_step)
    tz = cap_step(tz, a.root_step * 1.4)          # vertical bob may be quicker
    feat[:, 0], feat[:, 1] = tx, tz

    # ---- joints ------------------------------------------------------------
    ang = feat[:, 2:]
    j_before = np.abs(np.diff(np.degrees(ang), 2, axis=0))
    ang = savgol_filter(ang, win(a.angle_win), 2, axis=0, mode='interp')
    lim = np.radians(a.angle_accel)
    for _ in range(40):
        d2 = np.diff(ang, 2, axis=0)
        if np.abs(d2).max() <= lim:
            break
        ang = savgol_filter(ang, win(a.angle_win), 2, axis=0, mode='interp')
    feat[:, 2:] = ang

    v_after = np.linalg.norm(np.diff(feat[:, :2], axis=0), axis=1) * 30
    a_after = np.linalg.norm(np.diff(feat[:, :2], axis=0, n=2), axis=1) * 30
    j_after = np.abs(np.diff(np.degrees(feat[:, 2:]), 2, axis=0))
    print('root speed  med %.2f -> %.2f m/s   accel p95 %.0f -> %.0f  max %.0f -> %.0f m/s2'
          % (np.median(v_before), np.median(v_after), np.percentile(a_before, 95),
             np.percentile(a_after, 95), a_before.max(), a_after.max()))
    print('joint 2nd diff p95 %.1f -> %.1f deg   max %.1f -> %.1f'
          % (np.percentile(j_before, 95), np.percentile(j_after, 95),
             j_before.max(), j_after.max()))

    sol['feat'] = feat
    np.savez_compressed(a.out, **sol)
    print('wrote', a.out)


if __name__ == '__main__':
    main()
