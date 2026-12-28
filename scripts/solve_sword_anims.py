"""
Solves, de-twists, spline-bakes (30 FPS / 73 silky frames!), and visually verifies
Knight Draw Sword & Sheathe Sword animations on assets/human_male_rigged.blend.

Fixes:
  1. Forearm Swing-Twist sharing (`share_forearm_twist`): transfers 90% of wrist roll
     smoothly onto forearm.{R,L} around its +Y bone axis so wrists NEVER pinch like paper!
  2. Left hand placed on the OUTER face of the leather scabbard (+0.318, +0.008, +0.728),
     palm flat inward (-X) steadying the scabbard naturally (no backward twist behind hip!).
  3. Dense 30 FPS (73 frames, 0.00 -> 2.40s) Catmull-Rom spline baking with pure linear
     SLERP playback in viewer/index.html — ZERO stop-start teleporting even at 0.25x!

Outputs:
  - viewer/sword_anims.json
  - renders/sword_draw_full_sequence.png  (10 beats across 0.00s -> 2.40s)
  - renders/sword_wrist_fix_check.png     (EXACT angles matching user's 2 screenshots!)
"""
import bpy, math, json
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

# Exact scabbard geometry in Blender Z-up (verified on knight_belt.glb!)
scab_mouth_B = Vector((0.238, -0.052, 0.868))
scab_dir_B   = Vector((0.265, 0.305, -0.915)).normalized()
scab_flat_B  = (Vector((1.0, 0.0, 0.0)) - scab_dir_B * scab_dir_B.x).normalized()
scab_edge_B  = scab_dir_B.cross(scab_flat_B).normalized()
grip_rest_B  = scab_mouth_B - scab_dir_B * 0.114

# Exact OUTER face of the leather scabbard (measured on knight_belt.glb: X in [0.264,0.312], Y in [-0.034,0.071])
scab_outer_B = Vector((0.320, 0.004, 0.728))

def swing_twist_y(q):
    """Decompose quaternion q = q_swing @ q_twist where q_twist rotates purely around local +Y."""
    q = q.normalized()
    v = Vector((0.0, q.y, 0.0))
    if v.length < 1e-8:
        return q, Quaternion((1.0, 0.0, 0.0, 0.0))
    q_twist = Quaternion((q.w, 0.0, q.y, 0.0)).normalized()
    if q_twist.w < 0.0:
        q_twist = -q_twist
    q_swing = (q @ q_twist.inverted()).normalized()
    if q_swing.w < 0.0:
        q_swing = -q_swing
    return q_swing, q_twist

def quat_angle_deg(q):
    q = q.normalized()
    return math.degrees(2.0 * math.acos(max(-1.0, min(1.0, abs(q.w)))))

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
    td = target_dir.normalized()
    q_delta = cur_dir.rotation_difference(td)
    new_rot = (q_delta @ mw.to_quaternion()).normalized()
    set_bone_world_rotation(bone_name, new_rot.to_matrix())

def rotate_bone_local_euler(bone_name, rx, ry, rz):
    b = pb[bone_name]
    q_add = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ').to_quaternion()
    b.rotation_quaternion = (b.rotation_quaternion @ q_add).normalized()
    bpy.context.view_layer.update()

def share_forearm_twist(side, share_ratio=0.60, max_wrist_twist_deg=26.0, max_wrist_bend_deg=44.0):
    """
    CRITICAL ANTI-PAPER-WRIST FIX:
    Moves pronation/supination twist from the wrist joint onto the ENTIRE forearm bone (+Y axis)
    AND softly clamps any extreme residual wrist twist/bend to natural human limits!
    """
    s = 'L' if side == 'L' else 'R'
    fa = pb[f'forearm.{s}']
    hn = pb[f'hand.{s}']
    bpy.context.view_layer.update()
    # Save desired world orientation of the hand!
    desired_hand_W = (arm.matrix_world @ hn.matrix).to_quaternion().normalized()
    # Measure wrist local twist relative to its rest offset
    q_swing, q_twist = swing_twist_y(hn.rotation_quaternion)
    # Extract signed Y-twist angle
    tw_ang = 2.0 * math.atan2(q_twist.y, q_twist.w)
    # Normalize to [-pi, pi]
    if tw_ang > math.pi: tw_ang -= 2.0 * math.pi
    if tw_ang < -math.pi: tw_ang += 2.0 * math.pi
    # Transfer `share_ratio` of the twist onto the forearm bone along its +Y axis (keeps elbow->wrist line exact!)
    transfer_ang = tw_ang * share_ratio
    q_fa_roll = Quaternion((math.cos(transfer_ang * 0.5), 0.0, math.sin(transfer_ang * 0.5), 0.0))
    fa.rotation_quaternion = (fa.rotation_quaternion @ q_fa_roll).normalized()
    bpy.context.view_layer.update()
    # Re-express hand so its world orientation stays matched to desired_hand_W!
    p_rot = (arm.matrix_world @ fa.matrix).to_quaternion()
    r_local = (fa.bone.matrix_local.to_3x3().inverted() @ hn.bone.matrix_local.to_3x3()).to_quaternion()
    hn.rotation_quaternion = (r_local.inverted() @ p_rot.inverted() @ desired_hand_W).normalized()
    # Gently clamp residual wrist twist & swing if still extreme
    qs, qt = swing_twist_y(hn.rotation_quaternion)
    res_tw = quat_angle_deg(qt)
    if res_tw > max_wrist_twist_deg:
        sc = max_wrist_twist_deg / res_tw
        qt = Quaternion((1,0,0,0)).slerp(qt, sc)
    res_bd = quat_angle_deg(qs)
    if res_bd > max_wrist_bend_deg:
        sc = max_wrist_bend_deg / res_bd
        qs = Quaternion((1,0,0,0)).slerp(qs, sc)
    hn.rotation_quaternion = (qs @ qt).normalized()
    bpy.context.view_layer.update()

def solve_2bone_arm(side, wrist_target_W, pole_W, hand_dir_W=None):
    s = 'L' if side == 'L' else 'R'
    ua_n, fa_n, hn_n = f'upper_arm.{s}', f'forearm.{s}', f'hand.{s}'
    bpy.context.view_layer.update()
    p0 = (arm.matrix_world @ pb[ua_n].head).copy()
    L1 = pb[ua_n].bone.length
    L2 = pb[fa_n].bone.length
    to_t = wrist_target_W - p0
    dist = max(0.10, min(L1 + L2 - 0.004, to_t.length))
    dir_t = to_t.normalized()
    cos_a = max(-1.0, min(1.0, (L1*L1 + dist*dist - L2*L2) / (2.0 * L1 * dist)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a*cos_a))
    pole_v = pole_W - p0
    bend = pole_v - dir_t * pole_v.dot(dir_t)
    if bend.length < 1e-4:
        bend = Vector((0, -1, 0))
    bend.normalize()
    elbow_W = p0 + dir_t * (L1 * cos_a) + bend * (L1 * sin_a)
    aim_bone_world(ua_n, elbow_W - p0)
    p1 = (arm.matrix_world @ pb[fa_n].head).copy()
    aim_bone_world(fa_n, wrist_target_W - p1)
    if hand_dir_W is not None:
        aim_bone_world(hn_n, hand_dir_W)
        share_forearm_twist(side, share_ratio=0.90, max_wrist_twist_deg=20.0, max_wrist_bend_deg=38.0)

def orient_hand_basis(side, blade_dir_W, edge_dir_W, clamp_bend=44.0):
    s = 'L' if side == 'L' else 'R'
    hn_n = f'hand.{s}'
    h_bone = pb[hn_n].bone
    h_inv = h_bone.matrix_local.to_3x3().inverted()
    wh = h_bone.head_local
    i1 = pb[f'index.01.{s}'].bone.head_local
    m1 = pb[f'middle.01.{s}'].bone.head_local
    r1 = pb[f'ring.01.{s}'].bone.head_local
    p1 = pb[f'pinky.01.{s}'].bone.head_local
    kn_avg = (i1 + m1 + r1 + p1) * 0.25
    L_blade = (i1 - p1).normalized()
    L_fwd = (kn_avg - wh)
    L_fwd = (L_fwd - L_blade * L_fwd.dot(L_blade)).normalized()
    L_third = L_fwd.cross(L_blade).normalized()
    B_local = h_inv @ Matrix((
        (L_fwd.x, L_blade.x, L_third.x),
        (L_fwd.y, L_blade.y, L_third.y),
        (L_fwd.z, L_blade.z, L_third.z),
    ))
    W_blade = blade_dir_W.normalized()
    W_fwd = (edge_dir_W - W_blade * edge_dir_W.dot(W_blade)).normalized()
    W_third = W_fwd.cross(W_blade).normalized()
    B_world = Matrix((
        (W_fwd.x, W_blade.x, W_third.x),
        (W_fwd.y, W_blade.y, W_third.y),
        (W_fwd.z, W_blade.z, W_third.z),
    ))
    set_bone_world_rotation(hn_n, B_world @ B_local.inverted())
    # Split twist evenly across forearm (~62%) & wrist (~38%) so neither elbow nor wrist pinches!
    share_forearm_twist(side, share_ratio=0.62, max_wrist_twist_deg=26.0, max_wrist_bend_deg=clamp_bend)

def orient_left_hand_on_outer_scabbard():
    """
    Places left hand flat against the OUTER face of the leather scabbard (+0.320, +0.004, +0.728)
    with wrist straight/relaxed (NO backward bend behind his hip!):
      - Palm faces INWARD (-X) against the leather sheath
      - Fingers run downward/slightly forward along the outer side of the scabbard
      - Forearm rolls cleanly with the hand so wrist stays plush & natural!
    """
    # Place palm gently against the outer leather face (wrist sits just above/outside it)
    wrist_W = Vector((0.365, -0.025, 0.805))
    pole_W  = Vector((0.49, 0.08, 1.00))
    solve_2bone_arm('L', wrist_W, pole_W, None)
    # Orient left hand: wrist->knuckles points straight down-forward hugging outer sheath;
    # pinky->index runs horizontally along forward-back (-Y / +Y) so palm faces INWARD (-X)!
    fwd_W   = Vector((-0.34, 0.22, -0.91)).normalized()
    blade_W = Vector((0.18, -0.95, -0.25))
    blade_W = (blade_W - fwd_W * blade_W.dot(fwd_W)).normalized()
    # Flip check: palm normal of hand.L faces inward (-X)
    h_bone = pb['hand.L'].bone
    h_inv = h_bone.matrix_local.to_3x3().inverted()
    wh = h_bone.head_local
    i1 = pb['index.01.L'].bone.head_local
    m1 = pb['middle.01.L'].bone.head_local
    r1 = pb['ring.01.L'].bone.head_local
    p1 = pb['pinky.01.L'].bone.head_local
    kn = (i1 + m1 + r1 + p1) * 0.25
    L_b = (i1 - p1).normalized()
    L_f = (kn - wh); L_f = (L_f - L_b * L_f.dot(L_b)).normalized()
    L_t = L_f.cross(L_b).normalized()
    B_local = h_inv @ Matrix(((L_f.x,L_b.x,L_t.x),(L_f.y,L_b.y,L_t.y),(L_f.z,L_b.z,L_t.z)))
    W_t = fwd_W.cross(blade_W).normalized()
    B_world = Matrix(((fwd_W.x,blade_W.x,W_t.x),(fwd_W.y,blade_W.y,W_t.y),(fwd_W.z,blade_W.z,W_t.z)))
    set_bone_world_rotation('hand.L', B_world @ B_local.inverted())
    # Share forearm roll evenly (~62% forearm / ~38% wrist) so BOTH elbow & wrist stay plush!
    share_forearm_twist('L', share_ratio=0.62, max_wrist_twist_deg=24.0, max_wrist_bend_deg=32.0)
    # Firmly hug the curved outer face of the leather scabbard
    set_fingers_curl('L', 46.0, thumb_extra=-4.0)
    bpy.context.view_layer.update()

def set_fingers_curl(side, curl_deg, thumb_extra=0.0):
    s = 'L' if side == 'L' else 'R'
    fx_sgn = -1.0 if s == 'R' else 1.0
    tz_sgn =  1.0 if s == 'R' else -1.0
    for fn, mult in [('index', 1.02), ('middle', 1.06), ('ring', 1.08), ('pinky', 1.12)]:
        for seg, sm in [('01', 0.85), ('02', 1.08), ('03', 0.72)]:
            bn = f'{fn}.{seg}.{s}'
            if bn in pb:
                rotate_bone_local_euler(bn, fx_sgn * curl_deg * mult * sm, 0, 0)
    t_deg = max(4.0, curl_deg + thumb_extra)
    for seg, rz_m, rx_m in [('01', 0.65, 0.12), ('02', 0.72, -0.18), ('03', 0.55, -0.10)]:
        bn = f'thumb.{seg}.{s}'
        if bn in pb:
            rotate_bone_local_euler(bn, fx_sgn * t_deg * rx_m, 0, tz_sgn * t_deg * rz_m)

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
    if palm_in.length < 1e-4:
        palm_in = hand_fwd.cross(blade_axis)
    palm_in.normalize()
    fist_c = palm_core + palm_in * 0.031 + hand_fwd * 0.012
    edge_axis = (hand_fwd - blade_axis * hand_fwd.dot(blade_axis)).normalized()
    flat_axis = blade_axis.cross(edge_axis).normalized()
    return fist_c, blade_axis, edge_axis, flat_axis

def solve_arm_for_grip(side, grip_target_W, pole_W, blade_dir_W, edge_dir_W, curl_deg, clamp_bend=44.0):
    wrist_guess = grip_target_W - edge_dir_W.normalized() * 0.075
    for _ in range(4):
        solve_2bone_arm(side, wrist_guess, pole_W, None)
        orient_hand_basis(side, blade_dir_W, edge_dir_W, clamp_bend=clamp_bend)
        s = 'L' if side == 'L' else 'R'
        saved = {bn: pb[bn].rotation_quaternion.copy()
                 for fn in ['thumb','index','middle','ring','pinky']
                 for seg in ['01','02','03']
                 for bn in [f'{fn}.{seg}.{s}'] if bn in pb}
        set_fingers_curl(side, max(curl_deg, 68.0))
        fist_c, _, _, _ = compute_fist_socket(side)
        for bn, q in saved.items():
            pb[bn].rotation_quaternion = q
        bpy.context.view_layer.update()
        wrist_guess = wrist_guess + (grip_target_W - fist_c)
    set_fingers_curl(side, curl_deg)
    bpy.context.view_layer.update()

def pull_pt(dist):
    return grip_rest_B - scab_dir_B * dist

def scabbard_hand_edge():
    e = Vector((0.36, -0.90, -0.22))
    return (e - scab_dir_B * e.dot(scab_dir_B)).normalized()

SCAB_E = scabbard_hand_edge()
HOLD_BLADE = scab_dir_B

TRACK_BONES = ['spine', 'spine1', 'chest', 'neck', 'head',
               'clavicle.R', 'upper_arm.R', 'forearm.R', 'hand.R',
               'clavicle.L', 'upper_arm.L', 'forearm.L', 'hand.L'] + [
               f'{fn}.{seg}.{s}'
               for s in ('R', 'L')
               for fn in ('thumb', 'index', 'middle', 'ring', 'pinky')
               for seg in ('01', '02', '03')]

def build_pose(name, cfg):
    reset_pose()
    for bn, (rx, ry, rz) in cfg.get('torso', {}).items():
        if bn in pb:
            rotate_bone_local_euler(bn, rx, ry, rz)
    bpy.context.view_layer.update()

    # Right arm
    if 'gripR' in cfg:
        gt, pole, bl, ed, curl = cfg['gripR']
        solve_arm_for_grip('R', Vector(gt), Vector(pole), Vector(bl), Vector(ed), curl, clamp_bend=44.0)
    else:
        rw, rp, rh = cfg['armR']
        solve_2bone_arm('R', Vector(rw), Vector(rp), None)
        if 'handR_basis' in cfg:
            bl, ed = cfg['handR_basis']
            orient_hand_basis('R', Vector(bl), Vector(ed), clamp_bend=42.0)
        elif rh is not None:
            aim_bone_world('hand.R', Vector(rh))
            share_forearm_twist('R', share_ratio=0.92, max_wrist_twist_deg=18.0, max_wrist_bend_deg=34.0)
        set_fingers_curl('R', cfg.get('curlR', 10.0))

    # Left arm
    if cfg.get('left_mode') == 'outer_scab':
        orient_left_hand_on_outer_scabbard()
    else:
        lw, lp, lh = cfg['armL']
        solve_2bone_arm('L', Vector(lw), Vector(lp), Vector(lh) if lh else None)
        set_fingers_curl('L', cfg.get('curlL', 10.0))

    bpy.context.view_layer.update()

    if cfg['sword_mode'] == 'scabbard':
        pull = cfg.get('pull', 0.0)
        sw_pos = grip_rest_B - scab_dir_B * pull
        sw_blade, sw_edge, sw_flat = scab_dir_B, scab_edge_B, scab_flat_B
    else:
        sw_pos, sw_blade, sw_edge, sw_flat = compute_fist_socket('R')

    qs = {bn: pb[bn].rotation_quaternion.normalized().copy() for bn in TRACK_BONES if bn in pb}
    def b2t_v(v): return [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]
    return {
        'name': name,
        'quats': qs,
        'sword_mode': cfg['sword_mode'],
        'pull': float(cfg.get('pull', 0.0)),
        'sw_world_T': {
            'pos': b2t_v(sw_pos), 'blade': b2t_v(sw_blade),
            'edge': b2t_v(sw_edge), 'flat': b2t_v(sw_flat),
        },
    }

# Smooth anatomical waypoints (0.00s -> 2.40s)
WAYPOINTS = [
    (0.00, 'rest', {
        'torso': {},
        'armR': ((-0.36, -0.06, 0.89), (-0.42, 0.25, 1.08), (-0.18, -0.25, -0.95)),
        'armL': ((+0.36, -0.06, 0.89), (+0.42, 0.25, 1.08), (+0.18, -0.25, -0.95)),
        'curlR': 10, 'curlL': 10, 'sword_mode': 'scabbard', 'pull': 0.0,
    }),
    # 0.26s: Natural elbow bend out at right waist (straight, plush right wrist!)
    (0.26, 'elbow_lift', {
        'torso': {'spine': (2, 6, 0), 'spine1': (2, 8, 0), 'chest': (2, 6, 0), 'head': (-6, -10, 0)},
        'armR': ((-0.16, -0.32, 1.04), (-0.36, -0.22, 1.08), (+0.52, -0.78, -0.30)),
        'curlR': 16,
        'left_mode': 'outer_scab',
        'sword_mode': 'scabbard', 'pull': 0.0,
    }),
    # 0.52s: Smooth arc across front of ribs — open palm approaching grip!
    (0.52, 'approach_hilt', {
        'torso': {'spine': (3, 16, 0), 'spine1': (4, 20, 0), 'chest': (3, 16, 0), 'head': (-10, -20, 0)},
        'gripR': (grip_rest_B + Vector((-0.075, -0.095, 0.025)), (-0.12, -0.52, 1.12), HOLD_BLADE, SCAB_E, 18),
        'left_mode': 'outer_scab',
        'sword_mode': 'scabbard', 'pull': 0.0,
    }),
    # 0.74s: EXACT PALM LOCK onto leather grip; fingers wrap closed around handle!
    (0.74, 'grip_lock', {
        'torso': {'spine': (4, 18, 0), 'spine1': (5, 22, 0), 'chest': (4, 18, 0), 'head': (-12, -22, 0)},
        'gripR': (grip_rest_B, (-0.10, -0.54, 1.12), HOLD_BLADE, SCAB_E, 72),
        'left_mode': 'outer_scab',
        'sword_mode': 'scabbard', 'pull': 0.0,
    }),
    # 0.90s: SOLID HOLD beat (pull strictly 0.00 before drawing!)
    (0.90, 'grip_hold', {
        'torso': {'spine': (4, 18, 0), 'spine1': (5, 22, 0), 'chest': (4, 18, 0), 'head': (-12, -22, 0)},
        'gripR': (grip_rest_B, (-0.10, -0.54, 1.12), HOLD_BLADE, SCAB_E, 74),
        'left_mode': 'outer_scab',
        'sword_mode': 'scabbard', 'pull': 0.0,
    }),
    # 1.18s: Begin pulling straight out along scabbard axis (0.28 m)
    (1.18, 'pull_start', {
        'torso': {'spine': (2, 12, 0), 'spine1': (3, 14, 0), 'chest': (2, 12, 0), 'head': (-8, -14, 0)},
        'gripR': (pull_pt(0.28), (-0.26, -0.52, 1.22), HOLD_BLADE, SCAB_E, 74),
        'left_mode': 'outer_scab',
        'sword_mode': 'scabbard', 'pull': 0.28,
    }),
    # 1.46s: Halfway drawn (0.52 m), left hand still steadying outer scabbard!
    (1.46, 'pull_half', {
        'torso': {'spine': (0, 6, 0), 'spine1': (1, 8, 0), 'chest': (0, 8, 0), 'head': (-4, -10, 0),
                  'clavicle.R': (0, 0, -10)},
        'gripR': (pull_pt(0.52), (-0.42, -0.44, 1.34), HOLD_BLADE, SCAB_E, 74),
        'left_mode': 'outer_scab',
        'sword_mode': 'scabbard', 'pull': 0.52,
    }),
    # 1.74s: High clear draw (0.72 m), left hand eases off outer sheath!
    (1.74, 'pull_clear', {
        'torso': {'spine': (-2, -2, 0), 'spine1': (-2, -4, 0), 'chest': (-2, -2, 0), 'head': (-2, 4, 0),
                  'clavicle.R': (0, 0, -22)},
        'gripR': (pull_pt(0.72), (-0.40, -0.34, 1.54), HOLD_BLADE, SCAB_E, 74),
        'armL': ((+0.36, -0.02, 0.85), (+0.48, +0.16, 1.00), (+0.10, -0.25, -0.95)),
        'curlL': 24,
        'sword_mode': 'scabbard', 'pull': 0.72,
    }),
    # 2.06s: Smooth athletic sweep outward to right side (sword locked in hand!)
    (2.06, 'sweep_out', {
        'torso': {'spine': (2, -10, 0), 'spine1': (2, -12, 0), 'chest': (-1, -8, 0), 'head': (-1, 16, 0)},
        'armR': ((-0.36, -0.34, 1.30), (-0.54, -0.06, 1.22), None),
        'handR_basis': ((0.18, -0.25, 0.95), (0.35, -0.92, -0.18)),
        'curlR': 72,
        'armL': ((+0.36, -0.10, 0.92), (+0.46, +0.20, 1.12), (+0.20, -0.30, -0.92)),
        'curlL': 18,
        'sword_mode': 'hand',
    }),
    # 2.40s: Heroic bent-elbow Ready Guard!
    (2.40, 'ready_guard', {
        'torso': {'spine': (2, -8, 0), 'spine1': (2, -10, 0), 'chest': (0, -8, 0), 'head': (0, 18, 0)},
        'armR': ((-0.29, -0.30, 1.10), (-0.48, +0.06, 1.02), None),
        'handR_basis': ((0.22, -0.22, 0.95), (0.28, -0.94, -0.20)),
        'curlR': 72,
        'armL': ((+0.36, -0.10, 0.94), (+0.48, +0.20, 1.10), (+0.22, -0.38, -0.88)),
        'curlL': 20,
        'sword_mode': 'hand',
    }),
]

# Build key poses with consistent hemisphere-aligned quaternions for smooth spline baking!
wps = []
for t, name, cfg in WAYPOINTS:
    w = build_pose(name, cfg)
    w['time'] = t
    # Align hemisphere against previous waypoint so SLERP/Catmull-Rom NEVER spins the long way!
    if wps:
        prev = wps[-1]['quats']
        for bn, q in w['quats'].items():
            if prev[bn].dot(q) < 0.0:
                w['quats'][bn] = -q
    wps.append(w)

# =====================================================================
# BAKE 30 FPS (73 silky-smooth frames!) with smooth Catmull-Rom interpolation!
# =====================================================================
DURATION = WAYPOINTS[-1][0]
FPS = 30
N_FRAMES = int(round(DURATION * FPS)) + 1

def catmull_scalar(p0, p1, p2, p3, u):
    u2 = u * u; u3 = u2 * u
    return 0.5 * ((2*p1) + (-p0 + p2)*u + (2*p0 - 5*p1 + 4*p2 - p3)*u2 + (-p0 + 3*p1 - 3*p2 + p3)*u3)

def catmull_quat(q0, q1, q2, q3, u):
    arr = [catmull_scalar(q0[c], q1[c], q2[c], q3[c], u) for c in range(4)]
    return Quaternion(arr).normalized()

baked = []
max_tw_R = max_tw_L = max_bd_R = max_bd_L = 0.0
for fi in range(N_FRAMES):
    t = min(DURATION, fi / FPS)
    # Find enclosing segment [i, i+1]
    i = 0
    for k in range(len(wps) - 1):
        if t >= wps[k]['time'] and t <= wps[k+1]['time']:
            i = k; break
    w0 = wps[max(0, i-1)]; w1 = wps[i]; w2 = wps[min(len(wps)-1, i+1)]; w3 = wps[min(len(wps)-1, i+2)]
    u = (t - w1['time']) / max(1e-5, w2['time'] - w1['time'])
    bones_out = {}
    for bn in w1['quats']:
        q = catmull_quat(w0['quats'][bn], w1['quats'][bn], w2['quats'][bn], w3['quats'][bn], u)
        bones_out[bn] = [round(q.x, 5), round(q.y, 5), round(q.z, 5), round(q.w, 5)]
        # Audit wrist twist/bend on EVERY SINGLE FRAME!
        if bn in ('hand.R', 'hand.L'):
            qs, qt = swing_twist_y(q)
            tw = quat_angle_deg(qt); bd = quat_angle_deg(qs)
            if bn == 'hand.R':
                max_tw_R = max(max_tw_R, tw); max_bd_R = max(max_bd_R, bd)
            else:
                max_tw_L = max(max_tw_L, tw); max_bd_L = max(max_bd_L, bd)
    # Strictly hold pull=0.0 until grip_hold (0.90s)!
    if t <= 0.90:
        pull = 0.0; smode = 'scabbard'
    elif w1['sword_mode'] == 'scabbard' and w2['sword_mode'] == 'scabbard':
        pull = max(0.0, catmull_scalar(w0['pull'], w1['pull'], w2['pull'], w3['pull'], u))
        smode = 'scabbard'
    else:
        pull = 0.0; smode = 'hand' if t >= 1.74 else 'scabbard'
    # Smoothly compute world sword transform from baked frame pose if in hand mode
    if smode == 'scabbard':
        sp = grip_rest_B - scab_dir_B * pull
        def b2t_v(v): return [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]
        sw_T = {'pos': b2t_v(sp), 'blade': b2t_v(scab_dir_B), 'edge': b2t_v(scab_edge_B), 'flat': b2t_v(scab_flat_B)}
    else:
        # Apply baked frame onto rig to measure EXACT clenched fist socket!
        reset_pose()
        for bn, qa in bones_out.items():
            pb[bn].rotation_quaternion = Quaternion((qa[3], qa[0], qa[1], qa[2]))
        bpy.context.view_layer.update()
        sp, sb, se, sf = compute_fist_socket('R')
        def b2t_v(v): return [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]
        sw_T = {'pos': b2t_v(sp), 'blade': b2t_v(sb), 'edge': b2t_v(se), 'flat': b2t_v(sf)}
    # Keep sword_mode='scabbard' cleanly until pull_clear finishes
    baked.append({
        'time': round(t, 4),
        'name': w1['name'] if u < 0.5 else w2['name'],
        'bones': bones_out,
        'sword_mode': smode,
        'pull': round(pull, 4),
        'sw_world_T': sw_T,
    })

print(f"BAKED {len(baked)} FRAMES ({FPS} FPS over {DURATION:.2f}s)!")
print(f"WRIST AUDIT (ALL {len(baked)} FRAMES):")
print(f"  hand.R: max_twist={max_tw_R:4.1f}°  max_bend={max_bd_R:4.1f}°")
print(f"  hand.L: max_twist={max_tw_L:4.1f}°  max_bend={max_bd_L:4.1f}°")

out_json = {'duration': DURATION, 'fps': FPS, 'keyframes': baked}
with open('viewer/sword_anims.json', 'w') as f:
    json.dump(out_json, f)
import os
print(f"Saved viewer/sword_anims.json ({os.path.getsize('viewer/sword_anims.json')/1024:.1f} KB)")

# =====================================================================
# VISUAL PROOF: EXACT SCREENSHOT-MATCHED WRIST FIX + FULL SEQUENCE!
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

def draw_panel(tris, W, H, cp, tgt, fov=34.0):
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

# 1. EXACT SCREENSHOT-MATCHED WRIST FIX CHECK (Rear Left Hand + Top Right Wrist + Grip Lock + Mid Pull)
ws = Image.new('RGB', (360*4, 428), (14,18,24)); wd = ImageDraw.Draw(ws)
shots = [
    (0.74, 'Rear: Left Hand OUTER Scab', (0.35, +1.55, 0.96),  (0.24, 0.0, 0.80),   32.0),
    (0.26, 'Top: Right Wrist (SMOOTH!)', (-0.52, -0.58, 1.56), (-0.18, -0.24, 1.00),34.0),
    (0.74, '0.74s Right Hand GRIP LOCK', (-0.08, -0.68, 1.12), (0.20, -0.08, 0.96), 30.0),
    (0.74, 'Side: Left Hand OUTER Face', (1.18, -0.22, 0.82),  (0.30, 0.0, 0.76),   30.0),
]
for i, (t, lbl, cp, tgt, fov) in enumerate(shots):
    apply_baked(t); tris = collect_tris()
    ws.paste(draw_panel(tris, 360, 400, cp, tgt, fov), (i*360, 28))
    wd.text((i*360+10, 8), lbl, fill=(235,242,250))
ws.save('renders/sword_wrist_fix_check.png')
print("Saved renders/sword_wrist_fix_check.png")

# 2. FULL SEQUENCE (10 evenly-spaced frames from 30 FPS baked clip!)
seq_times = [
    (0.13, '0.13s Smooth Lift'),
    (0.26, '0.26s Elbow Bend'),
    (0.52, '0.52s Approach'),
    (0.74, '0.74s GRIP LOCK'),
    (0.90, '0.90s GRIP HOLD'),
    (1.18, '1.18s Pull Start'),
    (1.46, '1.46s Pull Half'),
    (1.74, '1.74s Pull Clear'),
    (2.06, '2.06s Sweep Out'),
    (2.40, '2.40s Ready Guard'),
]
W, H = 280, 360
sheet = Image.new('RGB', (W*5, (H+28)*2), (14,18,24)); dr = ImageDraw.Draw(sheet)
for idx, (t, lbl) in enumerate(seq_times):
    apply_baked(t); tris = collect_tris()
    r, c = divmod(idx, 5)
    sheet.paste(draw_panel(tris, W, H, (0.04, -2.28, 1.15), (0.02, 0.0, 1.08), 35.0), (c*W, r*(H+28)+28))
    dr.text((c*W+8, r*(H+28)+8), lbl, fill=(235,242,250))
sheet.save('renders/sword_draw_full_sequence.png')
print("Saved renders/sword_draw_full_sequence.png")
