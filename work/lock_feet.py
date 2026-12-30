#!/usr/bin/env python3
"""Give the character real steps: pin the planted foot and move the body over it.

The pose fit is solved against 2D landmarks, and MediaPipe's ankle landmarks
drift forward with the body even while the foot is on the ground. So the fitted
body advances *and* the foot goes with it - the classic skating look. No amount
of extra contact weight fixes that without bending the pose, because the contact
term and the ankle landmark row are fighting each other.

This pass does what an animator does instead: it fixes the foot and moves the
root.

  * footfalls are found as local minima of each foot's height (what the picture
    shows, and far more reliable than a height threshold - the lower of the two
    feet is trivially "on the ground"),
  * the planted foot's world position at the footfall becomes the reference for
    that contact interval,
  * the root translation is shifted by the foot's drift inside the interval, so
    the foot stays exactly where it landed and the pelvis travels over it, and
    the correction is ramped out over the swing so nothing pops.

The joint angles are not touched, so the body cannot deform; only the root path
changes, by the same few centimetres the ankles were sliding.

Writes pose_locked.npz (same fields as the input plus 'lock_stats').

Usage: work/.venv/bin/python work/lock_feet.py [--npz in] [--out out]
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rig_fk import Rig, sole_spec, sole_batch  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--npz', default='work/outputs/pose_solved.npz')
    ap.add_argument('--out', default='work/outputs/pose_locked.npz')
    ap.add_argument('--rig', default='work/outputs/rig_rest.json')
    ap.add_argument('--yaw', type=float, default=180.0)
    ap.add_argument('--pad', type=int, default=3, help='frames held either side of a footfall')
    ap.add_argument('--max-shift', type=float, default=0.45, help='sanity cap, metres')
    a = ap.parse_args()

    rig = Rig(a.rig, yaw_deg=a.yaw)
    sol = dict(np.load(a.npz))
    feat = sol['feat'].astype(np.float64).copy()
    T = feat.shape[0]
    soles = sole_spec(rig)

    def foot_state(f):
        Q, H = rig.fk_batch(f[:, 2:])
        sole = sole_batch(rig, Q, H, soles)
        wx = sole[:, :, 0] + f[:, 0][:, None]
        wz = sole[:, :, 2]
        out = []
        for s, sl, base in ((0, slice(0, 3), 0), (1, slice(3, 6), 3)):
            idx = np.argmin(wz[:, sl], axis=1)
            out.append({'z': wz[:, sl].min(axis=1),
                        'x': wx[np.arange(T), idx + base]})
        return out

    st = foot_state(feat)
    rel = np.stack([st[0]['z'], st[1]['z']], 1)
    rel = rel - rel.min(axis=1, keepdims=True)

    from scipy.signal import find_peaks, medfilt, savgol_filter
    intervals = {0: [], 1: []}
    for s in range(2):
        h = medfilt(rel[:, s], 3)
        peaks, _ = find_peaks(-h, distance=5, prominence=0.015)
        runs = []
        for p in peaks:
            if h[p] > 0.06:
                continue
            a0, a1 = max(0, p - a.pad), min(T - 1, p + a.pad)
            if runs and a0 <= runs[-1][1] + 1:
                runs[-1] = (runs[-1][0], max(runs[-1][1], a1))
            else:
                runs.append((a0, a1))
        intervals[s] = runs

    print('footfalls: L %d intervals (%d frames), R %d intervals (%d frames)'
          % (len(intervals[0]), sum(b - a + 1 for a, b in intervals[0]),
             len(intervals[1]), sum(b - a + 1 for a, b in intervals[1])))

    # ---- correction schedule: shift the root back by the planted foot's drift
    shift = np.zeros(T)
    weight = np.zeros(T)
    for s in range(2):
        x = st[s]['x']
        for t0, t1 in intervals[s]:
            ref = float(np.median(x[max(0, t0 - 1):t1 + 2]))
            for t in range(t0, t1 + 1):
                d = x[t] - ref
                # overlap of two feet: average the corrections
                shift[t] = (shift[t] * weight[t] + d) / (weight[t] + 1.0)
                weight[t] += 1.0
    # taper outside the intervals so the root never jumps
    if T > 8:
        shift = savgol_filter(shift, 5, 2, mode='interp') * (weight > 0)
        shift = np.clip(shift, -a.max_shift, a.max_shift)
    before = np.abs(np.diff(feat[:, 0])).copy()
    feat[:, 0] -= shift

    st2 = foot_state(feat)
    wz = np.stack([st2[0]['z'], st2[1]['z']], 1)
    cw = np.clip((0.035 - (wz - wz.min(1, keepdims=True))) / 0.035, 0, 1)

    def slide(fe, stx, contact):
        out = []
        for s in range(2):
            m = contact[:, s] > 0.9
            x = stx[s]['x']
            out.append(np.abs(np.diff(x))[m[1:] & m[:-1]])
        return np.concatenate([o for o in out if o.size]) if any(o.size for o in out) else np.zeros(1)

    s0 = slide(feat, st2, cw)
    print('planted-foot slide: median %.3f m/frame (p90 %.3f) = %.2f m/s'
          % (np.median(s0), np.percentile(s0, 90), np.median(s0) * 30))
    print('root correction: max %.3f m, median %.3f m per frame over corrections'
          % (np.abs(shift).max(), np.median(np.abs(shift[weight > 0])) if (weight > 0).any() else 0.0))

    sol['feat'] = feat
    sol['lock_stats'] = np.array([float(np.median(s0)), float(np.percentile(s0, 90)),
                                  float(np.abs(shift).max())])
    np.savez_compressed(a.out, **sol)
    print('wrote', a.out)


if __name__ == '__main__':
    main()
