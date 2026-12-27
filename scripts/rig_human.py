"""Build a clean, fully animatable 55-bone humanoid rig on the official
Blender Studio CC0 Human Base Mesh (Body Male - Realistic).

Outputs:
  - assets/human_male_rigged.blend  (editable Blender 4.3 file with rig, materials, NLA actions)
  - assets/human_male_rigged.glb    (game/web-ready glTF binary with skin weights + animation clips)
  - optionally renders verification pose shots via --verify-dir <dir>

Run:
  blender --background --factory-startup --python scripts/rig_human.py
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_GLB = REPO_ROOT / "assets" / "human_base_meshes" / "blender-human-male.glb"
OUT_BLEND = REPO_ROOT / "assets" / "human_male_rigged.blend"
OUT_GLB = REPO_ROOT / "assets" / "human_male_rigged.glb"


def _make_skin_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("MAT_Skin")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.76, 0.62, 0.54, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.56
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.08
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.25)
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.015
    return mat


def _make_eye_material() -> bpy.types.Material:
    """Create a realistic glossy eye material with crisp dark iris/pupil facing -Y."""
    mat = bpy.data.materials.new("MAT_Eyes")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.17, 0.22, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.06
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.02
    return mat


def _clean_and_paint_eyes(eye_obj: bpy.types.Object) -> None:
    """Assign sclera (ivory) + iris (slate blue) + pupil (black) materials by front -Y angle."""
    mesh = eye_obj.data
    mat_sclera = bpy.data.materials.get("MAT_Eye_Sclera")
    if mat_sclera is None:
        mat_sclera = bpy.data.materials.new("MAT_Eye_Sclera")
        mat_sclera.use_nodes = True
        b = mat_sclera.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (0.93, 0.91, 0.89, 1.0)
        b.inputs["Roughness"].default_value = 0.08
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = 1.0

    mat_iris = bpy.data.materials.get("MAT_Eye_Iris")
    if mat_iris is None:
        mat_iris = bpy.data.materials.new("MAT_Eye_Iris")
        mat_iris.use_nodes = True
        b = mat_iris.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (0.17, 0.27, 0.38, 1.0)
        b.inputs["Roughness"].default_value = 0.06
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = 1.0

    mat_pupil = bpy.data.materials.get("MAT_Eye_Pupil")
    if mat_pupil is None:
        mat_pupil = bpy.data.materials.new("MAT_Eye_Pupil")
        mat_pupil.use_nodes = True
        b = mat_pupil.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (0.02, 0.02, 0.025, 1.0)
        b.inputs["Roughness"].default_value = 0.04
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = 1.0

    mesh.materials.clear()
    mesh.materials.append(mat_sclera)  # 0
    mesh.materials.append(mat_iris)    # 1
    mesh.materials.append(mat_pupil)   # 2

    # Compute eyeball center in local coordinates
    verts = [v.co for v in mesh.vertices]
    center = sum(verts, Vector((0, 0, 0))) / len(verts)
    front_dir = Vector((0.0, -1.0, 0.0))

    # Convert front_dir to local space (in case object has rotation)
    rot_inv = eye_obj.matrix_world.to_3x3().inverted()
    local_front = (rot_inv @ front_dir).normalized()

    for poly in mesh.polygons:
        pc = (poly.center - center).normalized()
        cos_a = pc.dot(local_front)
        if cos_a > math.cos(math.radians(11.0)):
            poly.material_index = 2  # pupil
        elif cos_a > math.cos(math.radians(24.0)):
            poly.material_index = 1  # iris
        else:
            poly.material_index = 0  # sclera

    bpy.context.view_layer.objects.active = eye_obj
    bpy.ops.object.shade_smooth()


def _mirror_x(v: tuple[float, float, float]) -> tuple[float, float, float]:
    return (-v[0], v[1], v[2])


def _set_bone_roll_align(eb: bpy.types.EditBone, target_z: Vector) -> None:
    """Align edit bone's local +Z axis toward target_z (robust roll computation)."""
    eb.align_roll(target_z)


def _add_bone(
    ebones: bpy.types.ArmatureEditBones,
    name: str,
    head: tuple[float, float, float],
    tail: tuple[float, float, float],
    parent: bpy.types.EditBone | None = None,
    connected: bool = False,
    deform: bool = True,
    roll_target: Vector | None = None,
) -> bpy.types.EditBone:
    eb = ebones.new(name)
    eb.head = Vector(head)
    eb.tail = Vector(tail)
    eb.use_deform = deform
    if parent is not None:
        eb.parent = parent
        eb.use_connect = connected
    if roll_target is not None:
        _set_bone_roll_align(eb, roll_target)
    return eb


def build_armature(eye_l_center: Vector, eye_r_center: Vector) -> bpy.types.Object:
    """Build a symmetric, game-ready 55-bone humanoid armature matched to measured landmarks."""
    arm_data = bpy.data.armatures.new("Human_Rig_Data")
    arm_obj = bpy.data.objects.new("Human_Rig", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)

    arm_data.display_type = "OCTAHEDRAL"
    arm_obj.show_in_front = True

    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    # World front = -Y, back = +Y, left = +X, right = -X, up = +Z
    BACK = Vector((0.0, 1.0, 0.0))
    FRONT = Vector((0.0, -1.0, 0.0))
    UP = Vector((0.0, 0.0, 1.0))

    # --- Root (ground, non-deform) ---
    root = _add_bone(eb, "root", (0.0, 0.0, 0.0), (0.0, -0.22, 0.0), deform=False, roll_target=UP)

    # --- Centerline Spine / Head Chain ---
    hips = _add_bone(eb, "hips", (0.0, -0.015, 0.845), (0.0, -0.016, 0.960), parent=root, roll_target=FRONT)
    spine = _add_bone(eb, "spine", (0.0, -0.016, 0.960), (0.0, -0.018, 1.095), parent=hips, connected=True, roll_target=FRONT)
    spine1 = _add_bone(eb, "spine1", (0.0, -0.018, 1.095), (0.0, -0.032, 1.240), parent=spine, connected=True, roll_target=FRONT)
    chest = _add_bone(eb, "chest", (0.0, -0.032, 1.240), (0.0, -0.014, 1.385), parent=spine1, connected=True, roll_target=FRONT)
    neck = _add_bone(eb, "neck", (0.0, -0.014, 1.385), (0.0, -0.030, 1.485), parent=chest, connected=True, roll_target=FRONT)
    head = _add_bone(eb, "head", (0.0, -0.030, 1.485), (0.0, -0.068, 1.690), parent=neck, connected=True, roll_target=FRONT)

    # --- Eyes (100% hard-bound to eyeball meshes) ---
    el_c = tuple(eye_l_center)
    er_c = tuple(eye_r_center)
    _add_bone(eb, "eye.L", el_c, (el_c[0], el_c[1] - 0.032, el_c[2]), parent=head, roll_target=UP)
    _add_bone(eb, "eye.R", er_c, (er_c[0], er_c[1] - 0.032, er_c[2]), parent=head, roll_target=UP)

    # --- Symmetric Left (+X) and Right (-X) Limbs & Full 5-Finger Hands ---
    for side in ("L", "R"):
        m = (lambda p: p) if side == "L" else _mirror_x

        # Leg chain (slight anatomical bend forward at knee for clean IK/FK bending)
        p_hip = m((0.098, -0.018, 0.840))
        p_knee = m((0.138, 0.014, 0.455))
        p_ankle = m((0.172, 0.048, 0.082))
        p_ball = m((0.228, -0.060, 0.022))
        p_toe = m((0.236, -0.128, 0.014))

        thigh = _add_bone(eb, f"thigh.{side}", p_hip, p_knee, parent=hips, roll_target=BACK)
        shin = _add_bone(eb, f"shin.{side}", p_knee, p_ankle, parent=thigh, connected=True, roll_target=BACK)
        foot = _add_bone(eb, f"foot.{side}", p_ankle, p_ball, parent=shin, connected=True, roll_target=UP)
        _add_bone(eb, f"toe.{side}", p_ball, p_toe, parent=foot, connected=True, roll_target=UP)

        # Arm chain (clavicle -> upper_arm -> forearm -> hand)
        p_clav = m((0.042, -0.032, 1.335))
        p_shoulder = m((0.172, 0.008, 1.305))
        p_elbow = m((0.295, 0.002, 1.095))
        p_wrist = m((0.376, -0.063, 0.890))
        p_palm_end = m((0.408, -0.108, 0.805))

        clav = _add_bone(eb, f"clavicle.{side}", p_clav, p_shoulder, parent=chest, roll_target=UP)
        uarm = _add_bone(eb, f"upper_arm.{side}", p_shoulder, p_elbow, parent=clav, connected=True, roll_target=FRONT)
        farm = _add_bone(eb, f"forearm.{side}", p_elbow, p_wrist, parent=uarm, connected=True, roll_target=FRONT)
        hand = _add_bone(eb, f"hand.{side}", p_wrist, p_palm_end, parent=farm, connected=True, roll_target=UP)

        # Hand curl roll target points outward away from palm center (approx +/-X)
        outward = Vector((1.0, 0.0, 0.0)) if side == "L" else Vector((-1.0, 0.0, 0.0))

        # 5 articulated 3-joint fingers measured directly from mesh clusters
        fingers = {
            "thumb": [
                (0.382, -0.105, 0.870),
                (0.380, -0.132, 0.848),
                (0.379, -0.155, 0.826),
                (0.371, -0.176, 0.808),
            ],
            "index": [
                (0.408, -0.145, 0.805),
                (0.418, -0.155, 0.778),
                (0.419, -0.164, 0.758),
                (0.419, -0.167, 0.744),
            ],
            "middle": [
                (0.415, -0.124, 0.803),
                (0.427, -0.129, 0.775),
                (0.431, -0.135, 0.748),
                (0.432, -0.142, 0.722),
            ],
            "ring": [
                (0.414, -0.096, 0.802),
                (0.427, -0.100, 0.774),
                (0.429, -0.105, 0.746),
                (0.427, -0.112, 0.718),
            ],
            "pinky": [
                (0.405, -0.068, 0.799),
                (0.417, -0.064, 0.776),
                (0.422, -0.063, 0.750),
                (0.425, -0.063, 0.725),
            ],
        }
        for fname, pts in fingers.items():
            parent_b = hand
            for j in range(3):
                parent_b = _add_bone(
                    eb,
                    f"{fname}.0{j+1}.{side}",
                    m(pts[j]),
                    m(pts[j+1]),
                    parent=parent_b,
                    connected=(j > 0),
                    roll_target=(FRONT if fname == "thumb" else outward),
                )

    bpy.ops.object.mode_set(mode="POSE")
    # Color code bones for clarity in Blender Viewport (4.3 bone color palettes)
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        if pb.name == "root":
            pb.color.palette = "THEME09"  # yellow
        elif pb.name.endswith(".L"):
            pb.color.palette = "THEME04"  # blue
        elif pb.name.endswith(".R"):
            pb.color.palette = "THEME01"  # red
        else:
            pb.color.palette = "THEME03"  # green

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def skin_and_audit(body: bpy.types.Object, eyes: list[tuple[bpy.types.Object, str]], arm: bpy.types.Object) -> dict:
    """Bind body with bone-heat auto weights, hard-bind eyes, limit to 4 influences, normalize."""
    # Deselect all
    bpy.ops.object.select_all(action="DESELECT")

    # 1. Body automatic heat weights
    body.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    # Enable preserve volume on armature modifier for cleaner elbow/knee/shoulder bends
    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.use_deform_preserve_volume = True

    # Ensure eye bones have zero weight on the body mesh!
    for eye_vg_name in ("eye.L", "eye.R"):
        vg = body.vertex_groups.get(eye_vg_name)
        if vg is not None:
            all_idx = list(range(len(body.data.vertices)))
            vg.remove(all_idx)

    # Check for unweighted vertices BEFORE normalizing
    deform_names = {b.name for b in arm.data.bones if b.use_deform and not b.name.startswith("eye.")}
    vg_idx_to_name = {vg.index: vg.name for vg in body.vertex_groups}

    unweighted = []
    for v in body.data.vertices:
        tot = sum(g.weight for g in v.groups if vg_idx_to_name.get(g.group) in deform_names)
        if tot < 1e-4:
            unweighted.append(v.index)

    # Assign any stray unweighted vertex to closest deform bone segment
    if unweighted:
        bpy.ops.object.select_all(action="DESELECT")
        bone_mids = []
        for b in arm.data.bones:
            if b.name in deform_names:
                bone_mids.append((b.name, arm.matrix_world @ ((b.head_local + b.tail_local) * 0.5)))
        for vi in unweighted:
            wco = body.matrix_world @ body.data.vertices[vi].co
            best = min(bone_mids, key=lambda item: (item[1] - wco).length)[0]
            vg = body.vertex_groups.get(best) or body.vertex_groups.new(name=best)
            vg.add([vi], 1.0, "REPLACE")

    # Limit max influences to 4 (glTF / game-engine compatible) and normalize weights
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_limit_total(limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Hard-bind each eyeball 100% to its eye bone via armature modifier + vertex group
    for eye_obj, bone_name in eyes:
        bpy.ops.object.select_all(action="DESELECT")
        eye_obj.vertex_groups.clear()
        vg = eye_obj.vertex_groups.new(name=bone_name)
        vg.add(list(range(len(eye_obj.data.vertices))), 1.0, "REPLACE")
        eye_obj.parent = arm
        eye_obj.matrix_parent_inverse = arm.matrix_world.inverted()
        mod = eye_obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm

    # 3. Audit final weights
    max_inf = 0
    bad_norm = 0
    still_unweighted = 0
    used_groups = set()
    for v in body.data.vertices:
        ws = [g.weight for g in v.groups if g.weight > 1e-6]
        for g in v.groups:
            if g.weight > 1e-6:
                used_groups.add(vg_idx_to_name.get(g.group, ""))
        if not ws:
            still_unweighted += 1
        max_inf = max(max_inf, len(ws))
        if abs(sum(ws) - 1.0) > 0.02:
            bad_norm += 1

    return {
        "total_bones": len(arm.data.bones),
        "deform_bones": sum(1 for b in arm.data.bones if b.use_deform),
        "body_verts": len(body.data.vertices),
        "fixed_unweighted": len(unweighted),
        "still_unweighted": still_unweighted,
        "max_influences": max_inf,
        "bad_normalization_verts": bad_norm,
        "used_deform_groups": len(used_groups),
        "unused_deform_bones": sorted(deform_names - used_groups),
    }


def _reset_pose(arm: bpy.types.Object) -> None:
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)


def _rot_deg(pb: bpy.types.PoseBone, rx=0.0, ry=0.0, rz=0.0) -> None:
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")


def _world_translate_pose_bone(arm: bpy.types.Object, pb_name: str, delta_world: Vector) -> None:
    """Translate a pose bone by an exact world-space vector (independent of bone local axes!)."""
    pb = arm.pose.bones[pb_name]
    m = pb.matrix.copy()
    m.translation += arm.matrix_world.to_3x3().inverted() @ delta_world
    pb.matrix = m
    bpy.context.view_layer.update()


def _world_rot_pose_bone(arm: bpy.types.Object, pb_name: str, axis_world: Vector, angle_deg: float) -> None:
    """Apply an intuitive world-axis rotation around pb's head (independent of bone roll!).

    Exact right-hand rule signs in Blender world coords (-Y=Front, +X=Left, +Z=Up):
      +X (Left):  +deg moves -Y(front) -> -Z(down), -Z(down) -> +Y(back), +Z(up) -> +Y(back)
                  -deg moves -Z(down) -> -Y(front), +Z(up) -> -Y(front)
      +Y (Back):  +deg moves +Z(up) -> +X(left),  -Z(down) -> -X(right)   [WAIT: +Y x +Z = +X!]
                  -deg moves +Z(up) -> -X(right), -Z(down) -> +X(left)
      +Z (Up):    +deg moves +X(left) -> +Y(back),  -Y(front) -> +X(left)
    """
    pb = arm.pose.bones[pb_name]
    axis_w = axis_world.normalized()
    mw = arm.matrix_world
    axis_arm = (mw.to_3x3().inverted() @ axis_w).normalized()
    R = Matrix.Rotation(math.radians(angle_deg), 3, axis_arm)
    head = pb.matrix.translation.copy()
    new_m = pb.matrix.copy()
    new_m = R.to_4x4() @ (Matrix.Translation(-head) @ new_m)
    new_m.translation = head
    pb.matrix = new_m
    bpy.context.view_layer.update()


def _aim_bone_world(arm: bpy.types.Object, pb_name: str, target_dir_world: Vector) -> None:
    """Rotate pose bone around its head so its direction (head->tail) aligns with target_dir_world."""
    pb = arm.pose.bones[pb_name]
    mw3 = arm.matrix_world.to_3x3()
    cur_dir = (pb.tail - pb.head).normalized()
    tgt_dir = (mw3.inverted() @ target_dir_world).normalized()
    q = cur_dir.rotation_difference(tgt_dir)
    head = pb.matrix.translation.copy()
    new_m = q.to_matrix().to_4x4() @ (Matrix.Translation(-head) @ pb.matrix.copy())
    new_m.translation = head
    pb.matrix = new_m
    bpy.context.view_layer.update()


def _key_all(arm: bpy.types.Object, frame: int) -> None:
    for pb in arm.pose.bones:
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)
        if pb.name in ("root", "hips"):
            pb.keyframe_insert(data_path="location", frame=frame)


def _set_interpolation(action: bpy.types.Action, mode: str = "BEZIER") -> None:
    for fc in action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = mode
            if mode == "BEZIER":
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"


def _push_nla(arm: bpy.types.Object, action: bpy.types.Action, start_frame: int = 1) -> None:
    if arm.animation_data is None:
        arm.animation_data_create()
    track = arm.animation_data.nla_tracks.new()
    track.name = action.name
    strip = track.strips.new(action.name, start_frame, action)
    strip.action_frame_start = action.frame_range[0]
    strip.action_frame_end = action.frame_range[1]
    track.mute = True  # keep muted so rest pose stays pristine & GLB exports each track cleanly!


def build_actions(arm: bpy.types.Object) -> list[str]:
    """Author 5 clean, roll-independent animation clips stored as NLA tracks & exported to GLB."""
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    if arm.animation_data is None:
        arm.animation_data_create()

    # World axes convention (matching Blender & blender_vision):
    #   +X = character's left,  -X = character's right
    #   -Y = front,             +Y = back
    #   +Z = up
    WX = Vector((1.0, 0.0, 0.0))
    WY = Vector((0.0, 1.0, 0.0))
    WZ = Vector((0.0, 0.0, 1.0))

    def wr(name: str, axis: Vector, deg: float) -> None:
        _world_rot_pose_bone(arm, name, axis, deg)

    def wt(name: str, dx: float, dy: float, dz: float) -> None:
        _world_translate_pose_bone(arm, name, Vector((dx, dy, dz)))

    def aim(name: str, dx: float, dy: float, dz: float) -> None:
        _aim_bone_world(arm, name, Vector((dx, dy, dz)))

    def curl_hand(side: str, amount: float = 1.0) -> None:
        # Inward palm curl: left (+X) palm faces -X => curl toward -X means +deg around +Y!
        # Right (-X) palm faces +X => curl toward +X means -deg around +Y!
        s = 1.0 if side == "L" else -1.0
        for fname, base in (("index", 22), ("middle", 28), ("ring", 34), ("pinky", 40)):
            wr(f"{fname}.01.{side}", WY, s * base * amount)
            wr(f"{fname}.02.{side}", WY, s * (base * 1.15) * amount)
            wr(f"{fname}.03.{side}", WY, s * (base * 0.75) * amount)
        wr(f"thumb.01.{side}", WY, s * 10 * amount)
        wr(f"thumb.02.{side}", WY, s * 14 * amount)

    def ground_pose_to_floor(arm_obj: bpy.types.Object, mesh_obj: bpy.types.Object | None) -> None:
        """Shift hips vertically in world Z so the lowest deformed body vertex touches Z=0.000."""
        if mesh_obj is None:
            return
        deps = bpy.context.evaluated_depsgraph_get()
        deps.update()
        eval_obj = mesh_obj.evaluated_get(deps)
        mw = eval_obj.matrix_world
        tmp = eval_obj.to_mesh()
        min_z = min((mw @ v.co).z for v in tmp.vertices)
        eval_obj.to_mesh_clear()
        wt("hips", 0.0, 0.0, -min_z)

    body_mesh = bpy.data.objects.get("GEO-body_male_realistic")
    created: list[str] = []

    # 1. IDLE (60 frames, 30fps loop — subtle breathing + gentle weight shift)
    act_idle = bpy.data.actions.new("Idle")
    arm.animation_data.action = act_idle
    for f, phase in ((1, 0.0), (16, 0.5 * math.pi), (31, math.pi), (46, 1.5 * math.pi), (61, 2.0 * math.pi)):
        _reset_pose(arm)
        breath = math.sin(phase)
        sway = math.sin(phase * 0.5)
        wt("hips", 0.006 * sway, 0.0, 0.004 * breath)
        wr("hips", WZ, 1.8 * sway)
        wr("spine", WX, -1.2 + 1.0 * breath)
        wr("chest", WX, 1.2 + 2.0 * breath)
        wr("neck", WX, -0.8 * breath)
        wr("head", WZ, -2.5 * sway)
        wr("head", WX, 0.8 * breath)
        # Subtle relaxed arm drift (left out = -deg Y, right out = +deg Y)
        wr("upper_arm.L", WY, -3.0 - 1.2 * breath)
        wr("upper_arm.R", WY,  3.0 + 1.2 * breath)
        wr("forearm.L", WX, -10.0 - 1.8 * breath)
        wr("forearm.R", WX, -10.0 - 1.8 * breath)
        curl_hand("L", 0.55)
        curl_hand("R", 0.55)
        _key_all(arm, f)
    _set_interpolation(act_idle)
    _push_nla(arm, act_idle, 1)
    created.append(act_idle.name)

    # 2. WALK (32 frames @ 30fps, looping bipedal stride)
    act_walk = bpy.data.actions.new("Walk")
    arm.animation_data.action = act_walk
    walk_keys = [
        # (frame, hip_dz, hip_yaw, L_hip, L_knee, L_foot, R_hip, R_knee, R_foot, L_arm, L_elb, R_arm, R_elb)
        (1,  -0.022,  6.0, -28.0,  6.0, -10.0,  20.0, 14.0,  16.0,  22.0, -16.0, -24.0, -26.0),
        (5,  -0.045,  3.5, -18.0, 22.0,   0.0,  24.0, 32.0,  26.0,  14.0, -18.0, -14.0, -22.0),
        (9,  -0.008,  0.0,   2.0,  6.0,   0.0,  -8.0, 52.0,  12.0,   0.0, -14.0,   0.0, -16.0),
        (13,  0.016, -3.5,  14.0,  5.0,   4.0, -24.0, 28.0,  -6.0, -16.0, -22.0,  14.0, -18.0),
        (17, -0.022, -6.0,  20.0, 14.0,  16.0, -28.0,  6.0, -10.0, -24.0, -26.0,  22.0, -16.0),
        (21, -0.045, -3.5,  24.0, 32.0,  26.0, -18.0, 22.0,   0.0, -14.0, -22.0,  14.0, -18.0),
        (25, -0.008,  0.0,  -8.0, 52.0,  12.0,   2.0,  6.0,   0.0,   0.0, -16.0,   0.0, -14.0),
        (29,  0.016,  3.5, -24.0, 28.0,  -6.0,  14.0,  5.0,   4.0,  14.0, -18.0, -16.0, -22.0),
        (33, -0.022,  6.0, -28.0,  6.0, -10.0,  20.0, 14.0,  16.0,  22.0, -16.0, -24.0, -26.0),
    ]
    for f, hz, hy, lh, lk, lf, rh, rk, rf, la, le, ra, re in walk_keys:
        _reset_pose(arm)
        wt("hips", 0.0, 0.0, hz)
        wr("hips", WZ, hy)
        wr("spine", WZ, -hy * 0.7)
        wr("chest", WZ, -hy * 0.9)
        wr("chest", WX, -3.5)
        wr("neck", WX, 2.0)
        wr("head", WX, 1.5)
        wr("head", WZ, hy * 0.5)
        # Legs
        wr("thigh.L", WX, lh)
        wr("shin.L", WX, lk)
        wr("foot.L", WX, lf)
        wr("thigh.R", WX, rh)
        wr("shin.R", WX, rk)
        wr("foot.R", WX, rf)
        # Arms slightly abducted OUT away from hips while swinging (L = -Y, R = +Y)
        wr("upper_arm.L", WY, -5.0)
        wr("upper_arm.L", WX, la)
        wr("forearm.L", WX, le)
        wr("upper_arm.R", WY,  5.0)
        wr("upper_arm.R", WX, ra)
        wr("forearm.R", WX, re)
        curl_hand("L", 0.5)
        curl_hand("R", 0.5)
        ground_pose_to_floor(arm, body_mesh)
        _key_all(arm, f)
    _set_interpolation(act_walk)
    _push_nla(arm, act_walk, 1)
    created.append(act_walk.name)

    # 3. WAVE (48 frames @ 30fps — character's LEFT arm (+X) raised high and waving hello!)
    act_wave = bpy.data.actions.new("Wave")
    arm.animation_data.action = act_wave
    wave_keys = [
        # (frame, chest_roll_Y, head_tilt_Y, arm_dir, forearm_dir, hand_wave_Y)
        (1,   0.0,  0.0, None,                       None,                       0.0),
        (12,  3.5,  5.5, (0.94, -0.22,  0.25),      (0.18, -0.28,  0.94),      -14.0),
        (20,  4.0,  6.5, (0.94, -0.22,  0.25),      (0.55, -0.25,  0.80),       16.0),
        (28,  3.5,  5.5, (0.94, -0.22,  0.25),      (0.05, -0.26,  0.96),      -16.0),
        (36,  4.0,  6.5, (0.94, -0.22,  0.25),      (0.55, -0.25,  0.80),       16.0),
        (48,  0.0,  0.0, None,                       None,                       0.0),
    ]
    for f, chy, hdy, adir, fdir, hw in wave_keys:
        _reset_pose(arm)
        # Lean slightly away (toward -X) => +deg Y tilts +Z toward +X, wait: +Y x +Z = +X! So -deg leans toward -X
        wr("spine", WY, -chy * 0.45)
        wr("chest", WY, -chy * 0.75)
        wr("head", WY, hdy * 0.65)
        if adir is None:
            wr("upper_arm.L", WY, -3.5)
            wr("forearm.L", WX, -10.0)
            curl_hand("L", 0.5)
        else:
            # Slight scapula elevation (-deg Y lifts +X clavicle end UP)
            wr("clavicle.L", WY, -12.0)
            aim("upper_arm.L", *adir)
            aim("forearm.L", *fdir)
            # Orient open palm forward (-Y) by aiming hand slightly up/out and waving side-to-side
            aim("hand.L", fdir[0], fdir[1] - 0.12, fdir[2])
            wr("hand.L", WY, hw)
            curl_hand("L", 0.05)
        # Right arm relaxed at side
        wr("upper_arm.R", WY, 6.0)
        wr("forearm.R", WX, -14.0)
        curl_hand("R", 0.55)
        _key_all(arm, f)
    _set_interpolation(act_wave)
    _push_nla(arm, act_wave, 1)
    created.append(act_wave.name)

    # 4. SQUAT (48 frames @ 30fps — grounded deep hip/knee bend stress test)
    act_squat = bpy.data.actions.new("Squat")
    arm.animation_data.action = act_squat
    for f, t in ((1, 0.0), (18, 1.0), (30, 1.0), (48, 0.0)):
        _reset_pose(arm)
        # Drop hips down (-Z world) and shift slightly back (+Y world) so feet stay firmly on floor!
        wt("hips", 0.0, 0.14 * t, -0.29 * t)
        wr("spine", WX, -16.0 * t)
        wr("chest", WX, -10.0 * t)
        wr("neck", WX, 12.0 * t)
        wr("head", WX, 14.0 * t)
        for side in ("L", "R"):
            s = 1.0 if side == "L" else -1.0
            wr(f"thigh.{side}", WX, -62.0 * t)
            wr(f"thigh.{side}", WZ, -8.0 * s * t)
            wr(f"shin.{side}", WX, 76.0 * t)
            wr(f"foot.{side}", WX, -14.0 * t)
            # Counter-balance arms straight forward (-Y world)
            if t > 0.01:
                aim(f"upper_arm.{side}", 0.10 * s, -0.98, 0.10)
                aim(f"forearm.{side}",   0.04 * s, -0.99, 0.12)
            curl_hand(side, 0.45)
        # Re-ground lowest foot vertex exactly to Z=0.000!
        ground_pose_to_floor(arm, body_mesh)
        _key_all(arm, f)
    _set_interpolation(act_squat)
    _push_nla(arm, act_squat, 1)
    created.append(act_squat.name)

    # 5. TPOSE (1 frame calibration pose for Mixamo / Unreal / Unity retargeting)
    act_tpose = bpy.data.actions.new("TPose")
    arm.animation_data.action = act_tpose
    _reset_pose(arm)
    # Aim left arm straight +X, right arm straight -X, perfectly horizontal!
    aim("clavicle.L",  1.0,  0.0, -0.08)
    aim("upper_arm.L", 1.0,  0.0,  0.0)
    aim("forearm.L",   1.0,  0.0,  0.0)
    aim("hand.L",      1.0,  0.0,  0.0)
    aim("clavicle.R", -1.0,  0.0, -0.08)
    aim("upper_arm.R",-1.0,  0.0,  0.0)
    aim("forearm.R",  -1.0,  0.0,  0.0)
    aim("hand.R",     -1.0,  0.0,  0.0)
    # Straighten fingers out horizontally along +/-X
    for side, sx in (("L", 1.0), ("R", -1.0)):
        for fname in ("index", "middle", "ring", "pinky"):
            for j in ("01", "02", "03"):
                aim(f"{fname}.{j}.{side}", sx, -0.08, 0.0)
    _key_all(arm, 1)
    _set_interpolation(act_tpose, "LINEAR")
    _push_nla(arm, act_tpose, 1)
    created.append(act_tpose.name)

    # Leave armature cleanly in Rest Pose with Idle selected (no stray active pose)
    arm.animation_data.action = None
    _reset_pose(arm)
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 60
    bpy.context.scene.frame_set(1)
    bpy.context.scene.render.fps = 30
    bpy.ops.object.mode_set(mode="OBJECT")
    return created


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SRC_GLB))

    body = bpy.data.objects["GEO-body_male_realistic"]
    eye_l = bpy.data.objects["GEO-body_male_realistic.eye.L"]
    eye_r = bpy.data.objects["GEO-body_male_realistic.eye.R"]

    # Ground exact soles flush at Z = 0.000
    bpy.context.view_layer.update()
    min_z = min((body.matrix_world @ v.co).z for v in body.data.vertices)
    z_off = -min_z
    for obj in (body, eye_l, eye_r):
        obj.location.z += z_off
    bpy.context.view_layer.update()

    # Apply transforms cleanly so all meshes sit at origin with scale=(1,1,1)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (body, eye_l, eye_r):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Dissolve any degenerate faces cleanly
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()

    # Smooth shading & clean PBR materials
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.shade_smooth()
    skin_mat = _make_skin_material()
    body.data.materials.clear()
    body.data.materials.append(skin_mat)

    _clean_and_paint_eyes(eye_l)
    _clean_and_paint_eyes(eye_r)

    # Compute exact eyeball centers after grounding
    el_c = sum((eye_l.matrix_world @ v.co for v in eye_l.data.vertices), Vector((0, 0, 0))) / len(eye_l.data.vertices)
    er_c = sum((eye_r.matrix_world @ v.co for v in eye_r.data.vertices), Vector((0, 0, 0))) / len(eye_r.data.vertices)

    # Build 55-bone armature
    arm = build_armature(el_c, er_c)

    # Automatic bone-heat skinning + weight audit
    audit = skin_and_audit(body, [(eye_l, "eye.L"), (eye_r, "eye.R")], arm)
    print("RIG_AUDIT:", json.dumps(audit, indent=2))

    # Create 5 built-in animation clips
    actions = build_actions(arm)
    print("ACTIONS_CREATED:", actions)

    # Save editable .blend file (in clean Rest Pose, all actions in NLA)
    OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"SAVED_BLEND: {OUT_BLEND} ({OUT_BLEND.stat().st_size / 1e6:.2f} MB)")

    # Export game/web-ready GLB with skeleton, skin weights, materials & all NLA animation clips
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    eye_l.select_set(True)
    eye_r.select_set(True)
    bpy.context.view_layer.objects.active = arm

    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_skins=True,
        export_all_influences=False,
        export_def_bones=False,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_force_sampling=True,
        export_materials="EXPORT",
    )
    print(f"EXPORTED_GLB: {OUT_GLB} ({OUT_GLB.stat().st_size / 1e6:.2f} MB)")


    # Also verify exported GLB animation clips & skin joints directly from binary JSON chunk
    import struct
    raw = OUT_GLB.read_bytes()
    json_len = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + json_len].decode("utf-8"))
    print("GLB_SKINS:", len(gltf.get("skins", [])), "JOINTS:", len(gltf["skins"][0]["joints"]) if gltf.get("skins") else 0)
    print("GLB_ANIMATIONS:", [(a.get("name"), len(a.get("channels", []))) for a in gltf.get("animations", [])])


if __name__ == "__main__":
    main()
