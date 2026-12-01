"""Automated 3D geometry & scene sanity checks tailored to LLM-authored Blender code."""

from __future__ import annotations

import math
from typing import Any


def _aabb_gap(a_min: list[float], a_max: list[float], b_min: list[float], b_max: list[float]) -> float:
    """Euclidean distance between two axis-aligned bounding boxes (0.0 if overlapping or touching)."""
    dx = max(0.0, a_min[0] - b_max[0], b_min[0] - a_max[0])
    dy = max(0.0, a_min[1] - b_max[1], b_min[1] - a_max[1])
    dz = max(0.0, a_min[2] - b_max[2], b_min[2] - a_max[2])
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def analyze_scene(scene: dict[str, Any], mode: str = "studio") -> dict[str, Any]:
    """Inspect scene metadata from `blender_harness.py` and return structured diagnostics."""
    issues: list[dict[str, Any]] = []
    objs = scene.get("objects", [])
    dims = scene.get("dimensions", [0.0, 0.0, 0.0])
    bbox_min = scene.get("bbox_min", [0.0, 0.0, 0.0])
    bbox_max = scene.get("bbox_max", [0.0, 0.0, 0.0])
    center = scene.get("center", [0.0, 0.0, 0.0])
    max_dim = max(dims) if dims else 0.0
    total_tris = int(scene.get("total_triangles", 0))

    if len(objs) == 0:
        issues.append({
            "severity": "error",
            "code": "EMPTY_SCENE",
            "message": "No visible renderable objects found in scene.",
            "objects": [],
            "fix_hint": "Ensure objects are linked to bpy.context.scene.collection and hide_render=False.",
        })
        return {"status": "error", "error_count": 1, "warning_count": 0, "issues": issues}

    if total_tris == 0:
        issues.append({
            "severity": "error",
            "code": "ZERO_TRIANGLES",
            "message": "Scene objects have 0 rendered triangles.",
            "objects": [o["name"] for o in objs],
            "fix_hint": "Check mesh creation, curve bevel/extrude depth, or modifier outputs.",
        })

    # 1. Scale / sizing sanity
    if max_dim > 0:
        if max_dim < 0.01:
            issues.append({
                "severity": "warning",
                "code": "TINY_SCALE",
                "message": f"Model is very small (max dimension {max_dim:.4f}m).",
                "objects": [],
                "fix_hint": "Check whether dimensions were entered in millimeters instead of meters.",
            })
        elif max_dim > 500.0:
            issues.append({
                "severity": "warning",
                "code": "HUGE_SCALE",
                "message": f"Model is very large (max dimension {max_dim:.1f}m).",
                "objects": [],
                "fix_hint": "Verify unit scale; Blender uses 1 unit = 1 meter.",
            })

    # 2. Grounding relative to Z=0
    height = dims[2] if len(dims) == 3 else 0.0
    ground_tol = max(height * 0.03, 0.01)
    if height > 1e-4:
        if bbox_min[2] > ground_tol:
            issues.append({
                "severity": "warning",
                "code": "FLOATING_ABOVE_GROUND",
                "message": f"Model bottom sits {bbox_min[2]:.3f}m above Z=0.",
                "objects": [],
                "fix_hint": f"Shift objects by Z={-bbox_min[2]:.4f} if the model should rest on the ground plane.",
            })
        elif bbox_min[2] < -ground_tol and bbox_max[2] > ground_tol:
            # Partly below Z=0 (only warn if clearly not centered symmetrically around 0, or note it)
            if abs(center[2]) > ground_tol:
                issues.append({
                    "severity": "info",
                    "code": "PARTIALLY_BELOW_GROUND",
                    "message": f"Model extends {abs(bbox_min[2]):.3f}m below Z=0 (min_z={bbox_min[2]:.3f}m).",
                    "objects": [],
                    "fix_hint": "Translate upward so min_z == 0 if you want it resting on the Z=0 floor.",
                })
        elif bbox_max[2] < -ground_tol:
            issues.append({
                "severity": "warning",
                "code": "COMPLETELY_BELOW_GROUND",
                "message": f"Entire model sits below Z=0 (max_z={bbox_max[2]:.3f}m).",
                "objects": [],
                "fix_hint": f"Translate objects upward by Z={-bbox_min[2]:.4f}.",
            })

    # 3. Off-origin XY check
    xy_offset = math.hypot(center[0], center[1])
    if max_dim > 1e-4 and xy_offset > max(max_dim * 1.25, 1.0):
        issues.append({
            "severity": "warning",
            "code": "OFF_ORIGIN",
            "message": f"Model XY center is ({center[0]:.2f}, {center[1]:.2f}), {xy_offset:.2f}m from origin.",
            "objects": [],
            "fix_hint": "Center the model near (0, 0) in XY for cleaner exports and rigging.",
        })

    # 4. Per-object checks
    neg_scale_objs: list[str] = []
    no_mat_objs: list[str] = []
    inverted_normal_objs: list[str] = []
    degen_objs: list[str] = []
    non_manifold_objs: list[str] = []

    for o in objs:
        name = o["name"]
        sc = o.get("scale", [1.0, 1.0, 1.0])
        if any(s < 0 for s in sc):
            neg_scale_objs.append(name)
        if not o.get("materials"):
            no_mat_objs.append(name)
        sv = o.get("signed_volume")
        if sv is not None and sv < -1e-6:
            inverted_normal_objs.append(name)
        if o.get("degenerate_faces", 0) > 0:
            degen_objs.append(f"{name} ({o['degenerate_faces']})")
        if o.get("non_manifold_edges", 0) > 0 and o.get("faces", 0) > 0:
            # Open thin shells can be intentional, so only report as info unless extreme
            non_manifold_objs.append(f"{name} ({o['non_manifold_edges']})")

    if neg_scale_objs:
        issues.append({
            "severity": "warning",
            "code": "NEGATIVE_SCALE",
            "message": f"Unapplied negative scale on {len(neg_scale_objs)} object(s): {', '.join(neg_scale_objs[:5])}.",
            "objects": neg_scale_objs,
            "fix_hint": "Call bpy.ops.object.transform_apply(scale=True) and recalculate normals outside.",
        })

    if inverted_normal_objs:
        issues.append({
            "severity": "warning",
            "code": "INVERTED_NORMALS",
            "message": f"Negative signed volume (inverted face normals) on: {', '.join(inverted_normal_objs[:5])}.",
            "objects": inverted_normal_objs,
            "fix_hint": "In Edit Mode run bpy.ops.mesh.normals_make_consistent(inside=False).",
        })

    if no_mat_objs:
        issues.append({
            "severity": "warning",
            "code": "MISSING_MATERIALS",
            "message": f"{len(no_mat_objs)}/{len(objs)} object(s) have no material assigned: {', '.join(no_mat_objs[:5])}.",
            "objects": no_mat_objs,
            "fix_hint": "Assign a Principled BSDF material via obj.data.materials.append(mat).",
        })

    if degen_objs:
        issues.append({
            "severity": "info",
            "code": "DEGENERATE_FACES",
            "message": f"Zero-area faces detected on: {', '.join(degen_objs[:5])}.",
            "objects": degen_objs,
            "fix_hint": "Run bmesh.ops.dissolve_degenerate or merge_by_distance to clean geometry.",
        })

    # 5. Disconnected / floating parts check (when scene has >=2 objects)
    if len(objs) >= 2 and max_dim > 1e-4:
        gap_tol = max(max_dim * 0.025, 0.015)
        detached: list[tuple[str, float]] = []
        for i, oi in enumerate(objs):
            min_gap = float("inf")
            for j, oj in enumerate(objs):
                if i == j:
                    continue
                g = _aabb_gap(oi["bbox_min"], oi["bbox_max"], oj["bbox_min"], oj["bbox_max"])
                if g < min_gap:
                    min_gap = g
            if min_gap > gap_tol:
                detached.append((oi["name"], min_gap))
        if detached:
            desc = ", ".join(f"{n} (gap {g:.3f}m)" for n, g in detached[:4])
            issues.append({
                "severity": "warning",
                "code": "DETACHED_FLOATING_PARTS",
                "message": f"{len(detached)} object(s) detached from rest of model: {desc}.",
                "objects": [n for n, _ in detached],
                "fix_hint": "Inspect coordinates/Z-offsets; connect floating parts or check parent transforms.",
            })

    # 6. Scene lighting check
    if mode == "scene" and len(scene.get("user_lights", [])) == 0:
        issues.append({
            "severity": "warning",
            "code": "NO_SCENE_LIGHTS",
            "message": "Scene defines 0 lights (auto studio lighting fallback was used).",
            "objects": [],
            "fix_hint": "Add AREA, SUN, or POINT lights if you intend to render with scene lighting.",
        })

    # 7. High poly check
    if total_tris > 250000:
        issues.append({
            "severity": "info",
            "code": "HIGH_POLY_COUNT",
            "message": f"High triangle count ({total_tris:,} tris) may slow CPU sandbox renders.",
            "objects": [],
            "fix_hint": "Consider lowering Subdivision levels during iterative drafting.",
        })

    error_count = sum(1 for x in issues if x["severity"] == "error")
    warning_count = sum(1 for x in issues if x["severity"] == "warning")
    status = "error" if error_count > 0 else ("warning" if warning_count > 0 else "ok")

    return {
        "status": status,
        "error_count": error_count,
        "warning_count": warning_count,
        "info_count": sum(1 for x in issues if x["severity"] == "info"),
        "issues": issues,
    }


def format_llm_summary(report: dict[str, Any]) -> str:
    """Produce a compact, high-signal text summary optimized for Vision LLM context windows."""
    scene = report.get("scene", {})
    diag = report.get("diagnostics", {})
    dims = scene.get("dimensions", [0, 0, 0])
    bmin = scene.get("bbox_min", [0, 0, 0])
    bmax = scene.get("bbox_max", [0, 0, 0])
    lines = []

    src = report.get("load", {}).get("source", "unknown")
    lines.append(f"Blender Vision Report: {src}")
    lines.append(
        f"Geometry: {scene.get('object_count', 0)} objects | "
        f"{scene.get('total_triangles', 0):,} tris | "
        f"{scene.get('total_vertices', 0):,} verts"
    )
    lines.append(
        f"Dimensions (W x D x H): {dims[0]:.3f}m x {dims[1]:.3f}m x {dims[2]:.3f}m | "
        f"Z range: [{bmin[2]:.3f}, {bmax[2]:.3f}]m"
    )
    if report.get("grid_step"):
        lines.append(f"Ground Grid: {report['grid_step']}m spacing at Z={report.get('grid_z', 0.0)}m (Red=+X, Green=+Y)")

    if report.get("contact_sheet"):
        lines.append(f"Contact Sheet: {report['contact_sheet']}")
    views = report.get("views", [])
    if views:
        v_names = ", ".join(v["name"] for v in views)
        timings = report.get("timings", {})
        lines.append(
            f"Views ({len(views)}): {v_names} | "
            f"Time: {timings.get('total_sec', '?')}s | Peak RAM: {report.get('peak_rss_mb', '?')} MB"
        )

    issues = diag.get("issues", [])
    if issues:
        lines.append(f"Diagnostics ({diag.get('status', 'ok').upper()}):")
        for item in issues:
            tag = item["severity"].upper()
            lines.append(f"  [{tag}] {item['code']}: {item['message']}")
            if item.get("fix_hint"):
                lines.append(f"      -> Fix: {item['fix_hint']}")
    else:
        lines.append("Diagnostics (OK): No geometry or grounding issues detected.")

    objs = scene.get("objects", [])
    if objs:
        lines.append("Objects:")
        for o in objs[:20]:
            d = o["dimensions"]
            c = o["center"]
            mats = ", ".join(o["materials"]) if o["materials"] else "NONE"
            lines.append(
                f"  - {o['name']} ({o['type']}): dim=({d[0]:.2f},{d[1]:.2f},{d[2]:.2f})m "
                f"center=({c[0]:.2f},{c[1]:.2f},{c[2]:.2f}) tris={o['triangles']} mat=[{mats}]"
            )
        if len(objs) > 20:
            lines.append(f"  ... and {len(objs) - 20} more objects (see report.json)")

    return "\n".join(lines)
