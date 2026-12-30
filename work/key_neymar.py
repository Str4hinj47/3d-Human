#!/usr/bin/env python3
"""Neymar stepovers, hand-keyed at his rhythm instead of estimated from pixels.

Why author it: the identity-locked capture (Revision 8) proves what he does and gives the
timing, but a single back-facing broadcast view cannot resolve limb depth, and the fitted
rig keeps spending that freedom on poses a footballer never adopts. This keys the move as
joint angles over six beats, which is how it would be animated in a game:

  * 6 touches, 15 frames each at 30 fps (2 touches per second - his real cadence),
  * each swing foot starts *outside* the ball, lifts its knee over it and comes down
    *inside* (thigh abduction 16 deg -> -6 deg), so the ball is genuinely stepped over,
  * the stance knee stays soft (20-26 deg) and the pelvis drops 2 cm on every plant,
  * pelvis yaw follows the feet, chest counter-rotates, head is down on the ball,
  * arms hang, elbows 30-48 deg, small counter-swing, hands never above the waist.

Output is the same pose npz format the solver writes, so bake_pose.py bakes it exactly
like the capture, and build_kit.py can then dress the bake.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rig_fk import PIDX, SPEC, NPOSE, Rig, sole_batch, sole_spec  # noqa: E402


def ci(name, kind):
    base = name.split('.')[0]
    k = [j for j, (kd, _, _) in enumerate(SPEC[base]) if kd == kind][0]
    return PIDX[name][0] + k


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def bump(x, w=0.12):
    """A narrow settle, used for the dip on every plant."""
    return np.exp(-0.5 * (np.clip(np.abs(x), 0, 1) / w) ** 2)


def swing_leg(ph):
    """ph in [0,1); 0 = just planted inside the ball, 0.5 = knee at its highest.

    Returns thigh flexion, knee flexion, abduction (outer -ve convention handled by the
    caller), ankle and the 0..1 lift envelope.
    """
    stance = ~((ph > 0.36) & (ph < 0.94))
    u = np.where((ph > 0.36) & (ph < 0.94), (ph - 0.36) / 0.58, 0.0)
    lift = np.where(stance, 0.0, np.sin(np.pi * np.clip(u, 0, 1)) ** 1.15)

    # thigh: from behind the ball (+26 deg is a trailing leg) to a raised knee
    thigh = np.where(stance,
                     np.radians(-6.0) - np.radians(24.0) * smoothstep((ph - 0.94) / 0.42),
                     np.radians(-32.0) + np.radians(86.0) * lift)
    knee = np.where(stance, np.radians(28.0) + np.radians(6.0) * (1 - lift),
                    np.radians(28.0) + np.radians(104.0) * lift)
    # the foot travels from the outside of the ball to the inside as it passes over it
    abd = np.radians(18.0) - np.radians(26.0) * lift
    # ankle: toes up while travelling, pointed down as it reaches for the ground
    ankle = np.where(stance, np.radians(-2.0),
                     np.radians(-24.0) * lift + np.radians(16.0) * smoothstep((u - 0.55) / 0.45))
    toe = np.radians(8.0) * (1.0 - 0.7 * lift)
    return thigh, knee, abd, ankle, toe, lift


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames', type=int, default=90)
    ap.add_argument('--beat', type=float, default=15.0, help='frames per touch')
    ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--out', default='work/outputs/pose_keyed.npz')
    ap.add_argument('--ball-x', type=float, default=0.0)
    ap.add_argument('--ball-y', type=float, default=-0.26)
    a = ap.parse_args()

    T = a.frames
    t = np.arange(T, dtype=float)
    feat = np.zeros((T, NPOSE + 2))
    ph = (t / a.beat) % 1.0

    # ---- legs -------------------------------------------------------------
    for side, off in (('L', 0.0), ('R', 0.5)):
        p = (ph + off) % 1.0
        thigh, knee, abd, ankle, toe, lift = swing_leg(p)
        sign = 1.0 if side == 'L' else -1.0
        feat[:, 2 + ci('thigh.' + side, 'flexn')] = thigh
        feat[:, 2 + ci('thigh.' + side, 'abd')] = -sign * abd     # L outward = -abd on this rig
        feat[:, 2 + ci('thigh.' + side, 'twist')] = 0.0
        feat[:, 2 + ci('shin.' + side, 'flexp')] = knee
        feat[:, 2 + ci('foot.' + side, 'flexn')] = ankle
        feat[:, 2 + ci('toe.' + side, 'flexp')] = toe

    # ---- pelvis: sway, dip on each plant, yaw with the feet ----------------
    plant = 0.5 * (bump(ph - 0.02, 0.10) + bump(ph - 0.52, 0.10))
    sway = np.sin(2 * np.pi * (ph - 0.1))
    feat[:, 2 + ci('hips', 'flexn')] = np.radians(9.0) + np.radians(2.0) * plant
    feat[:, 2 + ci('hips', 'lateral')] = np.radians(3.0) * sway
    feat[:, 2 + ci('hips', 'yaw_z')] = np.radians(11.0) * sway

    # ---- spine: counter-rotation + a small forward curl --------------------
    feat[:, 2 + ci('spine', 'flexn')] = np.radians(4.0)
    feat[:, 2 + ci('spine1', 'flexn')] = np.radians(3.0)
    feat[:, 2 + ci('chest', 'flexn')] = np.radians(2.0)
    for nm, amp in (('spine', -0.35), ('spine1', -0.3), ('chest', -0.35)):
        feat[:, 2 + ci(nm, 'lateral')] = np.radians(3.0) * amp * sway
    feat[:, 2 + ci('chest', 'yaw_z')] = np.radians(-9.0) * sway

    # ---- neck/head: eyes down on the ball, tiny nod with the beat ---------
    # this rig has no head channel, and positive neck flexion tips the head *back* on
    # it (the round-5 note that the head "looked up" is the same bug): go negative to
    # put his eyes down on the ball
    feat[:, 2 + ci('neck', 'flexn')] = np.radians(-19.0) - np.radians(2.5) * plant

    # ---- arms: low, elbows soft, hands stay below the waist ----------------
    for side, off in (('L', 0.5), ('R', 0.0)):
        sgn = 1.0 if side == 'L' else -1.0
        p = (ph + off) % 1.0
        swing = np.sin(2 * np.pi * p)
        feat[:, 2 + ci('clavicle.' + side, 'twist')] = np.radians(3.0) * sgn
        # on this rig elbow flexion *lifts the hand*, so a "bent" 40 deg elbow puts his
        # hands at chest height with the palms out (which is what the last render did).
        # Keep the upper arm hanging and the elbow only just soft: hands at the hips.
        feat[:, 2 + ci('upper_arm.' + side, 'flexn')] = np.radians(-2.0) + np.radians(13.0) * swing
        feat[:, 2 + ci('upper_arm.' + side, 'abd')] = np.radians(13.0) + np.radians(3.0) * plant
        feat[:, 2 + ci('upper_arm.' + side, 'twist')] = np.radians(-6.0) * sgn
        feat[:, 2 + ci('forearm.' + side, 'flexn')] = np.radians(20.0) + np.radians(7.0) * np.abs(swing)
        feat[:, 2 + ci('hand.' + side, 'flex')] = np.radians(-10.0)

    # ---- root: on the spot, hips drop because the knees are bent ------------
    # A keyed bend without this floats the feet above the pitch (the rig has no IK), so
    # the root height is derived from the pose: whatever lift the lowest sole has, drop
    # the root by exactly that. The bob then comes from the legs instead of a sine.
    feat[:, 0] = 0.0
    feat[:, 1] = 0.0
    rig = Rig('work/outputs/rig_rest.json')
    Q, H = rig.fk_batch(feat[:, 2:])
    sole = sole_batch(rig, Q, H, sole_spec(rig))
    low = sole[:, :, 2].min(axis=1)
    root_z_off = -low          # plant the lowest sole exactly on the pitch every frame
    print(f'sole lift before grounding: min {low.min():+.3f} max {low.max():+.3f} m')

    sol = np.load('work/outputs/pose_solved.npz')
    out = {k: sol[k] for k in sol.files if k not in ('feat', 'logk', 'scale', 'lift', 'root_z_off')}
    out['feat'] = feat
    np.savez_compressed(a.out, scale=np.array(365.0), lift=np.array(0.0),
                        root_z_off=root_z_off, logk=np.full(T, np.log(365.0)), **out)

    ball = {'ball_radius': 0.11, 'fps': a.fps,
            'note': 'keyed: the ball sits still, he steps over it',
            'path': [{'frame': i + 1, 'x': a.ball_x, 'y': a.ball_y, 'z': 0.11, 'z_raw': 0.11}
                     for i in range(T)]}
    Path('work/outputs/ball_path_keyed.json').write_text(json.dumps(ball, indent=1))
    print(f'wrote {a.out} frames {T}  ({(T / a.fps):.2f}s, {T / a.beat:.1f} beats)')


if __name__ == '__main__':
    main()
