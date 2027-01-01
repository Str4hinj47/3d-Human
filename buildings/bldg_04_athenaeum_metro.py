#!/usr/bin/env python3
"""Building 04 — The Central Civic Athenaeum & Metro Pavilion.

Symmetrical Neoclassical-Modern Civic Landmark Pavilion raised on a 1.35m Granite
Stylobate, with 12.0m Monumental Granite Front Steps interwoven with a Code-Compliant
ADA Switchback Ramp (1:12, dual-height handrails), Full-Height Fluted Limestone Ashlar
Piers alternating with 11.0m Structural Glass Curtain Bays shaded by Angled Patinated
Bronze Brise-Soleil Fins, North-Facing Sawtooth Clerestory Skylights, Copper Standing-
Seam Roof & Parapet Crown, Civic Clock Tower with Carved Frieze, an Attached Metro
Pavilion with Escalator Canopy, and a Comprehensive Site with Portico & Colonnade,
Plaza Fountain, Public Art, Rooftop PV / Green Roof, Building Envelope Moldings,
Extended Streetscape, Interior Circulation & Stairways, Window Reveals & Glazing
Details, Sculptural Ornament & Cresting, Roof Structure & Framing, Plaza Paving
Inlays, Landscaping & Rain Gardens, Entrance Canopy & Door Hardware, Interior
Decorative Finishes & Lighting, Rooftop Mechanical Screening, Site Lighting &
Wayfinding, Entry Plaza Furnishings, Structural Foundations & Basement,
Clock Tower Interior & Bell Mechanism, Interior Reading Room Furniture,
Metro Pavilion Interior Details, Facade Carved Reliefs & Ornaments,
Rooftop Water Systems & Piping, and Site Infrastructure & Utilities —
36 subsystems total.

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
    m["limestone_plain"] = lib.textured_pbr(
        "Mat_Limestone_Plain",
        "limestone_ashlar_albedo.png",
        "limestone_ashlar_normal.png",
        "limestone_ashlar_roughness.png",
        normal_strength=0.95,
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
    m["sign_address"] = lib.textured_pbr(
        "Mat_Sign_Address_142", "sign_address_142.png", roughness_val=0.30, emission_strength=0.15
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
    m["pv_panel"] = lib.solid_pbr("Mat_Photovoltaic_Array", (0.06, 0.07, 0.10), roughness=0.28, metallic=0.30)
    m["sedum_green"] = lib.solid_pbr("Mat_Green_Roof_Sedum", (0.22, 0.38, 0.18), roughness=0.88, bump_noise_scale=42.0, bump_strength=0.06)
    m["marble_white"] = lib.solid_pbr("Mat_Marble_White", (0.86, 0.84, 0.80), roughness=0.18, bump_noise_scale=30.0, bump_strength=0.02)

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
    m["book_burgundy"] = lib.solid_pbr("Mat_Book_Burgundy", (0.35, 0.08, 0.18), roughness=0.70)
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
    m["emit_fountain"] = lib.solid_pbr(
        "Mat_Emit_Fountain_Water", (0.55, 0.72, 0.85), roughness=0.15, emission_color=(0.50, 0.70, 0.85), emission_strength=0.85
    )
    m["emit_pv_ind"] = lib.solid_pbr(
        "Mat_Emit_PV_Indicator", (0.10, 0.12, 0.14), roughness=0.20, emission_color=(0.40, 0.80, 0.50), emission_strength=2.0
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
    for tx, ty in [(0.0, -12.6), (8.0, -12.6), (-8.0, -12.6), (22.0, 9.0), (15.5, 9.0), (0.0, 11.0)]:
        sub.add_box((tx - 0.6, ty - 0.6, 0.02), (tx + 0.6, ty + 0.6, 0.05), m["tactile_iron"], uv_scale=0.8)

    # 4. Crosswalk striping across the plaza front roadway
    for cx in (-6.0, -2.0, 2.0, 6.0, 10.0, 14.0):
        sub.add_box((cx - 0.12, -17.4, 0.00), (cx + 0.12, -16.0, 0.03), m["sidewalk"], uv_scale=0.5)

    # 5. Stainless Bollards along the front edge & around the metro apron
    for bx in (-16.0, -13.0, -10.0, 10.0, 13.0, 16.0, 20.0, 24.0):
        sub.add_cylinder((bx, -15.6, 0.02), (bx, -15.6, 1.05), radius=0.07, mat=m["stainless"], segments=10)
    for bx in (19.8, 22.0, 24.2, 26.0):
        sub.add_cylinder((bx, 13.6, 0.02), (bx, 13.6, 1.05), radius=0.07, mat=m["stainless"], segments=10)

    # 6. Streetlamps with Outward Arms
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
    add_streetlamp(-16.0, 11.0)
    add_streetlamp(-12.0, 11.0)

    # 7. Tree Planters with Linden Trees + Ornamental Shrubs
    planters = [(-13.5, -11.0), (13.5, -11.0), (-13.5, 11.0), (22.5, 11.0), (22.5, 3.0), (-6.0, 11.0)]
    for px, py in planters:
        sub.add_box((px - 0.8, py - 0.8, 0.02), (px + 0.8, py + 0.8, 0.62), m["granite"], bevel=0.02)
        sub.add_box((px - 0.7, py - 0.7, 0.62), (px + 0.7, py + 0.7, 0.72), m["soil_mulch"])
        add_tree(sub, px, py, 0.72, 5.2, 1.35, m)
        for sx, sy in ((-0.55, -0.55), (0.55, 0.55), (-0.55, 0.55), (0.55, -0.55)):
            sub.add_oriented_box((px + sx, py + sy, 0.74), (0.5, 0.5, 0.34), mat=m["foliage_shrub"], yaw=sx * 0.7)

    # 8. Cedar Plaza Benches (expanded set)
    for bx, by, yaw in [(-8.5, -12.5, 0.0), (8.5, -12.5, 0.0), (-15.5, 11.5, math.pi / 2), (23.5, 11.5, -math.pi / 2),
                        (-16.5, 5.0, 0.0), (16.5, 5.0, 0.0), (-6.0, -9.0, math.pi / 2)]:
        sub.add_oriented_box((bx, by, 0.62), (2.2, 0.55, 0.08), mat=m["cedar"], yaw=yaw, bevel=0.01)
        sub.add_oriented_box((bx, by + (0.28 if yaw == 0 else 0.0), 0.95), (2.2, 0.08, 0.55), mat=m["cedar"], yaw=yaw, bevel=0.01)
        for lx_off in (-0.9, 0.9):
            sub.add_oriented_box((bx + (lx_off if yaw == 0 else 0.0), by + (0.0 if yaw == 0 else lx_off), 0.30), (0.08, 0.08, 0.62), mat=m["bronze_dark"], yaw=yaw)

    # 9. Civic Flagpole at the plaza front-right
    fx, fy = 7.6, -13.2
    sub.add_cylinder((fx, fy, 0.02), (fx, fy, 12.5), radius=0.075, mat=m["stainless"], segments=10)
    sub.add_cylinder((fx, fy, 12.5), (fx, fy, 12.9), radius=0.11, mat=m["brass"], segments=10)
    sub.add_box((fx + 0.05, fy, 10.2), (fx + 1.9, fy + 1.2, 11.4), m["flag_red"], bevel=0.01)
    sub.add_cylinder((fx, fy, 0.02), (fx, fy, 0.30), radius=0.24, mat=m["bronze_dark"], segments=10)
    # Second flagpole at the left plaza corner
    fx2, fy2 = -7.6, -13.2
    sub.add_cylinder((fx2, fy2, 0.02), (fx2, fy2, 11.0), radius=0.07, mat=m["stainless"], segments=10)
    sub.add_cylinder((fx2, fy2, 11.0), (fx2, fy2, 11.35), radius=0.10, mat=m["brass"], segments=10)
    sub.add_box((fx2 + 0.05, fy2, 9.0), (fx2 + 1.7, fy2 + 1.1, 10.0), m["flag_red"], bevel=0.01)
    sub.add_cylinder((fx2, fy2, 0.02), (fx2, fy2, 0.28), radius=0.22, mat=m["bronze_dark"], segments=10)

    # 10. Bike racks (stainless hoop style) along the front edge
    for bx in (-12.0, -4.0, 4.0, 12.0, 20.0):
        sub.add_cylinder((bx, -15.2, 0.02), (bx, -15.2, 0.75), radius=0.22, mat=m["stainless"], segments=10)
        sub.add_cylinder((bx, -14.6, 0.02), (bx, -14.6, 0.75), radius=0.22, mat=m["stainless"], segments=10)

    # 11. Trash receptacles with bronze lids
    for tx, ty in [(-10.0, -14.5), (10.0, -14.5), (24.5, 12.0)]:
        sub.add_cylinder((tx, ty, 0.02), (tx, ty, 0.95), radius=0.22, mat=m["bronze_dark"], segments=10)
        sub.add_cylinder((tx, ty, 0.95), (tx, ty, 1.02), radius=0.24, mat=m["bronze_dark"], segments=10)

    # 12. Plaza paver inlay: marble star pattern at the steps approach
    sub.add_cylinder((0.0, -14.5, 0.03), (0.0, -14.5, 0.06), radius=1.2, mat=m["marble_white"], segments=16)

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

    # 6. Fluted pilasters on the stylobate front face (-Y), 4 evenly spaced
    for fx in (-9.0, -3.0, 3.0, 9.0):
        sub.add_box((fx - 0.30, -8.08, 0.35), (fx + 0.30, -7.60, 1.30), m["granite"], uv_scale=0.8, bevel=0.01)
        # Fluting grooves (3 vertical recessed lines per pilaster)
        for k in (-1, 0, 1):
            sub.add_box((fx + k * 0.08 - 0.02, -8.06, 0.38), (fx + k * 0.08 + 0.02, -7.98, 1.27), m["bronze_dark"], uv_scale=0.4)

    # 7. Stepped base courses on the rear (+Y) face
    sub.add_box((-13.6, 10.6, 0.0), (13.6, 10.9, 0.12), m["granite"], uv_scale=1.8, bevel=0.01)
    sub.add_box((-13.7, 10.9, 0.12), (13.7, 11.1, 0.22), m["granite"], uv_scale=1.8, bevel=0.01)

    return sub.build_object()


# ==============================================================================
# 03 — MONUMENTAL STEPS & ADA RAMP
# ==============================================================================

def build_03_monumental_steps_and_ada_ramp(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("03_Monumental_Steps_And_ADA_Ramp")

    # 1. Monumental Granite Front Steps: 12.0m wide (X in [-6, 6]), 9 risers x 0.15m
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
        # Tread seat ledge detail
        sub.add_box((-6.0, y1 - 0.01, z1), (6.0, y1, z1 + 0.015), m["granite"], uv_scale=1.0)
    # Step side wing walls (granite) flanking the steps to the stylobate
    sub.add_box((-6.0, -8.0, 0.0), (-6.6, -14.0, 1.35), m["granite"], uv_scale=1.5, bevel=0.01)
    sub.add_box((6.0, -8.0, 0.0), (6.6, -14.0, 1.35), m["granite"], uv_scale=1.5, bevel=0.01)
    # Bronze cap on wing walls
    sub.add_box((-6.6, -8.0, 1.35), (-6.0, -14.0, 1.42), m["bronze_dark"], uv_scale=0.8)
    sub.add_box((6.0, -8.0, 1.35), (6.6, -14.0, 1.42), m["bronze_dark"], uv_scale=0.8)

    # 2. ADA Switchback Ramp (1:12)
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
    sub.add_box((17.0, -6.9, 0.675), (18.5, -4.9, 0.855), m["sidewalk"], uv_scale=1.6)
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
    sub.add_box((13.0, 2.2, 1.35), (18.5, 4.2, 1.53), m["granite"], uv_scale=1.6, bevel=0.01)

    # 3. Ramp side curbs
    sub.add_box((15.0, -6.9, 0.02), (15.1, -14.0, 0.88), m["granite"], uv_scale=1.0)
    sub.add_box((17.0, -6.9, 0.02), (17.1, -14.0, 0.88), m["granite"], uv_scale=1.0)
    sub.add_box((18.5, -6.9, 0.675), (18.6, -4.9, 1.56), m["granite"], uv_scale=1.0)
    sub.add_box((20.5, -6.9, 0.675), (20.6, 3.2, 1.56), m["granite"], uv_scale=1.0)

    # 4. Dual-height (900mm / 700mm) brushed-stainless handrails on both sides of each run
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
    for h in (0.90, 0.70):
        sub.add_pipe_run([(17.0, -6.7, 0.855 + h), (18.5, -6.7, 0.855 + h)], radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        sub.add_pipe_run([(17.0, -5.1, 0.855 + h), (18.5, -5.1, 0.855 + h)], radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        sub.add_pipe_run([(13.0, 2.4, 1.53 + h), (18.5, 2.4, 1.53 + h)], radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
        sub.add_pipe_run([(13.0, 4.0, 1.53 + h), (18.5, 4.0, 1.53 + h)], radius=0.028, mat=m["stainless"], segments=8, elbow_collar=False)
    for x_edge in (13.0, 17.0, 18.5):
        sub.add_cylinder((x_edge, -6.7, 0.855), (x_edge, -6.7, 1.755), radius=0.03, mat=m["stainless"], segments=8)
        sub.add_cylinder((x_edge, 2.4, 1.53), (x_edge, 2.4, 2.43), radius=0.03, mat=m["stainless"], segments=8)

    # 5. Bronze step edge light strips along the step tops
    sub.add_box((-6.0, -8.6, 1.29), (6.0, -8.0, 1.34), m["emit_led_strip"], uv_scale=0.8)

    # 6. Ramp tactile paving bands at ramp head & landings
    sub.add_box((14.4, -14.0, 0.03), (15.6, -13.2, 0.06), m["tactile_iron"], uv_scale=0.8)
    sub.add_box((18.5, -6.9, 0.705), (18.5, -4.9, 0.735), m["tactile_iron"], uv_scale=0.8)

    return sub.build_object()


# ==============================================================================
# 04 — LIMESTONE ASHLAR PIERS
# ==============================================================================

def build_04_limestone_ashlar_piers(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("04_Limestone_Ashlar_Piers")

    z_base, z_top = 1.35, 13.5
    p_depth = 0.7
    cap_depth = 0.8

    # Front (-Y) facade piers at Y = -8
    front_piers = [(-11.7, -8.3), (-5.3, -2.3), (2.3, 5.3), (8.3, 11.7)]
    for x0, x1 in front_piers:
        sub.add_box((x0, -8.0 - p_depth, z_base), (x1, -8.0, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((x0 - 0.08, -8.0 - cap_depth, z_base), (x1 + 0.08, -8.0, 2.40), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((x0 - 0.08, -8.0 - cap_depth, 12.40), (x1 + 0.08, -8.0, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        # Fluting on each pier (vertical recessed grooves)
        n_flutes = 4
        for k in range(n_flutes):
            fx = x0 + (x1 - x0) * (k + 0.5) / n_flutes
            sub.add_box((fx - 0.02, -8.0 - p_depth + 0.05, 2.6), (fx + 0.02, -7.95, 12.3), m["bronze_dark"], uv_scale=0.3)

    # Back (+Y) facade piers at Y = 8
    for x0, x1 in front_piers:
        sub.add_box((x0, 8.0, z_base), (x1, 8.0 + p_depth, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((x0 - 0.08, 8.0, z_base), (x1 + 0.08, 8.0 + cap_depth, 2.40), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((x0 - 0.08, 8.0, 12.40), (x1 + 0.08, 8.0 + cap_depth, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        for k in range(4):
            fx = x0 + (x1 - x0) * (k + 0.5) / 4
            sub.add_box((fx - 0.02, 7.95, 2.6), (fx + 0.02, 8.0 + p_depth - 0.05, 12.3), m["bronze_dark"], uv_scale=0.3)

    # Side (+X) facade piers at X = 11
    side_piers = [(-8.7, -5.3), (-1.3, 1.3), (5.3, 8.7)]
    for y0, y1 in side_piers:
        sub.add_box((11.0, y0, z_base), (11.0 + p_depth, y1, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((11.0, y0 - 0.08, z_base), (11.0 + cap_depth, y1 + 0.08, 2.40), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((11.0, y0 - 0.08, 12.40), (11.0 + cap_depth, y1 + 0.08, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        for k in range(3):
            fy = y0 + (y1 - y0) * (k + 0.5) / 3
            sub.add_box((11.05, fy - 0.02, 2.6), (11.0 + p_depth - 0.05, fy + 0.02, 12.3), m["bronze_dark"], uv_scale=0.3)

    # Side (-X) facade piers at X = -11
    for y0, y1 in side_piers:
        sub.add_box((-11.0 - p_depth, y0, z_base), (-11.0, y1, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((-11.0 - cap_depth, y0 - 0.08, z_base), (-11.0, y1 + 0.08, 2.40), m["limestone"], uv_scale=1.6, bevel=0.01)
        sub.add_box((-11.0 - cap_depth, y0 - 0.08, 12.40), (-11.0, y1 + 0.08, z_top), m["limestone"], uv_scale=1.6, bevel=0.01)
        for k in range(3):
            fy = y0 + (y1 - y0) * (k + 0.5) / 3
            sub.add_box((-11.0 - p_depth + 0.05, fy - 0.02, 2.6), (-10.95, fy + 0.02, 12.3), m["bronze_dark"], uv_scale=0.3)

    # Fluted corner pilasters on the clock tower shaft
    for (x0, y0, x1, y1) in [(-3.15, -6.35, -2.85, -6.05), (2.85, -6.35, 3.15, -6.05),
                             (-3.15, 0.25, -2.85, 0.55), (2.85, 0.25, 3.15, 0.55)]:
        sub.add_box((x0, y0, 13.5), (x1, y1, 22.0), m["limestone"], uv_scale=1.2, bevel=0.01)
        for k in range(3):
            fy = y0 + (y1 - y0) * (k + 0.5) / 3
            sub.add_box((x0 + 0.01, fy - 0.02, 13.6), (x1 - 0.01, fy + 0.02, 21.9), m["bronze_dark"], uv_scale=0.3)

    # Interior panel bands between piers (limestone spandrel)
    for x0, x1 in [(-8.3, -5.3), (5.3, 8.3)]:
        sub.add_box((x0, -7.95, 2.40), (x1, -7.7, 2.55), m["limestone_plain"], uv_scale=1.0)
        sub.add_box((x0, -7.95, 12.40), (x1, -7.7, 12.55), m["limestone_plain"], uv_scale=1.0)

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
    if face == "front":
        sub.add_box((x0, y0 - 0.07, z_glass0), (x1, y0 + 0.05, z_glass1), glass, uv_scale=1.0)
        mull_y0, mull_y1 = y0 - 0.10, y0 + 0.02
    elif face == "back":
        sub.add_box((x0, y1 - 0.05, z_glass0), (x1, y1 + 0.07, z_glass1), glass, uv_scale=1.0)
        mull_y0, mull_y1 = y1 - 0.02, y1 + 0.10
    elif face == "right":
        sub.add_box((x0 - 0.05, y0, z_glass0), (x0 + 0.07, y1, z_glass1), glass, uv_scale=1.0)
        mull_y0, mull_y1 = x0 - 0.10, x0 + 0.02
    else:
        sub.add_box((x1 - 0.07, y0, z_glass0), (x1 + 0.05, y1, z_glass1), glass, uv_scale=1.0)
        mull_y0, mull_y1 = x1 - 0.02, x1 + 0.10

    if face in ("front", "back"):
        span = x1 - x0
        n_mull = max(2, int(round(span / 1.5)))
        for k in range(n_mull + 1):
            mx = x0 + span * k / n_mull
            sub.add_box((mx - 0.04, mull_y0, z_glass0), (mx + 0.04, mull_y1, z_glass1), m["steel_struct"], uv_scale=0.8)
        for zt in (4.5, 7.5, 10.5):
            sub.add_box((x0, mull_y0, zt - 0.05), (x1, mull_y1, zt + 0.05), m["steel_struct"], uv_scale=0.8)
        sub.add_box((x0, mull_y0, z_glass1 - 0.10), (x1, mull_y1, z_glass1), m["steel_struct"], uv_scale=0.8)
        sub.add_box((x0, mull_y0, z_glass0), (x1, mull_y1, z_glass0 + 0.10), m["steel_struct"], uv_scale=0.8)
        # Storefront sill at the base
        sub.add_box((x0, mull_y0, z_glass0 - 0.05), (x1, mull_y1, z_glass0 + 0.05), m["bronze_dark"], uv_scale=0.8)
        # Mullion caps at top
        for k in range(n_mull + 1):
            mx = x0 + span * k / n_mull
            sub.add_box((mx - 0.05, mull_y0, z_glass1 - 0.02), (mx + 0.05, mull_y1, z_glass1 + 0.02), m["bronze_dark"], uv_scale=0.5)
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
        sub.add_box((mull_y0, y0, z_glass0 - 0.05), (mull_y1, y1, z_glass0 + 0.05), m["bronze_dark"], uv_scale=0.8)
        for k in range(n_mull + 1):
            my = y0 + span * k / n_mull
            sub.add_box((mull_y0, my - 0.05, z_glass1 - 0.02), (mull_y1, my + 0.05, z_glass1 + 0.02), m["bronze_dark"], uv_scale=0.5)


def build_05_glass_curtain_bays_and_mullions(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("05_Glass_Curtain_Bays_And_Mullions")

    z_g0, z_g1 = 2.50, 13.50

    # Front (-Y) facade bays
    _glass_bay(sub, -8.3, -5.3, -8.0, -7.9, z_g0, z_g1, m, "front")
    _glass_bay(sub, 5.3, 8.3, -8.0, -7.9, z_g0, z_g1, m, "front")
    _glass_bay(sub, -2.3, 2.3, -8.0, -7.9, 5.50, z_g1, m, "front")
    # Bronze monumental double entrance doors
    sub.add_box((-1.4, -8.06, 1.35), (-0.05, -7.92, 5.50), m["bronze_dark"], uv_scale=1.0, bevel=0.01)
    sub.add_box((0.05, -8.06, 1.35), (1.4, -7.92, 5.50), m["bronze_dark"], uv_scale=1.0, bevel=0.01)
    # Door panel fluting
    for dx in (-1.3, -0.8, 0.8, 1.3):
        sub.add_box((dx - 0.02, -8.05, 1.4), (dx + 0.02, -7.95, 5.4), m["bronze_dark"], uv_scale=0.3)
    # Glass insets in the doors
    for dx0, dx1 in [(-1.25, -0.20), (0.20, 1.25)]:
        sub.add_box((dx0, -8.03, 2.2), (dx1, -7.95, 4.9), m["glass_entrance"], uv_scale=0.8)
    # Bronze entrance canopy above the doors
    sub.add_box((-2.6, -8.75, 5.60), (2.6, -7.90, 6.30), m["bronze_dark"], uv_scale=1.0, bevel=0.01)
    for cx in (-2.2, 2.2):
        sub.add_cylinder((cx, -8.6, 1.35), (cx, -8.6, 5.60), radius=0.07, mat=m["steel_struct"], segments=8)
    # Address sign above the entrance canopy
    sub.add_oriented_box((0.0, -8.82, 5.95), (3.0, 0.12, 0.50), mat=m["sign_address"], yaw=0.0, fit_uv_front=True)

    # Back (+Y) facade bays
    _glass_bay(sub, -8.3, -5.3, 7.9, 8.0, z_g0, z_g1, m, "back")
    _glass_bay(sub, -2.3, 2.3, 7.9, 8.0, z_g0, z_g1, m, "back")
    _glass_bay(sub, 5.3, 8.3, 7.9, 8.0, z_g0, z_g1, m, "back")

    # Side (+X) and (-X) facade bays
    _glass_bay(sub, 11.0, 11.1, -5.3, -1.3, z_g0, z_g1, m, "right")
    _glass_bay(sub, 11.0, 11.1, 1.3, 5.3, z_g0, z_g1, m, "right")
    _glass_bay(sub, -11.1, -11.0, -5.3, -1.3, z_g0, z_g1, m, "left")
    _glass_bay(sub, -11.1, -11.0, 1.3, 5.3, z_g0, z_g1, m, "left")

    # Interior blinds behind the glass (subtle celadon slats on upper floors)
    for x0, x1 in [(-8.0, -5.6), (5.6, 8.0)]:
        for z_bl in (7.6, 10.6):
            sub.add_box((x0, -7.88, z_bl), (x1, -7.75, z_bl + 0.8), m["celadon_glass"], uv_scale=0.6)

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

    # Front (-Y) facade fins: more fins for richer shading
    front_fins = [(-6.8, 1.0), (-4.8, 1.0), (-2.8, 1.0), (-0.8, 1.0), (1.2, 1.0), (3.2, 1.0), (5.2, 1.0), (6.8, 1.0)]
    for fx, fw in front_fins:
        sub.add_oriented_box((fx, -9.34, 7.5), (fw, 0.08, 10.0), mat=m["copper"], rot_matrix=rot_x, bevel=0.005)
        # Fin support bracket at mid-height
        sub.add_box((fx - 0.03, -9.20, 7.4), (fx + fw + 0.03, -9.10, 7.6), m["steel_struct"], uv_scale=0.4)
    sub.add_box((-8.3, -8.06, z_f1 - 0.10), (8.3, -7.94, z_f1 + 0.04), m["bronze_dark"], uv_scale=1.0)
    sub.add_box((-8.3, -8.06, z_f0 - 0.04), (8.3, -7.94, z_f0 + 0.10), m["bronze_dark"], uv_scale=1.0)

    # Side (+X) facade fins
    rot_y = Matrix.Rotation(tilt, 4, "Y")
    for fy, fw in [(-3.3, 1.0), (-1.1, 1.0), (1.1, 1.0), (3.3, 1.0)]:
        sub.add_oriented_box((11.94, fy, 7.5), (0.08, fw, 10.0), mat=m["copper"], rot_matrix=rot_y, bevel=0.005)
        sub.add_box((11.80, fy - 0.03, 7.4), (11.90, fy + fw + 0.03, 7.6), m["steel_struct"], uv_scale=0.4)
    # Side (-X) facade fins
    rot_y2 = Matrix.Rotation(math.pi + tilt, 4, "Y")
    for fy, fw in [(-3.3, 1.0), (-1.1, 1.0), (1.1, 1.0), (3.3, 1.0)]:
        sub.add_oriented_box((-11.94, fy, 7.5), (0.08, fw, 10.0), mat=m["copper"], rot_matrix=rot_y2, bevel=0.005)
        sub.add_box((-11.90, fy - 0.03, 7.4), (-11.80, fy + fw + 0.03, 7.6), m["steel_struct"], uv_scale=0.4)
    for sx, sy0, sy1 in [(11.06, -5.3, -1.3), (11.06, 1.3, 5.3), (-11.06, -5.3, -1.3), (-11.06, 1.3, 5.3)]:
        sub.add_box((sx, sy0, z_f1 - 0.10), (sx + 0.12 if sx > 0 else sx - 0.12, sy1, z_f1 + 0.04), m["bronze_dark"], uv_scale=1.0)
        sub.add_box((sx, sy0, z_f0 - 0.04), (sx + 0.12 if sx > 0 else sx - 0.12, sy1, z_f0 + 0.10), m["bronze_dark"], uv_scale=1.0)

    return sub.build_object()


# ==============================================================================
# 07 — INTERIOR READING ROOMS & STACKS
# ==============================================================================

def build_07_interior_reading_rooms_and_stacks(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("07_Interior_Reading_Rooms_And_Stacks")

    # 1. Floor slabs at Z = 1.35, 4.5, 7.5, 10.5
    for z_f in (1.35, 4.5, 7.5, 10.5):
        sub.add_box((-10.6, -7.6, z_f - 0.20), (10.6, 7.6, z_f), m["terrazzo"], uv_scale=2.0)

    # 2. Ceiling coffer emitters on each upper floor
    for z_f in (4.5, 7.5, 10.5):
        for cx, cy in [(-5.0, -3.0), (0.0, -3.0), (5.0, -3.0), (-5.0, 3.0), (0.0, 3.0), (5.0, 3.0)]:
            sub.add_box((cx - 0.7, cy - 0.7, z_f + 2.6), (cx + 0.7, cy + 0.7, z_f + 2.75), m["emit_hall"], uv_scale=0.8)
            # Pendant light rod
            sub.add_cylinder((cx, cy, z_f + 2.75), (cx, cy, z_f + 3.2), radius=0.03, mat=m["bronze_dark"], segments=6)

    # 3. Book stacks along the perimeter walls
    book_colors = [m["book_navy"], m["book_maroon"], m["book_green"], m["book_mustard"], m["book_burgundy"]]

    def add_stack(x0, x1, y_wall, depth, z0, z1, facing) -> None:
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
        z_top = z0 + (z1 - z0) * n_shelf / (n_shelf + 1)
        if facing in ("-y", "+y"):
            n_books = 10
            for k in range(n_books):
                bx = x0 + 0.15 + (x1 - x0 - 0.3) * k / (n_books - 1)
                sub.add_box((bx - 0.07, shelf_y - 0.02, z_top), (bx + 0.07, shelf_y + 0.16, z_top + 0.26), book_colors[k % 5], uv_scale=0.5)
        else:
            n_books = 10
            for k in range(n_books):
                by = y_wall[0] + 0.15 + (y_wall[1] - y_wall[0] - 0.3) * k / (n_books - 1)
                sub.add_box((shelf_y - 0.02, by - 0.07, z_top), (shelf_y + 0.16, by + 0.07, z_top + 0.26), book_colors[k % 5], uv_scale=0.5)

    # Stacks on floors 1 & 2 along the -Y and +Y walls (expanded)
    for z0, z1 in [(1.55, 4.30), (4.70, 7.45)]:
        add_stack(-10.2, -6.0, -7.55, 0.55, z0, z1, "-y")
        add_stack(-3.0, 3.0, -7.55, 0.55, z0, z1, "-y")
        add_stack(6.0, 10.2, -7.55, 0.55, z0, z1, "-y")
        add_stack(-10.2, -6.0, 7.55, 0.55, z0, z1, "+y")
        add_stack(-3.0, 3.0, 7.55, 0.55, z0, z1, "+y")
        add_stack(6.0, 10.2, 7.55, 0.55, z0, z1, "+y")
    add_stack(10.45, 10.9, (-7.55, -4.0), 0.55, 4.70, 7.45, "+x")
    add_stack(10.45, 10.9, (4.0, 7.55), 0.55, 4.70, 7.45, "+x")
    add_stack(-10.9, -10.45, (-7.55, -4.0), 0.55, 4.70, 7.45, "-x")
    add_stack(-10.9, -10.45, (4.0, 7.55), 0.55, 4.70, 7.45, "-x")

    # 4. Reading tables in the central hall (floors 1 & 2) — expanded
    def add_table(tx, ty, z_top) -> None:
        sub.add_box((tx - 0.9, ty - 0.45, z_top - 0.08), (tx + 0.9, ty + 0.45, z_top), m["oak_floor"], uv_scale=1.0, bevel=0.01)
        for lx, ly in [(-0.75, -0.30), (0.75, -0.30), (-0.75, 0.30), (0.75, 0.30)]:
            sub.add_box((tx + lx - 0.04, ty + ly - 0.04, z_top - 0.75), (tx + lx + 0.04, ty + ly + 0.04, z_top - 0.08), m["bronze_dark"], uv_scale=0.5)
        # Table lamp
        sub.add_cylinder((tx, ty, z_top), (tx, ty, z_top + 0.3), radius=0.06, mat=m["bronze_dark"], segments=8)
        sub.add_box((tx - 0.1, ty - 0.1, z_top + 0.3), (tx + 0.1, ty + 0.1, z_top + 0.42), m["emit_soft"], uv_scale=0.3)

    for tx, ty in [(-4.5, 0.0), (4.5, 0.0), (0.0, 4.0), (-4.5, 4.0), (4.5, 4.0), (-4.5, -3.5), (4.5, -3.5)]:
        add_table(tx, ty, 2.30)
    for tx, ty in [(-4.5, -2.0), (4.5, -2.0), (0.0, 4.8), (-4.5, 2.0), (4.5, 2.0)]:
        add_table(tx, ty, 5.45)

    # 5. Central stair core (straight flight along the +Y wall)
    for i in range(10):
        z0 = 1.35 + 0.315 * i
        z1 = 1.35 + 0.315 * (i + 1)
        y0 = 6.9 - 0.28 * i
        y1 = 6.9 - 0.28 * (i + 1)
        sub.add_box((-1.2, y1, z0), (1.2, y0, z1), m["terrazzo"], uv_scale=1.0)
    sub.add_pipe_run([(-1.25, 7.0, 1.7), (-1.25, 7.0, 4.5)], radius=0.03, mat=m["stainless"], segments=8)
    sub.add_pipe_run([(1.25, 6.62, 1.7), (1.25, 6.62, 4.5)], radius=0.03, mat=m["stainless"], segments=8)
    # Stair balusters
    for i in range(5):
        z_b = 1.7 + 0.315 * (i * 2)
        sub.add_cylinder((-1.25, 7.0, z_b), (-1.25, 7.0, z_b + 0.7), radius=0.02, mat=m["stainless"], segments=6)
        sub.add_cylinder((1.25, 6.62, z_b), (1.25, 6.62, z_b + 0.7), radius=0.02, mat=m["stainless"], segments=6)

    # 6. Upper reading room under the sawtooth (floor 3) with warm ambient
    for cx, cy in [(-4.0, 3.0), (0.0, 3.0), (4.0, 3.0)]:
        sub.add_box((cx - 0.8, cy - 0.4, 10.7), (cx + 0.8, cy + 0.4, 10.78), m["oak_floor"], uv_scale=1.0, bevel=0.01)
    for cx, cy in [(-4.0, 5.5), (0.0, 5.5), (4.0, 5.5)]:
        sub.add_box((cx - 0.7, cy - 0.7, 12.9), (cx + 0.7, cy + 0.7, 13.05), m["emit_soft"], uv_scale=0.8)

    # 7. Study carrels along the side walls (floor 2)
    for sx in (-6.0, 0.0, 6.0):
        sub.add_box((sx - 0.4, -7.4, 5.5), (sx + 0.4, -6.8, 7.3), m["oak_floor"], uv_scale=1.0, bevel=0.01)
        sub.add_box((sx - 0.4, -6.8, 7.3), (sx + 0.4, -6.6, 7.4), m["bronze_dark"], uv_scale=0.5)
        sub.add_box((sx - 0.3, -7.35, 7.35), (sx + 0.3, -7.15, 7.5), m["emit_soft"], uv_scale=0.3)

    return sub.build_object()


# ==============================================================================
# 08 — SAWTOOTH CLERSTORY ROOF  (FIXED: proper prism geometry + aligned mullions)
# ==============================================================================

def build_08_sawtooth_clerestory_roof(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("08_Sawtooth_Clerestory_Roof")

    # North-facing sawtooth: ridges run in +X, panels face +Y (north).
    # Each tooth: glazed panel from eave (Y=-1.2, Z=13.70) to ridge (Y=+1.2, Z=15.26).
    # Built as a proper prism so the glass panel, mullions, ridge cap, and eave
    # flashing all share the exact eave/ridge coordinates — no rotation misalignment.
    tooth_w = 2.2
    tooth_xs = [-9.0, -4.5, 0.0, 4.5, 9.0]
    eave_y, ridge_y = -1.20, 1.20
    eave_z, ridge_z = 13.70, 15.26

    # Panel direction (eave -> ridge) and outward normal (+Y/north)
    len_dir = Vector((0.0, ridge_y - eave_y, ridge_z - eave_z))
    panel_len = len_dir.length
    len_dir_n = len_dir.normalized()
    x_axis = Vector((1.0, 0.0, 0.0))
    # outward normal = cross(x_axis, len_dir_n) reversed to face +Y
    norm = x_axis.cross(len_dir_n)
    if norm.y < 0:
        norm = -norm
    norm = norm.normalized()
    thickness = 0.08

    for tx in tooth_xs:
        eave_pt = Vector((tx, eave_y, eave_z))
        ridge_pt = Vector((tx, ridge_y, ridge_z))

        # 1. Glazed panel — thin slab prism from eave to ridge, outward face on +Y side
        profile = [
            (-tooth_w / 2, 0.0),
            (tooth_w / 2, 0.0),
            (tooth_w / 2, thickness),
            (-tooth_w / 2, thickness),
        ]
        sub.add_prism(
            profile,
            origin=eave_pt,
            axis_u=x_axis,
            axis_v=norm,
            axis_w=len_dir_n,
            length=panel_len,
            mat=m["glass_curtain"],
            uv_scale=1.0,
        )

        # 2. Steel mullion bars — placed exactly on the panel surface (outer face)
        #    running eave->ridge, at 3 X positions across the panel width
        for k in (-1, 0, 1):
            mx = tx + k * tooth_w / 3.0
            m_pt0 = Vector((mx, eave_y, eave_z)) + norm * (thickness * 0.5)
            m_pt1 = Vector((mx, ridge_y, ridge_z)) + norm * (thickness * 0.5)
            sub.add_cylinder(m_pt0, m_pt1, radius=0.03, mat=m["steel_struct"], segments=8)

        # 3. Horizontal mullion at mid-panel height (across X, following the tilt)
        mid_t = 0.5
        mid_pt = Vector((tx, eave_y + (ridge_y - eave_y) * mid_t, eave_z + (ridge_z - eave_z) * mid_t))
        h_pt0 = Vector((tx - tooth_w / 2, mid_pt.y, mid_pt.z)) + norm * (thickness * 0.5)
        h_pt1 = Vector((tx + tooth_w / 2, mid_pt.y, mid_pt.z)) + norm * (thickness * 0.5)
        sub.add_cylinder(h_pt0, h_pt1, radius=0.025, mat=m["steel_struct"], segments=8)

        # 4. Solid back wall at the ridge (limestone)
        sub.add_box((tx - tooth_w / 2, ridge_y, 13.70), (tx + tooth_w / 2, ridge_y + 0.15, ridge_z), m["limestone_plain"], uv_scale=1.0, bevel=0.01)
        # 5. Ridge cap (copper)
        sub.add_box((tx - tooth_w / 2 - 0.05, ridge_y + 0.15, ridge_z), (tx + tooth_w / 2 + 0.05, ridge_y + 0.30, ridge_z + 0.08), m["copper"], uv_scale=0.8)
        # 6. Eave flashing (copper) at the roof edge
        sub.add_box((tx - tooth_w / 2 - 0.05, eave_y - 0.15, 13.68), (tx + tooth_w / 2 + 0.05, eave_y, 13.95), m["copper"], uv_scale=0.8)

        # 7. Ridge beam connecting teeth (steel)
        sub.add_cylinder(
            Vector((tx - tooth_w / 2 - 0.1, ridge_y + 0.22, ridge_z + 0.04)),
            Vector((tx + tooth_w / 2 + 0.1, ridge_y + 0.22, ridge_z + 0.04)),
            radius=0.04, mat=m["steel_struct"], segments=8,
        )

    return sub.build_object()


# ==============================================================================
# 09 — COPPER ROOF & PARAPET CROWN
# ==============================================================================

def build_09_copper_roof_and_parapet_crown(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("09_Copper_Roof_And_Parapet_Crown")

    # 1. Copper standing-seam roof slab
    sub.add_box((-11.0, -8.0, 13.50), (11.0, 8.0, 13.72), m["copper"], uv_scale=2.0, bevel=0.01)
    sub.add_box((-11.0, 0.35, 13.72), (11.0, 0.6, 13.90), m["copper"], uv_scale=1.5)

    # 2. Parapet walls around the roof perimeter
    sub.add_box((-11.0, -8.0, 13.72), (11.0, -7.7, 14.30), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-11.0, 7.7, 13.72), (11.0, 8.0, 14.30), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-11.0, -8.0, 13.72), (-10.7, 8.0, 14.30), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((10.7, -8.0, 13.72), (11.0, 8.0, 14.30), m["limestone"], uv_scale=1.5, bevel=0.01)

    # 3. Copper coping caps on the parapets
    sub.add_box((-11.1, -8.1, 14.30), (11.1, -7.7, 14.48), m["copper"], uv_scale=1.5)
    sub.add_box((-11.1, 7.7, 14.30), (11.1, 8.1, 14.48), m["copper"], uv_scale=1.5)
    sub.add_box((-11.1, -8.1, 14.30), (-10.6, 8.1, 14.48), m["copper"], uv_scale=1.5)
    sub.add_box((10.6, -8.1, 14.30), (11.1, 8.1, 14.48), m["copper"], uv_scale=1.5)

    # 4. Concealed perimeter box gutters behind the parapets
    sub.add_box((-10.9, -8.0, 13.78), (10.9, -7.75, 13.98), m["steel_struct"], uv_scale=1.0)
    sub.add_box((-10.9, 7.75, 13.78), (10.9, 8.0, 13.98), m["steel_struct"], uv_scale=1.0)
    sub.add_box((-10.9, -8.0, 13.78), (-10.75, 8.0, 13.98), m["steel_struct"], uv_scale=1.0)
    sub.add_box((10.75, -8.0, 13.78), (10.9, 8.0, 13.98), m["steel_struct"], uv_scale=1.0)

    # 5. Standing-seam ribs on the roof (vertical copper seams every 2m)
    for sx in range(-10, 11, 2):
        sub.add_box((sx - 0.03, -7.9, 13.72), (sx + 0.03, 7.9, 13.78), m["copper"], uv_scale=0.3)

    # 6. Roof access hatch (steel with glass dome)
    sub.add_cylinder((-6.0, 4.0, 13.72), (-6.0, 4.0, 13.95), radius=0.4, mat=m["steel_struct"], segments=12)
    sub.add_cylinder((-6.0, 4.0, 13.95), (-6.0, 4.0, 14.15), radius=0.35, mat=m["glass_curtain"], segments=12)

    # 7. Dormer window on the south roof slope
    sub.add_box((-2.0, -7.5, 13.72), (0.0, -6.8, 14.20), m["limestone_plain"], uv_scale=1.0, bevel=0.01)
    sub.add_box((-1.8, -7.4, 13.85), (-0.2, -6.9, 14.05), m["glass_curtain"], uv_scale=0.8)
    sub.add_box((-1.8, -7.45, 14.05), (-0.2, -6.95, 14.12), m["copper"], uv_scale=0.5)

    return sub.build_object()


# ==============================================================================
# 10 — CIVIC CLOCK TOWER & FRIESE
# ==============================================================================

def build_10_civic_clock_tower_and_frieze(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("10_Civic_Clock_Tower_And_Frieze")

    # 1. Tower shaft (limestone)
    sub.add_box((-3.0, -6.5, 13.5), (3.0, 0.5, 22.0), m["limestone"], uv_scale=1.6, bevel=0.01)
    sub.add_box((-3.2, -6.7, 13.5), (3.2, 0.7, 14.6), m["limestone"], uv_scale=1.6, bevel=0.01)
    sub.add_box((-3.25, -6.75, 21.2), (3.25, 0.75, 22.0), m["limestone"], uv_scale=1.6, bevel=0.01)

    # 1b. Tower window openings (recessed dark panels with glass) on all 4 faces
    for (x0, y0, x1, y1, face) in [
        (-0.8, -6.45, 0.8, -6.15, "front"),
        (-0.8, 0.25, 0.8, 0.55, "back"),
        (-2.65, -0.6, -2.35, 0.6, "left"),
        (2.35, -0.6, 2.65, 0.6, "right"),
    ]:
        if face == "front":
            sub.add_box((x0, y0 - 0.02, 15.0), (x1, y1 + 0.02, 20.5), m["plaster_warm"], uv_scale=0.8)
            sub.add_box((x0 + 0.05, y0, 15.1), (x1 - 0.05, y1, 20.4), m["glass_curtain"], uv_scale=0.5)
        elif face == "back":
            sub.add_box((x0, y0 - 0.02, 15.0), (x1, y1 + 0.02, 20.5), m["plaster_warm"], uv_scale=0.8)
            sub.add_box((x0 + 0.05, y0, 15.1), (x1 - 0.05, y1, 20.4), m["glass_curtain"], uv_scale=0.5)
        elif face == "left":
            sub.add_box((x0 - 0.02, y0, 15.0), (x1 + 0.02, y1, 20.5), m["plaster_warm"], uv_scale=0.8)
            sub.add_box((x0, y0 + 0.05, 15.1), (x1, y1 - 0.05, 20.4), m["glass_curtain"], uv_scale=0.5)
        else:
            sub.add_box((x0 - 0.02, y0, 15.0), (x1 + 0.02, y1, 20.5), m["plaster_warm"], uv_scale=0.8)
            sub.add_box((x0, y0 + 0.05, 15.1), (x1, y1 - 0.05, 20.4), m["glass_curtain"], uv_scale=0.5)

    # 2. Belfry / clock stage (set back)
    sub.add_box((-2.7, -6.2, 16.8), (2.7, 0.8, 19.6), m["limestone"], uv_scale=1.4, bevel=0.01)
    # Recessed dark panels behind each clock face
    for (x0, y0, x1, y1, yaw) in [
        (-1.6, -6.26, 1.6, -6.14, 0.0),
        (2.66, -1.6, 2.78, 1.6, math.pi / 2),
        (-1.6, 0.74, 1.6, 0.86, math.pi),
        (-2.78, -1.6, -2.66, 1.6, -math.pi / 2),
    ]:
        sub.add_oriented_box(((x0 + x1) / 2, (y0 + y1) / 2, 18.2), (x1 - x0, y1 - y0, 3.2), mat=m["plaster_warm"], yaw=yaw)

    # 3. Clock faces (4 sides) — backlit circular civic clocks
    for (cx, cy, yaw, ox, oy) in [
        (0.0, -6.20, 0.0, 0.0, -0.08),
        (2.72, 0.0, math.pi / 2, 0.08, 0.0),
        (0.0, 0.80, math.pi, 0.0, 0.08),
        (-2.72, 0.0, -math.pi / 2, -0.08, 0.0),
    ]:
        sub.add_oriented_box((cx, cy, 18.2), (3.2, 0.12, 3.2), mat=m["sign_clock"], yaw=yaw, fit_uv_front=True)
        sub.add_oriented_box((cx + ox, cy + oy, 18.2), (3.4, 0.08, 3.4), mat=m["brass"], yaw=yaw, bevel=0.01)
        # Clock hand shafts (visible brass)
        sub.add_cylinder((cx, cy, 18.15), (cx, cy, 18.45), radius=0.04, mat=m["brass"], segments=8)

    # 4. Copper drum + pyramid spire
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
    # Lightning rod tip
    sub.add_cylinder((0.0, 0.0, 23.4), (0.0, 0.0, 23.7), radius=0.02, mat=m["stainless"], segments=6)

    # 5. Entablature frieze sign above the entrance
    sub.add_oriented_box((0.0, -8.10, 12.70), (8.4, 0.14, 0.70), mat=m["sign_frieze"], yaw=0.0, fit_uv_front=True)
    sub.add_box((-4.4, -8.12, 12.20), (4.4, -7.98, 12.35), m["bronze_dark"], uv_scale=1.0)

    # 6. Tower cornice dentils (small square blocks along the belfry cornice)
    for k in range(20):
        dx = -2.4 + k * 0.24
        sub.add_box((dx - 0.06, -6.5, 19.55), (dx + 0.06, -6.35, 19.70), m["limestone"], uv_scale=0.3)
        sub.add_box((dx - 0.06, 0.35, 19.55), (dx + 0.06, 0.50, 19.70), m["limestone"], uv_scale=0.3)

    return sub.build_object()


# ==============================================================================
# 11 — METRO PAVILION & ESCALATOR
# ==============================================================================

def build_11_metro_pavilion_and_escalator(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("11_Metro_Pavilion_And_Escalator")

    # 1. Metro pavilion plinth (granite)
    sub.add_box((13.0, 5.0, 0.0), (19.0, 13.0, 0.6), m["granite"], uv_scale=1.8, bevel=0.02)
    sub.add_box((13.0, 5.0, 0.52), (19.0, 13.0, 0.60), m["bronze_dark"], uv_scale=1.0)

    # 2. Pavilion glass curtain walls with steel mullions
    z0, z1 = 0.60, 7.50
    sub.add_box((18.93, 5.0, z0), (19.07, 13.0, z1), m["glass_curtain"], uv_scale=1.0)
    for my in (6.5, 8.0, 9.5, 11.0):
        sub.add_box((18.90, my - 0.04, z0), (19.10, my + 0.04, z1), m["steel_struct"], uv_scale=0.8)
    for zt in (3.0, 4.5, 6.0):
        sub.add_box((18.90, 5.0, zt - 0.05), (19.10, 13.0, zt + 0.05), m["steel_struct"], uv_scale=0.8)
    sub.add_box((13.0, 4.93, z0), (19.0, 5.07, z1), m["glass_curtain"], uv_scale=1.0)
    for mx in (14.5, 16.0, 17.5):
        sub.add_box((mx - 0.04, 4.90, z0), (mx + 0.04, 5.10, z1), m["steel_struct"], uv_scale=0.8)
    sub.add_box((13.0, 12.93, z0), (19.0, 13.07, z1), m["glass_curtain"], uv_scale=1.0)
    for mx in (14.5, 16.0, 17.5):
        sub.add_box((mx - 0.04, 12.90, z0), (mx + 0.04, 13.10, z1), m["steel_struct"], uv_scale=0.8)
    sub.add_box((12.93, 5.0, z0), (13.07, 13.0, z1), m["bronze_dark"], uv_scale=1.0)

    # 3. Pavilion floor slab at Z = 4.5 + interior glow panels
    sub.add_box((13.1, 5.1, 4.30), (18.9, 12.9, 4.50), m["terrazzo"], uv_scale=1.5)
    for mx in (15.0, 17.0):
        sub.add_box((mx - 0.6, 6.5, 4.55), (mx + 0.6, 9.5, 4.70), m["emit_metro"], uv_scale=0.8)

    # 4. Entrance doors on the +X face
    sub.add_box((18.93, 7.6, 0.60), (19.07, 10.4, 4.50), m["bronze_dark"], uv_scale=1.0, bevel=0.01)
    # Fare gates (3 stainless turnstiles)
    for gy in (7.9, 8.8, 9.7):
        sub.add_cylinder((18.85, gy, 0.60), (18.85, gy, 2.4), radius=0.09, mat=m["stainless"], segments=10)
        sub.add_cylinder((18.85, gy, 2.4), (18.85, gy + 0.45, 2.4), radius=0.09, mat=m["stainless"], segments=10)

    # 5. Metro portal sign on the +X facade above the entrance
    sub.add_oriented_box((19.16, 9.0, 6.10), (5.6, 0.14, 0.85), mat=m["sign_metro"], yaw=math.pi / 2, fit_uv_front=True)

    # 6. Escalator: ascending from the plaza to the pavilion entrance
    p0 = Vector((26.5, 0.0, 0.30))
    p1 = Vector((19.2, 0.0, 4.20))
    slope_dir = (p1 - p0).normalized()
    norm_dir = Vector((slope_dir.z, 0.0, -slope_dir.x)).normalized()
    phi = math.atan2(-slope_dir.z, slope_dir.x)
    rot_y = Matrix.Rotation(phi, 4, "Y")
    y_lo, y_hi = 7.8, 10.2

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
    # Handrails on both sides
    for y_edge in (y_lo, y_hi):
        rail_pts = []
        for k in range(5):
            t = k / 4
            tp = p0 + (p1 - p0) * t
            rail_pts.append(tp + norm_dir * (0.90 + 0.07) + Vector((0.0, y_edge, 0.0)))
        sub.add_pipe_run(rail_pts, radius=0.035, mat=m["stainless"], segments=8, elbow_collar=False)
    for k in (1, 3):
        t = k / 4
        tp = p0 + (p1 - p0) * t
        for y_edge in (y_lo, y_hi):
            base = tp + norm_dir * 0.07 + Vector((0.0, y_edge, 0.0))
            top = tp + norm_dir * 0.97 + Vector((0.0, y_edge, 0.0))
            sub.add_cylinder(base, top, radius=0.03, mat=m["stainless"], segments=8)

    # 7. Sloped glass escalator canopy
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
    edge_dir = Vector((8.0, 0.0, -4.0)).normalized()
    phi_f = math.atan2(-edge_dir.z, edge_dir.x)
    rot_fascia = Matrix.Rotation(phi_f, 4, "Y")
    sub.add_oriented_box((23.0, 9.0, 2.85), (8.2, 2.8, 0.12), mat=m["bronze_dark"], rot_matrix=rot_fascia, uv_scale=1.0)
    # Canopy support posts
    for cpx in (23.0, 25.0, 26.5):
        cz = 5.0 - (cpx - 19.0) * (4.0 / 8.0)
        sub.add_cylinder((cpx, 9.0, 0.02), (cpx, 9.0, cz - 0.10), radius=0.06, mat=m["steel_struct"], segments=8)
        sub.add_cylinder((cpx, 6.2, 0.02), (cpx, 6.2, cz - 0.10), radius=0.06, mat=m["steel_struct"], segments=8)
    # Canopy underside LED strip
    sub.add_oriented_box((24.0, 9.0, 2.0), (4.0, 2.8, 0.06), mat=m["emit_led_strip"], rot_matrix=rot_fascia, uv_scale=0.5)

    # 8. Metro platform edge tactile paving
    sub.add_box((19.0, 7.6, 0.62), (19.0, 10.4, 0.68), m["tactile_iron"], uv_scale=0.5)

    return sub.build_object()


# ==============================================================================
# 12 — ROOFTOP MEP & UTILITIES  (FIXED: antenna mast now properly supported)
# ==============================================================================

def build_12_rooftop_mep_and_utilities(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("12_Rooftop_MEP_And_Utilities")

    # 1. Mechanical penthouse (louvered walls)
    sub.add_box((4.0, 3.0, 14.30), (8.0, 7.0, 16.50), m["louver_mech"], uv_scale=1.2, bevel=0.01)
    sub.add_box((4.0, 3.0, 16.50), (8.0, 7.0, 16.75), m["copper"], uv_scale=1.2)
    # Penthouse access door
    sub.add_box((5.6, 3.02, 15.0), (6.4, 3.20, 16.4), m["bronze_dark"], uv_scale=0.8)
    # Louver slats on penthouse faces
    for li in range(8):
        lx = 4.0 + li * 0.5
        sub.add_box((lx - 0.03, 3.0, 15.5), (lx + 0.03, 3.05, 16.4), m["steel_struct"], uv_scale=0.3)
    for li in range(8):
        ly = 3.0 + li * 0.5
        sub.add_box((4.0, ly - 0.03, 15.5), (4.05, ly + 0.03, 16.4), m["steel_struct"], uv_scale=0.3)

    # 2. RTU units on the penthouse roof with fan cylinders
    for rx in (4.8, 6.4):
        sub.add_box((rx - 0.5, 4.6, 16.75), (rx + 0.5, 5.4, 17.4), m["steel_struct"], uv_scale=0.8)
        sub.add_cylinder((rx, 5.0, 17.4), (rx, 5.0, 17.9), radius=0.32, mat=m["steel_struct"], segments=12)

    # 3. Exhaust stack
    sub.add_cylinder((7.0, 6.0, 16.75), (7.0, 6.0, 18.4), radius=0.16, mat=m["steel_struct"], segments=10)
    sub.add_cylinder((7.0, 6.0, 18.4), (7.0, 6.0, 18.5), radius=0.22, mat=m["bronze_dark"], segments=10)

    # 4. Communications antenna mast — FIXED: proper lattice support tower from
    #    the spire finial (Z=23.4) up to the antenna, with cross-bracing and guy rings.
    mast_z0 = 23.4
    mast_z1 = 28.2
    # Four corner posts of the lattice support tower
    corner_r = 0.35
    for dx, dy in [(-corner_r, -corner_r), (corner_r, -corner_r), (corner_r, corner_r), (-corner_r, corner_r)]:
        sub.add_cylinder((dx, dy, mast_z0), (dx, dy, mast_z1), radius=0.03, mat=m["steel_struct"], segments=6)
    # Horizontal cross-brace rings at 4 heights
    for hz in (24.5, 25.8, 27.0, 28.2):
        for k in range(4):
            a1 = k * math.pi / 2
            a2 = (k + 1) * math.pi / 2
            sub.add_cylinder(
                (math.cos(a1) * corner_r, math.sin(a1) * corner_r, hz),
                (math.cos(a2) * corner_r, math.sin(a2) * corner_r, hz),
                radius=0.015, mat=m["steel_struct"], segments=6,
            )
    # Diagonal cross-bracing
    for hz in (24.5, 25.8, 27.0):
        for k in range(4):
            a1 = k * math.pi / 2
            a2 = (k + 1) * math.pi / 2
            p_top = (math.cos(a1) * corner_r, math.sin(a1) * corner_r, hz + 1.3)
            p_bot = (math.cos(a2) * corner_r, math.sin(a2) * corner_r, hz)
            sub.add_cylinder(
                (p_top[0], p_top[1], p_top[2]), (p_bot[0], p_bot[1], p_bot[2]),
                radius=0.012, mat=m["steel_struct"], segments=6,
            )
    # Central antenna mast (now connected to the support tower top)
    sub.add_cylinder((0.0, 0.0, mast_z0), (0.0, 0.0, mast_z1), radius=0.05, mat=m["steel_struct"], segments=8)
    # Antenna crossbar at the top
    sub.add_cylinder((-0.30, 0.0, 28.2), (0.30, 0.0, 28.2), radius=0.015, mat=m["steel_struct"], segments=6)
    # Antenna disc element
    sub.add_cylinder((0.0, 0.0, 27.6), (0.0, 0.0, 27.7), radius=0.30, mat=m["steel_struct"], segments=12)
    # Lightning rod tip on mast
    sub.add_cylinder((0.15, 0.15, 28.2), (0.15, 0.15, 28.6), radius=0.02, mat=m["stainless"], segments=6)

    # 5. Copper downspouts from the roof gutters (4 corners)
    for dx, dz in [(-10.6, -7.8), (10.6, -7.8), (-10.6, 7.8), (10.6, 7.8)]:
        sub.add_cylinder((dx, dz, 14.2), (dx, dz, 0.30), radius=0.07, mat=m["copper"], segments=10)

    # 6. Roof drains on the flat roof
    for rdx, rdy in [(-6.0, -4.0), (6.0, 4.0), (-6.0, 4.0), (6.0, -4.0)]:
        sub.add_cylinder((rdx, rdy, 13.70), (rdx, rdy, 13.85), radius=0.20, mat=m["steel_struct"], segments=10)

    # 7. Electric meter bank cabinet on the main pavilion's +Y wall
    sub.add_box((8.2, 8.06, 1.50), (9.8, 8.45, 3.10), m["steel_struct"], uv_scale=1.0, bevel=0.01)
    for k in range(4):
        sub.add_box((8.4, 8.50, 1.75 + 0.30 * k), (9.6, 8.62, 1.95 + 0.30 * k), m["emit_soft"], uv_scale=0.5)

    # 8. Rooftop HVAC condenser units on the main roof
    for hx, hy in [(-7.0, -5.0), (7.0, 5.0), (-7.0, 5.0)]:
        sub.add_box((hx - 0.4, hy - 0.3, 13.72), (hx + 0.4, hy + 0.3, 14.10), m["steel_struct"], uv_scale=0.8)
        sub.add_cylinder((hx, hy, 14.10), (hx, hy, 14.35), radius=0.18, mat=m["steel_struct"], segments=10)

    return sub.build_object()


# ==============================================================================
# 13 — ENTRANCE PORTICO & COLONNADE  (NEW)
# ==============================================================================

def build_13_entrance_portico_and_colonnade(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("13_Entrance_Portico_And_Colonnade")

    # Deep portico recessed in front of the entrance, supported by fluted limestone columns
    # Portico spans X in [-4.4, 4.4], Y from -8.0 (facade) to -10.5 (front edge), Z 1.35..6.5
    # 1. Portico floor slab
    sub.add_box((-4.4, -10.5, 1.35), (4.4, -8.0, 1.40), m["terrazzo"], uv_scale=1.5)

    # 2. Fluted limestone columns (6 total: 3 per side + 2 flanking)
    col_z0, col_z1 = 1.40, 6.50
    col_xs = [-3.6, -1.8, 0.0, 1.8, 3.6]
    for cx in col_xs:
        # Column shaft (fluted)
        sub.add_cylinder((cx, -9.25, col_z0), (cx, -9.25, col_z1), radius=0.28, mat=m["limestone"], segments=16)
        # Fluting grooves (8 vertical recesses)
        for k in range(8):
            ang = k * 2 * math.pi / 8 + math.pi / 8
            sub.add_box(
                (cx + math.cos(ang) * 0.28 - 0.02, -9.25 + math.sin(ang) * 0.28 - 0.02, col_z0 + 0.1),
                (cx + math.cos(ang) * 0.28 + 0.02, -9.25 + math.sin(ang) * 0.28 + 0.02, col_z1 - 0.1),
                m["bronze_dark"], uv_scale=0.3,
            )
        # Column base (plinth)
        sub.add_cylinder((cx, -9.25, col_z0), (cx, -9.25, col_z0 + 0.35), radius=0.38, mat=m["limestone"], segments=16)
        # Column capital (Doric-style)
        sub.add_box((cx - 0.38, -9.63, col_z1), (cx + 0.38, -8.87, col_z1 + 0.30), m["limestone"], uv_scale=1.0, bevel=0.02)

    # 3. Portico entablature (architrave + frieze + cornice) on top of the columns
    sub.add_box((-4.4, -10.6, 6.50), (4.4, -8.0, 6.70), m["limestone"], uv_scale=1.5, bevel=0.01)
    # Frieze with triglyph detail (bronze insets)
    for k in range(12):
        tx = -3.8 + k * 0.7
        sub.add_box((tx - 0.08, -10.55, 6.60), (tx + 0.08, -8.05, 6.72), m["bronze_dark"], uv_scale=0.3)
    # Cornice
    sub.add_box((-4.6, -10.7, 6.70), (4.6, -7.9, 6.90), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-4.6, -10.7, 6.90), (4.6, -7.9, 6.95), m["bronze_dark"], uv_scale=1.0)

    # 4. Portico side walls (closing the portico at the ends)
    sub.add_box((-4.6, -10.5, 1.40), (-4.2, -8.0, 6.50), m["limestone"], uv_scale=1.2, bevel=0.01)
    sub.add_box((4.2, -10.5, 1.40), (4.6, -8.0, 6.50), m["limestone"], uv_scale=1.2, bevel=0.01)

    # 5. Portico ceiling
    sub.add_box((-4.4, -10.5, 6.95), (4.4, -8.0, 7.05), m["limestone_plain"], uv_scale=1.5)

    # 6. Entrance door threshold steps at the portico front
    sub.add_box((-1.5, -10.5, 1.35), (1.5, -10.2, 1.50), m["granite"], uv_scale=0.8, bevel=0.01)

    return sub.build_object()


# ==============================================================================
# 14 — PLAZA FOUNTAIN & WATER FEATURE  (NEW)
# ==============================================================================

def build_14_plaza_fountain_and_water_feature(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("14_Plaza_Fountain_And_Water_Feature")

    fx, fy = 16.0, -2.0
    # 1. Outer granite basin (circular, radius 3.0)
    sub.add_cylinder((fx, fy, 0.02), (fx, fy, 0.70), radius=3.0, mat=m["granite"], segments=32)
    sub.add_cylinder((fx, fy, 0.70), (fx, fy, 0.85), radius=3.1, mat=m["granite"], segments=32)

    # 2. Inner marble water basin (radius 2.4)
    sub.add_cylinder((fx, fy, 0.85), (fx, fy, 1.05), radius=2.4, mat=m["marble_white"], segments=32)
    # Water surface (emissive blue, slightly above basin lip)
    sub.add_cylinder((fx, fy, 1.02), (fx, fy, 1.08), radius=2.35, mat=m["emit_fountain"], segments=32)

    # 3. Central pedestal column
    sub.add_cylinder((fx, fy, 1.08), (fx, fy, 2.00), radius=0.5, mat=m["limestone"], segments=16)
    sub.add_cylinder((fx, fy, 2.00), (fx, fy, 2.20), radius=0.6, mat=m["limestone"], segments=16)

    # 4. Tiered water bowls (3 stacked, decreasing radius)
    for i, (r, z0, z1) in enumerate([(0.8, 2.20, 2.50), (0.6, 2.55, 2.75), (0.4, 2.80, 2.95)]):
        sub.add_cylinder((fx, fy, z0), (fx, fy, z1), radius=r, mat=m["marble_white"], segments=20)
        # Water in each bowl
        sub.add_cylinder((fx, fy, z1 - 0.05), (fx, fy, z1), radius=r - 0.03, mat=m["emit_fountain"], segments=20)

    # 5. Jet nozzles on the top bowl (small brass rings)
    for k in range(8):
        ang = k * 2 * math.pi / 8
        sub.add_cylinder(
            (fx + math.cos(ang) * 0.35, fy + math.sin(ang) * 0.35, 2.95),
            (fx + math.cos(ang) * 0.35, fy + math.sin(ang) * 0.35, 3.10),
            radius=0.03, mat=m["brass"], segments=6,
        )

    # 6. Fountain edge lighting (LED strip around the outer basin rim)
    for k in range(24):
        ang = k * 2 * math.pi / 24
        sub.add_box(
            (fx + math.cos(ang) * 3.0 - 0.06, fy + math.sin(ang) * 3.0 - 0.06, 0.80),
            (fx + math.cos(ang) * 3.0 + 0.06, fy + math.sin(ang) * 3.0 + 0.06, 0.86),
            m["emit_led_strip"], uv_scale=0.2,
        )

    return sub.build_object()


# ==============================================================================
# 15 — PUBLIC ART & SCULPTURE  (NEW)
# ==============================================================================

def build_15_public_art_and_sculpture(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("15_Public_Art_And_Sculpture")

    # 1. Sculpture plinth (granite, 3-tier)
    px, py = -13.0, -9.5
    sub.add_box((px - 0.6, py - 0.6, 0.02), (px + 0.6, py + 0.6, 0.40), m["granite"], uv_scale=1.0, bevel=0.02)
    sub.add_box((px - 0.5, py - 0.5, 0.40), (px + 0.5, py + 0.5, 0.80), m["granite"], uv_scale=1.0, bevel=0.01)
    sub.add_box((px - 0.4, py - 0.4, 0.80), (px + 0.4, py + 0.4, 1.20), m["granite"], uv_scale=1.0, bevel=0.01)

    # 2. Abstract civic sculpture — stacked rotated bronze geometric forms
    sx, sy, sz_base = px, py, 1.20
    # Base ring
    sub.add_cylinder((sx, sy, sz_base), (sx, sy, sz_base + 0.15), radius=0.45, mat=m["bronze_dark"], segments=20)
    # Three stacked geometric elements (rotated boxes + sphere)
    sub.add_oriented_box((sx, sy, sz_base + 0.55), (0.7, 0.15, 0.7), mat=m["bronze_dark"], yaw=0.3, bevel=0.02)
    sub.add_oriented_box((sx, sy, sz_base + 1.05), (0.45, 0.45, 0.45), mat=m["bronze_dark"], yaw=0.8, bevel=0.02)
    sub.add_cylinder((sx, sy, sz_base + 1.50), (sx, sy, sz_base + 1.75), radius=0.22, mat=m["bronze_dark"], segments=16)
    # Finial sphere
    sub.add_cylinder((sx, sy, sz_base + 1.80), (sx, sy, sz_base + 1.95), radius=0.12, mat=m["brass"], segments=12)

    # 3. Bronze plaque on the plinth
    sub.add_box((px - 0.35, py + 0.61, 0.42), (px + 0.35, py + 0.78, 0.46), m["sign_frieze"], uv_scale=0.5)

    # 4. Second smaller sculpture plinth with abstract form
    px2, py2 = 13.0, -9.5
    sub.add_box((px2 - 0.5, py2 - 0.5, 0.02), (px2 + 0.5, py2 + 0.5, 0.60), m["granite"], uv_scale=1.0, bevel=0.02)
    sub.add_cylinder((px2, py2, 0.60), (px2, py2, 0.70), radius=0.40, mat=m["bronze_dark"], segments=16)
    # Vertical twist form
    for k in range(6):
        hz = 0.70 + k * 0.25
        sub.add_cylinder((px2, py2, hz), (px2, py2, hz + 0.25), radius=0.18 - k * 0.02, mat=m["bronze_dark"], segments=12)
    sub.add_cylinder((px2, py2, 2.20), (px2, py2, 2.28), radius=0.08, mat=m["brass"], segments=10)

    return sub.build_object()


# ==============================================================================
# 16 — ROOFTOP PV ARRAY & GREEN ROOF  (NEW)
# ==============================================================================

def build_16_rooftop_pv_and_green_roof(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("16_Rooftop_PV_And_Green_Roof")

    # 1. Photovoltaic array on the south-facing roof section (X in [-10, 10], Y in [-7.5, -4.0])
    #    Tilted at 30 degrees facing -Y (south/sun-facing)
    tilt = math.radians(30.0)
    rot_x_s = Matrix.Rotation(tilt, 4, "X")
    pv_xs = [-9.0, -6.0, -3.0, 0.0, 3.0, 6.0, 9.0]
    pv_ys = [-7.0, -5.5]
    for px in pv_xs:
        for py in pv_ys:
            # PV panel (tilted, facing south)
            sub.add_oriented_box((px, py, 13.80), (1.2, 0.04, 1.8), mat=m["pv_panel"], rot_matrix=rot_x_s, bevel=0.005)
            # PV panel frame
            sub.add_oriented_box((px, py, 13.78), (1.25, 0.06, 1.85), mat=m["steel_struct"], rot_matrix=rot_x_s, uv_scale=0.5)
    # PV array mounting rails
    for py in pv_ys:
        sub.add_box((-9.5, py, 13.72), (9.5, py + 0.05, 13.78), m["steel_struct"], uv_scale=0.5)
    # PV status indicator LEDs
    for px in (-9.0, 0.0, 9.0):
        sub.add_box((px - 0.04, -7.1, 13.85), (px + 0.04, -7.05, 13.90), m["emit_pv_ind"], uv_scale=0.2)

    # 2. Green roof (sedum) on the north roof section (Y in [1.0, 7.5])
    sub.add_box((-10.5, 1.0, 13.72), (10.5, 7.5, 13.80), m["sedum_green"], uv_scale=3.0)
    # Green roof edge raised curb
    sub.add_box((-10.5, 1.0, 13.78), (10.5, 1.15, 13.95), m["granite"], uv_scale=1.0)
    sub.add_box((-10.5, 7.35, 13.78), (10.5, 7.5, 13.95), m["granite"], uv_scale=1.0)

    # 3. Rooftop planter boxes with shrubs on the green roof
    for px, py in [(-7.0, 3.0), (0.0, 4.0), (7.0, 3.0), (-7.0, 6.0), (7.0, 6.0)]:
        sub.add_box((px - 0.4, py - 0.4, 13.80), (px + 0.4, py + 0.4, 14.10), m["granite"], uv_scale=0.8, bevel=0.02)
        sub.add_box((px - 0.35, py - 0.35, 14.10), (px + 0.35, py + 0.35, 14.20), m["soil_mulch"])
        # Shrub clusters
        for sx, sy in ((-0.2, -0.2), (0.2, 0.1), (-0.1, 0.2)):
            sub.add_oriented_box((px + sx, py + sy, 14.20), (0.3, 0.3, 0.25), mat=m["foliage_shrub"], yaw=sx * 2)

    # 4. Green roof walkway (wood planks crossing the sedum)
    sub.add_box((-2.0, 2.0, 13.82), (2.0, 2.3, 13.88), m["oak_floor"], uv_scale=1.0)
    sub.add_box((-2.0, 5.5, 13.82), (2.0, 5.8, 13.88), m["oak_floor"], uv_scale=1.0)

    return sub.build_object()


# ==============================================================================
# 17 — BUILDING ENVELOPE MOLDINGS & CORNICES  (NEW)
# ==============================================================================

def build_17_building_envelope_moldings(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("17_Building_Envelope_Moldings")

    # 1. Main entablature cornice band at Z = 12.4..12.7 on all facades
    sub.add_box((-11.0, -8.0, 12.40), (11.0, -7.7, 12.70), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-11.0, 7.7, 12.40), (11.0, 8.0, 12.70), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-11.0, -8.0, 12.40), (-10.7, 8.0, 12.70), m["limestone"], uv_scale=1.5, bevel=0.01)
    sub.add_box((10.7, -8.0, 12.40), (11.0, 8.0, 12.70), m["limestone"], uv_scale=1.5, bevel=0.01)
    # Bronze ovolo molding above the cornice
    sub.add_box((-11.0, -8.0, 12.70), (11.0, -7.7, 12.82), m["bronze_dark"], uv_scale=1.0)
    sub.add_box((-11.0, 7.7, 12.70), (11.0, 8.0, 12.82), m["bronze_dark"], uv_scale=1.0)
    sub.add_box((-11.0, -8.0, 12.70), (-10.7, 8.0, 12.82), m["bronze_dark"], uv_scale=1.0)
    sub.add_box((10.7, -8.0, 12.70), (11.0, 8.0, 12.82), m["bronze_dark"], uv_scale=1.0)

    # 2. Belt course at Z = 7.5 (floor line molding on all facades)
    sub.add_box((-11.0, -8.0, 7.45), (11.0, -7.7, 7.60), m["limestone_plain"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-11.0, 7.7, 7.45), (11.0, 8.0, 7.60), m["limestone_plain"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-11.0, -8.0, 7.45), (-10.7, 8.0, 7.60), m["limestone_plain"], uv_scale=1.5, bevel=0.01)
    sub.add_box((10.7, -8.0, 7.45), (11.0, 8.0, 7.60), m["limestone_plain"], uv_scale=1.5, bevel=0.01)

    # 3. Dentil course under the main cornice (small square teeth)
    for k in range(44):
        # Front
        dx = -10.8 + k * 0.48
        sub.add_box((dx - 0.08, -8.0, 12.30), (dx + 0.08, -7.75, 12.40), m["limestone"], uv_scale=0.3)
        # Back
        sub.add_box((dx - 0.08, 7.75, 12.30), (dx + 0.08, 8.0, 12.40), m["limestone"], uv_scale=0.3)

    # 4. Window architrave surrounds on the glass bays (bronze headers/sills)
    for x0, x1 in [(-8.3, -5.3), (5.3, 8.3)]:
        # Header above front bays
        sub.add_box((x0 - 0.05, -8.10, 13.40), (x1 + 0.05, -7.70, 13.50), m["bronze_dark"], uv_scale=0.8)
        # Sill below front bays
        sub.add_box((x0 - 0.05, -8.10, 2.40), (x1 + 0.05, -7.70, 2.50), m["bronze_dark"], uv_scale=0.8)

    # 5. Foundation plinth molding at the stylobate base (water table with ovolo)
    sub.add_box((-13.6, -8.6, 0.30), (13.6, 10.6, 0.40), m["bronze_dark"], uv_scale=1.0)

    return sub.build_object()


# ==============================================================================
# 18 — SITE PERIMETER & STREETSCAPE  (NEW)
# ==============================================================================

def build_18_site_perimeter_and_streetscape(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("18_Site_Perimeter_And_Streetscape")

    # 1. Site perimeter low wall (granite) along the plaza boundary
    #    Front edge at Y = -16, extending X from -18 to 27
    sub.add_box((-18.0, -16.0, 0.02), (27.0, -16.0, 0.50), m["granite"], uv_scale=1.5, bevel=0.02)
    # Coping cap
    sub.add_box((-18.1, -16.1, 0.50), (27.1, -15.9, 0.60), m["granite"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-18.1, -16.1, 0.60), (27.1, -15.9, 0.62), m["bronze_dark"], uv_scale=1.0)

    # 2. Perimeter planting strip behind the wall (Y = -16 to -17.5)
    sub.add_box((-18.0, -17.5, 0.02), (27.0, -16.0, 0.30), m["soil_mulch"], uv_scale=2.0)
    # Shrub border along the planting strip
    for pi in range(32):
        px = -17.0 + pi * 1.4
        sub.add_oriented_box((px, -16.75, 0.30), (0.8, 0.4, 0.45), mat=m["foliage_shrub"], yaw=0.3)

    # 3. Perimeter bollard lights along the front wall
    for px in range(-16, 26, 4):
        sub.add_cylinder((px, -15.8, 0.62), (px, -15.8, 1.4), radius=0.06, mat=m["bronze_dark"], segments=8)
        sub.add_box((px - 0.08, -15.88, 1.38), (px + 0.08, -15.72, 1.46), m["emit_led_strip"], uv_scale=0.2)

    # 4. Wayfinding signage posts at plaza entries
    for wx, wy, yaw in [(-17.0, -12.0, math.pi / 2), (25.0, 10.0, -math.pi / 2), (-17.0, 10.0, math.pi / 2)]:
        sub.add_cylinder((wx, wy, 0.02), (wx, wy, 3.5), radius=0.08, mat=m["stainless"], segments=10)
        sub.add_oriented_box((wx, wy, 2.8), (0.5, 1.4, 0.08), mat=m["sign_address"], yaw=yaw, fit_uv_front=True)
        sub.add_cylinder((wx, wy, 0.02), (wx, wy, 0.3), radius=0.2, mat=m["bronze_dark"], segments=10)

    # 5. Sidewalk extension / curb extensions at crosswalks
    for cx in (-6.0, 2.0, 10.0, 18.0):
        sub.add_box((cx - 0.5, -16.0, 0.02), (cx + 0.5, -15.6, 0.16), m["granite"], uv_scale=0.8)

    # 6. Tree grates along the front sidewalk
    for tx in range(-16, 26, 3):
        sub.add_box((tx - 0.3, -15.7, 0.02), (tx + 0.3, -15.3, 0.06), m["steel_struct"], uv_scale=0.5)

    return sub.build_object()


# ==============================================================================
# 19 — INTERIOR CIRCULATION & STAIRWAYS  (NEW)
# ==============================================================================

def build_19_interior_circulation_and_stairways(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("19_Interior_Circulation_And_Stairways")

    # 1. Second stair core along the -Y wall (mirror of the +Y core), 10 risers
    for i in range(10):
        z0 = 1.35 + 0.315 * i
        z1 = 1.35 + 0.315 * (i + 1)
        y0 = -6.9 + 0.28 * i
        y1 = -6.9 + 0.28 * (i + 1)
        sub.add_box((-1.2, y0, z0), (1.2, y1, z1), m["terrazzo"], uv_scale=1.0)
    # Handrails on both sides
    sub.add_pipe_run([(-1.25, -6.7, 1.7), (-1.25, -6.7, 4.5)], radius=0.03, mat=m["stainless"], segments=8)
    sub.add_pipe_run([(1.25, -7.18, 1.7), (1.25, -7.18, 4.5)], radius=0.03, mat=m["stainless"], segments=8)
    # Balustrade balusters on both sides
    for i in range(5):
        z_b = 1.7 + 0.315 * (i * 2)
        sub.add_cylinder((-1.25, -6.7, z_b), (-1.25, -6.7, z_b + 0.7), radius=0.02, mat=m["stainless"], segments=6)
        sub.add_cylinder((1.25, -7.18, z_b), (1.25, -7.18, z_b + 0.7), radius=0.02, mat=m["stainless"], segments=6)
    # Handrail cap
    sub.add_pipe_run([(-1.25, -6.7, 2.4), (1.25, -7.18, 2.4)], radius=0.03, mat=m["stainless"], segments=8)

    # 2. Mezzanine balustrade along the central hall (floor 2, Z=4.5..7.3)
    sub.add_pipe_run([(-10.0, 7.4, 4.6), (10.0, 7.4, 4.6)], radius=0.04, mat=m["bronze_dark"], segments=8)
    for bx in range(-9, 10, 2):
        sub.add_cylinder((bx, 7.4, 4.6), (bx, 7.4, 6.2), radius=0.02, mat=m["bronze_dark"], segments=6)
    sub.add_pipe_run([(-10.0, 7.4, 6.2), (10.0, 7.4, 6.2)], radius=0.04, mat=m["bronze_dark"], segments=8)
    # Mezzanine floor edge
    sub.add_box((-10.0, 7.3, 4.40), (10.0, 7.55, 4.55), m["terrazzo"], uv_scale=1.0)

    # 3. Second mezzanine balustrade on floor 1 (Z=1.35..4.0)
    sub.add_pipe_run([(-10.0, 7.4, 1.5), (10.0, 7.4, 1.5)], radius=0.04, mat=m["bronze_dark"], segments=8)
    for bx in range(-9, 10, 2):
        sub.add_cylinder((bx, 7.4, 1.5), (bx, 7.4, 3.2), radius=0.02, mat=m["bronze_dark"], segments=6)
    sub.add_pipe_run([(-10.0, 7.4, 3.2), (10.0, 7.4, 3.2)], radius=0.04, mat=m["bronze_dark"], segments=8)

    # 4. Elevator shaft with hoist machinery (glass-walled, at the +X side)
    sub.add_box((10.0, -4.5, 1.35), (10.5, -2.0, 13.4), m["terrazzo"], uv_scale=1.0)
    # Elevator glass walls
    for y_e in (-4.5, -2.0):
        sub.add_box((10.0, y_e, 1.5), (10.05, y_e + 0.3, 13.3), m["glass_curtain"], uv_scale=0.8)
    # Elevator door on each floor
    for z_d in (2.3, 5.5, 8.5, 11.5):
        sub.add_box((10.0, -3.25, z_d - 0.9), (10.05, -2.75, z_d + 0.9), m["bronze_dark"], uv_scale=0.8)
        sub.add_box((10.0, -3.25, z_d - 0.85), (10.05, -2.75, z_d + 0.85), m["glass_entrance"], uv_scale=0.5)
    # Hoist machinery room on the roof
    sub.add_box((10.0, -4.5, 13.4), (10.6, -2.0, 14.3), m["steel_struct"], uv_scale=1.0)
    sub.add_cylinder((10.3, -3.25, 14.3), (10.3, -3.25, 14.8), radius=0.2, mat=m["steel_struct"], segments=10)

    # 5. Interior atrium void edge with decorative iron railing (floor 3)
    sub.add_pipe_run([(-6.0, 7.4, 10.6), (6.0, 7.4, 10.6)], radius=0.04, mat=m["bronze_dark"], segments=8)
    for bx in range(-5, 7, 1):
        sub.add_cylinder((bx, 7.4, 10.6), (bx, 7.4, 12.4), radius=0.02, mat=m["bronze_dark"], segments=6)
    sub.add_pipe_run([(-6.0, 7.4, 12.4), (6.0, 7.4, 12.4)], radius=0.04, mat=m["bronze_dark"], segments=8)
    # Decorative iron baluster scrolls at intervals
    for bx in (-4, 0, 4):
        sub.add_oriented_box((bx, 7.4, 11.5), (0.2, 0.2, 0.6), mat=m["bronze_dark"], yaw=0.3, bevel=0.02)

    # 6. Landing platforms at each stair landing
    for z_l in (2.6, 5.8, 9.0):
        sub.add_box((-1.5, 6.7, z_l - 0.15), (1.5, 7.2, z_l), m["terrazzo"], uv_scale=1.0)
        sub.add_box((-1.5, 6.7, z_l), (1.5, 7.2, z_l + 0.05), m["bronze_dark"], uv_scale=0.5)

    return sub.build_object()


# ==============================================================================
# 20 — WINDOW REVEALS & GLAZING DETAILS  (NEW)
# ==============================================================================

def build_20_window_reveals_and_glazing_details(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("20_Window_Reveals_And_Glazing_Details")

    z_g0, z_g1 = 2.50, 13.50

    # 1. Bronze window reveal frames around each front glass bay
    for x0, x1 in [(-8.3, -5.3), (5.3, 8.3)]:
        # Side reveals
        sub.add_box((x0 - 0.08, -8.10, z_g0), (x0 - 0.02, -7.92, z_g1), m["bronze_dark"], uv_scale=0.8)
        sub.add_box((x1 + 0.02, -8.10, z_g0), (x1 + 0.08, -7.92, z_g1), m["bronze_dark"], uv_scale=0.8)
        # Top reveal
        sub.add_box((x0 - 0.05, -8.10, z_g1 - 0.08), (x1 + 0.05, -7.92, z_g1 + 0.08), m["bronze_dark"], uv_scale=0.8)
        # Stone sill below
        sub.add_box((x0 - 0.10, -8.10, z_g0 - 0.25), (x1 + 0.10, -7.92, z_g0), m["limestone_plain"], uv_scale=1.0, bevel=0.01)
        # Sill nose
        sub.add_box((x0 - 0.10, -8.12, z_g0 - 0.10), (x1 + 0.10, -7.92, z_g0), m["limestone_plain"], uv_scale=1.0, bevel=0.01)
        # Decorative mullion caps (bronze) at each vertical mullion
        span = x1 - x0
        n_mull = max(2, int(round(span / 1.5)))
        for k in range(n_mull + 1):
            mx = x0 + span * k / n_mull
            sub.add_box((mx - 0.05, -8.10, z_g1 - 0.04), (mx + 0.05, -7.92, z_g1 + 0.04), m["bronze_dark"], uv_scale=0.4)

    # 2. Central entrance bay reveal (bronze, larger)
    sub.add_box((-2.36, -8.10, 5.40), (-2.30, -7.92, 13.55), m["bronze_dark"], uv_scale=0.8)
    sub.add_box((2.30, -8.10, 5.40), (2.36, -7.92, 13.55), m["bronze_dark"], uv_scale=0.8)
    sub.add_box((-2.40, -8.10, 13.47), (2.40, -7.92, 13.60), m["bronze_dark"], uv_scale=0.8)

    # 3. Back facade reveals
    for x0, x1 in [(-8.3, -5.3), (-2.3, 2.3), (5.3, 8.3)]:
        sub.add_box((x0 - 0.08, 7.92, z_g0), (x0 - 0.02, 8.10, z_g1), m["bronze_dark"], uv_scale=0.8)
        sub.add_box((x1 + 0.02, 7.92, z_g0), (x1 + 0.08, 8.10, z_g1), m["bronze_dark"], uv_scale=0.8)
        sub.add_box((x0 - 0.05, 7.92, z_g1 - 0.08), (x1 + 0.05, 8.10, z_g1 + 0.08), m["bronze_dark"], uv_scale=0.8)
        sub.add_box((x0 - 0.10, 7.92, z_g0 - 0.25), (x1 + 0.10, 8.10, z_g0), m["limestone_plain"], uv_scale=1.0, bevel=0.01)

    # 4. Side facade reveals
    for y0, y1 in [(-5.3, -1.3), (1.3, 5.3)]:
        sub.add_box((10.92, y0, z_g0), (11.00, y1, z_g1), m["bronze_dark"], uv_scale=0.8)
        sub.add_box((10.92, y0, z_g0), (11.00, y1, z_g0), m["limestone_plain"], uv_scale=1.0, bevel=0.01)
        sub.add_box((-11.08, y0, z_g0), (-11.00, y1, z_g1), m["bronze_dark"], uv_scale=0.8)
        sub.add_box((-11.08, y0, z_g0), (-11.00, y1, z_g0), m["limestone_plain"], uv_scale=1.0, bevel=0.01)

    # 5. Transom bars above the entrance doors
    sub.add_box((-1.5, -8.06, 4.95), (1.5, -7.92, 5.10), m["bronze_dark"], uv_scale=0.5)
    # Door panel bevel edges
    for dx in (-1.4, -0.05, 0.05, 1.4):
        sub.add_box((dx - 0.015, -8.05, 1.4), (dx + 0.015, -7.95, 5.45), m["bronze_dark"], uv_scale=0.3)

    # 6. Decorative glazing pattern insets (bronze cross-mullions on upper bays)
    for x0, x1 in [(-8.3, -5.3), (5.3, 8.3)]:
        for z_ins in (8.0, 11.0):
            sub.add_box((x0 + 0.2, -7.98, z_ins), (x1 - 0.2, -7.94, z_ins + 0.04), m["bronze_dark"], uv_scale=0.3)

    return sub.build_object()


# ==============================================================================
# 21 — SCULPTURAL ORNAMENT & CRESTING  (NEW)
# ==============================================================================

def build_21_sculptural_ornament_and_cresting(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("21_Sculptural_Ornament_And_Cresting")

    # 1. Gargoyles at the 4 main roof corners (limestone with bronze drains)
    garg_positions = [(-11.0, -8.0, 1), (11.0, -8.0, -1), (-11.0, 8.0, 1), (11.0, 8.0, -1)]
    for gx, gy, gs in garg_positions:
        # Gargoyle body (limestone, squat)
        sub.add_box((gx - 0.35, gy - 0.35, 14.48), (gx + 0.35, gy + 0.35, 15.6), m["limestone"], uv_scale=0.8, bevel=0.02)
        # Head (wider, projecting)
        sub.add_box((gx - 0.45, gy - 0.45, 15.5), (gx + 0.45, gy + 0.45, 16.1), m["limestone"], uv_scale=0.8, bevel=0.02)
        # Eyes (bronze)
        for ex, ey in [(gx - 0.15, gy - 0.15), (gx + 0.15, gy + 0.15)]:
            sub.add_box((ex - 0.04, ey - 0.04, 15.8), (ex + 0.04, ey + 0.04, 15.9), m["bronze_dark"], uv_scale=0.2)
        # Water spout (bronze, projecting outward)
        spout_dir = (-gs if gx > 0 else gs, 0.0, -0.1)
        sub.add_box((gx + gs * 0.3, gy + 0.05, 15.6), (gx + gs * 0.7, gy + 0.15, 15.5), m["bronze_dark"], uv_scale=0.3)

    # 2. Stone relief panels on the facade between piers
    for x0, x1 in [(-8.3, -5.3), (5.3, 8.3)]:
        # Front relief panels (bordered)
        sub.add_box((x0 + 0.1, -8.08, 4.8), (x1 - 0.1, -7.94, 7.2), m["limestone_plain"], uv_scale=1.0, bevel=0.01)
        # Border frame
        sub.add_box((x0 + 0.05, -8.09, 4.75), (x1 - 0.05, -7.95, 4.8), m["bronze_dark"], uv_scale=0.3)
        sub.add_box((x0 + 0.05, -8.09, 7.15), (x1 - 0.05, -7.95, 7.2), m["bronze_dark"], uv_scale=0.3)
        sub.add_box((x0 + 0.05, -8.09, 4.75), (x0 + 0.1, -7.95, 7.2), m["bronze_dark"], uv_scale=0.3)
        sub.add_box((x1 - 0.1, -8.09, 4.75), (x1 - 0.05, -7.95, 7.2), m["bronze_dark"], uv_scale=0.3)
        # Back relief panels
        sub.add_box((x0 + 0.1, 7.94, 4.8), (x1 - 0.1, 8.08, 7.2), m["limestone_plain"], uv_scale=1.0, bevel=0.01)

    # 3. Decorative cresting on the copper parapets (small vertical finials)
    for cx in range(-10, 11, 2):
        # Front parapet
        sub.add_box((cx - 0.08, -8.05, 14.48), (cx + 0.08, -7.95, 15.20), m["bronze_dark"], uv_scale=0.3, bevel=0.01)
        sub.add_cylinder((cx, -8.0, 15.20), (cx, -8.0, 15.45), radius=0.05, mat=m["brass"], segments=8)
        # Back parapet
        sub.add_box((cx - 0.08, 7.95, 14.48), (cx + 0.08, 8.05, 15.20), m["bronze_dark"], uv_scale=0.3, bevel=0.01)
        sub.add_cylinder((cx, 8.0, 15.20), (cx, 8.0, 15.45), radius=0.05, mat=m["brass"], segments=8)

    # 4. Carved brackets under the cornice (modillions) on front and back
    for k in range(22):
        dx = -10.6 + k * 0.96
        sub.add_box((dx - 0.12, -8.0, 12.70), (dx + 0.12, -7.85, 12.95), m["limestone"], uv_scale=0.3, bevel=0.02)
        sub.add_box((dx - 0.12, 7.85, 12.70), (dx + 0.12, 8.0, 12.95), m["limestone"], uv_scale=0.3, bevel=0.02)

    # 5. Finial ornaments on the clock tower spire corners
    for dx, dy in [(-2.2, -2.2), (2.2, -2.2), (-2.2, 2.2), (2.2, 2.2)]:
        sub.add_cylinder((dx, dy, 20.6), (dx, dy, 21.1), radius=0.08, mat=m["brass"], segments=8)
        sub.add_cylinder((dx, dy, 21.1), (dx, dy, 21.3), radius=0.05, mat=m["brass"], segments=8)

    return sub.build_object()


# ==============================================================================
# 22 — ROOF STRUCTURE & FRAMING  (NEW)
# ==============================================================================

def build_22_roof_structure_and_framing(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("22_Roof_Structure_And_Framing")

    # 1. Steel roof trusses under the copper roof (3 trusses spanning X)
    for tx in (-6.0, 0.0, 6.0):
        # Truss base (horizontal chord)
        sub.add_box((tx - 0.06, -7.9, 13.55), (tx + 0.06, 7.9, 13.70), m["steel_struct"], uv_scale=0.5)
        # Truss apex (ridge beam section)
        sub.add_box((tx - 0.05, -0.3, 13.70), (tx + 0.05, 0.3, 13.75), m["steel_struct"], uv_scale=0.5)
        # Vertical web members
        for wz in (-5.0, -2.5, 0.0, 2.5, 5.0):
            sub.add_box((tx - 0.03, wz - 0.03, 13.55), (tx + 0.03, wz + 0.03, 13.70), m["steel_struct"], uv_scale=0.3)
        # Diagonal web members
        for wz in (-7.0, -4.5, -2.0, 0.5, 3.0, 5.5, 7.0):
            if wz < 0:
                hz_top = 13.75
            else:
                hz_top = 13.70
            sub.add_box((tx - 0.025, wz - 0.05, 13.55), (tx + 0.025, wz + 0.05, hz_top), m["steel_struct"], uv_scale=0.3)

    # 2. Purlins running perpendicular (along Y) on the roof surface
    for py in (-7.0, -4.0, -1.0, 2.0, 5.0):
        sub.add_box((-10.8, py - 0.03, 13.73), (10.8, py + 0.03, 13.77), m["steel_struct"], uv_scale=0.3)

    # 3. Collar beams at the gable ends (clock tower base)
    sub.add_box((-3.2, -6.7, 13.55), (3.2, 0.7, 13.70), m["steel_struct"], uv_scale=0.5)

    # 4. Roof access catwalk (steel grating walkway across the roof)
    sub.add_box((-8.0, -6.5, 13.80), (8.0, -5.5, 13.86), m["steel_struct"], uv_scale=1.0)
    # Catwalk railings
    for cy_cw in (-6.5, -5.5):
        sub.add_pipe_run([(-8.0, cy_cw, 13.90), (8.0, cy_cw, 13.90)], radius=0.03, mat=m["stainless"], segments=8)
        for cx_cw in range(-7, 8, 2):
            sub.add_cylinder((cx_cw, cy_cw, 13.86), (cx_cw, cy_cw, 13.90), radius=0.015, mat=m["stainless"], segments=6)

    # 5. Gable framing at the clock tower (decorative)
    sub.add_box((-3.1, -6.6, 13.70), (3.1, 0.6, 13.80), m["steel_struct"], uv_scale=0.5)
    sub.add_box((-3.0, -6.5, 13.80), (3.0, 0.5, 13.85), m["steel_struct"], uv_scale=0.5)

    # 6. Roof structural beams at the penthouse base
    for bx in (4.0, 6.0, 8.0):
        sub.add_box((bx - 0.04, 2.9, 14.28), (bx + 0.04, 7.1, 14.32), m["steel_struct"], uv_scale=0.3)
        sub.add_box((bx - 0.04, 2.9, 14.30), (bx + 0.04, 7.1, 14.35), m["steel_struct"], uv_scale=0.3)

    return sub.build_object()


# ==============================================================================
# 23 — PLAZA PAVING INLAVS & DIRECTIONAL DETAILS  (NEW)
# ==============================================================================

def build_23_plaza_paving_inlays_and_details(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("23_Plaza_Paving_Inlays_And_Details")

    # 1. Decorative paving inlay rings at key plaza nodes
    for cx, cy, r in [(0.0, -14.5, 1.8), (8.0, -13.0, 1.2), (-8.0, -13.0, 1.2), (16.0, -2.0, 2.5), (-13.0, -9.5, 1.5)]:
        # Outer ring (marble)
        sub.add_cylinder((cx, cy, 0.03), (cx, cy, 0.05), radius=r, mat=m["marble_white"], segments=32)
        # Inner ring (granite)
        sub.add_cylinder((cx, cy, 0.05), (cx, cy, 0.07), radius=r - 0.2, mat=m["granite"], segments=32)
        # Center disc
        sub.add_cylinder((cx, cy, 0.07), (cx, cy, 0.08), radius=r - 0.4, mat=m["sidewalk"], segments=32)

    # 2. Directional paving lines (granite strips) leading to the entrance
    for dx in range(-5, 6):
        lx = -0.15 + dx * 0.1
        sub.add_box((lx, -15.5, 0.03), (lx + 0.04, -8.0, 0.045), m["granite"], uv_scale=0.5)

    # 3. Engraved pavement markers (bronze disks) at intervals
    for cx, cy in [(-4.0, -12.0), (4.0, -12.0), (-4.0, 8.0), (4.0, 8.0), (12.0, -5.0), (-12.0, 8.0)]:
        sub.add_cylinder((cx, cy, 0.03), (cx, cy, 0.05), radius=0.15, mat=m["brass"], segments=16)
        sub.add_cylinder((cx, cy, 0.05), (cx, cy, 0.06), radius=0.1, mat=m["bronze_dark"], segments=16)

    # 4. Paving border bands (granite) around the plaza entrance zone
    sub.add_box((-4.5, -15.8, 0.03), (4.5, -15.5, 0.05), m["granite"], uv_scale=0.8)
    sub.add_box((-4.5, -14.5, 0.03), (4.5, -14.2, 0.05), m["granite"], uv_scale=0.8)

    # 5. Illuminated paver grid (LED strips embedded in the paving)
    for px in range(-14, 22, 3):
        sub.add_box((px - 0.04, -15.6, 0.04), (px + 0.04, -15.2, 0.06), m["emit_led_strip"], uv_scale=0.1)
    for py in range(-12, 10, 3):
        sub.add_box((-14.0, py - 0.04, 0.04), (-13.6, py + 0.04, 0.06), m["emit_led_strip"], uv_scale=0.1)

    # 6. Decorative compass rose at the plaza center-front
    cx, cy = 0.0, -11.0
    for ang_i in range(8):
        ang = ang_i * math.pi / 4
        r0, r1 = 0.8, 1.5
        p1 = (cx + math.cos(ang) * r0, cy + math.sin(ang) * r0)
        p2 = (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
        sub.add_box((p1[0] - 0.04, p1[1] - 0.04, 0.04), (p2[0] + 0.04, p2[1] + 0.04, 0.06), m["granite"], uv_scale=0.3)
    sub.add_cylinder((cx, cy, 0.05), (cx, cy, 0.07), radius=0.7, mat=m["marble_white"], segments=24)
    sub.add_cylinder((cx, cy, 0.07), (cx, cy, 0.08), radius=0.4, mat=m["bronze_dark"], segments=24)

    # 7. Steps approach paving detail (bronze edge strips along the step faces)
    for i in range(9):
        y0 = -14.0 + 0.6667 * i
        sub.add_box((-6.0, y0 - 0.04, 0.15 * (i + 1) - 0.02), (6.0, y0, 0.15 * (i + 1)), m["brass"], uv_scale=0.3)

    return sub.build_object()


# ==============================================================================
# 24 — LANDSCAPING & RAIN GARDENS  (NEW)
# ==============================================================================

def build_24_landscaping_and_rain_gardens(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("24_Landscaping_And_Rain_Gardens")

    # 1. Rain garden bioswale along the rear (+Y) site boundary
    #    Curbed channel with soil, gravel, and planting
    sub.add_box((-18.0, 13.5, 0.02), (27.0, 15.0, 0.35), m["soil_mulch"], uv_scale=2.0)
    # Gravel layer
    sub.add_box((-18.0, 13.7, 0.25), (27.0, 14.8, 0.33), m["granite"], uv_scale=3.0)
    # Bioswale planting (shrubs)
    for pi in range(30):
        px = -17.5 + pi * 1.5
        sub.add_oriented_box((px, 14.2, 0.35), (0.6, 0.4, 0.4), mat=m["foliage_shrub"], yaw=0.4)
    # Bioswale curb stones
    sub.add_box((-18.0, 13.4, 0.02), (27.0, 13.6, 0.12), m["granite"], uv_scale=1.5)
    sub.add_box((-18.0, 15.0, 0.02), (27.0, 15.2, 0.12), m["granite"], uv_scale=1.5)

    # 2. Additional tree planters with grates along the metro pavilion walkway
    for px, py in [(21.0, 6.0), (23.0, 8.0), (21.0, 11.0), (24.0, 12.0)]:
        sub.add_box((px - 0.7, py - 0.7, 0.02), (px + 0.7, py + 0.7, 0.55), m["granite"], uv_scale=0.8, bevel=0.02)
        sub.add_box((px - 0.6, py - 0.6, 0.55), (px + 0.6, py + 0.6, 0.65), m["soil_mulch"])
        # Tree grate
        sub.add_box((px - 0.55, py - 0.55, 0.64), (px + 0.55, py + 0.55, 0.68), m["steel_struct"], uv_scale=0.5)
        # Shrub understory
        for sx, sy in ((-0.4, -0.4), (0.4, 0.3)):
            sub.add_oriented_box((px + sx, py + sy, 0.68), (0.35, 0.35, 0.2), mat=m["foliage_shrub"], yaw=sx)

    # 3. Additional ornamental tree at the plaza corners
    for px, py in [(-16.0, 8.0), (16.0, 8.0), (-16.0, 3.0)]:
        sub.add_box((px - 0.7, py - 0.7, 0.02), (px + 0.7, py + 0.7, 0.5), m["granite"], uv_scale=0.8, bevel=0.02)
        sub.add_box((px - 0.6, py - 0.6, 0.5), (px + 0.6, py + 0.6, 0.6), m["soil_mulch"])
        add_tree(sub, px, py, 0.60, 4.5, 1.2, m)

    # 4. Ground cover planting beds along the stylobate base
    for bx in range(-12, 13, 4):
        sub.add_box((bx - 0.4, -8.6, 0.02), (bx + 0.4, -9.0, 0.15), m["soil_mulch"], uv_scale=1.0)
        for gx in range(-3, 4):
            sub.add_oriented_box((bx + gx * 0.12, -8.8, 0.15), (0.15, 0.15, 0.1), mat=m["foliage_shrub"], yaw=gx * 0.5)

    # 5. Curb extension planters at the front (filled with foliage)
    for cx in (-4.0, 4.0, 12.0):
        sub.add_box((cx - 0.6, -16.5, 0.02), (cx + 0.6, -15.8, 0.5), m["granite"], uv_scale=0.8, bevel=0.02)
        sub.add_box((cx - 0.5, -16.4, 0.5), (cx + 0.5, -15.9, 0.6), m["soil_mulch"])
        sub.add_oriented_box((cx, -16.15, 0.6), (0.5, 0.4, 0.3), mat=m["foliage_shrub"], yaw=0.3)

    # 6. Trellis with climbing vines along the rear perimeter wall
    sub.add_box((-18.0, 13.5, 2.0), (27.0, 13.5, 2.1), m["bronze_dark"], uv_scale=1.0)
    sub.add_box((-18.0, 13.5, 2.1), (27.0, 13.5, 2.15), m["bronze_dark"], uv_scale=0.5)
    # Trellis posts
    for tx in range(-18, 28, 3):
        sub.add_box((tx - 0.05, 13.45, 0.0), (tx + 0.05, 13.6, 2.15), m["bronze_dark"], uv_scale=0.5)
    # Climbing vine foliage
    for vx in range(-17, 27, 2):
        sub.add_oriented_box((vx, 13.7, 1.8), (0.6, 0.3, 0.6), mat=m["foliage_shrub"], yaw=0.5)

    return sub.build_object()


# ==============================================================================
# 25 — ENTRANCE CANOPY & DOOR HARDWARE  (NEW)
# ==============================================================================

def build_25_entrance_canopy_and_door_hardware(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("25_Entrance_Canopy_And_Door_Hardware")

    # 1. Bronze entrance door frames (both leaves) with raised panel detail
    for dx0, dx1 in [(-1.4, -0.05), (0.05, 1.4)]:
        # Frame stiles (vertical)
        sub.add_box((dx0 - 0.04, -8.07, 1.35), (dx0, -7.93, 5.50), m["bronze_dark"], uv_scale=0.8, bevel=0.01)
        sub.add_box((dx1, -8.07, 1.35), (dx1 + 0.04, -7.93, 5.50), m["bronze_dark"], uv_scale=0.8, bevel=0.01)
        # Frame top rail
        sub.add_box((dx0 - 0.04, -8.07, 5.46), (dx1 + 0.04, -7.93, 5.54), m["bronze_dark"], uv_scale=0.8)
        # Frame bottom rail
        sub.add_box((dx0 - 0.04, -8.07, 1.35), (dx1 + 0.04, -7.93, 1.42), m["bronze_dark"], uv_scale=0.8)
        # Raised panel insets
        sub.add_box((dx0 + 0.03, -8.04, 1.55), (dx1 - 0.03, -7.96, 5.40), m["bronze_dark"], uv_scale=0.6, bevel=0.02)

    # 2. Door vision panels (glass portholes in each leaf)
    for dx in (-0.725, 0.725):
        sub.add_box((dx - 0.12, -8.04, 2.6), (dx + 0.12, -7.96, 3.5), m["glass_entrance"], uv_scale=0.5)
        sub.add_box((dx - 0.15, -8.05, 2.55), (dx + 0.15, -7.95, 3.55), m["bronze_dark"], uv_scale=0.4)

    # 3. Door handles (polished brass, both leaves)
    for dx in (-0.05, 1.4):
        sub.add_box((dx - 0.02, -8.02, 2.3), (dx + 0.02, -7.98, 2.45), m["brass"], uv_scale=0.2, bevel=0.01)
        sub.add_cylinder((dx + 0.08, -8.0, 2.3), (dx + 0.16, -8.0, 2.3), radius=0.025, mat=m["brass"], segments=8)

    # 4. Threshold bronze plates at the door base
    sub.add_box((-1.45, -8.07, 1.32), (1.45, -7.93, 1.38), m["brass"], uv_scale=0.8)

    # 5. Door knockers (brass, on both leaves)
    for dx in (-0.5, 0.5):
        sub.add_cylinder((dx, -8.0, 3.0), (dx, -8.0, 3.12), radius=0.06, mat=m["brass"], segments=10)
        sub.add_cylinder((dx, -8.0, 3.12), (dx, -8.0, 3.18), radius=0.04, mat=m["brass"], segments=8)

    # 6. Mail slot (bronze, on the left leaf)
    sub.add_box((-1.2, -8.04, 1.7), (-0.9, -7.96, 1.85), m["bronze_dark"], uv_scale=0.3)

    # 7. Address plaque above the entrance
    sub.add_oriented_box((0.0, -8.82, 5.75), (3.2, 0.10, 0.55), mat=m["sign_address"], yaw=0.0, fit_uv_front=True)
    sub.add_box((-1.7, -8.84, 5.72), (1.7, -8.74, 6.08), m["bronze_dark"], uv_scale=0.5, bevel=0.01)

    # 8. Door canopy light strips (LED) under the canopy
    sub.add_box((-2.5, -8.75, 5.62), (2.5, -7.90, 5.68), m["emit_led_strip"], uv_scale=0.8)
    sub.add_box((-2.5, -8.75, 5.66), (2.5, -7.90, 5.72), m["emit_led_strip"], uv_scale=0.4)

    # 9. Threshold step bronze edging at the portico front
    sub.add_box((-1.6, -10.5, 1.42), (1.6, -10.2, 1.50), m["brass"], uv_scale=0.5)

    return sub.build_object()


# ==============================================================================
# 26 — INTERIOR DECORATIVE FINISHES & LIGHTING  (NEW)
# ==============================================================================

def build_26_interior_decorative_finishes_and_lighting(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("26_Interior_Decorative_Finishes_And_Lighting")

    # 1. Wall paneling (wainscot) on the lower interior walls
    for z0, z1 in [(1.55, 3.0), (4.70, 6.15)]:
        # Front wall wainscot
        sub.add_box((-10.5, -7.6, z0), (10.5, -7.4, z1), m["oak_floor"], uv_scale=1.5, bevel=0.01)
        sub.add_box((-10.5, -7.6, z0), (10.5, -7.5, z0 + 0.05), m["bronze_dark"], uv_scale=0.5)
        # Back wall wainscot
        sub.add_box((-10.5, 7.4, z0), (10.5, 7.6, z1), m["oak_floor"], uv_scale=1.5, bevel=0.01)
        sub.add_box((-10.5, 7.5, z0), (10.5, 7.6, z0 + 0.05), m["bronze_dark"], uv_scale=0.5)
        # Side wall wainscot
        sub.add_box((10.5, -7.6, z0), (10.6, 7.6, z1), m["oak_floor"], uv_scale=1.5, bevel=0.01)
        sub.add_box((10.5, -7.6, z0), (10.6, 7.6, z0 + 0.05), m["bronze_dark"], uv_scale=0.5)
        sub.add_box((-10.6, -7.6, z0), (-10.5, 7.6, z1), m["oak_floor"], uv_scale=1.5, bevel=0.01)
        sub.add_box((-10.6, -7.6, z0), (-10.5, 7.6, z0 + 0.05), m["bronze_dark"], uv_scale=0.5)

    # 2. Picture rails at ceiling height on each floor
    for z_pic in (4.3, 7.3, 10.3):
        sub.add_box((-10.5, -7.6, z_pic), (10.5, -7.5, z_pic + 0.06), m["bronze_dark"], uv_scale=0.5)
        sub.add_box((-10.5, 7.5, z_pic), (10.5, 7.6, z_pic + 0.06), m["bronze_dark"], uv_scale=0.5)

    # 3. Ceiling rosettes (decorative plaster medallions) above key areas
    for z_ceil in (4.5, 7.5, 10.5):
        for cx, cy in [(-5.0, -3.0), (0.0, -3.0), (5.0, -3.0), (-5.0, 3.0), (0.0, 3.0), (5.0, 3.0)]:
            sub.add_cylinder((cx, cy, z_ceil + 2.55), (cx, cy, z_ceil + 2.62), radius=0.5, mat=m["plaster_warm"], segments=20)
            sub.add_cylinder((cx, cy, z_ceil + 2.62), (cx, cy, z_ceil + 2.68), radius=0.35, mat=m["plaster_warm"], segments=20)

    # 4. Wall sconces (brass, on interior walls)
    for z_sc in (4.0, 7.0, 10.0):
        for x_sc in (-8.0, 0.0, 8.0):
            # Front wall sconces
            sub.add_box((x_sc - 0.08, -7.55, z_sc), (x_sc + 0.08, -7.45, z_sc + 0.25), m["brass"], uv_scale=0.2, bevel=0.01)
            sub.add_box((x_sc - 0.12, -7.57, z_sc + 0.1), (x_sc + 0.12, -7.43, z_sc + 0.2), m["emit_soft"], uv_scale=0.2)
            # Back wall sconces
            sub.add_box((x_sc - 0.08, 7.45, z_sc), (x_sc + 0.08, 7.55, z_sc + 0.25), m["brass"], uv_scale=0.2, bevel=0.01)
            sub.add_box((x_sc - 0.12, 7.43, z_sc + 0.1), (x_sc + 0.12, 7.57, z_sc + 0.2), m["emit_soft"], uv_scale=0.2)

    # 5. Decorative pendant chandeliers (bronze + emitting) in the central hall
    for z_p in (4.5, 7.5):
        for cx, cy in [(0.0, 0.0), (-4.5, -3.5), (4.5, -3.5)]:
            # Pendant rod
            sub.add_cylinder((cx, cy, z_p + 2.6), (cx, cy, z_p + 3.3), radius=0.03, mat=m["bronze_dark"], segments=6)
            # Chandelier body
            sub.add_cylinder((cx, cy, z_p + 3.3), (cx, cy, z_p + 3.5), radius=0.25, mat=m["bronze_dark"], segments=10)
            sub.add_cylinder((cx, cy, z_p + 3.5), (cx, cy, z_p + 3.55), radius=0.18, mat=m["emit_soft"], segments=10)
            # Arms
            for ang in range(4):
                a = ang * math.pi / 2 + math.pi / 4
                ax = cx + math.cos(a) * 0.25
                ay = cy + math.sin(a) * 0.25
                sub.add_cylinder((cx, cy, z_p + 3.45), (ax, ay, z_p + 3.4), radius=0.02, mat=m["bronze_dark"], segments=6)
                sub.add_cylinder((ax, ay, z_p + 3.35), (ax, ay, z_p + 3.55), radius=0.03, mat=m["emit_soft"], segments=6)

    # 6. Coffered ceiling beams (darker plaster grid on upper floor)
    for z_cof in (7.5, 10.5):
        for cx in range(-9, 10, 3):
            sub.add_box((cx - 0.12, -7.6, z_cof + 2.55), (cx + 0.12, 7.6, z_cof + 2.68), m["plaster_warm"], uv_scale=0.5)

    # 7. Floor inlay pattern (terrazzo with bronze dividers) at the entrance
    sub.add_box((-2.0, -7.8, 1.36), (2.0, -7.55, 1.38), m["brass"], uv_scale=0.3)
    sub.add_box((-1.5, -7.7, 1.36), (1.5, -7.6, 1.38), m["marble_white"], uv_scale=0.3)

    return sub.build_object()


# ==============================================================================
# 27 — ROOFTOP MECHANICAL SCREENING  (NEW)
# ==============================================================================

def build_27_rooftop_mechanical_screening(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("27_Rooftop_Mechanical_Screening")

    # 1. Louvered screening wall around the mechanical penthouse
    sub.add_box((3.9, 2.9, 16.75), (8.1, 3.0, 18.6), m["louver_mech"], uv_scale=1.2, bevel=0.01)
    sub.add_box((3.9, 6.0, 16.75), (8.1, 7.1, 18.6), m["louver_mech"], uv_scale=1.2, bevel=0.01)
    # Louver slats on all four faces of the screen
    for li in range(10):
        lx = 4.0 + li * 0.4
        sub.add_box((lx - 0.02, 3.0, 16.8), (lx + 0.02, 3.05, 18.55), m["steel_struct"], uv_scale=0.2)
        sub.add_box((lx - 0.02, 6.05, 16.8), (lx + 0.02, 6.10, 18.55), m["steel_struct"], uv_scale=0.2)
    for li in range(10):
        ly = 3.0 + li * 0.4
        sub.add_box((4.0, ly - 0.02, 16.8), (4.05, ly + 0.02, 18.55), m["steel_struct"], uv_scale=0.2)
        sub.add_box((8.05, ly - 0.02, 16.8), (8.10, ly + 0.02, 18.55), m["steel_struct"], uv_scale=0.2)

    # 2. Screen cap (copper)
    sub.add_box((3.85, 2.85, 18.6), (8.15, 7.15, 18.85), m["copper"], uv_scale=1.2)
    sub.add_box((3.85, 2.85, 18.85), (8.15, 7.15, 18.92), m["bronze_dark"], uv_scale=0.5)

    # 3. Equipment platform with railing around the penthouse
    sub.add_box((3.8, 2.8, 16.70), (8.2, 7.2, 16.75), m["steel_struct"], uv_scale=1.0)
    # Railing
    for y_r in (2.85, 7.15):
        sub.add_pipe_run([(3.85, y_r, 16.80), (8.15, y_r, 16.80)], radius=0.03, mat=m["stainless"], segments=8)
        for rx in range(4, 8, 1):
            sub.add_cylinder((rx, y_r, 16.75), (rx, y_r, 16.80), radius=0.015, mat=m["stainless"], segments=6)
    for x_r in (3.85, 8.15):
        sub.add_pipe_run([(x_r, 2.85, 16.80), (x_r, 7.15, 16.80)], radius=0.03, mat=m["stainless"], segments=8)

    # 4. Additional exhaust vents on the screen (cylindrical)
    for vx, vy in [(4.5, 3.2), (7.5, 3.2), (4.5, 6.8), (7.5, 6.8)]:
        sub.add_cylinder((vx, vy, 16.8), (vx, vy, 17.5), radius=0.15, mat=m["steel_struct"], segments=10)
        sub.add_cylinder((vx, vy, 17.5), (vx, vy, 17.6), radius=0.18, mat=m["bronze_dark"], segments=10)

    # 5. Rooftop equipment enclosure (covering the condenser units)
    sub.add_box((-8.0, -5.5, 14.10), (-5.8, -3.8, 15.20), m["louver_mech"], uv_scale=1.0, bevel=0.01)
    for li in range(6):
        lx = -7.9 + li * 0.35
        sub.add_box((lx - 0.02, -5.4, 14.15), (lx + 0.02, -5.35, 15.15), m["steel_struct"], uv_scale=0.2)
        lx2 = -5.9 + li * 0.35
        sub.add_box((lx2 - 0.02, -3.9, 14.15), (lx2 + 0.02, -3.85, 15.15), m["steel_struct"], uv_scale=0.2)
    sub.add_box((-8.05, -5.55, 15.20), (-5.75, -3.75, 15.40), m["copper"], uv_scale=1.0)

    # 6. Second equipment enclosure
    sub.add_box((6.0, 4.5, 14.10), (8.5, 6.2, 15.00), m["louver_mech"], uv_scale=1.0, bevel=0.01)
    for li in range(5):
        lx = 6.1 + li * 0.45
        sub.add_box((lx - 0.02, 4.6, 14.15), (lx + 0.02, 4.65, 14.95), m["steel_struct"], uv_scale=0.2)
    sub.add_box((5.95, 4.45, 15.00), (8.55, 6.25, 15.20), m["copper"], uv_scale=1.0)

    return sub.build_object()


# ==============================================================================
# 28 — SITE LIGHTING & WAYFINDING  (NEW)
# ==============================================================================

def build_28_site_lighting_and_wayfinding(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("28_Site_Lighting_And_Wayfinding")

    # 1. Wall-mounted floodlights on the building facades (illuminating the plaza)
    for x_fl in (-8.0, 0.0, 8.0):
        # Front facade floodlight fixtures
        sub.add_box((x_fl - 0.12, -8.05, 7.0), (x_fl + 0.12, -7.95, 7.25), m["bronze_dark"], uv_scale=0.3, bevel=0.01)
        sub.add_box((x_fl - 0.15, -8.06, 7.15), (x_fl + 0.15, -7.94, 7.30), m["emit_led_strip"], uv_scale=0.2)
    # Side facade floodlights
    for y_fl in (-3.0, 3.0):
        sub.add_box((11.05, y_fl - 0.12, 7.0), (11.20, y_fl + 0.12, 7.25), m["bronze_dark"], uv_scale=0.3, bevel=0.01)
        sub.add_box((11.10, y_fl - 0.15, 7.15), (11.25, y_fl + 0.15, 7.30), m["emit_led_strip"], uv_scale=0.2)
        sub.add_box((-11.20, y_fl - 0.12, 7.0), (-11.05, y_fl + 0.12, 7.25), m["bronze_dark"], uv_scale=0.3, bevel=0.01)
        sub.add_box((-11.25, y_fl - 0.15, 7.15), (-11.10, y_fl + 0.15, 7.30), m["emit_led_strip"], uv_scale=0.2)

    # 2. Ground recessed step lights along the steps and ramp
    for i in range(9):
        y0 = -14.0 + 0.6667 * i
        sub.add_box((-5.9, y0 + 0.3, 0.15 * (i + 1) - 0.02), (5.9, y0 + 0.35, 0.15 * (i + 1)), m["emit_led_strip"], uv_scale=0.3)
    for k in range(6):
        t = k / 6
        z_r = 0.18 + 0.675 * t
        sub.add_box((15.1, -14.0 + 8.1 * t, z_r), (15.4, -13.8 + 8.1 * t, z_r + 0.04), m["emit_led_strip"], uv_scale=0.2)

    # 3. Recessed paving lights along the main walkway
    for wx in range(-10, 20, 4):
        sub.add_box((wx - 0.1, -15.4, 0.02), (wx + 0.1, -15.3, 0.04), m["emit_led_strip"], uv_scale=0.1)

    # 4. Illuminated building directory sign at the plaza entrance
    sub.add_box((-17.2, -13.5, 0.02), (-16.8, -12.8, 3.8), m["stainless"], uv_scale=0.5, bevel=0.01)
    sub.add_box((-17.25, -13.55, 3.6), (-16.75, -12.75, 3.85), m["bronze_dark"], uv_scale=0.3)
    sub.add_box((-17.15, -13.45, 3.0), (-16.85, -12.85, 3.3), m["sign_address"], uv_scale=0.5)
    sub.add_cylinder((-17.0, -13.15, 0.02), (-17.0, -13.15, 0.3), radius=0.18, mat=m["bronze_dark"], segments=8)

    # 5. Directional ground lights at the plaza fork
    for dx, dy, yaw in [(16.0, 1.0, 0.0), (18.0, -1.0, math.pi / 2), (14.0, 2.5, -math.pi / 2)]:
        sub.add_cylinder((dx, dy, 0.02), (dx, dy, 0.12), radius=0.1, mat=m["stainless"], segments=8)
        sub.add_box((dx - 0.08, dy - 0.08, 0.10), (dx + 0.08, dy + 0.08, 0.14), m["emit_led_strip"], uv_scale=0.1)

    # 6. Under-canopy light strips on the portico
    for x_pc in range(-4, 5, 2):
        sub.add_box((x_pc - 0.06, -10.48, 7.0), (x_pc + 0.06, -10.44, 7.06), m["emit_led_strip"], uv_scale=0.2)

    # 7. Entrance step light strips (vertical on the step faces)
    for i in range(9):
        y0 = -14.0 + 0.6667 * i
        sub.add_box((-6.0, y0, 0.15 * (i + 1) - 0.04), (-5.9, y0 + 0.02, 0.15 * (i + 1) - 0.01), m["emit_led_strip"], uv_scale=0.2)
        sub.add_box((6.0, y0, 0.15 * (i + 1) - 0.04), (5.9, y0 + 0.02, 0.15 * (i + 1) - 0.01), m["emit_led_strip"], uv_scale=0.2)

    return sub.build_object()


# ==============================================================================
# 29 — ENTRY PLAZA FURNISHINGS  (NEW)
# ==============================================================================

def build_29_entry_plaza_furnishings(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("29_Entry_Plaza_Furnishings")

    # 1. Additional cedar benches with bronze frames (varied orientations)
    for bx, by, yaw in [(-14.0, 2.0, 0.0), (14.0, 2.0, 0.0), (-15.0, 6.0, math.pi / 2),
                        (15.0, 6.0, -math.pi / 2), (0.0, 9.0, 0.0), (-3.0, 11.0, math.pi / 2),
                        (3.0, 11.0, -math.pi / 2), (16.0, -5.0, 0.0)]:
        sub.add_oriented_box((bx, by, 0.62), (2.0, 0.55, 0.08), mat=m["cedar"], yaw=yaw, bevel=0.01)
        sub.add_oriented_box((bx, by + (0.28 if yaw == 0 else 0.0), 0.95), (2.0, 0.08, 0.55), mat=m["cedar"], yaw=yaw, bevel=0.01)
        for lx_off in (-0.85, 0.85):
            off_x = lx_off if yaw == 0 else 0.0
            off_y = 0.0 if yaw == 0 else lx_off
            sub.add_oriented_box((bx + off_x, by + off_y, 0.30), (0.08, 0.08, 0.62), mat=m["bronze_dark"], yaw=yaw)

    # 2. Bike racks (additional, hoop style with center bar)
    for bx in (-9.0, 2.0, 10.0, 18.0):
        sub.add_cylinder((bx, -15.2, 0.02), (bx, -15.2, 0.75), radius=0.22, mat=m["stainless"], segments=10)
        sub.add_cylinder((bx, -14.6, 0.02), (bx, -14.6, 0.75), radius=0.22, mat=m["stainless"], segments=10)
        sub.add_cylinder((bx, -14.9, 0.02), (bx, -14.9, 0.75), radius=0.04, mat=m["stainless"], segments=6)

    # 3. Trash receptacles (bronze, with recycling split)
    for tx, ty in [(-8.0, -13.5), (8.0, -13.5), (0.0, 12.0), (16.0, -8.0)]:
        sub.add_cylinder((tx, ty, 0.02), (tx, ty, 0.85), radius=0.25, mat=m["bronze_dark"], segments=12)
        sub.add_cylinder((tx, ty, 0.85), (tx, ty, 0.92), radius=0.27, mat=m["bronze_dark"], segments=12)
        # Recycling divider (stainless, vertical)
        sub.add_box((tx - 0.02, ty - 0.22, 0.02), (tx + 0.02, ty + 0.22, 0.85), m["stainless"], uv_scale=0.3)

    # 4. Planter boxes (granite, with soil and small trees)
    for px, py in [(-14.5, 9.0), (14.5, 9.0), (0.0, 7.5), (-15.0, 0.0), (15.0, 0.0)]:
        sub.add_box((px - 0.6, py - 0.6, 0.02), (px + 0.6, py + 0.6, 0.55), m["granite"], uv_scale=0.8, bevel=0.02)
        sub.add_box((px - 0.5, py - 0.5, 0.55), (px + 0.5, py + 0.5, 0.65), m["soil_mulch"])
        add_tree(sub, px, py, 0.65, 3.5, 0.9, m)

    # 5. Drinking fountain (stainless, at the plaza level)
    fx, fy = -4.0, -11.5
    sub.add_cylinder((fx, fy, 0.02), (fx, fy, 0.85), radius=0.25, mat=m["stainless"], segments=12)
    sub.add_cylinder((fx, fy, 0.85), (fx, fy, 0.92), radius=0.30, mat=m["stainless"], segments=12)
    sub.add_box((fx - 0.2, fy - 0.05, 0.92), (fx + 0.2, fy + 0.15, 1.10), m["stainless"], uv_scale=0.3, bevel=0.01)
    sub.add_cylinder((fx, fy + 0.05, 1.10), (fx, fy + 0.05, 1.15), radius=0.03, mat=m["stainless"], segments=6)

    # 6. Information kiosk (bronze post with signage)
    kx, ky = 12.0, 9.5
    sub.add_cylinder((kx, ky, 0.02), (kx, ky, 3.0), radius=0.08, mat=m["bronze_dark"], segments=10)
    sub.add_cylinder((kx, ky, 0.02), (kx, ky, 0.3), radius=0.2, mat=m["bronze_dark"], segments=10)
    sub.add_oriented_box((kx, ky, 2.6), (1.0, 0.8, 0.08), mat=m["sign_address"], yaw=0.0, fit_uv_front=True)
    sub.add_oriented_box((kx, ky, 1.8), (0.8, 0.6, 0.08), mat=m["sign_address"], yaw=0.0, fit_uv_front=True)

    # 7. Decorative planter with LED rim (at the steps approach)
    for px in (-3.0, 3.0):
        sub.add_box((px - 0.5, -13.8, 0.02), (px + 0.5, -13.0, 0.6), m["granite"], uv_scale=0.8, bevel=0.02)
        sub.add_box((px - 0.4, -13.7, 0.6), (px + 0.4, -13.1, 0.7), m["soil_mulch"])
        for sx, sy in ((-0.2, -0.3), (0.2, 0.1)):
            sub.add_oriented_box((px + sx, -13.4 + sy, 0.7), (0.3, 0.3, 0.3), mat=m["foliage_shrub"], yaw=sx)
        sub.add_box((px - 0.5, -13.8, 0.58), (px + 0.5, -13.0, 0.62), m["emit_led_strip"], uv_scale=0.3)

    return sub.build_object()


# ==============================================================================
# 30 — STRUCTURAL FOUNDATIONS & BASEMENT  (NEW)
# ==============================================================================

def build_30_structural_foundations_and_basement(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("30_Structural_Foundations_And_Basement")

    # 1. Foundation footings (granite, below the stylobate)
    sub.add_box((-13.8, -8.8, -0.60), (13.8, 10.8, -0.12), m["granite"], uv_scale=2.0, bevel=0.02)
    sub.add_box((-14.0, -9.0, -0.80), (14.0, 11.0, -0.60), m["granite"], uv_scale=2.0, bevel=0.02)

    # 2. Basement foundation walls (concrete, below grade)
    sub.add_box((-13.5, -8.5, -0.12), (13.5, 10.5, 0.02), m["sidewalk"], uv_scale=2.0)
    # Basement wall fluting (vertical ribs)
    for fx in range(-12, 13, 2):
        sub.add_box((fx - 0.05, -8.5, -0.12), (fx + 0.05, 10.5, 0.02), m["sidewalk"], uv_scale=0.3)

    # 3. Basement access hatch (steel, at the rear)
    sub.add_box((-2.0, 10.6, -0.12), (2.0, 11.6, 0.0), m["steel_struct"], uv_scale=1.0, bevel=0.01)
    sub.add_box((-1.8, 10.7, 0.0), (1.8, 11.5, 0.06), m["steel_struct"], uv_scale=1.0, bevel=0.01)
    sub.add_box((-1.6, 10.8, 0.06), (1.6, 11.4, 0.10), m["bronze_dark"], uv_scale=0.5)
    # Hatch handle
    sub.add_cylinder((0.0, 11.2, 0.06), (0.0, 11.2, 0.18), radius=0.05, mat=m["stainless"], segments=8)

    # 4. Retaining wall at the rear (granite, stepped)
    sub.add_box((-18.0, 14.5, 0.02), (27.0, 15.0, 0.4), m["granite"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-18.0, 14.5, 0.4), (27.0, 14.7, 0.6), m["granite"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-18.1, 14.4, 0.6), (27.1, 14.6, 0.68), m["granite"], uv_scale=1.5, bevel=0.01)
    # Retaining wall cap
    sub.add_box((-18.1, 14.3, 0.68), (27.1, 15.1, 0.75), m["granite"], uv_scale=1.5, bevel=0.01)
    sub.add_box((-18.1, 14.3, 0.75), (27.1, 15.1, 0.78), m["bronze_dark"], uv_scale=0.5)

    # 5. Foundation drainage perforations (bronze weep holes along the stylobate base)
    for wx in range(-13, 14, 2):
        sub.add_box((wx - 0.04, -8.55, 0.02), (wx + 0.04, -8.45, 0.08), m["bronze_dark"], uv_scale=0.2)
        sub.add_box((wx - 0.04, 10.45, 0.02), (wx + 0.04, 10.55, 0.08), m["bronze_dark"], uv_scale=0.2)

    # 6. Subsurface utility conduit markers (bronze, at the site boundary)
    for ux in (-17.0, 0.0, 17.0):
        sub.add_box((ux - 0.06, -17.5, 0.02), (ux + 0.06, -17.2, 0.15), m["bronze_dark"], uv_scale=0.2)
        sub.add_box((ux - 0.06, -17.5, 0.15), (ux + 0.06, -17.2, 0.18), m["stainless"], uv_scale=0.2)

    # 7. Column footings under the portico columns
    for cx in (-3.6, -1.8, 0.0, 1.8, 3.6):
        sub.add_box((cx - 0.5, -9.75, -0.12), (cx + 0.5, -8.75, 0.02), m["granite"], uv_scale=0.8, bevel=0.01)
        sub.add_box((cx - 0.45, -9.7, -0.12), (cx + 0.45, -8.8, 0.02), m["sidewalk"], uv_scale=0.5)

    # 8. Utility vault access cover (steel, at the metro pavilion)
    sub.add_box((20.0, 5.5, 0.02), (21.0, 6.5, 0.06), m["steel_struct"], uv_scale=0.5, bevel=0.01)
    sub.add_box((20.1, 5.6, 0.06), (20.9, 6.4, 0.10), m["steel_struct"], uv_scale=0.5, bevel=0.01)
    sub.add_box((20.2, 5.7, 0.10), (20.8, 6.3, 0.12), m["bronze_dark"], uv_scale=0.3)

    return sub.build_object()


# ==============================================================================
# 31 — CLOCK TOWER INTERIOR & BELL MECHANISM  (NEW)
# ==============================================================================

def build_31_clock_tower_interior_and_bell_mechanism(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("31_Clock_Tower_Interior_And_Bell_Mechanism")

    # 1. Tower interior floor slabs (belfry levels)
    for z_f in (17.0, 18.5, 20.0):
        sub.add_box((-2.8, -6.4, z_f - 0.15), (2.8, 0.4, z_f), m["terrazzo"], uv_scale=1.0)

    # 2. Belfry structural columns (4 corners of the belfry interior)
    for cx, cy in [(-2.4, -6.0), (2.4, -6.0), (-2.4, 0.0), (2.4, 0.0)]:
        sub.add_cylinder((cx, cy, 17.0), (cx, cy, 20.0), radius=0.15, mat=m["limestone_plain"], segments=10)
        # Fluting
        for k in range(6):
            ang = k * math.pi / 3
            sub.add_box(
                (cx + math.cos(ang) * 0.15 - 0.02, cy + math.sin(ang) * 0.15 - 0.02, 17.1),
                (cx + math.cos(ang) * 0.15 + 0.02, cy + math.sin(ang) * 0.15 + 0.02, 19.9),
                m["bronze_dark"], uv_scale=0.2,
            )

    # 3. Bell (large cast bronze, suspended in the belfry)
    sub.add_cylinder((0.0, 0.0, 18.8), (0.0, 0.0, 19.3), radius=0.7, mat=m["bronze_dark"], segments=16)
    sub.add_cylinder((0.0, 0.0, 19.3), (0.0, 0.0, 19.5), radius=0.55, mat=m["bronze_dark"], segments=16)
    # Bell yoke
    sub.add_box((-0.3, -0.3, 19.5), (0.3, 0.3, 19.8), m["steel_struct"], uv_scale=0.3)
    # Bell rope
    sub.add_cylinder((0.0, 0.0, 19.8), (0.0, 0.0, 21.5), radius=0.02, mat=m["stainless"], segments=6)

    # 4. Clock mechanism gears and shaft (decorative, visible behind the clock faces)
    sub.add_cylinder((0.0, 0.0, 17.8), (0.0, 0.0, 18.2), radius=0.3, mat=m["steel_struct"], segments=12)
    for g_ang in range(6):
        a = g_ang * math.pi / 3
        gx = math.cos(a) * 0.25
        gy = math.sin(a) * 0.25
        sub.add_cylinder((gx, gy, 17.7), (gx, gy, 17.9), radius=0.08, mat=m["steel_struct"], segments=8)
        sub.add_cylinder((gx, gy, 17.9), (gx, gy, 18.1), radius=0.06, mat=m["bronze_dark"], segments=8)

    # 5. Clock face decorative ring (brass) around each face
    for (cx, cy, yaw) in [
        (0.0, -6.20, 0.0),
        (2.72, 0.0, math.pi / 2),
        (0.0, 0.80, math.pi),
        (-2.72, 0.0, -math.pi / 2),
    ]:
        sub.add_oriented_box((cx, cy, 18.2), (3.6, 0.06, 3.6), mat=m["brass"], yaw=yaw, bevel=0.01)
        # Hour markers (brass ticks around the dial)
        for h in range(12):
            a = h * math.pi / 6
            hx = cx + math.cos(a) * 1.3 * (1 if yaw == 0 or yaw == math.pi else 1)
            hy = cy + math.sin(a) * 1.3
            if yaw == math.pi / 2:
                tick_x, tick_y = cx, hy
                tick_z = 18.24
            elif yaw == -math.pi / 2:
                tick_x, tick_y = cx, hy
                tick_z = 18.24
            elif yaw == math.pi:
                tick_x, tick_y = cx + math.cos(a) * 1.3, cy
                tick_z = 18.24
            else:
                tick_x, tick_y = cx + math.cos(a) * 1.3, cy + math.sin(a) * 1.3
                tick_z = 18.24
            sub.add_box((tick_x - 0.03, tick_y - 0.03, 18.22), (tick_x + 0.03, tick_y + 0.03, 18.26), m["brass"], uv_scale=0.1)

    # 6. Tower belfry openings (arched, with bronze surrounds)
    for (x0, y0, x1, y1, face) in [
        (-1.2, -6.4, 1.2, -6.2, "front"),
        (-1.2, 0.2, 1.2, 0.4, "back"),
        (-2.65, -0.5, -2.45, 0.5, "left"),
        (2.45, -0.5, 2.65, 0.5, "right"),
    ]:
        if face == "front":
            sub.add_box((x0 - 0.1, y0 - 0.02, 16.8), (x1 + 0.1, y1 + 0.02, 19.6), m["bronze_dark"], uv_scale=0.3)
            sub.add_box((x0, y0, 16.9), (x1, y1, 19.5), m["glass_curtain"], uv_scale=0.5)
        elif face == "back":
            sub.add_box((x0 - 0.1, y0 - 0.02, 16.8), (x1 + 0.1, y1 + 0.02, 19.6), m["bronze_dark"], uv_scale=0.3)
            sub.add_box((x0, y0, 16.9), (x1, y1, 19.5), m["glass_curtain"], uv_scale=0.5)
        elif face == "left":
            sub.add_box((x0 - 0.02, y0 - 0.1, 16.8), (x1 + 0.02, y1 + 0.1, 19.6), m["bronze_dark"], uv_scale=0.3)
            sub.add_box((x0, y0 + 0.05, 16.9), (x1, y1 - 0.05, 19.5), m["glass_curtain"], uv_scale=0.5)
        else:
            sub.add_box((x0 - 0.02, y0 - 0.1, 16.8), (x1 + 0.02, y1 + 0.1, 19.6), m["bronze_dark"], uv_scale=0.3)
            sub.add_box((x0, y0 + 0.05, 16.9), (x1, y1 - 0.05, 19.5), m["glass_curtain"], uv_scale=0.5)

    # 7. Tower belfry railing (balustrade around the belfry interior)
    sub.add_pipe_run([(-2.5, -6.3, 17.5), (2.5, -6.3, 17.5)], radius=0.03, mat=m["bronze_dark"], segments=8)
    sub.add_pipe_run([(-2.5, -6.3, 17.5), (-2.5, 0.3, 17.5)], radius=0.03, mat=m["bronze_dark"], segments=8)
    sub.add_pipe_run([(2.5, -6.3, 17.5), (2.5, 0.3, 17.5)], radius=0.03, mat=m["bronze_dark"], segments=8)
    sub.add_pipe_run([(-2.5, 0.3, 17.5), (2.5, 0.3, 17.5)], radius=0.03, mat=m["bronze_dark"], segments=8)

    # 8. Tower access ladder to the spire
    for k in range(6):
        lz = 20.0 + k * 0.4
        sub.add_box((0.5 - 0.04, 0.5 - 0.04, lz), (0.5 + 0.04, 0.5 + 0.04, lz + 0.3), m["steel_struct"], uv_scale=0.2)
        sub.add_box((0.5 - 0.04, -0.5 - 0.04, lz), (0.5 + 0.04, -0.5 + 0.04, lz + 0.3), m["steel_struct"], uv_scale=0.2)

    return sub.build_object()


# ==============================================================================
# 32 — INTERIOR READING ROOM FURNITURE & FIXTURES  (NEW)
# ==============================================================================

def build_32_interior_reading_room_furniture_and_fixtures(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("32_Interior_Reading_Room_Furniture_And_Fixtures")

    # 1. Reading desks with brass lamps (floor 1, front hall)
    for tx, ty in [(-6.0, -2.0), (0.0, -2.0), (6.0, -2.0)]:
        # Desk top
        sub.add_box((tx - 0.8, ty - 0.4, 2.30), (tx + 0.8, ty + 0.4, 2.38), m["oak_floor"], uv_scale=1.0, bevel=0.01)
        # Desk legs
        for lx, ly in [(-0.6, -0.25), (0.6, -0.25), (-0.6, 0.25), (0.6, 0.25)]:
            sub.add_box((tx + lx - 0.04, ty + ly - 0.04, 1.55), (tx + lx + 0.04, ty + ly + 0.04, 2.30), m["bronze_dark"], uv_scale=0.3)
        # Brass desk lamp
        sub.add_cylinder((tx, ty, 2.38), (tx, ty, 2.55), radius=0.06, mat=m["brass"], segments=8)
        sub.add_box((tx - 0.12, ty - 0.12, 2.55), (tx + 0.12, ty + 0.12, 2.68), m["emit_soft"], uv_scale=0.2)
        # Desk drawer pulls
        sub.add_box((tx - 0.1, ty - 0.3, 2.15), (tx + 0.1, ty - 0.28, 2.17), m["brass"], uv_scale=0.1)

    # 2. Study carrel dividers (floor 2)
    for cx, cy in [(-5.0, -4.0), (0.0, -4.0), (5.0, -4.0), (-5.0, 3.0), (0.0, 3.0), (5.0, 3.0)]:
        sub.add_box((cx - 0.3, cy - 0.06, 5.5), (cx + 0.3, cy + 0.06, 7.3), m["oak_floor"], uv_scale=0.8, bevel=0.01)
        sub.add_box((cx - 0.3, cy - 0.06, 7.3), (cx + 0.3, cy + 0.06, 7.4), m["bronze_dark"], uv_scale=0.3)
        # Carrel lamp
        sub.add_cylinder((cx, cy + 0.06, 7.4), (cx, cy + 0.06, 7.55), radius=0.04, mat=m["brass"], segments=6)
        sub.add_box((cx - 0.08, cy - 0.02, 7.55), (cx + 0.08, cy + 0.14, 7.65), m["emit_soft"], uv_scale=0.2)

    # 3. Card catalog cabinets (floor 1, against the +X wall)
    for cy_c in (-6.0, -4.5, -3.0, -1.5, 0.0):
        for cz in range(3):
            z0 = 1.55 + cz * 0.85
            sub.add_box((10.1, cy_c - 0.4, z0), (10.5, cy_c + 0.4, z0 + 0.8), m["oak_floor"], uv_scale=0.8, bevel=0.01)
            # Drawer pulls
            sub.add_box((10.2, cy_c - 0.05, z0 + 0.3), (10.4, cy_c + 0.05, z0 + 0.32), m["brass"], uv_scale=0.1)

    # 4. Periodical display shelves (floor 1, against the -X wall)
    for sz in range(3):
        z0 = 1.6 + sz * 0.7
        sub.add_box((-10.5, -6.0, z0), (-10.1, 6.0, z0 + 0.05), m["oak_floor"], uv_scale=0.8, bevel=0.01)
        # Displayed periodicals (colored spines)
        for py in range(10):
            by = -5.5 + py * 1.1
            col = [m["book_navy"], m["book_maroon"], m["book_green"], m["book_mustard"], m["book_burgundy"]][py % 5]
            sub.add_box((-10.35, by, z0 + 0.06), (-10.2, by + 0.25, z0 + 0.35), col, uv_scale=0.3)

    # 5. Reading lounge seating (armchairs, floor 2)
    for ax, ay in [(-4.0, -2.0), (4.0, -2.0), (0.0, 2.0)]:
        # Seat
        sub.add_box((ax - 0.45, ay - 0.45, 5.45), (ax + 0.45, ay + 0.45, 5.75), m["oak_floor"], uv_scale=0.8, bevel=0.02)
        # Backrest
        sub.add_box((ax - 0.45, ay - 0.45, 5.75), (ax + 0.45, ay + 0.45, 6.2), m["oak_floor"], uv_scale=0.8, bevel=0.02)
        # Armrests
        for ax_arm in (-0.4, 0.4):
            sub.add_box((ax + ax_arm - 0.04, ay - 0.45, 5.45), (ax + ax_arm + 0.04, ay - 0.25, 5.9), m["bronze_dark"], uv_scale=0.2)
        # Legs
        for lx, ly in [(-0.3, -0.3), (0.3, -0.3), (-0.3, 0.3), (0.3, 0.3)]:
            sub.add_box((ax + lx - 0.03, ay + ly - 0.03, 5.0), (ax + lx + 0.03, ay + ly + 0.03, 5.45), m["bronze_dark"], uv_scale=0.1)

    # 6. Lectern (floor 1, central)
    lx, ly = 0.0, -4.0
    sub.add_box((lx - 0.4, ly - 0.3, 2.30), (lx + 0.4, ly + 0.3, 2.40), m["oak_floor"], uv_scale=0.8, bevel=0.01)
    sub.add_box((lx - 0.15, ly - 0.15, 2.40), (lx + 0.15, ly + 0.15, 2.90), m["bronze_dark"], uv_scale=0.3, bevel=0.01)
    # Book rest
    sub.add_box((lx - 0.2, ly - 0.2, 2.85), (lx + 0.2, ly + 0.2, 2.95), m["oak_floor"], uv_scale=0.5, bevel=0.01)
    # Legs
    for lx_leg, ly_leg in [(-0.3, -0.2), (0.3, -0.2), (-0.3, 0.2), (0.3, 0.2)]:
        sub.add_box((lx + lx_leg - 0.03, ly + ly_leg - 0.03, 1.55), (lx + lx_leg + 0.03, ly + ly_leg + 0.03, 2.30), m["bronze_dark"], uv_scale=0.2)

    return sub.build_object()


# ==============================================================================
# 33 — METRO PAVILION INTERIOR DETAILS  (NEW)
# ==============================================================================

def build_33_metro_pavilion_interior_details(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("33_Metro_Pavilion_Interior_Details")

    # 1. Ticket machines (stainless, 3 units on the +X wall)
    for ty in (7.0, 9.0, 11.0):
        sub.add_box((18.80, ty - 0.3, 2.0), (19.05, ty + 0.3, 4.5), m["stainless"], uv_scale=0.5, bevel=0.01)
        # Screen
        sub.add_box((18.85, ty - 0.2, 3.5), (19.00, ty + 0.2, 4.0), m["emit_soft"], uv_scale=0.3)
        # Coin slot / card reader
        sub.add_box((18.85, ty - 0.15, 2.3), (19.00, ty, 2.5), m["bronze_dark"], uv_scale=0.2)

    # 2. Fare gate barrier arms (stainless, decorative)
    for gy in (7.9, 8.8, 9.7):
        sub.add_cylinder((18.85, gy, 0.60), (18.85, gy, 1.8), radius=0.04, mat=m["stainless"], segments=8)
        sub.add_cylinder((18.85, gy, 1.8), (18.85, gy + 0.3, 1.8), radius=0.04, mat=m["stainless"], segments=8)

    # 3. Platform edge tactile paving (extended)
    sub.add_box((19.0, 7.6, 0.62), (19.0, 10.4, 0.68), m["tactile_iron"], uv_scale=0.5)
    sub.add_box((13.1, 5.1, 0.62), (13.1, 12.9, 0.68), m["tactile_iron"], uv_scale=0.5)

    # 4. Platform benches (stainless, along the +Y wall)
    for bx in (14.0, 16.0, 18.0):
        sub.add_box((bx - 0.8, 12.5, 0.65), (bx + 0.8, 12.9, 0.72), m["stainless"], uv_scale=0.5, bevel=0.01)
        for lx_leg in (-0.6, 0.6):
            sub.add_box((bx + lx_leg - 0.03, 12.5 - 0.1, 0.62), (bx + lx_leg + 0.03, 12.5, 0.65), m["bronze_dark"], uv_scale=0.1)

    # 5. Platform signage (backlit, on the walls)
    for sy, sz in [(5.2, 2.5), (12.8, 2.5), (5.2, 5.0), (12.8, 5.0)]:
        sub.add_oriented_box((18.5, sy, sz), (0.8, 0.05, 1.2), mat=m["sign_metro"], yaw=math.pi / 2, fit_uv_front=True)

    # 6. Ceiling light fixtures (linear, emitting)
    for ly in (6.5, 8.0, 9.5, 11.0):
        sub.add_box((13.5, ly - 0.04, 4.55), (18.5, ly + 0.04, 4.70), m["emit_metro"], uv_scale=0.5)
        # Fixture housing
        sub.add_box((13.5, ly - 0.06, 4.70), (18.5, ly + 0.06, 4.75), m["stainless"], uv_scale=0.3)

    # 7. Floor decoration (terrazzo with bronze divider lines)
    for dx in range(14, 19, 2):
        sub.add_box((dx - 0.03, 5.5, 4.51), (dx + 0.03, 12.5, 4.53), m["brass"], uv_scale=0.2)
    for dy in range(6, 13, 2):
        sub.add_box((13.5, dy - 0.03, 4.51), (18.5, dy + 0.03, 4.53), m["brass"], uv_scale=0.2)

    # 8. Metro interior wall paneling (lower section)
    sub.add_box((13.1, 5.1, 0.62), (18.9, 5.2, 4.0), m["plaster_warm"], uv_scale=1.0)
    sub.add_box((13.1, 12.8, 0.62), (18.9, 12.9, 4.0), m["plaster_warm"], uv_scale=1.0)

    return sub.build_object()


# ==============================================================================
# 34 — FACADE CARVED RELIEFS & ORNAMENTS  (NEW)
# ==============================================================================

def build_34_facade_carved_reliefs_and_ornaments(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("34_Facade_Carved_Reliefs_And_Ornaments")

    # 1. Keystones above each glass bay (limestone, carved)
    for x0, x1 in [(-8.3, -5.3), (5.3, 8.3)]:
        for face_y, face_name in [(-8.0, "front"), (8.0, "back")]:
            kx = (x0 + x1) / 2
            sub.add_box((kx - 0.2, face_y - 0.2 if face_name == "front" else face_y, 13.45),
                        (kx + 0.2, face_y + 0.2 if face_name == "front" else face_y + 0.2, 13.70),
                        m["limestone_plain"], uv_scale=0.5, bevel=0.02)
            # Carved detail (bronze inset)
            sub.add_box((kx - 0.08, face_y - 0.08 if face_name == "front" else face_y + 0.08, 13.50),
                        (kx + 0.08, face_y + 0.08 if face_name == "front" else face_y + 0.16, 13.65),
                        m["bronze_dark"], uv_scale=0.2)

    # 2. Stone medallions on the pier faces (circular carved reliefs)
    for px in (-8.3, 5.3):
        for face_y, fz in [(-8.35, 8.0), (8.35, 8.0)]:
            sub.add_cylinder((px, face_y, fz), (px, face_y, fz + 0.15), radius=0.25, mat=m["limestone_plain"], segments=16)
            sub.add_cylinder((px, face_y, fz + 0.15), (px, face_y, fz + 0.18), radius=0.18, mat=m["bronze_dark"], segments=16)
            sub.add_cylinder((px, face_y, fz + 0.18), (px, face_y, fz + 0.20), radius=0.1, mat=m["limestone_plain"], segments=12)

    # 3. Window pediments above the entrance and side bays (limestone triangular)
    # Entrance pediment
    add_pyramid(
        sub,
        [(-2.4, -8.12, 13.55), (2.4, -8.12, 13.55), (2.4, -7.92, 13.55), (-2.4, -7.92, 13.55)],
        (0.0, -8.02, 13.85),
        m["limestone_plain"],
    )

    # 4. Coat-of-arms medallion above the entrance (limestone with bronze)
    sub.add_cylinder((0.0, -8.02, 13.0), (0.0, -8.02, 13.35), radius=0.35, mat=m["limestone_plain"], segments=16)
    sub.add_cylinder((0.0, -8.02, 13.35), (0.0, -8.02, 13.42), radius=0.28, mat=m["bronze_dark"], segments=16)
    # Bronze emblem (cross/star pattern)
    for e_ang in range(4):
        a = e_ang * math.pi / 2
        ex = math.cos(a) * 0.12
        ey = math.sin(a) * 0.12
        sub.add_box((0.0 + ex - 0.02, -8.02 + ey - 0.02, 13.38), (0.0 + ex + 0.02, -8.02 + ey + 0.02, 13.41), m["brass"], uv_scale=0.1)
    sub.add_cylinder((0.0, -8.02, 13.41), (0.0, -8.02, 13.44), radius=0.05, mat=m["brass"], segments=8)

    # 5. Bronze window grilles on the upper bays (decorative geometric)
    for x0, x1 in [(-8.3, -5.3), (5.3, 8.3)]:
        for z_g in (8.0, 11.0):
            for gx in range(3):
                gxp = x0 + 0.5 + gx * 1.0
                sub.add_box((gxp - 0.02, -7.97, z_g), (gxp + 0.02, -7.95, z_g + 0.3), m["bronze_dark"], uv_scale=0.1)
            # Horizontal grille bar
            sub.add_box((x0 + 0.3, -7.97, z_g + 0.15), (x1 - 0.3, -7.95, z_g + 0.17), m["bronze_dark"], uv_scale=0.1)

    # 6. Decorative spandrel medallions between the piers on the back facade
    for x0, x1 in [(-8.3, -5.3), (-2.3, 2.3), (5.3, 8.3)]:
        mx = (x0 + x1) / 2
        sub.add_box((mx - 0.3, 7.95, 8.5), (mx + 0.3, 8.05, 10.0), m["limestone_plain"], uv_scale=0.5, bevel=0.01)
        sub.add_box((mx - 0.2, 7.96, 8.7), (mx + 0.2, 8.04, 9.8), m["bronze_dark"], uv_scale=0.2)

    # 7. Bronze louver vents above the entrance doors
    sub.add_box((-1.2, -8.05, 5.50), (1.2, -7.95, 5.65), m["bronze_dark"], uv_scale=0.3)
    for v_ang in range(8):
        a = v_ang * math.pi / 8 - math.pi / 8
        sub.add_box((math.cos(a) * 1.0 - 0.03, -8.0 - math.sin(a) * 0.03, 5.52), (math.cos(a) * 1.0 + 0.03, -8.0 + math.sin(a) * 0.03, 5.63), m["bronze_dark"], uv_scale=0.1)

    return sub.build_object()


# ==============================================================================
# 35 — ROOFTOP WATER SYSTEMS & PIPING  (NEW)
# ==============================================================================

def build_35_rooftop_water_systems_and_piping(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("35_Rooftop_Water_Systems_And_Piping")

    # 1. Rooftop water storage tank (steel, with copper roof)
    sub.add_cylinder((-7.0, 5.0, 13.72), (-7.0, 5.0, 16.50), radius=0.9, mat=m["steel_struct"], segments=16)
    sub.add_cylinder((-7.0, 5.0, 16.50), (-7.0, 5.0, 16.65), radius=0.95, mat=m["copper"], segments=16)
    # Tank access hatch
    sub.add_cylinder((-7.0, 5.0, 16.50), (-7.0, 5.0, 16.75), radius=0.25, mat=m["bronze_dark"], segments=10)
    # Tank inlet/outlet pipes
    sub.add_cylinder((-7.0, 5.9, 16.65), (-7.0, 5.9, 17.20), radius=0.05, mat=m["steel_struct"], segments=6)
    sub.add_cylinder((-7.0, 4.1, 13.72), (-7.0, 4.1, 13.40), radius=0.05, mat=m["steel_struct"], segments=6)

    # 2. Rooftop pump equipment (box with louvered faces)
    sub.add_box((-8.5, 3.0, 13.72), (-5.5, 6.5, 14.60), m["louver_mech"], uv_scale=1.0, bevel=0.01)
    for li in range(6):
        lx = -8.4 + li * 0.5
        sub.add_box((lx - 0.02, 3.0, 13.78), (lx + 0.02, 3.05, 14.55), m["steel_struct"], uv_scale=0.2)
        lx2 = -5.6 + li * 0.5
        sub.add_box((lx2 - 0.02, 6.45, 13.78), (lx2 + 0.02, 6.50, 14.55), m["steel_struct"], uv_scale=0.2)
    sub.add_box((-8.55, 3.0, 14.60), (-5.45, 6.5, 14.75), m["copper"], uv_scale=1.0)

    # 3. Piping runs across the roof (steel pipes with elbow joints)
    pipe_pts_1 = [(-5.5, 5.0, 14.60), (-3.0, 5.0, 14.60), (0.0, 5.0, 14.60), (3.0, 5.0, 14.60)]
    sub.add_pipe_run(pipe_pts_1, radius=0.05, mat=m["steel_struct"], segments=6)
    pipe_pts_2 = [(-5.5, 5.0, 13.78), (-3.0, 5.0, 13.78), (0.0, 5.0, 13.78), (3.0, 5.0, 13.78)]
    sub.add_pipe_run(pipe_pts_2, radius=0.05, mat=m["steel_struct"], segments=6)

    # 4. Pipe supports (steel brackets at intervals)
    for px_sup in (-3.0, 0.0, 3.0):
        sub.add_box((px_sup - 0.04, 5.0 - 0.1, 13.78), (px_sup + 0.04, 5.0, 13.95), m["steel_struct"], uv_scale=0.2)
        sub.add_box((px_sup - 0.04, 5.0 - 0.1, 14.60), (px_sup + 0.04, 5.0, 14.75), m["steel_struct"], uv_scale=0.2)

    # 5. Rooftop access ladder (steel, at the south side)
    for k in range(6):
        lz = 13.72 + k * 0.4
        sub.add_box((9.8 - 0.04, -7.0 - 0.04, lz), (9.8 + 0.04, -7.0 + 0.04, lz + 0.3), m["steel_struct"], uv_scale=0.2)
        sub.add_box((9.8 - 0.04, -7.8 - 0.04, lz), (9.8 + 0.04, -7.8 + 0.04, lz + 0.3), m["steel_struct"], uv_scale=0.2)

    # 6. Pipe valve fittings (bronze, at pipe joints)
    for px_val in (-3.0, 0.0, 3.0):
        sub.add_cylinder((px_val, 5.0, 14.60), (px_val, 5.0, 14.72), radius=0.08, mat=m["bronze_dark"], segments=8)
        sub.add_cylinder((px_val, 5.0, 13.78), (px_val, 5.0, 13.90), radius=0.08, mat=m["bronze_dark"], segments=8)

    # 7. Condensate drain pipes from the RTU units
    sub.add_cylinder((4.8, 5.0, 17.4), (4.8, 5.0, 18.0), radius=0.03, mat=m["steel_struct"], segments=6)
    sub.add_cylinder((6.4, 5.0, 17.4), (6.4, 5.0, 18.0), radius=0.03, mat=m["steel_struct"], segments=6)

    # 8. Expansion tank (small, on the roof)
    sub.add_cylinder((8.0, -5.0, 13.72), (8.0, -5.0, 14.50), radius=0.35, mat=m["steel_struct"], segments=10)
    sub.add_cylinder((8.0, -5.0, 14.50), (8.0, -5.0, 14.58), radius=0.38, mat=m["copper"], segments=10)

    return sub.build_object()


# ==============================================================================
# 36 — SITE INFRASTRUCTURE & UTILITIES  (NEW)
# ==============================================================================

def build_36_site_infrastructure_and_utilities(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("36_Site_Infrastructure_And_Utilities")

    # 1. Storm drain inlets along the roadway edge (bronze grates)
    for sx in range(-16, 25, 4):
        sub.add_box((sx - 0.3, -17.8, -0.02), (sx + 0.3, -17.4, 0.02), m["bronze_dark"], uv_scale=0.3)
        # Grate bars
        for gx in range(3):
            gxp = sx - 0.2 + gx * 0.2
            sub.add_box((gxp - 0.02, -17.75, -0.02), (gxp + 0.02, -17.45, 0.02), m["steel_struct"], uv_scale=0.1)

    # 2. Utility cabinets (electrical, on the perimeter wall)
    for ux in (-15.0, 5.0, 15.0):
        sub.add_box((ux - 0.3, -16.5, 0.62), (ux + 0.3, -15.9, 1.8), m["steel_struct"], uv_scale=0.5, bevel=0.01)
        sub.add_box((ux - 0.25, -16.45, 1.75), (ux + 0.25, -15.95, 1.85), m["bronze_dark"], uv_scale=0.3)
        # Vents on the cabinet
        for v_ang in range(4):
            a = v_ang * math.pi / 4
            sub.add_box((ux + math.cos(a) * 0.25 - 0.03, -16.2 + math.sin(a) * 0.25 - 0.03, 1.0),
                        (ux + math.cos(a) * 0.25 + 0.03, -16.2 + math.sin(a) * 0.25 + 0.03, 1.6),
                        m["steel_struct"], uv_scale=0.1)

    # 3. Electrical handhole covers (bronze, at the site boundary)
    for hx in range(-14, 22, 6):
        sub.add_cylinder((hx, -17.5, 0.02), (hx, -17.5, 0.06), radius=0.15, mat=m["bronze_dark"], segments=12)
        sub.add_cylinder((hx, -17.5, 0.06), (hx, -17.5, 0.08), radius=0.12, mat=m["steel_struct"], segments=12)

    # 4. Site irrigation controller (bronze box on the perimeter wall)
    sub.add_box((-16.5, 8.0, 0.62), (-16.0, 8.6, 1.2), m["bronze_dark"], uv_scale=0.3, bevel=0.01)
    sub.add_box((-16.4, 8.1, 0.9), (-16.1, 8.5, 1.1), m["steel_struct"], uv_scale=0.2)

    # 5. Service gate (steel, at the rear)
    sub.add_box((-17.8, 15.2, 0.68), (-17.2, 16.0, 2.5), m["steel_struct"], uv_scale=0.8, bevel=0.01)
    # Gate bars
    for gx_bar in range(4):
        gbx = -17.7 + gx_bar * 0.15
        sub.add_box((gbx - 0.02, 15.25, 0.70), (gbx + 0.02, 15.95, 2.48), m["steel_struct"], uv_scale=0.1)
    # Gate latch
    sub.add_cylinder((-17.5, 15.6, 2.48), (-17.5, 15.6, 2.60), radius=0.04, mat=m["bronze_dark"], segments=8)

    # 6. Street sweeper station (bronze cabinet with brushes indicator)
    sub.add_box((24.5, -15.5, 0.62), (25.5, -14.8, 2.0), m["bronze_dark"], uv_scale=0.5, bevel=0.01)
    sub.add_box((24.55, -15.45, 1.95), (25.45, -14.85, 2.05), m["bronze_dark"], uv_scale=0.3)
    # Indicator light
    sub.add_cylinder((25.0, -15.15, 2.05), (25.0, -15.15, 2.15), radius=0.05, mat=m["emit_led_strip"], segments=8)

    # 7. Utility pipe markers (steel posts with bronze caps at the site boundary)
    for umx in range(-16, 26, 8):
        sub.add_box((umx - 0.06, -17.0, 0.02), (umx + 0.06, -16.8, 1.5), m["steel_struct"], uv_scale=0.3)
        sub.add_cylinder((umx, -16.9, 1.5), (umx, -16.9, 1.65), radius=0.08, mat=m["bronze_dark"], segments=8)

    # 8. Water meter vault (steel, at the front)
    sub.add_box((22.0, -15.5, 0.02), (23.0, -14.8, 0.12), m["steel_struct"], uv_scale=0.5, bevel=0.01)
    sub.add_box((22.1, -15.4, 0.12), (22.9, -14.9, 0.20), m["steel_struct"], uv_scale=0.5, bevel=0.01)
    sub.add_cylinder((22.5, -15.15, 0.20), (22.5, -15.15, 0.28), radius=0.12, mat=m["bronze_dark"], segments=10)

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
        build_13_entrance_portico_and_colonnade(m),
        build_14_plaza_fountain_and_water_feature(m),
        build_15_public_art_and_sculpture(m),
        build_16_rooftop_pv_and_green_roof(m),
        build_17_building_envelope_moldings(m),
        build_18_site_perimeter_and_streetscape(m),
        build_19_interior_circulation_and_stairways(m),
        build_20_window_reveals_and_glazing_details(m),
        build_21_sculptural_ornament_and_cresting(m),
        build_22_roof_structure_and_framing(m),
        build_23_plaza_paving_inlays_and_details(m),
        build_24_landscaping_and_rain_gardens(m),
        build_25_entrance_canopy_and_door_hardware(m),
        build_26_interior_decorative_finishes_and_lighting(m),
        build_27_rooftop_mechanical_screening(m),
        build_28_site_lighting_and_wayfinding(m),
        build_29_entry_plaza_furnishings(m),
        build_30_structural_foundations_and_basement(m),
        build_31_clock_tower_interior_and_bell_mechanism(m),
        build_32_interior_reading_room_furniture_and_fixtures(m),
        build_33_metro_pavilion_interior_details(m),
        build_34_facade_carved_reliefs_and_ornaments(m),
        build_35_rooftop_water_systems_and_piping(m),
        build_36_site_infrastructure_and_utilities(m),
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
