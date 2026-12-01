"""
Building 08C — The Orpheum: Neo-Classical Gold-Leaf Opera House & Grand Portico
===============================================================================
ULTRA-REALISTIC ARCHITECTURAL REDESIGN (C-Variant):
- Monumental Neo-Classical Grand Opera House with a 6-column fluted limestone Ionic
  portico & triangular classical pediment.
- Ultra-realistic deeply recessed Opera Entrance: grand red-carpet stone steps,
  centered octagonal brass-and-glass box office, 4 pairs of bronze-framed glass doors
  with push-bars & transoms, warm-lit grand foyer columns inside, and recessed wing-wall
  illuminated playbill vitrines.
- Stepped verdigris-copper & gold-trimmed fly-tower crown above the auditorium.
"""
from __future__ import annotations

import argparse
import os
import sys

import bmesh
import bpy
from mathutils import Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from shared.arch_builder import ArchMaterialLibrary, SubsystemMesh  # noqa: E402
from shared.pbr_textures import ensure_all_textures  # noqa: E402


class OperaMesh(SubsystemMesh):
    def __init__(self, name, col):
        super().__init__(name)
        self.col = col

    def box(self, p0, p1, mat):
        self.add_box(p0, p1, mat)

    def cyl(self, cx, cy, z0, z1, r, mat, segs=20):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=z1 - z0)
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=res["verts"])
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = m_idx

    def prism(self, pts_2d, y0, y1, mat):
        m_idx = self.mat_slot(mat)
        n = len(pts_2d)
        vf = [self.bm.verts.new((x, y0, z)) for (x, z) in pts_2d]
        vb = [self.bm.verts.new((x, y1, z)) for (x, z) in pts_2d]
        faces = [self.bm.faces.new(vf), self.bm.faces.new(list(reversed(vb)))]
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.bm.faces.new([vf[i], vb[i], vb[j], vf[j]]))
        for f in faces:
            f.material_index = m_idx

    def finalize(self):
        return self.build_object(self.col)


def build_orpheum_opera() -> bpy.types.Collection:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex_dir = os.path.join(SCRIPT_DIR, "textures")
    ensure_all_textures(tex_dir)

    col = bpy.data.collections.new("Bldg_08C_Orpheum_Opera")
    bpy.context.scene.collection.children.link(col)
    mats = ArchMaterialLibrary(tex_dir)

    m_stone = mats.textured_pbr("M08C_Opera_Limestone", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.92, 0.89, 0.82, 1.0))
    m_plaza = mats.textured_pbr("M08C_Plaza", "terrazzo_civic_albedo.png", "terrazzo_civic_normal.png", "terrazzo_civic_rough.png", tint=(0.82, 0.80, 0.76, 1.0))
    m_granite = mats.textured_pbr("M08C_Granite", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.42, 0.40, 0.38, 1.0))
    m_copper = mats.textured_pbr("M08C_Copper_Crown", "louver_mech_albedo.png", "louver_mech_normal.png", "louver_mech_rough.png", tint=(0.24, 0.44, 0.38, 1.0), metallic=0.72)
    m_gold = mats.solid_pbr("M08C_Gold_Brass", (0.84, 0.68, 0.28), metallic=0.92, roughness=0.20)
    m_bronze = mats.solid_pbr("M08C_Bronze", (0.16, 0.13, 0.10), metallic=0.88, roughness=0.26)
    m_velvet = mats.solid_pbr("M08C_Velvet", (0.58, 0.06, 0.08), metallic=0.0, roughness=0.75)
    m_glass = mats.make_arch_glass("M08C_Glass", tint=(0.14, 0.20, 0.26), roughness=0.04, alpha=0.86)
    m_warm = mats.solid_pbr("M08C_Warm_Lobby", (0.98, 0.86, 0.56), metallic=0.0, roughness=0.35, emission_color=(0.98, 0.86, 0.56), emission_strength=0.75)
    m_playbill = mats.solid_pbr("M08C_Playbill", (0.96, 0.90, 0.72), metallic=0.0, roughness=0.2, emission_color=(0.96, 0.90, 0.72), emission_strength=0.95)

    def mk(name):
        return OperaMesh(name, col)

    # 01: Grand Opera Plaza & Red-Carpet Approach Steps
    s01 = mk("01_Opera_Plaza_And_Steps")
    s01.box((-13.5, -13.5, -0.15), (13.5, 12.5, 0.0), m_plaza)
    for k in range(4):
        s01.box((-8.2 + k * 0.15, -11.6 + k * 0.45, k * 0.22), (8.2 - k * 0.15, -7.5, (k + 1) * 0.22), m_stone)
    s01.box((-2.2, -11.6, 0.88), (2.2, -5.2, 0.92), m_velvet)
    s01.finalize()

    # 02: Monumental 6-Column Classical Portico & Triangular Pediment
    s02 = mk("02_Classical_Portico_And_Pediment")
    for cx in (-7.2, -4.4, -1.6, 1.6, 4.4, 7.2):
        s02.box((cx - 0.55, -9.85, 0.88), (cx + 0.55, -8.75, 1.35), m_stone)
        s02.cyl(cx, -9.30, 1.35, 11.4, 0.44, m_stone, 20)
        s02.box((cx - 0.58, -9.88, 11.4), (cx + 0.58, -8.72, 11.95), m_gold)
    # Entablature & Triangular Classical Pediment
    s02.box((-8.4, -10.1, 11.95), (8.4, -5.6, 13.4), m_stone)
    s02.box((-8.6, -10.2, 13.30), (8.6, -5.5, 13.55), m_gold)
    s02.prism([(-8.6, 13.55), (8.6, 13.55), (0.0, 17.2)], -10.15, -5.6, m_stone)
    s02.finalize()

    # 03: ULTRA-REALISTIC RECESSED GRAND OPERA ENTRANCE (4 Pairs of Bronze Doors,
    #     Centered Octagonal Brass Box Office, Warm Lobby Columns, Wing-Wall Playbills)
    s03 = mk("03_Recessed_Opera_Entrance")
    # Flanking granite & limestone entrance wing walls
    s03.box((-8.2, -8.4, 0.88), (-5.2, -5.2, 5.2), m_granite)
    s03.box((5.2, -8.4, 0.88), (8.2, -5.2, 5.2), m_granite)
    # Warm-lit grand interior foyer backdrop & marble columns
    s03.box((-5.2, -5.4, 0.88), (5.2, -5.0, 5.2), m_warm)
    for cx_in in (-2.6, 0.0, 2.6):
        s03.cyl(cx_in, -5.65, 0.88, 5.1, 0.26, m_stone, 16)
    # 4 Pairs of Bronze-Framed Glass Opera Doors (y = -6.2)
    s03.box((-5.2, -6.28, 0.88), (5.2, -6.14, 5.2), m_glass)
    s03.box((-5.25, -6.34, 3.45), (5.25, -6.10, 3.65), m_gold)
    door_xs = (-5.2, -2.6, 0.0, 2.6, 5.2)
    for mx in door_xs:
        s03.box((mx - 0.08, -6.34, 0.88), (mx + 0.08, -6.10, 5.2), m_bronze)
    for i in range(4):
        x0, x1 = door_xs[i], door_xs[i + 1]
        xm = 0.5 * (x0 + x1)
        s03.box((xm - 0.03, -6.30, 0.88), (xm + 0.03, -6.12, 3.45), m_bronze)
        s03.box((x0 + 0.08, -6.30, 0.88), (x1 - 0.08, -6.12, 1.15), m_gold)
        s03.box((x0 + 0.18, -6.38, 1.85), (xm - 0.10, -6.30, 1.92), m_gold)
        s03.box((xm + 0.10, -6.38, 1.85), (x1 - 0.18, -6.30, 1.92), m_gold)
    # Centered Octagonal Brass & Glass Ticket Box Office (x = 0.0, y = -8.0)
    s03.cyl(0.0, -8.0, 0.88, 2.05, 0.95, m_granite, 8)
    s03.cyl(0.0, -8.0, 2.05, 2.15, 1.08, m_gold, 8)
    s03.cyl(0.0, -8.0, 2.15, 3.35, 0.88, m_glass, 8)
    s03.cyl(0.0, -8.0, 2.15, 3.25, 0.62, m_warm, 8)
    s03.cyl(0.0, -8.0, 3.35, 3.72, 1.04, m_gold, 8)
    # 4 Recessed Illuminated Playbill Cases on flanking wing walls
    for py in (-7.6, -6.4):
        s03.box((-5.24, py - 0.45, 1.75), (-5.14, py + 0.45, 3.15), m_gold)
        s03.box((-5.18, py - 0.38, 1.82), (-5.12, py + 0.38, 3.08), m_playbill)
        s03.box((5.14, py - 0.45, 1.75), (5.24, py + 0.45, 3.15), m_gold)
        s03.box((5.12, py - 0.38, 1.82), (5.18, py + 0.38, 3.08), m_playbill)
    s03.finalize()

    # 04: Main Auditorium Limestone Massing
    s04 = mk("04_Opera_Auditorium_Shell")
    s04.box((-9.8, -5.8, 0.0), (9.8, 9.2, 14.2), m_stone)
    s04.box((-10.0, -6.0, 14.0), (10.0, 9.4, 14.55), m_gold)
    s04.finalize()

    # 05: Stepped Verdigris-Copper Fly-Tower Crown
    s05 = mk("05_Copper_FlyTower_Crown")
    s05.box((-7.8, -1.5, 14.55), (7.8, 8.8, 19.8), m_copper)
    s05.box((-8.0, -1.7, 19.65), (8.0, 9.0, 20.05), m_gold)
    s05.box((-5.8, 0.5, 20.05), (5.8, 7.2, 22.4), m_copper)
    s05.finalize()

    # 06-12: Upper loggia windows, interior seating, mechanical, rear stage dock, downspouts
    s06 = mk("06_Upper_Loggia_Windows")
    for wx in (-5.6, -2.8, 0.0, 2.8, 5.6):
        s06.box((wx - 0.9, -5.92, 6.4), (wx + 0.9, -5.75, 10.6), m_glass)
        s06.box((wx - 0.98, -5.98, 6.3), (wx + 0.98, -5.75, 6.45), m_gold)
    s06.finalize()

    s07 = mk("07_Side_Pilasters")
    for sy in (-4.0, -0.5, 3.0, 6.5):
        s07.box((-10.05, sy - 0.35, 0.0), (-9.8, sy + 0.35, 14.0), m_stone)
        s07.box((9.8, sy - 0.35, 0.0), (10.05, sy + 0.35, 14.0), m_stone)
    s07.finalize()

    s08 = mk("08_Interior_Opera_Hall")
    s08.box((-7.5, -2.0, 0.5), (7.5, 7.5, 2.5), m_velvet)
    s08.finalize()

    s09 = mk("09_Rooftop_HVAC")
    s09.box((-4.0, 2.0, 22.4), (4.0, 6.2, 23.8), m_bronze)
    s09.finalize()

    s10 = mk("10_Side_Exit_Canopies")
    s10.box((-10.8, 1.5, 3.2), (-9.8, 4.5, 3.5), m_bronze)
    s10.box((9.8, 1.5, 3.2), (10.8, 4.5, 3.5), m_bronze)
    s10.finalize()

    s11 = mk("11_Rear_Stage_Dock")
    s11.box((-4.0, 9.2, 0.0), (4.0, 9.45, 4.5), m_bronze)
    s11.finalize()

    s12 = mk("12_Downspouts_And_FDC")
    s12.cyl(-9.9, 9.3, 0.0, 14.2, 0.08, m_bronze, 10)
    s12.finalize()

    print("[bldg_08c_orpheum_opera] Built ULTRA-REALISTIC Neo-Classical Opera House (12 subsystems).")
    return col


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-blend", default=None)
    ap.add_argument("--export-glb", default=None)
    args = ap.parse_args(argv)
    build_orpheum_opera()
    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))
    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export_glb), export_format="GLB", export_apply=True)


if __name__ == "__main__":
    main()
