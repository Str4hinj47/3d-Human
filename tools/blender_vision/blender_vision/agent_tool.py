"""First-class Agent Mode tool declarations & executor for Arena.ai, OpenAI, Anthropic, and MCP hosts."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from .compositor import compose_comparison
from .runner import PRESETS, RenderConfig, inspect_model, render_model


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "render_blender_model",
        "description": (
            "Execute a Blender Python (.py) script (or open a .blend/.glb/.obj/.stl/.fbx/.ply 3D file) "
            "headlessly in the sandbox using Blender Cycles CPU, auto-frame the model, and render a "
            "multi-angle annotated screenshot contact sheet (with view badges, 3D RGB XYZ axis triads, "
            "Z=0 metric ground grid, dimensions, and automated geometry diagnostics) so the agent can "
            "visually inspect and iteratively refine its 3D models."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": (
                        "Path to a Blender Python script (.py) or 3D model file (.blend, .glb, .gltf, "
                        ".obj, .stl, .ply, .fbx). Provide either `source` or `code`."
                    ),
                },
                "code": {
                    "type": "string",
                    "description": (
                        "Inline Blender Python (`bpy`) script string to execute directly. "
                        "Alternative to passing a `source` file path."
                    ),
                },
                "output_dir": {
                    "type": "string",
                    "description": "Workspace directory to write contact_sheet.png, individual views, and report.json.",
                },
                "preset": {
                    "type": "string",
                    "enum": sorted(PRESETS.keys()),
                    "default": "quad",
                    "description": (
                        "Camera view preset: 'quad' (2x2: iso_front, front, right, top — fast default), "
                        "'inspect' (3x2: iso_front, iso_back, front, right, top, wireframe), "
                        "'turntable' (3x2: 360° every 60°), 'ortho6' (6 CAD orthographic sides), "
                        "'clay_wire' (studio + clay AO + wireframe + top), 'hero' (single 768x768 beauty shot)."
                    ),
                },
                "views": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Optional explicit list of views overriding `preset`. Named views: iso_front, iso_back, "
                        "iso_left, iso_right, front, back, left, right, top, bottom, wireframe, clay; "
                        "or custom 'az:el' / 'label=az:el' angles (e.g. '45:30', 'detail=-20:10:clay')."
                    ),
                },
                "mode": {
                    "type": "string",
                    "enum": ["studio", "clay", "wireframe", "scene"],
                    "default": "studio",
                    "description": (
                        "Shading/lighting mode: 'studio' (model materials + auto 3-point lighting + Z=0 grid), "
                        "'clay' (AO-shaded matte clay for silhouette checks), 'wireframe' (topology overlay), "
                        "'scene' (use lighting defined inside the script)."
                    ),
                },
                "focus": {
                    "type": "string",
                    "description": "Optional object name or glob pattern (e.g. '*Head*') to frame tightly for closeup inspection.",
                },
                "isolate": {
                    "type": "boolean",
                    "default": False,
                    "description": "When `focus` is set, hide non-matching objects during rendering.",
                },
                "zoom": {
                    "type": "number",
                    "default": 1.0,
                    "description": "Camera zoom multiplier (>1 zooms closer, <1 pulls back).",
                },
                "ortho": {
                    "type": "boolean",
                    "default": True,
                    "description": "Use true CAD orthographic projection for cardinal views (front/back/left/right/top/bottom); iso/turntable remain perspective.",
                },
                "width": {
                    "type": "integer",
                    "default": 512,
                    "description": "Per-panel render width in pixels (keep 384-768 for fast CPU sandbox renders).",
                },
                "height": {
                    "type": "integer",
                    "default": 512,
                    "description": "Per-panel render height in pixels.",
                },
                "samples": {
                    "type": "integer",
                    "default": 24,
                    "description": "Cycles CPU samples per pixel (16-24 for fast drafts, 32-48 for crisp previews).",
                },
                "background": {
                    "type": "string",
                    "enum": ["light", "dark", "transparent"],
                    "default": "light",
                    "description": "Studio backdrop theme.",
                },
                "show_grid": {
                    "type": "boolean",
                    "default": True,
                    "description": "Render metric Z=0 ground plane grid with Red +X / Green +Y axis lines.",
                },
                "save_blend": {
                    "type": "string",
                    "description": "Optional path to save the built Blender scene as a .blend file.",
                },
                "export_glb": {
                    "type": "string",
                    "description": "Optional path to export the model as a .glb file.",
                },
            },
        },
    },
    {
        "name": "inspect_3d_scene",
        "description": (
            "Fast geometry-only diagnostic inspection of a Blender .py script or 3D file (no image rendering). "
            "Returns exact dimensions, bounding box, per-object locations/scales/materials/triangles, and "
            "automated checks for floating parts, unapplied negative scale, inverted normals, or missing materials."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": "Path to .py script or .blend/.glb/.obj/.stl/.fbx/.ply file.",
                },
                "code": {
                    "type": "string",
                    "description": "Inline Blender Python (`bpy`) code string to inspect.",
                },
            },
        },
    },
    {
        "name": "compare_3d_renders",
        "description": (
            "Create a side-by-side BEFORE vs AFTER visual comparison PNG (with pixel-change diff heatmap) "
            "between two rendered screenshots so the agent can verify whether its 3D edits fixed visual bugs."
        ),
        "parameters": {
            "type": "object",
            "required": ["before_path", "after_path", "output_path"],
            "properties": {
                "before_path": {"type": "string", "description": "Path to the earlier render PNG."},
                "after_path": {"type": "string", "description": "Path to the updated render PNG."},
                "output_path": {"type": "string", "description": "Path to write the comparison PNG."},
                "label_before": {"type": "string", "default": "BEFORE"},
                "label_after": {"type": "string", "default": "AFTER"},
                "show_diff": {"type": "boolean", "default": True},
            },
        },
    },
]


def get_tool_schemas(fmt: str = "arena") -> list[dict[str, Any]]:
    """Return tool declarations formatted for 'arena', 'openai', 'anthropic', or 'mcp'."""
    fmt = fmt.lower()
    if fmt == "arena":
        return TOOL_SCHEMAS
    if fmt == "openai":
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in TOOL_SCHEMAS
        ]
    if fmt == "anthropic":
        return [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["parameters"],
            }
            for t in TOOL_SCHEMAS
        ]
    if fmt == "mcp":
        return [
            {
                "name": t["name"],
                "description": t["description"],
                "inputSchema": t["parameters"],
            }
            for t in TOOL_SCHEMAS
        ]
    raise ValueError(f"Unknown schema format: {fmt!r}. Choose arena, openai, anthropic, or mcp.")


def _encode_png_b64(path: str | Path) -> str:
    return base64.b64encode(Path(path).read_bytes()).decode("ascii")


def execute_tool_call(
    name: str,
    arguments: dict[str, Any],
    include_base64: bool = False,
) -> dict[str, Any]:
    """Dispatch an agent tool call and return structured JSON (+ optional base64 screenshot)."""
    args = dict(arguments or {})

    if name == "render_blender_model":
        cfg = RenderConfig(
            source=args.get("source"),
            code=args.get("code"),
            output_dir=args.get("output_dir"),
            preset=args.get("preset", "quad"),
            views=args.get("views"),
            mode=args.get("mode", "studio"),
            engine=args.get("engine", "cycles"),
            width=int(args.get("width", 512)),
            height=int(args.get("height", 512)),
            samples=int(args.get("samples", 24)),
            background=args.get("background", "light"),
            ortho=bool(args.get("ortho", True)),
            zoom=float(args.get("zoom", 1.0)),
            focus=args.get("focus"),
            isolate=bool(args.get("isolate", False)),
            show_grid=bool(args.get("show_grid", True)),
            save_blend=args.get("save_blend"),
            export_glb=args.get("export_glb"),
            timeout=int(args.get("timeout", 180)),
        )
        res = render_model(cfg)
        payload = res.to_dict()
        if include_base64 and res.success and res.contact_sheet_path and Path(res.contact_sheet_path).exists():
            payload["image_mime_type"] = "image/png"
            payload["image_base64"] = _encode_png_b64(res.contact_sheet_path)
        return payload

    if name == "inspect_3d_scene":
        res = inspect_model(
            source=args.get("source"),
            code=args.get("code"),
            output_dir=args.get("output_dir"),
        )
        return res.to_dict()

    if name == "compare_3d_renders":
        try:
            cmp_res = compose_comparison(
                before_path=args["before_path"],
                after_path=args["after_path"],
                output_path=args["output_path"],
                label_before=args.get("label_before", "BEFORE"),
                label_after=args.get("label_after", "AFTER"),
                show_diff=bool(args.get("show_diff", True)),
            )
            payload = {"success": True, **cmp_res}
            if include_base64 and Path(cmp_res["output_path"]).exists():
                payload["image_mime_type"] = "image/png"
                payload["image_base64"] = _encode_png_b64(cmp_res["output_path"])
            return payload
        except Exception as exc:
            return {"success": False, "error": f"{type(exc).__name__}: {exc}"}

    return {"success": False, "error": f"Unknown tool name: {name!r}"}
