#!/usr/bin/env python3
"""Constrained 2D->3D motion retarget: fit the *rig* to MediaPipe 2D landmarks.

Why this replaces the old retargeter
------------------------------------
The first version pasted MediaPipe's GHUM "world" landmarks onto the rig and then
forced bone lengths by IK. GHUM's depth is unreliable for a distant, partly
occluded player, so the scale/leg-length mismatch got absorbed into a crouched,
bow-legged pose: the body *looked* deformed even though no bone stretched.

This solver never trusts landmark depth. It solves for the rig's joint angles
directly, with

  * bone lengths hard-wired to the rig (FK by rest offsets -> impossible to
    stretch/squash the body),
  * anatomical joint limits as hard bounds + soft walls (knees cannot
    hyper-extend or bend sideways, hips cannot abduct past 45 deg, ...),
  * a 2D reprojection objective (orthographic, one scale per block) so the
    projected skeleton lands on the observed landmarks,
  * depth coming from foreshortening of the projected bones,
  * a foot-contact (no-slide) constraint so the stance foot stays put in world
    space -- this is what pins the vertical scale and kills the "sunk" crouch,
  * mild sagittal-motion priors + temporal continuity so limbs keep swinging in
    a natural plane instead of splaying out.

Output: work/outputs/pose_solved.npz consumed by bake_pose.py.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.signal import savgol_filter
from scipy import sparse

from rig_fk import (Rig, landmark_spec, PIDX, NPOSE, SPEC, LAYOUT, D2R,
                    fk_landmarks_batch, sole_batch, sole_spec)

SIGMA_PX = 7.0          # landmark s.d. in pixels
SIG_CONTACT = 1.60      # pixel s.d. for the planted-foot no-slide term (tight: a
                        # planted foot may not travel; the landmarks have to give)
LIMIT_W = 26.0          # hardness of the joint-limit walls
CONT_W = 3.2            # temporal continuity (per radian)
ROOT_W = 7.5            # temporal continuity of the root translation (per metre)
PRIOR = {'abd': 0.85, 'twist': 0.55}   # keep limbs swinging in a plane
ADDUCT_W = 1.6          # extra cost for thigh adduction (knock-knees / frog legs)
EXT_PRIOR = 0.5         # extra cost for thigh extension (leg trailing behind hip)
YAW_PRIOR = 0.55        # keep the pelvis facing away from camera (clip is from behind)

# target priors: (joint, param kind) -> (target radians, weight). The wrist and
# elbow landmarks are the noisiest part of a broadcast tracking solve, so the
# arms are pulled gently toward a natural running carriage instead of being left
# free to splay out sideways.
TARGET_PRIORS = [
    ('upper_arm', 'abd', 0.16, 1.60),
    ('upper_arm', 'flexn', 0.10, 0.40),
    # a runner's elbows are bent ~75-90 deg. Under an orthographic camera the
    # elbow angle is almost invisible (a bent arm and a straight arm pointing at
    # the lens project to nearly the same hand pixel), and left to the landmarks
    # alone the fit keeps both arms straight - which is what made the character
    # walk around with his hands held out in front of him.
    ('forearm', 'flexn', 1.25, 1.80),
    # the ankle is nearly as ambiguous: the foot should stay roughly flat unless
    # he is really pushing off, and without this one foot sat pegged at the
    # "toes down" limit for the whole clip, so he was up on one toe.
    ('foot', 'flexn', 0.0, 0.70),
    ('thigh', 'abd', 0.05, 0.9),
    # a thigh's axial twist is almost invisible to one camera - it only spins the
    # knee - so it is not worth solving for and it is the first channel the
    # optimizer abuses (it was pegged at the +-40 deg limit for most of the clip).
    ('thigh', 'twist', 0.00, 1.60),
    ('neck', 'flexn', -0.10, 2.20),
    # a mild preference for extended legs: a monocular fit can explain a
    # foreshortened leg either by real knee flexion or by a deep crouch, and
    # without this the optimizer happily settles into a permanent squat.
    # The pelvis/spine chain has five pitch channels that cancel each other out
    # in the 2D objective (pitching the torso away from the camera is almost
    # invisible under orthographic projection, because it only moves the
    # shoulders in depth, and the per-frame tz can absorb the resulting drop in
    # shoulder height). Left free, the optimizer folds the body over itself -
    # hips +35 deg, spine -25 deg, spine1 -25 deg - and the character walks
    # around pitched forward like a swimmer. These priors keep the spine a
    # spine: real leaning still wins, because a genuine lean also moves the
    # shoulder landmarks in the image and costs far more than the prior.
    # (weights are far above 1 on purpose: under the orthographic projection a
    # forward pitch moves the shoulders only in depth, so the landmarks are
    # almost blind to it and a heavy prior costs almost nothing in reprojection)
    ('hips', 'flexn', 0.06, 3.00),
    ('spine', 'flexn', 0.00, 3.50),
    ('spine1', 'flexn', 0.00, 3.50),
    ('chest', 'flexn', 0.00, 2.50),
    ('hips', 'lateral', 0.00, 2.00),
    ('spine', 'lateral', 0.00, 3.00),
    ('spine1', 'lateral', 0.00, 3.00),
    ('chest', 'lateral', 0.00, 2.00),
    ('chest', 'yaw_z', 0.00, 1.20),
]
# Per-frame angle targets taken from MediaPipe's GHUM *world* landmarks. Their
# depth is too noisy to paste a whole body onto, but the angle between two
# bones (knee, elbow) is a much more robust statistic than a joint position: it
# only needs the relative foreshortening of the two segments, which is exactly
# what decides whether a knee is bent or pointing at the camera. Without this the
# 2D-only fit has no way to tell, and the character's knees read as straight
# sticks or as the wrong-way bend.
GHUM_ANGLE_TARGETS = [('shin.L', 'flexp', (23, 25, 27), 1.30),
                      ('shin.R', 'flexp', (24, 26, 28), 1.30),
                      ('forearm.L', 'flexn', (11, 13, 15), 0.85),
                      ('forearm.R', 'flexn', (12, 14, 16), 0.85)]
# Per-frame 3D *direction* targets from GHUM. Depth is what the 2D fit cannot
# see, but GHUM's world landmarks get directions (which way a thigh points in
# space) roughly right even when the player is only a few hundred pixels tall.
# Comparing directions - not positions - means the rig's own bone lengths still
# rule, so the body can never be stretched to match a noisy GHUM joint.
# The LEGS are deliberately left out. For a distant, back-facing running figure
# GHUM's world model cannot tell fore/aft swing from a sideways one, and its
# thigh direction flips between roughly +-0.6 laterally from frame to frame. At a
# weight this high that noise wins over the image, and the solver satisfies it by
# twisting the thigh to its limit - which swings the whole lower leg out sideways
# (the right foot ended up 0.6 m off the midline). Leg depth is handled instead by
# the knee-angle targets, the foot-contact term and the thigh priors/bounds.
DIR_WEIGHT = {'chest': 1.20, 'neck': 1.30,
              # legs get less than half the trunk/arm weight: GHUM's thigh
              # direction is worth having as a depth hint, but at full strength
              # its frame-to-frame lateral flip-flop (~+-0.6) beats the image and
              # the solver satisfies it by twisting the thigh to its limit, which
              # swings the whole lower leg out sideways.
              'thigh.L': 0.90, 'thigh.R': 0.90, 'shin.L': 0.90, 'shin.R': 0.90,
              'upper_arm.L': 2.00, 'upper_arm.R': 2.00,
              'forearm.L': 2.00, 'forearm.R': 2.00}
# ...but for the LEGS only the depth (y) and vertical (z) components of that
# direction are used. GHUM's fore/aft swing is what the 2D fit cannot see, and it
# is worth having; its *lateral* estimate is the one that flip-flops by +-0.6 from
# frame to frame on a distant back view, and chasing it is what twisted the right
# thigh to its limit and swung the foot 0.6 m off the midline. The lateral
# direction is also directly visible in the image, so nothing is lost by dropping
# it here.
DIR_MASK_LEGS = np.array([0.0, 1.0, 1.0])
K_PRIOR = 0.055         # log-scale prior width (weak absolute anchor)
K_ANCHOR = 1.60         # weight of the per-frame image-measured scale anchor
K_SMOOTH = 4.0          # weight of the frame-to-frame log-scale smoothness
K0 = 385.0              # calibrated pixels per metre (player height in frame)
FOOT_Y_W = 8.0          # cost per metre of foot depth outside the body plane
FOOT_Y_TOL = 0.25       # ...and how far outside that plane a foot may be


def log(*a):
    print(*a, flush=True)


def ghum_angle_targets(pose_json, idxs):
    """(n, len(GHUM_ANGLE_TARGETS)) angles in radians, from GHUM world joints."""
    data = json.loads(Path(pose_json).read_text())
    out = np.zeros((len(idxs), len(GHUM_ANGLE_TARGETS)))
    last = None
    for r, fi in enumerate(idxs):
        f = data['frames'][int(fi)]
        L = np.array(f['landmarks_3d'])[:, :3] if f.get('detected') else None
        row = []
        if L is None:
            row = None
        else:
            for (_bone, _kind, (a, b, c), _w) in GHUM_ANGLE_TARGETS:
                u = L[b] - L[a]
                v = L[c] - L[b]
                nu, nv = np.linalg.norm(u), np.linalg.norm(v)
                if nu < 1e-6 or nv < 1e-6:
                    row = None
                    break
                ang = np.degrees(np.arccos(np.clip(u @ v / (nu * nv), -1.0, 1.0)))
                # GHUM's world landmarks have +y pointing down the body, so a
                # straight limb gives two *parallel* bone vectors (angle ~0) and
                # the inter-bone angle *is* the flexion.
                row.append(np.radians(ang))
        if row is None:
            out[r] = last if last is not None else 0.0
        else:
            out[r] = row
            last = row
    return out


def ghum_dir_targets(pose_json, idxs, sign=1.0):
    """(n, len(DIR_WEIGHT), 3) unit bone directions in the rig's world frame.

    MediaPipe world landmarks: +x to the image right, +y DOWN the body, +z into
    the screen. The solver's world frame is: +x to the image LEFT, +z up, +y into
    the screen, so a direction maps as (x, y, z) -> (-x, -sign*z, -y). `sign`
    resolves the one thing GHUM cannot tell us on its own - whether its z grows
    towards or away from the camera.
    """
    data = json.loads(Path(pose_json).read_text())
    bones = list(DIR_WEIGHT)
    out = np.zeros((len(idxs), len(bones), 3))
    prev = None
    for r, fi in enumerate(idxs):
        f = data['frames'][int(fi)]
        if not f.get('detected'):
            out[r] = prev if prev is not None else 0.0
            continue
        L = np.array(f['landmarks_3d'])[:, :3]
        mid = lambda a, b: (L[a] + L[b]) / 2.0
        d = {'chest': mid(11, 12) - mid(23, 24),
             'neck': mid(7, 8) - mid(11, 12),
             'thigh.L': L[25] - L[23], 'shin.L': L[27] - L[25],
             'thigh.R': L[26] - L[24], 'shin.R': L[28] - L[26],
             'upper_arm.L': L[13] - L[11], 'forearm.L': L[15] - L[13],
             'upper_arm.R': L[14] - L[12], 'forearm.R': L[16] - L[14]}
        row = []
        okk = True
        for b in bones:
            v = d[b]
            n = np.linalg.norm(v)
            if not np.isfinite(n) or n < 1e-6:
                okk = False
                break
            v = v / n
            row.append(np.array([v[0], -sign * v[2], -v[1]]))
        if not okk:
            out[r] = prev if prev is not None else 0.0
        else:
            out[r] = np.array(row)
            prev = out[r]
    return out


def load_targets(pose_json, cam_json, start, end, stride):
    data = json.loads(Path(pose_json).read_text())
    cam = np.array(json.loads(Path(cam_json).read_text())['T'])
    W, H = data['width'], data['height']
    last = min(end, len(data['frames']) - 1)
    idxs = list(range(start, last + 1, stride))
    if idxs[-1] != last:
        idxs.append(last)
    n = len(idxs)
    uv = np.full((n, 33, 2), np.nan)
    vis = np.zeros((n, 33))
    for k, i in enumerate(idxs):
        f = data['frames'][i]
        if not f['detected']:
            continue
        lm = np.array(f['landmarks_2d'], dtype=np.float64)
        p = lm[:, :2] * np.array([W, H])
        # express in the frame-0 camera gauge (undo pan/tilt/zoom)
        Mi = cam[i] if i < len(cam) else np.eye(3)
        uv[k] = p @ Mi[:2, :2].T + Mi[:2, 2]
        vis[k] = lm[:, 3]
    for k in range(n):
        for j in range(33):
            if np.isfinite(uv[k, j, 0]):
                continue
            kk = np.where(np.isfinite(uv[:, j, 0]))[0]
            uv[k, j] = uv[kk[np.argmin(np.abs(kk - k))], j] if len(kk) else (W / 2, H / 2)
    for j in range(33):
        good = np.isfinite(uv[:, j, 0])
        if good.sum() > 7:
            uv[good, j] = savgol_filter(uv[good, j], 7, 2, axis=0, mode='interp')
    return idxs, uv, vis, W, H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pose', default='work/outputs/pose_raw.json')
    ap.add_argument('--rig', default='work/outputs/rig_rest.json')
    ap.add_argument('--video', default='work/assets/Neymar Step Overs vs Bayern - NoxFut (1080p_ h264_ mute).mp4')
    ap.add_argument('--cam', default='work/outputs/camera_path.json')
    ap.add_argument('--out', default='work/outputs/pose_solved.npz')
    ap.add_argument('--start', type=int, default=0)
    ap.add_argument('--end', type=int, default=230)
    ap.add_argument('--stride', type=int, default=2)
    ap.add_argument('--block', type=int, default=24)
    ap.add_argument('--scale', type=float, default=K0)
    ap.add_argument('--qa', default='work/outputs/pose_fit_qa.jpg')
    ap.add_argument('--dir-sign', type=float, default=1.0,
                    help='+1/-1: whether GHUM +z points away from / towards the camera')
    ap.add_argument('--dir-w', type=float, default=1.0,
                    help='global scale on the GHUM 3D direction targets (0 disables)')
    ap.add_argument('--dirs-no-leg-lateral', action='store_true',
                    help='ignore the lateral component of the GHUM leg directions '
                         '(keeps their depth, drops the noise that splays the legs)')
    ap.add_argument('--yaw', type=float, default=180.0,
                    help='yaw applied to the rig before solving: the clip is shot '
                         'from behind the player, so the rig is turned to face away '
                         'from the camera (180) instead of at it (0)')
    ap.add_argument('--fix-scale', action='store_true',
                   help='hold the pixels-per-metre scale fixed (removes the '
                        'scale/crouch degeneracy of a monocular fit)')
    args = ap.parse_args()

    rig = Rig(args.rig, yaw_deg=args.yaw)
    lm_spec = landmark_spec(rig)
    soles = sole_spec(rig)
    M = len(lm_spec)
    idxs, uv, vis, W, H = load_targets(args.pose, args.cam, args.start, args.end, args.stride)
    # Temporally smooth the 2D targets. MediaPipe's ankle and wrist landmarks
    # jitter by 10-20 px between neighbouring frames even when the foot is
    # planted; the solver faithfully follows that jitter (the foot slid 6 cm per
    # frame) and the result reads as skating. A 5-frame Savitzky-Golay keeps the
    # motion while removing the noise; gaps are interpolated first.
    if len(idxs) > 9:
        for mi in range(uv.shape[1]):
            for ax in (0, 1):
                col = uv[:, mi, ax]
                ok = np.isfinite(col)
                if ok.sum() > 9:
                    col[~ok] = np.interp(np.flatnonzero(~ok), np.flatnonzero(ok), col[ok])
                    uv[:, mi, ax] = savgol_filter(col, 5, 2, mode='interp')
    cam = np.array(json.loads(Path(args.cam).read_text())['T'])
    n = len(idxs)
    cx, cy = W / 2.0, H * 0.55

    tgt = np.zeros((n, M, 2))
    wts = np.zeros((n, M))
    for k, (mi, bi, p0, w) in enumerate(lm_spec):
        tgt[:, k] = uv[:, mi]
        wts[:, k] = w * np.clip((vis[:, mi] - 0.25) / 0.55, 0.0, 1.0)
    for t in range(n):
        if wts[t].sum() < 2.0:
            wts[t] = 0.25 * np.array([w for (_, _, _, w) in lm_spec])

    NP = NPOSE
    NF = NP + 2
    lims = [(l_, h_) for name in LAYOUT for (_, l_, h_) in SPEC[name.split('.')[0]]]
    lo = np.concatenate([[-18.0, -6.0], np.array([l for (l, _) in lims]) * D2R])
    hi = np.concatenate([[18.0, 6.0], np.array([h for (_, h) in lims]) * D2R])
    prio_w = np.zeros(NF)
    for name in LAYOUT:
        base = name.split('.')[0]
        a, _ = PIDX[name]
        for k, (kind, l_, h_) in enumerate(SPEC[base]):
            if kind in PRIOR:
                prio_w[2 + a + k] = PRIOR[kind]
    # ---- structural torso limits -------------------------------------------------
    # 2D landmarks cannot see torso pitch at all: under an orthographic camera a
    # pitched trunk only moves the shoulders in depth, and the per-frame vertical
    # offset absorbs the height change. Left free, the optimizer folds the spine
    # into a diver or arches it into a backbend - both fit the image equally well.
    # So the whole pelvis/spine chain is *pinned* to a natural athletic posture
    # (a slight forward lean) and the legs, which are strongly observed, have to
    # explain the pixels. Pelvis yaw stays free: the turn in the clip is real.
    TIGHT = {'hips':   {'flexn': (9.0, 9.0),   'lateral': (0.0, 0.0)},
             'spine':  {'flexn': (2.0, 2.0),   'lateral': (0.0, 0.0)},
             'spine1': {'flexn': (1.0, 1.0),   'lateral': (0.0, 0.0)},
             'chest':  {'flexn': (1.0, 1.0),   'lateral': (0.0, 0.0)}}
    for name in LAYOUT:
        base = name.split('.')[0]
        if base not in TIGHT:
            continue
        a, _ = PIDX[name]
        for k, (kind, l_, h_) in enumerate(SPEC[base]):
            if kind in TIGHT[base]:
                tl, th = (v * D2R for v in TIGHT[base][kind])
                if abs(th - tl) < 1e-9:      # pinned channel
                    lo[2 + a + k] = tl - 1e-6
                    hi[2 + a + k] = th + 1e-6
                else:
                    lo[2 + a + k] = max(lo[2 + a + k], tl)
                    hi[2 + a + k] = min(hi[2 + a + k], th)
    # arms: keep the upper arms near the body (a distant broadcast clip cannot
    # resolve shoulder abduction, and unconstrained it splays into a starfish)
    for nm in ('upper_arm.L', 'upper_arm.R'):
        a, _ = PIDX[nm]
        k = [j for j, (kind, _, _) in enumerate(SPEC['upper_arm']) if kind == 'abd'][0]
        lo[2 + a + k] = max(lo[2 + a + k], 0.0)
        hi[2 + a + k] = min(hi[2 + a + k], 35.0 * D2R)

    assert len(lo) == NF
    hips_yaw_i = PIDX['hips'][0]          # offset inside the pose block
    tgt_params = []
    for name in LAYOUT:
        base = name.split('.')[0]
        a, _ = PIDX[name]
        for k, (kind, l_, h_) in enumerate(SPEC[base]):
            for (tb, tk, tv, tw) in TARGET_PRIORS:
                if base == tb and kind == tk:
                    tgt_params.append((2 + a + k, tv, tw))
    NTGT = len(tgt_params)
    tgtf_params = []
    for name, kind, _, tw in GHUM_ANGLE_TARGETS:
        a, _ = PIDX[name]
        k = [j for j, (kd, _, _) in enumerate(SPEC[name.split('.')[0]]) if kd == kind][0]
        tgtf_params.append((2 + a + k, tw))
    NGT = len(tgtf_params)
    ghum_t = ghum_angle_targets(args.pose, idxs)
    dir_spec = []                       # (bone index, unit rest direction, weight, mask)
    for b, w in DIR_WEIGHT.items():
        bi = rig.index[b]
        u = rig.tail0[bi] - rig.head0[bi]
        u = u / np.linalg.norm(u)
        mask = (DIR_MASK_LEGS if args.dirs_no_leg_lateral else np.ones(3)) \
            if b.split('.')[0] in ('thigh', 'shin') else np.ones(3)
        dir_spec.append((bi, u, w * args.dir_w, mask))
    NDIR = len(dir_spec)
    dir_t = ghum_dir_targets(args.pose, idxs, args.dir_sign)
    # arm channels carry the noisiest landmarks (wrists/hands), so they get a
    # stiffer temporal prior: smooth arms read far better than twitchy ones.
    CONT_WV = np.full(NP, CONT_W)
    for name in LAYOUT:
        if name.split('.')[0] in ('clavicle', 'upper_arm', 'forearm', 'hand'):
            a, b = PIDX[name]
            CONT_WV[a:b] = 6.5
    thighL_i = PIDX['thigh.L'][0]
    thighR_i = PIDX['thigh.R'][0]
    thighL_abd = thighL_i + 1
    thighR_abd = thighR_i + 1
    hip_k = next(k for k, (mi, _, _, _) in enumerate(lm_spec) if mi == 23)
    hip_rest = rig.hip_mid0

    K_LO, K_HI = np.log(330.0), np.log(430.0)
    # ---- per-frame scale anchor measured from the image -------------------
    # The single-camera fit cannot separate "player is far away" from "player is
    # crouching": both make him shorter in the image, and the root translation
    # (tz) can absorb either. Pinning one scale for the whole clip makes the pair
    # impossible - the player really does run towards and away from the lens, so
    # the solver had to bend his knees (and, when even that ran out, plant him on
    # his toes) to explain a leg that looked short. Leaving the scale free is
    # worse: it just crouches. So the scale is *measured* every frame instead,
    # from the most extended leg - during stance a leg is nearly straight, and
    # the hip-to-ankle pixel distance then gives pixels-per-metre directly.
    HIP_ANKLE_M = 0.75
    kof = {mi: k for k, (mi, _, _, _) in enumerate(lm_spec)}
    hip_px = np.nanmean(tgt[:, [kof[23], kof[24]], :], axis=1)
    kmeas = np.full(n, np.nan)
    for t in range(n):
        d = [np.linalg.norm(hip_px[t] - tgt[t, kof[mi]]) for mi in (27, 28)
             if np.isfinite(tgt[t, kof[mi], 0])]
        if d and np.isfinite(hip_px[t, 0]):
            kmeas[t] = max(d) / HIP_ANKLE_M
    good = np.isfinite(kmeas)
    if good.sum() > 8:
        kmeas[~good] = np.interp(np.flatnonzero(~good), np.flatnonzero(good), kmeas[good])
        win = min(15, (good.sum() // 2) * 2 - 1)
        if win >= 5:
            kmeas = savgol_filter(kmeas, win, 2, mode='interp')
        kmeas = np.clip(kmeas, np.exp(K_LO), np.exp(K_HI))
        log_kmeas = np.log(kmeas)
        log('scale anchor from the image: %.0f .. %.0f px/m (median %.0f)'
            % (kmeas.min(), kmeas.max(), np.median(kmeas)))
    else:
        log_kmeas = np.full(n, np.log(K0))

    if args.fix_scale:
        K_LO, K_HI = np.log(float(args.scale)) - 1e-6, np.log(float(args.scale)) + 1e-6
    PER = 2 * M + NP + NP + 1 + NP + 2 + 4 + 4 + 2 + NTGT + NGT + 3 * NDIR
    NROWS = n * (PER + 1) + 1

    def make_fun(nt, prev_last, cw, tgt_b, wts_b, gt_b, dt_b, prev_k=None, t0=0):
        def fun(x):
            f = x[:nt * NF].reshape(nt, NF)
            k = np.exp(x[nt * NF:])          # pixels per metre, one per frame
            tx, tz, pose = f[:, 0], f[:, 1], f[:, 2:]
            out = np.zeros((nt, PER))
            pos, Q, Hh = fk_landmarks_batch(rig, pose, lm_spec)
            u = cx + k[:, None] * (pos[:, :, 0] + tx[:, None])
            v = cy - k[:, None] * (pos[:, :, 2] + tz[:, None])
            out[:, :M] = (u - tgt_b[:, :, 0]) * wts_b / SIGMA_PX
            out[:, M:2 * M] = (v - tgt_b[:, :, 1]) * wts_b / SIGMA_PX
            r = 2 * M
            over = np.maximum(pose - hi[2:], 0.0) + np.maximum(lo[2:] - pose, 0.0)
            out[:, r:r + NP] = over * LIMIT_W
            r0 = r
            r += NP
            out[:, r:r + NP] = prio_w[2:] * pose
            r += NP
            out[:, r] = YAW_PRIOR * pose[:, hips_yaw_i]
            r += 1
            out[:, r:r + NP] = 0.0
            if nt > 1:
                out[1:, r:r + NP] = CONT_WV * (pose[1:] - pose[:-1])
            if prev_last is not None:
                out[0, r:r + NP] = CONT_WV * (pose[0] - prev_last[2:])
            r += NP
            # root-translation continuity. Without this the root is completely
            # free frame to frame (it was never part of any continuity term), so
            # it jumped to satisfy the ankle landmarks and the planted foot slid
            # up to 23 cm per frame - 2 m/s of visible skating.
            if nt > 1:
                out[1:, r] = ROOT_W * (tx[1:] - tx[:-1])
                out[1:, r + 1] = ROOT_W * (tz[1:] - tz[:-1])
            if prev_last is not None:
                out[0, r] = ROOT_W * (tx[0] - prev_last[0])
                out[0, r + 1] = ROOT_W * (tz[0] - prev_last[1])
            r += 2
            # thigh extension prior (negative=dorsal? positive = thigh behind hip)
            out[:, r] = EXT_PRIOR * np.maximum(-pose[:, thighL_i], 0.0)
            out[:, r + 1] = EXT_PRIOR * np.maximum(-pose[:, thighR_i], 0.0)
            out[:, r + 2] = ADDUCT_W * np.maximum(-pose[:, thighL_abd], 0.0)
            out[:, r + 3] = ADDUCT_W * np.maximum(-pose[:, thighR_abd], 0.0)
            r += 4
            # foot contact: world x,z of the lowest sole point must not slide
            sole = sole_batch(rig, Q, Hh, soles)                 # (nt,6,3)
            wz = sole[:, :, 2] + tz[:, None]
            wx = sole[:, :, 0] + tx[:, None]
            for s in range(2):
                idx = np.argmin(wz[:, s * 3:(s + 1) * 3], axis=1)
                px = wx[np.arange(nt), s * 3 + idx]
                pz = wz[np.arange(nt), s * 3 + idx]
                if nt > 1:
                    w = np.minimum(cw[1:nt, s], cw[:nt - 1, s])
                    out[1:, r + 2 * s] = 0.0
                    kp = 0.5 * (k[1:] + k[:-1])
                    out[1:, r + 2 * s] = kp * (px[1:] - px[:-1]) * w / SIG_CONTACT
                    out[1:, r + 2 * s + 1] = kp * (pz[1:] - pz[:-1]) * w / SIG_CONTACT
                if prev_last is not None:
                    pass
            r += 4
            # foot depth: the root carries no y (depth) translation, so it is the
            # feet that have to stay in the body's vertical plane. A single camera
            # cannot see this at all - sliding both feet forward and dropping the
            # pelvis costs almost nothing in reprojection - and left free the
            # solver "sits down" during the run: the front view still reads as a
            # run, while every side view shows him leaning back on his heels with
            # his legs stretched out in front of him.
            ay = Hh[:, [rig.index['foot.L'], rig.index['foot.R']], 1]
            out[:, r:r + 2] = FOOT_Y_W * np.maximum(np.abs(ay) - FOOT_Y_TOL, 0.0)
            r += 2
            for jj, (pi, tv, tw) in enumerate(tgt_params):
                out[:, r + jj] = tw * (pose[:, pi - 2] - tv)
            r += NTGT
            # per-frame knee / elbow angles implied by the GHUM world joints
            for jj, (pi, tw) in enumerate(tgtf_params):
                out[:, r + jj] = tw * (pose[:, pi - 2] - gt_b[:, jj])
            r += NGT
            # 3D bone directions (this is what disambiguates depth)
            for jj, (bi, u, w, mask) in enumerate(dir_spec):
                if w <= 0.0:
                    out[:, r:r + 3] = 0.0
                else:
                    d = Q[:, bi] @ u
                    out[:, r:r + 3] = (w * mask) * (d - dt_b[:, jj])
                r += 3
            # scale rows: a weak anchor keeps the absolute scale honest, a stiff
            # smoothness term lets each frame adapt to the player's own distance
            # from the camera (the camera's zoom is already removed by the
            # stabiliser, but the player also runs towards and away from it)
            krows = np.zeros(nt)
            lk = x[nt * NF:]
            for t in range(nt):
                anchor_k = K_ANCHOR * (lk[t] - log_kmeas[min(t0 + t, n - 1)])
                if t0 + t == 0 or prev_k is None:
                    smooth_k = K_SMOOTH * (lk[t] - (lk[t - 1] if t > 0 else lk[t]))
                else:
                    smooth_k = K_SMOOTH * (lk[t] - (lk[t - 1] if t > 0 else prev_k))
                krows[t] = np.hypot(anchor_k, smooth_k)
            return np.concatenate([out.ravel(), krows])
        return fun

    def make_sparsity(nt):
        ncol = nt * NF + nt
        S = sparse.lil_matrix((nt * (PER + 1), ncol), dtype=np.int8)
        r = 0
        for t in range(nt):
            cur = list(range(t * NF, t * NF + NF))
            prev = list(range((t - 1) * NF, (t - 1) * NF + NF)) if t > 0 else []
            kcols = list(range(nt * NF, ncol))
            blocks = [(2 * M, cur + kcols), (NP, cur), (NP, cur), (1, cur),
                      (NP, cur + prev), (2, cur + prev), (4, cur), (4, cur + prev + kcols),
                      (2, cur),
                      (NTGT, cur), (NGT, cur), (3 * NDIR, cur), (1, kcols)]
            for cnt, cols in blocks:
                for i in range(cnt):
                    for c in cols:
                        S[r + i, c] = 1
                r += cnt
        return S.tocsr()

    def solve_block(ft0, prev_last, logk0, cw, max_nfev, t0=0, prev_k=None):
        nt = ft0.shape[0]
        lk0 = np.full(nt, float(logk0)) if np.isscalar(logk0) else np.asarray(logk0, float)[:nt]
        x0 = np.concatenate([np.clip(ft0, lo, hi).ravel(), lk0])
        lb = np.concatenate([np.tile(lo, nt), np.full(nt, K_LO)])
        ub = np.concatenate([np.tile(hi, nt), np.full(nt, K_HI)])
        x0 = np.clip(x0, lb + 1e-10, ub - 1e-10)
        fun0 = make_fun(nt, prev_last, cw, tgt[t0:t0 + nt], wts[t0:t0 + nt],
                        ghum_t[t0:t0 + nt], dir_t[t0:t0 + nt], prev_k=prev_k, t0=t0)
        sol = least_squares(fun0, x0, bounds=(lb, ub), jac_sparsity=make_sparsity(nt),
                            method='trf', x_scale='jac', max_nfev=max_nfev,
                            ftol=1e-7, xtol=1e-9)
        return sol.x

    def contact_weights(feat):
        """How much each foot is carrying weight in each frame.

        Heights are taken *within* the frame (relative to that frame's lower
        foot), not against a global threshold: the root's vertical offset moves
        with the broadcast camera, so an absolute cut-off marks every frame as
        "in contact" or none of them - the no-slide term was silently inactive,
        which is exactly why the character skated across the pitch. The lower
        foot of a frame is the one bearing weight; a foot more than 5 cm above it
        is treated as airborne.
        """
        Q, Hh = rig.fk_batch(feat[:, 2:])
        sole = sole_batch(rig, Q, Hh, soles)
        wz = sole[:, :, 2]
        fz = np.stack([wz[:, 0:3].min(axis=1), wz[:, 3:6].min(axis=1)], axis=1)
        rel = fz - fz.min(axis=1, keepdims=True)
        cw = np.clip((0.035 - rel) / 0.035, 0.0, 1.0)
        return cw

    # ---------------- stage 1: independent per-frame fits (warm start) ----------
    feat = np.zeros((n, NF))
    k_all = np.full(n, np.log(args.scale))
    k_log = np.log(args.scale)
    prev = None
    cw0 = np.zeros((n, 2))
    for t in range(n):
        if wts[t, hip_k] > 0.05:
            u_obs, v_obs = tgt[t, hip_k]
        else:
            ok = wts[t] > 0.05
            u_obs, v_obs = (tgt[t][ok].mean(axis=0) if ok.any() else (cx, cy))
        f0 = np.zeros((1, NF))
        f0[0, 0] = (u_obs - cx) / args.scale - hip_rest[0]
        f0[0, 1] = (cy - v_obs) / args.scale - hip_rest[2]
        if prev is not None:
            f0[0, 2:] = prev[2:]
            f0[0, 0] = np.clip(f0[0, 0], prev[0] - 0.6, prev[0] + 0.6)
        try:
            x = solve_block(f0, None, k_log, cw0[:1], 7, t0=t)
        except Exception as exc:
            log('frame', t, 'solve failed:', exc)
            x = np.concatenate([f0.ravel(), [k_log]])
        feat[t] = x[:NF]
        k_all[t] = x[NF]
        k_log = 0.9 * k_log + 0.1 * x[NF]
        prev = feat[t]
        if t % 20 == 0:
            log('stage1', t, '/', n, 'scale', round(float(np.exp(k_log)), 1))

    # ---------------- stage 2: block solves with continuity + contacts ----------
    for it in range(3):
        cw = contact_weights(feat)
        for b0 in range(0, n, args.block):
            b1 = min(n, b0 + args.block)
            nt = b1 - b0
            prev_last = feat[b0 - 1] if b0 > 0 else None
            prev_k = k_all[b0 - 1] if b0 > 0 else None
            x = solve_block(feat[b0:b1], prev_last, k_all[b0:b1], cw[b0:b1], 22,
                            t0=b0, prev_k=prev_k)
            feat[b0:b1] = x[:nt * NF].reshape(nt, NF)
            k_all[b0:b1] = x[nt * NF:]
        k_final = float(np.exp(np.median(k_all)))
        log('pass', it, 'contact frames', int((cw > 0.5).sum()), '/', 2 * n,
            'scale med %.1f  range %.1f-%.1f' % (k_final, np.exp(k_all).min(), np.exp(k_all).max()))

    # ---------------- gentle final smoothing -----------------------------------
    sm = feat.copy()
    win = 7 if n > 20 else 3
    for c in range(2, NF):
        sm[:, c] = savgol_filter(feat[:, c], win, 2, axis=0, mode='interp')
    for c in (0, 1):
        sm[:, c] = savgol_filter(feat[:, c], min(win + 2, (n // 2) * 2 - 1), 2, axis=0, mode='interp')
    k_sm = savgol_filter(k_all, min(win + 2, (n // 2) * 2 - 1), 2, axis=0, mode='interp')
    k_final = float(np.exp(np.median(k_sm)))

    # ---------------- ground anchoring ----------------------------------------
    # The broadcast pan/tilt is only approximately a 2D similarity, so the
    # vertical gauge drifts slowly (about a metre over the clip). Anchor it by
    # the feet instead of trusting the absolute image row: the lowest foot is on
    # the pitch during stance, so the slow component of its height is the drift
    # and must be removed, while its stride-frequency component is real flight.
    Q, Hh = rig.fk_batch(sm[:, 2:])
    sole = sole_batch(rig, Q, Hh, soles)
    e = sole[:, :, 2].min(axis=1) + sm[:, 1]
    wmax = int(2 * ((n - 1) // 2) + 1)
    # stepovers keep at least one foot on the pitch the whole time, so the lowest
    # sole is the ground reference: anchor it per frame (lightly smoothed so the
    # correction itself cannot inject jitter). This also removes the slow drift
    # of the affine camera gauge (about a metre over the clip).
    e_s = savgol_filter(e, min(5, wmax), 2, mode='interp')
    root_z_off = -e_s
    drift = float(g.max() - g.min()) if 'g' in dir() else 0.0
    lift = float(-(e + root_z_off).min())
    root_z_off = root_z_off + lift
    hip_z = Hh[:, rig.index['hips'], 2] + sm[:, 1] + root_z_off
    foot_rel = e + root_z_off
    knee = np.degrees(sm[:, 2 + PIDX['shin.L'][0]])
    log('ground: feet anchored per frame (residual lift %.3f m)' % lift)
    log('hip height above pitch: min %.3f med %.3f max %.3f m | lowest foot: min %.3f med %.3f max %.3f m'
        % (hip_z.min(), float(np.median(hip_z)), hip_z.max(),
           foot_rel.min(), float(np.median(foot_rel)), foot_rel.max()))
    log('knee flex deg: min %.0f med %.0f max %.0f' % (knee.min(), np.median(knee), knee.max()))

    # 2D fit quality on the landmark rows that actually carry weight
    try:
        pos, _, _ = fk_landmarks_batch(rig, sm[:, 2:], lm_spec)
        kf = np.exp(k_sm)[:, None]
        us = cx + kf * (pos[:, :, 0] + sm[:, 0:1])
        vs = cy - kf * (pos[:, :, 2] + sm[:, 1:2])
        w = wts > 1e-6
        err = np.hypot(us - tgt[:, :, 0], vs - tgt[:, :, 1])[w]
        log('2D reprojection: median %.1f px  p90 %.1f px  (n=%d)' %
            (np.median(err), np.percentile(err, 90), err.size))
    except Exception as exc:
        log('reprojection stats skipped:', exc)

    np.savez_compressed(args.out, feat=sm, idxs=np.array(idxs), scale=np.array(k_final),
                        logk=k_sm,
                        lo=lo, hi=hi, cx=np.array(cx), cy=np.array(cy),
                        lift=np.array(lift), root_z_off=root_z_off,
                        np_pose=np.array(NPOSE))
    log('WROTE', args.out, 'frames', n, 'scale', round(k_final, 2))

    # ---------------- QA montage (uses the pre-lift gauge so it lines up) ------
    if args.qa:
        try:
            import cv2
            cap = cv2.VideoCapture(args.video)
            picks = [int(round(x)) for x in np.linspace(0, n - 1, 12)]
            panels = []
            links = [(3, 5), (5, 7), (4, 6), (6, 8), (3, 10), (10, 12), (12, 14),
                     (4, 11), (11, 13), (13, 15), (3, 4), (10, 11), (0, 3), (0, 4)]
            for t in picks:
                i = idxs[t]
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
                okf, bgr = cap.read()
                if not okf:
                    continue
                pos = fk_landmarks_batch(rig, sm[t:t + 1, 2:], lm_spec)[0][0]
                kt = float(np.exp(k_sm[t]))
                us = cx + kt * (pos[:, 0] + sm[t, 0])
                vs = cy - kt * (pos[:, 2] + sm[t, 1])
                Mi = np.linalg.inv(cam[i]) if i < len(cam) else np.eye(3)
                u = Mi[0, 0] * us + Mi[0, 1] * vs + Mi[0, 2]
                v = Mi[1, 0] * us + Mi[1, 1] * vs + Mi[1, 2]
                for (a, b) in links:
                    cv2.line(bgr, (int(u[a]), int(v[a])), (int(u[b]), int(v[b])), (0, 255, 0), 3)
                to = tgt[t] @ Mi[:2, :2].T + Mi[:2, 2]
                for j in range(M):
                    cv2.circle(bgr, (int(to[j, 0]), int(to[j, 1])), 4, (255, 0, 0), -1)
                cv2.putText(bgr, f'fit f{i}', (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
                small = cv2.resize(bgr, (640, 360))
                side = np.full((360, 320, 3), 32, np.uint8)
                sc, ox, oy = 150.0, 150.0, 335.0
                sx = ox + np.clip(pos[:, 1], -1.5, 1.5) * sc
                sy = oy - pos[:, 2] * sc
                for (a, b) in links:
                    cv2.line(side, (int(sx[a]), int(sy[a])), (int(sx[b]), int(sy[b])), (80, 220, 255), 2)
                cv2.putText(side, 'side view: depth (m) vs height', (6, 20),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)
                panels.append(np.hstack([small, side]))
            cap.release()
            if panels:
                cols, rows = 2, int(np.ceil(len(panels) / 2))
                ph, pw = panels[0].shape[:2]
                sheet = np.full((rows * ph, cols * pw, 3), 24, np.uint8)
                for i, p in enumerate(panels):
                    y, x = (i // cols) * ph, (i % cols) * pw
                    sheet[y:y + ph, x:x + pw] = p
                cv2.imwrite(str(args.qa), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
                log('WROTE', args.qa)
        except Exception as exc:
            log('QA render skipped:', exc)


if __name__ == '__main__':
    main()
