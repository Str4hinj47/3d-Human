"""Makes 13th-century armour to measure: mail, coif, surcoat, belt, gloves, shoes, two helmets, sword and shield.

Works on the open Blender scene that tools/people/build.py leaves behind: a skeleton, a head, hands and a set of
modern clothes. The clothes only give the size of the body; `fit()` returns the new meshes and drops the clothes.
Needs scipy and scikit-image. Front is -Y, up is +Z, the person's left is +X.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.kdtree import KDTree
from scipy import ndimage as nd
from skimage.measure import marching_cubes

DEBUG = False
H = 0.006  # metres per voxel
BELT = {'pelvis': 0.6, 'spine_01': 0.4}  # what the belt, and the cloth under it, moves with
LOW, HIGH = np.array([-0.72, -0.44, -0.04]), np.array([0.72, 0.32, 2.02])


def volume(objects):
    """Signed distance to the closed-up union of some meshes."""
    n = np.ceil((HIGH - LOW) / H).astype(int)
    hit = np.zeros(n, bool)
    for o in objects:
        me = o.data
        me.calc_loop_triangles()
        p = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', p)
        p = p.reshape(-1, 3)
        t = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get('vertices', t)
        a, b, c = (p[t.reshape(-1, 3)[:, i]] for i in range(3))
        steps = min(40, int(np.ceil(max(np.linalg.norm(b - a, axis=1).max(), np.linalg.norm(c - a, axis=1).max()) / H * 1.5)))
        for i in range(steps + 1):
            for j in range(steps + 1 - i):
                q = ((a * (1 - (i + j) / steps) + b * i / steps + c * j / steps - LOW) / H).astype(int)
                q = np.clip(q, 0, n - 1)
                hit[q[:, 0], q[:, 1], q[:, 2]] = True
    hit = nd.binary_closing(np.pad(hit, 6), iterations=3)[6:-6, 6:-6, 6:-6]
    air = nd.label(~hit)[0]
    solid = air != air[0, 0, -1]
    return ((nd.distance_transform_edt(~solid) - nd.distance_transform_edt(solid)) * H).astype(np.float32)


def soften(field, metres):
    return nd.gaussian_filter(field, metres / H)


def sample(field, points):
    return nd.map_coordinates(field, ((np.atleast_2d(points) - LOW) / H).T, order=1, mode='nearest')


def march(field, origin, direction, level, reach=0.5):
    """How far from inside the body to the first point `level` outside it."""
    d = np.arange(0.0, reach, 0.002)
    v = sample(field, np.array(origin)[None] + d[:, None] * np.array(direction)[None])
    out = np.nonzero(v > level)[0]
    return d[out[0]] if len(out) else reach


def add(name, verts, faces, material, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(material)
    if uvs is not None:
        layer = me.uv_layers.new(name='UVMap').uv
        for l in me.loops:
            layer[l.index].vector = uvs[l.vertex_index]
    return o


def edit(o, work):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    work(bm)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def shell(name, field, level, material, keep, cuts=(), budget=None):
    """A surface at some distance from the body. `keep(points)` picks the part, `cuts` (point, outward) trim it straight."""
    v, f, _, _ = marching_cubes(field, level, spacing=(H,) * 3)
    v = v + LOW
    good = keep(v)
    f = f[good[f].all(1)][:, ::-1]
    used, f = np.unique(f, return_inverse=True)
    o = add(name, v[used], f.reshape(-1, 3), material)

    def trim(bm):
        for point, normal in cuts:
            bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=point, plane_no=normal, clear_outer=True)
    edit(o, trim)
    p = o.data.polygons[len(o.data.polygons) // 2]
    c, d = np.array(p.center), np.array(p.normal) * H
    if sample(field, c + d)[0] < sample(field, c - d)[0]:
        edit(o, lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces))
    biggest(o)
    neaten(o)
    if budget and len(o.data.polygons) > budget:
        m = o.modifiers.new('d', 'DECIMATE')
        m.ratio = budget / len(o.data.polygons)
        apply(o)
    o.data.shade_smooth()
    return o


def biggest(o, least=0.05):
    """Drops loose crumbs."""
    def work(bm):
        left, islands = set(bm.verts), []
        while left:
            stack, island = [left.pop()], []
            while stack:
                v = stack.pop()
                island.append(v)
                for e in v.link_edges:
                    w = e.other_vert(v)
                    if w in left:
                        left.remove(w)
                        stack.append(w)
            islands.append(island)
        top = max(map(len, islands))
        bmesh.ops.delete(bm, geom=[v for i in islands if len(i) < top * least for v in i], context='VERTS')
    edit(o, work)


def neaten(o, rounds=14):
    """Turns the ragged border left by cutting into a clean line."""
    def work(bm):
        near = {v: [e.other_vert(v) for e in v.link_edges if e.is_boundary] for v in bm.verts if any(e.is_boundary for e in v.link_edges)}
        for _ in range(rounds):
            new = {v: v.co * 0.5 + sum((w.co for w in ws), Vector()) / len(ws) * 0.5 for v, ws in near.items()}
            for v, c in new.items():
                v.co = c
    edit(o, work)


def apply(o):
    bpy.context.view_layer.objects.active = o
    dep = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dep))
    old, name = o.data, o.data.name
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    me.name = name


def weigh(o, rig, table):
    """`table`: a dict of joint weights per vertex."""
    o.vertex_groups.clear()
    groups = {}
    for i, w in enumerate(table):
        top = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        total = sum(x for _, x in top) or 1
        for n, x in top:
            if x / total > 0.004:
                if n not in groups:
                    groups[n] = o.vertex_groups.new(name=n)
                groups[n].add([i], x / total, 'REPLACE')
    o.parent = rig
    o.modifiers.new('Skeleton', 'ARMATURE').object = rig


def mix(a, b, k):
    return {n: a.get(n, 0) * (1 - k) + b.get(n, 0) * k for n in {*a, *b}}


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- small solid parts

def lathe(rows, close_top=False):
    """Skins a stack of closed rings (all of the same length)."""
    n = len(rows[0])
    verts = [p for r in rows for p in r]
    faces = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rows) - 1) for j in range(n)]
    if close_top:
        verts.append(np.mean(rows[-1], 0))
        faces += [((len(rows) - 1) * n + j, (len(rows) - 1) * n + (j + 1) % n, len(verts) - 1) for j in range(n)]
    return verts, faces


def join(name, parts, material):
    verts, faces = [], []
    for v, f in parts:
        base = len(verts)
        verts += list(v)
        faces += [[base + i for i in x] for x in f]
    return add(name, verts, faces, material)


def dome(at, out, size=0.0042):
    """A rivet head."""
    out = Vector(out).normalized()
    turn = out.to_track_quat('Z', 'Y')
    rows = [[Vector(at) + turn @ Vector((math.cos(a) * r * size, math.sin(a) * r * size, h * size)) for a in np.linspace(0, 2 * math.pi, 7)[:-1]]
            for r, h in ((1, -0.2), (0.85, 0.35), (0.4, 0.62))]
    return lathe(rows, True)


def strip(path, normals, half, thick, across):
    """A flat band along a path: half width along `across`, standing `thick` proud."""
    rows = []
    for p, n, a in zip(path, normals, across):
        p, n, a = Vector(p), Vector(n).normalized(), Vector(a).normalized()
        rows.append([p - a * half - n * 0.002, p - a * half + n * thick, p + a * half + n * thick, p + a * half - n * 0.002])
    v = [q for r in rows for q in r]
    f = [(i * 4 + j, i * 4 + j + 1, i * 4 + j + 5, i * 4 + j + 4) for i in range(len(rows) - 1) for j in range(3)]
    return v, f


def crease(o, angle=35, bevel=0.0):
    if bevel:
        m = o.modifiers.new('b', 'BEVEL')
        m.width, m.segments, m.limit_method, m.angle_limit = bevel, 2, 'ANGLE', math.radians(30)
        apply(o)
    edit(o, lambda bm: bmesh.ops.recalc_face_normals(bm, faces=bm.faces))
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(angle))


def boxed(o, size):
    """Texture coordinates from three sides, `size` metres per repeat."""
    layer = (o.data.uv_layers or [o.data.uv_layers.new(name='UVMap')])[0].uv
    for p in o.data.polygons:
        k = max(range(3), key=lambda i: abs(p.normal[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][k]
        for l in p.loop_indices:
            c = o.data.vertices[o.data.loops[l].vertex_index].co
            layer[l].vector = (c[a] / size, c[b] / size)


# ---------------------------------------------------------------- the outfit

class Fitting:
    def __init__(self, rig, parts, materials):
        self.rig, self.mat = rig, materials
        self.bone = {b.name: b.head_local.copy() for b in rig.data.bones}
        self.face = next(o for o in parts if o.name == 'Face')
        self.skin = next(o for o in parts if o.name == 'Skin')
        clothes = [o for o in parts if o.name.startswith('Cloth')]
        whole = volume([*clothes, self.skin, self.face])
        z = (LOW[2] + np.arange(whole.shape[2]) * H)[None, None, :]
        x = np.abs(LOW[0] + np.arange(whole.shape[0]) * H)[:, None, None]
        # modern clothes hang loose, so take some off all round, but not off the head and the hands
        chin = self.bone['head'].z - 0.06
        slim = 0.020 * ease(z, 0.16, 0.36) * (1 - ease(z, chin - 0.12, chin)) * (1 - ease(x, self.bone['hand_l'].x - 0.09, self.bone['hand_l'].x - 0.03))
        self.body = (whole + slim).astype(np.float32)
        self.head = np.maximum(self.body, (chin - 0.02 - z).astype(np.float32))
        self.trunk = np.maximum(self.body, (z - chin + 0.01).astype(np.float32))
        self.points, self.table = [], []
        for o in [*clothes, self.skin]:
            names = {g.index: g.name for g in o.vertex_groups}
            for v in o.data.vertices:
                self.points.append(v.co.copy())
                self.table.append({names[g.group]: g.weight for g in v.groups})
        self.tree = KDTree(len(self.points))
        for i, p in enumerate(self.points):
            self.tree.insert(p, i)
        self.tree.balance()
        for o in clothes:
            bpy.data.objects.remove(o)
        eyes = [i for i, m in enumerate(self.face.data.materials) if m.name.startswith('eye-')]
        at = [self.face.data.vertices[i].co for p in self.face.data.polygons if p.material_index in eyes for i in p.vertices]
        self.eye = sum(at, Vector()) / len(at)
        self.eye.y = min(c.y for c in at)
        self.made = []

    def nearest(self, co, count=10):
        out = {}
        for _, i, _ in self.tree.find_n(co, count):
            for n, x in self.table[i].items():
                out[n] = out.get(n, 0) + x / count
        return out

    def follow(self, o, rounds=6):
        """Weights from the clothes that were there before, evened out."""
        w = [self.nearest(v.co) for v in o.data.vertices]
        near = [[] for _ in w]
        for e in o.data.edges:
            a, b = e.vertices
            near[a].append(b)
            near[b].append(a)
        for _ in range(rounds):
            w = [mix(w[i], {k: sum(w[j].get(k, 0) for j in near[i]) / len(near[i]) for k in {k for j in near[i] for k in w[j]}}, 0.5) if near[i] else w[i]
                 for i in range(len(w))]
        weigh(o, self.rig, w)
        return w

    def stiff(self, o, joints):
        weigh(o, self.rig, [joints] * len(o.data.vertices))

    def done(self, o):
        self.made.append(o)
        return o

    def limb(self, a, b):
        return self.bone[a], self.bone[b]

    def mail(self):
        """Hauberk and leggings in one: everything but the head, the hands and the feet."""
        f = soften(self.body, 0.009)
        b, cuts = self.bone, [((0, 0, 1.66), (0, 0, 1)), ((0, 0, 0.115), (0, 0, -1))]
        for s in 'lr':  # sleeves end at the wrist
            d = (b[f'hand_{s}'] - b[f'lowerarm_{s}']).normalized()
            self.wrist = getattr(self, 'wrist', {})
            self.wrist[s] = (b[f'hand_{s}'] - d * 0.012, d)

        def keep(v):
            ok = np.ones(len(v), bool)
            for s in 'lr':
                p, d = self.wrist[s]
                side = 1 if s == 'l' else -1
                past = ((v - np.array(p)) @ np.array(d)) > 0
                ok &= ~(past & (v[:, 0] * side > 0.36) & (v[:, 2] < 1.35))
            return ok
        o = shell('Mail', f, 0.004, self.mat['mail'], keep, cuts, 17000)
        # texture runs round each limb, in metres
        limbs = []
        for s in 'lr':
            limbs += [(b[f'upperarm_{s}'], b[f'lowerarm_{s}'], 0.062), (b[f'lowerarm_{s}'], b[f'hand_{s}'], 0.05),
                      (b[f'thigh_{s}'], b[f'calf_{s}'], 0.09), (b[f'calf_{s}'], b[f'foot_{s}'], 0.065)]
        wrap(o, limbs, (Vector((0, -0.03, 0.95)), Vector((0, -0.03, 1.6)), 0.17), self.bone['upperarm_l'].x - 0.0)
        self.follow(o)
        return self.done(o)

    def shoes(self):
        f = soften(self.body, 0.007)
        o = shell('Shoes', f, 0.001, self.mat['leather'], lambda v: v[:, 2] < 0.2, [((0, 0, 0.15), (0, 0, 1))], 3600)
        boxed(o, 0.35)
        self.follow(o, 3)
        return self.done(o)

    def gloves(self):
        o = self.skin
        o.name = 'Gloves'
        o.data.materials.clear()
        o.data.materials.append(self.mat['leather'])
        for v in o.data.vertices:
            v.co += v.normal * 0.0028
        boxed(o, 0.3)
        return self.done(o)

    def cuffs(self):
        """Leather cuffs that hide where glove and sleeve meet."""
        f = soften(self.body, 0.008)
        parts = []
        for s in 'lr':
            a, d = self.wrist[s]
            side = d.cross(Vector((0, 1, 0))).normalized()
            up = side.cross(d).normalized()
            rows = []
            for t, extra in ((0.022, 0.004), (0.0, 0.006), (-0.03, 0.009), (-0.065, 0.013), (-0.085, 0.017), (-0.087, 0.014), (-0.07, 0.009)):
                c = a + d * t
                rows.append([])
                for k in np.linspace(0, 2 * math.pi, 29)[:-1]:
                    out = side * math.cos(k) + up * math.sin(k)
                    rows[-1].append(c + out * (min(0.075, march(f, c, out, 0.0, 0.09)) + extra))
            r = np.array([[(p - (a + d * 0)).length for p in row] for row in rows])
            parts.append(lathe(rows))
        o = join('Cuffs', parts, self.mat['leather'])
        crease(o, 60)
        boxed(o, 0.3)
        self.follow(o, 1)
        return self.done(o)

    def surcoat(self):
        """The long cloth coat. Cut as a grid, then left to hang by Blender's cloth simulation."""
        f = soften(self.body, 0.022)
        level, arm, hem, belt = 0.02, 1.40, 0.47, 1.045
        self.belt = belt
        middle = lambda z: np.array([0, -0.035 if z > 1.1 else -0.03, z])
        side = max(march(f, middle(1.2), (s, 0, 0), level, 0.4) for s in (1, -1))
        n = 152
        angles = np.linspace(0, 2 * math.pi, n + 1)[:-1]  # 0 is the front, then towards the left arm
        way = [np.array([math.sin(a), -math.cos(a), 0]) for a in angles]

        def ring(z):
            c, out = middle(z), []
            for d in way:
                r = march(f, c, d, level, 0.5)
                if abs(d[0]) > 1e-6:  # arms are not part of the trunk
                    r = min(r, side / abs(d[0]))
                out.append(r)
            r = np.array(out)
            return nd.gaussian_filter1d(r, 2, mode='wrap')
        hip = ring(0.98)
        rows, heights = [], [*np.linspace(arm, belt + 0.04, 28), *np.linspace(belt + 0.024, belt - 0.024, 4), *np.linspace(belt - 0.045, hem, 30)]
        for z in heights:
            if z > 0.98:
                r = ring(z)
                loose = float(ease(z, belt + 0.02, belt + 0.12))
                r = r + loose * (0.010 + 0.006 * np.sin(angles * 9 + 1.7 * np.sin(angles * 3)))
                if abs(z - belt) < 0.035:
                    r = r - 0.014
            else:
                t = (0.98 - z) / (0.98 - hem)
                r = hip * (1 + 0.38 * t) + 0.004
                r = r + 0.022 * t * np.sin(angles * 11 + 1.3 * np.sin(angles * 2)) + 0.012 * t * np.sin(angles * 5 + 0.7)
            rows.append(middle(z) + np.array(way) * r[:, None])
        verts = [p for r in rows for p in r]
        faces = [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for i in range(len(rows) - 1) for j in range(n)]
        neck = self.bone['neck_01']
        # over the shoulders: front and back columns that lie opposite each other
        width, top = 0.180, rows[0]
        front = [j for j in range(n) if way[j][1] < 0 and abs(top[j][0]) < width]
        front.sort(key=lambda j: top[j][0])
        steps, grid = 26, {}
        for j in front:
            back = (n // 2 - j) % n
            grid[j, 0], grid[j, steps] = j, back
            for i in range(1, steps):
                a = math.pi * i / steps
                x = top[j][0] * (1 - i / steps) + top[back][0] * i / steps
                c = np.array([x, -0.02, arm])
                d = np.array([0, -math.cos(a), math.sin(a)])
                r = min(march(f, c, d, level, 0.4), 0.24)
                grid[j, i] = len(verts)
                verts.append(c + d * r)
        gone = {k for k, i in grid.items() if 0 < k[1] < steps and np.hypot(verts[i][0], verts[i][1] - neck.y) < 0.092 and verts[i][2] > neck.z - 0.12}
        for a, b in zip(front, front[1:]):
            for i in range(steps):
                quad = ((a, i), (a, i + 1), (b, i + 1), (b, i))
                if not any(q in gone for q in quad):
                    faces.append([grid[q] for q in quad][::-1])
        o = add('Surcoat', verts, faces, self.mat['surcoat'])

        def finish(bm):
            bm.verts.ensure_lookup_table()
            slit = [e for e in bm.edges if all(v.index < len(rows) * n and v.index % n in (0, n // 2) and v.co.z < 0.80 for v in e.verts)]
            bmesh.ops.split_edges(bm, edges=slit)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        edit(o, finish)
        neaten(o, 5)

        if DEBUG:
            q = o.copy(); q.data = o.data.copy(); q.name = 'Raw'; q.location.x = 1.2; bpy.context.scene.collection.objects.link(q)
        # let it hang
        scene = bpy.context.scene
        body = shell('Dummy', soften(self.body, 0.01), 0.006, self.mat['mail'], lambda v: v[:, 2] < 1.62, budget=14000)
        body.modifiers.new('c', 'COLLISION')
        body.collision.thickness_outer = 0.006
        body.collision.cloth_friction = 12
        pin = o.vertex_groups.new(name='pin')
        for v in o.data.vertices:
            k = 1 if abs(v.co.z - belt) < 0.027 else 0.12 if v.co.z > 1.52 else 0
            if k:
                pin.add([v.index], k, 'REPLACE')
        # more cloth than body above the belt, so that it lies in folds and hangs over the belt
        lean = o.vertex_groups.new(name='lean')
        for v in o.data.vertices:
            lean.add([v.index], 1 - float(ease(v.co.z, belt + 0.02, belt + 0.06) * (1 - ease(v.co.z, 1.32, 1.45))), 'REPLACE')
        c = o.modifiers.new('Cloth', 'CLOTH')
        c.settings.vertex_group_shrink = 'lean'
        c.settings.shrink_max = 0.0  # where `lean` is 1
        c.settings.shrink_min = -0.14  # where it is 0
        c.settings.quality = 8
        c.settings.mass = 0.35
        c.settings.tension_stiffness = c.settings.compression_stiffness = 25
        c.settings.shear_stiffness = 8
        c.settings.bending_stiffness = 0.12
        c.settings.air_damping = 2
        c.settings.vertex_group_mass = 'pin'
        c.collision_settings.distance_min = 0.004
        c.collision_settings.collision_quality = 3
        c.point_cache.frame_start, c.point_cache.frame_end = 1, 70
        for frame in range(1, 71):
            scene.frame_set(frame)
        apply(o)
        scene.frame_set(1)
        o.vertex_groups.clear()
        if DEBUG:
            body.location.x = 2.4; body.name = 'Dumm'; body.modifiers.clear()
        else:
            bpy.data.objects.remove(body)
        m = o.modifiers.new('s', 'SMOOTH')
        m.factor, m.iterations = 0.4, 1
        apply(o)
        o.data.shade_smooth()
        # flat pattern: the front in the left half of the picture, the back in the right half; 1.2 m high
        uv = o.data.uv_layers.new(name='UVMap').uv
        for p in o.data.polygons:
            back = p.center.y > -0.03 if p.center.z < arm else p.center.y > 0.02
            for l in p.loop_indices:
                co = o.data.vertices[o.data.loops[l].vertex_index].co
                x = np.clip(co.x / 0.76, -0.5, 0.5)
                uv[l].vector = (0.25 + x * 0.5 if not back else 0.75 - x * 0.5, (co.z - 0.42) / 1.2)
        self.coat = o
        w = [self.nearest(v.co, 14) for v in o.data.vertices]
        for i, v in enumerate(o.data.vertices):
            # no part of the coat belongs to the arms
            arms = [k for k in w[i] if k.startswith(('upperarm', 'lowerarm', 'hand'))]
            lost = sum(w[i].pop(k) for k in arms)
            if lost:
                w[i]['spine_05'] = w[i].get('spine_05', 0) + lost
            if v.co.z < belt + 0.02:
                t = float(ease(belt - v.co.z, 0.0, 0.27)) * 0.97
                left = float(ease(v.co.x, -0.07, 0.07))
                w[i] = mix(w[i] if v.co.z > belt - 0.05 else {'pelvis': 1.0}, {'pelvis': 1 - t, 'thigh_l': t * left, 'thigh_r': t * (1 - left)}, float(ease(belt - v.co.z, 0, 0.06)))
        near = [[] for _ in w]
        for e in o.data.edges:
            a, b = e.vertices
            near[a].append(b)
            near[b].append(a)
        for _ in range(8):
            w = [mix(w[i], {k: sum(w[j].get(k, 0) for j in near[i]) / len(near[i]) for k in {k for j in near[i] for k in w[j]}}, 0.5) if near[i] else w[i] for i in range(len(w))]
        w = [mix(BELT, k, float(ease(abs(v.co.z - belt), 0.028, 0.085))) for k, v in zip(w, o.data.vertices)]
        self.binding(o, w)
        weigh(o, self.rig, w)
        self.under(o)
        return self.done(o)

    def binding(self, coat, w):
        """A narrow band sewn round the neck, the armholes, the slits and the hem. It takes the colour of the painted hem."""
        def work(bm):
            bm.verts.ensure_lookup_table()
            uv = bm.loops.layers.uv.active
            bm.normal_update()
            edges = [e for e in bm.edges if e.is_boundary and not all(v.co.z > 1.3 and abs(v.co.x) < 0.145 for v in e.verts)]  # the coif lies over the neck
            ends = {}
            for e in edges:
                f = e.link_faces[0]
                inward = f.calc_center_median() - (e.verts[0].co + e.verts[1].co) / 2
                d = (e.verts[1].co - e.verts[0].co).normalized()
                inward = (inward - d * inward.dot(d)).normalized()
                for v in e.verts:
                    ends[v] = ends.get(v, Vector()) + inward
            around = {v: [e.other_vert(v) for e in v.link_edges if e.is_boundary and e.other_vert(v) in ends] for v in ends}
            for _ in range(3):
                ends = {v: (d + sum((ends[o] for o in around[v]), Vector())).normalized() for v, d in ends.items()}
            made = {}
            wide = lambda v: 0.013 if v.co.z > 1.0 else 0.009
            for v, d in ends.items():
                n = v.normal
                spots = [v.co - n * 0.0030 + d * 0.004, v.co - n * 0.0012 - d * 0.0030, v.co + n * 0.0030 - d * 0.0030, v.co + n * 0.0050 + d * 0.0015,
                         v.co + n * 0.0048 + d * (wide(v) - 0.0015), v.co + n * 0.0005 + d * wide(v)]
                made[v] = [bm.verts.new(p) for p in spots]
                w.extend([w[v.index]] * len(spots))
            for e in edges:
                l = e.link_loops[0]
                a, b = l.link_loop_next.vert, l.vert
                x = l[uv].uv.x
                for i in range(5):
                    f = bm.faces.new((made[a][i], made[a][i + 1], made[b][i + 1], made[b][i]))
                    f.smooth = True
                    for q, (dx, dy) in zip(f.loops, ((0, i), (0, i + 1), (0.004, i + 1), (0.004, i))):
                        q[uv].uv = (x + dx, 1 - 0.9335 - 0.003 * dy)
        edit(coat, work)

    def under(self, coat):
        """Mail the coat always hides goes away; near the coat's edges it only draws back, so that nothing pokes out."""
        from mathutils.bvhtree import BVHTree
        tree = BVHTree.FromPolygons([v.co for v in coat.data.vertices], [p.vertices for p in coat.data.polygons])
        mail = next(o for o in self.made if o.name == 'Mail')

        def work(bm):
            hid = {}
            for v in bm.verts:
                hit = tree.ray_cast(v.co - v.normal * 0.02, v.normal, 0.20 if v.co.z < self.belt else 0.09)
                hid[v] = hit[0] is not None and 0.45 < v.co.z
            deep = hid
            for _ in range(7):
                deep = {v: h and all(deep[e.other_vert(v)] for e in v.link_edges) for v, h in deep.items()}
            soft = {v: float(h) for v, h in hid.items()}
            for _ in range(6):
                soft = {v: (x + sum(soft[e.other_vert(v)] for e in v.link_edges) / len(v.link_edges)) / 2 if v.link_edges else x for v, x in soft.items()}
            move = {v: v.normal * (0.011 if v.co.z > 0.85 else 0.026) * soft[v] * (1 if hid[v] else 0.4) for v in bm.verts}
            for v, d in move.items():
                v.co -= d
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if deep[v] and v.co.z > 0.84], context='VERTS')
        edit(mail, work)

    def tuck(self, coif):
        """Cloth well under the coif goes away: a raised arm would push it through the rings."""
        from mathutils.bvhtree import BVHTree
        tree = BVHTree.FromPolygons([v.co for v in coif.data.vertices], [p.vertices for p in coif.data.polygons])

        def work(bm):
            bm.normal_update()
            hid = {v: v.co.z > 1.3 and tree.ray_cast(v.co - v.normal * 0.015, v.normal, 0.08)[0] is not None for v in bm.verts}
            for _ in range(2):
                hid = {v: h and all(hid[e.other_vert(v)] for e in v.link_edges) for v, h in hid.items()}
            bmesh.ops.delete(bm, geom=[v for v, h in hid.items() if h], context='VERTS')
        edit(self.coat, work)
        # what is left near the coif's edge moves exactly as the coif does
        read = lambda o: [{o.vertex_groups[g.group].name: g.weight for g in v.groups} for v in o.data.vertices]
        theirs, mine = read(coif), read(self.coat)
        near = KDTree(len(theirs))
        for v in coif.data.vertices:
            near.insert(v.co, v.index)
        near.balance()
        for v in self.coat.data.vertices:
            _, i, far = near.find(v.co)
            if v.co.z > 1.3:
                mine[v.index] = mix(theirs[i], mine[v.index], float(ease(far, 0.03, 0.10)))
        self.coat.modifiers.clear()
        weigh(self.coat, self.rig, mine)

    def strap(self):
        """The belt, its buckle and its hanging end."""
        co = np.array([v.co for v in self.coat.data.vertices])
        co = co[np.abs(co[:, 2] - self.belt) < 0.026]
        a = np.arctan2(co[:, 0], -(co[:, 1] + 0.03))
        r = np.hypot(co[:, 0], co[:, 1] + 0.03)
        way = np.linspace(-math.pi, math.pi, 73)[:-1]
        out = np.array([r[np.abs((a - k + math.pi) % (2 * math.pi) - math.pi) < 0.12].mean() for k in way])
        out = nd.gaussian_filter1d(out, 2.5, mode='wrap') + 0.004
        rows = []
        for dz, dr in ((-0.021, -0.004), (-0.021, 0.0025), (-0.018, 0.004), (0.018, 0.004), (0.021, 0.0025), (0.021, -0.004)):
            rows.append([(math.sin(k) * (q + dr), -0.03 - math.cos(k) * (q + dr), self.belt + dz) for k, q in zip(way, out)])
        belt = lathe(rows)
        k0 = np.interp(0.12, way, out)
        end = Vector((math.sin(0.12) * k0, -0.03 - math.cos(0.12) * k0, self.belt))
        path = [end + Vector((0.004 * math.sin(i * 0.5), -0.006 - 0.004 * i / 8, -0.018 - i * 0.03)) for i in range(9)]
        tail = strip(path, [(0.1, -1, 0)] * 9, 0.017, 0.004, [(1, 0.1, 0)] * 9)
        o = join('Belt', [belt, tail], self.mat['belt'])
        crease(o, 45)
        boxed(o, 0.25)
        weigh(o, self.rig, [BELT if v.co.z > self.belt - 0.03 else {'pelvis': 1.0} for v in o.data.vertices])
        self.done(o)
        q = np.interp(0.0, way, out)
        c = Vector((0, -0.03 - q - 0.005, self.belt))
        bar = []
        for a, b in (((-0.024, -0.027), (0.024, -0.027)), ((0.024, -0.027), (0.024, 0.027)), ((0.024, 0.027), (-0.024, 0.027)), ((-0.024, 0.027), (-0.024, -0.027)), ((-0.024, 0), (0.03, 0.002))):
            a, b = c + Vector((a[0], 0, a[1])), c + Vector((b[0], 0, b[1]))
            bar.append(rod(a, b, 0.0036))
        studs = [dome((math.sin(k) * (np.interp(k, way, out) + 0.004), -0.03 - math.cos(k) * (np.interp(k, way, out) + 0.004), self.belt), (math.sin(k), -math.cos(k), 0), 0.005)
                 for k in np.linspace(-2.9, 2.9, 34) if abs(k) > 0.16]
        o = join('Buckle', [*bar, *studs], self.mat['brass'])
        o.data.shade_smooth()
        boxed(o, 0.1)
        self.stiff(o, BELT)
        return self.done(o)

    def coif(self):
        """Mail hood and collar, open at the face."""
        collar = soften(self.trunk, 0.018) - 0.030
        n = self.bone['neck_01']
        x, y, z = (LOW[i] + np.arange(self.head.shape[i]) * H for i in range(3))
        reach = np.hypot(np.hypot(x[:, None, None], (y[None, :, None] - n.y) * 1.15), (z[None, None, :] - 1.60) * 0.7)
        hood = soften(self.head, 0.009) - 0.012
        field = np.minimum(hood, np.maximum(collar, (reach - 0.215).astype(np.float32)))
        field = soften(field, 0.008)
        e = self.eye

        def keep(v):
            dz = np.where(v[:, 2] > e.z - 0.03, (v[:, 2] - (e.z - 0.03)) / 0.088, (v[:, 2] - (e.z - 0.03)) / 0.092)
            hole = (np.hypot(v[:, 0] / 0.064, dz) < 1) & (v[:, 1] < e.y + 0.075)
            inside = sample(self.body, v) < 0.004  # what lies under the coat is never seen
            return ~hole & (v[:, 2] > 1.42) & ~(inside & (v[:, 2] < 1.6))
        o = shell('Coif', field, 0.0, self.mat['mail'], keep, budget=9000)
        m = o.modifiers.new('s', 'SMOOTH')
        m.factor, m.iterations = 0.5, 3
        apply(o)
        self.hood = field
        wrap(o, [], (Vector((0, n.y - 0.02, 1.4)), Vector((0, n.y - 0.02, 2.0)), 0.105), 9)
        top = 1.60
        w = []
        for v in o.data.vertices:
            k = float(ease(v.co.z, top - 0.02, top + 0.09))
            chest = {a: b for a, b in self.nearest(v.co, 14).items()}
            for a in list(chest):
                if a.startswith(('upperarm', 'lowerarm', 'hand')):
                    chest['spine_05'] = chest.get('spine_05', 0) + chest.pop(a)
            w.append(mix(chest, {'head': 1.0} if k > 0.75 else {'head': k, 'neck_01': 0.5 * (1 - k), 'neck_02': 0.5 * (1 - k)}, k))
        weigh(o, self.rig, w)
        # nothing of the head is needed behind the edge of the hood
        for part in [q for q in bpy.data.objects if q.type == 'MESH' and q.name in ('Face', 'Brow', 'Beard', 'Mustache')]:
            def cut(bm):
                away = [v for v in bm.verts if v.co.y > e.y + 0.085 or v.co.z < 1.60
                        or np.hypot(v.co.x / 0.074, (v.co.z - e.z + 0.03) / 0.105) > 1 and sample(self.hood, v.co)[0] > -0.004]
                bmesh.ops.delete(bm, geom=away, context='VERTS')
            edit(part, cut)
        self.tuck(o)
        return self.done(o)

    def outline(self, z, count, extra):
        """The hood seen from above at one height."""
        c = Vector((0, self.eye.y + 0.098, z))
        rows = []
        for a in np.linspace(0, 2 * math.pi, count + 1)[:-1]:
            rows.append(march(self.hood, c, (math.sin(a), -math.cos(a), 0), 0.0, 0.2) + extra)
        return c, np.array(rows)

    def nasal(self):
        """The hero's helmet: a pointed iron cap with a brow band, four ribs and a bar over the nose."""
        n = 48
        brow = self.eye.z + 0.043
        c, r = self.outline(brow + 0.02, n, 0.0)
        ang = np.linspace(0, 2 * math.pi, n + 1)[:-1]
        half = max(r[n // 4], r[n * 3 // 4]) + 0.007  # half width, then front and back
        fore, aft = r[0] + 0.009, r[n // 2] + 0.007
        out = np.array([1 / math.sqrt((math.sin(a) / half) ** 2 + (math.cos(a) / (fore if math.cos(a) > 0 else aft)) ** 2) for a in ang])
        way = [Vector((math.sin(a), -math.cos(a), 0)) for a in ang]
        crown = 0.168
        shape = lambda t: (1 - t ** 2.35) ** 0.62 * (1 - 0.06 * t)
        at = lambda j, t, d=0.0: c + Vector((0, 0.012 * t, brow - c.z + crown * t)) + way[j] * (out[j] * shape(t) + d)
        rows = [[at(j, 0, -0.004) for j in range(n)]] + [[at(j, t) for j in range(n)] for t in (*np.linspace(0, 0.8, 11), 0.87, 0.93, 0.97, 0.992)]
        cap = join('Helm', [lathe(rows, True)], self.mat['steel'])
        crease(cap, 50)
        band = [[at(j, 0, d) + Vector((0, 0, h)) for j in range(n)] for h, d in ((-0.003, -0.003), (-0.003, 0.0035), (0.0, 0.0045), (0.027, 0.004), (0.030, 0.003), (0.030, -0.004))]
        trim, studs = [lathe(band)], []
        for j in range(0, n, 3):
            studs.append(dome(at(j, 0, 0.004) + Vector((0, 0, 0.0135)), way[j], 0.0045))
        for j in range(0, n, n // 4):
            ts = np.linspace(0.14, 0.985, 16)
            path = [at(j, t, 0.0) for t in ts]
            tangent = [(path[min(i + 1, 15)] - path[max(i - 1, 0)]).normalized() for i in range(16)]
            side = way[j].cross(Vector((0, 0, 1)))
            normal = [side.cross(t) * (1 if side.cross(t).dot(way[j] + Vector((0, 0, 0.5))) > 0 else -1) for t in tangent]
            trim.append(strip(path, normal, 0.0095, 0.0035, [side] * 16))
            studs += [dome(path[i] + normal[i] * 0.003, normal[i], 0.0036) for i in (2, 5, 8, 11, 13)]
        # the nose guard follows the face at a finger's distance
        nose = []
        for i in range(9):
            z = brow + 0.022 - i * 0.0125
            y = at(0, 0, 0.0).y - 0.0045 - max(0, i - 2) * 0.0016
            nose.append(Vector((0, y, z)))
        wide = [0.0125, 0.0125, 0.0125, 0.0125, 0.013, 0.0142, 0.0158, 0.0165, 0.0135]
        v = [q for p, w in zip(nose, wide) for q in (p + Vector((-w, 0.0045, 0)), p + Vector((-w, 0.001, 0)), p + Vector((0, -0.0035, 0)), p + Vector((w, 0.001, 0)), p + Vector((w, 0.0045, 0)))]
        f = [(i * 5 + j, i * 5 + j + 1, i * 5 + j + 6, i * 5 + j + 5) for i in range(8) for j in range(4)] + [(40, 41, 42, 43, 44), (0, 5, 10, 15, 20, 25, 30, 35, 40, 44, 39, 34, 29, 24, 19, 14, 9, 4)]
        trim.append((v, f))
        t = join('Trim', trim, self.mat['darksteel'])
        crease(t, 40)
        s = join('Rivets', studs, self.mat['steel'])
        s.data.shade_smooth()
        return self.helmet('NasalHelm', [cap, t, s])

    def great(self):
        """The rivals' great helm: a flat-topped bucket with eye slits, breathing holes and a brass cross."""
        n, e = 64, self.eye
        ang = np.linspace(0, 2 * math.pi, n + 1)[:-1]
        way = [Vector((math.sin(a), -math.cos(a), 0)) for a in ang]
        cy = e.y + 0.099
        # height above the eyes, half width, front, back
        rows = [(-0.163, 0.105, 0.132, 0.104), (-0.12, 0.109, 0.137, 0.111), (-0.05, 0.114, 0.137, 0.119), (0.0, 0.116, 0.135, 0.122), (0.028, 0.116, 0.132, 0.122),
                (0.07, 0.112, 0.124, 0.118), (0.108, 0.105, 0.113, 0.109), (0.121, 0.100, 0.107, 0.103), (0.127, 0.090, 0.097, 0.093)]

        def at(j, h, d=0.0):
            table = np.array(rows)
            w, fr, bk = (np.interp(h, table[:, 0], table[:, i]) for i in (1, 2, 3))
            a = ang[j % n] if isinstance(j, int) else j
            s, k = math.sin(a), math.cos(a)
            r = 1 / ((abs(s) / w) ** 2.15 + (abs(k) / (fr if k > 0 else bk)) ** 2.15) ** (1 / 2.15)
            r += 0.007 * max(0, 1 - abs((a + math.pi) % (2 * math.pi) - math.pi) / 0.4) * float(ease(h, 0.12, 0.02))  # a keel down the front
            return Vector((s * (r + d), cy - k * (r + d), e.z + h))
        hs = sorted({*[r[0] for r in rows], -0.09, -0.02, 0.05, 0.09})
        shell_rows = [[at(j, -0.163, -0.003) for j in range(n)]] + [[at(j, h) for j in range(n)] for h in hs]
        pot = join('Helm', [lathe(shell_rows, True)], self.mat['steel'])
        crease(pot, 38)
        trim, studs, dark = [], [], []
        ringed = lambda h, half, thick=0.0028: lathe([[at(j, h + dh, d) for j in range(n)] for dh, d in ((-half, -0.002), (-half, thick), (half, thick), (half, -0.002))])
        trim += [ringed(0.046, 0.0085), ringed(-0.156, 0.007), ringed(0.1105, 0.006)]
        for h in (0.046, -0.156, 0.1105):
            studs += [dome(at(j, h, 0.0028), way[j], 0.0038) for j in range(2, n, 4)]
        up = [at(0, h, 0.0) for h in np.linspace(-0.150, 0.038, 14)]
        brass = [strip(up, [(0, -1, 0)] * 14, 0.0125, 0.0042, [(1, 0, 0)] * 14)]
        across = [at(float(a), 0.004, 0.0) for a in np.linspace(-1.15, 1.15, 31)]
        lips = lambda h, half, d: strip([at(float(a), h, 0.0) for a in np.linspace(0.13, 1.02, 14)], [way_of(a) for a in np.linspace(0.13, 1.02, 14)], half, d, [(0, 0, 1)] * 14)
        way_of = lambda a: (math.sin(a), -math.cos(a), 0)
        for sign in (1, -1):
            a = np.linspace(0.13, 1.0, 16) * sign
            path = [at(float(x), 0.004, 0.0) for x in a]
            nor = [way_of(x) for x in a]
            brass.append(strip([p + Vector((0, 0, 0.0125)) for p in path], nor, 0.0052, 0.0042, [(0, 0, 1)] * 16))
            brass.append(strip([p - Vector((0, 0, 0.0125)) for p in path], nor, 0.0052, 0.0042, [(0, 0, 1)] * 16))
            dark.append(strip(path, nor, 0.0076, 0.0007, [(0, 0, 1)] * 16))
            studs += [dome(at(float(x), 0.004 + h, 0.004), way_of(x), 0.003) for x in np.linspace(0.18, 0.98, 6) * sign for h in (0.0125, -0.0125)]
            for i in range(4):
                for j in range(4 - (i == 3)):
                    x = (0.26 + j * 0.155 + (i % 2) * 0.06) * sign
                    p, d = at(float(x), -0.045 - i * 0.019, 0.0006), Vector(way_of(x))
                    side = d.cross(Vector((0, 0, 1)))
                    ringv = [p + side * math.cos(q) * 0.0034 + Vector((0, 0, math.sin(q) * 0.0034)) for q in np.linspace(0, 2 * math.pi, 9)[:-1]]
                    dark.append((ringv, [tuple(range(8))]))
        studs += [dome(at(0, h, 0.0042), way[0], 0.0036) for h in np.linspace(-0.138, 0.03, 8)]
        t = join('Trim', trim, self.mat['darksteel'])
        crease(t, 40)
        b = join('Brass', brass, self.mat['brass'])
        crease(b, 40)
        s = join('Rivets', studs, self.mat['steel'])
        s.data.shade_smooth()
        d = join('Dark', dark, self.mat['dark'])
        return self.helmet('GreatHelm', [pot, t, b, s, d])

    def helmet(self, name, parts):
        for p in parts:
            boxed(p, 0.4)
        bpy.ops.object.select_all(action='DESELECT')
        for p in parts:
            p.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.join()
        o = parts[0]
        o.name = o.data.name = name
        self.stiff(o, {'head': 1.0})
        return self.done(o)

    def poleyns(self):
        """Domed knee plates over the mail."""
        f = soften(self.body, 0.01)
        parts, studs, w = [], [], []
        for s in 'lr':
            k = self.bone[f'calf_{s}'] + Vector((0, 0, 0.012))
            rows = []
            for a, bulge in ((0.0, 0.0), (0.35, 0), (0.7, 0), (1.0, 0), (1.2, 0), (1.28, -0.004)):
                rows.append([])
                for q in np.linspace(0, 2 * math.pi, 25)[:-1]:
                    x, z = math.cos(q) * a, math.sin(q) * a
                    d = Vector((math.sin(x * 0.95), -math.cos(x * 0.95), 0))
                    c = k + Vector((0, 0, z * 0.062))
                    r = march(f, c, d, 0.0, 0.14)
                    rows[-1].append(c + d * (r + 0.009 + 0.012 * math.cos(min(1.3, a) * 1.2) + bulge))
            v, fc = lathe(rows[::-1], True)
            parts.append((v, fc))
        o = join('Poleyns', parts, self.mat['steel'])
        crease(o, 50)
        boxed(o, 0.3)
        weigh(o, self.rig, [{f'thigh_{"l" if v.co.x > 0 else "r"}': 0.5, f'calf_{"l" if v.co.x > 0 else "r"}': 0.5} for v in o.data.vertices])
        return self.done(o)

    def grip(self, s):
        """Centre of the closed fist, the way a held rod runs through it (towards the thumb) and the way the palm faces."""
        b = self.bone
        up = (b[f'index_01_{s}'] - b[f'pinky_01_{s}']).normalized()
        along = (b[f'middle_01_{s}'] - b[f'hand_{s}']).normalized()
        palm = along.cross(up)
        if palm.dot(Vector((-1 if s == 'l' else 1, 0, -1))) < 0:  # arms are down at the sides, palms in
            palm.negate()
        return b[f'middle_01_{s}'] - along * 0.012 + palm.normalized() * 0.034, up, palm.normalized()

    def sword(self):
        at, up, palm = self.grip('r')
        flat = up.cross(palm).normalized()  # the edge leads along the knuckles
        up = (up + flat * 0.16).normalized()
        edge = (flat - up * flat.dot(up)).normalized()
        side = up.cross(edge)
        put = lambda h, e, s: at + up * h + edge * e + side * s
        rows = []
        for t in (*np.linspace(0, 0.9, 13), 0.95, 0.98):  # blade: 78 cm, flattened with a hollow down the middle
            h, w = 0.075 + t * 0.78, 0.0255 * (1 - 0.42 * t) * (1 if t < 0.88 else math.sqrt(max(0.02, 1 - ((t - 0.88) / 0.12) ** 2)))
            k = 0.0029 * (1 - 0.45 * t)
            hollow = k * (0.35 if t < 0.66 else 0.95)
            rows.append([put(h, -w, 0), put(h, -w * 0.42, k), put(h, 0, hollow), put(h, w * 0.42, k), put(h, w, 0), put(h, w * 0.42, -k), put(h, 0, -hollow), put(h, -w * 0.42, -k)])
        rows.append([put(0.075 + 0.78, 0, 0)] * 8)
        blade = join('Sword', [lathe(rows)], self.mat['blade'])
        crease(blade, 12)
        guard = [rod(put(0.07, -0.098, 0), put(0.066, 0, 0), 0.0072), rod(put(0.066, 0, 0), put(0.07, 0.098, 0), 0.0072)]
        pommel = []
        for d, r in ((-0.0125, 0.014), (-0.009, 0.022), (-0.004, 0.0255), (0.004, 0.0255), (0.009, 0.022), (0.0125, 0.014)):
            pommel.append([put(-0.077, math.cos(q) * r, 0) + side * d + up * math.sin(q) * r for q in np.linspace(0, 2 * math.pi, 25)[:-1]])
        cap = lathe(pommel, True)
        cap[0].append(np.mean(pommel[0], 0))
        cap[1].extend((j, (j + 1) % 24, len(cap[0]) - 1) for j in range(24))
        fit = join('Guard', [*guard, cap], self.mat['darksteel'])
        crease(fit, 35)
        hilt = []
        for i, h in enumerate(np.linspace(-0.055, 0.062, 40)):
            r = 0.0128 + 0.0012 * math.sin(i * 1.5) + 0.0016 * math.cos((h - 0.004) * 27)
            hilt.append([put(h, math.cos(q) * r * 1.15, math.sin(q) * r * 0.85) for q in np.linspace(0, 2 * math.pi, 13)[:-1]])
        wrapg = join('Hilt', [lathe(hilt)], self.mat['leather'])
        wrapg.data.shade_smooth()
        for p in (fit, wrapg):
            boxed(p, 0.3)
        layer = blade.data.uv_layers.new(name='UVMap').uv  # along the blade, and from edge to edge
        for l in blade.data.loops:
            q = blade.data.vertices[l.vertex_index].co - at
            layer[l.index].vector = (q.dot(up), 0.5 + q.dot(edge) / 0.056)
        bpy.ops.object.select_all(action='DESELECT')
        for p in (blade, fit, wrapg):
            p.select_set(True)
        bpy.context.view_layer.objects.active = blade
        bpy.ops.object.join()
        blade.name = blade.data.name = 'Sword'
        self.stiff(blade, {'hand_r': 1.0})
        self.blade = [list(put(0.08, 0, 0)), list(put(0.85, 0, 0))]
        return self.done(blade)

    def shield(self):
        """A curved kite shield on the left forearm, painted by the app: the picture covers its 60 by 100 cm."""
        b = self.bone
        a, d = b['lowerarm_l'], (b['hand_l'] - b['lowerarm_l']).normalized()
        _, up, palm = self.grip('l')
        out = -palm + d * palm.dot(d)  # the back of the hand
        out.normalize()
        high = d.cross(out).normalized()
        if high.dot(up) < 0:
            high = -high
        # held across the arm, a little tilted
        high = (high * 0.94 + d * 0.34).normalized()
        wide = high.cross(out).normalized()
        c = a + d * 0.20 + out * 0.118
        self.shieldat = [list(c), list(out)]
        width = lambda v: 0.27 * (math.sqrt(max(0, 1 - ((v - 0.24) / 0.262) ** 2)) ** 0.62 if v > 0.24 else max(0.0, 1 - ((0.24 - v) / 0.76) ** 1.75) ** 0.8)
        vs = [*np.linspace(-0.515, 0.24, 26), *(0.24 + 0.26 * math.sin(t) for t in np.linspace(0.1, math.pi / 2, 12))]
        nu, grid = 17, []
        for v in vs:
            w = max(0.004, width(v))
            grid.append([(u * w, v * 0.88) for u in np.linspace(-1, 1, nu)])
        bend = lambda x, v, t: c + wide * (0.42 * math.sin(x / 0.42)) + high * v + out * (t - 0.42 * (1 - math.cos(x / 0.42)) - 0.10 * (v - 0.05) ** 2)

        def sheet(t):
            return [bend(x, v, t) for row in grid for x, v in row]
        m, k = len(vs), nu
        quads = [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(m - 1) for j in range(k - 1)]
        uv = [(0.5 + x / 0.6, (v + 0.47) / 0.94) for row in grid for x, v in row]
        front = add('Shield', sheet(0.0), quads, self.mat['shield'], uv)
        back = add('Back', sheet(-0.009), [q[::-1] for q in quads], self.mat['wood'], [(x * 1.3, y * 1.6) for x, y in uv])
        for o, sign in ((front, 1), (back, -1)):
            if o.data.polygons[len(quads) // 2].normal.dot(out) * sign < 0:
                edit(o, lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces))
            o.data.shade_smooth()
        rim = [*[grid[i][0] for i in range(m)], *[grid[-1][j] for j in range(1, k)], *[grid[i][-1] for i in range(m - 2, -1, -1)]]
        ring = [bend(x, v, -0.0045) for x, v in rim]
        rows = []
        for i, p in enumerate(ring):
            t = (ring[(i + 1) % len(ring)] - ring[i - 1]).normalized()
            s = t.cross(out).normalized()
            rows.append([p + s * (math.cos(q) * 0.0065) + out * (math.sin(q) * 0.0085) for q in np.linspace(0, 2 * math.pi, 9)[:-1]])
        edge = join('Rim', [lathe([*rows, rows[0]])], self.mat['darksteel'])
        crease(edge, 50)
        boss = [[bend(math.cos(q) * r, 0.17 + math.sin(q) * r, h) for q in np.linspace(0, 2 * math.pi, 25)[:-1]] for r, h in ((0.078, 0.0), (0.076, 0.004), (0.058, 0.005), (0.053, 0.014), (0.042, 0.028), (0.026, 0.037), (0.01, 0.041))]
        knob = lathe(boss, True)
        nails = [dome(bend(math.cos(q) * 0.067, 0.17 + math.sin(q) * 0.067, 0.0045), out, 0.005) for q in np.linspace(0, 2 * math.pi, 9)[:-1]]
        boss = join('Boss', [knob, *nails], self.mat['steel'])
        crease(boss, 40)
        straps = []
        for t, r in ((0.07, 0.055), (0.24, 0.036)):
            p = a + d * t
            loop = [p + (out * math.cos(q) + d.cross(out) * math.sin(q)) * (r + 0.012 if abs(math.cos(q)) < 0.6 else r + 0.012) for q in np.linspace(-2.6, 2.6, 15)]
            straps.append(strip(loop, [(x - p) for x in loop], 0.014, 0.003, [d] * 15))
        band = join('Straps', straps, self.mat['belt'])
        parts = [front, back, edge, boss, band]
        for p in (edge, boss, band):
            boxed(p, 0.3)
        bpy.ops.object.select_all(action='DESELECT')
        for p in parts:
            p.select_set(True)
        bpy.context.view_layer.objects.active = front
        bpy.ops.object.join()
        front.name = front.data.name = 'Shield'
        self.stiff(front, {'lowerarm_l': 1.0})
        return self.done(front)


def rod(a, b, r, sides=10):
    a, b = Vector(a), Vector(b)
    q = (b - a).to_track_quat('Z', 'Y')
    rows = [[p + q @ Vector((math.cos(k) * s, math.sin(k) * s, 0)) for k in np.linspace(0, 2 * math.pi, sides + 1)[:-1]] for p, s in ((a, r * 0.6), (a, r), (b, r), (b, r * 0.6))]
    return lathe(rows)


def wrap(o, limbs, trunk, arm_x):
    """Texture coordinates in metres, wound round whichever limb a face belongs to."""
    uv = (o.data.uv_layers or [o.data.uv_layers.new(name='UVMap')])[0].uv
    frames = []
    for a, b, r in [*limbs, trunk]:
        d = (b - a).normalized()
        front = Vector((0, -1, 0))
        front = (front - d * front.dot(d)).normalized()
        frames.append((a, b, d, front, d.cross(front), r))
    for p in o.data.polygons:
        c, best, least = p.center, frames[-1], 1e9
        for f in frames[:-1]:
            a, b, d, _, _, r = f
            t = min(1, max(0, (c - a).dot(b - a) / (b - a).length_squared))
            far = (c - (a + (b - a) * t)).length / r
            inside = t > 0.12 or f[0].z > 1.2 and abs(c.x) > arm_x
            if far < least and far < 2.0 and inside:
                least, best = far, f
        a, _, d, x, y, r = best
        ref = math.atan2((c - a).dot(y), (c - a).dot(x))
        for l in p.loop_indices:
            q = o.data.vertices[o.data.loops[l].vertex_index].co - a
            k = math.atan2(q.dot(y), q.dot(x))
            k += round((ref - k) / (2 * math.pi)) * 2 * math.pi
            uv[l].vector = (k * r, q.dot(d))
