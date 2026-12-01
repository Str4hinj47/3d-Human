#!/usr/bin/env python3
"""Building 01B — The Mercer Exchange: Brownstone & Verdigris Copper Variant (148 Mercer Ave).

Architectural Material & Colorway Variant of Building 01 (all 12 real-world subsystems,
109,662 tris):
- Rich Chocolate-Brownstone upper masonry shaft (re-tinted heritage masonry)
- Patinated Verdigris Standing-Seam Copper cornice coping & rooftop penthouse cladding
- Deep Emerald-Navy & Cream commercial awnings & anodized bronze trim
- Warm Honey-Sandstone rusticated ground plinth
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.bldg_01_mercer_exchange import build_mercer_exchange
from buildings.shared.arch_builder import ArchMaterialLibrary
from buildings.shared.pbr_textures import ensure_all_textures


def apply_brownstone_copper_variant() -> None:
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    lib = ArchMaterialLibrary(tex_dir)
    copper_mat = lib.textured_pbr(
        "Mat_Variant_Copper_Patina",
        "copper_patina_albedo.png",
        "copper_patina_normal.png",
        "copper_patina_rough.png",
        metallic=0.68,
        normal_strength=1.25,
    )

    for mat in list(bpy.data.materials):
        if not mat.use_nodes:
            continue
        name = mat.name.lower()
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue

        # 1. Transform red heritage brick into rich chocolate brownstone via Mix/Hue-Sat or tint
        if "brick" in name:
            # Insert a Hue/Saturation/Value or Color Multiply node before Base Color
            inp = bsdf.inputs["Base Color"]
            if inp.is_linked:
                link = inp.links[0]
                src_socket = link.from_socket
                nt = mat.node_tree
                nt.links.remove(link)
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.inputs["Factor"].default_value = 0.85
                mix.inputs["B"].default_value = (0.42, 0.30, 0.24, 1.0)
                nt.links.new(src_socket, mix.inputs["A"])
                nt.links.new(mix.outputs["Result"], inp)
            else:
                inp.default_value = (0.28, 0.17, 0.12, 1.0)

        # 2. Warm honey-sandstone tint on limestone
        elif "limestone" in name:
            inp = bsdf.inputs["Base Color"]
            if inp.is_linked:
                link = inp.links[0]
                src_socket = link.from_socket
                nt = mat.node_tree
                nt.links.remove(link)
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.inputs["Factor"].default_value = 0.55
                mix.inputs["B"].default_value = (0.94, 0.84, 0.68, 1.0)
                nt.links.new(src_socket, mix.inputs["A"])
                nt.links.new(mix.outputs["Result"], inp)

        # 3. Deep emerald-navy bistro awning instead of burgundy
        elif "awning" in name and "burgundy" in name:
            inp = bsdf.inputs["Base Color"]
            if not inp.is_linked:
                inp.default_value = (0.06, 0.22, 0.18, 1.0)

    # 4. Swap standing-seam zinc coping & penthouse metal to Patinated Verdigris Copper
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        for idx, slot in enumerate(obj.material_slots):
            if slot.material and any(k in slot.material.name.lower() for k in ("zinc", "standing", "coping")):
                obj.material_slots[idx].material = copper_mat


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Building 01B: Mercer Brownstone & Copper Variant")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)

    objs = build_mercer_exchange()
    apply_brownstone_copper_variant()
    print(f"[bldg_01b_mercer_brownstone] Built Brownstone & Copper variant ({len(objs)} subsystems).")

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
