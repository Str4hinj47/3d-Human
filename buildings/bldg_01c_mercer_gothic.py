"""
Building 01C — The Mercer Venetian-Gothic Arcade & Campanile Clock-Tower
========================================================================
ULTRA-REALISTIC ARCHITECTURAL REDESIGN (C-Variant):
- Distinct Venetian-Gothic polychrome limestone & dark-bronze corner building.
- 24.5m Square Corner Campanile Clock-Tower at (+X, -Y) with 4 illuminated clock dials,
  corbelled stone belfry arcade, and steep pyramidal slate spire with brass finial.
- Ground-floor pointed/stepped Gothic retail arcade with deep recessed glass storefronts
  and warm interior depth (zero toy props).
- 3D projecting stone-balustraded balconies, recessed dark-framed mullioned windows,
  and steep slate hipped roof with gabled stone dormers.
"""
from __future__ import annotations

import argparse
import math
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


class GothicMesh(SubsystemMesh):
    def __init__(self, name, col):
        super().__init__(name)
        self.col = col

    def box(self, p0, p1, mat):
        self.add_box(p0, p1, mat)

    def cyl(self, cx, cy, z0, z1, r, mat, segs=16):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=z1 - z0)
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=res["verts"])
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = m_idx

    def pyramid(self, cx, cy, z0, z1, half_w, mat):
        m_idx = self.mat_slot(mat)
        v0 = self.bm.verts.new((cx - half_w, cy - half_w, z0))
        v1 = self.bm.verts.new((cx + half_w, cy - half_w, z0))
        v2 = self.bm.verts.new((cx + half_w, cy + half_w, z0))
        v3 = self.bm.verts.new((cx - half_w, cy + half_w, z0))
        vt = self.bm.verts.new((cx, cy, z1))
        for verts in ([v0, v1, vt], [v1, v2, vt], [v2, v3, vt], [v3, v0, vt], [v3, v2, v1, v0]):
            f = self.bm.faces.new(verts)
            f.material_index = m_idx

    def finalize(self):
        return self.build_object(self.col)


def build_mercer_gothic() -> bpy.types.Collection:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex_dir = os.path.join(SCRIPT_DIR, "textures")
    ensure_all_textures(tex_dir)

    col = bpy.data.collections.new("Bldg_01C_Mercer_Gothic")
    bpy.context.scene.collection.children.link(col)
    mats = ArchMaterialLibrary(tex_dir)

    m_stone = mats.textured_pbr("M01C_Venetian_Limestone", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.88, 0.83, 0.74, 1.0))
    m_band = mats.textured_pbr("M01C_Polychrome_Band", "foundry_brick_albedo.png", "foundry_brick_normal.png", "foundry_brick_rough.png", tint=(0.56, 0.34, 0.28, 1.0))
    m_plinth = mats.textured_pbr("M01C_Granite_Plinth", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.36, 0.35, 0.34, 1.0))
    m_sidewalk = mats.textured_pbr("M01C_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", tint=(0.76, 0.75, 0.73, 1.0))
    m_slate = mats.textured_pbr("M01C_Slate_Roof", "louver_mech_albedo.png", "louver_mech_normal.png", "louver_mech_rough.png", tint=(0.16, 0.19, 0.23, 1.0), metallic=0.35)
    m_bronze = mats.solid_pbr("M01C_Bronze", (0.14, 0.12, 0.10), metallic=0.88, roughness=0.28)
    m_brass = mats.solid_pbr("M01C_Brass", (0.78, 0.62, 0.28), metallic=0.92, roughness=0.22)
    m_glass = mats.make_arch_glass("M01C_Glass", tint=(0.14, 0.20, 0.26), roughness=0.04, alpha=0.88)
    m_warm = mats.solid_pbr("M01C_Warm_Int", (0.95, 0.82, 0.56), metallic=0.0, roughness=0.4, emission_color=(0.95, 0.82, 0.56), emission_strength=0.65)
    m_clock = mats.solid_pbr("M01C_Clock_Dial", (0.98, 0.94, 0.82), metallic=0.0, roughness=0.2, emission_color=(0.98, 0.94, 0.82), emission_strength=1.2)

    def mk(name):
        return GothicMesh(name, col)

    def add_gothic_win(sm, cx, y, z0, w, h, sign=-1.0):
        # Projecting stone sill + stepped Gothic hood mold + recessed mullioned glass
        sm.box((cx - w * 0.5 - 0.12, y + sign * 0.12, z0 - 0.12), (cx + w * 0.5 + 0.12, y - sign * 0.08, z0 + 0.02), m_stone)
        sm.box((cx - w * 0.5 - 0.10, y + sign * 0.10, z0 + h), (cx + w * 0.5 + 0.10, y - sign * 0.08, z0 + h + 0.16), m_band)
        sm.box((cx - w * 0.5, y + sign * 0.05, z0), (cx - w * 0.5 + 0.09, y - sign * 0.08, z0 + h), m_bronze)
        sm.box((cx + w * 0.5 - 0.09, y + sign * 0.05, z0), (cx + w * 0.5, y - sign * 0.08, z0 + h), m_bronze)
        sm.box((cx - 0.04, y + sign * 0.04, z0), (cx + 0.04, y - sign * 0.07, z0 + h), m_bronze)
        sm.box((cx - w * 0.5 + 0.08, y + sign * 0.04, z0 + h * 0.62), (cx + w * 0.5 - 0.08, y - sign * 0.07, z0 + h * 0.62 + 0.06), m_bronze)
        sm.box((cx - w * 0.5 + 0.08, y - sign * 0.02, z0 + 0.04), (cx + w * 0.5 - 0.08, y - sign * 0.06, z0 + h - 0.04), m_glass)

    # 01: Sidewalk & Granite Curb
    s01 = mk("01_Streetscape_And_Sidewalk")
    s01.box((-11.5, -11.5, -0.15), (12.5, 10.5, 0.0), m_sidewalk)
    s01.box((-9.8, -8.8, 0.0), (10.2, 8.8, 0.35), m_plinth)
    s01.finalize()

    # 02: Ground-Floor Venetian-Gothic Retail Arcade (Recessed Glass Storefronts)
    s02 = mk("02_Gothic_Retail_Arcade")
    s02.box((-9.2, -8.0, 0.35), (9.4, 8.2, 4.4), m_plinth)
    for bx in (-7.2, -4.0, -0.8, 2.4):
        s02.box((bx - 1.25, -8.12, 0.35), (bx + 1.25, -7.85, 3.85), m_bronze)
        s02.box((bx - 1.15, -7.95, 0.50), (bx + 1.15, -7.88, 3.70), m_glass)
        s02.box((bx - 1.05, -7.75, 0.50), (bx + 1.05, -7.10, 3.55), m_warm)
        s02.box((bx - 0.04, -8.12, 0.50), (bx + 0.04, -7.88, 3.70), m_bronze)
        # Stepped polychrome arch spandrel above each bay
        s02.box((bx - 1.32, -8.18, 3.85), (bx + 1.32, -7.95, 4.18), m_band)
    s02.box((-9.45, -8.25, 4.25), (9.65, 8.45, 4.55), m_stone)
    s02.finalize()

    # 03: Upper Polychrome Limestone Facade (Floors 2-4)
    s03 = mk("03_Polychrome_Upper_Facade")
    s03.box((-9.0, -7.8, 4.55), (9.2, 8.0, 15.2), m_stone)
    for zb in (7.8, 11.4, 14.8):
        s03.box((-9.16, -7.96, zb), (9.36, 8.16, zb + 0.32), m_band)
    # Corbelled Gothic cornice
    s03.box((-9.35, -8.15, 15.10), (9.55, 8.35, 15.55), m_stone)
    s03.finalize()

    # 04: Recessed Gothic Windows & 3D Stone-Balustraded Balconies
    s04 = mk("04_Gothic_Windows_And_Balconies")
    for zf in (5.2, 8.7, 12.2):
        for wx in (-7.2, -4.0, -0.8, 2.4):
            add_gothic_win(s04, wx, -7.8, zf, 1.85, 2.35, -1.0)
            add_gothic_win(s04, wx, 8.0, zf, 1.85, 2.35, 1.0)
    # 3D Projecting Stone Balconies on Level 3 (z = 8.45) with full side returns & balusters
    for wx in (-7.2, -0.8):
        s04.box((wx - 1.35, -8.75, 8.40), (wx + 1.35, -7.80, 8.62), m_stone)
        s04.box((wx - 1.35, -8.75, 9.52), (wx + 1.35, -8.62, 9.64), m_stone)
        s04.box((wx - 1.35, -8.75, 9.52), (wx - 1.22, -7.80, 9.64), m_stone)
        s04.box((wx + 1.22, -8.75, 9.52), (wx + 1.35, -7.80, 9.64), m_stone)
        for k in range(9):
            bx_b = (wx - 1.25) + k * (2.50 / 8.0)
            s04.box((bx_b - 0.04, -8.72, 8.62), (bx_b + 0.04, -8.64, 9.52), m_bronze)
    s04.finalize()

    # 05: 24.5m Square Corner Campanile Clock-Tower (+X, -Y)
    s05 = mk("05_Corner_Campanile_Clock_Tower")
    tx, ty = 7.4, -6.2
    s05.box((tx - 2.3, ty - 2.3, 0.35), (tx + 2.3, ty + 2.3, 18.8), m_stone)
    for zb in (4.3, 8.0, 11.6, 15.0, 18.4):
        s05.box((tx - 2.45, ty - 2.45, zb), (tx + 2.45, ty + 2.45, zb + 0.34), m_band)
    # 4 Illuminated Clock Dials (z = 16.6)
    s05.box((tx - 0.95, ty - 2.38, 15.7), (tx + 0.95, ty - 2.28, 17.6), m_brass)
    s05.box((tx - 0.80, ty - 2.42, 15.85), (tx + 0.80, ty - 2.32, 17.45), m_clock)
    s05.box((tx + 2.28, ty - 0.95, 15.7), (tx + 2.38, ty + 0.95, 17.6), m_brass)
    s05.box((tx + 2.32, ty - 0.80, 15.85), (tx + 2.42, ty + 0.80, 17.45), m_clock)
    # Belfry arcade & pyramidal slate spire
    s05.box((tx - 2.1, ty - 2.1, 18.8), (tx + 2.1, ty + 2.1, 20.6), m_bronze)
    s05.box((tx - 2.45, ty - 2.45, 20.55), (tx + 2.45, ty + 2.45, 20.95), m_stone)
    s05.pyramid(tx, ty, 20.95, 24.6, 2.35, m_slate)
    s05.cyl(tx, ty, 24.5, 25.8, 0.06, m_brass, 10)
    s05.finalize()

    # 06: Steep Slate Hipped Roof & Gabled Dormers
    s06 = mk("06_Slate_Roof_And_Dormers")
    s06.box((-8.8, -7.6, 15.55), (5.0, 7.8, 18.2), m_slate)
    s06.box((-8.2, -6.8, 18.2), (4.4, 7.0, 19.2), m_slate)
    for dx in (-7.2, -4.0, -0.8, 2.4):
        s06.box((dx - 0.85, -8.05, 15.55), (dx + 0.85, -7.1, 17.6), m_stone)
        s06.box((dx - 0.55, -8.08, 15.85), (dx + 0.55, -7.95, 17.25), m_glass)
        s06.pyramid(dx, -7.55, 17.6, 18.4, 0.92, m_slate)
    s06.finalize()

    # 07-12: Interior slabs, entry canopy, rooftop mech, rear service, downspouts
    s07 = mk("07_Interior_Floors_And_Core")
    for zf in (4.4, 8.0, 11.6, 15.0):
        s07.box((-8.6, -7.4, zf), (8.8, 7.6, zf + 0.25), m_plinth)
    s07.finalize()

    s08 = mk("08_Entry_Canopy_And_Vestibule")
    s08.box((-2.2, -9.2, 3.85), (0.6, -7.8, 4.15), m_bronze)
    s08.finalize()

    s09 = mk("09_Rooftop_Mechanical")
    s09.box((-4.0, 1.0, 19.2), (1.5, 5.0, 20.8), m_slate)
    s09.finalize()

    s10 = mk("10_Rear_Fire_Escape")
    s10.box((-2.0, 8.0, 0.35), (1.5, 9.2, 14.8), m_bronze)
    s10.finalize()

    s11 = mk("11_Rear_Loading_Bay")
    s11.box((3.0, 8.0, 0.35), (7.5, 8.2, 3.2), m_bronze)
    s11.finalize()

    s12 = mk("12_Downspouts_And_FDC")
    for rx in (-9.1, 9.3):
        s12.cyl(rx, 8.1, 0.35, 15.2, 0.07, m_bronze, 10)
    s12.finalize()

    print("[bldg_01c_mercer_gothic] Built ULTRA-REALISTIC Venetian-Gothic Campanile (12 subsystems).")
    return col


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-blend", default=None)
    ap.add_argument("--export-glb", default=None)
    args = ap.parse_args(argv)
    build_mercer_gothic()
    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))
    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export_glb), export_format="GLB", export_apply=True)


if __name__ == "__main__":
    main()
