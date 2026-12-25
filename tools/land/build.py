"""Makes the country round the castle: python tools/land/build.py <work folder> <app folder>   (numpy, scipy, numba, pillow)

Rain carves the mountains (stream power law, solved after Braun and Willett 2013) while the ground under them rises.
The valley, the lake, the roads and the clearings are then laid into it, and light and trees worked out on top.
Axes are the app's: x east, z south, y up, metres; the castle is at 0, 0, 0 with its gate at -z.
"""
import gzip
import json
import math
import sys

import numpy as np
from numba import njit
from PIL import Image
from scipy import ndimage as nd

WORK, APP = sys.argv[1:3]
N, CELL = 2048, 4.0
SIZE = N * CELL
SUN = np.array([-0.52, 0.72, 0.47]) / math.sqrt(0.52**2 + 0.72**2 + 0.47**2)
LAKE = -27.0
LOW, HIGH = -60.0, 1240.0  # what 16 bits stretch over
START = (-372, -300)
# the places where the bouts are fought; the last one is the castle yard
SITES = [(-236, -176), (-452, 150), (150, 318), (352, -296)]
# the king's castle in the north, its middle, half its width and the level it stands on; the city lies before its gate (+z)
KING, HALF, LEVEL = (15, -660), 85, -17.0
CITY = (-75, 105, -548, -388)  # x from, x to, z from, z to: inside the city wall
ROADS = [
    [(-34, -140), (-26, -200), (4, -300), (15, -372), (15, -430), (15, -500), (15, -541)],
    [START, (-318, -258), SITES[0], (-160, -165), (-92, -178), (-34, -140), (-6, -86), (0, -44), (0, -16)],
    [SITES[0], (-290, -96), (-352, 10), (-420, 80), SITES[1]],
    [SITES[1], (-370, 210), (-250, 232), (-120, 262), (20, 300), SITES[2]],
    [SITES[2], (178, 236), (190, 120), (196, 10), (206, -110), (270, -230), SITES[3]],
    [SITES[3], (262, -276), (150, -248), (40, -206), (-34, -140)],
]
rng = np.random.default_rng(11)
axis = (np.arange(N) + 0.5) * CELL - SIZE / 2
X, Z = np.meshgrid(axis, axis)


def noise(n, cells, seed):
    """Smooth noise on an n x n grid, `cells` lumps across, about -1 to 1."""
    r = np.random.default_rng(seed)
    grid = r.standard_normal((cells + 4, cells + 4))
    at = np.linspace(1.5, cells + 1.5, n)
    return nd.map_coordinates(grid, np.meshgrid(at, at, indexing='ij'), order=3) * 0.75


def fbm(n, cells, octaves, seed, fall=0.5):
    return sum(noise(n, cells * 2**i, seed + i) * fall**i for i in range(octaves))


smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


# ------------------------------------------------------------- rain
@njit(cache=True)
def carve(h, up, fixed, stand, cell, k, m, dt, steps, creep):
    n = h.shape[0]
    total = n * n
    f, u, lock, steep = h.ravel(), up.ravel(), fixed.ravel(), stand.ravel()
    to = np.empty(total, np.int64)
    gap = np.empty(total, np.float64)
    order = np.empty(total, np.int64)
    area = np.empty(total, np.float64)
    first = np.empty(total + 1, np.int64)
    fill = np.empty(total, np.int64)
    dx = (-1, 0, 1, -1, 1, -1, 0, 1)
    dy = (-1, -1, -1, 0, 0, 1, 1, 1)
    for _ in range(steps):
        first[:] = 0
        for i in range(total):
            to[i], gap[i] = i, 1.0
            if lock[i]:
                continue
            y, x = divmod(i, n)
            best = 0.0
            for q in range(8):
                a, b = x + dx[q], y + dy[q]
                if a < 0 or b < 0 or a >= n or b >= n:
                    continue
                far = cell * (1.41421356 if dx[q] and dy[q] else 1.0)
                s = (f[i] - f[b * n + a]) / far
                if s > best:
                    best, to[i], gap[i] = s, b * n + a, far
        for i in range(total):
            first[to[i] + 1] += 1
        for i in range(total):
            first[i + 1] += first[i]
        fill[:] = first[:-1]
        givers = np.empty(total, np.int64)
        for i in range(total):
            givers[fill[to[i]]] = i
            fill[to[i]] += 1
        top = 0
        read = 0
        for i in range(total):
            if to[i] == i:
                order[top] = i
                top += 1
        while read < top:
            i = order[read]
            read += 1
            for j in range(first[i], first[i + 1]):
                g = givers[j]
                if g != i:
                    order[top] = g
                    top += 1
        area[:] = cell * cell
        for j in range(total - 1, -1, -1):
            i = order[j]
            if to[i] != i:
                area[to[i]] += area[i]
        for j in range(total):
            i = order[j]
            if lock[i]:
                continue
            f[i] += u[i] * dt
            if to[i] != i:
                c = k * area[i] ** m * dt / gap[i]
                f[i] = (f[i] + c * f[to[i]]) / (1 + c)
                f[i] = min(f[i], f[to[i]] + gap[i] * steep[i])  # anything steeper slides down
        # soil creeps downhill, and no slope stays steeper than rock can stand
        g = h.copy()
        for y in range(1, n - 1):
            for x in range(1, n - 1):
                if not fixed[y, x]:
                    lap = g[y - 1, x] + g[y + 1, x] + g[y, x - 1] + g[y, x + 1] - 4 * g[y, x]
                    h[y, x] += creep * lap
    return area.reshape(n, n)


def shape(n, before=None, steps=120):
    cell = SIZE / n
    a = (np.arange(n) + 0.5) * cell - SIZE / 2
    x, z = np.meshgrid(a, a)
    r = np.hypot(x, z * 1.08)
    wander = fbm(n, 5, 3, 40)
    edge = r + wander * 300
    rise = smooth(760, 2500, edge) * (1 - smooth(3150, 4100, r)) * (0.62 + 0.38 * smooth(-0.8, 0.9, fbm(n, 4, 3, 90)))
    rise *= 1 - 0.8 * np.exp(-((z - 0.16 * x - 260) / 520) ** 2) * (x < 0)  # the valley opens to the west
    fixed = (edge < 720) | (r > 4040)
    h = np.where(fixed, 0, rise * 120 + (fbm(n, 24, 5, 7) + 1.5) * 10) if before is None else before
    h = np.ascontiguousarray(h, np.float64)
    h[fixed] = 0
    area = carve(h, np.ascontiguousarray(rise * 2.0), np.ascontiguousarray(fixed), np.ascontiguousarray(0.4 + 0.42 * smooth(800, 2300, edge) + 0.12 * fbm(n, 40, 3, 17)), cell, 0.0115, 0.5, 10.0 if before is None else 5.0, steps, 0.02)
    return h, area


h, _ = shape(512, steps=260)
print('LAND 512', h.max())
h, _ = shape(1024, nd.zoom(h, 2, order=1) + fbm(1024, 128, 3, 21) * 5, 90)
print('LAND 1024', h.max())
h, area = shape(N, nd.zoom(h, 2, order=1) + fbm(N, 300, 3, 31) * 3, 34)
print('LAND 2048', h.max(), np.percentile(h, 90))
h *= 960 / h.max()
rough = fbm(N, 260, 3, 61)
h += (rough * 3 + fbm(N, 90, 5, 63, 0.55) * 11) * smooth(40, 330, h)  # rock is never as flat as a landslide leaves it
flow = np.clip(np.log(nd.gaussian_filter(area, 0.6) / 16) / 11, 0, 1)

# ------------------------------------------------------------- the valley
r = np.hypot(X, Z)
hills = fbm(N, 18, 4, 5, 0.45)
floor = -20 + hills * 7.5 + 13 * smooth(500, 1100, r) + 5 * noise(N, 60, 77) * 0.35
h = np.where(h > 0, floor + h * smooth(0, 60, h) ** 0.5, floor)
h = nd.gaussian_filter(h, 0.7)
soft = nd.gaussian_filter(h, 14)
near = 1 - smooth(620, 900, r)
h = h * (1 - near) + (h * 0.55 + soft * 0.45) * near
# the lake
lx, lz = X - 330, Z - 470
turn = 0.5
u, v = lx * math.cos(turn) + lz * math.sin(turn), -lx * math.sin(turn) + lz * math.cos(turn)
bowl = np.hypot(u / 250, v / 128) + noise(N, 40, 15) * 0.13 + noise(N, 90, 16) * 0.05
h = np.where(bowl < 1.9, np.minimum(h, 99) * smooth(1.0, 1.9, bowl) + (LAKE + (bowl - 1) * 16) * (1 - smooth(1.0, 1.9, bowl)), h)
h = np.where((bowl > 1.03) & (h < LAKE + 0.8), LAKE + 0.8 + (h - LAKE - 0.8) * 0.05, h)
h = np.maximum(h, LAKE - 9)
# the castle's rock
crag = np.hypot(X - 8, Z + 2) + noise(N, 70, 3) * 7
top = 1 - smooth(62, 205, crag)
h = h * (1 - top) + (np.maximum(h, -19) * 0.0) * top
h[np.hypot(X - 8, Z + 2) < 60] = 0


def curve(points, step=2.0):
    """A smooth line through the points (centripetal Catmull-Rom)."""
    p = np.array(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        for t in np.linspace(0, 1, max(2, int(np.hypot(*(c - b)) / step)), endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))
    return np.array(out + [p[-2]])


def height(p, field=None):
    f = h if field is None else field
    return nd.map_coordinates(f, [(p[:, 1] + SIZE / 2) / CELL - 0.5, (p[:, 0] + SIZE / 2) / CELL - 0.5], order=1)


for x, z in SITES:
    d = np.hypot(X - x, Z - z)
    level = max(h[d < 16].mean(), LAKE + 1.5)
    k = 1 - smooth(16, 46, d)
    h = h * (1 - k) + level * k
def away(x0, x1, z0, z1):
    """Metres outside a rectangle; negative within."""
    a, b = np.maximum(x0 - X, X - x1), np.maximum(z0 - Z, Z - z1)
    return np.where((a > 0) & (b > 0), np.hypot(a, b), np.maximum(a, b))


walls = away(KING[0] - HALF, KING[0] + HALF, KING[1] - HALF, KING[1] + HALF)
realm = np.minimum(away(KING[0] - HALF - 34, KING[0] + HALF + 34, KING[1] - HALF - 34, KING[1] + HALF + 34), away(CITY[0] - 14, CITY[1] + 14, CITY[2] - 10, CITY[3] + 14))
k = 1 - smooth(0, 80, realm)
h = h * (1 - k) + LEVEL * k
lines = [curve(p) for p in ROADS]
for line in lines:
    y = nd.gaussian_filter1d(height(line, nd.gaussian_filter(h, 1.5)), 12, mode='nearest')
    y[0], y[-1] = height(line[[0, -1]])
    y = np.maximum(nd.gaussian_filter1d(y, 3, mode='nearest'), LAKE + 1.0)
    from scipy.spatial import cKDTree
    box = np.where((X > line[:, 0].min() - 30) & (X < line[:, 0].max() + 30) & (Z > line[:, 1].min() - 30) & (Z < line[:, 1].max() + 30))
    d, i = cKDTree(line).query(np.stack([X[box], Z[box]], 1))
    k = 1 - smooth(3.5, 17, d)
    keep = np.hypot(X[box] - 8, Z[box] + 2) < 58
    k[keep] = 0
    h[box] = h[box] * (1 - k) + y[i] * k
h = np.where(realm < 0, LEVEL, h)
moat = smooth(7, 13, walls) * (1 - smooth(21, 27, walls))
h -= 7.5 * moat
# the streets
STREETS = [((-68, -430), (98, -430)), ((-68, -505), (98, -505)), ((-38, -396), (-38, -540)), ((66, -396), (66, -540)), ((-75, -468), (-105, -468)), ((-105, -468), (-128, -430)), ((-128, -430), (-110, -350)), ((-110, -350), (-26, -200))]
lines += [np.stack([np.linspace(a[i], b[i], 60) for i in (0, 1)], 1) for a, b in STREETS]
lines.append(np.array([(15 + math.cos(a) * r, -468 + math.sin(a) * r) for a in np.linspace(0, 6.28, 40) for r in (3, 7, 11, 14)]))
tree = cKDTree(np.vstack(lines))
road, _ = tree.query(np.stack([X.ravel(), Z.ravel()], 1), distance_upper_bound=60)
road = np.minimum(road, 60).reshape(N, N)
for x, z in SITES:
    road = np.minimum(road, np.maximum(0, np.hypot(X - x, Z - z) - 7.5 + noise(N, 400, 8) * 1.2))

# ------------------------------------------------------------- light
gy, gx = np.gradient(h, CELL)
slope = np.hypot(gx, gy)


@njit(cache=True)
def horizon(h, dx, dz, cell, steps, grow):
    """The steepest rise seen from every spot in one direction."""
    n = h.shape[0]
    out = np.zeros((n, n), np.float32)
    for y in range(n):
        for x in range(n):
            t, best = 1.0, -1.0
            for _ in range(steps):
                a, b = x + dx * t, y + dz * t
                if a < 0 or b < 0 or a > n - 2 or b > n - 2:
                    break
                i, j = int(a), int(b)
                p, q = a - i, b - j
                v = (h[j, i] * (1 - p) + h[j, i + 1] * p) * (1 - q) + (h[j + 1, i] * (1 - p) + h[j + 1, i + 1] * p) * q
                best = max(best, (v - h[y, x]) / (t * cell))
                t = t * grow + 0.5
            out[y, x] = best
    return out


flat = math.hypot(SUN[0], SUN[2])
sunward = horizon(h, SUN[0] / flat, SUN[2] / flat, CELL, 60, 1.03)
sun = 1 - smooth(-0.03, 0.035, np.arctan(sunward) - math.asin(SUN[1]))
sky = np.zeros((N, N))
for k in range(12):
    a = (k + 0.5) / 12 * 2 * math.pi
    sky += np.cos(np.arctan(np.maximum(0, horizon(h, math.cos(a), math.sin(a), CELL, 18, 1.25)))) ** 2 / 12

# ------------------------------------------------------------- woods
wood = smooth(-0.1, 0.55, fbm(N, 26, 4, 55, 0.55) + 0.55 * smooth(260, 620, r) - 0.62 * (1 - smooth(120, 330, r)))
wood *= (1 - smooth(330, 450, h + rough * 45)) * (1 - smooth(0.72, 1.0, slope)) * smooth(LAKE + 0.9, LAKE + 2.6, h)
wood *= smooth(4, 10, road) * smooth(12, 60, realm)
for x, z in SITES:
    wood *= smooth(18, 34, np.hypot(X - x, Z - z))
wood *= smooth(70, 120, np.hypot(X - 8, Z + 2)) * smooth(16, 40, np.hypot(X - START[0], Z - START[1]))
# the view from the start down to the castle stays open
ax, az = -START[0], -START[1]
length = math.hypot(ax, az)
along = ((X - START[0]) * ax + (Z - START[1]) * az) / length
across = np.abs((X - START[0]) * az - (Z - START[1]) * ax) / length
wood *= np.where((along > -10) & (along < length), smooth(12 + along * 0.16, 34 + along * 0.2, across), 1)

trees = []
taken = {}


def grow(count, reach, gap, least, chance, kinds):
    """Scatters `count` tries over the disc; `gap` metres apart, more of them where the wood is thick."""
    p = rng.random((count, 2)) * 2 * reach - reach
    p = p[np.hypot(*p.T) < reach]
    ix, iz = ((p + SIZE / 2) / CELL).astype(int).T
    ok = rng.random(len(p)) < chance(wood[iz, ix], ix, iz)
    for (x, z), i, j in zip(p[ok], ix[ok], iz[ok]):
        s = least + rng.random() * (1.3 - least)
        c = (int(x // 8), int(z // 8))
        if any(math.hypot(x - q[0], z - q[1]) < gap(q[2], s) for a in (-1, 0, 1) for b in (-1, 0, 1) for q in taken.get((c[0] + a, c[1] + b), ())):
            continue
        kind = kinds(i, j)
        taken.setdefault(c, []).append((x, z, s))
        trees.append((x, z, s, kind))


mix = noise(N, 34, 71) + noise(N, 120, 72) * 0.5


def kind(i, j):
    fir = smooth(-0.25, 0.5, mix[j, i] + smooth(20, 170, h[j, i]) * 1.6 + 0.05)
    if rng.random() < fir:
        return 0 if rng.random() < 0.6 else 1
    return 2 + int(rng.random() * 3)


grow(150000, 900, lambda a, b: 2.3 * (a + b), 0.62, lambda w, i, j: w**1.4, kind)
print('LAND near trees', len(trees))
near_count = len(trees)
grow(330000, 3300, lambda a, b: 3.6 * (a + b), 0.75, lambda w, i, j: np.where(np.hypot(X[j, i], Z[j, i]) > 880, w * 0.9, 0), kind)
print('LAND trees', len(trees))
# single trees and bushes in the open
open_ground = lambda w, i, j: 0.010 * (realm[j, i] > 14) * (slope[j, i] < 0.5) * (h[j, i] > LAKE + 1.2) * (road[j, i] > 6) * (np.hypot(X[j, i], Z[j, i]) > 90) * (h[j, i] < 60)
for x, z in SITES:
    road_or = np.hypot(X - x, Z - z) < 17
    road[road_or] = np.minimum(road[road_or], 5.9)
grow(110000, 850, lambda a, b: 3.0, 0.7, lambda w, i, j: open_ground(w, i, j) * 0.5 * (across[j, i] > 26), lambda i, j: 2 + int(rng.random() * 3))
bushes_from = len(trees)
grow(120000, 700, lambda a, b: 1.6, 0.6, lambda w, i, j: open_ground(w, i, j) * (2.0 + 9 * np.exp(-((w - 0.3) / 0.2) ** 2)), lambda i, j: 5 + int(rng.random() * 2))
rocks_from = len(trees)
stony = smooth(0.35, 0.8, slope) + 0.12 * smooth(0.2, 0.9, noise(N, 80, 44)) + 0.35 * np.exp(-((h - LAKE - 0.6) / 0.8) ** 2)
grow(130000, 850, lambda a, b: 1.8, 0.35, lambda w, i, j: 0.10 * stony[j, i] * (realm[j, i] > 10) * (road[j, i] > 4.5) * (np.hypot(X[j, i], Z[j, i]) > 66), lambda i, j: 8 + int(rng.random() * 6))
print('LAND bushes', rocks_from - bushes_from, 'rocks', len(trees) - rocks_from)

# Close woods along the roads, planted last so the old placements stand. The prison cart's stretch of road 2 gets a
# proper forest: trees and underbrush either side of the track, close enough that the road feels small.
roadside_from = len(trees)


def plant_along(x, z, s, k, gap):
    c = (int(x // 8), int(z // 8))
    if any(math.hypot(x - q[0], z - q[1]) < gap * (q[2] + s) for a in (-1, 0, 1) for b in (-1, 0, 1) for q in taken.get((c[0] + a, c[1] + b), ())):
        return False
    taken.setdefault(c, []).append((x, z, s))
    trees.append((x, z, s, k))
    return True


def forest_along(line, near, far, tries, seed, bushes=False, force=False):
    pts = np.asarray(line, float)
    seg = np.hypot(*(pts[1:] - pts[:-1]).T)
    starts = np.r_[0, np.cumsum(seg)[:-1]]
    total = starts[-1] + seg[-1]
    r = np.random.default_rng(seed)
    for _ in range(tries):
        d = r.random() * total
        i = min(int(np.searchsorted(starts, d, side='right') - 1), len(seg) - 1)
        if seg[i] <= 0:
            continue
        t = (d - starts[i]) / seg[i]
        p = pts[i] * (1 - t) + pts[i + 1] * t
        v = (pts[i + 1] - pts[i]) / seg[i]
        off = (near + r.random() * (far - near)) * (1 if r.random() < 0.5 else -1)
        x, z = p + np.array([-v[1], v[0]]) * off
        ix, iz = int((x + SIZE / 2) / CELL), int((z + SIZE / 2) / CELL)
        if not (0 < ix < N - 1 and 0 < iz < N - 1):
            continue
        if realm[iz, ix] < 25 or np.hypot(x - 8, z + 2) < 78 or np.hypot(x - START[0], z - START[1]) < 38:
            continue
        if -10 < along[iz, ix] < length and across[iz, ix] < 18 + along[iz, ix] * 0.12:
            continue # the view from the start stays open
        if h[iz, ix] < LAKE + 1.2 or slope[iz, ix] > 0.78:
            continue
        if not force and wood[iz, ix] < 0.16 and r.random() < 0.78:
            continue
        if bushes:
            plant_along(x, z, 0.45 + r.random() * 0.5, 5 + int(r.random() * 2), 1.7)
        else:
            plant_along(x, z, 0.72 + r.random() * 0.62, kind(ix, iz), 2.5)


cage_at = int(np.argmin(np.hypot(lines[2][:, 0] + 330, lines[2][:, 1] + 35)))
cage_line = lines[2][max(0, cage_at - 48):cage_at + 49]
forest_along(cage_line, 5, 36, 5200, 731, force=True)
forest_along(cage_line, 3.5, 20, 2600, 732, bushes=True, force=True)
for j, line in enumerate(lines[:len(ROADS)]):
    forest_along(line, 9, 58, 1900, 910 + j)
print('LAND roadside trees and bushes', len(trees) - roadside_from)

canopy = np.zeros((N, N))
for x, z, s, k in trees:
    if k < 5:
        canopy[int((z + SIZE / 2) / CELL), int((x + SIZE / 2) / CELL)] += s * s
canopy = 1 - np.exp(-nd.gaussian_filter(canopy, 1.25) * 1.9)
cover = np.maximum(canopy, wood * smooth(900, 1500, r))

# ------------------------------------------------------------- files
q = np.clip((h - LOW) / (HIGH - LOW) * 65535, 0, 65535).round().astype(np.int32)
# each value as its difference from what its neighbours lead one to expect: packs far better
guess = np.zeros_like(q)
guess[1:, 1:] = q[1:, :-1] + q[:-1, 1:] - q[:-1, :-1]
guess[0, 1:], guess[1:, 0] = q[0, :-1], q[:-1, 0]
d = ((q - guess) & 0xFFFF).astype(np.uint16)
raw = np.concatenate([(d & 255).astype(np.uint8).ravel(), (d >> 8).astype(np.uint8).ravel()]).tobytes()
open(f'{APP}/height.bin', 'wb').write(gzip.compress(raw, 9, mtime=0))
byte = lambda a: (np.clip(a, 0, 1) * 255).round().astype(np.uint8)
Image.fromarray(np.stack([byte(sun), byte(sky), byte(cover)], 2)).save(f'{APP}/light.webp', quality=92, method=6)
Image.fromarray(np.stack([byte(road / 32), byte(flow), byte(smooth(0.35, 1.0, slope))], 2)).save(f'{APP}/marks.webp', quality=94, method=6)
t = np.array(trees)
t = t[np.lexsort((np.hypot(t[:, 0], t[:, 1]), t[:, 3]))]
pack = np.zeros((len(t), 4), np.int16)
pack[:, 0], pack[:, 1] = (t[:, 0] * 9).round(), (t[:, 1] * 9).round()
pack[:, 2], pack[:, 3] = (t[:, 2] * 1000).round(), t[:, 3]
open(f'{APP}/plants.bin', 'wb').write(gzip.compress(pack.T.tobytes(), 9, mtime=0))
info = {'n': N, 'cell': CELL, 'low': LOW, 'high': HIGH, 'lake': LAKE, 'start': START, 'sites': SITES, 'king': {'at': KING, 'half': HALF, 'level': LEVEL, 'city': CITY}, 'plants': len(t),
        'roads': [[[round(float(a), 1), round(float(b), 1)] for a, b in l[::6]] for l in lines[:len(ROADS)]]}
json.dump(info, open(f'{APP}/land.json', 'w'))

# a look at it
shade = np.clip((-gx * SUN[0] - gy * SUN[2] + SUN[1]) / np.sqrt(1 + slope**2), 0, 1) * sun
gy, gx = np.gradient(h, CELL)
c = np.stack([60 + 60 * smooth(0.6, 1, slope), 80 + 30 * smooth(0.6, 1, slope), 45 + 60 * smooth(0.6, 1, slope)], 2)
snow = smooth(480, 640, h + rough * 40) * (1 - smooth(1.0, 1.35, slope))
c = c * (1 - snow[..., None]) + 215 * snow[..., None]
c = c * (1 - 0.6 * cover[..., None])
c[road < 2.2] = (170, 140, 100)
c[h < LAKE] = (40, 70, 95)
c = c * (0.35 * sky + 0.8 * shade)[..., None]
Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(f'{WORK}/map.png')
np.save(f'{WORK}/h.npy', h)
print('LAND start', height(np.array([START])), 'sites', height(np.array(SITES)), 'steepest', slope[r < 700].max(), 'top', h.max())
