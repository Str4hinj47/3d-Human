"""Analyze CMU BVH clips: joint speeds, active windows, reach extents.

Usage:
    python scripts/analyze_mocap.py assets/mocap/cmu/*.bvh
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bvh_parse import bvh_to_blender_mat, joint_world_matrices, parse_bvh  # noqa: E402

WATCH = {
    "LeftHand": "Lhand",
    "RightHand": "Rhand",
    "LeftFoot": "Lfoot",
    "RightFoot": "Rfoot",
    "LeftToeBase": "Ltoe",
    "RightToeBase": "Rtoe",
    "Head": "head",
    "Hips": "hips",
}

SKIP = 12  # CMU files start with a T-pose frame then a discontinuity


def analyze(path: str) -> None:
    root, ft, fc = parse_bvh(path)
    n = min(fc, 6000)
    positions = {k: np.zeros((n, 3)) for k in WATCH}
    for f in range(n):
        mats = joint_world_matrices(root, f)
        for key in WATCH:
            if key in mats:
                positions[key][f] = (bvh_to_blender_mat(mats[key]) @ np.array([0, 0, 0, 1.0]))[:3]
    dt = ft
    print(f"== {Path(path).name}  frames={fc}  {fc*ft:.2f}s")
    hips = positions["Hips"]
    head = positions["Head"]
    height = float(np.median(head[SKIP : max(SKIP + 1, n // 2), 2] - hips[SKIP : max(SKIP + 1, n // 2), 2]))
    print(f"   median head-hips height = {height:.2f} u ; hips z median {np.median(hips[SKIP:,2]):.2f}")
    for key, label in WATCH.items():
        if key in ("Hips", "Head"):
            continue
        pos = positions[key]
        vel = np.linalg.norm(np.diff(pos, axis=0), axis=1) / dt
        if len(vel) == 0:
            continue
        k = np.ones(5) / 5.0
        vs = np.convolve(vel, k, mode="same")
        vs[: SKIP + 2] = 0.0
        peak = float(vs.max())
        peak_f = int(vs.argmax())
        thr = 0.40 * peak
        mask = vs > thr
        windows = []
        run = 0
        start = 0
        for i, m in enumerate(mask):
            if m:
                if run == 0:
                    start = i
                run += 1
            else:
                if run >= max(6, int(0.4 / dt)):
                    windows.append((start, run))
                run = 0
        if run >= max(6, int(0.4 / dt)):
            windows.append((start, run))
        # keep the longest 4, separated
        windows.sort(key=lambda w: w[1], reverse=True)
        kept = []
        for w in windows:
            if all(abs(w[0] - k[0]) > int(1.0 / dt) for k in kept):
                kept.append(w)
            if len(kept) >= 4:
                break
        kept.sort()
        wins = ", ".join(f"{s}-{s+l} ({s*ft:.2f}-{(s+l)*ft:.2f}s)" for s, l in kept)
        print(
            f"   {label:5s} peak={peak:7.1f} u/s f{peak_f:5d}  windows: {wins}"
        )
    for key, label in WATCH.items():
        pos = positions[key]
        print(
            f"   {label:5s} x[{pos[:,0].min():7.2f},{pos[:,0].max():7.2f}] "
            f"y[{pos[:,1].min():7.2f},{pos[:,1].max():7.2f}] "
            f"z[{pos[:,2].min():7.2f},{pos[:,2].max():7.2f}]"
        )


if __name__ == "__main__":
    for p in sys.argv[1:]:
        analyze(p)
