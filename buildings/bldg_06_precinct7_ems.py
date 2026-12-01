#!/usr/bin/env python3
"""Building 06 — Precinct 7 Urgent Care & Fire-EMS Station (700 Civic Parkway).

Municipal 3-Story Emergency Response, Drive-Thru Apparatus Station & 24/7 Urgent Care:
- Lot footprint: 22.0 m x 18.0 m, Z = [0.000, 19.600] m (including 7.2 m rooftop comms tower)
- Reinforced concrete apparatus driveway apron with slotted cast-iron trench drain
- Two 4.2 m x 4.4 m drive-thru apparatus/ambulance bays framed in high-visibility red
  powder-coated aluminum portals with four-fold red glazed sectional doors & Red/Green beacons
- Dedicated 24/7 Urgent Care & Ambulance Drop-Off on +X with 3.2 m cantilevered canopy,
  illuminated red medical cross & automatic sliding glass doors
- Upper 2 stories clad in crisp glazed ivory-white ceramic rainscreen tiles with
  horizontal clinical ribbon windows, extruded aluminum brise-soleil sunshades & glazed stair tower
- Visible epoxy-floored apparatus bay interior with Fire Engine / Medic rig silhouette,
  brass fireman's pole shaft, and bright cool-white LED ceiling bays
- Rooftop white TPO cool-roof, hose-drying bulkhead, medical HEPA/DOAS AHU, 6 solar PV panels,
  and a 7.2 m galvanized lattice radio/dispatch communications tower with microwave drum & FAA beacon
- Rear fenced resilience yard with acoustic backup diesel generator, exhaust silencer stack,
  ATS cabinet, caged oxygen/med-gas cylinder manifold, rear drive-thru doors & brass Siamese FDC

Coordinate & Export Standard:
- Primary Arterial & Drive-Thru Apparatus Bays: -Y (Azimuth = 0 deg)
- Cross Street & 24/7 Urgent Care Ambulance Canopy: +X (Azimuth = +90 deg)
- Rear Drive-Thru Exit & Resilience Generator Yard: +Y (Azimuth = 180 deg)
- West Stairwell Tower Side: -X (Azimuth = -90 deg)
- Vertical Axis: +Z Up, Street Roadway Datum at Z = 0.000 m
"""

from __future__ import annotations

import argparse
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


class PrecinctMesh(SubsystemMesh):
    """Convenience wrapper for clean manifold BMesh civic emergency architecture."""

    def box(self, p0: tuple[float, float, float], p1: tuple[float, float, float], mat: bpy.types.Material, uv_scale: float = 1.6):
        return self.add_box(p0, p1, mat, uv_scale=uv_scale)

    def cylinder(self, p0: tuple[float, float, float], p1: tuple[float, float, float], radius: float, mat: bpy.types.Material, segments: int = 12):
        return self.add_cylinder(p0, p1, radius, mat=mat, segments=segments)

    def ramp_y(self, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, mat: bpy.types.Material):
        z_bot = min(z0, z1) - 0.12
        pts = [(x0, y0, z_bot), (x1, y0, z_bot), (x1, y1, z_bot), (x0, y1, z_bot),
               (x0, y0, z0),    (x1, y0, z0),    (x1, y1, z1),    (x0, y1, z1)]
        m_idx = self.mat_slot(mat)
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        faces = []
        for q in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (3, 0, 4, 7), (1, 2, 6, 5)]:
            try:
                f = self.bm.faces.new([vs[i] for i in q])
                f.material_index = m_idx
                faces.append(f)
            except ValueError:
                pass
        self._assign_triplanar_uv(faces, 1.6)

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

    m["ceramic"] = lib.textured_pbr(
        "Mat_Glazed_Ceramic_Rainscreen",
        "ceramic_tile_albedo.png",
        "ceramic_tile_normal.png",
        "ceramic_tile_rough.png",
        normal_strength=1.05,
    )
    m["precast"] = lib.textured_pbr(
        "Mat_Architectural_Precast_Concrete",
        "precast_panel_albedo.png",
        "precast_panel_normal.png",
        "precast_panel_rough.png",
        normal_strength=0.95,
    )
    m["sidewalk"] = lib.textured_pbr(
        "Mat_Concrete_Apron",
        "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png",
        "concrete_sidewalk_roughness.png",
        normal_strength=0.85,
    )
    m["tpo_roof"] = lib.textured_pbr(
        "Mat_TPO_CoolRoof",
        "tpo_coolroof_albedo.png",
        "tpo_coolroof_normal.png",
        "tpo_coolroof_rough.png",
        normal_strength=0.80,
    )
    m["louver_mech"] = lib.textured_pbr(
        "Mat_Acoustic_Louver",
        "louver_mech_albedo.png",
        "louver_mech_normal.png",
        "louver_mech_rough.png",
        metallic=0.72,
        normal_strength=1.20,
    )
    m["solar_pv"] = lib.textured_pbr(
        "Mat_Monocrystalline_Solar_PV", "solar_pv_albedo.png", roughness_val=0.14, metallic=0.18
    )

    m["sign_precinct"] = lib.textured_pbr("Mat_Sign_Precinct_EMS", "sign_precinct_ems.png", roughness_val=0.25)
    m["sign_urgent"] = lib.textured_pbr("Mat_Sign_Urgent_Care", "sign_urgent_care.png", roughness_val=0.25)
    m["sign_bays"] = lib.textured_pbr("Mat_Sign_Apparatus_Bays", "sign_bay_numbers.png", roughness_val=0.30)
    m["sign_fdc"] = lib.textured_pbr("Mat_Sign_FDC", "sign_fdc_plate.png", roughness_val=0.35)

    m["asphalt"] = lib.solid_pbr("Mat_Asphalt_Road", (0.11, 0.115, 0.125), roughness=0.88)
    m["granite_curb"] = lib.solid_pbr("Mat_Granite_Curb", (0.46, 0.45, 0.43), roughness=0.66)
    m["fire_red"] = lib.solid_pbr("Mat_FireEngine_Red", (0.76, 0.08, 0.08), metallic=0.25, roughness=0.26)
    m["white_panel"] = lib.solid_pbr("Mat_Clinical_White_Aluminum", (0.92, 0.93, 0.95), metallic=0.20, roughness=0.28)
    m["alum_dark"] = lib.solid_pbr("Mat_Anodized_Dark_Aluminum", (0.16, 0.18, 0.21), metallic=0.84, roughness=0.36)
    m["galv_steel"] = lib.solid_pbr("Mat_Galvanized_Steel", (0.64, 0.66, 0.68), metallic=0.86, roughness=0.34)
    m["stainless"] = lib.solid_pbr("Mat_Brushed_Stainless", (0.78, 0.80, 0.82), metallic=0.92, roughness=0.24)
    m["brass"] = lib.solid_pbr("Mat_Polished_Brass", (0.80, 0.62, 0.24), metallic=0.92, roughness=0.20)
    m["epoxy_floor"] = lib.solid_pbr("Mat_Apparatus_Epoxy_Floor", (0.48, 0.50, 0.52), roughness=0.24)
    m["safety_yellow"] = lib.solid_pbr("Mat_Safety_Yellow", (0.90, 0.68, 0.04), roughness=0.36)
    m["gen_tan"] = lib.solid_pbr("Mat_Generator_Enclosure", (0.52, 0.54, 0.52), metallic=0.40, roughness=0.45)
    m["o2_green"] = lib.solid_pbr("Mat_Medical_Oxygen_Green", (0.10, 0.48, 0.22), metallic=0.35, roughness=0.34)

    m["glass_clear"] = lib.make_arch_glass("Mat_Clinical_LowE_Glass", tint=(0.76, 0.88, 0.94), roughness=0.04, alpha=0.26)
    m["light_cool"] = lib.solid_pbr("Mat_Clinical_Cool_LED", (0.90, 0.96, 1.0), roughness=0.2, emission_color=(0.90, 0.96, 1.0), emission_strength=6.5)
    m["light_red_beacon"] = lib.solid_pbr("Mat_Red_Emergency_Beacon", (1.0, 0.08, 0.06), roughness=0.15, emission_color=(1.0, 0.08, 0.06), emission_strength=9.0)
    m["light_green_beacon"] = lib.solid_pbr("Mat_Green_Bay_Signal", (0.10, 0.92, 0.34), roughness=0.15, emission_color=(0.10, 0.92, 0.34), emission_strength=7.5)

    return lib, m


# ---------------------------------------------------------------------------
# Subsystem 01: Apparatus Driveway Apron, Slotted Trench Drain & Streetscape
# ---------------------------------------------------------------------------
def build_01_apron_and_streetscape(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("01_Apron_TrenchDrain_And_Streetscape")
    s.box((-11.0, -9.0, 0.00), (11.0, 9.0, 0.02), m["asphalt"])
    s.box((-10.4, -8.4, 0.02), (10.4, 8.4, 0.16), m["sidewalk"])

    # Granite curbs around perimeter (leaving flush apparatus driveway curb-cut at X in [-7.6, +2.6])
    s.box((-10.4, -8.56, 0.0), (-7.8, -8.40, 0.165), m["granite_curb"])
    s.box((2.8, -8.56, 0.0), (10.4, -8.40, 0.165), m["granite_curb"])
    s.box((10.40, -8.4, 0.0), (10.56, 8.4, 0.165), m["granite_curb"])
    s.box((-10.56, -8.4, 0.0), (-10.40, 8.4, 0.165), m["granite_curb"])
    s.box((-10.4, 8.40, 0.0), (10.4, 8.56, 0.165), m["granite_curb"])

    # Slotted Cast-Iron Trench Drain across Apparatus Driveway Apron
    s.box((-7.6, -6.10, 0.15), (2.6, -5.82, 0.175), m["alum_dark"])

    # Safety-yellow driveway lane markings & bollards
    for bx in (-7.8, -2.5, 2.8):
        s.cylinder((bx, -6.25, 0.16), (bx, -6.25, 1.15), 0.09, m["safety_yellow"], segments=10)

    # ADA Corner tactile warning pad at (+9.5, -8.0)
    s.box((8.8, -8.35, 0.155), (10.0, -7.75, 0.172), m["safety_yellow"])

    # Modern LED Municipal Streetlamps
    for lx, ly in [(-9.8, -8.0), (9.8, -8.0), (9.8, 7.6)]:
        s.cylinder((lx, ly, 0.16), (lx, ly, 4.40), 0.07, m["alum_dark"], segments=10)
        s.box((lx - 0.12, ly - 0.12, 4.40), (lx + 0.45, ly + 0.12, 4.54), m["alum_dark"])
        s.box((lx + 0.05, ly - 0.08, 4.37), (lx + 0.40, ly + 0.08, 4.42), m["light_cool"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 02: Architectural Precast Concrete Base & Red Apparatus Portals
# ---------------------------------------------------------------------------
def build_02_precast_base_and_portals(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("02_Precast_Concrete_Base_And_Portals")

    # Ground-floor structural footprint: X in [-8.6, +6.6], Y in [-5.4, +5.4], Z = 0.16 -> 5.00 m
    # Solid precast piers framing the two 4.2m apparatus bays on -Y
    s.box((-8.60, -5.40, 0.16), (-7.20, -4.90, 5.00), m["precast"])
    s.box((-3.00, -5.40, 0.16), (-2.00, -4.90, 5.00), m["precast"])
    s.box((2.20, -5.40, 0.16), (6.60, -4.90, 5.00), m["precast"])
    # Spandrel lintel above apparatus bays
    s.box((-8.60, -5.40, 4.55), (6.60, -4.90, 5.00), m["precast"])

    # West (-X) and East (+X) ground-story precast walls
    s.box((-8.60, -4.90, 0.16), (-8.10, 5.40, 5.00), m["precast"])
    s.box((6.10, -4.90, 0.16), (6.60, 5.40, 5.00), m["precast"])
    # Rear (+Y) piers framing rear drive-thru exit bays
    s.box((-8.10, 4.90, 0.16), (-7.20, 5.40, 5.00), m["precast"])
    s.box((-3.00, 4.90, 0.16), (-2.00, 5.40, 5.00), m["precast"])
    s.box((2.20, 4.90, 0.16), (6.10, 5.40, 5.00), m["precast"])
    s.box((-8.10, 4.90, 4.55), (6.10, 5.40, 5.00), m["precast"])

    # High-Visibility Red Powder-Coated Aluminum Apparatus Portal Frames (-Y)
    for bx0, bx1 in [(-7.20, -3.00), (-2.00, 2.20)]:
        s.box((bx0 - 0.14, -5.56, 0.16), (bx0 + 0.08, -5.36, 4.68), m["fire_red"])
        s.box((bx1 - 0.08, -5.56, 0.16), (bx1 + 0.14, -5.36, 4.68), m["fire_red"])
        s.box((bx0 - 0.14, -5.56, 4.50), (bx1 + 0.14, -5.36, 4.72), m["fire_red"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 03: Four-Fold Red Glazed Apparatus Bay Doors & Traffic Beacons
# ---------------------------------------------------------------------------
def build_03_apparatus_doors_and_beacons(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("03_Apparatus_Bay_BiFold_Doors_And_Beacons")

    # Bay 1 (Engine 7: X in [-7.12, -3.08], CLOSED) & Bay 2 (Medic 7: X in [-1.92, +2.12], PARTIALLY OPEN)
    for idx, (bx0, bx1) in enumerate([(-7.12, -3.08), (-1.92, 2.12)]):
        z_bot = 0.18 if idx == 0 else 2.55
        # Red sectional frame
        s.box((bx0, -5.36, z_bot), (bx1, -5.24, 4.50), m["fire_red"])
        # Glazed vision lites across upper sectional panels
        for row_z in (2.80, 3.65):
            if row_z >= z_bot:
                for i in range(4):
                    px0 = bx0 + 0.18 + i * 0.94
                    s.box((px0, -5.38, row_z), (px0 + 0.78, -5.22, row_z + 0.62), m["glass_clear"])
        # Overhead Red/Green Bay Traffic Signal Beacons
        cx = 0.5 * (bx0 + bx1)
        s.box((cx - 0.28, -5.62, 4.74), (cx + 0.28, -5.44, 5.02), m["alum_dark"])
        s.cylinder((cx - 0.12, -5.64, 4.88), (cx - 0.12, -5.60, 4.88), 0.08, m["light_red_beacon"], segments=10)
        s.cylinder((cx + 0.12, -5.64, 4.88), (cx + 0.12, -5.60, 4.88), 0.08, m["light_green_beacon"], segments=10)

    # Apparatus Bay Header Signage ("ENGINE 7 | MEDIC 7 · KEEP CLEAR", 768x128 -> 6:1)
    s.quad_uv((-4.90, -5.44, 5.06), (-0.10, -5.44, 5.06), (-0.10, -5.44, 5.86), (-4.90, -5.44, 5.86), m["sign_bays"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 04: 24/7 Urgent Care Cantilevered Canopy & Ambulance Drop-Off (+X)
# ---------------------------------------------------------------------------
def build_04_urgent_care_canopy(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("04_Urgent_Care_Canopy_And_Ambulance_Dropoff")

    # Dedicated Urgent Care Entry & Ambulance Drop-Off on +X (X = 6.60 -> 9.80, Y = -4.20 -> +2.40)
    # Cantilevered White & Red Steel Weather Canopy (Z = 3.95 -> 4.55 m)
    s.box((6.55, -4.20, 4.05), (9.80, 2.40, 4.55), m["white_panel"])
    s.box((6.55, -4.24, 3.96), (9.84, 2.44, 4.08), m["fire_red"])
    # Twin stainless support columns at outer ambulance drop-off edge
    for cy in (-3.80, 2.00):
        s.cylinder((9.45, cy, 0.16), (9.45, cy, 4.05), 0.14, m["stainless"], segments=12)
    # Under-canopy bright cool-white LED panels
    for ly in (-2.4, -0.9, 0.6):
        s.box((7.50, ly - 0.45, 3.94), (8.90, ly + 0.45, 4.00), m["light_cool"])

    # Illuminated "URGENT CARE 24/7" Fascia Signs on +X and -Y of Canopy (768x192 -> 4:1)
    s.quad_uv((9.82, -2.00, 4.04), (9.82, 0.20, 4.04), (9.82, 0.20, 4.59), (9.82, -2.00, 4.59), m["sign_urgent"])
    s.quad_uv((7.10, -4.25, 4.04), (9.30, -4.25, 4.04), (9.30, -4.25, 4.59), (7.10, -4.25, 4.59), m["sign_urgent"])

    # Automatic Sliding Glass Emergency Entry Doors on +X wall
    s.box((6.52, -2.40, 0.16), (6.68, 0.60, 3.10), m["alum_dark"])
    s.box((6.54, -2.20, 0.24), (6.66, 0.40, 2.95), m["glass_clear"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 05: Glazed Ceramic Rainscreen Upper Stories & Main Precinct Fascia
# ---------------------------------------------------------------------------
def build_05_ceramic_rainscreen(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("05_Glazed_Ceramic_Rainscreen_Upper")

    # Upper 2 Clinical / Operations Stories (Z = 5.00 -> 12.40 m)
    # Horizontal ceramic spandrel bands wrapping full perimeter (leaving ribbon window openings)
    for z0, z1 in [(5.00, 6.20), (8.40, 9.60), (11.60, 12.40)]:
        s.box((-8.60, -5.40, z0), (6.60, -4.90, z1), m["ceramic"])
        s.box((-8.60, 4.90, z0), (6.60, 5.40, z1), m["ceramic"])
        s.box((-8.60, -4.90, z0), (-8.10, 4.90, z1), m["ceramic"])
        s.box((6.10, -4.90, z0), (6.60, 4.90, z1), m["ceramic"])

    # Solid Corner Ceramic Piers between ribbon windows
    for z0, z1 in [(6.20, 8.40), (9.60, 11.60)]:
        s.box((-8.60, -5.40, z0), (-6.80, -4.90, z1), m["ceramic"])
        s.box((4.80, -5.40, z0), (6.60, -4.90, z1), m["ceramic"])
        s.box((-8.60, 4.90, z0), (-6.80, 5.40, z1), m["ceramic"])
        s.box((4.80, 4.90, z0), (6.60, 5.40, z1), m["ceramic"])

    # High-Visibility Red Horizontal Accent Band & Main "PRECINCT 7 · FIRE-EMS" Sign (1024x192 -> 5.33:1)
    s.box((-8.66, -5.46, 12.10), (6.66, 5.46, 12.42), m["fire_red"])
    s.quad_uv((-3.40, -5.48, 11.50), (1.40, -5.48, 11.50), (1.40, -5.48, 12.40), (-3.40, -5.48, 12.40), m["sign_precinct"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 06: Clinical Ribbon Windows, Aluminum Brise-Soleil & Stair Tower
# ---------------------------------------------------------------------------
def build_06_ribbon_windows_and_sunshades(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("06_Clinical_Ribbon_Windows_And_Sunshades")

    # Continuous Horizontal Clinical Ribbon Windows on Floors 2 & 3 (-Y, +Y, +X, -X)
    for z0, z1 in [(6.20, 8.40), (9.60, 11.60)]:
        # Front (-Y) & Rear (+Y) ribbon glass
        s.box((-6.80, -5.20, z0), (4.80, -5.12, z1), m["glass_clear"])
        s.box((-6.80, 5.12, z0), (4.80, 5.20, z1), m["glass_clear"])
        # Vertical aluminum mullions
        for i in range(9):
            mx = -6.80 + i * 1.45
            s.box((mx - 0.04, -5.26, z0), (mx + 0.04, -5.08, z1), m["alum_dark"])
            s.box((mx - 0.04, 5.08, z0), (mx + 0.04, 5.26, z1), m["alum_dark"])
        # Extruded Aluminum Horizontal Brise-Soleil Sunshade Louver above Front Ribbon Windows
        s.box((-6.80, -5.90, z1 - 0.06), (4.80, -5.36, z1 + 0.04), m["galv_steel"])

        # East (+X) & West (-X) ribbon glass
        s.box((6.28, -4.90, z0), (6.36, 4.90, z1), m["glass_clear"])
        s.box((-8.36, -4.90, z0), (-8.28, 4.90, z1), m["glass_clear"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 07: Interior Apparatus Bay, Fire Engine Silhouette & Clinic Floors
# ---------------------------------------------------------------------------
def build_07_interior_bay_and_clinic(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("07_Interior_Apparatus_Bay_And_Clinic")

    # Ground-Floor Epoxy Apparatus Bay Floor + Upper Clinical Floor Slabs
    s.box((-8.05, -4.85, 0.16), (6.05, 4.85, 0.24), m["epoxy_floor"])
    for fz in (5.00, 8.60):
        s.box((-8.05, -4.85, fz), (6.05, 4.85, fz + 0.24), m["precast"])

    # Stylized Parked Red Fire Engine / EMS Rig Silhouette visible inside Bay 2 (X = +0.1)
    s.box((-1.25, -3.40, 0.65), (1.45, 2.80, 2.45), m["fire_red"])
    s.box((-1.15, -3.30, 1.55), (1.35, -1.60, 2.35), m["glass_clear"])
    s.box((-0.90, -3.10, 2.45), (1.10, -2.70, 2.65), m["light_red_beacon"])

    # Polished Brass Fireman's Pole descending from Floor 2 to Apparatus Bay
    s.cylinder((3.40, -1.20, 0.24), (3.40, -1.20, 8.60), 0.045, m["brass"], segments=12)

    # Bright Cool-White LED Ceiling Strips inside Apparatus Bay & Upper Clinic
    for fz in (4.80, 8.40, 11.90):
        for lx in (-5.0, 0.0, 3.8):
            s.box((lx - 0.85, -2.80, fz), (lx + 0.85, 2.80, fz + 0.08), m["light_cool"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 08: White TPO Cool-Roof, Parapet Coping & Hose-Drying Bulkhead
# ---------------------------------------------------------------------------
def build_08_roof_and_bulkhead(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("08_Parapet_TPO_Roof_And_Bulkhead")

    # White TPO Cool-Roof Deck (Z = 12.15 -> 12.40 m)
    s.box((-8.10, -4.90, 12.15), (6.10, 4.90, 12.40), m["tpo_roof"])

    # Perimeter Parapet Wall & Aluminum Coping (Z = 12.40 -> 13.30 m)
    s.box((-8.60, -5.40, 12.40), (6.60, -5.05, 13.30), m["ceramic"])
    s.box((-8.60, 5.05, 12.40), (6.60, 5.40, 13.30), m["ceramic"])
    s.box((-8.60, -5.05, 12.40), (-8.25, 5.05, 13.30), m["ceramic"])
    s.box((6.25, -5.05, 12.40), (6.60, 5.05, 13.30), m["ceramic"])

    # Stairwell & Hose-Drying Tower Bulkhead at West Corner (Z = 12.40 -> 15.60 m)
    s.box((-8.10, 1.20, 12.40), (-4.60, 4.90, 15.60), m["precast"])
    s.box((-8.18, 1.12, 15.60), (-4.52, 4.98, 15.76), m["fire_red"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 09: 7.2 m Rooftop Galvanized Lattice Radio/Dispatch Comms Tower
# ---------------------------------------------------------------------------
def build_09_lattice_comms_tower(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("09_Rooftop_Lattice_Comms_Tower")

    tx, ty = -6.35, 3.05  # mounted atop Hose-Drying Bulkhead (Z = 15.76 -> 19.60 m) or deck
    z0 = 15.76
    # 4 tapered lattice legs rising to Z = 19.40 m
    corners = [(-0.55, -0.55), (0.55, -0.55), (0.55, 0.55), (-0.55, 0.55)]
    top_c = [(-0.22, -0.22), (0.22, -0.22), (0.22, 0.22), (-0.22, 0.22)]
    for (x0, y0), (x1, y1) in zip(corners, top_c):
        s.cylinder((tx + x0, ty + y0, z0), (tx + x1, ty + y1, 19.35), 0.035, m["galv_steel"], segments=8)
    # Horizontal & diagonal lattice cross-bracing rings
    for frac in (0.33, 0.66, 0.98):
        z_ring = z0 + frac * (19.35 - z0)
        h_ring = 0.55 * (1.0 - frac) + 0.22 * frac
        s.box((tx - h_ring, ty - h_ring, z_ring - 0.025), (tx + h_ring, ty + h_ring, z_ring + 0.025), m["galv_steel"])

    # Microwave Dispatch Drum & VHF/UHF Whip Antennas
    s.cylinder((tx + 0.35, ty, 18.20), (tx + 0.65, ty, 18.20), 0.36, m["white_panel"], segments=14)
    s.cylinder((tx, ty, 19.35), (tx, ty, 19.52), 0.04, m["galv_steel"], segments=8)
    # Glowing Red FAA Obstruction Beacon at Z = 19.60 m
    s.cylinder((tx, ty, 19.50), (tx, ty, 19.60), 0.09, m["light_red_beacon"], segments=10)

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 10: Rooftop Medical HEPA/DOAS HVAC & 6 Solar PV Backup Panels
# ---------------------------------------------------------------------------
def build_10_medical_hvac_and_solar(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("10_Rooftop_Medical_HVAC_And_Solar")

    # Medical-Grade HEPA/DOAS Air-Handling Unit + Flanged Ductwork
    s.box((-3.20, 0.60, 12.40), (1.40, 3.60, 14.30), m["galv_steel"])
    s.box((-2.20, -0.40, 12.90), (-1.20, 0.60, 13.70), m["galv_steel"])
    s.box((0.20, -0.40, 12.90), (0.95, 0.60, 13.70), m["galv_steel"])

    # 6 South-Tilted Monocrystalline Solar PV Panels (Resilient Microgrid)
    for row in range(2):
        py = -3.40 + row * 1.90
        for col in range(3):
            px = -2.20 + col * 2.50
            s.ramp_y(px - 1.05, px + 1.05, py - 0.65, py + 0.65, 12.75, 13.25, m["solar_pv"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 11: Rear Resilience Power Yard (Diesel Generator & Med-Gas Cage)
# ---------------------------------------------------------------------------
def build_11_generator_and_medgas(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("11_Emergency_Diesel_Generator_And_MedGas")

    # Dedicated Concrete Pad & Acoustic Backup Diesel Generator (+Y East Yard: X = 2.6 -> 6.6, Y = 5.6 -> 8.0)
    s.box((2.40, 5.60, 0.16), (6.60, 8.10, 0.30), m["precast"])
    s.box((2.80, 5.95, 0.30), (5.80, 7.65, 2.25), m["gen_tan"])
    s.box((2.85, 6.20, 1.00), (2.75, 7.40, 1.95), m["louver_mech"])
    # Stainless exhaust silencer stack rising above generator
    s.cylinder((5.55, 6.80, 2.25), (5.55, 6.80, 3.60), 0.11, m["stainless"], segments=10)

    # Caged Medical Oxygen (O2) Cylinder Manifold next to Generator
    for ox in (6.10, 6.38):
        s.cylinder((ox, 6.40, 0.30), (ox, 6.40, 1.75), 0.11, m["o2_green"], segments=10)
        s.cylinder((ox, 7.10, 0.30), (ox, 7.10, 1.75), 0.11, m["o2_green"], segments=10)

    # Perimeter Steel Security Fence enclosing Power Yard
    for fx in (2.45, 4.50, 6.55):
        s.cylinder((fx, 8.05, 0.30), (fx, 8.05, 2.25), 0.03, m["alum_dark"], segments=8)
    s.box((2.45, 8.02, 2.18), (6.55, 8.08, 2.24), m["alum_dark"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 12: Rear Drive-Thru Bay Exit Doors, Downspouts & Brass Siamese FDC
# ---------------------------------------------------------------------------
def build_12_rear_bays_and_fdc(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = PrecinctMesh("12_Stormwater_FDC_And_Rear_Bay_Doors")

    # Rear (+Y) Drive-Thru Exit Bay Doors
    for bx0, bx1 in [(-7.12, -3.08), (-1.92, 2.12)]:
        s.box((bx0, 5.26, 0.18), (bx1, 5.38, 4.50), m["fire_red"])

    # Galvanized Stormwater Downspouts
    for dx in (-8.30, 6.30):
        s.cylinder((dx, 5.48, 0.20), (dx, 5.48, 12.40), 0.065, m["galv_steel"], segments=10)

    # Polished Brass Siamese FDC + Red Alarm Gong at Front-West Corner
    s.cylinder((-8.30, -5.52, 0.90), (-8.30, -5.52, 1.40), 0.055, m["brass"], segments=10)
    s.quad_uv((-8.54, -5.46, 1.50), (-8.06, -5.46, 1.50), (-8.06, -5.46, 1.80), (-8.54, -5.46, 1.80), m["sign_fdc"])
    s.cylinder((-8.30, -5.44, 2.35), (-8.30, -5.54, 2.35), 0.14, m["fire_red"], segments=14)

    return s.finalize()


def build_precinct7_ems() -> list[bpy.types.Object]:
    clear_scene()
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    _, m = build_materials(tex_dir)

    objs = [
        build_01_apron_and_streetscape(m),
        build_02_precast_base_and_portals(m),
        build_03_apparatus_doors_and_beacons(m),
        build_04_urgent_care_canopy(m),
        build_05_ceramic_rainscreen(m),
        build_06_ribbon_windows_and_sunshades(m),
        build_07_interior_bay_and_clinic(m),
        build_08_roof_and_bulkhead(m),
        build_09_lattice_comms_tower(m),
        build_10_medical_hvac_and_solar(m),
        build_11_generator_and_medgas(m),
        build_12_rear_bays_and_fdc(m),
    ]

    for name, loc, energy, color in [
        ("Light_ApparatusBay", (-2.0, -1.5, 4.2), 2000.0, (0.90, 0.96, 1.0)),
        ("Light_UrgentCare", (8.2, -1.0, 3.6), 1400.0, (0.92, 0.96, 1.0)),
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
    p = argparse.ArgumentParser(description="Build Building 06: Precinct 7 Urgent Care & Fire-EMS Station")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    return p.parse_args(argv)


def main() -> None:
    args = parse_args()
    objs = build_precinct7_ems()
    total_tris = sum(len(o.data.polygons) * 2 for o in objs if o.type == "MESH")
    print(f"[bldg_06_precinct7_ems] Built {len(objs)} subsystem meshes (~{total_tris} tris).")

    if args.export_blend:
        out_blend = Path(args.export_blend)
        out_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
        print(f"[bldg_06_precinct7_ems] Saved packed .blend -> {out_blend}")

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
        print(f"[bldg_06_precinct7_ems] Exported .glb -> {out_glb}")


if __name__ == "__main__":
    main()
