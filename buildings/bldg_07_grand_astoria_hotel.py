#!/usr/bin/env python3
"""Building 07 — The Grand Astoria Hotel & Rooftop Conservatory (750 Grand Blvd).

8-Story Art-Deco Boutique Urban Hotel, Illuminated Brass Marquee & Rooftop Glass Conservatory:
- Lot footprint: 24.0 m x 20.0 m, Z = [0.000, 32.400] m
- Flamed black-granite & warm Roman travertine grand arrival podium with red carpet runner
- Illuminated Art-Deco brass & glass hotel marquee canopy + vertical glowing blade sign
- Stepped Art-Deco fluted limestone & dark-bronze spandrel tower shaft (Floors 2-7)
- 7th-floor executive setback wrap-around terrace with glass/brass balustrades
- 8th-floor Rooftop Glass Conservatory & Sky Bar with patinated bronze ribs, warm interior
  chandeliers & stepped Art-Deco brass spire crown (Z = 32.40 m)
- Rear valet/linen service dock, rooftop cooling plant, downspouts & brass Siamese FDC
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


class AstoriaMesh(SubsystemMesh):
    def box(self, p0, p1, mat, uv_scale: float = 1.6):
        return self.add_box(p0, p1, mat, uv_scale=uv_scale)

    def cylinder(self, p0, p1, radius: float, mat, segments: int = 12):
        return self.add_cylinder(p0, p1, radius, mat=mat, segments=segments)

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
    m["limestone"] = lib.textured_pbr("Mat_Astoria_Limestone", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", normal_strength=1.10)
    m["granite"] = lib.textured_pbr("Mat_Astoria_Black_Granite", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", normal_strength=1.0)
    m["plaza"] = lib.textured_pbr("Mat_Astoria_Plaza_Slate", "paver_plaza_slate_albedo.png", "paver_plaza_slate_normal.png", "paver_plaza_slate_rough.png", normal_strength=0.85)
    m["terrazzo"] = lib.textured_pbr("Mat_Astoria_Lobby_Terrazzo", "terrazzo_civic_albedo.png", "terrazzo_civic_normal.png", "terrazzo_civic_rough.png", normal_strength=0.65)
    m["tpo_roof"] = lib.textured_pbr("Mat_Astoria_Roof", "tpo_coolroof_albedo.png", "tpo_coolroof_normal.png", "tpo_coolroof_rough.png", normal_strength=0.80)
    m["sign_astoria"] = lib.textured_pbr("Mat_Sign_Grand_Astoria", "sign_grand_astoria.png", roughness_val=0.22)
    m["sign_fdc"] = lib.textured_pbr("Mat_Sign_FDC", "sign_fdc_plate.png", roughness_val=0.35)

    m["asphalt"] = lib.solid_pbr("Mat_Asphalt_Road", (0.10, 0.105, 0.115), roughness=0.88)
    m["curb"] = lib.solid_pbr("Mat_Granite_Curb", (0.45, 0.44, 0.42), roughness=0.66)
    m["bronze_dark"] = lib.solid_pbr("Mat_ArtDeco_Dark_Bronze", (0.13, 0.10, 0.08), metallic=0.86, roughness=0.32)
    m["brass"] = lib.solid_pbr("Mat_ArtDeco_Polished_Brass", (0.82, 0.64, 0.24), metallic=0.94, roughness=0.20)
    m["carpet_red"] = lib.solid_pbr("Mat_Arrival_Red_Carpet", (0.58, 0.07, 0.09), roughness=0.86)
    m["galv"] = lib.solid_pbr("Mat_Galv_Steel", (0.58, 0.60, 0.62), metallic=0.84, roughness=0.38)
    m["red_alarm"] = lib.solid_pbr("Mat_Fire_Alarm_Red", (0.74, 0.08, 0.08), metallic=0.25, roughness=0.30)
    m["glass_clear"] = lib.make_arch_glass("Mat_Hotel_Clear_Glass", tint=(0.82, 0.88, 0.92), roughness=0.04, alpha=0.26)
    m["light_warm"] = lib.solid_pbr("Mat_ArtDeco_Warm_Glow", (1.0, 0.84, 0.52), roughness=0.2, emission_color=(1.0, 0.84, 0.52), emission_strength=8.0)
    m["light_red"] = lib.solid_pbr("Mat_FAA_Red", (1.0, 0.08, 0.06), roughness=0.15, emission_color=(1.0, 0.08, 0.06), emission_strength=9.0)
    return lib, m


def build_grand_astoria() -> list[bpy.types.Object]:
    clear_scene()
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    _, m = build_materials(tex_dir)
    objs = []

    # 01: Streetscape, Valet Drop-Off & Red Carpet Arrival
    s1 = AstoriaMesh("01_Valet_Plaza_And_RedCarpet")
    s1.box((-12.0, -10.0, 0.0), (12.0, 10.0, 0.02), m["asphalt"])
    s1.box((-11.4, -9.4, 0.02), (11.4, 9.4, 0.16), m["plaza"])
    s1.box((-11.4, -9.56, 0.0), (11.4, -9.40, 0.165), m["curb"])
    s1.box((11.40, -9.4, 0.0), (11.56, 9.4, 0.165), m["curb"])
    s1.box((-11.56, -9.4, 0.0), (-11.40, 9.4, 0.165), m["curb"])
    s1.box((-11.4, 9.40, 0.0), (11.4, 9.56, 0.165), m["curb"])
    # Red carpet arrival runner & brass stanchions
    s1.box((-1.6, -9.30, 0.16), (1.6, -6.20, 0.185), m["carpet_red"])
    for sx in (-1.75, 1.75):
        for sy in (-9.0, -7.8, -6.6):
            s1.cylinder((sx, sy, 0.16), (sx, sy, 1.05), 0.035, m["brass"], segments=10)
    # Art-Deco Brass Streetlamps
    for lx in (-9.2, -4.6, 4.6, 9.2):
        s1.cylinder((lx, -8.9, 0.16), (lx, -8.9, 4.1), 0.07, m["bronze_dark"], segments=10)
        s1.cylinder((lx, -8.9, 4.1), (lx, -8.9, 4.6), 0.16, m["light_warm"], segments=10)
    objs.append(s1.finalize())

    # 02: Flamed Black-Granite & Brass Grand Lobby Podium (Z = 0.16 -> 5.40 m)
    s2 = AstoriaMesh("02_BlackGranite_Grand_Podium")
    s2.box((-9.4, -6.4, 0.16), (9.4, 6.4, 5.40), m["granite"])
    s2.box((-9.6, -6.6, 5.15), (9.6, 6.6, 5.48), m["brass"])
    objs.append(s2.finalize())

    # 03: Illuminated Art-Deco Brass Marquee Canopy & Blade Sign
    s3 = AstoriaMesh("03_ArtDeco_Marquee_And_BladeSign")
    # Cantilevered brass & bronze marquee extending over red carpet (Y = -9.2 -> -6.4, Z = 4.2 -> 5.1)
    s3.box((-4.4, -9.2, 4.25), (4.4, -6.4, 5.05), m["bronze_dark"])
    s3.box((-4.5, -9.28, 4.20), (4.5, -6.38, 4.32), m["brass"])
    s3.box((-4.5, -9.28, 4.98), (4.5, -6.38, 5.10), m["brass"])
    # Marquee sign (1024x224 -> 4.57:1)
    s3.quad_uv((-1.90, -9.29, 4.26), (1.90, -9.29, 4.26), (1.90, -9.29, 5.09), (-1.90, -9.29, 5.09), m["sign_astoria"])
    # Under-marquee warm incandescent ceiling grid
    for mx in (-3.2, -1.6, 0.0, 1.6, 3.2):
        s3.box((mx - 0.35, -8.8, 4.18), (mx + 0.35, -6.8, 4.24), m["light_warm"])
    # Revolving Brass Lobby Entry Drum
    s3.cylinder((0.0, -6.45, 0.18), (0.0, -6.45, 3.40), 1.35, m["glass_clear"], segments=16)
    s3.cylinder((0.0, -6.45, 3.35), (0.0, -6.45, 3.60), 1.42, m["brass"], segments=16)
    objs.append(s3.finalize())

    # 04: Stepped Art-Deco Fluted Limestone Tower Shaft (Floors 2-6: Z = 5.48 -> 22.80 m)
    s4 = AstoriaMesh("04_ArtDeco_Limestone_Tower_Shaft")
    s4.box((-9.0, -6.0, 5.48), (9.0, 6.0, 22.80), m["limestone"])
    # Projecting vertical Art-Deco fluted pilasters on front & back
    for px in (-8.8, -5.6, -2.4, 2.4, 5.6, 8.8):
        s4.box((px - 0.36, -6.26, 5.48), (px + 0.36, -5.98, 23.40), m["limestone"])
        s4.box((px - 0.36, 5.98, 5.48), (px + 0.36, 6.26, 23.40), m["limestone"])
        # Brass Deco finial cap atop each pilaster
        s4.box((px - 0.28, -6.28, 23.40), (px + 0.28, -5.96, 23.85), m["brass"])
    objs.append(s4.finalize())

    # 05: Recessed Bronze Spandrels & Hotel Suite Casement Windows
    s5 = AstoriaMesh("05_Bronze_Spandrels_And_Windows")
    for fz in (6.4, 9.8, 13.2, 16.6, 20.0):
        for wx in (-7.2, -4.0, 0.0, 4.0, 7.2):
            w_half = 1.65 if wx == 0.0 else 1.05
            s5.box((wx - w_half, -6.08, fz), (wx + w_half, -5.96, fz + 2.35), m["bronze_dark"])
            s5.box((wx - w_half + 0.12, -6.06, fz + 0.12), (wx + w_half - 0.12, -5.98, fz + 2.22), m["glass_clear"])
            s5.box((wx - w_half, -6.08, fz - 0.65), (wx + w_half, -5.96, fz), m["bronze_dark"])
    objs.append(s5.finalize())

    # 06: 7th-Floor Setback Suite Level & Wrap-Around Terrace (Z = 22.80 -> 26.20 m)
    s6 = AstoriaMesh("06_Floor07_Setback_And_Terrace")
    s6.box((-9.1, -6.1, 22.80), (9.1, 6.1, 23.05), m["plaza"])
    # Glass & brass terrace balustrade
    s6.box((-9.0, -6.05, 23.05), (9.0, -5.98, 24.10), m["glass_clear"])
    s6.box((-9.04, -6.08, 24.10), (9.04, -5.95, 24.18), m["brass"])
    # Setback 7th-floor suite volume
    s6.box((-7.2, -4.4, 23.05), (7.2, 4.4, 26.20), m["limestone"])
    s6.box((-7.35, -4.55, 26.05), (7.35, 4.55, 26.30), m["brass"])
    objs.append(s6.finalize())

    # 07: 8th-Floor Rooftop Glass Conservatory & Sky Bar (Z = 26.30 -> 30.80 m)
    s7 = AstoriaMesh("07_Rooftop_Glass_Conservatory")
    # Glass walls & bronze structural ribs
    s7.box((-5.6, -3.4, 26.30), (5.6, 3.4, 29.80), m["glass_clear"])
    for rx in (-5.6, -2.8, 0.0, 2.8, 5.6):
        s7.box((rx - 0.10, -3.48, 26.30), (rx + 0.10, -3.32, 29.95), m["bronze_dark"])
        s7.box((rx - 0.10, 3.32, 26.30), (rx + 0.10, 3.48, 29.95), m["bronze_dark"])
        s7.box((rx - 0.10, -3.48, 29.80), (rx + 0.10, 3.48, 30.05), m["bronze_dark"])
    # Stepped Conservatory Skylight Crown & Illuminated Art-Deco Spire (Z = 30.05 -> 32.40 m)
    s7.box((-4.4, -2.4, 29.95), (4.4, 2.4, 30.75), m["glass_clear"])
    s7.box((-4.5, -2.5, 30.70), (4.5, 2.5, 30.86), m["brass"])
    s7.box((-1.6, -1.2, 30.86), (1.6, 1.2, 31.45), m["bronze_dark"])
    s7.cylinder((0.0, 0.0, 31.45), (0.0, 0.0, 32.28), 0.08, m["brass"], segments=12)
    s7.cylinder((0.0, 0.0, 32.28), (0.0, 0.0, 32.40), 0.11, m["light_red"], segments=10)
    objs.append(s7.finalize())

    # 08: Warm Interior Lobby, Suite Slabs & Sky Bar Chandeliers
    s8 = AstoriaMesh("08_Interior_Lobby_And_SkyBar")
    s8.box((-8.8, -5.8, 0.18), (8.8, 5.8, 0.30), m["terrazzo"])
    for lx in (-3.2, 0.0, 3.2):
        s8.cylinder((lx, 0.0, 28.60), (lx, 0.0, 29.50), 0.38, m["light_warm"], segments=12)
    objs.append(s8.finalize())

    # 09: Side Architectural Glazing & Vertical Brass Fins
    s9 = AstoriaMesh("09_Side_Glazing_And_Brass_Fins")
    for sx in (-9.04, 9.04):
        for fz in (6.4, 9.8, 13.2, 16.6, 20.0):
            for wy in (-3.2, 0.0, 3.2):
                s9.box((sx - 0.05, wy - 1.0, fz), (sx + 0.05, wy + 1.0, fz + 2.3), m["glass_clear"])
    objs.append(s9.finalize())

    # 10: Rooftop Mechanical & Cooling Equipment
    s10 = AstoriaMesh("10_Rooftop_HVAC_Plant")
    s10.box((-6.6, 3.6, 26.30), (-2.2, 4.3, 28.00), m["galv"])
    s10.box((2.2, 3.6, 26.30), (6.6, 4.3, 28.00), m["galv"])
    objs.append(s10.finalize())

    # 11: Rear Valet/Linen Service Dock (+Y)
    s11 = AstoriaMesh("11_Rear_Service_Linen_Dock")
    s11.box((-3.2, 6.35, 0.16), (3.2, 6.55, 3.80), m["bronze_dark"])
    s11.box((-2.8, 6.45, 0.18), (2.8, 6.58, 3.60), m["galv"])
    objs.append(s11.finalize())

    # 12: Stormwater Downspouts & Brass Siamese FDC
    s12 = AstoriaMesh("12_Downspouts_And_FDC")
    for dx in (-8.6, 8.6):
        s12.cylinder((dx, 6.48, 0.20), (dx, 6.48, 22.80), 0.065, m["bronze_dark"], segments=10)
    s12.cylinder((6.2, 6.50, 0.90), (6.2, 6.50, 1.40), 0.055, m["brass"], segments=10)
    s12.quad_uv((5.96, 6.44, 1.50), (6.44, 6.44, 1.50), (6.44, 6.44, 1.80), (5.96, 6.44, 1.80), m["sign_fdc"])
    s12.cylinder((6.2, 6.46, 2.35), (6.2, 6.56, 2.35), 0.14, m["red_alarm"], segments=14)
    objs.append(s12.finalize())

    return objs


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)
    objs = build_grand_astoria()
    print(f"[bldg_07_grand_astoria_hotel] Built {len(objs)} subsystem meshes.")
    if args.export_blend:
        Path(args.export_blend).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(args.export_blend))
    if args.export_glb:
        Path(args.export_glb).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=str(args.export_glb), export_format="GLB", export_materials="EXPORT", export_texcoords=True, export_normals=True, export_apply=True)


if __name__ == "__main__":
    main()
