#!/usr/bin/env python3
"""Building 08B — The Orpheum Theater: Midnight Cobalt & Chrome Streamline Moderne Variant.

Second version of Building 08 (all 12 real-world subsystems, 24.0 m x 22.0 m x 22.80 m):
- Sleek Midnight Cobalt-Navy enamel marquee, blade tower & vertical flutes
- Brushed Silver-Chrome Streamline Moderne trim & box-office crown
- Cool Silver-White architectural ceramic facade & charcoal stage fly-tower
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.bldg_08_orpheum_theater import build_orpheum_theater
from buildings.shared.arch_builder import ArchMaterialLibrary
from buildings.shared.pbr_textures import ensure_all_textures


def apply_moderne_cobalt_variant() -> None:
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    lib = ArchMaterialLibrary(tex_dir)

    silver_facade = lib.textured_pbr(
        "Mat_Moderne_White_Ceramic",
        "ceramic_tile_albedo.png",
        "limestone_fluted_normal.png",
        "limestone_fluted_rough.png",
        normal_strength=0.85,
        tint=(0.92, 0.94, 0.98, 1.0),
    )
    charcoal_stage = lib.textured_pbr(
        "Mat_Moderne_Charcoal_Stage",
        "precast_panel_albedo.png",
        "precast_panel_normal.png",
        "precast_panel_rough.png",
        normal_strength=0.95,
        tint=(0.24, 0.27, 0.34, 1.0),
    )

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for idx, slot in enumerate(obj.material_slots):
            if not slot.material:
                continue
            n = slot.material.name.lower()
            if "orpheum_limestone" in n:
                obj.material_slots[idx].material = silver_facade
            elif "orpheum_stage_brick" in n:
                obj.material_slots[idx].material = charcoal_stage

    for mat in list(bpy.data.materials):
        if not mat.use_nodes:
            continue
        n = mat.name.lower()
        bsdf = next((nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        inp = bsdf.inputs["Base Color"]
        if "crimson" in n and not inp.is_linked:
            inp.default_value = (0.06, 0.16, 0.42, 1.0)  # Midnight Cobalt-Navy Enamel
        elif "brass" in n and not inp.is_linked:
            inp.default_value = (0.78, 0.82, 0.86, 1.0)  # Brushed Silver-Chrome


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)
    objs = build_orpheum_theater()
    apply_moderne_cobalt_variant()
    print(f"[bldg_08b_orpheum_moderne] Built Midnight Cobalt & Chrome variant ({len(objs)} subsystems).")
    if args.export_blend:
        Path(args.export_blend).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(args.export_blend))
    if args.export_glb:
        Path(args.export_glb).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=str(args.export_glb), export_format="GLB", export_materials="EXPORT", export_texcoords=True, export_normals=True, export_apply=True)


if __name__ == "__main__":
    main()
