"""Retarget real CMU mocap combat clips onto the repo's 55-bone human rig.

The retarget is direction-based (FK): for every frame each target bone's +Y
axis is aimed along the corresponding source bone segment (joint -> next
joint position difference, in Blender space).  This keeps the real
performer's joint angles while letting the target's own bone lengths drive
the silhouette, and it is independent of the source skeleton's odd
proportions (the CMU conversion has very long legs and no clavicle segment).

Run with the bpy-backed Blender shim:

    tools/blender --background --factory-startup --python scripts/retarget_combat.py -- \
        --rig assets/human_male_rigged.glb --bvh assets/mocap/cmu/79_08_boxing.bvh \
        --clip Punch_Jab --start 200 --end 340 --out assets/human_combat.glb

Or pass a JSON clip spec with ``--spec clips.json`` to bake many clips into one
GLB (the existing Idle/Walk/Wave/Squat/TPose actions are preserved).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from bvh_parse import (  # noqa: E402
    bvh_to_blender_mat,
    end_site_positions_blender,
    joint_world_matrices,
    joint_world_positions_blender,
    parse_bvh,
)

# Target bone -> (source_from_joint, source_to_joint).  The target bone's +Y
# is aimed along (to_pos - from_pos) in Blender space.  A "_end" suffix means
# the joint's end-site position (head / toe tips).
# Notes on the CMU skeleton:
#   * LowerBack == Hips, Neck == Spine1, LeftShoulder == Spine1 (zero offsets),
#     so the spine has 4 real segments for 6 target bones: hips+spine share
#     Hips->Spine, chest+neck share Spine1->Neck1.
#   * There is no clavicle segment (shoulder == chest), so clavicle shares the
#     upper-arm direction (clavicle+upper_arm stay collinear).
#   * ARM JOINT NAMES ARE OFFSET: the joint called "LeftArm" is where the
#     upper arm STARTS (the shoulder/shoulder-joint), "LeftForeArm" is the
#     ELBOW, and "LeftHand" is the WRIST (CMU names joints after the bone
#     they begin).  So upper_arm must aim LeftArm->LeftForeArm (shoulder->
#     elbow), forearm aims LeftForeArm->LeftHand (elbow->wrist), and hand
#     aims LeftHand->LeftFingerBase (wrist->palm).  Aiming upper_arm along
#     LeftShoulder->LeftArm (the clavicle, which points OUT and UP) gives
#     the scarecrow pose with forearms hanging straight down.
DIRECTION_PAIRS: dict[str, tuple[str, str]] = {
    "hips": ("Hips", "Spine"),
    "spine": ("Hips", "Spine"),
    "spine1": ("Spine", "Spine1"),
    "chest": ("Spine1", "Neck1"),
    "neck": ("Spine1", "Neck1"),
    "head": ("Neck1", "Head"),
    "clavicle.L": ("LeftShoulder", "LeftArm"),
    "upper_arm.L": ("LeftArm", "LeftForeArm"),
    "forearm.L": ("LeftForeArm", "LeftHand"),
    "hand.L": ("LeftHand", "LeftFingerBase"),
    "clavicle.R": ("RightShoulder", "RightArm"),
    "upper_arm.R": ("RightArm", "RightForeArm"),
    "forearm.R": ("RightForeArm", "RightHand"),
    "hand.R": ("RightHand", "RightFingerBase"),
    "thigh.L": ("LeftUpLeg", "LeftLeg"),
    "shin.L": ("LeftLeg", "LeftFoot"),
    "foot.L": ("LeftFoot", "LeftToeBase"),
    "toe.L": ("LeftToeBase", "LeftToeBase_end"),
    "thigh.R": ("RightUpLeg", "RightLeg"),
    "shin.R": ("RightLeg", "RightFoot"),
    "foot.R": ("RightFoot", "RightToeBase"),
    "toe.R": ("RightToeBase", "RightToeBase_end"),
}

# Left/right swap used for mirrored clips.
MIRROR_SWAP = {
    "LeftShoulder": "RightShoulder",
    "LeftArm": "RightArm",
    "LeftForeArm": "RightForeArm",
    "LeftHand": "RightHand",
    "LeftUpLeg": "RightUpLeg",
    "LeftLeg": "RightLeg",
    "LeftFoot": "RightFoot",
    "LeftToeBase": "RightToeBase",
    "RightShoulder": "LeftShoulder",
    "RightArm": "LeftArm",
    "RightForeArm": "LeftForeArm",
    "RightHand": "LeftHand",
    "RightUpLeg": "LeftUpLeg",
    "RightLeg": "LeftLeg",
    "RightFoot": "LeftFoot",
    "RightToeBase": "LeftToeBase",
}

AIM_ORDER = list(DIRECTION_PAIRS.keys())

FINGERS = [
    "thumb.01.L", "thumb.02.L", "thumb.03.L",
    "index.01.L", "index.02.L", "index.03.L",
    "middle.01.L", "middle.02.L", "middle.03.L",
    "ring.01.L", "ring.02.L", "ring.03.L",
    "pinky.01.L", "pinky.02.L", "pinky.03.L",
    "thumb.01.R", "thumb.02.R", "thumb.03.R",
    "index.01.R", "index.02.R", "index.03.R",
    "middle.01.R", "middle.02.R", "middle.03.R",
    "ring.01.R", "ring.02.R", "ring.03.R",
    "pinky.01.R", "pinky.02.R", "pinky.03.R",
]


def _mat4(rot: np.ndarray, trans: Vector) -> Matrix:
    m = Matrix.Identity(4)
    m[0][0], m[0][1], m[0][2] = rot[0, 0], rot[0, 1], rot[0, 2]
    m[1][0], m[1][1], m[1][2] = rot[1, 0], rot[1, 1], rot[1, 2]
    m[2][0], m[2][1], m[2][2] = rot[2, 0], rot[2, 1], rot[2, 2]
    m[0][3], m[1][3], m[2][3] = trans.x, trans.y, trans.z
    return m


def _np_from_matrix(m: Matrix) -> np.ndarray:
    return np.array([[m[i][j] for j in range(3)] for i in range(3)], dtype=np.float64)


def load_rig(rig_path: str):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(Path(rig_path).resolve()))
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if not arms:
        raise RuntimeError("No armature in rig GLB")
    arm = arms[0]
    bpy.context.view_layer.update()
    return arm


def bone_hierarchy_order(arm) -> list[str]:
    """Return bone names parents-first."""
    order: list[str] = []

    def walk(name: str) -> None:
        order.append(name)
        for child in arm.pose.bones[name].children:
            walk(child.name)

    roots = [pb.name for pb in arm.pose.bones if pb.parent is None]
    for r in roots:
        walk(r)
    return order


def _resolve_pos(name: str, joint_pos: dict, end_pos: dict):
    if name.endswith("_end"):
        base = name[:-4]
        return end_pos.get(base)
    return joint_pos.get(name)


def retarget_clip(
    arm,
    bvh_path: str,
    clip_name: str,
    start: int,
    end: int,
    fps: int,
    root_mode: str = "vertical",
    mirror: bool = False,
    fist: float = 0.0,
    scale_mode: str = "hip",
    frame_step: int = 1,
    ground: bool = True,
    yaw="auto",
) -> dict:
    root, bvh_ft, bvh_frames = parse_bvh(str(bvh_path))
    src_fps = 1.0 / bvh_ft
    start = max(0, min(start, bvh_frames - 1))
    end = max(start + 1, min(end, bvh_frames))
    frame_indices = list(range(start, end, frame_step))
    if frame_indices[-1] != end - 1:
        frame_indices.append(end - 1)

    # Source rest pose (frame 0 is the T-pose the CMU conversion prepends).
    rest_pos = joint_world_positions_blender(root, 0)
    rest_hip = rest_pos["Hips"].copy()
    rest_head = rest_pos["Head"].copy()

    # Facing: CMU subjects face arbitrary directions per clip.  "auto" yaw
    # rotates the motion about Z so the net hips travel points at the rig's
    # forward (-Y); a numeric yaw applies that fixed rotation instead.
    yaw_deg = 0.0
    if isinstance(yaw, str):
        h0 = np.array(joint_world_positions_blender(root, frame_indices[0])["Hips"])
        h1 = np.array(joint_world_positions_blender(root, frame_indices[-1])["Hips"])
        travel = h1 - h0
        if float(np.hypot(travel[0], travel[1])) > 3.0:
            theta = math.degrees(math.atan2(travel[1], travel[0]))
            yaw_deg = (-90.0 - theta + 180.0) % 360.0 - 180.0
    else:
        yaw_deg = float(yaw)
    yaw_rad = math.radians(yaw_deg)
    yaw_cos, yaw_sin = math.cos(yaw_rad), math.sin(yaw_rad)
    rest_hip = np.array(
        [rest_hip[0] * yaw_cos - rest_hip[1] * yaw_sin,
         rest_hip[0] * yaw_sin + rest_hip[1] * yaw_cos,
         rest_hip[2]]
    )


    # Target rest matrices (armature space).
    rest_target = {pb.name: pb.bone.matrix_local.copy() for pb in arm.pose.bones}
    rest_hips_head = rest_target["hips"].to_translation()
    target_hip_height = float(rest_hips_head.z)
    if scale_mode == "hip":
        scale = target_hip_height / max(float(rest_hip[2]), 1e-6)
    else:
        scale = (target_hip_height + 0.65) / max(float(rest_head[2] - rest_hip[2]), 1e-6)

    order = bone_hierarchy_order(arm)
    aim_set = set(AIM_ORDER)

    action = bpy.data.actions.new(clip_name)
    arm.animation_data_create()
    arm.animation_data.action = action
    scene = bpy.context.scene
    scene.render.fps = int(fps)
    scene.frame_start = 1

    total = len(frame_indices)
    for ti, src_frame in enumerate(frame_indices):
        joint_pos = joint_world_positions_blender(root, src_frame)
        end_pos = end_site_positions_blender(root, src_frame)
        if yaw_rad != 0.0:
            for d in (joint_pos, end_pos):
                for k, v in d.items():
                    d[k] = np.array(
                        [v[0] * yaw_cos - v[1] * yaw_sin,
                         v[0] * yaw_sin + v[1] * yaw_cos,
                         v[2]]
                    )
        hip_pos = joint_pos["Hips"]
        rel = (hip_pos - rest_hip) * scale
        if root_mode == "none":
            rel = np.zeros(3)
        elif root_mode == "vertical":
            rel[0] = 0.0
            rel[1] = 0.0
        # Root head rest is the armature origin; only relative motion moves it.
        root_offset = Vector((float(rel[0]), float(rel[1]), float(rel[2])))

        # Reset every pose bone to its rest pose.
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            pb.location = Vector((0.0, 0.0, 0.0))
            pb.scale = Vector((1.0, 1.0, 1.0))
            pb.matrix_basis = Matrix.Identity(4)

        # Desired world matrices, computed parents-first.
        desired: dict[str, Matrix] = {}
        root_rest = rest_target["root"]
        desired["root"] = Matrix.Translation(root_offset) @ root_rest
        arm.pose.bones["root"].matrix = desired["root"]
        # Must update after each set: pb.matrix computes its basis from the
        # parent's *current* matrix, so children need the parent's new pose
        # to be evaluated first, otherwise errors compound down the chain.
        bpy.context.view_layer.update()

        for name in order:
            if name == "root":
                continue
            pb = arm.pose.bones[name]
            parent_name = pb.parent.name if pb.parent else "root"
            parent_des = desired[parent_name]
            a_mat = rest_target[parent_name].inverted() @ rest_target[name]
            cur = parent_des @ a_mat
            head = cur.to_translation()

            pair = DIRECTION_PAIRS.get(name)
            if pair is not None:
                src_from, src_to = pair
                if mirror:
                    src_from = MIRROR_SWAP.get(src_from, src_from)
                    src_to = MIRROR_SWAP.get(src_to, src_to)
                p_from = _resolve_pos(src_from, joint_pos, end_pos)
                p_to = _resolve_pos(src_to, joint_pos, end_pos)
                if p_from is not None and p_to is not None:
                    d = np.array(p_to, dtype=np.float64) - np.array(p_from, dtype=np.float64)
                    if mirror:
                        d[0] = -d[0]
                    n = float(np.linalg.norm(d))
                    if n > 1e-9:
                        d = d / n
                        cur_rot = _np_from_matrix(cur)
                        cur_y = cur_rot @ np.array([0.0, 1.0, 0.0])
                        cur_y = cur_y / max(float(np.linalg.norm(cur_y)), 1e-9)
                        v1 = Vector((float(cur_y[0]), float(cur_y[1]), float(cur_y[2])))
                        v2 = Vector((float(d[0]), float(d[1]), float(d[2])))
                        rot = v1.rotation_difference(v2)
                        new_rot = np.array(rot.to_matrix()) @ cur_rot
                        desired[name] = _mat4(new_rot, head)
                    else:
                        desired[name] = cur
                else:
                    desired[name] = cur
            else:
                desired[name] = cur
            pb.matrix = desired[name]
            bpy.context.view_layer.update()

        # Grounding: lift the root so the lowest foot/toe does not go below Z=0.
        # Only lifts (never lowers), so jumps are preserved.
        if ground:
            bpy.context.view_layer.update()
            foot_zs = []
            for fname in ("foot.L", "foot.R", "toe.L", "toe.R"):
                pb = arm.pose.bones.get(fname)
                if pb is not None:
                    foot_zs.append(float(pb.tail.z))
            if foot_zs:
                min_z = min(foot_zs)
                if min_z < 0.0:
                    lift = -min_z
                    # Shift every desired matrix up by lift (parents-first,
                    # updating after each set for the same reason as above).
                    for k in order:
                        if k not in desired:
                            continue
                        m = desired[k]
                        m[2][3] += lift
                        desired[k] = m
                        arm.pose.bones[k].matrix = m
                        bpy.context.view_layer.update()
                    root_offset = Vector((root_offset.x, root_offset.y, root_offset.z + lift))

        # Fist curl (fixed local rotations, applied after the hand is placed).
        if fist > 0.0:
            for fname in FINGERS:
                pb = arm.pose.bones.get(fname)
                if pb is None:
                    continue
                seg = fname.split(".")[1]
                base = {"01": math.radians(70), "02": math.radians(95), "03": math.radians(55)}.get(seg, math.radians(70))
                if "thumb" in fname:
                    base = math.radians(25)
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = (base * fist, 0.0, 0.0)

        bpy.context.view_layer.update()
        # Keyframe the pose we just set.  Do NOT call scene.frame_set here:
        # it re-evaluates the action and would overwrite the pose with the
        # previous keyframe before we bake it.
        for pb in arm.pose.bones:
            if pb.name in aim_set or pb.name == "root":
                pb.keyframe_insert(data_path="rotation_quaternion", frame=ti + 1)
                pb.keyframe_insert(data_path="location", frame=ti + 1)
        for pb in arm.pose.bones:
            if pb.name in FINGERS:
                pb.keyframe_insert(data_path="rotation_euler", frame=ti + 1)

        if (ti + 1) % 25 == 0 or ti + 1 == total:
            print(f"  {clip_name}: {ti+1}/{total} frames", flush=True)

    # Push the action onto an NLA track so the glTF exporter emits it as a clip.
    track = arm.animation_data.nla_tracks.new()
    track.name = clip_name
    strip = track.strips.new(clip_name, 1, action)
    strip.action_frame_start = 1
    strip.action_frame_end = total
    arm.animation_data.action = None
    scene.frame_end = total

    return {
        "clip": clip_name,
        "source": str(bvh_path),
        "source_frames": [start, end],
        "source_fps": src_fps,
        "baked_frames": total,
        "scale": scale,
        "fps": fps,
        "yaw_deg": round(yaw_deg, 2),
    }


def main() -> int:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--rig", default=str(REPO / "assets" / "human_male_rigged.glb"))
    p.add_argument("--bvh", default=None)
    p.add_argument("--clip", default=None)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--end", type=int, default=0)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--root-mode", choices=["full", "vertical", "none"], default="vertical")
    p.add_argument("--mirror", action="store_true")
    p.add_argument("--fist", type=float, default=0.8)
    p.add_argument("--scale-mode", choices=["hip", "height"], default="hip")
    p.add_argument("--step", type=int, default=1, help="source frame step (1 = native 120fps)")
    p.add_argument("--no-ground", action="store_true")
    p.add_argument("--yaw", default="auto", help="'auto' faces hips travel at rig forward, or degrees")
    p.add_argument("--keep-tracks", default="Walk",
                   help="comma list of pre-existing NLA tracks to keep in the export (empty = strip all)")
    p.add_argument("--spec", default=None, help="JSON list of clip specs")
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)

    arm = load_rig(args.rig)

    # Strip pre-existing NLA tracks (the rigged-human demo clips) so the
    # export carries only the kept tracks + the baked combat clips.
    keep = {t.strip() for t in args.keep_tracks.split(",") if t.strip()}
    if arm.animation_data is not None:
        arm.animation_data.action = None
        for trk in list(arm.animation_data.nla_tracks):
            if trk.name in keep:
                trk.mute = False
            else:
                arm.animation_data.nla_tracks.remove(trk)

    specs = []
    if args.spec:
        specs = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    else:
        specs = [{
            "bvh": args.bvh,
            "clip": args.clip,
            "start": args.start,
            "end": args.end,
            "fps": args.fps,
            "root_mode": args.root_mode,
            "mirror": args.mirror,
            "fist": args.fist,
            "scale_mode": args.scale_mode,
            "step": args.step,
            "ground": not args.no_ground,
            "yaw": args.yaw,
        }]

    info = []
    for s in specs:
        info.append(retarget_clip(
            arm,
            s["bvh"],
            s["clip"],
            int(s.get("start", 0)),
            int(s.get("end", 0)),
            int(s.get("fps", 30)),
            root_mode=s.get("root_mode", "vertical"),
            mirror=bool(s.get("mirror", False)),
            fist=float(s.get("fist", 0.8)),
            scale_mode=s.get("scale_mode", "hip"),
            frame_step=int(s.get("step", 1)),
            ground=bool(s.get("ground", True)),
            yaw=s.get("yaw", "auto"),
        ))

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Select the armature + all meshes for export.
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.context.scene.objects:
        if o.type in {"ARMATURE", "MESH"}:
            o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_apply=True,
        export_yup=True,
    )
    print("EXPORTED", out_path)
    print("CLIPS", json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
