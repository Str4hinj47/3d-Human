#!/usr/bin/env python3
"""Two-stage (top-down) landmark extraction.

The one-stage pass in ``extract_pose.py`` feeds the whole 1920x1080 broadcast frame to
BlazePose, which resizes it to 256x256. The player is only ~40% of the frame height, so
in the network input his whole body is ~110 px tall and a knee is ~6 px -- limb detail is
destroyed *before* the network ever sees it. Every top-down human pose pipeline (HRNet,
RTMPose, AlphaPose, MMPose...) therefore detects the person first and runs the pose network
on a crop. That is what this script does, using the bounding box from the existing pass as
the detector and MediaPipe's own landmarker on a 512x512 crop, i.e. 3-4x more pixels on the
body. No new weights are required, which matters because every SOTA 3D body model
(SMPL/GVHMR/WHAM/RTMW/MotionBERT) has weights on huggingface / openmmlab / Google Drive
and this sandbox can only reach pypi, github and codeload.
"""
import argparse
import json
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np


def crop_box(bb, W, H, margin=0.32, min_side=420):
    x0, y0, x1, y1 = bb
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    side = max(x1 - x0, y1 - y0) * (1.0 + 2 * margin)
    side = max(side, min_side)
    side = min(side, max(W, H))
    x0 = int(round(cx - side / 2)); y0 = int(round(cy - side / 2))
    x0 = max(0, min(W - int(side), x0)); y0 = max(0, min(H - int(side), y0))
    return x0, y0, int(side)


def run(pose, img):
    res = pose.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    if not res.pose_landmarks:
        return None, None
    l2 = [[p.x, p.y, p.z, p.visibility] for p in res.pose_landmarks.landmark]
    l3 = [[p.x, p.y, p.z, p.visibility] for p in res.pose_world_landmarks.landmark] \
        if res.pose_world_landmarks else None
    return l2, l3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', required=True)
    ap.add_argument('--pose', default='work/outputs/pose_raw.json', help='one-stage pass, used only for the boxes')
    ap.add_argument('--out', required=True)
    ap.add_argument('--size', type=int, default=512, help='crop is resized to this square before the network')
    ap.add_argument('--margin', type=float, default=0.32)
    ap.add_argument('--start', type=int, default=0)
    ap.add_argument('--end', type=int, default=10 ** 9)
    args = ap.parse_args()

    src = json.loads(Path(args.pose).read_text())
    boxes = {f['frame']: f['bbox'] for f in src['frames'] if f.get('bbox')}

    cap = cv2.VideoCapture(args.video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    end = min(n, args.end)

    pose_crop = mp.solutions.pose.Pose(
        static_image_mode=True, model_complexity=1,
        min_detection_confidence=0.30, smooth_landmarks=False)
    pose_full = mp.solutions.pose.Pose(
        static_image_mode=True, model_complexity=1,
        min_detection_confidence=0.30, smooth_landmarks=False)

    frames, misses = [], 0
    cap.set(cv2.CAP_PROP_POS_FRAMES, args.start)
    for i in range(args.start, end):
        ok, bgr = cap.read()
        if not ok:
            break
        bb = boxes.get(i) or [W * 0.3, H * 0.15, W * 0.7, H * 0.95]
        x0, y0, side = crop_box(bb, W, H, args.margin)
        crop = bgr[y0:y0 + side, x0:x0 + side]
        l2, l3 = run(pose_crop, cv2.resize(crop, (args.size, args.size), interpolation=cv2.INTER_CUBIC))
        origin = 'crop'
        if l2 is None:                                     # fail -> retry on the whole frame
            l2, l3 = run(pose_full, bgr); origin = 'full'
            x0 = y0 = 0; side = 1
        if l2 is None:
            misses += 1
            frames.append({'frame': i, 'time': i / fps, 'detected': False, 'visible_fraction': 0.0,
                           'bbox': list(bb), 'landmarks_2d': [], 'landmarks_3d': []})
            continue
        sc = (1.0 / W) * side if origin == 'crop' else 1.0
        ox, oy = (x0 / W, y0 / H) if origin == 'crop' else (0.0, 0.0)
        l2f = [[p[0] * sc + ox, p[1] * sc + oy, p[2] * sc, p[3]] for p in l2]
        l3f = [[p[0], p[1], p[2], p[3]] for p in l3] if l3 else []
        xs = [p[0] for p in l2f]; ys = [p[1] for p in l2f]
        frames.append({'frame': i, 'time': i / fps, 'detected': True,
                       'visible_fraction': float(np.mean([p[3] > 0.5 for p in l2f])),
                       'bbox': [min(xs), min(ys), max(xs), max(ys)],
                       'crop': [x0, y0, side, origin],
                       'landmarks_2d': l2f, 'landmarks_3d': l3f})
        if i % 40 == 0:
            print(f'{i} side={side} {origin} vis={frames[-1]["visible_fraction"]:.2f}', flush=True)

    pose_crop.close(); pose_full.close()
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'source': args.video, 'fps': fps, 'width': W, 'height': H,
                               'frame_count': len(frames), 'stage': 'top-down crop',
                               'crop_size': args.size, 'frames': frames}))
    print(f'WROTE {out}  {len(frames)} frames  misses={misses}  detected={sum(f["detected"] for f in frames)}')


if __name__ == '__main__':
    main()
