"""The parts the king's castle and city are built from: walls, towers, gates, halls, houses, gear. See build.py.

Axes are the app's: x east, y up, z south, metres. Everything is gathered as sheets of points; build.py hands them to Blender.
"""
import math
import random

import numpy as np

rnd = random.Random(7)
pi = math.pi
V = lambda *a: np.array(a, float)

# metres of wall to one repeat of each picture
TILE = dict(stone=3.4, block=3.2, slate=2.4, tile=2.4, plaster=3.0, timber=1.6, planks=2.0, paving=3.6, iron=1.0, steel=1.0, dark=1.0, cloth=1.2, glass=1.0, gold=1.0)
DARK = (0.03, 0.028, 0.026)

# ---------------------------------------------------------------- shapes
soups = {}  # (group, material) -> sheets
group = ['castle']
where = [(0.0, 0.0, 0.0, 0.0)]  # x, y, z and turn of what is being built


def use(name):
    group[0] = name


def put(p):
    x, y, z, a = where[-1]
    p = np.asarray(p, float)
    c, s = math.cos(a), math.sin(a)
    return np.stack([p[..., 0] * c + p[..., 2] * s + x, p[..., 1] + y, -p[..., 0] * s + p[..., 2] * c + z], -1)


class at:
    """What is built within stands at x, y, z, turned by `turn` radians (0: its front looks to +z)."""

    def __init__(self, x, z, turn=0.0, y=0.0):
        self.new = (*put(V(x, y, z)), where[-1][3] + turn)

    def __enter__(self):
        where.append(self.new)

    def __exit__(self, *_):
        where.pop()


def around(*turns):
    """Each side of something in turn."""
    for t in turns or (0, pi / 2, pi, -pi / 2):
        with at(0, 0, t):
            yield t


def patch(mat, grid, uv, tint=1.0):
    """A sheet of points [rows, columns, 3]; seen from the side where rows run up and columns to the right."""
    soups.setdefault((group[0], mat), []).append((put(grid), np.asarray(uv, float), np.broadcast_to(np.asarray(tint, float), 3)))


def quad(mat, a, b, c, d, tint=1.0, cell=2.6):
    """Corners against the clock: a bottom left, b bottom right, c top right, d top left."""
    a, b, c, d = (np.asarray(p, float) for p in (a, b, c, d))
    n = max(1, int(math.ceil(max(np.linalg.norm(b - a), np.linalg.norm(c - d)) / cell)))
    m = max(1, int(math.ceil(max(np.linalg.norm(d - a), np.linalg.norm(c - b)) / cell)))
    s, t = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, m + 1))
    s, t = s[..., None], t[..., None]
    g = (a * (1 - s) + b * s) * (1 - t) + (d * (1 - s) + c * s) * t
    w = put(g)
    across = put(b) - put(a)
    across /= np.linalg.norm(across) + 1e-9
    up = np.cross(np.cross(across, put(d) - put(a)), across)
    up /= np.linalg.norm(up) + 1e-9
    patch(mat, g, np.stack([w @ across, w @ up], -1) / TILE[mat], tint)


def both(mat, *q, tint=1.0, under=0.6):
    """A thin sheet seen from both sides."""
    quad(mat, *q, tint)
    a, b, c, d = q
    quad(mat, b, a, d, c, np.asarray(tint) * under)


def box(mat, x0, x1, y0, y1, z0, z1, tint=1.0, skip='b', cell=2.6):
    """`skip`: faces left out, of l r f k (back) t b."""
    f = {'f': ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), 'k': ((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)),
         'r': ((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)), 'l': ((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)),
         't': ((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)), 'b': ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))}
    for name, q in f.items():
        if name not in skip:
            quad(mat, *q, tint, cell)


def beam(mat, p, q, w, d, tint=1.0):
    """A square bar from p to q, w wide and d deep."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    n = (q - p) / np.linalg.norm(q - p)
    side = np.cross(n, V(0, 0, 1) if abs(n[2]) < 0.9 else V(0, 1, 0))
    side /= np.linalg.norm(side)
    front = np.cross(side, n)
    a, b = side * w / 2, front * d / 2
    ring = [b - a, a + b, a - b, -a - b]
    for i in range(4):
        r, s = ring[i], ring[(i + 1) % 4]
        quad(mat, p + s, p + r, q + r, q + s, tint, 4)
    quad(mat, q + a + b, q - a + b, q - a - b, q + a - b, tint, 4)
    quad(mat, p - a + b, p + a + b, p + a - b, p - a - b, tint, 4)


def drum(mat, x, z, rings, sides=24, tint=1.0, arc=(0, 2 * pi)):
    """Round about x, z: rings of (radius, height) from below; the outside is seen (the inside, with the arc reversed)."""
    a = np.linspace(arc[0], arc[1], sides + 1)
    k = TILE[mat]
    for (r0, y0), (r1, y1) in zip(rings, rings[1:]):
        m = max(1, int(math.ceil(math.hypot(r1 - r0, y1 - y0) / 2.8)))
        t = np.linspace(0, 1, m + 1)[:, None]
        r, y = r0 + (r1 - r0) * t, y0 + (y1 - y0) * t
        g = np.stack([x + np.sin(a) * r, np.broadcast_to(y, (m + 1, sides + 1)), z + np.cos(a) * r], -1)
        turns = max(1, round(max(r0, r1) * abs(arc[1] - arc[0]) / k))
        run = t * math.hypot(r1 - r0, y1 - y0) + (y0 if abs(r1 - r0) < 1 else 0)
        patch(mat, g, np.stack([np.broadcast_to(np.linspace(0, turns, sides + 1), (m + 1, sides + 1)), np.broadcast_to(run / k, (m + 1, sides + 1))], -1), tint)


def disc(mat, x, y, z, r, sides=24, tint=1.0):
    a = np.linspace(0, 2 * pi, sides + 1)
    g = np.stack([np.stack([x + np.sin(a) * q, np.full(sides + 1, y), z + np.cos(a) * q], -1) for q in (r, r * 0.5, 0.01)])
    patch(mat, g, g[..., [0, 2]] / TILE[mat], tint)


# ---------------------------------------------------------------- what is solid and what bears a man
boxes, rounds, floors, spots = [], [], [], {}


def solid(x0, x1, y0, y1, z0, z1, kind='stone'):
    p = put(V((x0 + x1) / 2, 0, (z0 + z1) / 2))
    boxes.append([round(float(v), 3) for v in (p[0], p[2], (x1 - x0) / 2, (z1 - z0) / 2, where[-1][3], y0 + where[-1][1], y1 + where[-1][1])] + [kind])


def pillar(x, z, r, y0, y1, kind='stone'):
    p = put(V(x, 0, z))
    rounds.append([round(float(v), 3) for v in (p[0], p[2], r, y0, y1)] + [kind])


def floor(x0, x1, z0, z1, ya, yb=None):
    """Something to stand on: `ya` high at x0 and `yb` at x1."""
    p = put(V((x0 + x1) / 2, 0, (z0 + z1) / 2))
    y = where[-1][1]
    floors.append([round(float(v), 3) for v in (p[0], p[2], (x1 - x0) / 2, (z1 - z0) / 2, where[-1][3], ya + y, (ya if yb is None else yb) + y)])


def spot(name, x, z, y=0.0, face=0.0):
    p = put(V(x, y, z))
    spots.setdefault(name, []).append([round(float(v), 2) for v in (p[0], p[1], p[2], face + where[-1][3])])


# ---------------------------------------------------------------- masonry
def merlons(mat, x0, x1, y, z0, z1, wide=1.5, gap=0.95, high=0.95):
    n = max(1, round((x1 - x0 + gap) / (wide + gap)))
    pitch = (x1 - x0 + gap) / n
    for i in range(n):
        a = x0 + i * pitch
        b = a + pitch - gap
        t = 0.9 + 0.2 * rnd.random()
        box(mat, a, b, y, y + high, z0, z1, t)
        box('block', a - 0.07, b + 0.07, y + high, y + high + 0.16, z0 - 0.07, z1 + 0.07, 0.82 * t)


def slit(x, y, z, high=1.5):
    """An arrow loop in a wall that looks to +z."""
    box('block', x - 0.42, x + 0.42, y - 0.2, y + high + 0.2, z - 0.05, z + 0.07, 1.0, 'bk')
    quad('dark', (x - 0.09, y, z + 0.09), (x + 0.09, y, z + 0.09), (x + 0.09, y + high, z + 0.09), (x - 0.09, y + high, z + 0.09), DARK)
    y += high * 0.55
    quad('dark', (x - 0.26, y, z + 0.092), (x + 0.26, y, z + 0.092), (x + 0.26, y + 0.14, z + 0.092), (x - 0.26, y + 0.14, z + 0.092), DARK)


def curtain(long, high, thick, door=None, gaps=(), foot=-8.0, grand=True, stone='stone', slits=9.0):
    """A wall along x from 0 to `long`, its outside to +z, with a walk along the top.
    `door`: (from, to, height) of a way through; `gaps`: (from, to) where the inner parapet is open."""
    h = thick / 2
    for a, b, y0 in [(0, long, foot)] if not door else [(0, door[0], foot), (door[1], long, foot), (door[0], door[1], door[2])]:
        box(stone, a, b, y0, high, -h, h, 1.0, '' if y0 > foot else 'b')
        solid(a, b, y0, high, -h, h)
    if door:
        a, b, top = door
        for s in (a, b):  # dressed stone round it
            box('block', s - 0.4 * (s == a), s + 0.4 * (s == b), 0, top, h - 0.05, h + 0.14, 1.0, 'bk')
        box('block', a - 0.4, b + 0.4, top, top + 0.55, h - 0.05, h + 0.16, 1.0, 'k')
        box('paving', a, b, -0.4, 0.05, -h - 0.4, h + 0.4)
    # a battered foot, except in front of a door
    out, rise = (1.5, 3.2) if grand else (0.5, 1.2)
    for a, b in [(0, long)] if not door else [(0, door[0] - 0.4), (door[1] + 0.4, long)]:
        quad('block', (a, foot, h + out), (b, foot, h + out), (b, 0, h + out), (a, 0, h + out), 0.8)
        quad('block', (a, 0, h + out), (b, 0, h + out), (b, rise, h + 0.02), (a, rise, h + 0.02), 0.92)
    out = 0.55 if grand else 0.0
    if grand:  # corbels carry a parapet that stands out, so that stones can be dropped
        box('block', 0, long, high - 2.2, high - 1.95, h, h + 0.12, 0.95, 'k')
        n = int(long / 1.15)
        for i in range(n):
            x = (i + 0.5) * long / n
            box('block', x - 0.2, x + 0.2, high - 0.95, high - 0.32, h, h + 0.3, 0.8, 'k', 9)
            box('block', x - 0.2, x + 0.2, high - 0.5, high, h, h + 0.6, 0.86, 'k', 9)
    box(stone, 0, long, high - 0.02, high + 1.05, h + out - 0.5, h + out + 0.06, 1.0, '')
    solid(0, long, high, high + 1.9, h + out - 0.5, h + out)
    merlons(stone, 0.3, long - 0.3, high + 1.05, h + out - 0.5, h + out + 0.06)
    inner = [0, *[v for g in gaps for v in g], long]
    for a, b in zip(inner[::2], inner[1::2]):
        if b - a > 0.2:
            box(stone, a, b, high - 0.02, high + 0.85, -h, -h + 0.38, 0.95, '')
            solid(a, b, high, high + 0.85, -h, -h + 0.38)
    quad('paving', (0, high + 0.03, h), (long, high + 0.03, h), (long, high + 0.03, -h), (0, high + 0.03, -h), 0.95)
    floor(0, long, -h, h + out - 0.4, high)
    n = int(long / slits)
    for i in range(n):
        x = (i + 0.5) * long / n
        if not door or not door[0] - 2 < x < door[1] + 2:
            slit(x, high * 0.52, h)
    n = int(long / 18) + 1
    for i in range(1, n if grand else 0):  # flat buttresses break up the length
        x = i * long / n
        if not door or not door[0] - 2.5 < x < door[1] + 2.5:
            box(stone, x - 1.1, x + 1.1, foot, high - 2.4, h, h + 0.7, 0.97, 'bk')
            quad('block', (x - 1.1, high - 2.4, h + 0.7), (x + 1.1, high - 2.4, h + 0.7), (x + 1.1, high - 1.6, h), (x - 1.1, high - 1.6, h), 0.9)


def along(x0, z0, x1, z1, **k):
    """A wall between two points, its outside to the right of someone walking from the second to the first."""
    with at(x0, z0, math.atan2(-(z1 - z0), x1 - x0)):
        curtain(math.hypot(x1 - x0, z1 - z0), **k)


def tower(x, z, r, high, roof=None, foot=-8.0, stone='stone', sides=28, grand=True, flag=False, loops=3, face=0.0, batter=None):
    """`roof`: how steep its spire is, for its width; without one its top is a fighting deck."""
    out = 0.5 if grand else 0.12
    b = batter if batter is not None else 1.6 if grand else 0.5
    drum('block', x, z, [(r + b, foot), (r + b, 0), (r + 0.02, 3.6 if grand else 1.4)], sides, 0.88)
    drum(stone, x, z, [(r, foot), (r, high - 1.2)], sides)
    for y in (high * 0.36, high * 0.68):
        drum('block', x, z, [(r, y - 0.05), (r + 0.16, y), (r + 0.16, y + 0.24), (r, y + 0.34)], sides, 0.95)
    drum('block', x, z, [(r, high - 1.25), (r + out, high - 0.25), (r + out, high)], sides, 0.9)
    if grand:
        n = int(r * 5)
        for i in range(n):
            with at(x, z, i / n * 2 * pi):
                box('block', -0.18, 0.18, high - 1.35, high - 0.3, r - 0.1, r + out + 0.06, 0.78, 'kb', 9)
    drum(stone, x, z, [(r + out, high), (r + out, high + 1.05)], sides)
    drum(stone, x, z, [(r + out - 0.5, high), (r + out - 0.5, high + 1.05)], sides, 0.9, (2 * pi, 0))
    disc('paving', x, high + 0.02, z, r + out - 0.4, sides)
    n = max(6, round(2 * pi * r / 2.5))
    for i in range(n):
        with at(x, z, (i + 0.5) / n * 2 * pi):
            w = pi * r / n * 0.6
            box(stone, -w, w, high + 1.0, high + 2.0, r + out - 0.52, r + out + 0.05, 0.92 + 0.14 * rnd.random())
            box('block', -w - 0.07, w + 0.07, high + 2.0, high + 2.15, r + out - 0.6, r + out + 0.12, 0.8)
    for i in range(loops):
        for k, y in enumerate((high * 0.2, high * 0.48, high * 0.8)):
            with at(x, z, face + (i - (loops - 1) / 2) * 0.95 + (k % 2) * 0.25):
                if y > 2.5:
                    slit(0, y, r - 0.02)
    pillar(x, z, r + 0.25, foot, high + (1.9 if roof is None else 6))
    if roof:
        q = r - 0.9
        drum(stone, x, z, [(q, high), (q, high + 3.0)], sides)
        for i in range(8):
            with at(x, z, i * pi / 4):
                box('block', -0.5, 0.5, high + 0.9, high + 2.5, q - 0.1, q + 0.07, 1.0, 'bk')
                quad('dark', (-0.32, high + 1.05, q + 0.09), (0.32, high + 1.05, q + 0.09), (0.32, high + 2.3, q + 0.09), (-0.32, high + 2.3, q + 0.09), DARK)
        top = high + 2.9 + r * roof
        drum('timber', x, z, [(q + 0.95, high + 2.55), (q, high + 2.8)][::-1], sides, 0.6, (2 * pi, 0))
        drum('slate', x, z, [(q + 0.95, high + 2.6), (q * 0.62, high + 2.9 + r * roof * 0.36), (0.05, top)], sides)
        drum('gold', x, z, [(0.12, top - 0.3), (0.2, top), (0.05, top + 0.5), (0.03, top + 1.4)], 8)
        spot('vane', x, z, top + 0.5)
    elif flag:
        drum('timber', x, z, [(0.11, high), (0.06, high + 7)], 8)
        spot('flag', x, z, high + 6.8)


def arch(mat, x0, x1, top, z0, z1, spring, tint=1.0):
    """What is over a round-headed way through, up to `top`, with dressed stones round it."""
    r, mid = (x1 - x0) / 2, (x0 + x1) / 2
    a = np.linspace(pi, 0, 15)
    line = np.stack([mid + np.cos(a) * r, spring + np.sin(a) * r], 1)
    k = 1.14
    f = lambda x, y: (mid + (x - mid) * k, spring + (y - spring) * k)
    for (xa, ya), (xb, yb) in zip(line, line[1:]):
        quad(mat, (xa, ya, z1), (xb, yb, z1), (xb, top, z1), (xa, top, z1), tint, 6)
        quad(mat, (xb, yb, z0), (xa, ya, z0), (xa, top, z0), (xb, top, z0), tint, 6)
        quad('block', (xa, ya, z0), (xb, yb, z0), (xb, yb, z1), (xa, ya, z1), tint * 0.8, 3)
        (xc, yc), (xd, yd) = f(xa, ya), f(xb, yb)
        z, y = z1 + 0.09, z0 - 0.09
        quad('block', (xa, ya, z), (xb, yb, z), (xd, yd, z), (xc, yc, z), 1.05, 6)
        quad('block', (xb, yb, y), (xa, ya, y), (xc, yc, y), (xd, yd, y), 1.05, 6)
        quad('block', (xc, yc, z), (xd, yd, z), (xd, yd, z1), (xc, yc, z1), 0.9, 6)
        quad('block', (xc, yc, z0), (xd, yd, z0), (xd, yd, y), (xc, yc, y), 0.9, 6)
    for x, s in ((x0, -1), (x1, 1)):
        p, q = sorted((x, x + s * r * 0.14))
        box('block', p, q, 0, spring, z1 - 0.02, z1 + 0.09, 1.05, 'bk')
        box('block', p, q, 0, spring, z0 - 0.09, z0 + 0.02, 1.05, 'bf')


def window(x, y, w, h, z, glass='glass'):
    """Two lights under a round head, in a wall that looks to +z."""
    r = w / 2
    box('block', x - r - 0.22, x + r + 0.22, y - 0.25, y, z - 0.05, z + 0.24, 1.0, 'k')
    for s in (-1, 1):
        box('block', x + s * (r + 0.11) - 0.13, x + s * (r + 0.11) + 0.13, y, y + h, z - 0.05, z + 0.12, 1.0, 'bk')
    a = np.linspace(pi, 0, 9)
    f = lambda t, k, d: (x + math.cos(t) * k, y + h + math.sin(t) * k, z + d)
    for p, q in zip(a, a[1:]):
        quad('block', f(p, r * 0.98, 0.12), f(q, r * 0.98, 0.12), f(q, r + 0.24, 0.12), f(p, r + 0.24, 0.12), 1.0, 9)
        quad(glass, (x - 0.01, y + h, z + 0.03), (x + 0.01, y + h, z + 0.03), f(q, r, 0.03), f(p, r, 0.03), 0.8, 9)
    quad(glass, (x - r, y, z + 0.03), (x + r, y, z + 0.03), (x + r, y + h, z + 0.03), (x - r, y + h, z + 0.03), 0.8)
    box('block', x - 0.08, x + 0.08, y, y + h + r * 0.9, z, z + 0.1, 1.0, 'bk')


def steps(x0, x1, z0, z1, y0, y1, n, mat='block'):
    """Stairs that climb from x0 to x1."""
    for i in range(n):
        a, b = sorted((x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n))
        box(mat, a, b, y0, y0 + (y1 - y0) * (i + 1) / n, z0, z1, 0.93 + 0.1 * rnd.random(), 'b' + ('l' if x1 < x0 else 'r'), 3)
    parts = 9
    for i in range(1, parts):
        a, b = sorted((x0 + (x1 - x0) * i / parts, x0 + (x1 - x0) * (i + 1) / parts))
        solid(a, b, y0, y0 + (y1 - y0) * i / parts - 0.12, z0, z1)
    floor(*((x0, x1, z0, z1, y0, y1) if x1 > x0 else (x1, x0, z0, z1, y1, y0)))


def gable(mat, w, d, eaves, ridge, over=0.55, thick=0.22, tint=1.0, gablemat=None, gtint=1.0):
    """A roof over w (x) by d (z), its ridge along z."""
    rise = ridge - eaves
    k = rise / (w / 2)
    z0, z1 = -d / 2 - over, d / 2 + over
    for s in (-1, 1):
        n = V(s * rise, w / 2, 0) / math.hypot(rise, w / 2) * thick
        lo, hi, up = V(s * (w / 2 + over), eaves - over * k, 0), V(0, ridge, 0), V(0, n[1], 0)
        f, g = V(0, 0, z1 if s > 0 else z0), V(0, 0, z0 if s > 0 else z1)
        quad(mat, lo + n + f, lo + n + g, hi + up + g, hi + up + f, tint)
        quad('planks', lo + g, lo + f, hi + f, hi + g, 0.55)
        quad('timber', lo + f, lo + g, lo + n + g, lo + n + f, 0.6)
        for z, turn in ((z1, s < 0), (z0, s > 0)):
            q = [lo + (0, -0.12, z), hi + (0, -0.12, z), hi + up + (0, 0.03, z), lo + n + (0, 0.03, z)]
            quad('timber', *(q if turn else [q[1], q[0], q[3], q[2]]), 0.7)
    if gablemat:
        for z, turn in ((d / 2, 0), (-d / 2, 1)):
            q = [(-w / 2, eaves, z), (w / 2, eaves, z), (0.01, ridge - 0.02, z), (-0.01, ridge - 0.02, z)]
            quad(gablemat, *(q if not turn else [q[1], q[0], q[3], q[2]]), gtint)


def doorway(x, w, h, z, mat='planks'):
    r = w / 2
    for s in (-1, 1):
        a, b = sorted((x + s * r, x + s * (r + 0.35)))
        box('block', a, b, 0, h - r, z - 0.05, z + 0.22, 1.05, 'bk')
    quad(mat, (x - r, 0, z + 0.05), (x + r, 0, z + 0.05), (x + r, h - r, z + 0.05), (x - r, h - r, z + 0.05), 0.85, 1.2)
    a = np.linspace(pi, 0, 11)
    f = lambda t, k, d: (x + math.cos(t) * k, h - r + math.sin(t) * k, z + d)
    for p, q in zip(a, a[1:]):
        quad('block', f(p, r, 0.22), f(q, r, 0.22), f(q, r + 0.35, 0.22), f(p, r + 0.35, 0.22), 1.05, 9)
        quad('block', f(p, r, 0.0), f(q, r, 0.0), f(q, r, 0.22), f(p, r, 0.22), 0.8, 9)
        quad(mat, (x - 0.01, h - r, z + 0.05), (x + 0.01, h - r, z + 0.05), f(q, r, 0.05), f(p, r, 0.05), 0.85, 9)
    for y in (0.5, h * 0.36, h * 0.64):
        box('iron', x - r + 0.06, x + r - 0.06, y, y + 0.1, z + 0.05, z + 0.08, 0.6, 'k')
    box('block', x - r - 0.5, x + r + 0.5, -0.2, 0.12, z, z + 0.7, 0.95)


def hall(w, d, eaves, ridge, wall='stone', roof='slate', windows=4, tall=3.2):
    """A stone building with its gables to +z and -z, and its door to +z."""
    box(wall, -w / 2, w / 2, -0.5, eaves, -d / 2, d / 2, 1.0, 'bt')
    box('block', -w / 2 - 0.2, w / 2 + 0.2, -0.5, 0.9, -d / 2 - 0.2, d / 2 + 0.2, 0.9, 'b')
    box('block', -w / 2 - 0.14, w / 2 + 0.14, eaves - 0.35, eaves, -d / 2 - 0.14, d / 2 + 0.14, 0.95, '')
    gable(roof, w, d, eaves, ridge, 0.7, 0.3, 1.0, wall)
    solid(-w / 2, w / 2, -1, (eaves + ridge) / 2, -d / 2, d / 2)
    for _ in around(pi / 2, -pi / 2):
        for i in range(windows):
            window(((i + 0.5) / windows - 0.5) * d, eaves * 0.42, 1.5, min(tall, eaves * 0.5 - 1.1), w / 2)
        for i in range(windows + 1):
            x = (i / windows - 0.5) * (d - 1.2)
            box('block', x - 0.45, x + 0.45, -0.5, eaves * 0.62, w / 2, w / 2 + 1.1, 0.95, 'bk')
            quad('block', (x - 0.45, eaves * 0.62, w / 2 + 1.1), (x + 0.45, eaves * 0.62, w / 2 + 1.1), (x + 0.45, eaves * 0.86, w / 2), (x - 0.45, eaves * 0.86, w / 2), 0.9)
    doorway(0, 2.4, 3.6, d / 2 + 0.2)
    window(0, eaves * 0.75, 2.0, (ridge - eaves) * 0.35, d / 2)


def steeple(half, high, top, belfry, wall='stone'):
    """A square church tower with bells behind the openings."""
    box(wall, -half, half, -1, high, -half, half, 1.0, 'bt')
    solid(-half, half, -1, high + 5, -half, half)
    for _ in around():
        window(0, belfry, half * 0.6, 3.0, half, 'dark')
        window(0, high * 0.38, 1.2, 2.4, half)
        for s in (-1, 1):
            box('block', s * (half - 0.2) - 0.5, s * (half - 0.2) + 0.5, -1, high - 2, half - 0.2, half + 0.5, 0.95, 'bk')
        e = half + 0.5
        quad('slate', (-e, high, e), (e, high, e), (0.05, top, 0.05), (-0.05, top, 0.05))
    box('block', -half - 0.3, half + 0.3, high - 0.5, high + 0.1, -half - 0.3, half + 0.3, 0.95, '')
    drum('gold', 0, 0, [(0.12, top - 0.4), (0.2, top), (0.04, top + 1.6)], 8)


# ---------------------------------------------------------------- houses
def frame(w, y0, y1, z, posts, tint):
    """Timbers on a wall that looks to +z."""
    for i in range(posts + 1):
        x = -w / 2 + i * w / posts
        box('timber', max(-w / 2, x - 0.11), min(w / 2, x + 0.11), y0, y1, z, z + 0.07, tint, 'bkt', 4)
    for y in (y0, y1 - 0.2):
        box('timber', -w / 2 - 0.05, w / 2 + 0.05, y, y + 0.2, z, z + 0.09, tint, 'k', 4)
    for i in (0, posts - 1):
        a, b = -w / 2 + i * w / posts, -w / 2 + (i + 1) * w / posts
        p, q = (V(a, y0 + 0.2), V(b, y1 - 0.2)) if i else (V(b, y0 + 0.2), V(a, y1 - 0.2))
        n = V(q[1] - p[1], p[0] - q[0]) / np.linalg.norm(q - p) * 0.09
        f = [(*(p + n), z + 0.05), (*(q + n), z + 0.05), (*(q - n), z + 0.05), (*(p - n), z + 0.05)]
        quad('timber', *f, tint, 9)


def pane(x, y, w, h, z, shutters, tint):
    box('timber', x - w / 2 - 0.09, x + w / 2 + 0.09, y - 0.1, y + h + 0.09, z, z + 0.1, tint, 'k', 4)
    quad('glass', (x - w / 2, y, z + 0.112), (x + w / 2, y, z + 0.112), (x + w / 2, y + h, z + 0.112), (x - w / 2, y + h, z + 0.112), 0.6)
    box('timber', x - 0.03, x + 0.03, y, y + h, z + 0.1, z + 0.14, tint, 'bk', 4)
    box('timber', x - w / 2, x + w / 2, y + h * 0.5 - 0.03, y + h * 0.5 + 0.03, z + 0.1, z + 0.14, tint, 'k', 4)
    if shutters is not None:
        for s in (-1, 1):
            a, b = sorted((x + s * (w / 2 + 0.09), x + s * (w * 1.05 + 0.09)))
            box('planks', a, b, y - 0.04, y + h + 0.04, z + 0.06, z + 0.13, shutters, 'k', 4)


PLASTER = [(1.0, 0.95, 0.84), (0.98, 0.86, 0.66), (0.93, 0.78, 0.66), (0.86, 0.86, 0.8), (1.0, 0.9, 0.72), (0.8, 0.7, 0.58)]
ROOF = [(1.0, 0.62, 0.46), (0.92, 0.55, 0.42), (0.78, 0.56, 0.46), (0.68, 0.6, 0.55), (0.9, 0.7, 0.5)]
SHUTTER = [(0.55, 0.8, 0.75), (0.95, 0.5, 0.42), (0.7, 0.85, 0.55), (1.0, 0.8, 0.5), None]
AWNING = [(0.8, 0.25, 0.2), (0.85, 0.7, 0.35), (0.35, 0.45, 0.6), (0.4, 0.5, 0.3)]


def house(w, d, levels, seed, shop=False):
    """Stone below, timber and plaster above, each storey a little further out than the one below. The front looks to +z."""
    r = random.Random(seed)
    skin, wood, shut = r.choice(PLASTER), 0.62 + 0.35 * r.random(), r.choice(SHUTTER)
    y = 2.75 + 0.3 * r.random()
    low = r.choice(['stone', 'block', 'plaster'])
    f = d / 2
    box(low, -w / 2, w / 2, -0.6, y, -f, f, skin if low == 'plaster' else 1.0, 'bt', 3)
    solid(-w / 2 - 0.2, w / 2 + 0.2, -1, y + 2.6 * (levels - 1) + 2.5, -f - 0.2, f + 0.2, 'wood')
    x = r.choice([-1, 1]) * w * 0.24
    box('block', x - 0.75, x + 0.75, -0.2, 2.35, f - 0.02, f + 0.1, 0.95, 'bk')
    quad('planks', (x - 0.52, 0.05, f + 0.12), (x + 0.52, 0.05, f + 0.12), (x + 0.52, 2.1, f + 0.12), (x - 0.52, 2.1, f + 0.12), shut or 0.8, 1.2)
    box('block', x - 0.8, x + 0.8, -0.3, 0.1, f, f + 0.6, 0.9)
    if shop:
        a, b = -x - w * 0.2, -x + w * 0.2
        box('planks', a, b, 0.85, 0.95, f, f + 0.7, 0.9, '')
        quad('dark', (a, 0.95, f + 0.02), (b, 0.95, f + 0.02), (b, 2.1, f + 0.02), (a, 2.1, f + 0.02), DARK)
        both('cloth', (a - 0.2, 2.15, f + 1.3), (b + 0.2, 2.15, f + 1.3), (b + 0.2, 2.6, f), (a - 0.2, 2.6, f), tint=r.choice(AWNING))
    else:
        pane(-x, 1.0, 0.95, 0.95, f, shut, wood)
    for t in around(pi / 2, -pi / 2, pi):
        half, deep = (d, w / 2) if t != pi else (w, f)
        if r.random() < 0.75:
            pane((r.random() - 0.5) * half * 0.5, 1.1, 0.7, 0.8, deep, shut, wood)
    a, b, h = w / 2, f, 2.55
    for i in range(1, levels):
        a, b = a + 0.13, b + 0.32
        box('plaster', -a, a, y, y + h, -b, b, skin, 't', 3)
        n = int(w / 0.9)
        for k in range(n):  # the ends of the floor's beams
            q = ((k + 0.5) / n * 2 - 1) * a
            box('timber', q - 0.09, q + 0.09, y - 0.2, y, b - 0.7, b + 0.06, wood, 'k', 4)
        for t in around():
            half, deep = (2 * a, b) if abs(t) != pi / 2 else (2 * b, a)
            posts = max(3, round(half / 1.5))
            frame(half, y, y + h, deep, posts, wood)
            for k in range(1, posts - 1, 2):
                if r.random() < 0.85:
                    pane(-half / 2 + (k + 0.5) * half / posts, y + 0.85, 0.65, 1.0, deep + 0.03, shut if r.random() < 0.8 else None, wood)
        y += h
    ridge = y + 2 * a * (0.5 + 0.18 * r.random())
    h = ridge - y
    gable('tile', 2 * a, 2 * b, y, ridge, 0.5, 0.2, r.choice(ROOF), 'plaster', skin)
    for _ in around(0, pi):
        box('timber', -0.1, 0.1, y, ridge - 0.25, b, b + 0.07, wood, 'bkt', 4)
        box('timber', -a * 0.52, a * 0.52, y + h * 0.45, y + h * 0.45 + 0.18, b, b + 0.07, wood, 'k', 4)
        if h > 3:
            pane(0.62, y + 0.4, 0.6, 0.75, b + 0.02, None, wood)
    if r.random() < 0.85:
        x, z = r.choice([-1, 1]) * a * 0.44, (r.random() - 0.5) * b
        box('block', x - 0.4, x + 0.4, y, ridge + 0.9, z - 0.4, z + 0.4, 0.85)
        box('stone', x - 0.5, x + 0.5, ridge + 0.9, ridge + 1.1, z - 0.5, z + 0.5, 0.8, '')
        if r.random() < 0.35:
            spot('smoke', x, z, ridge + 1.1)


# ---------------------------------------------------------------- gear
def barrel(x, z, y=0.0):
    drum('planks', x, z, [(0.27, y), (0.35, y + 0.3), (0.36, y + 0.5), (0.27, y + 0.92)], 12, 0.9)
    disc('planks', x, y + 0.9, z, 0.27, 12, 0.7)
    for r, k in ((0.32, 0.12), (0.335, 0.66)):
        drum('iron', x, z, [(r, y + k), (r, y + k + 0.1)], 12, 0.6)
    pillar(x, z, 0.34, y, y + 0.9, 'wood')


def crate(x, z, s=0.8, turn=0.0, y=0.0):
    h = s / 2
    with at(x, z, turn, y):
        box('planks', -h, h, 0, s, -h, h, 1.0, 'b')
        for _ in around():
            for a in (-1, 1):
                p, q = sorted((a * h, a * (h - 0.09)))
                box('timber', p, q, 0, s, h, h + 0.03, 0.85, 'bk', 4)
            for a in (0, s - 0.09):
                box('timber', -h, h, a, a + 0.09, h, h + 0.035, 0.85, 'bk', 4)
        solid(-h, h, 0, s, -h, h, 'wood')


def hay(x, z, r=1.3):
    drum('cloth', x, z, [(r, 0), (r * 1.05, 0.7), (r * 0.75, 1.5), (0.05, 2.1)], 14, (0.95, 0.76, 0.36))
    pillar(x, z, r, 0, 1.6, 'wood')


def well(x, z):
    drum('block', x, z, [(1.15, -0.5), (1.15, 0.95), (0.85, 0.95)], 18, 0.95)
    drum('stone', x, z, [(0.85, 0.0), (0.85, 0.95)], 18, 0.5, (2 * pi, 0))
    disc('dark', x, 0.15, z, 0.85, 18, DARK)
    with at(x, z):
        for s in (-1, 1):
            box('timber', s - 0.09, s + 0.09, 0.9, 2.6, -0.09, 0.09, 0.8)
        beam('timber', (-1.1, 2.1, 0), (1.1, 2.1, 0), 0.16, 0.16, 0.8)
        with at(0, 0, pi / 2):
            gable('tile', 2.0, 2.3, 2.5, 3.4, 0.2, 0.08, (0.8, 0.62, 0.5))
    pillar(x, z, 1.25, -1, 1.0)


def stall(x, z, turn, c):
    with at(x, z, turn):
        for a in (-1.3, 1.3):
            for b, h in ((-0.8, 2.5), (0.9, 2.1)):
                box('timber', a - 0.05, a + 0.05, 0, h, b - 0.05, b + 0.05, 0.8)
        box('planks', -1.35, 1.35, 0.8, 0.9, -0.1, 0.8, 1.0, '')
        box('planks', -1.35, 1.35, 0.1, 0.8, 0.72, 0.78, 0.8)
        for i in range(6):  # striped
            a, b = -1.5 + i * 0.5, -1.0 + i * 0.5
            t = c if i % 2 else (0.9, 0.85, 0.72)
            both('cloth', (a, 1.95, 1.35), (b, 1.95, 1.35), (b, 2.6, -1.0), (a, 2.6, -1.0), tint=t)
            both('cloth', (a, 1.72, 1.36), (b, 1.72, 1.36), (b, 1.95, 1.35), (a, 1.95, 1.35), tint=t)
        for i in range(7):
            t = rnd.choice([(0.8, 0.35, 0.15), (0.75, 0.6, 0.2), (0.4, 0.55, 0.2), (0.6, 0.2, 0.15)])
            drum('cloth', -1.1 + i * 0.37, 0.15 + 0.3 * rnd.random(), [(0.1, 0.9), (0.15, 1.0), (0.04, 1.12)], 8, t)
        solid(-1.4, 1.4, 0, 1.0, -0.2, 0.85, 'wood')


def wheel(r):
    """Upright in the x-y plane, its middle at 0."""
    a = np.linspace(0, 2 * pi, 17)
    i = r - 0.1
    f = lambda t, k, z: (math.cos(t) * k, math.sin(t) * k, z)
    for p, q in zip(a, a[1:]):
        quad('timber', f(p, i, 0.045), f(p, r, 0.045), f(q, r, 0.045), f(q, i, 0.045), 0.75, 9)
        quad('timber', f(p, r, -0.045), f(p, i, -0.045), f(q, i, -0.045), f(q, r, -0.045), 0.75, 9)
        quad('iron', f(p, r, 0.045), f(p, r, -0.045), f(q, r, -0.045), f(q, r, 0.045), 0.6, 9)
        quad('timber', f(q, i, 0.045), f(q, i, -0.045), f(p, i, -0.045), f(p, i, 0.045), 0.6, 9)
    for n in range(4):
        t = n * pi / 4 + 0.2
        beam('timber', f(t + pi, r - 0.06, 0), f(t, r - 0.06, 0), 0.06, 0.05, 0.8)
    box('timber', -0.09, 0.09, -0.09, 0.09, -0.12, 0.12, 0.7, '')


def cart(x, z, turn):
    with at(x, z, turn):
        box('planks', -0.8, 0.8, 0.72, 0.8, -1.3, 1.3, 0.9, '')
        for s in (-1, 1):
            box('planks', s * 0.8 - 0.03, s * 0.8 + 0.03, 0.75, 1.25, -1.3, 1.3, 0.85, '')
            beam('timber', (s * 0.55, 0.72, 1.2), (s * 0.5, 0.25, 3.0), 0.09, 0.09, 0.8)
            with at(s * 0.95, -0.1, pi / 2, 0.62):
                wheel(0.62)
        box('planks', -0.8, 0.8, 0.75, 1.2, -1.33, -1.27, 0.85, '')
        drum('cloth', 0, -0.2, [(0.72, 0.8), (0.65, 1.3), (0.1, 1.6)], 10, (0.95, 0.76, 0.36))
        solid(-1.05, 1.05, 0, 1.3, -1.35, 1.4, 'wood')
