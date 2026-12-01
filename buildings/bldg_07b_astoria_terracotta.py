#!/usr/bin/env python3
"""Building 07B — The Grand Astoria Hotel: Terracotta Jazz-Age & Royal Navy Variant (760 Grand Blvd).

Architectural Material & Colorway Variant of Building 07 (all 12 real-world subsystems,
2,990 tris, 24.0 m x 20.0 m x 32.40 m):
- Warm Jazz-Age Terracotta & Rose-Sandstone fluted Art-Deco tower shaft
- Royal Navy arrival carpet runner & brass stanchions
- Patinated Verdigris Copper rooftop conservatory crown trim
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.bldg_07_grand_astoria_hotel import build_grand_astoria
from buildings.shared.arch_builder import ArchMaterialLibrary
from buildings.shared.pbr_textures import ensure_all_textures


def apply_terracotta_jazz_variant() -> None:
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    lib = ArchMaterialLibrary(tex_dir)

    jazz_terracotta = lib.textured_pbr(
        "Mat_JazzAge_Terracotta_Limestone",
        "terracotta_rainscreen_albedo.png",
        "limestone_fluted_normal.png",
        "limestone_fluted_rough.png",
        normal_strength=1.10,
        tint=(0.92, 0.72, 0.62, 1.0),
    )

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for idx, slot in enumerate(obj.material_slots):
            if slot.material and "astoria_limestone" in slot.material.name.lower():
                obj.material_slots[idx].material = jazz_terracotta

    for mat in list(bpy.data.materials):
        if not mat.use_nodes:
            continue
        n = mat.name.lower()
        bsdf = next((nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        inp = bsdf.inputs["Base Color"]
        if "carpet_red" in n and not inp.is_linked:
            inp.default_value = (0.07, 0.14, 0.34, 1.0)  # Royal Navy arrival carpet


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Building 07B: Grand Astoria Terracotta Variant")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)

    objs = build_grand_astoria()
    apply_terracotta_jazz_variant()
    print(f"[bldg_07b_astoria_terracotta] Built Terracotta Jazz-Age & Royal Navy variant ({len(objs)} subsystems).")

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
