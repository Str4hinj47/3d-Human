"""Splice the baked poleaxe into the shipped skinned GLB and prove the skinning is right.

The axe rides one bone (hand.R) at 100 % weight, so its bind-space vertices are the ones
Blender held while it verified the carry-pose placement. The check below re-evaluates them
with the numpy Rig against the Blender-evaluated reference frames: if the transform chain
were wrong the two would disagree by decimetres, not microns.
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, '/home/user/work')
from glb_read import read_glb, accessor, image_bytes
from rig_eval import Rig
from weapon_glb import add_accessor, add_image, add_skinned_primitive, write_glb

SRC = '/home/user/work/export/carry_v2.glb'
OUT = '/home/user/work/export/evil_guard_axe.glb'
HAND_JOINT = 25                     # hand.R
PERM = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], dtype=np.float64)   # Blender z-up -> glTF y-up


def tangents(pos, idx, uv):
    """Per-vertex tangent (n,4); w holds the bitangent handedness. Computed from the
    already-flipped glTF UVs so it stays self-consistent with the normal map."""
    p1 = pos[idx[:, 1]] - pos[idx[:, 0]]
    p2 = pos[idx[:, 2]] - pos[idx[:, 0]]
    w1 = uv[idx[:, 1]] - uv[idx[:, 0]]
    w2 = uv[idx[:, 2]] - uv[idx[:, 0]]
    det = w1[:, 0] * w2[:, 1] - w1[:, 1] * w2[:, 0]
    r = np.where(np.abs(det) < 1e-12, 0.0, 1.0 / np.where(np.abs(det) < 1e-12, 1.0, det))
    T = (p1 * w2[:, 1:2] - p2 * w1[:, 1:2]) * r[:, None]
    B = (p2 * w1[:, 0:1] - p1 * w2[:, 0:1]) * r[:, None]
    Ng = np.cross(p1, p2)
    nlen = np.linalg.norm(Ng, axis=1, keepdims=True)
    Ng = Ng / np.maximum(nlen, 1e-12)
    w = np.sign(np.einsum('ij,ij->i', np.cross(Ng, T), B))
    w = np.where(w == 0, 1.0, w)
    tn = np.zeros((len(pos), 4), dtype=np.float64)
    for k in range(3):
        np.add.at(tn[:, :3], idx[:, k], T)
        np.add.at(tn[:, 3], idx[:, k], w)
    ln = np.linalg.norm(tn[:, :3], axis=1, keepdims=True)
    tn[:, :3] /= np.maximum(ln, 1e-12)
    bad = (ln[:, 0] < 1e-9)
    tn[bad, 0] = 1.0
    return tn.astype(np.float32)


def pack_orm():
    ao = np.asarray(Image.open('/home/user/work/export/axe_ao.png').convert('RGB'))[:, :, 0]
    rg = np.asarray(Image.open('/home/user/work/export/axe_rough.png').convert('RGB'))[:, :, 1]
    mt = np.asarray(Image.open('/home/user/work/export/axe_metal.png').convert('RGB'))[:, :, 0]
    buf = io.BytesIO()
    Image.fromarray(np.dstack([ao, rg, mt]), 'RGB').save(buf, 'PNG', optimize=True)
    return buf.getvalue()


def jpeg(path, q=90):
    im = Image.open(path).convert('RGB')
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=q, optimize=True)
    return buf.getvalue()


def png_bytes(path):
    im = Image.open(path).convert('RGB')
    buf = io.BytesIO()
    im.save(buf, 'PNG', optimize=True)
    return buf.getvalue()


def main():
    d = np.load('/home/user/work/export/axe_bind.npz')
    pos_b, no_b, uv_b, idx = d['pos'], d['no'], d['uv'], d['idx']
    pos = (pos_b.astype(np.float64) @ PERM.T).astype('f4')
    noi = (no_b.astype(np.float64) @ PERM.T).astype('f4')
    n = np.linalg.norm(noi, axis=1, keepdims=True)
    noi /= np.maximum(n, 1e-9)
    uv = np.stack([uv_b[:, 0], 1.0 - uv_b[:, 1]], axis=1).astype('f4')      # glTF v origin is top
    tan = tangents(pos.astype(np.float64), idx, uv.astype(np.float64))

    glb, bin_chunk, _ = read_glb(SRC)
    bin_chunk = bytearray(bin_chunk)
    mats = glb.setdefault('materials', [])
    m_idx = len(mats)
    t_base, bin_chunk = add_image(glb, bin_chunk, jpeg('/home/user/work/export/axe_base.jpg'),
                                  'image/jpeg', 'Axe_baseColor')
    t_orm, bin_chunk = add_image(glb, bin_chunk, pack_orm(), 'image/png', 'Axe_ORM')
    t_nrm, bin_chunk = add_image(glb, bin_chunk, png_bytes('/home/user/work/export/axe_normal.png'),
                                 'image/png', 'Axe_normal')
    mats.append({
        'name': 'EvilGuard_Weapon',
        'pbrMetallicRoughness': {
            'baseColorTexture': {'index': t_base},
            'metallicRoughnessTexture': {'index': t_orm},
            'metallicFactor': 1.0, 'roughnessFactor': 1.0},
        'normalTexture': {'index': t_nrm, 'scale': 1.0},
        'occlusionTexture': {'index': t_orm, 'strength': 0.85},
    })
    arrays = {'POSITION': pos, 'NORMAL': noi, 'TEXCOORD_0': uv, 'TANGENTS': tan, 'i': idx}
    # The axe gets its own mesh and its own node under the rig. Sharing mesh 0 with the
    # body made the importer reuse the first primitive's vertex block, which tore the
    # weapon into shards; a separate node also keeps the material binding obvious.
    glb['meshes'].append({'name': 'EvilGuard_Axe', 'primitives': []})
    axe_mesh = len(glb['meshes']) - 1
    _, bin_chunk = add_skinned_primitive(glb, bin_chunk, arrays, m_idx, HAND_JOINT, mesh_index=axe_mesh)
    mesh_node = next(k for k, n in enumerate(glb['nodes']) if n.get('mesh') == 0)
    rig_node = next(k for k, n in enumerate(glb['nodes']) if mesh_node in n.get('children', []))
    glb['nodes'].append({'name': 'EvilGuard_Axe', 'mesh': axe_mesh, 'skin': 0})
    glb['nodes'][rig_node].setdefault('children', []).append(len(glb['nodes']) - 1)
    print('axe mesh %d on node %d under node %d (%s)'
          % (axe_mesh, len(glb['nodes']) - 1, rig_node, glb['nodes'][rig_node]['name']))
    out = write_glb(OUT, glb, bytes(bin_chunk))
    print('wrote %s  %d bytes (%.1f MB, was %.1f MB)'
          % (OUT, len(out), len(out) / 1e6, os.path.getsize(SRC) / 1e6))
    print('materials', [m.get('name') for m in glb['materials']],
          'primitives', len(glb['meshes'][0]['primitives']),
          'images', [i['name'] for i in glb['images']])

    # ---- verify: numpy skinning of the new primitive vs Blender's evaluation ----------
    g2 = read_glb(OUT)
    rig = Rig(g2[0], g2[1])
    sk = g2[0]['skins'][0]
    joint_node = int(sk['joints'][HAND_JOINT])
    print('joint %d -> node %d (%s)' % (HAND_JOINT, joint_node, rig.names[joint_node]))
    ib = accessor(g2[0], g2[1], sk['inverseBindMatrices'])
    # the stored matrices ARE the inverse bind matrices (column-major); inverting them
    # again yields the joint rest frames and throws the weapon 1.6 m across the room
    ibm = np.stack([ib[k].reshape(4, 4).T for k in range(len(ib))])
    ref = {k: d[k] for k in d.files if '_' in k and k.split('_')[0] in ('Idle', 'Walk', 'Wave', 'Slash')}
    worst = 0.0
    for key, want in sorted(ref.items()):
        clip, fr = key.rsplit('_', 1)
        fr = int(fr)
        times = rig.frame_times(clip)
        t = float(times[min(fr - 1, len(times) - 1)])
        M = rig.world(clip, t)[joint_node] @ ibm[HAND_JOINT]
        got = pos.astype(np.float64) @ M[:3, :3].T + M[:3, 3]
        dev = np.abs(got - want).max()
        worst = max(worst, dev)
        print('  %-12s t=%.3f s  max |numpy - Blender| = %.6f m' % (key, t, dev))
    print('WORST DEVIATION over all reference frames: %.6f m' % worst)
    assert worst < 5e-4, 'axe is not bound where Blender placed it'
    json.dump({'source': SRC, 'out': OUT, 'material': 'EvilGuard_Weapon', 'joint': HAND_JOINT,
               'worst_skin_deviation_m': worst,
               'textures': {'baseColor': t_base, 'orm': t_orm, 'normal': t_nrm}},
              open('/home/user/work/export/axe_glue_report.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
