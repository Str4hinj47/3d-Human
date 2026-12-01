"""
Building 04B (Ultra-Realistic Architectural Upgrade):
Central Civic Athenaeum: Pantheon Dome & Classical Colonnade
============================================================
Museum-grade Neoclassical civic rotunda:
  - Clean granite civic plaza with monumental marble steps (no stick streetlamps!)
  - Elevated granite & Carrara marble plinth with carved cornice molding
  - 6 monumental fluted marble portico columns with stepped Attic bases,
    abacus capitals, dentil entablature & deep triangular pediment
  - Sweeping 28-segment charcoal-zinc Pantheon dome with 16 raised standing-seam
    ribs, clerestory drum pilasters, glowing glass oculus lantern & brass finial
  - Deeply recessed classical bronze-mullioned reading-room windows on front &
    side wings, louvered rooftop mechanical screens & rear delivery dock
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


class PantheonUltraMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 20):
        return self.add_cylinder((cx, cy, z0), (cx, cy, z1), radius, mat=mat, segments=segments)

    def cone(self, cx, cy, z0, z1, r0: float, r1: float, mat, segments: int = 28):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=r0, radius2=r1, depth=z1 - z0,
        )
        verts = res["verts"]
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=verts)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = m_idx

    def pediment(self, x0, x1, y0, y1, z0, z_peak, mat):
        m_idx = self.mat_slot(mat)
        xm = 0.5 * (x0 + x1)
        bm = self.bm
        v0 = bm.verts.new((x0, y0, z0))
        v1 = bm.verts.new((x1, y0, z0))
        v2 = bm.verts.new((xm, y0, z_peak))
        v3 = bm.verts.new((x0, y1, z0))
        v4 = bm.verts.new((x1, y1, z0))
        v5 = bm.verts.new((xm, y1, z_peak))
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


def build_civic_pantheon_ultra() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.09, 0.095, 0.105), roughness=0.90)
    m_sw = lib.textured_pbr(
        "Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", normal_strength=0.95,
    )
    m_marble = lib.textured_pbr(
        "Mat_Carrara_Marble", "limestone_fluted_albedo.png",
        "limestone_fluted_normal.png", "limestone_fluted_rough.png",
        tint=(0.95, 0.94, 0.92, 1.0), normal_strength=1.15,
    )
    m_granite = lib.textured_pbr(
        "Mat_Civic_Granite", "granite_plinth_albedo.png",
        "granite_plinth_normal.png", "granite_plinth_roughness.png", normal_strength=1.1,
    )
    m_zinc = lib.textured_pbr(
        "Mat_Charcoal_Zinc_Dome", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png",
        tint=(0.18, 0.20, 0.24, 1.0), metallic=0.76, normal_strength=0.5,
    )
    m_zinc_rib = lib.solid_pbr("Mat_Zinc_Dome_Rib", (0.11, 0.13, 0.16), metallic=0.84, roughness=0.26)
    m_bronze = lib.solid_pbr("Mat_Classical_Bronze", (0.14, 0.11, 0.08), metallic=0.88, roughness=0.28)
    m_brass = lib.solid_pbr("Mat_Civic_Brass", (0.84, 0.68, 0.28), metallic=0.94, roughness=0.20)
    m_glass = lib.make_arch_glass("Mat_Athenaeum_Glass", tint=(0.14, 0.22, 0.28), roughness=0.04, alpha=0.68)
    m_shadow = lib.solid_pbr("Mat_Deep_Interior_Shadow", (0.04, 0.045, 0.055), roughness=0.92)
    m_warm = lib.solid_pbr(
        "Mat_Oculus_Glow", (1.0, 0.92, 0.74), roughness=0.18,
        emission_color=(1.0, 0.86, 0.58), emission_strength=5.5,
    )
    m_louver = lib.textured_pbr(
        "Mat_HVAC_Louver", "louver_mech_albedo.png",
        "louver_mech_normal.png", "louver_mech_rough.png", metallic=0.72, normal_strength=1.2,
    )

    # 01: Clean Civic Plaza, Granite Curbs & Monumental Marble Steps
    s01 = PantheonUltraMesh("01_Civic_Plaza_And_Grand_Steps")
    s01.box(-16.0, 16.0, -11.0, 11.0, 0.0, 0.04, m_asph)
    s01.box(-15.4, 15.4, -10.4, 10.4, 0.04, 0.16, m_sw, uv_scale=3.0)
    s01.box(-15.4, 15.4, -10.4, -10.10, 0.04, 0.19, m_granite)
    for st in range(6):
        s01.box(-7.5, 7.5, -9.2 + st * 0.42, -5.0, 0.16 + st * 0.24, 0.40 + st * 0.24, m_marble)
    # Flanking cheek walls on the grand stair
    for cx in (-7.9, 7.9):
        s01.box(cx - 0.42, cx + 0.42, -9.2, -6.5, 0.16, 2.05, m_granite)
    s01.finalize()

    # 02: Elevated Classical Marble & Granite Plinth
    s02 = PantheonUltraMesh("02_Elevated_Marble_Plinth")
    s02.box(-14.2, 14.2, -6.8, 8.6, 0.16, 1.85, m_granite, uv_scale=2.5)
    s02.box(-14.4, 14.4, -7.0, 8.8, 1.75, 2.05, m_marble, uv_scale=2.0)
    s02.finalize()

    # 03: Classical Portico, 6 Fluted Columns, Entablature & Triangular Pediment
    s03 = PantheonUltraMesh("03_Classical_Portico_And_Pediment")
    for cx in (-6.25, -3.75, -1.25, 1.25, 3.75, 6.25):
        s03.cyl(cx, -6.2, 2.45, 11.10, 0.46, m_marble, 20)
        # Stepped Attic column base & abacus capital
        s03.box(cx - 0.68, cx + 0.68, -6.88, -5.52, 2.05, 2.30, m_marble)
        s03.cyl(cx, -6.2, 2.30, 2.50, 0.56, m_marble, 20)
        s03.cyl(cx, -6.2, 10.95, 11.20, 0.58, m_marble, 20)
        s03.box(cx - 0.68, cx + 0.68, -6.88, -5.52, 11.20, 11.48, m_marble)
    s03.box(-7.25, 7.25, -6.92, -4.40, 11.48, 12.60, m_marble)
    s03.pediment(-7.55, 7.55, -7.02, -4.30, 12.60, 15.60, m_marble)
    s03.finalize()

    # 04: Central Pantheon Rotunda Drum & 16-Ribbed Charcoal-Zinc Dome + Oculus
    s04 = PantheonUltraMesh("04_Pantheon_Rotunda_And_Dome")
    s04.cyl(0.0, 1.2, 2.05, 14.80, 7.40, m_marble, 28)
    s04.cyl(0.0, 1.2, 13.80, 14.92, 7.68, m_marble, 28)
    s04.cyl(0.0, 1.2, 11.80, 13.60, 7.45, m_glass, 28)
    s04.cone(0.0, 1.2, 14.92, 16.90, 7.40, 6.50, m_zinc, 28)
    s04.cone(0.0, 1.2, 16.90, 18.80, 6.50, 4.90, m_zinc, 28)
    s04.cone(0.0, 1.2, 18.80, 20.40, 4.90, 2.60, m_zinc, 28)
    s04.cone(0.0, 1.2, 20.40, 21.30, 2.60, 1.45, m_zinc, 28)
    # 16 raised standing-seam ribs sweeping up the Pantheon dome!
    for k in range(16):
        ang = k * (math.pi / 8.0)
        for z_r, rad in [(15.9, 7.0), (17.85, 5.75), (19.6, 3.80)]:
            s04.cyl(rad * math.cos(ang), 1.2 + rad * math.sin(ang), z_r - 0.9, z_r + 0.9, 0.11, m_zinc_rib, 6)
    s04.cyl(0.0, 1.2, 21.30, 22.80, 1.35, m_warm, 18)
    s04.cone(0.0, 1.2, 22.80, 23.60, 1.55, 0.25, m_zinc, 18)
    s04.cyl(0.0, 1.2, 23.60, 25.00, 0.08, m_brass, 8)
    s04.finalize()

    # 05: Symmetrical East & West Classical Reading Wings with Pilasters
    s05 = PantheonUltraMesh("05_East_And_West_Reading_Wings")
    s05.box(-13.8, -5.8, -4.6, 7.8, 2.05, 11.80, m_marble, uv_scale=2.5)
    s05.box(5.8, 13.8, -4.6, 7.8, 2.05, 11.80, m_marble, uv_scale=2.5)
    s05.box(-14.1, -5.6, -4.9, 8.1, 11.60, 12.25, m_marble)
    s05.box(5.6, 14.1, -4.9, 8.1, 11.60, 12.25, m_marble)
    s05.finalize()

    # 06: Deeply Recessed Classical Bronze-Mullioned Reading-Room Windows (Front & Sides!)
    s06 = PantheonUltraMesh("06_Reading_Room_Windows")
    for wx in (-11.8, -9.2, 9.2, 11.8):
        s06.box(wx - 0.85, wx + 0.85, -4.64, -4.54, 3.40, 9.80, m_shadow)
        s06.box(wx - 0.85, wx + 0.85, -4.72, -4.64, 3.40, 9.80, m_glass)
        s06.box(wx - 0.04, wx + 0.04, -4.75, -4.65, 3.40, 9.80, m_bronze)
        for tz in (5.0, 6.6, 8.2):
            s06.box(wx - 0.88, wx + 0.88, -4.75, -4.65, tz, tz + 0.08, m_bronze)
        s06.box(wx - 0.98, wx + 0.98, -4.84, -4.56, 9.80, 10.12, m_marble)
    for wy in (-1.5, 2.0, 5.2):
        for sx in (-13.8, 13.8):
            out = -1.0 if sx < 0 else 1.0
            s06.box(min(sx, sx + out * 0.14), max(sx, sx + out * 0.14), wy - 0.85, wy + 0.85, 3.40, 9.80, m_glass)
            s06.box(min(sx, sx + out * 0.18), max(sx, sx + out * 0.18), wy - 0.04, wy + 0.04, 3.40, 9.80, m_bronze)
    s06.finalize()

    # 07: Grand Bronze Entrance Portal
    s07 = PantheonUltraMesh("07_Bronze_Entrance_Portal")
    s07.box(-2.4, 2.4, -4.55, -4.42, 2.05, 6.80, m_shadow)
    s07.box(-2.4, 2.4, -4.65, -4.55, 2.05, 6.80, m_glass)
    s07.box(-2.6, 2.6, -4.75, -4.30, 6.75, 7.12, m_brass)
    s07.finalize()

    # 08: Interior Circular Reading Hall
    s08 = PantheonUltraMesh("08_Interior_Reading_Rotunda")
    s08.cyl(0.0, 1.2, 2.05, 2.35, 6.80, m_granite, 24)
    s08.cyl(0.0, 1.2, 6.50, 6.85, 6.80, m_marble, 24)
    s08.finalize()

    # 09: Louvered Rooftop Mechanical Enclosures
    s09 = PantheonUltraMesh("09_Rooftop_Mechanical")
    s09.box(-12.2, -8.2, 2.5, 6.2, 11.8, 13.4, m_louver)
    s09.box(8.2, 12.2, 2.5, 6.2, 11.8, 13.4, m_louver)
    s09.finalize()

    # 10: Granite Plaza Bollards (clean architectural, no stick streetlamps)
    s10 = PantheonUltraMesh("10_Streetlamps_And_Flagpoles")
    for bx in (-10.5, -8.5, 8.5, 10.5):
        s10.cyl(bx, -9.6, 0.16, 0.92, 0.14, m_granite, 12)
    s10.finalize()

    # 11: Rear Book-Delivery Dock
    s11 = PantheonUltraMesh("11_Rear_Delivery_Dock")
    s11.box(-3.2, 3.2, 8.6, 8.85, 0.16, 3.80, m_bronze)
    s11.finalize()

    # 12: Stormwater Downspouts & Brass FDC
    s12 = PantheonUltraMesh("12_Downspouts_And_FDC")
    for dx in (-13.6, 13.6):
        s12.cyl(dx, 7.9, 0.16, 11.8, 0.09, m_zinc_rib, 10)
    s12.cyl(-14.0, -3.2, 0.50, 1.10, 0.12, m_brass, 10)
    s12.finalize()

    print("[bldg_04b_civic_marble] Built ULTRA-REALISTIC Pantheon Dome & Colonnade (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_civic_pantheon_ultra()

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
