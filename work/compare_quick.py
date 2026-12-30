#!/usr/bin/env python3
"""Quick side-by-side check: broadcast frame vs the same frame of the 3D retarget."""
import glob
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

CAP = Path('work/outputs/checkcmp')
VIDEO = 'work/assets/Neymar Step Overs vs Bayern - NoxFut (1080p_ h264_ mute).mp4'
OUT = Path('work/outputs/compare_quick.jpg')
POSE = json.loads(Path('work/outputs/pose_raw.json').read_text())
ANGLE = sys.argv[1] if len(sys.argv) > 1 else 'cam_0_12'


def crop_subject(img, bbox, pad=1.25, size=300):
    x0, y0, x1, y1 = bbox
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    s = max((x1 - x0), (y1 - y0)) * pad
    xa, ya = int(max(0, cx - s / 2)), int(max(0, cy - s / 2))
    xb, yb = int(min(img.shape[1], cx + s / 2)), int(min(img.shape[0], cy + s / 2))
    c = img[ya:yb, xa:xb]
    return np.array(Image.fromarray(c).resize((size, size)))


def main():
    files = sorted(glob.glob(str(CAP / 'f*.png')))
    by = {}
    for f in files:
        m = re.match(r'f(\d+)\.\d+(.*)', os.path.basename(f)[:-4])
        by.setdefault(int(m.group(1)), {})[m.group(2).lstrip('_')] = f
    frames = sorted(by)
    cap = cv2.VideoCapture(VIDEO)
    tiles = []
    for fr in frames:
        src = int(round((fr - 1) * 2))
        cap.set(cv2.CAP_PROP_POS_FRAMES, src)
        ok, bgr = cap.read()
        if not ok:
            continue
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        box = POSE['frames'][src]['bbox'] if POSE['frames'][src]['detected'] else [700, 200, 1300, 900]
        orig = crop_subject(rgb, box)
        ren = np.array(Image.open(by[fr][ANGLE]).convert('RGB').resize((300, 300)))
        tile = Image.new('RGB', (608, 326), '#171e26')
        tile.paste(Image.fromarray(orig), (0, 26))
        tile.paste(Image.fromarray(ren), (308, 26))
        d = ImageDraw.Draw(tile)
        d.text((6, 8), f'source f{src} t={src/60:.2f}s', fill='white')
        d.text((314, 8), f'retarget f{fr} ({ANGLE})', fill='white')
        tiles.append(np.array(tile))
    cap.release()
    cols = 3
    rows = int(np.ceil(len(tiles) / cols))
    h, w = tiles[0].shape[:2]
    sheet = np.full((rows * h, cols * w, 3), 18, np.uint8)
    for i, t in enumerate(tiles):
        y, x = (i // cols) * h, (i % cols) * w
        sheet[y:y + h, x:x + w] = t
    cv2.imwrite(str(OUT), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR),
                [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    print('WROTE', OUT, sheet.shape)


if __name__ == '__main__':
    main()
