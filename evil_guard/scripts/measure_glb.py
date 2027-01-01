"""
Measure the exported GLB the way a viewer does: compose the animated joint
matrices, apply inverseBindMatrices, skin the real WEIGHT/JOINT attributes and
report the lowest point of the legs per frame.

Used to close the loop on foot contact, because the numbers that matter are the
ones in the delivered file, not an approximation inside Blender.
"""
import json, struct, sys, numpy as np
from math import ceil

COMP = {"5120": np.int8, "5121": np.uint8, "5122": np.int16, "5123": np.uint16,
        "5125": np.uint32, "5126": np.float32}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load_glb(path):
    raw = open(path, "rb").read()
    jlen = struct.unpack("<I", raw[12:16])[0]
    gj = json.loads(raw[20:20 + jlen])
    off = 20 + jlen + 8
    blob = raw[off: off + struct.unpack("<I", raw[off - 4:off])[0]] if False else raw[20 + jlen + 8:]
    return gj, raw[20 + jlen + 8:]


def acc(gj, blob, i):
    a = gj["accessors"][i]
    bv = gj["bufferViews"][a["bufferView"]]
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    dt = COMP[str(a["componentType"])]
    n = NCOMP[a["type"]]
    item = np.dtype(dt).itemsize
    mat = a["type"] == "MAT4"
    out = np.frombuffer(blob[off: off + a["count"] * n * item], dtype=dt).reshape(a["count"], n)
    if mat:
        return out.reshape(a["count"], 4, 4).transpose(0, 2, 1)
    if a.get("normalized"):
        out = out.astype(np.float32) / np.iinfo(dt).max
    return out


def trs(t, r, s):
    x, y, z, w = r
    m = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0],
        [0, 0, 0, 1]], dtype=np.float64)
    m[:3, 0] *= s[0]
    m[:3, 1] *= s[1]
    m[:3, 2] *= s[2]
    m[:3, 3] = t
    return m


class GlbRig:
    def __init__(self, path):
        self.gj, self.blob = load_glb(path)
        g = self.gj
        self.nodes = g["nodes"]
        self.skin = g["skins"][0]
        self.inv = acc(g, self.blob, self.skin["inverseBindMatrices"]).astype(np.float64)
        self.joint_nodes = list(self.skin["joints"])
        self.joint_names = [self.nodes[j].get("name", str(j)) for j in self.joint_nodes]
        mesh = g["meshes"][self.nodes[[i for i, n in enumerate(self.nodes)
                                      if n.get("skin") == 0][0]]["mesh"]]
        prim = mesh["primitives"][0]
        self.pos = acc(g, self.blob, prim["attributes"]["POSITION"]).astype(np.float64)
        self.joints = acc(g, self.blob, prim["attributes"]["JOINTS_0"]).astype(np.int32)
        self.weights = acc(g, self.blob, prim["attributes"]["WEIGHTS_0"]).astype(np.float64)
        # rest pose TRS per node
        self.base = []
        for n in self.nodes:
            t = np.array(n.get("translation", [0, 0, 0]), dtype=np.float64)
            r = np.array(n.get("rotation", [0, 0, 0, 1]), dtype=np.float64)
            s = np.array(n.get("scale", [1, 1, 1]), dtype=np.float64)
            self.base.append(trs(t, r, s))
        self.parents = {}
        for i, n in enumerate(self.nodes):
            for c in n.get("children", []):
                self.parents[c] = i
        self.anims = {a["name"]: a for a in g.get("animations", [])}

    def sample(self, bone_groups, weight_min=0.5):
        want = [i for i, n in enumerate(self.joint_names) if n in bone_groups]
        # dominant-bone selection keeps skirt/tasset verts out of the measurement
        best = np.zeros(len(self.pos))
        for j in range(4):
            sel = np.isin(self.joints[:, j], want)
            best = np.maximum(best, np.where(sel, self.weights[:, j], 0.0))
        mask = best >= weight_min
        return np.flatnonzero(mask)

    @staticmethod
    def quat_mat(q):
        x, y, z, w = q
        return np.array([
            [1 - 2*(y*y + z*z), 2*(x*y - z*w),     2*(x*z + y*w),     0],
            [2*(x*y + z*w),     1 - 2*(x*x + z*z), 2*(y*z - x*w),     0],
            [2*(x*z - y*w),     2*(y*z + x*w),     1 - 2*(x*x + y*y), 0],
            [0, 0, 0, 1]], dtype=np.float64)

    def frame_pose(self, anim, fi):
        """TRS of every node at key index fi (the bake writes one key per frame)."""
        T, R, Sc = {}, {}, {}
        for i, n in enumerate(self.nodes):
            T[i] = np.array(n.get("translation", [0, 0, 0]), dtype=np.float64)
            R[i] = self.quat_mat(np.array(n.get("rotation", [0, 0, 0, 1]), dtype=np.float64))
            Sc[i] = np.array(n.get("scale", [1, 1, 1]), dtype=np.float64)
        a = self.anims[anim]
        for ch in a["channels"]:
            node, path = ch["target"]["node"], ch["target"]["path"]
            out = acc(self.gj, self.blob, a["samplers"][ch["sampler"]]["output"])
            v = out[min(fi, len(out) - 1)]
            if path == "translation":
                T[node] = np.array(v, dtype=np.float64)
            elif path == "rotation":
                R[node] = self.quat_mat(np.array(v, dtype=np.float64) / max(np.linalg.norm(v), 1e-9))
            elif path == "scale":
                Sc[node] = np.array(v, dtype=np.float64)
        local = {}
        for i in range(len(self.nodes)):
            m = np.eye(4)
            m[:3, :3] = R[i][:3, :3] * Sc[i][None, :]
            m[:3, 3] = T[i]
            local[i] = m
        return local

    def world(self, local):
        w = {}
        def rec(i):
            if i in w:
                return w[i]
            p = self.parents.get(i)
            w[i] = (rec(p) @ local[i]) if p is not None else local[i].copy()
            return w[i]
        for i in range(len(self.nodes)):
            rec(i)
        return w

    def min_y(self, anim, fi, vids):
        w = self.world(self.frame_pose(anim, fi))
        S = [w[self.joint_nodes[k]] @ self.inv[k] for k in range(len(self.joint_nodes))]
        P, out = self.pos[vids], np.zeros((len(vids), 3))
        for j in range(4):
            jn, wt = self.joints[vids, j], self.weights[vids, j]
            for k in np.unique(jn):
                sel = (jn == k) & (wt > 1e-4)
                if not sel.any():
                    continue
                M = S[int(k)]
                out[sel] += (P[sel] @ M[:3, :3].T + M[:3, 3]) * wt[sel, None]
        return float(out[:, 1].min())

    def joint_tree_names(self):
        return self.joint_names


LEG = {"foot.L", "toe.L", "foot.R", "toe.R", "shin.L", "shin.R", "thigh.L", "thigh.R"}


def measure(path, anim, nframes):
    r = GlbRig(path)
    vids = r.sample(LEG)
    return r, vids, [r.min_y(anim, i, vids) for i in range(nframes)]


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path, anim, n = args[0], args[1], int(args[2])
    out = None
    if "--json" in sys.argv:
        out = sys.argv[sys.argv.index("--json") + 1]
    r, vids, ys = measure(path, anim, n)
    print(f"{anim}: {len(vids)} leg verts sampled | float<= {max(ys)*100:+.2f} cm  sink<= {min(ys)*100:+.2f} cm")
    if out:
        json.dump({"clip": anim, "frames": n, "min_y": ys}, open(out, "w"))
