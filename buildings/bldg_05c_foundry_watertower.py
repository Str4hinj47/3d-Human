"""
Building 05C — Foundry Works: Red-Brick Water-Tower Loft & Monitor Clerestory
=============================================================================
ULTRA-REALISTIC ARCHITECTURAL REDESIGN (C-Variant):
- Classic industrial Red-Brick & Heavy-Timber Loft warehouse with raised full-length
  clerestory monitor roof and continuous multi-pane steel-sash glazing.
- Iconic 25.5m Rooftop Timber Water-Tower on 4-leg braced steel trestle with steel
  tension hoops and conical zinc roof.
- 3x3 muntin industrial steel-sash factory windows with limestone sills & brick piers.
- Heavy riveted steel loading canopy & recessed glass loft entry.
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


class WaterTowerMesh(SubsystemMesh):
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

    def cone(self, cx, cy, z0, z1, r0, r1, mat, segs=20):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=z1 - z0)
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=res["verts"])
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = m_idx

    def finalize(self):
        return self.build_object(self.col)


def build_foundry_watertower() -> bpy.types.Collection:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex_dir = os.path.join(SCRIPT_DIR, "textures")
    ensure_all_textures(tex_dir)

    col = bpy.data.collections.new("Bldg_05C_Foundry_WaterTower")
    bpy.context.scene.collection.children.link(col)
    mats = ArchMaterialLibrary(tex_dir)

    m_brick = mats.textured_pbr("M05C_Red_Brick", "foundry_brick_albedo.png", "foundry_brick_normal.png", "foundry_brick_rough.png", tint=(0.68, 0.28, 0.20, 1.0))
    m_stone = mats.textured_pbr("M05C_Limestone", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.74, 0.72, 0.68, 1.0))
    m_sidewalk = mats.textured_pbr("M05C_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", tint=(0.66, 0.65, 0.63, 1.0))
    m_roof = mats.textured_pbr("M05C_Roof", "tpo_coolroof_albedo.png", "tpo_coolroof_normal.png", "tpo_coolroof_rough.png", tint=(0.24, 0.25, 0.27, 1.0))
    m_iron = mats.solid_pbr("M05C_Black_Iron", (0.10, 0.11, 0.12), metallic=0.88, roughness=0.32)
    m_cedar = mats.textured_pbr("M05C_WaterTank_Wood", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.48, 0.34, 0.22, 1.0))
    m_glass = mats.make_arch_glass("M05C_Glass", tint=(0.14, 0.20, 0.24), roughness=0.05, alpha=0.86)
    m_warm = mats.solid_pbr("M05C_Warm", (0.94, 0.80, 0.54), metallic=0.0, roughness=0.4, emission_color=(0.94, 0.80, 0.54), emission_strength=0.45)

    def mk(name):
        return WaterTowerMesh(name, col)

    def add_factory_win(sm, cx, y, z0, w, h, sign=-1.0):
        sm.box((cx - w * 0.5 - 0.10, y + sign * 0.10, z0 - 0.12), (cx + w * 0.5 + 0.10, y - sign * 0.08, z0 + 0.02), m_stone)
        sm.box((cx - w * 0.5 - 0.08, y + sign * 0.08, z0 + h), (cx + w * 0.5 + 0.08, y - sign * 0.08, z0 + h + 0.14), m_stone)
        sm.box((cx - w * 0.5, y - sign * 0.02, z0), (cx + w * 0.5, y - sign * 0.06, z0 + h), m_glass)
        for k in range(4):
            xm = (cx - w * 0.5) + k * (w / 3.0)
            sm.box((xm - 0.04, y + sign * 0.05, z0), (xm + 0.04, y - sign * 0.07, z0 + h), m_iron)
        for k in range(4):
            zm = z0 + k * (h / 3.0)
            sm.box((cx - w * 0.5, y + sign * 0.05, zm - 0.04), (cx + w * 0.5, y - sign * 0.07, zm + 0.04), m_iron)

    # 01: Sidewalk & Granite Plinth
    s01 = mk("01_Factory_Yard")
    s01.box((-13.5, -11.5, -0.15), (13.5, 11.5, 0.0), m_sidewalk)
    s01.box((-11.6, -8.2, 0.0), (11.6, 8.2, 0.95), m_stone)
    s01.finalize()

    # 02: 4-Story Red-Brick Loft Warehouse with Brick Pilasters
    s02 = mk("02_RedBrick_Loft_Hall")
    s02.box((-11.4, -8.0, 0.95), (11.4, 8.0, 15.8), m_brick)
    for px in (-11.2, -7.5, -3.75, 0.0, 3.75, 7.5, 11.2):
        s02.box((px - 0.32, -8.22, 0.95), (px + 0.32, -7.95, 16.0), m_brick)
    s02.box((-11.65, -8.30, 15.65), (11.65, 8.30, 16.15), m_stone)
    s02.finalize()

    # 03: Raised Full-Length Clerestory Monitor Roof
    s03 = mk("03_Monitor_Clerestory_Roof")
    s03.box((-11.4, -8.0, 15.8), (11.4, 8.0, 16.2), m_roof)
    s03.box((-9.2, -3.4, 16.2), (9.2, 3.4, 19.2), m_glass)
    s03.box((-9.6, -3.8, 19.2), (9.6, 3.8, 19.65), m_iron)
    for xm in (-9.2, -6.1, -3.0, 0.0, 3.0, 6.1, 9.2):
        s03.box((xm - 0.08, -3.48, 16.2), (xm + 0.08, 3.48, 19.2), m_iron)
    s03.finalize()

    # 04: Iconic 25.5m Rooftop Timber Water-Tower (+X, -Y corner)
    s04 = mk("04_Rooftop_Water_Tower")
    wx, wy = 7.4, -4.4
    # 4-leg steel trestle + platform
    for dx in (-1.35, 1.35):
        for dy in (-1.35, 1.35):
            s04.box((wx + dx - 0.14, wy + dy - 0.14, 16.1), (wx + dx + 0.14, wy + dy + 0.14, 20.2), m_iron)
    s04.box((wx - 2.0, wy - 2.0, 20.1), (wx + 2.0, wy + 2.0, 20.38), m_iron)
    # Cedar stave water tank + steel tension hoops + conical roof
    s04.cyl(wx, wy, 20.38, 24.10, 1.85, m_cedar, 24)
    for zh in (20.7, 21.3, 22.0, 22.8, 23.6):
        s04.cyl(wx, wy, zh, zh + 0.08, 1.90, m_iron, 24)
    s04.cone(wx, wy, 24.10, 25.65, 2.02, 0.10, m_iron, 24)
    s04.finalize()

    # 05: Multi-Pane Steel-Sash Factory Windows
    s05 = mk("05_SteelSash_Windows")
    for zf in (1.6, 5.4, 9.0, 12.6):
        for cx in (-9.35, -5.6, -1.88, 1.88, 5.6, 9.35):
            if zf == 1.6 and abs(cx) < 2.2:
                continue
            add_factory_win(s05, cx, -8.0, zf, 2.55, 2.45, -1.0)
            add_factory_win(s05, cx, 8.0, zf, 2.55, 2.45, 1.0)
    s05.finalize()

    # 06: Heavy Riveted Steel Loading Canopy & Recessed Loft Entry
    s06 = mk("06_Loft_Entry_And_Canopy")
    s06.box((-3.2, -8.15, 0.0), (3.2, -7.85, 4.2), m_iron)
    s06.box((-2.9, -7.98, 0.15), (2.9, -7.90, 4.0), m_glass)
    s06.box((-2.7, -7.70, 0.15), (2.7, -6.80, 3.8), m_warm)
    s06.box((-3.8, -10.2, 4.15), (3.8, -8.0, 4.48), m_iron)
    s06.finalize()

    # 07-12: Interior slabs, fire escape, rooftop ducts, rear freight dock, downspouts
    s07 = mk("07_Interior_Slabs")
    for zf in (4.8, 8.4, 12.0):
        s07.box((-11.0, -7.6, zf), (11.0, 7.6, zf + 0.25), m_stone)
    s07.finalize()

    s08 = mk("08_Side_Fire_Escape")
    s08.box((-12.5, -2.0, 1.5), (-11.4, 2.0, 14.5), m_iron)
    s08.finalize()

    s09 = mk("09_Rooftop_Exhaust")
    s09.cyl(-7.5, 4.5, 16.2, 18.8, 0.45, m_iron, 16)
    s09.finalize()

    s10 = mk("10_Loading_Dock_Bollards")
    for bx in (-3.6, 3.6):
        s10.cyl(bx, -9.8, 0.0, 0.9, 0.12, m_iron, 12)
    s10.finalize()

    s11 = mk("11_Rear_Freight_Dock")
    s11.box((-4.0, 8.0, 0.0), (4.0, 8.2, 3.8), m_iron)
    s11.finalize()

    s12 = mk("12_Downspouts_And_FDC")
    for rx in (-11.5, 11.5):
        s12.cyl(rx, 8.1, 0.0, 15.8, 0.08, m_iron, 10)
    s12.finalize()

    print("[bldg_05c_foundry_watertower] Built ULTRA-REALISTIC Water-Tower Loft (12 subsystems).")
    return col


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-blend", default=None)
    ap.add_argument("--export-glb", default=None)
    args = ap.parse_args(argv)
    build_foundry_watertower()
    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))
    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export_glb), export_format="GLB", export_apply=True)


if __name__ == "__main__":
    main()
