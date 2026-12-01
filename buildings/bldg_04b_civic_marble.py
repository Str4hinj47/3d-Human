#!/usr/bin/env python3
"""Building 04B — Central Civic Athenaeum & Metro Hub: White Marble & Charcoal Zinc Variant.

Architectural Material & Colorway Variant of Building 04 (all 12 real-world subsystems,
17,322 tris, 32.0 m x 22.0 m x 18.60 m):
- Bright White Carrara Marble fluted colonnade, pylons & entablature
- Architectural Charcoal Standing-Seam Zinc sawtooth skylight roof & parapet coping
- Warm Polished Brass brise-soleil sunshade fins & crimson/gold civic banners
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.bldg_04_civic_athenaeum import build_civic_athenaeum
from buildings.shared.arch_builder import ArchMaterialLibrary
from buildings.shared.pbr_textures import ensure_all_textures


def apply_marble_zinc_variant() -> None:
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    lib = ArchMaterialLibrary(tex_dir)

    white_marble = lib.textured_pbr(
        "Mat_Carrara_White_Marble",
        "ceramic_tile_albedo.png",
        "limestone_fluted_normal.png",
        "limestone_fluted_rough.png",
        normal_strength=0.85,
        tint=(0.98, 0.98, 0.99, 1.0),
    )
    charcoal_zinc = lib.textured_pbr(
        "Mat_Charcoal_StandingSeam_Zinc",
        "corrugated_steel_albedo.png",
        "copper_patina_normal.png",
        "copper_patina_rough.png",
        metallic=0.78,
        normal_strength=1.15,
        tint=(0.24, 0.26, 0.30, 1.0),
    )

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for idx, slot in enumerate(obj.material_slots):
            if not slot.material:
                continue
            n = slot.material.name.lower()
            if "limestone" in n:
                obj.material_slots[idx].material = white_marble
            elif "copper_patina" in n or "standingseam_copper" in n:
                obj.material_slots[idx].material = charcoal_zinc

    for mat in list(bpy.data.materials):
        if not mat.use_nodes:
            continue
        n = mat.name.lower()
        bsdf = next((nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        inp = bsdf.inputs["Base Color"]
        if "banner_navy" in n and not inp.is_linked:
            inp.default_value = (0.56, 0.08, 0.12, 1.0)  # Crimson civic banners
        elif "bronze_fins" in n and not inp.is_linked:
            inp.default_value = (0.76, 0.58, 0.24, 1.0)  # Polished brass sunshade fins


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Building 04B: Civic Athenaeum Marble & Zinc Variant")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)

    objs = build_civic_athenaeum()
    apply_marble_zinc_variant()
    print(f"[bldg_04b_civic_marble] Built White Marble & Charcoal Zinc variant ({len(objs)} subsystems).")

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
