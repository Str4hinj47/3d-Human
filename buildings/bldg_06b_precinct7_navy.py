"""
Building 06B (Ultra-Realistic Architectural Upgrade):
Precinct 7: Medevac Helipad Pavilion & Curved Trauma Center
===========================================================
Museum-grade modernist acute-care & emergency pavilion:
  - Sweeping curved 3-story glazed Trauma-Center drum with 16 vertical charcoal
    curtain-wall mullions, dark reflective glass & textured white spandrel bands
  - Cantilevered cobalt-navy & white ambulance arrival canopy with recessed
    emergency strip & structural steel column
  - Elevated structural-steel Rooftop Medevac Helipad with perimeter safety
    railing, yellow 'H' landing pad & glowing perimeter beacons
  - Multi-pane glazed apparatus bay doors, ribbon windows with deep sunshades &
    louvered rooftop HVAC (no toy red-tipped bollards!)
  - 12 named manifold subsystems, metric scale, Z=0.000m street datum.
"""

import argparse
import math
import os
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.shared.arch_builder import ArchMaterialLibrary, SubsystemMesh
from buildings.shared.pbr_textures import ensure_all_textures


class HelipadUltraMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 20):
        return self.add_cylinder((cx, cy, z0), (cx, cy, z1), radius, mat=mat, segments=segments)

    def finalize(self) -> bpy.types.Object:
        return self.build_object()


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)


def build_precinct7_helipad_ultra() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.09, 0.095, 0.105), roughness=0.90)
    m_sw = lib.textured_pbr(
        "Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", normal_strength=0.95,
    )
    m_curb = lib.textured_pbr(
        "Mat_Granite_Curb", "granite_plinth_albedo.png",
        "granite_plinth_normal.png", "granite_plinth_roughness.png", normal_strength=0.95,
    )
    m_white = lib.textured_pbr(
        "Mat_Clinical_White_Panel", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png",
        tint=(0.91, 0.93, 0.96, 1.0), normal_strength=0.45,
    )
    m_navy = lib.solid_pbr("Mat_EMS_Cobalt_Navy", (0.05, 0.16, 0.36), metallic=0.28, roughness=0.26)
    m_charcoal = lib.solid_pbr("Mat_Charcoal_Steel", (0.11, 0.13, 0.16), metallic=0.84, roughness=0.32)
    m_glass = lib.make_arch_glass("Mat_Trauma_Glass", tint=(0.14, 0.24, 0.32), roughness=0.04, alpha=0.68)
    m_shadow = lib.solid_pbr("Mat_Deep_Interior_Shadow", (0.04, 0.045, 0.055), roughness=0.92)
    m_heli_deck = lib.solid_pbr("Mat_Helipad_Asphalt", (0.16, 0.18, 0.20), roughness=0.78)
    m_yellow = lib.solid_pbr("Mat_Helipad_Yellow", (0.95, 0.76, 0.10), roughness=0.35)
    m_red_glow = lib.solid_pbr(
        "Mat_EMS_Beacon_Red", (1.0, 0.18, 0.18), roughness=0.18,
        emission_color=(1.0, 0.14, 0.14), emission_strength=6.0,
    )
    m_cyan_glow = lib.solid_pbr(
        "Mat_EMS_Beacon_Cyan", (0.35, 0.88, 1.0), roughness=0.18,
        emission_color=(0.25, 0.85, 1.0), emission_strength=5.0,
    )
    m_louver = lib.textured_pbr(
        "Mat_HVAC_Louver", "louver_mech_albedo.png",
        "louver_mech_normal.png", "louver_mech_rough.png", metallic=0.72, normal_strength=1.2,
    )

    # 01: Clean Ambulance Apron, Granite Curbs & Sidewalk
    s01 = HelipadUltraMesh("01_Ambulance_Apron_And_Sidewalk")
    s01.box(-11.0, 11.0, -9.0, 9.0, 0.0, 0.04, m_asph)
    s01.box(-10.4, 10.4, -8.4, 8.4, 0.04, 0.16, m_sw, uv_scale=3.0)
    s01.box(-10.4, 10.4, -8.4, -8.12, 0.04, 0.19, m_curb)
    s01.finalize()

    # 02: Curved 3-Story Glazed Trauma-Center Drum with 16 Vertical Mullions!
    s02 = HelipadUltraMesh("02_Curved_Trauma_Center_Drum")
    s02.cyl(-4.6, -2.6, 0.16, 13.80, 4.22, m_shadow, 24)
    s02.cyl(-4.6, -2.6, 0.16, 13.80, 4.40, m_glass, 24)
    for k in range(16):
        ang = k * (math.pi / 8.0)
        s02.cyl(-4.6 + 4.44 * math.cos(ang), -2.6 + 4.44 * math.sin(ang), 0.16, 13.80, 0.06, m_charcoal, 6)
    for fz in (0.16, 4.6, 9.2, 13.5):
        s02.cyl(-4.6, -2.6, fz, fz + 0.55, 4.58, m_white, 24)
    s02.cyl(-4.6, -2.6, 13.80, 14.40, 4.65, m_navy, 24)
    s02.finalize()

    # 03: Main Clinical Wing & Mullioned Glazed Apparatus Bay Doors
    s03 = HelipadUltraMesh("03_Clinical_Wing_And_Bays")
    s03.box(-3.6, 8.6, -4.4, 6.8, 0.16, 14.20, m_white, uv_scale=2.2)
    s03.box(-3.8, 8.8, -4.6, 7.0, 13.80, 14.45, m_navy)
    for bx in (1.2, 5.4):
        s03.box(bx - 1.58, bx + 1.58, -4.46, -4.34, 0.16, 4.20, m_shadow)
        s03.box(bx - 1.60, bx + 1.60, -4.52, -4.44, 0.16, 4.20, m_glass)
        for hz in (1.1, 2.1, 3.1):
            s03.box(bx - 1.62, bx + 1.62, -4.56, -4.46, hz, hz + 0.07, m_charcoal)
        s03.box(bx - 1.72, bx + 1.72, -4.60, -4.36, 4.20, 4.48, m_navy)
    s03.finalize()

    # 04: Cantilevered Ambulance Arrival Canopy
    s04 = HelipadUltraMesh("04_Cantilevered_Ambulance_Canopy")
    s04.box(-0.8, 9.2, -8.0, -4.4, 4.60, 5.15, m_navy)
    s04.box(-0.9, 9.3, -8.1, -4.4, 5.15, 5.32, m_white)
    s04.box(-0.8, 9.2, -8.12, -8.02, 4.82, 4.98, m_red_glow)
    s04.cyl(8.6, -7.4, 0.16, 4.60, 0.22, m_charcoal, 12)
    s04.finalize()

    # 05: Elevated Structural-Steel Rooftop Medevac Helipad with Perimeter Rail
    s05 = HelipadUltraMesh("05_Elevated_Medevac_Helipad")
    for hx in (-1.2, 6.2):
        for hy in (-2.2, 4.2):
            s05.cyl(hx, hy, 14.20, 16.60, 0.32, m_charcoal, 12)
    s05.cyl(2.5, 1.0, 16.50, 17.05, 5.40, m_charcoal, 20)
    s05.cyl(2.5, 1.0, 17.05, 17.15, 5.10, m_heli_deck, 20)
    s05.box(0.8, 1.3, -1.2, 3.2, 17.14, 17.20, m_yellow)
    s05.box(3.7, 4.2, -1.2, 3.2, 17.14, 17.20, m_yellow)
    s05.box(1.3, 3.7, 0.75, 1.25, 17.14, 17.20, m_yellow)
    for bx, by in [(-2.6, 1.0), (7.6, 1.0), (2.5, -4.1), (2.5, 6.1)]:
        s05.cyl(bx, by, 17.05, 17.42, 0.18, m_cyan_glow, 10)
    s05.finalize()

    # 06: Mullioned Ribbon Windows & Deep Architectural Sunshades
    s06 = HelipadUltraMesh("06_Ribbon_Windows_And_Louvers")
    for fz in (5.8, 10.0):
        s06.box(-1.0, 8.0, -4.46, -4.36, fz, fz + 2.40, m_shadow)
        s06.box(-1.0, 8.0, -4.54, -4.46, fz, fz + 2.40, m_glass)
        for mx in (-1.0, 0.8, 2.6, 4.4, 6.2, 8.0):
            s06.box(mx - 0.05, mx + 0.05, -4.58, -4.46, fz, fz + 2.40, m_charcoal)
        s06.box(-1.2, 8.2, -5.05, -4.45, fz + 2.40, fz + 2.58, m_charcoal)
    s06.finalize()

    # 07: Rooftop Communications & Radar Mast
    s07 = HelipadUltraMesh("07_Comms_And_Radar_Mast")
    s07.cyl(-6.2, 4.8, 14.2, 20.6, 0.14, m_charcoal, 10)
    s07.cyl(-6.2, 4.8, 20.6, 21.0, 0.22, m_red_glow, 10)
    s07.finalize()

    # 08: Interior Clinical Floors
    s08 = HelipadUltraMesh("08_Interior_Clinical_Floors")
    for fz in (4.6, 9.2):
        s08.box(-3.2, 8.2, -4.0, 6.4, fz - 0.22, fz, m_white)
    s08.finalize()

    # 09: Louvered Rooftop Mechanical Air-Handlers
    s09 = HelipadUltraMesh("09_Rooftop_HVAC")
    s09.box(-7.5, -3.5, 2.5, 5.8, 14.2, 16.0, m_louver)
    s09.finalize()

    # 10: Concrete Crash Bollards at Bay Piers (clean architectural)
    s10 = HelipadUltraMesh("10_Emergency_Bollards")
    for bx in (-0.6, 3.3, 7.2):
        s10.cyl(bx, -4.85, 0.16, 1.05, 0.11, m_charcoal, 10)
    s10.finalize()

    # 11: Rear Standby Generator & Service Bay
    s11 = HelipadUltraMesh("11_Rear_Generator_And_Service")
    s11.box(-2.5, 3.5, 6.8, 8.2, 0.16, 2.8, m_louver)
    s11.finalize()

    # 12: Stormwater Downspouts & FDC
    s12 = HelipadUltraMesh("12_Downspouts_And_FDC")
    s12.cyl(8.5, 6.9, 0.16, 14.2, 0.08, m_charcoal, 10)
    s12.finalize()

    print("[bldg_06b_precinct7_navy] Built ULTRA-REALISTIC Medevac Helipad Pavilion (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_precinct7_helipad_ultra()

    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))

    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=os.path.abspath(args.export_glb),
            export_format="GLB",
            export_materials="EXPORT",
            export_apply=True,
        )


if __name__ == "__main__":
    main()
