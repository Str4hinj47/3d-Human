"""Numpy rasteriser for the shipped GLB - independent of any importer.

Blender's glTF import showed the new primitive as shards while every numeric check said the
data was right, so this evaluates the skinning straight out of the file (same code path the
verifier uses) and draws the triangles itself. If the file is wrong, this shows it.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb, accessor
from rig_eval import Rig

GLB = sys.argv[1] if len(sys.argv) > 1 else '/home/user/work/export/evil_guard_axe.glb'
CLIP = sys.argv[2] if len(sys.argv) > 2 else 'Idle'
FRAME = int(sys.argv[3]) if len(sys.argv) > 3 else 1
PRIM = int(sys.argv[4]) if len(sys.argv) > 4 else 1     # 0 = body, 1 = axe
W, H = 900, 900

glb, bc, _ = read_glb(GLB)
rig = Rig(glb, bc)
skin = glb['skins'][0]
joint_nodes = np.array([int(j) for j in skin['joints']])
ib = accessor(glb, bc, skin['inverseBindMatrices'])
ibm = np.stack([ib[k].reshape(4, 4).T for k in range(len(ib))])   # already inverse-bind
times = rig.frame_times(CLIP)
t = float(times[min(FRAME - 1, len(times) - 1)])
Wm = rig.world(CLIP, t)

prim = glb['meshes'][PRIM]['primitives'][0]
pos = accessor(glb, bc, prim['attributes']['POSITION']).astype(np.float64)
nrm = accessor(glb, bc, prim['attributes']['NORMAL']).astype(np.float64)
idx = accessor(glb, bc, prim['indices']).reshape(-1, 3).astype(np.int64)
J = accessor(glb, bc, prim['attributes']['JOINTS_0']).astype(np.int64)
Wt = accessor(glb, bc, prim['attributes']['WEIGHTS_0']).astype(np.float64)
Wt = Wt / np.maximum(Wt.sum(1, keepdims=True), 1e-9)

out = np.zeros_like(pos)
outn = np.zeros_like(nrm)
for c in range(4):
    live = Wt[:, c] > 1e-6
    if not live.any():
        continue
    jj = J[live, c]
    M = np.stack([Wm[int(joint_nodes[j])] @ ibm[int(j)] for j in jj])   # (k,4,4)
    v = pos[live]
    out[live] = np.einsum('kij,kj->ki', M[:, :3, :3], v) + M[:, :3, 3]
    outn[live] = np.einsum('kij,kj->ki', M[:, :3, :3], nrm[live])
pos, nrm = out, outn
nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)

target = np.array([-0.55, 1.00, 0.10]) if PRIM else np.array([0.0, 0.95, 0.0])
VIEW = {'front': np.array([-0.15, -1.0, 0.15]), 'three': np.array([-0.80, -0.60, 0.20]),
        'side': np.array([-1.0, -0.05, 0.05])}
name = sys.argv[5] if len(sys.argv) > 5 else 'three'
d = VIEW[name]
d = d / np.linalg.norm(d)
up = np.array([0.0, 1.0, 0.0])            # glTF is y-up
fwd = -d                                  # the camera sits at target + d*dist, looks back
r = np.cross(up, fwd); r /= np.linalg.norm(r)
u = np.cross(fwd, r)
cam = target + d * (2.1 if PRIM else 3.4)
q = pos - cam
x = q @ r; y = q @ u; z = q @ fwd
keep = z > 1e-4
tri = idx[(keep[idx[:, 0]] | keep[idx[:, 1]] | keep[idx[:, 2]])]
s = (min(W, H) * 0.5)
focal = 900.0
xs = focal * (x / np.maximum(z, 1e-6)) + W / 2
ys = H / 2 - focal * (y / np.maximum(z, 1e-6))
L = np.array([-0.4, -0.85, 0.35]); L /= np.linalg.norm(L)
sh = np.clip(nrm @ L, 0, 1) * 0.85 + 0.15
depth = z[idx].mean(1)
order = np.argsort(-depth)
img = Image.new('RGB', (W, H), (30, 32, 38))
dr = ImageDraw.Draw(img)
for k in order:
    a, b, c = tri[k]
    if not (keep[a] and keep[b] and keep[c]):
        continue
    g = float(sh[a] + sh[b] + sh[c]) / 3.0
    col = (int(120 * g + 25), int(122 * g + 25), int(128 * g + 28)) if PRIM else (int(110 * g + 25), int(105 * g + 24), int(100 * g + 22))
    dr.polygon([(xs[a], ys[a]), (xs[b], ys[b]), (xs[c], ys[c])], fill=col, outline=col)
path = '/home/user/work/renders/raster_%s_%s_f%03d_p%d.png' % (CLIP.lower(), name, FRAME, PRIM)
img.save(path)
print('wrote', path, 'tris drawn', len(order), 'verts', len(pos))
