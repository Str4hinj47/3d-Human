#!/usr/bin/env python3
"""Build the preview MP4s.

 * neymar_stepovers_broadcast.mp4  – clean 640x640 render, broadcast camera direction
 * neymar_stepovers_comparison.mp4 – original Neymar crop | 3D rig, side by side
 * neymar_stepovers_front.mp4       – 640x640 broadcast-direction render (legacy name)

Renders are read from the high-res single-angle capture (`broadcast_front`, 640 px) and
fall back to the matching azimuth of the full 8-angle capture (`neymar_full_360_blend`).
"""
import json, subprocess
from pathlib import Path
import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path('work')
OUT = ROOT / 'outputs'
CAP = OUT / 'neymar_full_360_blend'
HI = OUT / 'broadcast_front'          # 640 px, az 0 / el 15
VIDEO = ROOT / 'assets/Neymar Step Overs vs Bayern - NoxFut (1080p_ h264_ mute).mp4'
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

FRONT_ANGLE = 'az000p0_el15p0'        # camera at -Y looking +Y = the broadcast direction
PANEL = 576                           # per-panel size of the comparison video

report = json.loads((CAP / 'animation_report.json').read_text())
frames = report['frames_captured']
angles = [a['name'] for a in report['angles']]
assert FRONT_ANGLE in angles


def render_path(bf):
    hi = HI / f'f{bf:08.3f}_cam_0_15.png'
    if hi.exists():
        return hi
    return CAP / f'f{bf:08.3f}_{FRONT_ANGLE}.png'


pose = json.loads((OUT / 'pose_raw.json').read_text())
cap = cv2.VideoCapture(str(VIDEO))
src_frames = {}
for i in range(0, 231, 2):
    cap.set(cv2.CAP_PROP_POS_FRAMES, i)
    ok, bgr = cap.read()
    if ok:
        src_frames[i] = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
cap.release()


def crop_subject(img, bbox, pad=1.45, size=320):
    x0, y0, x1, y1 = bbox
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    s = max((x1 - x0) * pad, (y1 - y0) * pad)
    xa, ya = int(max(0, cx - s / 2)), int(max(0, cy - s / 2))
    xb, yb = int(min(img.shape[1], cx + s / 2)), int(min(img.shape[0], cy + s / 2))
    return np.array(Image.fromarray(img[ya:yb, xa:xb]).resize((size, size), Image.LANCZOS))


def write_mp4(frame_list, out_path, fps=30, crf=18):
    h, w = frame_list[0].shape[:2]
    cmd = [FFMPEG, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
           '-s', f'{w}x{h}', '-r', str(fps), '-i', '-', '-an', '-c:v', 'libx264',
           '-pix_fmt', 'yuv420p', '-crf', str(crf), '-movflags', '+faststart', str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in frame_list:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    assert proc.wait() == 0, 'ffmpeg failed'
    print(f'  {out_path.name}: {w}x{h}, {len(frame_list)} frames, {out_path.stat().st_size/1024:.0f} KB')


front_frames, compare_frames = [], []
for bf in frames:
    render = Image.open(render_path(bf)).convert('RGB')
    front_frames.append(np.array(render))

    src_i = min(230, int(round(bf * 2)))
    if src_i in src_frames and pose['frames'][src_i]['detected']:
        orig = crop_subject(src_frames[src_i], pose['frames'][src_i]['bbox'], size=PANEL)
    else:
        orig = np.zeros((PANEL, PANEL, 3), np.uint8)
    rig = np.array(render.resize((PANEL, PANEL), Image.LANCZOS))

    bar = 34
    pair = Image.new('RGB', (PANEL * 2 + 10, PANEL + bar), '#101820')
    pair.paste(Image.fromarray(orig), (0, bar))
    pair.paste(Image.fromarray(rig), (PANEL + 10, bar))
    d = ImageDraw.Draw(pair)
    d.text((10, 10), f'Neymar #10 — broadcast  t={src_i/60:.2f}s', fill='#dfe9f2')
    d.text((PANEL + 20, 10), f'3D rig retarget — frame {int(bf)}/116', fill='#6ee7ff')
    compare_frames.append(np.array(pair))

write_mp4(front_frames, OUT / 'neymar_stepovers_front.mp4')
write_mp4(front_frames, OUT / 'neymar_stepovers_broadcast.mp4')
write_mp4(compare_frames, OUT / 'neymar_stepovers_comparison.mp4')
print(f'comparison & front MP4s written from {len(frames)} frames '
      f'({"broadcast_front (640px)" if (HI / f"f{frames[0]:08.3f}_cam_0_15.png").exists() else "neymar_full_360_blend"})')
