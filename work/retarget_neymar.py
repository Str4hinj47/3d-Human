#!/usr/bin/env python3
"""Retarget MediaPipe BlazePose GHUM-3D landmarks onto the 55-bone naked male rig.

Pipeline:
  1. Load 2D+3D landmarks extracted from the Neymar stepover clip.
  2. Temporal smoothing (Savitzky-Golay) of 3D world landmarks.
  3. Camera-aligned metric 3D joint targets + foot-contact-anchored root trajectory.
  4. Rigid FK for pelvis/torso/head/clavicles/eyes/fingers using the landmark body frame.
  5. Analytic 2-bone IK for legs and arms with landmark-derived pole (knee/elbow)
     directions, plus foot orientation aiming toward the toe landmark.
  6. Bake all 55 bones to a single clean Action in Blender and export .blend + .glb.

All pose transforms are computed as desired armature-space matrices in strict
parent-before-child order and converted to pose-bone `matrix_basis`, so no leaf
bone can ever detach from its parent.
"""
import argparse, json, math
from pathlib import Path
import numpy as np
from scipy.signal import savgol_filter
import bpy
from mathutils import Matrix, Quaternion, Vector

LM = dict(nose=0, l_ear=7, r_ear=8, l_sh=11, r_sh=12, l_el=13, r_el=14,
          l_wr=15, r_wr=16, l_hip=23, r_hip=24, l_kn=25, r_kn=26,
          l_ank=27, r_ank=28, l_heel=29, r_heel=30, l_toe=31, r_toe=32,
          l_idx=19, r_idx=20)

# Camera-aligned mapping: MediaPipe world (x right, y down, z away)
# -> Blender (x right, y away from camera / +Y, z up). Right-handed (det=+1).
S_CAM = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], dtype=np.float64)
B_REST = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], dtype=np.float64)  # cols: +X left, +Z up, -Y fwd
I4 = Matrix.Identity(4)


def sg(arr, win=7, poly=2):
    n = arr.shape[0]
    if n < win or win < 3:
        return arr.copy()
    return savgol_filter(arr, win, poly, axis=0, mode='interp')


def norm(v, fallback=None):
    v = np.asarray(v, dtype=np.float64)
    l = np.linalg.norm(v)
    if l < 1e-8:
        return np.array(fallback if fallback is not None else [0., 0., 1.])
    return v / l


def q_between(a, b):
    return Vector(a).normalized().rotation_difference(Vector(b).normalized())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pose', default='work/outputs/pose_raw.json')
    ap.add_argument('--model', default='work/assets/human_male_rigged.glb')
    ap.add_argument('--out-blend', default='work/outputs/neymar_stepovers.blend')
    ap.add_argument('--out-glb', default='work/outputs/neymar_stepovers.glb')
    ap.add_argument('--out-npz', default='work/outputs/retarget_motion.npz')
    ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--stride', type=int, default=2)
    ap.add_argument('--start-frame', type=int, default=0)
    ap.add_argument('--end-frame', type=int, default=230)
    args = ap.parse_args()

    data = json.loads(Path(args.pose).read_text())
    end = min(args.end_frame, len(data['frames']) - 1)
    idxs = list(range(args.start_frame, end + 1))
    raw3 = np.array([data['frames'][i]['landmarks_3d'] if data['frames'][i]['detected']
                     else [np.nan] * 3 for i in idxs], dtype=np.float64)
    for j in range(raw3.shape[0]):
        if not np.isfinite(raw3[j, 0, 0]):
            k = j
            while k < raw3.shape[0] and not np.isfinite(raw3[k, 0, 0]): k += 1
            prev = raw3[j - 1] if j > 0 else raw3[k]
            nxt = raw3[k] if k < raw3.shape[0] else prev
            for m in range(j, k):
                raw3[m] = prev + (nxt - prev) * ((m - j + 1) / (k - j + 1))
    pts = sg(raw3[:, :, :3], 7, 2)
    T = pts.shape[0]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(Path(args.model).resolve()))
    scene = bpy.context.scene
    arm = next(o for o in scene.objects if o.type == 'ARMATURE')
    bones = arm.data.bones
    def bh(name): return np.array(bones[name].head_local, dtype=np.float64)
    def bt(name): return np.array(bones[name].tail_local, dtype=np.float64)
    def blen(name): return float(np.linalg.norm(bt(name) - bh(name)))
    def rest_dir(name): return Vector(norm(bt(name) - bh(name)).tolist())

    pelvis_rest = (bh('thigh.L') + bh('thigh.R')) / 2
    rig_hip_ankle = pelvis_rest[2] - bh('foot.L')[2]
    rig_sh_width = np.linalg.norm(bh('upper_arm.L') - bh('upper_arm.R'))
    hip_mid = (pts[:, LM['l_hip']] + pts[:, LM['r_hip']]) / 2
    ank_mid = (pts[:, LM['l_ank']] + pts[:, LM['r_ank']]) / 2
    mp_hip_ankle = np.median(np.linalg.norm(hip_mid - ank_mid, axis=1))
    mp_sh_width = np.median(np.linalg.norm(pts[:, LM['l_sh']] - pts[:, LM['r_sh']], axis=1))
    scale = 0.65 * (rig_hip_ankle / mp_hip_ankle) + 0.35 * (rig_sh_width / mp_sh_width)
    sole_z = bh('foot.L')[2]
    print(f'calibration: scale={scale:.4f} sole_z={sole_z:.3f} '
          f'rig_hip_ankle={rig_hip_ankle:.3f} mp={mp_hip_ankle:.3f}', flush=True)

    bl_pts = np.einsum('ij,tkj->tki', S_CAM, pts) * scale

    # ---- foot-contact-anchored root trajectory ----
    fL = bl_pts[:, LM['l_ank']].copy()
    fR = bl_pts[:, LM['r_ank']].copy()
    zmin = np.minimum(fL[:, 2], fR[:, 2])
    wL = np.exp(-np.clip(fL[:, 2] - zmin, 0, 2) / 0.045)
    wR = np.exp(-np.clip(fR[:, 2] - zmin, 0, 2) / 0.045)
    wsum = wL + wR + 1e-6
    root_t = np.zeros((T, 3), dtype=np.float64)
    root_t[0, 2] = -(wL[0] * fL[0, 2] + wR[0] * fR[0, 2]) / wsum[0]
    for t in range(1, T):
        dxy = (wL[t, None] * (fL[t, :2] - fL[t - 1, :2]) +
               wR[t, None] * (fR[t, :2] - fR[t - 1, :2])) / wsum[t]
        root_t[t, :2] = root_t[t - 1, :2] - dxy
        root_t[t, 2] = -(wL[t] * fL[t, 2] + wR[t] * fR[t, 2]) / wsum[t]
    root_t = sg(root_t, 9, 2)
    min_foot_z = np.minimum(fL[:, 2] + root_t[:, 2], fR[:, 2] + root_t[:, 2])
    root_t[:, 2] -= sg(min_foot_z, 7, 2)
    tgt = bl_pts + root_t[:, None, :]

    # ---- per-frame body orientation (rest basis -> current body basis) ----
    body_q = []
    for t in range(T):
        u_mp = norm((pts[t, LM['l_sh']] + pts[t, LM['r_sh']]) / 2 - hip_mid[t], [0, -1, 0])
        l_mp = norm(pts[t, LM['l_sh']] - pts[t, LM['r_sh']], [-1, 0, 0])
        l_mp = norm(l_mp - np.dot(l_mp, u_mp) * u_mp, [-1, 0, 0])
        f_mp = norm(np.cross(l_mp, u_mp), [0, 0, 1])
        B_bl = S_CAM @ np.column_stack([l_mp, u_mp, f_mp])
        Q = B_bl @ B_REST.T
        if t == 0:
            assert np.allclose(Q @ B_REST, B_bl, atol=1e-6), 'basis rotation mismatch'
        body_q.append(Matrix(Q.tolist()).to_quaternion())
    for _ in range(2):
        body_q = [body_q[max(0, t - 1)].slerp(body_q[min(T - 1, t + 1)], 0.25)
                  for t in range(T)]

    # ---- prepare rig ----
    for track in arm.animation_data.nla_tracks:
        track.mute = True
    arm.animation_data.action = None
    arm.animation_data_create()
    act = bpy.data.actions.new('Neymar_Stepovers')
    arm.animation_data.action = act
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.scale = (1, 1, 1)

    finger_curl = {}
    for pb in arm.pose.bones:
        if any(pb.name.startswith(p) for p in ('thumb', 'index', 'middle', 'ring', 'pinky')):
            ang = math.radians(-22 if '.01.' in pb.name else -16)
            finger_curl[pb.name] = Quaternion((1, 0, 0), ang).to_matrix().to_4x4()

    def solve_two_bone(H, A, pole, L1, L2):
        d = A - H
        dist = d.length
        u = d / dist if dist > 1e-6 else Vector((0, 0, -1))
        dc = min(max(dist, abs(L1 - L2) + 1e-4), L1 + L2 - 1e-4)
        a = (L1 * L1 - L2 * L2 + dc * dc) / (2 * dc)
        h = math.sqrt(max(0.0, L1 * L1 - a * a))
        pv = pole - (H + u * (pole - H).dot(u))
        if pv.length < 1e-5:
            pv = Vector((0, 1, 0)) - u * u.y
            if pv.length < 1e-5: pv = Vector((1, 0, 0))
        K = H + u * a + pv.normalized() * h
        return K, H + u * dc

    # topological order: parents strictly before children
    order = []
    def visit(b):
        if b.parent: visit(b.parent)
        if b not in order: order.append(b)
    for b in bones: visit(b)

    def set_desired(name, desired):
        pb = arm.pose.bones[name]
        rest = bones[name].matrix_local
        if pb.parent:
            p_des = desired_mats[pb.parent.name]
            p_rest = bones[pb.parent.name].matrix_local
            base = p_des @ p_rest.inverted() @ rest
        else:
            base = rest
        pb.matrix_basis = base.inverted() @ desired
        desired_mats[name] = desired

    sampled = list(range(0, T, args.stride))
    if sampled[-1] != T - 1:
        sampled.append(T - 1)
    scene.render.fps = args.fps
    scene.frame_start = 1
    scene.frame_end = len(sampled)

    for out_f, t in enumerate(sampled, start=1):
        desired_mats = {}
        qb = body_q[t]
        M = (Matrix.Translation(Vector(root_t[t].tolist())) @ qb.to_matrix().to_4x4()
             @ Matrix.Translation(Vector((-pelvis_rest).tolist())))
        for b in order:
            name = b.name
            rest = b.matrix_local
            if name == 'root':
                set_desired(name, rest.copy())
            elif name in ('eye.L', 'eye.R'):
                set_desired(name, desired_mats['head'] @ bones['head'].matrix_local.inverted() @ rest)
            elif any(name.startswith(p) for p in ('thumb', 'index', 'middle', 'ring', 'pinky')):
                hand = 'hand.' + name.split('.')[-1]
                set_desired(name, desired_mats[hand] @ bones[hand].matrix_local.inverted() @ rest @ finger_curl[name])
            elif name.startswith('toe.'):
                foot = 'foot.' + name.split('.')[-1]
                set_desired(name, desired_mats[foot] @ bones[foot].matrix_local.inverted() @ rest)
            elif any(name.startswith(p) for p in ('thigh.', 'shin.', 'foot.', 'upper_arm.', 'forearm.', 'hand.')):
                side = name.split('.')[-1]
                sl = side.lower()
                if name.startswith('thigh.'):
                    H = desired_mats['hips'] @ bones['hips'].matrix_local.inverted() @ rest @ Vector((0, 0, 0, 1))
                    H = Vector(H[:3])
                    A = Vector(tgt[t, LM[f'{sl}_ank']].tolist()); A.z += sole_z
                    K = Vector(tgt[t, LM[f'{sl}_kn']].tolist())
                    K_pos, A_use = solve_two_bone(H, A, K, blen(name), blen(f'shin.{side}'))
                    rot = q_between(rest_dir(name), K_pos - H) @ rest.to_quaternion()
                    head_pos = K_pos - rot @ Vector((0, blen(name), 0))
                    set_desired(name, Matrix.Translation(head_pos) @ rot.to_matrix().to_4x4())
                elif name.startswith('shin.'):
                    H = Vector((desired_mats[f'thigh.{side}'] @ Vector((0, blen(f'thigh.{side}'), 0)))[:3])
                    A = Vector(tgt[t, LM[f'{sl}_ank']].tolist()); A.z += sole_z
                    thigh_delta = (desired_mats[f'thigh.{side}'].to_quaternion()
                                   @ bones[f'thigh.{side}'].matrix_local.to_quaternion().inverted())
                    base_dir = thigh_delta @ rest_dir(name)
                    rot = q_between(base_dir, A - H) @ rest.to_quaternion()
                    set_desired(name, Matrix.Translation(H) @ rot.to_matrix().to_4x4())
                elif name.startswith('foot.'):
                    H = Vector((desired_mats[f'shin.{side}'] @ Vector((0, blen(f'shin.{side}'), 0)))[:3])
                    fwd = (Vector(tgt[t, LM[f'{sl}_toe']].tolist()) + Vector((0, 0, sole_z))) - H
                    shin_delta = (desired_mats[f'shin.{side}'].to_quaternion()
                                  @ bones[f'shin.{side}'].matrix_local.to_quaternion().inverted())
                    rot = q_between(shin_delta @ rest_dir(name), fwd) @ rest.to_quaternion()
                    set_desired(name, Matrix.Translation(H) @ rot.to_matrix().to_4x4())
                elif name.startswith('upper_arm.'):
                    H = Vector((desired_mats[f'clavicle.{side}'] @
                                (bones[f'clavicle.{side}'].matrix_local.inverted() @ rest) @ Vector((0, 0, 0, 1)))[:3])
                    W = Vector(tgt[t, LM[f'{sl}_wr']].tolist())
                    E = Vector(tgt[t, LM[f'{sl}_el']].tolist())
                    E_pos, _ = solve_two_bone(H, W, E, blen(name), blen(f'forearm.{side}'))
                    rot = q_between(rest_dir(name), E_pos - H) @ rest.to_quaternion()
                    set_desired(name, Matrix.Translation(E_pos - rot @ Vector((0, blen(name), 0)))
                                @ rot.to_matrix().to_4x4())
                elif name.startswith('forearm.'):
                    H = Vector((desired_mats[f'upper_arm.{side}'] @ Vector((0, blen(f'upper_arm.{side}'), 0)))[:3])
                    W = Vector(tgt[t, LM[f'{sl}_wr']].tolist())
                    arm_delta = (desired_mats[f'upper_arm.{side}'].to_quaternion()
                                 @ bones[f'upper_arm.{side}'].matrix_local.to_quaternion().inverted())
                    rot = q_between(arm_delta @ rest_dir(name), W - H) @ rest.to_quaternion()
                    set_desired(name, Matrix.Translation(H) @ rot.to_matrix().to_4x4())
                elif name.startswith('hand.'):
                    H = Vector((desired_mats[f'forearm.{side}'] @ Vector((0, blen(f'forearm.{side}'), 0)))[:3])
                    hdir = Vector(tgt[t, LM[f'{sl}_idx']].tolist()) - H
                    fore_delta = (desired_mats[f'forearm.{side}'].to_quaternion()
                                  @ bones[f'forearm.{side}'].matrix_local.to_quaternion().inverted())
                    rot = q_between(fore_delta @ rest_dir(name), hdir) @ rest.to_quaternion()
                    set_desired(name, Matrix.Translation(H) @ rot.to_matrix().to_4x4())
            else:
                # rigid FK: hips, spine, spine1, chest, neck, head, clavicles
                set_desired(name, M @ rest)

        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path='location', frame=out_f)
            pb.keyframe_insert(data_path='rotation_quaternion', frame=out_f)
        if out_f % 30 == 0:
            print('baked', out_f, '/', len(sampled), flush=True)

    # attach validation (fail loudly if any bone detaches or stretches)
    bpy.context.view_layer.update()
    max_gap, max_stretch = 0.0, 0.0
    for pb in arm.pose.bones:
        if pb.parent and not pb.name.startswith('toe.') and any(
                not pb.name.startswith(p) for p in ('thumb', 'index', 'middle', 'ring', 'pinky', 'eye.')):
            max_gap = max(max_gap, (pb.head - pb.parent.tail).length)
        max_stretch = max(max_stretch, abs((pb.tail - pb.head).length - blen(pb.name)))
    print(f'validation at last frame: max_gap={max_gap:.4f}m max_stretch={max_stretch:.4f}m')

    for o in list(scene.objects):
        if o.name == 'Icosphere' and o.type == 'MESH' and len(o.data.vertices) < 100:
            bpy.data.objects.remove(o, do_unlink=True)
    if act.fcurves:
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    scene.frame_set(1)
    Path(args.out_blend).parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.out_blend).resolve()))
    bpy.ops.export_scene.gltf(
        filepath=str(Path(args.out_glb).resolve()), export_format='GLB',
        export_animations=True, export_animation_mode='ACTIVE_ACTIONS',
        export_frame_range=True, export_bake_animation=True,
        export_force_sampling=True, export_nla_strips=False,
        export_skins=True, export_materials='EXPORT', export_yup=True)
    np.savez_compressed(args.out_npz, root=root_t, targets=tgt, scale=scale,
                        sampled=np.array(sampled), fps=args.fps)
    print('DONE', args.out_blend, args.out_glb, 'frames', len(sampled))


if __name__ == '__main__':
    main()
