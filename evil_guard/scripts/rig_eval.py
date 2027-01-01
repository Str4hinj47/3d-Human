"""Evaluate the shipped GLB's bone animation in numpy, with constant per-bone
offset rotations available for the weapon-carry pose.

The delivered file is the source of truth, so the carry pose and the axe placement
are both solved against its real node hierarchy and keyframes rather than against a
Blender re-import. Verified against probe_grip.py's Blender-measured numbers.
"""
import json
import struct

import numpy as np

from glb_read import read_glb, accessor


def mat_from_trs(t, r, s):
    """glTF translation, quaternion (x,y,z,w), scale -> 4x4."""
    x, y, z, w = r
    n = (x * x + y * y + z * z + w * w) ** 0.5 or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    R = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    M = np.eye(4)
    M[:3, :3] = R * np.asarray(s)[None, :]
    M[:3, 3] = t
    return M


class Rig:
    def __init__(self, glb, bin_chunk):
        self.glb = glb
        self.names = [n.get('name', f'node{i}') for i, n in enumerate(glb['nodes'])]
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.parent = {}
        for i, n in enumerate(glb['nodes']):
            for c in n.get('children', []):
                self.parent[c] = i
        self.rest = {}
        for i, n in enumerate(glb['nodes']):
            t = n.get('translation', [0.0, 0.0, 0.0])
            r = n.get('rotation', [0.0, 0.0, 0.0, 1.0])
            s = n.get('scale', [1.0, 1.0, 1.0])
            self.rest[i] = mat_from_trs(np.array(t), np.array(r), np.array(s))
        self.clips = {}
        for a in glb['animations']:
            self.clips[a['name']] = self._clip(a, bin_chunk)

    def _clip(self, anim, bin_chunk):
        out = {'nodes': {}, 'frames': None}
        for ch in anim['channels']:
            node = ch['target']['node']
            path = ch['target']['path']
            sm = anim['samplers'][ch['sampler']]
            t = np.asarray(accessor(self.glb, bin_chunk, sm['input']), dtype=np.float64).ravel()
            v = np.asarray(accessor(self.glb, bin_chunk, sm['output']), dtype=np.float64)
            out['nodes'].setdefault(node, {})[path] = (t, v)
            if out['frames'] is None or len(t) > len(out['frames']):
                out['frames'] = t
        return out

    def local(self, clip, node, time, offsets=None):
        d = self.clips[clip]['nodes'].get(node, {})
        rest = self.rest[node]
        if not d:
            M = rest.copy()
        else:
            def get(path, default):
                if path in d:
                    return d[path][0], np.asarray(d[path][1], dtype=np.float64)
                return None, np.asarray([default], dtype=np.float64)
            tt, tv = get('translation', rest[:3, 3])
            rt, rv = get('rotation', [0.0, 0.0, 0.0, 1.0])
            st, sv = get('scale', [1.0, 1.0, 1.0])
            M = mat_from_trs(_sample(tt, tv, time), _sample(rt, rv, time), _sample(st, sv, time))
        if offsets and node in offsets:
            M = M @ offsets[node]
        return M

    def world(self, clip, time, offsets=None):
        """dict node_index -> world matrix for every node, at one time."""
        order = sorted(range(len(self.glb['nodes'])), key=lambda i: self._depth(i))
        W = {}
        for i in order:
            p = self.parent.get(i)
            lm = self.local(clip, i, time, offsets)
            W[i] = lm if p is None else W[p] @ lm
        return W

    def _depth(self, i):
        d = 0
        while i in self.parent:
            i = self.parent[i]
            d += 1
        return d

    def frame_times(self, clip):
        return self.clips[clip]['frames']


def _sample(times, values, time):
    if times is None or len(times) == 1:
        return np.asarray(values[0], dtype=np.float64)
    t = np.clip(np.asarray(times), 0, 1e9)
    i = int(np.searchsorted(t, time))
    i = max(0, min(i, len(t) - 1))
    if i == 0 and time <= t[0]:
        return np.asarray(values[0], dtype=np.float64)
    if time >= t[-1]:
        return np.asarray(values[-1], dtype=np.float64)
    j = min(i, len(t) - 1)
    i = j - 1
    f = (time - t[i]) / max(1e-9, (t[j] - t[i]))
    a, b = np.asarray(values[i], dtype=np.float64), np.asarray(values[j], dtype=np.float64)
    if a.shape[-1] == 4:                      # quaternion: slerp-ish normalised lerp
        if np.dot(a, b) < 0:
            b = -b
        v = a + f * (b - a)
        return v / np.linalg.norm(v)
    return a + f * (b - a)


def rot_xyz(euler_deg):
    """Blender-order XYZ Euler -> 3x3 (applies X, then Y, then Z)."""
    cx, cy, cz = np.radians(euler_deg)
    Rx = np.array([[1, 0, 0], [0, np.cos(cx), -np.sin(cx)], [0, np.sin(cx), np.cos(cx)]])
    Ry = np.array([[np.cos(cy), 0, np.sin(cy)], [0, 1, 0], [-np.sin(cy), 0, np.cos(cy)]])
    Rz = np.array([[np.cos(cz), -np.sin(cz), 0], [np.sin(cz), np.cos(cz), 0], [0, 0, 1]])
    return (Rz @ Ry @ Rx).astype(float)


def offset_map(pairs):
    """{bone_name: (ex, ey, ez)} -> {node_index: 4x4 rotation}."""
    out = {}
    for name, e in pairs.items():
        if name == 'none':
            continue
        i = None
        out[name] = e
    return out
