#!/usr/bin/env python3
"""Building 04 — Central Civic Athenaeum & Metro Hub (400 Civic Square).

Monumental 3-Story Civic Library, Archive & Integrated Metro Transit Hub:
- Bush-hammered dark granite stylobate podium (+1.36 m above street datum)
- Grand 12 m monumental granite stair cascade interwoven with code-compliant
  1:12 ADA switchback ramp, brushed stainless dual-height handrails & civic clock totem
- Peristyle fluted Indiana limestone colonnade with classical entablature, carved
  "CENTRAL CIVIC ATHENAEUM" frieze inscription, dentils & projecting cornice
- Full-height recessed structural glass curtain bays shaded by angled patinated
  bronze brise-soleil sunshade fins
- Integrated Civic Center Metro Hub on +X with cantilevered steel/glass canopy,
  illuminated train departure board, descending escalator/stairwell & ticket kiosks
- Visible double-height Terrazzo Reading Hall, oak bookstacks, study mezzanines &
  banker-lamp reading tables
- 4-bay north-facing sawtooth clerestory skylight roof clad in patinated standing-seam copper
- Screened rooftop air-cooled chiller, DOAS AHU, flanged ductwork, 10 solar PV panels &
  copper lightning rods
- Rear book-return / archive loading dock, copper downspouts, brass Siamese FDC & utility yard

Coordinate & Export Standard:
- Primary Civic Plaza & Grand Portico: -Y (Azimuth = 0 deg)
- Integrated Metro Hub & Transit Street: +X (Azimuth = +90 deg)
- Rear Archive Loading & Service Lane: +Y (Azimuth = 180 deg)
- West Cultural Lawn Side: -X (Azimuth = -90 deg)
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


class CivicMesh(SubsystemMesh):
    """Convenience wrapper adding ramp, icosphere & exact-UV signage quad helpers."""

    def box(self, p0: tuple[float, float, float], p1: tuple[float, float, float], mat: bpy.types.Material, uv_scale: float = 1.6):
        return self.add_box(p0, p1, mat, uv_scale=uv_scale)

    def cylinder(self, p0: tuple[float, float, float], p1: tuple[float, float, float], radius: float, mat: bpy.types.Material, segments: int = 12):
        return self.add_cylinder(p0, p1, radius, mat=mat, segments=segments)

    def ramp_x(self, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, mat: bpy.types.Material):
        """Solid wedge/ramp rising along X from (x0, z0) to (x1, z1)."""
        z_bot = min(z0, z1) - 0.16
        pts = [(x0, y0, z_bot), (x1, y0, z_bot), (x1, y1, z_bot), (x0, y1, z_bot),
               (x0, y0, z0),    (x1, y0, z1),    (x1, y1, z1),    (x0, y1, z0)]
        self._add_hex(pts, mat)

    def ramp_y(self, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, mat: bpy.types.Material):
        """Solid wedge/ramp rising along Y from (y0, z0) to (y1, z1)."""
        z_bot = min(z0, z1) - 0.14
        pts = [(x0, y0, z_bot), (x1, y0, z_bot), (x1, y1, z_bot), (x0, y1, z_bot),
               (x0, y0, z0),    (x1, y0, z0),    (x1, y1, z1),    (x0, y1, z1)]
        self._add_hex(pts, mat)

    def _add_hex(self, pts: list[tuple[float, float, float]], mat: bpy.types.Material):
        m_idx = self.mat_slot(mat)
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        quads = [
            (0, 3, 2, 1),  # bottom
            (4, 5, 6, 7),  # top
            (0, 1, 5, 4),  # -Y
            (2, 3, 7, 6),  # +Y
            (3, 0, 4, 7),  # -X
            (1, 2, 6, 5),  # +X
        ]
        faces = []
        for q in quads:
            try:
                f = self.bm.faces.new([vs[i] for i in q])
                f.material_index = m_idx
                faces.append(f)
            except ValueError:
                pass
        self._assign_triplanar_uv(faces, 1.6)

    def icosphere(self, center: tuple[float, float, float], radius: float, mat: bpy.types.Material, subdivisions: int = 2):
        m_idx = self.mat_slot(mat)
        tmp = bmesh.new()
        bmesh.ops.create_icosphere(tmp, subdivisions=subdivisions, radius=radius)
        bmesh.ops.transform(tmp, matrix=Matrix.Translation(Vector(center)), verts=tmp.verts[:])
        vmap = {v: self.bm.verts.new(v.co) for v in tmp.verts}
        faces = []
        for tf in tmp.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in tf.verts])
                nf.material_index = m_idx
                nf.smooth = True
                faces.append(nf)
            except ValueError:
                pass
        tmp.free()
        self._assign_triplanar_uv(faces, 1.0)

    def quad_uv(
        self,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        p2: tuple[float, float, float],
        p3: tuple[float, float, float],
        mat: bpy.types.Material,
    ):
        """Thin signage plate mapped [0,1]x[0,1] on front face."""
        m_idx = self.mat_slot(mat)
        uv_layer = self.bm.loops.layers.uv.verify()
        vs = [self.bm.verts.new(Vector(p)) for p in (p0, p1, p2, p3)]
        try:
            f = self.bm.faces.new(vs)
            f.material_index = m_idx
            uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
            for loop, uv in zip(f.loops, uvs):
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

    # Bespoke Building 04 PBR materials
    m["limestone"] = lib.textured_pbr(
        "Mat_Civic_Limestone_Ashlar",
        "limestone_fluted_albedo.png",
        "limestone_fluted_normal.png",
        "limestone_fluted_rough.png",
        normal_strength=1.05,
    )
    m["copper_patina"] = lib.textured_pbr(
        "Mat_Patinated_StandingSeam_Copper",
        "copper_patina_albedo.png",
        "copper_patina_normal.png",
        "copper_patina_rough.png",
        metallic=0.68,
        normal_strength=1.20,
    )
    m["terrazzo"] = lib.textured_pbr(
        "Mat_Civic_Terrazzo_Floor",
        "terrazzo_civic_albedo.png",
        "terrazzo_civic_normal.png",
        "terrazzo_civic_rough.png",
        normal_strength=0.65,
    )
    m["granite"] = lib.textured_pbr(
        "Mat_BushHammered_Granite",
        "granite_plinth_albedo.png",
        "granite_plinth_normal.png",
        "granite_plinth_roughness.png",
        normal_strength=1.05,
    )
    m["plaza_slate"] = lib.textured_pbr(
        "Mat_Civic_Plaza_Slate",
        "paver_plaza_slate_albedo.png",
        "paver_plaza_slate_normal.png",
        "paver_plaza_slate_rough.png",
        normal_strength=0.85,
        tint=(1.04, 1.03, 1.00, 1.0),
    )
    m["sidewalk"] = lib.textured_pbr(
        "Mat_Concrete_Sidewalk",
        "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png",
        "concrete_sidewalk_roughness.png",
        normal_strength=0.80,
    )
    m["tpo_roof"] = lib.textured_pbr(
        "Mat_TPO_Roof_Membrane",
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

    # Signage plates
    m["sign_frieze"] = lib.textured_pbr("Mat_Sign_Athenaeum_Frieze", "sign_athenaeum_frieze.png", roughness_val=0.45)
    m["sign_metro"] = lib.textured_pbr("Mat_Sign_Metro_Portal", "sign_metro_portal.png", roughness_val=0.28)
    m["sign_clock"] = lib.textured_pbr("Mat_Sign_Civic_Clock", "sign_clock_face.png", roughness_val=0.30)
    m["sign_departures"] = lib.textured_pbr("Mat_Sign_Departure_Board", "sign_departure_board.png", roughness_val=0.22)
    m["sign_fdc"] = lib.textured_pbr("Mat_Sign_FDC", "sign_fdc_plate.png", roughness_val=0.35)

    # Metals & architectural finishes
    m["asphalt"] = lib.solid_pbr("Mat_Asphalt_Road", (0.11, 0.115, 0.125), roughness=0.88)
    m["granite_curb"] = lib.solid_pbr("Mat_Granite_Curb", (0.46, 0.45, 0.43), roughness=0.66)
    m["bronze_dark"] = lib.solid_pbr("Mat_Architectural_Dark_Bronze", (0.14, 0.11, 0.085), metallic=0.82, roughness=0.34)
    m["bronze_patina"] = lib.solid_pbr("Mat_Patinated_Bronze_Fins", (0.28, 0.22, 0.15), metallic=0.85, roughness=0.38)
    m["brass"] = lib.solid_pbr("Mat_Polished_Brass", (0.78, 0.60, 0.24), metallic=0.92, roughness=0.22)
    m["stainless"] = lib.solid_pbr("Mat_Brushed_Stainless", (0.76, 0.78, 0.80), metallic=0.92, roughness=0.26)
    m["steel_dark"] = lib.solid_pbr("Mat_Structural_Steel_Dark", (0.15, 0.17, 0.20), metallic=0.84, roughness=0.38)
    m["galv_steel"] = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), metallic=0.84, roughness=0.38)
    m["copper_bright"] = lib.solid_pbr("Mat_Copper_Downspout", (0.58, 0.32, 0.18), metallic=0.88, roughness=0.34)
    m["oak_wood"] = lib.solid_pbr("Mat_Library_Oak_Wood", (0.40, 0.25, 0.13), roughness=0.48)
    m["plaster_warm"] = lib.solid_pbr("Mat_Interior_Coffered_Plaster", (0.86, 0.82, 0.74), roughness=0.72)
    m["concrete_dark"] = lib.solid_pbr("Mat_Concrete_Apron", (0.44, 0.44, 0.42), roughness=0.82)
    m["rubber_black"] = lib.solid_pbr("Mat_Rubber_Bumper", (0.07, 0.07, 0.08), roughness=0.78)
    m["safety_yellow"] = lib.solid_pbr("Mat_Safety_Yellow", (0.86, 0.66, 0.06), roughness=0.38)
    m["red_alarm"] = lib.solid_pbr("Mat_Fire_Alarm_Red", (0.72, 0.09, 0.08), metallic=0.25, roughness=0.30)
    m["green_transformer"] = lib.solid_pbr("Mat_Utility_Green", (0.14, 0.28, 0.18), metallic=0.35, roughness=0.45)
    m["banner_navy"] = lib.solid_pbr("Mat_Civic_Banner_Navy", (0.10, 0.20, 0.38), roughness=0.76)
    m["banner_gold"] = lib.solid_pbr("Mat_Civic_Banner_Gold", (0.76, 0.58, 0.18), roughness=0.62)
    m["tree_bark"] = lib.solid_pbr("Mat_Tree_Bark", (0.24, 0.18, 0.13), roughness=0.90)
    m["foliage"] = lib.solid_pbr("Mat_Civic_Tree_Foliage", (0.16, 0.34, 0.15), roughness=0.72)
    m["soil"] = lib.solid_pbr("Mat_Planter_Soil", (0.17, 0.13, 0.09), roughness=0.94)
    m["book_red"] = lib.solid_pbr("Mat_Books_Burgundy", (0.44, 0.12, 0.12), roughness=0.72)
    m["book_blue"] = lib.solid_pbr("Mat_Books_Navy", (0.14, 0.22, 0.38), roughness=0.72)
    m["book_tan"] = lib.solid_pbr("Mat_Books_Parchment", (0.64, 0.56, 0.42), roughness=0.75)

    # Glazing & Emissives
    m["glass_clear"] = lib.make_arch_glass("Mat_Civic_Curtain_Glass", tint=(0.82, 0.90, 0.94), roughness=0.04, alpha=0.26)
    m["glass_skylight"] = lib.make_arch_glass("Mat_Sawtooth_Skylight_Glass", tint=(0.86, 0.93, 0.98), roughness=0.05, alpha=0.22)
    m["glass_canopy"] = lib.make_arch_glass("Mat_Metro_Canopy_Glass", tint=(0.74, 0.86, 0.92), roughness=0.06, alpha=0.30)
    m["light_warm"] = lib.solid_pbr("Mat_Warm_Civic_Light", (1.0, 0.88, 0.66), roughness=0.2, emission_color=(1.0, 0.88, 0.66), emission_strength=6.5)
    m["light_cool"] = lib.solid_pbr("Mat_Metro_Cool_LED", (0.86, 0.94, 1.0), roughness=0.2, emission_color=(0.86, 0.94, 1.0), emission_strength=5.5)
    m["light_green_lamp"] = lib.solid_pbr("Mat_Banker_Lamp_Green", (0.18, 0.72, 0.34), roughness=0.25, emission_color=(0.18, 0.72, 0.34), emission_strength=3.2)

    return lib, m


# ---------------------------------------------------------------------------
# Subsystem 01: Civic Plaza, Grand Granite Stairs, ADA Switchback Ramp & Clock Totem
# ---------------------------------------------------------------------------
def build_01_plaza_stairs_ada(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("01_Civic_Plaza_Stairs_And_ADA_Ramp")

    # Roadway datum collar (Z = 0.000 -> 0.020)
    s.box((-16.0, -11.0, 0.0), (16.0, 11.0, 0.02), m["asphalt"])

    # Main raised civic plaza slab (Z = 0.02 -> 0.16)
    s.box((-15.4, -10.4, 0.02), (15.4, 10.4, 0.16), m["plaza_slate"])

    # Segmented granite curbs around street perimeter (-Y and +X)
    for i in range(25):
        x0 = -15.4 + i * 1.232
        s.box((x0, -10.56, 0.00), (x0 + 1.21, -10.40, 0.165), m["granite_curb"])
    for j in range(16):
        y0 = -10.4 + j * 1.30
        s.box((15.40, y0, 0.00), (15.56, y0 + 1.28, 0.165), m["granite_curb"])
    # Sidewalk perimeter borders (-X and +Y)
    s.box((-15.56, -10.4, 0.00), (-15.40, 10.4, 0.165), m["granite_curb"])
    s.box((-15.4, 10.40, 0.00), (15.4, 10.56, 0.165), m["granite_curb"])

    # ADA Corner tactile warning blister plates at (-14.5, -10.1) and (+14.5, -10.1)
    for tx in (-14.2, 14.2):
        s.box((tx - 0.65, -10.35, 0.155), (tx + 0.65, -9.75, 0.172), m["safety_yellow"])

    # Grand 12.0 m Monumental Granite Stair Cascade (-6.0 <= X <= +6.0, Y = -10.0 to -6.8)
    # Rises from Z = 0.16 m to Z = 1.36 m (8 risers x 0.15 m, tread depth 0.40 m)
    n_steps = 8
    riser = 0.15
    tread = 0.40
    for i in range(n_steps):
        z0 = 0.16 + i * riser
        z1 = z0 + riser
        y0 = -10.0 + i * tread
        s.box((-6.0, y0, 0.16), (6.0, -6.8, z1), m["granite"])
        # Subtle illuminated step-nose bronze/LED strip
        s.box((-5.95, y0 - 0.01, z1 - 0.025), (5.95, y0 + 0.02, z1 - 0.005), m["bronze_dark"])

    # Flanking granite stair cheek walls (stepped monolithic blocks)
    for sx in (-6.35, 6.35):
        s.box((sx - 0.35, -10.10, 0.16), (sx + 0.35, -6.80, 1.48), m["granite"])
        s.box((sx - 0.40, -10.14, 1.48), (sx + 0.40, -6.76, 1.56), m["limestone"])

    # Brushed stainless central & side handrails on grand stairs
    for hx in (-5.70, -2.00, 2.00, 5.70):
        # Posts
        for frac in (0.0, 0.5, 1.0):
            py = -9.90 + frac * 3.00
            pz = 0.16 + frac * 1.20
            s.cylinder((hx, py, pz), (hx, py, pz + 0.92), 0.024, m["stainless"], segments=10)
        # Sloped top rail
        s.cylinder((hx, -9.95, 0.16 + 0.92), (hx, -6.85, 1.36 + 0.92), 0.028, m["stainless"], segments=10)

    # Code-compliant ADA Switchback Ramp on West (-X) side of grand stairs
    # Lower run: X = -12.8 -> -7.2 along Y = -9.4..-8.0 (Z = 0.16 -> 0.76)
    s.ramp_x(-12.8, -7.2, -9.4, -8.0, 0.16, 0.76, m["granite"])
    # Mid level landing: X = -7.2 -> -6.7 (no, put landing at X = -14.2..-12.8? Better: start at X=-7.2, go left to -13.2, turn back right to -6.7)
    # Mid landing at X = -14.2..-12.8, Y = -9.4..-6.8, Z = 0.76
    s.box((-14.2, -9.4, 0.16), (-12.8, -6.8, 0.76), m["granite"])
    # Upper run: X = -12.8 -> -6.7 along Y = -8.0..-6.8 (Z = 0.76 -> 1.36)
    s.ramp_x(-12.8, -6.7, -8.0, -6.8, 0.76, 1.36, m["granite"])
    # Divider curb between lower & upper ADA runs
    s.box((-12.8, -8.08, 0.16), (-6.7, -7.92, 1.44), m["granite"])
    # Dual-height brushed stainless ADA handrails
    for rz_off in (0.72, 0.92):
        # Lower run front rail
        s.cylinder((-12.8, -9.32, 0.76 + rz_off), (-7.2, -9.32, 0.16 + rz_off), 0.022, m["stainless"], segments=8)
        # Upper run back rail
        s.cylinder((-12.8, -6.88, 0.76 + rz_off), (-6.7, -6.88, 1.36 + rz_off), 0.022, m["stainless"], segments=8)
        # Landing guard rail
        s.cylinder((-14.12, -9.32, 0.76 + rz_off), (-14.12, -6.88, 0.76 + rz_off), 0.022, m["stainless"], segments=8)
    # Vertical handrail stanchions along ADA ramp
    for px in (-12.8, -10.0, -7.2):
        frac = (px - (-7.2)) / (-12.8 - (-7.2))
        pz = 0.16 + frac * 0.60
        s.cylinder((px, -9.32, pz), (px, -9.32, pz + 0.94), 0.02, m["stainless"], segments=8)
    for px in (-12.8, -9.8, -6.7):
        frac = (px - (-12.8)) / (-6.7 - (-12.8))
        pz = 0.76 + frac * 0.60
        s.cylinder((px, -6.88, pz), (px, -6.88, pz + 0.94), 0.02, m["stainless"], segments=8)

    # Monumental Civic Clock & Wayfinding Totem on East Plaza (X = +8.8, Y = -8.9)
    cx, cy = 8.8, -8.9
    s.box((cx - 0.55, cy - 0.55, 0.16), (cx + 0.55, cy + 0.55, 0.62), m["granite"])
    s.box((cx - 0.42, cy - 0.42, 0.62), (cx + 0.42, cy + 0.42, 3.60), m["limestone"])
    s.box((cx - 0.48, cy - 0.48, 3.60), (cx + 0.48, cy + 0.48, 3.74), m["bronze_dark"])
    # Clock housing cube
    s.box((cx - 0.44, cy - 0.44, 3.74), (cx + 0.44, cy + 0.44, 4.62), m["bronze_dark"])
    # 4-sided illuminated civic clock faces
    s.quad_uv((cx - 0.38, cy - 0.445, 3.80), (cx + 0.38, cy - 0.445, 3.80), (cx + 0.38, cy - 0.445, 4.56), (cx - 0.38, cy - 0.445, 4.56), m["sign_clock"])
    s.quad_uv((cx + 0.38, cy + 0.445, 3.80), (cx - 0.38, cy + 0.445, 3.80), (cx - 0.38, cy + 0.445, 4.56), (cx + 0.38, cy + 0.445, 4.56), m["sign_clock"])
    s.quad_uv((cx + 0.445, cy - 0.38, 3.80), (cx + 0.445, cy + 0.38, 3.80), (cx + 0.445, cy + 0.38, 4.56), (cx + 0.445, cy - 0.38, 4.56), m["sign_clock"])
    s.quad_uv((cx - 0.445, cy + 0.38, 3.80), (cx - 0.445, cy - 0.38, 3.80), (cx - 0.445, cy - 0.38, 4.56), (cx - 0.445, cy + 0.38, 4.56), m["sign_clock"])
    # Patinated copper pyramidal cap & finial
    s.box((cx - 0.48, cy - 0.48, 4.62), (cx + 0.48, cy + 0.48, 4.74), m["copper_patina"])
    s.box((cx - 0.32, cy - 0.32, 4.74), (cx + 0.32, cy + 0.32, 4.94), m["copper_patina"])
    s.cylinder((cx, cy, 4.94), (cx, cy, 5.42), 0.025, m["brass"], segments=10)

    # Ornamental Civic Planters + Trees + Oak/Granite Benches along Plaza
    for px, py in [(-14.2, -5.2), (-14.2, 2.2), (14.2, -8.8)]:
        s.box((px - 0.85, py - 0.85, 0.16), (px + 0.85, py + 0.85, 0.68), m["granite"])
        s.box((px - 0.72, py - 0.72, 0.64), (px + 0.72, py + 0.72, 0.69), m["soil"])
        s.cylinder((px, py, 0.68), (px, py, 2.90), 0.11, m["tree_bark"], segments=10)
        for ox, oy, oz, rad in [(0.0, 0.0, 3.65, 1.05), (-0.55, 0.35, 3.30, 0.72), (0.52, -0.30, 3.35, 0.75), (0.10, 0.48, 3.95, 0.68)]:
            s.icosphere((px + ox, py + oy, oz), rad, m["foliage"], subdivisions=2)

    # Civic Plaza Benches
    for bx, by in [(-10.5, -10.0), (11.2, -9.9)]:
        s.box((bx - 0.90, by - 0.28, 0.16), (bx - 0.72, by + 0.28, 0.48), m["granite"])
        s.box((bx + 0.72, by - 0.28, 0.16), (bx + 0.90, by + 0.28, 0.48), m["granite"])
        s.box((bx - 0.96, by - 0.30, 0.48), (bx + 0.96, by + 0.30, 0.56), m["oak_wood"])

    # Fluted Civic Plaza Lamp Posts
    for lx, ly in [(-13.8, -9.9), (-7.0, -10.0), (7.0, -10.0), (13.8, -9.9)]:
        s.cylinder((lx, ly, 0.16), (lx, ly, 0.75), 0.14, m["bronze_dark"], segments=10)
        s.cylinder((lx, ly, 0.75), (lx, ly, 4.10), 0.065, m["bronze_dark"], segments=10)
        s.cylinder((lx, ly, 4.10), (lx, ly, 4.55), 0.18, m["light_warm"], segments=12)
        s.cylinder((lx, ly, 4.55), (lx, ly, 4.72), 0.22, m["bronze_dark"], segments=12)

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 02: Bush-Hammered Granite Stylobate & Peristyle Fluted Limestone Colonnade
# ---------------------------------------------------------------------------
def build_02_stylobate_and_colonnade(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("02_Granite_Stylobate_And_Colonnade")

    # Monumental Granite Stylobate Podium (Z = 0.16 -> 1.36 m)
    # Main temple footprint: X in [-12.6, +12.6], Y in [-6.8, +8.4]
    s.box((-12.6, -6.8, 0.16), (12.6, 8.4, 1.36), m["granite"])
    # Molded limestone water-table cap crowning the stylobate
    s.box((-12.72, -6.92, 1.24), (12.72, 8.52, 1.38), m["limestone"])

    # Helper to build a classical fluted limestone column (Z = 1.38 -> 12.40 m)
    def add_column(cx: float, cy: float) -> None:
        # Square plinth base
        s.box((cx - 0.56, cy - 0.56, 1.38), (cx + 0.56, cy + 0.56, 1.66), m["limestone"])
        s.box((cx - 0.48, cy - 0.48, 1.66), (cx + 0.48, cy + 0.48, 1.84), m["limestone"])
        # Torus base molding
        s.cylinder((cx, cy, 1.84), (cx, cy, 2.04), 0.46, m["limestone"], segments=16)
        # Main fluted shaft (16-sided faceted cylindrical shaft + subtle entasis via 2 segments)
        s.cylinder((cx, cy, 2.04), (cx, cy, 7.20), 0.40, m["limestone"], segments=16)
        s.cylinder((cx, cy, 7.20), (cx, cy, 11.75), 0.37, m["limestone"], segments=16)
        # Bronze necking ring
        s.cylinder((cx, cy, 11.72), (cx, cy, 11.82), 0.39, m["bronze_patina"], segments=16)
        # Capital echinus & abacus
        s.cylinder((cx, cy, 11.82), (cx, cy, 12.12), 0.46, m["limestone"], segments=16)
        s.box((cx - 0.56, cy - 0.56, 12.12), (cx + 0.56, cy + 0.56, 12.40), m["limestone"])

    # Front Monumental Peristyle Colonnade along Y = -6.10 (10 columns)
    front_xs = [-11.4, -8.86, -6.33, -3.80, -1.27, 1.27, 3.80, 6.33, 8.86, 11.4]
    for cx in front_xs:
        add_column(cx, -6.10)

    # Side Colonade Piers along West (-X = -11.4) and East (+X = +11.4)
    for cy in (-3.6, -1.1, 1.4, 3.9):
        add_column(-11.4, cy)
        add_column(11.4, cy)

    # Classical Entablature (Z = 12.40 -> 14.20 m) wrapping full perimeter
    # Architrave
    s.box((-12.25, -6.75, 12.40), (12.25, 8.35, 12.88), m["limestone"])
    # Recessed bronze accent band
    s.box((-12.30, -6.80, 12.88), (12.30, 8.40, 12.96), m["bronze_dark"])
    # Monumental Frieze
    s.box((-12.20, -6.72, 12.96), (12.20, 8.32, 13.78), m["limestone"])
    # Carved "CENTRAL CIVIC ATHENAEUM" Inscription Plate on front -Y frieze
    s.quad_uv(
        (-7.40, -6.735, 13.04),
        (7.40, -6.735, 13.04),
        (7.40, -6.735, 13.72),
        (-7.40, -6.735, 13.72),
        m["sign_frieze"],
    )
    # Dentil course along front & sides
    for i in range(44):
        dx = -11.9 + i * 0.55
        s.box((dx - 0.12, -6.86, 13.76), (dx + 0.12, -6.70, 13.94), m["limestone"])
    # Projecting Classical Cornice Shelf (Z = 13.94 -> 14.22 m)
    s.box((-12.75, -7.25, 13.94), (12.75, 8.85, 14.22), m["limestone"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 03: Integrated Civic Center Metro Hub Canopy & Escalator Portal (+X)
# ---------------------------------------------------------------------------
def build_03_metro_canopy_and_portal(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("03_Metro_Canopy_And_Transit_Portal")

    # Metro Hub occupies East plaza zone: X in [+12.6, +15.2], Y in [-5.8, +4.2]
    # Recessed descending stairwell / escalator pit curb walls
    s.box((12.60, -5.60, 0.16), (15.10, -5.36, 1.25), m["granite"])
    s.box((12.60, 3.80, 0.16), (15.10, 4.04, 1.25), m["granite"])
    s.box((14.90, -5.36, 0.16), (15.14, 3.80, 1.25), m["granite"])

    # Laminated glass wind-screen balustrades atop granite curb
    s.box((14.96, -5.30, 1.25), (15.04, 3.74, 2.15), m["glass_canopy"])
    s.box((14.94, -5.32, 2.15), (15.06, 3.76, 2.21), m["stainless"])

    # Descending Escalator & Concrete Stairs inside Metro Portal
    for i in range(10):
        y0 = -4.2 + i * 0.45
        z_top = 0.16 - i * 0.01  # keep above ground datum visually as dark recessed steps
        s.box((12.75, y0, 0.04), (13.80, y0 + 0.40, 0.16 + (9 - i) * 0.08), m["concrete_dark"])
    # Twin Stainless Escalator Balustrades (side-by-side)
    for ex in (13.95, 14.70):
        s.box((ex - 0.08, -4.40, 0.16), (ex + 0.08, 2.80, 1.05), m["stainless"])
        s.box((ex - 0.06, -4.40, 1.05), (ex + 0.06, 2.80, 1.13), m["rubber_black"])

    # Cantilevered Structural-Steel & Glass Metro Canopy (Z = 4.20 -> 4.65 m)
    # 4 Tapered Dark-Steel Portal Columns
    for cy in (-5.20, -2.00, 1.20, 3.80):
        s.box((12.65, cy - 0.14, 0.16), (12.95, cy + 0.14, 4.35), m["steel_dark"])
        # Cantilever steel I-beam outrigger arm
        s.box((12.65, cy - 0.10, 4.22), (15.35, cy + 0.10, 4.50), m["steel_dark"])
    # Perimeter steel canopy fascia frame
    s.box((12.60, -5.65, 4.24), (15.42, 4.15, 4.54), m["steel_dark"])
    # Glass canopy roof skylight deck
    s.box((12.85, -5.40, 4.46), (15.20, 3.90, 4.58), m["glass_canopy"])
    # Under-canopy linear cool LED light strips
    for lx in (13.45, 14.55):
        s.box((lx - 0.06, -5.20, 4.18), (lx + 0.06, 3.70, 4.24), m["light_cool"])

    # Illuminated "M CIVIC CENTER METRO" Fascia Sign facing Front (-Y) and East (+X)
    s.box((12.65, -5.72, 3.82), (15.38, -5.62, 4.62), m["steel_dark"])
    s.quad_uv(
        (12.72, -5.73, 3.88),
        (15.32, -5.73, 3.88),
        (15.32, -5.73, 4.56),
        (12.72, -5.73, 4.56),
        m["sign_metro"],
    )
    # Side Metro fascia sign facing +X (1024x224 -> 4.57:1)
    s.quad_uv(
        (15.43, -4.40, 3.95),
        (15.43, -1.70, 3.95),
        (15.43, -1.70, 4.54),
        (15.43, -4.40, 4.54),
        m["sign_metro"],
    )

    # Illuminated Digital Train Departure Board suspended under canopy
    s.box((13.10, -4.90, 2.75), (14.80, -4.78, 3.55), m["steel_dark"])
    s.quad_uv(
        (13.16, -4.91, 2.81),
        (14.74, -4.91, 2.81),
        (14.74, -4.91, 3.49),
        (13.16, -4.91, 3.49),
        m["sign_departures"],
    )

    # Ticket Vending Kiosks & Transit Security Bollards
    for ky in (-3.6, -2.5):
        s.box((12.65, ky - 0.36, 0.16), (13.08, ky + 0.36, 1.92), m["steel_dark"])
        s.box((13.06, ky - 0.24, 1.05), (13.10, ky + 0.24, 1.55), m["light_cool"])
    for bx in (12.9, 13.6, 14.3, 15.0):
        s.cylinder((bx, -6.15, 0.16), (bx, -6.15, 1.02), 0.08, m["stainless"], segments=10)

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 04: Recessed Curtain-Wall Glazing & Patinated Bronze Brise-Soleil
# ---------------------------------------------------------------------------
def build_04_glazing_and_brise_soleil(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("04_Curtain_Glazing_And_Bronze_BriseSoleil")

    # Recessed Curtain Wall sits at Y = -4.60 m (1.50 m behind colonnade)
    # Full height: Z = 1.38 -> 12.40 m, spanning X in [-9.60, +9.60]
    s.box((-9.60, -4.62, 1.38), (9.60, -4.56, 12.40), m["glass_clear"])

    # Horizontal Bronze Transoms (3 monumental floor lines)
    for tz in (1.42, 4.60, 8.50, 12.34):
        s.box((-9.65, -4.76, tz - 0.09), (9.65, -4.48, tz + 0.09), m["bronze_dark"])

    # Vertical Bronze Mullions every 1.60 m
    for i in range(13):
        mx = -9.60 + i * 1.60
        s.box((mx - 0.06, -4.78, 1.38), (mx + 0.06, -4.46, 12.40), m["bronze_dark"])

    # Angled Vertical Patinated Bronze Brise-Soleil Sunshade Fins (Upper 2 stories: Z = 4.65 -> 12.25)
    # Placed across the front bays excluding the central grand portal bay
    for i in range(34):
        fx = -9.20 + i * 0.56
        if -2.20 < fx < 2.20:
            continue  # keep central civic portal open and dramatic
        s.box((fx - 0.025, -5.06, 4.68), (fx + 0.025, -4.74, 12.26), m["bronze_patina"])

    # Monumental Central Civic Entry Portal (X in [-2.40, +2.40], Z = 1.38 -> 4.60)
    s.box((-2.48, -4.90, 1.38), (-2.30, -4.44, 4.65), m["bronze_dark"])
    s.box((2.30, -4.90, 1.38), (2.48, -4.44, 4.65), m["bronze_dark"])
    s.box((-2.48, -4.96, 4.52), (2.48, -4.44, 4.78), m["bronze_dark"])
    # Twin bronze-framed double entry doors with brass push bars
    for dx in (-1.15, 1.15):
        s.box((dx - 1.05, -4.76, 1.38), (dx + 1.05, -4.64, 3.85), m["bronze_dark"])
        s.box((dx - 0.90, -4.78, 1.68), (dx + 0.90, -4.62, 3.68), m["glass_clear"])
        # Brass vertical pull handles
        s.cylinder((dx - 0.14, -4.82, 2.15), (dx - 0.14, -4.82, 2.85), 0.022, m["brass"], segments=8)
        s.cylinder((dx + 0.14, -4.82, 2.15), (dx + 0.14, -4.82, 2.85), 0.022, m["brass"], segments=8)

    # Side Curtain Glazing Bays along West (-X = -9.95) and East (+X = +9.95)
    for sx in (-9.95, 9.95):
        s.box((sx - 0.03, -4.60, 1.38), (sx + 0.03, 4.20, 12.40), m["glass_clear"])
        for tz in (1.42, 4.60, 8.50, 12.34):
            s.box((sx - 0.12, -4.60, tz - 0.08), (sx + 0.12, 4.20, tz + 0.08), m["bronze_dark"])
        for j in range(6):
            my = -4.60 + j * 1.76
            s.box((sx - 0.12, my - 0.06, 1.38), (sx + 0.12, my + 0.06, 12.40), m["bronze_dark"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 05: Interior Double-Height Terrazzo Reading Hall & Study Mezzanines
# ---------------------------------------------------------------------------
def build_05_interior_reading_hall(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("05_Interior_Reading_Hall_And_Mezzanine")

    # Ground-floor Polished Terrazzo Concourse Floor (Z = 1.36 -> 1.46 m)
    s.box((-9.80, -4.50, 1.36), (9.80, 7.60, 1.46), m["terrazzo"])

    # 2nd-Floor & 3rd-Floor Cantilevered Study Mezzanines (U-shaped around central atrium)
    for mz in (5.00, 8.80):
        # Rear mezzanine deck
        s.box((-9.70, 2.20, mz), (9.70, 7.60, mz + 0.28), m["plaster_warm"])
        # Side mezzanine galleries
        s.box((-9.70, -4.40, mz), (-5.80, 2.20, mz + 0.28), m["plaster_warm"])
        s.box((5.80, -4.40, mz), (9.70, 2.20, mz + 0.28), m["plaster_warm"])
        # Glass & brass mezzanine guardrails
        s.box((-5.80, 2.20, mz + 0.28), (5.80, 2.26, mz + 1.32), m["glass_clear"])
        s.box((-5.80, 2.18, mz + 1.30), (5.80, 2.28, mz + 1.36), m["brass"])

    # Grand Oak Bookstacks along Rear Archive Wall (Y = 6.80 -> 7.50)
    for bz in (1.46, 5.28, 9.08):
        s.box((-8.60, 6.85, bz), (8.60, 7.45, bz + 3.10), m["oak_wood"])
        # Colorful book rows
        for row_i in range(4):
            rz = bz + 0.40 + row_i * 0.68
            for col_i in range(6):
                bx0 = -8.20 + col_i * 2.75
                bmat = [m["book_red"], m["book_blue"], m["book_tan"]][(row_i + col_i) % 3]
                s.box((bx0, 6.78, rz), (bx0 + 2.45, 7.20, rz + 0.34), bmat)

    # Long Oak Reading Tables with Classic Green Banker Lamps on Ground Concourse
    for tx in (-3.20, 3.20):
        for ty in (-1.20, 1.40):
            s.box((tx - 1.80, ty - 0.55, 2.18), (tx + 1.80, ty + 0.55, 2.26), m["oak_wood"])
            s.box((tx - 1.60, ty - 0.45, 1.46), (tx - 1.48, ty + 0.45, 2.18), m["oak_wood"])
            s.box((tx + 1.48, ty - 0.45, 1.46), (tx + 1.60, ty + 0.45, 2.18), m["oak_wood"])
            # Brass & green-glass banker lamps
            for lx in (tx - 0.90, tx + 0.90):
                s.cylinder((lx, ty, 2.26), (lx, ty, 2.58), 0.025, m["brass"], segments=8)
                s.box((lx - 0.14, ty - 0.08, 2.56), (lx + 0.14, ty + 0.08, 2.68), m["light_green_lamp"])

    # Warm Coffered Ceiling Soffit Beams & Recessed Reading Hall Luminaires (Z = 12.25 m)
    for cx in (-6.0, -2.0, 2.0, 6.0):
        s.box((cx - 0.25, -4.40, 12.15), (cx + 0.25, 7.60, 12.40), m["plaster_warm"])
    for lx in (-4.0, 0.0, 4.0):
        for ly in (-2.2, 0.8, 3.8):
            s.box((lx - 0.90, ly - 0.90, 12.30), (lx + 0.90, ly + 0.90, 12.38), m["light_warm"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 06: Dressed Limestone Side Wings, Corner Pylons & Clerestory Walls
# ---------------------------------------------------------------------------
def build_06_side_wings_and_walls(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("06_Side_Wings_And_Clerestory_Walls")

    # Massive Monumental Corner Pylons (Anchoring the Colonnade)
    # Front-West & Front-East corner piers behind colonnade
    for px in (-10.85, 10.85):
        s.box((px - 0.95, -5.20, 1.38), (px + 0.95, -4.20, 12.40), m["limestone"])
        # Rear corner pylons
        s.box((px - 0.95, 4.20, 1.38), (px + 0.95, 8.20, 12.40), m["limestone"])

    # Rear Structural Limestone Archive Wall (+Y = 7.60 -> 8.20 m)
    # Left solid wing + Right solid wing + Upper wall above loading dock
    s.box((-11.80, 7.60, 1.38), (-3.20, 8.20, 12.40), m["limestone"])
    s.box((3.20, 7.60, 1.38), (11.80, 8.20, 12.40), m["limestone"])
    s.box((-3.20, 7.60, 5.20), (3.20, 8.20, 12.40), m["limestone"])

    # Tall Recessed Clerestory Windows on Rear Archive Wall (+Y)
    for wx in (-8.2, -5.4, 5.4, 8.2):
        # Projecting stone sill
        s.box((wx - 0.92, 8.12, 5.45), (wx + 0.92, 8.34, 5.64), m["limestone"])
        # Bronze window frame & glazing
        s.box((wx - 0.80, 8.08, 5.64), (wx + 0.80, 8.22, 10.80), m["bronze_dark"])
        s.box((wx - 0.70, 8.10, 5.74), (wx + 0.70, 8.20, 10.70), m["glass_clear"])
        # Horizontal muntins
        for mz in (7.40, 9.05):
            s.box((wx - 0.74, 8.08, mz - 0.04), (wx + 0.74, 8.22, mz + 0.04), m["bronze_dark"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 07: Copper Parapet Crown, Standing-Seam Coping & Acroteria
# ---------------------------------------------------------------------------
def build_07_copper_parapet_crown(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("07_Copper_Parapet_And_Cornice_Crown")

    # Perimeter Masonry Parapet Wall (Z = 14.22 -> 15.28 m, 0.45 m thick)
    s.box((-12.20, -6.70, 14.22), (12.20, -6.25, 15.28), m["limestone"])
    s.box((-12.20, 7.85, 14.22), (12.20, 8.30, 15.28), m["limestone"])
    s.box((-12.20, -6.25, 14.22), (-11.75, 7.85, 15.28), m["limestone"])
    s.box((11.75, -6.25, 14.22), (12.20, 7.85, 15.28), m["limestone"])

    # Patinated Standing-Seam Copper Coping Cap atop entire parapet
    s.box((-12.30, -6.80, 15.28), (12.30, -6.18, 15.42), m["copper_patina"])
    s.box((-12.30, 7.78, 15.28), (12.30, 8.40, 15.42), m["copper_patina"])
    s.box((-12.30, -6.18, 15.28), (-11.68, 7.78, 15.42), m["copper_patina"])
    s.box((11.68, -6.18, 15.28), (12.30, 7.78, 15.42), m["copper_patina"])

    # Classical Corner Acroteria Blocks & Bronze Cresting Finials
    for ax in (-11.95, 11.95):
        for ay in (-6.45, 8.05):
            s.box((ax - 0.48, ay - 0.48, 15.42), (ax + 0.48, ay + 0.48, 15.92), m["limestone"])
            s.box((ax - 0.36, ay - 0.36, 15.92), (ax + 0.36, ay + 0.36, 16.10), m["copper_patina"])
            s.cylinder((ax, ay, 16.10), (ax, ay, 16.58), 0.04, m["brass"], segments=10)

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 08: 4-Bay North-Facing Sawtooth Clerestory Skylight & Copper Roof
# ---------------------------------------------------------------------------
def build_08_sawtooth_skylights(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("08_Sawtooth_Skylights_And_Copper_Roof")

    # Main Structural Roof Deck (Z = 14.22 -> 14.52 m)
    s.box((-11.75, -6.25, 14.22), (11.75, 7.85, 14.52), m["tpo_roof"])

    # 4-Bay North-Facing (+Y) Sawtooth Clerestory Skylight Monitors
    # Spanning X in [-9.60, +9.60], Y from -5.20 to +2.80 (4 bays x 2.00 m depth)
    # Each bay rises from Z = 14.52 at its south (-Y) edge to Z = 17.60 at its north (+Y) glazed face
    for bay in range(4):
        y0 = -5.20 + bay * 2.00
        y1 = y0 + 2.00
        # Sloped Patinated Standing-Seam Copper South Roof Plane (approximated cleanly with ramp_y)
        s.ramp_y(-9.60, 9.60, y0, y1 - 0.14, 14.52, 17.60, m["copper_patina"])
        # Side copper gable cheeks closing the sawtooth monitor
        s.box((-9.60, y0, 14.52), (-9.40, y1, 17.60), m["copper_patina"])
        s.box((9.40, y0, 14.52), (9.60, y1, 17.60), m["copper_patina"])
        # North-facing (+Y) vertical multi-pane clerestory skylight glazing
        s.box((-9.40, y1 - 0.12, 14.60), (9.40, y1 - 0.04, 17.48), m["glass_skylight"])
        # Bronze skylight mullions
        for i in range(13):
            mx = -9.40 + i * (18.80 / 12.0)
            s.box((mx - 0.045, y1 - 0.16, 14.52), (mx + 0.045, y1, 17.62), m["bronze_dark"])
        # Copper ridge cap
        s.box((-9.66, y1 - 0.22, 17.55), (9.66, y1 + 0.04, 17.72), m["copper_patina"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 09: Screened Rooftop Air-Cooled Chiller, DOAS AHU, Solar PV & Lightning Rods
# ---------------------------------------------------------------------------
def build_09_rooftop_mep_and_solar(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("09_Rooftop_HVAC_Chiller_And_PV")

    # Acoustic Bronze-Louvered Mechanical Yard Screen on Rear Roof (Y = 3.40 -> 7.40, X = -10.8 -> -1.2)
    s.box((-10.80, 3.40, 14.52), (-1.20, 3.58, 16.90), m["louver_mech"])
    s.box((-10.80, 7.22, 14.52), (-1.20, 7.40, 16.90), m["louver_mech"])
    s.box((-10.80, 3.58, 14.52), (-10.62, 7.22, 16.90), m["louver_mech"])
    s.box((-1.38, 3.58, 14.52), (-1.20, 7.22, 16.90), m["louver_mech"])

    # Packaged Air-Cooled Chiller with 4 Top Condenser Fans
    s.box((-10.10, 4.10, 14.52), (-6.30, 6.60, 14.78), m["steel_dark"])  # dunnage curb
    s.box((-10.00, 4.20, 14.78), (-6.40, 6.50, 16.45), m["galv_steel"])
    for fx in (-9.30, -8.40, -7.50, -6.90):
        s.cylinder((fx, 5.35, 16.45), (fx, 5.35, 16.68), 0.34, m["steel_dark"], segments=12)

    # DOAS Air-Handling Unit + Flanged Galvanized Ductwork
    s.box((-5.60, 4.20, 14.52), (-2.10, 6.40, 16.30), m["galv_steel"])
    s.box((-4.80, 3.60, 15.10), (-3.80, 4.20, 15.85), m["galv_steel"])
    s.box((-3.20, 3.60, 15.10), (-2.40, 4.20, 15.85), m["galv_steel"])

    # 10 South-Tilted Monocrystalline Solar PV Panels on Rear East Roof (X = 0.0 -> 10.6, Y = 3.8 -> 7.2)
    for row in range(2):
        py = 4.30 + row * 1.85
        for col in range(5):
            px = 0.60 + col * 2.05
            # Aluminum racking legs
            s.box((px - 0.85, py - 0.55, 14.52), (px - 0.78, py - 0.48, 14.90), m["galv_steel"])
            s.box((px + 0.78, py + 0.48, 14.52), (px + 0.85, py + 0.55, 15.35), m["galv_steel"])
            # Tilted PV panel
            s.ramp_y(px - 0.92, px + 0.92, py - 0.65, py + 0.65, 14.90, 15.38, m["solar_pv"])

    # Copper Lightning Arrestor Rods rising to Z = 18.60 m on sawtooth peaks
    for lx in (-9.50, 0.0, 9.50):
        s.cylinder((lx, 2.70, 17.65), (lx, 2.70, 18.60), 0.02, m["copper_bright"], segments=8)

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 10: Civic Flagpoles, Banners & Architectural Uplighting
# ---------------------------------------------------------------------------
def build_10_flagpoles_and_lighting(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("10_Civic_Flagpoles_And_Exterior_Lighting")

    # Twin Monumental Civic Flagpoles flanking the Grand Staircase
    for fx in (-7.60, 7.60):
        fy = -8.40
        s.box((fx - 0.45, fy - 0.45, 0.16), (fx + 0.45, fy + 0.45, 0.82), m["granite"])
        s.cylinder((fx, fy, 0.82), (fx, fy, 11.80), 0.075, m["stainless"], segments=12)
        s.icosphere((fx, fy, 11.92), 0.13, m["brass"], subdivisions=2)
        # Civic vertical banner
        s.box((fx + 0.08, fy - 0.03, 8.60), (fx + 1.15, fy + 0.03, 11.40), m["banner_navy"])
        s.box((fx + 0.08, fy - 0.035, 9.75), (fx + 1.15, fy + 0.035, 10.25), m["banner_gold"])

    # Recessed Column-Base Architectural Uplight Wells along Front Colonnade
    for cx in (-11.4, -8.86, -6.33, -3.80, -1.27, 1.27, 3.80, 6.33, 8.86, 11.4):
        s.box((cx - 0.18, -6.72, 1.36), (cx + 0.18, -6.54, 1.41), m["light_warm"])

    # Monumental Bronze Wall Sconces flanking the Central Civic Portal
    for sx in (-2.85, 2.85):
        s.box((sx - 0.12, -4.78, 3.10), (sx + 0.12, -4.60, 3.95), m["bronze_dark"])
        s.box((sx - 0.08, -4.82, 3.22), (sx + 0.08, -4.74, 3.82), m["light_warm"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 11: Rear Archive Loading Dock, Book-Drop & Staff Service Entry (+Y)
# ---------------------------------------------------------------------------
def build_11_rear_loading_and_service(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("11_Rear_Service_BookDrop_And_Loading")

    # Recessed Archive Freight Loading Bay (+Y = 7.60 -> 8.20, X in [-3.20, +3.20])
    s.box((-3.20, 7.60, 1.38), (3.20, 8.20, 5.20), m["steel_dark"])
    # Ribbed Galvanized Coiling Roll-Up Door
    s.box((-2.80, 8.05, 1.40), (2.80, 8.18, 4.90), m["galv_steel"])
    for rz in range(12):
        z_rib = 1.65 + rz * 0.28
        s.box((-2.78, 8.16, z_rib), (2.78, 8.21, z_rib + 0.04), m["steel_dark"])

    # Concrete Loading Dock Platform, Rubber Bumpers & Safety Bollards
    s.box((-3.60, 8.20, 0.16), (3.60, 9.20, 1.26), m["concrete_dark"])
    for bx in (-2.4, -0.8, 0.8, 2.4):
        s.box((bx - 0.16, 9.18, 0.88), (bx + 0.16, 9.32, 1.24), m["rubber_black"])
    for px in (-3.85, 3.85):
        s.cylinder((px, 9.35, 0.16), (px, 9.35, 1.20), 0.09, m["safety_yellow"], segments=10)

    # Rear Staff Hollow-Metal Exit Door, Canopy & Security Light (X = -6.8)
    s.box((-7.40, 8.12, 1.38), (-6.20, 8.24, 3.65), m["steel_dark"])
    s.box((-7.65, 8.20, 3.72), (-5.95, 9.10, 3.84), m["bronze_dark"])
    s.box((-6.92, 8.22, 3.86), (-6.68, 8.38, 4.02), m["light_warm"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Subsystem 12: Copper Downspouts, Brass Siamese FDC & Rear Utility Yard
# ---------------------------------------------------------------------------
def build_12_stormwater_fdc_utilities(m: dict[str, bpy.types.Material]) -> bpy.types.Object:
    s = CivicMesh("12_Stormwater_FDC_And_Utility_Yard")

    # 4 Patinated Copper Stormwater Downspouts with Collector Leader Heads along Rear +Y
    for dx in (-11.2, -4.0, 4.0, 11.2):
        # Collector leader head near cornice
        s.box((dx - 0.22, 8.18, 13.45), (dx + 0.22, 8.52, 14.00), m["copper_patina"])
        # Vertical copper downspout pipe
        s.cylinder((dx, 8.36, 0.20), (dx, 8.36, 13.45), 0.065, m["copper_bright"], segments=10)
        # Straps every 2.8 m
        for sz in (2.4, 5.2, 8.0, 10.8):
            s.box((dx - 0.10, 8.20, sz - 0.03), (dx + 0.10, 8.44, sz + 0.03), m["bronze_dark"])

    # Polished Brass Siamese Fire Department Connection (FDC) + Alarm Gong (X = +6.4, Y = 8.25)
    fx, fy = 6.40, 8.28
    s.cylinder((fx, fy, 0.90), (fx, fy, 1.40), 0.055, m["brass"], segments=10)
    s.cylinder((fx - 0.14, fy + 0.14, 1.25), (fx + 0.14, fy + 0.14, 1.25), 0.045, m["brass"], segments=10)
    s.quad_uv((fx - 0.24, fy - 0.04, 1.50), (fx + 0.24, fy - 0.04, 1.50), (fx + 0.24, fy - 0.04, 1.80), (fx - 0.24, fy - 0.04, 1.80), m["sign_fdc"])
    # Red fire alarm gong bell above FDC
    s.cylinder((fx, fy - 0.02, 2.35), (fx, fy + 0.08, 2.35), 0.14, m["red_alarm"], segments=14)

    # Pad-Mounted 3-Phase Utility Transformer & Fenced Yard (X = +9.2, Y = 9.0)
    s.box((8.20, 8.40, 0.16), (10.60, 10.10, 0.28), m["concrete_dark"])
    s.box((8.60, 8.65, 0.28), (10.20, 9.85, 1.78), m["green_transformer"])
    # Perimeter steel utility fence posts
    for ux in (8.25, 9.40, 10.55):
        s.cylinder((ux, 10.05, 0.28), (ux, 10.05, 2.05), 0.03, m["steel_dark"], segments=8)
    s.box((8.25, 10.02, 1.98), (10.55, 10.08, 2.04), m["steel_dark"])

    return s.finalize()


# ---------------------------------------------------------------------------
# Main Builder & Export Pipeline
# ---------------------------------------------------------------------------
def build_civic_athenaeum() -> list[bpy.types.Object]:
    clear_scene()
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    _, m = build_materials(tex_dir)

    objs = [
        build_01_plaza_stairs_ada(m),
        build_02_stylobate_and_colonnade(m),
        build_03_metro_canopy_and_portal(m),
        build_04_glazing_and_brise_soleil(m),
        build_05_interior_reading_hall(m),
        build_06_side_wings_and_walls(m),
        build_07_copper_parapet_crown(m),
        build_08_sawtooth_skylights(m),
        build_09_rooftop_mep_and_solar(m),
        build_10_flagpoles_and_lighting(m),
        build_11_rear_loading_and_service(m),
        build_12_stormwater_fdc_utilities(m),
    ]

    # Add warm architectural interior & plaza point/area lights for Cycles hero renders
    for name, loc, energy, color in [
        ("Light_ReadingHall_Center", (0.0, 0.5, 10.8), 2600.0, (1.0, 0.88, 0.70)),
        ("Light_ReadingHall_West", (-5.5, 0.5, 9.8), 1600.0, (1.0, 0.88, 0.72)),
        ("Light_ReadingHall_East", (5.5, 0.5, 9.8), 1600.0, (1.0, 0.88, 0.72)),
        ("Light_Metro_Canopy", (14.0, -1.2, 3.8), 900.0, (0.88, 0.94, 1.0)),
    ]:
        ldata = bpy.data.lights.new(name=name, type="POINT")
        ldata.energy = energy
        ldata.color = color
        ldata.shadow_soft_size = 0.8
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = Vector(loc)
        bpy.context.collection.objects.link(lobj)

    return objs


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser(description="Build Building 04: Central Civic Athenaeum & Metro Hub")
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    return p.parse_args(argv)


def main() -> None:
    args = parse_args()
    objs = build_civic_athenaeum()
    total_tris = sum(len(o.data.polygons) * 2 for o in objs if o.type == "MESH")
    print(f"[bldg_04_civic_athenaeum] Built {len(objs)} subsystem meshes (~{total_tris} tris).")

    if args.export_blend:
        out_blend = Path(args.export_blend)
        out_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
        print(f"[bldg_04_civic_athenaeum] Saved packed .blend -> {out_blend}")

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
        print(f"[bldg_04_civic_athenaeum] Exported .glb -> {out_glb}")


if __name__ == "__main__":
    main()
