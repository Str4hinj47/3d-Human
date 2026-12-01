"""Headless Blender harness executed INSIDE Blender's embedded Python (`bpy`).

Usage (invoked automatically by `blender_vision.runner`):
    blender --background --factory-startup --python blender_harness.py -- /path/to/job.json

Zero third-party dependencies beyond Blender's built-in `bpy`, `bmesh`, `mathutils`.
"""

from __future__ import annotations

import fnmatch
import json
import math
import os
import resource
import runpy
import sys
import time
import traceback
from pathlib import Path
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector


RENDERABLE_TYPES = {"MESH", "CURVE", "SURFACE", "META", "FONT"}
HARNESS_TAG = "__blender_vision_internal__"


# Canonical camera view definitions: (label, azimuth_deg, elevation_deg, force_ortho_eligible, style_override)
# Coordinate convention matches Blender:
#   -Y = Front (az=0), +X = Right (az=90), +Y = Back (az=180), -X = Left (az=-90), +Z = Up (el=90)
NAMED_VIEWS: dict[str, dict[str, Any]] = {
    "iso_front": {"label": "ISO 3/4 FRONT", "az": 38.0, "el": 25.0, "ortho_eligible": False},
    "iso_back": {"label": "ISO 3/4 BACK", "az": -142.0, "el": 25.0, "ortho_eligible": False},
    "iso_left": {"label": "ISO 3/4 LEFT", "az": -38.0, "el": 25.0, "ortho_eligible": False},
    "iso_right": {"label": "ISO 3/4 RIGHT", "az": 142.0, "el": 25.0, "ortho_eligible": False},
    "front": {"label": "FRONT (-Y -> +Y)", "az": 0.0, "el": 0.0, "ortho_eligible": True},
    "back": {"label": "BACK (+Y -> -Y)", "az": 180.0, "el": 0.0, "ortho_eligible": True},
    "right": {"label": "RIGHT (+X -> -X)", "az": 90.0, "el": 0.0, "ortho_eligible": True},
    "left": {"label": "LEFT (-X -> +X)", "az": -90.0, "el": 0.0, "ortho_eligible": True},
    "top": {"label": "TOP (+Z -> -Z)", "az": 0.0, "el": 90.0, "ortho_eligible": True},
    "bottom": {"label": "BOTTOM (-Z -> +Z)", "az": 0.0, "el": -90.0, "ortho_eligible": True},
    "wireframe": {"label": "WIREFRAME ISO", "az": 38.0, "el": 25.0, "ortho_eligible": False, "style": "wireframe"},
    "clay": {"label": "CLAY AO ISO", "az": 38.0, "el": 25.0, "ortho_eligible": False, "style": "clay"},
    "turn_0": {"label": "TURNTABLE 0°", "az": 0.0, "el": 22.0, "ortho_eligible": False},
    "turn_60": {"label": "TURNTABLE 60°", "az": 60.0, "el": 22.0, "ortho_eligible": False},
    "turn_120": {"label": "TURNTABLE 120°", "az": 120.0, "el": 22.0, "ortho_eligible": False},
    "turn_180": {"label": "TURNTABLE 180°", "az": 180.0, "el": 22.0, "ortho_eligible": False},
    "turn_240": {"label": "TURNTABLE 240°", "az": 240.0, "el": 22.0, "ortho_eligible": False},
    "turn_300": {"label": "TURNTABLE 300°", "az": 300.0, "el": 22.0, "ortho_eligible": False},
}


def _parse_view_spec(spec: str) -> dict[str, Any]:
    """Parse either a named view ('iso_front', 'front', 'wireframe') or 'az:el' / 'name=az:el'."""
    spec = spec.strip()
    if spec.lower() in NAMED_VIEWS:
        v = dict(NAMED_VIEWS[spec.lower()])
        v["name"] = spec.lower()
        return v

    custom_label = None
    body = spec
    if "=" in spec:
        custom_label, body = spec.split("=", 1)
    parts = body.split(":")
    if len(parts) >= 2:
        az = float(parts[0])
        el = float(parts[1])
        style = parts[2].strip().lower() if len(parts) >= 3 and parts[2].strip() else None
        name = (custom_label or f"cam_{int(az)}_{int(el)}").strip().lower().replace(" ", "_")
        label = custom_label.strip().upper() if custom_label else f"VIEW ({az:.0f}°, {el:.0f}°)"
        out: dict[str, Any] = {
            "name": name,
            "label": label,
            "az": az,
            "el": el,
            "ortho_eligible": False,
        }
        if style:
            out["style"] = style
        return out
    raise ValueError(f"Unknown view specification: {spec!r}")


def _snapshot_startup_objects() -> dict[int, dict[str, Any]]:
    snap: dict[int, dict[str, Any]] = {}
    for obj in bpy.data.objects:
        vert_count = len(obj.data.vertices) if (obj.type == "MESH" and obj.data) else 0
        snap[obj.as_pointer()] = {
            "name": obj.name,
            "type": obj.type,
            "location": tuple(round(x, 6) for x in obj.location),
            "rotation": tuple(round(x, 6) for x in obj.rotation_euler),
            "scale": tuple(round(x, 6) for x in obj.scale),
            "vert_count": vert_count,
        }
    return snap


def _hide_untouched_default_cube(startup_snap: dict[int, dict[str, Any]]) -> bool:
    """If the user's .py script added new geometry without deleting/modifying Blender's startup Cube,
    hide that untouched startup Cube so it doesn't clutter the model render."""
    renderables = [o for o in bpy.data.objects if o.type in RENDERABLE_TYPES and not o.hide_render]
    if len(renderables) <= 1:
        return False

    for obj in list(renderables):
        ptr = obj.as_pointer()
        if ptr not in startup_snap:
            continue
        info = startup_snap[ptr]
        if info["name"] != "Cube" or info["type"] != "MESH":
            continue
        vert_count = len(obj.data.vertices) if obj.data else 0
        unchanged = (
            obj.name == "Cube"
            and tuple(round(x, 6) for x in obj.location) == info["location"]
            and tuple(round(x, 6) for x in obj.rotation_euler) == info["rotation"]
            and tuple(round(x, 6) for x in obj.scale) == info["scale"]
            and vert_count == info["vert_count"]
            and len(obj.modifiers) == 0
            and len(obj.data.materials) <= 1
        )
        # Also verify default material wasn't customized
        if unchanged and len(obj.data.materials) == 1:
            mat = obj.data.materials[0]
            if mat and mat.name != "Material":
                unchanged = False
        if unchanged:
            bpy.data.objects.remove(obj, do_unlink=True)
            return True
    return False


def _load_source(job: dict[str, Any]) -> dict[str, Any]:
    """Load a .py script, .blend file, or 3D exchange format (.glb/.gltf/.obj/.stl/.ply/.fbx)."""
    source_path = Path(job["source"]).resolve()
    ext = source_path.suffix.lower()
    meta: dict[str, Any] = {"source": str(source_path), "source_type": ext.lstrip(".")}

    if ext == ".py":
        startup_snap = _snapshot_startup_objects()
        # Add script's parent dir to sys.path so relative helper imports work
        script_dir = str(source_path.parent)
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        os.environ["BLENDER_VISION_ACTIVE"] = "1"
        saved_argv = list(sys.argv)
        sys.argv = [str(source_path)] + list(job.get("script_args") or [])
        t0 = time.time()
        try:
            runpy.run_path(str(source_path), run_name="__main__")
        finally:
            sys.argv = saved_argv
        meta["script_exec_sec"] = round(time.time() - t0, 3)

        if not job.get("keep_default_cube", False):
            meta["hid_untouched_default_cube"] = _hide_untouched_default_cube(startup_snap)
    elif ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(source_path))
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=str(source_path))
        elif ext == ".obj":
            if hasattr(bpy.ops.wm, "obj_import"):
                bpy.ops.wm.obj_import(filepath=str(source_path))
            else:
                bpy.ops.import_scene.obj(filepath=str(source_path))
        elif ext == ".stl":
            if hasattr(bpy.ops.wm, "stl_import"):
                bpy.ops.wm.stl_import(filepath=str(source_path))
            else:
                bpy.ops.import_mesh.stl(filepath=str(source_path))
        elif ext == ".ply":
            if hasattr(bpy.ops.wm, "ply_import"):
                bpy.ops.wm.ply_import(filepath=str(source_path))
            else:
                bpy.ops.import_mesh.ply(filepath=str(source_path))
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=str(source_path))
        else:
            raise ValueError(f"Unsupported file format: {ext!r}")

    return meta


def _get_visible_renderables() -> list[bpy.types.Object]:
    objs = []
    for obj in bpy.context.scene.objects:
        if obj.get(HARNESS_TAG):
            continue
        if obj.type not in RENDERABLE_TYPES:
            continue
        if obj.hide_render or obj.hide_viewport:
            continue
        # Ensure object is in active view layer and visible
        try:
            if not obj.visible_get():
                continue
        except Exception:
            pass
        objs.append(obj)
    return objs


def _inspect_scene(objs: list[bpy.types.Object]) -> tuple[dict[str, Any], list[Vector]]:
    """Compute exact evaluated bounding boxes, mesh statistics, and sample vertices."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()

    all_min = Vector((float("inf"), float("inf"), float("inf")))
    all_max = Vector((float("-inf"), float("-inf"), float("-inf")))
    sample_points: list[Vector] = []
    object_reports: list[dict[str, Any]] = []

    total_verts = 0
    total_edges = 0
    total_faces = 0
    total_tris = 0

    for obj in objs:
        obj_eval = obj.evaluated_get(depsgraph)
        mat_world = obj_eval.matrix_world

        # Tight world AABB from evaluated mesh vertices when available, else bound_box
        obj_min = Vector((float("inf"), float("inf"), float("inf")))
        obj_max = Vector((float("-inf"), float("-inf"), float("-inf")))

        n_verts = 0
        n_edges = 0
        n_faces = 0
        n_tris = 0
        non_manifold_edges = 0
        degenerate_faces = 0
        loose_verts = 0
        signed_volume = None

        mesh = None
        created_temp_mesh = False
        try:
            mesh = obj_eval.to_mesh()
            created_temp_mesh = mesh is not None
        except Exception:
            mesh = None

        if mesh is not None and len(mesh.vertices) > 0:
            n_verts = len(mesh.vertices)
            n_edges = len(mesh.edges)
            n_faces = len(mesh.polygons)
            mesh.calc_loop_triangles()
            n_tris = len(mesh.loop_triangles)

            # Sample vertices for exact projection framing (stride if very dense)
            stride = max(1, n_verts // 2048)
            for idx in range(0, n_verts, stride):
                wco = mat_world @ mesh.vertices[idx].co
                obj_min.x = min(obj_min.x, wco.x)
                obj_min.y = min(obj_min.y, wco.y)
                obj_min.z = min(obj_min.z, wco.z)
                obj_max.x = max(obj_max.x, wco.x)
                obj_max.y = max(obj_max.y, wco.y)
                obj_max.z = max(obj_max.z, wco.z)
                sample_points.append(wco)

            # Include full exact min/max across all verts if strided
            if stride > 1:
                for v in mesh.vertices:
                    wco = mat_world @ v.co
                    obj_min.x = min(obj_min.x, wco.x)
                    obj_min.y = min(obj_min.y, wco.y)
                    obj_min.z = min(obj_min.z, wco.z)
                    obj_max.x = max(obj_max.x, wco.x)
                    obj_max.y = max(obj_max.y, wco.y)
                    obj_max.z = max(obj_max.z, wco.z)

            # Lightweight bmesh integrity scan (skip ultra-heavy meshes >150k faces)
            if n_faces <= 150000:
                bm = bmesh.new()
                try:
                    bm.from_mesh(mesh)
                    bm.verts.ensure_lookup_table()
                    bm.edges.ensure_lookup_table()
                    bm.faces.ensure_lookup_table()
                    non_manifold_edges = sum(1 for e in bm.edges if not e.is_manifold)
                    degenerate_faces = sum(1 for f in bm.faces if f.calc_area() < 1e-9)
                    loose_verts = sum(1 for v in bm.verts if len(v.link_edges) == 0)
                    # Signed volume (only meaningful if closed manifold mesh)
                    if non_manifold_edges == 0 and n_faces >= 4:
                        bm.transform(mat_world)
                        signed_volume = round(float(bm.calc_volume(signed=True)), 6)
                finally:
                    bm.free()
        else:
            # Fallback to bound_box corners
            for corner in obj_eval.bound_box:
                wco = mat_world @ Vector(corner)
                obj_min.x = min(obj_min.x, wco.x)
                obj_min.y = min(obj_min.y, wco.y)
                obj_min.z = min(obj_min.z, wco.z)
                obj_max.x = max(obj_max.x, wco.x)
                obj_max.y = max(obj_max.y, wco.y)
                obj_max.z = max(obj_max.z, wco.z)
                sample_points.append(wco)

        if created_temp_mesh:
            try:
                obj_eval.to_mesh_clear()
            except Exception:
                pass

        if math.isfinite(obj_min.x):
            all_min.x = min(all_min.x, obj_min.x)
            all_min.y = min(all_min.y, obj_min.y)
            all_min.z = min(all_min.z, obj_min.z)
            all_max.x = max(all_max.x, obj_max.x)
            all_max.y = max(all_max.y, obj_max.y)
            all_max.z = max(all_max.z, obj_max.z)
            # Also add the 8 AABB corners to sample_points
            for cx in (obj_min.x, obj_max.x):
                for cy in (obj_min.y, obj_max.y):
                    for cz in (obj_min.z, obj_max.z):
                        sample_points.append(Vector((cx, cy, cz)))
            obj_size = obj_max - obj_min
            obj_center = (obj_min + obj_max) * 0.5
        else:
            obj_min = Vector((0, 0, 0))
            obj_max = Vector((0, 0, 0))
            obj_size = Vector((0, 0, 0))
            obj_center = Vector((0, 0, 0))

        total_verts += n_verts
        total_edges += n_edges
        total_faces += n_faces
        total_tris += n_tris

        materials = [slot.material.name for slot in obj.material_slots if slot.material is not None]
        modifiers = [m.type for m in obj.modifiers]
        rot_deg = [round(math.degrees(a), 2) for a in obj.rotation_euler]
        scale = [round(float(s), 4) for s in obj.scale]

        object_reports.append({
            "name": obj.name,
            "type": obj.type,
            "location": [round(float(x), 4) for x in obj.matrix_world.translation],
            "rotation_deg": rot_deg,
            "scale": scale,
            "bbox_min": [round(float(x), 4) for x in obj_min],
            "bbox_max": [round(float(x), 4) for x in obj_max],
            "dimensions": [round(float(x), 4) for x in obj_size],
            "center": [round(float(x), 4) for x in obj_center],
            "vertices": n_verts,
            "edges": n_edges,
            "faces": n_faces,
            "triangles": n_tris,
            "materials": materials,
            "modifiers": modifiers,
            "non_manifold_edges": non_manifold_edges,
            "degenerate_faces": degenerate_faces,
            "loose_verts": loose_verts,
            "signed_volume": signed_volume,
        })

    if math.isfinite(all_min.x):
        size = all_max - all_min
        center = (all_min + all_max) * 0.5
        radius = max(size.length * 0.5, 1e-4)
    else:
        all_min = Vector((0, 0, 0))
        all_max = Vector((0, 0, 0))
        size = Vector((0, 0, 0))
        center = Vector((0, 0, 0))
        radius = 1.0

    # Check scene lights and cameras present before our harness adds any
    user_lights = [o.name for o in bpy.context.scene.objects if o.type == "LIGHT" and not o.hide_render]
    user_cameras = [o.name for o in bpy.context.scene.objects if o.type == "CAMERA"]

    scene_info = {
        "blender_version": ".".join(str(x) for x in bpy.app.version),
        "object_count": len(object_reports),
        "total_vertices": total_verts,
        "total_edges": total_edges,
        "total_faces": total_faces,
        "total_triangles": total_tris,
        "bbox_min": [round(float(x), 4) for x in all_min],
        "bbox_max": [round(float(x), 4) for x in all_max],
        "dimensions": [round(float(x), 4) for x in size],
        "center": [round(float(x), 4) for x in center],
        "bounding_radius": round(float(radius), 4),
        "user_lights": user_lights,
        "user_cameras": user_cameras,
        "objects": object_reports,
    }
    return scene_info, sample_points


def _collect_focus_points(
    objs: list[bpy.types.Object], focus_pattern: str, isolate: bool
) -> tuple[list[bpy.types.Object], list[Vector], Vector, Vector, float]:
    matched = [
        o for o in objs
        if fnmatch.fnmatch(o.name.lower(), focus_pattern.lower()) or focus_pattern.lower() in o.name.lower()
    ]
    if not matched:
        raise ValueError(
            f"No visible objects matched focus={focus_pattern!r}. "
            f"Available objects: {[o.name for o in objs]}"
        )
    if isolate:
        matched_set = set(matched)
        for o in objs:
            if o not in matched_set:
                o.hide_render = True
    focus_info, focus_pts = _inspect_scene(matched)
    c = Vector(focus_info["center"])
    sz = Vector(focus_info["dimensions"])
    r = float(focus_info["bounding_radius"])
    return matched, focus_pts, c, sz, r


def _mix_rgba_node(nt: bpy.types.NodeTree) -> tuple[Any, Any, Any, Any, Any]:
    """Create a Blender 4.x ShaderNodeMix (RGBA) and return (node, fac_in, a_in, b_in, res_out)."""
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    fac_in = mix.inputs[0]
    rgba_ins = [inp for inp in mix.inputs if inp.type == "RGBA"]
    rgba_outs = [out for out in mix.outputs if out.type == "RGBA"]
    return mix, fac_in, rgba_ins[0], rgba_ins[1], rgba_outs[0]


def _choose_grid_step(footprint: float) -> float:
    """Pick a clean metric grid spacing so ~6-10 cells span the model's footprint."""
    candidates = [0.005, 0.01, 0.02, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 25.0, 50.0, 100.0]
    target = max(footprint, 1e-4) / 6.0
    for c in candidates:
        if c >= target:
            return c
    return 100.0


def _setup_studio_world(scene: bpy.types.Scene, theme: str) -> None:
    """Build a procedural softbox studio dome world so both matte & metallic PBR models look great."""
    world = bpy.data.worlds.new("__BV_StudioWorld")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")

    # Configure studio sky gradient from ground (-1) -> horizon (0) -> overhead softbox (+1)
    # Using Generated Z: 0..1? Better: Normal Z is -1..+1, map -1..+1 -> 0..1
    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = -1.0
    map_r.inputs["From Max"].default_value = 1.0
    map_r.inputs["To Min"].default_value = 0.0
    map_r.inputs["To Max"].default_value = 1.0

    cr = ramp.color_ramp
    # Remove extra elements if any
    while len(cr.elements) > 2:
        cr.elements.remove(cr.elements[-1])

    if theme == "dark":
        cr.elements[0].position = 0.0
        cr.elements[0].color = (0.04, 0.045, 0.058, 1.0)
        cr.elements[1].position = 1.0
        cr.elements[1].color = (0.24, 0.27, 0.32, 1.0)
        e_mid = cr.elements.new(0.48)
        e_mid.color = (0.075, 0.085, 0.105, 1.0)
        e_soft = cr.elements.new(0.76)
        e_soft.color = (0.14, 0.16, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.50
    else:
        # Clean neutral light studio cyclorama — balanced contrast for rich PBR colors & soft shadows
        cr.elements[0].position = 0.0
        cr.elements[0].color = (0.38, 0.40, 0.44, 1.0)
        cr.elements[1].position = 1.0
        cr.elements[1].color = (0.86, 0.89, 0.93, 1.0)
        e_mid = cr.elements.new(0.48)
        e_mid.color = (0.56, 0.59, 0.64, 1.0)
        e_soft = cr.elements.new(0.75)
        e_soft.color = (0.72, 0.75, 0.80, 1.0)
        bg.inputs["Strength"].default_value = 0.58

    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def _setup_studio_lights(scene: bpy.types.Scene, center: Vector, radius: float, theme: str) -> list[bpy.types.Object]:
    """Scale-invariant 3-point studio area lighting (Key + Fill + Rim)."""
    # Hide existing scene lights so studio mode has predictable, balanced exposure
    for obj in scene.objects:
        if obj.type == "LIGHT" and not obj.get(HARNESS_TAG):
            obj.hide_render = True

    r = max(radius, 0.05)
    # Power scales with distance^2 so lighting is identical from 1cm to 100m!
    base_power = (r ** 2) * (88.0 if theme != "dark" else 115.0)

    rig = [
        # Key light: warm-neutral front-right-high
        ("__BV_KeyLight", Vector((2.6, -2.8, 3.2)) * r + center, base_power * 1.55, 1.5 * r, (1.0, 0.96, 0.91)),
        # Fill light: soft cool front-left
        ("__BV_FillLight", Vector((-3.0, -2.0, 1.8)) * r + center, base_power * 0.55, 2.4 * r, (0.86, 0.92, 1.0)),
        # Rim light: crisp back-top edge highlight
        ("__BV_RimLight", Vector((-1.4, 3.2, 2.8)) * r + center, base_power * 0.90, 1.4 * r, (0.94, 0.97, 1.0)),
    ]

    created = []
    for name, loc, energy, size, color in rig:
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj[HARNESS_TAG] = True
        lobj.location = loc
        direction = (center - loc).normalized()
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lobj)
        created.append(lobj)
    return created


def _create_ground_grid(
    scene: bpy.types.Scene,
    center: Vector,
    bbox_min: Vector,
    size: Vector,
    radius: float,
    theme: str,
) -> tuple[bpy.types.Object, float, float]:
    """Create a procedural metric Z=0 ground plane with subtle grid lines, red X / green Y axes,
    soft contact shadows, and radial edge fade into the studio background."""
    footprint = max(size.x, size.y, radius * 1.5, 0.1)
    grid_step = _choose_grid_step(footprint)

    # Anchor at Z=0 unless the entire model is far away from Z=0
    max_dim = max(size.x, size.y, size.z, 0.1)
    if abs(bbox_min.z) <= max_dim * 2.5:
        grid_z = 0.0
    else:
        grid_z = bbox_min.z

    plane_half = max(radius * 5.5, grid_step * 8.0)

    # Create a single clean quad mesh
    mesh = bpy.data.meshes.new("__BV_GroundGridMesh")
    cx, cy = center.x, center.y
    verts = [
        (cx - plane_half, cy - plane_half, grid_z - 1e-4),
        (cx + plane_half, cy - plane_half, grid_z - 1e-4),
        (cx + plane_half, cy + plane_half, grid_z - 1e-4),
        (cx - plane_half, cy + plane_half, grid_z - 1e-4),
    ]
    mesh.from_pydata(verts, [], [(0, 1, 2, 3)])
    mesh.update()

    plane_obj = bpy.data.objects.new("__BV_GroundGrid", mesh)
    plane_obj[HARNESS_TAG] = True
    scene.collection.objects.link(plane_obj)

    # Build procedural Cycles grid shader
    mat = bpy.data.materials.new("__BV_GroundGridMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_shader = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.90
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.12

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # Helper: compute minor grid mask along an axis: abs(fract(coord / step + 0.5) - 0.5) < half_thickness
    line_half = 0.018  # fraction of grid cell

    def _axis_grid_mask(coord_out):
        div = nt.nodes.new("ShaderNodeMath")
        div.operation = "DIVIDE"
        div.inputs[1].default_value = grid_step
        nt.links.new(coord_out, div.inputs[0])

        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        add.inputs[1].default_value = 0.5
        nt.links.new(div.outputs["Value"], add.inputs[0])

        fr = nt.nodes.new("ShaderNodeMath")
        fr.operation = "FRACT"
        nt.links.new(add.outputs["Value"], fr.inputs[0])

        sub = nt.nodes.new("ShaderNodeMath")
        sub.operation = "SUBTRACT"
        sub.inputs[1].default_value = 0.5
        nt.links.new(fr.outputs["Value"], sub.inputs[0])

        ab = nt.nodes.new("ShaderNodeMath")
        ab.operation = "ABSOLUTE"
        nt.links.new(sub.outputs["Value"], ab.inputs[0])

        lt = nt.nodes.new("ShaderNodeMath")
        lt.operation = "LESS_THAN"
        lt.inputs[1].default_value = line_half
        nt.links.new(ab.outputs["Value"], lt.inputs[0])
        return lt.outputs["Value"]

    gx = _axis_grid_mask(sep.outputs["X"])
    gy = _axis_grid_mask(sep.outputs["Y"])
    grid_mask = nt.nodes.new("ShaderNodeMath")
    grid_mask.operation = "MAXIMUM"
    nt.links.new(gx, grid_mask.inputs[0])
    nt.links.new(gy, grid_mask.inputs[1])

    # Axis highlight masks: Red X-axis (|Y| < axis_w) & Green Y-axis (|X| < axis_w)
    axis_w = grid_step * 0.032

    abs_y = nt.nodes.new("ShaderNodeMath")
    abs_y.operation = "ABSOLUTE"
    nt.links.new(sep.outputs["Y"], abs_y.inputs[0])
    x_axis_mask = nt.nodes.new("ShaderNodeMath")
    x_axis_mask.operation = "LESS_THAN"
    x_axis_mask.inputs[1].default_value = axis_w
    nt.links.new(abs_y.outputs["Value"], x_axis_mask.inputs[0])

    abs_x = nt.nodes.new("ShaderNodeMath")
    abs_x.operation = "ABSOLUTE"
    nt.links.new(sep.outputs["X"], abs_x.inputs[0])
    y_axis_mask = nt.nodes.new("ShaderNodeMath")
    y_axis_mask.operation = "LESS_THAN"
    y_axis_mask.inputs[1].default_value = axis_w
    nt.links.new(abs_x.outputs["Value"], y_axis_mask.inputs[0])

    # Palette
    if theme == "dark":
        floor_col = (0.11, 0.12, 0.145, 1.0)
        line_col = (0.24, 0.27, 0.33, 1.0)
        red_col = (0.72, 0.20, 0.20, 1.0)
        green_col = (0.20, 0.62, 0.28, 1.0)
    else:
        floor_col = (0.64, 0.66, 0.70, 1.0)
        line_col = (0.43, 0.46, 0.51, 1.0)
        red_col = (0.78, 0.22, 0.22, 1.0)
        green_col = (0.20, 0.62, 0.28, 1.0)

    _, fac1, a1, b1, res1 = _mix_rgba_node(nt)
    a1.default_value = floor_col
    b1.default_value = line_col
    nt.links.new(grid_mask.outputs["Value"], fac1)

    _, fac2, a2, b2, res2 = _mix_rgba_node(nt)
    b2.default_value = red_col
    nt.links.new(x_axis_mask.outputs["Value"], fac2)
    nt.links.new(res1, a2)

    _, fac3, a3, b3, res3 = _mix_rgba_node(nt)
    b3.default_value = green_col
    nt.links.new(y_axis_mask.outputs["Value"], fac3)
    nt.links.new(res2, a3)

    nt.links.new(res3, bsdf.inputs["Base Color"])

    # Radial smooth fade out so no hard plane boundary ever appears
    dist_node = nt.nodes.new("ShaderNodeVectorMath")
    dist_node.operation = "DISTANCE"
    dist_node.inputs[1].default_value = (cx, cy, grid_z)
    nt.links.new(geom.outputs["Position"], dist_node.inputs[0])

    fade_map = nt.nodes.new("ShaderNodeMapRange")
    fade_map.interpolation_type = "SMOOTHSTEP"
    fade_map.clamp = True
    fade_map.inputs["From Min"].default_value = plane_half * 0.38
    fade_map.inputs["From Max"].default_value = plane_half * 0.90
    fade_map.inputs["To Min"].default_value = 0.0  # 0 => opaque BSDF
    fade_map.inputs["To Max"].default_value = 1.0  # 1 => fully transparent
    nt.links.new(dist_node.outputs["Value"], fade_map.inputs["Value"])

    nt.links.new(fade_map.outputs["Result"], mix_shader.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix_shader.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix_shader.inputs[2])
    nt.links.new(mix_shader.outputs["Shader"], out.inputs["Surface"])

    plane_obj.data.materials.append(mat)
    return plane_obj, grid_step, grid_z


def _make_clay_ao_material(radius: float) -> bpy.types.Material:
    """Matte warm clay material enhanced with Cycles Ambient Occlusion for crisp silhouette/crevice inspection."""
    mat = bpy.data.materials.new("__BV_ClayAO")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.62
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = max(radius * 0.35, 0.05)

    # Darken crevices subtly while keeping bright clean clay highlights
    _, fac, a_in, b_in, res_out = _mix_rgba_node(nt)
    a_in.default_value = (0.34, 0.31, 0.29, 1.0)
    b_in.default_value = (0.82, 0.78, 0.74, 1.0)
    nt.links.new(ao.outputs["AO"], fac)
    nt.links.new(res_out, bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _make_wireframe_material(theme: str) -> bpy.types.Material:
    """Scale-independent pixel-width Cycles wireframe shader over clean shaded slate."""
    mat = bpy.data.materials.new("__BV_Wireframe")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.7

    wf = nt.nodes.new("ShaderNodeWireframe")
    wf.use_pixel_size = True
    wf.inputs["Size"].default_value = 1.55

    _, fac, a_in, b_in, res_out = _mix_rgba_node(nt)
    if theme == "dark":
        a_in.default_value = (0.14, 0.18, 0.24, 1.0)
        b_in.default_value = (0.30, 0.90, 1.00, 1.0)
    else:
        a_in.default_value = (0.83, 0.86, 0.90, 1.0)
        b_in.default_value = (0.04, 0.08, 0.16, 1.0)

    nt.links.new(wf.outputs["Fac"], fac)
    nt.links.new(res_out, bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _swap_materials(objs: list[bpy.types.Object], override_mat: bpy.types.Material) -> list[tuple[bpy.types.Object, list[Any]]]:
    """Temporarily replace materials on target objects without mutating the ground grid."""
    saved: list[tuple[bpy.types.Object, list[Any]]] = []
    for obj in objs:
        if not hasattr(obj, "data") or obj.data is None or not hasattr(obj.data, "materials"):
            continue
        prev = list(obj.data.materials)
        saved.append((obj, prev))
        obj.data.materials.clear()
        obj.data.materials.append(override_mat)
    return saved


def _restore_materials(saved: list[tuple[bpy.types.Object, list[Any]]]) -> None:
    for obj, prev in saved:
        obj.data.materials.clear()
        for m in prev:
            obj.data.materials.append(m)


def _camera_basis(az_deg: float, el_deg: float) -> tuple[Vector, Vector, Vector]:
    """Return orthonormal (right, up, forward) vectors for a camera at (az_deg, el_deg).

    forward points FROM camera TOWARD target.
    """
    if el_deg >= 89.5:
        forward = Vector((0.0, 0.0, -1.0))
        right = Vector((1.0, 0.0, 0.0))
        up = Vector((0.0, 1.0, 0.0))
        return right, up, forward
    if el_deg <= -89.5:
        forward = Vector((0.0, 0.0, 1.0))
        right = Vector((1.0, 0.0, 0.0))
        up = Vector((0.0, -1.0, 0.0))
        return right, up, forward

    az_r = math.radians(az_deg)
    el_r = math.radians(el_deg)
    cam_dir = Vector((
        math.sin(az_r) * math.cos(el_r),
        -math.cos(az_r) * math.cos(el_r),
        math.sin(el_r),
    )).normalized()
    forward = -cam_dir
    world_up = Vector((0.0, 0.0, 1.0))
    right = forward.cross(world_up).normalized()
    up = right.cross(forward).normalized()
    return right, up, forward


def _position_camera_tight(
    cam_obj: bpy.types.Object,
    target: Vector,
    sample_points: list[Vector],
    az_deg: float,
    el_deg: float,
    aspect: float,
    ortho: bool,
    lens_mm: float,
    fill_ratio: float,
    zoom: float,
) -> dict[str, Any]:
    """Place and orient camera so all sample_points fit tightly within `fill_ratio` of the frame."""
    right, up, forward = _camera_basis(az_deg, el_deg)

    cam_data = cam_obj.data
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.lens = lens_mm

    fov_x = 2.0 * math.atan(cam_data.sensor_width / (2.0 * lens_mm))
    tan_hx = math.tan(fov_x * 0.5)
    tan_hy = tan_hx / max(aspect, 1e-4)

    xs = []
    ys = []
    zs = []
    for p in sample_points:
        v = p - target
        xs.append(v.dot(right))
        ys.append(v.dot(up))
        zs.append(v.dot(forward))

    if not xs:
        xs, ys, zs = [-0.5, 0.5], [-0.5, 0.5], [-0.5, 0.5]

    # Center projection in screen X/Y so asymmetrical models sit centered in the panel
    cx_off = 0.5 * (min(xs) + max(xs))
    cy_off = 0.5 * (min(ys) + max(ys))
    aim_point = target + right * cx_off + up * cy_off

    # Recompute relative to aim_point
    req_d = 0.0
    max_abs_x = 0.0
    max_abs_y = 0.0
    min_z = float("inf")
    max_z = float("-inf")
    for p in sample_points:
        v = p - aim_point
        x = abs(v.dot(right))
        y = abs(v.dot(up))
        z = v.dot(forward)
        max_abs_x = max(max_abs_x, x)
        max_abs_y = max(max_abs_y, y)
        min_z = min(min_z, z)
        max_z = max(max_z, z)
        dx = x / max(tan_hx * fill_ratio, 1e-6) - z
        dy = y / max(tan_hy * fill_ratio, 1e-6) - z
        req_d = max(req_d, dx, dy)

    extent = max(max_abs_x, max_abs_y, (max_z - min_z) * 0.5, 0.05)
    if ortho:
        cam_data.type = "ORTHO"
        span_x = (2.0 * max_abs_x) / max(fill_ratio, 0.1)
        span_y = (2.0 * max_abs_y * aspect) / max(fill_ratio, 0.1)
        cam_data.ortho_scale = max(span_x, span_y, 0.05) / max(zoom, 0.05)
        dist = max(extent * 4.0, abs(min_z) + extent * 2.0)
    else:
        cam_data.type = "PERSP"
        dist = max(req_d, abs(min_z) + extent * 0.5, 0.05) / max(zoom, 0.05)

    cam_pos = aim_point - forward * dist
    cam_data.clip_start = max(dist * 0.001, 1e-4)
    cam_data.clip_end = max(dist * 50.0 + (max_z - min_z) * 10.0, 1000.0)

    cam_obj.matrix_world = Matrix((
        (right.x, up.x, -forward.x, cam_pos.x),
        (right.y, up.y, -forward.y, cam_pos.y),
        (right.z, up.z, -forward.z, cam_pos.z),
        (0.0,     0.0,  0.0,        1.0),
    ))

    # Compute exact 2D screen projections of world +X, +Y, +Z for the HUD axis triad
    axes_2d = {}
    for axis_name, vec in (("x", Vector((1, 0, 0))), ("y", Vector((0, 1, 0))), ("z", Vector((0, 0, 1)))):
        axes_2d[axis_name] = {
            "sx": round(float(vec.dot(right)), 4),
            "sy": round(float(vec.dot(up)), 4),
            "depth": round(float(vec.dot(forward)), 4),
        }

    return {
        "location": [round(float(x), 4) for x in cam_pos],
        "target": [round(float(x), 4) for x in aim_point],
        "distance": round(float(dist), 4),
        "ortho": ortho,
        "lens_mm": lens_mm,
        "axes_2d": axes_2d,
    }


def _configure_render_engine(scene: bpy.types.Scene, job: dict[str, Any]) -> str:
    engine = job.get("engine", "cycles").lower()
    res_x = int(job.get("width", 512))
    res_y = int(job.get("height", 512))
    samples = int(job.get("samples", 24))
    bg = job.get("background", "light").lower()

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if bg == "transparent" else "RGB"
    scene.render.film_transparent = (bg == "transparent")
    scene.render.use_persistent_data = True

    # Color management — avoid washed-out or blown highlights
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        try:
            scene.view_settings.view_transform = "Filmic"
        except Exception:
            pass
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass
    scene.view_settings.exposure = 0.0

    if engine == "workbench":
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "MATERIAL"
        scene.display.shading.show_cavity = True
        scene.display.shading.cavity_type = "BOTH"
        return "BLENDER_WORKBENCH"

    # Default: Pure headless Cycles CPU (zero X11/OpenGL needed, low RAM)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False

    # Enable denoising ONLY if this Blender build supports it (Debian builds often omit OIDN)
    available_denoisers = [i.identifier for i in scene.cycles.bl_rna.properties["denoiser"].enum_items]
    want_denoise = bool(job.get("denoise", True))
    if want_denoise and available_denoisers:
        scene.cycles.use_denoising = True
        if "OPENIMAGEDENOISE" in available_denoisers:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
    else:
        scene.cycles.use_denoising = False

    threads = int(job.get("threads", 0))
    if threads > 0:
        scene.render.threads_mode = "FIXED"
        scene.render.threads = threads
    else:
        scene.render.threads_mode = "AUTO"

    return "CYCLES"


def run_job(job_path: str) -> None:
    t_start = time.time()
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    result_path = Path(job["result_json"])
    result: dict[str, Any] = {"success": False, "views": []}

    try:
        load_meta = _load_source(job)
        result["load"] = load_meta
        scene = bpy.context.scene

        # Optional clean exports BEFORE adding harness lights/grid/cameras
        if job.get("save_blend"):
            blend_out = Path(job["save_blend"]).resolve()
            blend_out.parent.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
            result["saved_blend"] = str(blend_out)

        if job.get("export_glb"):
            glb_out = Path(job["export_glb"]).resolve()
            glb_out.parent.mkdir(parents=True, exist_ok=True)
            bpy.ops.export_scene.gltf(filepath=str(glb_out), export_format="GLB", use_visible=True)
            result["exported_glb"] = str(glb_out)

        objs = _get_visible_renderables()
        scene_info, sample_points = _inspect_scene(objs)
        result["scene"] = scene_info

        # Inspect-only mode: skip rendering completely
        if job.get("inspect_only", False):
            result["success"] = True
            result["timings"] = {
                "total_sec": round(time.time() - t_start, 3),
                "render_sec": 0.0,
            }
            result["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)
            result_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
            return

        # Framing target: full scene or focused subset
        target_center = Vector(scene_info["center"])
        target_size = Vector(scene_info["dimensions"])
        target_radius = float(scene_info["bounding_radius"])
        framing_points = sample_points
        focus_pattern = job.get("focus")
        if focus_pattern and objs:
            matched, framing_points, target_center, target_size, target_radius = _collect_focus_points(
                objs, focus_pattern, isolate=bool(job.get("isolate", False))
            )
            result["focus_matched"] = [o.name for o in matched]

        mode = job.get("mode", "studio").lower()
        bg = job.get("background", "light").lower()
        theme = "dark" if bg == "dark" else "light"

        engine_used = _configure_render_engine(scene, job)
        result["engine_used"] = engine_used

        # Lighting & world
        scene_had_lights = len(scene_info["user_lights"]) > 0
        if mode != "scene" or (not scene_had_lights and not job.get("strict_scene_lighting", False)):
            _setup_studio_world(scene, theme)
            _setup_studio_lights(scene, target_center, target_radius, theme)
            result["lighting"] = "studio_auto" if mode != "scene" else "studio_fallback_no_scene_lights"
        else:
            result["lighting"] = "scene_native"

        # Procedural metric Z=0 ground reference grid
        grid_obj = None
        grid_step = None
        grid_z = None
        if job.get("show_grid", True) and mode != "scene" and objs:
            grid_obj, grid_step, grid_z = _create_ground_grid(
                scene,
                center=Vector(scene_info["center"]),
                bbox_min=Vector(scene_info["bbox_min"]),
                size=Vector(scene_info["dimensions"]),
                radius=float(scene_info["bounding_radius"]),
                theme=theme,
            )
            result["grid_step"] = grid_step
            result["grid_z"] = round(float(grid_z), 4)

        # Pre-create override materials if needed
        clay_mat = _make_clay_ao_material(target_radius)
        wire_mat = _make_wireframe_material(theme)

        # Create dedicated harness camera
        cam_data = bpy.data.cameras.new("__BV_Camera")
        cam_obj = bpy.data.objects.new("__BV_Camera", cam_data)
        cam_obj[HARNESS_TAG] = True
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj

        views_dir = Path(job["views_dir"])
        views_dir.mkdir(parents=True, exist_ok=True)
        aspect = float(scene.render.resolution_x) / max(float(scene.render.resolution_y), 1.0)
        lens_mm = float(job.get("lens_mm", 52.0))
        fill_ratio = float(job.get("fill_ratio", 0.78))
        zoom = float(job.get("zoom", 1.0))
        ortho_flag = bool(job.get("ortho", False))

        view_specs = [_parse_view_spec(v) for v in job.get("views", ["iso_front", "front", "right", "top"])]
        t_render_start = time.time()

        for idx, vspec in enumerate(view_specs):
            v_style = vspec.get("style") or mode
            use_ortho = ortho_flag and bool(vspec.get("ortho_eligible", False))
            if job.get("force_ortho_all", False):
                use_ortho = True

            # Hide ground grid for bottom view and wireframe style
            if grid_obj is not None:
                hide_grid = (vspec["el"] <= -85.0) or (v_style == "wireframe")
                grid_obj.hide_render = hide_grid

            saved_mats = None
            if v_style == "clay":
                saved_mats = _swap_materials(objs, clay_mat)
            elif v_style == "wireframe":
                saved_mats = _swap_materials(objs, wire_mat)

            cam_meta = _position_camera_tight(
                cam_obj=cam_obj,
                target=target_center,
                sample_points=framing_points,
                az_deg=float(vspec["az"]),
                el_deg=float(vspec["el"]),
                aspect=aspect,
                ortho=use_ortho,
                lens_mm=lens_mm,
                fill_ratio=fill_ratio,
                zoom=zoom,
            )

            out_file = views_dir / f"{idx:02d}_{vspec['name']}.png"
            scene.render.filepath = str(out_file)
            tv0 = time.time()
            bpy.ops.render.render(write_still=True)
            tv_sec = round(time.time() - tv0, 3)

            if saved_mats is not None:
                _restore_materials(saved_mats)

            result["views"].append({
                "name": vspec["name"],
                "label": vspec["label"],
                "style": v_style,
                "az": vspec["az"],
                "el": vspec["el"],
                "path": str(out_file),
                "render_sec": tv_sec,
                "camera": cam_meta,
            })

        result["success"] = True
        result["timings"] = {
            "total_sec": round(time.time() - t_start, 3),
            "render_sec": round(time.time() - t_render_start, 3),
        }
        result["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)

    except Exception as exc:
        result["success"] = False
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["traceback"] = traceback.format_exc()
        result["timings"] = {"total_sec": round(time.time() - t_start, 3)}
        result_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        sys.stderr.write(result["traceback"] + "\n")
        sys.exit(1)

    result_path.write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    argv = sys.argv
    if "--" not in argv:
        sys.stderr.write("Usage: blender --background --python blender_harness.py -- <job.json>\n")
        sys.exit(2)
    extra = argv[argv.index("--") + 1:]
    if not extra:
        sys.stderr.write("Missing path to job JSON file.\n")
        sys.exit(2)
    run_job(extra[0])
