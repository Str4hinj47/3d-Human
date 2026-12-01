"""
Building 02C — The Meridian Cantilevered Diagrid Tower (56m)
============================================================
ULTRA-REALISTIC ARCHITECTURAL REDESIGN (C-Variant):
- Bold 3-tier shifting cantilevered massing (dramatic 4.2m upper cantilever over a
  10m glazed public plaza atrium).
- Full structural dark-bronze/steel diagrid exoskeleton wrapping all 4 facades.
- Recessed emerald-blue curtain wall with horizontal spandrel bands & vertical mullions.
- Slanted sculptural solar-louvered crown & glowing sky-deck.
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


class DiagridMesh(SubsystemMesh):
    def __init__(self, name, col):
        super().__init__(name)
        self.col = col

    def box(self, p0, p1, mat):
        self.add_box(p0, p1, mat)

    def diag_brace(self, p0, p1, thickness, mat):
        """3D structural steel diagrid member between p0 and p1."""
        import mathutils
        v0 = mathutils.Vector(p0)
        v1 = mathutils.Vector(p1)
        d = v1 - v0
        length = d.length
        if length < 1e-4:
            return
        mid = 0.5 * (v0 + v1)
        rot = d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        m_s = Matrix.Diagonal((thickness, thickness, length, 1.0))
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation(mid) @ rot @ m_s, verts=res["verts"])
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = m_idx

    def finalize(self):
        return self.build_object(self.col)


def build_meridian_diagrid() -> bpy.types.Collection:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex_dir = os.path.join(SCRIPT_DIR, "textures")
    ensure_all_textures(tex_dir)

    col = bpy.data.collections.new("Bldg_02C_Meridian_Diagrid")
    bpy.context.scene.collection.children.link(col)
    mats = ArchMaterialLibrary(tex_dir)

    m_plaza = mats.textured_pbr("M02C_Plaza", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.45, 0.46, 0.48, 1.0))
    m_sidewalk = mats.textured_pbr("M02C_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", tint=(0.74, 0.74, 0.75, 1.0))
    m_diagrid = mats.textured_pbr("M02C_Diagrid_Steel", "louver_mech_albedo.png", "louver_mech_normal.png", "louver_mech_rough.png", tint=(0.18, 0.16, 0.15, 1.0), metallic=0.86)
    m_spandrel = mats.textured_pbr("M02C_Spandrel", "louver_mech_albedo.png", "louver_mech_normal.png", "louver_mech_rough.png", tint=(0.24, 0.27, 0.31, 1.0), metallic=0.72)
    m_glass = mats.make_arch_glass("M02C_Glass", tint=(0.12, 0.26, 0.34), roughness=0.03, alpha=0.84)
    m_warm = mats.solid_pbr("M02C_Lobby_Glow", (0.95, 0.85, 0.65), metallic=0.0, roughness=0.4, emission_color=(0.95, 0.85, 0.65), emission_strength=0.6)
    m_core = mats.textured_pbr("M02C_Core", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.35, 0.36, 0.38, 1.0))

    def mk(name):
        return DiagridMesh(name, col)

    def add_diagrid_tier(sm, x0, x1, y0, y1, z0, z1, floors_per_x=3):
        sm.box((x0, y0, z0), (x1, y1, z1), m_glass)
        # Floor spandrel bands
        n_f = max(1, int((z1 - z0) / 3.6))
        for i in range(n_f + 1):
            zf = z0 + i * ((z1 - z0) / n_f)
            sm.box((x0 - 0.08, y0 - 0.08, zf - 0.22), (x1 + 0.08, y1 + 0.08, zf + 0.22), m_spandrel)
        # Structural X-diagrid on front (-Y) and back (+Y)
        step_z = (z1 - z0) / 2.0
        for iz in range(2):
            za, zb = z0 + iz * step_z, z0 + (iz + 1) * step_z
            for ix in range(floors_per_x):
                xa = x0 + ix * ((x1 - x0) / floors_per_x)
                xb = x0 + (ix + 1) * ((x1 - x0) / floors_per_x)
                for yf in (y0 - 0.14, y1 + 0.14):
                    sm.diag_brace((xa, yf, za), (xb, yf, zb), 0.28, m_diagrid)
                    sm.diag_brace((xb, yf, za), (xa, yf, zb), 0.28, m_diagrid)
            for iy in range(2):
                ya = y0 + iy * ((y1 - y0) / 2.0)
                yb = y0 + (iy + 1) * ((y1 - y0) / 2.0)
                for xf in (x0 - 0.14, x1 + 0.14):
                    sm.diag_brace((xf, ya, za), (xf, yb, zb), 0.28, m_diagrid)
                    sm.diag_brace((xf, yb, za), (xf, ya, zb), 0.28, m_diagrid)

    # 01: Plaza
    s01 = mk("01_Granite_Plaza")
    s01.box((-14.0, -14.0, -0.15), (14.0, 14.0, 0.0), m_sidewalk)
    s01.box((-11.5, -11.5, 0.0), (11.5, 11.5, 0.25), m_plaza)
    s01.finalize()

    # 02: Double-Height Glazed Atrium Lobby (z = 0.25..9.5)
    s02 = mk("02_Atrium_Lobby")
    s02.box((-8.5, -7.5, 0.25), (8.5, 7.5, 9.5), m_glass)
    s02.box((-7.5, -6.2, 0.25), (7.5, 6.2, 9.2), m_warm)
    for cx in (-8.5, -4.25, 0.0, 4.25, 8.5):
        s02.box((cx - 0.25, -7.7, 0.25), (cx + 0.25, -7.3, 9.5), m_diagrid)
    s02.box((-9.2, -10.8, 4.8), (9.2, -7.4, 5.25), m_diagrid)
    s02.finalize()

    # 03: Tier 1 Diagrid Shaft (z = 9.5..24.5)
    s03 = mk("03_Lower_Diagrid_Shaft")
    add_diagrid_tier(s03, -9.2, 9.2, -8.2, 8.2, 9.5, 24.5, 3)
    s03.finalize()

    # 04: Tier 2 Shifted Cantilevered Shaft (z = 24.5..40.5, cantilevered -3.8m forward!)
    s04 = mk("04_Mid_Cantilever_Shaft")
    add_diagrid_tier(s04, -10.5, 8.5, -10.4, 7.2, 24.5, 40.5, 3)
    s04.box((-10.6, -10.5, 24.2), (8.6, 7.3, 24.7), m_diagrid)
    s04.finalize()

    # 05: Tier 3 Upper Diagrid Shaft (z = 40.5..52.5, shifted +X)
    s05 = mk("05_Upper_Diagrid_Shaft")
    add_diagrid_tier(s05, -7.2, 10.2, -7.6, 8.4, 40.5, 52.5, 3)
    s05.box((-7.3, -7.7, 40.2), (10.3, 8.5, 40.7), m_diagrid)
    s05.finalize()

    # 06: Sculptural Slanted Louvered Crown (z = 52.5..57.5)
    s06 = mk("06_Sculptural_Crown")
    for k in range(8):
        yk = -7.2 + k * 2.15
        zk = 57.5 - k * 0.55
        s06.box((-7.4, yk - 0.14, 52.5), (10.4, yk + 0.14, zk), m_diagrid)
    s06.box((-6.8, -6.8, 52.5), (9.8, 7.6, 54.6), m_warm)
    s06.finalize()

    # 07-12: Core, mechanical, planters, loading, downspouts
    s07 = mk("07_Interior_Core")
    s07.box((-3.2, -3.2, 0.25), (3.2, 3.2, 52.5), m_core)
    s07.finalize()

    s08 = mk("08_SkyDeck_Balustrades")
    s08.box((-10.5, -10.4, 40.5), (-7.2, -10.3, 41.7), m_glass)
    s08.finalize()

    s09 = mk("09_Rooftop_Mechanical")
    s09.box((-4.0, 1.0, 52.5), (4.0, 6.5, 55.2), m_spandrel)
    s09.finalize()

    s10 = mk("10_Plaza_Benches")
    for sx in (-8.5, 8.5):
        s10.box((sx - 1.4, -10.5, 0.25), (sx + 1.4, -9.6, 0.72), m_plaza)
    s10.finalize()

    s11 = mk("11_Rear_Loading_Bay")
    s11.box((-4.0, 7.5, 0.25), (4.0, 7.8, 4.2), m_diagrid)
    s11.finalize()

    s12 = mk("12_Downspouts_And_FDC")
    s12.box((-8.6, 7.4, 0.25), (-8.4, 7.6, 9.5), m_diagrid)
    s12.finalize()

    print("[bldg_02c_meridian_diagrid] Built ULTRA-REALISTIC Cantilevered Diagrid Tower (12 subsystems).")
    return col


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-blend", default=None)
    ap.add_argument("--export-glb", default=None)
    args = ap.parse_args(argv)
    build_meridian_diagrid()
    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))
    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export_glb), export_format="GLB", export_apply=True)


if __name__ == "__main__":
    main()
