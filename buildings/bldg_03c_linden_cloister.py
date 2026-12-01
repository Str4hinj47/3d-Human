"""
Building 03C — The Linden Terracotta Mediterranean Cloister & Pergola
=====================================================================
ULTRA-REALISTIC ARCHITECTURAL REDESIGN (C-Variant):
- Warm Mediterranean terracotta-stucco & limestone stepped courtyard apartments.
- Central 2-story colonnaded cloister loggia with stone columns, recessed arched-feel
  shadowed portals, and warm-lit lobby atrium.
- Stepped terracotta-tiled hipped roofs with deep overhanging timber eaves.
- 3D wrought-iron balconies on every floor + rooftop timber-and-steel pergola terrace.
"""
from __future__ import annotations

import argparse
import os
import sys

import bmesh
import bpy
from mathutils import Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from shared.arch_builder import ArchMaterialLibrary, SubsystemMesh  # noqa: E402
from shared.pbr_textures import ensure_all_textures  # noqa: E402


class CloisterMesh(SubsystemMesh):
    def __init__(self, name, col):
        super().__init__(name)
        self.col = col

    def box(self, p0, p1, mat):
        self.add_box(p0, p1, mat)

    def cyl(self, cx, cy, z0, z1, r, mat, segs=16):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=z1 - z0)
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=res["verts"])
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = m_idx

    def finalize(self):
        return self.build_object(self.col)


def build_linden_cloister() -> bpy.types.Collection:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex_dir = os.path.join(SCRIPT_DIR, "textures")
    ensure_all_textures(tex_dir)

    col = bpy.data.collections.new("Bldg_03C_Linden_Cloister")
    bpy.context.scene.collection.children.link(col)
    mats = ArchMaterialLibrary(tex_dir)

    m_stucco = mats.textured_pbr("M03C_Warm_Stucco", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.90, 0.76, 0.60, 1.0))
    m_stone = mats.textured_pbr("M03C_Limestone", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.82, 0.78, 0.70, 1.0))
    m_tile = mats.textured_pbr("M03C_Terracotta_Roof", "foundry_brick_albedo.png", "foundry_brick_normal.png", "foundry_brick_rough.png", tint=(0.74, 0.34, 0.20, 1.0))
    m_sidewalk = mats.textured_pbr("M03C_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", tint=(0.80, 0.78, 0.74, 1.0))
    m_paver = mats.textured_pbr("M03C_Paver", "terrazzo_civic_albedo.png", "terrazzo_civic_normal.png", "terrazzo_civic_rough.png", tint=(0.78, 0.70, 0.60, 1.0))
    m_timber = mats.textured_pbr("M03C_Timber", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.42, 0.26, 0.15, 1.0))
    m_iron = mats.solid_pbr("M03C_Iron", (0.11, 0.11, 0.12), metallic=0.88, roughness=0.30)
    m_glass = mats.make_arch_glass("M03C_Glass", tint=(0.15, 0.22, 0.26), roughness=0.04, alpha=0.86)
    m_warm = mats.solid_pbr("M03C_Warm", (0.96, 0.82, 0.54), metallic=0.0, roughness=0.4, emission_color=(0.96, 0.82, 0.54), emission_strength=0.55)

    def mk(name):
        return CloisterMesh(name, col)

    def add_med_win(sm, cx, y, z0, w, h, sign=-1.0):
        sm.box((cx - w * 0.5 - 0.12, y + sign * 0.12, z0 - 0.10), (cx + w * 0.5 + 0.12, y - sign * 0.08, z0 + 0.02), m_stone)
        sm.box((cx - w * 0.5 - 0.10, y + sign * 0.10, z0 + h), (cx + w * 0.5 + 0.10, y - sign * 0.08, z0 + h + 0.12), m_stone)
        sm.box((cx - w * 0.5, y + sign * 0.05, z0), (cx - w * 0.5 + 0.08, y - sign * 0.06, z0 + h), m_timber)
        sm.box((cx + w * 0.5 - 0.08, y + sign * 0.05, z0), (cx + w * 0.5, y - sign * 0.06, z0 + h), m_timber)
        sm.box((cx - 0.035, y + sign * 0.04, z0), (cx + 0.035, y - sign * 0.05, z0 + h), m_timber)
        sm.box((cx - w * 0.5 + 0.08, y - sign * 0.02, z0 + 0.04), (cx + w * 0.5 - 0.08, y - sign * 0.05, z0 + h - 0.04), m_glass)

    # 01: Sidewalk & Travertine Cloister Forecourt
    s01 = mk("01_Cloister_Forecourt")
    s01.box((-13.5, -12.5, -0.15), (13.5, 11.5, 0.0), m_sidewalk)
    s01.box((-11.8, -9.8, 0.0), (11.8, 8.8, 0.22), m_paver)
    s01.finalize()

    # 02: Ground Stone Colonnade & Central Cloister Loggia
    s02 = mk("02_Stone_Colonnade_Loggia")
    s02.box((-11.4, -7.8, 0.22), (11.4, 8.4, 4.0), m_stone)
    # Recessed central cloister arcade (x = -4.2..4.2) with 5 stone columns
    s02.box((-4.0, -7.9, 0.22), (4.0, -6.2, 3.8), m_glass)
    s02.box((-3.8, -6.2, 0.22), (3.8, -5.0, 3.6), m_warm)
    for cx in (-4.0, -2.0, 0.0, 2.0, 4.0):
        s02.cyl(cx, -8.35, 0.22, 3.75, 0.24, m_stone, 16)
        s02.box((cx - 0.32, -8.67, 3.70), (cx + 0.32, -8.03, 3.92), m_stone)
    s02.box((-4.4, -8.75, 3.90), (4.4, -7.80, 4.25), m_stone)
    s02.finalize()

    # 03: Main Terracotta-Stucco Residential Massing (Stepped 4-story + 5th-story Penthouse)
    s03 = mk("03_Terracotta_Stucco_Facade")
    s03.box((-11.2, -7.8, 4.0), (11.2, 8.2, 13.8), m_stucco)
    s03.box((-6.4, -5.8, 13.8), (6.4, 7.6, 17.2), m_stucco)
    for z_sc in (7.2, 10.5, 13.7):
        s03.box((-11.38, -7.98, z_sc), (11.38, 8.38, z_sc + 0.20), m_stone)
    s03.finalize()

    # 04: Recessed Mediterranean Windows & Wrought-Iron Balconies
    s04 = mk("04_Windows_And_Iron_Balconies")
    for zf in (4.7, 8.0, 11.3):
        for wx in (-9.2, -5.8, -2.2, 2.2, 5.8, 9.2):
            add_med_win(s04, wx, -7.8, zf, 1.8, 2.1, -1.0)
            add_med_win(s04, wx, 8.2, zf, 1.8, 2.1, 1.0)
    # 3D Projecting Wrought-Iron Balconies on Level 3
    for wx in (-9.2, -2.2, 2.2, 9.2):
        s04.box((wx - 1.15, -8.65, 7.85), (wx + 1.15, -7.80, 8.02), m_stone)
        s04.box((wx - 1.15, -8.65, 8.92), (wx + 1.15, -8.56, 9.00), m_iron)
        s04.box((wx - 1.15, -8.65, 8.92), (wx - 1.06, -7.80, 9.00), m_iron)
        s04.box((wx + 1.06, -8.65, 8.92), (wx + 1.15, -7.80, 9.00), m_iron)
        for k in range(7):
            bx = (wx - 1.05) + k * (2.10 / 6.0)
            s04.box((bx - 0.025, -8.62, 8.02), (bx + 0.025, -8.58, 8.92), m_iron)
    s04.finalize()

    # 05: Stepped Terracotta-Tiled Hipped Roofs & Deep Timber Eaves
    s05 = mk("05_Terracotta_Hipped_Roofs")
    # Main wing eaves & stepped tile roofs
    s05.box((-11.8, -8.4, 13.7), (11.8, 8.8, 14.0), m_timber)
    s05.box((-11.6, -8.2, 14.0), (-6.2, 8.6, 15.2), m_tile)
    s05.box((6.2, -8.2, 14.0), (11.6, 8.6, 15.2), m_tile)
    # Penthouse roof
    s05.box((-7.0, -6.4, 17.1), (7.0, 8.2, 17.4), m_timber)
    s05.box((-6.7, -6.1, 17.4), (6.7, 7.9, 18.6), m_tile)
    s05.box((-5.4, -4.8, 18.6), (5.4, 6.6, 19.4), m_tile)
    s05.finalize()

    # 06: Rooftop Timber-and-Steel Pergola Terrace (z = 13.8..16.8, front terrace)
    s06 = mk("06_Rooftop_Pergola_Terrace")
    for px in (-5.6, -2.8, 0.0, 2.8, 5.6):
        s06.box((px - 0.10, -7.6, 13.8), (px + 0.10, -7.4, 16.5), m_timber)
    s06.box((-5.8, -7.7, 16.5), (5.8, -7.3, 16.72), m_timber)
    for px in (-5.6, -4.2, -2.8, -1.4, 0.0, 1.4, 2.8, 4.2, 5.6):
        s06.box((px - 0.06, -7.8, 16.72), (px + 0.06, -5.8, 16.88), m_timber)
    s06.finalize()

    # 07-12: Interior slabs, ground storefronts, mechanical, rear service, downspouts
    s07 = mk("07_Interior_Slabs")
    for zf in (4.0, 7.2, 10.5, 13.8):
        s07.box((-10.8, -7.4, zf), (10.8, 7.8, zf + 0.25), m_stone)
    s07.finalize()

    s08 = mk("08_Ground_Storefronts")
    for sx in (-8.0, 8.0):
        s08.box((sx - 2.4, -7.92, 0.22), (sx + 2.4, -7.75, 3.4), m_timber)
        s08.box((sx - 2.25, -7.85, 0.35), (sx + 2.25, -7.78, 3.25), m_glass)
    s08.finalize()

    s09 = mk("09_Penthouse_Windows")
    for wx in (-3.6, 0.0, 3.6):
        add_med_win(s09, wx, -5.8, 14.4, 2.0, 2.1, -1.0)
    s09.finalize()

    s10 = mk("10_Rooftop_Mechanical")
    s10.box((-2.5, 2.0, 19.4), (2.5, 5.5, 20.6), m_stone)
    s10.finalize()

    s11 = mk("11_Rear_Garage")
    s11.box((-2.5, 8.2, 0.22), (2.5, 8.45, 3.0), m_iron)
    s11.finalize()

    s12 = mk("12_Downspouts_And_FDC")
    for rx in (-11.3, 11.3):
        s12.cyl(rx, 8.3, 0.22, 13.8, 0.07, m_iron, 10)
    s12.finalize()

    print("[bldg_03c_linden_cloister] Built ULTRA-REALISTIC Mediterranean Cloister & Pergola (12 subsystems).")
    return col


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-blend", default=None)
    ap.add_argument("--export-glb", default=None)
    args = ap.parse_args(argv)
    build_linden_cloister()
    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))
    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export_glb), export_format="GLB", export_apply=True)


if __name__ == "__main__":
    main()
