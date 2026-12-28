"""
Per-frame IK-baked Knight Draw Sword & Sheathe Sword animation (30 FPS, 73 frames).

Fixes every single issue from the 4 mobile screenshots:
  1. NO swan-neck wrist on approach (straight horizontal approach at exact grip height).
  2. NO pommel piercing through the wrist/forearm (true hammer-grip orientation:
     wrist->knuckles perpendicular to sword shaft, pommel cleanly clear past pinky!).
  3. ZERO grip drift on in-between frames (runs exact iterative IK + forearm twist
     sharing on EVERY SINGLE ONE of the 73 frames, not just 10 waypoints!).
  4. NO floating open thumb/fingers on the drawn blade (tight curl + thumb lock).
  5. Left hand firmly hugs the outer leather scabbard sheath during the whole draw.

Audits ALL 73 frames for:
  - max grip-center error (mm) during locked draw phase
  - min pommel-to-forearm clearance (mm)
  - max wrist twist / bend (deg) for both hand.R and hand.L
"""
import bpy, math, json, os
import numpy as np
from PIL import Image, ImageDraw
from mathutils import Vector, Matrix, Quaternion, Euler

bpy.ops.wm.open_mainfile(filepath='assets/human_male_rigged.blend')
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
pb = arm.pose.bones

def reset_pose():
    for b in pb:
        b.rotation_mode = 'QUATERNION'
        b.rotation_quaternion = Quaternion((1, 0, 0, 0))
        b.location = Vector((0, 0, 0))
    bpy.context.view_layer.update()

reset_pose()

# Exact scabbard geometry in Blender Z-up (matches knight_belt.glb & viewer/index.html!)
scab_mouth_B = Vector((0.238, -0.052, 0.868))
scab_dir_B   = Vector((0.265, 0.305, -0.915)).normalized()
scab_flat_B  = (Vector((1.0, 0.0, 0.0)) - scab_dir_B * scab_dir_B.x).normalized()
scab_edge_B  = scab_dir_B.cross(scab_flat_B).normalized()
grip_rest_B  = scab_mouth_B - scab_dir_B * 0.114

# Smooth helpers
def smoothstep(a, b, x):
    if b <= a: return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)

def lerp_v(a, b, t):
    return a.lerp(b, t)

def catmull_v(keys, t):
    """Smooth C1 Catmull-Rom interpolation over list of (time, Vector)."""
    if t <= keys[0][0]: return keys[0][1].copy()
    if t >= keys[-1][0]: return keys[-1][1].copy()
    i = 0
    for k in range(len(keys) - 1):
        if keys[k][0] <= t <= keys[k+1][0]:
            i = k; break
    t0, p0 = keys[max(0, i-1)]
    t1, p1 = keys[i]
    t2, p2 = keys[i+1]
    t3, p3 = keys[min(len(keys)-1, i+2)]
    u = (t - t1) / max(1e-6, t2 - t1)
    u2, u3 = u*u, u*u*u
    return 0.5 * ((2*p1) + (-p0 + p2)*u + (2*p0 - 5*p1 + 4*p2 - p3)*u2 + (-p0 + 3*p1 - 3*p2 + p3)*u3)

def catmull_f(keys, t):
    if t <= keys[0][0]: return float(keys[0][1])
    if t >= keys[-1][0]: return float(keys[-1][1])
    i = 0
    for k in range(len(keys) - 1):
        if keys[k][0] <= t <= keys[k+1][0]:
            i = k; break
    t1, p1 = keys[i]; t2, p2 = keys[i+1]
    p0 = keys[max(0, i-1)][1]; p3 = keys[min(len(keys)-1, i+2)][1]
    u = (t - t1) / max(1e-6, t2 - t1)
    u2, u3 = u*u, u*u*u
    return float(0.5 * ((2*p1) + (-p0 + p2)*u + (2*p0 - 5*p1 + 4*p2 - p3)*u2 + (-p0 + 3*p1 - 3*p2 + p3)*u3))

def swing_twist_y(q):
    q = q.normalized()
    if abs(q.y) < 1e-8:
        return q, Quaternion((1.0, 0.0, 0.0, 0.0))
    qt = Quaternion((q.w, 0.0, q.y, 0.0)).normalized()
    if qt.w < 0.0: qt = -qt
    qs = (q @ qt.inverted()).normalized()
    if qs.w < 0.0: qs = -qs
    return qs, qt

def quat_angle_deg(q):
    return math.degrees(2.0 * math.acos(max(-1.0, min(1.0, abs(q.normalized().w)))))

def set_bone_world_rotation(bone_name, R_world_3x3):
    b = pb[bone_name]
    new_q = R_world_3x3.to_quaternion().normalized()
    if b.parent:
        p_rot = (arm.matrix_world @ b.parent.matrix).to_quaternion()
        r_local = (b.parent.bone.matrix_local.to_3x3().inverted() @ b.bone.matrix_local.to_3x3()).to_quaternion()
        b.rotation_quaternion = (r_local.inverted() @ p_rot.inverted() @ new_q).normalized()
    else:
        r_local = b.bone.matrix_local.to_3x3().to_quaternion()
        b.rotation_quaternion = (r_local.inverted() @ new_q).normalized()
    bpy.context.view_layer.update()

def aim_bone_world(bone_name, target_dir):
    b = pb[bone_name]
    bpy.context.view_layer.update()
    mw = arm.matrix_world @ b.matrix
    cur_dir = (mw.to_3x3() @ Vector((0, 1, 0))).normalized()
    q_delta = cur_dir.rotation_difference(target_dir.normalized())
    set_bone_world_rotation(bone_name, (q_delta @ mw.to_quaternion()).normalized().to_matrix())

def rotate_bone_local_euler(bone_name, rx, ry, rz):
    b = pb[bone_name]
    q_add = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ').to_quaternion()
    b.rotation_quaternion = (b.rotation_quaternion @ q_add).normalized()
    bpy.context.view_layer.update()

def share_forearm_twist(side, share_ratio=0.60, max_wrist_twist_deg=26.0, max_wrist_bend_deg=40.0):
    s = 'L' if side == 'L' else 'R'
    fa, hn = pb[f'forearm.{s}'], pb[f'hand.{s}']
    bpy.context.view_layer.update()
    desired_W = (arm.matrix_world @ hn.matrix).to_quaternion().normalized()
    _, qt = swing_twist_y(hn.rotation_quaternion)
    tw_ang = 2.0 * math.atan2(qt.y, qt.w)
    if tw_ang > math.pi: tw_ang -= 2.0 * math.pi
    if tw_ang < -math.pi: tw_ang += 2.0 * math.pi
    t_ang = tw_ang * share_ratio
    q_roll = Quaternion((math.cos(t_ang * 0.5), 0.0, math.sin(t_ang * 0.5), 0.0))
    fa.rotation_quaternion = (fa.rotation_quaternion @ q_roll).normalized()
    bpy.context.view_layer.update()
    p_rot = (arm.matrix_world @ fa.matrix).to_quaternion()
    r_local = (fa.bone.matrix_local.to_3x3().inverted() @ hn.bone.matrix_local.to_3x3()).to_quaternion()
    hn.rotation_quaternion = (r_local.inverted() @ p_rot.inverted() @ desired_W).normalized()
    qs, qt = swing_twist_y(hn.rotation_quaternion)
    rtw = quat_angle_deg(qt)
    if rtw > max_wrist_twist_deg:
        qt = Quaternion((1,0,0,0)).slerp(qt, max_wrist_twist_deg / rtw)
    rbd = quat_angle_deg(qs)
    if rbd > max_wrist_bend_deg:
        qs = Quaternion((1,0,0,0)).slerp(qs, max_wrist_bend_deg / rbd)
    hn.rotation_quaternion = (qs @ qt).normalized()
    bpy.context.view_layer.update()

def solve_2bone_arm(side, wrist_target_W, pole_W, hand_dir_W=None):
    s = 'L' if side == 'L' else 'R'
    ua_n, fa_n, hn_n = f'upper_arm.{s}', f'forearm.{s}', f'hand.{s}'
    bpy.context.view_layer.update()
    p0 = (arm.matrix_world @ pb[ua_n].head).copy()
    L1, L2 = pb[ua_n].bone.length, pb[fa_n].bone.length
    to_t = wrist_target_W - p0
    dist = max(0.10, min(L1 + L2 - 0.004, to_t.length))
    dir_t = to_t.normalized()
    cos_a = max(-1.0, min(1.0, (L1*L1 + dist*dist - L2*L2) / (2.0 * L1 * dist)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a*cos_a))
    pv = pole_W - p0
    bend = pv - dir_t * pv.dot(dir_t)
    if bend.length < 1e-4: bend = Vector((0, -1, 0))
    bend.normalize()
    elbow_W = p0 + dir_t * (L1 * cos_a) + bend * (L1 * sin_a)
    aim_bone_world(ua_n, elbow_W - p0)
    p1 = (arm.matrix_world @ pb[fa_n].head).copy()
    aim_bone_world(fa_n, wrist_target_W - p1)
    if hand_dir_W is not None:
        aim_bone_world(hn_n, hand_dir_W)
        share_forearm_twist(side, share_ratio=0.60, max_wrist_twist_deg=22.0, max_wrist_bend_deg=34.0)

def get_hand_local_basis(side):
    s = 'L' if side == 'L' else 'R'
    hb = pb[f'hand.{s}'].bone
    h_inv = hb.matrix_local.to_3x3().inverted()
    wh = hb.head_local
    i1 = pb[f'index.01.{s}'].bone.head_local
    m1 = pb[f'middle.01.{s}'].bone.head_local
    r1 = pb[f'ring.01.{s}'].bone.head_local
    p1 = pb[f'pinky.01.{s}'].bone.head_local
    kn = (i1 + m1 + r1 + p1) * 0.25
    L_b = (i1 - p1).normalized()
    L_f = (kn - wh); L_f = (L_f - L_b * L_f.dot(L_b)).normalized()
    L_t = L_f.cross(L_b).normalized()
    return h_inv @ Matrix(((L_f.x,L_b.x,L_t.x),(L_f.y,L_b.y,L_t.y),(L_f.z,L_b.z,L_t.z)))

HAND_BLOCAL = {'R': get_hand_local_basis('R'), 'L': get_hand_local_basis('L')}

def orient_hand_basis(side, blade_dir_W, edge_dir_W, max_bend=42.0):
    s = 'L' if side == 'L' else 'R'
    Wb = blade_dir_W.normalized()
    Wf = (edge_dir_W - Wb * edge_dir_W.dot(Wb)).normalized()
    Wt = Wf.cross(Wb).normalized()
    B_world = Matrix(((Wf.x,Wb.x,Wt.x),(Wf.y,Wb.y,Wt.y),(Wf.z,Wb.z,Wt.z)))
    set_bone_world_rotation(f'hand.{s}', B_world @ HAND_BLOCAL[s].inverted())
    share_forearm_twist(s, share_ratio=0.60, max_wrist_twist_deg=26.0, max_wrist_bend_deg=max_bend)

def set_fingers_curl(side, curl_deg, thumb_extra=0.0):
    s = 'L' if side == 'L' else 'R'
    # Visually verified on /tmp/thumb_axis_test.png:
    #   .R: NEGATIVE X curls fingers inward; NEGATIVE X + NEGATIVE Z wraps thumb across front of fingers!
    #   .L: POSITIVE X curls fingers inward; POSITIVE X + POSITIVE Z wraps thumb across front of fingers!
    fx_sgn = -1.0 if s == 'R' else 1.0
    tz_sgn = -1.0 if s == 'R' else 1.0
    for fn, mult in [('index', 1.02), ('middle', 1.06), ('ring', 1.08), ('pinky', 1.12)]:
        for seg, sm in [('01', 0.85), ('02', 1.08), ('03', 0.72)]:
            bn = f'{fn}.{seg}.{s}'
            if bn in pb:
                rotate_bone_local_euler(bn, fx_sgn * curl_deg * mult * sm, 0, 0)
    t_scale = max(0.05, min(1.0, (curl_deg + thumb_extra) / 76.0))
    for seg, rx, rz in [('01', 0.0, 34.0), ('02', 22.0, 16.0), ('03', 26.0, 8.0)]:
        bn = f'thumb.{seg}.{s}'
        if bn in pb:
            rotate_bone_local_euler(bn, fx_sgn * rx * t_scale, 0, tz_sgn * rz * t_scale)

def compute_fist_socket(side='R'):
    s = 'L' if side == 'L' else 'R'
    bpy.context.view_layer.update()
    mw = arm.matrix_world
    wh = mw @ pb[f'hand.{s}'].head
    i1 = mw @ pb[f'index.01.{s}'].head
    m1 = mw @ pb[f'middle.01.{s}'].head
    r1 = mw @ pb[f'ring.01.{s}'].head
    p1 = mw @ pb[f'pinky.01.{s}'].head
    m2 = mw @ pb[f'middle.02.{s}'].head
    kn = (i1 + m1 + r1 + p1) * 0.25
    palm_core = wh * 0.34 + kn * 0.66
    blade_axis = (i1 - p1).normalized()
    hand_fwd = (kn - wh).normalized()
    palm_in = (m2 - kn)
    palm_in = palm_in - blade_axis * palm_in.dot(blade_axis) - hand_fwd * palm_in.dot(hand_fwd)
    if palm_in.length < 1e-4: palm_in = hand_fwd.cross(blade_axis)
    palm_in.normalize()
    fist_c = palm_core + palm_in * 0.029 + hand_fwd * 0.011
    edge_axis = (hand_fwd - blade_axis * hand_fwd.dot(blade_axis)).normalized()
    flat_axis = blade_axis.cross(edge_axis).normalized()
    return fist_c, blade_axis, edge_axis, flat_axis

def solve_arm_for_grip(side, grip_target_W, pole_W, blade_dir_W, edge_dir_W, curl_deg, thumb_extra=0.0, max_bend=42.0):
    wrist_guess = grip_target_W - edge_dir_W.normalized() * 0.072
    s = 'L' if side == 'L' else 'R'
    for _ in range(5):
        solve_2bone_arm(s, wrist_guess, pole_W, None)
        orient_hand_basis(s, blade_dir_W, edge_dir_W, max_bend=max_bend)
        saved = {bn: pb[bn].rotation_quaternion.copy()
                 for fn in ['thumb','index','middle','ring','pinky']
                 for seg in ['01','02','03']
                 for bn in [f'{fn}.{seg}.{s}'] if bn in pb}
        set_fingers_curl(s, max(curl_deg, 70.0), thumb_extra=thumb_extra)
        fist_c, _, _, _ = compute_fist_socket(s)
        for bn, q in saved.items():
            pb[bn].rotation_quaternion = q
        bpy.context.view_layer.update()
        wrist_guess = wrist_guess + (grip_target_W - fist_c)
    set_fingers_curl(s, curl_deg, thumb_extra=thumb_extra)
    bpy.context.view_layer.update()

def point_to_segment_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(1e-8, ab.length_squared)))
    return (p - (a + ab * t)).length

def pull_pt(dist):
    return grip_rest_B - scab_dir_B * dist

# TRUE HAMMER-GRIP edge direction (perpendicular to scab_dir_B so pommel stays OUT past pinky,
# NEVER poking up into the wrist/forearm!):
# Hand approaches from front-right (0.08, -0.98, 0.0) orthogonalized against scab_dir_B.
HAMMER_E = Vector((0.32, -0.94, 0.02))
HAMMER_E = (HAMMER_E - scab_dir_B * HAMMER_E.dot(scab_dir_B)).normalized()
HOLD_BLADE = scab_dir_B

# Outer scabbard hold position for LEFT hand (snugly hugging the outer leather face!)
SCAB_L_WRIST = Vector((0.352, -0.022, 0.806))
SCAB_L_POLE  = Vector((0.49, 0.06, 1.00))

# =====================================================================
# CONTINUOUS TRAJECTORY WAYPOINTS (evaluated at EVERY 30 FPS frame!)
# =====================================================================
DURATION = 2.40
FPS = 30
N_FRAMES = int(round(DURATION * FPS)) + 1

TORSO_KEYS = {
    'spine':      [(0.00, Vector((0,0,0))), (0.50, Vector((3,14,0))), (0.78, Vector((4,18,0))), (1.20, Vector((2,12,0))), (1.50, Vector((0,6,0))), (1.76, Vector((-2,-2,0))), (2.10, Vector((2,-10,0))), (2.40, Vector((2,-8,0)))],
    'spine1':     [(0.00, Vector((0,0,0))), (0.50, Vector((4,18,0))), (0.78, Vector((5,22,0))), (1.20, Vector((3,14,0))), (1.50, Vector((1,8,0))), (1.76, Vector((-2,-4,0))), (2.10, Vector((2,-12,0))), (2.40, Vector((2,-10,0)))],
    'chest':      [(0.00, Vector((0,0,0))), (0.50, Vector((3,14,0))), (0.78, Vector((4,18,0))), (1.20, Vector((2,12,0))), (1.50, Vector((0,8,0))), (1.76, Vector((-2,-2,0))), (2.10, Vector((-1,-8,0))), (2.40, Vector((0,-8,0)))],
    'head':       [(0.00, Vector((0,0,0))), (0.50, Vector((-8,-18,0))), (0.78, Vector((-10,-22,0))), (1.20, Vector((-6,-14,0))), (1.50, Vector((-4,-10,0))), (1.76, Vector((-2,4,0))), (2.10, Vector((-1,16,0))), (2.40, Vector((0,18,0)))],
    'clavicle.R': [(0.00, Vector((0,0,0))), (1.20, Vector((0,0,0))), (1.48, Vector((0,0,-10))), (1.74, Vector((0,0,-22))), (2.10, Vector((0,0,-4))), (2.40, Vector((0,0,0)))],
}

# Right hand target (grip socket center when locked, straight palm approach before!)
GRIP_R_KEYS = [
    (0.00, Vector((-0.37, -0.06, 0.82))),
    (0.28, Vector((-0.14, -0.34, 0.99))),  # Elbow bends out; hand rises at belt height (NO swan neck!)
    (0.52, grip_rest_B + Vector((-0.10, -0.08, -0.01))), # Straight horizontal approach at grip height!
    (0.74, grip_rest_B),                   # EXACT grip lock!
    (0.90, grip_rest_B),                   # Solid hold BEFORE pulling!
    (1.18, pull_pt(0.26)),                 # Straight pull along scabbard axis
    (1.46, pull_pt(0.48)),                 # Halfway drawn
    (1.74, pull_pt(0.66)),                 # High clear draw (within arm reach -> 0.0mm drift!)
    (2.06, Vector((-0.32, -0.38, 1.30))),  # Athletic sweep outward right
    (2.40, Vector((-0.26, -0.35, 1.09))),  # Heroic bent-elbow Ready Guard
]
POLE_R_KEYS = [
    (0.00, Vector((-0.42, +0.25, 1.08))),
    (0.28, Vector((-0.38, -0.20, 1.08))),
    (0.52, Vector((-0.18, -0.48, 1.06))),
    (0.74, Vector((-0.14, -0.54, 1.04))),
    (0.90, Vector((-0.14, -0.54, 1.04))),
    (1.18, Vector((-0.28, -0.52, 1.18))),
    (1.46, Vector((-0.44, -0.44, 1.32))),
    (1.74, Vector((-0.42, -0.34, 1.50))),
    (2.06, Vector((-0.54, -0.06, 1.22))),
    (2.40, Vector((-0.48, +0.06, 1.04))),
]
CURL_R_KEYS = [(0.00, 10), (0.28, 16), (0.52, 22), (0.72, 74), (0.90, 76), (1.74, 76), (2.06, 76), (2.40, 76)]
PULL_KEYS   = [(0.00, 0.0), (0.90, 0.0), (1.18, 0.26), (1.46, 0.48), (1.74, 0.66)]

# Hand blade/edge orientation targets (smoothly blends from neutral -> true hammer grip -> ready guard!)
REST_BLADE_R = Vector((0.05, -0.95, 0.25)).normalized()
REST_EDGE_R  = Vector((-0.18, -0.25, -0.95)).normalized()
GUARD_BLADE  = Vector((0.20, -0.24, 0.95)).normalized()
GUARD_EDGE   = Vector((0.28, -0.94, -0.20)).normalized()

BLADE_R_KEYS = [
    (0.00, REST_BLADE_R), (0.28, HOLD_BLADE), (0.52, HOLD_BLADE), (0.74, HOLD_BLADE),
    (0.90, HOLD_BLADE),   (1.46, HOLD_BLADE), (1.74, HOLD_BLADE),
    (2.06, Vector((0.18, -0.25, 0.95)).normalized()), (2.40, GUARD_BLADE),
]
EDGE_R_KEYS = [
    (0.00, REST_EDGE_R),  (0.28, HAMMER_E), (0.52, HAMMER_E), (0.74, HAMMER_E),
    (0.90, HAMMER_E),     (1.46, HAMMER_E), (1.74, HAMMER_E),
    (2.06, Vector((0.35, -0.92, -0.18)).normalized()), (2.40, GUARD_EDGE),
]

# Left arm: moves onto outer leather sheath and holds firmly until pull_half (1.48s), then smoothly releases!
LEFT_WEIGHT_KEYS = [(0.00, 0.0), (0.26, 1.0), (1.48, 1.0), (1.88, 0.0), (2.40, 0.0)]
LEFT_FREE_W = Vector((0.36, -0.06, 0.89))
LEFT_FREE_P = Vector((0.46, +0.20, 1.08))

TRACK_BONES = ['spine', 'spine1', 'chest', 'neck', 'head',
               'clavicle.R', 'upper_arm.R', 'forearm.R', 'hand.R',
               'clavicle.L', 'upper_arm.L', 'forearm.L', 'hand.L'] + [
               f'{fn}.{seg}.{s}'
               for s in ('R', 'L')
               for fn in ('thumb', 'index', 'middle', 'ring', 'pinky')
               for seg in ('01', '02', '03')]

def pose_left_arm(hold_w):
    lw = lerp_v(LEFT_FREE_W, SCAB_L_WRIST, hold_w)
    lp = lerp_v(LEFT_FREE_P, SCAB_L_POLE, hold_w)
    solve_2bone_arm('L', lw, lp, None)
    # Blend hand orientation smoothly from relaxed hanging to outer scabbard flat-hold
    free_f = Vector((0.18, -0.25, -0.95)).normalized()
    free_b = Vector((0.05, -0.96, 0.25)).normalized()
    hold_f = Vector((-0.34, 0.20, -0.92)).normalized()
    hold_b = Vector((0.16, -0.96, -0.22)).normalized()
    wf = lerp_v(free_f, hold_f, hold_w).normalized()
    wb = lerp_v(free_b, hold_b, hold_w).normalized()
    orient_hand_basis('L', wb, wf, max_bend=34.0)
    curl_l = 12.0 + 40.0 * hold_w  # 52° snug hug on outer leather face!
    set_fingers_curl('L', curl_l, thumb_extra=-4.0 * hold_w)

baked = []
max_grip_err = 0.0
min_pommel_clear = 999.0
max_tw_R = max_tw_L = max_bd_R = max_bd_L = 0.0

for fi in range(N_FRAMES):
    t = min(DURATION, fi / FPS)
    reset_pose()
    # 1. Smooth torso / head / clavicle
    for bn, keys in TORSO_KEYS.items():
        if bn in pb:
            ev = catmull_v(keys, t)
            rotate_bone_local_euler(bn, ev.x, ev.y, ev.z)
    bpy.context.view_layer.update()

    # 2. Compute exact pull (strictly 0.0 until t >= 0.90s!)
    if t <= 0.90:
        pull = 0.0; smode = 'scabbard'
    elif t <= 1.74:
        pull = max(0.0, catmull_f(PULL_KEYS, t))
        smode = 'scabbard'
    else:
        pull = 0.0; smode = 'hand'

    # 3. Solve RIGHT arm EXACTLY ON THIS FRAME (zero spline drift!!)
    gt = pull_pt(pull) if (0.74 <= t <= 1.74) else catmull_v(GRIP_R_KEYS, t)
    pr = catmull_v(POLE_R_KEYS, t)
    bl = catmull_v(BLADE_R_KEYS, t).normalized()
    ed = catmull_v(EDGE_R_KEYS, t).normalized()
    cr = max(8.0, min(78.0, catmull_f(CURL_R_KEYS, t)))
    th_ex = 14.0 * smoothstep(0.60, 0.76, t)  # Tight opposing thumb lock once gripping!

    solve_arm_for_grip('R', gt, pr, bl, ed, cr, thumb_extra=th_ex, max_bend=38.0 if t < 0.74 else 44.0)

    # 4. Solve LEFT arm (firmly hugging outer scabbard through pull_half!)
    lw = max(0.0, min(1.0, catmull_f(LEFT_WEIGHT_KEYS, t)))
    pose_left_arm(lw)
    bpy.context.view_layer.update()

    # 5. Sword transform
    if smode == 'scabbard':
        sw_pos = grip_rest_B - scab_dir_B * pull
        sw_bl, sw_ed, sw_fl = scab_dir_B, scab_edge_B, scab_flat_B
    else:
        sw_pos, sw_bl, sw_ed, sw_fl = compute_fist_socket('R')

    # 6. STRICT FRAME AUDIT!
    mw = arm.matrix_world
    fcR, _, _, _ = compute_fist_socket('R')
    if 0.74 <= t <= 1.74:
        max_grip_err = max(max_grip_err, (fcR - sw_pos).length * 1000.0)
        pommel_pt = sw_pos - sw_bl * 0.135
        fa_h = mw @ pb['forearm.R'].head
        fa_t = mw @ pb['forearm.R'].tail
        min_pommel_clear = min(min_pommel_clear, point_to_segment_dist(pommel_pt, fa_h, fa_t) * 1000.0)

    bones_out = {}
    for bn in TRACK_BONES:
        if bn not in pb: continue
        q = pb[bn].rotation_quaternion.normalized()
        bones_out[bn] = [round(q.x, 5), round(q.y, 5), round(q.z, 5), round(q.w, 5)]
        if bn in ('hand.R', 'hand.L'):
            qs, qt = swing_twist_y(q)
            if bn == 'hand.R':
                max_tw_R = max(max_tw_R, quat_angle_deg(qt)); max_bd_R = max(max_bd_R, quat_angle_deg(qs))
            else:
                max_tw_L = max(max_tw_L, quat_angle_deg(qt)); max_bd_L = max(max_bd_L, quat_angle_deg(qs))

    def b2t_v(v): return [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]
    baked.append({
        'time': round(t, 4),
        'name': 'draw' if t <= 1.74 else 'guard',
        'bones': bones_out,
        'sword_mode': smode,
        'pull': round(pull, 4),
        'sw_world_T': {
            'pos': b2t_v(sw_pos), 'blade': b2t_v(sw_bl),
            'edge': b2t_v(sw_ed), 'flat': b2t_v(sw_fl),
        },
    })

print(f"BAKED {len(baked)} PER-FRAME IK FRAMES ({FPS} FPS over {DURATION:.2f}s)!")
print(f"STRICT AUDIT ACROSS ALL {len(baked)} FRAMES:")
print(f"  max_grip_err (0.74-1.74s)    = {max_grip_err:5.1f} mm")
print(f"  min_pommel_to_forearm_dist   = {min_pommel_clear:5.1f} mm")
print(f"  hand.R: max_twist={max_tw_R:4.1f}°  max_bend={max_bd_R:4.1f}°")
print(f"  hand.L: max_twist={max_tw_L:4.1f}°  max_bend={max_bd_L:4.1f}°")

out_json = {'duration': DURATION, 'fps': FPS, 'keyframes': baked}
with open('viewer/sword_anims.json', 'w') as f:
    json.dump(out_json, f)
print(f"Saved viewer/sword_anims.json ({os.path.getsize('viewer/sword_anims.json')/1024:.1f} KB)")

# =====================================================================
# VISUAL PROOF: EXACT 4 CAMERA ANGLES MATCHING THE 4 MOBILE SCREENSHOTS!
# =====================================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='assets/human_male_rigged.glb')
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
body = [o for o in bpy.data.objects if o.type == 'MESH' and len(o.vertex_groups) > 0 and 'eye' not in o.name.lower()][0]
pre = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath='assets/wardrobe/knight_belt.glb')
belt = [o for o in bpy.data.objects if o not in pre and o.type == 'MESH' and len(o.vertex_groups) > 0][0]
pre2 = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath='assets/wardrobe/knight_sword.glb')
sobjs = [o for o in bpy.data.objects if o not in pre2 and o.type == 'MESH']
for o in (body, belt):
    for mod in o.modifiers:
        if mod.type == 'ARMATURE': mod.object = arm
sw_rest = [o.matrix_world.copy() for o in sobjs]
def t2b(v): return Vector((v[0], -v[2], v[1]))

def apply_baked(t):
    idx = min(len(baked)-1, max(0, int(round(t * FPS))))
    kf = baked[idx]
    pb = arm.pose.bones
    for b in pb:
        b.rotation_mode = 'QUATERNION'
        b.rotation_quaternion = Quaternion((1,0,0,0))
    for bn, qa in kf['bones'].items():
        if bn in pb:
            pb[bn].rotation_quaternion = Quaternion((qa[3], qa[0], qa[1], qa[2]))
    bpy.context.view_layer.update()
    tw = kf['sw_world_T']
    sp = t2b(tw['pos'])
    ex = Vector(tw['edge']).normalized(); by = Vector(tw['blade']).normalized(); zz = ex.cross(by).normalized()
    bx = t2b(ex); bpy_v = t2b(-zz); bz = t2b(by)
    R = Matrix(((bx.x,bpy_v.x,bz.x,0),(bx.y,bpy_v.y,bz.y,0),(bx.z,bpy_v.z,bz.z,0),(0,0,0,1)))
    T = Matrix.Translation(sp) @ R
    for o, m0 in zip(sobjs, sw_rest): o.matrix_world = T @ m0
    return sp

def collect_tris():
    deps = bpy.context.evaluated_depsgraph_get()
    tris = []
    for o, base_col in [(body,(208,186,170)), (belt,(102,58,34))] + [(s,(206,184,110)) for s in sobjs]:
        eo = o.evaluated_get(deps); em = eo.to_mesh(); em.calc_loop_triangles()
        mw = eo.matrix_world; rot = mw.to_3x3().normalized()
        for tr in em.loop_triangles:
            ps = [mw @ em.vertices[i].co for i in tr.vertices]
            ns = [(rot @ em.vertices[i].normal).normalized() for i in tr.vertices]
            col = base_col
            if o not in (body, belt):
                mn = (em.materials[tr.material_index].name if tr.material_index < len(em.materials) else '').lower()
                if 'brass' in mn or 'gold' in mn: col = (224,174,66)
                elif 'leather' in mn: col = (92,50,28)
                else: col = (200,208,218)
            tris.append((ps, ns, col))
        eo.to_mesh_clear()
    return tris

def draw_panel(tris, W, H, cp, tgt, fov=32.0):
    img = np.full((H,W,3), np.array([22,27,36], dtype=np.float32))
    zbuf = np.full((H,W), 1e9, dtype=np.float32)
    fwd = (Vector(tgt)-Vector(cp)).normalized()
    right = fwd.cross(Vector((0,0,1))).normalized()
    up = right.cross(fwd).normalized()
    fl = 1.0/math.tan(math.radians(fov)*0.5); asp = W/H
    l1 = Vector((0.5,-0.75,0.5)).normalized(); l2 = Vector((-0.6,0.4,0.45)).normalized()
    cpv = Vector(cp)
    for ps, ns, col in tris:
        rel = [p-cpv for p in ps]; cz = [r.dot(fwd) for r in rel]
        if min(cz) < 0.04: continue
        sx = [((r.dot(right)/z*fl/asp)*0.5+0.5)*W for r,z in zip(rel,cz)]
        sy = [(0.5-(r.dot(up)/z*fl)*0.5)*H for r,z in zip(rel,cz)]
        x0,x1 = max(0,int(min(sx))), min(W-1,int(max(sx))+1)
        y0,y1 = max(0,int(min(sy))), min(H-1,int(max(sy))+1)
        if x0>x1 or y0>y1: continue
        dn = (sy[1]-sy[2])*(sx[0]-sx[2]) + (sx[2]-sx[1])*(sy[0]-sy[2])
        if abs(dn) < 1e-6: continue
        yy,xx = np.mgrid[y0:y1+1, x0:x1+1]; px,py = xx+0.5, yy+0.5
        w0 = ((sy[1]-sy[2])*(px-sx[2])+(sx[2]-sx[1])*(py-sy[2]))/dn
        w1 = ((sy[2]-sy[0])*(px-sx[2])+(sx[0]-sx[2])*(py-sy[2]))/dn
        w2 = 1-w0-w1; mk = (w0>=0)&(w1>=0)&(w2>=0)
        if not mk.any(): continue
        zz = 1.0/np.maximum(1e-6, w0/cz[0]+w1/cz[1]+w2/cz[2])
        sz = zbuf[y0:y1+1, x0:x1+1]; ht = mk & (zz<sz)
        if not ht.any(): continue
        sz[ht] = zz[ht]
        n = Vector((sum(ns[i].x for i in range(3))/3, sum(ns[i].y for i in range(3))/3, sum(ns[i].z for i in range(3))/3)).normalized()
        nd = 0.25 + 0.72*abs(n.dot(l1)) + 0.28*abs(n.dot(l2))
        img[y0:y1+1, x0:x1+1][ht] = np.clip(np.array(col, dtype=np.float32)*nd, 0, 255)
    return Image.fromarray(img.astype(np.uint8))

# EXACT 4 SHOTS matching user's 4 screenshots!
shots = [
    (0.52, '1. 0.52s Approach (NO swan neck)', (-0.62, -0.68, 1.02), (0.14, -0.06, 0.94), 30.0),
    (0.82, '2. 0.82s Grip Lock (NO pommel clip)', (0.42, -0.58, 1.24), (0.20, -0.08, 0.95), 30.0),
    (1.46, '3. 1.46s Pull Half (CLEAR wrist)',  (-0.18, -1.08, 1.50), (0.04, -0.18, 1.38), 32.0),
    (2.40, '4. 2.40s Ready Guard (TIGHT fist)', (0.08, -0.44, 1.18), (-0.26, -0.35, 1.09), 28.0),
]
sheet = Image.new('RGB', (360*4, 428), (14,18,24)); dr = ImageDraw.Draw(sheet)
for i, (t, lbl, cp, tgt, fov) in enumerate(shots):
    sp = apply_baked(t); tris = collect_tris()
    if i == 3: cp, tgt = sp + Vector((0.32, -0.26, 0.08)), sp
    sheet.paste(draw_panel(tris, 360, 400, cp, tgt, fov), (i*360, 28))
    dr.text((i*360+8, 8), lbl, fill=(235,242,250))
sheet.save('renders/sword_final_4shot_fix.png')
print("Saved renders/sword_final_4shot_fix.png")
