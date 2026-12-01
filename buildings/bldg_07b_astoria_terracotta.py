"""
Building 07B (Full Architectural Restructure):
The Grand Astoria: Twin-Spire Art-Deco Ziggurat Hotel & Sky-Bridge
==================================================================
Completely distinct silhouette from Building 07 (single central shaft + conservatory):
  - Monumental H-shaped Twin-Tower Art-Deco Ziggurat hotel in warm terracotta
  - Elevated 2-story glazed Sky-Bridge linking the West & East towers at Z=17.5..23.5 m
  - Twin stepped Art-Deco crowns with glowing golden lanterns & brass needle spires (36.5 m)
  - Grand black-granite arrival podium with brass portico & valet plaza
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


class ZigguratMesh(SubsystemMesh):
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


def build_astoria_twin_ziggurat() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.10, 0.105, 0.115), roughness=0.88)
    m_sw = lib.textured_pbr("Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png")
    m_granite = lib.solid_pbr("Mat_Black_Granite", (0.07, 0.075, 0.085), metallic=0.15, roughness=0.28)
    m_terracotta = lib.textured_pbr("Mat_JazzAge_Terracotta", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.80, 0.42, 0.28, 1.0))
    m_brass = lib.solid_pbr("Mat_Deco_Brass", (0.86, 0.68, 0.26), metallic=0.94, roughness=0.20)
    m_bronze = lib.solid_pbr("Mat_Dark_Bronze", (0.16, 0.12, 0.09), metallic=0.82, roughness=0.34)
    m_glass = lib.make_arch_glass("Mat_Hotel_Suite_Glass", tint=(0.74, 0.84, 0.88), roughness=0.05)
    m_carpet = lib.solid_pbr("Mat_Arrival_Carpet", (0.52, 0.06, 0.09), roughness=0.88)
    m_warm = lib.solid_pbr("Mat_Deco_Lantern_Glow", (1.0, 0.88, 0.62), roughness=0.18, emission_color=(1.0, 0.82, 0.46), emission_strength=6.0)
    m_galv = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), metallic=0.82, roughness=0.38)

    # 01: Valet Plaza & Red Carpet
    s01 = ZigguratMesh("01_Valet_Plaza_And_RedCarpet")
    s01.box(-12.0, 12.0, -10.0, 10.0, 0.0, 0.04, m_asph)
    s01.box(-11.4, 11.4, -9.4, 9.4, 0.04, 0.16, m_sw, uv_scale=3.0)
    s01.box(-1.8, 1.8, -9.2, -6.2, 0.15, 0.19, m_carpet)
    for lx in (-9.6, 9.6):
        s01.cyl(lx, -8.6, 0.16, 4.4, 0.08, m_bronze, 10)
        s01.cyl(lx, -8.6, 4.4, 4.8, 0.22, m_warm, 12)
    s01.finalize()

    # 02: Black Granite Grand Arrival Podium (Z=0.16 to 6.2)
    s02 = ZigguratMesh("02_BlackGranite_Grand_Podium")
    s02.box(-10.2, 10.2, -6.6, 6.8, 0.16, 6.20, m_granite)
    s02.box(-10.4, 10.4, -6.8, 7.0, 5.95, 6.35, m_brass)
    s02.finalize()

    # 03: Brass Art-Deco Marquee & Revolving Door
    s03 = ZigguratMesh("03_Brass_Marquee_And_Entry")
    s03.box(-4.2, 4.2, -9.0, -6.6, 4.20, 5.20, m_bronze)
    s03.box(-4.35, 4.35, -9.12, -6.6, 5.15, 5.35, m_brass)
    s03.cyl(0.0, -6.6, 0.16, 3.60, 1.35, m_glass, 16)
    s03.cyl(0.0, -6.6, 3.55, 3.75, 1.45, m_brass, 16)
    s03.finalize()

    # 04: West Terracotta Ziggurat Tower (X=-9.6 to -2.4, Z=6.35 to 30.8)
    s04 = ZigguratMesh("04_West_Terracotta_Tower")
    s04.box(-9.6, -2.4, -5.8, 5.8, 6.35, 24.50, m_terracotta, uv_scale=2.2)
    s04.box(-8.8, -3.2, -5.0, 5.0, 24.50, 28.40, m_terracotta, uv_scale=2.2)
    s04.box(-7.8, -4.2, -4.0, 4.0, 28.40, 31.20, m_terracotta, uv_scale=2.2)
    s04.box(-8.0, -4.0, -4.2, 4.2, 31.05, 31.35, m_brass)
    s04.finalize()

    # 05: East Terracotta Ziggurat Tower (X=+2.4 to +9.6, Z=6.35 to 30.8)
    s05 = ZigguratMesh("05_East_Terracotta_Tower")
    s05.box(2.4, 9.6, -5.8, 5.8, 6.35, 24.50, m_terracotta, uv_scale=2.2)
    s05.box(3.2, 8.8, -5.0, 5.0, 24.50, 28.40, m_terracotta, uv_scale=2.2)
    s05.box(4.2, 7.8, -4.0, 4.0, 28.40, 31.20, m_terracotta, uv_scale=2.2)
    s05.box(4.0, 8.0, -4.2, 4.2, 31.05, 31.35, m_brass)
    s05.finalize()

    # 06: Elevated 2-Story Glazed Sky-Bridge (linking both towers at Z=17.5 to 23.2)
    s06 = ZigguratMesh("06_Glazed_SkyBridge_Lounge")
    s06.box(-2.6, 2.6, -3.8, 3.8, 17.50, 18.10, m_bronze)
    s06.box(-2.6, 2.6, -3.6, 3.6, 18.10, 22.80, m_glass)
    s06.box(-2.6, 2.6, -3.8, 3.8, 22.80, 23.40, m_brass)
    s06.box(-2.2, 2.2, -3.2, 3.2, 22.45, 22.75, m_warm)
    s06.finalize()

    # 07: Twin Glowing Art-Deco Lantern Crowns & Brass Needle Spires (reaching 36.8m!)
    s07 = ZigguratMesh("07_Twin_Deco_Spires_And_Lanterns")
    for tx in (-6.0, 6.0):
        s07.box(tx - 1.2, tx + 1.2, -1.2, 1.2, 31.35, 33.40, m_warm)
        s07.box(tx - 1.35, tx + 1.35, -1.35, 1.35, 33.40, 33.75, m_brass)
        s07.cyl(tx, 0.0, 33.75, 36.80, 0.14, m_brass, 12)
    s07.finalize()

    # 08: Recessed Bronze Spandrels & Hotel Suite Glazing
    s08 = ZigguratMesh("08_Bronze_Spandrels_And_Windows")
    for wx in (-7.8, -4.2, 4.2, 7.8):
        s08.box(wx - 0.95, wx + 0.95, -5.90, -5.72, 7.2, 23.8, m_glass)
        for fz in (10.4, 13.8, 17.2, 20.6):
            s08.box(wx - 0.98, wx + 0.98, -5.94, -5.74, fz, fz + 0.65, m_bronze)
    s08.finalize()

    # 09: Rooftop Mechanical Enclosures (on Podium Roof)
    s09 = ZigguratMesh("09_Podium_Mechanical")
    s09.box(-2.0, 2.0, 1.5, 5.5, 6.35, 8.20, m_galv)
    s09.finalize()

    # 10: Podium Courtyard Terrace Balustrades
    s10 = ZigguratMesh("10_Podium_Terrace_Balustrades")
    s10.box(-2.4, 2.4, -6.5, -6.38, 6.35, 7.45, m_glass)
    s10.box(-2.4, 2.4, -6.52, -6.36, 7.42, 7.52, m_brass)
    s10.finalize()

    # 11: Rear Valet & Luggage Service Dock
    s11 = ZigguratMesh("11_Rear_Service_Dock")
    s11.box(-3.2, 3.2, 6.8, 7.05, 0.16, 3.80, m_bronze)
    s11.finalize()

    # 12: Stormwater Downspouts & Brass FDC
    s12 = ZigguratMesh("12_Downspouts_And_FDC")
    for dx in (-9.6, 9.6):
        s12.cyl(dx, 6.9, 0.16, 24.5, 0.08, m_bronze, 10)
    s12.cyl(-10.1, -4.2, 0.50, 1.10, 0.12, m_brass, 10)
    s12.finalize()

    print("[bldg_07b_astoria_terracotta] Built Twin-Spire Ziggurat & Sky-Bridge restructure (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_astoria_twin_ziggurat()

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
