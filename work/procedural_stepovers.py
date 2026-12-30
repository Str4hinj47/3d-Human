#!/usr/bin/env python3
"""Procedural stepover: a clean, hand-authored alternative to the capture fit.

The fitted capture is only as good as a 640-px-tall broadcast track, and at that
resolution the depth of a limb is unobservable - the fit spends its freedom on
configurations a footballer never adopts (arms out in front, torso bowed, feet
skimmed along the grass). This script skips estimation entirely and *animates*
the move instead, the way a game animator would author a stepover:

  * a repeatable 1.07 s cycle of two steps over a stationary ball,
  * weight shifts side to side with the pelvis, chest counter-rotating,
  * each swing leg lifts its knee over the ball (thigh ~45 deg, knee ~100 deg,
    ankle dorsiflexed) and plants again with the knee soft,
  * the planted foot does not move at all - the body sways over it,
  * arms counter-swing with ~75 deg elbows, a slight forward lean throughout.

Everything is generated as the rig's own joint angles, so bone lengths are exact
and no joint ever leaves a human range. Output is a pose npz in the same format
the solver writes, so bake_pose.py bakes it exactly like the capture.

Usage: work/.venv/bin/python work/procedural_stepovers.py [--frames 116]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rig_fk import PIDX, SPEC, NPOSE  # noqa: E402


def ci(name, kind):
    """Index of one channel of one bone inside the pose block."""
    base = name.split('.')[0]
    k = [j for j, (kd, _, _) in enumerate(SPEC[base]) if kd == kind][0]
    return PIDX[name][0] + k

P = 16.0          # frames per step (0.53 s at 30 fps)
LIFT = 1.0


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def leg_cycle(ph):
    """ph in [0,1): 0 = foot planted in front, 0.5 = peak of the swing."""
    # swing occupies 0.45..0.95 of the cycle, stance the rest
    swing = (ph > 0.45) & (ph < 0.95)
    u = np.zeros_like(ph)
    u[swing] = (ph[swing] - 0.45) / 0.5
    # knee lift: a bump shaped like a real swing (fast up, slower down)
    lift = np.where(swing, np.sin(np.pi * u) ** 1.3, 0.0) * LIFT
    # hip flexion: forward at plant, trailing at toe-off
    hip = np.where(swing,
                   np.radians(38.0) * np.sin(np.pi * u) - np.radians(6.0),
                   np.radians(12.0) - np.radians(26.0) * smoothstep((ph - 0.95) / 0.5))
    knee = np.radians(6.0) + np.radians(96.0) * lift
    # over the ball the thigh also swings inwards a little
    abd = np.radians(3.0) + np.radians(9.0) * lift
    foot = np.radians(-8.0) - np.radians(18.0) * lift     # toes up in the swing
    return hip, knee, abd, foot, lift


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames', type=int, default=116)
    ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--out', default='work/outputs/pose_procedural.npz')
    ap.add_argument('--ball-x', type=float, default=0.34)
    a = ap.parse_args()

    T = a.frames
    t = np.arange(T)
    feat = np.zeros((T, NPOSE + 2))
    ph = (t / P) % 1.0

    # ---- legs (opposite phase) --------------------------------------------
    for side, off in (('L', 0.0), ('R', 0.5)):
        hip, knee, abd, foot, lift = leg_cycle((ph + off) % 1.0)
        feat[:, 2 + ci('thigh.' + side, 'flexn')] = hip
        feat[:, 2 + ci('thigh.' + side, 'abd')] = -abd if side == 'L' else abd
        feat[:, 2 + ci('thigh.' + side, 'twist')] = 0.0
        feat[:, 2 + ci('shin.' + side, 'flexp')] = knee
        feat[:, 2 + ci('foot.' + side, 'flexn')] = foot
        feat[:, 2 + ci('toe.' + side, 'flexp')] = np.radians(10.0) * (1.0 - np.minimum(lift * 3.0, 1.0))

    # ---- pelvis / spine ----------------------------------------------------
    sway = np.sin(2 * np.pi * t / (2 * P))
    hips_pitch = np.radians(6.0)
    feat[:, 2 + ci('hips', 'yaw_z')] = np.radians(9.0) * sway       # yaw with the steps
    feat[:, 2 + ci('hips', 'flexn')] = hips_pitch
    feat[:, 2 + ci('hips', 'lateral')] = np.radians(3.5) * sway      # lateral sway
    for nm, amp in (('spine', 0.4), ('spine1', 0.3), ('chest', -0.5)):
        feat[:, 2 + ci(nm, 'flexn')] = np.radians(2.0) * amp * 4.0   # slight forward curl
        feat[:, 2 + ci(nm, 'lateral')] = np.radians(-2.5) * amp * 4.0 * sway
    feat[:, 2 + ci('chest', 'yaw_z')] = np.radians(-8.0) * sway      # counter-rotation
    feat[:, 2 + ci('neck', 'flexn')] = np.radians(-4.0)              # head level

    # ---- arms: counter-swing to the legs -----------------------------------
    for side, off in (('L', 0.5), ('R', 0.0)):
        sgn = 1.0 if side == 'L' else -1.0
        swing = np.sin(2 * np.pi * ((ph + off) % 1.0))
        # the elbow hinge on this rig lifts the hand as it flexes, so a "bent
        # elbow" of 78 deg puts his hands at chest height, palms out. Keep the
        # upper arm hanging and the elbow soft: hands sit at the hips, which is
        # what a footballer shielding the ball actually looks like.
        feat[:, 2 + ci('upper_arm.' + side, 'flexn')] = np.radians(-4.0) + np.radians(20.0) * swing
        feat[:, 2 + ci('upper_arm.' + side, 'abd')] = np.radians(10.0)
        feat[:, 2 + ci('upper_arm.' + side, 'twist')] = np.radians(-4.0) * sgn
        feat[:, 2 + ci('forearm.' + side, 'flexn')] = np.radians(26.0) + np.radians(12.0) * np.abs(swing)
        feat[:, 2 + ci('hand.' + side, 'flex')] = np.radians(-8.0)
        feat[:, 2 + ci('clavicle.' + side, 'twist')] = np.radians(4.0) * sgn

    # ---- root: stays over the spot, sways with the weight ------------------
    feat[:, 0] = 0.0
    feat[:, 1] = -0.02 - 0.012 * np.sin(4 * np.pi * t / (2 * P))

    sol = np.load('work/outputs/pose_solved.npz')
    out = {key: sol[key] for key in sol.files
           if key not in ('feat', 'logk', 'scale', 'lift', 'root_z_off')}
    out['feat'] = feat
    np.savez_compressed(a.out, scale=np.array(365.0), lift=np.array(0.0),
                        root_z_off=np.zeros(T), logk=np.full(T, np.log(365.0)), **out)
    print('wrote', a.out, 'frames', T)

    # ball sits still, just in front of him, and he steps over it
    ball = {'ball_radius': 0.11, 'fps': a.fps,
            'note': 'procedural: the ball does not move, he steps over it',
            'path': [{'frame': i + 1, 'x': a.ball_x, 'y': -0.18, 'z': 0.11, 'z_raw': 0.11}
                     for i in range(T)]}
    Path('work/outputs/ball_path.json').write_text(json.dumps(ball, indent=1))
    print('wrote work/outputs/ball_path.json (stationary ball at x=%.2f)' % a.ball_x)


if __name__ == '__main__':
    main()
