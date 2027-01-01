"""In-place GLB surgery for the weapon work.

Two jobs, both byte-surgical so the delivered mesh, skin, textures and grounding stay
untouched:

  patch_rotations  - post-multiply a bone's animated local rotation by a constant
                     quaternion, i.e. bend that joint the same way on every keyframe.
                     Loop points stay equal because the same offset hits frame 1 and N.
  add_primitive    - append a second skinned primitive (the axe) to the existing mesh,
                     100% bound to one joint, with its own baked material textures.

Rotation patches rewrite existing accessor bytes; new geometry is appended to the BIN
chunk and bufferViews/accessors grow.
"""
import json
import struct

import numpy as np

from glb_read import read_glb, accessor

ALIGN = 4


def write_glb(path, gj, binchunk):
    while len(binchunk) % 4:
        binchunk += b"\x00"
    gj.setdefault("buffers", [{"byteLength": len(binchunk)}])
    gj["buffers"][0]["byteLength"] = len(binchunk)
    jb = json.dumps(gj, separators=(",", ":")).encode()
    while len(jb) % 4:
        jb += b" "
    out = b"glTF" + struct.pack("<I", 2)
    out += struct.pack("<I", 12 + 8 + len(jb) + 8 + len(binchunk))
    out += struct.pack("<I", len(jb)) + struct.pack("<I", 0x4E4F534A) + jb
    out += struct.pack("<I", len(binchunk)) + struct.pack("<I", 0x004E4942) + binchunk
    open(path, "wb").write(out)
    return out


def q_mul(a, b):
    """glTF (x,y,z,w) quaternion product a*b."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz])


def euler_q_xyz(e):
    """XYZ Euler in degrees -> glTF quaternion.

    Must agree with rig_eval.rot_xyz, which is Rz @ Ry @ Rx (Blender's 'XYZ' order).
    Building it the other way round silently produced a different bend, and the
    searched pose and the patched pose disagreed by 12 degrees.
    """
    cx, cy, cz = [np.radians(v) / 2 for v in e]
    qx = np.array([np.sin(cx), 0.0, 0.0, np.cos(cx)])
    qy = np.array([0.0, np.sin(cy), 0.0, np.cos(cy)])
    qz = np.array([0.0, 0.0, np.sin(cz), np.cos(cz)])
    return q_mul(qz, q_mul(qy, qx))


def _acc_span(glb, bin_chunk, aidx):
    acc = glb["accessors"][aidx]
    bv = glb["bufferViews"][acc["bufferView"]]
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    return acc, bv, start


def patch_rotations(glb, bin_chunk, names_to_offsets, clips=None):
    """names_to_offsets: {bone node name: (ex, ey, ez) euler degrees}."""
    idx = {n.get("name"): i for i, n in enumerate(glb["nodes"])}
    targets = {idx[n]: euler_q_xyz(e) for n, e in names_to_offsets.items() if n in idx}
    if len(targets) != len(names_to_offsets):
        missing = set(names_to_offsets) - set(idx)
        raise KeyError("no such bone nodes: %s" % missing)
    done = set()
    n_keys = 0
    for a in glb["animations"]:
        cname = a.get("name")
        if clips and cname not in clips:
            continue
        for ch in a["channels"]:
            if ch["target"]["path"] != "rotation":
                continue
            node = ch["target"]["node"]
            if node not in targets:
                continue
            s = a["samplers"][ch["sampler"]]
            aidx = s["output"]
            if aidx in done:
                continue
            done.add(aidx)
            acc, bv, start = _acc_span(glb, bin_chunk, aidx)
            assert acc["type"] == "VEC4" and acc["componentType"] == 5126, acc
            q = np.frombuffer(bin_chunk[start:start + acc["count"] * 16], dtype="<f4").reshape(-1, 4)
            out = np.empty_like(q)
            for k in range(len(q)):
                v = q_mul(q[k], targets[node])
                out[k] = v / np.linalg.norm(v)
            bin_chunk[start:start + len(q) * 16] = out.astype("<f4").tobytes()
            n_keys += len(q)
    return bin_chunk, n_keys


def _pad(b, n=ALIGN):
    while len(b) % n:
        b += b"\x00"
    return b


def add_view(glb, bin_chunk, data, target=None):
    bin_chunk = _pad(bin_chunk)
    off = len(bin_chunk)
    bin_chunk += bytes(data)
    bv = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
    if target:
        bv["target"] = target
    glb.setdefault("bufferViews", []).append(bv)
    return glb["bufferViews"][-1:][0], len(glb["bufferViews"]) - 1, bin_chunk


def add_accessor(glb, bin_chunk, arr, vtype, comp, target=None, with_minmax=True):
    arr = np.ascontiguousarray(arr, dtype=comp)
    ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[vtype]
    flat = arr.reshape(-1, ncomp) if arr.ndim > 1 else arr.reshape(-1, 1)
    _, bvi, bin_chunk = add_view(glb, bin_chunk, flat.tobytes(), target)
    acc = {"bufferView": bvi, "componentType": _ct(comp), "count": len(flat), "type": vtype}
    if with_minmax:
        acc["min"] = [float(v) for v in flat.min(0)]
        acc["max"] = [float(v) for v in flat.max(0)]
    glb.setdefault("accessors", []).append(acc)
    return len(glb["accessors"]) - 1, bin_chunk


def _ct(dt):
    return {np.dtype("<f4"): 5126, np.dtype("<u4"): 5125, np.dtype("<u2"): 5123,
            np.dtype("u8"): 5121, np.dtype("<u1"): 5121}[np.dtype(dt)]


def add_image(glb, bin_chunk, png_bytes, mime, name):
    _, bvi, bin_chunk = add_view(glb, bin_chunk, png_bytes)
    glb.setdefault("images", []).append({"bufferView": bvi, "mimeType": mime, "name": name})
    glb.setdefault("samplers", [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}])
    glb.setdefault("textures", []).append({"sampler": len(glb["samplers"]) - 1, "source": len(glb["images"]) - 1})
    return len(glb["textures"]) - 1, bin_chunk


def add_skinned_primitive(glb, bin_chunk, arrays, material_index, joint_index, mesh_index=0):
    """Append a rigid-in-one-bone primitive to an existing skinned mesh.

    `arrays` holds POSITION (n,3 float32, in the same space as the body mesh), NORMAL,
    TANGENTS (n,4), TEXCOORD_0 (n,2) and indices.
    """
    pos = np.asarray(arrays["POSITION"], dtype="<f4")
    n = len(pos)
    attrs = {}
    for key in ("POSITION", "NORMAL", "TEXCOORD_0"):
        a = np.asarray(arrays[key], dtype="<f4")
        ai, bin_chunk = add_accessor(glb, bin_chunk, a, "VEC3" if a.shape[1] == 3 else "VEC2", np.dtype("<f4"),
                                     target=34962)
        attrs[key] = ai
    tan = np.asarray(arrays.get("TANGENTS"), dtype="<f4")
    if tan is not None and len(tan):
        ai, bin_chunk = add_accessor(glb, bin_chunk, tan, "VEC4", np.dtype("<f4"), target=34962, with_minmax=False)
        attrs["TANGENTS"] = ai
    # np.dtype('u8') is uint64 in numpy - writing joint indices with it produced 8-byte
    # rows under an UNSIGNED_BYTE accessor, so every reader sampled the wrong stride and
    # most vertices fell back to joint 0. Be explicit about the width.
    joints = np.zeros((n, 4), dtype=np.uint8)
    joints[:, 0] = joint_index
    assert joints.dtype == np.uint8 and joints.itemsize == 1
    weights = np.zeros((n, 4), dtype="<f4")
    weights[:, 0] = 1.0
    ai, bin_chunk = add_accessor(glb, bin_chunk, joints, "VEC4", np.dtype("<u1"), target=34962, with_minmax=False)
    attrs["JOINTS_0"] = ai
    ai, bin_chunk = add_accessor(glb, bin_chunk, weights, "VEC4", np.dtype("<f4"), target=34962, with_minmax=False)
    attrs["WEIGHTS_0"] = ai
    idx = np.asarray(arrays["i"], dtype="<u2" if n < 65536 else "<u4")
    ct = 5123 if idx.dtype == np.uint16 else 5125
    iai, bin_chunk = add_accessor(glb, bin_chunk, idx, "SCALAR", idx.dtype, target=34963)
    glb["meshes"][mesh_index]["primitives"].append(
        {"attributes": attrs, "indices": iai, "material": material_index, "mode": 4})
    return glb["meshes"][mesh_index]["primitives"][-1], bin_chunk
