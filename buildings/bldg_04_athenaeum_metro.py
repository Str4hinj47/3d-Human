#!/usr/bin/env python3
"""Building 04 — The Central Civic Athenaeum & Metro Pavilion.

Symmetrical Neoclassical-Modern Civic Landmark Pavilion raised on a 1.35m Granite
Stylobate, with 12.0m Monumental Granite Front Steps interwoven with a Code-Compliant
ADA Switchback Ramp (1:12, dual-height handrails), Full-Height Limestone Ashlar Piers
alternating with 11.0m Structural Glass Curtain Bays shaded by Angled Patinated Bronze
Brise-Soleil Fins, North-Facing Sawtooth Clerestory Skylights, Copper Standing-Seam
Roof & Parapet Crown, Civic Clock Tower with Carved Frieze, and an Attached Metro
Pavilion with Escalator Canopy.

Coordinate & Export Standard:
- Primary Civic Plaza & Monumental Front Steps: -Y (Azimuth = 0 deg)
- Metro Pavilion & Escalator Canopy: +X (Azimuth = +90 deg)
- Rear Service & Utility Yard: +Y (Azimuth = 180 deg)
- Vertical Axis: +Z Up, Street Roadway Datum at Z = 0.000 m
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.shared.arch_builder import ArchMaterialLibrary, SubsystemMesh
from buildings.shared.pbr_textures import ensure_all_textures


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)


def add_pyramid(sub: SubsystemMesh, base_pts: list[tuple[float, float, float]], apex: tuple[float, float, float], mat: bpy.types.Material) -> None:
    """4-sided pyramid (base CCW viewed from +Z) with outward-facing side faces."""
    m_idx = sub.mat_slot(mat)
    verts = [sub.bm.verts.new(Vector(p)) for p in base_pts]
    apex_v = sub.bm.verts.new(Vector(apex))
    faces = []
    n = len(base_pts)
    for i in range(n):
        a = verts[i]
        b = verts[(i + 1) % n]
        f = sub.bm.faces.new((a, b, apex_v))
        f.material_index = m_idx
        f.smooth = False
        f.normal_update()
        faces.append(f)
    base_face = sub.bm.faces.new(list(reversed(verts)))
    base_face.material_index = m_idx
    base_face.smooth = False
    base_face.normal_update()
    faces.append(base_face)
    sub._assign_triplanar_uv(faces, 1.6)


def add_tree(
    sub: SubsystemMesh,
    cx: float,
    cy: float,
    z_base: float,
    height: float,
    crown_r: float,
    m: dict[str, bpy.types.Material],
) -> None:
    """Compact layered urban tree: trunk, forked branches & organic canopy clusters."""
    trunk_top = z_base + height * 0.55
    sub.add_cylinder((cx, cy, z_base), (cx, cy, trunk_top), radius=0.10, mat=m["bark_tree"], segments=10)
    for ang in (0.5, 2.4, 4.4):
        bx = cx + math.cos(ang) * crown_r * 0.35
        by = cy + math.sin(ang) * crown_r * 0.35
        sub.add_cylinder(
            (cx, cy, z_base + height * 0.35),
            (bx, by, z_base + height * 0.62),
            radius=0.05,
            mat=m["bark_tree"],
            segments=8,
        )
    clusters = [
        (0.0, 0.0, height * 0.72, crown_r * 1.0, crown_r * 0.95, crown_r * 0.75, 0.1),
        (-crown_r * 0.35, -crown_r * 0.20, height * 0.62, crown_r * 0.70, crown_r * 0.66, crown_r * 0.55, 0.7),
        (crown_r * 0.33, crown_r * 0.24, height * 0.64, crown_r * 0.72, crown_r * 0.68, crown_r * 0.58, 1.1),
        (0.05, -crown_r * 0.30, height * 0.82, crown_r * 0.64, crown_r * 0.62, crown_r * 0.52, 0.4),
    ]
    for dx, dy, dz, sx, sy, sz, yaw in clusters:
        sub.add_oriented_box(
            (cx + dx, cy + dy, z_base + dz),
            (sx, sy, sz),
            mat=m["foliage_linden"],
            yaw=yaw,
            bevel=0.05,
        )


def build_materials(tex_dir: Path) -> tuple[ArchMaterialLibrary, dict[str, bpy.types.Material]]:
    lib = ArchMaterialLibrary(tex_dir)
    m: dict[str, bpy.types.Material] = {}

    # Bespoke PBR textured architectural materials
    m["limestone"] = lib.textured_pbr(
        "Mat_Limestone_Ashlar",
        "limestone_fluted_albedo.png",
        "limestone_fluted_normal.png",
        "limestone_fluted_rough.png",
        normal_strength=1.10,
    )
    m["copper"] = lib.textured_pbr(
        "Mat_Patinated_Copper",
        "copper_patina_albedo.png",
        "copper_patina_normal.png",
        "copper_patina_rough.png",
        normal_strength=1.20,
    )
    m["granite"] = lib.textured_pbr(
        "Mat_Granite_Stylobate",
        "granite_plinth_albedo.png",
        "granite_plinth_normal.png",
        "granite_plinth_roughness.png",
        normal_strength=0.95,
    )
    m["plaza_paver"] = lib.textured_pbr(
        "Mat_Civic_Plaza_Paver",
        "paver_plaza_slate_albedo.png",
        "paver_plaza_slate_normal.png",
        "paver_plaza_slate_rough.png",
        normal_strength=0.90,
        tint=(1.04, 1.03, 1.00, 1.0),
    )
    m["sidewalk"] = lib.textured_pbr(
        "Mat_Concrete_Sidewalk",
        "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png",
        "concrete_sidewalk_roughness.png",
        normal_strength=0.80,
    )
    m["louver_mech"] = lib.textured_pbr(
        "Mat_Acoustic_Louver",
        "louver_mech_albedo.png",
        "louver_mech_normal.png",
        "louver_mech_rough.png",
        metallic=0.72,
        normal_strength=1.25,
    )

    # Signage plates
    m["sign_frieze"] = lib.textured_pbr(
        "Mat_Sign_Athenaeum_Frieze", "sign_athenaeum_frieze.png", roughness_val=0.30, emission_strength=0.28
    )
    m["sign_metro"] = lib.textured_pbr(
        "Mat_Sign_Metro_Portal", "sign_metro_portal.png", roughness_val=0.26, emission_strength=0.55
    )
    m["sign_clock"] = lib.textured_pbr(
        "Mat_Sign_Civic_Clock", "sign_clock_face.png", roughness_val=0.22, emission_strength=0.85
    )
    m["sign_book"] = lib.textured_pbr(
        "Mat_Sign_Book_Return", "sign_book_return.png", roughness_val=0.35, emission_strength=0.12
    )

    # Calibrated architectural metals, coatings & emitters
    m["asphalt"] = lib.solid_pbr("Mat_Street_Asphalt", (0.12, 0.125, 0.132), roughness=0.88, bump_noise_scale=70.0, bump_strength=0.07)
    m["bronze_dark"] = lib.solid_pbr("Mat_Anodized_Dark_Bronze", (0.11, 0.092, 0.078), roughness=0.30, metallic=0.86)
    m["steel_struct"] = lib.solid_pbr("Mat_Structural_Steel", (0.30, 0.32, 0.35), roughness=0.45, metallic=0.80)
    m["stainless"] = lib.solid_pbr("Mat_Brushed_Stainless", (0.74, 0.76, 0.79), roughness=0.22, metallic=0.95)
    m["brass"] = lib.solid_pbr("Mat_Polished_Brass", (0.80, 0.60, 0.24), roughness=0.22, metallic=0.94)
    m["tactile_iron"] = lib.solid_pbr("Mat_ADA_Tactile_Plate", (0.58, 0.20, 0.12), roughness=0.58, metallic=0.35)
    m["celadon_glass"] = lib.solid_pbr("Mat_Celadon_Glaze", (0.55, 0.66, 0.62), roughness=0.10, metallic=0.0, alpha=0.55)
    m["flag_red"] = lib.solid_pbr("Mat_Civic_Flag", (0.62, 0.12, 0.14), roughness=0.85)

    # Interiors & foliage
    m["terrazzo"] = lib.solid_pbr("Mat_Interior_Terrazzo", (0.82, 0.80, 0.76), roughness=0.50, bump_noise_scale=60.0, bump_strength=0.04)
    m["oak_floor"] = lib.solid_pbr("Mat_Interior_White_Oak", (0.46, 0.32, 0.19), roughness=0.46)
    m["plaster_warm"] = lib.solid_pbr(
        "Mat_Interior_Warm_Plaster", (0.78, 0.75, 0.70), roughness=0.80, emission_color=(0.95, 0.90, 0.82), emission_strength=0.14
    )
    m["book_navy"] = lib.solid_pbr("Mat_Book_Navy", (0.14, 0.22, 0.42), roughness=0.70)
    m["book_maroon"] = lib.solid_pbr("Mat_Book_Maroon", (0.42, 0.12, 0.14), roughness=0.70)
    m["book_green"] = lib.solid_pbr("Mat_Book_Green", (0.16, 0.34, 0.20), roughness=0.70)
    m["book_mustard"] = lib.solid_pbr("Mat_Book_Mustard", (0.62, 0.46, 0.12), roughness=0.70)
    m["soil_mulch"] = lib.solid_pbr("Mat_Planter_Soil_Bark", (0.14, 0.10, 0.07), roughness=0.94)
    m["foliage_linden"] = lib.solid_pbr("Mat_Linden_Tree_Canopy", (0.16, 0.34, 0.14), roughness=0.72, bump_noise_scale=48.0, bump_strength=0.08)
    m["foliage_shrub"] = lib.solid_pbr("Mat_Ornamental_Grass_Shrub", (0.22, 0.40, 0.17), roughness=0.72, bump_noise_scale=54.0, bump_strength=0.08)
    m["bark_tree"] = lib.solid_pbr("Mat_Tree_Bark", (0.24, 0.18, 0.14), roughness=0.88)
    m["cedar"] = lib.textured_pbr(
        "Mat_Western_Red_Cedar",
        "cedar_planks_albedo.png",
        "cedar_planks_normal.png",
        "cedar_planks_rough.png",
        normal_strength=0.95,
    )

    # Architectural glazing (noise-free Cycles + crisp glTF alpha reflections)
    m["glass_curtain"] = lib.make_arch_glass(
        "Mat_Structural_Curtain_Glass", tint=(0.66, 0.78, 0.84), roughness=0.020, alpha=0.16
    )
    m["glass_entrance"] = lib.make_arch_glass(
        "Mat_Clear_Entrance_Glass", tint=(0.78, 0.87, 0.91), roughness=0.016, alpha=0.12
    )

    # Warm & signal emitters
    m["emit_hall"] = lib.solid_pbr(
        "Mat_Emit_Reading_Hall", (1.0, 0.90, 0.72), roughness=0.40, emission_color=(1.0, 0.84, 0.60), emission_strength=1.55
    )
    m["emit_soft"] = lib.solid_pbr(
        "Mat_Emit_Athenaeum_Soft", (0.94, 0.88, 0.78), roughness=0.50, emission_color=(1.0, 0.82, 0.58), emission_strength=0.60
    )
    m["emit_belfry"] = lib.solid_pbr(
        "Mat_Emit_Clock_Belfry", (1.0, 0.92, 0.76), roughness=0.20, emission_color=(1.0, 0.86, 0.62), emission_strength=2.2
    )
    m["emit_metro"] = lib.solid_pbr(
        "Mat_Emit_Metro_Interior", (0.85, 0.92, 1.0), roughness=0.30, emission_color=(0.72, 0.84, 1.0), emission_strength=1.35
    )
    m["emit_led_strip"] = lib.solid_pbr(
        "Mat_Emit_Architectural_LED", (1.0, 0.92, 0.76), roughness=0.20, emission_color=(1.0, 0.84, 0.58), emission_strength=5.2,
    )

    return lib, m


# ==============================================================================
# 01 — CIVIC PLAZA & STREETSCAPE
# ==============================================================================

def build_01_civic_plaza_streetscape(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("01_Civic_Plaza_Streetscape")

    # 1. Civic Plaza Slab (X in [-18, 27], Y in [-16, 14]) with Slate Paver Texture
    sub.add_box((-18.0, -16.0, -0.12), (27.0, 14.0, 0.02), m["plaza_paver"], uv_scale=4.0)
    # Street Asphalt Curb Strip beyond the plaza front (Y in [-18, -16])
    sub.add_box((-18.0, -18.0, -0.10), (27.0, -16.0, -0.02), m["asphalt"], uv_scale=3.0)
    # Granite Curbs around the plaza perimeter
    for x0, x1 in [(-18.0, -17.6), (26.6, 27.0)]:
        sub.add_box((x0, -16.0, 0.02), (x1, 14.0, 0.16), m["granite"], uv_scale=1.2)
    sub.add_box((-18.0, -16.0, 0.02), (27.0, -15.6, 0.16), m["granite"], uv_scale=1.2)
    sub.add_box((-18.0, 13.6, 0.02), (27.0, 14.0, 0.16), m["granite"], uv_scale=1.2)

    # 2. Metro Entrance Apron (lighter paver tint strip in front of the pavilion)
    sub.add_box((19.0, 5.0, 0.02), (27.0, 13.0, 0.06), m["sidewalk"], uv_scale=2.0)

    # 3. ADA Tactile Warning Pads at crossings & ramp head
    for tx, ty in [(0.0, -12.6), (8.0, -12.6), (-8.0, -12.6), (22.0, 9.0), (15.5, 9.0)]:
        sub.add_box((tx - 0.6, ty - 0.6, 0.02), (tx + 0.6, ty + 0.6, 0.05), m["tactile_iron"], uv_scale=0.8)

    # 4. Stainless Bollards along the front edge & around the metro apron
    for bx in (-16.0, -13.0, -10.0, 10.0, 13.0, 16.0, 20.0, 24.0):
        sub.add_cylinder((bx, -15.6, 0.02), (bx, -15.6, 1.05), radius=0.07, mat=m["stainless"], segments=10)
    for bx in (19.8, 22.0, 24.2, 26.0):
        sub.add_cylinder((bx, 13.6, 0.02), (bx, 13.6, 1.05), radius=0.07, mat=m["stainless"], segments=10)

    # 5. Streetlamps with Outward Arms (4 around the front + 2 on the east side)
    def add_streetlamp(lx: float, ly: float) -> None:
        sub.add_cylinder((lx, ly, 0.02), (lx, ly, 6.2), radius=0.085, mat=m["bronze_dark"], segments=10)
        sub.add_cylinder((lx, ly, 6.2), (lx - 1.35, ly - 0.35, 6.45), radius=0.045, mat=m["bronze_dark"], segments=8)
        sub.add_box((lx - 1.75, ly - 0.55, 6.28), (lx - 0.95, ly - 0.15, 6.62), m["bronze_dark"], bevel=0.01)
        sub.add_box((lx - 1.68, ly - 0.50, 6.42), (lx - 1.02, ly - 0.20, 6.56), m["emit_led_strip"])
        sub.add_cylinder((lx, ly, 0.02), (lx, ly, 0.35), radius=0.20, mat=m["bronze_dark"], segments=10)

    for lx in (-14.0, -7.0, 7.0, 14.0, 21.0):
        add_streetlamp(lx, -15.4)
    add_streetlamp(26.4, 9.0)
    add_streetlamp(26.4, 5.0)

    # 6. Tree Planters with Linden Trees + Ornamental Shrubs
    planters = [(-13.5, -11.0), (13.5, -11.0), (-13.5, 11.0), (22.5, 11.0), (22.5, 3.0), (-6.0, 11.0)]
    for px, py in planters:
        sub.add_box((px - 0.8, py - 0.8, 0.02), (px + 0.8, py + 0.8, 0.62), m["granite"], bevel=0.02)
        sub.add_box((px - 0.7, py - 0.7, 0.62), (px + 0.7, py + 0.7, 0.72), m["soil_mulch"])
        add_tree(sub, px, py, 0.72, 5.2, 1.35, m)
        for sx, sy in ((-0.55, -0.55), (0.55, 0.55), (-0.55, 0.55), (0.55, -0.55)):
            sub.add_oriented_box((px + sx, py + sy, 0.74), (0.5, 0.5, 0.34), mat=m["foliage_shrub"], yaw=sx * 0.7)

    # 7. Cedar Plaza Benches
    for bx, by, yaw in [(-8.5, -12.5, 0.0), (8.5, -12.5, 0.0), (-15.5, 11.5, math.pi / 2), (23.5, 11.5, -math.pi / 2)]:
        sub.add_oriented_box((bx, by, 0.62), (2.2, 0.55, 0.08), mat=m["cedar"], yaw=yaw, bevel=0.01)
        sub.add_oriented_box((bx, by + (0.28 if yaw == 0 else 0.0), 0.95), (2.2, 0.08, 0.55), mat=m["cedar"], yaw=yaw, bevel=0.01)
        for lx_off in (-0.9, 0.9):
            sub.add_oriented_box((bx + (lx_off if yaw == 0 else 0.0), by + (0.0 if yaw == 0 else lx_off), 0.30), (0.08, 0.08, 0.62), mat=m["bronze_dark"], yaw=yaw)

    # 8. Civic Flagpole at the plaza front-right
    fx, fy = 7.6, -13.2
    sub.add_cylinder((fx, fy, 0.02), (fx, fy, 12.5), radius=0.075, mat=m["stainless"], segments=10)
    sub.add_cylinder((fx, fy, 12.5), (fx, fy, 12.9), radius=0.11, mat=m["brass"], segments=10)
    sub.add_box((fx + 0.05, fy, 10.2), (fx + 1.9, fy + 1.2, 11.4), m["flag_red"], bevel=0.01)
    sub.add_cylinder((fx, fy, 0.02), (fx, fy, 0.30), radius=0.24, mat=m["bronze_dark"], segments=10)

    return sub.build_object()


# ==============================================================================
# 02 — GRANITE STYLOBATE PODIUM
# ==============================================================================

def build_02_granite_stylobate_podium(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("02_Granite_Stylobate_Podium")

    # 1. Bottom Base Course (projecting plinth, X in [-13.6, 13.6], Y in [-8.6, 10.6])
    sub.add_box((-13.6, -8.6, 0.0), (13.6, 10.6, 0.35), m["granite"], uv_scale=1.8, bevel=0.02)
    # 2. Main Stylobate Block (X in [-13, 13], Y in [-8, 10]) rising to Z = 1.35m
    sub.add_box((-13.0, -8.0, 0.30), (13.0, 10.0, 1.30), m["granite"], uv_scale=2.2, bevel=0.02)
    # 3. Top Cornice Course projecting 0.08m beyond the stylobate face
    sub.add_box((-13.08, -8.08, 1.22), (13.08, 10.08, 1.38), m["granite"], uv_scale=2.2, bevel=0.02)
    # 4. Bronze Drip Edge band at the stylobate top
    sub.add_box((-13.0, -8.0, 1.30), (13.0, 10.0, 1.36), m["bronze_dark"], uv_scale=1.0)
    # 5. Flush Bronze Base Molding at the plinth base (water table)
    sub.add_box((-13.55, -8.55, 0.06), (13.55, 10.55, 0.14), m["bronze_dark"], uv_scale=1.0)

    return sub.build_object()


# ==============================================================================
# 03 — MONUMENTAL STEPS & ADA RAMP
# ==============================================================================

def build_03_monumental_steps_and_ada_ramp(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("03_Monumental_Steps_And_ADA_Ramp")

    # 1. Monumental Granite Front Steps: 12.0m wide (X in [-6, 6]), 9 risers x 0.15m,
    #    treads 0.667m, ascending from the street (Y = -14, Z = 0) to the stylobate top (Y = -8, Z = 1.35)
    riser = 0.15
    tread = 0.6667
    for i in range(9):
        y0 = -14.0 + tread * i
        y1 = -14.0 + tread * (i + 1)
        z0 = riser * i
        z1 = riser * (i + 1)
        sub.add_box((-6.0, y0, z0), (6.0, y1, z1), m["granite"], uv_scale=1.5, bevel=0.01)
        # Bronze nosing on each tread front edge
        sub.add_box((-6.0, y0 - 0.03, z1 - 0.05), (6.0, y0 + 0.02, z1), m["bronze_dark"], uv_scale=0.8)
    # Step side wing walls (granite) flanking the steps to the stylobate
    sub.add_box((-6.0, -8.0, 0.0), (-6.6, -14.0, 1.35), m["granite"], uv_scale=1.5, bevel=0.01)
    sub.add_box((6.0, -8.0, 0.0), (6.6, -14.0, 1.35), m["granite"], uv_scale=1.5, bevel=0.01)

    # 2. ADA Switchback Ramp (1:12) — Run 1: X in [15, 17], Y from -14 (Z=0.18) to -5.9 (Z=0.855)
    sub.add_prism(
        [(-14.0, 0.18), (-5.9, 0.855), (-5.9, 0.675), (-14.0, 0.00)],
        origin=Vector((15.0, 0.0, 0.0)),
        axis_u=Vector((0.0, 1.0, 0.0)),
        axis_v=Vector((0.0, 0.0, 1.0)),
        axis_w=Vector((1.0, 0.0, 0.0)),
        length=2.0,
        mat=m["sidewalk"],
        uv_scale=1.6,
    )
    # Landing 1: level, top at Z = 0.855; X in [17, 18.5], Y in [-6.9, -4.9]
    sub.add_box((17.0, -6.9, 0.675), (18.5, -4.9, 0.855), m["sidewalk"], uv_scale=1.6)
    # Run 2: X in [18.5, 20.5], Y from -4.9 (Z=0.855) to +3.2 (Z=1.53)
    sub.add_prism(
        [(-4.9, 0.855), (3.2, 1.53), (3.2, 1.35), (-4.9, 0.675)],
        origin=Vector((18.5, 0.0, 0.0)),
        axis_u=Vector((0.0, 1.0, 0.0)),
        axis_v=Vector((0.0, 0.0, 1.0)),
        axis_w=Vector((1.0, 0.0, 0.0)),
        length=2.0,
        mat=m["sidewalk"],
        uv_scale=1.6,
    )
    # Final landing bridging run 2 to the stylobate top (X in [13, 18.5], Y in [2.2, 4.2])
    sub.add_box((13.0, 2.2, 1.35), (18.5, 4.2, 1.53), m["granite"], uv_scale=1.6, bevel=0.01)

    # 3. Ramp side curbs (vertical granite lips along the outer edges of both runs)
    sub.add_box((15.0, -6.9, 0.02), (15.1, -14.0, 0.88), m["granite"], uv_scale=1.0)
    sub.add_box((17.0, -6.9, 0.02), (17.1, -14.0, 0.88), m["granite"], uv_scale=1.0)
    sub.add_box((18.5, -6.9, 0.675), (18.6, -4.9, 1.56), m["granite"], uv_scale=1.0)
    sub.add_box((20.5, -6.9, 0.675), (20.6, 3.2, 1.56), m["granite"], uv_scale=1.0)

    # 4. Dual-height (900mm / 700mm) brushed-stainless handrails on both sides of each run
    # Run 1 rails (X = 15 and X = 17 edges), surface Z = 0.18 + 0.675 * t
    for h in (0.90, 0.70):
        pts_l = [Vector((15.0, -14.0 + 8.1 * (k / 6), 0.18 + 0.675 * (k / 6) + h)) for k in range(7)]
        pts_r = [Vector((17.0, -14.0 + 8.1 * (k / 6), 0.18 + 0.675 * (k / 6) + h)) for k in range(7)]
        sub.add_pipe_run(pts_l, radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        sub.add_pipe_run(pts_r, radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        for k in range(1, 6):
            t = k / 6
            y = -14.0 + 8.1 * t
            z = 0.18 + 0.675 * t
            for x_edge in (15.0, 17.0):
                sub.add_cylinder((x_edge, y, z + 0.02), (x_edge, y, z + h), radius=0.03, mat=m["stainless"], segments=8)
    # Run 2 rails (X = 18.5 and X = 20.5 edges), surface Z = 0.855 + 0.675 * t
    for h in (0.90, 0.70):
        pts_l = [Vector((18.5, -4.9 + 8.1 * (k / 6), 0.855 + 0.675 * (k / 6) + h)) for k in range(7)]
        pts_r = [Vector((20.5, -4.9 + 8.1 * (k / 6), 0.855 + 0.675 * (k / 6) + h)) for k in range(7)]
        sub.add_pipe_run(pts_l, radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        sub.add_pipe_run(pts_r, radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        for k in range(1, 6):
            t = k / 6
            y = -4.9 + 8.1 * t
            z = 0.855 + 0.675 * t
            for x_edge in (18.5, 20.5):
                sub.add_cylinder((x_edge, y, z + 0.02), (x_edge, y, z + h), radius=0.03, mat=m["stainless"], segments=8)
    # Landing rails (horizontal, along X at the landing surfaces)
    for h in (0.90, 0.70):
        sub.add_pipe_run([(17.0, -6.7, 0.855 + h), (18.5, -6.7, 0.855 + h)], radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        sub.add_pipe_run([(17.0, -5.1, 0.855 + h), (18.5, -5.1, 0.855 + h)], radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        sub.add_pipe_run([(13.0, 2.4, 1.53 + h), (18.5, 2.4, 1.53 + h)], radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        sub.add_pipe_run([(13.0, 4.0, 1.53 + h), (18.5, 4.0, 1.53 + h)], radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
    for x_edge in (13.0, 17.0, 18.5):
        sub.add_cylinder((x_edge, -6.7, 0.855), (x_edge, -6.7, 1.755), radius=0.03, mat=m["stainless"], segments=8)
        sub.add_cylinder((x_edge, 2.4, 1.53), (x_edge, 2.4, 2.43), radius=0.03, mat=m["stainless"], segments=8)

    # 5. Bronze step edge light strips along the step tops (architectural accent)
    sub.add_box((-6.0, -8.6, 1.29), (6.0, -8.0, 1.34), m["emit_led_strip"], uv_scale=0.8)

    return sub.build_object()


# ==============================================================================
# 04 — LIMESTONE ASHLAR PIERS
# ==============================================================================

def build_04_limestone_ashlar_piers(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("04_Limestone_Ashlar_Piers")

    z_base, z_top = 1.35, 13.5
    p_depth = 0.7      # pier projection beyond the facade plane
    cap_depth = 0.8    # capital/base band projection

    # Front (-Y) facade piers at Y = -8: corner blocks + 2 flanking piers
    front_piers = [(-11.7, -8.3), (-5.3, -2.3), (2.3, 5.3), (8.3, 11.7)]
    for x0, x1 in front_piers:
        sub.add_box((x0, -8.0 - p_depth, z_base), (x1, -8.0, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        # Base band
        sub.add_box((x0 - 0.08, -8.0 - cap_depth, z_base), (x1 + 0.08, -8.0, 2.40), m["limestone"], uv_scale=1.6, bevel=0.01)
        # Capital band
        sub.add_box((x0 - 0.08, -8.0 - cap_depth, 12.40), (x1 + 0.08, -8.0, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)

    # Back (+Y) facade piers at Y = 8
    for x0, x1 in front_piers:
        sub.add_box((x0, 8.0, z_base), (x1, 8.0 + p_depth, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((x0 - 0.08, 8.0, z_base), (x1 + 0.08, 8.0 + cap_depth, 2.40), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((x0 - 0.08, 8.0, 12.40), (x1 + 0.08, 8.0 + cap_depth, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)

    # Side (+X) facade piers at X = 11: corner blocks + center pier
    side_piers = [(-8.7, -5.3), (-1.3, 1.3), (5.3, 8.7)]
    for y0, y1 in side_piers:
        sub.add_box((11.0, y0, z_base), (11.0 + p_depth, y1, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((11.0, y0 - 0.08, z_base), (11.0 + cap_depth, y1 + 0.08, 2.40), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((11.0, y0 - 0.08, 12.40), (11.0 + cap_depth, y1 + 0.08, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)

    # Side (-X) facade piers at X = -11
    for y0, y1 in side_piers:
        sub.add_box((-11.0 - p_depth, y0, z_base), (-11.0, y1, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((-11.0 - cap_depth, y0 - 0.08, z_base), (-11.0, y1 + 0.08, 2.40), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((-11.0 - cap_depth, y0 - 0.08, 12.40), (-11.0, y1 + 0.08, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)

    # Fluted corner pilasters on the clock tower shaft
    for (x0, y0, x1, y1) in [(-3.15, -6.35, -2.85, -6.05), (2.85, -6.35, 3.15, -6.05),
                             (-3.15, 0.25, -2.85, 0.55), (2.85, 0.25, 3.15, 0.55)]:
        sub.add_box((x0, y0, 13.5), (x1, y1, 22.0), m["limestone"], uv_scale=1.2, bevel=0.01)

    return sub.build_object()


# ==============================================================================
# 05 — GLASS CURTAIN BAYS & MULLIONS
# ==============================================================================

def _glass_bay(
    sub: SubsystemMesh,
    x0: float, x1: float, y0: float, y1: float,
    z_glass0: float, z_glass1: float,
    m: dict[str, bpy.types.Material],
    face: str,
) -> None:
    """Structural glass curtain bay with steel mullion grid on one facade."""
    glass = m["glass_curtain"]
    # Glazing panel (thin, slightly proud of the facade plane)
    if face == "front":      # -Y facade
        sub.add_box((x0, y0 - 0.07, z_glass0), (x1, y0 + 0.05, z_glass1), glass, uv_scale=1.0)
        mull_y0, mull_y1 = y0 - 0.10, y0 + 0.02
    elif face == "back":     # +Y facade
        sub.add_box((x0, y1 - 0.05, z_glass0), (x1, y1 + 0.07, z_glass1), glass, uv_scale=1.0)
        mull_y0, mull_y1 = y1 - 0.02, y1 + 0.10
    elif face == "right":    # +X facade
        sub.add_box((x0 - 0.05, y0, z_glass0), (x0 + 0.07, y1, z_glass1), glass, uv_scale=1.0)
        mull_y0, mull_y1 = x0 - 0.10, x0 + 0.02
    else:                    # -X facade
        sub.add_box((x1 - 0.07, y0, z_glass0), (x1 + 0.05, y1, z_glass1), glass, uv_scale=1.0)
        mull_y0, mull_y1 = x1 - 0.02, x1 + 0.10

    # Vertical mullions every ~1.5m
    if face in ("front", "back"):
        span = x1 - x0
        n_mull = max(2, int(round(span / 1.5)))
        for k in range(n_mull + 1):
            mx = x0 + span * k / n_mull
            sub.add_box((mx - 0.04, mull_y0, z_glass0), (mx + 0.04, mull_y1, z_glass1), m["steel_struct"], uv_scale=0.8)
        # Horizontal transoms at each floor line
        for zt in (4.5, 7.5, 10.5):
            sub.add_box((x0, mull_y0, zt - 0.05), (x1, mull_y1, zt + 0.05), m["steel_struct"], uv_scale=0.8)
        sub.add_box((x0, mull_y0, z_glass1 - 0.10), (x1, mull_y1, z_glass1), m["steel_struct"], uv_scale=0.8)
        sub.add_box((x0, mull_y0, z_glass0), (x1, mull_y1, z_glass0 + 0.10), m["steel_struct"], uv_scale=0.8)
    else:
        span = y1 - y0
        n_mull = max(2, int(round(span / 1.5)))
        for k in range(n_mull + 1):
            my = y0 + span * k / n_mull
            sub.add_box((mull_y0, my - 0.04, z_glass0), (mull_y1, my + 0.04, z_glass1), m["steel_struct"], uv_scale=0.8)
        for zt in (4.5, 7.5, 10.5):
            sub.add_box((mull_y0, y0, zt - 0.05), (mull_y1, y1, zt + 0.05), m["steel_struct"], uv_scale=0.8)
        sub.add_box((mull_y0, y0, z_glass1 - 0.10), (mull_y1, y1, z_glass1), m["steel_struct"], uv_scale=0.8)
        sub.add_box((mull_y0, y0, z_glass0), (mull_y1, y1, z_glass0 + 0.10), m["steel_struct"], uv_scale=0.8)


def build_05_glass_curtain_bays_and_mullions(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("05_Glass_Curtain_Bays_And_Mullions")

    z_g0, z_g1 = 2.50, 13.50   # 11.0m tall glass bays

    # Front (-Y) facade bays: [-8.3, -5.3], center entrance [-2.3, 2.3], [5.3, 8.3]
    _glass_bay(sub, -8.3, -5.3, -8.0, -7.9, z_g0, z_g1, m, "front")
    _glass_bay(sub, 5.3, 8.3, -8.0, -7.9, z_g0, z_g1, m, "front")
    # Center entrance bay: doors at the base + glass above
    _glass_bay(sub, -2.3, 2.3, -8.0, -7.9, 5.50, z_g1, m, "front")
    # Bronze monumental double entrance doors (Z 1.35..5.50)
    sub.add_box((-1.4, -8.06, 1.35), (-0.05, -7.92, 5.50), m["bronze_dark"], uv_scale=1.0, bevel=0.01)
    sub.add_box((0.05, -8.06, 1.35), (1.4, -7.92, 5.50), m["bronze_dark"], uv_scale=1.0, bevel=0.01)
    # Glass insets in the doors
    for dx0, dx1 in [(-1.25, -0.20), (0.20, 1.25)]:
        sub.add_box((dx0, -8.03, 2.2), (dx1, -7.95, 4.9), m["glass_entrance"], uv_scale=0.8)
    # Bronze entrance canopy above the doors
    sub.add_box((-2.6, -8.75, 5.60), (2.6, -7.90, 6.30), m["bronze_dark"], uv_scale=1.0, bevel=0.01)
    for cx in (-2.2, 2.2):
        sub.add_cylinder((cx, -8.6, 1.35), (cx, -8.6, 5.60), radius=0.07, mat=m["steel_struct"], segments=8)

    # Back (+Y) facade bays
    _glass_bay(sub, -8.3, -5.3, 7.9, 8.0, z_g0, z_g1, m, "back")
    _glass_bay(sub, -2.3, 2.3, 7.9, 8.0, z_g0, z_g1, m, "back")
    _glass_bay(sub, 5.3, 8.3, 7.9, 8.0, z_g0, z_g1, m, "back")

    # Side (+X) facade bays: [-5.3, -1.3] and [1.3, 5.3]
    _glass_bay(sub, 11.0, 11.1, -5.3, -1.3, z_g0, z_g1, m, "right")
    _glass_bay(sub, 11.0, 11.1, 1.3, 5.3, z_g0, z_g1, m, "right")
    # Side (-X) facade bays
    _glass_bay(sub, -11.1, -11.0, -5.3, -1.3, z_g0, z_g1, m, "left")
    _glass_bay(sub, -11.1, -11.0, 1.3, 5.3, z_g0, z_g1, m, "left")

    # Book-return sign post at the front-left of the stylobate
    sub.add_cylinder((-7.2, -8.35, 1.35), (-7.2, -8.35, 2.15), radius=0.05, mat=m["bronze_dark"], segments=8)
    sub.add_oriented_box((-7.2, -8.48, 2.35), (1.0, 0.12, 0.45), mat=m["sign_book"], yaw=0.0, fit_uv_front=True)

    return sub.build_object()


# ==============================================================================
# 06 — BRIZE-SOLEIL BRONZE FINS
# ==============================================================================

def build_06_brise_soleil_bronze_fins(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("06_BriseSoleil_Bronze_Fins")

    z_f0, z_f1 = 2.50, 12.50
    tilt = math.radians(15.0)
    rot_x = Matrix.Rotation(tilt, 4, "X")

    # Front (-Y) facade fins: tilt top toward -Y (outward)
    front_fins = [(-6.8, 2.0), (6.8, 2.0), (-2.25, 1.4), (2.25, 1.4)]
    for fx, fw in front_fins:
        sub.add_oriented_box((fx, -9.34, 7.5), (fw, 0.08, 10.0), mat=m["copper"], rot_matrix=rot_x, bevel=0.005)
    # Top & bottom rails along the front fin row
    sub.add_box((-8.3, -8.06, z_f1 - 0.10), (8.3, -7.94, z_f1 + 0.04), m["bronze_dark"], uv_scale=1.0)
    sub.add_box((-8.3, -8.06, z_f0 - 0.04), (8.3, -7.94, z_f0 + 0.10), m["bronze_dark"], uv_scale=1.0)

    # Side (+X) facade fins: tilt top toward +X (outward) — rotate around Y
    rot_y = Matrix.Rotation(tilt, 4, "Y")
    for fy, fw in [(-3.3, 2.0), (3.3, 2.0)]:
        sub.add_oriented_box((11.94, fy, 7.5), (0.08, fw, 10.0), mat=m["copper"], rot_matrix=rot_y, bevel=0.005)
    # Side (-X) facade fins
    rot_y2 = Matrix.Rotation(math.pi + tilt, 4, "Y")
    for fy, fw in [(-3.3, 2.0), (3.3, 2.0)]:
        sub.add_oriented_box((-11.94, fy, 7.5), (0.08, fw, 10.0), mat=m["copper"], rot_matrix=rot_y2, bevel=0.005)
    # Side rails
    for sx, sy0, sy1 in [(11.06, -5.3, -1.3), (11.06, 1.3, 5.3), (-11.06, -5.3, -1.3), (-11.06, 1.3, 5.3)]:
        sub.add_box((sx, sy0, z_f1 - 0.10), (sx + 0.12 if sx > 0 else sx - 0.12, sy1, z_f1 + 0.04), m["bronze_dark"], uv_scale=1.0)
        sub.add_box((sx, sy0, z_f0 - 0.04), (sx + 0.12 if sx > 0 else sx - 0.12, sy1, z_f0 + 0.10), m["bronze_dark"], uv_scale=1.0)

    return sub.build_object()


# ==============================================================================
# 07 — INTERIOR READING ROOMS & STACKS
# ==============================================================================

def build_07_interior_reading_rooms_and_stacks(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("07_Interior_Reading_Rooms_And_Stacks")

    # 1. Floor slabs at Z = 1.35 (on stylobate), 4.5, 7.5, 10.5
    for z_f in (1.35, 4.5, 7.5, 10.5):
        sub.add_box((-10.6, -7.6, z_f - 0.20), (10.6, 7.6, z_f), m["terrazzo"], uv_scale=2.0)

    # 2. Ceiling coffer emitters on each upper floor
    for z_f in (4.5, 7.5, 10.5):
        for cx, cy in [(-5.0, -3.0), (0.0, -3.0), (5.0, -3.0), (-5.0, 3.0), (0.0, 3.0), (5.0, 3.0)]:
            sub.add_box((cx - 0.7, cy - 0.7, z_f + 2.6), (cx + 0.7, cy + 0.7, z_f + 2.75), m["emit_hall"], uv_scale=0.8)

    # 3. Book stacks along the perimeter walls (shelf units with book spines)
    book_colors = [m["book_navy"], m["book_maroon"], m["book_green"], m["book_mustard"]]

    def add_stack(x0: float, x1: float, y_wall: float, depth: float, z0: float, z1: float, facing: str) -> None:
        """Shelf unit: back panel + shelves + sparse book spines on top shelf."""
        if facing == "-y":
            sub.add_box((x0, y_wall + 0.05, z0), (x1, y_wall + depth, z1), m["oak_floor"], uv_scale=1.2)
            shelf_y = y_wall + depth
        elif facing == "+y":
            sub.add_box((x0, y_wall - depth, z0), (x1, y_wall - 0.05, z1), m["oak_floor"], uv_scale=1.2)
            shelf_y = y_wall - depth
        elif facing == "-x":
            sub.add_box((x0 + 0.05, y_wall[0], z0), (x0 + depth, y_wall[1], z1), m["oak_floor"], uv_scale=1.2)
            shelf_y = x0 + depth
        else:
            sub.add_box((x0 - depth, y_wall[0], z0), (x0 - 0.05, y_wall[1], z1), m["oak_floor"], uv_scale=1.2)
            shelf_y = x0 - depth
        n_shelf = 3
        for k in range(1, n_shelf + 1):
            z_s = z0 + (z1 - z0) * k / (n_shelf + 1)
            if facing in ("-y", "+y"):
                sub.add_box((x0, shelf_y - 0.04, z_s - 0.04), (x1, shelf_y, z_s + 0.04), m["oak_floor"], uv_scale=1.2)
            else:
                sub.add_box((shelf_y - 0.04, y_wall[0], z_s - 0.04), (shelf_y, y_wall[1], z_s + 0.04), m["oak_floor"], uv_scale=1.2)
        # Book spines on the top shelf
        z_top = z0 + (z1 - z0) * n_shelf / (n_shelf + 1)
        if facing in ("-y", "+y"):
            n_books = 8
            for k in range(n_books):
                bx = x0 + 0.15 + (x1 - x0 - 0.3) * k / (n_books - 1)
                sub.add_box((bx - 0.07, shelf_y - 0.02, z_top), (bx + 0.07, shelf_y + 0.16, z_top + 0.26), book_colors[k % 4], uv_scale=0.5)
        else:
            n_books = 8
            for k in range(n_books):
                by = y_wall[0] + 0.15 + (y_wall[1] - y_wall[0] - 0.3) * k / (n_books - 1)
                sub.add_box((shelf_y - 0.02, by - 0.07, z_top), (shelf_y + 0.16, by + 0.07, z_top + 0.26), book_colors[k % 4], uv_scale=0.5)

    # Stacks on floors 1 & 2 along the -Y and +Y walls
    for z0, z1 in [(1.55, 4.30), (4.70, 7.45)]:
        add_stack(-10.2, -6.0, -7.55, 0.55, z0, z1, "-y")
        add_stack(6.0, 10.2, -7.55, 0.55, z0, z1, "-y")
        add_stack(-10.2, -6.0, 7.55, 0.55, z0, z1, "+y")
        add_stack(6.0, 10.2, 7.55, 0.55, z0, z1, "+y")
    # Stacks along the side walls on floor 2
    add_stack(10.45, 10.9, (-7.55, -4.0), 0.55, 4.70, 7.45, "+x")
    add_stack(10.45, 10.9, (4.0, 7.55), 0.55, 4.70, 7.45, "+x")
    add_stack(-10.9, -10.45, (-7.55, -4.0), 0.55, 4.70, 7.45, "-x")
    add_stack(-10.9, -10.45, (4.0, 7.55), 0.55, 4.70, 7.45, "-x")

    # 4. Reading tables in the central hall (floors 1 & 2)
    def add_table(tx: float, ty: float, z_top: float) -> None:
        sub.add_box((tx - 0.9, ty - 0.45, z_top - 0.08), (tx + 0.9, ty + 0.45, z_top), m["oak_floor"], uv_scale=1.0, bevel=0.01)
        for lx, ly in [(-0.75, -0.30), (0.75, -0.30), (-0.75, 0.30), (0.75, 0.30)]:
            sub.add_box((tx + lx - 0.04, ty + ly - 0.04, z_top - 0.75), (tx + lx + 0.04, ty + ly + 0.04, z_top - 0.08), m["bronze_dark"], uv_scale=0.5)

    for tx, ty in [(-4.5, 0.0), (4.5, 0.0), (0.0, 4.0), (-4.5, 4.0), (4.5, 4.0)]:
        add_table(tx, ty, 2.30)
    for tx, ty in [(-4.5, -2.0), (4.5, -2.0), (0.0, 4.8)]:
        add_table(tx, ty, 5.45)

    # 5. Central stair core (straight flight along the +Y wall, visible through the glass)
    for i in range(10):
        z0 = 1.35 + 0.315 * i
        z1 = 1.35 + 0.315 * (i + 1)
        y0 = 6.9 - 0.28 * i
        y1 = 6.9 - 0.28 * (i + 1)
        sub.add_box((-1.2, y1, z0), (1.2, y0, z1), m["terrazzo"], uv_scale=1.0)
    sub.add_pipe_run([(-1.25, 7.0, 1.7), (-1.25, 7.0, 4.5)], radius=0.03, mat=m["stainless"], segments=8)
    sub.add_pipe_run([(1.25, 6.62, 1.7), (1.25, 6.62, 4.5)], radius=0.03, mat=m["stainless"], segments=8)

    # 6. Upper reading room under the sawtooth (north side, floor 3) with warm ambient
    for cx, cy in [(-4.0, 3.0), (0.0, 3.0), (4.0, 3.0)]:
        sub.add_box((cx - 0.8, cy - 0.4, 10.7), (cx + 0.8, cy + 0.4, 10.78), m["oak_floor"], uv_scale=1.0, bevel=0.01)
    for cx, cy in [(-4.0, 5.5), (0.0, 5.5), (4.0, 5.5)]:
        sub.add_box((cx - 0.7, cy - 0.7, 12.9), (cx + 0.7, cy + 0.7, 13.05), m["emit_soft"], uv_scale=0.8)

    return sub.build_object()


# ==============================================================================
# 08 — SAWTOOTH CLERSTORY ROOF
# ==============================================================================

def build_08_sawtooth_clerestory_roof(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("08_Sawtooth_Clerestory_Roof")

    tilt = math.radians(35.0)
    # North-facing sawtooth: ridges run in +X, panels face +Y (north).
    # Rotating the panel's length vector (+Z) about X by 145 deg makes it lean +Y,
    # so the panel normal (+Y) faces north.
    rot_x = Matrix.Rotation(math.radians(145.0), 4, "X")
    tooth_w = 2.2
    tooth_xs = [-9.0, -4.5, 0.0, 4.5, 9.0]
    eave_y, ridge_y = -1.20, 1.20
    eave_z, ridge_z = 13.70, 15.26
    panel_len = math.hypot(ridge_y - eave_y, ridge_z - eave_z)

    for tx in tooth_xs:
        # Glazed north-facing (+Y) panel, tilted 35 deg from vertical
        cx = tx
        cy = (eave_y + ridge_y) / 2.0
        cz = (eave_z + ridge_z) / 2.0
        sub.add_oriented_box((cx, cy, cz), (tooth_w, 0.06, panel_len), mat=m["glass_curtain"], rot_matrix=rot_x, bevel=0.005)
        # Steel mullions on the glazing (bars along the panel's tilt direction)
        for k in (-1, 0, 1):
            mx = tx + k * tooth_w / 3.0
            p0 = Vector((mx, eave_y, eave_z))
            p1 = Vector((mx, ridge_y, ridge_z))
            mid = (p0 + p1) / 2.0
            d = (p1 - p0).normalized()
            perp = Vector((0.0, 1.0, 0.0))
            # offset bar slightly outside the glazing
            off = perp * 0.05
            sub.add_cylinder(p0 + off, p1 + off, radius=0.03, mat=m["steel_struct"], segments=8)
        # Solid back wall at the ridge
        sub.add_box((tx - tooth_w / 2, ridge_y, 13.70), (tx + tooth_w / 2, ridge_y + 0.15, ridge_z), m["limestone"], uv_scale=1.0, bevel=0.01)
        # Ridge cap (copper)
        sub.add_box((tx - tooth_w / 2 - 0.05, ridge_y + 0.15, ridge_z), (tx + tooth_w / 2 + 0.05, ridge_y + 0.30, ridge_z + 0.08), m["copper"], uv_scale=0.8)
        # Eave flashing (copper) at the roof edge
        sub.add_box((tx - tooth_w / 2 - 0.05, eave_y - 0.15, 13.68), (tx + tooth_w / 2 + 0.05, eave_y, 13.95), m["copper"], uv_scale=0.8)

    return sub.build_object()


# ==============================================================================
# 09 — COPPER ROOF & PARAPET CROWN
# ==============================================================================

def build_09_copper_roof_and_parapet_crown(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("09_Copper_Roof_And_Parapet_Crown")

    # 1. Copper standing-seam roof slab over the main pavilion
    sub.add_box((-11.0, -8.0, 13.50), (11.0, 8.0, 13.72), m["copper"], uv_scale=2.0, bevel=0.01)
    # Roof deck edge flashing at the sawtooth base (north)
    sub.add_box((-11.0, 0.35, 13.72), (11.0, 0.6, 13.90), m["copper"], uv_scale=1.5)

    # 2. Parapet walls around the roof perimeter (Z 13.72..14.30)
    sub.add_box((-11.0, -8.0, 13.72), (11.0, -7.7, 14.30), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-11.0, 7.7, 13.72), (11.0, 8.0, 14.30), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-11.0, -8.0, 13.72), (-10.7, 8.0, 14.30), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((10.7, -8.0, 13.72), (11.0, 8.0, 14.30), m["limestone"], uv_scale=1.5, bevel=0.01)

    # 3. Copper coping caps on the parapets (projecting 0.10m)
    sub.add_box((-11.1, -8.1, 14.30), (11.1, -7.7, 14.48), m["copper"], uv_scale=1.5)
    sub.add_box((-11.1, 7.7, 14.30), (11.1, 8.1, 14.48), m["copper"], uv_scale=1.5)
    sub.add_box((-11.1, -8.1, 14.30), (-10.6, 8.1, 14.48), m["copper"], uv_scale=1.5)
    sub.add_box((10.6, -8.1, 14.30), (11.1, 8.1, 14.48), m["copper"], uv_scale=1.5)

    # 4. Concealed perimeter box gutters behind the parapets
    sub.add_box((-10.9, -8.0, 13.78), (10.9, -7.75, 13.98), m["steel_struct"], uv_scale=1.0)
    sub.add_box((-10.9, 7.75, 13.78), (10.9, 8.0, 13.98), m["steel_struct"], uv_scale=1.0)
    sub.add_box((-10.9, -8.0, 13.78), (-10.75, 8.0, 13.98), m["steel_struct"], uv_scale=1.0)
    sub.add_box((10.75, -8.0, 13.78), (10.9, 8.0, 13.98), m["steel_struct"], uv_scale=1.0)

    return sub.build_object()


# ==============================================================================
# 10 — CIVIC CLOCK TOWER & FRIESE
# ==============================================================================

def build_10_civic_clock_tower_and_frieze(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("10_Civic_Clock_Tower_And_Frieze")

    # 1. Tower shaft (limestone): X in [-3, 3], Y in [-6.5, 0.5], Z 13.5..22.0
    sub.add_box((-3.0, -6.5, 13.5), (3.0, 0.5, 22.0), m["limestone"], uv_scale=1.6, bevel=0.01)
    # Tower base plinth course (projecting)
    sub.add_box((-3.2, -6.7, 13.5), (3.2, 0.7, 14.6), m["limestone"], uv_scale=1.6, bevel=0.01)
    # Tower cornice band
    sub.add_box((-3.25, -6.75, 21.2), (3.25, 0.75, 22.0), m["limestone"], uv_scale=1.6, bevel=0.01)

    # 2. Belfry / clock stage (set back): Z 16.8..19.6
    sub.add_box((-2.7, -6.2, 16.8), (2.7, 0.8, 19.6), m["limestone"], uv_scale=1.4, bevel=0.01)
    # Recessed dark panels behind each clock face
    for (x0, y0, x1, y1, yaw) in [
        (-1.6, -6.26, 1.6, -6.14, 0.0),        # front (-Y)
        (2.66, -1.6, 2.78, 1.6, math.pi / 2),  # right (+X)
        (-1.6, 0.74, 1.6, 0.86, math.pi),      # back (+Y)
        (-2.78, -1.6, -2.66, 1.6, -math.pi / 2),  # left (-X)
    ]:
        sub.add_oriented_box(((x0 + x1) / 2, (y0 + y1) / 2, 18.2), (x1 - x0, y1 - y0, 3.2), mat=m["plaster_warm"], yaw=yaw)

    # 3. Clock faces (4 sides) — backlit circular civic clocks
    # Face planes at Z = 18.2; rims sit 0.08 m outside each face plane (global offsets)
    for (cx, cy, yaw, ox, oy) in [
        (0.0, -6.20, 0.0, 0.0, -0.08),         # front (-Y): rim further -Y
        (2.72, 0.0, math.pi / 2, 0.08, 0.0),   # right (+X): rim further +X
        (0.0, 0.80, math.pi, 0.0, 0.08),       # back (+Y): rim further +Y
        (-2.72, 0.0, -math.pi / 2, -0.08, 0.0),  # left (-X): rim further -X
    ]:
        sub.add_oriented_box((cx, cy, 18.2), (3.2, 0.12, 3.2), mat=m["sign_clock"], yaw=yaw, fit_uv_front=True)
        # Brass clock rim (offset outward from the face plane)
        sub.add_oriented_box((cx + ox, cy + oy, 18.2), (3.4, 0.08, 3.4), mat=m["brass"], yaw=yaw, bevel=0.01)

    # 4. Copper drum + pyramid spire (sitting on top of the belfry at Z = 19.6)
    sub.add_cylinder((-2.2, -2.2, 19.6), (2.2, 2.2, 20.6), radius=2.2, mat=m["copper"], segments=20)
    add_pyramid(
        sub,
        [(-2.2, -2.2, 20.6), (2.2, -2.2, 20.6), (2.2, 2.2, 20.6), (-2.2, 2.2, 20.6)],
        (0.0, 0.0, 22.2),
        m["copper"],
    )
    # Finial: brass rod + bolt
    sub.add_cylinder((0.0, 0.0, 22.2), (0.0, 0.0, 23.0), radius=0.06, mat=m["brass"], segments=8)
    sub.add_cylinder((0.0, 0.0, 23.0), (0.0, 0.0, 23.4), radius=0.12, mat=m["brass"], segments=10)

    # 5. Entablature frieze sign above the entrance (front facade, Z 12.35..13.05)
    sub.add_oriented_box((0.0, -8.10, 12.70), (8.4, 0.14, 0.70), mat=m["sign_frieze"], yaw=0.0, fit_uv_front=True)
    # Bronze architrave frame below the frieze
    sub.add_box((-4.4, -8.12, 12.20), (4.4, -7.98, 12.35), m["bronze_dark"], uv_scale=1.0)

    return sub.build_object()


# ==============================================================================
# 11 — METRO PAVILION & ESCALATOR
# ==============================================================================

def build_11_metro_pavilion_and_escalator(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("11_Metro_Pavilion_And_Escalator")

    # 1. Metro pavilion plinth (granite): X in [13, 19], Y in [5, 13], Z 0..0.6
    sub.add_box((13.0, 5.0, 0.0), (19.0, 13.0, 0.6), m["granite"], uv_scale=1.8, bevel=0.02)
    # Bronze base molding
    sub.add_box((13.0, 5.0, 0.52), (19.0, 13.0, 0.60), m["bronze_dark"], uv_scale=1.0)

    # 2. Pavilion glass curtain walls (Z 0.6..7.5) with steel mullions
    z0, z1 = 0.60, 7.50
    # +X face (X = 19) — entrance face
    sub.add_box((18.93, 5.0, z0), (19.07, 13.0, z1), m["glass_curtain"], uv_scale=1.0)
    for my in (6.5, 8.0, 9.5, 11.0):
        sub.add_box((18.90, my - 0.04, z0), (19.10, my + 0.04, z1), m["steel_struct"], uv_scale=0.8)
    for zt in (3.0, 4.5, 6.0):
        sub.add_box((18.90, 5.0, zt - 0.05), (19.10, 13.0, zt + 0.05), m["steel_struct"], uv_scale=0.8)
    # -Y face (Y = 5)
    sub.add_box((13.0, 4.93, z0), (19.0, 5.07, z1), m["glass_curtain"], uv_scale=1.0)
    for mx in (14.5, 16.0, 17.5):
        sub.add_box((mx - 0.04, 4.90, z0), (mx + 0.04, 5.10, z1), m["steel_struct"], uv_scale=0.8)
    # +Y face (Y = 13)
    sub.add_box((13.0, 12.93, z0), (19.0, 13.07, z1), m["glass_curtain"], uv_scale=1.0)
    for mx in (14.5, 16.0, 17.5):
        sub.add_box((mx - 0.04, 12.90, z0), (mx + 0.04, 13.10, z1), m["steel_struct"], uv_scale=0.8)
    # -X face (X = 13, shared with the main pavilion — solid bronze wall)
    sub.add_box((12.93, 5.0, z0), (13.07, 13.0, z1), m["bronze_dark"], uv_scale=1.0)

    # 3. Pavilion floor slab at Z = 4.5
    sub.add_box((13.1, 5.1, 4.30), (18.9, 12.9, 4.50), m["terrazzo"], uv_scale=1.5)
    # Warm metro interior glow panels
    for mx in (15.0, 17.0):
        sub.add_box((mx - 0.6, 6.5, 4.55), (mx + 0.6, 9.5, 4.70), m["emit_metro"], uv_scale=0.8)

    # 4. Entrance doors on the +X face (Z 0.6..4.5)
    sub.add_box((18.93, 7.6, 0.60), (19.07, 10.4, 4.50), m["bronze_dark"], uv_scale=1.0, bevel=0.01)
    # Fare gates (3 stainless turnstiles) just inside the entrance
    for gy in (7.9, 8.8, 9.7):
        sub.add_cylinder((18.85, gy, 0.60), (18.85, gy, 2.4), radius=0.09, mat=m["stainless"], segments=10)
        sub.add_cylinder((18.85, gy, 2.4), (18.85, gy + 0.45, 2.4), radius=0.09, mat=m["stainless"], segments=10)

    # 5. Metro portal sign on the +X facade above the entrance
    sub.add_oriented_box((19.16, 9.0, 6.10), (5.6, 0.14, 0.85), mat=m["sign_metro"], yaw=math.pi / 2, fit_uv_front=True)

    # 6. Escalator: ascending from the plaza (X=26.5, Z=0.3) to the pavilion entrance (X=19.2, Z=4.2)
    p0 = Vector((26.5, 0.0, 0.30))
    p1 = Vector((19.2, 0.0, 4.20))
    slope_dir = (p1 - p0).normalized()          # (-0.887, 0, 0.474)
    norm_dir = Vector((slope_dir.z, 0.0, -slope_dir.x)).normalized()  # (0.474, 0, 0.887) up-right
    phi = math.atan2(-slope_dir.z, slope_dir.x)  # rotation around Y aligning local +X to slope dir
    rot_y = Matrix.Rotation(phi, 4, "Y")
    y_lo, y_hi = 7.8, 10.2

    # Escalator truss body (sloped prism)
    sub.add_prism(
        [(7.3, 0.30), (0.0, 4.20), (0.0, 3.90), (7.3, 0.00)],
        origin=Vector((19.2, y_lo, 0.0)),
        axis_u=Vector((1.0, 0.0, 0.0)),
        axis_v=Vector((0.0, 0.0, 1.0)),
        axis_w=Vector((0.0, 1.0, 0.0)),
        length=y_hi - y_lo,
        mat=m["steel_struct"],
        uv_scale=1.2,
    )
    # Treads (10 steps along the slope)
    n_tread = 10
    for k in range(n_tread):
        t = k / n_tread
        tp = p0 + (p1 - p0) * t
        center = tp + norm_dir * 0.07
        sub.add_oriented_box((center.x, (y_lo + y_hi) / 2, center.z), (0.45, y_hi - y_lo, 0.12), mat=m["steel_struct"], rot_matrix=rot_y, bevel=0.005)
    # Handrails on both sides (0.90m above the treads)
    for y_edge in (y_lo, y_hi):
        rail_pts = []
        for k in range(5):
            t = k / 4
            tp = p0 + (p1 - p0) * t
            rail_pts.append(tp + norm_dir * (0.90 + 0.07) + Vector((0.0, y_edge, 0.0)))
        sub.add_pipe_run(rail_pts, radius=0.035, mat=m["stainless"], segments=8, elbow_collar=False)
    # Handrail posts
    for k in (1, 3):
        t = k / 4
        tp = p0 + (p1 - p0) * t
        for y_edge in (y_lo, y_hi):
            base = tp + norm_dir * 0.07 + Vector((0.0, y_edge, 0.0))
            top = tp + norm_dir * 0.97 + Vector((0.0, y_edge, 0.0))
            sub.add_cylinder(base, top, radius=0.03, mat=m["stainless"], segments=8)

    # 7. Sloped glass escalator canopy (from the pavilion edge to the plaza)
    sub.add_prism(
        [(0.0, 5.00), (8.0, 1.00), (8.0, 0.85), (0.0, 4.85)],
        origin=Vector((19.0, 7.6, 0.0)),
        axis_u=Vector((1.0, 0.0, 0.0)),
        axis_v=Vector((0.0, 0.0, 1.0)),
        axis_w=Vector((0.0, 1.0, 0.0)),
        length=2.8,
        mat=m["glass_curtain"],
        uv_scale=1.0,
    )
    # Canopy steel edge fascia (lower edge, following the canopy slope)
    edge_dir = Vector((8.0, 0.0, -4.0)).normalized()  # (0.894, 0, -0.447)
    phi_f = math.atan2(-edge_dir.z, edge_dir.x)
    rot_fascia = Matrix.Rotation(phi_f, 4, "Y")
    sub.add_oriented_box((23.0, 9.0, 2.85), (8.2, 2.8, 0.12), mat=m["bronze_dark"], rot_matrix=rot_fascia, uv_scale=1.0)
    # Canopy support posts
    for cpx in (23.0, 25.0, 26.5):
        cz = 5.0 - (cpx - 19.0) * (4.0 / 8.0)
        sub.add_cylinder((cpx, 9.0, 0.02), (cpx, 9.0, cz - 0.10), radius=0.06, mat=m["steel_struct"], segments=8)
        sub.add_cylinder((cpx, 6.2, 0.02), (cpx, 6.2, cz - 0.10), radius=0.06, mat=m["steel_struct"], segments=8)

    return sub.build_object()


# ==============================================================================
# 12 — ROOFTOP MEP & UTILITIES
# ==============================================================================

def build_12_rooftop_mep_and_utilities(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("12_Rooftop_MEP_And_Utilities")

    # 1. Mechanical penthouse (louvered walls) on the roof: X in [4, 8], Y in [3, 7]
    sub.add_box((4.0, 3.0, 14.30), (8.0, 7.0, 16.50), m["louver_mech"], uv_scale=1.2, bevel=0.01)
    sub.add_box((4.0, 3.0, 16.50), (8.0, 7.0, 16.75), m["copper"], uv_scale=1.2)
    # Penthouse access door
    sub.add_box((5.6, 3.02, 15.0), (6.4, 3.20, 16.4), m["bronze_dark"], uv_scale=0.8)
    # 2 RTU units on the penthouse roof with fan cylinders
    for rx in (4.8, 6.4):
        sub.add_box((rx - 0.5, 4.6, 16.75), (rx + 0.5, 5.4, 17.4), m["steel_struct"], uv_scale=0.8)
        sub.add_cylinder((rx, 5.0, 17.4), (rx, 5.0, 17.9), radius=0.32, mat=m["steel_struct"], segments=12)
    # Exhaust stack
    sub.add_cylinder((7.0, 6.0, 16.75), (7.0, 6.0, 18.4), radius=0.16, mat=m["steel_struct"], segments=10)
    sub.add_cylinder((7.0, 6.0, 18.4), (7.0, 6.0, 18.5), radius=0.22, mat=m["bronze_dark"], segments=10)

    # 3. Communications antenna mast on the clock tower spire
    sub.add_cylinder((0.0, 0.0, 25.8), (0.0, 0.0, 28.2), radius=0.05, mat=m["steel_struct"], segments=8)
    sub.add_cylinder((0.0, 0.0, 27.6), (0.0, 0.0, 27.7), radius=0.30, mat=m["steel_struct"], segments=12)
    sub.add_cylinder((0.15, 0.15, 28.2), (0.15, 0.15, 28.6), radius=0.02, mat=m["steel_struct"], segments=6)

    # 4. Copper downspouts from the roof gutters (4 corners)
    for dx, dz in [(-10.6, -7.8), (10.6, -7.8), (-10.6, 7.8), (10.6, 7.8)]:
        sub.add_cylinder((dx, dz, 14.2), (dx, dz, 0.30), radius=0.07, mat=m["copper"], segments=10)

    # 5. Roof drains on the flat roof
    for rdx, rdy in [(-6.0, -4.0), (6.0, 4.0)]:
        sub.add_cylinder((rdx, rdy, 13.70), (rdx, rdy, 13.85), radius=0.20, mat=m["steel_struct"], segments=10)

    # 6. Electric meter bank cabinet on the main pavilion's +Y wall
    sub.add_box((8.2, 8.06, 1.50), (9.8, 8.45, 3.10), m["steel_struct"], uv_scale=1.0, bevel=0.01)
    for k in range(4):
        sub.add_box((8.4, 8.50, 1.75 + 0.30 * k), (9.6, 8.62, 1.95 + 0.30 * k), m["emit_soft"], uv_scale=0.5)

    return sub.build_object()


# ==============================================================================
# DAYLIGHT & RENDER SETTINGS
# ==============================================================================

def setup_daylight_and_render_settings() -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.sample_clamp_indirect = 6.0

    scene.view_settings.view_transform = "Filmic"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.0

    # Calibrated Nishita Physical Sky (Strength = 0.108 at EV 0) + Studio Slate Backdrop for Camera Rays
    world = bpy.data.worlds.new("World_Athenaeum_Daylight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    n_out = nt.nodes.new("ShaderNodeOutputWorld")
    n_mix = nt.nodes.new("ShaderNodeMixShader")
    n_lp = nt.nodes.new("ShaderNodeLightPath")
    n_sky = nt.nodes.new("ShaderNodeTexSky")
    n_bg_sky = nt.nodes.new("ShaderNodeBackground")
    n_bg_cam = nt.nodes.new("ShaderNodeBackground")

    n_sky.sky_type = "NISHITA"
    n_sky.sun_disc = False
    n_sky.sun_elevation = math.radians(31.0)
    n_sky.sun_rotation = math.radians(38.0)
    n_sky.air_density = 1.1
    n_sky.dust_density = 1.0

    n_bg_sky.inputs["Strength"].default_value = 0.108
    n_bg_cam.inputs["Color"].default_value = (0.095, 0.112, 0.135, 1.0)
    n_bg_cam.inputs["Strength"].default_value = 1.0

    nt.links.new(n_lp.outputs["Is Camera Ray"], n_mix.inputs["Fac"])
    nt.links.new(n_sky.outputs["Color"], n_bg_sky.inputs["Color"])
    nt.links.new(n_bg_sky.outputs["Background"], n_mix.inputs[1])
    nt.links.new(n_bg_cam.outputs["Background"], n_mix.inputs[2])
    nt.links.new(n_mix.outputs["Shader"], n_out.inputs["Surface"])

    # Primary Golden-Morning Sun Lamp + Soft Plaza Bounce Area Light
    sun_data = bpy.data.lights.new("Sun_Main", type="SUN")
    sun_data.energy = 3.15
    sun_data.angle = math.radians(1.2)
    sun_data.color = (1.0, 0.94, 0.85)
    sun_obj = bpy.data.objects.new("Sun_Main", sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(56.0), math.radians(14.0), math.radians(36.0))

    fill_data = bpy.data.lights.new("Area_Plaza_Fill", type="AREA")
    fill_data.energy = 420.0
    fill_data.size = 12.0
    fill_data.color = (0.86, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("Area_Plaza_Fill", fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.location = (-8.0, -20.0, 18.0)
    fill_obj.rotation_euler = (math.radians(58.0), 0.0, math.radians(-35.0))


def build_athenaeum_metro() -> list[bpy.types.Object]:
    clear_scene()
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    _, m = build_materials(tex_dir)

    objs = [
        build_01_civic_plaza_streetscape(m),
        build_02_granite_stylobate_podium(m),
        build_03_monumental_steps_and_ada_ramp(m),
        build_04_limestone_ashlar_piers(m),
        build_05_glass_curtain_bays_and_mullions(m),
        build_06_brise_soleil_bronze_fins(m),
        build_07_interior_reading_rooms_and_stacks(m),
        build_08_sawtooth_clerestory_roof(m),
        build_09_copper_roof_and_parapet_crown(m),
        build_10_civic_clock_tower_and_frieze(m),
        build_11_metro_pavilion_and_escalator(m),
        build_12_rooftop_mep_and_utilities(m),
    ]

    setup_daylight_and_render_settings()
    return objs


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Building 04: The Central Civic Athenaeum & Metro Pavilion")
    p.add_argument("--export-blend", type=str, default="", help="Save packed .blend to path")
    p.add_argument("--export-glb", type=str, default="", help="Export glTF 2.0 .glb to path")
    return p.parse_args(argv)


def main() -> None:
    args = parse_args()
    objs = build_athenaeum_metro()
    print(f"[bldg_04_athenaeum_metro] Built {len(objs)} architectural subsystems.")

    if args.export_blend:
        blend_path = Path(args.export_blend).resolve()
        blend_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
        print(f"[bldg_04_athenaeum_metro] Saved packed blend -> {blend_path}")

    if args.export_glb:
        glb_path = Path(args.export_glb).resolve()
        glb_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.ops.export_scene.gltf(
            filepath=str(glb_path),
            export_format="GLB",
            use_selection=True,
            export_apply=True,
            export_yup=True,
            export_materials="EXPORT",
        )
        print(f"[bldg_04_athenaeum_metro] Exported GLB -> {glb_path}")


if __name__ == "__main__":
    main()
