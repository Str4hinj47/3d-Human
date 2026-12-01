#!/usr/bin/env python3
"""Building 05 — Foundry Works No. 4 (512 Foundry Row).

Adaptive-Reuse Heavy-Timber & Cast-Iron Industrial Loft, Taproom & Logistics Warehouse:
- 4 high-bay stories (4.10 m floor-to-floor), Z = [0.000, 24.200] m, 26.0 m x 18.0 m lot
- Soot-weathered dark red brick walls, stepped brick corbeling, cast-iron pilasters &
  seismic star tie-rod anchor plates
- Multi-pane black steel factory sash windows (4x5 divided lites) with projecting stone
  sills, segmental lintels & pivoted hopper vents
- Ground-floor adaptive-reuse Foundry Taproom portal with riveted steel & corrugated
  canopy on diagonal tie-rods + copper fermentation tanks visible inside
- Raised 1.20 m concrete truck loading dock (+X/+Y) with rubber bumpers, 2 corrugated
  coiling overhead doors, safety bollards, exterior steel stair & stencil sign
- Cantilevered riveted Pratt-truss monorail hoist beam at the 4th-floor loading hatch
- Iconic rooftop cedar-stave water tank with steel tension hoops & conical cap on a
  cross-braced riveted steel dunnage tower
- Tall iron-banded brick boiler chimney stack + galvanized cyclone dust separator
- Exterior steel fire escape, galvanized downspouts, brass Siamese FDC & utility yard

Coordinate & Export Standard:
- Primary Street Frontage (Taproom & Hoist): -Y (Azimuth = 0 deg)
- Cross Street & Raised Truck Loading Dock: +X (Azimuth = +90 deg)
- Rear Alley & Fire Escape / Utilities: +Y (Azimuth = 180 deg)
- West Lot Line: -X (Azimuth = -90 deg)
- Vertical Axis: +Z Up, Street Roadway Datum at Z = 0.000 m
"""

from __future__ import annotations

import argparse
import math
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


class FoundryMesh(SubsystemMesh):
    """Convenience wrapper matching our clean BMesh industrial workflow."""

    def box(self, p0: tuple[float, float, float], p1: tuple[float, float, float], mat: bpy.types.Material, uv_scale: float = 1.6):
        return self.add_box(p0, p1, mat, uv_scale=uv_scale)

    def cylinder(self, p0: tuple[float, float, float], p1: tuple[float, float, float], radius: float, mat: bpy.types.Material, segments: int = 12):
        return self.add_cylinder(p0, p1, radius, mat=mat, segments=segments)

    def cone(self, center: tuple[float, float, float], radius_bottom: float, radius_top: float, height: float, mat: bpy.types.Material, segments: int = 16):
        m_idx = self.mat_slot(mat)
        tmp = bmesh.new()
        bmesh.ops.create_cone(
            tmp,
            cap_ends=True,
            cap_tris=False,
            segments=segments,
            radius1=radius_bottom,
            radius2=radius_top,
            depth=height,
        )
        bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)), verts=tmp.verts[:])
        vmap = {v: self.bm.verts.new(v.co) for v in tmp.verts}
        faces = []
        for tf in tmp.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in tf.verts])
                nf.material_index = m_idx
                faces.append(nf)
            except ValueError:
                pass
        tmp.free()
        self._assign_triplanar_uv(faces, 1.4)

    def quad_uv(self, p0, p1, p2, p3, mat: bpy.types.Material):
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


def build_materials(tex_dir: Path) -> tuple[ArchMaterialLibrary, dict[str, bpy.types.Material]]:
    lib = ArchMaterialLibrary(tex_dir)
    m: dict[str, bpy.types.Material] = {}

    m["brick"] = lib.textured_pbr(
        "Mat_Foundry_Soot_Brick",
        "foundry_brick_albedo.png",
        "foundry_brick_normal.png",
        "foundry_brick_rough.png",
        normal_strength=1.20,
    )
    m["corrugated"] = lib.textured_pbr(
        "Mat_Corrugated_Galv_Steel",
        "corrugated_steel_albedo.png",
        "corrugated_steel_normal.png",
        "corrugated_steel_rough.png",
        metallic=0.82,
        normal_strength=1.25,
    )
    m["cedar_stave"] = lib.textured_pbr(
        "Mat_WaterTower_Cedar_Staves",
        "cedar_stave_albedo.png",
        "cedar_stave_normal.png",
        "cedar_stave_rough.png",
        normal_strength=1.10,
    )
    m["granite"] = lib.textured_pbr(
        "Mat_Foundry_Granite_Plinth",
        "granite_plinth_albedo.png",
        "granite_plinth_normal.png",
        "granite_plinth_roughness.png",
        normal_strength=1.05,
    )
    m["sidewalk"] = lib.textured_pbr(
        "Mat_Concrete_Sidewalk",
        "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png",
        "concrete_sidewalk_roughness.png",
        normal_strength=0.85,
    )
    m["roof_mem"] = lib.textured_pbr(
        "Mat_BuiltUp_Roof_Membrane",
        "tpo_coolroof_albedo.png",
        "tpo_coolroof_normal.png",
        "tpo_coolroof_rough.png",
        normal_strength=0.90,
        tint=(0.42, 0.42, 0.44, 1.0),
    )

    m["sign_foundry"] = lib.textured_pbr("Mat_Sign_Foundry_Ghost", "sign_foundry_painted.png", roughness_val=0.72)
    m["sign_dock"] = lib.textured_pbr("Mat_Sign_Loading_Dock", "sign_loading_dock.png", roughness_val=0.40)
    m["sign_fdc"] = lib.textured_pbr("Mat_Sign_FDC", "sign_fdc_plate.png", roughness_val=0.35)

    m["asphalt"] = lib.solid_pbr("Mat_Asphalt_Road", (0.10, 0.105, 0.115), roughness=0.88)
    m["granite_curb"] = lib.solid_pbr("Mat_Granite_Curb", (0.44, 0.43, 0.41), roughness=0.68)
    m["cast_iron"] = lib.solid_pbr("Mat_Black_Cast_Iron", (0.11, 0.12, 0.13), metallic=0.86, roughness=0.44)
    m["steel_rust"] = lib.solid_pbr("Mat_Weathered_Structural_Steel", (0.24, 0.17, 0.13), metallic=0.78, roughness=0.52)
    m["galv_steel"] = lib.solid_pbr("Mat_Galvanized_Duct_Steel", (0.56, 0.58, 0.60), metallic=0.84, roughness=0.38)
    m["limestone_sill"] = lib.solid_pbr("Mat_Weathered_Limestone_Sill", (0.62, 0.59, 0.52), roughness=0.76)
    m["terracotta_coping"] = lib.solid_pbr("Mat_Terracotta_Parapet_Coping", (0.48, 0.24, 0.16), roughness=0.68)
    m["heavy_timber"] = lib.solid_pbr("Mat_Heavy_Timber_Beam", (0.36, 0.23, 0.12), roughness=0.58)
    m["copper_tank"] = lib.solid_pbr("Mat_Brewpub_Copper_Tank", (0.76, 0.42, 0.22), metallic=0.92, roughness=0.22)
    m["brass"] = lib.solid_pbr("Mat_Polished_Brass", (0.78, 0.60, 0.24), metallic=0.92, roughness=0.24)
    m["concrete_dock"] = lib.solid_pbr("Mat_Concrete_Loading_Dock", (0.46, 0.45, 0.43), roughness=0.84)
    m["rubber_black"] = lib.solid_pbr("Mat_Rubber_Dock_Bumper", (0.06, 0.06, 0.07), roughness=0.80)
    m["safety_yellow"] = lib.solid_pbr("Mat_Safety_Yellow", (0.88, 0.66, 0.05), roughness=0.38)
    m["red_alarm"] = lib.solid_pbr("Mat_Fire_Alarm_Red", (0.74, 0.08, 0.08), metallic=0.25, roughness=0.30)
    m["dumpster_green"] = lib.solid_pbr("Mat_Industrial_Dumpster", (0.14, 0.26, 0.18), metallic=0.45, roughness=0.52)

    m["glass_factory"] = lib.make_arch_glass("Mat_Factory_Sash_Glass", tint=(0.76, 0.84, 0.86), roughness=0.06, alpha=0.28)
    m["light_edison"] = lib.solid_pbr("Mat_Warm_Edison_Glow", (1.0, 0.78, 0.42), roughness=0.2, emission_color=(1.0, 0.78, 0.42), emission_strength=7.5)

    return lib, m


# ---------------------------------------------------------------------------
# Subsystem 01: Streetscape, Granite Curbs, Bollards & Taproom Patio
# ---------------------------------------------------------------------------
def build_01_streetscape(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("01_Cobblestone_Apron_And_Streetscape")
    s.box((-13.0, -9.0, 0.00), (13.0, 9.0, 0.02), m["asphalt"])
    s.box((-12.4, -8.4, 0.02), (12.4, 8.4, 0.16), m["sidewalk"])

    # Segmented granite curbs along -Y and +X
    for i in range(20):
        x0 = -12.4 + i * 1.24
        s.box((x0, -8.56, 0.0), (x0 + 1.22, -8.40, 0.165), m["granite_curb"])
    for j in range(13):
        y0 = -8.4 + j * 1.29
        s.box((12.40, y0, 0.0), (12.56, y0 + 1.27, 0.165), m["granite_curb"])
    s.box((-12.56, -8.4, 0.0), (-12.40, 8.4, 0.165), m["granite_curb"])
    s.box((-12.4, 8.40, 0.0), (12.4, 8.56, 0.165), m["granite_curb"])

    # ADA Corner tactile pad
    s.box((11.1, -8.35, 0.155), (12.2, -7.75, 0.172), m["safety_yellow"])

    # Industrial cast-iron streetlamps
    for lx, ly in [(-11.2, -8.0), (0.0, -8.0), (11.2, -8.0)]:
        s.cylinder((lx, ly, 0.16), (lx, ly, 4.20), 0.075, m["cast_iron"], segments=10)
        s.cylinder((lx, ly, 4.20), (lx, ly, 4.55), 0.16, m["light_edison"], segments=10)
        s.cone((lx, ly, 4.68), 0.28, 0.05, 0.22, m["cast_iron"], segments=12)

    # Taproom Outdoor Industrial Tables (-Y west front)
    for tx in (-8.4, -5.6):
        ty = -7.2
        s.cylinder((tx, ty, 0.16), (tx, ty, 0.88), 0.06, m["cast_iron"], segments=8)
        s.box((tx - 0.55, ty - 0.55, 0.88), (tx + 0.55, ty + 0.55, 0.94), m["heavy_timber"])
        for sx in (tx - 0.72, tx + 0.72):
            s.cylinder((sx, ty, 0.16), (sx, ty, 0.58), 0.04, m["cast_iron"], segments=8)
            s.cylinder((sx, ty, 0.58), (sx, ty, 0.63), 0.20, m["heavy_timber"], segments=10)

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 02: Rusticated Granite Plinth & Cast-Iron Structural Pilasters
# ---------------------------------------------------------------------------
def build_02_plinth_and_pilasters(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("02_Granite_Plinth_And_CastIron_Pilasters")

    # Main warehouse footprint: X in [-10.8, +9.2], Y in [-5.8, +6.6] (20.0 m x 12.4 m)
    # Granite foundation plinth (Z = 0.16 -> 1.32 m)
    s.box((-10.85, -5.85, 0.16), (9.25, 6.65, 1.32), m["granite"])

    # Projecting Black Cast-Iron Structural Pilasters along Front (-Y) and Rear (+Y)
    pilaster_xs = [-10.8, -6.8, -2.8, 1.2, 5.2, 9.2]
    for px in pilaster_xs:
        s.box((px - 0.28, -6.02, 1.32), (px + 0.28, -5.78, 17.60), m["cast_iron"])
        s.box((px - 0.26, 6.58, 1.32), (px + 0.26, 6.80, 17.60), m["cast_iron"])
        # Cast-iron capital & base plinth blocks
        s.box((px - 0.34, -6.08, 1.32), (px + 0.34, -5.76, 1.72), m["cast_iron"])
        s.box((px - 0.34, -6.08, 17.25), (px + 0.34, -5.76, 17.62), m["cast_iron"])

    # Side Cast-Iron Pilasters along -X and +X
    for py in (-1.8, 2.4):
        s.box((-11.00, py - 0.26, 1.32), (-10.76, py + 0.26, 17.60), m["cast_iron"])
        s.box((9.16, py - 0.26, 1.32), (9.40, py + 0.26, 17.60), m["cast_iron"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 03: Soot-Weathered Brick Walls, Corbel Cornice & Star Tie-Rods
# ---------------------------------------------------------------------------
def build_03_brick_walls_and_corbels(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("03_Soot_Brick_Walls_And_Corbel_Cornice")

    # 4-story brick shell walls (0.40 m thick, Z = 1.32 -> 17.60 m)
    # Front (-Y) wall at Y = -5.80..-5.40
    s.box((-10.80, -5.80, 1.32), (9.20, -5.40, 17.60), m["brick"])
    # Rear (+Y) wall at Y = 6.20..6.60
    s.box((-10.80, 6.20, 1.32), (9.20, 6.60, 17.60), m["brick"])
    # West (-X) wall at X = -10.80..-10.40 (between front and rear walls, no overlap)
    s.box((-10.80, -5.40, 1.32), (-10.40, 6.20, 17.60), m["brick"])
    # East (+X) wall at X = 8.80..9.20
    s.box((8.80, -5.40, 1.32), (9.20, 6.20, 17.60), m["brick"])

    # Stepped Corbeled Brick Cornice Band (Z = 17.10 -> 17.80 m)
    s.box((-11.02, -6.02, 17.15), (9.42, 6.82, 17.46), m["brick"])
    s.box((-11.18, -6.18, 17.46), (9.58, 6.98, 17.80), m["brick"])

    # Cast-Iron Seismic Star Tie-Rod Anchor Plates at every floor slab line
    for fz in (5.35, 9.45, 13.55):
        for sx in (-8.8, -4.8, -0.8, 3.2, 7.2):
            s.box((sx - 0.16, -5.88, fz - 0.16), (sx + 0.16, -5.78, fz + 0.16), m["cast_iron"])
            s.box((sx - 0.16, 6.58, fz - 0.16), (sx + 0.16, 6.68, fz + 0.16), m["cast_iron"])

    # Vintage Painted Brick Ghost Sign on Front Upper Frieze (1024x224 -> 4.57:1)
    s.quad_uv(
        (-3.55, -5.82, 15.85),
        (1.95, -5.82, 15.85),
        (1.95, -5.82, 17.05),
        (-3.55, -5.82, 17.05),
        m["sign_foundry"],
    )

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 04: Multi-Pane Steel Factory Sash Windows & Limestone Sills
# ---------------------------------------------------------------------------
def build_04_factory_sash_windows(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("04_Factory_Sash_Windows_And_Arches")

    def add_front_window(wx: float, wz: float, w_width: float = 2.60, w_height: float = 2.75) -> None:
        # Projecting weathered limestone sill
        s.box((wx - w_width * 0.54, -5.96, wz - 0.14), (wx + w_width * 0.54, -5.72, wz), m["limestone_sill"])
        # Segmental brick/steel lintel header
        s.box((wx - w_width * 0.53, -5.92, wz + w_height), (wx + w_width * 0.53, -5.74, wz + w_height + 0.22), m["cast_iron"])
        # Black steel outer frame & recessed glazing
        s.box((wx - w_width * 0.5, -5.88, wz), (wx + w_width * 0.5, -5.78, wz + w_height), m["cast_iron"])
        s.box((wx - w_width * 0.46, -5.85, wz + 0.06), (wx + w_width * 0.46, -5.80, wz + w_height - 0.06), m["glass_factory"])
        # 4x4 divided-lite steel muntins
        for i in range(1, 4):
            mx = wx - w_width * 0.5 + i * (w_width / 4.0)
            s.box((mx - 0.025, -5.89, wz), (mx + 0.025, -5.79, wz + w_height), m["cast_iron"])
        for j in range(1, 4):
            mz = wz + j * (w_height / 4.0)
            s.box((wx - w_width * 0.5, -5.89, mz - 0.025), (wx + w_width * 0.5, -5.79, mz + 0.025), m["cast_iron"])

    # 5 Front Bays x 4 Stories (skip ground-floor bay 0 for Taproom portal and 4th-floor bay 4 for Hoist Hatch)
    bay_xs = [-8.8, -4.8, -0.8, 3.2, 7.2]
    floor_zs = [1.85, 5.95, 10.05, 13.95]
    for fi, fz in enumerate(floor_zs):
        for bi, bx in enumerate(bay_xs):
            if fi == 0 and bi in (0, 1):
                continue  # Taproom storefront
            if fi == 3 and bi == 4:
                continue  # 4th-floor hoist hatch
            add_front_window(bx, fz, w_width=2.65, w_height=2.55 if fi == 3 else 2.80)

    # West (-X) & Rear (+Y) factory windows
    for fz in floor_zs:
        for wy in (-3.6, 0.4, 4.4):
            s.box((-10.96, wy - 1.25, fz - 0.14), (-10.74, wy + 1.25, fz), m["limestone_sill"])
            s.box((-10.88, wy - 1.15, fz), (-10.78, wy + 1.15, fz + 2.65), m["cast_iron"])
            s.box((-10.85, wy - 1.05, fz + 0.08), (-10.80, wy + 1.05, fz + 2.55), m["glass_factory"])
        for wx in (-8.8, -4.8, -0.8, 3.2):
            s.box((wx - 1.25, 6.54, fz - 0.14), (wx + 1.25, 6.76, fz), m["limestone_sill"])
            s.box((wx - 1.15, 6.58, fz), (wx + 1.15, 6.68, fz + 2.65), m["cast_iron"])
            s.box((wx - 1.05, 6.60, fz + 0.08), (wx + 1.05, 6.66, fz + 2.55), m["glass_factory"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 05: Ground-Floor Foundry Taproom Portal & Riveted Steel Canopy
# ---------------------------------------------------------------------------
def build_05_taproom_entry(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("05_Brewpub_Entry_And_Steel_Canopy")

    # Steel-framed industrial glazed storefront spanning bays 0 & 1 (X in [-10.2, -3.2], Z = 0.16 -> 4.65)
    s.box((-10.20, -5.90, 0.16), (-3.20, -5.76, 4.65), m["cast_iron"])
    s.box((-9.95, -5.88, 1.05), (-3.45, -5.78, 4.45), m["glass_factory"])
    # Double industrial entry doors
    s.box((-7.60, -5.94, 0.16), (-5.80, -5.76, 2.90), m["cast_iron"])
    s.box((-7.40, -5.92, 0.45), (-6.00, -5.78, 2.72), m["glass_factory"])
    s.cylinder((-6.85, -5.98, 1.10), (-6.85, -5.98, 1.75), 0.025, m["brass"], segments=8)
    s.cylinder((-6.55, -5.98, 1.10), (-6.55, -5.98, 1.75), 0.025, m["brass"], segments=8)

    # Cantilevered Riveted Steel & Corrugated Canopy (Y = -7.30 -> -5.80, Z = 4.45 -> 4.72)
    s.box((-10.35, -7.30, 4.45), (-3.05, -5.80, 4.68), m["cast_iron"])
    s.box((-10.20, -7.22, 4.66), (-3.20, -5.84, 4.76), m["corrugated"])
    # Diagonal steel tension tie-rods anchoring canopy to brick piers
    for tx in (-9.80, -6.70, -3.60):
        s.cylinder((tx, -7.10, 4.68), (tx, -5.80, 6.20), 0.026, m["cast_iron"], segments=8)
    # Warm industrial gooseneck barn lamps under canopy
    for lx in (-8.80, -6.70, -4.60):
        s.cone((lx, -6.45, 4.35), 0.22, 0.06, 0.16, m["cast_iron"], segments=10)
        s.cylinder((lx, -6.45, 4.22), (lx, -6.45, 4.32), 0.07, m["light_edison"], segments=8)

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 06: Raised 1.20 m Truck Loading Dock & Corrugated Roll-Up Doors (+X)
# ---------------------------------------------------------------------------
def build_06_loading_dock(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("06_Raised_Loading_Dock_And_RollUp_Doors")

    # Raised 1.20 m Concrete Truck Loading Dock Platform along East (+X = 9.20 -> 11.40, Y = -4.60 -> +5.80)
    s.box((9.20, -4.60, 0.16), (11.40, 5.80, 1.36), m["concrete_dock"])
    # Steel dock edge angle
    s.box((11.34, -4.62, 1.28), (11.44, 5.82, 1.38), m["cast_iron"])

    # 2 Corrugated Galvanized Coiling Overhead Bay Doors on +X wall (Y = -2.2 and Y = +2.8)
    for idx, dy in enumerate((-2.20, 2.80)):
        # Steel portal surround
        s.box((9.12, dy - 1.95, 1.36), (9.32, dy + 1.95, 5.25), m["cast_iron"])
        # Corrugated coiling door (Bay 1 closed, Bay 2 partially raised showing interior freight bay)
        z_bot = 1.38 if idx == 0 else 3.25
        s.box((9.16, dy - 1.80, z_bot), (9.28, dy + 1.80, 5.10), m["corrugated"])
        # Rubber dock bumpers flanking each bay
        for by in (dy - 1.60, dy + 1.60):
            s.box((11.38, by - 0.16, 0.92), (11.54, by + 0.16, 1.34), m["rubber_black"])

    # Safety-Yellow Concrete-Filled Steel Protection Bollards
    for by in (-4.80, 0.30, 5.95):
        s.cylinder((11.65, by, 0.16), (11.65, by, 1.25), 0.10, m["safety_yellow"], segments=10)

    # Exterior Steel Access Stair climbing to Dock at Y = -4.60..-6.00
    for i in range(6):
        s.box((9.50, -5.80 + i * 0.22, 0.16 + i * 0.20), (10.80, -5.58 + i * 0.22, 0.24 + i * 0.20), m["cast_iron"])
    s.cylinder((10.75, -5.80, 1.05), (10.75, -4.60, 2.25), 0.028, m["safety_yellow"], segments=8)

    # High-Visibility "LOADING DOCK BAYS 1-2" Stencil Sign above Bay 1-2 (768x160 -> 4.8:1)
    s.quad_uv(
        (9.34, -2.10, 5.45),
        (9.34, 2.70, 5.45),
        (9.34, 2.70, 6.45),
        (9.34, -2.10, 6.45),
        m["sign_dock"],
    )

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 07: Cantilevered Riveted Pratt-Truss Monorail Hoist Beam
# ---------------------------------------------------------------------------
def build_07_pratt_hoist_beam(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("07_Cantilevered_Pratt_Hoist_Beam")

    # 4th-Floor Double Timber Freight Loading Hatch at X = +7.2, Y = -5.80, Z = 13.60 -> 16.50
    hx = 7.20
    s.box((hx - 1.35, -5.92, 13.60), (hx + 1.35, -5.76, 16.55), m["cast_iron"])
    s.box((hx - 1.22, -5.88, 13.70), (hx - 0.04, -5.78, 16.45), m["heavy_timber"])
    s.box((hx + 0.04, -5.88, 13.70), (hx + 1.22, -5.78, 16.45), m["heavy_timber"])

    # Projecting Steel I-Beam Monorail extending 2.40 m out from -Y facade at Z = 16.85
    s.box((hx - 0.12, -8.20, 16.72), (hx + 0.12, -5.75, 16.98), m["steel_rust"])
    # Diagonal Pratt-truss tension struts & pulley block
    s.cylinder((hx, -7.90, 16.95), (hx, -5.80, 17.75), 0.045, m["cast_iron"], segments=8)
    s.cylinder((hx, -7.85, 16.72), (hx, -7.85, 14.90), 0.025, m["cast_iron"], segments=8)
    s.box((hx - 0.18, -8.02, 14.70), (hx + 0.18, -7.68, 15.05), m["safety_yellow"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 08: Heavy-Timber Post-and-Beam Interior & Copper Brewpub Tanks
# ---------------------------------------------------------------------------
def build_08_heavy_timber_interior(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("08_Heavy_Timber_Interior_And_Lofts")

    # 4 Heavy-Timber Loft Floor Slabs
    for fz in (0.18, 5.20, 9.30, 13.40):
        s.box((-10.35, -5.35, fz), (8.75, 6.15, fz + 0.24), m["heavy_timber"])

    # Interior Heavy-Timber Columns visible through factory windows
    for cx in (-6.8, -2.8, 1.2, 5.2):
        for cy in (-2.0, 2.2):
            s.box((cx - 0.20, cy - 0.20, 0.42), (cx + 0.20, cy + 0.20, 17.40), m["heavy_timber"])

    # Ground-Floor Copper Brewpub Fermentation Tanks visible behind Taproom glass
    for tx in (-8.8, -7.4, -4.6):
        s.cylinder((tx, -3.4, 0.42), (tx, -3.4, 3.65), 0.52, m["copper_tank"], segments=16)
        s.cone((tx, -3.4, 3.95), 0.52, 0.08, 0.60, m["copper_tank"], segments=16)

    # Warm Edison Ceiling Luminaires on all 4 stories
    for fz in (4.85, 8.95, 13.05, 17.05):
        for lx in (-7.2, -1.2, 4.8):
            s.box((lx - 0.65, -2.6, fz), (lx + 0.65, -1.8, fz + 0.12), m["light_edison"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 09: Stepped Brick Parapet, Terracotta Coping & Roof Deck
# ---------------------------------------------------------------------------
def build_09_parapet_and_roof(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("09_Stepped_Parapet_And_Roof_Deck")

    # Recessed Built-Up Membrane Roof Deck (Z = 17.50 -> 17.80 m)
    s.box((-10.40, -5.40, 17.50), (8.80, 6.20, 17.80), m["roof_mem"])

    # Perimeter Brick Parapet Wall (Z = 17.80 -> 18.90 m)
    s.box((-10.80, -5.80, 17.80), (9.20, -5.40, 18.90), m["brick"])
    s.box((-10.80, 6.20, 17.80), (9.20, 6.60, 18.90), m["brick"])
    s.box((-10.80, -5.40, 17.80), (-10.40, 6.20, 18.90), m["brick"])
    s.box((8.80, -5.40, 17.80), (9.20, 6.20, 18.90), m["brick"])

    # Terracotta Coping Tiles crowning the parapet
    s.box((-10.88, -5.88, 18.90), (9.28, -5.32, 19.04), m["terracotta_coping"])
    s.box((-10.88, 6.12, 18.90), (9.28, 6.68, 19.04), m["terracotta_coping"])
    s.box((-10.88, -5.32, 18.90), (-10.32, 6.12, 19.04), m["terracotta_coping"])
    s.box((8.72, -5.32, 18.90), (9.28, 6.12, 19.04), m["terracotta_coping"])

    # Stairwell Roof Access Bulkhead
    s.box((3.20, 1.80, 17.80), (6.40, 5.20, 20.55), m["corrugated"])
    s.box((3.10, 1.70, 20.55), (6.50, 5.30, 20.72), m["cast_iron"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 10: Iconic Rooftop Cedar-Stave Water Tower on Steel Dunnage
# ---------------------------------------------------------------------------
def build_10_rooftop_water_tower(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("10_Rooftop_Cedar_Water_Tower")

    wx, wy = -5.60, 1.20
    # 4 Cross-Braced Riveted Steel Dunnage Legs (Z = 17.80 -> 20.40 m)
    leg_offs = [(-1.35, -1.35), (1.35, -1.35), (1.35, 1.35), (-1.35, 1.35)]
    for ox, oy in leg_offs:
        s.box((wx + ox - 0.12, wy + oy - 0.12, 17.80), (wx + ox + 0.12, wy + oy + 0.12, 20.45), m["steel_rust"])
    # Diagonal X-bracing on steel dunnage tower
    s.cylinder((wx - 1.35, wy - 1.35, 17.95), (wx + 1.35, wy - 1.35, 20.30), 0.04, m["cast_iron"], segments=8)
    s.cylinder((wx + 1.35, wy - 1.35, 17.95), (wx - 1.35, wy - 1.35, 20.30), 0.04, m["cast_iron"], segments=8)
    s.cylinder((wx - 1.35, wy + 1.35, 17.95), (wx + 1.35, wy + 1.35, 20.30), 0.04, m["cast_iron"], segments=8)
    s.cylinder((wx + 1.35, wy + 1.35, 17.95), (wx - 1.35, wy + 1.35, 20.30), 0.04, m["cast_iron"], segments=8)

    # Steel Grill Platform & Insulated Central Riser Pipe
    s.box((wx - 1.85, wy - 1.85, 20.35), (wx + 1.85, wy + 1.85, 20.55), m["steel_rust"])
    s.cylinder((wx, wy, 17.80), (wx, wy, 20.55), 0.24, m["galv_steel"], segments=12)

    # Cedar-Stave Water Tank Drum (Z = 20.55 -> 23.15 m, radius 1.55 m)
    s.cylinder((wx, wy, 20.55), (wx, wy, 23.15), 1.55, m["cedar_stave"], segments=20)
    # 5 Black Steel Tension Hoops wrapping the cedar drum
    for hz in (20.80, 21.30, 21.85, 22.40, 22.90):
        s.cylinder((wx, wy, hz - 0.04), (wx, wy, hz + 0.04), 1.59, m["cast_iron"], segments=20)
    # Conical Standing-Seam Metal Roof Cap & Finial (Z = 23.15 -> 24.10 m)
    s.cone((wx, wy, 23.58), 1.75, 0.05, 0.88, m["cast_iron"], segments=20)
    s.cylinder((wx, wy, 23.95), (wx, wy, 24.30), 0.03, m["brass"], segments=8)

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 11: Iron-Banded Brick Boiler Chimney & Galvanized Cyclone Separator
# ---------------------------------------------------------------------------
def build_11_chimney_and_cyclone(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("11_Brick_Boiler_Chimney_And_Cyclone")

    # Tall Soot-Brick Boiler Chimney Stack at Rear-West Corner (Z = 17.80 -> 24.20 m)
    cx, cy = -8.60, 4.60
    s.box((cx - 0.85, cy - 0.85, 17.80), (cx + 0.85, cy + 0.85, 21.50), m["brick"])
    s.box((cx - 0.72, cy - 0.72, 21.50), (cx + 0.72, cy + 0.72, 24.00), m["brick"])
    s.box((cx - 0.86, cy - 0.86, 24.00), (cx + 0.86, cy + 0.86, 24.20), m["terracotta_coping"])
    # Iron tension bands around chimney
    for bz in (19.2, 20.6, 22.2, 23.4):
        half = 0.88 if bz < 21.5 else 0.76
        s.box((cx - half, cy - half, bz - 0.06), (cx + half, cy + half, bz + 0.06), m["cast_iron"])

    # Galvanized Industrial Cyclone Dust Separator + Spiral Ducting (X = +0.4, Y = +3.6)
    dx, dy = 0.40, 3.60
    s.cylinder((dx, dy, 17.80), (dx, dy, 19.30), 0.42, m["galv_steel"], segments=12)
    s.cone((dx, dy, 19.95), 0.42, 0.95, 1.30, m["galv_steel"], segments=16)
    s.cylinder((dx, dy, 20.60), (dx, dy, 21.85), 0.95, m["galv_steel"], segments=16)
    s.cylinder((dx, dy, 21.85), (dx, dy, 22.55), 0.34, m["galv_steel"], segments=12)
    # Horizontal spiral exhaust duct run
    s.cylinder((dx + 0.90, dy, 21.25), (dx + 3.20, dy, 21.25), 0.24, m["galv_steel"], segments=12)

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 12: Rear Industrial Fire Escape, Downspouts, FDC & Dumpsters
# ---------------------------------------------------------------------------
def build_12_fire_escape_and_utilities(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = FoundryMesh("12_Exterior_Fire_Escape_FDC_And_Utilities")

    # Rear (+Y) Steel Industrial Fire Escape at X = -0.80
    fx = -0.80
    for fz in (5.20, 9.30, 13.40):
        # Grating landing deck & railing
        s.box((fx - 1.60, 6.60, fz), (fx + 1.60, 7.65, fz + 0.12), m["cast_iron"])
        s.box((fx - 1.60, 7.58, fz + 0.12), (fx + 1.60, 7.64, fz + 1.15), m["cast_iron"])
        # Diagonal steel stair run down to next landing
        if fz > 5.20:
            s.cylinder((fx - 1.20, 7.20, fz), (fx + 1.20, 7.20, fz - 4.10), 0.06, m["cast_iron"], segments=8)

    # Galvanized Stormwater Downspouts on Rear +Y
    for dx in (-10.2, 8.2):
        s.cylinder((dx, 6.72, 0.20), (dx, 6.72, 17.80), 0.065, m["galv_steel"], segments=10)

    # Polished Brass Siamese FDC + Red Alarm Gong at Rear-East
    s.cylinder((6.20, 6.70, 0.90), (6.20, 6.70, 1.40), 0.055, m["brass"], segments=10)
    s.quad_uv((5.96, 6.64, 1.50), (6.44, 6.64, 1.50), (6.44, 6.64, 1.80), (5.96, 6.64, 1.80), m["sign_fdc"])
    s.cylinder((6.20, 6.66, 2.35), (6.20, 6.76, 2.35), 0.14, m["red_alarm"], segments=14)

    # Commercial Steel Refuse Dumpsters in Rear Alley
    for bx in (-7.8, -5.2):
        s.box((bx - 0.95, 7.05, 0.16), (bx + 0.95, 8.15, 1.45), m["dumpster_green"])
        s.box((bx - 0.98, 7.02, 1.45), (bx + 0.98, 8.18, 1.54), m["rubber_black"])

    return s.finalize()


def build_foundry_works() -> list[bpy.types.Object]:
    clear_scene()
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    _, m = build_materials(tex_dir)

    objs = [
        build_01_streetscape(m),
        build_02_plinth_and_pilasters(m),
        build_03_brick_walls_and_corbels(m),
        build_04_factory_sash_windows(m),
        build_05_taproom_entry(m),
        build_06_loading_dock(m),
        build_07_pratt_hoist_beam(m),
        build_08_heavy_timber_interior(m),
        build_09_parapet_and_roof(m),
        build_10_rooftop_water_tower(m),
        build_11_chimney_and_cyclone(m),
        build_12_fire_escape_and_utilities(m),
    ]

    for name, loc, energy, color in [
        ("Light_Taproom", (-6.8, -3.5, 3.8), 1800.0, (1.0, 0.80, 0.52)),
        ("Light_Loft_Mid", (-1.0, -2.0, 11.5), 1600.0, (1.0, 0.84, 0.60)),
    ]:
        ldata = bpy.data.lights.new(name=name, type="POINT")
        ldata.energy = energy
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = Vector(loc)
        bpy.context.collection.objects.link(lobj)

    return objs


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    p = argparse.ArgumentParser(description="Build Building 05: Foundry Works No. 4")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    return p.parse_args(argv)


def main() -> None:
    args = parse_args()
    objs = build_foundry_works()
    total_tris = sum(len(o.data.polygons) * 2 for o in objs if o.type == "MESH")
    print(f"[bldg_05_foundry_works] Built {len(objs)} subsystem meshes (~{total_tris} tris).")

    if args.export_blend:
        out_blend = Path(args.export_blend)
        out_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
        print(f"[bldg_05_foundry_works] Saved packed .blend -> {out_blend}")

    if args.export_glb:
        out_glb = Path(args.export_glb)
        out_glb.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=str(out_glb),
            export_format="GLB",
            export_materials="EXPORT",
            export_texcoords=True,
            export_normals=True,
            export_apply=True,
        )
        print(f"[bldg_05_foundry_works] Exported .glb -> {out_glb}")


if __name__ == "__main__":
    main()
