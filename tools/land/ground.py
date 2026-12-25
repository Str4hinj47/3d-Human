"""What covers the ground, as pictures: python tools/land/ground.py <Poly Haven assets folder> <app folder>

ground.webp and ground-n.webp hold five square textures below each other (meadow, wood, rock, track, snow);
small.webp holds the low plants side by side, drawn here: a fern frond, a daisy, a buttercup and a dry stalk.
"""
import math
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ASSETS, OUT = sys.argv[1:3]
SIZE = 1024
LAYERS = ['leafy_grass', 'forrest_ground_01', 'rock_boulder_dry', 'rocky_trail', 'snow_02']


def strip(part, name, quality):
    sheet = Image.new('RGB', (SIZE, SIZE * len(LAYERS)))
    for i, layer in enumerate(LAYERS):
        sheet.paste(Image.open(f'{ASSETS}/{layer}/1k/{layer}_{part}_1k.jpg').convert('RGB').resize((SIZE, SIZE), Image.LANCZOS), (0, i * SIZE))
    sheet.save(f'{OUT}/{name}.webp', quality=quality, method=6)
    print(name, [np.round(((np.asarray(sheet)[i * SIZE:(i + 1) * SIZE] / 255.0) ** 2.2).mean((0, 1)), 3).tolist() for i in range(len(LAYERS))])


strip('diff', 'ground', 80)
strip('nor_gl', 'ground-n', 82)

rng = np.random.default_rng(4)
W, H, K = 128, 256, 4  # drawn four times as large
sheet = Image.new('RGBA', (W * 4, H))


def cell(i, back, draw):
    c = Image.new('RGBA', (W * K, H * K), back + (0,))
    draw(ImageDraw.Draw(c))
    sheet.paste(c.resize((W, H), Image.LANCZOS), (W * i, 0))


def shade(c, k):
    return tuple(int(min(255, x * k)) for x in c) + (255,)


def fern(d):
    w, h = W * K, H * K
    for n in range(25):
        t = n / 25
        y = h * (0.97 - 0.94 * t)
        reach = w * 0.47 * math.sin(math.pi * min(1, 0.16 + t * 0.9)) ** 0.8 * (1 - t * 0.55)
        for side in (-1, 1):
            tip = (w / 2 + side * reach, y - reach * 0.42)
            root = h * 0.0125 * (1 - t * 0.55)
            for m in range(9):
                a, b = m / 9, (m + 1.25) / 9
                at = lambda u: (w / 2 + (tip[0] - w / 2) * u, y + (tip[1] - y) * u)
                p, q = at(a), at(b)
                thick = root * (1 - a * 0.8)
                c = shade((66, 98, 34), 0.75 + 0.35 * rng.random() + 0.2 * t)
                d.polygon([p, (q[0], q[1] - thick), (q[0] + side * 3, q[1]), (q[0], q[1] + thick)], fill=c)
    d.line([(w / 2, h), (w / 2, h * 0.03)], fill=(96, 104, 48, 255), width=7)


def stem(d, colour, top, lean=0):
    w, h = W * K, H * K
    d.line([(w / 2, h), (w / 2 + lean * 0.4, (h + top) / 2), (w / 2 + lean, top)], fill=colour, width=9)


def leaves(d, colour, count):
    w, h = W * K, H * K
    for _ in range(count):
        a = (rng.random() - 0.5) * 2.0
        n = h * (0.14 + 0.18 * rng.random())
        x, y = w / 2 + math.sin(a) * n, h - math.cos(a) * n
        s = 15 + rng.random() * 12
        mx, my = (w / 2 + x) / 2, (h + y) / 2
        d.polygon([(w / 2, h), (mx - math.cos(a) * s, my - math.sin(a) * s), (x, y), (mx + math.cos(a) * s, my + math.sin(a) * s)], fill=shade(colour, 0.8 + 0.4 * rng.random()))


def daisy(d):
    w = W * K
    leaves(d, (74, 100, 38), 9)
    for x, y, r in ((0, 190, 105), (-110, 420, 78)):
        stem(d, (92, 116, 50, 255), y, x)
        for n in range(17):
            a = n / 17 * 2 * math.pi
            e = (w / 2 + x + math.cos(a) * r, y + math.sin(a) * r * 0.62)
            s = r * 0.13
            d.polygon([(w / 2 + x, y), (e[0] - math.sin(a) * s, e[1] + math.cos(a) * s), (e[0] + math.cos(a) * s, e[1] + math.sin(a) * s), (e[0] + math.sin(a) * s, e[1] - math.cos(a) * s)], fill=shade((226, 224, 214), 0.86 + 0.14 * rng.random()))
        d.ellipse([w / 2 + x - r * 0.27, y - r * 0.2, w / 2 + x + r * 0.27, y + r * 0.2], fill=(214, 160, 26, 255))


def buttercup(d):
    w = W * K
    leaves(d, (66, 98, 36), 12)
    for x, y, r in ((40, 160, 62), (-90, 330, 52), (120, 430, 44)):
        stem(d, (84, 112, 46, 255), y, x)
        for n in range(5):
            a = n / 5 * 2 * math.pi + 0.4
            c = (w / 2 + x + math.cos(a) * r * 0.5, y + math.sin(a) * r * 0.36)
            d.ellipse([c[0] - r * 0.52, c[1] - r * 0.4, c[0] + r * 0.52, c[1] + r * 0.4], fill=shade((232, 188, 22), 0.85 + 0.2 * rng.random()))
        d.ellipse([w / 2 + x - r * 0.2, y - r * 0.15, w / 2 + x + r * 0.2, y + r * 0.15], fill=(178, 132, 18, 255))


def stalk(d):
    h = H * K
    for x in (-120, -40, 60, 150):
        top = h * (0.12 + 0.2 * rng.random())
        stem(d, (168, 146, 92, 255), top, x)
        for n in range(26):
            y = top + n * 9
            k = 1 - abs(n - 9) / 20
            cx = W * K / 2 + x * (1 - n * 0.012)
            for side in (-1, 1):
                d.line([(cx, y + 14), (cx + side * 26 * k, y - 16)], fill=shade((186, 160, 104), 0.8 + 0.35 * rng.random()), width=9)


cell(0, (66, 98, 34), fern)
cell(1, (120, 128, 90), daisy)
cell(2, (110, 118, 36), buttercup)
cell(3, (168, 146, 92), stalk)
sheet.save(f'{OUT}/small.webp', quality=88, method=6, exact=True)
