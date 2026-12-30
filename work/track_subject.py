#!/usr/bin/env python3
"""Identity-locked subject tracker + top-down landmark extraction.

Why this exists
---------------
Every previous pass ran MediaPipe once per full frame. BlazePose is a *one-person*
detector: on each frame it returns whichever person its detector scores highest. In this
clip Neymar is surrounded by a red-shirted defender, Davies (#19) in the foreground and a
goalkeeper, all of whom are sometimes larger or more frontal than he is. So the landmarks
we fitted the rig to were not always Neymar's -- measured on the existing pass, the
shoulder width collapses to 18 px on frames 198-204 while the body height stays >320 px,
which is a skeleton folded onto the wrong subject. No amount of smoothing fixes that; the
rig is being asked to reproduce a body that changes person mid-shot.

What this does
--------------
1. Camera compensation: phase correlation between consecutive frames, so a fast pan does
   not look like subject motion.
2. Appearance tracking: normalised cross-correlation of the *torso* patch taken from a
   reference frame, searched over a small window and several scales, with a velocity
   prediction. The torso is used because it barely deforms, unlike arms and legs.
3. Identity check: the fraction of navy (PSG) pixels inside the matched torso, versus red
   (Bayern). A frame whose matched patch is red is rejected rather than trusted.
4. Top-down landmarks: the pose network runs on a 512x512 crop of that box instead of the
   full 1080p frame, so the body is ~3x larger in the network input.

Rejected frames are marked, not silently kept: the solver interpolates them.
"""
import argparse
import json
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np


def navy_fraction(bgr):
    """Fraction of jersey-ish pixels that are blue (PSG) rather than red (Bayern)."""
    if bgr.size == 0:
        return 0.0, 0.0
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0].astype(np.int16), hsv[..., 1], hsv[..., 2]
    sat = (s > 70) & (v > 35)
    blue = sat & ((h > 95) & (h < 135))
    red = sat & (((h < 12) | (h > 168)))
    tot = max(int(sat.sum()), 1)
    return float(blue.sum()) / tot, float(red.sum()) / tot


def torso_patch(frame, box, ref=False):
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    h = y1 - y0
    if h < 40:
        return None
    return frame[y0 + int(0.16 * h): y0 + int(0.42 * h), x0:x1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', required=True)
    ap.add_argument('--pose', default='work/outputs/pose_raw.json')
    ap.add_argument('--reference-frame', type=int, default=0)
    ap.add_argument('--out-track', default='work/outputs/subject_track.json')
    ap.add_argument('--out-pose', default='work/outputs/pose_subject.json')
    ap.add_argument('--out-strip', default='work/outputs/subject_track.jpg')
    ap.add_argument('--size', type=int, default=512)
    ap.add_argument('--min-score', type=float, default=0.35)
    ap.add_argument('--no-pose', action='store_true')
    args = ap.parse_args()

    src = json.loads(Path(args.pose).read_text())
    boxes = {f['frame']: f['bbox'] for f in src['frames'] if f.get('bbox')}

    cap = cv2.VideoCapture(args.video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # ---- pass 1: identity-locked boxes -------------------------------------------
    cap.set(cv2.CAP_PROP_POS_FRAMES, args.reference_frame)
    ok, ref_frame = cap.read()
    bb = boxes.get(args.reference_frame)
    if ok is None or not bb:
        raise SystemExit('no usable reference box')
    # pose_raw.json stores bbox in *pixels*; older passes stored it normalised
    sc = 1.0 if max(bb) > 2.0 else float(max(W, H))
    rx0, ry0 = int(bb[0] * sc), int(bb[1] * sc)
    rx1, ry1 = int(bb[2] * sc), int(bb[3] * sc)
    ref_torso = torso_patch(ref_frame, [rx0, ry0, rx1, ry1])
    ref_navy, ref_red = navy_fraction(ref_torso)
    print(f'reference torso: navy={ref_navy:.2f} red={ref_red:.2f} box={rx0,ry0,rx1,ry1}')

    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    box = np.array([rx0, ry0, rx1, ry1], np.float32)   # x0,y0,x1,y1
    vel = np.zeros(2, np.float32)
    prev_gray = None
    track = []
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        gray = cv2.cvtColor(cv2.resize(frame, (480, 270)), cv2.COLOR_BGR2GRAY).astype(np.float32)
        dx = dy = 0.0
        if prev_gray is not None:
            (dx, dy), _ = cv2.phaseCorrelate(prev_gray, gray)
            dx *= W / 480.0; dy *= H / 270.0
        prev_gray = gray

        if i == 0:
            box = np.array([rx0, ry0, rx1, ry1], np.float32)
            score, navy, red = 1.0, ref_navy, ref_red
        else:
            pred = np.clip(box + np.concatenate([vel, vel]) + np.array([dx, dy, dx, dy], np.float32),
                           0, max(W, H))
            bw, bh = box[2] - box[0], box[3] - box[1]
            best = (-9e9, None, None, 0.0, 0.0)
            for s in (0.90, 1.0, 1.10, 1.22):
                pw, ph = int(bw * s), int(bh * s)
                if pw < 45 or ph < 90:
                    continue
                th_ = max(12, int(ph * 0.26))
                tmpl = cv2.resize(ref_torso, (pw, th_))
                pad = 70
                cx = (pred[0] + pred[2]) / 2.0
                top = pred[1]
                sx0 = int(max(0, cx - pw / 2 - pad)); sy0 = int(max(0, top + 0.16 * ph - pad))
                sx1 = int(min(W, cx + pw / 2 + pad)); sy1 = int(min(H, top + 0.42 * ph + pad))
                win = frame[sy0:sy1, sx0:sx1]
                if win.shape[0] <= tmpl.shape[0] + 2 or win.shape[1] <= tmpl.shape[1] + 2:
                    continue
                r = cv2.matchTemplate(win, tmpl, cv2.TM_CCOEFF_NORMED)
                _, mx, _, loc = cv2.minMaxLoc(r)
                px, py = sx0 + loc[0], sy0 + loc[1]
                cand = np.array([px, py - 0.16 * ph, px + pw, py - 0.16 * ph + ph], np.float32)
                cand = np.clip(cand, 0, W)
                nv, rd = navy_fraction(torso_patch(frame, cand))
                good = mx + 0.45 * nv - 0.55 * rd
                if good > best[0]:
                    best = (good, cand, mx, nv, rd)
            score, cand, mx, navy, red = best
            if cand is None:                       # nothing matched: coast, do not learn from it
                box = pred
                vel = vel * 0.6
                score, navy, red = 0.0, 0.0, 0.0
            else:
                step = cand[:2] - box[:2]
                vel = 0.5 * vel + 0.5 * step
                n = float(np.linalg.norm(vel))
                if n > 60:                          # a subject cannot jump 60 px/frame
                    vel *= 60.0 / n
                box = cand
                score = mx
        track.append({'frame': i, 'box': [float(v) for v in box],
                      'score': float(score), 'navy': float(navy), 'red': float(red),
                      'cam': [float(dx), float(dy)]})
        i += 1

    # mark the frames whose subject is not the navy-shirted player
    ok_flags = []
    for t in track:
        good = (t['score'] >= args.min_score) and (t['red'] <= 0.55) \
            and (t['navy'] >= max(0.06, ref_navy * 0.45))
        ok_flags.append(bool(good))
    print(f'identity-locked frames: {sum(ok_flags)}/{len(track)}')
    Path(args.out_track).write_text(json.dumps({'video': args.video, 'ref_navy': ref_navy,
                                                'ref_red': ref_red, 'frames': track}))

    # ---- pass 2: top-down landmarks on the locked boxes ---------------------------
    if not args.no_pose:
        pose = mp.solutions.pose.Pose(static_image_mode=True, model_complexity=1,
                                      min_detection_confidence=0.25, smooth_landmarks=False)
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        out_frames = []
        i = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            x0, y0, x1, y1 = [int(round(v)) for v in track[i]['box']]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            side = max(x1 - x0, y1 - y0) * 1.45
            side = int(min(max(side, 300), max(W, H)))
            x0 = int(np.clip(cx - side / 2, 0, W - side)); y0 = int(np.clip(cy - side / 2, 0, H - side))
            crop = frame[y0:y0 + side, x0:x0 + side]
            res = pose.process(cv2.cvtColor(cv2.resize(crop, (args.size, args.size),
                                                       interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2RGB))
            if res.pose_landmarks and ok_flags[i]:
                l2 = [[p.x * side / W + x0 / W, p.y * side / H + y0 / H, p.z * side / W, p.visibility]
                      for p in res.pose_landmarks.landmark]
                l3 = [[p.x, p.y, p.z, p.visibility] for p in res.pose_world_landmarks.landmark] \
                    if res.pose_world_landmarks else []
                xs = [q[0] for q in l2]; ys = [q[1] for q in l2]
                out_frames.append({'frame': i, 'time': i / fps, 'detected': True,
                                   'visible_fraction': float(np.mean([q[3] > 0.5 for q in l2])),
                                   'bbox': [min(xs), min(ys), max(xs), max(ys)],
                                   'landmarks_2d': l2, 'landmarks_3d': l3, 'cropped': True})
            else:
                out_frames.append({'frame': i, 'time': i / fps, 'detected': False,
                                   'visible_fraction': 0.0, 'bbox': [], 'landmarks_2d': [],
                                   'landmarks_3d': [], 'rejected': not ok_flags[i]})
            i += 1
        pose.close()
        Path(args.out_pose).write_text(json.dumps({'source': args.video, 'fps': fps, 'width': W,
                                                   'height': H, 'frame_count': len(out_frames),
                                                   'stage': 'identity-locked top-down',
                                                   'frames': out_frames}))
        det = sum(f['detected'] for f in out_frames)
        print(f'WROTE {args.out_pose}  detected={det}/{len(out_frames)}')

    # ---- verification strip ------------------------------------------------------
    from PIL import Image, ImageDraw
    want = np.linspace(0, len(track) - 1, 20).astype(int)
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    tiles = []
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i in set(want.tolist()):
            t = track[i]
            x0, y0, x1, y1 = [int(v) for v in t['box']]
            c = (0, 255, 0) if ok_flags[i] else (0, 0, 255)
            cv2.rectangle(frame, (x0, y0), (x1, y1), c, 3)
            if 'landmarks_2d' in locals() and False:
                pass
            im = Image.fromarray(cv2.cvtColor(cv2.resize(frame, (320, 180)), cv2.COLOR_BGR2RGB))
            d = ImageDraw.Draw(im)
            d.text((4, 3), f"f{i} n{t['navy']:.2f} r{t['red']:.2f} s{t['score']:.2f}", fill=(255, 255, 0))
            tiles.append(im)
        i += 1
    cols = 5; rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * 320, rows * 180))
    for k, t in enumerate(tiles):
        sheet.paste(t, ((k % cols) * 320, (k // cols) * 180))
    sheet.save(args.out_strip, quality=88)
    print(f'WROTE {args.out_strip}')


if __name__ == '__main__':
    main()
