#!/usr/bin/env python3
"""Building 08 — The Orpheum Grand Cinema & Jazz Theater (820 Broadway Row).

Historic Art-Deco Movie Palace & Performing Arts Theater (24.0 m x 22.0 m x 21.80 m):
- Recessed terrazzo theater vestibule with freestanding brass & glass Ticket Box Office booth
- Cantilevered Art-Deco cinema marquee with 1:1 readerboard, glowing chase-bulb soffit &
  14 m vertical illuminated "ORPHEUM" blade tower sign
- Illuminated movie poster display cases & brass double theater doors
- Fluted cream-terracotta & crimson-accented auditorium hall with blind acoustic pilasters
- Towering rear Stage Fly-Tower Loft (Z = 21.80 m) with rooftop smoke-vent louvers
- Interior tiered auditorium seating & illuminated stage proscenium arch
- Side emergency egress doors with exterior exit lamps, rear scenery loading dock,
  rooftop HVAC chillers, downspouts & brass Siamese FDC
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from buildings.shared.arch_builder import ArchMaterialLibrary, SubsystemMesh
from buildings.shared.pbr_textures import ensure_all_textures


class TheaterMesh(SubsystemMesh):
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
    m["limestone"] = lib.textured_pbr("Mat_Orpheum_Limestone", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", normal_strength=1.05)
    m["brick_rear"] = lib.textured_pbr("Mat_Orpheum_Stage_Brick", "foundry_brick_albedo.png", "foundry_brick_normal.png", "foundry_brick_rough.png", normal_strength=1.10)
    m["terrazzo"] = lib.textured_pbr("Mat_Orpheum_Vestibule_Terrazzo", "terrazzo_civic_albedo.png", "terrazzo_civic_normal.png", "terrazzo_civic_rough.png", normal_strength=0.65)
    m["granite"] = lib.textured_pbr("Mat_Orpheum_Granite", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", normal_strength=1.0)
    m["sidewalk"] = lib.textured_pbr("Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png", "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", normal_strength=0.80)
    m["tpo_roof"] = lib.textured_pbr("Mat_TPO_Roof", "tpo_coolroof_albedo.png", "tpo_coolroof_normal.png", "tpo_coolroof_rough.png", normal_strength=0.80)
    m["louver"] = lib.textured_pbr("Mat_Acoustic_Louver", "louver_mech_albedo.png", "louver_mech_normal.png", "louver_mech_rough.png", metallic=0.72, normal_strength=1.2)

    m["sign_marquee"] = lib.textured_pbr("Mat_Sign_Orpheum_Marquee", "sign_orpheum_marquee.png", roughness_val=0.22)
    m["sign_blade"] = lib.textured_pbr("Mat_Sign_Orpheum_Blade", "sign_orpheum_blade.png", roughness_val=0.22)
    m["sign_fdc"] = lib.textured_pbr("Mat_Sign_FDC", "sign_fdc_plate.png", roughness_val=0.35)

    m["asphalt"] = lib.solid_pbr("Mat_Asphalt_Road", (0.10, 0.105, 0.115), roughness=0.88)
    m["curb"] = lib.solid_pbr("Mat_Granite_Curb", (0.45, 0.44, 0.42), roughness=0.66)
    m["crimson"] = lib.solid_pbr("Mat_Theater_Crimson_Enamel", (0.58, 0.08, 0.10), metallic=0.30, roughness=0.28)
    m["brass"] = lib.solid_pbr("Mat_Theater_Polished_Brass", (0.84, 0.66, 0.24), metallic=0.94, roughness=0.20)
    m["bronze_dark"] = lib.solid_pbr("Mat_Theater_Dark_Bronze", (0.14, 0.11, 0.09), metallic=0.84, roughness=0.34)
    m["galv"] = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), metallic=0.84, roughness=0.38)
    m["velvet_seat"] = lib.solid_pbr("Mat_Auditorium_Velvet_Red", (0.48, 0.06, 0.08), roughness=0.88)
    m["glass_clear"] = lib.make_arch_glass("Mat_BoxOffice_Glass", tint=(0.82, 0.88, 0.92), roughness=0.04, alpha=0.24)
    m["light_bulb"] = lib.solid_pbr("Mat_Marquee_Warm_Bulb", (1.0, 0.86, 0.48), roughness=0.15, emission_color=(1.0, 0.86, 0.48), emission_strength=9.5)
    m["light_poster"] = lib.solid_pbr("Mat_Poster_Backlight", (0.95, 0.90, 0.76), roughness=0.2, emission_color=(0.95, 0.90, 0.76), emission_strength=3.5)
    return lib, m


def build_orpheum_theater() -> list[bpy.types.Object]:
    clear_scene()
    tex_dir = ensure_all_textures(ROOT_DIR / "buildings" / "textures")
    _, m = build_materials(tex_dir)
    objs = []

    # 01: Streetscape, Terrazzo Entry Forecourt & Stanchions
    s1 = TheaterMesh("01_Sidewalk_And_Terrazzo_Forecourt")
    s1.box((-12.0, -11.0, 0.0), (12.0, 11.0, 0.02), m["asphalt"])
    s1.box((-11.4, -10.4, 0.02), (11.4, 10.4, 0.16), m["sidewalk"])
    s1.box((-6.2, -10.2, 0.155), (6.2, -5.8, 0.172), m["terrazzo"])
    s1.box((-11.4, -10.56, 0.0), (11.4, -10.40, 0.165), m["curb"])
    s1.box((11.40, -10.4, 0.0), (11.56, 10.4, 0.165), m["curb"])
    s1.box((-11.56, -10.4, 0.0), (-11.40, 10.4, 0.165), m["curb"])
    s1.box((-11.4, 10.40, 0.0), (11.4, 10.56, 0.165), m["curb"])
    for lx in (-9.6, 9.6):
        s1.cylinder((lx, -9.8, 0.16), (lx, -9.8, 4.2), 0.07, m["bronze_dark"], segments=10)
        s1.cylinder((lx, -9.8, 4.2), (lx, -9.8, 4.65), 0.16, m["light_bulb"], segments=10)
    objs.append(s1.finalize())

    # 02: Art-Deco Front Facade & Recessed Entry Vestibule (Y = -7.6 -> -5.8, Z = 0.16 -> 14.8 m)
    s2 = TheaterMesh("02_ArtDeco_Theater_Front_Facade")
    s2.box((-9.4, -7.6, 0.16), (-5.2, -5.8, 14.80), m["limestone"])
    s2.box((5.2, -7.6, 0.16), (9.4, -5.8, 14.80), m["limestone"])
    s2.box((-5.2, -7.6, 5.20), (5.2, -5.8, 15.80), m["limestone"])
    # Stepped Art-Deco central crown pediment & crimson/brass vertical flutes
    s2.box((-3.8, -7.75, 14.80), (3.8, -5.8, 16.90), m["limestone"])
    s2.box((-3.9, -7.82, 16.75), (3.9, -5.75, 17.05), m["brass"])
    for fx in (-8.4, -6.6, 6.6, 8.4):
        s2.box((fx - 0.28, -7.80, 1.40), (fx + 0.28, -7.56, 14.80), m["crimson"])
        s2.box((fx - 0.12, -7.86, 1.40), (fx + 0.12, -7.74, 14.80), m["brass"])
    objs.append(s2.finalize())

    # 03: Cantilevered Art-Deco Cinema Marquee & 14m Vertical "ORPHEUM" Blade Tower
    s3 = TheaterMesh("03_Cinema_Marquee_And_Blade_Tower")
    # Main cantilevered marquee box (X in [-5.4, +5.4], Y = -10.3 -> -7.5, Z = 4.10 -> 5.65)
    s3.box((-5.4, -10.3, 4.10), (5.4, -7.5, 5.65), m["crimson"])
    s3.box((-5.5, -10.38, 4.02), (5.5, -7.45, 4.18), m["brass"])
    s3.box((-5.5, -10.38, 5.56), (5.5, -7.45, 5.72), m["brass"])
    # 1:1 Aspect Readerboard Sign on Front (1024x256 -> 4:1 -> 5.2m x 1.30m)
    s3.quad_uv((-2.60, -10.39, 4.22), (2.60, -10.39, 4.22), (2.60, -10.39, 5.52), (-2.60, -10.39, 5.52), m["sign_marquee"])
    # Glowing chase-bulb soffit ceiling under marquee
    for bx in (-4.0, -2.0, 0.0, 2.0, 4.0):
        for by in (-9.6, -8.4):
            s3.cylinder((bx, by, 4.00), (bx, by, 4.08), 0.14, m["light_bulb"], segments=10)
    # 14 m Vertical Illuminated "ORPHEUM" Blade Tower Sign (256x1024 -> 1:4 -> 2.1m x 8.4m)
    s3.box((-0.30, -9.80, 5.72), (0.30, -7.60, 14.60), m["crimson"])
    s3.box((-0.36, -9.88, 5.72), (0.36, -9.74, 14.68), m["brass"])
    # 1:4 vertical blade faces on +X and -X
    s3.quad_uv((0.31, -9.75, 5.95), (0.31, -7.65, 5.95), (0.31, -7.65, 14.35), (0.31, -9.75, 14.35), m["sign_blade"])
    s3.quad_uv((-0.31, -7.65, 5.95), (-0.31, -9.75, 5.95), (-0.31, -9.75, 14.35), (-0.31, -7.65, 14.35), m["sign_blade"])
    objs.append(s3.finalize())

    # 04: Freestanding Brass Ticket Box Office, Poster Cases & Entry Doors
    s4 = TheaterMesh("04_Ticket_BoxOffice_And_Posters")
    # Freestanding octagonal/cylindrical Brass & Glass Ticket Booth at (0, -7.6)
    s4.cylinder((0.0, -7.6, 0.17), (0.0, -7.6, 1.25), 0.92, m["crimson"], segments=12)
    s4.cylinder((0.0, -7.6, 1.25), (0.0, -7.6, 2.75), 0.86, m["glass_clear"], segments=12)
    s4.cylinder((0.0, -7.6, 2.75), (0.0, -7.6, 3.05), 0.96, m["brass"], segments=12)
    # Illuminated Movie Poster Display Cases flanking entrance
    for px in (-7.4, -5.8, 5.8, 7.4):
        s4.box((px - 0.55, -7.70, 1.05), (px + 0.55, -7.56, 2.85), m["brass"])
        s4.box((px - 0.45, -7.72, 1.15), (px + 0.45, -7.62, 2.75), m["light_poster"])
    # Recessed Double Brass Theater Doors at Y = -5.8
    for dx in (-2.8, 2.8):
        s4.box((dx - 1.1, -5.90, 0.17), (dx + 1.1, -5.75, 3.10), m["brass"])
        s4.box((dx - 0.9, -5.92, 0.45), (dx + 0.9, -5.73, 2.90), m["glass_clear"])
    objs.append(s4.finalize())

    # 05: Main Auditorium Hall Masonry Shell (Y = -5.8 -> +4.6, Z = 0.16 -> 14.2 m)
    s5 = TheaterMesh("05_Auditorium_Hall_Shell")
    s5.box((-9.4, -5.8, 0.16), (-8.9, 4.6, 14.20), m["limestone"])
    s5.box((8.9, -5.8, 0.16), (9.4, 4.6, 14.20), m["limestone"])
    s5.box((-8.9, -5.8, 13.70), (8.9, 4.6, 14.20), m["tpo_roof"])
    # Blind Acoustic Side Pilasters
    for py in (-3.2, -0.6, 2.0):
        s5.box((-9.62, py - 0.35, 0.16), (-9.38, py + 0.35, 14.20), m["limestone"])
        s5.box((9.38, py - 0.35, 0.16), (9.62, py + 0.35, 14.20), m["limestone"])
    objs.append(s5.finalize())

    # 06: Towering Rear Stage Fly-Tower Loft (Y = 4.6 -> 9.2, Z = 0.16 -> 21.80 m)
    s6 = TheaterMesh("06_Stage_FlyTower_Loft")
    s6.box((-9.4, 4.6, 0.16), (9.4, 9.2, 21.40), m["brick_rear"])
    s6.box((-9.55, 4.45, 21.40), (9.55, 9.35, 21.80), m["limestone"])
    # Stage-house smoke-vent louver monitor atop Fly-Tower
    s6.box((-4.2, 5.8, 21.80), (4.2, 8.0, 22.80), m["louver"])
    objs.append(s6.finalize())

    # 07: Interior Tiered Auditorium Seating & Illuminated Stage Proscenium
    s7 = TheaterMesh("07_Interior_Auditorium_And_Stage")
    for row in range(6):
        ry = -3.6 + row * 1.15
        rz = 1.60 - row * 0.20
        s7.box((-7.6, ry, 0.18), (7.6, ry + 0.90, rz), m["velvet_seat"])
    # Raised Timber Stage & Brass Proscenium Arch
    s7.box((-8.2, 3.6, 0.18), (8.2, 5.2, 1.40), m["bronze_dark"])
    s7.box((-6.4, 4.5, 1.40), (6.4, 4.7, 9.20), m["crimson"])
    s7.box((-6.8, 4.4, 9.20), (6.8, 4.7, 9.80), m["brass"])
    objs.append(s7.finalize())

    # 08: Parapet Crown & Auditorium Roof Coping
    s8 = TheaterMesh("08_Parapet_And_Coping")
    s8.box((-9.4, -5.8, 14.20), (-9.0, 4.6, 15.10), m["limestone"])
    s8.box((9.0, -5.8, 14.20), (9.4, 4.6, 15.10), m["limestone"])
    s8.box((-9.46, -5.8, 15.10), (-8.94, 4.6, 15.22), m["brass"])
    s8.box((8.94, -5.8, 15.10), (9.46, 4.6, 15.22), m["brass"])
    objs.append(s8.finalize())

    # 09: Rooftop Auditorium HVAC Chillers & Ductwork
    s9 = TheaterMesh("09_Rooftop_HVAC_Chillers")
    s9.box((-6.2, -2.0, 14.20), (-1.4, 2.2, 16.40), m["galv"])
    s9.box((1.4, -2.0, 14.20), (6.2, 2.2, 16.40), m["galv"])
    objs.append(s9.finalize())

    # 10: Side Emergency Egress Doors & Exterior Exit Lamps
    s10 = TheaterMesh("10_Side_Emergency_Exits")
    for sx in (-9.46, 9.46):
        for ey in (-2.0, 1.8):
            s10.box((sx - 0.08, ey - 0.90, 0.16), (sx + 0.08, ey + 0.90, 2.55), m["crimson"])
            s10.box((sx - 0.12, ey - 0.20, 2.70), (sx + 0.12, ey + 0.20, 2.95), m["light_bulb"])
    objs.append(s10.finalize())

    # 11: Rear Stage-Door & Scenery Loading Dock (+Y)
    s11 = TheaterMesh("11_Rear_Scenery_Loading_Dock")
    s11.box((-3.4, 9.15, 0.16), (3.4, 9.35, 4.80), m["bronze_dark"])
    s11.box((-3.0, 9.22, 0.18), (3.0, 9.38, 4.60), m["galv"])
    objs.append(s11.finalize())

    # 12: Stormwater Downspouts & Brass Siamese FDC
    s12 = TheaterMesh("12_Downspouts_And_FDC")
    for dx in (-8.8, 8.8):
        s12.cylinder((dx, 9.28, 0.20), (dx, 9.28, 21.40), 0.065, m["galv"], segments=10)
    s12.cylinder((6.2, 9.30, 0.90), (6.2, 9.30, 1.40), 0.055, m["brass"], segments=10)
    s12.quad_uv((5.96, 9.24, 1.50), (6.44, 9.24, 1.50), (6.44, 9.24, 1.80), (5.96, 9.24, 1.80), m["sign_fdc"])
    objs.append(s12.finalize())

    return objs


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--export-blend", type=str, default=None)
    p.add_argument("--export-glb", type=str, default=None)
    args = p.parse_args(argv)
    objs = build_orpheum_theater()
    print(f"[bldg_08_orpheum_theater] Built {len(objs)} subsystem meshes.")
    if args.export_blend:
        Path(args.export_blend).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(args.export_blend))
    if args.export_glb:
        Path(args.export_glb).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=str(args.export_glb), export_format="GLB", export_materials="EXPORT", export_texcoords=True, export_normals=True, export_apply=True)


if __name__ == "__main__":
    main()
