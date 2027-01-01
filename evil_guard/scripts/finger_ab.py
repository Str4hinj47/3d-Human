"""Controlled finger test on the shipped GLB: identical body pose, fingers only.
Renders (A) straight, (B) curled, (C) curled + X-ray of the finger bones."""
import bpy, math, numpy as np
from mathutils import Matrix, Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/user/work/export/evil_guard_final.glb')
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = next(o for o in bpy.data.objects if o.type == 'MESH')
sc = bpy.context.scene
DIG = ('thumb', 'index', 'middle', 'ring', 'pinky')
fbs = [b.name for b in rig.data.bones if b.name.split('_')[0] in DIG and b.name.split('_')[1].startswith('0')]
print("finger bones found:", len(fbs))


def to_rest():
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def curl_all(p_deg, d_deg):
    for nm in fbs:
        pb = rig.pose.bones[nm]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (math.radians(-(p_deg if nm.endswith('1') else d_deg)), 0.0, 0.0)
    bpy.context.view_layer.update()


def snap():
    dg = bpy.context.evaluated_depsgraph_get()
    e = ob.evaluated_get(dg)
    P = np.empty(len(e.data.vertices) * 3); e.data.vertices.foreach_get('co', P)
    return P.reshape(-1, 3)


sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.device = 'CPU'
sc.render.resolution_x = sc.render.resolution_y = 700
wd = sc.world or bpy.data.worlds.new('W'); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes['Background'].inputs[0].default_value = (0.23, 0.25, 0.28, 1)
for nm, en, rot in (('key', 5.0, (48, -12, 18)), ('rim', 1.8, (65, 22, 200))):
    L = bpy.data.lights.new(nm, 'SUN'); L.energy = en; L.angle = math.radians(6)
    o = bpy.data.objects.new(nm, L); sc.collection.objects.link(o)
    o.rotation_euler = tuple(math.radians(a) for a in rot)

to_rest()
A = snap()
hand = (A[:, 0] > 0.44) & (A[:, 2] < 1.00)
ctr = (A[hand].min(0) + A[hand].max(0)) / 2
print("hand centre:", tuple(round(v, 3) for v in ctr), "size:", tuple(round(v, 3) for v in A[hand].ptp(0)))

cams = []
for tag, rot in (('outer', 0.0), ('inner', math.radians(75))):
    cd = bpy.data.cameras.new('c' + tag); cd.type = 'ORTHO'; cd.ortho_scale = 0.235
    o = bpy.data.objects.new('c' + tag, cd); sc.collection.objects.link(o)
    d = Vector((math.sin(rot), -math.cos(rot), 0.34)).normalized()
    o.location = Vector(ctr) + d * 1.5
    o.rotation_euler = (math.pi / 2 - math.asin(d.z), 0.0, math.atan2(d.x, -d.y))
    cams.append((tag, o))


def shoot(path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


for tag, o in cams:                                    # A: straight
    sc.camera = o
    shoot(f'/home/user/work/renders/fing_A_{tag}.png')

curl_all(52, 42)                                       # B: curled
B = snap()
for tag, o in cams:
    sc.camera = o
    shoot(f'/home/user/work/renders/fing_B_{tag}.png')

# C: same curled pose, skin X-rayed, finger bones emissive inside
mat = ob.data.materials[0]
mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 0.30
mat.blend_method = 'BLEND'
me = bpy.data.meshes.new('fp'); fo = bpy.data.objects.new('FingerProxy', me)
sc.collection.objects.link(fo)
V, F, FM = [], [], []
mi = {}
for grp, col in (('p1', (0.15, 0.95, 1.0)), ('p2', (1.0, 0.45, 0.85))):
    m = bpy.data.materials.new('fp_' + grp); m.use_nodes = True
    n = m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Emission Color'].default_value = (*col, 1); n.inputs['Emission Strength'].default_value = 2.2
    n.inputs['Base Color'].default_value = (*col, 1)
    me.materials.append(m); mi[grp] = len(me.materials) - 1
for b in rig.data.bones:
    if b.name not in fbs:
        continue
    pb = rig.pose.bones[b.name]
    h = rig.matrix_world @ pb.matrix.translation
    t = rig.matrix_world @ (pb.matrix @ Vector((0, b.length, 0)))   # bones run along local +Y
    k = 'p1' if b.name.endswith('_01') else 'p2'
    d = (t - h); L = d.length
    if L < 1e-6:
        continue
    d = d / L
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))
    x = ref.cross(d).normalized(); y = d.cross(x); r = 0.0055
    base = len(V); N = 8
    for i in range(N):
        a = 2 * math.pi * i / N
        off = x * (r * math.cos(a)) + y * (r * math.sin(a))
        V.append(tuple(h + off)); V.append(tuple(t + off))
    for i in range(N):
        i0 = base + 2 * i; i1 = base + 2 * ((i + 1) % N)
        F.append((i0, i1, i1 + 1, i0 + 1)); FM.append(mi[k])
me.from_pydata(V, [], F); me.update()
for tag, o in cams:
    sc.camera = o
    shoot(f'/home/user/work/renders/fing_C_{tag}.png')

# numbers, straight vs curled, in the palm's frame
from fingers import DIGITS as _D, ROW_ORIGIN as _O, ROW_AXIS as _R, PLATE_Z as _PZ
palm = (A[:, 0] > 0.455) & (A[:, 2] >= _PZ) & (A[:, 2] < _PZ + 0.045)
ca, cb = A[palm].mean(0), B[palm].mean(0)
H = (A[palm] - ca).T @ (B[palm] - cb); U, S, Vt = np.linalg.svd(H)
R = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
print("\nFINGER CURL, isolated (same body pose, palm rigid frame):")
def _t(X):
    return (X[:, 0] - _O[0]) * _R[0] + (X[:, 1] - _O[1]) * _R[1]
_tA = _t(A)
for nm, (tb0, tb1), _m, _p, _tip in _D:
    lo, hi = (0.895 if nm == 'thumb' else 0.80), _PZ
    m = (A[:, 0] > 0.44) & (A[:, 2] < lo + (hi - lo)) & (A[:, 2] > lo) & (_tA >= tb0) & (_tA < tb1)
    if m.sum() < 8:
        continue
    Pa = A[m] - ca
    Pb = (B[m] - cb) @ np.linalg.inv(R.T)
    dd = np.abs(Pb - Pa).max(1)
    print(f"  {nm:7s} n={int(m.sum()):4d}  mean {dd.mean()*1000:5.1f} mm  tip(95%) {np.quantile(dd,0.95)*1000:5.1f} mm")
print(f"  PALM residual {np.abs((B[palm]-cb) - (A[palm]-ca)@R.T).max(1).mean()*1000:.2f} mm | forearm moved "
      f"{np.abs((B[(A[:,0]>0.40)&(A[:,2]>1.02)]-cb) @ np.linalg.inv(R.T) - (A[(A[:,0]>0.40)&(A[:,2]>1.02)]-ca)).max(1).mean()*1000:.1f} mm")
