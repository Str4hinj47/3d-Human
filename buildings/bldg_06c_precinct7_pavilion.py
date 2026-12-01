"""
Building 06C — Precinct 7: Terraced Glass-Fin Medical Pavilion & 3-Bay Firehouse
================================================================================
ULTRA-REALISTIC ARCHITECTURAL REDESIGN (C-Variant):
- Crisp Modernist Municipal Trauma & Fire-EMS Pavilion with stepped cantilevered
  white-limestone floor plates and deep vertical bronze/terracotta sun-shading fins.
- Ground-floor 3-bay glazed red-framed fire-apparatus doors with recessed warm-lit
  engine bays and cantilevered steel apron canopy.
- Rooftop enclosed glass-and-steel communications & mechanical penthouse.
"""
from __future__ import annotations

import argparse
import os
import sys

import bpy

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from shared.arch_builder import ArchMaterialLibrary, SubsystemMesh  # noqa: E402
from shared.pbr_textures import ensure_all_textures  # noqa: E402


class PavilionMesh(SubsystemMesh):
    def __init__(self, name, col):
        super().__init__(name)
        self.col = col

    def box(self, p0, p1, mat):
        self.add_box(p0, p1, mat)

    def finalize(self):
        return self.build_object(self.col)


def build_precinct7_pavilion() -> bpy.types.Collection:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex_dir = os.path.join(SCRIPT_DIR, "textures")
    ensure_all_textures(tex_dir)

    col = bpy.data.collections.new("Bldg_06C_Precinct7_Pavilion")
    bpy.context.scene.collection.children.link(col)
    mats = ArchMaterialLibrary(tex_dir)

    m_white = mats.textured_pbr("M06C_Limestone_Panel", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.94, 0.94, 0.93, 1.0))
    m_apron = mats.textured_pbr("M06C_Apron", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", tint=(0.70, 0.71, 0.72, 1.0))
    m_granite = mats.textured_pbr("M06C_Granite", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.30, 0.32, 0.35, 1.0))
    m_fin = mats.textured_pbr("M06C_Terracotta_Fin", "foundry_brick_albedo.png", "foundry_brick_normal.png", "foundry_brick_rough.png", tint=(0.72, 0.36, 0.24, 1.0))
    m_red = mats.solid_pbr("M06C_Fire_Red", (0.72, 0.12, 0.12), metallic=0.35, roughness=0.28)
    m_steel = mats.solid_pbr("M06C_Steel", (0.14, 0.16, 0.19), metallic=0.86, roughness=0.26)
    m_glass = mats.make_arch_glass("M06C_Glass", tint=(0.14, 0.24, 0.30), roughness=0.03, alpha=0.84)
    m_warm = mats.solid_pbr("M06C_Warm_Bay", (0.95, 0.88, 0.72), metallic=0.0, roughness=0.4, emission_color=(0.95, 0.88, 0.72), emission_strength=0.55)

    def mk(name):
        return PavilionMesh(name, col)

    # 01: Ambulance & Fire-Apparatus Concrete Apron
    s01 = mk("01_Apparatus_Apron")
    s01.box((-14.5, -13.5, -0.15), (14.5, 11.5, 0.0), m_apron)
    s01.finalize()

    # 02: Ground-Floor 3-Bay Glazed Firehouse & EMS Intake
    s02 = mk("02_ThreeBay_Firehouse")
    s02.box((-12.2, -7.8, 0.0), (12.2, 8.2, 4.8), m_granite)
    # 3 Glazed Red-Framed Fire-Apparatus Doors (x = -7.5, -1.8, 3.9)
    for bx in (-7.5, -1.8, 3.9):
        s02.box((bx - 2.1, -7.92, 0.0), (bx + 2.1, -7.72, 4.25), m_red)
        s02.box((bx - 1.92, -7.82, 0.15), (bx + 1.92, -7.75, 4.08), m_glass)
        s02.box((bx - 1.80, -7.60, 0.15), (bx + 1.80, -6.50, 3.90), m_warm)
        for zm in (1.2, 2.2, 3.2):
            s02.box((bx - 1.92, -7.88, zm - 0.04), (bx + 1.92, -7.74, zm + 0.04), m_red)
    # Urgent Care Glass Lobby on right (x = 7.2..11.8)
    s02.box((7.2, -7.90, 0.0), (11.8, -7.75, 4.2), m_glass)
    s02.box((7.0, -9.8, 4.2), (12.2, -7.7, 4.55), m_steel)
    s02.finalize()

    # 03: Stepped Cantilevered Clinical Floors (Levels 2 & 3) with Sun-Shading Fins
    s03 = mk("03_Stepped_Clinical_Floors")
    # Level 2 slab & recessed curtain wall (cantilevered to y = -9.0)
    s03.box((-12.6, -9.2, 4.8), (12.6, 8.4, 5.25), m_white)
    s03.box((-12.0, -8.6, 5.25), (12.0, 8.0, 8.6), m_glass)
    # Level 3 slab & stepped curtain wall
    s03.box((-12.6, -9.2, 8.6), (12.6, 8.4, 9.05), m_white)
    s03.box((-10.5, -7.8, 9.05), (11.5, 8.0, 12.4), m_glass)
    s03.box((-10.9, -8.2, 12.4), (11.9, 8.4, 12.95), m_white)
    # Vertical terracotta architectural sun-shading fins across Levels 2 & 3
    for k in range(19):
        fx = -11.8 + k * (23.6 / 18.0)
        s03.box((fx - 0.07, -9.15, 5.25), (fx + 0.07, -8.55, 8.6), m_fin)
    for k in range(16):
        fx = -10.2 + k * (21.4 / 15.0)
        s03.box((fx - 0.07, -8.15, 9.05), (fx + 0.07, -7.75, 12.4), m_fin)
    s03.finalize()

    # 04: Rooftop Enclosed Glass & Steel Comms Penthouse
    s04 = mk("04_Rooftop_Comms_Penthouse")
    s04.box((-6.5, -4.5, 12.95), (6.5, 5.5, 16.2), m_glass)
    s04.box((-6.8, -4.8, 16.2), (6.8, 5.8, 16.65), m_white)
    for xm in (-6.5, -3.25, 0.0, 3.25, 6.5):
        s04.box((xm - 0.08, -4.58, 12.95), (xm + 0.08, -4.42, 16.2), m_steel)
    s04.finalize()

    # 05-12: Apron canopy, parapet, radar mast, interior slabs, HVAC, bollards, rear service
    s05 = mk("05_Apparatus_Canopy")
    s05.box((-10.5, -10.2, 4.55), (6.5, -7.8, 4.82), m_red)
    s05.finalize()

    s06 = mk("06_Terrace_Balustrades")
    s06.box((-12.5, -9.15, 9.05), (-10.5, -9.05, 10.15), m_glass)
    s06.finalize()

    s07 = mk("07_Comms_Mast")
    s07.box((-0.12, 0.0, 16.65), (0.12, 0.24, 21.8), m_steel)
    s07.finalize()

    s08 = mk("08_Interior_Floors")
    s08.box((-11.6, -7.6, 5.0), (11.6, 7.6, 5.25), m_granite)
    s08.finalize()

    s09 = mk("09_Rooftop_HVAC")
    s09.box((7.5, 1.0, 12.95), (10.8, 6.5, 14.4), m_steel)
    s09.finalize()

    s10 = mk("10_Safety_Curb")
    s10.box((-12.4, -8.2, 0.0), (-10.2, -7.8, 0.22), m_red)
    s10.finalize()

    s11 = mk("11_Rear_Generator")
    s11.box((-4.5, 8.2, 0.0), (4.5, 10.2, 2.8), m_steel)
    s11.finalize()

    s12 = mk("12_Downspouts_And_FDC")
    s12.box((-12.3, 8.1, 0.0), (-12.1, 8.3, 12.4), m_steel)
    s12.finalize()

    print("[bldg_06c_precinct7_pavilion] Built ULTRA-REALISTIC Glass-Fin Medical & Fire Pavilion (12 subsystems).")
    return col


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-blend", default=None)
    ap.add_argument("--export-glb", default=None)
    args = ap.parse_args(argv)
    build_precinct7_pavilion()
    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))
    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export_glb), export_format="GLB", export_apply=True)


if __name__ == "__main__":
    main()
