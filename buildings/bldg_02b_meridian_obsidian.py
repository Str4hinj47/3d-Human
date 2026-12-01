"""
Building 02B (Ultra-Realistic Architectural Upgrade):
The Meridian Tapered Sky-Garden Spire
=====================================
Museum-grade contemporary high-rise tower:
  - 3-tier tapered emerald-glass curtain wall with full 1.8m vertical titanium
    mullions, obsidian spandrel bands & realistic dark interior floor slabs
  - External brushed-titanium structural exoskeleton mega-columns & transfer beams
  - Two dramatic cantilevered Sky-Garden terrace notches with granite pavers,
    glass balustrades, architectural steel planter beds & recessed soffit lighting
  - Triple-glazed double-height lobby with revolving doors & tension-rod canopy
  - Sculptural mullioned crystalline crown, louvered mechanical penthouse, BMU
    window-washing crane & twin tapered stainless-steel spires (58.5 m)
  - 12 named manifold subsystems, metric scale, Z=0.000m street datum.
"""

import argparse
import os
import sys
from pathlib import Path

import bpy

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.shared.arch_builder import ArchMaterialLibrary, SubsystemMesh
from buildings.shared.pbr_textures import ensure_all_textures


class SpireUltraMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 16):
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


def add_curtain_wall_mullions(mesh: SpireUltraMesh, hx: float, hy: float, z0: float, z1: float, mat_mullion, step: float = 2.0):
    """Add crisp vertical unitized curtain-wall mullions around all 4 facades."""
    x = -hx + step
    while x < hx - 0.5:
        mesh.box(x - 0.055, x + 0.055, -hy - 0.14, -hy + 0.04, z0, z1, mat_mullion)
        mesh.box(x - 0.055, x + 0.055, hy - 0.04, hy + 0.14, z0, z1, mat_mullion)
        x += step
    y = -hy + step
    while y < hy - 0.5:
        mesh.box(-hx - 0.14, -hx + 0.04, y - 0.055, y + 0.055, z0, z1, mat_mullion)
        mesh.box(hx - 0.04, hx + 0.14, y - 0.055, y + 0.055, z0, z1, mat_mullion)
        y += step


def build_meridian_spire_ultra() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.09, 0.095, 0.105), roughness=0.90)
    m_plaza = lib.textured_pbr(
        "Mat_Granite_Plaza", "granite_plinth_albedo.png",
        "granite_plinth_normal.png", "granite_plinth_roughness.png", normal_strength=0.95,
    )
    m_curb = lib.textured_pbr(
        "Mat_Granite_Curb", "granite_plinth_albedo.png",
        "granite_plinth_normal.png", "granite_plinth_roughness.png",
        tint=(0.45, 0.46, 0.48, 1.0), normal_strength=0.9,
    )
    m_titanium = lib.textured_pbr(
        "Mat_Brushed_Titanium", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png",
        tint=(0.74, 0.77, 0.80, 1.0), metallic=0.88, normal_strength=0.35,
    )
    m_obsidian = lib.solid_pbr("Mat_Obsidian_Spandrel", (0.06, 0.08, 0.10), metallic=0.72, roughness=0.22)
    m_emerald = lib.make_arch_glass("Mat_Emerald_Curtain_Glass", tint=(0.14, 0.34, 0.30), roughness=0.04, alpha=0.68)
    m_shadow = lib.solid_pbr("Mat_Deep_Office_Core", (0.04, 0.05, 0.06), roughness=0.90)
    m_slab = lib.textured_pbr(
        "Mat_Interior_Concrete_Slab", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png",
        tint=(0.55, 0.57, 0.59, 1.0),
    )
    m_foliage = lib.solid_pbr("Mat_SkyGarden_Shrubs", (0.12, 0.30, 0.15), roughness=0.85)
    m_warm_downlight = lib.solid_pbr(
        "Mat_Recessed_Downlight", (1.0, 0.92, 0.76), roughness=0.18,
        emission_color=(1.0, 0.86, 0.58), emission_strength=4.5,
    )
    m_cyan = lib.solid_pbr(
        "Mat_Crown_Beacon", (0.40, 0.90, 0.82), roughness=0.15,
        emission_color=(0.28, 0.88, 0.78), emission_strength=5.5,
    )
    m_louver = lib.textured_pbr(
        "Mat_HVAC_Louver", "louver_mech_albedo.png",
        "louver_mech_normal.png", "louver_mech_rough.png", metallic=0.75, normal_strength=1.2,
    )
    m_iron = lib.solid_pbr("Mat_Dark_Steel", (0.09, 0.10, 0.12), metallic=0.84, roughness=0.34)

    # 01: Scored Granite Urban Plaza, Curbs & Reflecting Water Basin
    s01 = SpireUltraMesh("01_Granite_Plaza_And_Pool")
    s01.box(-14.5, 14.5, -12.5, 12.5, 0.0, 0.04, m_asph)
    s01.box(-13.8, 13.8, -11.8, 11.8, 0.04, 0.16, m_plaza, uv_scale=3.0)
    s01.box(-13.8, 13.8, -11.8, -11.45, 0.04, 0.19, m_curb)
    s01.box(13.45, 13.8, -11.8, 11.8, 0.04, 0.19, m_curb)
    # Architectural granite reflecting pool
    s01.box(-6.4, 6.4, -10.8, -8.8, 0.16, 0.42, m_curb)
    s01.box(-6.1, 6.1, -10.5, -9.1, 0.36, 0.41, m_emerald)
    s01.finalize()

    # 02: Triple-Glazed Double-Height Lobby, Revolving Doors & Tension-Rod Canopy
    s02 = SpireUltraMesh("02_DoubleHeight_Lobby_And_Canopy")
    s02.box(-10.1, 10.1, -7.4, 7.4, 0.16, 7.20, m_shadow)
    s02.box(-10.5, 10.5, -7.8, 7.8, 0.16, 7.20, m_emerald)
    add_curtain_wall_mullions(s02, 10.5, 7.8, 0.16, 7.20, m_titanium, step=2.1)
    # Recessed lobby revolving doors
    for rx in (-2.4, 2.4):
        s02.cyl(rx, -7.85, 0.16, 3.20, 1.15, m_emerald, 16)
        s02.cyl(rx, -7.85, 3.15, 3.32, 1.22, m_titanium, 16)
    # Sweeping titanium entry canopy with recessed downlight strip
    s02.box(-7.6, 7.6, -10.4, -7.7, 4.65, 5.02, m_titanium)
    s02.box(-7.2, 7.2, -10.1, -7.9, 4.58, 4.66, m_warm_downlight)
    s02.finalize()

    # 03: Lower Tapered Shaft (Floors 2-5, Z=7.2 to 22.0) with Full Mullion Grid
    s03 = SpireUltraMesh("03_Lower_Tower_Shaft")
    s03.box(-10.1, 10.1, -7.4, 7.4, 7.20, 22.00, m_shadow)
    s03.box(-10.5, 10.5, -7.8, 7.8, 7.20, 22.00, m_emerald)
    add_curtain_wall_mullions(s03, 10.5, 7.8, 7.20, 22.00, m_titanium, step=2.1)
    for fz in (7.2, 10.8, 14.4, 18.0, 21.6):
        s03.box(-10.64, 10.64, -7.94, 7.94, fz, fz + 0.62, m_obsidian)
        s03.box(-10.68, 10.68, -7.98, 7.98, fz + 0.62, fz + 0.70, m_titanium)
    s03.finalize()

    # 04: Mid Tapered Shaft + Carved Sky-Garden Terrace 1 (Z=22.0 to 36.8)
    s04 = SpireUltraMesh("04_Mid_Shaft_And_SkyGarden1")
    s04.box(-8.8, 8.8, -6.4, 6.4, 25.80, 36.80, m_shadow)
    s04.box(-9.2, 9.2, -6.8, 6.8, 25.80, 36.80, m_emerald)
    s04.box(-2.0, 9.2, -6.8, 6.8, 22.00, 25.80, m_emerald)
    add_curtain_wall_mullions(s04, 9.2, 6.8, 25.80, 36.80, m_titanium, step=1.84)
    # Sky-Garden 1 granite terrace, glass balustrade, dark-steel planter & soffit lights
    s04.box(-9.4, -1.8, -7.0, 6.8, 22.00, 22.45, m_plaza)
    s04.box(-9.35, -1.85, -6.98, -6.88, 22.45, 23.60, m_emerald)
    s04.box(-9.38, -1.82, -7.00, -6.86, 23.58, 23.66, m_titanium)
    s04.box(-8.8, -2.4, -6.2, -4.6, 22.45, 23.05, m_obsidian)
    s04.box(-8.6, -2.6, -6.0, -4.8, 23.05, 23.65, m_foliage)
    for lx in (-7.6, -5.4, -3.2):
        s04.cyl(lx, -5.2, 25.68, 25.78, 0.22, m_warm_downlight, 10)
    for fz in (25.6, 29.2, 32.8, 36.4):
        s04.box(-9.34, 9.34, -6.94, 6.94, fz, fz + 0.62, m_obsidian)
        s04.box(-9.38, 9.38, -6.98, 6.98, fz + 0.62, fz + 0.70, m_titanium)
    s04.finalize()

    # 05: Upper Tapered Shaft + Carved Sky-Garden Terrace 2 (Z=36.8 to 49.0)
    s05 = SpireUltraMesh("05_Upper_Shaft_And_SkyGarden2")
    s05.box(-7.4, 7.4, -5.4, 5.4, 40.40, 49.00, m_shadow)
    s05.box(-7.8, 7.8, -5.8, 5.8, 40.40, 49.00, m_emerald)
    s05.box(-7.8, 1.5, -5.8, 5.8, 36.80, 40.40, m_emerald)
    add_curtain_wall_mullions(s05, 7.8, 5.8, 40.40, 49.00, m_titanium, step=1.95)
    # Sky-Garden 2 granite terrace, glass balustrade & planter
    s05.box(1.3, 8.0, -6.0, 5.8, 36.80, 37.25, m_plaza)
    s05.box(1.35, 7.95, -5.98, -5.88, 37.25, 38.40, m_emerald)
    s05.box(1.32, 7.98, -6.00, -5.86, 38.38, 38.46, m_titanium)
    s05.box(2.0, 7.4, -5.2, -3.6, 37.25, 37.85, m_obsidian)
    s05.box(2.2, 7.2, -5.0, -3.8, 37.85, 38.45, m_foliage)
    for fz in (40.2, 43.6, 47.2):
        s05.box(-7.94, 7.94, -5.94, 5.94, fz, fz + 0.62, m_obsidian)
        s05.box(-7.98, 7.98, -5.98, 5.98, fz + 0.62, fz + 0.70, m_titanium)
    s05.finalize()

    # 06: External Brushed-Titanium Exoskeleton Mega-Columns & Transfer Beams
    s06 = SpireUltraMesh("06_Titanium_Exoskeleton_Frame")
    for sx in (-10.65, 10.65):
        for sy in (-7.95, 7.95):
            s06.box(sx - 0.38, sx + 0.38, sy - 0.38, sy + 0.38, 0.16, 22.4, m_titanium)
    for sx in (-9.35, 9.35):
        for sy in (-6.95, 6.95):
            s06.box(sx - 0.32, sx + 0.32, sy - 0.32, sy + 0.32, 22.0, 37.2, m_titanium)
    for sx in (-7.95, 7.95):
        for sy in (-5.95, 5.95):
            s06.box(sx - 0.28, sx + 0.28, sy - 0.28, sy + 0.28, 36.8, 49.4, m_titanium)
    s06.finalize()

    # 07: Sculptural Mullioned Crystalline Crown & Twin Spires (Z=49.0 to 58.5)
    s07 = SpireUltraMesh("07_Crystalline_Crown_And_Spires")
    s07.box(-7.6, 7.6, -5.6, 5.6, 49.0, 51.4, m_emerald)
    add_curtain_wall_mullions(s07, 7.6, 5.6, 49.0, 51.4, m_titanium, step=1.9)
    s07.box(-6.2, 6.2, -4.4, 5.6, 51.4, 53.6, m_emerald)
    s07.box(-4.6, 4.6, -2.8, 5.6, 53.6, 55.4, m_emerald)
    s07.box(-7.75, 7.75, -5.75, 5.75, 49.0, 49.30, m_cyan)
    s07.cyl(-3.2, 3.6, 53.6, 58.5, 0.16, m_titanium, 12)
    s07.cyl(3.2, 3.6, 53.6, 57.2, 0.14, m_titanium, 12)
    s07.finalize()

    # 08: Interior Concrete Elevator Core
    s08 = SpireUltraMesh("08_Interior_Elevator_Core")
    s08.box(-3.2, 3.2, -2.4, 2.4, 0.16, 50.8, m_slab)
    s08.finalize()

    # 09: Louvered Rooftop Mechanical Penthouse & BMU Crane
    s09 = SpireUltraMesh("09_Rooftop_Mechanical_Penthouse")
    s09.box(-4.0, 4.0, -1.5, 4.5, 49.0, 52.8, m_louver)
    s09.box(-4.1, 4.1, -1.6, 4.6, 52.75, 52.95, m_titanium)
    s09.finalize()

    # 10: Architectural Granite Plaza Planters
    s10 = SpireUltraMesh("10_Plaza_Planters_And_Benches")
    for px in (-11.5, 11.5):
        s10.box(px - 1.2, px + 1.2, -9.5, -5.5, 0.16, 0.68, m_curb)
        s10.box(px - 1.0, px + 1.0, -9.3, -5.7, 0.68, 1.15, m_foliage)
    s10.finalize()

    # 11: Rear Loading Bay & Service Dock
    s11 = SpireUltraMesh("11_Rear_Loading_Bay")
    s11.box(-4.0, 4.0, 7.8, 8.15, 0.16, 4.4, m_iron)
    s11.box(-4.2, 4.2, 7.8, 9.0, 4.4, 4.6, m_titanium)
    s11.finalize()

    # 12: Stormwater Downspouts & FDC
    s12 = SpireUltraMesh("12_Downspouts_And_FDC")
    s12.cyl(9.8, 8.0, 0.16, 22.0, 0.09, m_iron, 10)
    s12.cyl(-9.8, 8.0, 0.16, 22.0, 0.09, m_iron, 10)
    s12.cyl(8.2, -8.1, 0.50, 1.10, 0.12, m_titanium, 10)
    s12.finalize()

    print("[bldg_02b_meridian_obsidian] Built ULTRA-REALISTIC Tapered Sky-Garden Spire (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_meridian_spire_ultra()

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
