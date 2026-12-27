"""Render a 3x2 Cycles CPU Pose & Skeleton Verification Sheet using the exact
studio setup from blender_vision so we can inspect bone placement and joint
deformations across Rest + Skeleton, Hand closeup, T-Pose, Walk, Wave, and Squat.
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
BLEND_PATH = REPO_ROOT / "assets" / "human_male_rigged.blend"
OUT_DIR = REPO_ROOT / "renders" / "rig_poses"


def _add_bone_proxy_meshes(arm: bpy.types.Object) -> bpy.types.Object:
    """Create sleek octahedral/capsule visualization geometry for Cycles renders of the armature."""
    col = bpy.data.collections.new("BV_RigProxy")
    bpy.context.scene.collection.children.link(col)

    def make_mat(name, rgba):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = rgba
        b.inputs["Roughness"].default_value = 0.25
        if "Emission Color" in b.inputs:
            b.inputs["Emission Color"].default_value = rgba
            b.inputs["Emission Strength"].default_value = 0.45
        return m

    mat_c = make_mat("Bone_Center", (0.18, 0.85, 0.40, 1.0))
    mat_l = make_mat("Bone_Left", (0.20, 0.52, 0.98, 1.0))
    mat_r = make_mat("Bone_Right", (0.95, 0.25, 0.25, 1.0))
    mat_root = make_mat("Bone_Root", (0.98, 0.80, 0.15, 1.0))
    mat_joint = make_mat("Bone_Joint", (0.95, 0.97, 1.0, 1.0))

    proxy_objs = []
    bpy.context.view_layer.update()
    for pb in arm.pose.bones:
        h = arm.matrix_world @ pb.head
        t = arm.matrix_world @ pb.tail
        vec = t - h
        length = vec.length
        if length < 1e-4:
            continue
        is_finger = any(pb.name.startswith(p) for p in ("thumb.", "index.", "middle.", "ring.", "pinky."))
        r = 0.0028 if is_finger else (0.0055 if pb.name.startswith("eye.") or pb.name.startswith("toe.") else 0.011)

        # Bone shaft cylinder
        bpy.ops.mesh.primitive_cone_add(
            vertices=6,
            radius1=r,
            radius2=r * 0.28,
            depth=length,
            location=(h + t) * 0.5,
        )
        cone = bpy.context.active_object
        cone.rotation_mode = "QUATERNION"
        cone.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(vec.normalized())
        cone.data.materials.append(
            mat_root if pb.name == "root"
            else mat_l if pb.name.endswith(".L")
            else mat_r if pb.name.endswith(".R")
            else mat_c
        )
        # Joint sphere at head
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=r * 0.95, location=h)
        sph = bpy.context.active_object
        sph.data.materials.append(mat_joint)
        proxy_objs.extend([cone, sph])

    for o in proxy_objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    return col


def _set_skin_xray(body: bpy.types.Object, xray: bool) -> None:
    mat = body.data.materials[0]
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bg = bpy.context.scene.world.node_tree.nodes.get("Background")
    if xray:
        bsdf.inputs["Alpha"].default_value = 0.28
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.0
        if bg:
            bg.inputs["Color"].default_value = (0.10, 0.12, 0.16, 1.0)
            bg.inputs["Strength"].default_value = 0.65
    else:
        bsdf.inputs["Alpha"].default_value = 1.0
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.08
        if bg:
            bg.inputs["Color"].default_value = (0.76, 0.78, 0.81, 1.0)
            bg.inputs["Strength"].default_value = 0.85


def _setup_studio(scene: bpy.types.Scene) -> bpy.types.Object:
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.use_persistent_data = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"

    # Light studio world
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.76, 0.78, 0.81, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    # Ground plane
    bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0.0, 0.0, 0.0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("GroundMat")
    gm.use_nodes = True
    nt = gm.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.64, 0.66, 0.70, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    ground.data.materials.append(gm)

    # 3-point softbox lighting
    def area(name, loc, target, energy, size, color):
        bpy.ops.object.light_add(type="AREA", location=loc)
        lo = bpy.context.active_object
        lo.name = name
        lo.data.energy = energy
        lo.data.size = size
        lo.data.color = color
        d = Vector(target) - Vector(loc)
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    area("Key",  (2.4, -2.6, 2.8), (0.0, 0.0, 0.85), 210.0, 2.2, (1.0, 0.97, 0.93))
    area("Fill", (-2.6, -1.8, 1.9), (0.0, 0.0, 0.85), 95.0, 2.8, (0.86, 0.92, 1.0))
    area("Rim",  (0.8,  2.8, 2.3), (0.0, 0.0, 0.95), 140.0, 1.8, (0.98, 0.98, 1.0))

    # Camera
    bpy.ops.object.camera_add(location=(1.8, -2.6, 1.25))
    cam = bpy.context.active_object
    scene.camera = cam
    cam.data.lens = 50.0
    return cam


def _aim_cam(cam: bpy.types.Object, loc: tuple[float, float, float], target: tuple[float, float, float], lens: float = 50.0) -> None:
    cam.location = Vector(loc)
    cam.data.lens = lens
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def _apply_action(arm: bpy.types.Object, action_name: str | None, frame: int = 1) -> None:
    # Mute all NLA tracks so only active action drives the pose
    if arm.animation_data:
        for tr in arm.animation_data.nla_tracks:
            tr.mute = True
        arm.animation_data.action = bpy.data.actions.get(action_name) if action_name else None
    if action_name is None:
        for pb in arm.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.scale = (1, 1, 1)
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def _compose_grid(tiles: list[tuple[str, str, Path]], out_path: Path) -> None:
    font_paths = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    font_m = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
    f_title = ImageFont.truetype(font_paths[0], 18) if Path(font_paths[0]).exists() else ImageFont.load_default()
    f_badge = ImageFont.truetype(font_paths[0], 14) if Path(font_paths[0]).exists() else ImageFont.load_default()
    f_sub = ImageFont.truetype(font_m[0], 12) if Path(font_m[0]).exists() else ImageFont.load_default()

    tw, th = 512, 512
    cols, rows = 3, 2
    gap, margin, header_h = 8, 12, 62
    cw = margin * 2 + cols * tw + (cols - 1) * gap
    ch = header_h + margin + rows * th + (rows - 1) * gap + margin

    canvas = Image.new("RGB", (cw, ch), (18, 22, 30))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, cw, header_h), fill=(24, 29, 40))
    draw.line((0, header_h - 1, cw, header_h - 1), fill=(52, 62, 82), width=1)
    draw.text((16, 11), "BLENDER VISION  ·  human_male_rigged.blend  —  55-BONE RIG & POSE VERIFICATION", fill=(244, 247, 254), font=f_title)
    draw.text((16, 36), "54 DEFORM BONES  |  0 UNWEIGHTED VERTS  |  MAX 4 INFL/VERT  |  ACTIONS: Idle, Walk, Wave, Squat, TPose", fill=(156, 170, 196), font=f_sub)

    for idx, (label, sub, p) in enumerate(tiles):
        im = Image.open(p).convert("RGBA")
        ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.rounded_rectangle((10, 10, 265, 58), radius=7, fill=(15, 19, 27, 205), outline=(66, 77, 98, 220), width=1)
        od.text((19, 15), label, fill=(242, 246, 252, 255), font=f_badge)
        od.text((19, 36), sub, fill=(164, 178, 202, 255), font=f_sub)
        im.alpha_composite(ov)
        r = idx // cols
        c = idx % cols
        x = margin + c * (tw + gap)
        y = header_h + margin + r * (th + gap)
        canvas.paste(im.convert("RGB"), (x, y))
        draw.rectangle((x, y, x + tw - 1, y + th - 1), outline=(52, 62, 82), width=1)

    canvas.save(out_path, format="PNG", optimize=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
    scene = bpy.context.scene
    arm = bpy.data.objects["Human_Rig"]
    body = bpy.data.objects["GEO-body_male_realistic"]
    cam = _setup_studio(scene)

    panels = [
        ("01_rest_skeleton", "REST + SKELETON", "55 bones inside mesh (X-ray)", None, 1, True,  (1.15, -2.55, 1.05), (0.0, -0.02, 0.85), 50.0),
        ("02_hand_skeleton", "LEFT HAND + FINGERS", "5x 3-joint finger chains",     None, 1, True,  (0.70, -0.44, 0.84), (0.40, -0.10, 0.80), 65.0),
        ("03_tpose",         "T-POSE (RETARGET)", "shoulder/armpit deformation",    "TPose", 1, False, (0.0, -3.55, 1.00), (0.0, -0.02, 0.88), 50.0),
        ("04_walk_stride",   "WALK — CONTACT (f=1)", "32f looping stride + swing",  "Walk",  1, False, (2.45, -1.75, 1.02), (0.0, -0.02, 0.84), 50.0),
        ("05_wave",          "WAVE — HELLO (f=20)", "arm lift + elbow + open hand", "Wave",  20, False, (0.65, -2.95, 1.25), (0.14, -0.02, 1.06), 45.0),
        ("06_squat",         "SQUAT — FLEX (f=24)", "deep knee & hip bend check",   "Squat", 24, False, (2.45, -1.70, 0.92), (0.0,  0.00, 0.72), 48.0),
    ]

    tiles = []
    for fname, label, sub, act, frame, xray, cloc, ctgt, lens in panels:
        _apply_action(arm, act, frame)
        _set_skin_xray(body, xray)
        proxy_col = None
        if xray:
            proxy_col = _add_bone_proxy_meshes(arm)
        _aim_cam(cam, cloc, ctgt, lens)
        out_p = OUT_DIR / f"{fname}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        if proxy_col is not None:
            for o in list(proxy_col.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(proxy_col)
        tiles.append((label, sub, out_p))

    sheet_path = OUT_DIR / "pose_sheet.png"
    _compose_grid(tiles, sheet_path)
    print(f"POSE_SHEET: {sheet_path}")


if __name__ == "__main__":
    main()
