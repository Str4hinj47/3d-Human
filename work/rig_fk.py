#!/usr/bin/env python3
"""Shared forward kinematics for the naked human rig (numpy only, no Blender).

The skeleton is driven by a small parameter vector of anatomically named joint
rotations. Bone lengths are *always* exactly the rig's rest lengths: every bone
is placed by rotating its rest offset from its parent's head, so there is no way
to stretch or squash the body (the failure mode that made the first attempt look
like a frog).

Rotation conventions (armature rest frame, applied hierarchically parent->child):

  legs  : flex   (parameter > 0 swings the thigh forward, -Y)     [-32, 128]
          abduct (parameter > 0 is outward for both legs)         [-20, 45]
          twist  about +Z                                         [-40, 40]
  shin  : knee flex, parameter > 0 only (heel toward butt)        [0, 152]
  foot  : plantar about +X, negative = toes down                  [-50, 58]
          inversion about +Y                                      [-30, 30]
  toe   : dorsiflex about +X, positive only                       [0, 58]

  arms  : flex   (parameter > 0 swings the arm forward/up)        [-100, 170]
          abduct (parameter > 0 is outward)                       [-18, 105]
          twist  about +Z                                         [-80, 80]
  elbow : flex, parameter > 0 only (hand toward the face)         [0, 145]
  wrist : flex, deviation about +Z

  spine : flex about +X / lateral about +Y
  chest : flex / lateral / twist about +Z
  neck  : flex / lateral / yaw about +Z
"""
import json
import numpy as np

D2R = np.pi / 180.0

SPEC = {
    'hips':      [('yaw_z', -50, 50), ('flexn', -30, 45), ('lateral', -28, 28)],
    'spine':     [('flexn', -25, 40), ('lateral', -22, 22)],
    'spine1':    [('flexn', -25, 40), ('lateral', -22, 22)],
    'chest':     [('flexn', -20, 30), ('lateral', -22, 22), ('yaw_z', -50, 50)],
    'neck':      [('flexn', -30, 35), ('lateral', -25, 25), ('yaw_z', -45, 45)],
    'clavicle':  [('twist', -28, 28), ('lateral', -22, 22)],
    # 105 deg of abduction let the solver splay both arms straight out sideways when the
    # elbows are occluded by the torso (a footballer never does that). 62 deg is still a
    # wide arm; flexn was capped from 170 to 120 for the same reason.
    'upper_arm': [('flexn', -70, 120), ('abd', -18, 62), ('twist', -70, 70)],
    'forearm':   [('flexn', 0, 145)],
    'hand':      [('flex', -55, 55), ('twist', -35, 35)],
    'thigh':     [('flexn', -32, 128), ('abd', -12, 30), ('twist', -25, 25)],
    'shin':      [('flexp', 0, 152)],
    'foot':      [('flexn', -34, 50), ('lateral', -30, 30)],
    'toe':       [('flexp', 0, 58)],
}

SIDED = ['clavicle', 'upper_arm', 'forearm', 'hand', 'thigh', 'shin', 'foot', 'toe']
CENTRAL = ['hips', 'spine', 'spine1', 'chest', 'neck']


def build_layout():
    layout = list(CENTRAL)
    for base in SIDED:
        layout += [base + '.L', base + '.R']
    idx, i = {}, 0
    for name in layout:
        n = len(SPEC[name.split('.')[0]])
        idx[name] = (i, i + n)
        i += n
    return layout, idx, i


LAYOUT, PIDX, NPOSE = build_layout()


def rot_xyz(fx, fy, fz):
    """Rz(fz) @ Ry(fy) @ Rx(fx) elementwise for arrays of shape (..., ) -> (..., 3, 3)."""
    shape = np.shape(fx) + (3, 3)
    cx_, sx_ = np.cos(fx), np.sin(fx)
    cy_, sy_ = np.cos(fy), np.sin(fy)
    cz_, sz_ = np.cos(fz), np.sin(fz)
    one = np.ones(shape[:-2])
    zero = np.zeros(shape[:-2])
    Rx = np.empty(shape)
    Rx[..., 0, 0], Rx[..., 0, 1], Rx[..., 0, 2] = one, zero, zero
    Rx[..., 1, 0], Rx[..., 1, 1], Rx[..., 1, 2] = zero, cx_, -sx_
    Rx[..., 2, 0], Rx[..., 2, 1], Rx[..., 2, 2] = zero, sx_, cx_
    Ry = np.empty(shape)
    Ry[..., 0, 0], Ry[..., 0, 1], Ry[..., 0, 2] = cy_, zero, sy_
    Ry[..., 1, 0], Ry[..., 1, 1], Ry[..., 1, 2] = zero, one, zero
    Ry[..., 2, 0], Ry[..., 2, 1], Ry[..., 2, 2] = -sy_, zero, cy_
    Rz = np.empty(shape)
    Rz[..., 0, 0], Rz[..., 0, 1], Rz[..., 0, 2] = cz_, -sz_, zero
    Rz[..., 1, 0], Rz[..., 1, 1], Rz[..., 1, 2] = sz_, cz_, zero
    Rz[..., 2, 0], Rz[..., 2, 1], Rz[..., 2, 2] = zero, zero, one
    return Rz @ Ry @ Rx


class Rig:
    def __init__(self, rest_json, yaw_deg=0.0):
        """yaw_deg: spin the rest skeleton about +Z before solving.

        The clip is shot from *behind* the player, while this rig's left/right
        bone naming is laid out for a camera in front of it. Fitting a back view
        with a front-view rig forces the solver into the depth-mirror solution -
        the body ends up facing the camera with every flexion reversed, which is
        why the character crouches and folds instead of running. Yawing the rig
        180 deg puts it in the player's frame, so the 2D landmarks (and with them
        the knee/elbow bends) resolve on the anatomically correct side. Flexion
        and lateral channels change sign under a 180 deg yaw, so their rotation
        recipes are flipped to match (see `chan_flip` for undoing this later).
        """
        rest = json.loads(open(rest_json).read()) if isinstance(rest_json, str) else rest_json
        bones = rest['bones']
        self.names = [b['name'] for b in bones]
        self.index = {n: i for i, n in enumerate(self.names)}
        nb = len(bones)
        self.parent = np.array([-1 if b['parent'] is None else self.index[b['parent']] for b in bones])
        self.head0 = np.array([b['head'] for b in bones], dtype=np.float64)
        self.tail0 = np.array([b['tail'] for b in bones], dtype=np.float64)
        self.yaw_deg = float(yaw_deg)
        th = np.radians(self.yaw_deg)
        c, s_ = np.cos(th), np.sin(th)
        Rz = np.array([[c, -s_, 0.0], [s_, c, 0.0], [0.0, 0.0, 1.0]])
        self.head0 = self.head0 @ Rz.T
        self.tail0 = self.tail0 @ Rz.T
        # under Rz(180) a rotation about x (or y) must flip sign, z is unchanged
        self._flip_xy = abs(abs(self.yaw_deg) - 180.0) < 1e-9
        self.length = np.array([b['length'] for b in bones], dtype=np.float64)
        order, seen = [], set()

        def visit(i):
            if i in seen:
                return
            if self.parent[i] >= 0:
                visit(self.parent[i])
            seen.add(i)
            order.append(i)
        for i in range(nb):
            visit(i)
        self.order = order
        # per-bone rotation recipe: (start index, side, [(sign_x, sign_y, sign_z, prio)])
        self.rot_recipe = {}
        for name in LAYOUT:
            base = name.split('.')[0]
            a, _ = PIDX[name]
            side = 1.0 if name.endswith('.L') else (-1.0 if name.endswith('.R') else 0.0)
            terms = []
            for kind, l_, h_ in SPEC[base]:
                if kind in ('flex', 'flexp', 'flexn'):
                    terms.append(('x', -1.0 if kind == 'flexn' else 1.0))
                elif kind == 'abd':
                    terms.append(('y', -side))
                elif kind == 'lateral':
                    terms.append(('y', 1.0))
                else:  # twist / yaw_z
                    terms.append(('z', 1.0))
            if self._flip_xy:
                terms = [(ax, (-sg if ax in ('x', 'y') else sg)) for (ax, sg) in terms]
            self.rot_recipe[self.index[name]] = (a, terms)
        # rest offsets (for the batched FK)
        self.off = np.zeros((nb, 3))
        for i in range(nb):
            p = self.parent[i]
            self.off[i] = self.head0[i] - (self.head0[p] if p >= 0 else 0.0)
        self.hip_mid0 = (self.head0[self.index['thigh.L']] + self.head0[self.index['thigh.R']]) / 2
        # per-channel sign that maps a pose solved in this (possibly yawed) frame
        # back to the un-yawed rig that bake_pose.py drives in Blender
        axis_of = np.full(NPOSE, 'z', dtype='<U1')
        for i, (a, terms) in self.rot_recipe.items():
            for k, (ax, _sg) in enumerate(terms):
                axis_of[a + k] = ax
        self.chan_axis = axis_of
        self.chan_flip = np.where(axis_of != 'z', -1.0, 1.0)

    # ---------------------------------------------------------------- batched FK
    def fk_batch(self, pose):
        """pose: (nt, NPOSE) -> Q (nt, nb, 3, 3), H (nt, nb, 3)."""
        pose = np.atleast_2d(np.asarray(pose, dtype=np.float64))
        nt = pose.shape[0]
        nb = len(self.names)
        Q = np.zeros((nt, nb, 3, 3))
        H = np.zeros((nt, nb, 3))
        for i in self.order:
            p = self.parent[i]
            R = None
            rec = self.rot_recipe.get(i)
            if rec is not None:
                a, terms = rec
                fx = np.zeros(nt)
                fy = np.zeros(nt)
                fz = np.zeros(nt)
                for k, (axis, sgn) in enumerate(terms):
                    if axis == 'x':
                        fx += sgn * pose[:, a + k]
                    elif axis == 'y':
                        fy += sgn * pose[:, a + k]
                    else:
                        fz += sgn * pose[:, a + k]
                R = rot_xyz(fx, fy, fz)
            if p < 0:
                H[:, i] = self.head0[i]
                Q[:, i] = np.eye(3) if R is None else R
            else:
                H[:, i] = H[:, p] + Q[:, p] @ self.off[i]
                Q[:, i] = Q[:, p] if R is None else Q[:, p] @ R
        return Q, H

    def fk(self, params):
        Q, H = self.fk_batch(np.asarray(params)[None])
        return Q[0], H[0]


def landmark_spec(rig):
    """(mediapipe_index, bone_name, rest_point, weight)."""
    def h(n): return rig.head0[rig.index[n]]
    def t(n): return rig.tail0[rig.index[n]]
    spec = [
        # the nose/eye/ear landmarks are guesses when the player's back is to the
        # camera, and a noisy nose is exactly what tips the head backwards
        (0, 'head', np.array([0.0, -0.115, 1.500]), 0.20),
        (7, 'head', np.array([0.075, -0.020, 1.545]), 0.12),
        (8, 'head', np.array([-0.075, -0.020, 1.545]), 0.12),
        (11, 'upper_arm.L', h('upper_arm.L'), 1.00),
        (12, 'upper_arm.R', h('upper_arm.R'), 1.00),
        # elbows/wrists seen from behind are frequently occluded by the torso; at 0.85
        # the solver happily splayed the arms to satisfy them. The shoulder still
        # carries the arm, the rest is left to the joint limits.
        (13, 'forearm.L', h('forearm.L'), 0.55),
        (14, 'forearm.R', h('forearm.R'), 0.55),
        (15, 'hand.L', h('hand.L'), 0.30),
        (16, 'hand.R', h('hand.R'), 0.30),
        (19, 'hand.L', t('hand.L'), 0.15),
        (20, 'hand.R', t('hand.R'), 0.15),
        (23, 'thigh.L', h('thigh.L'), 1.00),
        (24, 'thigh.R', h('thigh.R'), 1.00),
        (25, 'shin.L', h('shin.L'), 1.00),
        (26, 'shin.R', h('shin.R'), 1.00),
        # the ankles are noisy, but they are also the *only* evidence that a foot
        # is off the ground: down-weighting them (tried, 0.55) flattened every leg
        # lift and the character ended up shuffling along the grass. Kept at full
        # weight; the skating is handled afterwards by smoothing the root instead.
        (27, 'foot.L', h('foot.L'), 1.00),
        (28, 'foot.R', h('foot.R'), 1.00),
        (29, 'foot.L', h('foot.L') + np.array([0.0, 0.075, -0.045]), 0.40),
        (30, 'foot.R', h('foot.R') + np.array([0.0, 0.075, -0.045]), 0.40),
        (31, 'toe.L', t('toe.L'), 0.70),
        (32, 'toe.R', t('toe.R'), 0.70),
    ]
    return [(mi, rig.index[bn], p, w) for mi, bn, p, w in spec]


def fk_landmarks_batch(rig, pose, lm_spec):
    Q, H = rig.fk_batch(pose)
    nt = pose.shape[0] if hasattr(pose, 'shape') and pose.ndim == 2 else 1
    out = np.empty((nt, len(lm_spec), 3))
    for k, (mi, bi, p0, w) in enumerate(lm_spec):
        out[:, k] = H[:, bi] + Q[:, bi] @ (p0 - rig.head0[bi])
    return out, Q, H


# sole sample points: (bone, point in armature rest space)
def sole_spec(rig):
    i = rig.index
    fh = rig.head0[i['foot.L']]
    tt = rig.tail0[i['toe.L']]
    return [('foot.L', fh + np.array([0.0, 0.080, -0.082])),
            ('foot.L', fh + np.array([0.0, -0.060, -0.072])),
            ('toe.L', tt + np.array([0.0, 0.0, -0.006])),
            ('foot.R', fh * np.array([-1, 1, 1]) + np.array([0.0, 0.080, -0.082])),
            ('foot.R', fh * np.array([-1, 1, 1]) + np.array([0.0, -0.060, -0.072])),
            ('toe.R', tt * np.array([-1, 1, 1]) + np.array([0.0, 0.0, -0.006]))]


def sole_batch(rig, Q, H, spec=None):
    """(nt, 6, 3) sole points."""
    if spec is None:
        spec = sole_spec(rig)
    nt = Q.shape[0]
    out = np.zeros((nt, 6, 3))
    for j, (bn, p0) in enumerate(spec):
        bi = rig.index[bn]
        out[:, j] = H[:, bi] + Q[:, bi] @ (p0 - rig.head0[bi])
    return out
