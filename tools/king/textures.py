"""Pictures for the king's castle: python tools/king/textures.py <Poly Haven assets> <work folder> <app folder>

Stone, plaster and wood are Poly Haven scans (CC0), shifted in colour so that they belong together; the roofs are drawn here.
"""
import glob
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

SRC, WORK, APP = sys.argv[1:4]
rng = np.random.default_rng(3)


def scan(name, kind):
    file = glob.glob(f'{SRC}/{name}/2k/**/*{kind}*', recursive=True)[0]
    return np.asarray(Image.open(file).convert('RGB').resize((1024, 1024), Image.LANCZOS), float) / 255


def save(name, colour, normal):
    for tail, a in (('', colour), ('_n', normal)):
        im = Image.fromarray((np.clip(a, 0, 1) * 255).round().astype(np.uint8))
        im.save(f'{WORK}/{name}{tail}.png')
        im.save(f'{APP}/{name}{tail}.webp', quality=82, method=6)


def shift(name, grey, tint, gain):
    """Towards grey, times a tint."""
    a = scan(name, 'diff')
    l = a @ [0.3, 0.55, 0.15]
    return (l[..., None] * grey + a * (1 - grey)) * np.array(tint) * gain


for name, src, grey, tint, gain in (
        ('stone', 'castle_wall_slates', 0.45, (1.04, 1.0, 0.92), 1.22), ('block', 'medieval_blocks_05', 0.62, (1.0, 0.98, 0.93), 0.86),
        ('plaster', 'white_plaster_02', 0.7, (1.0, 1.0, 1.0), 1.45), ('timber', 'rough_wood', 0.35, (0.86, 0.72, 0.58), 0.72),
        ('planks', 'weathered_planks', 0.2, (1.1, 1.0, 0.88), 1.5), ('paving', 'monastery_stone_floor', 0.5, (1.02, 1.0, 0.95), 1.35),
        ('cloth', 'rough_linen', 1.0, (1, 1, 1), 1.25)):
    save(name, shift(src, grey, tint, gain), scan(src, 'nor_gl'))


def roof(name, rows, across, round_, base, spread):
    """Rows of slates or tiles, each over the one below it."""
    n = 1024
    y, x = np.mgrid[0:n, 0:n] / n
    r = (1 - y) * rows
    row = np.floor(r).astype(int) % rows
    down = 1 - (r % 1)  # 0 at the upper edge that is covered, 1 at the free lower edge
    u = x * across + (row % 2) * 0.5
    col = np.floor(u).astype(int) % across
    s = (u % 1) - 0.5
    tone, lift, slip = rng.random((rows, across)), rng.random((rows, across)), rng.random((rows, across))
    on = (down < 0.93 - round_ * (2 * s) ** 2 * 0.35 - 0.07 * slip[row, col]) & (np.abs(s) < 0.475)
    blur = lambda k: nd.gaussian_filter(rng.standard_normal((n, n)), k, mode='wrap')
    height = np.where(on, 0.35 + 0.5 * down + 0.16 * lift[row, col] - 0.5 * round_ * (2 * s) ** 2, 0.12)
    height = nd.gaussian_filter(height, 1.1, mode='wrap') + blur(1.6) * 0.05
    gy, gx = np.gradient(height * 26)
    k = np.stack([-gx, gy, np.ones_like(gx)], 2)
    k /= np.linalg.norm(k, axis=2, keepdims=True)
    blot = blur(26) * 60
    v = (0.72 + spread * (tone[row, col] - 0.5) + 0.07 * blot + 0.07 * blur(1.2)) * np.where(on, 1, 0.35) * (0.8 + 0.25 * down)
    moss = np.clip(blot - 0.8, 0, 1)[..., None] * 0.5
    save(name, v[..., None] * (np.array(base) * (1 - moss) + np.array([0.40, 0.44, 0.2]) * moss), k * 0.5 + 0.5)


roof('slate', 12, 9, 0.0, (0.52, 0.57, 0.64), 0.42)
roof('tile', 10, 12, 1.0, (0.86, 0.78, 0.72), 0.45)
