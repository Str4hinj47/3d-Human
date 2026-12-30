#!/usr/bin/env python3
"""Extract per-frame 2D + 3D (GHUM) body landmarks from a video using MediaPipe Pose.

Fully offline: uses the pose_landmark_full.tflite shipped inside the mediapipe wheel
(Apache-2.0, BlazePose GHUM 3D). Outputs raw per-frame landmarks plus a verification
overlay strip so tracking quality can be inspected before retargeting.
"""
import argparse, json
from pathlib import Path
import cv2
import mediapipe as mp
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--complexity', type=int, default=1, help='0=lite 1=full 2=heavy (heavy needs download)')
    ap.add_argument('--min-vis', type=float, default=0.45)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    mp_pose = mp.solutions.pose
    draw_utils = mp.solutions.drawing_utils
    pose = mp_pose.Pose(
        model_complexity=args.complexity,
        min_detection_confidence=0.45,
        min_tracking_confidence=0.45,
        smooth_landmarks=True,
        enable_segmentation=False,
    )
    cap = cv2.VideoCapture(args.video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    records = []
    overlay_frames = []

    for i in range(n):
        ok, bgr = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        res = pose.process(rgb)
        rec = {'frame': i, 'time': i / fps, 'detected': False}
        if res.pose_landmarks:
            lm = np.array([[p.x, p.y, p.z, p.visibility] for p in res.pose_landmarks.landmark], np.float32)
            wl = np.array([[p.x, p.y, p.z, p.visibility] for p in res.pose_world_landmarks.landmark], np.float32) if res.pose_world_landmarks else None
            vis = float(np.mean(lm[:, 3] > args.min_vis))
            xs, ys = lm[:, 0] * w, lm[:, 1] * h
            bbox = [float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())]
            rec.update({'detected': True, 'visible_fraction': vis, 'bbox': bbox,
                        'landmarks_2d': lm.tolist(), 'landmarks_3d': wl.tolist() if wl is not None else None})
            if i % 10 == 0:
                vis_img = bgr.copy()
                draw_utils.draw_landmarks(
                    vis_img, res.pose_landmarks, mp_pose.POSE_CONNECTIONS,
                    draw_utils.DrawingSpec((0, 255, 0), 3, 3),
                    draw_utils.DrawingSpec((255, 255, 0), 2, 2))
                cv2.rectangle(vis_img, (int(bbox[0]), int(bbox[1])), (int(bbox[2]), int(bbox[3])), (0, 0, 255), 3)
                cv2.putText(vis_img, f'f{i} t={i/fps:.2f}s vis={vis:.2f}', (20, 40),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
                overlay_frames.append(cv2.cvtColor(cv2.resize(vis_img, (480, 270)), cv2.COLOR_BGR2RGB))
        records.append(rec)
        if i % 50 == 0:
            print(f'pose {i}/{n}', flush=True)
    cap.release()

    meta = {'source': args.video, 'fps': fps, 'width': w, 'height': h, 'frame_count': n,
            'landmarker': 'MediaPipe BlazePose GHUM 3D (pose_landmark_full.tflite)',
            'frames': records}
    (out / 'pose_raw.json').write_text(json.dumps(meta))
    print('detected', sum(r['detected'] for r in records), '/', len(records))

    # contact sheet of verification overlays
    from PIL import Image, ImageDraw
    if overlay_frames:
        cols, tw, th = 5, 384, 216
        rows = int(np.ceil(len(overlay_frames) / cols))
        sheet = Image.new('RGB', (cols * tw, rows * (th + 20)), '#111111')
        draw = ImageDraw.Draw(sheet)
        for k, arr in enumerate(overlay_frames):
            im = Image.fromarray(arr).resize((tw, th))
            x, y = (k % cols) * tw, (k // cols) * (th + 20)
            sheet.paste(im, (x, y + 20))
            draw.text((x + 5, y + 4), f'sample {k} (frame {k * 10})', fill='white')
        sheet.save(out / 'pose_overlay.jpg', quality=90)
    print('WROTE', out / 'pose_raw.json', out / 'pose_overlay.jpg')


if __name__ == '__main__':
    main()
