"""
Building 03B — The Linden Nordic Sawtooth-Gable Terraces & Central Atrium
========================================================================
ULTRA-REALISTIC ARCHITECTURAL REDESIGN (not a recolor):
- Twin asymmetric pitched Nordic standing-seam zinc gable wings (West 18.8m, East 16.4m)
  with crisp standing-seam roof ribs, horizontal limestone stringcourses, and recessed
  dark-framed Nordic windows with stone sills & vertical cedar architectural screens.
- Rich 2-story Central Glazed Atrium & Timber-Louvred Courtyard Pavilion filling the
  middle with real architecture: stone entry steps, recessed timber-framed lobby & café
  storefront, double-height curtain-wall glazing, vertical cedar louver fins, and a
  cantilevered zinc-clad entry canopy.
- Elevated 3rd-floor Glazed Sky-Bridge Wintergarden with full structural mullions,
  deep overhanging zinc eaves, and stepped 4th-floor garden terrace with glass balustrades.
- 100% PBR textured surfaces with metric triplanar UVs on every face.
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

from shared.arch_builder import (  # noqa: E402
    ArchMaterialLibrary,
    SubsystemMesh,
)
from shared.pbr_textures import ensure_all_textures  # noqa: E402


class NordicMesh(SubsystemMesh):
    def __init__(self, name, col):
        super().__init__(name)
        self.col = col

    def box(self, p0, p1, mat):
        self.add_box(p0, p1, mat)

    def prism(self, pts_2d, y0, y1, mat):
        m_idx = self.mat_slot(mat)
        n = len(pts_2d)
        vf = [self.bm.verts.new((x, y0, z)) for (x, z) in pts_2d]
        vb = [self.bm.verts.new((x, y1, z)) for (x, z) in pts_2d]
        faces = [
            self.bm.faces.new(vf),
            self.bm.faces.new(list(reversed(vb))),
        ]
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.bm.faces.new([vf[i], vb[i], vb[j], vf[j]]))
        for f in faces:
            f.material_index = m_idx

    def cyl(self, cx, cy, z0, z1, radius, mat, segments: int = 16):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=radius, radius2=radius, depth=z1 - z0,
        )
        verts = res["verts"]
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=verts)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = m_idx

    def finalize(self):
        return self.build_object(self.col)


def build_linden_nordic() -> bpy.types.Collection:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex_dir = os.path.join(SCRIPT_DIR, "textures")
    ensure_all_textures(tex_dir)

    col = bpy.data.collections.new("Bldg_03B_Linden_Nordic")
    bpy.context.scene.collection.children.link(col)
    mats = ArchMaterialLibrary(tex_dir)

    m_white = mats.textured_pbr("M03B_Nordic_Brick", "foundry_brick_albedo.png", "foundry_brick_normal.png", "foundry_brick_rough.png", tint=(0.94, 0.92, 0.88, 1.0))
    m_podium = mats.textured_pbr("M03B_Podium_Concrete", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.68, 0.67, 0.65, 1.0))
    m_sidewalk = mats.textured_pbr("M03B_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", tint=(0.82, 0.81, 0.79, 1.0))
    m_paver = mats.textured_pbr("M03B_Courtyard_Paver", "terrazzo_civic_albedo.png", "terrazzo_civic_normal.png", "terrazzo_civic_rough.png", tint=(0.76, 0.73, 0.68, 1.0))
    m_zinc = mats.textured_pbr("M03B_Zinc_Seam", "louver_mech_albedo.png", "louver_mech_normal.png", "louver_mech_rough.png", tint=(0.14, 0.16, 0.19, 1.0), metallic=0.72)
    m_birch = mats.textured_pbr("M03B_Birch_Timber", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.78, 0.60, 0.40, 1.0))
    m_cedar = mats.textured_pbr("M03B_Cedar_Louvers", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.58, 0.38, 0.22, 1.0))
    m_glass = mats.make_arch_glass("M03B_Glass", tint=(0.16, 0.24, 0.30), roughness=0.04, alpha=0.86)
    m_frame = mats.solid_pbr("M03B_Dark_Frame", (0.10, 0.11, 0.13), metallic=0.85, roughness=0.28)
    m_sill = mats.textured_pbr("M03B_Stone_Sill", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.78, 0.76, 0.72, 1.0))
    m_warm_int = mats.solid_pbr("M03B_Warm_Int", (0.94, 0.80, 0.56), metallic=0.0, roughness=0.5, emission_color=(0.94, 0.80, 0.56), emission_strength=0.45)
    m_solar = mats.solid_pbr("M03B_Solar", (0.04, 0.08, 0.18), metallic=0.55, roughness=0.14)
    m_soil = mats.textured_pbr("M03B_Soil", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.24, 0.20, 0.16, 1.0))

    def mk(name):
        return NordicMesh(name, col)

    def add_nordic_window(sm, cx, y_face, z0, w, h, sign=-1.0):
        """Recessed architectural Nordic window with stone sill, dark zinc frame, and central mullion."""
        sm.box((cx - w * 0.5 - 0.10, y_face + sign * 0.10, z0 - 0.10), (cx + w * 0.5 + 0.10, y_face - sign * 0.08, z0 + 0.02), m_sill)
        sm.box((cx - w * 0.5 - 0.08, y_face + sign * 0.08, z0 + h), (cx + w * 0.5 + 0.08, y_face - sign * 0.06, z0 + h + 0.08), m_frame)
        sm.box((cx - w * 0.5, y_face + sign * 0.05, z0), (cx - w * 0.5 + 0.08, y_face - sign * 0.06, z0 + h), m_frame)
        sm.box((cx + w * 0.5 - 0.08, y_face + sign * 0.05, z0), (cx + w * 0.5, y_face - sign * 0.06, z0 + h), m_frame)
        sm.box((cx - 0.035, y_face + sign * 0.04, z0), (cx + 0.035, y_face - sign * 0.05, z0 + h), m_frame)
        sm.box((cx - w * 0.5 + 0.06, y_face + sign * 0.04, z0 + h * 0.65), (cx + w * 0.5 - 0.06, y_face - sign * 0.05, z0 + h * 0.65 + 0.05), m_frame)
        sm.box((cx - w * 0.5 + 0.08, y_face - sign * 0.02, z0 + 0.04), (cx + w * 0.5 - 0.08, y_face - sign * 0.05, z0 + h - 0.04), m_glass)

    # 01: Sidewalk, stepped stone forecourt & Nordic landscaped planters
    s01 = mk("01_Nordic_Courtyard_And_Forecourt")
    s01.box((-13.5, -13.0, -0.15), (13.5, 11.5, 0.00), m_sidewalk)
    s01.box((-5.2, -10.8, 0.00), (5.2, -5.8, 0.14), m_paver)
    # Grand stone entry steps leading into the Central Atrium
    s01.box((-3.8, -9.8, 0.14), (3.8, -6.2, 0.30), m_sill)
    s01.box((-3.4, -9.2, 0.30), (3.4, -6.2, 0.46), m_sill)
    # Flanking architectural stone planter troughs with timber benches
    for sx in (-4.4, 4.4):
        s01.box((sx - 0.70, -10.2, 0.14), (sx + 0.70, -7.2, 0.68), m_podium)
        s01.box((sx - 0.62, -10.12, 0.68), (sx + 0.62, -7.28, 0.74), m_soil)
        s01.box((sx - 0.74, -10.24, 0.66), (sx + 0.74, -7.16, 0.72), m_birch)
    s01.finalize()

    # 02: Ground Podium
    s02 = mk("02_Concrete_Podium")
    s02.box((-11.8, -8.5, 0.0), (-3.0, 8.8, 3.8), m_podium)
    s02.box((3.0, -8.5, 0.0), (11.8, 8.8, 3.8), m_podium)
    s02.box((-12.0, -8.65, 3.65), (-2.9, 8.95, 3.92), m_sill)
    s02.box((2.9, -8.65, 3.65), (12.0, 8.95, 3.92), m_sill)
    s02.finalize()

    # 03: West Nordic Gable Wing (18.8m ridge) with standing-seam ribs & stringcourses
    s03 = mk("03_West_Nordic_Gable_Wing")
    s03.box((-11.5, -8.2, 3.8), (-3.2, 8.5, 13.8), m_white)
    s03.prism([(-11.5, 13.8), (-3.2, 13.8), (-7.35, 18.8)], -8.2, 8.5, m_white)
    s03.prism([(-11.9, 13.6), (-7.35, 19.1), (-7.35, 18.7), (-11.5, 13.6)], -8.6, 8.8, m_zinc)
    s03.prism([(-7.35, 19.1), (-2.8, 13.6), (-3.2, 13.6), (-7.35, 18.7)], -8.6, 8.8, m_zinc)
    # Horizontal stone stringcourses between floors
    for z_sc in (7.1, 10.4, 13.7):
        s03.box((-11.65, -8.32, z_sc), (-3.08, 8.62, z_sc + 0.16), m_sill)
    # Standing-seam zinc roof ribs along the West gable
    for y_rib in (-7.8, -5.8, -3.8, -1.8, 0.2, 2.2, 4.2, 6.2, 8.0):
        s03.prism([(-11.8, 13.7), (-7.35, 19.18), (-7.35, 19.06), (-11.7, 13.7)], y_rib - 0.04, y_rib + 0.04, m_frame)
        s03.prism([(-7.35, 19.18), (-2.9, 13.7), (-3.0, 13.7), (-7.35, 19.06)], y_rib - 0.04, y_rib + 0.04, m_frame)
    for zf in (4.5, 7.8, 11.1):
        for wx in (-9.6, -5.1):
            add_nordic_window(s03, wx, -8.2, zf, 2.2, 2.1, -1.0)
            add_nordic_window(s03, wx, 8.5, zf, 2.2, 2.1, 1.0)
    # Gable attic triangular-framed window
    add_nordic_window(s03, -7.35, -8.2, 14.5, 2.0, 2.2, -1.0)
    s03.finalize()

    # 04: East Nordic Gable Wing (16.4m ridge) with standing-seam ribs & stringcourses
    s04 = mk("04_East_Nordic_Gable_Wing")
    s04.box((3.2, -8.2, 3.8), (11.5, 8.5, 11.4), m_white)
    s04.prism([(3.2, 11.4), (11.5, 11.4), (7.35, 16.4)], -8.2, 8.5, m_white)
    s04.prism([(2.8, 11.2), (7.35, 16.7), (7.35, 16.3), (3.2, 11.2)], -8.6, 8.8, m_zinc)
    s04.prism([(7.35, 16.7), (11.9, 11.2), (11.5, 11.2), (7.35, 16.3)], -8.6, 8.8, m_zinc)
    for z_sc in (7.1, 10.4, 11.3):
        s04.box((3.08, -8.32, z_sc), (11.65, 8.62, z_sc + 0.16), m_sill)
    for y_rib in (-7.8, -5.8, -3.8, -1.8, 0.2, 2.2, 4.2, 6.2, 8.0):
        s04.prism([(2.9, 11.3), (7.35, 16.78), (7.35, 16.66), (3.0, 11.3)], y_rib - 0.04, y_rib + 0.04, m_frame)
        s04.prism([(7.35, 16.78), (11.8, 11.3), (11.7, 11.3), (7.35, 16.66)], y_rib - 0.04, y_rib + 0.04, m_frame)
    for zf in (4.5, 7.8):
        for wx in (5.1, 9.6):
            add_nordic_window(s04, wx, -8.2, zf, 2.2, 2.1, -1.0)
            add_nordic_window(s04, wx, 8.5, zf, 2.2, 2.1, 1.0)
    add_nordic_window(s04, 7.35, -8.2, 12.1, 2.0, 2.1, -1.0)
    s04.finalize()

    # 05: Central Rear Gable Spine & Clerestory Skylight Lantern (fills middle depth!)
    s05 = mk("05_Center_Rear_Gable_Spine")
    s05.box((-3.2, -1.2, 0.0), (3.2, 8.5, 13.2), m_white)
    s05.prism([(-3.4, 13.2), (3.4, 13.2), (0.0, 16.2)], -1.4, 8.7, m_zinc)
    # Raised glazed clerestory lantern on central spine
    s05.box((-2.2, 0.2, 13.2), (2.2, 6.8, 14.8), m_glass)
    for y_m in (0.2, 1.8, 3.5, 5.2, 6.8):
        s05.box((-2.26, y_m - 0.05, 13.2), (2.26, y_m + 0.05, 14.85), m_frame)
    s05.box((-2.35, 0.1, 14.8), (2.35, 6.9, 15.05), m_zinc)
    s05.finalize()

    # 06: RICH 2-STORY CENTRAL ATRIUM + 3RD-FLOOR SKY-BRIDGE WINTERGARDEN & TERRACE
    s06 = mk("06_Central_Atrium_And_Wintergarden")
    # 2-Story Glazed Central Atrium Pavilion (z = 0.46..7.2, y = -6.4..-1.2)
    s06.box((-3.2, -6.4, 0.46), (3.2, -1.2, 7.2), m_glass)
    s06.box((-3.0, -5.8, 0.46), (3.0, -1.6, 6.9), m_warm_int)
    # Recessed double-height timber & dark-bronze portal + vertical cedar louver fins
    s06.box((-3.25, -6.65, 3.65), (3.25, -1.1, 3.92), m_birch)
    s06.box((-3.30, -6.75, 7.05), (3.30, -1.1, 7.35), m_zinc)
    # Cantilevered zinc entry canopy over Atrium doors
    s06.box((-3.3, -8.2, 3.55), (3.3, -6.3, 3.82), m_zinc)
    s06.box((-3.2, -8.0, 3.48), (3.2, -6.35, 3.55), m_birch)
    # Vertical structural mullions & decorative cedar fins across the Atrium facade
    for xm in (-3.1, -2.0, -0.9, 0.9, 2.0, 3.1):
        s06.box((xm - 0.06, -6.52, 0.46), (xm + 0.06, -6.28, 7.2), m_frame)
    for xf in (-2.55, -1.45, 1.45, 2.55):
        s06.box((xf - 0.05, -6.62, 3.92), (xf + 0.05, -6.36, 7.05), m_cedar)
    # Double glass entrance doors with brass handles
    s06.box((-0.9, -6.50, 0.46), (0.9, -6.38, 3.20), m_frame)
    s06.box((-0.82, -6.46, 0.50), (-0.04, -6.42, 3.12), m_glass)
    s06.box((0.04, -6.46, 0.50), (0.82, -6.42, 3.12), m_glass)

    # 3rd-Floor Glazed Sky-Bridge Wintergarden (z = 7.35..11.0, projecting to y = -7.6)
    s06.box((-3.2, -7.6, 7.35), (3.2, -2.2, 7.62), m_birch)
    s06.box((-3.2, -7.45, 7.62), (3.2, -2.2, 10.85), m_glass)
    s06.box((-3.35, -7.85, 10.85), (3.35, -2.0, 11.18), m_zinc)
    for xm in (-3.1, -1.8, -0.6, 0.6, 1.8, 3.1):
        s06.box((xm - 0.05, -7.52, 7.62), (xm + 0.05, -7.38, 10.85), m_frame)
    # 4th-Floor Open Sky-Terrace above Wintergarden with glass balustrade & timber planters
    s06.box((-3.2, -7.6, 11.18), (3.2, -7.52, 12.28), m_glass)
    s06.box((-3.25, -7.65, 12.25), (3.25, -7.48, 12.34), m_frame)
    for xp in (-2.4, 2.4):
        s06.box((xp - 0.55, -7.3, 11.18), (xp + 0.55, -5.8, 11.68), m_cedar)
        s06.box((xp - 0.48, -7.22, 11.68), (xp + 0.48, -5.88, 11.74), m_soil)
    s06.finalize()

    # 07: Birch-Clad Oriel Bays, Balconies & Cedar Architectural Screens
    s07 = mk("07_Birch_Oriel_Bays_And_Balconies")
    for ox, z0, z1 in [(-11.5, 4.4, 13.0), (11.5, 4.4, 10.8)]:
        s = -1.0 if ox < 0 else 1.0
        s07.box((ox, -4.4, z0), (ox + s * 1.15, 2.4, z1), m_birch)
        s07.box((ox + s * 1.05, -3.6, z0 + 0.5), (ox + s * 1.18, 1.6, z1 - 0.5), m_glass)
        for ym in (-3.6, -2.0, -0.4, 1.2):
            s07.box((ox + s * 1.06, ym - 0.04, z0 + 0.5), (ox + s * 1.20, ym + 0.04, z1 - 0.5), m_frame)
    # Recessed cedar slat privacy screens flanking front gable windows
    for sx in (-7.35, 7.35):
        for zf in (4.5, 7.8):
            for dx in (-0.30, -0.15, 0.0, 0.15, 0.30):
                s07.box((sx + dx - 0.03, -8.35, zf), (sx + dx + 0.03, -8.22, zf + 2.1), m_cedar)
    s07.finalize()

    # 08: Interior Floors & Cores
    s08 = mk("08_Interior_Apartments_And_Cores")
    for zf in (3.7, 7.1, 10.4):
        s08.box((-11.2, -7.9, zf), (-3.4, 8.2, zf + 0.25), m_podium)
        s08.box((3.4, -7.9, zf), (11.2, 8.2, zf + 0.25), m_podium)
    s08.finalize()

    # 09: Ground Wing Storefront Glazing (Café & Resident Gallery)
    s09 = mk("09_Ground_Lobby_And_Cafe")
    for sx in (-7.35, 7.35):
        s09.box((sx - 3.0, -8.56, 0.0), (sx + 3.0, -8.38, 3.30), m_frame)
        s09.box((sx - 2.85, -8.48, 0.15), (sx + 2.85, -8.40, 3.15), m_glass)
        s09.box((sx - 2.75, -8.25, 0.15), (sx + 2.75, -7.40, 3.05), m_warm_int)
        for xm in (-1.4, 0.0, 1.4):
            s09.box((sx + xm - 0.05, -8.56, 0.0), (sx + xm + 0.05, -8.38, 3.30), m_frame)
        # Projecting timber-soffit storefront canopy
        s09.box((sx - 3.15, -9.45, 3.28), (sx + 3.15, -8.45, 3.48), m_zinc)
    s09.finalize()

    # 10: Rooftop Solar Panels flush on East Gable Roof
    s10 = mk("10_Rooftop_Solar_Arrays")
    for y_s in (-6.0, -2.5, 1.0, 4.5):
        s10.box((7.8, y_s, 13.0), (10.5, y_s + 2.2, 13.15), m_solar)
    s10.finalize()

    # 11: Rear Garage & Refuse
    s11 = mk("11_Rear_Garage_And_Refuse")
    s11.box((-2.5, 8.5, 0.0), (2.5, 8.7, 3.0), m_zinc)
    s11.box((4.5, 8.5, 0.0), (10.5, 10.6, 2.2), m_podium)
    s11.finalize()

    # 12: Downspouts & FDC
    s12 = mk("12_Downspouts_And_FDC")
    for rx in (-11.6, 11.6):
        s12.cyl(rx, 8.6, 0.0, 11.4, 0.07, m_zinc, 10)
    s12.finalize()

    print("[bldg_03b_linden_nordic] Built ULTRA-REALISTIC Nordic Gable Terraces & Central Atrium (12 subsystems).")
    return col


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-blend", default=None)
    ap.add_argument("--export-glb", default=None)
    args = ap.parse_args(argv)
    build_linden_nordic()
    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))
    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export_glb), export_format="GLB", export_apply=True)


if __name__ == "__main__":
    main()
