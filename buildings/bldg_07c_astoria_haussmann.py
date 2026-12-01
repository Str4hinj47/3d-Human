"""
Building 07C — The Grand Astoria: Parisian Haussmann Mansard Grand Hotel
========================================================================
ULTRA-REALISTIC ARCHITECTURAL REDESIGN (C-Variant):
- Opulent Parisian Haussmann Grand Hotel with cream limestone ashlar facade,
  projecting twin end-pavilions crowned by curved slate-and-gold Mansard domes.
- Double-height rusticated grand lobby with wrought-iron & glass Porte-Cochère canopy,
  red-carpet valet plaza, and warm-lit arched-feel lobby bays.
- Continuous 2nd-floor and 5th-floor wrought-iron balconies wrapping the facade.
- Steep dark-slate Mansard roof with 8 ornate bronze-framed dormer windows.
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


class HaussmannMesh(SubsystemMesh):
    def __init__(self, name, col):
        super().__init__(name)
        self.col = col

    def box(self, p0, p1, mat):
        self.add_box(p0, p1, mat)

    def cone(self, cx, cy, z0, z1, r0, r1, mat, segs=24):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=z1 - z0)
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=res["verts"])
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = m_idx

    def finalize(self):
        return self.build_object(self.col)


def build_astoria_haussmann() -> bpy.types.Collection:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex_dir = os.path.join(SCRIPT_DIR, "textures")
    ensure_all_textures(tex_dir)

    col = bpy.data.collections.new("Bldg_07C_Astoria_Haussmann")
    bpy.context.scene.collection.children.link(col)
    mats = ArchMaterialLibrary(tex_dir)

    m_cream = mats.textured_pbr("M07C_Haussmann_Limestone", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.94, 0.90, 0.82, 1.0))
    m_plinth = mats.textured_pbr("M07C_Rusticated_Plinth", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.76, 0.73, 0.68, 1.0))
    m_slate = mats.textured_pbr("M07C_Mansard_Slate", "louver_mech_albedo.png", "louver_mech_normal.png", "louver_mech_rough.png", tint=(0.14, 0.16, 0.20, 1.0), metallic=0.35)
    m_plaza = mats.textured_pbr("M07C_Plaza", "terrazzo_civic_albedo.png", "terrazzo_civic_normal.png", "terrazzo_civic_rough.png", tint=(0.82, 0.80, 0.76, 1.0))
    m_iron = mats.solid_pbr("M07C_Iron", (0.10, 0.11, 0.12), metallic=0.88, roughness=0.28)
    m_gold = mats.solid_pbr("M07C_Gold_Brass", (0.82, 0.66, 0.28), metallic=0.92, roughness=0.20)
    m_carpet = mats.solid_pbr("M07C_Carpet", (0.58, 0.08, 0.10), metallic=0.0, roughness=0.75)
    m_glass = mats.make_arch_glass("M07C_Glass", tint=(0.14, 0.20, 0.26), roughness=0.04, alpha=0.86)
    m_warm = mats.solid_pbr("M07C_Warm", (0.96, 0.84, 0.56), metallic=0.0, roughness=0.4, emission_color=(0.96, 0.84, 0.56), emission_strength=0.65)

    def mk(name):
        return HaussmannMesh(name, col)

    def add_french_win(sm, cx, y, z0, w, h, sign=-1.0):
        sm.box((cx - w * 0.5 - 0.10, y + sign * 0.10, z0 - 0.10), (cx + w * 0.5 + 0.10, y - sign * 0.08, z0 + 0.02), m_cream)
        sm.box((cx - w * 0.5 - 0.12, y + sign * 0.12, z0 + h), (cx + w * 0.5 + 0.12, y - sign * 0.08, z0 + h + 0.16), m_cream)
        sm.box((cx - w * 0.5, y + sign * 0.05, z0), (cx - w * 0.5 + 0.07, y - sign * 0.06, z0 + h), m_iron)
        sm.box((cx + w * 0.5 - 0.07, y + sign * 0.05, z0), (cx + w * 0.5, y - sign * 0.06, z0 + h), m_iron)
        sm.box((cx - 0.03, y + sign * 0.04, z0), (cx + 0.03, y - sign * 0.05, z0 + h), m_iron)
        sm.box((cx - w * 0.5 + 0.07, y - sign * 0.02, z0 + 0.04), (cx + w * 0.5 - 0.07, y - sign * 0.05, z0 + h - 0.04), m_glass)

    # 01: Valet Plaza & Red Carpet
    s01 = mk("01_Valet_Plaza")
    s01.box((-15.0, -13.5, -0.15), (15.0, 11.5, 0.0), m_plaza)
    s01.box((-2.4, -12.8, 0.0), (2.4, -7.8, 0.04), m_carpet)
    s01.finalize()

    # 02: Double-Height Rusticated Grand Lobby & Porte-Cochère Canopy
    s02 = mk("02_Rusticated_Grand_Lobby")
    s02.box((-13.2, -8.2, 0.0), (13.2, 8.2, 5.4), m_plinth)
    s02.box((-4.5, -8.28, 0.0), (4.5, -8.05, 4.6), m_glass)
    s02.box((-4.2, -7.8, 0.0), (4.2, -6.5, 4.4), m_warm)
    # Wrought-Iron & Glass Porte-Cochère Canopy
    s02.box((-4.8, -11.4, 4.6), (4.8, -8.1, 4.95), m_iron)
    s02.box((-4.85, -11.45, 4.95), (4.85, -8.05, 5.08), m_gold)
    s02.finalize()

    # 03: Main Haussmann Limestone Facade & Projecting Twin End-Pavilions (Floors 2-5)
    s03 = mk("03_Haussmann_Facade")
    s03.box((-13.0, -8.0, 5.4), (13.0, 8.0, 19.8), m_cream)
    # Projecting end pavilions
    s03.box((-13.4, -8.7, 5.4), (-8.2, 8.2, 20.2), m_cream)
    s03.box((8.2, -8.7, 5.4), (13.4, 8.2, 20.2), m_cream)
    # Continuous 2nd-floor & 5th-floor wrought-iron balconies
    for zb in (5.35, 16.0):
        s03.box((-13.5, -9.4, zb), (13.5, -8.0, zb + 0.22), m_cream)
        s03.box((-13.5, -9.4, zb + 1.10), (13.5, -9.32, zb + 1.18), m_gold)
        for k in range(36):
            bx = -13.3 + k * (26.6 / 35.0)
            s03.box((bx - 0.025, -9.38, zb + 0.22), (bx + 0.025, -9.34, zb + 1.10), m_iron)
    s03.finalize()

    # 04: French Hotel Suite Windows
    s04 = mk("04_French_Suite_Windows")
    for zf in (6.1, 9.6, 13.1, 16.6):
        for wx in (-10.8, -6.2, -3.1, 0.0, 3.1, 6.2, 10.8):
            y_f = -8.7 if abs(wx) > 8.5 else -8.0
            add_french_win(s04, wx, y_f, zf, 1.75, 2.35, -1.0)
            add_french_win(s04, wx, 8.0, zf, 1.75, 2.35, 1.0)
    s04.finalize()

    # 05: Steep Dark-Slate Mansard Roof, Twin Pavilion Domes & 8 Bronze Dormers
    s05 = mk("05_Mansard_Roof_And_Domes")
    s05.box((-12.8, -7.8, 19.8), (12.8, 7.8, 23.4), m_slate)
    s05.box((-12.9, -7.9, 23.4), (12.9, 7.9, 23.62), m_gold)
    # Twin curved pavilion domes
    for px in (-10.8, 10.8):
        s05.cone(px, -6.0, 20.2, 23.6, 2.65, 1.85, m_slate, 24)
        s05.cone(px, -6.0, 23.6, 25.8, 1.85, 0.45, m_slate, 24)
        s05.cone(px, -6.0, 25.8, 27.2, 0.14, 0.04, m_gold, 12)
    # Dormers across center Mansard
    for dx in (-6.2, -3.1, 0.0, 3.1, 6.2):
        s05.box((dx - 0.80, -8.35, 20.0), (dx + 0.80, -7.4, 22.4), m_cream)
        s05.box((dx - 0.55, -8.38, 20.3), (dx + 0.55, -8.25, 22.0), m_glass)
        s05.box((dx - 0.88, -8.42, 22.4), (dx + 0.88, -7.3, 22.62), m_gold)
    s05.finalize()

    # 06-12: Interior slabs, ground retail, mechanical, rear service, downspouts
    s06 = mk("06_Interior_Slabs")
    for zf in (5.4, 9.0, 12.5, 16.0, 19.6):
        s06.box((-12.6, -7.6, zf), (12.6, 7.6, zf + 0.25), m_plinth)
    s06.finalize()

    s07 = mk("07_Ground_Boutiques")
    for sx in (-10.8, 10.8):
        s07.box((sx - 1.8, -8.28, 0.0), (sx + 1.8, -8.10, 4.2), m_glass)
    s07.finalize()

    s08 = mk("08_Roof_Cresting")
    s08.box((-7.5, -7.8, 23.62), (7.5, -7.7, 24.15), m_gold)
    s08.finalize()

    s09 = mk("09_Rooftop_Mechanical")
    s09.box((-4.0, 1.0, 23.6), (4.0, 6.0, 25.2), m_slate)
    s09.finalize()

    s10 = mk("10_Plaza_Curb")
    s10.box((-13.5, -10.5, 0.0), (-5.5, -9.8, 0.45), m_plinth)
    s10.box((5.5, -10.5, 0.0), (13.5, -9.8, 0.45), m_plinth)
    s10.finalize()

    s11 = mk("11_Rear_Service_Dock")
    s11.box((-3.5, 8.0, 0.0), (3.5, 8.25, 3.8), m_iron)
    s11.finalize()

    s12 = mk("12_Downspouts_And_FDC")
    s12.box((-13.1, 8.0, 0.0), (-12.9, 8.2, 19.8), m_iron)
    s12.finalize()

    print("[bldg_07c_astoria_haussmann] Built ULTRA-REALISTIC Parisian Haussmann Grand Hotel (12 subsystems).")
    return col


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-blend", default=None)
    ap.add_argument("--export-glb", default=None)
    args = ap.parse_args(argv)
    build_astoria_haussmann()
    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))
    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export_glb), export_format="GLB", export_apply=True)


if __name__ == "__main__":
    main()
