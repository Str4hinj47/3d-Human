"""
Building 02B (Full Architectural Restructure):
The Meridian Diagrid Tapered Spire (Contemporary Sky-Garden Tower)
==================================================================
Completely distinct silhouette from Building 02 (orthogonal curtain-wall box):
  - Tapered 3-tier sculptural emerald-glass tower rising to 58.0 m
  - Dramatic cantilevered Sky-Garden terrace notches carved out of the shaft
    at Floors 5 and 9 with glowing warm ceilings and greenery planters
  - External titanium-steel structural exoskeleton columns & diagonal bracing
  - Slanted crystalline crown & twin stainless-steel communications spires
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


class SpireMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 14):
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


def build_meridian_spire() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.10, 0.105, 0.115), roughness=0.88)
    m_plaza = lib.textured_pbr("Mat_Granite_Plaza", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png")
    m_titanium = lib.solid_pbr("Mat_Brushed_Titanium", (0.72, 0.75, 0.78), metallic=0.92, roughness=0.22)
    m_obsidian = lib.solid_pbr("Mat_Obsidian_Spandrel", (0.06, 0.08, 0.10), metallic=0.65, roughness=0.24)
    m_emerald = lib.make_arch_glass("Mat_Emerald_Curtain_Glass", tint=(0.24, 0.56, 0.48), roughness=0.04)
    m_foliage = lib.solid_pbr("Mat_SkyGarden_Foliage", (0.14, 0.38, 0.18), roughness=0.78)
    m_warm = lib.solid_pbr("Mat_Warm_Lobby_Glow", (1.0, 0.90, 0.72), roughness=0.18, emission_color=(1.0, 0.85, 0.58), emission_strength=4.5)
    m_cyan = lib.solid_pbr("Mat_Crown_Beacon", (0.45, 0.92, 0.85), roughness=0.15, emission_color=(0.30, 0.90, 0.80), emission_strength=6.0)
    m_galv = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), metallic=0.82, roughness=0.38)

    # 01: Urban Plaza & Reflecting Pool
    s01 = SpireMesh("01_Granite_Plaza_And_Pool")
    s01.box(-14.5, 14.5, -12.5, 12.5, 0.0, 0.04, m_asph)
    s01.box(-13.8, 13.8, -11.8, 11.8, 0.04, 0.16, m_plaza, uv_scale=3.0)
    # Reflecting water basin in front of the lobby
    s01.box(-6.0, 6.0, -10.8, -8.8, 0.16, 0.36, m_obsidian)
    s01.box(-5.8, 5.8, -10.6, -9.0, 0.32, 0.38, m_emerald)
    s01.finalize()

    # 02: Double-Height Triple-Glazed Lobby & Cantilevered Canopy
    s02 = SpireMesh("02_DoubleHeight_Lobby_And_Canopy")
    s02.box(-10.5, 10.5, -7.8, 7.8, 0.16, 7.20, m_emerald)
    s02.box(-10.2, 10.2, -7.5, 7.5, 6.85, 7.15, m_warm)
    # Sweeping titanium cantilevered entry canopy
    s02.box(-7.5, 7.5, -10.2, -7.6, 4.60, 5.05, m_titanium)
    s02.finalize()

    # 03: Lower Tapered Shaft (Floors 2-5, Z=7.2 to 22.0)
    s03 = SpireMesh("03_Lower_Tower_Shaft")
    s03.box(-10.5, 10.5, -7.8, 7.8, 7.20, 22.00, m_emerald)
    for fz in (10.8, 14.4, 18.0, 21.6):
        s03.box(-10.62, 10.62, -7.92, 7.92, fz, fz + 0.55, m_obsidian)
    s03.finalize()

    # 04: Mid Tapered Shaft with Carved Sky-Garden Notch 1 (Z=22.0 to 36.8)
    s04 = SpireMesh("04_Mid_Shaft_And_SkyGarden1")
    # Carved notch on front-left (-X, -Y) at Z=22.0..26.0
    s04.box(-9.2, 9.2, -6.8, 6.8, 25.80, 36.80, m_emerald)
    s04.box(-2.0, 9.2, -6.8, 6.8, 22.00, 25.80, m_emerald)
    # Sky-Garden 1 terrace deck, warm soffit & foliage planters
    s04.box(-9.4, -1.8, -7.0, 6.8, 22.00, 22.45, m_titanium)
    s04.box(-9.0, -2.2, -6.4, -2.0, 22.45, 23.60, m_foliage)
    s04.box(-9.0, -2.0, -6.6, 6.4, 25.55, 25.80, m_warm)
    for fz in (29.2, 32.8, 36.4):
        s04.box(-9.32, 9.32, -6.92, 6.92, fz, fz + 0.55, m_obsidian)
    s04.finalize()

    # 05: Upper Tapered Shaft with Carved Sky-Garden Notch 2 (Z=36.8 to 49.0)
    s05 = SpireMesh("05_Upper_Shaft_And_SkyGarden2")
    # Opposite notch carved on front-right (+X, -Y) at Z=36.8..40.4
    s05.box(-7.8, 7.8, -5.8, 5.8, 40.40, 49.00, m_emerald)
    s05.box(-7.8, 1.5, -5.8, 5.8, 36.80, 40.40, m_emerald)
    # Sky-Garden 2 terrace deck & foliage
    s05.box(1.3, 8.0, -6.0, 5.8, 36.80, 37.25, m_titanium)
    s05.box(1.8, 7.6, -5.4, -1.5, 37.25, 38.40, m_foliage)
    s05.box(1.5, 7.6, -5.6, 5.4, 40.15, 40.40, m_warm)
    for fz in (43.6, 47.2):
        s05.box(-7.92, 7.92, -5.92, 5.92, fz, fz + 0.55, m_obsidian)
    s05.finalize()

    # 06: External Titanium Exoskeleton Fins & Corner Mega-Columns
    s06 = SpireMesh("06_Titanium_Exoskeleton_Frame")
    for sx in (-10.6, 10.6):
        for sy in (-7.9, 7.9):
            s06.box(sx - 0.35, sx + 0.35, sy - 0.35, sy + 0.35, 0.16, 22.4, m_titanium)
    for sx in (-9.3, 9.3):
        for sy in (-6.9, 6.9):
            s06.box(sx - 0.30, sx + 0.30, sy - 0.30, sy + 0.30, 22.0, 37.2, m_titanium)
    for sx in (-7.9, 7.9):
        for sy in (-5.9, 5.9):
            s06.box(sx - 0.28, sx + 0.28, sy - 0.28, sy + 0.28, 36.8, 49.4, m_titanium)
    s06.finalize()

    # 07: Slanted Crystalline Crown & Twin Spires (Z=49.0 to 58.0)
    s07 = SpireMesh("07_Crystalline_Crown_And_Spires")
    # Stepped slanted glass crown
    s07.box(-7.6, 7.6, -5.6, 5.6, 49.0, 51.4, m_emerald)
    s07.box(-6.2, 6.2, -4.4, 5.6, 51.4, 53.6, m_emerald)
    s07.box(-4.6, 4.6, -2.8, 5.6, 53.6, 55.4, m_emerald)
    # Glowing cyan architectural crown light strip
    s07.box(-7.7, 7.7, -5.7, 5.7, 49.0, 49.35, m_cyan)
    # Twin stainless-steel spires reaching 58.5m
    s07.cyl(-3.2, 3.6, 53.6, 58.5, 0.18, m_titanium, 12)
    s07.cyl(3.2, 3.6, 53.6, 57.2, 0.16, m_titanium, 12)
    s07.finalize()

    # 08: Interior Concrete Elevator Core
    s08 = SpireMesh("08_Interior_Elevator_Core")
    s08.box(-3.2, 3.2, -2.4, 2.4, 0.16, 50.8, m_obsidian)
    s08.finalize()

    # 09: Rooftop Mechanical Penthouse
    s09 = SpireMesh("09_Rooftop_Mechanical_Penthouse")
    s09.box(-4.0, 4.0, -1.5, 4.5, 49.0, 52.8, m_galv)
    s09.finalize()

    # 10: Side Plaza Benches & Planters
    s10 = SpireMesh("10_Plaza_Planters_And_Benches")
    for px in (-11.5, 11.5):
        s10.box(px - 1.2, px + 1.2, -9.5, -5.5, 0.16, 0.72, m_obsidian)
        s10.box(px - 1.0, px + 1.0, -9.3, -5.7, 0.72, 1.35, m_foliage)
    s10.finalize()

    # 11: Rear Loading Bay & Service Dock
    s11 = SpireMesh("11_Rear_Loading_Bay")
    s11.box(-4.0, 4.0, 7.8, 8.15, 0.16, 4.4, m_obsidian)
    s11.box(-4.2, 4.2, 7.8, 9.0, 4.4, 4.6, m_titanium)
    s11.finalize()

    # 12: Stormwater & FDC
    s12 = SpireMesh("12_Downspouts_And_FDC")
    s12.cyl(9.8, 8.0, 0.16, 22.0, 0.09, m_galv, 10)
    s12.cyl(-9.8, 8.0, 0.16, 22.0, 0.09, m_galv, 10)
    s12.cyl(8.2, -8.1, 0.50, 1.10, 0.12, m_titanium, 10)
    s12.finalize()

    print("[bldg_02b_meridian_obsidian] Built Tapered Sky-Garden Spire restructure (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_meridian_spire()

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
