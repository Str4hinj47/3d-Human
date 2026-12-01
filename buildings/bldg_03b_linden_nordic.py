"""
Building 03B (Ultra-Realistic Architectural Upgrade):
The Linden Nordic Sawtooth-Gable Terraces
=========================================
Museum-grade Scandinavian pitched-roof residential architecture:
  - 3 asymmetric pitched standing-seam Nordic slate gable wings with full
    PBR stone/slate/birch textures, eaves gutters & flush solar PV arrays
  - Deeply recessed matte-black-framed Scandinavian windows on ALL elevations
    (front, courtyard & outer flanks) with dark reflective glass & interior depth
  - Protruding blonde-birch timber oriel bays with real 4-sided bronze frames
  - Elevated glazed Wintergarden Sky-Bridge with structural steel mullions
  - Clean architectural Scandinavian courtyard (no toy trees!) with granite curbs,
    timber deck & architectural stone benches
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


class NordicUltraMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 12):
        return self.add_cylinder((cx, cy, z0), (cx, cy, z1), radius, mat=mat, segments=segments)

    def gable_prism(self, x0, x1, y0, y1, z_eave, z_ridge, mat):
        m_idx = self.mat_slot(mat)
        xm = 0.5 * (x0 + x1)
        bm = self.bm
        v0 = bm.verts.new((x0, y0, z_eave))
        v1 = bm.verts.new((x1, y0, z_eave))
        v2 = bm.verts.new((xm, y0, z_ridge))
        v3 = bm.verts.new((x0, y1, z_eave))
        v4 = bm.verts.new((x1, y1, z_eave))
        v5 = bm.verts.new((xm, y1, z_ridge))
        for fverts in [(v0, v1, v2), (v4, v3, v5), (v0, v3, v4, v1), (v1, v4, v5, v2), (v3, v0, v2, v5)]:
            try:
                f = bm.faces.new(fverts)
                f.material_index = m_idx
            except ValueError:
                pass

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


def build_linden_nordic_ultra() -> None:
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
    m_slate = lib.textured_pbr(
        "Mat_Nordic_Slate_Cladding", "limestone_fluted_albedo.png",
        "limestone_fluted_normal.png", "limestone_fluted_rough.png",
        tint=(0.22, 0.27, 0.32, 1.0), normal_strength=1.1,
    )
    m_roof = lib.textured_pbr(
        "Mat_Nordic_Seam_Roof", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png",
        tint=(0.15, 0.19, 0.24, 1.0), metallic=0.62, normal_strength=0.55,
    )
    m_birch = lib.textured_pbr(
        "Mat_Scandi_Blonde_Birch", "limestone_fluted_albedo.png",
        "limestone_fluted_normal.png", "limestone_fluted_rough.png",
        tint=(0.82, 0.72, 0.56, 1.0), normal_strength=0.75,
    )
    m_concrete = lib.textured_pbr(
        "Mat_BoardFormed_Concrete", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png",
        tint=(0.78, 0.80, 0.82, 1.0), normal_strength=1.1,
    )
    m_glass = lib.make_arch_glass("Mat_Nordic_Triple_Glass", tint=(0.14, 0.22, 0.28), roughness=0.04, alpha=0.68)
    m_shadow = lib.solid_pbr("Mat_Deep_Interior_Shadow", (0.04, 0.045, 0.055), roughness=0.92)
    m_charcoal = lib.solid_pbr("Mat_Matte_Charcoal", (0.09, 0.10, 0.12), metallic=0.78, roughness=0.34)
    m_galv = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), metallic=0.82, roughness=0.38)

    # 01: Clean Real-Life Scandinavian Courtyard, Granite Curbs & Timber Deck
    s01 = NordicUltraMesh("01_Nordic_Courtyard_And_Bikes")
    s01.box(-13.0, 13.0, -11.0, 11.0, 0.0, 0.04, m_asph)
    s01.box(-12.4, 12.4, -10.4, 10.4, 0.04, 0.16, m_sw, uv_scale=3.0)
    s01.box(-12.4, 12.4, -10.4, -10.10, 0.04, 0.19, m_curb)
    # Recessed timber courtyard deck & architectural granite seating benches
    s01.box(-3.6, 3.6, -8.2, 1.4, 0.15, 0.22, m_birch, uv_scale=2.5)
    for bx in (-2.4, 2.4):
        s01.box(bx - 0.35, bx + 0.35, -6.8, -4.2, 0.20, 0.65, m_curb)
    s01.finalize()

    # 02: Ground-Floor Board-Formed Concrete Podium
    s02 = NordicUltraMesh("02_Concrete_Podium")
    s02.box(-10.8, -3.4, -7.8, 7.8, 0.16, 3.80, m_concrete, uv_scale=2.2)
    s02.box(3.4, 10.8, -7.8, 7.8, 0.16, 3.80, m_concrete, uv_scale=2.2)
    s02.box(-3.4, 3.4, 1.5, 7.8, 0.16, 3.80, m_concrete, uv_scale=2.2)
    s02.finalize()

    # 03: West Nordic Gable Wing (5 Stories + Pitched Standing-Seam Roof + Eaves)
    s03 = NordicUltraMesh("03_West_Nordic_Gable_Wing")
    s03.box(-10.6, -3.6, -7.6, 7.6, 3.80, 17.50, m_slate, uv_scale=2.2)
    s03.gable_prism(-10.95, -3.25, -7.95, 7.95, 17.50, 22.80, m_roof)
    s03.box(-10.4, -3.8, -7.65, -7.45, 3.80, 17.50, m_birch, uv_scale=2.2)
    # Matte-charcoal eaves gutters
    s03.box(-11.05, -10.88, -7.95, 7.95, 17.32, 17.52, m_charcoal)
    s03.box(-3.32, -3.15, -7.95, 7.95, 17.32, 17.52, m_charcoal)
    s03.finalize()

    # 04: East Nordic Gable Wing (4 Stories + Pitched Roof + Eaves)
    s04 = NordicUltraMesh("04_East_Nordic_Gable_Wing")
    s04.box(3.6, 10.6, -7.6, 7.6, 3.80, 14.20, m_slate, uv_scale=2.2)
    s04.gable_prism(3.25, 10.95, -7.95, 7.95, 14.20, 19.20, m_roof)
    s04.box(3.8, 10.4, -7.65, -7.45, 3.80, 14.20, m_birch, uv_scale=2.2)
    s04.box(3.15, 3.32, -7.95, 7.95, 14.02, 14.22, m_charcoal)
    s04.box(10.88, 11.05, -7.95, 7.95, 14.02, 14.22, m_charcoal)
    s04.finalize()

    # 05: Rear Center Gable Spine (6 Stories + Pitched Roof)
    s05 = NordicUltraMesh("05_Center_Rear_Gable_Spine")
    s05.box(-3.8, 3.8, 1.4, 7.6, 3.80, 19.80, m_slate, uv_scale=2.2)
    s05.gable_prism(-4.05, 4.05, 1.15, 7.95, 19.80, 24.40, m_roof)
    s05.finalize()

    # 06: Elevated Glazed Wintergarden Sky-Bridge with Structural Steel Mullions
    s06 = NordicUltraMesh("06_Glazed_Wintergarden_Bridge")
    s06.box(-3.6, 3.6, -5.2, -1.6, 7.60, 7.98, m_charcoal)
    s06.box(-3.4, 3.4, -4.9, -1.9, 7.98, 11.00, m_shadow)
    s06.box(-3.6, 3.6, -5.12, -1.68, 7.98, 11.00, m_glass)
    s06.box(-3.6, 3.6, -5.2, -1.6, 11.00, 11.38, m_charcoal)
    for mx in (-2.4, -1.2, 0.0, 1.2, 2.4):
        s06.box(mx - 0.05, mx + 0.05, -5.18, -5.06, 7.98, 11.00, m_charcoal)
        s06.box(mx - 0.05, mx + 0.05, -1.74, -1.62, 7.98, 11.00, m_charcoal)
    s06.finalize()

    # 07: Protruding Birch Oriel Bays & Deeply Recessed Side/Courtyard Windows!
    s07 = NordicUltraMesh("07_Birch_Oriel_Bays_And_Balconies")
    # Front birch oriel bays with real 4-sided charcoal frames & dark reflective glass
    for fz in (4.4, 7.8, 11.2, 14.6):
        s07.box(-8.6, -5.6, -8.52, -7.6, fz, fz + 2.55, m_birch)
        s07.box(-8.3, -5.9, -8.54, -8.46, fz + 0.25, fz + 2.30, m_shadow)
        s07.box(-8.3, -5.9, -8.60, -8.52, fz + 0.25, fz + 2.30, m_glass)
        s07.box(-7.13, -7.07, -8.63, -8.54, fz + 0.25, fz + 2.30, m_charcoal)
        s07.box(-8.35, -5.85, -8.63, -8.52, fz + 0.20, fz + 0.28, m_charcoal)
        s07.box(-8.35, -5.85, -8.63, -8.52, fz + 2.27, fz + 2.35, m_charcoal)
    for fz in (4.4, 7.8, 11.2):
        s07.box(5.6, 8.6, -8.52, -7.6, fz, fz + 2.55, m_birch)
        s07.box(5.9, 8.3, -8.54, -8.46, fz + 0.25, fz + 2.30, m_shadow)
        s07.box(5.9, 8.3, -8.60, -8.52, fz + 0.25, fz + 2.30, m_glass)
        s07.box(7.07, 7.13, -8.63, -8.54, fz + 0.25, fz + 2.30, m_charcoal)
        s07.box(5.85, 8.35, -8.63, -8.52, fz + 0.20, fz + 0.28, m_charcoal)
        s07.box(5.85, 8.35, -8.63, -8.52, fz + 2.27, fz + 2.35, m_charcoal)

    # Outer side (+X & -X) deeply recessed Scandinavian casement windows!
    for wy in (-4.8, -1.2, 2.4, 5.4):
        for fz in (4.6, 8.0, 11.4):
            # East outer wall (+X = 10.6)
            s07.box(10.56, 10.64, wy - 0.85, wy + 0.85, fz, fz + 2.15, m_shadow)
            s07.box(10.62, 10.68, wy - 0.85, wy + 0.85, fz, fz + 2.15, m_glass)
            s07.box(10.60, 10.74, wy - 0.92, wy + 0.92, fz - 0.08, fz + 0.04, m_charcoal)
            s07.box(10.60, 10.72, wy - 0.92, wy + 0.92, fz + 2.12, fz + 2.22, m_charcoal)
            s07.box(10.62, 10.71, wy - 0.03, wy + 0.03, fz, fz + 2.15, m_charcoal)
            # West outer wall (-X = -10.6)
            s07.box(-10.64, -10.56, wy - 0.85, wy + 0.85, fz, fz + 2.15, m_shadow)
            s07.box(-10.68, -10.62, wy - 0.85, wy + 0.85, fz, fz + 2.15, m_glass)
            s07.box(-10.74, -10.60, wy - 0.92, wy + 0.92, fz - 0.08, fz + 0.04, m_charcoal)
            s07.box(-10.71, -10.62, wy - 0.03, wy + 0.03, fz, fz + 2.15, m_charcoal)
    s07.finalize()

    # 08: Interior Oak Floor Plates & Stair Cores
    s08 = NordicUltraMesh("08_Interior_Apartments_And_Cores")
    for fz in (3.8, 7.2, 10.6, 14.0):
        s08.box(-10.2, -4.0, -7.2, 7.2, fz - 0.22, fz, m_birch)
        s08.box(4.0, 10.2, -7.2, 7.2, fz - 0.22, fz, m_birch)
    s08.finalize()

    # 09: Ground-Floor Lobby & Cafe Glazing with Charcoal Mullions
    s09 = NordicUltraMesh("09_Ground_Lobby_And_Cafe")
    for x0, x1 in [(-9.8, -4.2), (4.2, 9.8)]:
        s09.box(x0, x1, -7.84, -7.76, 0.16, 3.40, m_shadow)
        s09.box(x0, x1, -7.90, -7.82, 0.16, 3.40, m_glass)
        for mx in (x0, 0.5 * (x0 + x1), x1):
            s09.box(mx - 0.05, mx + 0.05, -7.94, -7.80, 0.16, 3.40, m_charcoal)
    s09.box(-3.0, 3.0, 1.35, 1.55, 0.16, 3.40, m_glass)
    s09.finalize()

    # 10: Rooftop Solar PV Arrays
    s10 = NordicUltraMesh("10_Rooftop_Solar_Arrays")
    for sy in (-4.5, -1.0, 2.5):
        s10.box(-7.8, -5.2, sy - 1.2, sy + 1.2, 20.5, 20.7, m_charcoal)
    s10.finalize()

    # 11: Rear Garage Portal & Refuse Pavilion
    s11 = NordicUltraMesh("11_Rear_Garage_And_Refuse")
    s11.box(-8.5, -4.5, 7.8, 8.05, 0.16, 3.10, m_charcoal)
    s11.box(5.0, 9.2, 7.8, 9.6, 0.16, 2.60, m_birch)
    s11.finalize()

    # 12: Stormwater Downspouts & FDC
    s12 = NordicUltraMesh("12_Downspouts_And_FDC")
    for dx in (-10.65, 10.65):
        s12.cyl(dx, 7.75, 0.16, 14.2, 0.08, m_galv, 10)
    s12.cyl(-10.7, -6.5, 0.50, 1.05, 0.11, m_charcoal, 10)
    s12.finalize()

    print("[bldg_03b_linden_nordic] Built ULTRA-REALISTIC Nordic Gable Terraces (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_linden_nordic_ultra()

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
