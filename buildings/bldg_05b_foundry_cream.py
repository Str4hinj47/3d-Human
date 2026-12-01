#!/usr/bin/env python3
"""Building 05B — Foundry Works No. 4: Cream-City Brick & Verdigris Copper Variant (524 Foundry Row).

Architectural Material & Colorway Variant of Building 05 (all 12 real-world subsystems,
7,994 tris, 26.0 m x 18.0 m x 24.30 m):
- Heritage Milwaukee/Chicago Cream-City Yellow-Buff Brick walls & boiler chimney
- Heritage Forest-Green Cast-Iron structural pilasters, factory sash & fire escape
- Patinated Verdigris Copper water tower roof cap & parapet coping
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.bldg_05_foundry_works import build_foundry_works
from buildings.shared.arch_builder import ArchMaterialLibrary
from buildings.shared.pbr_textures import ensure_all_textures


def apply_cream_brick_variant() -> None:
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    lib = ArchMaterialLibrary(tex_dir)

    cream_brick = lib.textured_pbr(
        "Mat_CreamCity_Buff_Brick",
        "limestone_fluted_albedo.png",
        "foundry_brick_normal.png",
        "foundry_brick_rough.png",
        normal_strength=1.20,
        tint=(0.88, 0.80, 0.60, 1.0),
    )
    copper_patina = lib.textured_pbr(
        "Mat_Foundry_Copper_Patina",
        "copper_patina_albedo.png",
        "copper_patina_normal.png",
        "copper_patina_rough.png",
        metallic=0.68,
        normal_strength=1.20,
    )

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for idx, slot in enumerate(obj.material_slots):
            if not slot.material:
                continue
            n = slot.material.name.lower()
            if "foundry_soot_brick" in n:
                obj.material_slots[idx].material = cream_brick
            elif "terracotta_parapet_coping" in n:
                obj.material_slots[idx].material = copper_patina

    for mat in list(bpy.data.materials):
        if not mat.use_nodes:
            continue
        n = mat.name.lower()
        bsdf = next((nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        inp = bsdf.inputs["Base Color"]
        if "black_cast_iron" in n and not inp.is_linked:
            inp.default_value = (0.08, 0.19, 0.14, 1.0)  # Heritage Forest-Green Cast Iron


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Building 05B: Foundry Works Cream-City Brick Variant")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)

    objs = build_foundry_works()
    apply_cream_brick_variant()
    print(f"[bldg_05b_foundry_cream] Built Cream-City Brick & Forest-Green Iron variant ({len(objs)} subsystems).")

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
