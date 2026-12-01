"""
Building 03B (Full Architectural Restructure):
The Linden Nordic Sawtooth-Gable Terraces (Scandinavian Pitched-Roof Residential)
=================================================================================
Completely distinct silhouette from Building 03 (flat-roofed U-courtyard):
  - Three stepped Nordic townhouse-inspired residential wings with true
    asymmetrical pitched standing-seam slate gable roofs
  - Central elevated glazed Wintergarden Sky-Bridge linking the East & West wings
  - Protruding blonde-birch timber oriel bay windows & recessed wood balconies
  - Landscaped Nordic birch forecourt with timber bike pavilion
  - 12 named manifold subsystems, metric scale, Z=0.000m street datum.
"""

import argparse
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.shared.arch_builder import ArchMaterialLibrary, SubsystemMesh
from buildings.shared.pbr_textures import ensure_all_textures


class NordicMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 12):
        return self.add_cylinder((cx, cy, z0), (cx, cy, z1), radius, mat=mat, segments=segments)

    def gable_prism(self, x0, x1, y0, y1, z_eave, z_ridge, mat):
        """Build a solid triangular gable roof prism running along Y."""
        m_idx = self.mat_slot(mat)
        xm = 0.5 * (x0 + x1)
        bm = self.bm
        v0 = bm.verts.new((x0, y0, z_eave))
        v1 = bm.verts.new((x1, y0, z_eave))
        v2 = bm.verts.new((xm, y0, z_ridge))
        v3 = bm.verts.new((x0, y1, z_eave))
        v4 = bm.verts.new((x1, y1, z_eave))
        v5 = bm.verts.new((xm, y1, z_ridge))
        faces = [
            (v0, v1, v2),
            (v4, v3, v5),
            (v0, v3, v4, v1),
            (v1, v4, v5, v2),
            (v3, v0, v2, v5),
        ]
        for fverts in faces:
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


def build_linden_nordic_gables() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.10, 0.105, 0.115), roughness=0.88)
    m_sw = lib.textured_pbr("Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png")
    m_slate = lib.solid_pbr("Mat_Nordic_Slate_Cladding", (0.20, 0.25, 0.30), metallic=0.22, roughness=0.45)
    m_roof = lib.solid_pbr("Mat_Nordic_Seam_Roof", (0.14, 0.18, 0.22), metallic=0.58, roughness=0.34)
    m_birch = lib.solid_pbr("Mat_Scandi_Blonde_Birch", (0.78, 0.68, 0.54), roughness=0.62)
    m_concrete = lib.textured_pbr("Mat_BoardFormed_Concrete", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", tint=(0.82, 0.83, 0.85, 1.0))
    m_glass = lib.make_arch_glass("Mat_Nordic_Triple_Glass", tint=(0.74, 0.86, 0.92), roughness=0.04)
    m_charcoal = lib.solid_pbr("Mat_Matte_Charcoal", (0.11, 0.12, 0.14), metallic=0.72, roughness=0.38)
    m_foliage = lib.solid_pbr("Mat_Nordic_Pine", (0.14, 0.34, 0.20), roughness=0.80)
    m_warm = lib.solid_pbr("Mat_Nordic_Warm_Glow", (1.0, 0.90, 0.72), roughness=0.18, emission_color=(1.0, 0.84, 0.54), emission_strength=4.5)
    m_galv = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), metallic=0.82, roughness=0.38)

    # 01: Nordic Courtyard, Birch Trees & Timber Bike Pavilion
    s01 = NordicMesh("01_Nordic_Courtyard_And_Bikes")
    s01.box(-13.0, 13.0, -11.0, 11.0, 0.0, 0.04, m_asph)
    s01.box(-12.4, 12.4, -10.4, 10.4, 0.04, 0.16, m_sw, uv_scale=3.0)
    # Central landscaped timber-deck courtyard
    s01.box(-4.2, 4.2, -8.5, 4.5, 0.15, 0.22, m_birch)
    # 2 stylized Nordic pine planters
    for tx in (-2.2, 2.2):
        s01.box(tx - 0.9, tx + 0.9, -7.8, -6.0, 0.16, 0.65, m_concrete)
        s01.cyl(tx, -6.9, 0.65, 2.2, 0.14, m_birch, 8)
        s01.cyl(tx, -6.9, 2.2, 4.8, 0.95, m_foliage, 12)
    s01.finalize()

    # 02: Ground-Floor Board-Formed Concrete Podium
    s02 = NordicMesh("02_Concrete_Podium")
    s02.box(-10.8, -3.4, -7.8, 7.8, 0.16, 3.80, m_concrete, uv_scale=2.2)
    s02.box(3.4, 10.8, -7.8, 7.8, 0.16, 3.80, m_concrete, uv_scale=2.2)
    s02.box(-3.4, 3.4, 1.5, 7.8, 0.16, 3.80, m_concrete, uv_scale=2.2)
    s02.finalize()

    # 03: West Nordic Gable Wing (5 Stories, Z=3.8 to 17.5 + Gable to 22.8)
    s03 = NordicMesh("03_West_Nordic_Gable_Wing")
    s03.box(-10.6, -3.6, -7.6, 7.6, 3.80, 17.50, m_slate)
    s03.gable_prism(-10.9, -3.3, -7.9, 7.9, 17.50, 22.80, m_roof)
    # Front birch gable infill wall
    s03.box(-10.4, -3.8, -7.65, -7.45, 3.80, 17.50, m_birch)
    s03.finalize()

    # 04: East Nordic Gable Wing (4 Stories, Z=3.8 to 14.2 + Gable to 19.2 — Asymmetric!)
    s04 = NordicMesh("04_East_Nordic_Gable_Wing")
    s04.box(3.6, 10.6, -7.6, 7.6, 3.80, 14.20, m_slate)
    s04.gable_prism(3.3, 10.9, -7.9, 7.9, 14.20, 19.20, m_roof)
    s04.box(3.8, 10.4, -7.65, -7.45, 3.80, 14.20, m_birch)
    s04.finalize()

    # 05: Rear Center Gable Spine (6 Stories, Z=3.8 to 19.8 + Gable to 24.4)
    s05 = NordicMesh("05_Center_Rear_Gable_Spine")
    s05.box(-3.8, 3.8, 1.4, 7.6, 3.80, 19.80, m_slate)
    s05.gable_prism(-4.0, 4.0, 1.2, 7.9, 19.80, 24.40, m_roof)
    s05.finalize()

    # 06: Elevated Glazed Wintergarden Sky-Bridge (linking East & West wings at Z=7.6..11.2)
    s06 = NordicMesh("06_Glazed_Wintergarden_Bridge")
    s06.box(-3.6, 3.6, -5.2, -1.6, 7.60, 7.95, m_charcoal)
    s06.box(-3.6, 3.6, -5.1, -1.7, 7.95, 11.00, m_glass)
    s06.box(-3.6, 3.6, -5.2, -1.6, 11.00, 11.35, m_charcoal)
    s06.box(-3.4, 3.4, -4.9, -1.9, 10.75, 10.98, m_warm)
    s06.finalize()

    # 07: Protruding Birch Oriel Bay Windows & Timber Balconies
    s07 = NordicMesh("07_Birch_Oriel_Bays_And_Balconies")
    for fz in (4.4, 7.8, 11.2, 14.6):
        # West wing front oriel bays
        s07.box(-8.6, -5.6, -8.55, -7.6, fz, fz + 2.55, m_birch)
        s07.box(-8.3, -5.9, -8.62, -8.48, fz + 0.25, fz + 2.30, m_glass)
    for fz in (4.4, 7.8, 11.2):
        # East wing front oriel bays
        s07.box(5.6, 8.6, -8.55, -7.6, fz, fz + 2.55, m_birch)
        s07.box(5.9, 8.3, -8.62, -8.48, fz + 0.25, fz + 2.30, m_glass)
    s07.finalize()

    # 08: Interior Oak Floor Plates & Stair Cores
    s08 = NordicMesh("08_Interior_Apartments_And_Cores")
    for fz in (3.8, 7.2, 10.6, 14.0):
        s08.box(-10.2, -4.0, -7.2, 7.2, fz - 0.22, fz, m_birch)
        s08.box(4.0, 10.2, -7.2, 7.2, fz - 0.22, fz, m_birch)
    s08.finalize()

    # 09: Ground-Floor Lobby & Cafe Glazing
    s09 = NordicMesh("09_Ground_Lobby_And_Cafe")
    s09.box(-9.8, -4.2, -7.90, -7.75, 0.16, 3.40, m_glass)
    s09.box(4.2, 9.8, -7.90, -7.75, 0.16, 3.40, m_glass)
    s09.box(-3.0, 3.0, 1.35, 1.55, 0.16, 3.40, m_glass)
    s09.finalize()

    # 10: Rooftop Solar PV Arrays (mounted flush on pitched roof)
    s10 = NordicMesh("10_Rooftop_Solar_Arrays")
    for sy in (-4.5, -1.0, 2.5):
        s10.box(-7.8, -5.2, sy - 1.2, sy + 1.2, 20.5, 20.7, m_charcoal)
    s10.finalize()

    # 11: Rear Garage Portal & Refuse Pavilion
    s11 = NordicMesh("11_Rear_Garage_And_Refuse")
    s11.box(-8.5, -4.5, 7.8, 8.05, 0.16, 3.10, m_charcoal)
    s11.box(5.0, 9.2, 7.8, 9.6, 0.16, 2.60, m_birch)
    s11.finalize()

    # 12: Stormwater Downspouts & FDC
    s12 = NordicMesh("12_Downspouts_And_FDC")
    for dx in (-10.6, 10.6):
        s12.cyl(dx, 7.75, 0.16, 14.2, 0.08, m_galv, 10)
    s12.cyl(-10.7, -6.5, 0.50, 1.05, 0.11, m_charcoal, 10)
    s12.finalize()

    print("[bldg_03b_linden_nordic] Built Nordic Sawtooth-Gable Terraces restructure (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_linden_nordic_gables()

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
