#!/usr/bin/env python3
"""Building 03 — The Linden Courtyard Flats (310 Linden Row).

Contemporary 6-Story + Penthouse Setback Multi-Family U-Courtyard Residential Building
with Ground-Floor Cafe, Landscaped Courtyard & Commuter Bike Shelter, Underground Parking
Garage Ramp Portal, Grooved Terracotta & Oiled Cedar Rainscreen, Staggered Cantilevered
Balconies with Perforated Bronze Sun-Louvers, Intensive Sedum Green Roof & Communal Pergola,
and All-Electric VRF Heat-Pump + Solar PV Plant.

Coordinate & Export Standard:
- Primary Street & Open Garden Courtyard: -Y (Azimuth = 0 deg)
- Cross Street & Underground Garage Access: +X (Azimuth = +90 deg)
- Rear Service & Refuse/Meter Lane: +Y (Azimuth = 180 deg)
- Neighborhood Cafe Corner Side: -X (Azimuth = -90 deg)
- Vertical Axis: +Z Up, Street Roadway Datum at Z = 0.000 m
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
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


def build_materials(tex_dir: Path) -> tuple[ArchMaterialLibrary, dict[str, bpy.types.Material]]:
    lib = ArchMaterialLibrary(tex_dir)
    m: dict[str, bpy.types.Material] = {}

    # Bespoke PBR textured architectural materials
    m["terracotta"] = lib.textured_pbr(
        "Mat_Terracotta_Rainscreen",
        "terracotta_rainscreen_albedo.png",
        "terracotta_rainscreen_normal.png",
        "terracotta_rainscreen_rough.png",
        normal_strength=1.15,
    )
    m["board_concrete"] = lib.textured_pbr(
        "Mat_BoardFormed_Concrete",
        "board_concrete_albedo.png",
        "board_concrete_normal.png",
        "board_concrete_rough.png",
        normal_strength=1.10,
    )
    m["cedar"] = lib.textured_pbr(
        "Mat_Western_Red_Cedar",
        "cedar_planks_albedo.png",
        "cedar_planks_normal.png",
        "cedar_planks_rough.png",
        normal_strength=0.95,
    )
    m["sedum"] = lib.textured_pbr(
        "Mat_GreenRoof_Sedum",
        "greenroof_sedum_albedo.png",
        "greenroof_sedum_normal.png",
        "greenroof_sedum_rough.png",
        normal_strength=1.25,
    )
    m["granite"] = lib.textured_pbr(
        "Mat_Flamed_Dark_Granite",
        "granite_plinth_albedo.png",
        "granite_plinth_normal.png",
        "granite_plinth_roughness.png",
        normal_strength=0.95,
    )
    m["sidewalk"] = lib.textured_pbr(
        "Mat_Concrete_Sidewalk",
        "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png",
        "concrete_sidewalk_roughness.png",
        normal_strength=0.80,
    )
    m["courtyard_slate"] = lib.textured_pbr(
        "Mat_Courtyard_Slate_Pavers",
        "paver_plaza_slate_albedo.png",
        "paver_plaza_slate_normal.png",
        "paver_plaza_slate_rough.png",
        normal_strength=0.90,
        tint=(1.06, 1.04, 1.00, 1.0),
    )
    m["tpo_roof"] = lib.textured_pbr(
        "Mat_TPO_Roof_Membrane",
        "tpo_coolroof_albedo.png",
        "tpo_coolroof_normal.png",
        "tpo_coolroof_rough.png",
        normal_strength=0.85,
    )
    m["louver_mech"] = lib.textured_pbr(
        "Mat_Acoustic_Louver",
        "louver_mech_albedo.png",
        "louver_mech_normal.png",
        "louver_mech_rough.png",
        metallic=0.72,
        normal_strength=1.25,
    )
    m["solar_pv"] = lib.textured_pbr(
        "Mat_Monocrystalline_Solar_PV", "solar_pv_albedo.png", roughness_val=0.14, metallic=0.18
    )

    # Signage plates
    m["sign_flats"] = lib.textured_pbr(
        "Mat_Sign_Linden_Flats", "sign_linden_flats.png", roughness_val=0.26, metallic=0.22, emission_strength=0.45
    )
    m["sign_cafe"] = lib.textured_pbr(
        "Mat_Sign_Linden_Cafe", "sign_linden_cafe.png", roughness_val=0.26, metallic=0.20, emission_strength=0.45
    )
    m["sign_clearance"] = lib.textured_pbr(
        "Mat_Sign_Garage_Clearance", "sign_garage_clearance.png", roughness_val=0.35, emission_strength=0.06
    )
    m["sign_fdc"] = lib.textured_pbr(
        "Mat_Sign_FDC_AutoSpkr", "sign_fdc_plate.png", roughness_val=0.35
    )

    # Calibrated architectural metals, coatings, glass & emitters
    m["asphalt"] = lib.solid_pbr("Mat_Street_Asphalt", (0.12, 0.125, 0.132), roughness=0.88, bump_noise_scale=70.0, bump_strength=0.07)
    m["fiber_charcoal"] = lib.solid_pbr(
        "Mat_Charcoal_FiberCement", (0.10, 0.108, 0.120), roughness=0.66, metallic=0.06, bump_noise_scale=45.0, bump_strength=0.04
    )
    m["bronze_dark"] = lib.solid_pbr(
        "Mat_Anodized_Dark_Bronze", (0.11, 0.092, 0.078), roughness=0.30, metallic=0.86
    )
    m["bronze_perf"] = lib.solid_pbr(
        "Mat_Perforated_Warm_Bronze", (0.42, 0.28, 0.16), roughness=0.34, metallic=0.84, bump_noise_scale=85.0, bump_strength=0.08
    )
    m["corten"] = lib.solid_pbr(
        "Mat_Weathered_Corten_Steel", (0.36, 0.15, 0.075), roughness=0.68, metallic=0.45, bump_noise_scale=40.0, bump_strength=0.06
    )
    m["steel_galv"] = lib.solid_pbr(
        "Mat_Galvanized_Steel", (0.52, 0.55, 0.58), roughness=0.38, metallic=0.88
    )
    m["stainless"] = lib.solid_pbr(
        "Mat_Brushed_Stainless", (0.74, 0.76, 0.79), roughness=0.22, metallic=0.95
    )
    m["brass"] = lib.solid_pbr(
        "Mat_Polished_Brass", (0.80, 0.60, 0.24), roughness=0.22, metallic=0.94
    )
    m["copper"] = lib.solid_pbr(
        "Mat_Copper_Arrestor", (0.76, 0.40, 0.24), roughness=0.28, metallic=0.92
    )
    m["hvac_cabinet"] = lib.solid_pbr(
        "Mat_VRF_PowderCoat_Gray", (0.60, 0.62, 0.65), roughness=0.42, metallic=0.32
    )
    m["epdm_black"] = lib.solid_pbr(
        "Mat_EPDM_Rubber_Pad", (0.10, 0.105, 0.112), roughness=0.86
    )
    m["safety_yellow"] = lib.solid_pbr(
        "Mat_Safety_Yellow", (0.84, 0.62, 0.06), roughness=0.38, metallic=0.15
    )
    m["tactile_iron"] = lib.solid_pbr(
        "Mat_ADA_Tactile_Plate", (0.58, 0.20, 0.12), roughness=0.58, metallic=0.35
    )
    m["fire_red"] = lib.solid_pbr(
        "Mat_Fire_Safety_Red", (0.68, 0.08, 0.08), roughness=0.34, metallic=0.25
    )

    # Interiors, shades, foliage & bike finishes
    m["plaster_warm"] = lib.solid_pbr(
        "Mat_Interior_Warm_Plaster", (0.78, 0.75, 0.70), roughness=0.80, emission_color=(0.95, 0.90, 0.82), emission_strength=0.14
    )
    m["oak_floor"] = lib.solid_pbr("Mat_Interior_White_Oak", (0.46, 0.32, 0.19), roughness=0.46)
    m["shade_linen"] = lib.solid_pbr("Mat_Roller_Shade_Linen", (0.76, 0.72, 0.65), roughness=0.78)
    m["soil_mulch"] = lib.solid_pbr("Mat_Planter_Soil_Bark", (0.14, 0.10, 0.07), roughness=0.94)
    m["foliage_linden"] = lib.solid_pbr("Mat_Linden_Tree_Canopy", (0.16, 0.34, 0.14), roughness=0.72, bump_noise_scale=48.0, bump_strength=0.08)
    m["foliage_shrub"] = lib.solid_pbr("Mat_Ornamental_Grass_Shrub", (0.22, 0.40, 0.17), roughness=0.72, bump_noise_scale=54.0, bump_strength=0.08)
    m["bark_tree"] = lib.solid_pbr("Mat_Tree_Bark", (0.24, 0.18, 0.14), roughness=0.88)
    m["cushion_sage"] = lib.solid_pbr("Mat_Outdoor_Lounge_Fabric", (0.36, 0.42, 0.37), roughness=0.82)
    m["bike_teal"] = lib.solid_pbr("Mat_Bike_Frame_Teal", (0.10, 0.38, 0.40), roughness=0.26, metallic=0.70)
    m["bike_terracotta"] = lib.solid_pbr("Mat_Bike_Frame_Rust", (0.62, 0.22, 0.13), roughness=0.26, metallic=0.70)

    # Architectural glazing (noise-free Cycles + crisp glTF alpha reflections)
    m["glass_res"] = lib.make_arch_glass(
        "Mat_Residential_LowE_Glass", tint=(0.62, 0.76, 0.82), roughness=0.022, alpha=0.18
    )
    m["glass_lobby"] = lib.make_arch_glass(
        "Mat_Clear_Storefront_Glass", tint=(0.76, 0.86, 0.90), roughness=0.016, alpha=0.12
    )
    m["glass_balustrade"] = lib.make_arch_glass(
        "Mat_Laminated_Balustrade_Glass", tint=(0.68, 0.83, 0.80), roughness=0.028, alpha=0.28
    )

    # Warm & signal emitters
    m["emit_apt_warm"] = lib.solid_pbr(
        "Mat_Emit_Apartment_Warm", (1.0, 0.90, 0.72), roughness=0.40, emission_color=(1.0, 0.84, 0.60), emission_strength=1.45
    )
    m["emit_apt_soft"] = lib.solid_pbr(
        "Mat_Emit_Apartment_Soft", (0.94, 0.88, 0.78), roughness=0.50, emission_color=(1.0, 0.82, 0.58), emission_strength=0.55
    )
    m["emit_lobby"] = lib.solid_pbr(
        "Mat_Emit_Lobby_Warm", (1.0, 0.92, 0.76), roughness=0.35, emission_color=(1.0, 0.86, 0.64), emission_strength=1.85
    )
    m["emit_led_strip"] = lib.solid_pbr(
        "Mat_Emit_Architectural_LED", (1.0, 0.92, 0.76), roughness=0.20, emission_color=(1.0, 0.84, 0.58), emission_strength=5.2
    )
    m["emit_signal_green"] = lib.solid_pbr(
        "Mat_Emit_Garage_Green", (0.20, 1.0, 0.38), roughness=0.18, emission_color=(0.15, 0.98, 0.34), emission_strength=6.5
    )
    m["emit_signal_red"] = lib.solid_pbr(
        "Mat_Emit_Garage_Red", (1.0, 0.16, 0.12), roughness=0.18, emission_color=(1.0, 0.10, 0.08), emission_strength=6.5
    )

    return lib, m


# ==============================================================================
# HELPER GEOMETRY ROUTINES
# ==============================================================================

def add_tree(
    sub: SubsystemMesh,
    cx: float,
    cy: float,
    z_base: float,
    height: float,
    crown_r: float,
    m: dict[str, bpy.types.Material],
) -> None:
    """Multi-cluster organic urban Linden tree with trunk, branches & layered foliage."""
    trunk_top = z_base + height * 0.54
    sub.add_cylinder((cx, cy, z_base), (cx, cy, trunk_top), radius=0.11, mat=m["bark_tree"], segments=10)
    # 3 primary forked branches
    for ang in (0.4, 2.5, 4.6):
        bx = cx + math.cos(ang) * crown_r * 0.36
        by = cy + math.sin(ang) * crown_r * 0.36
        sub.add_cylinder(
            (cx, cy, z_base + height * 0.36),
            (bx, by, z_base + height * 0.68),
            radius=0.055,
            mat=m["bark_tree"],
            segments=8,
        )
    # Layered organic faceted canopy spheres/ellipsoids via beveled oriented boxes + cylinders
    clusters = [
        (0.0, 0.0, height * 0.74, crown_r * 1.02, crown_r * 0.96, crown_r * 0.78, 0.2),
        (-crown_r * 0.38, -crown_r * 0.22, height * 0.64, crown_r * 0.72, crown_r * 0.68, crown_r * 0.58, 0.7),
        (crown_r * 0.36, crown_r * 0.26, height * 0.66, crown_r * 0.74, crown_r * 0.70, crown_r * 0.60, 1.1),
        (0.06, -crown_r * 0.34, height * 0.84, crown_r * 0.66, crown_r * 0.64, crown_r * 0.54, 0.5),
    ]
    for dx, dy, dz, sx, sy, sz, yaw in clusters:
        sub.add_oriented_box(
            (cx + dx, cy + dy, z_base + dz),
            (sx * 1.45, sy * 1.45, sz * 1.45),
            mat=m["foliage_linden"],
            yaw=yaw,
            bevel=min(sx, sy, sz) * 0.44,
        )


def add_commuter_bike(
    sub: SubsystemMesh,
    cx: float,
    cy: float,
    z_ground: float,
    yaw: float,
    frame_mat: bpy.types.Material,
    m: dict[str, bpy.types.Material],
) -> None:
    """Detailed 1:1 scale commuter bicycle parked beside an inverted-U rack."""
    c_yaw, s_yaw = math.cos(yaw), math.sin(yaw)

    def pt(lx: float, ly: float, lz: float) -> Vector:
        return Vector((cx + lx * c_yaw - ly * s_yaw, cy + lx * s_yaw + ly * c_yaw, z_ground + lz))

    r_w = 0.33
    # Front and rear tires (short wide horizontal cylinders + stainless hubs)
    for wy in (-0.54, 0.54):
        sub.add_cylinder(pt(-0.025, wy, r_w), pt(0.025, wy, r_w), radius=r_w, mat=m["epdm_black"], segments=14)
        sub.add_cylinder(pt(-0.032, wy, r_w), pt(0.032, wy, r_w), radius=r_w * 0.78, mat=m["stainless"], segments=12)

    # Diamond frame tubes
    bb = pt(0.0, -0.06, 0.29)
    seat_top = pt(0.0, -0.18, 0.74)
    head_top = pt(0.0, 0.38, 0.78)
    head_bot = pt(0.0, 0.41, 0.62)
    rear_hub = pt(0.0, -0.54, r_w)
    front_hub = pt(0.0, 0.54, r_w)

    for a, b in [
        (bb, seat_top),
        (seat_top, head_top),
        (bb, head_bot),
        (head_bot, head_top),
        (bb, rear_hub),
        (seat_top, rear_hub),
        (head_bot, front_hub),
    ]:
        sub.add_cylinder(a, b, radius=0.016, mat=frame_mat, segments=8)

    # Handlebars & saddle
    sub.add_cylinder(head_top, pt(0.0, 0.36, 0.92), radius=0.014, mat=m["stainless"], segments=8)
    sub.add_cylinder(pt(-0.24, 0.35, 0.92), pt(0.24, 0.35, 0.92), radius=0.013, mat=m["epdm_black"], segments=8)
    sub.add_oriented_box(pt(0.0, -0.20, 0.82), (0.13, 0.25, 0.045), mat=m["epdm_black"], yaw=yaw, bevel=0.015)


# ==============================================================================
# 12 ARCHITECTURAL & MEP SUBSYSTEM BUILDERS
# ==============================================================================

def build_01_streetscape_courtyard_and_bikes(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("01_Streetscape_Courtyard_And_Bikes")

    # 1. Outer Asphalt Street Margin (26.0m x 22.0m, Z = 0.000..0.030m)
    sub.add_box((-13.00, -11.00, 0.000), (13.00, 11.00, 0.030), m["asphalt"], uv_scale=3.0)

    # 2. Raised Concrete Sidewalks around perimeter ([-11.80, +11.80] x [-9.80, +9.80], Z = 0.00..0.16m)
    # Leave driveway depression on +X (y in [2.40, 6.80]) for the garage approach apron!
    sub.add_box((-11.80, -9.80, 0.000), (10.30, 9.80, 0.160), m["sidewalk"], uv_scale=2.4)
    sub.add_box((10.30, -9.80, 0.000), (11.80, 2.35, 0.160), m["sidewalk"], uv_scale=2.4)
    sub.add_box((10.30, 6.85, 0.000), (11.80, 9.80, 0.160), m["sidewalk"], uv_scale=2.4)

    # Segmented granite perimeter street curbs (beveled)
    curb_segs = [
        ((-11.85, -9.85, 0.00), (11.85, -9.67, 0.17)),
        ((-11.85, 9.67, 0.00), (11.85, 9.85, 0.17)),
        ((-11.85, -9.67, 0.00), (-11.67, 9.67, 0.17)),
        ((11.67, -9.67, 0.00), (11.85, 2.35, 0.17)),
        ((11.67, 6.85, 0.00), (11.85, 9.67, 0.17)),
    ]
    for p0, p1 in curb_segs:
        sub.add_box(p0, p1, m["granite"], bevel=0.02, uv_scale=1.6)

    # ADA Corner Tactile Warning Blister Plate (+X / -Y street corner)
    sub.add_box((10.45, -9.64, 0.155), (11.62, -8.70, 0.172), m["tactile_iron"], bevel=0.005)

    # 3. South Landscaped Garden Courtyard Paving (x in [-4.20, +4.20], y in [-8.40, +1.20])
    sub.add_box((-4.20, -8.40, 0.155), (4.20, 1.20, 0.178), m["courtyard_slate"], uv_scale=2.6)

    # Two Board-Formed Concrete Raised Courtyard Planter Beds with Cedar Bench Ledges & Linden Trees
    for side_s, px0, px1 in [(-1.0, -3.55, -1.35), (1.0, 1.35, 3.55)]:
        sub.add_box((px0, -6.20, 0.175), (px1, -2.50, 0.68), m["board_concrete"], bevel=0.015, uv_scale=2.0)
        # Soil & bark mulch inset
        sub.add_box((px0 + 0.16, -6.04, 0.58), (px1 - 0.16, -2.66, 0.65), m["soil_mulch"], uv_scale=1.2)
        # Cantilevered warm cedar communal bench along inner walkway side
        bx0 = px1 - 0.06 if side_s < 0 else px0 - 0.42
        bx1 = px1 + 0.42 if side_s < 0 else px0 + 0.06
        sub.add_box((bx0, -5.65, 0.44), (bx1, -3.05, 0.50), m["cedar"], bevel=0.01, uv_scale=1.4)
        for by in (-5.35, -4.35, -3.35):
            sub.add_box(
                ((bx0 + bx1) * 0.5 - 0.14, by - 0.04, 0.178),
                ((bx0 + bx1) * 0.5 + 0.14, by + 0.04, 0.44),
                m["bronze_dark"],
            )
        # Courtyard Linden tree + low ornamental shrubs
        tcx = 0.5 * (px0 + px1)
        add_tree(sub, tcx, -4.35, 0.64, height=5.1, crown_r=1.35, m=m)
        for sy in (-5.55, -3.15):
            sub.add_oriented_box(
                (tcx, sy, 0.84), (0.85, 0.78, 0.48), mat=m["foliage_shrub"], yaw=0.35, bevel=0.16
            )

    # 4. Covered Glass & Steel Commuter Bicycle Shelter (East sidewalk/courtyard edge: x in [4.65, 9.55], y in [-9.35, -8.05])
    # 6 dark-bronze steel posts + sloped laminated glass canopy + cedar fascia
    for bx in (4.80, 7.10, 9.40):
        for by, z_top in [(-9.25, 2.38), (-8.15, 2.54)]:
            sub.add_box((bx - 0.045, by - 0.045, 0.16), (bx + 0.045, by + 0.045, z_top), m["bronze_dark"])
        # Cross rafters
        sub.add_cylinder((bx, -9.32, 2.38), (bx, -8.08, 2.55), radius=0.032, mat=m["bronze_dark"], segments=8)
    sub.add_oriented_box((7.10, -8.70, 2.49), (4.90, 1.38, 0.035), mat=m["glass_balustrade"], bevel=0.006)
    sub.add_box((4.62, -9.38, 2.34), (9.58, -9.30, 2.46), m["cedar"], uv_scale=1.5)

    # 5 Inverted-U Stainless Bike Racks + 4 Detailed Parked Commuter Bikes
    rack_xs = [5.25, 6.15, 7.05, 7.95, 8.85]
    for i, rx in enumerate(rack_xs):
        sub.add_pipe_run(
            [(rx, -9.05, 0.16), (rx, -9.05, 0.84), (rx, -8.35, 0.84), (rx, -8.35, 0.16)],
            radius=0.024,
            mat=m["stainless"],
            segments=10,
        )
        if i in (0, 1, 3, 4):
            f_mat = m["bike_teal"] if (i % 2 == 0) else m["bike_terracotta"]
            add_commuter_bike(sub, rx + 0.18, -8.70, 0.16, yaw=0.04 if i % 2 == 0 else -0.05, frame_mat=f_mat, m=m)

    # 5. Courtyard Address Monument Totem + Cafe Sidewalk Bistro Tables + Streetlamps
    # Address monument at West Courtyard threshold (x = -3.85, y = -8.75)
    sub.add_box((-4.15, -9.05, 0.16), (-2.35, -8.65, 0.42), m["granite"], bevel=0.015)
    sub.add_box((-4.05, -8.94, 0.42), (-2.45, -8.76, 1.48), m["corten"], bevel=0.012)
    sub.add_oriented_box(
        (-3.25, -8.96, 1.02), (1.46, 0.03, 0.38), mat=m["sign_flats"], fit_uv_front=True
    )
    sub.add_box((-4.00, -8.98, 0.44), (-2.50, -8.94, 0.48), m["emit_led_strip"])

    # 3 Cafe outdoor bistro tables + chairs along West Wing South sidewalk (x in [-9.4, -5.4], y = -8.65)
    for tx in (-9.0, -7.3, -5.6):
        sub.add_cylinder((tx, -8.65, 0.16), (tx, -8.65, 0.74), radius=0.035, mat=m["bronze_dark"], segments=10)
        sub.add_cylinder((tx, -8.65, 0.16), (tx, -8.65, 0.185), radius=0.24, mat=m["bronze_dark"], segments=12)
        sub.add_cylinder((tx, -8.65, 0.74), (tx, -8.65, 0.77), radius=0.38, mat=m["cedar"], segments=16)
        for cx_off in (-0.52, 0.52):
            sub.add_box((tx + cx_off - 0.19, -8.84, 0.44), (tx + cx_off + 0.19, -8.46, 0.48), m["cedar"], bevel=0.008)
            sub.add_box((tx + cx_off - 0.17, -8.82, 0.16), (tx + cx_off + 0.17, -8.48, 0.44), m["bronze_dark"])

    # Architectural LED courtyard bollards & street light columns (arms oriented cleanly)
    for lx, ly, arm_dx, arm_dy in [
        (-10.85, -9.20, 0.0, -0.52),
        (10.85, -9.20, 0.0, -0.52),
        (-10.85, 8.80, -0.52, 0.0),
    ]:
        sub.add_box((lx - 0.08, ly - 0.08, 0.16), (lx + 0.08, ly + 0.08, 4.35), m["bronze_dark"], bevel=0.01)
        ax0, ax1 = min(lx - 0.08, lx + arm_dx), max(lx + 0.08, lx + arm_dx)
        ay0, ay1 = min(ly - 0.08, ly + arm_dy), max(ly + 0.08, ly + arm_dy)
        sub.add_box((ax0, ay0, 4.23), (ax1, ay1, 4.35), m["bronze_dark"], bevel=0.01)
        sub.add_box((ax0 + 0.03, ay0 + 0.03, 4.19), (ax1 - 0.03, ay1 - 0.03, 4.23), m["emit_led_strip"])

    for bx, by in [(-0.85, -7.40), (0.85, -7.40), (-0.85, -1.60), (0.85, -1.60)]:
        sub.add_cylinder((bx, by, 0.178), (bx, by, 0.88), radius=0.065, mat=m["bronze_dark"], segments=12)
        sub.add_cylinder((bx, by, 0.88), (bx, by, 0.96), radius=0.062, mat=m["emit_led_strip"], segments=12)
        sub.add_cylinder((bx, by, 0.96), (bx, by, 1.00), radius=0.070, mat=m["bronze_dark"], segments=12)

    return sub.build_object()


def build_02_boardformed_concrete_podium(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("02_BoardFormed_Concrete_Podium")

    z0, z_splash, z_top = 0.16, 0.58, 4.20
    w_thk = 0.34

    # 1. Non-overlapping Corner Piers around all 8 U-footprint vertices (0.40m x 0.40m)
    outer_piers = [
        (-10.20, -7.60, -9.80, -7.20),  # SW_outer
        (-4.60, -7.60, -4.20, -7.20),   # SW_inner
        (4.20, -7.60, 4.60, -7.20),     # SE_inner
        (9.80, -7.60, 10.20, -7.20),    # SE_outer
        (9.80, 7.20, 10.20, 7.60),      # NE_outer
        (-10.20, 7.20, -9.80, 7.60),    # NW_outer
        # Re-entrant courtyard spine corners
        (-4.60, 1.20, -4.20, 1.60),     # NW_court
        (4.20, 1.20, 4.60, 1.60),       # NE_court
    ]
    for x0, y0, x1, y1 in outer_piers:
        sub.add_box((x0, y0, z0), (x1, y1, z_splash), m["granite"], bevel=0.01, uv_scale=1.6)
        sub.add_box((x0, y0, z_splash), (x1, y1, z_top), m["board_concrete"], bevel=0.01, uv_scale=2.8)

    # 2. Ground-Floor Board-Formed Concrete Walls with Clean Storefront/Lobby/Garage Cutouts
    # Seg 1: West Wing South (-Y cafe storefront: length = 5.20m, x: -9.80 -> -4.60)
    # Flush ADA sidewalk-level cafe entrance door at x in [-6.15, -4.95] (u in [3.65, 4.85])!
    sub.add_box((-9.80, -7.60, z0), (-6.15, -7.26, z_splash), m["granite"], uv_scale=1.6)
    sub.add_box((-4.95, -7.60, z0), (-4.60, -7.26, z_splash), m["granite"], uv_scale=1.6)
    sub.add_thick_wall_with_openings(
        Vector((-9.80, -7.60, 0.0)),
        Vector((-4.60, -7.60, 0.0)),
        z0,
        z_top,
        w_thk,
        openings=[
            (0.35, 3.65, z_splash, 3.45),  # Storefront display window above granite bulkhead
            (3.65, 4.85, z0, 3.45),        # Flush ADA Cafe Entrance Door down to z=0.16m!
        ],
        mat_outer=m["board_concrete"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["board_concrete"],
        uv_scale=2.8,
    )

    # Seg 2: Courtyard West Inner Wall (+X facing into court: y: -7.20 -> +1.20, len = 8.40m)
    sub.add_box((-4.54, -7.20, z0), (-4.20, 1.20, z_splash), m["granite"], uv_scale=1.6)
    sub.add_thick_wall_with_openings(
        Vector((-4.20, -7.20, 0.0)),
        Vector((-4.20, 1.20, 0.0)),
        z_splash,
        z_top,
        w_thk,
        openings=[(0.60, 3.80, z_splash, 3.40), (4.60, 7.70, 0.90, 3.40)],
        mat_outer=m["board_concrete"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["board_concrete"],
        uv_scale=2.8,
    )

    # Seg 3: Courtyard North Lobby Wall (-Y facing into court: x: -4.20 -> +4.20, len = 8.40m)
    # Full glazed residential lobby & parcel vestibule opening (u in [0.55, 7.85], down to z0!)
    sub.add_thick_wall_with_openings(
        Vector((-4.20, 1.20, 0.0)),
        Vector((4.20, 1.20, 0.0)),
        z0,
        z_top,
        w_thk,
        openings=[(0.55, 7.85, z0, 3.45)],
        mat_outer=m["board_concrete"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["board_concrete"],
        uv_scale=2.8,
    )

    # Seg 4: Courtyard East Inner Wall (-X facing into court: y: +1.20 -> -7.20, len = 8.40m)
    sub.add_box((4.20, -7.20, z0), (4.54, 1.20, z_splash), m["granite"], uv_scale=1.6)
    sub.add_thick_wall_with_openings(
        Vector((4.20, 1.20, 0.0)),
        Vector((4.20, -7.20, 0.0)),
        z_splash,
        z_top,
        w_thk,
        openings=[(0.70, 3.80, 0.90, 3.40), (4.60, 7.70, 0.90, 3.40)],
        mat_outer=m["board_concrete"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["board_concrete"],
        uv_scale=2.8,
    )

    # Seg 5: East Wing South (-Y fitness/resident studio: x: +4.60 -> +9.80, len = 5.20m)
    sub.add_box((4.60, -7.60, z0), (9.80, -7.26, z_splash), m["granite"], uv_scale=1.6)
    sub.add_thick_wall_with_openings(
        Vector((4.60, -7.60, 0.0)),
        Vector((9.80, -7.60, 0.0)),
        z_splash,
        z_top,
        w_thk,
        openings=[(0.45, 4.75, 0.85, 3.45)],
        mat_outer=m["board_concrete"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["board_concrete"],
        uv_scale=2.8,
    )

    # Seg 6: East Street Elevation (+X: y: -7.20 -> +7.20, len = 14.40m)
    # South half has studio windows; North half (y in [2.60, 6.60] -> u in [9.80, 13.80]) is Garage Portal!
    sub.add_box((9.86, -7.20, z0), (10.20, 2.55, z_splash), m["granite"], uv_scale=1.6)
    sub.add_box((9.86, 6.65, z0), (10.20, 7.20, z_splash), m["granite"], uv_scale=1.6)
    sub.add_thick_wall_with_openings(
        Vector((10.20, -7.20, 0.0)),
        Vector((10.20, 7.20, 0.0)),
        z0,
        z_top,
        w_thk,
        openings=[
            (0.80, 4.10, 0.90, 3.40),
            (5.00, 8.30, 0.90, 3.40),
            (9.80, 13.80, z0, 3.15),  # Underground Parking Garage Portal!
        ],
        mat_outer=m["board_concrete"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["board_concrete"],
        uv_scale=2.8,
    )

    # Seg 7: Rear North Service Wall (+Y: x: +9.80 -> -9.80, len = 19.60m)
    # Meter room double doors & service corridor exit
    sub.add_thick_wall_with_openings(
        Vector((9.80, 7.60, 0.0)),
        Vector((-9.80, 7.60, 0.0)),
        z0,
        z_top,
        w_thk,
        openings=[
            (6.20, 8.20, z0, 2.55),     # Electric meter / MEP room double doors
            (9.30, 10.30, z0, 2.55),    # Rear stair egress door
            (13.80, 18.20, 1.25, 3.30), # Clerestory cafe kitchen / co-work windows
        ],
        mat_outer=m["board_concrete"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["board_concrete"],
        uv_scale=2.8,
    )

    # Seg 8: West Street Elevation (-X: y: +7.20 -> -7.20, len = 14.40m)
    sub.add_box((-10.20, -7.20, z0), (-9.86, 7.20, z_splash), m["granite"], uv_scale=1.6)
    sub.add_thick_wall_with_openings(
        Vector((-10.20, 7.20, 0.0)),
        Vector((-10.20, -7.20, 0.0)),
        z_splash,
        z_top,
        w_thk,
        openings=[
            (1.00, 4.40, 0.90, 3.40),
            (5.40, 8.80, 0.90, 3.40),
            (9.80, 13.60, z_splash, 3.45),  # Corner Cafe wrap-around storefront!
        ],
        mat_outer=m["board_concrete"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["board_concrete"],
        uv_scale=2.8,
    )

    # 3. Continuous Anodized Dark-Bronze Podium Datum Flashing Band at Z = 4.16..4.26m
    datum_strips = [
        ((-10.26, -7.66, 4.16), (-4.14, -7.24, 4.26)),
        ((-4.56, -7.24, 4.16), (-4.14, 1.56, 4.26)),
        ((-4.14, 1.14, 4.16), (4.14, 1.56, 4.26)),
        ((4.14, -7.24, 4.16), (4.56, 1.56, 4.26)),
        ((4.14, -7.66, 4.16), (10.26, -7.24, 4.26)),
        ((9.84, -7.24, 4.16), (10.26, 7.66, 4.26)),
        ((-10.26, 7.24, 4.16), (9.84, 7.66, 4.26)),
        ((-10.26, -7.24, 4.16), (-9.84, 7.24, 4.26)),
    ]
    for p0, p1 in datum_strips:
        sub.add_box(p0, p1, m["bronze_dark"], bevel=0.008)

    return sub.build_object()


def build_03_lobby_packageroom_and_cafe(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("03_Lobby_PackageRoom_And_Cafe")

    # 1. Central Courtyard Residential Lobby Glazing & Cantilevered Cedar Canopy (y = 1.20, x in [-3.65, +3.65])
    sub.add_box((-3.68, 1.26, 0.16), (3.68, 1.40, 3.46), m["glass_lobby"])
    # Mullions + double entrance doors at x in [-0.95, +0.95]
    for mx in (-3.65, -2.30, -0.95, 0.0, 0.95, 2.30, 3.65):
        z_bot = 2.35 if abs(mx) < 0.1 else 0.16
        sub.add_box((mx - 0.035, 1.22, z_bot), (mx + 0.035, 1.44, 3.46), m["bronze_dark"])
    sub.add_box((-3.65, 1.22, 2.32), (3.65, 1.44, 2.40), m["bronze_dark"])
    # Stainless door pull bars
    for hx in (-0.14, 0.14):
        sub.add_cylinder((hx, 1.16, 0.88), (hx, 1.16, 1.52), radius=0.018, mat=m["stainless"], segments=10)

    # Cantilevered Oiled-Cedar & Bronze Lobby Canopy projecting 2.15m into Courtyard
    sub.add_box((-3.90, -0.95, 3.56), (3.90, 1.24, 3.74), m["bronze_dark"], bevel=0.01)
    sub.add_box((-3.82, -0.88, 3.49), (3.82, 1.22, 3.56), m["cedar"], uv_scale=1.6)
    # Recessed canopy downlights + fascia sign
    for lx in (-2.4, -0.8, 0.8, 2.4):
        sub.add_cylinder((lx, 0.10, 3.47), (lx, 0.10, 3.50), radius=0.09, mat=m["emit_lobby"], segments=12)
    sub.add_oriented_box((0.0, -0.97, 3.92), (3.20, 0.04, 0.44), mat=m["sign_flats"], fit_uv_front=True)

    # Exterior Digital Video Intercom Pedestal (x = -1.45, y = 0.55)
    sub.add_box((-1.52, 0.50, 0.178), (-1.38, 0.62, 1.28), m["bronze_dark"], bevel=0.008)
    sub.add_box((-1.50, 0.48, 1.04), (-1.40, 0.50, 1.22), m["emit_lobby"])

    # Interior Smart Parcel Locker Wall (West lobby side) & Brass Mailbox Bank (East lobby side)
    sub.add_box((-3.55, 2.10, 0.18), (-1.65, 2.52, 2.35), m["corten"], bevel=0.01)
    sub.add_box((-2.75, 2.08, 1.15), (-2.45, 2.10, 1.52), m["emit_lobby"])  # Parcel touchscreen
    sub.add_box((1.65, 2.15, 0.85), (3.45, 2.45, 1.95), m["brass"], bevel=0.01)

    # 2. Linden Coffee & Co-Work Corner Storefront (West Wing South & West faces)
    # South storefront display glazing (x in [-9.45, -6.15], z = 0.58..3.45) + Flush ADA Cafe Door (x in [-6.15, -4.95], z = 0.16..3.45)
    sub.add_box((-9.45, -7.46, 0.58), (-6.15, -7.36, 3.45), m["glass_lobby"])
    sub.add_box((-6.15, -7.46, 0.16), (-4.95, -7.36, 3.45), m["glass_lobby"])
    for mx, zb_m in [(-9.45, 0.58), (-7.80, 0.58), (-6.15, 0.16), (-4.95, 0.16)]:
        sub.add_box((mx - 0.035, -7.50, zb_m), (mx + 0.035, -7.32, 3.45), m["bronze_dark"])
    sub.add_box((-9.45, -7.50, 2.52), (-4.95, -7.32, 2.59), m["bronze_dark"])
    # Cafe door stainless pull handle & threshold plate
    sub.add_cylinder((-5.92, -7.54, 0.90), (-5.92, -7.54, 1.48), radius=0.016, mat=m["stainless"], segments=8)
    sub.add_box((-6.15, -7.60, 0.16), (-4.95, -7.26, 0.18), m["stainless"])
    # Backlit Cafe Fascia Sign + Cedar Eyebrow Canopy
    sub.add_box((-9.60, -8.15, 3.46), (-4.80, -7.58, 3.60), m["cedar"], bevel=0.01, uv_scale=1.5)
    sub.add_oriented_box((-7.20, -7.63, 3.84), (3.40, 0.04, 0.44), mat=m["sign_cafe"], fit_uv_front=True)

    # West cafe glazing (x = -10.02, y in [-6.40, -2.60]) + Courtyard West cafe glazing
    sub.add_box((-10.06, -6.40, 0.58), (-9.96, -2.60, 3.45), m["glass_lobby"])
    for my in (-6.40, -4.50, -2.60):
        sub.add_box((-10.10, my - 0.035, 0.58), (-9.92, my + 0.035, 3.45), m["bronze_dark"])

    # Ground-Floor Courtyard Side & East Wing Studio Storefront Windows + Bronze Mullions
    sub.add_box((-4.38, -6.60, 0.58), (-4.28, -3.40, 3.40), m["glass_lobby"])
    sub.add_box((-4.38, -2.60, 0.90), (-4.28, 0.50, 3.40), m["glass_lobby"])
    sub.add_box((4.28, -2.60, 0.90), (4.38, 0.50, 3.40), m["glass_lobby"])
    sub.add_box((4.28, -6.50, 0.90), (4.38, -3.40, 3.40), m["glass_lobby"])
    sub.add_box((5.05, -7.46, 0.85), (9.35, -7.36, 3.45), m["glass_lobby"])
    for mx in (5.05, 6.48, 7.92, 9.35):
        sub.add_box((mx - 0.035, -7.50, 0.85), (mx + 0.035, -7.32, 3.45), m["bronze_dark"])
    # East street ground windows (y in [-6.40, -3.10] and [-2.20, +1.10]) with crisp mullions & sheer inner screen
    for y0, y1 in [(-6.40, -3.10), (-2.20, 1.10)]:
        sub.add_box((9.96, y0, 0.90), (10.06, y1, 3.40), m["glass_lobby"])
        for my in (y0, 0.5 * (y0 + y1), y1):
            sub.add_box((9.92, my - 0.035, 0.90), (10.10, my + 0.035, 3.40), m["bronze_dark"])
        sub.add_box((9.92, y0, 2.62), (10.10, y1, 2.68), m["bronze_dark"])
        sub.add_box((9.65, y0 + 0.08, 2.25), (9.68, y1 - 0.08, 3.36), m["shade_linen"])
    for y0, y1 in [(2.80, 6.20), (-1.60, 1.80)]:
        sub.add_box((-10.06, y0, 0.90), (-9.96, y1, 3.40), m["glass_lobby"])
        for my in (y0, 0.5 * (y0 + y1), y1):
            sub.add_box((-10.10, my - 0.035, 0.90), (-9.92, my + 0.035, 3.40), m["bronze_dark"])
        sub.add_box((-10.10, y0, 2.62), (-9.92, y1, 2.68), m["bronze_dark"])

    return sub.build_object()


def build_04_underground_garage_portal_and_ramp(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("04_Underground_Garage_Portal_And_Ramp")

    # Garage Portal occupies +X side of East Wing: x in [5.20, 10.20], y in [2.60, 6.60]
    # 1. Driveway Curb-Cut Approach Apron from street (x in [10.20, 11.85], y in [2.35, 6.85], Z >= 0.01m!)
    sub.add_prism(
        [(10.20, 0.16), (11.85, 0.03), (11.85, 0.01), (10.20, 0.01)],
        origin=Vector((0.0, 2.35, 0.0)),
        axis_u=Vector((1.0, 0.0, 0.0)),
        axis_v=Vector((0.0, 0.0, 1.0)),
        axis_w=Vector((0.0, 1.0, 0.0)),
        length=4.50,
        mat=m["sidewalk"],
        uv_scale=2.0,
    )
    # Flared curb cheeks
    for cy0, cy1 in [(2.20, 2.38), (6.82, 7.00)]:
        sub.add_box((10.20, cy0, 0.01), (11.85, cy1, 0.165), m["granite"], bevel=0.015)

    # Slotted Cast-Iron Trench Drain across Garage Threshold (x in [10.02, 10.24])
    sub.add_box((10.02, 2.62, 0.145), (10.24, 6.58, 0.165), m["louver_mech"], uv_scale=0.6)

    # 2. Interior Garage Ramp Tunnel Enclosure (x in [5.20, 10.02], y in [2.60, 6.60])
    # Sloped ramp floor descending from z=0.16 at x=10.02 to z=0.02 at x=5.20 (stays strictly >= 0.02m!)
    sub.add_prism(
        [(5.20, 0.02), (10.02, 0.16), (10.02, 0.01), (5.20, 0.01)],
        origin=Vector((0.0, 2.62, 0.0)),
        axis_u=Vector((1.0, 0.0, 0.0)),
        axis_v=Vector((0.0, 0.0, 1.0)),
        axis_w=Vector((0.0, 1.0, 0.0)),
        length=3.96,
        mat=m["asphalt"],
        uv_scale=2.0,
    )
    # Yellow center lane divider stripe inside ramp
    sub.add_oriented_box((8.20, 4.60, 0.12), (3.10, 0.12, 0.015), mat=m["safety_yellow"])
    # Tunnel interior concrete side walls, back wall & ceiling with glowing LED strip
    sub.add_box((5.15, 2.52, 0.02), (10.02, 2.64, 3.25), m["board_concrete"], uv_scale=2.4)
    sub.add_box((5.15, 6.56, 0.02), (10.02, 6.68, 3.25), m["board_concrete"], uv_scale=2.4)
    sub.add_box((5.05, 2.52, 0.02), (5.22, 6.68, 3.25), m["fiber_charcoal"])
    sub.add_box((5.15, 2.52, 3.14), (10.02, 6.68, 3.28), m["board_concrete"])
    sub.add_box((6.20, 3.00, 3.09), (9.40, 3.12, 3.14), m["emit_lobby"])
    sub.add_box((6.20, 6.08, 3.09), (9.40, 6.20, 3.14), m["emit_lobby"])

    # 3. Partially Raised Motorized Perforated Aluminum Security Gate (z = 2.15..3.14m at x = 9.76)
    sub.add_box((9.72, 2.64, 2.15), (9.82, 6.56, 3.14), m["louver_mech"], uv_scale=0.9)
    sub.add_box((9.68, 2.64, 2.10), (9.86, 6.56, 2.16), m["bronze_dark"])
    # Side guide channels
    for gy in (2.63, 6.57):
        sub.add_box((9.70, gy - 0.04, 0.16), (9.84, gy + 0.04, 3.15), m["bronze_dark"])

    # 4. Suspended Yellow/Black "MAX CLEARANCE 2.10 M" Height Bar on Galvanized Chains (x = 10.34)
    sub.add_box((10.18, 2.48, 3.12), (10.44, 6.72, 3.24), m["bronze_dark"], bevel=0.01)
    for cy in (3.15, 6.05):
        sub.add_cylinder((10.34, cy, 2.66), (10.34, cy, 3.12), radius=0.014, mat=m["stainless"], segments=8)
    # Orient sign facing +X (yaw = +pi/2 so local -Y faces +X!)
    sub.add_oriented_box(
        (10.36, 4.60, 2.54),
        (3.40, 0.08, 0.28),
        mat=m["sign_clearance"],
        yaw=math.pi * 0.5,
        fit_uv_front=True,
    )

    # 5. Red/Green Garage Traffic Signal Light + Keycard Pedestal + Safety Bollards + Convex Mirror
    sub.add_box((10.20, 2.28, 2.05), (10.42, 2.48, 2.62), m["bronze_dark"], bevel=0.01)
    sub.add_cylinder((10.40, 2.38, 2.46), (10.45, 2.38, 2.46), radius=0.065, mat=m["emit_signal_red"], segments=12)
    sub.add_cylinder((10.40, 2.38, 2.22), (10.45, 2.38, 2.22), radius=0.065, mat=m["emit_signal_green"], segments=12)

    # RFID Keycard Reader Gooseneck Pedestal (right/driver side entering: y = 2.12, x = 11.05)
    sub.add_pipe_run(
        [(11.05, 2.12, 0.16), (11.05, 2.12, 1.08), (11.05, 2.32, 1.18)],
        radius=0.028,
        mat=m["bronze_dark"],
        segments=10,
    )
    sub.add_box((10.97, 2.28, 1.10), (11.13, 2.40, 1.28), m["bronze_dark"], bevel=0.008)
    sub.add_box((11.12, 2.31, 1.14), (11.14, 2.37, 1.24), m["emit_signal_green"])

    # Safety-yellow portal guard bollards + convex blind-spot mirror
    for by in (2.48, 6.72):
        sub.add_cylinder((10.42, by, 0.15), (10.42, by, 1.02), radius=0.075, mat=m["safety_yellow"], segments=12)
    sub.add_cylinder((10.22, 6.78, 2.38), (10.48, 6.62, 2.38), radius=0.018, mat=m["stainless"], segments=8)
    sub.add_cylinder((10.46, 6.63, 2.38), (10.51, 6.60, 2.38), radius=0.22, mat=m["stainless"], segments=16)

    return sub.build_object()


def build_05_terracotta_and_charcoal_rainscreen(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("05_Terracotta_And_Charcoal_Rainscreen")

    w_thk = 0.34
    # Floors 2..5 (Z = 4.26..17.20, 4 stories * 3.235m)
    z_f2 = 4.26
    z_f6 = 17.20
    story_h = (z_f6 - z_f2) / 4.0  # 3.235m

    # 1. Non-overlapping Corner Pilasters for Floors 2..5
    f25_piers = [
        (-10.20, -7.60, -9.80, -7.20, m["terracotta"]),
        (-4.60, -7.60, -4.20, -7.20, m["terracotta"]),
        (4.20, -7.60, 4.60, -7.20, m["terracotta"]),
        (9.80, -7.60, 10.20, -7.20, m["terracotta"]),
        (9.80, 7.20, 10.20, 7.60, m["terracotta"]),
        (-10.20, 7.20, -9.80, 7.60, m["terracotta"]),
        (-4.60, 1.20, -4.20, 1.60, m["bronze_dark"]),
        (4.20, 1.20, 4.60, 1.60, m["bronze_dark"]),
    ]
    for x0, y0, x1, y1, pmat in f25_piers:
        sub.add_box((x0, y0, z_f2), (x1, y1, z_f6), pmat, bevel=0.008, uv_scale=2.4)

    # Helper to generate multi-floor window openings [(u0, u1, z0, z1), ...]
    def multi_ops(u_spans: list[tuple[float, float]], sill_off: float = 0.42, head_off: float = 2.82) -> list[tuple[float, float, float, float]]:
        ops: list[tuple[float, float, float, float]] = []
        for fl in range(4):
            zb = z_f2 + fl * story_h
            for u0, u1 in u_spans:
                ops.append((u0, u1, zb + sill_off, zb + head_off))
        return ops

    # Seg 1 & 5: West & East Wing South Facades (len = 5.20m, 2 wide floor-to-ceiling bays)
    south_spans = [(0.45, 2.35), (2.85, 4.75)]
    for x_s, x_e in [(-9.80, -4.60), (4.60, 9.80)]:
        sub.add_thick_wall_with_openings(
            Vector((x_s, -7.60, 0.0)),
            Vector((x_e, -7.60, 0.0)),
            z_f2,
            z_f6,
            w_thk,
            openings=multi_ops(south_spans, sill_off=0.18, head_off=2.82),
            mat_outer=m["terracotta"],
            mat_inner=m["plaster_warm"],
            mat_reveal=m["bronze_dark"],
            uv_scale=2.4,
        )

    # Seg 2 & 4: Inner Courtyard West & East Walls — Warm Western Red Cedar Cladding! (len = 8.40m, 3 bays)
    court_side_spans = [(0.65, 2.55), (3.25, 5.15), (5.85, 7.75)]
    sub.add_thick_wall_with_openings(
        Vector((-4.20, -7.20, 0.0)),
        Vector((-4.20, 1.20, 0.0)),
        z_f2,
        z_f6,
        w_thk,
        openings=multi_ops(court_side_spans, sill_off=0.22, head_off=2.80),
        mat_outer=m["cedar"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
        uv_scale=2.0,
    )
    sub.add_thick_wall_with_openings(
        Vector((4.20, 1.20, 0.0)),
        Vector((4.20, -7.20, 0.0)),
        z_f2,
        z_f6,
        w_thk,
        openings=multi_ops(court_side_spans, sill_off=0.22, head_off=2.80),
        mat_outer=m["cedar"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
        uv_scale=2.0,
    )

    # Seg 3: Courtyard North Spine Wall (len = 8.40m: Central Tall Glazed Stairwell Spine + Flanking Apt Bays!)
    spine_ops = multi_ops([(0.65, 2.45), (5.95, 7.75)], sill_off=0.32, head_off=2.80)
    # Continuous vertical stairwell curtain-wall slot in center u in [3.10, 5.30]
    spine_ops.append((3.10, 5.30, z_f2 + 0.15, z_f6 - 0.15))
    sub.add_thick_wall_with_openings(
        Vector((-4.20, 1.20, 0.0)),
        Vector((4.20, 1.20, 0.0)),
        z_f2,
        z_f6,
        w_thk,
        openings=spine_ops,
        mat_outer=m["fiber_charcoal"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
        uv_scale=2.4,
    )

    # Seg 6 & 8: East (+X) and West (-X) Street Elevations (len = 14.40m, 4 rhythmic double-window bays)
    side_spans = [(0.80, 3.20), (4.20, 6.60), (7.80, 10.20), (11.20, 13.60)]
    sub.add_thick_wall_with_openings(
        Vector((10.20, -7.20, 0.0)),
        Vector((10.20, 7.20, 0.0)),
        z_f2,
        z_f6,
        w_thk,
        openings=multi_ops(side_spans, sill_off=0.38, head_off=2.80),
        mat_outer=m["terracotta"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
        uv_scale=2.4,
    )
    sub.add_thick_wall_with_openings(
        Vector((-10.20, 7.20, 0.0)),
        Vector((-10.20, -7.20, 0.0)),
        z_f2,
        z_f6,
        w_thk,
        openings=multi_ops(side_spans, sill_off=0.38, head_off=2.80),
        mat_outer=m["terracotta"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
        uv_scale=2.4,
    )

    # Seg 7: Rear North Facade (+Y: len = 19.60m, 6 apartment bedroom/corridor bays)
    rear_spans = [(0.90, 2.90), (4.00, 6.00), (7.20, 9.10), (10.50, 12.40), (13.60, 15.60), (16.70, 18.70)]
    sub.add_thick_wall_with_openings(
        Vector((9.80, 7.60, 0.0)),
        Vector((-9.80, 7.60, 0.0)),
        z_f2,
        z_f6,
        w_thk,
        openings=multi_ops(rear_spans, sill_off=0.55, head_off=2.78),
        mat_outer=m["terracotta"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
        uv_scale=2.4,
    )

    # Architectural Charcoal Slab-Edge Shadow Bands between Floors 2-5
    for fl in range(1, 4):
        zf = z_f2 + fl * story_h
        for x0, y0, x1, y1 in [
            (-10.23, -7.63, -4.17, -7.56),
            (4.17, -7.63, 10.23, -7.56),
            (10.16, -7.63, 10.23, 7.63),
            (-10.23, -7.63, -10.16, 7.63),
            (-10.23, 7.56, 10.23, 7.63),
        ]:
            sub.add_box((x0, y0, zf - 0.14), (x1, y1, zf + 0.06), m["fiber_charcoal"])

    # 2. 6TH-FLOOR STEPPED-BACK PENTHOUSE LOFT ENVELOPE (Z = 17.26..20.45m)
    # Steps back 2.20m from South wing tips: y_south_pent = -5.40!
    zp0, zp1 = 17.26, 20.45
    pent_piers = [
        (-10.20, -5.40, -9.80, -5.00),
        (-4.60, -5.40, -4.20, -5.00),
        (4.20, -5.40, 4.60, -5.00),
        (9.80, -5.40, 10.20, -5.00),
        (9.80, 7.20, 10.20, 7.60),
        (-10.20, 7.20, -9.80, 7.60),
        (-4.60, 1.20, -4.20, 1.60),
        (4.20, 1.20, 4.60, 1.60),
    ]
    for x0, y0, x1, y1 in pent_piers:
        sub.add_box((x0, y0, zp0), (x1, y1, zp1), m["fiber_charcoal"], bevel=0.008)

    # Penthouse walls (Charcoal Fiber-Cement + Cedar courtyard accents + panoramic glass doors)
    for x_s, x_e in [(-9.80, -4.60), (4.60, 9.80)]:
        sub.add_thick_wall_with_openings(
            Vector((x_s, -5.40, 0.0)),
            Vector((x_e, -5.40, 0.0)),
            zp0,
            zp1,
            w_thk,
            openings=[(0.45, 4.75, zp0 + 0.08, zp1 - 0.38)],
            mat_outer=m["fiber_charcoal"],
            mat_inner=m["plaster_warm"],
            mat_reveal=m["bronze_dark"],
        )
    sub.add_thick_wall_with_openings(
        Vector((-4.20, -5.00, 0.0)),
        Vector((-4.20, 1.20, 0.0)),
        zp0,
        zp1,
        w_thk,
        openings=[(0.60, 2.70, zp0 + 0.15, zp1 - 0.38), (3.40, 5.50, zp0 + 0.15, zp1 - 0.38)],
        mat_outer=m["cedar"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
    )
    sub.add_thick_wall_with_openings(
        Vector((4.20, 1.20, 0.0)),
        Vector((4.20, -5.00, 0.0)),
        zp0,
        zp1,
        w_thk,
        openings=[(0.60, 2.70, zp0 + 0.15, zp1 - 0.38), (3.40, 5.50, zp0 + 0.15, zp1 - 0.38)],
        mat_outer=m["cedar"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
    )
    sub.add_thick_wall_with_openings(
        Vector((-4.20, 1.20, 0.0)),
        Vector((4.20, 1.20, 0.0)),
        zp0,
        zp1,
        w_thk,
        openings=[
            (0.65, 2.45, zp0 + 0.25, zp1 - 0.38),
            (3.10, 5.30, zp0, zp1 - 0.25),
            (5.95, 7.75, zp0 + 0.25, zp1 - 0.38),
        ],
        mat_outer=m["fiber_charcoal"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
    )
    pent_side_ops = [(0.80, 3.30, zp0 + 0.25, zp1 - 0.38), (4.40, 7.20, zp0 + 0.25, zp1 - 0.38), (8.40, 11.40, zp0 + 0.25, zp1 - 0.38)]
    sub.add_thick_wall_with_openings(
        Vector((10.20, -5.00, 0.0)),
        Vector((10.20, 7.20, 0.0)),
        zp0,
        zp1,
        w_thk,
        openings=pent_side_ops,
        mat_outer=m["fiber_charcoal"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
    )
    sub.add_thick_wall_with_openings(
        Vector((-10.20, 7.20, 0.0)),
        Vector((-10.20, -5.00, 0.0)),
        zp0,
        zp1,
        w_thk,
        openings=pent_side_ops,
        mat_outer=m["fiber_charcoal"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
    )
    sub.add_thick_wall_with_openings(
        Vector((9.80, 7.60, 0.0)),
        Vector((-9.80, 7.60, 0.0)),
        zp0,
        zp1,
        w_thk,
        openings=[(u0, u1, zp0 + 0.45, zp1 - 0.38) for u0, u1 in rear_spans],
        mat_outer=m["fiber_charcoal"],
        mat_inner=m["plaster_warm"],
        mat_reveal=m["bronze_dark"],
    )

    return sub.build_object()


def build_06_floortoceiling_windows_and_louvers(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("06_FloorToCeiling_Windows_And_Louvers")

    z_f2 = 4.26
    story_h = (17.20 - z_f2) / 4.0

    def add_window_pod(
        p_start: Vector,
        u_dir: Vector,
        out_n: Vector,
        u0: float,
        u1: float,
        z0: float,
        z1: float,
        shade_frac: float = 0.0,
        has_louver_shutter: bool = False,
        shutter_side: float = 0.0,
    ) -> None:
        w = u1 - u0
        h = z1 - z0
        uc = 0.5 * (u0 + u1)
        zc = 0.5 * (z0 + z1)
        yaw = math.atan2(u_dir.y, u_dir.x)

        # Recessed dark-bronze window frame & central casement mullion + transom bar
        c_glass = p_start + u_dir * uc - out_n * 0.14 + Vector((0.0, 0.0, zc))
        sub.add_oriented_box(c_glass, (w - 0.06, 0.025, h - 0.06), mat=m["glass_res"], yaw=yaw)

        # Perimeter bronze brick-mold & sloped sill
        c_sill = p_start + u_dir * uc + out_n * 0.03 + Vector((0.0, 0.0, z0 + 0.025))
        sub.add_oriented_box(c_sill, (w + 0.06, 0.22, 0.05), mat=m["bronze_dark"], yaw=yaw, bevel=0.006)
        # Center vertical mullion + upper operable transom rail
        sub.add_oriented_box(c_glass + out_n * 0.02, (0.048, 0.065, h), mat=m["bronze_dark"], yaw=yaw)
        sub.add_oriented_box(
            p_start + u_dir * uc - out_n * 0.12 + Vector((0.0, 0.0, z1 - 0.48)),
            (w, 0.06, 0.045),
            mat=m["bronze_dark"],
            yaw=yaw,
        )

        # Varied interior linen roller shade
        if shade_frac > 0.05:
            sh = (h - 0.12) * shade_frac
            c_sh = p_start + u_dir * uc - out_n * 0.24 + Vector((0.0, 0.0, z1 - 0.06 - sh * 0.5))
            sub.add_oriented_box(c_sh, (w - 0.10, 0.015, sh), mat=m["shade_linen"], yaw=yaw)

        # Sliding Exterior Perforated Warm-Bronze Architectural Sun-Louver Shutter!
        if has_louver_shutter:
            sw = w * 0.48
            su = u0 + sw * 0.5 + shutter_side * (w - sw)
            c_shut = p_start + u_dir * su + out_n * 0.075 + Vector((0.0, 0.0, zc))
            sub.add_oriented_box(c_shut, (sw, 0.036, h + 0.04), mat=m["bronze_perf"], yaw=yaw, bevel=0.006)
            # Top & bottom stainless sliding guide tracks
            for tz in (z0 - 0.02, z1 + 0.02):
                sub.add_oriented_box(
                    p_start + u_dir * uc + out_n * 0.065 + Vector((0.0, 0.0, tz)),
                    (w + 0.12, 0.045, 0.028),
                    mat=m["stainless"],
                    yaw=yaw,
                )

    # Populate all Floors 2..5 windows with organic shade & sliding bronze shutter variations
    for fl in range(4):
        zb = z_f2 + fl * story_h
        # South Wing Tips (-Y)
        for wi, (x_s, u0, u1) in enumerate([
            (-9.80, 0.45, 2.35), (-9.80, 2.85, 4.75),
            (4.60, 0.45, 2.35), (4.60, 2.85, 4.75),
        ]):
            sh = [0.0, 0.28, 0.52, 0.18][(fl + wi) % 4]
            has_s = ((fl + wi) % 2 == 0)
            side = 1.0 if ((fl * 3 + wi) % 2 == 0) else 0.0
            add_window_pod(
                Vector((x_s, -7.60, 0.0)), Vector((1, 0, 0)), Vector((0, -1, 0)),
                u0, u1, zb + 0.18, zb + 2.82, shade_frac=sh, has_louver_shutter=has_s, shutter_side=side,
            )

        # Courtyard West & East Walls
        for ci, (u0, u1) in enumerate([(0.65, 2.55), (3.25, 5.15), (5.85, 7.75)]):
            add_window_pod(
                Vector((-4.20, -7.20, 0.0)), Vector((0, 1, 0)), Vector((1, 0, 0)),
                u0, u1, zb + 0.22, zb + 2.80, shade_frac=[0.0, 0.35, 0.15][(fl + ci) % 3],
            )
            add_window_pod(
                Vector((4.20, 1.20, 0.0)), Vector((0, -1, 0)), Vector((-1, 0, 0)),
                u0, u1, zb + 0.22, zb + 2.80, shade_frac=[0.22, 0.0, 0.42][(fl + ci) % 3],
            )

        # Courtyard North Spine flanking windows
        for u0, u1 in [(0.65, 2.45), (5.95, 7.75)]:
            add_window_pod(
                Vector((-4.20, 1.20, 0.0)), Vector((1, 0, 0)), Vector((0, -1, 0)),
                u0, u1, zb + 0.32, zb + 2.80, shade_frac=0.20 if fl % 2 else 0.0,
            )

        # East (+X) & West (-X) Street Elevations — with staggered bronze sun-louvers!
        for si, (u0, u1) in enumerate([(0.80, 3.20), (4.20, 6.60), (7.80, 10.20), (11.20, 13.60)]):
            sh_e = [0.18, 0.48, 0.0, 0.32][(fl + si) % 4]
            sh_w = [0.35, 0.0, 0.55, 0.15][(fl + si) % 4]
            add_window_pod(
                Vector((10.20, -7.20, 0.0)), Vector((0, 1, 0)), Vector((1, 0, 0)),
                u0, u1, zb + 0.38, zb + 2.80,
                shade_frac=sh_e, has_louver_shutter=((fl + si) % 2 == 1), shutter_side=float((fl + si) % 2),
            )
            add_window_pod(
                Vector((-10.20, 7.20, 0.0)), Vector((0, -1, 0)), Vector((-1, 0, 0)),
                u0, u1, zb + 0.38, zb + 2.80,
                shade_frac=sh_w, has_louver_shutter=((fl + si) % 2 == 0), shutter_side=float((fl * 2 + si) % 2),
            )

        # Rear North Windows
        for ri, (u0, u1) in enumerate([(0.90, 2.90), (4.00, 6.00), (7.20, 9.10), (10.50, 12.40), (13.60, 15.60), (16.70, 18.70)]):
            add_window_pod(
                Vector((9.80, 7.60, 0.0)), Vector((-1, 0, 0)), Vector((0, 1, 0)),
                u0, u1, zb + 0.55, zb + 2.78, shade_frac=[0.25, 0.60, 0.0, 0.40][(fl + ri) % 4],
            )

    # Central Courtyard Tall Glazed Stairwell Curtain Wall (x in [-1.10, +1.10], y = 1.20, Z = 4.41..20.20m)
    sub.add_box((-1.10, 1.28, 4.41), (1.10, 1.34, 20.20), m["glass_lobby"])
    for mx in (-1.10, -0.37, 0.37, 1.10):
        sub.add_box((mx - 0.03, 1.22, 4.41), (mx + 0.03, 1.38, 20.20), m["bronze_dark"])
    for zt in (7.45, 10.70, 13.95, 17.20):
        sub.add_box((-1.10, 1.22, zt - 0.04), (1.10, 1.38, zt + 0.04), m["bronze_dark"])

    # Floor 6 Penthouse Sliding Glass Doors & Windows (Z = 17.26..20.07m)
    zp0, zp1 = 17.26, 20.45
    for x_s in (-9.80, 4.60):
        add_window_pod(
            Vector((x_s, -5.40, 0.0)), Vector((1, 0, 0)), Vector((0, -1, 0)),
            0.45, 4.75, zp0 + 0.08, zp1 - 0.38, shade_frac=0.15,
        )
    for u0, u1 in [(0.80, 3.30), (4.40, 7.20), (8.40, 11.40)]:
        add_window_pod(Vector((10.20, -5.00, 0.0)), Vector((0, 1, 0)), Vector((1, 0, 0)), u0, u1, zp0 + 0.25, zp1 - 0.38, shade_frac=0.20)
        add_window_pod(Vector((-10.20, 7.20, 0.0)), Vector((0, -1, 0)), Vector((-1, 0, 0)), u0, u1, zp0 + 0.25, zp1 - 0.38, shade_frac=0.12)

    return sub.build_object()


def build_07_cantilevered_balconies_and_cedar_soffits(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("07_Cantilevered_Balconies_And_Cedar_Soffits")

    z_f2 = 4.26
    story_h = (17.20 - z_f2) / 4.0

    def add_balcony(
        center_wall: Vector,
        u_dir: Vector,
        out_n: Vector,
        width: float,
        depth: float,
        z_floor: float,
        has_planter: bool = True,
        has_chairs: bool = True,
    ) -> None:
        yaw = math.atan2(u_dir.y, u_dir.x)
        c_slab = center_wall + out_n * (depth * 0.5)
        # Concrete structural cantilever slab + warm Western Red Cedar plank underside soffit!
        sub.add_oriented_box(
            c_slab + Vector((0.0, 0.0, z_floor - 0.07)),
            (width, depth, 0.15),
            mat=m["board_concrete"],
            yaw=yaw,
            bevel=0.01,
        )
        sub.add_oriented_box(
            c_slab + Vector((0.0, 0.0, z_floor - 0.165)),
            (width - 0.08, depth - 0.06, 0.04),
            mat=m["cedar"],
            yaw=yaw,
        )
        # Recessed warm LED soffit puck light
        sub.add_cylinder(
            c_slab + Vector((0.0, 0.0, z_floor - 0.19)),
            c_slab + Vector((0.0, 0.0, z_floor - 0.17)),
            radius=0.065,
            mat=m["emit_apt_warm"],
            segments=10,
        )

        # Code-compliant 1.08m Laminated Glass + Perforated Bronze Privacy Guardrail + Stainless Top Rail
        rail_h = 1.08
        front_c = center_wall + out_n * (depth - 0.04) + Vector((0.0, 0.0, z_floor + rail_h * 0.5))
        # Split front rail: 65% clear laminated glass + 35% perforated bronze privacy panel
        sub.add_oriented_box(
            front_c - u_dir * (width * 0.175),
            (width * 0.63, 0.024, rail_h - 0.06),
            mat=m["glass_balustrade"],
            yaw=yaw,
        )
        sub.add_oriented_box(
            front_c + u_dir * (width * 0.32),
            (width * 0.34, 0.028, rail_h - 0.06),
            mat=m["bronze_perf"],
            yaw=yaw,
        )
        # Side glass returns
        for sgn in (-1.0, 1.0):
            side_c = center_wall + u_dir * (sgn * (width * 0.5 - 0.03)) + out_n * (depth * 0.5) + Vector((0.0, 0.0, z_floor + rail_h * 0.5))
            sub.add_oriented_box(side_c, (0.024, depth - 0.06, rail_h - 0.06), mat=m["glass_balustrade"], yaw=yaw)
        # Dark-bronze vertical posts + continuous brushed stainless top cap rail
        for u_off in (-width * 0.5 + 0.03, width * 0.14, width * 0.5 - 0.03):
            p_post = center_wall + u_dir * u_off + out_n * (depth - 0.04)
            sub.add_cylinder(
                p_post + Vector((0.0, 0.0, z_floor)),
                p_post + Vector((0.0, 0.0, z_floor + rail_h)),
                radius=0.022,
                mat=m["bronze_dark"],
                segments=8,
            )
        p_fl = center_wall - u_dir * (width * 0.5 - 0.03) + out_n * (depth - 0.04) + Vector((0.0, 0.0, z_floor + rail_h))
        p_fr = center_wall + u_dir * (width * 0.5 - 0.03) + out_n * (depth - 0.04) + Vector((0.0, 0.0, z_floor + rail_h))
        p_bl = center_wall - u_dir * (width * 0.5 - 0.03) + out_n * 0.04 + Vector((0.0, 0.0, z_floor + rail_h))
        p_br = center_wall + u_dir * (width * 0.5 - 0.03) + out_n * 0.04 + Vector((0.0, 0.0, z_floor + rail_h))
        sub.add_pipe_run([p_bl, p_fl, p_fr, p_br], radius=0.024, mat=m["stainless"], segments=8)

        # Corten-steel trough planter with lush greenery along railing
        if has_planter:
            pl_c = center_wall - u_dir * (width * 0.24) + out_n * (depth - 0.22)
            sub.add_oriented_box(
                pl_c + Vector((0.0, 0.0, z_floor + 0.16)),
                (width * 0.36, 0.26, 0.30),
                mat=m["corten"],
                yaw=yaw,
                bevel=0.01,
            )
            sub.add_oriented_box(
                pl_c + Vector((0.0, 0.0, z_floor + 0.38)),
                (width * 0.34, 0.24, 0.24),
                mat=m["foliage_shrub"],
                yaw=yaw + 0.1,
                bevel=0.08,
            )

        # Resident outdoor lounge chair & side table
        if has_chairs:
            ch_c = center_wall + u_dir * (width * 0.22) + out_n * (depth * 0.48)
            sub.add_oriented_box(
                ch_c + Vector((0.0, 0.0, z_floor + 0.22)),
                (0.56, 0.56, 0.40),
                mat=m["cushion_sage"],
                yaw=yaw - 0.25,
                bevel=0.04,
            )

    # Staggered Balconies on Floors 2..5
    for fl in range(4):
        zf = z_f2 + fl * story_h
        even = (fl % 2 == 0)

        # 1. South Wing Tips (-Y): full-bay or staggered corner-shift balconies!
        wx = -8.25 if even else -6.15
        ex = 8.25 if even else 6.15
        add_balcony(Vector((wx, -7.60, 0.0)), Vector((1, 0, 0)), Vector((0, -1, 0)), width=2.85, depth=1.45, z_floor=zf)
        add_balcony(Vector((ex, -7.60, 0.0)), Vector((1, 0, 0)), Vector((0, -1, 0)), width=2.85, depth=1.45, z_floor=zf)

        # 2. Inner Courtyard Overlooking Balconies (West & East inner courtyard faces)
        cy = -5.55 if even else -2.95
        add_balcony(
            Vector((-4.20, cy, 0.0)), Vector((0, 1, 0)), Vector((1, 0, 0)),
            width=2.55, depth=1.25, z_floor=zf, has_planter=True, has_chairs=(fl != 2),
        )
        add_balcony(
            Vector((4.20, cy, 0.0)), Vector((0, -1, 0)), Vector((-1, 0, 0)),
            width=2.55, depth=1.25, z_floor=zf, has_planter=(fl != 1), has_chairs=True,
        )

        # 3. West (-X) & East (+X) Street Elevation Staggered Projecting Balconies
        sy_w = -4.20 if even else 2.20
        sy_e = 2.20 if even else -4.20
        add_balcony(Vector((-10.20, sy_w, 0.0)), Vector((0, -1, 0)), Vector((-1, 0, 0)), width=2.95, depth=1.35, z_floor=zf)
        add_balcony(Vector((10.20, sy_e, 0.0)), Vector((0, 1, 0)), Vector((1, 0, 0)), width=2.95, depth=1.35, z_floor=zf)

    return sub.build_object()


def build_08_interior_apartments_and_staircores(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("08_Interior_Apartments_And_StairCores")

    # 1. Ground Floor Interior Fit-Out (Z = 0.17..4.05m)
    # West Wing: Linden Coffee & Co-Work oak floor, espresso counter, warm ceiling soffit
    sub.add_box((-9.82, -7.22, 0.17), (-4.58, 7.22, 0.24), m["oak_floor"])
    # East Wing: Fitness/Studio floor (excluding garage ramp bay y > 2.45!)
    sub.add_box((4.58, -7.22, 0.17), (9.82, 2.45, 0.24), m["oak_floor"])
    # Central Spine Lobby floor
    sub.add_box((-4.58, 1.54, 0.17), (4.58, 7.22, 0.24), m["courtyard_slate"], uv_scale=2.2)

    # Espresso bar counter + shelving inside West Corner Cafe
    sub.add_box((-8.90, -5.20, 0.24), (-6.10, -4.35, 1.12), m["cedar"], bevel=0.015)
    sub.add_box((-8.95, -5.25, 1.12), (-6.05, -4.30, 1.18), m["board_concrete"], bevel=0.01)
    # Warm glowing ground-floor ceiling luminaire panels
    sub.add_box((-9.10, -6.60, 3.88), (-5.20, -2.20, 3.94), m["emit_lobby"])
    sub.add_box((-3.40, 1.90, 3.88), (3.40, 5.80, 3.94), m["emit_lobby"])
    sub.add_box((5.20, -6.60, 3.88), (9.10, 1.60, 3.94), m["emit_apt_warm"])

    # 2. Upper Apartment Concrete Floor Plates, Partition Walls & Warm Ceiling Panels (Floors 2..6)
    z_f2 = 4.26
    story_h = (17.20 - z_f2) / 4.0
    floor_zs = [z_f2 + fl * story_h for fl in range(5)]  # 4.26, 7.495, 10.73, 13.965, 17.20

    for fi, zf in enumerate(floor_zs):
        is_pent = (fi == 4)
        y_south = -5.04 if is_pent else -7.24
        ceil_z = (20.32 if is_pent else zf + story_h - 0.14)

        # U-shaped apartment floor slab
        sub.add_box((-9.84, y_south, zf - 0.16), (-4.56, 7.24, zf), m["oak_floor"])
        sub.add_box((4.56, y_south, zf - 0.16), (9.84, 7.24, zf), m["oak_floor"])
        sub.add_box((-4.56, 1.56, zf - 0.16), (4.56, 7.24, zf), m["oak_floor"])

        # Apartment demising partition walls (preventing empty see-through shells!)
        for py in (-2.20, 2.40):
            if py > y_south + 1.0:
                sub.add_box((-9.80, py - 0.09, zf), (-4.60, py + 0.09, ceil_z), m["plaster_warm"])
                sub.add_box((4.60, py - 0.09, zf), (9.80, py + 0.09, ceil_z), m["plaster_warm"])
        for px in (-1.45, 1.45):
            sub.add_box((px - 0.09, 1.58, zf), (px + 0.09, 7.20, ceil_z), m["plaster_warm"])

        # Varied warm/soft glowing apartment ceiling soffits for realistic parallax depth
        w_mat_l = m["emit_apt_warm"] if (fi % 2 == 0) else m["emit_apt_soft"]
        w_mat_r = m["emit_apt_soft"] if (fi % 2 == 0) else m["emit_apt_warm"]
        sub.add_box((-9.20, y_south + 0.60, ceil_z - 0.05), (-5.10, -2.50, ceil_z), w_mat_l)
        sub.add_box((-9.20, -1.80, ceil_z - 0.05), (-5.10, 6.60, ceil_z), w_mat_r)
        sub.add_box((5.10, y_south + 0.60, ceil_z - 0.05), (9.20, -2.50, ceil_z), w_mat_r)
        sub.add_box((5.10, -1.80, ceil_z - 0.05), (9.20, 6.60, ceil_z), w_mat_l)

    # 3. Visible Concrete Scissor Stair Flights & Glowing Landings inside Glazed Central Stair Spine!
    stair_zs = [0.24] + floor_zs + [20.48]
    for si in range(len(stair_zs) - 1):
        za, zb = stair_zs[si], stair_zs[si + 1]
        zm = 0.5 * (za + zb)
        # Intermediate half-landing visible right behind the courtyard curtain wall (y in [1.58, 2.55])
        sub.add_box((-1.30, 1.58, zm - 0.10), (1.30, 2.55, zm + 0.04), m["board_concrete"])
        # Sloped stair flights ascending left and right
        sub.add_prism(
            [(2.50, za), (4.30, zm), (4.30, zm - 0.16), (2.50, za - 0.16)],
            origin=Vector((-1.15, 0.0, 0.0)),
            axis_u=Vector((0.0, 1.0, 0.0)),
            axis_v=Vector((0.0, 0.0, 1.0)),
            axis_w=Vector((1.0, 0.0, 0.0)),
            length=0.95,
            mat=m["board_concrete"],
        )
        sub.add_prism(
            [(4.30, zm), (2.50, zb), (2.50, zb - 0.16), (4.30, zm - 0.16)],
            origin=Vector((0.20, 0.0, 0.0)),
            axis_u=Vector((0.0, 1.0, 0.0)),
            axis_v=Vector((0.0, 0.0, 1.0)),
            axis_w=Vector((1.0, 0.0, 0.0)),
            length=0.95,
            mat=m["board_concrete"],
        )
        # Warm vertical LED wall-washer strip inside stairwell
        sub.add_box((-0.95, 2.48, za + 0.25), (0.95, 2.54, za + 0.34), m["emit_lobby"])

    return sub.build_object()


def build_09_penthouse_setback_and_parapet_coping(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("09_Penthouse_Setback_And_Parapet_Coping")

    # 1. 6th-Floor Wrap-Around Penthouse Setback Terraces (West & East South tips: y in [-7.60, -5.40], z = 17.20m)
    for sgn, x0, x1 in [(-1.0, -10.20, -4.20), (1.0, 4.20, 10.20)]:
        # Pedestal slate terrace deck + bronze perimeter fascia
        sub.add_box((x0, -7.60, 17.18), (x1, -5.38, 17.28), m["bronze_dark"], bevel=0.008)
        sub.add_box((x0 + 0.14, -7.46, 17.26), (x1 - 0.14, -5.40, 17.32), m["courtyard_slate"], uv_scale=2.0)

        # Frameless Laminated Glass Parapet Balustrade (z = 17.28..18.38m) + Stainless Handrail
        sub.add_box((x0 + 0.08, -7.54, 17.28), (x1 - 0.08, -7.50, 18.36), m["glass_balustrade"])
        sub.add_box((x0 + 0.08, -7.52, 17.28), (x0 + 0.12, -5.40, 18.36), m["glass_balustrade"])
        sub.add_box((x1 - 0.12, -7.52, 17.28), (x1 - 0.08, -5.40, 18.36), m["glass_balustrade"])
        sub.add_pipe_run(
            [
                (x0 + 0.10, -5.40, 18.38),
                (x0 + 0.10, -7.52, 18.38),
                (x1 - 0.10, -7.52, 18.38),
                (x1 - 0.10, -5.40, 18.38),
            ],
            radius=0.025,
            mat=m["stainless"],
            segments=8,
        )

        # Corten steel corner planter beds + penthouse terrace shrubs + lounge seating
        cx = 0.5 * (x0 + x1)
        sub.add_box((x0 + 0.22, -7.40, 17.32), (x0 + 1.85, -6.85, 17.78), m["corten"], bevel=0.01)
        sub.add_oriented_box((x0 + 1.03, -7.12, 17.92), (1.45, 0.44, 0.38), mat=m["foliage_shrub"], bevel=0.12)
        sub.add_box((x1 - 1.85, -7.40, 17.32), (x1 - 0.22, -6.85, 17.78), m["corten"], bevel=0.01)
        sub.add_oriented_box((x1 - 1.03, -7.12, 17.92), (1.45, 0.44, 0.38), mat=m["foliage_shrub"], bevel=0.12)
        # Penthouse outdoor sofa & cedar coffee table
        sub.add_box((cx - 0.95, -6.65, 17.32), (cx + 0.95, -5.95, 17.72), m["cushion_sage"], bevel=0.04)
        sub.add_box((cx - 0.55, -7.18, 17.32), (cx + 0.55, -6.78, 17.56), m["cedar"], bevel=0.01)

    # 2. Main Roof Deck TPO Membrane (recessed at Z = 20.45m) + Perimeter Parapet Wall & Bronze Coping (Z = 20.45..21.12m)
    sub.add_box((-9.88, -5.08, 20.30), (-4.52, 7.28, 20.48), m["tpo_roof"], uv_scale=3.0)
    sub.add_box((4.52, -5.08, 20.30), (9.88, 7.28, 20.48), m["tpo_roof"], uv_scale=3.0)
    sub.add_box((-4.52, 1.52, 20.30), (4.52, 7.28, 20.48), m["tpo_roof"], uv_scale=3.0)

    # Perimeter Parapet Walls (0.60m above roof deck: Z = 20.45..21.05m) + Overhanging Dark-Bronze Coping Cap (21.05..21.13m)
    parapet_runs = [
        ((-10.20, -5.40), (-4.20, -5.08)),
        ((-4.52, -5.08), (-4.20, 1.52)),
        ((-4.20, 1.20), (4.20, 1.52)),
        ((4.20, -5.08), (4.52, 1.52)),
        ((4.20, -5.40), (10.20, -5.08)),
        ((9.88, -5.08), (10.20, 7.60)),
        ((-10.20, 7.28), (9.88, 7.60)),
        ((-10.20, -5.08), (-9.88, 7.28)),
    ]
    for (x0, y0), (x1, y1) in parapet_runs:
        sub.add_box((x0, y0, 20.45), (x1, y1, 21.05), m["fiber_charcoal"])
        sub.add_box((x0 - 0.04, y0 - 0.04, 21.05), (x1 + 0.04, y1 + 0.04, 21.13), m["bronze_dark"], bevel=0.01)

    return sub.build_object()


def build_10_intensive_greenroof_and_pergola(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("10_Intensive_GreenRoof_And_Pergola")

    zr = 20.48

    # 1. West Wing Intensive Sedum Green-Roof Beds & Communal Cedar/Slate Amenity Deck
    # Slate amenity deck under pergola (x in [-9.40, -5.00], y in [-2.60, +3.20])
    sub.add_box((-9.45, -2.65, zr), (-4.95, 3.25, zr + 0.08), m["courtyard_slate"], uv_scale=2.2)

    # Three Lush Intensive Sedum & Ornamental Grass Beds in Corten Steel Raised Perimeter Edging!
    sedum_beds = [
        (-9.55, -4.80, -4.85, -2.80),
        (-9.55, 3.40, -4.85, 6.95),
        (4.85, -4.80, 9.55, -2.20),
    ]
    rim_t = 0.09
    for x0, y0, x1, y1 in sedum_beds:
        # 4 Corten perimeter edging walls (zr .. zr + 0.36) framing recessed lush Sedum mat at zr + 0.31!
        sub.add_box((x0, y0, zr), (x1, y0 + rim_t, zr + 0.36), m["corten"], bevel=0.01)
        sub.add_box((x0, y1 - rim_t, zr), (x1, y1, zr + 0.36), m["corten"], bevel=0.01)
        sub.add_box((x0, y0 + rim_t, zr), (x0 + rim_t, y1 - rim_t, zr + 0.36), m["corten"], bevel=0.01)
        sub.add_box((x1 - rim_t, y0 + rim_t, zr), (x1, y1 - rim_t, zr + 0.36), m["corten"], bevel=0.01)
        sub.add_box((x0 + rim_t, y0 + rim_t, zr), (x1 - rim_t, y1 - rim_t, zr + 0.31), m["sedum"], uv_scale=2.2)
        # 3D ornamental grass & shrub clusters
        for gx in (x0 + 0.85, 0.5 * (x0 + x1), x1 - 0.85):
            sub.add_oriented_box(
                (gx, 0.5 * (y0 + y1), zr + 0.49),
                (0.78, 0.72, 0.42),
                mat=m["foliage_shrub"],
                yaw=gx * 0.4,
                bevel=0.14,
            )

    # 2. Architectural Dark-Bronze Steel & Oiled Cedar Louvered Shade Pergola (x in [-9.20, -5.20], y in [-2.30, +2.90])
    px0, px1, py0, py1, pz_top = -9.15, -5.25, -2.25, 2.85, zr + 2.58
    for px in (px0, px1):
        for py in (py0, 0.30, py1):
            sub.add_box((px - 0.07, py - 0.07, zr + 0.08), (px + 0.07, py + 0.07, pz_top), m["bronze_dark"], bevel=0.008)
    # Perimeter steel header beams
    sub.add_box((px0 - 0.10, py0 - 0.10, pz_top - 0.16), (px1 + 0.10, py0 + 0.08, pz_top), m["bronze_dark"])
    sub.add_box((px0 - 0.10, py1 - 0.08, pz_top - 0.16), (px1 + 0.10, py1 + 0.10, pz_top), m["bronze_dark"])
    sub.add_box((px0 - 0.10, py0, pz_top - 0.16), (px0 + 0.08, py1, pz_top), m["bronze_dark"])
    sub.add_box((px1 - 0.08, py0, pz_top - 0.16), (px1 + 0.10, py1, pz_top), m["bronze_dark"])
    # 13 Oiled Western Red Cedar shade louver rafters + 2 warm linear LED festoon bars
    for i in range(13):
        ly = py0 + 0.25 + i * ((py1 - py0 - 0.50) / 12.0)
        sub.add_box((px0 + 0.06, ly - 0.035, pz_top - 0.14), (px1 - 0.06, ly + 0.035, pz_top + 0.03), m["cedar"])
    for lx in (-8.10, -6.30):
        sub.add_box((lx - 0.025, py0 + 0.40, pz_top - 0.18), (lx + 0.025, py1 - 0.40, pz_top - 0.14), m["emit_led_strip"])

    # Communal Cedar Dining Table, Benches & Brushed-Stainless Outdoor BBQ Counter under Pergola
    sub.add_box((-8.15, -1.35, zr + 0.78), (-6.25, 1.35, zr + 0.85), m["cedar"], bevel=0.01)
    for ty in (-1.05, 1.05):
        sub.add_box((-7.95, ty - 0.05, zr + 0.08), (-6.45, ty + 0.05, zr + 0.78), m["bronze_dark"])
    for bx in (-8.65, -5.75):
        sub.add_box((bx - 0.20, -1.25, zr + 0.46), (bx + 0.20, 1.25, zr + 0.52), m["cedar"], bevel=0.008)
        sub.add_box((bx - 0.16, -1.05, zr + 0.08), (bx + 0.16, 1.05, zr + 0.46), m["bronze_dark"])
    # Stainless BBQ grill counter at North end of deck
    sub.add_box((-8.60, 2.05, zr + 0.08), (-6.40, 2.72, zr + 0.96), m["board_concrete"], bevel=0.01)
    sub.add_box((-7.85, 2.12, zr + 0.96), (-7.05, 2.66, zr + 1.18), m["stainless"], bevel=0.015)

    # 3. Central Elevator & Stair Overrun Penthouse Bulkhead (x in [-2.35, +2.35], y in [1.85, 5.65], Z = 20.48..23.22m)
    ph_z1 = 23.12
    sub.add_box((-2.35, 1.85, zr), (2.35, 5.65, ph_z1), m["fiber_charcoal"], bevel=0.012)
    # Warm cedar accent band & standing-seam dark-bronze sloped cap roof
    sub.add_box((-2.38, 1.82, zr + 1.95), (2.38, 5.68, ph_z1), m["cedar"], uv_scale=1.6)
    sub.add_box((-2.50, 1.70, ph_z1), (2.50, 5.80, ph_z1 + 0.12), m["bronze_dark"], bevel=0.015)
    # Hollow-metal roof access door facing West amenity deck + threshold step + bulkhead sconce
    sub.add_box((-2.40, 2.55, zr + 0.12), (-2.33, 3.50, zr + 2.18), m["steel_galv"], bevel=0.008)
    sub.add_box((-2.72, 2.45, zr), (-2.35, 3.60, zr + 0.12), m["granite"])
    sub.add_box((-2.44, 3.70, zr + 1.85), (-2.35, 3.88, zr + 2.04), m["emit_lobby"])
    # Copper lightning arrestor rod on penthouse peak (Z = 23.24..23.85m)
    sub.add_cylinder((0.0, 3.75, ph_z1 + 0.12), (0.0, 3.75, 23.85), radius=0.018, mat=m["copper"], segments=8)

    return sub.build_object()


def build_11_rooftop_vrf_heatpumps_and_solar(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("11_Rooftop_VRF_HeatPumps_And_Solar")

    zr = 20.48

    # 1. EPDM Rubber Maintenance Walkway Pads connecting Penthouse to East VRF Yard
    sub.add_box((-4.95, 2.70, zr), (-2.72, 3.45, zr + 0.025), m["epdm_black"])
    sub.add_box((2.35, 2.70, zr), (6.20, 3.45, zr + 0.025), m["epdm_black"])
    sub.add_box((5.45, -1.60, zr), (6.20, 6.20, zr + 0.025), m["epdm_black"])

    # 2. Acoustic Louvered Mechanical Screen around East VRF Heat-Pump Yard (x in [5.10, 9.45], y in [-1.40, +6.40])
    sub.add_box((5.10, -1.45, zr + 0.15), (9.45, -1.35, zr + 1.85), m["louver_mech"], uv_scale=1.2)
    sub.add_box((5.10, -1.45, zr + 0.15), (5.20, 2.55, zr + 1.85), m["louver_mech"], uv_scale=1.2)
    sub.add_box((5.10, 3.60, zr + 0.15), (5.20, 6.40, zr + 1.85), m["louver_mech"], uv_scale=1.2)
    for sx, sy in [(5.15, -1.40), (9.40, -1.40), (5.15, 2.50), (5.15, 3.65), (5.15, 6.35)]:
        sub.add_box((sx - 0.05, sy - 0.05, zr), (sx + 0.05, sy + 0.05, zr + 1.90), m["bronze_dark"])

    # 3. Bank of 6 Centralized Air-Source VRF Heat-Pump Condensers on Vibration Steel Dunnage Rails
    for rx in (6.75, 8.35):
        sub.add_box((rx - 0.52, -0.80, zr), (rx - 0.42, 5.70, zr + 0.18), m["steel_galv"])
        sub.add_box((rx + 0.42, -0.80, zr), (rx + 0.52, 5.70, zr + 0.18), m["steel_galv"])

        for hy in (0.10, 2.40, 4.70):
            # VRF tall twin-coil cabinet + dark louvered intake + top axial fan shroud + 5-blade fan
            sub.add_box((rx - 0.48, hy - 0.62, zr + 0.18), (rx + 0.48, hy + 0.62, zr + 1.62), m["hvac_cabinet"], bevel=0.015)
            sub.add_box((rx - 0.50, hy - 0.52, zr + 0.28), (rx + 0.50, hy + 0.52, zr + 1.32), m["louver_mech"], uv_scale=0.8)
            sub.add_cylinder((rx, hy, zr + 1.62), (rx, hy, zr + 1.74), radius=0.40, mat=m["bronze_dark"], segments=16)
            sub.add_cylinder((rx, hy, zr + 1.60), (rx, hy, zr + 1.71), radius=0.10, mat=m["stainless"], segments=10)
            for bi in range(5):
                ang = bi * (2.0 * math.pi / 5.0) + rx
                bx = rx + math.cos(ang) * 0.22
                by = hy + math.sin(ang) * 0.22
                sub.add_oriented_box((bx, by, zr + 1.68), (0.24, 0.09, 0.016), mat=m["steel_galv"], yaw=ang + 0.3)

    # Insulated Black EPDM Refrigerant Manifold Piping + Roof Pipe Portal ("Doghouse")
    sub.add_box((7.15, 5.85, zr), (7.95, 6.55, zr + 0.92), m["steel_galv"], bevel=0.01)
    for px in (7.40, 7.70):
        sub.add_pipe_run(
            [(px, 0.10, zr + 0.42), (px, 6.15, zr + 0.42), (px, 6.15, zr + 0.72)],
            radius=0.042,
            mat=m["epdm_black"],
            segments=10,
        )

    # Energy Recovery Ventilator (ERV) Fresh-Air Unit with Intake/Exhaust Weather Hoods
    sub.add_box((2.75, 4.10, zr), (4.55, 6.25, zr + 0.22), m["steel_galv"])
    sub.add_box((2.82, 4.18, zr + 0.22), (4.48, 6.18, zr + 1.48), m["hvac_cabinet"], bevel=0.02)
    sub.add_box((2.45, 4.45, zr + 0.85), (2.82, 5.05, zr + 1.35), m["steel_galv"], bevel=0.01)
    sub.add_box((4.48, 5.25, zr + 0.85), (4.85, 5.85, zr + 1.35), m["steel_galv"], bevel=0.01)

    # 4. 8 South-Tilted Monocrystalline Solar PV Panels (4 above Penthouse roof + 4 on Spine North Zone)
    tilt = math.radians(18.0)
    rot_pv = Matrix.Rotation(tilt, 3, "X")  # Tilts normal toward -Y (South sun!)
    # Row A: 4 PV modules on Penthouse roof (Z = 23.38m)
    for sx in (-1.80, -0.60, 0.60, 1.80):
        for lx in (-0.42, 0.42):
            sub.add_cylinder((sx + lx, 3.15, 23.24), (sx + lx, 3.15, 23.42), radius=0.022, mat=m["steel_galv"], segments=8)
            sub.add_cylinder((sx + lx, 4.45, 23.24), (sx + lx, 4.45, 23.82), radius=0.022, mat=m["steel_galv"], segments=8)
        sub.add_oriented_box((sx, 3.80, 23.62), (1.08, 1.65, 0.042), mat=m["bronze_dark"], rot_matrix=rot_pv)
        sub.add_oriented_box(
            (sx, 3.80, 23.645), (1.02, 1.58, 0.015), mat=m["solar_pv"], rot_matrix=rot_pv, fit_uv_top=True
        )

    # Row B: 4 PV modules on North-West Spine Roof (x in [-4.4, -2.6] & [-2.2, +2.2], y = 6.35)
    for sx in (-3.65, -1.25, 0.05, 1.35):
        sub.add_cylinder((sx, 5.95, zr), (sx, 5.95, zr + 0.24), radius=0.024, mat=m["steel_galv"], segments=8)
        sub.add_cylinder((sx, 6.85, zr), (sx, 6.85, zr + 0.54), radius=0.024, mat=m["steel_galv"], segments=8)
        sub.add_oriented_box((sx, 6.40, zr + 0.40), (1.12, 1.32, 0.040), mat=m["bronze_dark"], rot_matrix=rot_pv)
        sub.add_oriented_box(
            (sx, 6.40, zr + 0.425), (1.06, 1.26, 0.015), mat=m["solar_pv"], rot_matrix=rot_pv, fit_uv_top=True
        )

    # Plumbing cast-iron soil vent stacks with EPDM flashing boots
    for vx, vy in [(-4.10, 4.80), (4.10, 2.20), (8.90, 6.60)]:
        sub.add_cylinder((vx, vy, zr), (vx, vy, zr + 0.16), radius=0.095, mat=m["epdm_black"], segments=10)
        sub.add_cylinder((vx, vy, zr + 0.14), (vx, vy, zr + 0.86), radius=0.055, mat=m["fiber_charcoal"], segments=10)

    return sub.build_object()


def build_12_rear_service_meters_refuse_and_fdc(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sub = SubsystemMesh("12_Rear_Service_Meters_Refuse_And_FDC")

    # 1. Rear Service Doors (+Y wall at y = 7.60m): Electric Meter Room Double Louvered Doors & Stair Exit Door
    # Note: Seg 7 runs x: +9.80 -> -9.80, so u in [6.20, 8.20] is x in [1.60, 3.60]; u in [9.30, 10.30] is x in [-0.50, +0.50]
    sub.add_box((1.62, 7.42, 0.16), (3.58, 7.56, 2.54), m["louver_mech"], uv_scale=0.9)
    sub.add_box((2.57, 7.40, 0.16), (2.63, 7.60, 2.54), m["bronze_dark"])
    sub.add_box((-0.48, 7.42, 0.16), (0.48, 7.56, 2.54), m["steel_galv"], bevel=0.008)
    # LED wall-pack security sconces above rear doors
    for lx in (0.0, 2.60):
        sub.add_box((lx - 0.16, 7.60, 2.75), (lx + 0.16, 7.74, 2.92), m["bronze_dark"], bevel=0.008)
        sub.add_box((lx - 0.13, 7.62, 2.72), (lx + 0.13, 7.72, 2.75), m["emit_lobby"])

    # Rear West Clerestory Windows (u in [13.80, 18.20] -> x in [-8.40, -4.00], z in [1.25, 3.30])
    sub.add_box((-8.40, 7.42, 1.25), (-4.00, 7.52, 3.30), m["glass_lobby"])
    for mx in (-8.40, -6.93, -5.46, -4.00):
        sub.add_box((mx - 0.03, 7.38, 1.25), (mx + 0.03, 7.58, 3.30), m["bronze_dark"])

    # 2. Architectural Cedar-Slat & Dark-Steel Enclosed Refuse / Compost / Recycling Pavilion (x in [5.40, 9.20], y in [7.75, 9.45])
    sub.add_box((5.40, 7.75, 0.16), (9.20, 9.45, 2.28), m["bronze_dark"], bevel=0.01)
    sub.add_box((5.46, 7.78, 0.24), (9.14, 9.48, 2.18), m["cedar"], uv_scale=1.5)
    sub.add_box((5.34, 7.70, 2.28), (9.26, 9.52, 2.36), m["steel_galv"], bevel=0.01)
    # Double gate latches & stainless handles facing +Y lane
    for gx in (7.18, 7.42):
        sub.add_cylinder((gx, 9.51, 0.95), (gx, 9.51, 1.32), radius=0.016, mat=m["stainless"], segments=8)

    # 3. Multi-Gang Smart Electric Meter Bank + Rigid Conduit Mast (x in [-2.95, -1.35], y = 7.62)
    sub.add_box((-2.95, 7.60, 1.15), (-1.35, 7.76, 1.92), m["steel_galv"], bevel=0.01)
    for mx in (-2.70, -2.35, -2.00, -1.65):
        for mz in (1.35, 1.70):
            sub.add_cylinder((mx, 7.76, mz), (mx, 7.85, mz), radius=0.095, mat=m["glass_lobby"], segments=12)
            sub.add_cylinder((mx, 7.75, mz), (mx, 7.78, mz), radius=0.105, mat=m["stainless"], segments=12)
    sub.add_pipe_run([(-1.45, 7.68, 0.16), (-1.45, 7.68, 4.10)], radius=0.032, mat=m["steel_galv"], segments=8)

    # 4. Polished Brass Siamese Fire Department Connection (FDC) + Auto-Sprinkler Plaque + Alarm Strobe
    # Placed prominently near the +X/-Y street-service corner (x = 10.22, y = -7.05) AND rear service wall!
    sub.add_pipe_run([(10.18, -6.92, 0.96), (10.42, -6.92, 0.96)], radius=0.048, mat=m["brass"], segments=10)
    for dy in (-0.11, 0.11):
        sub.add_cylinder((10.38, -6.92 + dy, 0.96), (10.50, -6.92 + dy, 1.02), radius=0.044, mat=m["brass"], segments=10)
        sub.add_cylinder((10.49, -6.92 + dy, 1.01), (10.53, -6.92 + dy, 1.03), radius=0.052, mat=m["fire_red"], segments=10)
    sub.add_oriented_box(
        (10.23, -6.92, 1.38), (0.48, 0.025, 0.24), mat=m["sign_fdc"], yaw=math.pi * 0.5, fit_uv_front=True
    )
    # Red fire alarm gong bell above FDC
    sub.add_cylinder((10.22, -6.92, 2.35), (10.28, -6.92, 2.35), radius=0.12, mat=m["fire_red"], segments=14)

    # 5. Through-Parapet Stormwater Scuppers, Collector Leader Heads & Strapped Galvanized Downspouts (+Y rear wall)
    for dx in (-9.35, -3.65, 3.85, 9.35):
        # Collector leader box at Z = 20.15m
        sub.add_box((dx - 0.16, 7.60, 20.05), (dx + 0.16, 7.84, 20.38), m["bronze_dark"], bevel=0.008)
        # Full-height downspout pipe to cast-iron boot at Z = 0.16m
        sub.add_cylinder((dx, 7.70, 0.95), (dx, 7.70, 20.05), radius=0.052, mat=m["bronze_dark"], segments=10)
        sub.add_cylinder((dx, 7.70, 0.16), (dx, 7.70, 0.95), radius=0.064, mat=m["fiber_charcoal"], segments=10)
        for sz in range(2, 20, 3):
            sub.add_box((dx - 0.09, 7.60, float(sz) - 0.02), (dx + 0.09, 7.77, float(sz) + 0.02), m["stainless"])

    return sub.build_object()


# ==============================================================================
# LIGHTING RIG, SCENE ASSEMBLY & CLI ENTRYPOINT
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
    world = bpy.data.worlds.new("World_Linden_Daylight")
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

    # Primary Golden-Morning Sun Lamp + Soft Courtyard Bounce Area Light
    sun_data = bpy.data.lights.new("Sun_Main", type="SUN")
    sun_data.energy = 3.15
    sun_data.angle = math.radians(1.2)
    sun_data.color = (1.0, 0.94, 0.85)
    sun_obj = bpy.data.objects.new("Sun_Main", sun_data)
    bpy.context.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(56.0), math.radians(14.0), math.radians(36.0))

    fill_data = bpy.data.lights.new("Area_Courtyard_Fill", type="AREA")
    fill_data.energy = 420.0
    fill_data.size = 12.0
    fill_data.color = (0.86, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("Area_Courtyard_Fill", fill_data)
    bpy.context.collection.objects.link(fill_obj)
    fill_obj.location = (-16.0, -18.0, 18.0)
    fill_obj.rotation_euler = (math.radians(58.0), 0.0, math.radians(-35.0))


def build_linden_courtyard_flats() -> list[bpy.types.Object]:
    clear_scene()
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    _, m = build_materials(tex_dir)

    objs = [
        build_01_streetscape_courtyard_and_bikes(m),
        build_02_boardformed_concrete_podium(m),
        build_03_lobby_packageroom_and_cafe(m),
        build_04_underground_garage_portal_and_ramp(m),
        build_05_terracotta_and_charcoal_rainscreen(m),
        build_06_floortoceiling_windows_and_louvers(m),
        build_07_cantilevered_balconies_and_cedar_soffits(m),
        build_08_interior_apartments_and_staircores(m),
        build_09_penthouse_setback_and_parapet_coping(m),
        build_10_intensive_greenroof_and_pergola(m),
        build_11_rooftop_vrf_heatpumps_and_solar(m),
        build_12_rear_service_meters_refuse_and_fdc(m),
    ]

    setup_daylight_and_render_settings()
    return objs


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Building 03: The Linden Courtyard Flats")
    p.add_argument("--export-blend", type=str, default="", help="Save packed .blend to path")
    p.add_argument("--export-glb", type=str, default="", help="Export glTF 2.0 .glb to path")
    return p.parse_args(argv)


def main() -> None:
    args = parse_args()
    objs = build_linden_courtyard_flats()
    print(f"[bldg_03_linden_courtyard] Built {len(objs)} architectural subsystems.")

    if args.export_blend:
        blend_path = Path(args.export_blend).resolve()
        blend_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
        print(f"[bldg_03_linden_courtyard] Saved packed blend -> {blend_path}")

    if args.export_glb:
        glb_path = Path(args.export_glb).resolve()
        glb_path.parent.mkdir(parents=True, exist_ok=True)
        # Select only the 12 mesh subsystems for clean glTF export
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
        print(f"[bldg_03_linden_courtyard] Exported GLB -> {glb_path}")


if __name__ == "__main__":
    main()
