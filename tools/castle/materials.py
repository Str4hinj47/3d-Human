"""Makes the armour's tiling maps: python tools/castle/materials.py <Poly Haven assets folder> <app folder>   (needs numpy, scipy, Pillow)

mail_n / mail_d: normals and shade of riveted rings, drawn here. The others are scans, made smaller.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

ASSETS, OUT = sys.argv[1:3]
os.makedirs(OUT, exist_ok=True)
N, COLS, ROWS = 1024, 8, 14
K = 2  # drawn larger, then reduced
n = N * K // 2
pitch = n / COLS
rise = n / ROWS
y, x = np.mgrid[0:n, 0:n].astype(np.float32)
height = np.full((n, n), -1.0, np.float32)
R, wire = 0.44 * pitch, 0.092 * pitch
for row in range(-2, ROWS + 2):
    for col in range(-1, COLS + 1):
        cx, cy = (col + (row % 2) * 0.5 + 0.25) * pitch, (row + 0.5) * rise
        dx, dy = x - cx, y - cy
        d = np.abs(np.hypot(dx, dy) - R)
        inside = d < wire
        lean = dy / R * (1 if row % 2 else -1) * 0.16 * pitch  # each row leans the other way
        h = np.where(inside, np.sqrt(np.maximum(0, wire ** 2 - d ** 2)) + lean, -1e9)
        rivet = np.hypot(dx - R * 0.0, dy + R) / (wire * 1.5)
        h = np.where((rivet < 1), np.maximum(h, lean + wire * 1.15 * np.sqrt(np.maximum(0, 1 - rivet ** 2))), h)
        height = np.maximum(height, h / pitch)
low = height < -0.3
height = np.where(low, -0.3, height)
smooth = nd.gaussian_filter(height, 1.2, mode='wrap')
gy, gx = np.gradient(np.pad(smooth, 2, mode='wrap') * pitch)
gx, gy = gx[2:-2, 2:-2], gy[2:-2, 2:-2]
normal = np.stack([-gx, gy, np.ones_like(gx)], -1)
normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
shade = np.clip((height + 0.3) / 0.45, 0, 1) ** 0.8
shade = 0.06 + 0.94 * shade * (1 - 0.35 * nd.gaussian_filter(low.astype(np.float32), 5, mode='wrap'))
rust = nd.gaussian_filter(np.random.default_rng(3).normal(size=(n, n)), 28, mode='wrap')
rust = np.clip(rust / rust.std() * 0.5, 0, 1)[..., None]
colour = shade[..., None] * (np.array([1.0, 0.99, 0.97]) * (1 - 0.3 * rust) + np.array([0.75, 0.52, 0.36]) * 0.3 * rust)


def save(px, name, size, quality=88):
    Image.fromarray((np.clip(px, 0, 1) * 255).astype(np.uint8)).resize((size, size), Image.LANCZOS).save(f'{OUT}/{name}.webp', quality=quality, method=6)


save(normal * 0.5 + 0.5, 'mail_n', 512, 94)
save(colour ** (1 / 2.2), 'mail_d', 512)


def scan(name, short, size, folder='1k'):
    read = lambda kind: Image.open(f'{ASSETS}/{name}/{folder}/{name}_{kind}_{folder}.jpg').convert('RGB')
    read('nor_gl').resize((size, size), Image.LANCZOS).save(f'{OUT}/{short}_n.webp', quality=90, method=6)
    read('arm').resize((size, size), Image.LANCZOS).save(f'{OUT}/{short}_r.webp', quality=82, method=6)
    tone = np.asarray(read('diff').convert('L'), np.float32) / 255
    tone = 0.8 * tone / np.maximum(0.03, nd.gaussian_filter(tone, 60, mode='wrap'))  # pattern only, colour comes from the app
    Image.fromarray((np.clip(tone, 0, 1) * 255).astype(np.uint8)).resize((size, size), Image.LANCZOS).save(f'{OUT}/{short}_d.webp', quality=82, method=6)


scan('metal_plate_02', 'steel', 512)
scan('fabric_leather_02', 'leather', 512)
scan('rough_linen', 'linen', 512)

# five tufts of grass from the foot of a scanned sheet, side by side; how bright a dot is says how solid it is
sheet = Image.open(f'{ASSETS}/grass_medium_01/1k/textures/grass_medium_01_diff_1k.jpg').convert('RGB')
strip = Image.new('RGBA', (1280, 160))
for i, box in enumerate([(205, 765, 510, 903), (603, 772, 842, 880), (28, 890, 208, 1000), (243, 908, 512, 1006), (590, 882, 808, 1016)]):
    px = np.asarray(sheet.crop(box).resize((256, 160), Image.LANCZOS), np.float32)
    alpha = np.clip((px.max(-1) - 26) / 40, 0, 1)
    solid = alpha[..., None] > 0.6
    around = nd.gaussian_filter(px * solid, (5, 5, 0)) / np.maximum(0.02, nd.gaussian_filter(solid.astype(np.float32), (5, 5, 0)))
    px = np.where(solid, px, around)  # no dark rims
    strip.paste(Image.fromarray(np.dstack([px, alpha * 255]).clip(0, 255).astype(np.uint8)), (i * 256, 0))
strip.save(f'{OUT}/../grass.webp', quality=86, method=6)
