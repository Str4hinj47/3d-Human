"""
Building 04B (Full Architectural Restructure):
Central Civic Athenaeum: Pantheon Dome & Classical Colonnade
============================================================
Completely distinct silhouette from Building 04 (linear modern civic block):
  - Grand elevated white Carrara marble podium with monumental front steps
  - Full classical portico with 6 fluted marble columns & triangular pediment
  - Sweeping ribbed charcoal-zinc Pantheon dome crowned by a glowing glass oculus lantern
  - Symmetrical colonnaded reading wings with tall arched clerestory windows
  - 12 named manifold subsystems, metric scale, Z=0.000m street datum.
"""

import argparse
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


class PantheonMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 20):
        return self.add_cylinder((cx, cy, z0), (cx, cy, z1), radius, mat=mat, segments=segments)

    def cone(self, cx, cy, z0, z1, r0: float, r1: float, mat, segments: int = 24):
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


def build_civic_pantheon() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.10, 0.105, 0.115), roughness=0.88)
    m_sw = lib.textured_pbr("Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png")
    m_marble = lib.textured_pbr("Mat_Carrara_Marble", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.96, 0.96, 0.97, 1.0))
    m_granite = lib.textured_pbr("Mat_Civic_Granite", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png")
    m_zinc = lib.solid_pbr("Mat_Charcoal_Zinc_Dome", (0.16, 0.18, 0.21), metallic=0.76, roughness=0.30)
    m_brass = lib.solid_pbr("Mat_Civic_Brass", (0.82, 0.68, 0.30), metallic=0.92, roughness=0.22)
    m_glass = lib.make_arch_glass("Mat_Athenaeum_Glass", tint=(0.74, 0.85, 0.92), roughness=0.05)
    m_warm = lib.solid_pbr("Mat_Oculus_Glow", (1.0, 0.92, 0.74), roughness=0.18, emission_color=(1.0, 0.86, 0.58), emission_strength=5.5)
    m_galv = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), metallic=0.82, roughness=0.38)

    # 01: Civic Plaza & Monumental Steps
    s01 = PantheonMesh("01_Civic_Plaza_And_Grand_Steps")
    s01.box(-16.0, 16.0, -11.0, 11.0, 0.0, 0.04, m_asph)
    s01.box(-15.4, 15.4, -10.4, 10.4, 0.04, 0.16, m_sw, uv_scale=3.0)
    # 6 monumental marble steps leading up to the portico podium
    for st in range(6):
        s01.box(-7.5, 7.5, -9.2 + st * 0.42, -5.0, 0.16 + st * 0.24, 0.40 + st * 0.24, m_marble)
    s01.finalize()

    # 02: Elevated Classical Marble Plinth
    s02 = PantheonMesh("02_Elevated_Marble_Plinth")
    s02.box(-14.2, 14.2, -6.8, 8.6, 0.16, 1.85, m_granite, uv_scale=2.5)
    s02.box(-14.4, 14.4, -7.0, 8.8, 1.70, 2.05, m_marble)
    s02.finalize()

    # 03: Classical Portico, 6 Fluted Columns & Triangular Pediment
    s03 = PantheonMesh("03_Classical_Portico_And_Pediment")
    # 6 monumental fluted marble columns across front portico
    for cx in (-6.25, -3.75, -1.25, 1.25, 3.75, 6.25):
        s03.cyl(cx, -6.2, 2.05, 11.40, 0.46, m_marble, 16)
        s03.box(cx - 0.62, cx + 0.62, -6.82, -5.58, 2.05, 2.45, m_marble)
        s03.box(cx - 0.62, cx + 0.62, -6.82, -5.58, 11.10, 11.45, m_marble)
    # Entablature frieze & grand triangular pediment
    s03.box(-7.2, 7.2, -6.9, -4.4, 11.45, 12.60, m_marble)
    s03.pediment(-7.5, 7.5, -7.0, -4.3, 12.60, 15.60, m_marble)
    s03.finalize()

    # 04: Central Pantheon Rotunda Drum & Ribbed Zinc Dome + Oculus Lantern
    s04 = PantheonMesh("04_Pantheon_Rotunda_And_Dome")
    # Circular marble rotunda drum rising behind the portico
    s04.cyl(0.0, 1.2, 2.05, 14.80, 7.40, m_marble, 28)
    s04.cyl(0.0, 1.2, 13.80, 14.90, 7.65, m_marble, 28)
    # Clerestory ring of tall windows around the upper drum
    s04.cyl(0.0, 1.2, 11.80, 13.60, 7.45, m_glass, 28)
    # Sweeping 4-tier hemispherical charcoal-zinc dome (Z=14.9 to 21.8)
    s04.cone(0.0, 1.2, 14.90, 16.90, 7.40, 6.50, m_zinc, 28)
    s04.cone(0.0, 1.2, 16.90, 18.80, 6.50, 4.90, m_zinc, 28)
    s04.cone(0.0, 1.2, 18.80, 20.40, 4.90, 2.60, m_zinc, 28)
    s04.cone(0.0, 1.2, 20.40, 21.30, 2.60, 1.45, m_zinc, 28)
    # Glowing glass oculus lantern & brass finial
    s04.cyl(0.0, 1.2, 21.30, 22.80, 1.35, m_warm, 18)
    s04.cone(0.0, 1.2, 22.80, 23.60, 1.55, 0.25, m_zinc, 18)
    s04.cyl(0.0, 1.2, 23.60, 25.00, 0.08, m_brass, 8)
    s04.finalize()

    # 05: Symmetrical East & West Reading Wings
    s05 = PantheonMesh("05_East_And_West_Reading_Wings")
    s05.box(-13.8, -5.8, -4.6, 7.8, 2.05, 11.80, m_marble, uv_scale=2.5)
    s05.box(5.8, 13.8, -4.6, 7.8, 2.05, 11.80, m_marble, uv_scale=2.5)
    # Parapet cornices
    s05.box(-14.1, -5.6, -4.9, 8.1, 11.60, 12.25, m_marble)
    s05.box(5.6, 14.1, -4.9, 8.1, 11.60, 12.25, m_marble)
    s05.finalize()

    # 06: Tall Recessed Classical Reading-Room Windows
    s06 = PantheonMesh("06_Reading_Room_Windows")
    for wx in (-11.8, -9.2, 9.2, 11.8):
        s06.box(wx - 0.85, wx + 0.85, -4.72, -4.52, 3.40, 9.80, m_glass)
        s06.box(wx - 0.95, wx + 0.95, -4.78, -4.56, 9.80, 10.05, m_brass)
    s06.finalize()

    # 07: Grand Bronze Entrance Portal
    s07 = PantheonMesh("07_Bronze_Entrance_Portal")
    s07.box(-2.4, 2.4, -4.65, -4.35, 2.05, 6.80, m_glass)
    s07.box(-2.6, 2.6, -4.75, -4.30, 6.75, 7.10, m_brass)
    s07.finalize()

    # 08: Interior Circular Reading Hall & Mezzanine Ring
    s08 = PantheonMesh("08_Interior_Reading_Rotunda")
    s08.cyl(0.0, 1.2, 2.05, 2.35, 6.80, m_granite, 24)
    s08.cyl(0.0, 1.2, 6.50, 6.85, 6.80, m_marble, 24)
    s08.finalize()

    # 09: Rooftop Mechanical Enclosures (concealed on rear wing decks)
    s09 = PantheonMesh("09_Rooftop_Mechanical")
    s09.box(-12.2, -8.2, 2.5, 6.2, 11.8, 13.4, m_galv)
    s09.box(8.2, 12.2, 2.5, 6.2, 11.8, 13.4, m_galv)
    s09.finalize()

    # 10: Civic Streetlamps & Flagpoles
    s10 = PantheonMesh("10_Streetlamps_And_Flagpoles")
    for lx in (-12.5, 12.5):
        s10.cyl(lx, -8.8, 0.16, 4.6, 0.08, m_zinc, 10)
        s10.cyl(lx, -8.8, 4.6, 5.0, 0.22, m_warm, 12)
    s10.finalize()

    # 11: Rear Book-Delivery Dock
    s11 = PantheonMesh("11_Rear_Delivery_Dock")
    s11.box(-3.2, 3.2, 8.6, 8.85, 0.16, 3.80, m_zinc)
    s11.finalize()

    # 12: Stormwater Downspouts & Brass FDC
    s12 = PantheonMesh("12_Downspouts_And_FDC")
    for dx in (-13.6, 13.6):
        s12.cyl(dx, 7.9, 0.16, 11.8, 0.09, m_zinc, 10)
    s12.cyl(-14.0, -3.2, 0.50, 1.10, 0.12, m_brass, 10)
    s12.finalize()

    print("[bldg_04b_civic_marble] Built Pantheon Dome & Colonnade restructure (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_civic_pantheon()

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
