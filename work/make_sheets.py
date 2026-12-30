#!/usr/bin/env python3
"""Build the review sheets + the broadcast MP4 from the new captures."""
import glob
import json
import os
import re
import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw

OUT = Path('work/outputs')
FULL = OUT / 'neymar_full_360_blend'
ANGLES = OUT / 'neymar_all_angles'
FRONT = OUT / 'broadcast_front'
VIDEO = 'work/assets/Neymar Step Overs vs Bayern - NoxFut (1080p_ h264_ mute).mp4'
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
POSE = json.loads((OUT / 'pose_raw.json').read_text())


def write_mp4(frames, path, fps=30):
    h, w = frames[0].shape[:2]
    cmd = [FFMPEG, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
           '-s', f'{w}x{h}', '-r', str(fps), '-i', '-', '-an', '-c:v', 'libx264',
           '-pix_fmt', 'yuv420p', '-crf', '20', str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    assert p.wait() == 0
    print('WROTE', path, len(frames), 'frames', f'{w}x{h}')


def grid(rows, path, label_rows=None, label_cols=None, pad=22, bg='#141a21'):
    """rows: list of list of PIL images."""
    tw, th = rows[0][0].size
    W = len(rows[0]) * tw + (len(rows[0]) + 1) * 4
    Hh = len(rows) * (th + pad) + 4
    sheet = Image.new('RGB', (W, Hh), bg)
    d = ImageDraw.Draw(sheet)
    for r, row in enumerate(rows):
        y = r * (th + pad) + 4
        if label_rows:
            d.text((6, y + 3), label_rows[r], fill='#cfd8e3')
        for c, im in enumerate(row):
            x = 4 + c * (tw + 4)
            sheet.paste(im, (x, y + pad))
            if r == 0 and label_cols:
                d.text((x + 4, y + 3), label_cols[c], fill='#cfd8e3')
    sheet.save(path, quality=88)
    print('WROTE', path, sheet.size)


def capture_index(dirpath):
    by = {}
    for f in sorted(glob.glob(str(Path(dirpath) / 'f*.png'))):
        m = re.match(r'f(\d+)\.\d+_(.+)\.png', os.path.basename(f))
        by.setdefault(int(m.group(1)), {})[m.group(2)] = f
    return by


def main():
    # ---------- full 360 contact sheet: 8 azimuths x 12 evenly spaced frames
    idx = capture_index(FULL)
    frames = sorted(idx)
    picks = [frames[i] for i in np.linspace(0, len(frames) - 1, 12).round().astype(int)]
    angles = sorted(next(iter(idx.values())).keys(), key=lambda n: (('az' in n) is False, n))
    rows, labels = [], []
    for a in angles:
        row = [Image.open(idx[f][a]).convert('RGB') for f in picks]
        rows.append(row)
        labels.append(a)
    grid(rows, OUT / 'full_360_contact_sheet.jpg', label_rows=labels,
         label_cols=[f'f{f}' for f in picks])

    # ---------- 26-angle sample
    aidx = capture_index(ANGLES)
    aframes = sorted(aidx)
    target = aframes[len(aframes) // 3]           # ~frame 48
    tiles = [(a, Image.open(aidx[target][a]).convert('RGB')) for a in sorted(aidx[target])]
    cols = 7
    rows2 = []
    for i in range(0, len(tiles), cols):
        chunk = tiles[i:i + cols]
        rows2.append([im for _, im in chunk] + [Image.new('RGB', tiles[0][1].size, '#141a21')] * (cols - len(chunk)))
    grid(rows2, OUT / f'sample_26_angles_frame{target}.jpg',
         label_cols=[a for a, _ in tiles[:cols]])
    old = OUT / 'sample_26_angles_frame48.jpg'
    if target != 48 and old.exists():
        old.unlink()

    # ---------- source vs retarget comparison sheet
    cap = cv2.VideoCapture(VIDEO)
    picks = [frames[i] for i in np.linspace(0, len(frames) - 1, 8).round().astype(int)]
    tiles = []
    for f in picks:
        src = min(230, (f - 1) * 2)
        cap.set(cv2.CAP_PROP_POS_FRAMES, src)
        ok, bgr = cap.read()
        if not ok:
            continue
        x0, y0, x1, y1 = POSE['frames'][src]['bbox']
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        s = max(x1 - x0, y1 - y0) * 1.22
        crop = bgr[int(cy - s / 2):int(cy + s / 2), int(cx - s / 2):int(cx + s / 2)]
        crop = cv2.resize(crop, (260, 260))
        ren = Image.open(idx[f]['az000p0_el15p0']).convert('RGB').resize((260, 260))
        pair = Image.new('RGB', (528, 260), '#0e1319')
        pair.paste(Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)), (0, 0))
        pair.paste(ren, (268, 0))
        tiles.append(pair)
    cap.release()
    rows3 = [tiles[i:i + 2] for i in range(0, len(tiles), 2)]
    grid(rows3, OUT / 'comparison_sheet.jpg')

    # ---------- broadcast mp4 from the 640px front capture
    fidx = capture_index(FRONT)
    fkeys = sorted(fidx)
    angle = sorted(fidx[fkeys[0]].keys())[0]
    frs = [np.array(Image.open(fidx[f][angle]).convert('RGB')) for f in fkeys]
    write_mp4(frs, OUT / 'neymar_stepovers_broadcast.mp4')


if __name__ == '__main__':
    main()
