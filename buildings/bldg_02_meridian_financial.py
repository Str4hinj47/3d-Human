"""Building 02: The Meridian Financial Center (200 Meridian Plaza)
Class-A Curtain-Wall Corporate & Financial Office Tower (12 Stories + Mechanical Crown).

Coordinate & Export Standard:
  - Primary Civic Plaza & Colonnade Frontage: -Y (Meridian Avenue, Azimuth = 0°)
  - Secondary Retail Bank & Colonnade Street: +X (Exchange Street, Azimuth = +90°)
  - Rear Truck Loading Bay & Service Alley:   +Y (Azimuth = 180°)
  - Side Transformer & Generator Apron:       -X (Azimuth = -90°)
  - Ground Base Datum:                        Z = 0.000 m exact (curb/street bed)
  - Overall Dimensions:                       ~29.0 m (W) x 25.0 m (D) x 54.85 m (H)

12 Real-World Architectural & MEP Subsystems:
  01_Plaza_Curbs_And_Monument
  02_Travertine_Colonnade_Podium
  03_Revolving_Doors_And_Bank_Portal
  04_Tower_Core_Slabs_And_Lobby_Interior
  05_Unitized_Curtain_Wall_Spandrels
  06_Curtain_Wall_Mullions_And_Glazing
  07_Setback_Sky_Terrace_Floor08
  08_Illuminated_Crown_And_Louver_Screen
  09_CoolRoof_Core_Penthouse_And_BMU
  10_Cooling_Towers_And_Chilled_Water_Plant
  11_Rear_Loading_Dock_And_Generator
  12_Fire_LifeSafety_And_Utility_Vaults
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent
for p in (str(REPO_ROOT), str(THIS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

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

# ---------------------------------------------------------------------------
# Master Dimensional & Datum Constants (1 BU = 1.000 Meter)
# ---------------------------------------------------------------------------
LOT_X0, LOT_X1 = -14.00, 14.00   # 28.00 m lot width
LOT_Y0, LOT_Y1 = -12.00, 12.00   # 24.00 m lot depth
PLAZA_Z = 0.160                  # Finished granite/slate plaza elevation

# Podium & Colonnade Envelope (Z = 0.16m .. 8.55m)
POD_X0, POD_X1 = -10.80, 10.80   # 21.60 m (3 x 7.20m structural grid)
POD_Y0, POD_Y1 = -8.40, 8.80     # 17.20 m podium outer line
LOBBY_GLZ_Y0 = -6.20             # 2.20 m deep front colonnade arcade (-Y)
LOBBY_GLZ_X1 = 8.90              # 1.90 m deep side colonnade arcade (+X)

Z_LOBBY_MEZZ = 4.65              # Mezzanine gallery bridge
Z_COLONNADE_SOFFIT = 7.42        # Slatted timber colonnade ceiling
Z_PODIUM_TOP = 8.55              # Top of podium entablature

# Tower Shaft Elevations (3.80 m typical Class-A floor-to-floor)
FLOOR_H = 3.80
# Lower Tower: Floors 3, 4, 5, 6, 7 (5 floors -> Z = 8.55 .. 27.55m)
Z_LOWER_FLOORS = [Z_PODIUM_TOP + i * FLOOR_H for i in range(5)]  # 8.55, 12.35, 16.15, 19.95, 23.75
Z_SETBACK_F8 = Z_PODIUM_TOP + 5 * FLOOR_H                        # 27.55 m (8th-floor sky terrace!)

# Floor 8 + Mid-Tower Outrigger Mechanical Louver Band
Z_F8_TOP = Z_SETBACK_F8 + 3.70                                   # 31.25 m
Z_MECH_BAND_TOP = Z_F8_TOP + 1.35                                # 32.60 m

# Upper Tower: Floors 9, 10, 11, 12 (4 floors -> Z = 32.60 .. 47.80m)
Z_UPPER_FLOORS = [Z_MECH_BAND_TOP + i * FLOOR_H for i in range(4)]  # 32.60, 36.40, 40.20, 44.00
Z_TOWER_ROOF_LINE = Z_MECH_BAND_TOP + 4 * FLOOR_H                   # 47.80 m

# Crown Screen, Cool-Roof Deck & Penthouse
Z_COOL_ROOF = 47.92              # Recessed TPO cool-roof membrane
Z_CROWN_TOP = 51.45              # Architectural louvered crown cornice
Z_PENTHOUSE_TOP = 52.10          # Core elevator machine room top
Z_BEACON_TIP = 54.85             # FAA obstruction beacon & lightning arrestor peak

# Tower Plan Bounds (Lower vs Upper Setback)
TWR_X0, TWR_X1 = -10.80, 10.80   # 21.60 m wide
TWR_Y0_LOW, TWR_Y1 = -8.10, 8.10 # 16.20 m deep on Floors 3..7
TWR_Y0_UP = -5.10                # 3.00 m south setback starting at Floor 8!


# ---------------------------------------------------------------------------
# PBR Material Palette for Class-A Curtain-Wall Office Tower
# ---------------------------------------------------------------------------
def build_materials(tex_dir: Path) -> dict[str, bpy.types.Material]:
    lib = ArchMaterialLibrary(tex_dir)
    mats = {
        # Custom Textured PBR Surfaces
        "travertine": lib.textured_pbr(
            "Mat_Roman_Travertine",
            "travertine_roman_albedo.png",
            "travertine_roman_normal.png",
            "travertine_roman_rough.png",
            normal_strength=0.95,
        ),
        "travertine_trim": lib.textured_pbr(
            "Mat_Travertine_Honed_Trim",
            "travertine_roman_albedo.png",
            "travertine_roman_normal.png",
            "travertine_roman_rough.png",
            normal_strength=0.55,
            tint=(1.04, 1.02, 0.99, 1.0),
        ),
        "plaza_slate": lib.textured_pbr(
            "Mat_Plaza_Flamed_Slate",
            "paver_plaza_slate_albedo.png",
            "paver_plaza_slate_normal.png",
            "paver_plaza_slate_rough.png",
            normal_strength=1.0,
        ),
        "granite_dark": lib.textured_pbr(
            "Mat_Jet_Mist_Granite",
            "granite_plinth_albedo.png",
            "granite_plinth_normal.png",
            "granite_plinth_roughness.png",
            normal_strength=0.95,
            tint=(0.78, 0.80, 0.84, 1.0),
        ),
        "concrete": lib.textured_pbr(
            "Mat_Sidewalk_Concrete",
            "concrete_sidewalk_albedo.png",
            "concrete_sidewalk_normal.png",
            "concrete_sidewalk_roughness.png",
            normal_strength=0.80,
        ),
        "tpo_roof": lib.textured_pbr(
            "Mat_TPO_CoolRoof_Membrane",
            "tpo_coolroof_albedo.png",
            "tpo_coolroof_normal.png",
            "tpo_coolroof_rough.png",
            normal_strength=0.85,
        ),
        "mech_louver": lib.textured_pbr(
            "Mat_Acoustic_Storm_Louver",
            "louver_mech_albedo.png",
            "louver_mech_normal.png",
            "louver_mech_rough.png",
            normal_strength=1.35,
            metallic=0.78,
        ),
        "solar_pv": lib.textured_pbr(
            "Mat_Solar_PV_Cells",
            "solar_pv_albedo.png",
            roughness_val=0.14,
            metallic=0.18,
        ),
        "sign_meridian": lib.textured_pbr(
            "Mat_Sign_Meridian_Tower",
            "sign_meridian_tower.png",
            roughness_val=0.26,
            metallic=0.25,
            emission_strength=0.55,
        ),
        "sign_bank": lib.textured_pbr(
            "Mat_Sign_Meridian_Bank",
            "sign_meridian_bank.png",
            roughness_val=0.28,
            metallic=0.20,
            emission_strength=0.50,
        ),
        "sign_fdc": lib.textured_pbr(
            "Mat_Sign_HighRise_FDC",
            "sign_standpipe_fdc.png",
            roughness_val=0.36,
        ),
        # Architectural Metals, Spandrels, Glazing & MEP Finishes
        "mullion_charcoal": lib.solid_pbr("Mat_CurtainWall_Charcoal_Alum", (0.10, 0.115, 0.135), roughness=0.28, metallic=0.88),
        "champagne_bronze": lib.solid_pbr("Mat_Anodized_Champagne_Bronze", (0.46, 0.38, 0.27), roughness=0.26, metallic=0.88),
        "spandrel_backpan": lib.solid_pbr("Mat_ShadowBox_Backpan_Dark", (0.045, 0.058, 0.075), roughness=0.52, metallic=0.45),
        "spandrel_glass": lib.solid_pbr("Mat_Spandrel_Frit_Glass", (0.09, 0.14, 0.19), roughness=0.06, metallic=0.35),
        "glass_vision": lib.make_arch_glass("Mat_LowE_Vision_Glass", tint=(0.52, 0.70, 0.82), roughness=0.018, alpha=0.16),
        "glass_lobby": lib.make_arch_glass("Mat_LowIron_Lobby_Glass", tint=(0.74, 0.86, 0.90), roughness=0.015, alpha=0.11),
        "glass_balustrade": lib.make_arch_glass("Mat_Laminated_Balustrade_Glass", tint=(0.66, 0.82, 0.80), roughness=0.03, alpha=0.28),
        "stainless": lib.solid_pbr("Mat_Brushed_Stainless_316", (0.74, 0.76, 0.79), roughness=0.20, metallic=0.95),
        "brass": lib.solid_pbr("Mat_Polished_Brass", (0.80, 0.60, 0.24), roughness=0.22, metallic=0.94),
        "copper": lib.solid_pbr("Mat_Copper_Conductor", (0.76, 0.40, 0.24), roughness=0.28, metallic=0.92),
        "galv_steel": lib.solid_pbr("Mat_Galvanized_Structural_Steel", (0.50, 0.53, 0.56), roughness=0.36, metallic=0.88, bump_noise_scale=35.0, bump_strength=0.04),
        "dunnage_steel": lib.solid_pbr("Mat_Painted_Steel_I_Beam", (0.18, 0.20, 0.23), roughness=0.40, metallic=0.82),
        "cooling_frp": lib.solid_pbr("Mat_CoolingTower_FRP_Gray", (0.54, 0.57, 0.59), roughness=0.42, metallic=0.22, bump_noise_scale=42.0, bump_strength=0.03),
        "cedar_soffit": lib.solid_pbr("Mat_Slatted_Cedar_Soffit", (0.42, 0.24, 0.12), roughness=0.46, bump_noise_scale=30.0, bump_strength=0.05),
        "interior_core": lib.solid_pbr("Mat_Core_Wall_WarmGray", (0.68, 0.67, 0.64), roughness=0.78, emission_color=(0.94, 0.92, 0.88), emission_strength=0.16),
        "interior_slab": lib.solid_pbr("Mat_Office_Carpet_And_Slab", (0.24, 0.26, 0.29), roughness=0.75),
        "office_ceiling_lit": lib.solid_pbr("Mat_LED_Troffer_Ceiling_3500K", (0.96, 0.95, 0.90), roughness=0.55, emission_color=(1.0, 0.94, 0.84), emission_strength=0.92),
        "office_ceiling_dim": lib.solid_pbr("Mat_Office_Ceiling_Dimmed", (0.72, 0.74, 0.76), roughness=0.70, emission_color=(0.85, 0.90, 0.96), emission_strength=0.20),
        "lobby_ceiling_warm": lib.solid_pbr("Mat_Lobby_Cove_Glow_3000K", (1.0, 0.90, 0.74), roughness=0.35, emission_color=(1.0, 0.86, 0.64), emission_strength=1.35),
        "crown_led": lib.solid_pbr("Mat_Crown_Linear_LED_3200K", (1.0, 0.92, 0.78), roughness=0.20, emission_color=(1.0, 0.88, 0.68), emission_strength=5.5),
        "faa_red_beacon": lib.solid_pbr("Mat_FAA_Obstruction_Red", (1.0, 0.12, 0.08), roughness=0.15, emission_color=(1.0, 0.08, 0.04), emission_strength=9.0),
        "roller_shade": lib.solid_pbr("Mat_Solar_Roller_Shade", (0.74, 0.75, 0.73), roughness=0.68),
        "transformer_green": lib.solid_pbr("Mat_Pad_Transformer_Green", (0.08, 0.22, 0.14), roughness=0.42, metallic=0.55),
        "safety_yellow": lib.solid_pbr("Mat_OSHA_Safety_Yellow", (0.84, 0.62, 0.06), roughness=0.40, metallic=0.15),
        "fire_red": lib.solid_pbr("Mat_Fire_Standpipe_Red", (0.70, 0.08, 0.08), roughness=0.34, metallic=0.28),
        "rubber_black": lib.solid_pbr("Mat_EPDM_Walkway_And_Bumper", (0.12, 0.13, 0.14), roughness=0.88, bump_noise_scale=75.0, bump_strength=0.06),
        "cast_iron": lib.solid_pbr("Mat_Cast_Iron_Tactile", (0.18, 0.13, 0.11), roughness=0.66, metallic=0.72),
        "foliage": lib.solid_pbr("Mat_Plaza_Foliage_Green", (0.14, 0.31, 0.13), roughness=0.72, bump_noise_scale=48.0, bump_strength=0.08),
        "foliage_bright": lib.solid_pbr("Mat_Plaza_Foliage_Sunlit", (0.20, 0.38, 0.15), roughness=0.68, bump_noise_scale=52.0, bump_strength=0.08),
        "birch_bark": lib.solid_pbr("Mat_Ornamental_Tree_Bark", (0.34, 0.30, 0.26), roughness=0.84, bump_noise_scale=35.0, bump_strength=0.10),
        "asphalt": lib.solid_pbr("Mat_Street_Asphalt_Collar", (0.13, 0.135, 0.14), roughness=0.88, bump_noise_scale=70.0, bump_strength=0.08),
    }
    return mats


# ---------------------------------------------------------------------------
# 1. Civic Plaza, Granite Curbs, Monument Pylon, Planters & Bollards (Z = 0.000m)
# ---------------------------------------------------------------------------
def build_01_plaza_and_monument(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("01_Plaza_Curbs_And_Monument")

    # Street asphalt bed starting at exact Z = 0.000 m
    sm.add_box((LOT_X0 - 0.50, LOT_Y0 - 0.50, 0.000), (LOT_X1 + 0.50, LOT_Y1 + 0.50, 0.035), mats["asphalt"], uv_scale=3.0)

    # Flamed Slate Civic Plaza Deck (-Y & +X) + Concrete Service Apron (+Y & -X)
    # Leave corner cutout at (+X, -Y) for sloped ADA curb ramp
    sm.add_box((LOT_X0 + 0.18, LOT_Y0 + 0.18, 0.000), (LOT_X1 - 2.10, 4.00, PLAZA_Z), mats["plaza_slate"], bevel=0.008, uv_scale=3.0)
    sm.add_box((LOT_X1 - 2.10, LOT_Y0 + 2.10, 0.000), (LOT_X1 - 0.18, 4.00, PLAZA_Z), mats["plaza_slate"], bevel=0.008, uv_scale=3.0)
    sm.add_box((LOT_X0 + 0.18, 4.00, 0.000), (LOT_X1 - 0.18, LOT_Y1 - 0.18, PLAZA_Z), mats["concrete"], bevel=0.008, uv_scale=3.0)

    # Corner ADA Curb Ramp + Cast-Iron Truncated-Dome Tactile Plate at (+X, -Y)
    sm.add_box((LOT_X1 - 2.10, LOT_Y0 + 0.18, 0.000), (LOT_X1 - 0.18, LOT_Y0 + 2.10, 0.068), mats["concrete"], uv_scale=3.0)
    plate_c = Vector((LOT_X1 - 1.05, LOT_Y0 + 0.85, 0.075))
    sm.add_oriented_box(plate_c, (1.20, 0.60, 0.016), mats["cast_iron"], yaw=math.radians(45.0), bevel=0.003)
    for ix in range(-4, 5):
        for iy in range(-2, 3):
            off = Matrix.Rotation(math.radians(45.0), 3, "Z") @ Vector((ix * 0.11, iy * 0.11, 0.0))
            pd = plate_c + off
            sm.add_cylinder((pd.x, pd.y, 0.082), (pd.x, pd.y, 0.092), 0.018, mats["cast_iron"], segments=8)

    # Segmented Granite Street Curbs along -Y (Meridian Ave) and +X (Exchange St)
    curb_w = 0.18
    x_c = LOT_X0
    while x_c < LOT_X1 - 2.12:
        xn = min(x_c + 1.24, LOT_X1 - 2.12)
        sm.add_box((x_c, LOT_Y0, 0.000), (xn, LOT_Y0 + curb_w, PLAZA_Z + 0.012), mats["granite_dark"], bevel=0.018, uv_scale=1.5)
        x_c += 1.26
    y_c = LOT_Y0 + 2.12
    while y_c < LOT_Y1:
        yn = min(y_c + 1.24, LOT_Y1)
        sm.add_box((LOT_X1 - curb_w, y_c, 0.000), (LOT_X1, yn, PLAZA_Z + 0.012), mats["granite_dark"], bevel=0.018, uv_scale=1.5)
        y_c += 1.26

    # Illuminated Corporate Monument Pylon at Hero Plaza Corner (+X, -Y)
    mx, my = 11.55, -10.15
    sm.add_box((mx - 1.18, my - 0.36, PLAZA_Z), (mx + 1.18, my + 0.36, PLAZA_Z + 0.42), mats["travertine"], bevel=0.015, uv_scale=3.0)
    sm.add_box((mx - 1.08, my - 0.24, PLAZA_Z + 0.42), (mx + 1.08, my + 0.24, PLAZA_Z + 2.38), mats["mullion_charcoal"], bevel=0.018)
    sm.add_box((mx - 1.12, my - 0.27, PLAZA_Z + 2.38), (mx + 1.12, my + 0.27, PLAZA_Z + 2.48), mats["champagne_bronze"], bevel=0.010)
    # Front & Back corporate plaques on monument
    sm.add_oriented_box((mx, my - 0.25, PLAZA_Z + 1.55), (1.96, 0.03, 0.56), mats["sign_meridian"], fit_uv_front=True)
    sm.add_oriented_box((mx, my + 0.25, PLAZA_Z + 1.55), (1.96, 0.03, 0.56), mats["sign_meridian"], yaw=math.pi, fit_uv_front=True)
    # Warm LED grazing slot at monument base
    sm.add_box((mx - 0.95, my - 0.26, PLAZA_Z + 0.43), (mx + 0.95, my + 0.26, PLAZA_Z + 0.48), mats["crown_led"])

    # Two Architectural Granite Seat-Wall Planters + Multi-Stem Plaza Trees (-Y West & East flanks)
    for px in (-10.80, 6.95):
        py = -10.25
        # Granite planter wall + travertine bench coping ledge
        sm.add_box((px - 1.85, py - 0.95, PLAZA_Z), (px + 1.85, py + 0.95, PLAZA_Z + 0.54), mats["granite_dark"], bevel=0.015, uv_scale=1.5)
        sm.add_box((px - 1.94, py - 1.04, PLAZA_Z + 0.54), (px + 1.94, py + 1.04, PLAZA_Z + 0.64), mats["travertine_trim"], bevel=0.012, uv_scale=3.0)
        # Soil bed + ornamental multi-stem urban tree
        sm.add_box((px - 1.62, py - 0.72, PLAZA_Z + 0.45), (px + 1.62, py + 0.72, PLAZA_Z + 0.56), mats["rubber_black"])
        stems = [
            ((px - 0.15, py, PLAZA_Z + 0.55), (px - 0.68, py - 0.25, PLAZA_Z + 2.85), 0.68, False),
            ((px + 0.10, py, PLAZA_Z + 0.55), (px + 0.65, py + 0.22, PLAZA_Z + 2.95), 0.65, False),
            ((px, py - 0.08, PLAZA_Z + 0.55), (px - 0.12, py + 0.35, PLAZA_Z + 3.45), 0.72, True),
            ((px, py + 0.08, PLAZA_Z + 0.55), (px + 0.18, py - 0.28, PLAZA_Z + 3.72), 0.70, True),
        ]
        for s0, s1, rf, hi in stems:
            sm.add_cylinder(s0, s1, 0.055, mats["birch_bark"], segments=8)
            fmat = mats["foliage_bright"] if hi else mats["foliage"]
            for ox, oy, oz, sc in [(0.0, 0.0, 0.0, 1.0), (0.32 * rf, -0.20 * rf, 0.16 * rf, 0.76), (-0.28 * rf, 0.24 * rf, -0.10 * rf, 0.72)]:
                sm.add_oriented_box(Vector(s1) + Vector((ox, oy, oz)), (rf * 1.48 * sc, rf * 1.35 * sc, rf * 0.96 * sc), fmat, yaw=ox * 2.0, bevel=rf * 0.42 * sc)

    # Brushed Stainless Security Bollards along Meridian Ave & Exchange St Curb Line
    bollard_pts = [(-6.8, -11.35), (-4.2, -11.35), (-1.6, -11.35), (1.6, -11.35), (4.2, -11.35), (13.35, -6.5), (13.35, -3.5), (13.35, -0.5), (13.35, 2.5)]
    for bx, by in bollard_pts:
        sm.add_cylinder((bx, by, PLAZA_Z), (bx, by, PLAZA_Z + 0.96), 0.105, mats["stainless"], segments=14)
        sm.add_cylinder((bx, by, PLAZA_Z + 0.86), (bx, by, PLAZA_Z + 0.90), 0.112, mats["crown_led"], segments=14)

    # Contemporary Architectural LED Plaza Light Poles
    for lx, ly, yaw_d in [(-5.40, -10.85, 0.0), (3.85, -10.85, 0.0), (12.85, -4.80, 90.0), (12.85, 3.20, 90.0)]:
        sm.add_box((lx - 0.14, ly - 0.14, PLAZA_Z), (lx + 0.14, ly + 0.14, PLAZA_Z + 4.45), mats["mullion_charcoal"], bevel=0.015)
        arm = Matrix.Rotation(math.radians(yaw_d), 3, "Z") @ Vector((0.0, 0.48, 0.0))
        ac = Vector((lx, ly, PLAZA_Z + 4.38)) + arm * 0.5
        sm.add_oriented_box(ac, (0.22, 0.96, 0.08), mats["mullion_charcoal"], yaw=math.radians(yaw_d), bevel=0.01)
        sm.add_oriented_box(ac - Vector((0, 0, 0.035)), (0.16, 0.78, 0.025), mats["crown_led"], yaw=math.radians(yaw_d))

    # Brushed Stainless U-Loop Bicycle Racks on Exchange St (+X)
    for ry in (5.20, 6.20, 7.20):
        pts_u = [
            Vector((12.95, ry - 0.34, PLAZA_Z)),
            Vector((12.95, ry - 0.34, PLAZA_Z + 0.82)),
            Vector((12.95, ry + 0.34, PLAZA_Z + 0.82)),
            Vector((12.95, ry + 0.34, PLAZA_Z)),
        ]
        sm.add_pipe_run(pts_u, 0.024, mats["stainless"], segments=10, elbow_collar=False)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 2. Double-Height Honed Roman Travertine Colonnade Podium & Entablature
# ---------------------------------------------------------------------------
def build_02_travertine_podium(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("02_Travertine_Colonnade_Podium")

    # 1) Monumental Perimeter Colonnade Columns along -Y (Meridian Ave) and +X (Exchange St)
    # 4 Front columns at X = -10.35, -3.45, +3.45, +10.35 (centered at Y = -7.95)
    front_col_xs = [-10.35, -3.45, 3.45, 10.35]
    side_col_ys = [-2.55, 2.85, 8.25]  # Along X = +10.35

    def add_colonnade_pier(cx: float, cy: float, w: float = 0.92, d: float = 0.92) -> None:
        # Flamed dark granite base plinth + brushed stainless reveal collar
        sm.add_box((cx - w * 0.52, cy - d * 0.52, PLAZA_Z), (cx + w * 0.52, cy + d * 0.52, PLAZA_Z + 0.68), mats["granite_dark"], bevel=0.014, uv_scale=1.5)
        sm.add_box((cx - w * 0.53, cy - d * 0.53, PLAZA_Z + 0.68), (cx + w * 0.53, cy + d * 0.53, PLAZA_Z + 0.74), mats["stainless"], bevel=0.005)
        # Honed Roman Travertine shaft up to entablature
        sm.add_box((cx - w * 0.50, cy - d * 0.50, PLAZA_Z + 0.74), (cx + w * 0.50, cy + d * 0.50, Z_COLONNADE_SOFFIT), mats["travertine"], bevel=0.015, uv_scale=3.0)
        # Champagne-bronze capital collar
        sm.add_box((cx - w * 0.53, cy - d * 0.53, Z_COLONNADE_SOFFIT - 0.14), (cx + w * 0.53, cy + d * 0.53, Z_COLONNADE_SOFFIT + 0.02), mats["champagne_bronze"], bevel=0.008)

    for cx in front_col_xs:
        add_colonnade_pier(cx, POD_Y0 + 0.46)
    for cy in side_col_ys:
        add_colonnade_pier(POD_X1 - 0.46, cy)

    # 2) Solid Travertine Service/Core Envelope Walls on Left (-X) and Rear (+Y) Podium
    # Rear (+Y, Y = 8.80): openings for Loading Bay Roll-Up Door [-3.8..0.4] & Service Exit Door [2.2..3.5]
    rear_ops = [
        (-3.80 + 10.80, 0.40 + 10.80, PLAZA_Z, 4.35),   # Truck loading bay opening (4.20m wide x 4.2m high)
        (2.20 + 10.80, 3.50 + 10.80, PLAZA_Z, 2.65),    # Rear service man-door
        (5.40 + 10.80, 8.60 + 10.80, 4.90, 6.80),       # Upper mezzanine acoustic louver opening
    ]
    sm.add_thick_wall_with_openings(
        Vector((POD_X1, POD_Y1, 0.0)),
        Vector((POD_X0, POD_Y1, 0.0)),
        PLAZA_Z,
        Z_COLONNADE_SOFFIT,
        0.42,
        # Convert from +X..-X u along wall (POD_X1 -> POD_X0 has length 21.60)
        [(21.60 - u1, 21.60 - u0, z0, z1) for (u0, u1, z0, z1) in rear_ops],
        mats["travertine"],
        mats["interior_core"],
        mats["travertine_trim"],
        uv_scale=3.0,
    )

    # Left (-X, X = -10.80): solid travertine podium wall with generator acoustic louvers
    left_ops = [
        (2.20, 6.20, 1.10, 3.60),   # Backup diesel generator intake louver bay
        (8.40, 12.00, 1.10, 3.60),  # Transformer / switchgear ventilation bay
    ]
    sm.add_thick_wall_with_openings(
        Vector((POD_X0, POD_Y1, 0.0)),
        Vector((POD_X0, POD_Y0, 0.0)),
        PLAZA_Z,
        Z_COLONNADE_SOFFIT,
        0.42,
        left_ops,
        mats["travertine"],
        mats["interior_core"],
        mats["travertine_trim"],
        uv_scale=3.0,
    )
    # Granite base plinth along -X and +Y walls
    sm.add_box((POD_X0 - 0.04, POD_Y0, PLAZA_Z), (POD_X0 + 0.04, POD_Y1, PLAZA_Z + 0.68), mats["granite_dark"], bevel=0.012, uv_scale=1.5)

    # 3) Warm Slatted Cedar Colonnade Arcade Soffit + Recessed Linear LED Troffers (Z = 7.36..7.48m)
    sm.add_box((POD_X0, POD_Y0, Z_COLONNADE_SOFFIT), (POD_X1, LOBBY_GLZ_Y0 + 0.25, Z_COLONNADE_SOFFIT + 0.14), mats["cedar_soffit"], uv_scale=2.0)
    sm.add_box((LOBBY_GLZ_X1 - 0.25, LOBBY_GLZ_Y0, Z_COLONNADE_SOFFIT), (POD_X1, POD_Y1, Z_COLONNADE_SOFFIT + 0.14), mats["cedar_soffit"], uv_scale=2.0)
    for lx in (-6.90, 0.0, 6.90):
        sm.add_box((lx - 1.85, POD_Y0 + 0.75, Z_COLONNADE_SOFFIT - 0.02), (lx + 1.85, LOBBY_GLZ_Y0 - 0.25, Z_COLONNADE_SOFFIT + 0.02), mats["lobby_ceiling_warm"])
    for ly in (-4.80, 0.15, 5.55):
        sm.add_box((LOBBY_GLZ_X1 + 0.25, ly - 1.40, Z_COLONNADE_SOFFIT - 0.02), (POD_X1 - 0.75, ly + 1.40, Z_COLONNADE_SOFFIT + 0.02), mats["lobby_ceiling_warm"])

    # 4) Podium Entablature Frieze, Mitered Champagne-Bronze Cornice & Corporate Fascia Sign (Z = 7.42..8.55m)
    sm.add_box((POD_X0, POD_Y0, Z_COLONNADE_SOFFIT + 0.08), (POD_X1, POD_Y1, Z_PODIUM_TOP - 0.18), mats["travertine"], bevel=0.018, uv_scale=3.0)
    podium_cap_prof = [
        (-0.45, Z_PODIUM_TOP - 0.22),
        (0.28, Z_PODIUM_TOP - 0.22),
        (0.36, Z_PODIUM_TOP - 0.06),
        (0.32, Z_PODIUM_TOP),
        (-0.45, Z_PODIUM_TOP),
    ]
    pod_verts = [
        Vector((POD_X0, POD_Y0, 0.0)),
        Vector((POD_X1, POD_Y0, 0.0)),
        Vector((POD_X1, POD_Y1, 0.0)),
        Vector((POD_X0, POD_Y1, 0.0)),
    ]
    sm.add_mitered_profile(podium_cap_prof, pod_verts, mats["champagne_bronze"], closed=True, uv_scale=2.0)

    # Main Corporate Fascia Plaque centered over Front Colonnade + Retail Bank Fascia on +X
    sm.add_oriented_box((0.0, POD_Y0 - 0.05, 7.96), (6.10, 0.08, 0.78), mats["sign_meridian"], fit_uv_front=True)
    sm.add_oriented_box((POD_X1 + 0.05, 0.15, 7.96), (5.40, 0.08, 0.74), mats["sign_bank"], yaw=math.radians(90.0), fit_uv_front=True)

    # 5) Cantilevered Low-Iron Glass & Champagne-Bronze Entrance Marquee Canopy (-Y Center Bay)
    cy0, cy1 = POD_Y0 - 2.15, POD_Y0 + 0.10
    cz = 5.45
    sm.add_box((-3.85, cy0, cz), (3.85, cy1, cz + 0.16), mats["champagne_bronze"], bevel=0.012)
    sm.add_box((-3.65, cy0 + 0.14, cz + 0.04), (3.65, cy1 - 0.10, cz + 0.11), mats["glass_balustrade"])
    for rx in (-3.35, 0.0, 3.35):
        sm.add_cylinder((rx, POD_Y0 + 0.02, cz + 1.75), (rx, cy0 + 0.35, cz + 0.14), 0.022, mats["stainless"], segments=10)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 3. Structural Glass Lobby Wall, Twin 4-Wing Revolving Doors & Private Bank
# ---------------------------------------------------------------------------
def build_03_revolving_doors_and_lobby_glass(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("03_Revolving_Doors_And_Bank_Portal")

    # 1) Recessed Double-Height Structural Low-Iron Glass Curtain Wall (-Y at Y = -6.20, Z = 0.16..7.42m)
    gy = LOBBY_GLZ_Y0
    sm.add_box((-10.20, gy - 0.02, PLAZA_Z + 2.85), (10.20, gy + 0.02, Z_COLONNADE_SOFFIT), mats["glass_lobby"])
    # Lower glass flanking the revolving/swing door portals
    for gx0, gx1 in [(-10.20, -4.65), (-0.85, 0.85), (4.65, 8.90)]:
        sm.add_box((gx0, gy - 0.02, PLAZA_Z), (gx1, gy + 0.02, PLAZA_Z + 2.85), mats["glass_lobby"])

    # Vertical Structural Glass Stabilizing Fins + Brushed-Stainless Spider Fittings every 1.70m!
    gx = -8.50
    while gx <= 8.60:
        # Low-iron glass structural fin projecting 0.32m inward
        sm.add_box((gx - 0.018, gy + 0.02, PLAZA_Z), (gx + 0.018, gy + 0.36, Z_COLONNADE_SOFFIT), mats["glass_balustrade"])
        # Brushed-stainless 4-arm spider clamp hardware at Z = 2.85m and 5.20m
        for sz in (PLAZA_Z + 2.85, PLAZA_Z + 5.15):
            sm.add_box((gx - 0.11, gy - 0.05, sz - 0.11), (gx + 0.11, gy + 0.06, sz + 0.11), mats["stainless"], bevel=0.008)
        gx += 1.70

    # Horizontal stainless transom bar at Z = PLAZA_Z + 2.85m
    sm.add_box((-10.20, gy - 0.06, PLAZA_Z + 2.82), (10.20, gy + 0.08, PLAZA_Z + 2.90), mats["stainless"], bevel=0.006)

    # 2) Twin 4-Wing Brushed-Stainless & Curved-Glass Revolving Doors (X = -2.45 and X = +2.45)
    for rcx in (-2.45, 2.45):
        r_drum = 1.24
        z_top = PLAZA_Z + 2.82
        # Overhead brushed-stainless drum canopy + bottom threshold ring
        sm.add_cylinder((rcx, gy, z_top - 0.24), (rcx, gy, z_top), r_drum, mats["stainless"], segments=28)
        sm.add_cylinder((rcx, gy, PLAZA_Z), (rcx, gy, PLAZA_Z + 0.025), r_drum, mats["stainless"], segments=28)
        # Curved side glass drum enclosures (left & right arcs approximated by faceted curved glass segments)
        for base_ang in (-35, -18, 0, 18, 35, 145, 162, 180, 198, 215):
            a = math.radians(base_ang)
            px = rcx + math.cos(a) * (r_drum - 0.03)
            py = gy + math.sin(a) * (r_drum - 0.03)
            sm.add_oriented_box((px, py, PLAZA_Z + 1.30), (0.03, 0.42, 2.56), mats["glass_lobby"], yaw=a)
            sm.add_oriented_box((px, py, PLAZA_Z + 0.08), (0.045, 0.43, 0.14), mats["stainless"], yaw=a)
        # Central rotating stainless column + 4 glass wings at 45° + push-bars
        sm.add_cylinder((rcx, gy, PLAZA_Z + 0.02), (rcx, gy, z_top - 0.24), 0.065, mats["stainless"], segments=14)
        for wi in range(4):
            wa = math.radians(45.0 + wi * 90.0)
            wx = rcx + math.cos(wa) * (r_drum * 0.48)
            wy = gy + math.sin(wa) * (r_drum * 0.48)
            sm.add_oriented_box((wx, wy, PLAZA_Z + 1.30), (r_drum * 0.88, 0.028, 2.48), mats["glass_lobby"], yaw=wa)
            sm.add_oriented_box((wx, wy, PLAZA_Z + 1.05), (r_drum * 0.72, 0.075, 0.035), mats["stainless"], yaw=wa)

    # Code-Compliant Flanking ADA Swing Glass Egress Doors (X = -4.15 and X = +4.15)
    for ax in (-4.15, 4.15):
        sm.add_box((ax - 0.50, gy - 0.05, PLAZA_Z), (ax + 0.50, gy + 0.05, PLAZA_Z + 2.82), mats["stainless"], bevel=0.005)
        sm.add_box((ax - 0.43, gy - 0.02, PLAZA_Z + 0.14), (ax + 0.43, gy + 0.02, PLAZA_Z + 2.75), mats["glass_lobby"])
        sm.add_cylinder((ax + (0.32 if ax < 0 else -0.32), gy - 0.07, PLAZA_Z + 0.90), (ax + (0.32 if ax < 0 else -0.32), gy - 0.07, PLAZA_Z + 1.45), 0.018, mats["stainless"], segments=8)

    # 3) Exchange St (+X at X = 8.90) Meridian Private Bank Curtain Front & 24H ATM Vestibule
    bx = LOBBY_GLZ_X1
    sm.add_box((bx - 0.02, gy, PLAZA_Z), (bx + 0.02, POD_Y1 - 0.42, Z_COLONNADE_SOFFIT), mats["glass_lobby"])
    for my in (-3.60, -0.90, 1.80, 4.50, 7.20):
        sm.add_box((bx - 0.07, my - 0.04, PLAZA_Z), (bx + 0.07, my + 0.04, Z_COLONNADE_SOFFIT), mats["mullion_charcoal"])
    sm.add_box((bx - 0.07, gy, PLAZA_Z + 2.82), (bx + 0.07, POD_Y1 - 0.42, PLAZA_Z + 2.90), mats["mullion_charcoal"])

    # Brushed-Stainless 24H ATM Kiosk Surround recessed into Bank Front (Y = 5.40..6.80)
    sm.add_box((bx - 0.25, 5.35, PLAZA_Z), (bx + 0.10, 6.85, PLAZA_Z + 2.60), mats["mullion_charcoal"], bevel=0.01)
    for ay in (5.75, 6.45):
        sm.add_box((bx + 0.06, ay - 0.24, PLAZA_Z + 0.92), (bx + 0.13, ay + 0.24, PLAZA_Z + 1.62), mats["stainless"], bevel=0.008)
        sm.add_box((bx + 0.11, ay - 0.18, PLAZA_Z + 1.15), (bx + 0.145, ay + 0.18, PLAZA_Z + 1.46), mats["lobby_ceiling_warm"])

    return sm.build_object()


# ---------------------------------------------------------------------------
# 4. Central Concrete Core, Office Floor Plates, Lobby Concierge & Security Gates
# ---------------------------------------------------------------------------
def build_04_core_slabs_and_interiors(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("04_Tower_Core_Slabs_And_Lobby_Interior")

    # 1) Full-Height Central Structural Concrete Elevator & Stair Core (X = [-4.2, 4.2], Y = [0.2, 5.4])
    sm.add_box((-4.20, 0.20, PLAZA_Z), (4.20, 5.40, Z_TOWER_ROOF_LINE), mats["interior_core"], uv_scale=3.0)
    # Warm cedar wood feature cladding on the ground-floor south face of the elevator core!
    sm.add_box((-4.25, 0.12, PLAZA_Z), (4.25, 0.22, Z_COLONNADE_SOFFIT), mats["cedar_soffit"], uv_scale=2.0)
    # 4 Brushed-Stainless Passenger Elevator Doors + Glowing Hall Lanterns visible from street!
    for ex in (-3.00, -1.00, 1.00, 3.00):
        sm.add_box((ex - 0.56, 0.06, PLAZA_Z), (ex + 0.56, 0.14, PLAZA_Z + 2.55), mats["stainless"], bevel=0.006)
        sm.add_box((ex - 0.08, 0.04, PLAZA_Z + 2.68), (ex + 0.08, 0.12, PLAZA_Z + 2.86), mats["crown_led"])

    # 2) Ground-Floor Corporate Lobby Slab, Travertine Concierge Desk & Optical Security Turnstiles!
    sm.add_box((POD_X0 + 0.40, LOBBY_GLZ_Y0, PLAZA_Z - 0.04), (LOBBY_GLZ_X1, POD_Y1 - 0.40, PLAZA_Z + 0.02), mats["plaza_slate"], uv_scale=3.0)
    # Sculpted Travertine & Brass Concierge Reception Desk (centered at X = 0.0, Y = -3.10)
    sm.add_box((-2.35, -3.55, PLAZA_Z + 0.02), (2.35, -2.75, PLAZA_Z + 1.12), mats["travertine"], bevel=0.018, uv_scale=3.0)
    sm.add_box((-2.42, -3.62, PLAZA_Z + 1.12), (2.42, -2.68, PLAZA_Z + 1.18), mats["champagne_bronze"], bevel=0.008)
    sm.add_box((-2.25, -3.58, PLAZA_Z + 0.04), (2.25, -3.52, PLAZA_Z + 0.12), mats["crown_led"])

    # 5 Brushed-Stainless Optical Security Turnstile Pedestals + Retractable Glass Wings (X = -6.8 .. -3.6 and +3.6 .. +6.8)
    for tx_base in (-5.40, 5.40):
        for lane in (-1.20, -0.40, 0.40, 1.20):
            px = tx_base + lane
            sm.add_box((px - 0.11, -2.15, PLAZA_Z + 0.02), (px + 0.11, -0.95, PLAZA_Z + 0.98), mats["stainless"], bevel=0.012)
            if lane < 1.15:
                sm.add_box((px + 0.12, -1.62, PLAZA_Z + 0.15), (px + 0.68, -1.56, PLAZA_Z + 0.88), mats["glass_balustrade"])

    # 2nd-Floor Mezzanine Gallery Bridge + Glass Guardrail (Z = 4.55..4.82m)
    sm.add_box((-9.80, -2.20, Z_LOBBY_MEZZ - 0.22), (8.60, 7.80, Z_LOBBY_MEZZ), mats["interior_slab"])
    sm.add_box((-9.80, -2.22, Z_LOBBY_MEZZ), (8.60, -2.16, Z_LOBBY_MEZZ + 1.10), mats["glass_balustrade"])
    sm.add_box((-9.80, -2.24, Z_LOBBY_MEZZ + 1.08), (8.60, -2.14, Z_LOBBY_MEZZ + 1.14), mats["stainless"])
    # Lobby double-height glowing acoustic ceiling coffers
    sm.add_box((-9.80, LOBBY_GLZ_Y0 + 0.30, Z_COLONNADE_SOFFIT - 0.06), (8.60, 7.80, Z_COLONNADE_SOFFIT + 0.04), mats["lobby_ceiling_warm"])

    # 3) Perimeter Structural Round Columns (visible behind the glass curtain wall!) & Office Floor Plates
    col_grid_x = [-8.80, -3.45, 3.45, 8.80]
    for cx in col_grid_x:
        for cy in (-6.60, -3.60, 6.60):
            z_max = Z_SETBACK_F8 if cy < -5.2 else Z_TOWER_ROOF_LINE
            sm.add_cylinder((cx, cy, PLAZA_Z), (cx, cy, z_max), 0.34, mats["interior_core"], segments=14)

    all_floors = Z_LOWER_FLOORS + [Z_SETBACK_F8] + Z_UPPER_FLOORS
    for idx, zf in enumerate(all_floors):
        y_front = (TWR_Y0_LOW + 0.45) if zf < (Z_SETBACK_F8 - 0.1) else (TWR_Y0_UP + 0.45)
        # Concrete floor slab
        sm.add_box((TWR_X0 + 0.45, y_front, zf - 0.24), (TWR_X1 - 0.45, TWR_Y1 - 0.45, zf + 0.04), mats["interior_slab"])
        # Ceiling LED troffer soffit at top of vision zone (zf + 2.95m), varied lit vs dimmed per floor/wing!
        z_ceil = zf + 3.02
        west_lit = mats["office_ceiling_lit"] if (idx % 3 != 1) else mats["office_ceiling_dim"]
        east_lit = mats["office_ceiling_lit"] if (idx % 2 == 0) else mats["office_ceiling_dim"]
        sm.add_box((TWR_X0 + 0.65, y_front + 0.20, z_ceil - 0.05), (-0.15, TWR_Y1 - 0.65, z_ceil), west_lit)
        sm.add_box((0.15, y_front + 0.20, z_ceil - 0.05), (TWR_X1 - 0.65, TWR_Y1 - 0.65, z_ceil), east_lit)

    return sm.build_object()


# ---------------------------------------------------------------------------
# Helper: Tower Perimeter Ring Vertices (with Re-Entrant Architectural Corner Notches!)
# ---------------------------------------------------------------------------
def get_tower_ring_ccw(y_front: float) -> list[Vector]:
    """Return 12-vertex CCW footprint with crisp 1.20m x 1.20m architectural corner notches."""
    x0, x1 = TWR_X0, TWR_X1
    y0, y1 = y_front, TWR_Y1
    n = 1.20  # Re-entrant corner notch size
    return [
        Vector((x0 + n, y0, 0.0)),
        Vector((x1 - n, y0, 0.0)),
        Vector((x1 - n, y0 + n, 0.0)),
        Vector((x1, y0 + n, 0.0)),
        Vector((x1, y1 - n, 0.0)),
        Vector((x1 - n, y1 - n, 0.0)),
        Vector((x1 - n, y1, 0.0)),
        Vector((x0 + n, y1, 0.0)),
        Vector((x0 + n, y1 - n, 0.0)),
        Vector((x0, y1 - n, 0.0)),
        Vector((x0, y0 + n, 0.0)),
        Vector((x0 + n, y0 + n, 0.0)),
    ]


# ---------------------------------------------------------------------------
# 5. Unitized Curtain-Wall Shadow-Box Spandrels & Mid-Tower Outrigger Band
# ---------------------------------------------------------------------------
def build_05_curtain_wall_spandrels(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("05_Unitized_Curtain_Wall_Spandrels")

    ring_low = get_tower_ring_ccw(TWR_Y0_LOW)
    ring_up = get_tower_ring_ccw(TWR_Y0_UP)

    def add_spandrel_band(ring: list[Vector], z_bot: float, z_top: float) -> None:
        # 1) Recessed dark insulated shadow-box back-pan (-0.22m inward from glass plane)
        back_prof = [(-0.34, z_bot), (-0.18, z_bot), (-0.18, z_top), (-0.34, z_top)]
        sm.add_mitered_profile(back_prof, ring, mats["spandrel_backpan"], closed=True)
        # 2) Outer fritted dark spandrel glass lite (-0.05m to -0.02m) creating real 140mm shadow-box depth!
        glass_prof = [(-0.055, z_bot + 0.04), (-0.025, z_bot + 0.04), (-0.025, z_top - 0.04), (-0.055, z_top - 0.04)]
        sm.add_mitered_profile(glass_prof, ring, mats["spandrel_glass"], closed=True)
        # 3) Extruded champagne-bronze horizontal sill & head shadow-box trim rails
        for zr in (z_bot, z_top - 0.06):
            rail_prof = [(-0.20, zr), (0.065, zr), (0.065, zr + 0.06), (-0.20, zr + 0.06)]
            sm.add_mitered_profile(rail_prof, ring, mats["champagne_bronze"], closed=True)

    # Spandrel bands for Lower Tower (Floors 3..7)
    for zf in Z_LOWER_FLOORS:
        add_spandrel_band(ring_low, zf, zf + 0.88)
    # Top sill spandrel below 8th-floor terrace
    add_spandrel_band(ring_low, Z_SETBACK_F8 - 0.34, Z_SETBACK_F8)

    # Spandrel bands for Floor 8 + Upper Tower (Floors 9..12)
    add_spandrel_band(ring_up, Z_SETBACK_F8, Z_SETBACK_F8 + 0.72)
    for zf in Z_UPPER_FLOORS:
        add_spandrel_band(ring_up, zf, zf + 0.88)
    add_spandrel_band(ring_up, Z_TOWER_ROOF_LINE - 0.42, Z_TOWER_ROOF_LINE)

    # Mid-Tower Mechanical Louver & Stainless Outrigger Wind-Bracing Belt (Z = 31.25 .. 32.60m)!
    louver_prof = [(-0.28, Z_F8_TOP), (-0.03, Z_F8_TOP), (-0.03, Z_MECH_BAND_TOP), (-0.28, Z_MECH_BAND_TOP)]
    sm.add_mitered_profile(louver_prof, ring_up, mats["mech_louver"], closed=True, uv_scale=1.5)
    for zb in (Z_F8_TOP - 0.05, Z_MECH_BAND_TOP - 0.03):
        b_prof = [(-0.30, zb), (0.09, zb), (0.09, zb + 0.08), (-0.30, zb + 0.08)]
        sm.add_mitered_profile(b_prof, ring_up, mats["champagne_bronze"], closed=True)

    # Exposed Brushed-Stainless Structural Wind-Bracing X-Diagonals across the Mid-Tower Mechanical Belt!
    for x_bay in (-7.20, 0.0, 7.20):
        for y_face in (TWR_Y0_UP - 0.01, TWR_Y1 + 0.01):
            sm.add_cylinder((x_bay - 1.65, y_face, Z_F8_TOP + 0.06), (x_bay + 1.65, y_face, Z_MECH_BAND_TOP - 0.06), 0.048, mats["stainless"], segments=10)
            sm.add_cylinder((x_bay - 1.65, y_face, Z_MECH_BAND_TOP - 0.06), (x_bay + 1.65, y_face, Z_F8_TOP + 0.06), 0.048, mats["stainless"], segments=10)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 6. Extruded Curtain-Wall Mullions, Solar-Control Fins, Vision Glass & Shades
# ---------------------------------------------------------------------------
def build_06_curtain_wall_mullions_and_glass(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("06_Curtain_Wall_Mullions_And_Glazing")

    def build_tier_envelope(ring: list[Vector], floor_zs: list[float], spandrel_h: float, tier_top: float, seed_off: int) -> None:
        n_v = len(ring)
        for seg_i in range(n_v):
            va = ring[seg_i]
            vb = ring[(seg_i + 1) % n_v]
            seg_vec = vb - va
            seg_len = seg_vec.length
            u_dir = seg_vec.normalized()
            out_n = Vector((u_dir.y, -u_dir.x, 0.0))
            yaw = math.atan2(u_dir.y, u_dir.x)

            # Determine 1.50m unitized curtain-wall module count along this segment
            n_mod = max(1, round(seg_len / 1.50))
            mod_w = seg_len / n_mod

            # 1) Continuous Extruded Vertical Charcoal Mullions + Periodic Projecting Champagne-Bronze Solar Fins!
            z_lo = floor_zs[0]
            for mi in range(n_mod + 1):
                u_pos = mi * mod_w
                mc = va + u_dir * u_pos + out_n * 0.025 + Vector((0, 0, 0.5 * (z_lo + tier_top)))
                sm.add_oriented_box(mc, (0.068, 0.16, tier_top - z_lo), mats["mullion_charcoal"], yaw=yaw)
                # Every 3rd mullion on long facades carries a projecting 220mm champagne-bronze solar-control fin!
                if seg_len > 4.0 and (mi % 3 == 0):
                    fc = va + u_dir * u_pos + out_n * 0.135 + Vector((0, 0, 0.5 * (z_lo + tier_top)))
                    sm.add_oriented_box(fc, (0.044, 0.22, tier_top - z_lo), mats["champagne_bronze"], yaw=yaw, bevel=0.004)

            # 2) Floor-by-Floor Low-E Vision Glazing + Intermediate Transoms + Varied Interior Solar Shades
            for fl_i, zf in enumerate(floor_zs):
                z_vis0 = zf + spandrel_h
                z_vis1 = min(zf + FLOOR_H, tier_top - 0.34) if (zf + FLOOR_H <= tier_top + 0.15) else (tier_top - 0.05)
                if z_vis1 - z_vis0 < 0.40:
                    continue

                # Vision glass ribbon for this segment & story
                gc = va + u_dir * (0.5 * seg_len) - out_n * 0.02 + Vector((0, 0, 0.5 * (z_vis0 + z_vis1)))
                sm.add_oriented_box(gc, (seg_len - 0.04, 0.022, z_vis1 - z_vis0), mats["glass_vision"], yaw=yaw)

                # Upper knee/clerestory horizontal transom bar 0.68m below head
                z_tr = z_vis1 - 0.68
                if z_tr > z_vis0 + 0.50:
                    tc = va + u_dir * (0.5 * seg_len) + out_n * 0.02 + Vector((0, 0, z_tr))
                    sm.add_oriented_box(tc, (seg_len, 0.11, 0.048), mats["mullion_charcoal"], yaw=yaw)

                # Varied Interior Motorized Solar Roller Shades on selected bays (-0.16m behind glass)
                if seg_len > 3.0:
                    for mi in range(n_mod):
                        h_val = (seg_i * 7 + fl_i * 13 + mi * 5 + seed_off) % 9
                        if h_val in (1, 4, 7):
                            drop = {1: 0.32, 4: 0.55, 7: 0.78}[h_val] * (z_vis1 - z_vis0 - 0.08)
                            sc_pt = va + u_dir * ((mi + 0.5) * mod_w) - out_n * 0.16 + Vector((0, 0, z_vis1 - 0.04 - 0.5 * drop))
                            sm.add_oriented_box(sc_pt, (mod_w - 0.10, 0.016, drop), mats["roller_shade"], yaw=yaw)

    build_tier_envelope(get_tower_ring_ccw(TWR_Y0_LOW), Z_LOWER_FLOORS, 0.88, Z_SETBACK_F8, seed_off=3)
    build_tier_envelope(get_tower_ring_ccw(TWR_Y0_UP), [Z_SETBACK_F8], 0.72, Z_F8_TOP, seed_off=11)
    build_tier_envelope(get_tower_ring_ccw(TWR_Y0_UP), Z_UPPER_FLOORS, 0.88, Z_TOWER_ROOF_LINE, seed_off=19)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 7. 8th-Floor Landscaped Executive Setback Sky Terrace (Z = 27.55m)
# ---------------------------------------------------------------------------
def build_07_setback_sky_terrace(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("07_Setback_Sky_Terrace_Floor08")

    tz = Z_SETBACK_F8
    # Pedestal flamed-slate terrace deck across the 3.0m South setback (-Y: -8.06 .. -5.08)
    sm.add_box((-9.56, TWR_Y0_LOW + 0.08, tz), (9.56, TWR_Y0_UP + 0.05, tz + 0.10), mats["plaza_slate"], bevel=0.008, uv_scale=3.0)
    sm.add_box((TWR_X0 + 0.08, TWR_Y0_LOW + 1.24, tz), (TWR_X1 - 0.08, TWR_Y0_UP + 0.05, tz + 0.10), mats["plaza_slate"], bevel=0.008, uv_scale=3.0)

    # Code-Height (1.16m) Laminated Glass & Brushed-Stainless Post Guardrail along Setback Perimeter
    rail_y = TWR_Y0_LOW + 0.14
    sm.add_box((-9.52, rail_y - 0.015, tz + 0.12), (9.52, rail_y + 0.015, tz + 1.24), mats["glass_balustrade"])
    sm.add_box((-9.56, rail_y - 0.035, tz + 1.22), (9.56, rail_y + 0.035, tz + 1.27), mats["stainless"], bevel=0.006)
    px = -9.50
    while px <= 9.55:
        sm.add_box((px - 0.025, rail_y - 0.03, tz + 0.08), (px + 0.025, rail_y + 0.03, tz + 1.25), mats["stainless"])
        px += 1.35
    # Side notch guardrail returns
    for sx_sign in (-1.0, 1.0):
        rx = sx_sign * 9.54
        sm.add_box((rx - 0.015, rail_y, tz + 0.12), (rx + 0.015, TWR_Y0_LOW + 1.28, tz + 1.24), mats["glass_balustrade"])
        sm.add_box((rx - 0.03, rail_y, tz + 1.22), (rx + 0.03, TWR_Y0_LOW + 1.30, tz + 1.27), mats["stainless"])

    # Linear Granite Sky-Terrace Planter Beds + Wind-Hardy Shrubs & Ornamental Trees
    for bx0, bx1 in [(-8.80, -4.60), (-1.90, 1.90), (4.60, 8.80)]:
        sm.add_box((bx0, rail_y + 0.18, tz + 0.10), (bx1, rail_y + 0.86, tz + 0.62), mats["granite_dark"], bevel=0.012, uv_scale=1.5)
        sm.add_box((bx0 - 0.03, rail_y + 0.15, tz + 0.62), (bx1 + 0.03, rail_y + 0.89, tz + 0.67), mats["travertine_trim"], bevel=0.008)
        sx = bx0 + 0.45
        while sx <= bx1 - 0.35:
            sm.add_oriented_box((sx, rail_y + 0.52, tz + 0.82), (0.64, 0.52, 0.42), mats["foliage"], bevel=0.14)
            sx += 0.72

    # Architectural Champagne-Bronze Shade Pergola over the East Executive Terrace Lounge (X = 3.8..9.1)
    pg_z = tz + 2.88
    for px_c in (4.00, 8.95):
        for py_c in (TWR_Y0_LOW + 1.35, TWR_Y0_UP - 0.18):
            sm.add_box((px_c - 0.08, py_c - 0.08, tz + 0.10), (px_c + 0.08, py_c + 0.08, pg_z), mats["champagne_bronze"], bevel=0.008)
    sm.add_box((3.85, TWR_Y0_LOW + 1.25, pg_z), (9.10, TWR_Y0_UP - 0.05, pg_z + 0.14), mats["champagne_bronze"], bevel=0.01)
    lx = 4.15
    while lx <= 8.85:
        sm.add_box((lx - 0.025, TWR_Y0_LOW + 1.32, pg_z + 0.02), (lx + 0.025, TWR_Y0_UP - 0.12, pg_z + 0.12), mats["cedar_soffit"])
        lx += 0.28

    return sm.build_object()


# ---------------------------------------------------------------------------
# 8. Illuminated Architectural Louvered Mechanical Crown (Z = 47.80 .. 51.45m)
# ---------------------------------------------------------------------------
def build_08_illuminated_crown(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("08_Illuminated_Crown_And_Louver_Screen")

    ring_up = get_tower_ring_ccw(TWR_Y0_UP)

    # 1) Full-perimeter 3.65m tall Acoustic Mechanical Screen Wall enclosing Cooling Towers & Rooftop Plant
    screen_prof = [
        (-0.34, Z_TOWER_ROOF_LINE),
        (-0.04, Z_TOWER_ROOF_LINE),
        (-0.04, Z_CROWN_TOP - 0.32),
        (-0.34, Z_CROWN_TOP - 0.32),
    ]
    sm.add_mitered_profile(screen_prof, ring_up, mats["mech_louver"], closed=True, uv_scale=1.5)

    # 2) Projecting Champagne-Bronze Bullnose Crown Cornice Cap (Z = 51.13 .. 51.45m)
    crown_cap = [
        (-0.40, Z_CROWN_TOP - 0.32),
        (0.28, Z_CROWN_TOP - 0.32),
        (0.34, Z_CROWN_TOP - 0.08),
        (0.26, Z_CROWN_TOP),
        (-0.40, Z_CROWN_TOP),
    ]
    sm.add_mitered_profile(crown_cap, ring_up, mats["champagne_bronze"], closed=True, uv_scale=2.0)

    # 3) Warm-White Linear LED Grazing Strips tucked directly beneath the Crown Cornice Soffit!
    led_prof = [
        (0.04, Z_CROWN_TOP - 0.36),
        (0.14, Z_CROWN_TOP - 0.36),
        (0.14, Z_CROWN_TOP - 0.31),
        (0.04, Z_CROWN_TOP - 0.31),
    ]
    sm.add_mitered_profile(led_prof, ring_up, mats["crown_led"], closed=True)

    # 4) Vertical Structural Crown Pilaster Fins along the 4 facades
    n_v = len(ring_up)
    for seg_i in range(n_v):
        va, vb = ring_up[seg_i], ring_up[(seg_i + 1) % n_v]
        seg_vec = vb - va
        seg_len = seg_vec.length
        if seg_len < 2.0:
            continue
        u_dir = seg_vec.normalized()
        out_n = Vector((u_dir.y, -u_dir.x, 0.0))
        yaw = math.atan2(u_dir.y, u_dir.x)
        n_fins = max(2, round(seg_len / 3.0))
        for fi in range(n_fins + 1):
            u_pos = fi * (seg_len / n_fins)
            fc = va + u_dir * u_pos + out_n * 0.08 + Vector((0, 0, 0.5 * (Z_TOWER_ROOF_LINE + Z_CROWN_TOP - 0.30)))
            sm.add_oriented_box(fc, (0.14, 0.28, Z_CROWN_TOP - 0.30 - Z_TOWER_ROOF_LINE), mats["champagne_bronze"], yaw=yaw, bevel=0.008)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 9. TPO Cool-Roof Deck, Core Penthouse, BMU Window-Washing Davit Rig & FAA Beacons
# ---------------------------------------------------------------------------
def build_09_roof_penthouse_and_bmu(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("09_CoolRoof_Core_Penthouse_And_BMU")

    # 1) Recessed ENERGY-STAR Light-Gray TPO Cool-Roof Membrane Deck (Z = 47.60 .. 47.92m)
    sm.add_box((TWR_X0 + 0.32, TWR_Y0_UP + 0.32, Z_TOWER_ROOF_LINE - 0.20), (TWR_X1 - 0.32, TWR_Y1 - 0.32, Z_COOL_ROOF), mats["tpo_roof"], uv_scale=3.0)

    # Non-Slip EPDM Rubber Maintenance Walkway Loop around Core Penthouse & Cooling Towers
    for wx in range(-8, 9):
        sm.add_box((wx * 0.90 - 0.38, -1.65, Z_COOL_ROOF), (wx * 0.90 + 0.38, -0.95, Z_COOL_ROOF + 0.025), mats["rubber_black"], bevel=0.004)
    for wy in range(-1, 7):
        sm.add_box((-4.95, wy * 0.90 - 0.38, Z_COOL_ROOF), (-4.25, wy * 0.90 + 0.38, Z_COOL_ROOF + 0.025), mats["rubber_black"], bevel=0.004)
        sm.add_box((4.45, wy * 0.90 - 0.38, Z_COOL_ROOF), (5.15, wy * 0.90 + 0.38, Z_COOL_ROOF + 0.025), mats["rubber_black"], bevel=0.004)

    # 2) Elevator Machine Room & Pressurized Stair Core Penthouse (X = [-3.9, 3.9], Y = [1.4, 5.8], Z = 47.92..52.10m)
    px0, px1, py0, py1 = -3.90, 3.90, 1.40, 5.80
    sm.add_box((px0, py0, Z_COOL_ROOF), (px1, py1, Z_PENTHOUSE_TOP - 0.18), mats["mullion_charcoal"], bevel=0.015)
    sm.add_box((px0 - 0.16, py0 - 0.16, Z_PENTHOUSE_TOP - 0.18), (px1 + 0.16, py1 + 0.16, Z_PENTHOUSE_TOP), mats["champagne_bronze"], bevel=0.010)
    # Hollow-metal roof maintenance door + raised concrete curb + bulkhead light on -Y face
    sm.add_box((-0.65, py0 - 0.45, Z_COOL_ROOF), (0.65, py0, Z_COOL_ROOF + 0.16), mats["concrete"], bevel=0.008)
    sm.add_box((-0.48, py0 - 0.05, Z_COOL_ROOF + 0.16), (0.48, py0 + 0.03, Z_COOL_ROOF + 2.22), mats["galv_steel"], bevel=0.006)
    sm.add_box((-0.14, py0 - 0.14, Z_COOL_ROOF + 2.38), (0.14, py0 - 0.01, Z_COOL_ROOF + 2.55), mats["crown_led"], bevel=0.006)

    # 3) Perimeter Twin-Rail Galvanized BMU (Building Maintenance Unit) Track + Slewing Window-Washing Jib Rig!
    trk_x0, trk_x1 = -9.15, 9.15
    trk_y0, trk_y1 = -3.65, 6.75
    for r_off in (-0.32, 0.32):
        pts_bmu = [
            Vector((trk_x0 - r_off, trk_y0 - r_off, Z_COOL_ROOF + 0.24)),
            Vector((trk_x1 + r_off, trk_y0 - r_off, Z_COOL_ROOF + 0.24)),
            Vector((trk_x1 + r_off, trk_y1 + r_off, Z_COOL_ROOF + 0.24)),
            Vector((trk_x0 - r_off, trk_y1 + r_off, Z_COOL_ROOF + 0.24)),
            Vector((trk_x0 - r_off, trk_y0 - r_off, Z_COOL_ROOF + 0.24)),
        ]
        sm.add_pipe_run(pts_bmu, 0.028, mats["galv_steel"], segments=8, elbow_collar=False)
    # Concrete sleeper pedestals under BMU track every 3.0m
    for sx in (-9.15, -6.10, -3.05, 0.0, 3.05, 6.10, 9.15):
        for sy in (trk_y0, trk_y1):
            sm.add_box((sx - 0.16, sy - 0.44, Z_COOL_ROOF), (sx + 0.16, sy + 0.44, Z_COOL_ROOF + 0.22), mats["concrete"], bevel=0.006)

    # Parked Telescopic BMU Window-Washing Crane & Cradle at (+X, -Y) Roof Corner (X = 7.4, Y = -3.0)
    bx, by = 7.40, -3.05
    sm.add_box((bx - 0.72, by - 0.72, Z_COOL_ROOF + 0.22), (bx + 0.72, by + 0.72, Z_COOL_ROOF + 0.56), mats["dunnage_steel"], bevel=0.01)
    sm.add_cylinder((bx, by, Z_COOL_ROOF + 0.56), (bx, by, Z_COOL_ROOF + 2.35), 0.24, mats["safety_yellow"], segments=14)
    # Counterweight box + angled telescopic boom + parked aluminum facade cradle
    sm.add_box((bx - 1.25, by - 0.36, Z_COOL_ROOF + 1.85), (bx - 0.35, by + 0.36, Z_COOL_ROOF + 2.48), mats["dunnage_steel"], bevel=0.01)
    sm.add_cylinder((bx - 0.30, by, Z_COOL_ROOF + 2.25), (bx + 2.15, by - 0.85, Z_COOL_ROOF + 3.05), 0.11, mats["galv_steel"], segments=10)
    sm.add_box((bx + 0.95, by - 1.25, Z_COOL_ROOF + 0.05), (bx + 2.65, by - 0.55, Z_COOL_ROOF + 1.02), mats["stainless"], bevel=0.01)

    # 4) Twin Red FAA L-810 Obstruction Beacons + Telemetry Mast + Copper Lightning Arrestors (Peak Z = 54.85m!)
    for mx_b, my_b in [(-3.55, 5.45), (3.55, 5.45)]:
        sm.add_cylinder((mx_b, my_b, Z_PENTHOUSE_TOP), (mx_b, my_b, Z_BEACON_TIP - 0.16), 0.036, mats["galv_steel"], segments=10)
        # Glowing red aviation obstruction beacon dome
        sm.add_cylinder((mx_b, my_b, Z_BEACON_TIP - 0.18), (mx_b, my_b, Z_BEACON_TIP), 0.095, mats["faa_red_beacon"], segments=14)
    # Central copper lightning arrestor spike on penthouse
    sm.add_cylinder((0.0, 3.60, Z_PENTHOUSE_TOP), (0.0, 3.60, Z_BEACON_TIP - 0.35), 0.018, mats["copper"], segments=8)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 10. Twin Induced-Draft Cooling Towers, Steel Dunnage, Chilled-Water Pipes & PV
# ---------------------------------------------------------------------------
def build_10_cooling_towers_and_plant(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("10_Cooling_Towers_And_Chilled_Water_Plant")

    # 1) Structural Wide-Flange Steel Dunnage Frame (-X Roof Plant Zone: X = -8.6 .. -5.0, Y = -0.2 .. 5.6)
    dz0 = Z_COOL_ROOF
    dz_beam = Z_COOL_ROOF + 0.68
    for px in (-8.40, -6.80, -5.20):
        for py in (0.10, 2.75, 5.40):
            sm.add_box((px - 0.14, py - 0.14, dz0), (px + 0.14, py + 0.14, dz_beam), mats["dunnage_steel"], bevel=0.006)
    # Longitudinal & transverse steel I-beams
    for px in (-8.40, -5.20):
        sm.add_box((px - 0.10, -0.10, dz_beam - 0.22), (px + 0.10, 5.60, dz_beam), mats["dunnage_steel"])
    for py in (0.10, 1.45, 2.75, 4.05, 5.40):
        sm.add_box((-8.55, py - 0.09, dz_beam - 0.20), (-5.05, py + 0.09, dz_beam), mats["dunnage_steel"])

    # 2) Twin Induced-Draft Counterflow Cooling Tower Cells on the Dunnage Frame!
    for cty in (1.35, 4.15):
        ctx = -6.80
        # Cold-water collection basin + sloped intake louver walls + upper FRP casing
        sm.add_box((ctx - 1.38, cty - 1.18, dz_beam), (ctx + 1.38, cty + 1.18, dz_beam + 0.55), mats["galv_steel"], bevel=0.01)
        sm.add_box((ctx - 1.30, cty - 1.10, dz_beam + 0.55), (ctx + 1.30, cty + 1.10, dz_beam + 1.35), mats["mech_louver"], uv_scale=1.5)
        sm.add_box((ctx - 1.42, cty - 1.22, dz_beam + 1.35), (ctx + 1.42, cty + 1.22, dz_beam + 2.55), mats["cooling_frp"], bevel=0.016)

        # Velocity-recovery top fan stack + 3D 6-blade axial fan + safety wire guard!
        fz = dz_beam + 2.55
        fan_r = 0.88
        sm.add_cylinder((ctx, cty, fz - 0.02), (ctx, cty, fz + 0.42), fan_r * 1.08, mats["cooling_frp"], segments=22)
        sm.add_cylinder((ctx, cty, fz), (ctx, cty, fz + 0.16), fan_r * 0.96, mats["mullion_charcoal"], segments=22)
        sm.add_cylinder((ctx, cty, fz + 0.12), (ctx, cty, fz + 0.34), 0.22, mats["galv_steel"], segments=12)
        for bi in range(6):
            ang = math.radians(bi * 60.0 + 12.0)
            rot_b = Matrix.Rotation(ang, 3, "Z") @ Matrix.Rotation(math.radians(22.0), 3, "X")
            bc = Vector((ctx + math.cos(ang) * fan_r * 0.54, cty + math.sin(ang) * fan_r * 0.54, fz + 0.24))
            sm.add_oriented_box(bc, (fan_r * 0.66, 0.19, 0.016), mats["stainless"], rot_matrix=rot_b)
        for ga in (0, 45, 90, 135):
            rad = math.radians(ga)
            dx, dy = math.cos(rad) * fan_r, math.sin(rad) * fan_r
            sm.add_cylinder((ctx - dx, cty - dy, fz + 0.41), (ctx + dx, cty + dy, fz + 0.41), 0.010, mats["galv_steel"], segments=6)

    # Elevated OSHA Catwalk & Access Ladder along +X side of Cooling Towers
    sm.add_box((-5.35, 0.20, dz_beam + 1.35), (-4.75, 5.30, dz_beam + 1.44), mats["galv_steel"])
    for gy in (0.25, 2.75, 5.25):
        sm.add_cylinder((-4.78, gy, dz_beam + 1.44), (-4.78, gy, dz_beam + 2.48), 0.020, mats["safety_yellow"], segments=8)
    for gz in (dz_beam + 1.96, dz_beam + 2.46):
        sm.add_cylinder((-4.78, 0.25, gz), (-4.78, 5.25, gz), 0.018, mats["safety_yellow"], segments=8)

    # 3) Insulated 250mm Stainless-Jacketed Condenser Water Supply & Return Header Pipes + Red Gate Valves!
    for pipe_idx, (py_off, p_z) in enumerate([(-0.22, Z_COOL_ROOF + 0.42), (0.22, Z_COOL_ROOF + 0.78)]):
        pts_hdr = [
            Vector((-6.80, 4.15 + py_off, dz_beam + 0.25)),
            Vector((-6.80, 4.15 + py_off, p_z)),
            Vector((-4.20, 4.15 + py_off, p_z)),
            Vector((-4.20, 0.65 + py_off, p_z)),
            Vector((-3.20, 0.65 + py_off, p_z)),
            Vector((-3.20, 0.65 + py_off, Z_COOL_ROOF)),
        ]
        sm.add_pipe_run(pts_hdr, 0.125, mats["stainless"], segments=14)
        # Red OS&Y isolation gate-valve handwheel
        vy = 2.40 + pipe_idx * 0.55
        sm.add_cylinder((-4.20, vy, p_z), (-4.20, vy, p_z + 0.28), 0.025, mats["brass"], segments=8)
        sm.add_cylinder((-4.20, vy, p_z + 0.28), (-4.20, vy, p_z + 0.32), 0.16, mats["fire_red"], segments=12)

    # 4) Dedicated Outdoor Air System (DOAS) Energy-Recovery AHU (+X Roof Zone: X = 5.4..8.4, Y = 1.6..5.4)
    sm.add_box((5.45, 1.65, Z_COOL_ROOF), (8.35, 5.35, Z_COOL_ROOF + 0.32), mats["galv_steel"], bevel=0.008)
    sm.add_box((5.38, 1.58, Z_COOL_ROOF + 0.32), (8.42, 5.42, Z_COOL_ROOF + 1.92), mats["cooling_frp"], bevel=0.016)
    sm.add_box((5.34, 2.10, Z_COOL_ROOF + 0.55), (5.40, 4.90, Z_COOL_ROOF + 1.68), mats["mech_louver"], uv_scale=1.5)
    # Rectangular supply & exhaust ducts into curbed roof penetrations
    for dy_d in (2.55, 4.35):
        sm.add_box((4.45, dy_d - 0.34, Z_COOL_ROOF), (5.42, dy_d + 0.34, Z_COOL_ROOF + 1.38), mats["galv_steel"], bevel=0.008)

    # 5) South-Tilted Rooftop Solar PV Supplemental Array (5 Panels along South Roof Zone Y = -2.55)
    tilt_m = Matrix.Rotation(math.radians(20.0), 3, "X")
    for px in (-7.20, -5.20, -3.20, -1.20, 0.80):
        pc = Vector((px, -2.55, Z_COOL_ROOF + 0.42))
        sm.add_cylinder((px - 0.65, -2.95, Z_COOL_ROOF), (px - 0.65, -2.95, Z_COOL_ROOF + 0.24), 0.022, mats["galv_steel"], segments=8)
        sm.add_cylinder((px + 0.65, -2.15, Z_COOL_ROOF), (px + 0.65, -2.15, Z_COOL_ROOF + 0.58), 0.022, mats["galv_steel"], segments=8)
        sm.add_oriented_box(pc, (1.68, 1.02, 0.044), mats["stainless"], rot_matrix=tilt_m, bevel=0.004)
        sm.add_oriented_box(pc + tilt_m @ Vector((0, 0, 0.015)), (1.60, 0.94, 0.024), mats["solar_pv"], rot_matrix=tilt_m, fit_uv_top=True)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 11. Rear Truck Loading Dock, Roll-Up Shutter & Backup Diesel Generator Room
# ---------------------------------------------------------------------------
def build_11_loading_dock_and_generator(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("11_Rear_Loading_Dock_And_Generator")

    ry = POD_Y1  # +8.80 m Rear Podium Wall

    # 1) Recessed Commercial Truck Loading Bay (X = -3.80 .. +0.40, Z = 0.16 .. 4.35m)
    # Concrete dock platform bumper ledge + molded black EPDM rubber dock bumpers!
    sm.add_box((-4.05, ry - 0.42, PLAZA_Z), (0.65, ry + 0.28, PLAZA_Z + 0.96), mats["concrete"], bevel=0.012, uv_scale=2.5)
    for bx in (-3.45, -1.70, 0.05):
        sm.add_box((bx - 0.22, ry + 0.26, PLAZA_Z + 0.32), (bx + 0.22, ry + 0.42, PLAZA_Z + 0.92), mats["rubber_black"], bevel=0.015)

    # Motorized Slatted Galvanized Steel Coiling Roll-Up Shutter Door + Hood Drum!
    sm.add_box((-3.78, ry - 0.28, PLAZA_Z + 0.96), (0.38, ry - 0.18, 4.28), mats["galv_steel"])
    zs = PLAZA_Z + 1.04
    while zs < 4.22:
        sm.add_box((-3.75, ry - 0.19, zs), (0.35, ry - 0.15, zs + 0.055), mats["stainless"])
        zs += 0.095
    sm.add_cylinder((-3.82, ry - 0.24, 4.18), (0.42, ry - 0.24, 4.18), 0.22, mats["mullion_charcoal"], segments=14)
    # Overhead yellow/black height clearance bar + yellow steel dock bollard goalposts
    sm.add_box((-3.95, ry + 0.02, 4.42), (0.55, ry + 0.16, 4.58), mats["safety_yellow"], bevel=0.008)
    for gx in (-4.18, 0.78):
        sm.add_cylinder((gx, ry + 0.55, PLAZA_Z), (gx, ry + 0.55, PLAZA_Z + 1.22), 0.095, mats["safety_yellow"], segments=12)

    # 2) Rear Hollow-Metal Service Exit Door + Concrete Stoop + Pipe Rail + Vapor Security Light (X = 2.20..3.50)
    sm.add_box((2.05, ry, PLAZA_Z), (3.65, ry + 0.95, PLAZA_Z + 0.18), mats["concrete"], bevel=0.01)
    sm.add_box((2.20, ry - 0.22, PLAZA_Z + 0.18), (3.50, ry - 0.12, 2.65), mats["galv_steel"], bevel=0.006)
    sm.add_box((2.68, ry + 0.01, 2.82), (3.02, ry + 0.16, 3.02), mats["crown_led"], bevel=0.008)
    sm.add_pipe_run(
        [(3.58, ry + 0.88, PLAZA_Z + 0.18), (3.58, ry + 0.88, PLAZA_Z + 1.06), (3.58, ry + 0.02, PLAZA_Z + 1.06)],
        0.020,
        mats["galv_steel"],
        segments=8,
    )

    # Upper mezzanine acoustic louver grille on +Y (X = 5.40..8.60, Z = 4.90..6.80)
    sm.add_box((5.40, ry - 0.26, 4.90), (8.60, ry - 0.04, 6.80), mats["mech_louver"], uv_scale=1.5)

    # 3) Emergency Diesel Generator Acoustic Louver Bays on Left (-X at X = -10.80) + Stainless Flue Riser!
    lx = POD_X0
    for y0_l, y1_l in [(POD_Y1 - 6.20, POD_Y1 - 2.20), (POD_Y1 - 12.00, POD_Y1 - 8.40)]:
        sm.add_box((lx + 0.04, y0_l, 1.10), (lx + 0.28, y1_l, 3.60), mats["mech_louver"], uv_scale=1.5)
        sm.add_box((lx - 0.04, y0_l - 0.06, 1.04), (lx + 0.08, y1_l + 0.06, 1.12), mats["champagne_bronze"])
        sm.add_box((lx - 0.04, y0_l - 0.06, 3.58), (lx + 0.08, y1_l + 0.06, 3.66), mats["champagne_bronze"])

    # Insulated Brushed-Stainless Generator Exhaust Riser + Acoustic Silencer Drum on Rear/Left Corner
    ex_x, ex_y = -9.95, ry + 0.26
    sm.add_cylinder((ex_x, ex_y, 2.80), (ex_x, ex_y, 4.65), 0.24, mats["stainless"], segments=16)
    sm.add_pipe_run(
        [(ex_x, ry - 0.10, 2.65), (ex_x, ex_y, 2.65), (ex_x, ex_y, 8.95)],
        0.11,
        mats["stainless"],
        segments=12,
    )

    return sm.build_object()


# ---------------------------------------------------------------------------
# 12. High-Rise Standpipe/Sprinkler FDCs, 3-Phase Pad Transformer & Utility Meters
# ---------------------------------------------------------------------------
def build_12_fire_and_utility_vaults(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("12_Fire_LifeSafety_And_Utility_Vaults")

    # 1) Pad-Mounted 3-Phase Utility Transformer + Concrete Vault Pad + OSHA Bollards (-X Apron: X = -12.45, Y = 5.40)
    tx, ty = -12.45, 5.40
    sm.add_box((tx - 1.05, ty - 1.15, PLAZA_Z), (tx + 1.05, ty + 1.15, PLAZA_Z + 0.16), mats["concrete"], bevel=0.01)
    sm.add_box((tx - 0.86, ty - 0.92, PLAZA_Z + 0.16), (tx + 0.86, ty + 0.92, PLAZA_Z + 1.78), mats["transformer_green"], bevel=0.022)
    # Cooling radiator fins on rear of transformer + padlock latch bar
    for fy in (-0.65, -0.45, -0.25, -0.05, 0.15, 0.35, 0.55):
        sm.add_box((tx - 0.96, ty + fy - 0.02, PLAZA_Z + 0.32), (tx - 0.84, ty + fy + 0.02, PLAZA_Z + 1.58), mats["transformer_green"])
    sm.add_box((tx + 0.85, ty - 0.12, PLAZA_Z + 0.95), (tx + 0.91, ty + 0.12, PLAZA_Z + 1.25), mats["safety_yellow"])
    for bx_o in (-1.20, 1.20):
        for by_o in (-1.28, 1.28):
            sm.add_cylinder((tx + bx_o, ty + by_o, PLAZA_Z), (tx + bx_o, ty + by_o, PLAZA_Z + 1.08), 0.085, mats["safety_yellow"], segments=12)

    # 2) High-Rise Twin Fire Department Connections (Standpipe + Auto Sprinkler!) on +X Service Corner (X = 10.80, Y = 7.45)
    # Wait: POD_X1 = 10.80 has colonnade pier at Y = 8.25; let's mount FDC cleanly on Rear Wall (+Y = 8.80, X = 6.80)!
    fx, fy = 6.80, POD_Y1
    for dx_fdc in (-0.38, 0.38):
        cx = fx + dx_fdc
        sm.add_cylinder((cx, fy, 1.02), (cx, fy + 0.05, 1.02), 0.14, mats["brass"], segments=14)
        sm.add_cylinder((cx, fy, 1.02), (cx, fy + 0.24, 1.02), 0.062, mats["brass"], segments=12)
        for in_x in (-0.10, 0.10):
            sm.add_cylinder((cx, fy + 0.22, 1.02), (cx + in_x, fy + 0.35, 0.98), 0.048, mats["brass"], segments=10)
            sm.add_cylinder((cx + in_x, fy + 0.34, 0.98), (cx + in_x, fy + 0.38, 0.98), 0.060, mats["fire_red"], segments=10)

    # High-Rise Standpipe & Sprinkler Enameled Sign + Knox Box + Fire Alarm Strobe Bell
    sm.add_oriented_box((fx, fy + 0.025, 1.48), (0.96, 0.03, 0.44), mats["sign_fdc"], yaw=math.pi, fit_uv_front=True)
    sm.add_box((fx + 0.72, fy - 0.02, 1.32), (fx + 0.96, fy + 0.08, 1.56), mats["mullion_charcoal"], bevel=0.006)
    sm.add_cylinder((fx, fy + 0.02, 2.32), (fx, fy + 0.09, 2.32), 0.13, mats["fire_red"], segments=14)

    # 3) Commercial Smart Electric Switchgear Meter Cabinet + Gas Regulator Assembly (+Y, X = -7.20..-5.20)
    sm.add_box((-7.65, fy + 0.01, 0.95), (-5.85, fy + 0.24, 1.92), mats["galv_steel"], bevel=0.010)
    for mx_i in (-7.25, -6.75, -6.25):
        sm.add_cylinder((mx_i, fy + 0.24, 1.52), (mx_i, fy + 0.33, 1.52), 0.10, mats["glass_balustrade"], segments=14)
        sm.add_cylinder((mx_i, fy + 0.22, 1.52), (mx_i, fy + 0.25, 1.52), 0.115, mats["mullion_charcoal"], segments=14)

    # Commercial Refuse & Recycling Compactor Bins in Rear Service Bay (X = -9.60..-7.90)
    for bx_d, mat_d in [(-9.55, mats["transformer_green"]), (-8.40, mats["spandrel_glass"])]:
        sm.add_box((bx_d - 0.48, fy + 0.22, PLAZA_Z + 0.10), (bx_d + 0.48, fy + 1.05, PLAZA_Z + 1.18), mat_d, bevel=0.015)
        sm.add_box((bx_d - 0.50, fy + 0.19, PLAZA_Z + 1.16), (bx_d + 0.50, fy + 1.08, PLAZA_Z + 1.28), mats["rubber_black"], bevel=0.012)

    return sm.build_object()


# ---------------------------------------------------------------------------
# Calibrated Golden-Hour Physical Daylight + Lobby/Crown Architectural Lighting
# ---------------------------------------------------------------------------
def build_architectural_lighting() -> None:
    scene = bpy.context.scene

    world = bpy.data.worlds.new("Meridian_Architectural_Sky")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")

    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(30.0)
    sky.sun_rotation = math.radians(46.0)
    sky.air_density = 1.20
    sky.dust_density = 1.10

    bg_sky = nt.nodes.new("ShaderNodeBackground")
    bg_sky.inputs["Strength"].default_value = 0.11

    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.095, 0.112, 0.138, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")

    nt.links.new(sky.outputs["Color"], bg_sky.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_sky.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    scene.world = world

    sun_data = bpy.data.lights.new("Meridian_Sun_Key", type="SUN")
    sun_data.energy = 2.55
    sun_data.color = (1.0, 0.93, 0.82)
    sun_data.angle = math.radians(1.1)
    sun_obj = bpy.data.objects.new("Meridian_Sun_Key", sun_data)
    sun_obj.location = (28.0, -26.0, 62.0)
    sun_obj.rotation_euler = (math.radians(56.0), math.radians(14.0), math.radians(44.0))
    scene.collection.objects.link(sun_obj)

    # Direct-Sampled Warm Area Lights inside the Double-Height Corporate Lobby & Bank
    for lname, loc, watts, sx_l, sy_l in [
        ("Light_Lobby_Center", (0.0, -2.8, 6.8), 420.0, 8.5, 4.5),
        ("Light_Lobby_West", (-6.8, -2.8, 6.8), 260.0, 4.5, 4.0),
        ("Light_Private_Bank", (6.8, 2.2, 6.8), 280.0, 4.0, 6.5),
    ]:
        ldata = bpy.data.lights.new(lname, type="AREA")
        ldata.energy = watts
        ldata.color = (1.0, 0.88, 0.68)
        ldata.shape = "RECTANGLE"
        ldata.size = sx_l
        ldata.size_y = sy_l
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = loc
        scene.collection.objects.link(lobj)


def build_meridian_financial() -> list[bpy.types.Object]:
    clear_scene()
    tex_dir = ensure_all_textures(THIS_DIR / "textures")
    mats = build_materials(tex_dir)

    built_objs = [
        build_01_plaza_and_monument(mats),
        build_02_travertine_podium(mats),
        build_03_revolving_doors_and_lobby_glass(mats),
        build_04_core_slabs_and_interiors(mats),
        build_05_curtain_wall_spandrels(mats),
        build_06_curtain_wall_mullions_and_glass(mats),
        build_07_setback_sky_terrace(mats),
        build_08_illuminated_crown(mats),
        build_09_roof_penthouse_and_bmu(mats),
        build_10_cooling_towers_and_plant(mats),
        build_11_loading_dock_and_generator(mats),
        build_12_fire_and_utility_vaults(mats),
    ]

    bpy.ops.object.select_all(action="DESELECT")
    for o in built_objs:
        o.select_set(True)
    if built_objs:
        bpy.context.view_layer.objects.active = built_objs[0]
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.select_all(action="DESELECT")

    build_architectural_lighting()
    return built_objs


if __name__ == "__main__":
    build_meridian_financial()

    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if "--export-blend" in argv:
        idx = argv.index("--export-blend")
        if idx + 1 < len(argv):
            blend_out = Path(argv[idx + 1]).resolve()
            blend_out.parent.mkdir(parents=True, exist_ok=True)
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=str(blend_out), compress=True)
            print(f"[EXPORT] Saved packed .blend -> {blend_out}")
    if "--export-glb" in argv:
        idx = argv.index("--export-glb")
        if idx + 1 < len(argv):
            glb_out = Path(argv[idx + 1]).resolve()
            glb_out.parent.mkdir(parents=True, exist_ok=True)
            bpy.ops.export_scene.gltf(
                filepath=str(glb_out),
                export_format="GLB",
                export_apply=True,
                export_materials="EXPORT",
            )
            print(f"[EXPORT] Saved binary glTF .glb -> {glb_out}")
