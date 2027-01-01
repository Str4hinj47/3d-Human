"""Ground truth for the shipped GLB: reproduce the renderer's skinning in numpy.

p' = MESHNODE_world * SUM_i w_i * (A_i * IBM_i) * p      (A_i = joint node world matrix)

Nothing here depends on Blender's coordinate conventions, so the numbers are what the
preview actually draws. Reports, per named region:
  bind error   |p'_frame1 - p_rest|          should be ~0 for a consistent bind
  bone gap     |skin centroid - joint tail|   should be constant across the clip
  detach       how much the digit's distance to the palm changes over the clip
"""
import struct, json, sys, numpy as np

GLB = sys.argv[1] if len(sys.argv) > 1 else 'export/evil_guard_final.glb'
CLIP = sys.argv[2] if len(sys.argv) > 2 else 'Idle'

raw = open(GLB, 'rb').read()
assert raw[:4] == b'glTF'
off = 12
chunks = []
while off < len(raw):
    ln, typ = struct.unpack('<II', raw[off:off + 8])
    chunks.append((typ, raw[off + 8:off + 8 + ln]))
    off += 8 + ln
g = json.loads(chunks[0][1])
BIN = chunks[1][1]

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def acc(i):
    a = g['accessors'][i]
    bv = g['bufferViews'][a['bufferView']]
    dt = np.dtype(CT[a['componentType']])
    n = NC[a['type']]
    stride = bv.get('byteStride') or dt.itemsize * n
    base = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    arr = np.frombuffer(BIN, dtype=dt, count=a['count'] * n, offset=base * 1 if False else base)
    if stride != dt.itemsize * n:
        buf = np.frombuffer(BIN, dtype=np.uint8, count=a['count'] * stride, offset=base)
        arr = buf.reshape(a['count'], stride)[:, :dt.itemsize * n].copy().view(dt).reshape(a['count'], n)
    else:
        arr = arr.reshape(a['count'], n)
    if a.get('normalized') and dt.itemsize < 4:
        arr = arr.astype(np.float32) / (65535.0 if dt.itemsize == 2 else 255.0)
    return arr


def quat_mat(q):
    x, y, z, w = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]], dtype=np.float64)


def local(ni, anim=None, t=None):
    """local 4x4 of node ni, with animated TRS overrides applied to the components."""
    n = g['nodes'][ni]
    T = np.array(n.get('translation', [0.0, 0.0, 0.0]), dtype=np.float64)
    Rq = np.array(n.get('rotation', [0.0, 0.0, 0.0, 1.0]), dtype=np.float64)
    S = np.array(n.get('scale', [1.0, 1.0, 1.0]), dtype=np.float64)
    M = np.array(n['matrix'], dtype=np.float64).reshape(4, 4).T if 'matrix' in n else None
    if anim is not None and ni in anim:
        for path, (ai, ao, interp) in anim[ni].items():
            times = acc(ai)[:, 0]
            vals = acc(ao)
            if t <= times[0] or interp == 'STEP':
                k = int(np.searchsorted(times, t, side='right')) - 1
                v = vals[max(k, 0)] if t > times[0] else vals[0]
                if interp == 'STEP' and t > times[0]:
                    v = vals[min(max(int(np.searchsorted(times, t)) - 1, 0), len(vals) - 1)]
            else:
                k = min(int(np.searchsorted(times, t)), len(times) - 1)
                t0, t1 = times[k - 1], times[k]
                f = 0.0 if t1 == t0 else min(max((t - t0) / (t1 - t0), 0.0), 1.0)
                v = vals[k - 1] + f * (vals[k] - vals[k - 1])
                if path == 'rotation':
                    v = v / np.linalg.norm(v)
            if path == 'translation':
                T = v.astype(np.float64)
            elif path == 'rotation':
                Rq = v.astype(np.float64)
            elif path == 'scale':
                S = v.astype(np.float64)
    if M is not None and anim is None:
        return M
    m = np.eye(4)
    m[:3, :3] = quat_mat(Rq) * S      # column scale, matching glTF T*R*S
    m[:3, 3] = T
    return m


nodes = g['nodes']
children_of = {i: nodes[i].get('children', []) for i in range(len(nodes))}
par = {}
for i in range(len(nodes)):
    for c in children_of[i]:
        par[c] = i


def chain(root, ni):
    out, cur = [], ni
    while cur is not None and cur != root:
        out.append(cur); cur = par.get(cur)
    return list(reversed(out))


sk = g['skins'][0]
J = sk['joints']
IBM = np.stack([acc(sk['inverseBindMatrices'])[k].reshape(4, 4).T for k in range(len(J))]).astype(np.float64)
jname = [nodes[i].get('name', f'#{i}') for i in J]
jidx = {nm: k for k, nm in enumerate(jname)}
mesh_node = next(i for i, n in enumerate(nodes) if 'skin' in n)
root_node = par.get(J[0])
print(f"clip {CLIP}: mesh node '{nodes[mesh_node].get('name')}' world={bool(root_node)} | "
      f"skeleton root node '{nodes[root_node].get('name') if root_node is not None else 'None'}' "
      f"T={nodes[root_node].get('translation') if root_node is not None else None} "
      f"R={nodes[root_node].get('rotation') if root_node is not None else None}")
print(f"mesh node T={nodes[mesh_node].get('translation')} R={nodes[mesh_node].get('rotation')} "
      f"S={nodes[mesh_node].get('scale')}")

prim = g['meshes'][nodes[mesh_node]['mesh']]['primitives'][0]
P = acc(prim['attributes']['POSITION']).astype(np.float64)
JI = acc(prim['attributes']['JOINTS_0']).astype(np.int64)
W = acc(prim['attributes']['WEIGHTS_0']).astype(np.float64)
W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
print(f"prim verts={len(P)} joints shape={JI.shape} weights sum~{W.sum(1).mean():.3f}")

an = next(a for a in g['animations'] if a['name'] == CLIP)
lut = {}
for c in an['channels']:
    s = an['samplers'][c['sampler']] if 'samplers' in an else g['samplers'][c['sampler']]
    lut.setdefault(c['target']['node'], {})[c['target']['path']] = (
        s['input'], s['output'], s.get('interpolation', 'LINEAR'))
times = acc(min((an['samplers'][c['sampler']] if 'samplers' in an else g['samplers'][c['sampler']])['input']
                for c in an['channels']))[:, 0] if False else None
allt = [acc((an['samplers'][c['sampler']] if 'samplers' in an else g['samplers'][c['sampler']])['input'])[:, 0]
        for c in an['channels']]
T = np.unique(np.concatenate(allt))


def joints_at(t):
    A = []
    for ni in J:
        m = np.eye(4)
        if root_node is not None:
            m = m @ local(root_node)
        for x in chain(root_node, ni):
            m = m @ local(x, lut, t)
        A.append(m)
    return np.array(A)


# simpler, correct accumulation
def skin2(t):
    A = joints_at(t)
    out = np.zeros((len(P), 3))
    Hom = np.hstack([P, np.ones((len(P), 1))])
    for k in range(JI.shape[1]):
        w = W[:, k]
        sel = w > 1e-4
        if not sel.any():
            continue
        idx = np.where(sel)[0]
        Mm = np.matmul(A[JI[idx, k]], IBM[JI[idx, k]])
        pt = np.einsum('nij,nj->ni', Mm, Hom[idx])
        out[idx] += w[idx, None] * pt[:, :3]
    return out


REG = {}
for nm in jname:
    REG[nm] = np.where((JI == jidx[nm]).any(1) & (W > 0.5).any(1))[0]

DIG = ['thumb', 'index', 'middle', 'ring', 'pinky']
print("\n  region              bindErr@f1 (mm)   boneGap mean/min/max (mm)      detach (mm)")
rest = None
seq = [T[0], T[len(T) // 2], T[-2] if len(T) > 3 else T[-1]]
store = {}
for t in seq:
    S = skin2(t)
    A = joints_at(t)
    store[t] = (S, A)
    if rest is None:
        rest = S
first = True
for nm in ['hand.L', 'forearm.L'] + [f'{d}_02.L' for d in DIG] + [f'{d}_01.L' for d in DIG]:
    ids = REG.get(nm)
    if ids is None or not len(ids):
        continue
    e = np.linalg.norm(store[seq[0]][0][ids] - P[ids], axis=1) * 1000
    gaps = []
    for t in seq:
        S, A = store[t]
        c = S[ids].mean(0)
        M = A[jidx[nm]]
        tail = M[:3, :3] @ np.array([0, 1, 0], dtype=np.float64) + M[:3, 3]   # glTF joint local +Y? see note
        gaps.append(np.linalg.norm(c - tail))
    d = max(gaps) - min(gaps)
    print(f"  {nm:16s} {e.mean():10.1f}        " + "  ".join(f"{x*1000:6.1f}" for x in gaps) +
          f"   {d*1000:8.1f}" + ("   <- MOVES AWAY" if d * 1000 > 4 else ""))
    first = False
print("\nnote: glTF joint +Y vs +Z tail direction both listed below")
for nm in ['index_02.L', 'pinky_02.L']:
    A = joints_at(seq[0])[jidx[nm]]
    for ax, lbl in (((0, 1, 0), '+Y'), ((0, 0, 1), '+Z')):
        v = A[:3, :3] @ np.array(ax, dtype=np.float64) + A[:3, 3]
        print(f"  {nm:14s} tail along {lbl} world = ({v[0]:+.3f},{v[1]:+.3f},{v[2]:+.3f})")
    ids = REG[nm]
    if len(ids):
        print(f"  {'':14s} skin centroid         = ({store[seq[0]][0][ids,0].mean():+.3f},"
              f"{store[seq[0]][0][ids,1].mean():+.3f},{store[seq[0]][0][ids,2].mean():+.3f})  n={len(ids)}")
