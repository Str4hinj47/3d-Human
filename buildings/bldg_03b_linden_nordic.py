#!/usr/bin/env python3
"""Building 03B — The Linden Courtyard Flats: Nordic Slate & Pale Birch Variant (320 Linden Row).

Architectural Material & Colorway Variant of Building 03 (all 12 real-world subsystems,
50,382 tris, 6-story + penthouse setback U-courtyard residential block):
- Cool Nordic Slate-Blue fluted rainscreen panels (replacing warm terracotta)
- Pale Blonde Scandinavian Birch courtyard timber & balcony soffits
- Matte Black anodized window frames & perforated sun-louvers
- Light architectural white-concrete ground podium
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.bldg_03_linden_courtyard import build_linden_courtyard_flats
from buildings.shared.arch_builder import ArchMaterialLibrary
from buildings.shared.pbr_textures import ensure_all_textures


def apply_nordic_slate_variant() -> None:
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    lib = ArchMaterialLibrary(tex_dir)
    nordic_slate = lib.textured_pbr(
        "Mat_Nordic_Slate_Rainscreen",
        "precast_panel_albedo.png",
        "terracotta_rainscreen_normal.png",
        "terracotta_rainscreen_rough.png",
        normal_strength=1.15,
        tint=(0.44, 0.56, 0.66, 1.0),
    )
    pale_birch = lib.textured_pbr(
        "Mat_Pale_Blonde_Birch",
        "limestone_fluted_albedo.png",
        "cedar_planks_normal.png",
        "cedar_planks_rough.png",
        normal_strength=0.90,
        tint=(0.95, 0.88, 0.72, 1.0),
    )

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for idx, slot in enumerate(obj.material_slots):
            if not slot.material:
                continue
            n = slot.material.name.lower()
            if "terracotta" in n:
                obj.material_slots[idx].material = nordic_slate
            elif "cedar" in n:
                obj.material_slots[idx].material = pale_birch

    for mat in list(bpy.data.materials):
        if not mat.use_nodes:
            continue
        name = mat.name.lower()
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        inp = bsdf.inputs["Base Color"]
        if ("bronze" in name or "corten" in name) and not inp.is_linked:
            inp.default_value = (0.09, 0.10, 0.11, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.78
            bsdf.inputs["Roughness"].default_value = 0.36


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Building 03B: Linden Nordic Slate & Birch Variant")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)

    objs = build_linden_courtyard_flats()
    apply_nordic_slate_variant()
    print(f"[bldg_03b_linden_nordic] Built Nordic Slate & Birch variant ({len(objs)} subsystems).")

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
