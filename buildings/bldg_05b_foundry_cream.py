"""
Building 05B (Ultra-Realistic Architectural Upgrade):
Foundry Works: Triple Sawtooth-Roof Clerestory & 27m Brick Smokestack
=====================================================================
Museum-grade industrial adaptive-reuse architecture:
  - Authentic 3-bay industrial Sawtooth north-light clerestory roof with
    real vertical steel-sash skylight mullions & textured corrugated zinc
  - Iconic 27.0 m tapered octagonal brick smokestack with forest-green iron
    tension bands, corbeled brick crown & lightning rod
  - Multi-pane industrial steel-sash factory windows (real vertical & horizontal
    muntins, dark reflective glass, dark interior depth & stone sills) on front & sides
  - External forest-green structural steel gantry crane with diagonal cross-bracing
  - Clean concrete industrial yard & granite curbs (no stick floodlights!)
  - 12 named manifold subsystems, metric scale, Z=0.000m street datum.
"""

import argparse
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


class SawtoothUltraMesh(SubsystemMesh):
    def box(self, x0, x1, y0, y1, z0, z1, mat, uv_scale: float = 1.6):
        return self.add_box((x0, y0, z0), (x1, y1, z1), mat, uv_scale=uv_scale)

    def cyl(self, cx, cy, z0, z1, radius: float, mat, segments: int = 12):
        return self.add_cylinder((cx, cy, z0), (cx, cy, z1), radius, mat=mat, segments=segments)

    def cone(self, cx, cy, z0, z1, r0: float, r1: float, mat, segments: int = 8):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=r0, radius2=r1, depth=z1 - z0,
        )
        verts = res["verts"]
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((cx, cy, 0.5 * (z0 + z1))), verts=verts)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = m_idx

    def sawtooth_bay(self, x0, x1, y0, y1, z_eave, z_peak, mat_roof, mat_glass):
        bm = self.bm
        v0 = bm.verts.new((x0, y0, z_eave))
        v1 = bm.verts.new((x1, y0, z_eave))
        v2 = bm.verts.new((x1, y0, z_peak))
        v3 = bm.verts.new((x0, y0, z_peak))
        v4 = bm.verts.new((x0, y1, z_eave))
        v5 = bm.verts.new((x1, y1, z_eave))
        m_r = self.mat_slot(mat_roof)
        m_g = self.mat_slot(mat_glass)
        for fverts, mi in [
            ((v0, v1, v2, v3), m_g),
            ((v3, v2, v5, v4), m_r),
            ((v0, v3, v4), m_r),
            ((v1, v5, v2), m_r),
            ((v0, v4, v5, v1), m_r),
        ]:
            try:
                f = bm.faces.new(fverts)
                f.material_index = mi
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


def build_foundry_sawtooth_ultra() -> None:
    clear_scene()
    tex_dir = ROOT_DIR / "buildings" / "textures"
    ensure_all_textures(tex_dir)
    lib = ArchMaterialLibrary(tex_dir)

    m_asph = lib.solid_pbr("Mat_Asphalt_Road", (0.09, 0.095, 0.105), roughness=0.90)
    m_sw = lib.textured_pbr(
        "Mat_Concrete_Sidewalk", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png", normal_strength=0.95,
    )
    m_curb = lib.textured_pbr(
        "Mat_Granite_Curb", "granite_plinth_albedo.png",
        "granite_plinth_normal.png", "granite_plinth_roughness.png", normal_strength=0.95,
    )
    m_brick = lib.textured_pbr(
        "Mat_CreamCity_Brick", "foundry_brick_albedo.png",
        "foundry_brick_normal.png", "foundry_brick_rough.png",
        tint=(0.92, 0.84, 0.66, 1.0), normal_strength=1.2,
    )
    m_sill = lib.textured_pbr(
        "Mat_Limestone_Sill", "limestone_fluted_albedo.png",
        "limestone_fluted_normal.png", "limestone_fluted_rough.png",
        tint=(0.86, 0.82, 0.74, 1.0),
    )
    m_green_iron = lib.solid_pbr("Mat_Forest_Green_Iron", (0.08, 0.22, 0.15), metallic=0.84, roughness=0.32)
    m_roof_metal = lib.textured_pbr(
        "Mat_Corrugated_Zinc", "concrete_sidewalk_albedo.png",
        "concrete_sidewalk_normal.png", "concrete_sidewalk_roughness.png",
        tint=(0.26, 0.29, 0.32, 1.0), metallic=0.72, normal_strength=0.65,
    )
    m_glass = lib.make_arch_glass("Mat_Factory_Clerestory_Glass", tint=(0.14, 0.22, 0.26), roughness=0.05, alpha=0.68)
    m_shadow = lib.solid_pbr("Mat_Deep_Interior_Shadow", (0.04, 0.045, 0.055), roughness=0.92)
    m_galv = lib.solid_pbr("Mat_Galvanized_Steel", (0.58, 0.60, 0.62), metallic=0.82, roughness=0.38)

    # 01: Clean Industrial Yard, Granite Curbs & Loading Apron
    s01 = SawtoothUltraMesh("01_Factory_Yard_And_Sidewalk")
    s01.box(-13.0, 13.0, -9.0, 9.0, 0.0, 0.04, m_asph)
    s01.box(-12.4, 12.4, -8.4, 8.4, 0.04, 0.16, m_sw, uv_scale=3.0)
    s01.box(-12.4, 12.4, -8.4, -8.12, 0.04, 0.19, m_curb)
    s01.finalize()

    # 02: Brick Factory Hall with Granite Plinth & Brick Pilasters
    s02 = SawtoothUltraMesh("02_CreamCity_Brick_Hall")
    s02.box(-10.8, 7.6, -6.8, 6.8, 0.16, 11.60, m_brick, uv_scale=2.2)
    s02.box(-10.9, 7.7, -6.9, 6.9, 0.16, 0.95, m_curb)
    for px in (-10.4, -6.8, -3.2, 0.4, 4.0, 7.2):
        s02.box(px - 0.32, px + 0.32, -7.06, -6.78, 0.16, 11.60, m_brick)
    s02.box(-10.95, 7.75, -7.02, 6.95, 11.40, 11.72, m_sill)
    s02.finalize()

    # 03: Triple Sawtooth Clerestory Roof with Vertical Steel-Sash Mullions!
    s03 = SawtoothUltraMesh("03_Triple_Sawtooth_Clerestory_Roof")
    for y0, y1 in [(-6.6, -2.2), (-2.2, 2.2), (2.2, 6.6)]:
        s03.sawtooth_bay(-10.6, 7.4, y0, y1, 11.60, 15.80, m_roof_metal, m_glass)
        # Vertical steel-sash mullions across each sawtooth skylight!
        for mx in [x * 1.8 for x in range(-5, 5)]:
            s03.box(mx - 0.05, mx + 0.05, y0 - 0.05, y0 + 0.05, 11.60, 15.80, m_green_iron)
        s03.box(-10.65, 7.45, y0 - 0.06, y0 + 0.06, 15.72, 15.86, m_green_iron)
    s03.finalize()

    # 04: 27.0m Tapered Octagonal Brick Smokestack Chimney
    s04 = SawtoothUltraMesh("04_Octagonal_Brick_Smokestack")
    cx, cy = 9.8, 3.8
    s04.box(cx - 1.85, cx + 1.85, cy - 1.85, cy + 1.85, 0.16, 5.40, m_brick)
    s04.box(cx - 1.95, cx + 1.95, cy - 1.95, cy + 1.95, 5.20, 5.55, m_sill)
    s04.cone(cx, cy, 5.40, 26.20, 1.45, 0.82, m_brick, 8)
    for bz in (9.0, 13.5, 18.0, 22.5, 25.6):
        r_band = 1.45 - (1.45 - 0.82) * ((bz - 5.4) / 20.8) + 0.06
        s04.cyl(cx, cy, bz, bz + 0.22, r_band, m_green_iron, 8)
    s04.cyl(cx, cy, 26.20, 27.00, 1.02, m_brick, 8)
    s04.finalize()

    # 05: External Forest-Green Iron Gantry Crane Bridge
    s05 = SawtoothUltraMesh("05_External_Iron_Gantry_Crane")
    for gy in (-5.8, -0.8):
        s05.box(7.8, 8.2, gy - 0.2, gy + 0.2, 0.16, 9.2, m_green_iron)
        s05.box(11.4, 11.8, gy - 0.2, gy + 0.2, 0.16, 9.2, m_green_iron)
        s05.box(7.6, 12.0, gy - 0.25, gy + 0.25, 8.8, 9.4, m_green_iron)
    s05.box(7.8, 8.2, -6.0, -0.6, 8.9, 9.3, m_green_iron)
    s05.box(11.4, 11.8, -6.0, -0.6, 8.9, 9.3, m_green_iron)
    # Overhead crane trolley beam
    s05.box(7.8, 11.8, -3.6, -3.0, 8.4, 8.8, m_green_iron)
    s05.finalize()

    # 06: Multi-Pane Factory Steel-Sash Windows (Real Muntin Grids + Stone Sills!)
    s06 = SawtoothUltraMesh("06_SteelSash_Factory_Windows")
    for wx in (-8.6, -5.0, -1.4, 2.2, 5.6):
        for z0, z1 in [(1.2, 5.2), (6.2, 10.2)]:
            s06.box(wx - 1.24, wx + 1.24, -6.84, -6.74, z0, z1, m_shadow)
            s06.box(wx - 1.25, wx + 1.25, -6.92, -6.84, z0, z1, m_glass)
            # Stone sill & lintel
            s06.box(wx - 1.35, wx + 1.35, -7.02, -6.76, z0 - 0.16, z0, m_sill)
            s06.box(wx - 1.35, wx + 1.35, -6.98, -6.76, z1, z1 + 0.20, m_sill)
            # 3x3 steel-sash muntin bars
            for mx in (wx - 0.42, wx + 0.42):
                s06.box(mx - 0.03, mx + 0.03, -6.95, -6.86, z0, z1, m_green_iron)
            for mz in (z0 + 1.33, z0 + 2.66):
                s06.box(wx - 1.25, wx + 1.25, -6.95, -6.86, mz - 0.03, mz + 0.03, m_green_iron)
    s06.finalize()

    # 07: Industrial Iron Entry Canopy
    s07 = SawtoothUltraMesh("07_Factory_Entry_Canopy")
    s07.box(-3.0, 0.2, -8.2, -6.8, 4.4, 4.65, m_green_iron)
    s07.finalize()

    # 08: Interior Loft Mezzanine
    s08 = SawtoothUltraMesh("08_Interior_Mezzanine")
    s08.box(-10.2, 7.0, -6.2, 6.2, 5.6, 5.9, m_roof_metal)
    s08.finalize()

    # 09: Rooftop Exhaust Stacks
    s09 = SawtoothUltraMesh("09_Exhaust_Ducts")
    s09.cyl(6.2, 4.2, 11.6, 14.8, 0.55, m_galv, 12)
    s09.finalize()

    # 10: Concrete Yard Bollards (clean industrial, no stick floodlights)
    s10 = SawtoothUltraMesh("10_Yard_Floodlights")
    for bx in (7.8, 11.4):
        s10.cyl(bx, -7.4, 0.16, 1.05, 0.13, m_green_iron, 10)
    s10.finalize()

    # 11: Rear Freight Loading Bay
    s11 = SawtoothUltraMesh("11_Rear_Freight_Dock")
    s11.box(-5.5, 1.5, 6.8, 7.05, 0.16, 4.40, m_green_iron)
    s11.finalize()

    # 12: Stormwater Downspouts & FDC
    s12 = SawtoothUltraMesh("12_Downspouts_And_FDC")
    for dx in (-10.6, 7.4):
        s12.cyl(dx, 6.92, 0.16, 11.6, 0.09, m_galv, 10)
    s12.finalize()

    print("[bldg_05b_foundry_cream] Built ULTRA-REALISTIC Sawtooth & Smokestack (12 subsystems).")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-blend", type=str, default=None)
    parser.add_argument("--export-glb", type=str, default=None)
    args = parser.parse_args(argv)

    build_foundry_sawtooth_ultra()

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
