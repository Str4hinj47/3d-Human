"""
Building 04C — Central Civic Athenaeum: Modernist Glass-Vault Library & Colonnade
=================================================================================
ULTRA-REALISTIC ARCHITECTURAL REDESIGN (C-Variant):
- Soaring 21.5m Barrel-Vaulted Steel-and-Glass Central Reading Hall with full arched
  steel trusses and curved mullion grid.
- Flanked by monumental travertine-clad reading wings with deep vertical bronze
  brise-soleil sun fins and recessed clerestory glazing.
- Grand travertine amphitheater entry stair leading to a triple-height glazed atrium.
"""
from __future__ import annotations

import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from shared.arch_builder import ArchMaterialLibrary, SubsystemMesh  # noqa: E402
from shared.pbr_textures import ensure_all_textures  # noqa: E402


class VaultMesh(SubsystemMesh):
    def __init__(self, name, col):
        super().__init__(name)
        self.col = col

    def box(self, p0, p1, mat):
        self.add_box(p0, p1, mat)

    def rot_box(self, center, dims, axis, angle, mat):
        m_idx = self.mat_slot(mat)
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        m_s = Matrix.Diagonal((dims[0], dims[1], dims[2], 1.0))
        m_r = Matrix.Rotation(angle, 4, axis)
        m_t = Matrix.Translation(center)
        bmesh.ops.transform(self.bm, matrix=m_t @ m_r @ m_s, verts=res["verts"])
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = m_idx

    def finalize(self):
        return self.build_object(self.col)


def build_civic_glassvault() -> bpy.types.Collection:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex_dir = os.path.join(SCRIPT_DIR, "textures")
    ensure_all_textures(tex_dir)

    col = bpy.data.collections.new("Bldg_04C_Civic_GlassVault")
    bpy.context.scene.collection.children.link(col)
    mats = ArchMaterialLibrary(tex_dir)

    m_trav = mats.textured_pbr("M04C_Travertine", "limestone_fluted_albedo.png", "limestone_fluted_normal.png", "limestone_fluted_rough.png", tint=(0.92, 0.89, 0.83, 1.0))
    m_plaza = mats.textured_pbr("M04C_Plaza", "terrazzo_civic_albedo.png", "terrazzo_civic_normal.png", "terrazzo_civic_rough.png", tint=(0.82, 0.80, 0.76, 1.0))
    m_granite = mats.textured_pbr("M04C_Granite", "granite_plinth_albedo.png", "granite_plinth_normal.png", "granite_plinth_roughness.png", tint=(0.48, 0.47, 0.46, 1.0))
    m_bronze = mats.solid_pbr("M04C_Bronze", (0.20, 0.16, 0.12), metallic=0.88, roughness=0.26)
    m_steel = mats.solid_pbr("M04C_Steel", (0.16, 0.18, 0.21), metallic=0.86, roughness=0.28)
    m_glass = mats.make_arch_glass("M04C_Glass", tint=(0.14, 0.24, 0.30), roughness=0.03, alpha=0.82)
    m_warm = mats.solid_pbr("M04C_Warm_Hall", (0.96, 0.86, 0.64), metallic=0.0, roughness=0.4, emission_color=(0.96, 0.86, 0.64), emission_strength=0.55)

    def mk(name):
        return VaultMesh(name, col)

    # 01: Civic Plaza & Grand Amphitheater Steps
    s01 = mk("01_Civic_Plaza_And_Steps")
    s01.box((-16.5, -14.5, -0.15), (16.5, 13.5, 0.0), m_plaza)
    for k in range(6):
        s01.box((-8.5 + k * 0.2, -12.6 + k * 0.45, k * 0.25), (8.5 - k * 0.2, -8.5, (k + 1) * 0.25), m_trav)
    s01.finalize()

    # 02: Elevated Travertine Plinth
    s02 = mk("02_Elevated_Plinth")
    s02.box((-14.5, -9.2, 0.0), (14.5, 9.8, 1.5), m_granite)
    s02.finalize()

    # 03: East & West Travertine Reading Wings with Deep Bronze Brise-Soleil Fins
    s03 = mk("03_Travertine_Reading_Wings")
    s03.box((-14.2, -8.5, 1.5), (-5.8, 9.2, 13.5), m_trav)
    s03.box((5.8, -8.5, 1.5), (14.2, 9.2, 13.5), m_trav)
    # Recessed glass reading bays + vertical bronze fins
    for sx in (-10.0, 10.0):
        s03.box((sx - 3.4, -8.55, 2.8), (sx + 3.4, -8.40, 12.0), m_glass)
        for k in range(11):
            fx = (sx - 3.4) + k * (6.8 / 10.0)
            s03.box((fx - 0.06, -8.95, 2.6), (fx + 0.06, -8.35, 12.2), m_bronze)
    s03.finalize()

    # 04: Soaring 21.5m Barrel-Vaulted Steel-and-Glass Central Reading Hall
    s04 = mk("04_BarrelVault_Glass_Hall")
    s04.box((-5.8, -8.8, 1.5), (5.8, 9.2, 13.5), m_glass)
    s04.box((-5.2, -7.8, 1.5), (5.2, 8.2, 13.0), m_warm)
    # Curved barrel-vault roof (r = 6.0m, centered at z = 13.5)
    segs = 14
    r_v = 6.0
    for k in range(segs):
        a0 = math.radians(10 + k * (160 / segs))
        a1 = math.radians(10 + (k + 1) * (160 / segs))
        am = 0.5 * (a0 + a1)
        chord = 2.0 * r_v * math.sin(0.5 * (a1 - a0)) + 0.06
        px = r_v * math.cos(am)
        pz = 13.5 + r_v * math.sin(am)
        s04.rot_box((px, 0.2, pz), (chord, 18.2, 0.18), "Y", -(am - math.pi / 2.0), m_glass)
    # Arched structural steel ribs along the vault
    for ry in (-8.6, -5.0, -1.4, 2.2, 5.8, 9.0):
        for k in range(segs):
            a0 = math.radians(10 + k * (160 / segs))
            a1 = math.radians(10 + (k + 1) * (160 / segs))
            am = 0.5 * (a0 + a1)
            chord = 2.0 * (r_v + 0.18) * math.sin(0.5 * (a1 - a0)) + 0.05
            px = (r_v + 0.18) * math.cos(am)
            pz = 13.5 + (r_v + 0.18) * math.sin(am)
            s04.rot_box((px, ry, pz), (chord, 0.28, 0.28), "Y", -(am - math.pi / 2.0), m_steel)
    s04.finalize()

    # 05: Triple-Height Glazed Entrance Mullions & Cantilevered Bronze Canopy
    s05 = mk("05_Entrance_Portal_And_Canopy")
    for xm in (-5.6, -3.7, -1.8, 0.0, 1.8, 3.7, 5.6):
        s05.box((xm - 0.08, -8.92, 1.5), (xm + 0.08, -8.72, 13.5), m_steel)
    for zm in (5.2, 9.2, 13.4):
        s05.box((-5.8, -8.92, zm - 0.10), (5.8, -8.72, zm + 0.10), m_steel)
    s05.box((-6.2, -11.4, 5.0), (6.2, -8.7, 5.38), m_bronze)
    s05.finalize()

    # 06-12: Interior mezzanines, rooftop mechanical, rear dock, downspouts
    s06 = mk("06_Interior_Mezzanines")
    for zf in (5.2, 9.2):
        s06.box((-13.8, -8.0, zf), (-6.0, 8.8, zf + 0.30), m_trav)
        s06.box((6.0, -8.0, zf), (13.8, 8.8, zf + 0.30), m_trav)
    s06.finalize()

    s07 = mk("07_Rooftop_Parapets")
    s07.box((-14.4, -8.7, 13.5), (-5.8, 9.4, 14.3), m_trav)
    s07.box((5.8, -8.7, 13.5), (14.4, 9.4, 14.3), m_trav)
    s07.finalize()

    s08 = mk("08_Side_Clerestories")
    for sx in (-14.25, 14.25):
        s08.box((sx - 0.06, -6.5, 4.0), (sx + 0.06, 7.0, 11.5), m_glass)
    s08.finalize()

    s09 = mk("09_Rooftop_Mechanical")
    s09.box((-12.0, 2.0, 14.3), (-7.5, 7.5, 15.8), m_steel)
    s09.box((7.5, 2.0, 14.3), (12.0, 7.5, 15.8), m_steel)
    s09.finalize()

    s10 = mk("10_Plaza_Stone_Benches")
    for sx in (-11.5, 11.5):
        s10.box((sx - 1.8, -11.8, 0.0), (sx + 1.8, -10.8, 0.55), m_trav)
    s10.finalize()

    s11 = mk("11_Rear_Delivery_Dock")
    s11.box((-4.0, 9.2, 1.5), (4.0, 9.4, 5.0), m_steel)
    s11.finalize()

    s12 = mk("12_Downspouts_And_FDC")
    s12.box((-14.3, 9.2, 0.0), (-14.1, 9.4, 13.5), m_steel)
    s12.finalize()

    print("[bldg_04c_civic_glassvault] Built ULTRA-REALISTIC Glass-Vault Civic Library (12 subsystems).")
    return col


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-blend", default=None)
    ap.add_argument("--export-glb", default=None)
    args = ap.parse_args(argv)
    build_civic_glassvault()
    if args.export_blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.export_blend))
    if args.export_glb:
        os.makedirs(os.path.dirname(os.path.abspath(args.export_glb)), exist_ok=True)
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export_glb), export_format="GLB", export_apply=True)


if __name__ == "__main__":
    main()
