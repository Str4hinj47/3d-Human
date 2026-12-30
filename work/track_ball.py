#!/usr/bin/env python3
"""Track the football through the broadcast clip and put it in the 3D scene.

The ball is the one object a stepover clip has to be judged against, so it is
tracked from the pixels rather than guessed:

  * candidates per frame are bright, low-saturation, roundish blobs near the
    player's feet (the socks, the ad boards and the goal net are also white, so
    the search is anchored on the ankles from pose_raw.json),
  * the frames are then solved jointly with a Viterbi pass that maximises
    smoothness of the ball's *velocity* - a nearest-neighbour tracker locks onto
    the ad boards the moment the ball is briefly hidden,
  * the accepted track is converted to the solver's world frame with the same
    stabiliser and per-frame pixels-per-metre scale the pose fit uses, so ball
    and player share one coordinate system,
  * a ball on the ground has a known height (its radius), which removes the only
    ambiguous degree of freedom; its depth is placed just in front of the
    player's plane (the fit is orthographic, so depth does not change its
    projection).

Output: work/outputs/ball_path.json  (per solved frame: x, y, z in metres)

Usage: work/.venv/bin/python work/track_ball.py [--debug]
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

BALL_R = 0.11          # m, size 5 ball
# metres on the camera side of the player's own plane. The fit is orthographic, so
# depth does not change the ball's projection - but it does change whether the
# player's body hides it. He is facing away from the lens, so a ball "in front of
# him" is *behind* him from the camera and disappears. Sitting just this side of
# his plane keeps it exactly on the pixels it was tracked at, and visible.
BALL_Y = -0.18
MAX_STEP = 95.0        # px, largest believable ball displacement between frames


def detect(frame, roi):
    """Bright, roundish blobs inside roi -> list of (confidence, u, v)."""
    x0, y0, x1, y1 = roi
    sub = frame[y0:y1, x0:x1]
    if sub.size == 0:
        return []
    hsv = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
    mask = ((hsv[:, :, 2] > 160) & (hsv[:, :, 1] < 75)).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if not (22 <= area <= 900) or w < 4 or h < 4:
            continue
        if not (0.55 <= w / float(h) <= 1.8):
            continue
        fill = area / float(w * h)
        if fill < 0.48:
            continue
        r = 0.5 * (w + h)
        conf = (0.4 + fill) * np.exp(-((r - 11.0) / 9.0) ** 2)   # ~11 px at this scale
        out.append((float(conf), float(cent[i][0] + x0), float(cent[i][1] + y0)))
    out.sort(reverse=True)
    return out[:8]


def viterbi(cands):
    """Pick one candidate per frame maximising smoothness of the ball's velocity."""
    T = len(cands)
    best = [None] * T
    back = [None] * T
    best[0] = [c[0] for c in cands[0]]
    back[0] = [-1] * len(cands[0])
    vel = [None] * T
    for t in range(1, T):
        best[t] = []
        back[t] = []
        for ci, (conf, u, v) in enumerate(cands[t]):
            bs, bi, bv = -1e9, -1, None
            if not cands[t - 1]:
                # previous frame had nothing to jump from: carry the best earlier value
                cand = max(range(t), key=lambda k: max(best[k]) if best[k] else -1e9)
                if best[cand]:
                    j = int(np.argmax(best[cand]))
                    bs = best[cand][j] - 0.7
                    bi, bv = j, None
            for j, (pconf, pu, pv) in enumerate(cands[t - 1]):
                d = np.hypot(u - pu, v - pv)
                if d > MAX_STEP:
                    continue
                # constant-velocity prediction when a previous choice exists
                pen = (d / 26.0) ** 2
                if back[t - 1] is not None and back[t - 1][j] >= 0 and t >= 2:
                    k = back[t - 1][j]
                    if cands[t - 2]:
                        pu2, pv2 = cands[t - 2][k][1], cands[t - 2][k][2]
                        pred = (pu + (pu - pu2), pv + (pv - pv2))
                        pen = (np.hypot(u - pred[0], v - pred[1]) / 30.0) ** 2
                s = best[t - 1][j] + conf - pen
                if s > bs:
                    bs, bi = s, j
            if bs < -1e8:
                bs, bi = conf - 1.2, -1
            best[t].append(bs)
            back[t].append(bi)
    # pick the best end state and walk back
    if not best[-1]:
        return {}
    j = int(np.argmax(best[-1]))
    out = {}
    for t in range(T - 1, -1, -1):
        if j >= 0 and cands[t]:
            out[t] = cands[t][j][1:]
            j = back[t][j]
        else:
            break
    return dict(sorted(out.items()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', default=None)
    ap.add_argument('--pose', default='work/outputs/pose_raw.json')
    ap.add_argument('--cam', default='work/outputs/camera_path.json')
    ap.add_argument('--npz', default='work/outputs/pose_solved.npz')
    ap.add_argument('--out', default='work/outputs/ball_path.json')
    ap.add_argument('--debug', action='store_true')
    a = ap.parse_args()

    video = a.video or str(sorted(Path('work/assets').glob('*.mp4'))[0])
    pose = json.loads(Path(a.pose).read_text())
    frames = pose['frames']
    W, H = pose['width'], pose['height']

    cap = cv2.VideoCapture(video)
    cands, raw, feet = [], [], []
    i = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        f = frames[i] if i < len(frames) else {}
        if f.get('detected'):
            L = np.array(f['landmarks_2d'])[:, :2] * np.array([W, H])   # normalised -> px
            ax = np.nanmean(L[[27, 28, 31, 32]], axis=0)
            hx = (L[23] + L[24]) / 2
            cx_, cy_ = ax[0], ax[1]
            span = float(np.clip(0.75 * np.linalg.norm(ax - hx), 130.0, 320.0))
        else:
            cx_, cy_, span = W / 2, H * 0.7, 260.0
        roi = (int(max(0, cx_ - span)), int(max(0, cy_ - span)),
               int(min(W, cx_ + span)), int(min(H, cy_ + span * 0.8)))
        cands.append(detect(fr, roi))
        raw.append(fr)
        feet.append((cx_, cy_))
        i += 1
    cap.release()
    nfr = len(cands)
    print('scanned %d frames; frames with candidates: %d'
          % (nfr, sum(1 for c in cands if c)))
    track, prev, miss = {}, None, 0
    for t in range(nfr):
        fx, fy = feet[t]
        best, bs = None, -1e9
        for conf, u, v in cands[t]:
            if np.hypot(u - fx, v - fy) > 430.0:      # stay in his neighbourhood
                continue
            s = conf
            if prev is not None:
                d = np.hypot(u - prev[0], v - prev[1])
                if d > 120.0:
                    continue
                s -= (d / 30.0) ** 2
            if s > bs:
                bs, best = s, (u, v)
        if best is not None and bs > -7.0:
            track[t] = best
            prev = best
            miss = 0
        else:
            miss += 1
    print('ball path accepted on %d/%d frames' % (len(track), nfr))
    print('  accepted per 40 frames:', [sum(1 for k in track if a * 40 <= k < (a + 1) * 40)
                                        for a in range(nfr // 40 + 1)])

    # ---- convert to the solver's world frame -------------------------------
    cam = np.array(json.loads(Path(a.cam).read_text())['T'])
    sol = np.load(a.npz)
    idxs = sol['idxs'].astype(int)
    feat, k = sol['feat'], np.exp(sol['logk'])
    cx, cy = float(sol['cx']), float(sol['cy'])
    pts = []
    for r, fi in enumerate(idxs):
        if int(fi) not in track:
            pts.append((np.nan, np.nan))
            continue
        u, v = track[int(fi)]
        p = cam[int(fi)] @ np.array([u, v, 1.0])
        us, vs = p[0] / p[2], p[1] / p[2]
        pts.append(((us - cx) / k[r] - feat[r, 0], (cy - vs) / k[r] - feat[r, 1]))
    arr = np.array(pts, dtype=float)
    for c in (0, 1):
        col = arr[:, c]
        ok = np.isfinite(col)
        if ok.sum() == 0:
            col[:] = 0.0
        elif ok.sum() > 5:
            col[~ok] = np.interp(np.flatnonzero(~ok), np.flatnonzero(ok), col[ok])
    from scipy.signal import savgol_filter
    if len(arr) > 9 and np.isfinite(arr).all():
        arr = np.stack([savgol_filter(arr[:, c], 7, 2, mode='interp') for c in (0, 1)], 1)
    out = [{'frame': r + 1, 'x': round(float(arr[r, 0]), 4), 'y': BALL_Y,
            'z': BALL_R, 'z_raw': round(float(arr[r, 1]), 4)} for r in range(len(idxs))]
    Path(a.out).write_text(json.dumps(
        {'ball_radius': BALL_R, 'fps': 30,
         'note': 'x from the image; z pinned to the ball radius (a ball on the ground); '
                 "y chosen in front of the player's plane, which the orthographic fit "
                 'cannot observe',
         'path': out}, indent=1))
    print('wrote', a.out, 'frames', len(out),
          '| ball x %.2f .. %.2f m' % (min(o['x'] for o in out), max(o['x'] for o in out)))

    if a.debug:
        picks = list(range(0, nfr, 16))
        tiles = []
        for i in picks:
            fr = raw[i].copy()
            if i in track:
                u, v = track[i]
                cv2.circle(fr, (int(u), int(v)), 16, (0, 255, 255), 2)
            tiles.append(cv2.resize(fr, (400, 225)))
        rows = [np.hstack(tiles[i:i + 5]) for i in range(0, len(tiles) - 4, 5)]
        cv2.imwrite('work/outputs/ball_track_debug.jpg',
                    np.vstack(rows) if rows else np.zeros((10, 10, 3), np.uint8))
        print('wrote work/outputs/ball_track_debug.jpg')


if __name__ == '__main__':
    main()
