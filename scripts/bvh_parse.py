"""Minimal BVH reader + forward kinematics (pure Python, no Blender).

The CMU Graphics Lab motion-capture BVH files (Bruce Hahne conversion) use
decimetre-ish scene units, Y-up, +Z forward.  Blender's importer maps them to
Z-up with the actor facing -Y; we reproduce that mapping here so the retarget
can be done numerically and validated frame-by-frame.

Coordinate mapping (BVH -> Blender):
    (x, y, z)_blender = (x_bvh, -z_bvh, y_bvh)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Joint:
    name: str
    parent: "Joint | None" = None
    offset: np.ndarray = field(default_factory=lambda: np.zeros(3))
    channels: list[str] = field(default_factory=list)
    children: list["Joint"] = field(default_factory=list)
    # End-site offset (in this joint's local frame) for leaf bones (head, toes).
    end_site: np.ndarray | None = None
    # Per-frame values in channel order.
    frames: np.ndarray | None = None

    def has_rotation(self) -> bool:
        return any(c.endswith("rotation") for c in self.channels)

    def has_translation(self) -> bool:
        return any(c.endswith("position") for c in self.channels)


def _tokens(line: str) -> list[str]:
    return line.replace("\t", " ").split()


def parse_bvh(path: str) -> tuple[Joint, float, int]:
    """Parse a BVH file. Returns (root, frame_time, frame_count)."""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        raw = fh.read().replace("\r\n", "\n").replace("\r", "\n").split("\n")

    stack: list[Joint] = []
    root: Joint | None = None
    all_joints: list[Joint] = []
    i = 0
    n = len(raw)
    while i < n:
        line = raw[i]
        toks = _tokens(line)
        if not toks:
            i += 1
            continue
        head = toks[0]
        if head == "HIERARCHY":
            i += 1
            continue
        if head in ("ROOT", "JOINT"):
            name = toks[1] if len(toks) > 1 else f"joint_{len(all_joints)}"
            j = Joint(name=name, parent=stack[-1] if stack else None)
            if stack:
                stack[-1].children.append(j)
            else:
                root = j
            all_joints.append(j)
            stack.append(j)
            i += 1
            continue
        if head == "OFFSET" and stack:
            stack[-1].offset = np.array([float(v) for v in toks[1:4]], dtype=np.float64)
            i += 1
            continue
        if head == "CHANNELS" and stack:
            stack[-1].channels = [c.lower() for c in toks[2:]]
            i += 1
            continue
        if head == "End" and stack:
            # "End Site" block: record the offset on the current joint, then
            # skip the whole {...} block without popping (not a joint).
            i += 1
            depth = 0
            while i < n:
                t = _tokens(raw[i])
                if t and t[0] == "{":
                    depth += 1
                elif t and t[0] == "}":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                elif t and t[0] == "OFFSET" and len(t) >= 4:
                    stack[-1].end_site = np.array(
                        [float(v) for v in t[1:4]], dtype=np.float64)
                i += 1
            continue
        if head == "{":
            i += 1
            continue
        if head == "}":
            if stack:
                stack.pop()
            i += 1
            continue
        if head == "MOTION":
            i += 1
            break
        i += 1

    if root is None:
        raise ValueError(f"No ROOT joint found in {path}")

    # Motion data
    frame_count = 0
    frame_time = 1.0 / 120.0
    while i < n:
        toks = _tokens(raw[i])
        if not toks:
            i += 1
            continue
        if toks[0].lower() == "frames:":
            frame_count = int(toks[1])
            i += 1
            continue
        if toks[0].lower() == "frame" and len(toks) > 1 and toks[1].lower() == "time:":
            frame_time = float(toks[2])
            i += 1
            continue
        if frame_count:
            break
        i += 1

    # Allocate per-joint frame arrays.
    for j in all_joints:
        j.frames = np.zeros((frame_count, len(j.channels)), dtype=np.float64)

    f = 0
    while i < n and f < frame_count:
        toks = _tokens(raw[i])
        if not toks:
            i += 1
            continue
        values = [float(v) for v in toks]
        k = 0
        for j in all_joints:
            cnt = len(j.channels)
            j.frames[f, :] = values[k:k + cnt]
            k += cnt
        f += 1
        i += 1

    return root, frame_time, frame_count


def _euler_matrix(rx: float, ry: float, rz: float) -> np.ndarray:
    """Blender XYZ Euler -> matrix (R = Rz @ Ry @ Rx), angles in radians."""
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    rxm = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    rym = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    rzm = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    return rzm @ rym @ rxm


def _channel_value(joint: Joint, frame_idx: int, kind: str, axis: str) -> float:
    """Return a channel value in radians (rotation) or scene units (position)."""
    name = f"{axis}{kind}"
    if name not in joint.channels:
        return 0.0
    idx = joint.channels.index(name)
    val = joint.frames[frame_idx, idx]
    if kind == "rotation":
        return math.radians(val)
    return val


def joint_world_matrices(root: Joint, frame_idx: int) -> dict[str, np.ndarray]:
    """World matrices (BVH coordinates) for every joint at a frame."""
    out: dict[str, np.ndarray] = {}

    def walk(j: Joint, parent_mat: np.ndarray) -> None:
        rx = _channel_value(j, frame_idx, "rotation", "x")
        ry = _channel_value(j, frame_idx, "rotation", "y")
        rz = _channel_value(j, frame_idx, "rotation", "z")
        rot = _euler_matrix(rx, ry, rz)
        if j.parent is None:
            tx = _channel_value(j, frame_idx, "position", "x")
            ty = _channel_value(j, frame_idx, "position", "y")
            tz = _channel_value(j, frame_idx, "position", "z")
            trans = np.array([tx, ty, tz], dtype=np.float64)
        else:
            trans = j.offset
        local = np.eye(4)
        local[:3, :3] = rot
        local[:3, 3] = trans
        world = parent_mat @ local
        out[j.name] = world
        for c in j.children:
            walk(c, world)

    walk(root, np.eye(4))
    return out


def bvh_to_blender_mat(mat: np.ndarray) -> np.ndarray:
    """Map a BVH-coordinate matrix into Blender coordinates (Z-up, front -Y)."""
    # (x, y, z)_blender = (x_bvh, -z_bvh, y_bvh)
    conv = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=np.float64)
    return conv @ mat @ conv.T


def joint_world_positions_blender(root: Joint, frame_idx: int) -> dict[str, np.ndarray]:
    mats = joint_world_matrices(root, frame_idx)
    return {name: (bvh_to_blender_mat(m) @ np.array([0, 0, 0, 1.0]))[:3] for name, m in mats.items()}


def end_site_positions_blender(root: Joint, frame_idx: int) -> dict[str, np.ndarray]:
    """Blender-space world positions of each joint's end site (leaf bones)."""
    mats = joint_world_matrices(root, frame_idx)
    out: dict[str, np.ndarray] = {}

    def walk(j: Joint) -> None:
        if j.end_site is not None:
            m = mats[j.name]
            local = np.array([j.end_site[0], j.end_site[1], j.end_site[2], 1.0])
            out[j.name] = (bvh_to_blender_mat(m) @ local)[:3]
        for c in j.children:
            walk(c)

    walk(root)
    return out


if __name__ == "__main__":
    import sys

    r, ft, fc = parse_bvh(sys.argv[1])
    print("root", r.name, "frame_time", ft, "frames", fc, "joints", len(r.channels))
    for idx in [0, 1, min(2, fc - 1)]:
        pos = joint_world_positions_blender(r, idx)
        print("frame", idx, {k: np.round(v, 3).tolist() for k, v in list(pos.items())[:8]})
