"""Minimal GLB reader: pull POSITION/TEXCOORD_0/NORMAL/indices from the shipped GLB.

Everything downstream (locating the belly's UV island, painting the crest,
re-embedding the texture) works from these arrays, so this has to be exact.
"""
import json
import struct
import numpy as np

COMP = {
    5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16,
    5125: np.uint32, 5126: np.float32,
}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def read_glb(path):
    with open(path, 'rb') as fh:
        blob = fh.read()
    magic, ver, total = struct.unpack('<III', blob[:12])
    assert magic == 0x46546C67, hex(magic)
    off = 12
    json_chunk = bin_chunk = None
    while off < len(blob):
        clen, ctype = struct.unpack('<II', blob[off:off + 8])
        off += 8
        data = blob[off:off + clen]
        off += clen
        if ctype == 0x4E4F534A:
            json_chunk = json.loads(data.decode('utf-8'))
        elif ctype == 0x004E4942:
            bin_chunk = data
    return json_chunk, bin_chunk, blob


def accessor(glb, bin_chunk, index):
    acc = glb['accessors'][index]
    ctype, compo = acc['type'], acc['componentType']
    dt = np.dtype(COMP[compo]).newbyteorder('<')
    n = NCOMP[ctype]
    bv = acc.get('bufferView')
    if bv is None:
        out = np.zeros((acc['count'], n), dtype=dt)
        return out
    b = glb['bufferViews'][bv]
    start = b.get('byteOffset', 0) + acc.get('byteOffset', 0)
    stride = b.get('byteStride', 0) or dt.itemsize * n
    raw = np.frombuffer(bin_chunk[start:start + acc['count'] * stride], dtype=np.uint8)
    if stride != dt.itemsize * n:
        raw = raw.reshape(acc['count'], stride)[:, :dt.itemsize * n].copy()
    else:
        raw = raw.reshape(-1)
    out = np.frombuffer(raw.tobytes(), dtype=dt).reshape(acc['count'], n)
    return out


def mesh_primitives(glb, bin_chunk, mesh_index):
    """Yield (primitive_index, dict of arrays) for one mesh."""
    for pi, prim in enumerate(glb['meshes'][mesh_index]['primitives']):
        d = {}
        for sem, idx in prim['attributes'].items():
            d[sem] = accessor(glb, bin_chunk, idx)
        if 'indices' in prim:
            d['i'] = accessor(glb, bin_chunk, prim['indices']).ravel()
        yield pi, d


def image_bytes(glb, bin_chunk, image_index):
    img = glb['images'][image_index]
    bv = glb['bufferViews'][img['bufferView']]
    start = bv.get('byteOffset', 0)
    return bin_chunk[start:start + bv['byteLength']]


def find_basecolor_image(glb):
    """Return (material_name, image_index) for each material's baseColorTexture."""
    out = []
    for mi, mat in enumerate(glb.get('materials', [])):
        s = mat.get('pbrMetallicRoughness', {})
        tex = s.get('baseColorTexture')
        if tex:
            out.append((mat['name'], mi, glb['textures'][tex['index']]['source']))
    return out
