"""Gate: does the numpy evaluator reproduce the Blender-measured grip probe?

Every carry-pose and axe-placement number downstream depends on this agreement, so
it is checked against four independent clips before anything is built.
"""
import json
import sys

import numpy as np

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb
from rig_eval import Rig

glb, bc, blob = read_glb('/home/user/work/export/evil_guard_final.glb')
rig = Rig(glb, bc)
probe = json.load(open('/home/user/work/export/grip_probe.json'))
grip_local = np.array(probe['grip_local'] + [1.0])
axis_local = np.array(probe['axis_local'])

hand = rig.idx['hand.R']
ua = rig.idx['upper_arm.R']
fa = rig.idx['forearm.R']

print('clip   | evaluator grip height range | probe (Blender z)   | axis->gltf mean | probe mean | pass')
ok_all = True
for clip in ('Idle', 'Walk', 'Wave', 'Slash'):
    ts = rig.frame_times(clip)
    G, A = [], []
    for t in ts:
        W = rig.world(clip, float(t))
        G.append(W[hand] @ grip_local)
        A.append(W[hand][:3, :3] @ axis_local)
    G = np.array(G)
    A = np.array(A)
    A /= np.linalg.norm(A, axis=1, keepdims=True)
    mean = A.mean(0); mean /= np.linalg.norm(mean)
    # glTF (x, y_up, z_fwd) -> Blender (x, y_back, z_up):  b = (x, -z, y)
    g_gltf = [round(float(G[:, 1].min()), 3), round(float(G[:, 1].max()), 3)]
    a_gltf = np.round(mean, 3)
    p_mean = np.array(probe[clip]['axis_mean'])            # already Blender order
    p_mean = np.round([p_mean[0], p_mean[2], -p_mean[1]], 3)   # Blender(x,back,up) -> glTF(x,up,fwd)
    same_z = abs(g_gltf[0] - probe[clip]['grip_z'][0]) < 0.02 and abs(g_gltf[1] - probe[clip]['grip_z'][1]) < 0.02
    ang = np.degrees(np.arccos(np.clip(np.dot(a_gltf / np.linalg.norm(a_gltf), p_mean / np.linalg.norm(p_mean)), -1, 1)))
    ok = same_z and ang < 3.0
    ok_all &= ok
    print(f'{clip:6} | {g_gltf}  | {probe[clip]["grip_z"]}  | {list(a_gltf)} | {list(p_mean)} | {ang:.1f} deg {"OK" if ok else "FAIL"}')

# bone rest frames, for choosing offset axes
print()
for nm in ('shoulder.R', 'upper_arm.R', 'forearm.R', 'hand.R'):
    i = rig.idx[nm]
    R = rig.rest[i][:3, :3]
    print(f'{nm:12} rest pos {np.round(rig.rest[i][:3, 3], 3)}  x {np.round(R[:, 0], 3)}  y {np.round(R[:, 1], 3)}  z {np.round(R[:, 2], 3)}')

# which local axis does the animation actually rotate the forearm about?
for clip in ('Walk', 'Slash', 'Wave'):
    for nm in ('upper_arm.R', 'forearm.R', 'hand.R'):
        i = rig.idx[nm]
        d = rig.clips[clip]['nodes'].get(i, {}).get('rotation')
        if d is None:
            continue
        q = np.asarray(d[1], dtype=float)
        q0 = q[0] / np.linalg.norm(q[0])
        rel = np.array([q[k] * np.sign(np.dot(q[k], q0)) for k in range(len(q))])   # rough
        ang = 2 * np.arccos(np.clip(np.abs(rel @ q0), 0, 1))
        axes = []
        for k in range(1, len(q)):
            a, b = q[0], q[k]
            if np.dot(a, b) < 0:
                b = -b
            d = b - a
            n = np.linalg.norm(d[:3])
            if n > 1e-6:
                axes.append(d[:3] / n)
        if axes:
            A = np.array(axes)
            A = A[np.argmax(np.linalg.norm(A, axis=1))] if len(A) == 1 else A.mean(0)
            A = A / max(1e-9, np.linalg.norm(A))
            print(f'{clip:6} {nm:12} max rot {np.degrees(ang.max()):6.1f} deg  dominant local axis {np.round(A, 3)}')
print('\nEVALUATOR GATE:', 'PASS' if ok_all else 'FAIL')
