#!/usr/bin/env python3
"""Building 06B — Precinct 7 Urgent Care & Emergency Station: Cobalt-Navy & Charcoal Variant.

Architectural Material & Colorway Variant of Building 06 (all 12 real-world subsystems,
3,122 tris, 22.0 m x 18.0 m x 19.60 m):
- Municipal Cobalt-Navy apparatus portals, glazed bi-fold bay doors & fascia trim
- Dark Charcoal architectural precast concrete ground base & hose-drying bulkhead
- Crisp Silver-White glazed ceramic rainscreen upper stories
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.bldg_06_precinct7_ems import build_precinct7_ems
from buildings.shared.arch_builder import ArchMaterialLibrary
from buildings.shared.pbr_textures import ensure_all_textures


def apply_navy_charcoal_variant() -> None:
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    lib = ArchMaterialLibrary(tex_dir)

    charcoal_precast = lib.textured_pbr(
        "Mat_Charcoal_Precast_Concrete",
        "precast_panel_albedo.png",
        "precast_panel_normal.png",
        "precast_panel_rough.png",
        normal_strength=0.95,
        tint=(0.30, 0.33, 0.38, 1.0),
    )

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for idx, slot in enumerate(obj.material_slots):
            if slot.material and "precast" in slot.material.name.lower():
                obj.material_slots[idx].material = charcoal_precast

    for mat in list(bpy.data.materials):
        if not mat.use_nodes:
            continue
        n = mat.name.lower()
        bsdf = next((nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        inp = bsdf.inputs["Base Color"]
        if "fireengine_red" in n and not inp.is_linked:
            inp.default_value = (0.07, 0.20, 0.48, 1.0)  # Municipal Cobalt-Navy Blue


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Building 06B: Precinct 7 Cobalt-Navy Variant")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)

    objs = build_precinct7_ems()
    apply_navy_charcoal_variant()
    print(f"[bldg_06b_precinct7_navy] Built Cobalt-Navy & Charcoal variant ({len(objs)} subsystems).")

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
