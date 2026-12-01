"""
Building 08B (Full Architectural Redesign):
The Rialto Streamline Moderne Cinema & Rooftop Sky-Lounge
=========================================================
A completely distinct architectural design from Building 08 (The Orpheum):
  - Sweeping 24-sided curved corner rotunda tower with horizontal chrome speed-bands
    and a glowing circular glass beacon lantern at the crown
  - Cantilevered curved wrap-around Streamline Moderne marquee
  - True curved barrel-vaulted standing-seam auditorium roof with 5 exposed arch ribs
  - Cantilevered glass-walled Rooftop Sky-Lounge & terrace overlooking the avenue
  - Asymmetrical 23.0 m vertical fluted fin-tower with cyan light slot & ORPHEUM blade
  - Recessed glazed foyer, curved ticket booth & circular nautical porthole windows
  - 12 named manifold subsystems, metric scale, Z=0.000m street datum.
"""

import argparse
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.shared.arch_builder import ArchMaterialLibrary, SubsystemMesh
from buildings.shared.pbr_textures import ensure_all_textures


class ModerneMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 20):
        return self.add_cylinder((cx, cy, z0), (cx, cy, z1), radius, mat=mat, segments=segments)

    def quad_uv(self, p0, p1, p2, p3, mat):
        m_idx = self.mat_slot(mat)
        uv_layer = self.bm.loops.layers.uv.verify()
        vs = [self.bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
        try:
            f = self.bm.faces.new(vs)
            f.material_index = m_idx
            for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
                loop[uv_layer].uv = uv
        except ValueError:
            pass

    def rotated_box(self, center, dims, rot_axis: str, angle: float, mat):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = res["verts"]
        mat_scale = Matrix.Diagonal((dims[0], dims[1], dims[2], 1.0))
        mat_rot = Matrix.Rotation(angle, 4, rot_axis)
        mat_trans = Matrix.Translation(center)
        bmesh.ops.transform(self.bm, matrix=mat_trans @ mat_rot @ mat_scale, verts=verts)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = m_idx

    def x_cylinder(self, x, y, z, radius: float, depth: float, mat, segments: int = 16):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=True,
            cap_tris=False,
            segments=segments,
            radius1=radius,
            radius2=radius,
            depth=depth,
        )
        verts = res["verts"]
        rot = Matrix.Rotation(math.pi / 2.0, 4, "Y")
        trans = Matrix.Translation((x, y, z))
        bmesh.ops.transform(self.bm, matrix=trans @ rot, verts=verts)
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


def build_materials(tex_dir: Path):
    lib = ArchMaterialLibrary(tex_dir)
    m = {}
    m["asphalt"] = lib.solid_pbr("Mat_Asphalt_Road", (0.10, 0.105, 0.115), roughness=0.88)
    m["sidewalk"] = lib.textured_pbr(
        "Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png"
    )
    m["terrazzo"] = lib.textured_pbr(
        "Mat_Rialto_Terrazzo",
        "terrazzo_civic_albedo.png",
        "terrazzo_civic_normal.png",
        "terrazzo_civic_rough.png",
        tint=(0.88, 0.92, 0.96, 1.0),
    )
    m["curb"] = lib.solid_pbr("Mat_Granite_Curb", (0.28, 0.30, 0.33), roughness=0.55)
    m["stucco"] = lib.textured_pbr(
        "Mat_Moderne_Stucco_White",
        "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png",
        "concrete_sidewalk_roughness.png",
        tint=(0.93, 0.95, 0.98, 1.0),
    )
    m["cobalt"] = lib.solid_pbr("Mat_Moderne_Cobalt_Enamel", (0.04, 0.15, 0.36), roughness=0.20, metallic=0.14)
    m["chrome"] = lib.solid_pbr("Mat_Moderne_Polished_Chrome", (0.84, 0.87, 0.91), roughness=0.14, metallic=0.96)
    m["zinc"] = lib.solid_pbr("Mat_BarrelVault_Zinc", (0.24, 0.28, 0.33), roughness=0.34, metallic=0.72)
    m["dark_steel"] = lib.solid_pbr("Mat_Moderne_Charcoal_Steel", (0.10, 0.12, 0.15), roughness=0.38, metallic=0.78)
    m["glass"] = lib.make_arch_glass("Mat_Moderne_Curtain_Glass", tint=(0.55, 0.78, 0.92), roughness=0.05)
    m["warm_glow"] = lib.solid_pbr(
        "Mat_Moderne_Warm_Neon",
        (1.0, 0.92, 0.76),
        roughness=0.15,
        emission_color=(1.0, 0.86, 0.58),
        emission_strength=6.0,
    )
    m["cyan_glow"] = lib.solid_pbr(
        "Mat_Moderne_Cyan_Neon",
        (0.55, 0.92, 1.0),
        roughness=0.15,
        emission_color=(0.32, 0.82, 1.0),
        emission_strength=5.5,
    )
    m["poster"] = lib.solid_pbr(
        "Mat_Poster_Backlight",
        (0.96, 0.94, 0.90),
        roughness=0.22,
        emission_color=(0.95, 0.90, 0.80),
        emission_strength=2.4,
    )
    m["velvet"] = lib.solid_pbr("Mat_Auditorium_Midnight_Velvet", (0.07, 0.12, 0.24), roughness=0.85)
    m["galv"] = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.61, 0.64), roughness=0.36, metallic=0.82)
    m["sign_marquee"] = lib.textured_pbr("Mat_Sign_Orpheum_Marquee", "sign_orpheum_marquee.png", roughness_val=0.22)
    m["sign_blade"] = lib.textured_pbr("Mat_Sign_Orpheum_Blade", "sign_orpheum_blade.png", roughness_val=0.22)
    m["sign_fdc"] = lib.textured_pbr("Mat_Sign_FDC", "sign_fdc_plate.png", roughness_val=0.35)
    return m


def build_rialto_moderne() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    m = build_materials(tex_dir)

    # =========================================================================
    # 01: Curved Terrazzo Plaza, Sidewalk & Illuminated Bollards
    # =========================================================================
    s01 = ModerneMesh("01_Curved_Terrazzo_Plaza_And_Bollards")
    s01.box(-12.0, 12.0, -11.0, 11.0, 0.0, 0.04, m["asphalt"], uv_scale=4.0)
    s01.box(-11.4, 11.4, -10.4, 10.4, 0.04, 0.16, m["sidewalk"], uv_scale=3.0)
    s01.box(-11.4, 11.4, -10.4, -10.15, 0.04, 0.18, m["curb"])
    s01.box(-11.4, -11.15, -10.4, 10.4, 0.04, 0.18, m["curb"])
    s01.box(11.15, 11.4, -10.4, 10.4, 0.04, 0.18, m["curb"])
    # Clean architectural terrazzo arrival plaza & granite curbs (no toy streetlamps/bollards)
    s01.box(-9.6, 8.8, -10.1, -5.2, 0.15, 0.18, m["terrazzo"], uv_scale=2.0)
    s01.finalize()

    # =========================================================================
    # 02: Sweeping Corner Rotunda Tower & Chrome Speed-Bands
    # =========================================================================
    s02 = ModerneMesh("02_Streamline_Corner_Rotunda_Tower")
    rot_x, rot_y = -5.2, -4.8
    s02.cyl(rot_x, rot_y, 0.16, 4.00, 4.65, m["cobalt"], 24)
    s02.cyl(rot_x, rot_y, 4.00, 16.40, 4.55, m["stucco"], 24)

    for z_band in (4.35, 8.20, 12.05, 15.90):
        s02.cyl(rot_x, rot_y, z_band - 0.12, z_band + 0.12, 4.82, m["chrome"], 24)
        s02.cyl(rot_x, rot_y, z_band - 0.24, z_band - 0.12, 4.72, m["cobalt"], 24)

    # Curved glazed mezzanine ribbon window
    s02.cyl(rot_x, rot_y, 5.45, 7.35, 4.62, m["glass"], 24)

    # Stepped circular glass beacon lantern crowning the rotunda
    s02.cyl(rot_x, rot_y, 16.40, 17.10, 4.10, m["cobalt"], 24)
    s02.cyl(rot_x, rot_y, 17.10, 19.40, 3.30, m["glass"], 24)
    s02.cyl(rot_x, rot_y, 17.25, 19.25, 2.75, m["cyan_glow"], 16)
    s02.cyl(rot_x, rot_y, 19.40, 19.90, 3.65, m["chrome"], 24)
    s02.cyl(rot_x, rot_y, 19.90, 20.40, 2.20, m["cobalt"], 24)
    s02.cyl(rot_x, rot_y, 20.40, 21.90, 0.16, m["chrome"], 12)
    s02.finalize()

    # =========================================================================
    # 03: Curved Wrap-Around Marquee & Asymmetrical 23.0m Vertical Fin-Tower
    # =========================================================================
    s03 = ModerneMesh("03_WrapAround_Curved_Marquee_And_Fin")
    s03.cyl(rot_x, rot_y, 3.88, 5.02, 6.20, m["cobalt"], 24)
    s03.cyl(rot_x, rot_y, 5.02, 5.14, 6.32, m["chrome"], 24)
    s03.cyl(rot_x, rot_y, 3.80, 3.90, 6.32, m["chrome"], 24)
    s03.cyl(rot_x, rot_y, 4.40, 4.50, 6.26, m["cyan_glow"], 24)

    # Straight marquee wing extending right across the foyer
    s03.box(-5.2, 6.4, -9.55, -5.2, 3.90, 5.00, m["cobalt"])
    s03.box(-5.2, 6.55, -9.65, -5.2, 5.00, 5.12, m["chrome"])
    s03.box(-5.2, 6.55, -9.65, -5.2, 3.82, 3.92, m["chrome"])
    for mx in (-3.6, -1.8, 0.0, 1.8, 3.6, 5.2):
        s03.cyl(mx, -8.3, 3.76, 3.84, 0.16, m["warm_glow"], 10)

    # 4:1 Marquee signage plaque (4.4m x 1.1m) facing -Y
    s03.quad_uv(
        (-1.0, -9.58, 3.90),
        (3.4, -9.58, 3.90),
        (3.4, -9.58, 5.00),
        (-1.0, -9.58, 5.00),
        m["sign_marquee"],
    )

    # Asymmetrical 23.0m tall fluted vertical fin-tower on the right side
    s03.box(6.4, 8.6, -7.2, -4.6, 0.16, 22.80, m["cobalt"])
    for fx in (6.75, 7.50, 8.25):
        s03.box(fx - 0.10, fx + 0.10, -7.55, -7.15, 0.20, 23.10, m["chrome"])
    s03.box(7.35, 7.65, -7.28, -7.18, 5.20, 22.40, m["cyan_glow"])

    # 1:4 Vertical blade sign cantilevered from the fin-tower (1.5m x 6.0m)
    s03.box(6.75, 8.25, -8.35, -7.20, 10.50, 16.90, m["cobalt"])
    s03.box(6.65, 8.35, -8.42, -7.15, 16.85, 17.05, m["chrome"])
    s03.box(6.65, 8.35, -8.42, -7.15, 10.35, 10.55, m["chrome"])
    s03.quad_uv(
        (6.75, -8.38, 10.70),
        (8.25, -8.38, 10.70),
        (8.25, -8.38, 16.70),
        (6.75, -8.38, 16.70),
        m["sign_blade"],
    )
    s03.finalize()

    # =========================================================================
    # 04: REAL-LIFE GRAND CINEMA ENTRANCE — Recessed Foyer, Island Ticket Booth,
    #     4 Pairs of Deco Doors, Warm Interior Lobby, & Wing-Wall Poster Cases
    # =========================================================================
    s04 = ModerneMesh("04_Recessed_Foyer_BoxOffice_And_Posters")

    # Polished terrazzo entrance floor + crimson velvet carpet runner
    s04.box(-1.4, 6.4, -10.6, -5.0, 0.16, 0.22, m["terrazzo"])
    s04.box(0.8, 4.2, -10.6, -5.2, 0.22, 0.25, m["velvet"])
    # Brushed chrome carpet trim strips
    s04.box(0.74, 0.80, -10.6, -5.2, 0.22, 0.26, m["chrome"])
    s04.box(4.20, 4.26, -10.6, -5.2, 0.22, 0.26, m["chrome"])

    # Solid flanking cobalt-granite & chrome entrance wing walls (x = -1.4..-0.8 and 5.8..6.4)
    s04.box(-1.5, -0.7, -8.8, -5.2, 0.16, 3.85, m["cobalt"])
    s04.box(5.7, 6.5, -8.8, -5.2, 0.16, 3.85, m["cobalt"])
    # Horizontal chrome speedlines on flanking wing walls
    for z_sp in (0.95, 2.55, 3.65):
        s04.box(-1.56, -0.66, -8.86, -5.2, z_sp, z_sp + 0.08, m["chrome"])
        s04.box(5.66, 6.56, -8.86, -5.2, z_sp, z_sp + 0.08, m["chrome"])

    # Warm-lit interior grand lobby backdrop behind the glass doors (adds real depth!)
    s04.box(-0.7, 5.7, -5.3, -5.0, 0.22, 3.85, m["warm_glow"])
    # Interior marble lobby columns visible through the glass
    for cx_in in (0.6, 2.5, 4.4):
        s04.cyl(cx_in, -5.55, 0.22, 3.80, 0.24, m["stucco"], 16)
        s04.cyl(cx_in, -5.55, 0.22, 0.55, 0.28, m["chrome"], 16)

    # 4 pairs of authentic recessed Art-Deco chrome-framed cinema entry doors (y = -6.0)
    s04.box(-0.7, 5.7, -6.10, -5.96, 0.22, 3.85, m["glass"])
    # Heavy chrome transom bar & Deco horizontal speedline muntins above doors
    s04.box(-0.75, 5.75, -6.16, -5.92, 2.48, 2.64, m["chrome"])
    s04.box(-0.75, 5.75, -6.14, -5.94, 3.15, 3.23, m["chrome"])
    s04.box(-0.75, 5.75, -6.16, -5.92, 3.74, 3.86, m["chrome"])
    # Vertical door stiles, kick-plates, and Art-Deco tubular chrome push-bars
    door_xs = (-0.7, 0.9, 2.5, 4.1, 5.7)
    for mx in door_xs:
        s04.box(mx - 0.07, mx + 0.07, -6.18, -5.90, 0.22, 3.85, m["chrome"])
    for i in range(4):
        x0, x1 = door_xs[i], door_xs[i + 1]
        xm = 0.5 * (x0 + x1)
        # Center meeting stile between each pair of doors
        s04.box(xm - 0.03, xm + 0.03, -6.14, -5.94, 0.22, 2.48, m["chrome"])
        # Brushed chrome kick-plates at bottom of doors
        s04.box(x0 + 0.07, x1 - 0.07, -6.14, -5.94, 0.22, 0.44, m["chrome"])
        # Horizontal Deco push-bars + vertical pulls
        s04.box(x0 + 0.14, xm - 0.08, -6.22, -6.14, 1.12, 1.18, m["chrome"])
        s04.box(xm + 0.08, x1 - 0.14, -6.22, -6.14, 1.12, 1.18, m["chrome"])
        s04.box(xm - 0.12, xm - 0.08, -6.24, -6.14, 1.00, 1.48, m["chrome"])
        s04.box(xm + 0.08, xm + 0.12, -6.24, -6.14, 1.00, 1.48, m["chrome"])

    # Centered Streamline Moderne Island Ticket Box Office (x = 2.5, y = -8.25)
    bx, by = 2.5, -8.25
    # Stepped black-granite plinth + fluted cobalt counter base
    s04.cyl(bx, by, 0.22, 0.36, 1.18, m["dark_steel"], 24)
    s04.cyl(bx, by, 0.36, 1.24, 1.08, m["cobalt"], 24)
    # Brushed chrome deal-tray counter ledge
    s04.cyl(bx, by, 1.24, 1.34, 1.22, m["chrome"], 24)
    # Curved glass booth with warm interior glow & 6 slender chrome mullions
    s04.cyl(bx, by, 1.34, 2.52, 0.98, m["glass"], 24)
    s04.cyl(bx, by, 1.34, 2.45, 0.72, m["warm_glow"], 16)
    for k in range(6):
        ang = k * (math.pi / 3.0)
        s04.cyl(bx + 1.00 * math.cos(ang), by + 1.00 * math.sin(ang), 1.34, 2.52, 0.035, m["chrome"], 8)
    # Stepped Art-Deco chrome & cobalt crown linking smoothly to marquee soffit
    s04.cyl(bx, by, 2.52, 2.74, 1.18, m["chrome"], 24)
    s04.cyl(bx, by, 2.74, 3.02, 1.06, m["cobalt"], 24)
    s04.cyl(bx, by, 3.02, 3.82, 0.88, m["chrome"], 24)

    # 4 Recessed Illuminated Movie Poster Vitrines mounted on the solid flanking wing walls
    for py in (-8.1, -6.7):
        # Left wing wall (facing +X into the foyer)
        s04.box(-0.74, -0.64, py - 0.52, py + 0.52, 1.05, 2.48, m["chrome"])
        s04.box(-0.68, -0.62, py - 0.44, py + 0.44, 1.13, 2.40, m["poster"])
        # Right wing wall (facing -X into the foyer)
        s04.box(5.64, 5.74, py - 0.52, py + 0.52, 1.05, 2.48, m["chrome"])
        s04.box(5.62, 5.68, py - 0.44, py + 0.44, 1.13, 2.40, m["poster"])
    s04.finalize()

    # =========================================================================
    # 05: Stepped Streamline Auditorium Shell & Nautical Porthole Windows
    # =========================================================================
    s05 = ModerneMesh("05_Auditorium_Shell_And_Portholes")
    s05.box(-8.8, 8.8, -5.0, 8.8, 0.16, 12.60, m["stucco"], uv_scale=2.5)
    for zg in (3.8, 7.6, 11.4):
        s05.box(-8.96, 8.96, -5.1, 8.9, zg, zg + 0.22, m["cobalt"])
        s05.box(-9.02, 9.02, -5.12, 8.92, zg + 0.22, zg + 0.32, m["chrome"])

    for py in (-2.2, 0.8, 3.8, 6.8):
        for sx in (-8.88, 8.88):
            s05.x_cylinder(sx, py, 9.50, 0.72, 0.28, m["chrome"], 16)
            s05.x_cylinder(sx, py, 9.50, 0.56, 0.34, m["glass"], 16)
    s05.finalize()

    # =========================================================================
    # 06: True Curved Barrel-Vaulted Auditorium Roof with Arch Ribs
    # =========================================================================
    s06 = ModerneMesh("06_BarrelVault_Curved_Auditorium_Roof")
    arch_segs = 14
    arch_r = 8.8
    arch_zc = 10.6
    a_min = math.radians(14.0)
    a_max = math.radians(166.0)

    for k in range(arch_segs):
        a0 = a_min + (a_max - a_min) * (k / arch_segs)
        a1 = a_min + (a_max - a_min) * ((k + 1) / arch_segs)
        am = 0.5 * (a0 + a1)
        chord = 2.0 * arch_r * math.sin(0.5 * (a1 - a0)) + 0.08
        px = arch_r * math.cos(am)
        pz = arch_zc + arch_r * math.sin(am)
        s06.rotated_box((px, 1.9, pz), (chord, 13.0, 0.35), "Y", -(am - math.pi / 2.0), m["zinc"])

    for ry in (-4.4, -1.25, 1.9, 5.05, 8.2):
        for k in range(arch_segs):
            a0 = a_min + (a_max - a_min) * (k / arch_segs)
            a1 = a_min + (a_max - a_min) * ((k + 1) / arch_segs)
            am = 0.5 * (a0 + a1)
            chord = 2.0 * (arch_r + 0.20) * math.sin(0.5 * (a1 - a0)) + 0.06
            px = (arch_r + 0.20) * math.cos(am)
            pz = arch_zc + (arch_r + 0.20) * math.sin(am)
            s06.rotated_box((px, ry, pz), (chord, 0.24, 0.24), "Y", -(am - math.pi / 2.0), m["chrome"])

    for ty in (-4.55, 8.35):
        s06.box(-7.6, 7.6, ty - 0.15, ty + 0.15, 12.6, 16.5, m["cobalt"])
        s06.box(-5.4, 5.4, ty - 0.15, ty + 0.15, 16.5, 18.4, m["cobalt"])
    s06.finalize()

    # =========================================================================
    # 07: Cantilevered Glass Rooftop Sky-Lounge & Terrace
    # =========================================================================
    s07 = ModerneMesh("07_Rooftop_SkyLounge_And_Terrace")
    s07.box(-1.2, 6.2, -7.2, -4.6, 12.50, 12.80, m["cobalt"])
    s07.box(-0.6, 5.8, -6.2, -4.6, 12.80, 16.00, m["glass"])
    s07.box(-0.3, 5.5, -5.9, -4.8, 15.65, 15.85, m["warm_glow"])
    s07.box(-1.4, 6.4, -7.4, -4.5, 16.00, 16.32, m["chrome"])
    s07.box(-1.2, 6.2, -7.22, -7.12, 12.80, 13.90, m["glass"])
    s07.box(-1.2, 6.2, -7.25, -7.10, 13.88, 13.96, m["chrome"])
    s07.finalize()

    # =========================================================================
    # 08: Interior Raked Seating, Proscenium & Illuminated Screen
    # =========================================================================
    s08 = ModerneMesh("08_Interior_Raked_Seating_And_Screen")
    for r in range(6):
        ry0 = -3.8 + r * 1.4
        rz1 = 3.2 - r * 0.42
        s08.box(-7.2, 7.2, ry0, ry0 + 1.2, 0.20, rz1, m["velvet"])
    s08.box(-7.4, 7.4, 5.4, 7.8, 0.20, 1.35, m["dark_steel"])
    s08.box(-6.0, 6.0, 7.6, 7.85, 2.0, 8.4, m["poster"])
    s08.box(-6.2, 6.2, 7.55, 7.88, 1.8, 2.0, m["chrome"])
    s08.box(-6.2, 6.2, 7.55, 7.88, 8.4, 8.6, m["chrome"])
    s08.finalize()

    # =========================================================================
    # 09: Rooftop Mechanical & Acoustic Screen
    # =========================================================================
    s09 = ModerneMesh("09_Rooftop_HVAC_And_Acoustic_Screen")
    s09.box(-5.5, -1.0, 8.5, 9.8, 12.6, 14.4, m["galv"])
    s09.box(1.0, 5.5, 8.5, 9.8, 12.6, 14.4, m["galv"])
    s09.box(-6.0, 6.0, 8.4, 9.9, 12.6, 14.6, m["dark_steel"])
    s09.finalize()

    # =========================================================================
    # 10: Side Emergency Exits with Curved Streamline Canopies
    # =========================================================================
    s10 = ModerneMesh("10_Side_Exits_And_Canopies")
    for sx in (-8.82, 8.82):
        out_dir = -1.0 if sx < 0 else 1.0
        for ey in (0.5, 4.5):
            s10.box(min(sx, sx + out_dir * 0.16), max(sx, sx + out_dir * 0.16), ey - 0.75, ey + 0.75, 0.16, 2.45, m["cobalt"])
            s10.box(min(sx, sx + out_dir * 0.85), max(sx, sx + out_dir * 0.85), ey - 0.95, ey + 0.95, 2.50, 2.64, m["chrome"])
            s10.box(min(sx, sx + out_dir * 0.25), max(sx, sx + out_dir * 0.25), ey - 0.22, ey + 0.22, 2.68, 2.90, m["warm_glow"])
    s10.finalize()

    # =========================================================================
    # 11: Rear Stage Service Bay & Loading Dock
    # =========================================================================
    s11 = ModerneMesh("11_Rear_Stage_Service_And_Dock")
    s11.box(-3.0, 3.0, 8.80, 9.02, 0.16, 4.20, m["dark_steel"])
    s11.box(-3.2, 3.2, 8.80, 9.70, 4.20, 4.38, m["galv"])
    for bx in (-3.3, 3.3):
        s11.cyl(bx, 9.45, 0.16, 1.14, 0.10, m["chrome"], 10)
    s11.finalize()

    # =========================================================================
    # 12: Stormwater Downspouts & Chrome FDC
    # =========================================================================
    s12 = ModerneMesh("12_Stormwater_Downspouts_And_FDC")
    for dx in (-8.5, 8.5):
        s12.cyl(dx, 8.92, 0.16, 12.64, 0.08, m["galv"], 10)
    s12.cyl(6.2, 8.95, 0.60, 1.10, 0.12, m["chrome"], 10)
    s12.quad_uv(
        (5.98, 9.02, 1.22),
        (6.42, 9.02, 1.22),
        (6.42, 9.02, 1.67),
        (5.98, 9.02, 1.67),
        m["sign_fdc"],
    )
    s12.finalize()

    print("[bldg_08b_orpheum_moderne] Built full Streamline Moderne redesign (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_rialto_moderne()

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
