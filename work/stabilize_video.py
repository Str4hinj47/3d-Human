#!/usr/bin/env python3
"""Estimate the camera path (pan / tilt / zoom) of the Neymar clip.

The clip is a broadcast pan with a slow tilt and zoom. If the landmark image
coordinates are fed to an orthographic solver as if the camera were static, all
of that camera motion turns into the subject flying up and down and bobbing.
This script tracks the background (pitch markings, crowd, advertising boards)
with sparse LK optical flow and accumulates a similarity transform per frame, so
every landmark can be expressed in the coordinate system of frame 0.

Outputs work/outputs/camera_path.json:
    "T": [[a,b,tx],[c,d,ty]] per frame, mapping frame-i pixels -> frame-0 pixels
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', default='work/assets/Neymar Step Overs vs Bayern - NoxFut (1080p_ h264_ mute).mp4')
    ap.add_argument('--pose', default='work/outputs/pose_raw.json')
    ap.add_argument('--out', default='work/outputs/camera_path.json')
    args = ap.parse_args()

    pose = json.loads(Path(args.pose).read_text())
    boxes = {}
    for f in pose['frames']:
        if f['detected']:
            boxes[f['frame']] = f['bbox']

    cap = cv2.VideoCapture(args.video)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    ds = 2
    ok, prev = cap.read()
    prev_g = cv2.cvtColor(cv2.resize(prev, (W // ds, H // ds)), cv2.COLOR_BGR2GRAY)

    def mask_for(i):
        m = np.full(prev_g.shape, 255, np.uint8)
        for j in (i - 1, i, i + 1):
            if j in boxes:
                x0, y0, x1, y1 = boxes[j]
                pad_x = 0.45 * (x1 - x0)
                pad_y = 0.12 * (y1 - y0)
                cv2.rectangle(m, (int((x0 - pad_x) / ds), int((y0 - pad_y) / ds)),
                              (int((x1 + pad_x) / ds), int((y1 + pad_y) / ds)), 0, -1)
        return m

    mask = mask_for(0)
    pts = cv2.goodFeaturesToTrack(prev_g, maxCorners=900, qualityLevel=0.01,
                                  minDistance=18, mask=mask)
    Tc = np.eye(3)
    Ts = [np.eye(3)]
    okc = 0
    for i in range(1, n):
        ok, cur = cap.read()
        if not ok:
            break
        cur_g = cv2.cvtColor(cv2.resize(cur, (W // ds, H // ds)), cv2.COLOR_BGR2GRAY)
        nxt, st, err = cv2.calcOpticalFlowPyrLK(prev_g, cur_g, pts, None,
                                                winSize=(21, 21), maxLevel=3)
        back, st2, _ = cv2.calcOpticalFlowPyrLK(cur_g, prev_g, nxt, None,
                                                winSize=(21, 21), maxLevel=3)
        if nxt is None or back is None:
            Ts.append(Tc.copy())
            prev_g = cur_g
            continue
        good = ((st.ravel() == 1) & (st2.ravel() == 1) &
                (np.linalg.norm(back - pts, axis=2).ravel() < 1.0))
        p0, p1 = pts[good.ravel()], nxt[good.ravel()]
        if len(p0) >= 12:
            M, inl = cv2.estimateAffinePartial2D(p0, p1, method=cv2.RANSAC,
                                                 ransacReprojThreshold=2.0, maxIters=3000,
                                                 confidence=0.995)
        else:
            M = None
        if M is not None:
            Mf = M.copy()
            Mf[0, 2] *= ds
            Mf[1, 2] *= ds
            A = np.eye(3)
            A[:2] = Mf
            Tc = Tc @ np.linalg.inv(A)          # frame i -> frame 0
            okc += 1
        Ts.append(Tc.copy())
        # refresh features every 25 frames or when they thin out
        if i % 25 == 0 or int(good.sum()) < 120:
            mask = mask_for(i)
            pts = cv2.goodFeaturesToTrack(cur_g, maxCorners=900, qualityLevel=0.01,
                                          minDistance=18, mask=mask)
        else:
            pts = p1.reshape(-1, 1, 2)
        prev_g = cur_g
        if i % 40 == 0:
            print('frame', i, 'tracked', int(good.sum()), flush=True)
    cap.release()

    T = np.array(Ts)
    # smooth the accumulated path slightly (broadcast cameras move smoothly; this
    # removes per-frame tracking jitter without changing the pan/tilt/zoom)
    if len(T) > 15:
        from scipy.signal import savgol_filter
        for r in range(2):
            for c in range(3):
                T[:, r, c] = savgol_filter(T[:, r, c], 15, 2, mode='interp')
    json.dump({'T': T.tolist(), 'width': W, 'height': H, 'frames_tracked': len(Ts)},
              open(args.out, 'w'))
    # report
    disp = T[:, :2, 2]
    sc = np.sqrt(np.abs(np.linalg.det(T[:, :2, :2])))
    rot = np.degrees(np.arctan2(T[:, 1, 0], T[:, 0, 0]))
    for i in range(0, len(T), 40):
        print(f'  f{i:3d} pan=({disp[i,0]:7.1f},{disp[i,1]:7.1f}) scale={sc[i]:.4f} rot={rot[i]:6.2f}')
    print('WROTE', args.out, 'frames', len(Ts), 'estimated', okc)


if __name__ == '__main__':
    main()
