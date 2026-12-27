"""Command-line interface for `blender-vision`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .agent_tool import get_tool_schemas
from .compositor import compose_comparison
from .mcp_server import serve_stdio
from .runner import PRESETS, RenderConfig, doctor, inspect_model, render_model


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="blender-vision",
        description="Headless 3D visual feedback tool for Arena.ai Agent Mode (Blender -> multi-angle screenshots).",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    # render
    pr = sub.add_parser("render", help="Render a .py Blender script or 3D file into multi-angle screenshots.")
    pr.add_argument("source", help="Path to .py, .blend, .glb, .gltf, .obj, .stl, .ply, .fbx (or '-' for stdin Python).")
    pr.add_argument("-o", "--output-dir", default=None, help="Output directory (default: ./renders/<name>).")
    pr.add_argument("--preset", choices=sorted(PRESETS.keys()), default="quad", help="View preset (default: quad).")
    pr.add_argument("--views", default=None, help="Comma-separated view list overriding --preset (e.g. iso_front,front,45:15,wireframe).")
    pr.add_argument("--mode", choices=["studio", "clay", "wireframe", "scene"], default="studio", help="Shading mode.")
    pr.add_argument("--engine", choices=["cycles", "workbench"], default="cycles", help="Render engine (default: cycles CPU).")
    pr.add_argument("--size", type=int, default=512, help="Square panel resolution (default: 512).")
    pr.add_argument("--width", type=int, default=None, help="Panel width override.")
    pr.add_argument("--height", type=int, default=None, help="Panel height override.")
    pr.add_argument("--samples", type=int, default=24, help="Cycles samples per pixel (default: 24).")
    pr.add_argument("--bg", choices=["light", "dark", "transparent"], default="light", help="Background theme.")
    pr.add_argument("--persp", action="store_true", help="Use perspective (instead of orthographic) on cardinal views.")
    pr.add_argument("--ortho", action="store_true", help="Use orthographic projection on cardinal views (default).")
    pr.add_argument("--lens", type=float, default=52.0, help="Camera focal length in mm (default: 52).")
    pr.add_argument("--zoom", type=float, default=1.0, help="Zoom factor (>1 closer, <1 further).")
    pr.add_argument("--focus", default=None, help="Object name or glob pattern to focus camera on.")
    pr.add_argument("--isolate", action="store_true", help="Hide non-focused objects when --focus is set.")
    pr.add_argument("--no-grid", action="store_true", help="Disable Z=0 reference ground grid.")
    pr.add_argument("--keep-default-cube", action="store_true", help="Do not auto-hide untouched startup Cube.")
    pr.add_argument("--annotate-views", action="store_true", help="Also draw badges/triad on individual view PNGs.")
    pr.add_argument("--save-blend", default=None, help="Save resulting Blender scene to .blend.")
    pr.add_argument("--export-glb", default=None, help="Export resulting 3D model to .glb.")
    pr.add_argument("--timeout", type=int, default=180, help="Subprocess timeout seconds (default: 180).")
    pr.add_argument("--json", dest="as_json", action="store_true", help="Print structured JSON result.")

    # inspect
    pi = sub.add_parser("inspect", help="Fast geometry & diagnostic inspection (no rendering).")
    pi.add_argument("source", help="Path to .py or 3D file (or '-' for stdin Python).")
    pi.add_argument("--json", dest="as_json", action="store_true", help="Print full JSON report.")

    # compare
    pc = sub.add_parser("compare", help="Side-by-side BEFORE vs AFTER visual diff of two PNG screenshots.")
    pc.add_argument("before", help="Earlier render PNG path.")
    pc.add_argument("after", help="Updated render PNG path.")
    pc.add_argument("-o", "--output", required=True, help="Output comparison PNG path.")
    pc.add_argument("--label-before", default="BEFORE")
    pc.add_argument("--label-after", default="AFTER")
    pc.add_argument("--no-diff", action="store_true", help="Omit pixel-diff heatmap panel.")
    pc.add_argument("--json", dest="as_json", action="store_true")

    # doctor
    pd = sub.add_parser("doctor", help="Check Blender & sandbox environment readiness.")
    pd.add_argument("--json", dest="as_json", action="store_true")

    # schema
    ps = sub.add_parser("schema", help="Print Agent Mode tool JSON schemas.")
    ps.add_argument("--format", choices=["arena", "openai", "anthropic", "mcp"], default="arena")

    # mcp
    sub.add_parser("mcp", help="Start stdio MCP (Model Context Protocol) server.")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        info = doctor()
        if args.as_json:
            print(json.dumps(info, indent=2))
        else:
            status = "READY" if info["ready"] else "NOT READY"
            print(f"[blender-vision doctor] Status: {status}")
            print(f"  Blender:    {info['blender_version'] or 'NOT FOUND'} ({info['blender_path'] or '-'})")
            print(f"  Cycles CPU: {info['cycles_cpu_available']} | OIDN Denoiser: {info['openimagedenoise_available']}")
            print(f"  Xvfb:       {info['xvfb_available']} | Pillow: {info['pillow_version']}")
            print(f"  Sandbox:    {info['cpu_count']} CPUs | {info['memory_mb']} MB RAM")
            if info.get("install_hint"):
                print(f"  Install:    {info['install_hint']}")
        return 0 if info["ready"] else 1

    if args.command == "schema":
        print(json.dumps(get_tool_schemas(args.format), indent=2))
        return 0

    if args.command == "mcp":
        serve_stdio()
        return 0

    if args.command == "compare":
        res = compose_comparison(
            before_path=args.before,
            after_path=args.after,
            output_path=args.output,
            label_before=args.label_before,
            label_after=args.label_after,
            show_diff=not args.no_diff,
        )
        if args.as_json:
            print(json.dumps({"success": True, **res}, indent=2))
        else:
            print(f"Comparison saved to: {res['output_path']} ({res['changed_percent']:.2f}% pixels changed)")
        return 0

    if args.command == "inspect":
        code = sys.stdin.read() if args.source == "-" else None
        src = None if args.source == "-" else args.source
        res = inspect_model(source=src, code=code)
        if args.as_json:
            print(json.dumps(res.to_dict(), indent=2))
        else:
            if res.success:
                print(res.summary_text)
            else:
                print(f"ERROR: {res.error}", file=sys.stderr)
                if res.traceback:
                    print(res.traceback, file=sys.stderr)
        return 0 if res.success else 1

    if args.command == "render":
        code = sys.stdin.read() if args.source == "-" else None
        src = None if args.source == "-" else args.source
        view_list = [v.strip() for v in args.views.split(",") if v.strip()] if args.views else None
        cfg = RenderConfig(
            source=src,
            code=code,
            output_dir=args.output_dir,
            preset=args.preset,
            views=view_list,
            mode=args.mode,
            engine=args.engine,
            width=args.width or args.size,
            height=args.height or args.size,
            samples=args.samples,
            background=args.bg,
            ortho=not args.persp,
            lens_mm=args.lens,
            zoom=args.zoom,
            focus=args.focus,
            isolate=args.isolate,
            show_grid=not args.no_grid,
            keep_default_cube=args.keep_default_cube,
            annotate_individual=args.annotate_views,
            save_blend=args.save_blend,
            export_glb=args.export_glb,
            timeout=args.timeout,
        )
        res = render_model(cfg)
        if args.as_json:
            print(json.dumps(res.to_dict(), indent=2))
        else:
            if res.success:
                print(res.summary_text)
                print(f"\n-> Open in Arena viewer or inspect with read_file: {res.contact_sheet_path}")
            else:
                print(f"ERROR: {res.error}", file=sys.stderr)
                if res.traceback:
                    print(res.traceback, file=sys.stderr)
        return 0 if res.success else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
