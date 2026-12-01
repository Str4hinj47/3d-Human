"""End-to-end automated test suite for `blender_vision`."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from blender_vision import (
    RenderConfig,
    compose_comparison,
    doctor,
    execute_tool_call,
    get_tool_schemas,
    inspect_model,
    render_model,
)


ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


class TestBlenderVision(unittest.TestCase):
    def test_01_doctor_ready(self) -> None:
        info = doctor()
        self.assertTrue(info["ready"], f"Sandbox not ready: {info}")
        self.assertTrue(info["cycles_cpu_available"])
        self.assertIsNotNone(info["blender_path"])

    def test_02_inspect_broken_vs_fixed_diagnostics(self) -> None:
        broken = inspect_model(source=EXAMPLES / "broken_chair.py")
        self.assertTrue(broken.success, broken.error)
        codes = {i["code"] for i in broken.diagnostics["issues"]}
        self.assertIn("FLOATING_ABOVE_GROUND", codes)
        self.assertIn("NEGATIVE_SCALE", codes)
        self.assertIn("INVERTED_NORMALS", codes)
        self.assertIn("MISSING_MATERIALS", codes)
        self.assertIn("DETACHED_FLOATING_PARTS", codes)

        fixed = inspect_model(source=EXAMPLES / "fixed_chair.py")
        self.assertTrue(fixed.success, fixed.error)
        self.assertEqual(fixed.diagnostics["status"], "ok", fixed.diagnostics)

    def test_03_inline_code_and_auto_hide_default_cube(self) -> None:
        # Script adds a sphere WITHOUT deleting Blender's startup default Cube
        code = """
import bpy
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(0, 0, 0.5))
obj = bpy.context.active_object
obj.name = "MySphere"
mat = bpy.data.materials.new("BlueMat")
mat.use_nodes = True
mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.1, 0.3, 0.9, 1.0)
obj.data.materials.append(mat)
"""
        with tempfile.TemporaryDirectory() as td:
            res = render_model(
                RenderConfig(
                    code=code,
                    output_dir=td,
                    views=["iso_front", "45:15:clay"],
                    width=256,
                    height=256,
                    samples=8,
                    save_blend=Path(td) / "sphere.blend",
                    export_glb=Path(td) / "sphere.glb",
                )
            )
            self.assertTrue(res.success, res.error)
            self.assertTrue(res.report["load"]["hid_untouched_default_cube"])
            obj_names = [o["name"] for o in res.report["scene"]["objects"]]
            self.assertEqual(obj_names, ["MySphere"])
            self.assertTrue(Path(res.contact_sheet_path).is_file())
            self.assertEqual(len(res.view_paths), 2)
            with Image.open(res.contact_sheet_path) as im:
                self.assertGreater(im.width, 500)

            # Verify .blend and .glb files can also be rendered directly!
            res_blend = render_model(
                RenderConfig(
                    source=Path(td) / "sphere.blend",
                    output_dir=Path(td) / "from_blend",
                    views=["front"],
                    width=192,
                    height=192,
                    samples=8,
                )
            )
            self.assertTrue(res_blend.success, res_blend.error)
            self.assertEqual(res_blend.report["scene"]["object_count"], 1)

            res_glb = render_model(
                RenderConfig(
                    source=Path(td) / "sphere.glb",
                    output_dir=Path(td) / "from_glb",
                    views=["iso_front"],
                    width=192,
                    height=192,
                    samples=8,
                )
            )
            self.assertTrue(res_glb.success, res_glb.error)
            self.assertEqual(res_glb.report["scene"]["object_count"], 1)

    def test_04_script_error_captured_cleanly(self) -> None:
        bad_code = "import bpy\n1 / 0\n"
        with tempfile.TemporaryDirectory() as td:
            res = inspect_model(code=bad_code, output_dir=td)
            self.assertFalse(res.success)
            self.assertIn("ZeroDivisionError", res.error or "")
            self.assertIn("ZeroDivisionError", res.traceback or "")

    def test_05_focus_isolate_and_compare(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r1 = render_model(
                RenderConfig(
                    source=EXAMPLES / "broken_chair.py",
                    output_dir=Path(td) / "r1",
                    views=["iso_front"],
                    focus="Chair_Seat",
                    isolate=True,
                    width=256,
                    height=256,
                    samples=8,
                )
            )
            self.assertTrue(r1.success, r1.error)
            self.assertEqual(r1.report["focus_matched"], ["Chair_Seat"])

            r2 = render_model(
                RenderConfig(
                    source=EXAMPLES / "fixed_chair.py",
                    output_dir=Path(td) / "r2",
                    views=["iso_front"],
                    width=256,
                    height=256,
                    samples=8,
                )
            )
            self.assertTrue(r2.success, r2.error)

            cmp_out = Path(td) / "cmp.png"
            cmp_res = compose_comparison(r1.contact_sheet_path, r2.contact_sheet_path, cmp_out)
            self.assertTrue(cmp_out.is_file())
            self.assertGreater(cmp_res["changed_percent"], 0.1)

    def test_06_agent_tool_schemas_and_dispatch(self) -> None:
        for fmt in ("arena", "openai", "anthropic", "mcp"):
            schemas = get_tool_schemas(fmt)
            self.assertEqual(len(schemas), 3)

        with tempfile.TemporaryDirectory() as td:
            out = execute_tool_call(
                "render_blender_model",
                {
                    "code": "import bpy\nbpy.ops.mesh.primitive_monkey_add(location=(0, 0, 1))",
                    "output_dir": td,
                    "views": ["iso_front"],
                    "width": 192,
                    "height": 192,
                    "samples": 8,
                },
                include_base64=True,
            )
            self.assertTrue(out["success"], out.get("error"))
            self.assertEqual(out["image_mime_type"], "image/png")
            raw_png = base64.b64decode(out["image_base64"])
            self.assertTrue(raw_png.startswith(b"\x89PNG"))

    def test_07_mcp_stdio_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "render_blender_model",
                        "arguments": {
                            "code": "import bpy\nbpy.ops.mesh.primitive_cone_add(location=(0, 0, 1))",
                            "output_dir": td,
                            "views": ["iso_front"],
                            "width": 160,
                            "height": 160,
                            "samples": 6,
                        },
                    },
                },
            ]
            stdin_payload = "\n".join(json.dumps(r) for r in requests) + "\n"
            proc = subprocess.run(
                [sys.executable, "-m", "blender_vision", "mcp"],
                input=stdin_payload,
                text=True,
                capture_output=True,
                timeout=60,
                check=True,
            )
            responses = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
            self.assertEqual(len(responses), 3)
            self.assertEqual(responses[0]["result"]["serverInfo"]["name"], "blender-vision")
            self.assertEqual(len(responses[1]["result"]["tools"]), 3)
            call_res = responses[2]["result"]
            self.assertFalse(call_res["isError"])
            types = [c["type"] for c in call_res["content"]]
            self.assertIn("image", types)
            self.assertIn("text", types)


if __name__ == "__main__":
    unittest.main(verbosity=2)
