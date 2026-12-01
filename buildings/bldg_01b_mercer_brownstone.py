"""
Building 01B (Full Architectural Restructure):
The Mercer Copper-Dome Corner Exchange (Beaux-Arts Mansard & Corner Turret)
===========================================================================
Completely distinct silhouette from Building 01:
  - Grand arched stone ground-floor arcade along both street fronts
  - Chamfered/curved corner rotunda bay rising into a verdigris-copper domed
    corner turret with lantern cupola & finial spire
  - Steeply pitched verdigris-copper Mansard roof with 6 copper-framed dormer windows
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


class BeauxArtsMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 20):
        return self.add_cylinder((cx, cy, z0), (cx, cy, z1), radius, mat=mat, segments=segments)

    def cone(self, cx, cy, z0, z1, r0: float, r1: float, mat, segments: int = 20):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=r0, radius2=r1, depth=z1 - z0,
        )
        verts = res["verts"]
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=verts)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = m_idx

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


def build_mercer_beauxarts() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.10, 0.105, 0.115), roughness=0.88)
    m_sw = lib.textured_pbr("Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png")
    m_curb = lib.solid_pbr("Mat_Granite_Curb", (0.42, 0.41, 0.39), roughness=0.65)
    m_sandstone = lib.textured_pbr("Mat_BeauxArts_Sandstone", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.86, 0.75, 0.62, 1.0))
    m_rusticated = lib.textured_pbr("Mat_Rusticated_Plinth", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.76, 0.68, 0.58, 1.0))
    m_copper = lib.solid_pbr("Mat_Verdigris_Copper", (0.20, 0.48, 0.42), metallic=0.68, roughness=0.34)
    m_brass = lib.solid_pbr("Mat_BeauxArts_Brass", (0.82, 0.66, 0.28), metallic=0.92, roughness=0.22)
    m_iron = lib.solid_pbr("Mat_Wrought_Iron", (0.11, 0.12, 0.14), metallic=0.84, roughness=0.36)
    m_glass = lib.make_arch_glass("Mat_Arched_Glass", tint=(0.72, 0.84, 0.90), roughness=0.05)
    m_warm = lib.solid_pbr("Mat_Warm_Lantern", (1.0, 0.92, 0.72), roughness=0.18, emission_color=(1.0, 0.84, 0.52), emission_strength=5.5)
    m_galv = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), metallic=0.82, roughness=0.38)
    m_tpo = lib.textured_pbr("Mat_TPO_Roof", "tpo_coolroof_albedo.png", "tpo_coolroof_normal.png", "tpo_coolroof_rough.png")

    # 01: Streetscape & Sidewalk
    s01 = BeauxArtsMesh("01_Streetscape_And_Sidewalk")
    s01.box(-10.45, 10.45, -9.15, 9.15, 0.0, 0.04, m_asph)
    s01.box(-9.8, 9.8, -8.5, 8.5, 0.04, 0.16, m_sw, uv_scale=3.0)
    s01.box(-9.8, 9.8, -8.5, -8.25, 0.04, 0.18, m_curb)
    s01.box(9.55, 9.8, -8.5, 8.5, 0.04, 0.18, m_curb)
    for lx in (-8.4, 0.0, 8.4):
        s01.cyl(lx, -7.8, 0.16, 4.2, 0.07, m_iron, 10)
        s01.cyl(lx, -7.8, 4.2, 4.55, 0.20, m_warm, 12)
    s01.finalize()

    # 02: Rusticated Ground-Floor Arcade Podium
    s02 = BeauxArtsMesh("02_Rusticated_Arcade_Podium")
    s02.box(-8.0, 7.6, -6.6, 6.8, 0.16, 4.80, m_rusticated, uv_scale=2.2)
    # Stone cornice belt over ground arcade
    s02.box(-8.25, 7.85, -6.85, 7.05, 4.65, 5.05, m_sandstone)
    # Recessed storefront arcade windows along -Y and +X
    for wx in (-5.6, -2.4, 0.8, 4.0):
        s02.box(wx - 1.1, wx + 1.1, -6.72, -6.50, 0.55, 4.10, m_glass)
        s02.box(wx - 1.18, wx + 1.18, -6.78, -6.52, 4.05, 4.25, m_brass)
    for wy in (-3.6, -0.4, 2.8):
        s02.box(7.50, 7.72, wy - 1.1, wy + 1.1, 0.55, 4.10, m_glass)
    s02.finalize()

    # 03: Sandstone Beaux-Arts Upper Shaft & Pilasters
    s03 = BeauxArtsMesh("03_Sandstone_Upper_Facade")
    s03.box(-7.8, 7.4, -6.4, 6.6, 5.05, 16.40, m_sandstone, uv_scale=2.2)
    # Deep projecting classical cornice at Z=16.4
    s03.box(-8.2, 7.8, -6.8, 7.0, 16.20, 16.85, m_sandstone)
    s03.box(-8.3, 7.9, -6.9, 7.1, 16.80, 17.00, m_copper)
    # Fluted pilasters along front & right facades
    for px in (-7.2, -4.0, -0.8, 2.4, 5.6):
        s03.box(px - 0.28, px + 0.28, -6.62, -6.38, 5.05, 16.20, m_rusticated)
    for py in (-5.0, -1.8, 1.4, 4.6):
        s03.box(7.38, 7.62, py - 0.28, py + 0.28, 5.05, 16.20, m_rusticated)
    s03.finalize()

    # 04: Recessed French Windows & Wrought-Iron Juliet Balconies
    s04 = BeauxArtsMesh("04_French_Windows_And_Balconies")
    for flz in (5.6, 9.2, 12.8):
        for wx in (-5.6, -2.4, 0.8, 4.0):
            s04.box(wx - 0.85, wx + 0.85, -6.50, -6.32, flz, flz + 2.45, m_glass)
            s04.box(wx - 0.92, wx + 0.92, -6.56, -6.36, flz + 2.40, flz + 2.55, m_sandstone)
            # Juliet iron balcony rail
            s04.box(wx - 0.95, wx + 0.95, -6.78, -6.48, flz - 0.08, flz + 0.06, m_sandstone)
            s04.box(wx - 0.95, wx + 0.95, -6.78, -6.72, flz + 0.06, flz + 0.92, m_iron)
        for wy in (-3.4, -0.2, 3.0):
            s04.box(7.32, 7.50, wy - 0.85, wy + 0.85, flz, flz + 2.45, m_glass)
            s04.box(7.48, 7.76, wy - 0.95, wy + 0.95, flz - 0.08, flz + 0.06, m_sandstone)
    s04.finalize()

    # 05: Corner Rotunda Turret & Verdigris-Copper Dome + Cupola
    s05 = BeauxArtsMesh("05_Corner_Rotunda_Copper_Dome")
    tx, ty = 7.1, -6.1
    # Cylindrical stone corner bay rising full height
    s05.cyl(tx, ty, 0.16, 16.85, 2.35, m_sandstone, 20)
    for flz in (5.6, 9.2, 12.8):
        s05.cyl(tx, ty, flz, flz + 2.30, 2.40, m_glass, 20)
        s05.cyl(tx, ty, flz - 0.12, flz, 2.55, m_brass, 20)
    # Steeply curved verdigris-copper dome (3 stepped conical tiers)
    s05.cone(tx, ty, 16.85, 19.20, 2.50, 2.10, m_copper, 20)
    s05.cone(tx, ty, 19.20, 21.10, 2.10, 1.15, m_copper, 20)
    s05.cone(tx, ty, 21.10, 22.10, 1.15, 0.45, m_copper, 20)
    # Glowing lantern cupola & brass finial spire
    s05.cyl(tx, ty, 22.10, 23.10, 0.58, m_warm, 14)
    s05.cone(tx, ty, 23.10, 23.80, 0.68, 0.12, m_copper, 14)
    s05.cyl(tx, ty, 23.80, 25.10, 0.07, m_brass, 8)
    s05.finalize()

    # 06: Steeply Pitched Verdigris-Copper Mansard Roof & Dormers
    s06 = BeauxArtsMesh("06_Copper_Mansard_Roof_And_Dormers")
    # 4-tier stepped Mansard silhouette (Z=17.0 to 20.6)
    for step, (inset, z0, z1) in enumerate([
        (0.0, 17.0, 17.9),
        (0.35, 17.9, 18.8),
        (0.75, 18.8, 19.7),
        (1.20, 19.7, 20.5),
    ]):
        s06.box(-7.8 + inset, 7.4 - inset, -6.4 + inset, 6.6 - inset, z0, z1, m_copper)
    # Flat central TPO crown deck inside Mansard
    s06.box(-6.4, 6.0, -5.0, 5.2, 20.45, 20.65, m_tpo)
    # 4 front & 3 side copper-framed dormer windows
    for dx in (-5.6, -2.4, 0.8, 4.0):
        s06.box(dx - 0.72, dx + 0.72, -6.55, -5.50, 17.30, 19.45, m_copper)
        s06.box(dx - 0.52, dx + 0.52, -6.60, -6.48, 17.55, 19.15, m_glass)
        s06.box(dx - 0.80, dx + 0.80, -6.62, -5.45, 19.45, 19.65, m_brass)
    for dy in (-3.4, -0.2, 3.0):
        s06.box(6.40, 7.55, dy - 0.72, dy + 0.72, 17.30, 19.45, m_copper)
        s06.box(7.48, 7.60, dy - 0.52, dy + 0.52, 17.55, 19.15, m_glass)
    s06.finalize()

    # 07: Interior Floor Plates & Central Stair Core
    s07 = BeauxArtsMesh("07_Interior_Floors_And_Core")
    for fz in (4.8, 8.6, 12.2, 16.0):
        s07.box(-7.2, 6.8, -5.8, 6.0, fz - 0.25, fz, m_rusticated)
    s07.box(-2.0, 2.0, -1.5, 2.5, 0.16, 19.8, m_sandstone)
    s07.finalize()

    # 08: Grand Entry Canopy & Brass Revolving Vestibule
    s08 = BeauxArtsMesh("08_Entry_Canopy_And_Vestibule")
    s08.box(-3.2, 1.6, -7.8, -6.5, 4.25, 4.65, m_copper)
    s08.box(-3.3, 1.7, -7.88, -6.5, 4.60, 4.74, m_brass)
    s08.cyl(-0.8, -6.6, 0.16, 3.40, 1.15, m_glass, 16)
    s08.cyl(-0.8, -6.6, 3.35, 3.55, 1.22, m_brass, 16)
    s08.finalize()

    # 09: Rooftop Mechanical & Skylight Well
    s09 = BeauxArtsMesh("09_Rooftop_Mechanical_And_Skylight")
    s09.box(-4.2, -0.8, 0.5, 3.6, 20.6, 22.1, m_galv)
    s09.box(0.8, 4.2, -2.5, 1.5, 20.6, 21.5, m_glass)
    s09.finalize()

    # 10: Rear Service Alley & Fire Escape
    s10 = BeauxArtsMesh("10_Rear_Fire_Escape")
    for fz in (5.2, 8.8, 12.4):
        s10.box(-4.5, -1.5, 6.6, 7.6, fz, fz + 0.14, m_iron)
        s10.box(-4.5, -1.5, 7.52, 7.60, fz + 0.14, fz + 1.05, m_iron)
    s10.finalize()

    # 11: Rear Loading Door & Refuse Enclosure
    s11 = BeauxArtsMesh("11_Rear_Loading_And_Refuse")
    s11.box(1.5, 4.8, 6.6, 6.85, 0.16, 3.40, m_iron)
    s11.box(1.4, 4.9, 6.6, 7.50, 3.40, 3.55, m_galv)
    s11.finalize()

    # 12: Stormwater Downspouts & Brass FDC
    s12 = BeauxArtsMesh("12_Downspouts_And_FDC")
    for dx in (-7.6, 6.8):
        s12.cyl(dx, 6.72, 0.16, 16.8, 0.08, m_copper, 10)
    s12.cyl(-7.9, -4.5, 0.50, 1.05, 0.11, m_brass, 10)
    s12.finalize()

    print("[bldg_01b_mercer_brownstone] Built Beaux-Arts Copper-Dome restructure (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_mercer_beauxarts()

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
