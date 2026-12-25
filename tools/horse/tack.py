"""Saddle, cloth, bridle, loose hair and eyes fitted to the horse: blender -b -P tools/horse/tack.py -- <arabian-horse-rigged.glb> <tack.json>

Everything is laid on the horse by casting rays at its skin, in the file's own axes (y up, facing +z, metres),
and takes its bone weights from the skin below it. pack.mjs adds the result to the horse."""
import json
import struct
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

source, output = sys.argv[sys.argv.index('--') + 1:][:2]
data = open(source, 'rb').read()
size = struct.unpack('<I', data[12:16])[0]
gltf = json.loads(data[20:20 + size])
KIND = {5126: 'f4', 5125: 'u4', 5123: 'u2', 5121: 'u1'}
WIDE = {'MAT4': 16, 'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def read(i):
    a = gltf['accessors'][i]
    v = gltf['bufferViews'][a['bufferView']]
    t, k = np.dtype(KIND[a['componentType']]), WIDE[a['type']]
    start = 28 + size + v.get('byteOffset', 0) + a.get('byteOffset', 0)
    step = v.get('byteStride', t.itemsize * k)
    raw = np.frombuffer(data, 'u1', step * (a['count'] - 1) + t.itemsize * k, start)
    return np.lib.stride_tricks.as_strided(raw, (a['count'], t.itemsize * k), (step, 1)).copy().view(t).reshape(-1, k)


part = gltf['meshes'][0]['primitives'][0]
P, J, W = (read(part['attributes'][k]) for k in ('POSITION', 'JOINTS_0', 'WEIGHTS_0'))
skin = BVHTree.FromPolygons(P.tolist(), read(part['indices']).reshape(-1, 3).tolist())
tree = KDTree(len(P))
for i, p in enumerate(P):
    tree.insert(p, i)
tree.balance()
bones = [gltf['nodes'][n]['name'] for n in gltf['skins'][0]['joints']]
V = lambda *a: np.array(a, float)
unit = lambda v: v / np.linalg.norm(v)
ease = lambda t: (lambda t: t * t * (3 - 2 * t))(np.clip(t, 0, 1))


def cast(start, way, last=True, reach=0.8):
    """Where a ray leaves the horse for good (or first meets it)."""
    start, way = Vector(start), Vector(unit(V(*way)))
    found, gone = None, 0.0
    while gone < reach:
        hit, _, _, d = skin.ray_cast(start + way * gone, way, reach - gone)
        if hit is None:
            break
        found, gone = np.array(hit), gone + d + 1e-4
        if not last:
            break
    return found


def smooth(a, n, wrap=False):
    for _ in range(n):
        b = a.copy()
        b[1:-1] = a[1:-1] * 0.5 + (a[:-2] + a[2:]) * 0.25
        a = b
    return a


def evenly(line, n):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    return np.stack([np.interp(np.linspace(0, d[-1], n), d, line[:, k]) for k in range(3)], 1)


parts = []


def add(name, positions, uvs, faces, bone=None, colour=None, held=None):
    """`bone` carries all of it, or it moves with the skin next to it; `held`: only this part of the skin, a tree of its points."""
    positions = np.asarray(positions, float)
    faces = np.asarray(faces, int)
    normals = np.zeros_like(positions)
    a, b, c = (positions[faces[:, k]] for k in range(3))
    n = np.cross(b - a, c - a)
    for k in range(3):
        np.add.at(normals, faces[:, k], n)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    joints, weights = np.zeros((len(positions), 4), int), np.zeros((len(positions), 4))
    for i, p in enumerate(positions):
        if bone:
            joints[i, 0], weights[i, 0] = bones.index(bone), 1
            continue
        total = {}
        for _, near, d in (held or tree).find_n(p, 12):
            for j, w in zip(J[near], W[near]):
                total[int(j)] = total.get(int(j), 0) + float(w) / (d + 0.01)
        best = sorted(total.items(), key=lambda t: -t[1])[:4]
        s = sum(w for _, w in best)
        for k, (j, w) in enumerate(best):
            joints[i, k], weights[i, k] = j, w / s
    tone = {} if colour is None else dict(colour=np.repeat(np.asarray(colour), 3).round(3).tolist())
    parts.append(dict(**tone, name=name, position=positions.round(5).ravel().tolist(), normal=normals.round(4).ravel().tolist(), uv=np.asarray(uvs).round(4).ravel().tolist(),
                      joint=joints.ravel().tolist(), weight=weights.round(4).ravel().tolist(), index=faces.ravel().tolist()))


def sheet(name, grid, thick, bone=None, uv=(1, 1), out=None):
    """A sheet with a thickness from a grid of points [rows, columns, 3], its first side up."""
    rows, cols = grid.shape[:2]
    du, dv = np.gradient(grid, axis=1), np.gradient(grid, axis=0)
    n = np.cross(du, dv)
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-12)
    middle = out if out is not None else V(0, 1.1, grid[..., 2].mean())
    if ((grid - middle) * n).sum() < 0:
        n = -n
    flip = (np.cross(du, dv) * n).sum() < 0
    u, v = np.meshgrid(np.linspace(0, uv[0], cols), np.linspace(0, uv[1], rows))
    points, uvs, faces = [], [], []

    def patch(g, u, v, turn):
        r, c = g.shape[:2]
        base = len(points)
        points.extend(g.reshape(-1, 3))
        uvs.extend(np.stack([u.ravel(), v.ravel()], 1))
        for i in range(r - 1):
            for k in range(c - 1):
                a, b, d, e = base + i * c + k, base + i * c + k + 1, base + (i + 1) * c + k, base + (i + 1) * c + k + 1
                faces.extend([(a, d, b), (b, d, e)] if turn else [(a, b, d), (b, e, d)])

    under = grid - n * thick
    patch(grid, u, v, flip)
    patch(under, u, v, not flip)
    for edge, t in ((np.s_[0, :], True), (np.s_[-1, :], False), (np.s_[:, 0], False), (np.s_[:, -1], True)):
        patch(np.stack([grid[edge], under[edge]]), np.stack([u[edge]] * 2), np.stack([v[edge]] * 2), t != flip)
    add(name, points, uvs, faces, bone)


def strap(name, line, normals, width, thick=0.005, bone=None, n=None):
    line = np.asarray(line, float)
    normals = np.asarray(normals, float)
    if n:
        both = evenly(line, n)
        d = np.linspace(0, 1, len(line))
        normals = np.stack([np.interp(np.linspace(0, 1, n), d, normals[:, k]) for k in range(3)], 1)
        line = both
    along = np.gradient(line, axis=0)
    side = np.cross(along, normals)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    normals = np.cross(side, along)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    length = np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
    grid = np.stack([line - side * width / 2, line + side * width / 2], 1)
    # `sheet` asks which way is out: a point well below the strap's own middle
    points, uvs, faces = [], [], []
    top, low = grid + normals[:, None] * thick, grid
    for a, b, turn in ((top[:, 0], top[:, 1], 0), (low[:, 0], low[:, 1], 1), (low[:, 0], top[:, 0], 0), (top[:, 1], low[:, 1], 0)):
        base = len(points)
        for i in range(len(line)):
            points += [a[i], b[i]]
            v = i / (len(line) - 1) * length / 0.2
            uvs += [(0, v), (1, v)]
        for i in range(len(line) - 1):
            q = base + i * 2
            f = [(q, q + 1, q + 2), (q + 1, q + 3, q + 2)]
            faces += [t[::-1] for t in f] if turn else f
    # the way round depends on the side vector: put the faces right by looking at the first of the top
    a, b, c = (np.asarray(points[k]) for k in faces[0])
    if np.dot(np.cross(b - a, c - a), normals[0]) < 0:
        faces = [f[::-1] for f in faces]
    add(name, points, uvs, faces, bone)


def tube(name, line, r, bone=None, closed=False, sides=8, flat=1.0):
    line = np.asarray(line, float)
    n = len(line)
    along = (np.roll(line, -1, 0) - np.roll(line, 1, 0)) if closed else np.gradient(line, axis=0)
    r = np.broadcast_to(r, n)
    points, uvs, faces = [], [], []
    up = unit(np.cross(along[0], V(0.3, 0.2, 1)))
    for i in range(n):
        t = unit(along[i])
        up = unit(up - t * up.dot(t))
        side = np.cross(t, up)
        for k in range(sides + 1):
            a = 2 * np.pi * k / sides
            points.append(line[i] + (up * np.cos(a) + side * np.sin(a) * flat) * r[i])
            uvs.append((k / sides * 0.3, i / n * 2))
    for i in range(n if closed else n - 1):
        for k in range(sides):
            a, b = i * (sides + 1) + k, (i + 1) % n * (sides + 1) + k
            faces += [(a, a + 1, b), (a + 1, b + 1, b)]
    add(name, points, uvs, faces, bone)


def nail(p, way, r=0.006, bone=None):
    way = unit(way)
    a = unit(np.cross(way, V(0.3, 1, 0.2)))
    b = np.cross(way, a)
    rows = [[p + (a * np.cos(t) + b * np.sin(t)) * r * k + way * r * h for t in np.linspace(0, 2 * np.pi, 7)[:-1]] for k, h in ((1, -0.1), (0.75, 0.45))]
    points = np.vstack([*rows, [p + way * r * 0.7]])
    add('trim', points, points[:, :2] * 20, [f for k in range(6) for f in ((k, (k + 1) % 6, k + 6), ((k + 1) % 6, (k + 1) % 6 + 6, k + 6), (k + 6, (k + 1) % 6 + 6, 12))], bone)


def buckle(p, along, out, width, bone=None):
    """A brass frame with its tongue, on a strap of this width."""
    along, out = unit(along), unit(out)
    across = unit(np.cross(along, out))
    a, b = width / 2 + 0.005, 0.013
    p = p + out * 0.006
    tube("trim", evenly(np.array([p + across * x * a + along * y * b for x, y in ((1, 0.0), (1, 1), (-1, 1), (-1, -1), (1, -1), (1, -0.1))]), 22), 0.0026, bone, closed=True, sides=6)
    tube('trim', [p - along * b, p + out * 0.002, p + along * b * 1.1], 0.0017, bone, sides=5)


SPINE = 'spine_04'

# --- the cloth and the leather skirts: over the back, then hanging from the widest part of the belly


def over(z, hem, off, n):
    line = {}
    for s in (-1, 1):
        half = []
        for a in np.radians(np.arange(0, 126, 3)):
            p = cast((0, 1.13, z), (s * np.sin(a), np.cos(a), 0))
            half.append(p + unit(V(s * np.sin(a), np.cos(a), 0)) * off)
        half = np.array(half)
        half[:, 0] = s * np.maximum.accumulate(np.abs(half[:, 0]))
        half = half[half[:, 1] > hem]
        half = np.vstack([half, [half[-1, 0], hem, z]])
        line[s] = evenly(half, n)
    return np.vstack([line[-1][::-1], line[1][1:]])


def drape(name, zs, hem, off, thick, n, bone=None, wave=0.0, uv=(1, 1)):
    grid = np.array([over(z, hem(k / (len(zs) - 1)), off, n) for k, z in enumerate(zs)])
    grid = np.stack([smooth(grid[:, i], 3) for i in range(grid.shape[1])], 1)
    if wave:  # folds that open towards the hem, pressed flat by the saddle and the rider's leg
        down = np.abs(np.linspace(-1, 1, grid.shape[1])) ** 2.4
        side = np.sign(np.linspace(-1, 1, grid.shape[1]))
        for k, z in enumerate(zs):
            free = 0.3 + 0.7 * max(ease((-0.24 - z) / 0.12), ease((z - 0.03) / 0.08))
            grid[k, :, 0] += side * down * wave * free * (1.25 + np.sin(z * 41 + side * 0.8) + 0.5 * np.sin(z * 83 + side * 2.1))
    sheet(name, grid, thick, bone, uv)
    return grid


cloth = drape('cloth', np.linspace(-0.55, 0.11, 46), lambda k: 0.88, 0.014, 0.005, 30, wave=0.013)
for edge, s in ((0, -1), (-1, 1)):  # a fringe along both hems; one repeat is 8 cm
    top = cloth[:, edge] - V(s * 0.0025, -0.004, 0)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(top, axis=0), axis=1))] / 0.08
    n = len(top)
    add('fringe', np.vstack([top, top - V(0, 0.032, 0), top + V(s * 0.004, -0.062, 0)]), [(u, v) for v in (0, 0.5, 1) for u in run],
        [t for r in range(2) for k in range(n - 1) for t in ((r * n + k, r * n + k + 1, r * n + n + k), (r * n + k + 1, r * n + n + k + 1, r * n + n + k))])
drape('saddle', np.linspace(-0.27, 0.07, 14), lambda k: 1.0 + 0.09 * abs(2 * k - 1) ** 3, 0.03, 0.01, 16, SPINE)

# --- the seat: high in front and behind
back = [cast((0, 1.13, z), (0, 1, 0))[1] for z in np.linspace(-0.36, 0.13, 25)]
S, T = 25, 17
seat = np.zeros((S, T, 3))
for i, s in enumerate(np.linspace(-1, 1, S)):
    z = -0.115 + 0.225 * s
    base = np.interp(z, np.linspace(-0.36, 0.13, 25), back) + 0.055
    behind, front = ease((-s - 0.42) / 0.58) ** 1.3, ease((s - 0.5) / 0.5) ** 1.3
    wide = 0.13 + 0.075 * ease((-s + 0.1) / 0.9) + 0.02 * front
    for k, t in enumerate(np.linspace(-1, 1, T)):
        y = base + (0.175 * behind * (1 - 0.45 * t ** 4) + 0.15 * front * (1 - 0.8 * t * t)) - 0.105 * abs(t) ** 2.3 * (1 - 0.35 * behind)
        lean = -0.045 * behind + 0.03 * front
        seat[i, k] = (wide * t, y, z + lean + 0.055 * behind * t * t)
sheet('seat', seat, 0.024, SPINE, out=V(0, 0.6, -0.1))
for edge in (0, -1):  # brass along the top of both
    line = evenly(seat[edge], 24) - V(0, 0.008, 0)
    tube('trim', line, 0.0105, SPINE)
    for p, q in ((line[0], line[1]), (line[-1], line[-2])):
        nail(p, p - q, 0.015, SPINE)
for edge in (0, -1):  # a rolled welt where the seat meets the skirts
    tube('seat', evenly(seat[:, edge], 30) - V(0, 0.014, 0), 0.0125, SPINE)

for row, way in ((1, V(0, 0.25, -1)), (-2, V(0, 0.25, 1))):  # brass nails below the edge, on the outside
    line = evenly(seat[row] - V(0, 0.026, 0), 15)
    for p in line:
        nail(p + unit(way) * 0.0255, way, bone=SPINE)

# --- stirrups: the ground plate is where the rider's foot goes
FOOT = V(0.365, 0.76, 0.02)
for s in (-1, 1):
    foot = FOOT * V(s, 1, 1)
    top = foot + V(0, 0.155, 0)
    strap('belt', [V(s * 0.318, 1.13, -0.03), V(s * 0.345, 1.0, -0.015), top], [V(s, 0.15, 0)] * 3, 0.036, bone=SPINE, n=8)
    buckle(V(s * 0.3385, 1.04, -0.02), V(s * 0.12, -1, 0.1), V(s, 0.15, 0), 0.036, SPINE)
    arch = [foot + V(np.cos(a) * 0.062, 0.02 + np.sin(a) * 0.13, 0) for a in np.radians(np.linspace(-8, 188, 22))]
    tube('steel', arch, 0.0085, SPINE, flat=0.8)
    sheet('steel', np.array([[foot + V(x, 0.004, z) for x in np.linspace(-0.066, 0.066, 5)] for z in np.linspace(-0.036, 0.036, 4)]), 0.01, SPINE, out=foot - V(0, 1, 0))


# --- straps round the body and the head
def ring(centre, up, start, end, off=0.004, step=5, reach=0.7):
    """Round the horse in the plane of the x axis and `up`; 0 degrees is `up`."""
    up = unit(V(0, *up))
    line, normals = [], []
    for a in np.radians(np.arange(start, end + 0.1, step)):
        way = up * np.cos(a) + V(np.sin(a), 0, 0)
        p = cast(centre, way, reach=reach)
        if p is not None:
            line.append(p + way * off)
            normals.append(way)
    return smooth(np.array(line), 2), np.array(normals)


def side(path, s, off=0.004, n=16):
    """A path given from the side as (z, y), laid on the left or right of the head."""
    path = evenly(np.array([(0, y, z) for z, y in path]), n)
    line = np.array([cast((s * 0.6, y, z), (-s, 0, 0), last=False) + V(s * off, 0, 0) for _, y, z in path])
    return smooth(line, 2)


strap('belt', *ring((0, 1.13, -0.02), (1, 0), 75, 285, 0.006), 0.075)
line, normals = [], []
for a in np.radians(np.arange(-140, 141, 4)):  # the breast strap
    y = 1.17 + 0.1 * (1 - np.cos(a)) / 1.6
    way = V(np.sin(a), 0, np.cos(a))
    line.append(cast((0, y, 0.33), way) + way * 0.007)
    normals.append(way)
line = smooth(np.array(line), 3)
strap('belt', line, normals, 0.042)
for i in range(3, len(line) - 3, 3):
    if i != len(line) // 2:
        nail(line[i] + normals[i] * 0.005, normals[i], 0.0075)
middle = len(line) // 2
nail(line[middle] + normals[middle] * 0.005, normals[middle], 0.03)
strap('belt', *ring((0, 1.674, 1.04), (0.172, 0.083), 0, 360, 0.003), 0.021, 0.004)
poll, bit = (0.845, 2.0), (1.082, 1.578)
for s in (-1, 1):
    line = side([(0.862, 1.955), (0.885, 1.83), (0.965, 1.685), bit], s)
    flat = smooth(np.array([unit(np.array(skin.find_nearest(Vector(p))[1])) for p in line]), 3)  # it lies flat on the cheek
    strap('belt', line, flat, 0.019, 0.004)
    buckle(line[8], line[9] - line[7], flat[8], 0.019)
    nail(line[1] + flat[1] * 0.006, flat[1], 0.017)
    p = line[-1] + V(s * 0.006, 0, 0)
    tube('trim', [p + V(0, np.cos(a), np.sin(a)) * 0.027 for a in np.linspace(0, 2 * np.pi, 18, endpoint=False)], 0.0038, closed=True, sides=6)
strap('belt', *ring((0, 1.88, 0.89), (0.12, -0.042), -62, 62, 0.004), 0.021, 0.004)
strap('belt', *ring((0, 1.88, 0.9), (0.06, 0.085), -98, 98, 0.004), 0.021, 0.004)

# --- the hair: locks laid along the carved mane and tail, each a strip that is cut into strands by its picture
rng = np.random.default_rng(4)


def above(p, off):
    """The nearest place at least `off` over the skin, and which way is out there."""
    hit, n, _, _ = skin.find_nearest(Vector(p))
    hit, n = np.array(hit), np.array(n)
    gap = (p - hit) @ n
    return (p + n * (off - gap) if gap < off and np.linalg.norm(p - hit) < 0.08 else p), n


def lock(start, field, length, wide, off, tone, steps=11, held=None):
    p, out = above(start, off)
    way, line, normals = None, [p], [out]
    for i in range(steps):
        d = unit(field(p, (i + 1) / steps))
        way = d if way is None else unit(way * 0.45 + d * 0.55)
        q, n = above(p + way * length / steps, off)
        out = unit(out * 0.6 + n * 0.4)
        way = unit(q - p)
        p = q
        line.append(p)
        normals.append(out)
    line, normals = smooth(np.array(line), 2), smooth(np.array(normals), 2)
    along = np.gradient(line, axis=0)
    points, uvs, tones, faces = [], [], [], []
    column, turn = rng.integers(4), rng.random() < 0.5
    twist = rng.normal(0, 0.25)
    for i, (p, n, d) in enumerate(zip(line, normals, along)):
        t = i / steps
        across = unit(np.cross(d, n))
        across = unit(across * np.cos(twist * t) + unit(np.cross(across, d)) * np.sin(twist * t))
        up = unit(np.cross(across, d))
        up = up if up @ n > 0 else -up
        half = wide / 2 * (0.75 + 0.5 * np.sin(np.pi * min(1, t * 1.15)) - 0.25 * t)
        for k in (-1, 0, 1):
            points.append(p + across * half * k + up * (0.16 * half if k == 0 else 0))
            u = (k + 1) / 2
            uvs.append(((column + 0.03 + 0.94 * (1 - u if turn else u)) / 4, t))
            tones.append(tone * (0.72 + 0.28 * min(1, t * 3)))
    for i in range(steps):
        for k in range(2):
            a, b = i * 3 + k, i * 3 + k + 3
            faces += [(a, a + 1, b), (a + 1, b + 1, b)]
    f = np.array(faces)
    pts = np.array(points)
    if (np.cross(pts[f[0, 1]] - pts[f[0, 0]], pts[f[0, 2]] - pts[f[0, 0]]) @ normals[0]) < 0:
        f = f[:, ::-1]
    add('hair', points, uvs, f, colour=tones, held=held)
    covered.extend(line[:-3])


covered = []
crest = lambda z: cast((0, 1.25, z), (0, 1, 0), reach=1.0)
for i in range(270):  # the mane, parted along the crest
    z = 0.27 + 0.50 * (i + rng.random()) / 270
    s = 1 if i % 2 else -1
    phase, part = rng.random() * 6.3, 0.004 + 0.035 * rng.random()
    long = 1.3 if s > 0 else 1.0  # the carved mane hangs longer on the left
    drop = 0.20 * long + 0.17 * long * np.sin(np.pi * np.clip((z - 0.18) / 0.66, 0, 1)) + 0.09 * rng.random()
    lock(crest(z) + V(s * part, 0.01, 0), lambda p, t: V(s * 1.5 * max(0, 0.42 - t), -0.9 - t * 0.3, -0.30 + 0.32 * np.sin(phase + t * 6)), drop, 0.034 + 0.018 * rng.random(), 0.004 + 0.009 * rng.random(), rng.uniform(0.74, 1.04))
for i in range(110):  # and a second layer lower down, over the ends of the carved one
    z = 0.30 + 0.45 * rng.random()
    s = 1 if i % 5 < 3 else -1
    top = crest(z)
    down = rng.uniform(0.07, 0.22) * (1.2 if s > 0 else 0.8)
    p = cast((s * 0.6, top[1] - down, z - down * 0.3), (-s, 0, 0), last=False)
    phase = rng.random() * 6.3
    lock(p, lambda p, t: V(0, -1, -0.24 + 0.34 * np.sin(phase + t * 6)), 0.2 + 0.12 * rng.random(), 0.036, 0.004 + 0.008 * rng.random(), rng.uniform(0.76, 1.02))
for i in range(26):  # the forelock, between the ears and down the forehead
    x = rng.uniform(-0.03, 0.03)
    lock(cast((x, 1.8, 0.845 + 0.02 * rng.random()), (0, 1, 0.1)) + V(0, 0.006, 0), lambda p, t: V(x * 9 * (1 - t), -0.75 * t - 0.1, 0.55 - 0.1 * t), 0.17 + 0.09 * rng.random(), 0.028, 0.005 + 0.006 * rng.random(), rng.uniform(0.76, 1.0), 9)
bone_of = np.array([b.startswith('tail') for b in bones])
in_tail = (W * bone_of[J]).sum(1)
core = np.array([(0, 1.53, -0.70), (0.0, 1.62, -0.78), (0.03, 1.70, -0.90), (0.03, 1.60, -1.04), (0.08, 1.43, -1.07), (0.13, 1.24, -1.06), (0.14, 1.01, -1.03), (0.12, 0.86, -1.01), (0.12, 0.70, -1.0)])
core = evenly(core, 60)
spots = np.nonzero(in_tail > 0.9)[0]
hairs = KDTree(len(spots))
for i in spots:
    hairs.insert(P[i], int(i))
hairs.balance()
far = np.array([np.argmin(((core - P[i]) ** 2).sum(1)) for i in spots]) / 59
for i in range(420):  # thick at the root, where the carved hair would show
    want = 0.20 * rng.random() if i < 130 else 0.05 + 0.72 * ((i - 130) / 290) ** 0.9
    choice = spots[np.abs(far - want) < 0.03]
    start = P[rng.choice(choice)]
    phase = rng.random() * 6.3

    def flow(p, t):
        k = min(57, int(np.argmin(((core - p) ** 2).sum(1))))
        d = unit(core[k + 2] - core[k])
        return d + 0.16 * V(np.sin(phase + t * 5), 0, np.cos(phase * 1.7 + t * 4)) + V(0, -0.25 * t, 0)
    left = 1.25 * (1 - want)
    lock(start, flow, min(left + 0.10 * rng.random(), rng.uniform(0.34, 0.62)), 0.036 + 0.022 * rng.random(), 0.003 + 0.010 * rng.random(), rng.uniform(0.78, 1.04), 13, hairs)

# what lies under the locks is in their shade
near = KDTree(len(covered))
for i, p in enumerate(covered):
    near.insert(p, i)
near.balance()
shade = np.array([1 - 0.42 * float(ease((0.034 - near.find(p)[2]) / 0.022)) if p[1] > 0.65 else 1 for p in P])

# --- the eyes: a wet bulge over the carved ones
for s in (-1, 1):
    middle = V(0, 1.8205, 0.9645)
    points, uvs, faces = [], [], []
    R, C = 7, 24
    for r in range(R + 1):
        for c in range(C):
            a, k = 2 * np.pi * c / C, r / R
            z, y = np.cos(a) * 0.0212 * k, np.sin(a) * 0.0165 * k
            z, y = z * 0.995 + y * 0.1, y * 0.995 - z * 0.1
            p = cast((s * 0.6, middle[1] + y, middle[2] + z), (-s, 0, 0), last=False)
            points.append(p)
            uvs.append((0.5 + 0.5 * k * np.cos(a), 0.5 - 0.5 * k * np.sin(a)))
    points = np.array(points)
    # an even dome through what the rays found
    A = np.c_[np.ones(len(points)), points[:, 1] - middle[1], points[:, 2] - middle[2]]
    fit = np.linalg.lstsq(A, points[:, 0], rcond=None)[0]
    k = np.repeat(np.arange(R + 1) / R, C)
    points[:, 0] = A @ fit + s * (0.0052 * np.sqrt(np.maximum(0, 1.02 - k ** 2)) - 0.0012)
    for r in range(R):
        for c in range(C):
            a, b = r * C + c, r * C + (c + 1) % C
            faces += [(a, b, a + C), (b, b + C, a + C)]
    f = np.array(faces)
    n = np.cross(points[f[-1, 1]] - points[f[-1, 0]], points[f[-1, 2]] - points[f[-1, 0]])
    add('eye', points, uvs, f if n[0] * s > 0 else f[:, ::-1], 'neck_06')

# --- the gaits: how fast the ground goes by, how far the clip hovers over it, and when each hoof comes down
nodes = gltf['nodes']
order, parent = [], {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
todo = list(gltf['scenes'][0]['nodes'])
while todo:
    order.append(todo.pop(0))
    todo += nodes[order[-1]].get('children', [])
bind = (lambda a: a.reshape(-1, 4, 4).transpose(0, 2, 1))(read(gltf['skins'][0]['inverseBindMatrices']))
low = [i for i, p in enumerate(P) if p[1] < 0.05]
hooves = [[i for i in low if (P[i, 0] > 0) == left and (P[i, 2] > 0) == front] for front in (True, False) for left in (True, False)]


def matrix(t, q, s):
    x, y, z, w = q
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * s
    m[:3, 3] = t
    return m


gaits = {}
for clip in gltf['animations']:
    keys = [(c['target']['node'], c['target']['path'], read(clip['samplers'][c['sampler']]['input'])[:, 0], read(clip['samplers'][c['sampler']]['output'])) for c in clip['channels']]
    length, N = max(k[2][-1] for k in keys), 48
    height, ahead = np.zeros((4, N)), np.zeros((4, N))
    for f in range(N):
        pose = {i: dict(translation=n.get('translation', [0, 0, 0]), rotation=n.get('rotation', [0, 0, 0, 1]), scale=n.get('scale', [1, 1, 1])) for i, n in enumerate(nodes)}
        for node, path, times, values in keys:
            t = length * f / N
            k = int(np.clip(np.searchsorted(times, t, 'right') - 1, 0, len(times) - 1))
            n = min(k + 1, len(times) - 1)
            b = values[n] * (-1 if path == 'rotation' and values[k] @ values[n] < 0 else 1)
            v = values[k] + (b - values[k]) * ((t - times[k]) / max(times[n] - times[k], 1e-6))
            pose[node][path] = v / np.linalg.norm(v) if path == 'rotation' else v
        world = {}
        for i in order:
            m = matrix(*pose[i].values())
            world[i] = world[parent[i]] @ m if i in parent else m
        skinning = np.stack([world[n] @ bind[k] for k, n in enumerate(gltf['skins'][0]['joints'])])
        for h, ids in enumerate(hooves):
            p = np.einsum('vk,vkij,vj->vi', W[ids], skinning[J[ids]], np.c_[P[ids], np.ones(len(ids))])
            height[h, f], ahead[h, f] = p[:, 1].min(), p[:, 2].mean()
    back = (ahead - np.roll(ahead, -1, 1)) / (length / N)
    down = height < height.min(1, keepdims=True) + 0.05
    gaits[clip['name']] = dict(speed=round(float(np.median(back[down & (back > 0.3)])), 2) if clip['name'] in ('walk', 'canter', 'run') else 0, lift=round(float(-np.median(height.min(1))), 3),
                               beats=[round(int(np.argmin(np.where(down[h], ahead[h] * -1, 9))) / N, 3) for h in range(4)])
    print(clip['name'], gaits[clip['name']], 'lowest of each hoof', height.min(1).round(3), 'speeds', [round(float(np.median(back[h][down[h]])), 1) for h in range(4)])

bits = [side([bit, (bit[0], bit[1] - 0.004)], s, n=2)[0] + V(s * 0.008, 0, 0) for s in (1, -1)]
json.dump(dict(shade=shade.round(3).tolist(), parts=parts, gaits=gaits, bit=[b.round(4).tolist() for b in bits], foot=FOOT.tolist(), seat=[0, round(float(seat[13, 8, 1]), 4), round(float(seat[13, 8, 2]), 4)]), open(output, 'w'))
print('tack:', {p['name']: len(p['index']) // 3 for p in parts}, 'triangles', sum(len(p['index']) for p in parts) // 3, 'seat', seat[13, 8], 'bits', bits)
