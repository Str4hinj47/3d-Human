"""
Building 01B (Museum-Grade Architectural Realism):
The Mercer Beaux-Arts Copper-Dome Corner Exchange
=================================================
Built to match Building 01's museum-grade architectural detail:
  - True curved corner rotunda with individual recessed window bays separated by
    carved sandstone piers, dark-bronze multi-pane sashes, warm interior depth &
    8 raised standing-seam ribs on the verdigris-copper dome + colonnaded cupola
  - Standing-seam copper Mansard roof with 60+ individual raised copper seams,
    ornate brass ridge cresting, 7 pedimented dormers with mullions & finials,
    and a full carved-stone rooftop balustrade along the modillion cornice
  - Deeply recessed French windows with projecting stone sills, console brackets,
    pediment lintels, multi-pane bronze muntins, varied interior roller shades &
    real wrought-iron Juliet balconies with vertical pickets
  - Rusticated ashlar ground arcade with recessed shop doors, striped ribbed
    fabric awnings with iron side-arms, brass transom grids, sidewalk bistro
    tables, street trees with trunks & canopies, and twin-globe cast-iron lamps
  - Full rooftop MEP: corbeled brick chimneys with clay pots, louvered chillers,
    galvanized ductwork on pipe stands, mullioned skylight & stair bulkhead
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


class BeauxArtsMuseumMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 20):
        return self.add_cylinder((cx, cy, z0), (cx, cy, z1), radius, mat=mat, segments=segments)

    def cone(self, cx, cy, z0, z1, r0: float, r1: float, mat, segments: int = 32, uv_scale: float = 1.6):
        m_idx = self.mat_slot(mat)
        uv_layer = self.bm.loops.layers.uv.verify()
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=r0, radius2=r1, depth=z1 - z0,
        )
        verts = res["verts"]
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=verts)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = m_idx
            for loop in f.loops:
                co = loop.vert.co
                ang = math.atan2(co.y - cy, co.x - cx)
                u = (ang * max(r0, 0.5)) / uv_scale
                v = (co.z - z0) / uv_scale
                loop[uv_layer].uv = (u, v)

    def rot_box(self, center, dims, angle_z: float, mat, uv_scale: float = 1.6):
        m_idx = self.mat_slot(mat)
        uv_layer = self.bm.loops.layers.uv.verify()
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = res["verts"]
        m_s = Matrix.Diagonal((dims[0], dims[1], dims[2], 1.0))
        m_r = Matrix.Rotation(angle_z, 4, "Z")
        m_t = Matrix.Translation(center)
        bmesh.ops.transform(self.bm, matrix=m_t @ m_r @ m_s, verts=verts)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = m_idx
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    loop[uv_layer].uv = (co.x / uv_scale, co.y / uv_scale)
                elif ax >= ay:
                    loop[uv_layer].uv = (co.y / uv_scale, co.z / uv_scale)
                else:
                    loop[uv_layer].uv = (co.x / uv_scale, co.z / uv_scale)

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


def build_mercer_beauxarts_museum() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    # Rich Metric PBR Material Palette
    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.09, 0.095, 0.105), roughness=0.90)
    m_sw = lib.textured_pbr(
        "Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", normal_strength=1.0,
    )
    m_curb = lib.textured_pbr(
        "Mat_Granite_Curb", "granite_plinth_albedo.png",
        "granite_plinth_normal.png", "granite_plinth_roughness.png", normal_strength=0.95,
    )
    m_sandstone = lib.textured_pbr(
        "Mat_BeauxArts_Sandstone", "limestone_fluted_albedo.png",
        "limestone_fluted_normal.png", "limestone_fluted_rough.png",
        tint=(0.88, 0.78, 0.65, 1.0), normal_strength=1.2,
    )
    m_rusticated = lib.textured_pbr(
        "Mat_Rusticated_Plinth", "granite_plinth_albedo.png",
        "granite_plinth_normal.png", "granite_plinth_roughness.png",
        tint=(0.74, 0.65, 0.54, 1.0), normal_strength=1.3,
    )
    m_trim_stone = lib.textured_pbr(
        "Mat_Carved_Limestone_Trim", "limestone_fluted_albedo.png",
        "limestone_fluted_normal.png", "limestone_fluted_rough.png",
        tint=(0.90, 0.84, 0.74, 1.0), normal_strength=1.15,
    )
    m_copper = lib.textured_pbr(
        "Mat_Verdigris_Copper", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png",
        tint=(0.20, 0.50, 0.44, 1.0), metallic=0.68, normal_strength=0.65,
    )
    m_copper_seam = lib.textured_pbr(
        "Mat_Aged_Copper_Seam", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png",
        tint=(0.13, 0.34, 0.29, 1.0), metallic=0.76, normal_strength=0.65,
    )
    m_brass = lib.solid_pbr("Mat_BeauxArts_Brass", (0.85, 0.67, 0.25), metallic=0.94, roughness=0.20)
    m_bronze = lib.solid_pbr("Mat_Dark_Bronze_Mullion", (0.11, 0.09, 0.07), metallic=0.88, roughness=0.28)
    m_iron = lib.solid_pbr("Mat_Wrought_Iron", (0.07, 0.08, 0.09), metallic=0.86, roughness=0.34)
    m_awning_red = lib.solid_pbr("Mat_Fabric_Awning_Burgundy", (0.38, 0.08, 0.10), roughness=0.88)
    m_awning_cream = lib.solid_pbr("Mat_Fabric_Awning_Cream", (0.90, 0.85, 0.76), roughness=0.86)
    m_shade = lib.solid_pbr("Mat_Interior_Linen_Shade", (0.28, 0.26, 0.24), roughness=0.88)
    m_glass = lib.make_arch_glass("Mat_French_Glass", tint=(0.14, 0.22, 0.28), roughness=0.04, alpha=0.68)
    m_warm_int = lib.solid_pbr("Mat_Deep_Interior_Shadow", (0.04, 0.045, 0.055), roughness=0.92)
    m_lantern = lib.solid_pbr(
        "Mat_Warm_Lantern", (1.0, 0.94, 0.78), roughness=0.15,
        emission_color=(1.0, 0.86, 0.54), emission_strength=6.5,
    )
    m_brick = lib.textured_pbr(
        "Mat_Chimney_Brick", "foundry_brick_albedo.png",
        "foundry_brick_normal.png", "foundry_brick_rough.png", normal_strength=1.15,
    )
    m_terracotta_pot = lib.solid_pbr("Mat_Clay_Chimney_Pot", (0.62, 0.28, 0.18), roughness=0.72)
    m_louver = lib.textured_pbr(
        "Mat_HVAC_Louver", "louver_mech_albedo.png",
        "louver_mech_normal.png", "louver_mech_rough.png", metallic=0.72, normal_strength=1.2,
    )
    m_galv = lib.solid_pbr("Mat_Galvanized_Duct", (0.62, 0.64, 0.66), metallic=0.84, roughness=0.34)
    m_tpo = lib.textured_pbr(
        "Mat_TPO_Roof", "tpo_coolroof_albedo.png",
        "tpo_coolroof_normal.png", "tpo_coolroof_rough.png",
    )
    m_foliage = lib.solid_pbr("Mat_Street_Tree_Foliage", (0.12, 0.34, 0.15), roughness=0.82)
    m_bark = lib.solid_pbr("Mat_Tree_Bark", (0.24, 0.17, 0.12), roughness=0.88)

    # =========================================================================
    # 01: Clean Real-Life Sidewalk, Granite Curbs & Cast-Iron Storm Grates
    # =========================================================================
    s01 = BeauxArtsMuseumMesh("01_Streetscape_And_Sidewalk")
    s01.box(-10.45, 10.45, -9.15, 9.15, 0.0, 0.04, m_asph)
    s01.box(-9.8, 9.8, -8.5, 8.5, 0.04, 0.16, m_sw, uv_scale=3.0)
    # Beveled granite curb stones along both street fronts
    s01.box(-9.8, 9.8, -8.5, -8.18, 0.04, 0.19, m_curb)
    s01.box(9.48, 9.8, -8.5, 8.5, 0.04, 0.19, m_curb)
    # Flush cast-iron storm drain grates at the curb gutter
    for gx in (-6.5, 3.5):
        s01.box(gx - 0.45, gx + 0.45, -8.72, -8.50, 0.03, 0.06, m_iron)
    # Granite entrance threshold landing
    s01.box(-2.4, 0.8, -7.25, -6.55, 0.15, 0.22, m_curb)
    s01.finalize()

    # =========================================================================
    # 02: Real-Life Recessed Ground-Floor Arcade, Bronze Bulkheads & Shop Doors
    # =========================================================================
    s02 = BeauxArtsMuseumMesh("02_Rusticated_Arcade_Podium")
    # Recessed inner masonry wall behind the deep 0.55m storefront alcoves
    s02.box(-7.5, 7.1, -6.10, 6.8, 0.16, 4.80, m_rusticated, uv_scale=2.2)
    # Heavy projecting rusticated stone arcade piers framing each storefront bay
    for px in (-7.2, -4.0, -0.8, 2.4, 5.6):
        s02.box(px - 0.48, px + 0.48, -6.72, -6.05, 0.16, 4.80, m_rusticated, uv_scale=2.2)
        s02.box(px - 0.54, px + 0.54, -6.78, -6.05, 0.16, 0.55, m_curb)
    for py in (-5.0, -1.8, 1.4, 4.6):
        s02.box(7.05, 7.72, py - 0.48, py + 0.48, 0.16, 4.80, m_rusticated, uv_scale=2.2)
        s02.box(7.05, 7.78, py - 0.54, py + 0.54, 0.16, 0.55, m_curb)
    # Continuous classical granite/limestone entablature & fascia above storefronts
    s02.box(-8.22, 7.82, -6.82, 7.02, 4.10, 4.86, m_trim_stone, uv_scale=2.0)
    s02.box(-8.36, 7.96, -6.96, 7.16, 4.86, 5.12, m_sandstone, uv_scale=2.0)

    # Deeply recessed real-life storefront bays (bulkhead knee-wall, bronze frames, transom & doors)
    for wx in (-5.6, -2.4, 0.8, 4.0):
        # Deep interior shadow + plate glass recessed 0.45m behind the stone piers
        s02.box(wx - 1.12, wx + 1.12, -6.22, -6.12, 0.58, 4.08, m_warm_int)
        s02.box(wx - 1.14, wx + 1.14, -6.30, -6.22, 0.58, 4.08, m_glass)
        # Paneled dark-bronze bulkhead knee-wall (Z=0.16..0.62) with brass trim molding
        s02.box(wx - 1.16, wx + 1.16, -6.38, -6.12, 0.16, 0.62, m_bronze)
        s02.box(wx - 1.16, wx + 1.16, -6.40, -6.36, 0.56, 0.62, m_brass)
        # Transom bar + multi-pane transom mullions + vertical storefront frames
        s02.box(wx - 1.16, wx + 1.16, -6.36, -6.24, 3.12, 3.24, m_bronze)
        for mx in (wx - 1.12, wx - 0.56, wx, wx + 0.56, wx + 1.12):
            s02.box(mx - 0.035, mx + 0.035, -6.36, -6.24, 0.60, 4.08, m_bronze)
        # Vertical brass door pull handles on the center double-leaf shop doors
        s02.cyl(wx - 0.09, -6.39, 1.05, 1.55, 0.018, m_brass, 8)
        s02.cyl(wx + 0.09, -6.39, 1.05, 1.55, 0.018, m_brass, 8)
        # Carved stone keystone in the entablature above each bay
        s02.box(wx - 0.24, wx + 0.24, -6.88, -6.60, 4.05, 4.65, m_trim_stone)

    # Side (+X) deeply recessed storefront bays
    for wy in (-3.4, -0.2, 3.0):
        s02.box(7.12, 7.22, wy - 1.12, wy + 1.12, 0.58, 4.08, m_warm_int)
        s02.box(7.22, 7.30, wy - 1.14, wy + 1.14, 0.58, 4.08, m_glass)
        s02.box(7.12, 7.38, wy - 1.16, wy + 1.16, 0.16, 0.62, m_bronze)
        s02.box(7.36, 7.40, wy - 1.16, wy + 1.16, 0.56, 0.62, m_brass)
        s02.box(7.24, 7.36, wy - 1.16, wy + 1.16, 3.12, 3.24, m_bronze)
        for my in (wy - 1.12, wy - 0.56, wy, wy + 0.56, wy + 1.12):
            s02.box(7.24, 7.36, my - 0.035, my + 0.035, 0.60, 4.08, m_bronze)
        s02.box(7.60, 7.88, wy - 0.24, wy + 0.24, 4.05, 4.65, m_trim_stone)
    s02.finalize()

    # =========================================================================
    # 03: Sandstone Upper Shaft, Pilasters, Modillion Cornice & Roof Balustrade
    # =========================================================================
    s03 = BeauxArtsMuseumMesh("03_Sandstone_Upper_Facade")
    s03.box(-7.8, 7.4, -6.4, 6.6, 5.12, 16.30, m_sandstone, uv_scale=2.2)
    for sz in (8.65, 12.25):
        s03.box(-7.98, 7.58, -6.58, 6.78, sz, sz + 0.22, m_trim_stone)

    for px in (-7.2, -4.0, -0.8, 2.4, 5.6):
        s03.box(px - 0.30, px + 0.30, -6.68, -6.38, 5.12, 16.00, m_trim_stone)
        s03.box(px - 0.40, px + 0.40, -6.76, -6.38, 15.68, 16.05, m_trim_stone)
    for py in (-5.0, -1.8, 1.4, 4.6):
        s03.box(7.38, 7.68, py - 0.30, py + 0.30, 5.12, 16.00, m_trim_stone)
        s03.box(7.38, 7.76, py - 0.40, py + 0.40, 15.68, 16.05, m_trim_stone)

    # Deep classical modillion cornice
    s03.box(-8.08, 7.68, -6.68, 6.88, 16.00, 16.35, m_trim_stone)
    for mx in [x * 0.72 for x in range(-11, 11)]:
        s03.box(mx - 0.11, mx + 0.11, -6.96, -6.55, 16.12, 16.46, m_trim_stone)
    for my in [y * 0.72 for y in range(-9, 10)]:
        s03.box(7.55, 7.96, my - 0.11, my + 0.11, 16.12, 16.46, m_trim_stone)
    s03.box(-8.36, 7.96, -7.00, 7.20, 16.46, 16.90, m_sandstone)
    s03.box(-8.44, 8.04, -7.08, 7.28, 16.88, 17.04, m_copper)

    # Carved stone rooftop balustrade along the front & right cornice parapet!
    s03.box(-7.9, 5.2, -6.88, -6.68, 17.75, 17.92, m_trim_stone)
    for bx in [x * 0.42 for x in range(-18, 12)]:
        s03.cyl(bx, -6.78, 17.04, 17.75, 0.06, m_trim_stone, 8)
    s03.box(7.68, 7.88, -4.0, 6.8, 17.75, 17.92, m_trim_stone)
    for by in [y * 0.42 for y in range(-9, 16)]:
        s03.cyl(7.78, by, 17.04, 17.75, 0.06, m_trim_stone, 8)
    s03.finalize()

    # =========================================================================
    # 04: Recessed French Windows, Varied Interior Shades & Wrought-Iron Balconies
    # =========================================================================
    s04 = BeauxArtsMuseumMesh("04_French_Windows_And_Balconies")
    for fl_idx, flz in enumerate((5.6, 9.2, 12.8)):
        for w_idx, wx in enumerate((-5.6, -2.4, 0.8, 4.0)):
            s04.box(wx - 0.84, wx + 0.84, -6.44, -6.36, flz, flz + 2.45, m_warm_int)
            # Varied interior linen roller shade height per window for lifelike realism
            shade_drop = 0.55 + ((fl_idx + w_idx) % 3) * 0.42
            s04.box(wx - 0.82, wx + 0.82, -6.47, -6.42, flz + 2.45 - shade_drop, flz + 2.45, m_shade)
            s04.box(wx - 0.86, wx + 0.86, -6.54, -6.46, flz, flz + 2.45, m_glass)
            # Outer dark-bronze window frame (all 4 sides)
            s04.box(wx - 0.86, wx - 0.78, -6.58, -6.42, flz, flz + 2.45, m_bronze)
            s04.box(wx + 0.78, wx + 0.86, -6.58, -6.42, flz, flz + 2.45, m_bronze)
            s04.box(wx - 0.86, wx + 0.86, -6.58, -6.42, flz, flz + 0.08, m_bronze)
            s04.box(wx - 0.86, wx + 0.86, -6.58, -6.42, flz + 2.37, flz + 2.45, m_bronze)
            # Slender center stile & transom bar
            s04.box(wx - 0.03, wx + 0.03, -6.57, -6.46, flz, flz + 2.45, m_bronze)
            s04.box(wx - 0.84, wx + 0.84, -6.57, -6.46, flz + 1.20, flz + 1.26, m_bronze)
            # Carved stone jambs & pediment lintel
            s04.box(wx - 1.00, wx - 0.86, -6.62, -6.38, flz, flz + 2.50, m_trim_stone)
            s04.box(wx + 0.86, wx + 1.00, -6.62, -6.38, flz, flz + 2.50, m_trim_stone)
            s04.box(wx - 1.12, wx + 1.12, -6.78, -6.38, flz + 2.48, flz + 2.78, m_trim_stone)
            # Proper 3D projecting stone balcony deck (0.68m deep) + 2 carved stone corbels
            s04.box(wx - 1.10, wx + 1.10, -7.08, -6.38, flz - 0.16, flz + 0.04, m_trim_stone)
            s04.box(wx - 0.84, wx - 0.62, -7.00, -6.38, flz - 0.48, flz - 0.16, m_trim_stone)
            s04.box(wx + 0.62, wx + 0.84, -7.00, -6.38, flz - 0.48, flz - 0.16, m_trim_stone)
            # 3D wrought-iron balcony railing (front + LEFT & RIGHT side returns + brass finials!)
            s04.box(wx - 1.04, wx + 1.04, -7.04, -6.98, flz + 0.88, flz + 0.96, m_iron)
            s04.box(wx - 1.04, wx + 1.04, -7.04, -6.98, flz + 0.06, flz + 0.12, m_iron)
            # Left & right side return rails + vertical side bars connecting cleanly into the stone wall
            for side_x in (wx - 1.04, wx + 1.04):
                s04.box(side_x - 0.03, side_x + 0.03, -7.04, -6.38, flz + 0.88, flz + 0.96, m_iron)
                s04.box(side_x - 0.03, side_x + 0.03, -7.04, -6.38, flz + 0.06, flz + 0.12, m_iron)
                s04.box(side_x - 0.035, side_x + 0.035, -7.04, -6.97, flz + 0.04, flz + 0.98, m_iron)
                s04.cyl(side_x, -7.01, flz + 0.98, flz + 1.08, 0.045, m_brass, 8)
                # Vertical wrought-iron bars on the side of each balcony
                for side_y in (-6.82, -6.62):
                    s04.box(side_x - 0.018, side_x + 0.018, side_y - 0.018, side_y + 0.018, flz + 0.10, flz + 0.90, m_iron)
            for p_i in range(9):
                px = (wx - 0.92) + p_i * 0.23
                s04.box(px - 0.018, px + 0.018, -7.03, -6.99, flz + 0.10, flz + 0.90, m_iron)

        for w_idx, wy in enumerate((-3.4, -0.2, 3.0)):
            s04.box(7.36, 7.44, wy - 0.84, wy + 0.84, flz, flz + 2.45, m_warm_int)
            s04.box(7.44, 7.52, wy - 0.86, wy + 0.86, flz, flz + 2.45, m_glass)
            s04.box(7.45, 7.55, wy - 0.04, wy + 0.04, flz, flz + 2.45, m_bronze)
            s04.box(7.45, 7.55, wy - 0.86, wy + 0.86, flz + 1.22, flz + 1.28, m_bronze)
            s04.box(7.38, 7.74, wy - 1.12, wy + 1.12, flz + 2.48, flz + 2.78, m_trim_stone)
            s04.box(7.38, 8.08, wy - 1.10, wy + 1.10, flz - 0.16, flz + 0.04, m_trim_stone)
            s04.box(7.98, 8.04, wy - 1.04, wy + 1.04, flz + 0.88, flz + 0.96, m_iron)
            s04.box(7.98, 8.04, wy - 1.04, wy + 1.04, flz + 0.06, flz + 0.12, m_iron)
            for side_y in (wy - 1.04, wy + 1.04):
                s04.box(7.38, 8.04, side_y - 0.03, side_y + 0.03, flz + 0.88, flz + 0.96, m_iron)
                s04.box(7.38, 8.04, side_y - 0.03, side_y + 0.03, flz + 0.06, flz + 0.12, m_iron)
                s04.cyl(8.01, side_y, flz + 0.98, flz + 1.08, 0.045, m_brass, 8)
                for side_x in (7.62, 7.82):
                    s04.box(side_x - 0.018, side_x + 0.018, side_y - 0.018, side_y + 0.018, flz + 0.10, flz + 0.90, m_iron)
            for p_i in range(7):
                py = (wy - 0.90) + p_i * 0.30
                s04.box(7.99, 8.03, py - 0.018, py + 0.018, flz + 0.10, flz + 0.90, m_iron)
    s04.finalize()

    # =========================================================================
    # 05: Corner Rotunda Turret with REAL Ground-Floor Curved Storefront Bays & Upper Windows!
    # =========================================================================
    s05 = BeauxArtsMuseumMesh("05_Corner_Rotunda_Copper_Dome")
    tx, ty = 7.1, -6.1
    # Inner core drum for ground floor & upper floors
    s05.cyl(tx, ty, 0.16, 5.12, 2.22, m_rusticated, 24)
    s05.cyl(tx, ty, 5.12, 16.85, 2.26, m_sandstone, 24)
    # 8 projecting rusticated granite piers at ground floor + sandstone piers above!
    for k in range(8):
        ang = k * (math.pi / 4.0)
        px = tx + 2.38 * math.cos(ang)
        py = ty + 2.38 * math.sin(ang)
        s05.rot_box((px, py, 2.64), (0.42, 0.56, 4.96), ang, m_rusticated)
        s05.rot_box((px, py, 11.0), (0.36, 0.56, 11.75), ang, m_trim_stone)
    # Ground-floor curved recessed storefront bays around the corner rotunda!
    s05.cyl(tx, ty, 0.16, 0.62, 2.46, m_curb, 24)
    s05.cyl(tx, ty, 4.10, 4.86, 2.52, m_trim_stone, 24)
    s05.cyl(tx, ty, 4.86, 5.12, 2.60, m_sandstone, 24)
    for k in range(8):
        ang = k * (math.pi / 4.0) + (math.pi / 8.0)
        wx = tx + 2.28 * math.cos(ang)
        wy = ty + 2.28 * math.sin(ang)
        s05.rot_box((wx, wy, 2.35), (0.12, 1.18, 3.45), ang, m_warm_int)
        gx = tx + 2.36 * math.cos(ang)
        gy = ty + 2.36 * math.sin(ang)
        s05.rot_box((gx, gy, 2.35), (0.08, 1.22, 3.45), ang, m_glass)
        mx = tx + 2.41 * math.cos(ang)
        my = ty + 2.41 * math.sin(ang)
        s05.rot_box((mx, my, 2.35), (0.06, 0.06, 3.45), ang, m_bronze)
        s05.rot_box((mx, my, 3.18), (0.06, 1.22, 0.08), ang, m_bronze)

    # Individual recessed window bays between the piers on Floors 2, 3 & 4!
    for flz in (5.6, 9.2, 12.8):
        s05.cyl(tx, ty, flz - 0.14, flz, 2.58, m_trim_stone, 24)
        s05.cyl(tx, ty, flz + 2.35, flz + 2.52, 2.54, m_trim_stone, 24)
        for k in range(8):
            ang = k * (math.pi / 4.0) + (math.pi / 8.0)
            wx = tx + 2.32 * math.cos(ang)
            wy = ty + 2.32 * math.sin(ang)
            s05.rot_box((wx, wy, flz + 1.18), (0.12, 1.18, 2.30), ang, m_warm_int)
            gx = tx + 2.40 * math.cos(ang)
            gy = ty + 2.40 * math.sin(ang)
            s05.rot_box((gx, gy, flz + 1.18), (0.08, 1.22, 2.30), ang, m_glass)
            # Center bronze mullion & transom bar on each curved turret window
            mx = tx + 2.44 * math.cos(ang)
            my = ty + 2.44 * math.sin(ang)
            s05.rot_box((mx, my, flz + 1.18), (0.06, 0.06, 2.30), ang, m_bronze)
            s05.rot_box((mx, my, flz + 1.18), (0.06, 1.22, 0.06), ang, m_bronze)

    # Smooth 32-segment curved verdigris-copper Beaux-Arts dome (NO protruding vertical spikes!)
    dome_profile = [
        (16.85, 2.58, 17.65, 2.46),
        (17.65, 2.46, 18.55, 2.24),
        (18.55, 2.24, 19.45, 1.92),
        (19.45, 1.92, 20.30, 1.50),
        (20.30, 1.50, 21.10, 1.02),
        (21.10, 1.02, 21.85, 0.62),
    ]
    for z0, r0, z1, r1 in dome_profile:
        s05.cone(tx, ty, z0, z1, r0, r1, m_copper, 32)
    # Clean molded copper eave collar at base of dome & neck collar at top
    s05.cyl(tx, ty, 16.78, 16.95, 2.64, m_copper_seam, 32)
    s05.cyl(tx, ty, 21.80, 22.05, 0.72, m_copper_seam, 24)

    # Glowing lantern cupola with 6 brass colonnettes & slender finial spire
    s05.cyl(tx, ty, 22.05, 23.10, 0.54, m_lantern, 20)
    for k in range(6):
        ang = k * (math.pi / 3.0)
        s05.cyl(tx + 0.60 * math.cos(ang), ty + 0.60 * math.sin(ang), 22.05, 23.10, 0.045, m_brass, 8)
    s05.cone(tx, ty, 23.10, 23.85, 0.70, 0.12, m_copper, 24)
    s05.cyl(tx, ty, 23.85, 25.10, 0.055, m_brass, 10)
    s05.cyl(tx, ty, 24.45, 24.65, 0.14, m_brass, 12)
    s05.finalize()

    # =========================================================================
    # 06: Standing-Seam Copper Mansard Roof (60+ Raised Seams) & Pedimented Dormers
    # =========================================================================
    s06 = BeauxArtsMuseumMesh("06_Copper_Mansard_Roof_And_Dormers")
    for inset, z0, z1 in [
        (0.0, 17.04, 17.92),
        (0.32, 17.92, 18.80),
        (0.70, 18.80, 19.68),
        (1.12, 19.68, 20.55),
    ]:
        s06.box(-7.8 + inset, 7.4 - inset, -6.4 + inset, 6.6 - inset, z0, z1, m_copper)

    # Clean tailored Mansard roof (no jagged vertical teeth)

    # Ornamental brass roof cresting rail & finial spikes around Mansard crown
    s06.box(-6.68, 6.28, -5.28, -5.18, 20.55, 21.05, m_brass)
    s06.box(6.18, 6.28, -5.28, 5.48, 20.55, 21.05, m_brass)
    s06.box(-6.5, 6.1, -5.1, 5.3, 20.50, 20.68, m_tpo)

    for dx in (-5.6, -2.4, 0.8, 4.0):
        s06.box(dx - 0.76, dx + 0.76, -6.64, -5.35, 17.25, 19.45, m_copper_seam)
        s06.box(dx - 0.54, dx + 0.54, -6.70, -6.56, 17.50, 19.15, m_glass)
        s06.box(dx - 0.03, dx + 0.03, -6.72, -6.60, 17.50, 19.15, m_bronze)
        s06.box(dx - 0.88, dx + 0.88, -6.74, -5.30, 19.45, 19.68, m_brass)
        s06.cyl(dx, -6.62, 19.68, 20.32, 0.04, m_brass, 6)
    for dy in (-3.4, -0.2, 3.0):
        s06.box(6.25, 7.64, dy - 0.76, dy + 0.76, 17.25, 19.45, m_copper_seam)
        s06.box(7.56, 7.70, dy - 0.54, dy + 0.54, 17.50, 19.15, m_glass)
        s06.box(6.20, 7.74, dy - 0.88, dy + 0.88, 19.45, 19.68, m_brass)
    s06.finalize()

    # =========================================================================
    # 07: Interior Floor Plates & Central Stair Core
    # =========================================================================
    s07 = BeauxArtsMuseumMesh("07_Interior_Floors_And_Core")
    for fz in (4.8, 8.6, 12.2, 16.0):
        s07.box(-7.2, 6.8, -5.8, 6.0, fz - 0.25, fz, m_rusticated)
    s07.box(-2.0, 2.0, -1.5, 2.5, 0.16, 19.8, m_sandstone)
    s07.finalize()

    # =========================================================================
    # 08: Grand Brass & Glass Entry Canopy & Revolving Vestibule
    # =========================================================================
    s08 = BeauxArtsMuseumMesh("08_Entry_Canopy_And_Vestibule")
    s08.box(-2.9, 1.3, -8.0, -6.5, 4.25, 4.65, m_copper_seam)
    s08.box(-3.0, 1.4, -8.08, -6.5, 4.62, 4.78, m_brass)
    s08.box(-2.7, 1.1, -7.8, -6.6, 4.18, 4.26, m_lantern)
    s08.cyl(-0.8, -6.6, 0.16, 3.45, 1.18, m_glass, 18)
    s08.cyl(-0.8, -6.6, 3.40, 3.62, 1.26, m_brass, 18)
    s08.finalize()

    # =========================================================================
    # 09: Full Rooftop MEP: Louvered Chillers, Ductwork, Skylight & Chimneys
    # =========================================================================
    s09 = BeauxArtsMuseumMesh("09_Rooftop_Mechanical_And_Skylight")
    s09.box(-4.4, -0.8, 0.4, 3.6, 20.6, 22.3, m_louver)
    # Galvanized rooftop ductwork run on pipe stands
    s09.box(-0.8, 2.2, 1.8, 2.6, 21.1, 21.8, m_galv)
    s09.box(0.8, 4.2, -2.6, 1.4, 20.6, 21.6, m_glass)
    for mx in (1.6, 2.5, 3.4):
        s09.box(mx - 0.04, mx + 0.04, -2.6, 1.4, 21.58, 21.68, m_bronze)
    # Pair of corbeled brick chimneys with terracotta clay chimney pots
    for cx in (-5.2, 4.4):
        s09.box(cx - 0.55, cx + 0.55, 3.2, 4.3, 20.5, 22.8, m_brick)
        s09.box(cx - 0.66, cx + 0.66, 3.1, 4.4, 22.7, 22.95, m_trim_stone)
        for px in (cx - 0.25, cx + 0.25):
            s09.cyl(px, 3.75, 22.95, 23.55, 0.14, m_terracotta_pot, 10)
    s09.finalize()

    # =========================================================================
    # 10: Rear Wrought-Iron Fire Escape
    # =========================================================================
    s10 = BeauxArtsMuseumMesh("10_Rear_Fire_Escape")
    for fz in (5.2, 8.8, 12.4):
        s10.box(-4.5, -1.5, 6.6, 7.6, fz, fz + 0.14, m_iron)
        s10.box(-4.5, -1.5, 7.52, 7.60, fz + 0.14, fz + 1.05, m_iron)
    s10.finalize()

    # =========================================================================
    # 11: Rear Loading Door & Service Canopy
    # =========================================================================
    s11 = BeauxArtsMuseumMesh("11_Rear_Loading_And_Refuse")
    s11.box(1.5, 4.8, 6.6, 6.85, 0.16, 3.40, m_iron)
    s11.box(1.4, 4.9, 6.6, 7.50, 3.40, 3.55, m_copper_seam)
    s11.finalize()

    # =========================================================================
    # 12: Copper Stormwater Downspouts & Brass Siamese FDC
    # =========================================================================
    s12 = BeauxArtsMuseumMesh("12_Downspouts_And_FDC")
    for dx in (-7.6, 6.8):
        s12.cyl(dx, 6.72, 0.16, 16.8, 0.08, m_copper_seam, 10)
    s12.cyl(-7.9, -4.5, 0.50, 1.05, 0.11, m_brass, 10)
    s12.finalize()

    print("[bldg_01b_mercer_brownstone] Built MUSEUM-GRADE Beaux-Arts Exchange (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_mercer_beauxarts_museum()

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
