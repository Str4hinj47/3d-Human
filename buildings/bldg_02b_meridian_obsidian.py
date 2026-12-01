#!/usr/bin/env python3
"""Building 02B — The Meridian Financial Center: Obsidian & Emerald Glass Variant (210 Meridian Plaza).

Architectural Material & Colorway Variant of Building 02 (all 12 real-world subsystems,
39,924 tris, 12-story + illuminated crown tower):
- Dark Obsidian Charcoal Travertine/Granite colonnade podium
- Deep Emerald-Teal solar-control curtain-wall vision glazing & dark obsidian shadow-box spandrels
- Brushed Silver-Titanium vertical solar fins & crown louvers
- Cool Ice-Blue LED crown frieze illumination
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.bldg_02_meridian_financial import build_meridian_financial


def apply_obsidian_emerald_variant() -> None:
    for mat in list(bpy.data.materials):
        if not mat.use_nodes:
            continue
        name = mat.name.lower()
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue

        inp = bsdf.inputs["Base Color"]

        # 1. Darken Roman travertine podium into sleek Obsidian Basalt/Granite
        if "travertine" in name:
            if inp.is_linked:
                link = inp.links[0]
                src = link.from_socket
                nt = mat.node_tree
                nt.links.remove(link)
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.inputs["Factor"].default_value = 0.88
                mix.inputs["B"].default_value = (0.20, 0.22, 0.25, 1.0)
                nt.links.new(src, mix.inputs["A"])
                nt.links.new(mix.outputs["Result"], inp)
            else:
                inp.default_value = (0.14, 0.15, 0.17, 1.0)

        # 2. Shift champagne-bronze solar fins & trim to Brushed Silver-Titanium
        elif "bronze" in name or "champagne" in name:
            if not inp.is_linked:
                inp.default_value = (0.72, 0.76, 0.80, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.92
            bsdf.inputs["Roughness"].default_value = 0.24

        # 3. Shift curtain-wall glass & spandrels to Deep Emerald-Teal
        elif "glass" in name or "spandrel" in name:
            if not inp.is_linked:
                if "spandrel" in name:
                    inp.default_value = (0.04, 0.14, 0.14, 1.0)
                else:
                    inp.default_value = (0.38, 0.78, 0.72, 1.0)

        # 4. Cool Ice-Blue LED crown frieze illumination
        elif "crown" in name and "led" in name:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (0.45, 0.82, 1.0, 1.0)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Building 02B: Meridian Obsidian & Emerald Variant")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)

    objs = build_meridian_financial()
    apply_obsidian_emerald_variant()
    print(f"[bldg_02b_meridian_obsidian] Built Obsidian & Emerald variant ({len(objs)} subsystems).")

    if args.export_blend:
        Path(args.export_blend).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(args.export_blend))
    if args.export_glb:
        Path(args.export_glb).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=str(args.export_glb),
            export_format="GLB",
            export_materials="EXPORT",
            export_texcoords=True,
            export_normals=True,
            export_apply=True,
        )


if __name__ == "__main__":
    main()
