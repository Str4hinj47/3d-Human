#!/usr/bin/env python3
"""Bake the solved joint angles onto the naked rig in Blender and export .blend/.glb.

The solver (solve_pose.py) produces anatomically constrained joint angles whose
bone lengths are exactly the rig's rest lengths. This script only turns them into
keyframes:

  * every bone is placed from its parent (parent-before-child), so nothing can
    detach, stretch or squash the body,
  * the whole rig gets a 180 deg yaw so the "front" camera looks at the player's
    back, matching the broadcast view of the source clip,
  * the root follows the solved ground/contact trajectory and is then re-grounded
    against the *deformed mesh* so no frame floats or sinks,
  * fingers get a light relaxed curl, eyes stay locked to the head.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rig_fk import Rig, PIDX, NPOSE  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--npz', default='work/outputs/pose_solved.npz')
    ap.add_argument('--rig', default='work/outputs/rig_rest.json')
    ap.add_argument('--model', default='work/assets/human_male_rigged.glb')
    ap.add_argument('--out-blend', default='work/outputs/neymar_stepovers.blend')
    ap.add_argument('--out-glb', default='work/outputs/neymar_stepovers.glb')
    ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--yaw', type=float, default=180.0)
    ap.add_argument('--ball', default='work/outputs/ball_path.json')
    ap.add_argument('--no-pitch', action='store_true')
    args = ap.parse_args()

    sol = np.load(args.npz)
    feat = sol['feat']
    zoff = sol['root_z_off']
    T = int(feat.shape[0])
    rig = Rig(args.rig)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(Path(args.model).resolve()))
    scene = bpy.context.scene
    arm = next(o for o in scene.objects if o.type == 'ARMATURE')
    bones = arm.data.bones
    if arm.animation_data:
        for tr in arm.animation_data.nla_tracks:
            tr.mute = True
        arm.animation_data.action = None
    arm.animation_data_create()

    order = []
    def visit(b):
        if b.parent:
            visit(b.parent)
        if b not in order:
            order.append(b)
    for b in bones:
        visit(b)

    _c, _s = np.cos(np.radians(args.yaw)), np.sin(np.radians(args.yaw))
    Gm = np.array([[_c, -_s, 0.0], [_s, _c, 0.0], [0.0, 0.0, 1.0]])

    finger_curl = {}
    for pb in arm.pose.bones:
        nm = pb.name
        if any(nm.startswith(p) for p in ('thumb', 'index', 'middle', 'ring', 'pinky')):
            ang = np.radians(-24 if '.01.' in nm else -18)
            finger_curl[nm] = Quaternion((1, 0, 0), ang).to_matrix().to_4x4()

    Qall, Hall = rig.fk_batch(feat[:, 2:])
    tx = feat[:, 0]
    tz = feat[:, 1] + zoff

    def set_desired(name, desired, desired_mats):
        pb = arm.pose.bones[name]
        rest = bones[name].matrix_local
        if pb.parent:
            base = (desired_mats[pb.parent.name]
                    @ bones[pb.parent.name].matrix_local.inverted() @ rest)
        else:
            base = rest
        pb.matrix_basis = base.inverted() @ desired
        desired_mats[name] = desired

    def bake(z_extra):
        if arm.animation_data.action:
            arm.animation_data.action = None
        for a in list(bpy.data.actions):        # keep a single clean action name
            if a.name.startswith('Neymar_Stepovers'):
                bpy.data.actions.remove(a)
        for pb in arm.pose.bones:
            pb.rotation_mode = 'QUATERNION'
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.scale = (1, 1, 1)
        act = bpy.data.actions.new('Neymar_Stepovers')
        arm.animation_data.action = act
        for t in range(T):
            desired_mats = {}
            for b in order:
                name = b.name
                i = rig.index[name]
                rest = bones[name].matrix_local
                rest_rot = np.array([list(r) for r in rest.to_3x3()], dtype=np.float64)
                head = np.asarray(Hall[t, i], dtype=np.float64).ravel() \
                    + np.array([float(tx[t]), 0.0, float(tz[t] + z_extra[t])])
                rot = Gm @ Qall[t, i] @ rest_rot
                desired = Matrix.Translation(Vector((Gm @ head).tolist())) \
                    @ Matrix(rot.tolist()).to_4x4()
                if name in finger_curl:
                    hand = 'hand.' + name.split('.')[-1]
                    set_desired(name, desired_mats[hand] @ bones[hand].matrix_local.inverted()
                                @ rest @ finger_curl[name], desired_mats)
                else:
                    set_desired(name, desired, desired_mats)
            f = t + 1
            for pb in arm.pose.bones:
                pb.keyframe_insert(data_path='location', frame=f)
                pb.keyframe_insert(data_path='rotation_quaternion', frame=f)
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
        scene.frame_set(1)
        bpy.context.view_layer.update()
        return act

    scene.render.fps = args.fps
    scene.frame_start = 1
    scene.frame_end = T

    def mesh_low_z():
        dg = bpy.context.evaluated_depsgraph_get()
        out = np.zeros(T)
        for t in range(T):
            scene.frame_set(t + 1)
            bpy.context.view_layer.update()
            lo = 1e9
            for o in scene.objects:
                if o.type == 'MESH' and o.name != 'Icosphere':
                    ev = o.evaluated_get(dg)
                    me = ev.to_mesh()
                    mw = o.matrix_world
                    for v in me.vertices:
                        z = (mw @ v.co).z
                        if z < lo:
                            lo = z
                    ev.to_mesh_clear()
            out[t] = lo
        return out

    act = bake(np.zeros(T))
    low = mesh_low_z()
    print('mesh ground pass 1: lowest z %.3f .. %.3f m' % (low.min(), low.max()))
    # re-ground against the real deformed mesh (no foot-proxy approximations)
    from scipy.signal import savgol_filter
    w = 5 if T > 8 else 3
    z_extra = -savgol_filter(low, w, 2, mode='interp')
    act = bake(z_extra)
    low2 = mesh_low_z()
    print('mesh ground pass 2: lowest z %.3f .. %.3f m' % (low2.min(), low2.max()))

    # ---- validation: bone lengths + attachment
    max_gap = max_stretch = 0.0
    for f in (1, T // 2, T):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        for pb in arm.pose.bones:
            if pb.parent and not pb.name.startswith('toe.'):
                max_gap = max(max_gap, (pb.head - pb.parent.tail).length)
            max_stretch = max(max_stretch, abs((pb.tail - pb.head).length - pb.bone.length))
    print(f'validation: max_gap={max_gap:.4f} m (rig has designed gaps) '
          f'max_stretch={max_stretch:.5f} m')
    hips = []
    for t in range(0, T, 4):
        scene.frame_set(t + 1)
        bpy.context.view_layer.update()
        hips.append((arm.matrix_world @ arm.pose.bones['hips'].head).z)
    print('hips z: %.3f .. %.3f m' % (min(hips), max(hips)))

    for o in list(scene.objects):
        if o.name == 'Icosphere' and o.type == 'MESH' and len(o.data.vertices) < 100:
            bpy.data.objects.remove(o, do_unlink=True)

    # ---------------------------------------------------------------- pitch
    def mat_principled(name, rgb, rough=0.9, metal=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*rgb, 1.0)
        b.inputs['Roughness'].default_value = rough
        b.inputs['Metallic'].default_value = metal
        return m

    if not args.no_pitch:
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, -0.002))
        pitch = bpy.context.active_object
        pitch.name = 'Pitch'
        pitch.scale = (150.0, 150.0, 1.0)
        grass = mat_principled('Grass', (0.055, 0.20, 0.045), 0.95)
        # mown stripes, in shader space so they survive a tighter camera
        nt = grass.node_tree
        bsdf = nt.nodes['Principled BSDF']
        wave = nt.nodes.new('ShaderNodeTexWave')
        wave.inputs['Scale'].default_value = 0.30
        wave.inputs['Distortion'].default_value = 0.0
        wave.bands_direction = 'Y'
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = (0.045, 0.165, 0.038, 1.0)
        ramp.color_ramp.elements[1].color = (0.070, 0.245, 0.055, 1.0)
        nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        pitch.data.materials.append(grass)
        # white markings: a touchline and a goal line, so scale and contact read
        line_mat = mat_principled('PitchLine', (0.86, 0.87, 0.85), 0.85)
        for i, (loc, scale) in enumerate((((0.0, 7.0, 0.0), (30.0, 0.06, 1.0)),
                                          ((14.0, 0.0, 0.0), (0.06, 30.0, 1.0)),
                                          ((-14.0, 0.0, 0.0), (0.06, 30.0, 1.0)),
                                          ((0.0, -9.0, 0.0), (30.0, 0.06, 1.0)))):
            bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
            ln = bpy.context.active_object
            ln.name = 'PitchLine%d' % i
            ln.scale = (scale[0] * 1.0, scale[1] * 1.0, 1.0)
            ln.data.materials.append(line_mat)

    # ----------------------------------------------------------------- ball
    ball_path = Path(args.ball)
    if ball_path.exists():
        bp = json.loads(ball_path.read_text())
        R = float(bp['ball_radius'])
        bpy.ops.mesh.primitive_uv_sphere_add(radius=R, segments=24, ring_count=16,
                                            location=(0, 0, R))
        ball = bpy.context.active_object
        ball.name = 'Ball'
        bpy.ops.object.shade_smooth()
        ball.data.materials.append(mat_principled('BallLeather', (0.90, 0.90, 0.88), 0.45))
        locs = []
        for rec in bp['path']:
            t = int(rec['frame']) - 1
            if t < 0 or t >= T:
                continue
            p = Gm @ np.array([rec['x'] + tx[t], rec['y'], 0.0])
            locs.append((t, Vector((float(p[0]), float(p[1]), R))))
        quat = Quaternion((1, 0, 0, 0))
        prev = None
        for t, v in locs:
            if prev is not None:
                d = v - prev
                dist = d.length
                if dist > 1e-5:
                    axis = d.cross(Vector((0, 0, 1)))
                    if axis.length > 1e-6:
                        quat = Quaternion(axis.normalized(), dist / R) @ quat
            ball.location = v
            ball.rotation_mode = 'QUATERNION'
            ball.rotation_quaternion = quat
            ball.keyframe_insert(data_path='location', frame=t + 1)
            ball.keyframe_insert(data_path='rotation_quaternion', frame=t + 1)
            prev = v
        for fc in (ball.animation_data.action.fcurves if ball.animation_data else []):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
        print('ball keyed on %d frames, x %.2f .. %.2f m'
              % (len(locs), min(v.x for _, v in locs), max(v.x for _, v in locs)))
    scene.frame_set(1)
    Path(args.out_blend).parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.out_blend).resolve()))
    bpy.ops.export_scene.gltf(
        filepath=str(Path(args.out_glb).resolve()), export_format='GLB',
        export_animations=True, export_animation_mode='ACTIVE_ACTIONS',
        export_frame_range=True, export_bake_animation=True,
        export_force_sampling=True, export_nla_strips=False,
        export_skins=True, export_materials='EXPORT', export_yup=True)
    print('DONE', args.out_blend, args.out_glb, 'frames', T)


if __name__ == '__main__':
    main()
