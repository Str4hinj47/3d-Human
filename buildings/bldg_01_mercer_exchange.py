"""Building 01: 'The Mercer Exchange' (142 Mercer Ave) — Hyper-Realistic 5-Story Corner Mixed-Use Building.

Coordinate Standard:
  -Y = Primary Street Front (Mercer Ave — Bistro & Bakery Storefront)
  +X = Secondary Cross Street (Atelier Books & Residential Lobby '142' + Exterior Fire Escape)
  (+X, -Y) 45° Chamfered Corner = Hero Corner Retail Entrance + Tie-Rod Glass Canopy + Corner Balconies
  +Y = Rear Service Alley (Stormwater Scuppers/Leader Heads/Downspouts, Siamese FDC, Electric/Gas Meters,
       Mini-Split Condensers, Hollow-Metal Service Exit, Bollards & Refuse Bay)
  -X = Side Lot Elevation (Pilasters, Cast-Iron Star Tie-Rod Plates, Louvers & Punched Windows)
  +Z = Up, Site Curb/Sidewalk Base resting flush at Z = 0.000 m.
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


# ---------------------------------------------------------------------------
# Key Architectural Plan & Elevation Constants (Meters)
# ---------------------------------------------------------------------------
# 5-vertex CCW outer structural wall polygon:
#   V0 (SW) -> V1 (SE-front) -> V2 (SE-right) -> V3 (NE) -> V4 (NW)
V0 = Vector((-7.60, -6.40, 0.0))
V1 = Vector((5.00, -6.40, 0.0))
V2 = Vector((7.60, -3.80, 0.0))
V3 = Vector((7.60, 6.40, 0.0))
V4 = Vector((-7.60, 6.40, 0.0))
WALL_VERTS = [V0, V1, V2, V3, V4]

# Site apron bounds (resting cleanly at Z = 0.000m)
SITE_X0, SITE_X1 = -9.40, 10.40
SITE_Y0, SITE_Y1 = -9.20, 8.20
SIDEWALK_Z = 0.160

# Vertical Architectural Datums
Z_PLINTH_SPLASH = 0.720
Z_PLINTH_WALL_TOP = 4.520
Z_BELT_TOP = 5.020
FLOOR_HEIGHT = 3.400
Z_F2 = 5.020
Z_F3 = 8.420
Z_F4 = 11.820
Z_F5_BAND_BOT = 15.140
Z_F5_BAND_TOP = 15.360
Z_CORNICE_BOT = 18.620
Z_CORNICE_TOP = 19.320
Z_ROOF_DECK = 19.000
Z_PARAPET_TOP = 20.220
Z_COPING_TOP = 20.300

WALL_THICK = 0.360


def clear_scene() -> None:
    """Remove startup Cube/Light/Camera cleanly before constructing architecture."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)


def build_materials(tex_dir: Path) -> dict[str, bpy.types.Material]:
    lib = ArchMaterialLibrary(tex_dir)
    mats = {
        "brick": lib.textured_pbr(
            "Mat_Heritage_Brick",
            "brick_heritage_albedo.png",
            "brick_heritage_normal.png",
            "brick_heritage_roughness.png",
            normal_strength=1.15,
            roughness_val=0.82,
        ),
        "brick_dark": lib.textured_pbr(
            "Mat_Heritage_Brick_Spandrel",
            "brick_heritage_albedo.png",
            "brick_heritage_normal.png",
            "brick_heritage_roughness.png",
            normal_strength=1.2,
            roughness_val=0.85,
            tint=(0.82, 0.80, 0.78, 1.0),
        ),
        "limestone": lib.textured_pbr(
            "Mat_Indiana_Limestone",
            "limestone_ashlar_albedo.png",
            "limestone_ashlar_normal.png",
            "limestone_ashlar_roughness.png",
            normal_strength=0.95,
            roughness_val=0.64,
        ),
        "limestone_trim": lib.textured_pbr(
            "Mat_Limestone_Carved_Trim",
            "limestone_ashlar_albedo.png",
            "limestone_ashlar_normal.png",
            "limestone_ashlar_roughness.png",
            normal_strength=0.65,
            roughness_val=0.58,
            tint=(1.04, 1.03, 1.00, 1.0),
        ),
        "granite": lib.textured_pbr(
            "Mat_Flamed_Granite",
            "granite_plinth_albedo.png",
            "granite_plinth_normal.png",
            "granite_plinth_roughness.png",
            normal_strength=0.85,
            roughness_val=0.42,
        ),
        "concrete": lib.textured_pbr(
            "Mat_Sidewalk_Concrete",
            "concrete_sidewalk_albedo.png",
            "concrete_sidewalk_normal.png",
            "concrete_sidewalk_roughness.png",
            normal_strength=0.85,
            roughness_val=0.82,
        ),
        "roof_sbs": lib.textured_pbr(
            "Mat_Roof_SBS_Membrane",
            "roof_sbs_albedo.png",
            "roof_sbs_normal.png",
            "roof_sbs_roughness.png",
            normal_strength=0.95,
            roughness_val=0.86,
        ),
        "awning_bistro": lib.textured_pbr(
            "Mat_Awning_Bistro_Canvas",
            "awning_bistro_albedo.png",
            "awning_canvas_normal.png",
            "awning_canvas_roughness.png",
            normal_strength=0.75,
            roughness_val=0.88,
        ),
        "awning_books": lib.textured_pbr(
            "Mat_Awning_Books_Canvas",
            "awning_books_albedo.png",
            "awning_canvas_normal.png",
            "awning_canvas_roughness.png",
            normal_strength=0.75,
            roughness_val=0.88,
        ),
        "solar_pv": lib.textured_pbr(
            "Mat_Solar_PV_Cells",
            "solar_pv_albedo.png",
            roughness_val=0.14,
            metallic=0.15,
        ),
        "sign_bistro": lib.textured_pbr(
            "Mat_Sign_Mercer_Bistro",
            "sign_mercer_bistro.png",
            roughness_val=0.30,
            emission_strength=0.45,
        ),
        "sign_books": lib.textured_pbr(
            "Mat_Sign_Atelier_Books",
            "sign_atelier_books.png",
            roughness_val=0.30,
            emission_strength=0.45,
        ),
        "sign_fdc": lib.textured_pbr(
            "Mat_Sign_FDC",
            "sign_fdc_plate.png",
            roughness_val=0.38,
        ),
        "sign_142": lib.textured_pbr(
            "Mat_Sign_Address_142",
            "sign_address_142.png",
            roughness_val=0.30,
            metallic=0.35,
        ),
        # Metals, Glass, Wood, Landscape & MEP Coatings
        "bronze_anodized": lib.solid_pbr("Mat_Dark_Bronze_Aluminum", (0.075, 0.068, 0.062), roughness=0.32, metallic=0.82),
        "window_sash_charcoal": lib.solid_pbr("Mat_Window_Sash_Frame", (0.11, 0.115, 0.12), roughness=0.36, metallic=0.68),
        "window_sash_cream": lib.solid_pbr("Mat_Window_Sash_Inner", (0.76, 0.73, 0.66), roughness=0.42, metallic=0.05),
        "wrought_iron": lib.solid_pbr("Mat_Wrought_Iron_Black", (0.045, 0.048, 0.052), roughness=0.44, metallic=0.85, bump_noise_scale=65.0, bump_strength=0.04),
        "galv_steel": lib.solid_pbr("Mat_Galvanized_Steel", (0.52, 0.54, 0.56), roughness=0.38, metallic=0.88, bump_noise_scale=35.0, bump_strength=0.05),
        "coping_zinc": lib.solid_pbr("Mat_Preweathered_Zinc_Coping", (0.24, 0.26, 0.28), roughness=0.36, metallic=0.84),
        "standing_seam_dark": lib.solid_pbr("Mat_Standing_Seam_Cladding", (0.14, 0.16, 0.18), roughness=0.38, metallic=0.80),
        "stainless": lib.solid_pbr("Mat_Brushed_Stainless", (0.72, 0.74, 0.76), roughness=0.22, metallic=0.95),
        "brass": lib.solid_pbr("Mat_Polished_Brass", (0.78, 0.58, 0.22), roughness=0.24, metallic=0.94),
        "copper": lib.solid_pbr("Mat_Copper_Lightning", (0.76, 0.40, 0.24), roughness=0.28, metallic=0.92),
        "hvac_cabinet": lib.solid_pbr("Mat_HVAC_Cabinet_TanGray", (0.44, 0.45, 0.43), roughness=0.48, metallic=0.45, bump_noise_scale=40.0, bump_strength=0.03),
        "safety_yellow": lib.solid_pbr("Mat_OSHA_Safety_Yellow", (0.82, 0.60, 0.06), roughness=0.42, metallic=0.15),
        "fire_red": lib.solid_pbr("Mat_Fire_Safety_Red", (0.68, 0.08, 0.07), roughness=0.35, metallic=0.25),
        "cast_iron_tactile": lib.solid_pbr("Mat_Cast_Iron_RustDark", (0.18, 0.12, 0.10), roughness=0.68, metallic=0.72),
        "glass_clear": lib.make_arch_glass("Mat_Arch_Clear_Glass", tint=(0.68, 0.82, 0.88), roughness=0.02, alpha=0.14),
        "glass_canopy": lib.make_arch_glass("Mat_Laminated_Canopy_Glass", tint=(0.54, 0.76, 0.72), roughness=0.045, alpha=0.34),
        "glass_frosted": lib.make_arch_glass("Mat_Frosted_Transom_Glass", tint=(0.85, 0.88, 0.87), roughness=0.34, alpha=0.68),
        "blind_slat": lib.solid_pbr("Mat_Interior_Blind_Warm", (0.80, 0.76, 0.67), roughness=0.62, metallic=0.0),
        "oak_wood": lib.solid_pbr("Mat_Warm_Oak_Timber", (0.34, 0.20, 0.10), roughness=0.48, metallic=0.0, bump_noise_scale=28.0, bump_strength=0.05),
        "interior_wall": lib.solid_pbr("Mat_Interior_Plaster_Warm", (0.84, 0.78, 0.68), roughness=0.78, metallic=0.0, emission_color=(1.0, 0.86, 0.66), emission_strength=0.22),
        "interior_ceiling_glow": lib.solid_pbr("Mat_Interior_Ceiling_Soffit", (0.96, 0.88, 0.74), roughness=0.65, metallic=0.0, emission_color=(1.0, 0.85, 0.62), emission_strength=0.85),
        "interior_floor": lib.solid_pbr("Mat_Interior_Hardwood_Slab", (0.36, 0.23, 0.14), roughness=0.42, metallic=0.0),
        "warm_light": lib.solid_pbr("Mat_Warm_Luminaire_2900K", (1.0, 0.88, 0.66), roughness=0.18, emission_color=(1.0, 0.83, 0.54), emission_strength=6.5),
        "terracotta_pot": lib.solid_pbr("Mat_Terracotta_Planter", (0.58, 0.26, 0.16), roughness=0.78, bump_noise_scale=50.0, bump_strength=0.06),
        "foliage": lib.solid_pbr("Mat_Urban_Foliage_Green", (0.13, 0.28, 0.11), roughness=0.74, bump_noise_scale=48.0, bump_strength=0.09),
        "foliage_sun": lib.solid_pbr("Mat_Urban_Foliage_CanopyTop", (0.18, 0.35, 0.13), roughness=0.70, bump_noise_scale=52.0, bump_strength=0.09),
        "tree_bark": lib.solid_pbr("Mat_Tree_Bark", (0.22, 0.17, 0.13), roughness=0.88, bump_noise_scale=35.0, bump_strength=0.12),
        "walkway_pad": lib.solid_pbr("Mat_Roof_Walkway_Rubber", (0.16, 0.17, 0.18), roughness=0.88, bump_noise_scale=80.0, bump_strength=0.07),
        "hdpe_green": lib.solid_pbr("Mat_Dumpster_Green", (0.09, 0.24, 0.14), roughness=0.52, metallic=0.0),
        "hdpe_blue": lib.solid_pbr("Mat_Recycling_Blue", (0.10, 0.24, 0.46), roughness=0.52, metallic=0.0),
        "asphalt_gutter": lib.solid_pbr("Mat_Street_Asphalt_Collar", (0.14, 0.145, 0.15), roughness=0.88, bump_noise_scale=70.0, bump_strength=0.08),
    }
    return mats


# ---------------------------------------------------------------------------
# Coordinate Frame Helper Along Any Facade Segment (V_a -> V_b)
# ---------------------------------------------------------------------------
def wall_frame(va: Vector, vb: Vector) -> tuple[Vector, Vector, Vector, float]:
    """Return (origin, u_dir_along_wall, out_normal, wall_length) for CCW wall va -> vb."""
    vec = Vector((vb.x - va.x, vb.y - va.y, 0.0))
    length = vec.length
    u_dir = vec.normalized()
    out_n = u_dir.cross(Vector((0.0, 0.0, 1.0))).normalized()
    rot_yaw = math.atan2(u_dir.y, u_dir.x)
    return Vector((va.x, va.y, 0.0)), u_dir, out_n, length


def local_to_world(origin: Vector, u_dir: Vector, out_n: Vector, u: float, w_out: float, z: float) -> Vector:
    """Convert wall-local coordinates (u along wall, w_out outward from outer face, z height) to world XYZ."""
    return Vector((
        origin.x + u_dir.x * u + out_n.x * w_out,
        origin.y + u_dir.y * u + out_n.y * w_out,
        z,
    ))


def add_wall_box(
    sm: SubsystemMesh,
    origin: Vector,
    u_dir: Vector,
    out_n: Vector,
    u0: float,
    u1: float,
    w0: float,
    w1: float,
    z0: float,
    z1: float,
    mat: bpy.types.Material,
    bevel: float = 0.0,
    uv_scale: float = 1.6,
    fit_uv_front: bool = False,
) -> None:
    """Add an oriented box in wall-local coordinates (u along wall, w outward, z vertical)."""
    uc = 0.5 * (u0 + u1)
    wc = 0.5 * (w0 + w1)
    zc = 0.5 * (z0 + z1)
    su = abs(u1 - u0)
    sw = abs(w1 - w0)
    sz = abs(z1 - z0)
    center = local_to_world(origin, u_dir, out_n, uc, wc, zc)
    # Local X = u_dir, Local Y = -out_n (so local -Y faces +out_n!), Local Z = +Z
    in_n = -out_n
    rot_m = Matrix((
        (u_dir.x, in_n.x, 0.0),
        (u_dir.y, in_n.y, 0.0),
        (0.0, 0.0, 1.0),
    ))
    sm.add_oriented_box(
        center=center,
        size=(su, sw, sz),
        mat=mat,
        rot_matrix=rot_m,
        bevel=bevel,
        uv_scale=uv_scale,
        fit_uv_front=fit_uv_front,
    )


# ---------------------------------------------------------------------------
# 1. Site, Granite Curbs, ADA Ramp & Streetscape Furniture (Z = 0.000 m base)
# ---------------------------------------------------------------------------
def build_01_site_streetscape(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("01_Site_Streetscape_Plinth")

    # Street asphalt collar bed from Z = 0.000 to Z = 0.035 under outer curb perimeter
    sm.add_box((SITE_X0 - 0.55, SITE_Y0 - 0.55, 0.000), (SITE_X1 + 0.55, SITE_Y1 + 0.35, 0.035), mats["asphalt_gutter"], uv_scale=2.5)

    # Main concrete sidewalk & rear alley slab (Z = 0.000 to SIDEWALK_Z = 0.160)
    # Split around the corner ADA curb ramp so the ramp is sloped cleanly
    sm.add_box((SITE_X0, SITE_Y0 + 0.18, 0.000), (SITE_X1 - 1.85, SITE_Y1, SIDEWALK_Z), mats["concrete"], bevel=0.008, uv_scale=3.0)
    sm.add_box((SITE_X1 - 1.85, -7.35, 0.000), (SITE_X1 - 0.18, SITE_Y1, SIDEWALK_Z), mats["concrete"], bevel=0.008, uv_scale=3.0)

    # Corner apron wedge & sloped ADA curb ramp at (+X, -Y) intersection
    sm.add_box((SITE_X1 - 1.85, SITE_Y0 + 0.18, 0.000), (SITE_X1 - 0.18, -7.35, 0.065), mats["concrete"], uv_scale=3.0)
    # Cast-iron tactile warning blister plate + raised truncated domes
    plate_c = Vector((SITE_X1 - 0.95, SITE_Y0 + 0.72, 0.072))
    sm.add_oriented_box(plate_c, (1.10, 0.58, 0.016), mats["cast_iron_tactile"], yaw=math.radians(45.0), bevel=0.003)
    for ix in range(-4, 5):
        for iy in range(-2, 3):
            off = Matrix.Rotation(math.radians(45.0), 3, "Z") @ Vector((ix * 0.11, iy * 0.11, 0.0))
            p_dome = plate_c + off
            sm.add_cylinder((p_dome.x, p_dome.y, 0.080), (p_dome.x, p_dome.y, 0.090), 0.018, mats["cast_iron_tactile"], segments=8)

    # Segmented Granite Street Curbs along -Y (Main Ave) and +X (Cross St)
    curb_w = 0.18
    curb_len = 1.22
    x_cur = SITE_X0
    while x_cur < SITE_X1 - 1.88:
        x_next = min(x_cur + curb_len - 0.012, SITE_X1 - 1.88)
        sm.add_box((x_cur, SITE_Y0, 0.000), (x_next, SITE_Y0 + curb_w, SIDEWALK_Z + 0.012), mats["granite"], bevel=0.018, uv_scale=1.2)
        x_cur += curb_len

    y_cur = -7.32
    while y_cur < SITE_Y1:
        y_next = min(y_cur + curb_len - 0.012, SITE_Y1)
        sm.add_box((SITE_X1 - curb_w, y_cur, 0.000), (SITE_X1, y_next, SIDEWALK_Z + 0.012), mats["granite"], bevel=0.018, uv_scale=1.2)
        y_cur += curb_len

    # Cast-iron manhole / utility vault cover on sidewalk
    mh = Vector((-3.95, -8.20, SIDEWALK_Z))
    sm.add_cylinder((mh.x, mh.y, mh.z - 0.01), (mh.x, mh.y, mh.z + 0.012), 0.42, mats["wrought_iron"], segments=20)
    sm.add_cylinder((mh.x, mh.y, mh.z + 0.012), (mh.x, mh.y, mh.z + 0.018), 0.36, mats["cast_iron_tactile"], segments=20)

    # Street Tree Pit + Slotted Cast-Iron Tree Grate + Wrought-Iron Guard + Deciduous Urban Tree (-Y west sidewalk, framing facade without blocking signage!)
    tx, ty = -6.25, -8.08
    sm.add_box((tx - 0.68, ty - 0.68, SIDEWALK_Z - 0.01), (tx + 0.68, ty + 0.68, SIDEWALK_Z + 0.022), mats["wrought_iron"], bevel=0.006)
    # Wrought-iron tree guard hoops & uprights
    for ang_deg in range(0, 360, 45):
        ang = math.radians(ang_deg)
        gx, gy = tx + 0.44 * math.cos(ang), ty + 0.44 * math.sin(ang)
        sm.add_cylinder((gx, gy, SIDEWALK_Z + 0.02), (gx, gy, SIDEWALK_Z + 0.92), 0.014, mats["wrought_iron"], segments=8)
    for rz in (0.35, 0.88):
        pts_ring = [
            Vector((tx + 0.44 * math.cos(math.radians(a)), ty + 0.44 * math.sin(math.radians(a)), SIDEWALK_Z + rz))
            for a in range(0, 361, 30)
        ]
        sm.add_pipe_run(pts_ring, 0.013, mats["wrought_iron"], segments=8, elbow_collar=False)

    # Tree trunk + forked limbs + layered organic 13-cluster deciduous crown
    sm.add_cylinder((tx, ty, SIDEWALK_Z), (tx + 0.04, ty - 0.02, SIDEWALK_Z + 2.25), 0.125, mats["tree_bark"], segments=12)
    branches = [
        ((tx + 0.02, ty, SIDEWALK_Z + 2.05), (tx - 0.62, ty - 0.32, SIDEWALK_Z + 2.95), 0.56, False),
        ((tx + 0.02, ty, SIDEWALK_Z + 2.10), (tx + 0.58, ty + 0.28, SIDEWALK_Z + 3.05), 0.54, False),
        ((tx + 0.03, ty, SIDEWALK_Z + 2.18), (tx + 0.14, ty - 0.54, SIDEWALK_Z + 3.22), 0.52, False),
        ((tx + 0.03, ty, SIDEWALK_Z + 2.20), (tx - 0.18, ty + 0.48, SIDEWALK_Z + 3.28), 0.55, False),
        ((tx + 0.04, ty - 0.02, SIDEWALK_Z + 2.22), (tx - 0.34, ty + 0.10, SIDEWALK_Z + 3.68), 0.62, True),
        ((tx + 0.04, ty - 0.02, SIDEWALK_Z + 2.22), (tx + 0.32, ty - 0.12, SIDEWALK_Z + 3.74), 0.60, True),
        ((tx + 0.04, ty - 0.02, SIDEWALK_Z + 2.25), (tx, ty, SIDEWALK_Z + 4.02), 0.58, True),
    ]
    for b0, b1, r_fol, is_upper in branches:
        sm.add_cylinder(b0, b1, 0.048, mats["tree_bark"], segments=8)
        fol_mat = mats["foliage_sun"] if is_upper else mats["foliage"]
        # Layered organic multi-faceted leaf clusters
        for dx, dy, dz, sc in [(0.0, 0.0, 0.0, 1.0), (0.28 * r_fol, -0.22 * r_fol, 0.18 * r_fol, 0.78), (-0.25 * r_fol, 0.24 * r_fol, -0.12 * r_fol, 0.74)]:
            cc = Vector(b1) + Vector((dx, dy, dz))
            sm.add_oriented_box(cc, (r_fol * 1.45 * sc, r_fol * 1.35 * sc, r_fol * 1.05 * sc), fol_mat, yaw=dx * 2.5, bevel=r_fol * 0.45 * sc)

    # Fluted Cast-Iron Urban Streetlamp at Front-Right Avenue Corner
    lx, ly = 4.55, -8.35
    sm.add_cylinder((lx, ly, SIDEWALK_Z), (lx, ly, SIDEWALK_Z + 0.42), 0.19, mats["wrought_iron"], segments=14)
    sm.add_cylinder((lx, ly, SIDEWALK_Z + 0.42), (lx, ly, SIDEWALK_Z + 0.85), 0.13, mats["wrought_iron"], segments=14)
    sm.add_cylinder((lx, ly, SIDEWALK_Z + 0.85), (lx, ly, SIDEWALK_Z + 4.05), 0.068, mats["wrought_iron"], segments=12)
    # Curved luminaire bracket arm + glowing warm lantern globe
    sm.add_pipe_run(
        [
            (lx, ly, SIDEWALK_Z + 3.90),
            (lx, ly - 0.25, SIDEWALK_Z + 4.25),
            (lx, ly - 0.58, SIDEWALK_Z + 4.18),
        ],
        0.032,
        mats["wrought_iron"],
        segments=10,
    )
    sm.add_cylinder((lx, ly - 0.58, SIDEWALK_Z + 3.86), (lx, ly - 0.58, SIDEWALK_Z + 4.14), 0.16, mats["warm_light"], segments=14)
    sm.add_cylinder((lx, ly - 0.58, SIDEWALK_Z + 4.14), (lx, ly - 0.58, SIDEWALK_Z + 4.24), 0.21, mats["wrought_iron"], segments=14)

    # Cast-Iron Traffic Bollards protecting the Chamfered Hero Corner
    for bx, by in [(6.85, -7.85), (8.25, -6.95), (9.05, -5.65)]:
        sm.add_cylinder((bx, by, SIDEWALK_Z), (bx, by, SIDEWALK_Z + 0.14), 0.13, mats["wrought_iron"], segments=12)
        sm.add_cylinder((bx, by, SIDEWALK_Z + 0.14), (bx, by, SIDEWALK_Z + 0.90), 0.095, mats["wrought_iron"], segments=12)
        sm.add_cylinder((bx, by, SIDEWALK_Z + 0.82), (bx, by, SIDEWALK_Z + 0.86), 0.108, mats["brass"], segments=12)

    # Municipal Slatted Steel Waste Bin (+X sidewalk)
    wx, wy = 9.35, -1.60
    sm.add_cylinder((wx, wy, SIDEWALK_Z), (wx, wy, SIDEWALK_Z + 0.88), 0.28, mats["wrought_iron"], segments=14)
    sm.add_cylinder((wx, wy, SIDEWALK_Z + 0.92), (wx, wy, SIDEWALK_Z + 1.02), 0.31, mats["wrought_iron"], segments=14)

    # Two Bistro Outdoor Café Tables & Chairs under the Mercer Bistro Awning (-Y sidewalk)
    for cx in (-4.85, 2.05):
        cy = -7.25
        sm.add_cylinder((cx, cy, SIDEWALK_Z), (cx, cy, SIDEWALK_Z + 0.03), 0.24, mats["wrought_iron"], segments=12)
        sm.add_cylinder((cx, cy, SIDEWALK_Z + 0.03), (cx, cy, SIDEWALK_Z + 0.72), 0.028, mats["wrought_iron"], segments=10)
        sm.add_cylinder((cx, cy, SIDEWALK_Z + 0.72), (cx, cy, SIDEWALK_Z + 0.755), 0.38, mats["limestone_trim"], segments=16)
        sm.add_cylinder((cx, cy, SIDEWALK_Z + 0.715), (cx, cy, SIDEWALK_Z + 0.758), 0.39, mats["brass"], segments=16, cap_ends=False)
        for sx_off in (-0.54, 0.54):
            chx = cx + sx_off
            sm.add_box((chx - 0.20, cy - 0.20, SIDEWALK_Z + 0.43), (chx + 0.20, cy + 0.20, SIDEWALK_Z + 0.46), mats["oak_wood"], bevel=0.008)
            for lx_o in (-0.17, 0.17):
                for ly_o in (-0.17, 0.17):
                    sm.add_cylinder((chx + lx_o, cy + ly_o, SIDEWALK_Z), (chx + lx_o, cy + ly_o, SIDEWALK_Z + 0.44), 0.014, mats["wrought_iron"], segments=8)
            back_x = chx - 0.18 if sx_off < 0 else chx + 0.18
            sm.add_box((back_x - 0.018, cy - 0.19, SIDEWALK_Z + 0.45), (back_x + 0.018, cy + 0.19, SIDEWALK_Z + 0.84), mats["wrought_iron"], bevel=0.005)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 2. Ground-Floor Rusticated Limestone Plinth, Granite Splash & Belt Course
# ---------------------------------------------------------------------------
def build_02_ground_plinth(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("02_Ground_Limestone_Plinth")

    # Define ground-floor structural openings along each of the 5 perimeter walls
    # Front (-Y): length 12.60m -> 3 wide storefront bays
    f_orig, f_u, f_n, f_len = wall_frame(V0, V1)
    front_ops = [
        (0.82, 4.02, Z_PLINTH_SPLASH, 4.30),
        (4.74, 7.86, SIDEWALK_Z, 4.30),       # Central bay includes café side door
        (8.58, 11.78, Z_PLINTH_SPLASH, 4.30),
    ]
    sm.add_thick_wall_with_openings(V0, V1, SIDEWALK_Z, Z_PLINTH_WALL_TOP, WALL_THICK, front_ops, mats["limestone"], mats["interior_wall"], mats["limestone_trim"], uv_scale=2.4)

    # Chamfer (+X, -Y): length 3.677m -> Hero Corner Vestibule Portal
    c_orig, c_u, c_n, c_len = wall_frame(V1, V2)
    chamfer_ops = [(0.58, c_len - 0.58, SIDEWALK_Z, 4.30)]
    sm.add_thick_wall_with_openings(V1, V2, SIDEWALK_Z, Z_PLINTH_WALL_TOP, WALL_THICK, chamfer_ops, mats["limestone"], mats["interior_wall"], mats["limestone_trim"], uv_scale=2.4)

    # Right (+X): length 10.20m -> 2 Atelier Bookshop storefront bays + 1 Residential Lobby Portal
    r_orig, r_u, r_n, r_len = wall_frame(V2, V3)
    right_ops = [
        (0.68, 3.46, Z_PLINTH_SPLASH, 4.26),
        (4.08, 6.86, Z_PLINTH_SPLASH, 4.26),
        (7.50, 9.48, SIDEWALK_Z, 4.18),       # Residential Lobby '142'
    ]
    sm.add_thick_wall_with_openings(V2, V3, SIDEWALK_Z, Z_PLINTH_WALL_TOP, WALL_THICK, right_ops, mats["limestone"], mats["interior_wall"], mats["limestone_trim"], uv_scale=2.4)

    # Back (+Y): length 15.20m -> Service brick/stone rear plinth with Rear Exit Door & Kitchen Windows
    b_orig, b_u, b_n, b_len = wall_frame(V3, V4)
    back_ops = [
        (3.85, 5.05, SIDEWALK_Z + 0.16, 2.58),  # Rear Hollow-Metal Service Exit Door
        (5.85, 7.15, 1.55, 3.15),               # Service corridor window
        (11.80, 13.40, 1.85, 3.15),             # Bistro back-of-house high window
    ]
    sm.add_thick_wall_with_openings(V3, V4, SIDEWALK_Z, Z_PLINTH_WALL_TOP, WALL_THICK, back_ops, mats["brick"], mats["interior_wall"], mats["limestone_trim"], uv_scale=1.6)

    # Left (-X): length 12.80m -> Brick & granite plinth with mechanical louver cutouts
    l_orig, l_u, l_n, l_len = wall_frame(V4, V0)
    left_ops = [
        (2.40, 4.10, 2.30, 3.45),   # Bistro HVAC intake louver opening
        (8.20, 9.70, 2.30, 3.45),   # Make-up air louver opening
    ]
    sm.add_thick_wall_with_openings(V4, V0, SIDEWALK_Z, Z_PLINTH_WALL_TOP, WALL_THICK, left_ops, mats["brick"], mats["interior_wall"], mats["limestone_trim"], uv_scale=1.6)

    # Solidify corner miter pockets & add Flamed Granite Water-Table Splash Course around all 5 walls
    for idx in range(5):
        va, vb = WALL_VERTS[idx], WALL_VERTS[(idx + 1) % 5]
        orig, u_d, out_n, wlen = wall_frame(va, vb)
        # Inner corner seal post
        sm.add_box(
            (va.x - 0.36, va.y - 0.36, SIDEWALK_Z),
            (va.x + 0.02 if va.x < 0 else va.x, va.y + 0.02 if va.y < 0 else va.y, Z_PLINTH_WALL_TOP),
            mats["limestone"],
        )

    # Rusticated Limestone Pier Pilasters (with real horizontal rustication blocks!) on Front, Chamfer & Right
    def add_rusticated_pier(orig: Vector, u_d: Vector, out_n: Vector, u0: float, u1: float) -> None:
        # Flamed dark granite splash base
        add_wall_box(sm, orig, u_d, out_n, u0 - 0.03, u1 + 0.03, -0.04, 0.11, SIDEWALK_Z, Z_PLINTH_SPLASH, mats["granite"], bevel=0.012, uv_scale=1.2)
        # Molded limestone torus/plinth transition
        add_wall_box(sm, orig, u_d, out_n, u0 - 0.02, u1 + 0.02, -0.02, 0.095, Z_PLINTH_SPLASH, Z_PLINTH_SPLASH + 0.12, mats["limestone_trim"], bevel=0.015)
        # 8 courses of rusticated ashlar blocks separated by 25mm recessed channels
        z_cur = Z_PLINTH_SPLASH + 0.135
        course_h = 0.425
        while z_cur + course_h <= 4.30:
            add_wall_box(sm, orig, u_d, out_n, u0, u1, -0.02, 0.075, z_cur, z_cur + course_h - 0.028, mats["limestone"], bevel=0.014, uv_scale=2.4)
            z_cur += course_h
        # Pilaster capital necking & abacus under belt course
        add_wall_box(sm, orig, u_d, out_n, u0 - 0.04, u1 + 0.04, -0.02, 0.12, 4.30, Z_PLINTH_WALL_TOP, mats["limestone_trim"], bevel=0.015)

    for u0, u1 in [(0.02, 0.80), (4.04, 4.72), (7.88, 8.56), (11.80, 12.58)]:
        add_rusticated_pier(f_orig, f_u, f_n, u0, u1)
    for u0, u1 in [(0.02, 0.56), (c_len - 0.56, c_len - 0.02)]:
        add_rusticated_pier(c_orig, c_u, c_n, u0, u1)
    for u0, u1 in [(0.02, 0.66), (3.48, 4.06), (6.88, 7.48), (9.50, 10.18)]:
        add_rusticated_pier(r_orig, r_u, r_n, u0, u1)

    # Flamed Granite Storefront Bulkheads beneath display windows + Rear/Left granite splash band
    for u0, u1 in [(0.80, 4.04), (8.56, 11.80)]:
        add_wall_box(sm, f_orig, f_u, f_n, u0, u1, -0.26, 0.05, SIDEWALK_Z, Z_PLINTH_SPLASH, mats["granite"], bevel=0.012, uv_scale=1.2)
        # Limestone storefront sill cap above granite bulkhead
        add_wall_box(sm, f_orig, f_u, f_n, u0, u1, -0.24, 0.08, Z_PLINTH_SPLASH - 0.05, Z_PLINTH_SPLASH + 0.03, mats["limestone_trim"], bevel=0.010)

    for u0, u1 in [(0.66, 3.48), (4.06, 6.88)]:
        add_wall_box(sm, r_orig, r_u, r_n, u0, u1, -0.26, 0.05, SIDEWALK_Z, Z_PLINTH_SPLASH, mats["granite"], bevel=0.012, uv_scale=1.2)
        add_wall_box(sm, r_orig, r_u, r_n, u0, u1, -0.24, 0.08, Z_PLINTH_SPLASH - 0.05, Z_PLINTH_SPLASH + 0.03, mats["limestone_trim"], bevel=0.010)

    add_wall_box(sm, b_orig, b_u, b_n, 0.0, 3.85, -0.02, 0.04, SIDEWALK_Z, Z_PLINTH_SPLASH, mats["granite"], bevel=0.01)
    add_wall_box(sm, b_orig, b_u, b_n, 5.05, b_len, -0.02, 0.04, SIDEWALK_Z, Z_PLINTH_SPLASH, mats["granite"], bevel=0.01)
    add_wall_box(sm, l_orig, l_u, l_n, 0.0, l_len, -0.02, 0.04, SIDEWALK_Z, Z_PLINTH_SPLASH, mats["granite"], bevel=0.01)

    # Projecting Entablature / Belt Course (Z = 4.52m to 5.02m) with Exact Mitered Profile & Dentils
    belt_profile = [
        (-0.36, 4.52),
        (0.11, 4.52),
        (0.11, 4.64),
        (0.08, 4.64),
        (0.08, 4.84),
        (0.27, 4.88),
        (0.29, 4.97),
        (0.02, 5.02),  # Sloped top weathering wash!
        (-0.36, 5.02),
    ]
    sm.add_mitered_profile(belt_profile, [V0, V1, V2, V3], mats["limestone_trim"], closed=False, uv_scale=2.0)
    for idx in (0, 1, 2):
        va, vb = WALL_VERTS[idx], WALL_VERTS[(idx + 1) % 5]
        orig, u_d, out_n, wlen = wall_frame(va, vb)
        # 3D Carved Dentil Blocks along frieze soffit
        d_u = 0.14
        while d_u < wlen - 0.14:
            add_wall_box(sm, orig, u_d, out_n, d_u, d_u + 0.09, 0.07, 0.18, 4.78, 4.87, mats["limestone_trim"], bevel=0.006)
            d_u += 0.18

    # Exact mitered limestone belt band on Rear & Left elevations
    rear_belt_prof = [
        (-0.36, 4.52),
        (0.07, 4.52),
        (0.07, 4.99),
        (0.01, 5.02),
        (-0.36, 5.02),
    ]
    sm.add_mitered_profile(rear_belt_prof, [V3, V4, V0], mats["limestone_trim"], closed=False, uv_scale=2.0)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 3. Storefronts, Chamfered Tie-Rod Canopy, Striped Awnings, Signage & Lobby
# ---------------------------------------------------------------------------
def build_03_storefronts_and_entries(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("03_Storefront_And_Entries")

    f_orig, f_u, f_n, f_len = wall_frame(V0, V1)
    c_orig, c_u, c_n, c_len = wall_frame(V1, V2)
    r_orig, r_u, r_n, r_len = wall_frame(V2, V3)

    def build_storefront_window_bay(
        orig: Vector,
        u_d: Vector,
        out_n: Vector,
        u0: float,
        u1: float,
        z_bot: float,
        z_top: float,
        awning_mat: bpy.types.Material | None,
        has_door: bool = False,
    ) -> None:
        w_recess = -0.16
        frame_d = 0.08
        # Outer dark-bronze storefront perimeter frame
        add_wall_box(sm, orig, u_d, out_n, u0, u0 + 0.065, w_recess - frame_d, w_recess + 0.02, z_bot, z_top, mats["bronze_anodized"], bevel=0.005)
        add_wall_box(sm, orig, u_d, out_n, u1 - 0.065, u1, w_recess - frame_d, w_recess + 0.02, z_bot, z_top, mats["bronze_anodized"], bevel=0.005)
        add_wall_box(sm, orig, u_d, out_n, u0, u1, w_recess - frame_d, w_recess + 0.02, z_top - 0.065, z_top, mats["bronze_anodized"], bevel=0.005)
        add_wall_box(sm, orig, u_d, out_n, u0, u1, w_recess - frame_d, w_recess + 0.02, z_bot, z_bot + 0.055, mats["bronze_anodized"], bevel=0.005)

        # Horizontal Transom Bar at Z = 3.32m
        z_trans = 3.32
        add_wall_box(sm, orig, u_d, out_n, u0, u1, w_recess - frame_d, w_recess + 0.04, z_trans - 0.045, z_trans + 0.045, mats["bronze_anodized"], bevel=0.006)

        # Upper divided clerestory transom lites (frosted + clear)
        n_trans = 3
        du_t = (u1 - u0) / n_trans
        for k in range(1, n_trans):
            um = u0 + k * du_t
            add_wall_box(sm, orig, u_d, out_n, um - 0.022, um + 0.022, w_recess - 0.06, w_recess + 0.01, z_trans, z_top - 0.06, mats["bronze_anodized"])
        add_wall_box(sm, orig, u_d, out_n, u0 + 0.05, u1 - 0.05, w_recess - 0.035, w_recess - 0.020, z_trans + 0.04, z_top - 0.06, mats["glass_frosted"])

        if has_door:
            # Central commercial single-leaf café door + flanking sidelights
            u_mid = 0.5 * (u0 + u1)
            dw = 0.52
            # Granite threshold saddle
            add_wall_box(sm, orig, u_d, out_n, u0, u1, -0.36, 0.04, SIDEWALK_Z, SIDEWALK_Z + 0.035, mats["granite"], bevel=0.006)
            for um in (u_mid - dw, u_mid + dw):
                add_wall_box(sm, orig, u_d, out_n, um - 0.03, um + 0.03, w_recess - 0.08, w_recess + 0.02, z_bot, z_trans, mats["bronze_anodized"], bevel=0.005)
            # Door stiles, bottom brass kickplate, glass lite & stainless tubular pull bar
            add_wall_box(sm, orig, u_d, out_n, u_mid - dw + 0.03, u_mid + dw - 0.03, w_recess - 0.05, w_recess - 0.01, z_bot + 0.03, z_bot + 0.28, mats["brass"], bevel=0.004)
            add_wall_box(sm, orig, u_d, out_n, u_mid - dw + 0.03, u_mid - dw + 0.12, w_recess - 0.05, w_recess - 0.01, z_bot + 0.28, z_trans - 0.04, mats["bronze_anodized"])
            add_wall_box(sm, orig, u_d, out_n, u_mid + dw - 0.12, u_mid + dw - 0.03, w_recess - 0.05, w_recess - 0.01, z_bot + 0.28, z_trans - 0.04, mats["bronze_anodized"])
            add_wall_box(sm, orig, u_d, out_n, u_mid - dw + 0.03, u_mid + dw - 0.03, w_recess - 0.05, w_recess - 0.01, z_trans - 0.14, z_trans - 0.04, mats["bronze_anodized"])
            add_wall_box(sm, orig, u_d, out_n, u_mid - dw + 0.11, u_mid + dw - 0.11, w_recess - 0.035, w_recess - 0.022, z_bot + 0.28, z_trans - 0.14, mats["glass_clear"])
            # Stainless vertical pull handle
            p_h0 = local_to_world(orig, u_d, out_n, u_mid + dw - 0.16, w_recess + 0.04, 1.05)
            p_h1 = local_to_world(orig, u_d, out_n, u_mid + dw - 0.16, w_recess + 0.04, 1.55)
            sm.add_cylinder(p_h0, p_h1, 0.016, mats["stainless"], segments=10)
            # Sidelight glass & knee bulkheads
            for su0, su1 in [(u0 + 0.06, u_mid - dw - 0.02), (u_mid + dw + 0.02, u1 - 0.06)]:
                add_wall_box(sm, orig, u_d, out_n, su0, su1, -0.26, w_recess + 0.01, z_bot, Z_PLINTH_SPLASH, mats["granite"], bevel=0.008)
                add_wall_box(sm, orig, u_d, out_n, su0, su1, w_recess - 0.035, w_recess - 0.020, Z_PLINTH_SPLASH, z_trans - 0.04, mats["glass_clear"])
        else:
            # 2-pane plate-glass display window with central vertical mullion
            u_mid = 0.5 * (u0 + u1)
            add_wall_box(sm, orig, u_d, out_n, u_mid - 0.025, u_mid + 0.025, w_recess - 0.07, w_recess + 0.02, z_bot, z_trans, mats["bronze_anodized"], bevel=0.005)
            add_wall_box(sm, orig, u_d, out_n, u0 + 0.055, u1 - 0.055, w_recess - 0.035, w_recess - 0.020, z_bot + 0.05, z_trans - 0.04, mats["glass_clear"])

        # Retractable Sloped Striped Canvas Awning + Valance + Tubular Steel Support Arms
        if awning_mat is not None:
            aw_prof = [
                (0.02, 3.44),
                (1.28, 2.78),
                (1.28, 2.58),  # Front valance drop
                (1.24, 2.58),
                (1.24, 2.75),
                (0.02, 3.39),
            ]
            sm.add_prism(aw_prof, orig + u_d * (u0 - 0.06), out_n, Vector((0, 0, 1)), u_d, (u1 - u0) + 0.12, awning_mat, uv_scale=1.5)
            # Steel awning torsion bar & diagonal support arms
            p_bar0 = local_to_world(orig, u_d, out_n, u0 - 0.04, 1.22, 2.74)
            p_bar1 = local_to_world(orig, u_d, out_n, u1 + 0.04, 1.22, 2.74)
            sm.add_cylinder(p_bar0, p_bar1, 0.018, mats["wrought_iron"], segments=10)
            for arm_u in (u0 + 0.04, u1 - 0.04):
                pa0 = local_to_world(orig, u_d, out_n, arm_u, 0.04, 2.48)
                pa1 = local_to_world(orig, u_d, out_n, arm_u, 1.22, 2.74)
                sm.add_cylinder(pa0, pa1, 0.015, mats["wrought_iron"], segments=8)

    # Build Mercer Bistro Storefront Bays on -Y
    build_storefront_window_bay(f_orig, f_u, f_n, 0.82, 4.02, Z_PLINTH_SPLASH, 4.30, mats["awning_bistro"], has_door=False)
    build_storefront_window_bay(f_orig, f_u, f_n, 4.74, 7.86, SIDEWALK_Z, 4.30, mats["awning_bistro"], has_door=True)
    build_storefront_window_bay(f_orig, f_u, f_n, 8.58, 11.78, Z_PLINTH_SPLASH, 4.30, mats["awning_bistro"], has_door=False)

    # Build Atelier Books Storefront Bays on +X
    build_storefront_window_bay(r_orig, r_u, r_n, 0.68, 3.46, Z_PLINTH_SPLASH, 4.26, mats["awning_books"], has_door=False)
    build_storefront_window_bay(r_orig, r_u, r_n, 4.08, 6.86, Z_PLINTH_SPLASH, 4.26, mats["awning_books"], has_door=False)

    #Storefront Fascia Signage Boards + Gooseneck Conduit Lamps
    # 1) MERCER BISTRO & BAKERY sign on -Y (u = 2.80..9.80, Z = 4.26..4.78)
    add_wall_box(sm, f_orig, f_u, f_n, 2.95, 9.65, 0.08, 0.14, 4.24, 4.78, mats["bronze_anodized"], bevel=0.008)
    add_wall_box(sm, f_orig, f_u, f_n, 3.02, 9.58, 0.135, 0.165, 4.27, 4.75, mats["sign_bistro"], fit_uv_front=True)
    for gu in (4.10, 6.30, 8.50):
        pts_gn = [
            local_to_world(f_orig, f_u, f_n, gu, 0.10, 4.82),
            local_to_world(f_orig, f_u, f_n, gu, 0.42, 4.96),
            local_to_world(f_orig, f_u, f_n, gu, 0.56, 4.78),
        ]
        sm.add_pipe_run(pts_gn, 0.015, mats["brass"], segments=8)
        shade_top = local_to_world(f_orig, f_u, f_n, gu, 0.56, 4.79)
        shade_bot = local_to_world(f_orig, f_u, f_n, gu, 0.56, 4.71)
        sm.add_cylinder(shade_bot, shade_top, 0.11, mats["bronze_anodized"], segments=12)
        sm.add_cylinder(shade_bot - Vector((0, 0, 0.01)), shade_bot + Vector((0, 0, 0.02)), 0.07, mats["warm_light"], segments=10)

    # 2) ATELIER BOOKS & PRINTS sign on +X (u = 0.85..6.65)
    add_wall_box(sm, r_orig, r_u, r_n, 0.90, 6.64, 0.08, 0.14, 4.24, 4.78, mats["bronze_anodized"], bevel=0.008)
    add_wall_box(sm, r_orig, r_u, r_n, 0.97, 6.57, 0.135, 0.165, 4.27, 4.75, mats["sign_books"], fit_uv_front=True)
    for gu in (2.20, 3.77, 5.34):
        pts_gn = [
            local_to_world(r_orig, r_u, r_n, gu, 0.10, 4.82),
            local_to_world(r_orig, r_u, r_n, gu, 0.42, 4.96),
            local_to_world(r_orig, r_u, r_n, gu, 0.56, 4.78),
        ]
        sm.add_pipe_run(pts_gn, 0.015, mats["brass"], segments=8)
        shade_top = local_to_world(r_orig, r_u, r_n, gu, 0.56, 4.79)
        shade_bot = local_to_world(r_orig, r_u, r_n, gu, 0.56, 4.71)
        sm.add_cylinder(shade_bot, shade_top, 0.11, mats["bronze_anodized"], segments=12)
        sm.add_cylinder(shade_bot - Vector((0, 0, 0.01)), shade_bot + Vector((0, 0, 0.02)), 0.07, mats["warm_light"], segments=10)

    # -----------------------------------------------------------------------
    # Chamfered 45° Corner Hero Retail Vestibule + Tie-Rod Steel/Glass Canopy
    # -----------------------------------------------------------------------
    cu0, cu1 = 0.58, c_len - 0.58
    w_vest = -0.58  # Deep recessed vestibule!
    # Vestibule granite floor, side limestone paneled cheeks, and coffered ceiling soffit
    add_wall_box(sm, c_orig, c_u, c_n, cu0 - 0.05, cu1 + 0.05, w_vest - 0.12, 0.06, SIDEWALK_Z, SIDEWALK_Z + 0.04, mats["granite"], bevel=0.008)
    add_wall_box(sm, c_orig, c_u, c_n, cu0 - 0.08, cu0 + 0.02, w_vest - 0.05, 0.0, SIDEWALK_Z, 4.30, mats["limestone_trim"])
    add_wall_box(sm, c_orig, c_u, c_n, cu1 - 0.02, cu1 + 0.08, w_vest - 0.05, 0.0, SIDEWALK_Z, 4.30, mats["limestone_trim"])
    add_wall_box(sm, c_orig, c_u, c_n, cu0 - 0.05, cu1 + 0.05, w_vest - 0.05, 0.0, 4.18, 4.32, mats["limestone_trim"])
    # Warm recessed vestibule ceiling downlight
    p_vlight = local_to_world(c_orig, c_u, c_n, 0.5 * c_len, -0.28, 4.17)
    sm.add_cylinder(p_vlight - Vector((0, 0, 0.02)), p_vlight + Vector((0, 0, 0.02)), 0.18, mats["warm_light"], segments=14)

    # Double Commercial Doors + Brass Kickplates + Transom Lite + Hydraulic Closers
    add_wall_box(sm, c_orig, c_u, c_n, cu0, cu1, w_vest - 0.06, w_vest + 0.04, 2.72, 2.82, mats["bronze_anodized"], bevel=0.006)
    add_wall_box(sm, c_orig, c_u, c_n, cu0 + 0.05, cu1 - 0.05, w_vest - 0.03, w_vest - 0.015, 2.82, 4.18, mats["glass_clear"])
    c_mid = 0.5 * c_len
    for leaf_u0, leaf_u1, h_u in [(cu0 + 0.05, c_mid - 0.012, c_mid - 0.13), (c_mid + 0.012, cu1 - 0.05, c_mid + 0.13)]:
        add_wall_box(sm, c_orig, c_u, c_n, leaf_u0, leaf_u1, w_vest - 0.045, w_vest + 0.01, SIDEWALK_Z + 0.04, SIDEWALK_Z + 0.32, mats["brass"], bevel=0.004)
        add_wall_box(sm, c_orig, c_u, c_n, leaf_u0, leaf_u0 + 0.10, w_vest - 0.045, w_vest + 0.01, SIDEWALK_Z + 0.32, 2.72, mats["bronze_anodized"])
        add_wall_box(sm, c_orig, c_u, c_n, leaf_u1 - 0.10, leaf_u1, w_vest - 0.045, w_vest + 0.01, SIDEWALK_Z + 0.32, 2.72, mats["bronze_anodized"])
        add_wall_box(sm, c_orig, c_u, c_n, leaf_u0, leaf_u1, w_vest - 0.045, w_vest + 0.01, 2.58, 2.72, mats["bronze_anodized"])
        add_wall_box(sm, c_orig, c_u, c_n, leaf_u0 + 0.09, leaf_u1 - 0.09, w_vest - 0.03, w_vest - 0.015, SIDEWALK_Z + 0.32, 2.58, mats["glass_clear"])
        # Tubular stainless pull handles + hydraulic door closer housing
        ph0 = local_to_world(c_orig, c_u, c_n, h_u, w_vest + 0.055, 1.02)
        ph1 = local_to_world(c_orig, c_u, c_n, h_u, w_vest + 0.055, 1.62)
        sm.add_cylinder(ph0, ph1, 0.018, mats["stainless"], segments=10)
        add_wall_box(sm, c_orig, c_u, c_n, leaf_u0 + 0.14, leaf_u0 + 0.42, w_vest + 0.01, w_vest + 0.07, 2.61, 2.69, mats["stainless"], bevel=0.004)

    # Cantilevered Steel C-Channel & Laminated-Glass Corner Marquee Canopy + Stainless Tie-Rods
    can_u0, can_u1 = 0.22, c_len - 0.22
    can_w = 1.68
    can_z = 3.42
    # Perimeter steel channel fascia
    add_wall_box(sm, c_orig, c_u, c_n, can_u0, can_u1, 0.02, can_w, can_z, can_z + 0.14, mats["wrought_iron"], bevel=0.008)
    # Inner cutout replaced by 3 glass panels + steel outrigger ribs
    add_wall_box(sm, c_orig, c_u, c_n, can_u0 + 0.10, can_u1 - 0.10, 0.10, can_w - 0.10, can_z + 0.135, can_z + 0.165, mats["glass_canopy"], bevel=0.004)
    for rib_u in (can_u0 + 0.06, 0.5 * c_len, can_u1 - 0.06):
        add_wall_box(sm, c_orig, c_u, c_n, rib_u - 0.035, rib_u + 0.035, 0.02, can_w - 0.04, can_z - 0.03, can_z + 0.15, mats["wrought_iron"], bevel=0.005)

    # Diagonal Stainless Steel Tie-Rods + Cast Rosette Anchors on Chamfer Piers
    for rod_u in (can_u0 + 0.20, can_u1 - 0.20):
        p_wall = local_to_world(c_orig, c_u, c_n, rod_u, 0.08, 4.44)
        p_tip = local_to_world(c_orig, c_u, c_n, rod_u, can_w - 0.18, can_z + 0.14)
        sm.add_cylinder(p_wall - c_n * 0.03, p_wall + c_n * 0.03, 0.09, mats["wrought_iron"], segments=12)
        sm.add_cylinder(p_wall, p_tip, 0.018, mats["stainless"], segments=10)

    # -----------------------------------------------------------------------
    # Dedicated Residential Lobby Portal ('142 The Mercer Exchange') on +X
    # -----------------------------------------------------------------------
    lu0, lu1 = 7.50, 9.48
    lw_rec = -0.48
    # Granite step threshold, vestibule cheeks & warm ceiling soffit
    add_wall_box(sm, r_orig, r_u, r_n, lu0 - 0.06, lu1 + 0.06, lw_rec - 0.10, 0.14, SIDEWALK_Z, SIDEWALK_Z + 0.14, mats["granite"], bevel=0.012)
    add_wall_box(sm, r_orig, r_u, r_n, lu0 - 0.06, lu0 + 0.02, lw_rec - 0.04, 0.02, SIDEWALK_Z + 0.14, 4.18, mats["limestone_trim"])
    add_wall_box(sm, r_orig, r_u, r_n, lu1 - 0.02, lu1 + 0.06, lw_rec - 0.04, 0.02, SIDEWALK_Z + 0.14, 4.18, mats["limestone_trim"])
    add_wall_box(sm, r_orig, r_u, r_n, lu0 - 0.04, lu1 + 0.04, lw_rec - 0.04, 0.02, 4.08, 4.20, mats["limestone_trim"])

    # Carved Limestone Portal Surround + Overhead Cornice Hood
    add_wall_box(sm, r_orig, r_u, r_n, lu0 - 0.26, lu1 + 0.26, 0.02, 0.28, 4.16, 4.44, mats["limestone_trim"], bevel=0.016)
    # Brass Address Plaque "142 THE MERCER EXCHANGE" above door
    add_wall_box(sm, r_orig, r_u, r_n, 8.04, 8.94, 0.07, 0.11, 3.68, 4.12, mats["sign_142"], fit_uv_front=True)

    # Paneled Oak & Glazed Residential Lobby Door + Sidelights + Transom
    add_wall_box(sm, r_orig, r_u, r_n, lu0 + 0.02, lu1 - 0.02, lw_rec - 0.05, lw_rec + 0.03, 2.68, 2.76, mats["bronze_anodized"])
    add_wall_box(sm, r_orig, r_u, r_n, lu0 + 0.06, lu1 - 0.06, lw_rec - 0.03, lw_rec - 0.015, 2.76, 4.06, mats["glass_frosted"])
    add_wall_box(sm, r_orig, r_u, r_n, 7.98, 9.00, lw_rec - 0.045, lw_rec + 0.01, SIDEWALK_Z + 0.14, 2.68, mats["oak_wood"], bevel=0.008)
    add_wall_box(sm, r_orig, r_u, r_n, 8.12, 8.86, lw_rec - 0.02, lw_rec + 0.015, 1.15, 2.52, mats["glass_clear"])
    # Sidelights
    for su0, su1 in [(lu0 + 0.04, 7.96), (9.02, lu1 - 0.04)]:
        add_wall_box(sm, r_orig, r_u, r_n, su0, su1, lw_rec - 0.03, lw_rec - 0.01, SIDEWALK_Z + 0.14, 2.68, mats["glass_frosted"])
    # Brass door handle
    lh0 = local_to_world(r_orig, r_u, r_n, 8.88, lw_rec + 0.05, 1.08)
    lh1 = local_to_world(r_orig, r_u, r_n, 8.88, lw_rec + 0.05, 1.48)
    sm.add_cylinder(lh0, lh1, 0.016, mats["brass"], segments=10)

    # Recessed Brass Intercom Callbox (right vestibule cheek) & Apartment Mailbox Bank (left cheek)
    add_wall_box(sm, r_orig, r_u, r_n, lu1 - 0.03, lu1 + 0.01, -0.34, -0.14, 1.25, 1.62, mats["brass"], bevel=0.004)
    add_wall_box(sm, r_orig, r_u, r_n, lu0 - 0.01, lu0 + 0.03, -0.40, -0.10, 1.15, 1.68, mats["stainless"], bevel=0.004)

    # Pair of Architectural Up/Down Warm Wall Sconces flanking Residential Lobby
    for sc_u in (7.18, 9.80):
        ps = local_to_world(r_orig, r_u, r_n, sc_u, 0.12, 2.25)
        sm.add_cylinder(ps - Vector((0, 0, 0.18)), ps + Vector((0, 0, 0.18)), 0.055, mats["bronze_anodized"], segments=12)
        sm.add_cylinder(ps + Vector((0, 0, 0.17)), ps + Vector((0, 0, 0.20)), 0.048, mats["warm_light"], segments=10)
        sm.add_cylinder(ps - Vector((0, 0, 0.20)), ps - Vector((0, 0, 0.17)), 0.048, mats["warm_light"], segments=10)

    return sm.build_object()


# ---------------------------------------------------------------------------
# Shared Window Layout Registry (Used by Both Upper Brick Walls & Window Builder)
# ---------------------------------------------------------------------------
def get_upper_facade_openings() -> dict[int, list[dict]]:
    """Return exact window & French balcony door specifications for all 5 walls (Floors 2..5)."""
    c_len = (V2 - V1).length
    specs: dict[int, list[dict]] = {0: [], 1: [], 2: [], 3: [], 4: []}

    floor_zs = [Z_F2, Z_F3, Z_F4]
    for fl_idx, zf in enumerate(floor_zs):
        zw0, zw1 = zf + 0.80, zf + 2.76
        zd0, zd1 = zf + 0.18, zf + 2.76  # Full-height French balcony doors

        # Wall 0: Front (-Y, len 12.60m)
        # Bay 1 (paired windows), Bay 2 (French balcony door), Bay 3 (paired windows)
        specs[0].append({"u0": 1.05, "u1": 2.25, "z0": zw0, "z1": zw1, "kind": "window", "blind": (fl_idx + 0) % 4})
        specs[0].append({"u0": 2.55, "u1": 3.75, "z0": zw0, "z1": zw1, "kind": "window", "blind": (fl_idx + 1) % 4})
        specs[0].append({"u0": 5.52, "u1": 7.08, "z0": zd0, "z1": zd1, "kind": "french_door", "blind": (fl_idx + 2) % 4})
        specs[0].append({"u0": 8.85, "u1": 10.05, "z0": zw0, "z1": zw1, "kind": "window", "blind": (fl_idx + 3) % 4})
        specs[0].append({"u0": 10.35, "u1": 11.55, "z0": zw0, "z1": zw1, "kind": "window", "blind": (fl_idx + 0) % 4})

        # Wall 1: Chamfer (+X/-Y, len 3.677m) -> Signature Corner French Balcony Doors
        specs[1].append({"u0": 0.96, "u1": c_len - 0.96, "z0": zd0, "z1": zd1, "kind": "french_door", "blind": (fl_idx + 1) % 4})

        # Wall 2: Right (+X, len 10.20m) -> Bay 1 window, Bay 2 fire-escape egress window, Bay 3 stairwell window
        specs[2].append({"u0": 1.38, "u1": 2.76, "z0": zw0, "z1": zw1, "kind": "window", "blind": (fl_idx + 2) % 4})
        specs[2].append({"u0": 4.78, "u1": 6.16, "z0": zw0 - 0.25, "z1": zw1, "kind": "egress_window", "blind": (fl_idx + 0) % 4})
        specs[2].append({"u0": 7.92, "u1": 9.06, "z0": zw0 + 0.15, "z1": zw1 - 0.10, "kind": "stair_window", "blind": 0})

        # Wall 3: Rear Alley (+Y, len 15.20m) -> 4 columns of rear apartment/kitchen windows
        for col_i, uc in enumerate([2.20, 5.60, 9.60, 13.00]):
            specs[3].append({"u0": uc - 0.58, "u1": uc + 0.58, "z0": zw0, "z1": zw1 - 0.12, "kind": "window", "blind": (fl_idx + col_i) % 4})

        # Wall 4: Left Side (-X, len 12.80m) -> 2 columns of side studio windows
        for col_i, uc in enumerate([3.40, 9.40]):
            specs[4].append({"u0": uc - 0.56, "u1": uc + 0.56, "z0": zw0, "z1": zw1 - 0.12, "kind": "window", "blind": (fl_idx + col_i + 1) % 4})

    # Floor 5 (Attic Crown Story: Z = 15.36m .. 18.62m)
    z5_0, z5_1 = 16.00, 17.86
    # Front: twin crown windows in all 3 structural bays
    for ub0, ub1 in [(1.08, 2.22), (2.58, 3.72), (5.05, 6.15), (6.45, 7.55), (8.88, 10.02), (10.38, 11.52)]:
        specs[0].append({"u0": ub0, "u1": ub1, "z0": z5_0, "z1": z5_1, "kind": "crown_window", "blind": 1})
    # Chamfer: wide atelier studio triple window
    specs[1].append({"u0": 0.82, "u1": c_len - 0.82, "z0": z5_0, "z1": z5_1, "kind": "crown_window", "blind": 0})
    # Right: paired crown windows
    for uc in (2.07, 5.47, 8.49):
        specs[2].append({"u0": uc - 0.62, "u1": uc + 0.62, "z0": z5_0, "z1": z5_1, "kind": "crown_window", "blind": 2})
    # Rear: 4 attic windows
    for uc in (2.20, 5.60, 9.60, 13.00):
        specs[3].append({"u0": uc - 0.55, "u1": uc + 0.55, "z0": z5_0, "z1": z5_1 - 0.12, "kind": "window", "blind": 1})
    # Left: 2 attic windows
    for uc in (3.40, 9.40):
        specs[4].append({"u0": uc - 0.55, "u1": uc + 0.55, "z0": z5_0, "z1": z5_1 - 0.12, "kind": "window", "blind": 2})

    return specs


# ---------------------------------------------------------------------------
# 4. Upper 4-Story Brick Masonry Shaft, Limestone Quoins & Stringcourses
# ---------------------------------------------------------------------------
def build_04_upper_brick_shaft(mats: dict[str, bpy.types.Material], win_specs: dict[int, list[dict]]) -> bpy.types.Object:
    sm = SubsystemMesh("04_Upper_Brick_Shaft_And_Quoins")

    for idx in range(5):
        va, vb = WALL_VERTS[idx], WALL_VERTS[(idx + 1) % 5]
        ops = [(s["u0"], s["u1"], s["z0"], s["z1"]) for s in win_specs[idx]]
        sm.add_thick_wall_with_openings(
            va,
            vb,
            Z_BELT_TOP,
            Z_CORNICE_BOT,
            WALL_THICK,
            ops,
            mats["brick"],
            mats["interior_wall"],
            mats["brick_dark"],
            uv_scale=1.60,
        )

    # Seal inner corner miters cleanly & build Interlocking Limestone Corner Quoins up all 5 corners!
    quoin_h = 0.34
    for idx in range(5):
        v_prev = WALL_VERTS[(idx - 1) % 5]
        v_curr = WALL_VERTS[idx]
        v_next = WALL_VERTS[(idx + 1) % 5]
        _, u_prev, n_prev, len_prev = wall_frame(v_prev, v_curr)
        orig_curr, u_curr, n_curr, _ = wall_frame(v_curr, v_next)

        # Solid masonry corner stitch column inside wall thickness
        in_dir = -(n_prev + n_curr).normalized()
        c_stitch = Vector((v_curr.x, v_curr.y, 0.5 * (Z_BELT_TOP + Z_CORNICE_BOT))) + in_dir * 0.18
        sm.add_oriented_box(c_stitch, (0.36, 0.36, Z_CORNICE_BOT - Z_BELT_TOP), mats["brick"])

        # Alternating long/short dressed Indiana limestone corner quoins
        z_q = Z_BELT_TOP + 0.02
        step = 0
        while z_q + quoin_h <= Z_CORNICE_BOT - 0.02:
            # Pause quoins across the 5th-floor continuous limestone stringcourse
            if not (Z_F5_BAND_BOT - 0.05 <= z_q <= Z_F5_BAND_TOP + 0.02):
                len_a = 0.58 if (step % 2 == 0) else 0.34
                len_b = 0.34 if (step % 2 == 0) else 0.58
                add_wall_box(sm, orig_curr, u_curr, n_curr, 0.002, len_a, -0.02, 0.042, z_q, z_q + quoin_h - 0.018, mats["limestone"], bevel=0.010, uv_scale=2.4)
                orig_prev, _, _, _ = wall_frame(v_prev, v_curr)
                add_wall_box(sm, orig_prev, u_prev, n_prev, len_prev - len_b, len_prev - 0.002, -0.02, 0.042, z_q, z_q + quoin_h - 0.018, mats["limestone"], bevel=0.010, uv_scale=2.4)
            z_q += quoin_h
            step += 1

    # Subtle projecting Brick Pilaster Strips framing structural bays on Front & Right facades
    f_orig, f_u, f_n, _ = wall_frame(V0, V1)
    for u0, u1 in [(4.12, 4.64), (7.96, 8.48)]:
        add_wall_box(sm, f_orig, f_u, f_n, u0, u1, -0.02, 0.045, Z_BELT_TOP, Z_F5_BAND_BOT, mats["brick"], bevel=0.008, uv_scale=1.6)
        add_wall_box(sm, f_orig, f_u, f_n, u0 - 0.03, u1 + 0.03, -0.02, 0.075, Z_F5_BAND_TOP, Z_CORNICE_BOT, mats["limestone_trim"], bevel=0.01)

    r_orig, r_u, r_n, _ = wall_frame(V2, V3)
    for u0, u1 in [(3.54, 4.00), (6.94, 7.42)]:
        add_wall_box(sm, r_orig, r_u, r_n, u0, u1, -0.02, 0.045, Z_BELT_TOP, Z_F5_BAND_BOT, mats["brick"], bevel=0.008, uv_scale=1.6)
        add_wall_box(sm, r_orig, r_u, r_n, u0 - 0.03, u1 + 0.03, -0.02, 0.075, Z_F5_BAND_TOP, Z_CORNICE_BOT, mats["limestone_trim"], bevel=0.01)

    # 5th-Floor Projecting Limestone Stringcourse Band (Z = 15.14m .. 15.36m) with exact closed perimeter miters!
    band_prof = [
        (-0.08, Z_F5_BAND_BOT),
        (0.14, Z_F5_BAND_BOT + 0.04),
        (0.16, Z_F5_BAND_TOP - 0.04),
        (0.02, Z_F5_BAND_TOP),
        (-0.08, Z_F5_BAND_TOP),
    ]
    sm.add_mitered_profile(band_prof, WALL_VERTS, mats["limestone_trim"], closed=True, uv_scale=2.0)

    # Cast-Iron Seismic Star Tie-Rod Plates on the Left (-X) & Rear (+Y) load-bearing brick walls
    for idx, u_positions in [(4, [1.80, 6.40, 11.00]), (3, [4.00, 7.60, 11.20])]:
        va, vb = WALL_VERTS[idx], WALL_VERTS[(idx + 1) % 5]
        orig, u_d, out_n, _ = wall_frame(va, vb)
        for z_rod in (Z_F3, Z_F4, Z_F5_BAND_BOT):
            for upos in u_positions:
                p_star = local_to_world(orig, u_d, out_n, upos, 0.02, z_rod)
                add_wall_box(sm, orig, u_d, out_n, upos - 0.13, upos + 0.13, 0.0, 0.022, z_rod - 0.04, z_rod + 0.04, mats["wrought_iron"], bevel=0.004)
                add_wall_box(sm, orig, u_d, out_n, upos - 0.04, upos + 0.04, 0.0, 0.022, z_rod - 0.13, z_rod + 0.13, mats["wrought_iron"], bevel=0.004)
                sm.add_cylinder(p_star - out_n * 0.02, p_star + out_n * 0.035, 0.032, mats["wrought_iron"], segments=8)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 5. Deep Multi-Part Window & French Door Assemblies (Sills, Lintels, Sashes, Blinds)
# ---------------------------------------------------------------------------
def build_05_window_assemblies(mats: dict[str, bpy.types.Material], win_specs: dict[int, list[dict]]) -> bpy.types.Object:
    sm = SubsystemMesh("05_Deep_Window_Assemblies")

    for idx in range(5):
        va, vb = WALL_VERTS[idx], WALL_VERTS[(idx + 1) % 5]
        orig, u_d, out_n, _ = wall_frame(va, vb)
        is_primary = idx in (0, 1, 2)

        for spec in win_specs[idx]:
            u0, u1, z0, z1 = spec["u0"], spec["u1"], spec["z0"], spec["z1"]
            kind = spec["kind"]
            blind_mode = spec["blind"]
            u_mid = 0.5 * (u0 + u1)

            # 1) Sloped Projecting Limestone Window Sill (with 85mm side ears/horns & wash slope!)
            if kind != "french_door":
                sill_prof = [
                    (-0.22, z0 - 0.12),
                    (0.095, z0 - 0.12),
                    (0.105, z0 - 0.045),
                    (-0.02, z0 + 0.005),  # Sloped outward rain-shedding wash
                    (-0.22, z0 + 0.005),
                ]
                sm.add_prism(sill_prof, orig + u_d * (u0 - 0.085), out_n, Vector((0, 0, 1)), u_d, (u1 - u0) + 0.17, mats["limestone_trim"], uv_scale=2.0)

            # 2) Structural Limestone Flat-Arch Lintel + Raised Central Keystone
            lint_h = 0.24 if is_primary else 0.19
            add_wall_box(sm, orig, u_d, out_n, u0 - 0.09, u1 + 0.09, -0.06, 0.045, z1 - 0.005, z1 + lint_h, mats["limestone"], bevel=0.010, uv_scale=2.4)
            if is_primary:
                add_wall_box(sm, orig, u_d, out_n, u_mid - 0.11, u_mid + 0.11, -0.04, 0.078, z1 - 0.02, z1 + lint_h + 0.055, mats["limestone_trim"], bevel=0.010)

            # 3) Outer Perimeter Sub-Frame recessed 17cm inside the 36cm masonry jamb!
            w_frame = -0.17
            fw = 0.055
            add_wall_box(sm, orig, u_d, out_n, u0, u0 + fw, w_frame - 0.07, w_frame + 0.02, z0, z1, mats["window_sash_charcoal"], bevel=0.004)
            add_wall_box(sm, orig, u_d, out_n, u1 - fw, u1, w_frame - 0.07, w_frame + 0.02, z0, z1, mats["window_sash_charcoal"], bevel=0.004)
            add_wall_box(sm, orig, u_d, out_n, u0, u1, w_frame - 0.07, w_frame + 0.02, z1 - fw, z1, mats["window_sash_charcoal"], bevel=0.004)
            add_wall_box(sm, orig, u_d, out_n, u0, u1, w_frame - 0.07, w_frame + 0.02, z0, z0 + fw, mats["window_sash_charcoal"], bevel=0.004)

            if kind == "french_door":
                # Double-leaf French Balcony Doors + Overhead Glazed Transom
                z_tr = z1 - 0.46
                add_wall_box(sm, orig, u_d, out_n, u0 + fw, u1 - fw, w_frame - 0.06, w_frame + 0.015, z_tr - 0.03, z_tr + 0.03, mats["window_sash_charcoal"])
                add_wall_box(sm, orig, u_d, out_n, u0 + fw, u1 - fw, w_frame - 0.035, w_frame - 0.02, z_tr + 0.025, z1 - fw, mats["glass_clear"])
                # Central astragal & twin casement leaves
                add_wall_box(sm, orig, u_d, out_n, u_mid - 0.035, u_mid + 0.035, w_frame - 0.06, w_frame + 0.015, z0 + fw, z_tr, mats["window_sash_charcoal"])
                for lu0, lu1 in [(u0 + fw, u_mid - 0.03), (u_mid + 0.03, u1 - fw)]:
                    add_wall_box(sm, orig, u_d, out_n, lu0, lu1, w_frame - 0.05, w_frame - 0.01, z0 + fw, z0 + 0.34, mats["window_sash_charcoal"])
                    add_wall_box(sm, orig, u_d, out_n, lu0 + 0.04, lu1 - 0.04, w_frame - 0.035, w_frame - 0.02, z0 + 0.34, z_tr - 0.025, mats["glass_clear"])
                    # Horizontal muntin bars
                    for frac in (0.36, 0.68):
                        zm = z0 + 0.34 + frac * (z_tr - z0 - 0.36)
                        add_wall_box(sm, orig, u_d, out_n, lu0 + 0.02, lu1 - 0.02, w_frame - 0.042, w_frame - 0.012, zm - 0.012, zm + 0.012, mats["window_sash_cream"])
            else:
                # Authentic Stepped Double-Hung Window:
                #   Upper sash sits at w_frame - 0.005 (outer track)
                #   Lower sash sits at w_frame - 0.038 (inner track, 33mm recessed!)
                z_meet = 0.52 * z0 + 0.48 * z1
                sw = 0.042
                w_up = w_frame - 0.005
                w_lo = w_frame - 0.038

                # Upper sash perimeter + vertical muntin(s) + glass
                add_wall_box(sm, orig, u_d, out_n, u0 + fw, u1 - fw, w_up - 0.028, w_up + 0.008, z_meet - 0.022, z_meet + 0.022, mats["window_sash_cream"])
                add_wall_box(sm, orig, u_d, out_n, u0 + fw, u0 + fw + sw, w_up - 0.028, w_up + 0.008, z_meet, z1 - fw, mats["window_sash_cream"])
                add_wall_box(sm, orig, u_d, out_n, u1 - fw - sw, u1 - fw, w_up - 0.028, w_up + 0.008, z_meet, z1 - fw, mats["window_sash_cream"])
                add_wall_box(sm, orig, u_d, out_n, u0 + fw, u1 - fw, w_up - 0.028, w_up + 0.008, z1 - fw - sw, z1 - fw, mats["window_sash_cream"])
                # Upper sash vertical muntin divider(s)
                n_div = 2 if (u1 - u0) > 1.45 else 1
                for k in range(1, n_div + 1):
                    um = u0 + fw + k * ((u1 - u0 - 2 * fw) / (n_div + 1))
                    add_wall_box(sm, orig, u_d, out_n, um - 0.012, um + 0.012, w_up - 0.024, w_up + 0.004, z_meet, z1 - fw, mats["window_sash_cream"])
                add_wall_box(sm, orig, u_d, out_n, u0 + fw + 0.03, u1 - fw - 0.03, w_up - 0.018, w_up - 0.006, z_meet + 0.015, z1 - fw - 0.03, mats["glass_clear"])

                # Lower sash perimeter + glass (recessed behind upper sash!)
                add_wall_box(sm, orig, u_d, out_n, u0 + fw, u1 - fw, w_lo - 0.028, w_lo + 0.008, z_meet - 0.020, z_meet + 0.018, mats["window_sash_cream"])
                add_wall_box(sm, orig, u_d, out_n, u0 + fw, u0 + fw + sw, w_lo - 0.028, w_lo + 0.008, z0 + fw, z_meet, mats["window_sash_cream"])
                add_wall_box(sm, orig, u_d, out_n, u1 - fw - sw, u1 - fw, w_lo - 0.028, w_lo + 0.008, z0 + fw, z_meet, mats["window_sash_cream"])
                add_wall_box(sm, orig, u_d, out_n, u0 + fw, u1 - fw, w_lo - 0.028, w_lo + 0.008, z0 + fw, z0 + fw + sw, mats["window_sash_cream"])
                glass_mat = mats["glass_frosted"] if kind == "stair_window" else mats["glass_clear"]
                add_wall_box(sm, orig, u_d, out_n, u0 + fw + 0.03, u1 - fw - 0.03, w_lo - 0.018, w_lo - 0.006, z0 + fw + 0.03, z_meet - 0.01, glass_mat)

            # 4) Varied Interior Venetian Blinds / Roller Shades behind the glass (-0.28m depth)
            if kind != "stair_window" and blind_mode in (1, 2, 3):
                drop_frac = {1: 0.34, 2: 0.58, 3: 0.82}[blind_mode]
                zb_top = z1 - fw - 0.03
                zb_bot = zb_top - drop_frac * (z1 - z0 - 2 * fw - 0.08)
                # Slatted horizontal blind stack
                z_slat = zb_top - 0.04
                while z_slat > zb_bot:
                    add_wall_box(sm, orig, u_d, out_n, u0 + fw + 0.04, u1 - fw - 0.04, -0.30, -0.265, z_slat - 0.010, z_slat + 0.008, mats["blind_slat"])
                    z_slat -= 0.065

    return sm.build_object()


# ---------------------------------------------------------------------------
# 6. Interior Floor Slabs, Partitions, Retail Fit-Out & Warm Ceiling Lights
# ---------------------------------------------------------------------------
def build_06_interior_rooms(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("06_Interior_Rooms_And_Lighting")

    # Story floor/ceiling slabs inset safely inside the 360mm outer brick walls
    slab_zs = [
        (SIDEWALK_Z, SIDEWALK_Z + 0.06),
        (4.62, 4.88),
        (8.16, 8.42),
        (11.56, 11.82),
        (14.96, 15.22),
        (18.36, 18.62),
    ]
    for z0, z1 in slab_zs:
        # Main rectangular interior slab + chamfered corner clip safe zone
        sm.add_box((-7.20, -6.00, z0), (4.85, 6.00, z1), mats["interior_floor"], uv_scale=2.0)
        sm.add_box((4.85, -3.65, z0), (7.20, 6.00, z1), mats["interior_floor"], uv_scale=2.0)
        sm.add_oriented_box((5.65, -4.45, 0.5 * (z0 + z1)), (2.40, 2.20, z1 - z0), mats["interior_floor"], yaw=math.radians(45.0))

    # Interior Structural Columns & Partition Walls (prevents looking straight through the building!)
    for z_fl in (SIDEWALK_Z + 0.06, 4.88, 8.42, 11.82, 15.22):
        z_ceil = z_fl + 3.25 if z_fl > 1.0 else 4.62
        # Central spine partition wall (East-West) & cross-partitions (North-South)
        sm.add_box((-7.15, 0.20, z_fl), (7.15, 0.42, z_ceil), mats["interior_wall"], uv_scale=2.5)
        sm.add_box((-2.60, -5.95, z_fl), (-2.38, 5.95, z_ceil), mats["interior_wall"], uv_scale=2.5)
        sm.add_box((2.40, -5.95, z_fl), (2.62, 5.95, z_ceil), mats["interior_wall"], uv_scale=2.5)

    # Ground-Floor Mercer Bistro Interior Details (Visible through -Y & Chamfer clear plate glass!)
    # Oak & Marble Espresso / Patisserie Counter + Backbar Shelving
    sm.add_box((-6.40, -3.40, SIDEWALK_Z + 0.06), (1.80, -2.55, SIDEWALK_Z + 1.12), mats["oak_wood"], bevel=0.015)
    sm.add_box((-6.45, -3.45, SIDEWALK_Z + 1.12), (1.85, -2.50, SIDEWALK_Z + 1.18), mats["limestone_trim"], bevel=0.01)
    # Interior Bistro Tables
    for ix in (-5.60, -3.80, -0.80, 1.10, 3.80):
        iy = -4.85
        sm.add_cylinder((ix, iy, SIDEWALK_Z + 0.06), (ix, iy, SIDEWALK_Z + 0.80), 0.04, mats["wrought_iron"], segments=8)
        sm.add_cylinder((ix, iy, SIDEWALK_Z + 0.80), (ix, iy, SIDEWALK_Z + 0.84), 0.44, mats["oak_wood"], segments=12)

    # Ground-Floor Atelier Books Wooden Bookshelves (Visible through +X storefront glass!)
    for sy in (-2.60, -0.80, 1.40):
        sm.add_box((4.40, sy - 0.22, SIDEWALK_Z + 0.06), (6.65, sy + 0.22, SIDEWALK_Z + 2.45), mats["oak_wood"], bevel=0.01)

    # Warm Pendant Globes on Ground Floor + Selective Illuminated Upper Apartment Ceilings
    for px, py in [(-5.4, -4.6), (-3.6, -4.6), (-0.5, -4.6), (1.4, -4.6), (4.6, -4.4), (5.8, -2.0), (5.8, 1.5), (5.8, 4.5)]:
        sm.add_cylinder((px, py, 3.55), (px, py, 4.60), 0.012, mats["brass"], segments=6)
        sm.add_cylinder((px, py, 3.36), (px, py, 3.56), 0.15, mats["warm_light"], segments=12)

    # Broad Illuminated Acoustic Ceiling Soffits on Ground Floor + Selective Lit Upper Apartments (zero-noise large solid angle!)
    sm.add_box((-7.05, -5.85, 4.54), (4.65, -0.20, 4.61), mats["interior_ceiling_glow"])
    sm.add_box((2.70, -3.55, 4.54), (7.05, 5.85, 4.61), mats["interior_ceiling_glow"])

    upper_lit_rooms = [
        (-5.0, -3.5, 8.12), (0.0, -3.5, 8.12), (5.0, -2.5, 8.12),
        (-5.0, -3.5, 11.52), (5.2, 2.5, 11.52),
        (0.0, -3.5, 14.92), (4.8, -2.8, 14.92),
        (-4.8, -3.5, 18.32), (0.0, -3.5, 18.32), (5.0, -2.2, 18.32),
    ]
    for lx, ly, lz in upper_lit_rooms:
        sm.add_box((lx - 1.65, ly - 1.45, lz - 0.04), (lx + 1.65, ly + 1.45, lz), mats["interior_ceiling_glow"])

    return sm.build_object()


# ---------------------------------------------------------------------------
# 7. Cantilevered Stone Balconies, Corbel Brackets, Wrought-Iron Railings & Planters
# ---------------------------------------------------------------------------
def build_07_balconies_and_planters(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("07_Balconies_And_Planters")

    f_orig, f_u, f_n, _ = wall_frame(V0, V1)
    c_orig, c_u, c_n, c_len = wall_frame(V1, V2)

    def add_cantilever_balcony(orig: Vector, u_d: Vector, out_n: Vector, u0: float, u1: float, z_floor: float) -> None:
        proj = 0.92
        slab_h = 0.18
        # Molded cantilevered limestone balcony slab with upper curb lip
        add_wall_box(sm, orig, u_d, out_n, u0, u1, -0.12, proj, z_floor, z_floor + slab_h, mats["limestone_trim"], bevel=0.016)
        add_wall_box(sm, orig, u_d, out_n, u0 - 0.03, u1 + 0.03, -0.05, proj + 0.04, z_floor + slab_h - 0.05, z_floor + slab_h + 0.02, mats["limestone_trim"], bevel=0.010)

        # Stepped S-Curve Carved Stone Corbel Brackets underneath
        corb_prof = [
            (-0.04, z_floor),
            (proj - 0.10, z_floor),
            (proj - 0.10, z_floor - 0.10),
            (0.48, z_floor - 0.24),
            (0.18, z_floor - 0.52),
            (-0.04, z_floor - 0.58),
        ]
        for cu in (u0 + 0.14, u1 - 0.28):
            sm.add_prism(corb_prof, orig + u_d * cu, out_n, Vector((0, 0, 1)), u_d, 0.14, mats["limestone_trim"], uv_scale=1.5)

        # Code-height (1.06m) Wrought-Iron Guardrail: Newel Posts + Brass Finials + Top/Bottom Rails + Pickets
        z_base = z_floor + slab_h + 0.01
        z_rail = z_base + 1.06
        w_front = proj - 0.045
        u_L, u_R = u0 + 0.045, u1 - 0.045

        # 4 Corner Newel Posts + Brass Ball Finials
        for pu, pw in [(u_L, 0.04), (u_L, w_front), (u_R, w_front), (u_R, 0.04)]:
            add_wall_box(sm, orig, u_d, out_n, pu - 0.022, pu + 0.022, pw - 0.022, pw + 0.022, z_base - 0.02, z_rail + 0.04, mats["wrought_iron"], bevel=0.003)
            pf = local_to_world(orig, u_d, out_n, pu, pw, z_rail + 0.04)
            sm.add_cylinder(pf, pf + Vector((0, 0, 0.055)), 0.028, mats["brass"], segments=10)

        # Top handrail & bottom shoe rail (front + 2 sides)
        for zr in (z_base + 0.07, z_rail - 0.14, z_rail):
            add_wall_box(sm, orig, u_d, out_n, u_L, u_R, w_front - 0.018, w_front + 0.018, zr - 0.015, zr + 0.015, mats["wrought_iron"])
            add_wall_box(sm, orig, u_d, out_n, u_L - 0.018, u_L + 0.018, 0.02, w_front, zr - 0.015, zr + 0.015, mats["wrought_iron"])
            add_wall_box(sm, orig, u_d, out_n, u_R - 0.018, u_R + 0.018, 0.02, w_front, zr - 0.015, zr + 0.015, mats["wrought_iron"])

        # Vertical 16mm square balusters spaced <100mm per safety code + ornamental rings in upper frieze
        pu = u_L + 0.095
        while pu < u_R - 0.05:
            add_wall_box(sm, orig, u_d, out_n, pu - 0.008, pu + 0.008, w_front - 0.008, w_front + 0.008, z_base + 0.07, z_rail - 0.14, mats["wrought_iron"])
            pu += 0.095
        for side_u in (u_L, u_R):
            pw = 0.12
            while pw < w_front - 0.06:
                add_wall_box(sm, orig, u_d, out_n, side_u - 0.008, side_u + 0.008, pw - 0.008, pw + 0.008, z_base + 0.07, z_rail - 0.14, mats["wrought_iron"])
                pw += 0.095

        # Terracotta Planter Box + Greenery mounted inside front railing
        u_mid = 0.5 * (u0 + u1)
        add_wall_box(sm, orig, u_d, out_n, u_mid - 0.48, u_mid + 0.48, w_front - 0.24, w_front - 0.03, z_base, z_base + 0.24, mats["terracotta_pot"], bevel=0.010)
        for bush_off in (-0.30, 0.0, 0.30):
            pb = local_to_world(orig, u_d, out_n, u_mid + bush_off, w_front - 0.13, z_base + 0.22)
            sm.add_cylinder(pb, pb + Vector((0, 0, 0.20)), 0.16, mats["foliage"], segments=10)

    for zf in (Z_F2, Z_F3, Z_F4):
        add_cantilever_balcony(f_orig, f_u, f_n, 5.18, 7.42, zf)
        add_cantilever_balcony(c_orig, c_u, c_n, 0.68, c_len - 0.68, zf)

    # Terracotta Window-Box Planters on 2nd-floor Front Outer Windows
    for u0, u1 in [(1.10, 2.20), (2.60, 3.70), (8.90, 10.00), (10.40, 11.50)]:
        z_sill = Z_F2 + 0.80
        add_wall_box(sm, f_orig, f_u, f_n, u0 + 0.05, u1 - 0.05, -0.02, 0.18, z_sill + 0.01, z_sill + 0.20, mats["terracotta_pot"], bevel=0.008)
        for bo in (-0.28, 0.0, 0.28):
            pb = local_to_world(f_orig, f_u, f_n, 0.5 * (u0 + u1) + bo, 0.08, z_sill + 0.19)
            sm.add_cylinder(pb, pb + Vector((0, 0, 0.16)), 0.13, mats["foliage"], segments=8)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 8. Multi-Story Exterior Steel Fire Escape (+X Cross Street Elevation)
# ---------------------------------------------------------------------------
def build_08_fire_escape(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("08_Exterior_Steel_Fire_Escape")
    r_orig, r_u, r_n, _ = wall_frame(V2, V3)

    fe_u0, fe_u1 = 4.18, 6.76
    fe_w = 1.12
    landing_zs = [Z_F2 + 0.45, Z_F3 + 0.45, Z_F4 + 0.45, Z_F5_BAND_TOP + 0.35]

    for idx, zl in enumerate(landing_zs):
        # Leave stair hatch opening alternating sides so diagonal stairs pass cleanly through!
        hatch_left = (idx % 2 == 1)
        # Perimeter steel angle-iron frame
        add_wall_box(sm, r_orig, r_u, r_n, fe_u0, fe_u1, -0.04, fe_w, zl - 0.07, zl, mats["wrought_iron"], bevel=0.004)
        # Open-bar steel grating slats (realistic light-transmitting fire escape deck!)
        gw0, gw1 = 0.06, fe_w - 0.06
        w_slat = gw0
        while w_slat < gw1:
            if idx == 0 or not hatch_left:
                s_u0, s_u1 = (fe_u0 + 0.06, fe_u1 - 0.82 if idx > 0 else fe_u1 - 0.06)
            else:
                s_u0, s_u1 = (fe_u0 + 0.82, fe_u1 - 0.06)
            add_wall_box(sm, r_orig, r_u, r_n, s_u0, s_u1, w_slat, w_slat + 0.032, zl - 0.035, zl - 0.005, mats["wrought_iron"])
            w_slat += 0.075

        # Triangular Diagonal Steel Wall Gusset Brackets bolted into the masonry piers
        for bu in (fe_u0 + 0.08, fe_u1 - 0.08):
            p_top = local_to_world(r_orig, r_u, r_n, bu, fe_w - 0.06, zl - 0.05)
            p_bot = local_to_world(r_orig, r_u, r_n, bu, -0.02, zl - 0.88)
            sm.add_cylinder(p_bot, p_top, 0.024, mats["wrought_iron"], segments=8)
            add_wall_box(sm, r_orig, r_u, r_n, bu - 0.06, bu + 0.06, -0.02, 0.03, zl - 0.96, zl + 0.04, mats["wrought_iron"])

        # Guardrails (0.98m high) + vertical pickets
        zr = zl + 0.98
        for pu, pw in [(fe_u0 + 0.03, 0.03), (fe_u0 + 0.03, fe_w - 0.03), (fe_u1 - 0.03, fe_w - 0.03), (fe_u1 - 0.03, 0.03)]:
            add_wall_box(sm, r_orig, r_u, r_n, pu - 0.02, pu + 0.02, pw - 0.02, pw + 0.02, zl, zr, mats["wrought_iron"])
        for z_bar in (zl + 0.08, zr - 0.02):
            add_wall_box(sm, r_orig, r_u, r_n, fe_u0, fe_u1, fe_w - 0.04, fe_w - 0.01, z_bar - 0.015, z_bar + 0.015, mats["wrought_iron"])
            add_wall_box(sm, r_orig, r_u, r_n, fe_u0, fe_u0 + 0.03, 0.0, fe_w, z_bar - 0.015, z_bar + 0.015, mats["wrought_iron"])
            add_wall_box(sm, r_orig, r_u, r_n, fe_u1 - 0.03, fe_u1, 0.0, fe_w, z_bar - 0.015, z_bar + 0.015, mats["wrought_iron"])
        pu = fe_u0 + 0.12
        while pu < fe_u1 - 0.08:
            add_wall_box(sm, r_orig, r_u, r_n, pu - 0.008, pu + 0.008, fe_w - 0.03, fe_w - 0.015, zl + 0.08, zr - 0.02, mats["wrought_iron"])
            pu += 0.11

    # Diagonal Steel Channel Stair Flights + Individual Treads + Tubular Handrails between Floors
    for idx in range(len(landing_zs) - 1):
        z_lo = landing_zs[idx]
        z_hi = landing_zs[idx + 1]
        going_right = (idx % 2 == 0)
        u_start = fe_u0 + 0.42 if going_right else fe_u1 - 0.42
        u_end = fe_u1 - 0.42 if going_right else fe_u0 + 0.42

        for w_str in (0.30, 0.84):
            ps0 = local_to_world(r_orig, r_u, r_n, u_start, w_str, z_lo)
            ps1 = local_to_world(r_orig, r_u, r_n, u_end, w_str, z_hi)
            sm.add_cylinder(ps0, ps1, 0.026, mats["wrought_iron"], segments=8)
            # Parallel stair handrail 0.86m above stringer
            sm.add_cylinder(ps0 + Vector((0, 0, 0.86)), ps1 + Vector((0, 0, 0.86)), 0.018, mats["wrought_iron"], segments=8)
            sm.add_cylinder(ps0, ps0 + Vector((0, 0, 0.86)), 0.016, mats["wrought_iron"], segments=8)
            sm.add_cylinder(ps1, ps1 + Vector((0, 0, 0.86)), 0.016, mats["wrought_iron"], segments=8)

        n_steps = 12
        for st in range(1, n_steps):
            t = st / n_steps
            ut = u_start + t * (u_end - u_start)
            zt = z_lo + t * (z_hi - z_lo)
            add_wall_box(sm, r_orig, r_u, r_n, ut - 0.10, ut + 0.10, 0.30, 0.84, zt - 0.015, zt + 0.015, mats["wrought_iron"])

    # Counterbalanced Vertical Drop Ladder on Floor 2 (retracted safely 2.6m above sidewalk!)
    dl_u = fe_u0 + 0.32
    for rail_du in (-0.22, 0.22):
        p0 = local_to_world(r_orig, r_u, r_n, dl_u + rail_du, fe_w + 0.05, 2.75)
        p1 = local_to_world(r_orig, r_u, r_n, dl_u + rail_du, fe_w + 0.05, landing_zs[0] + 1.15)
        sm.add_cylinder(p0, p1, 0.018, mats["wrought_iron"], segments=8)
    z_rung = 2.95
    while z_rung < landing_zs[0] + 0.95:
        pr0 = local_to_world(r_orig, r_u, r_n, dl_u - 0.22, fe_w + 0.05, z_rung)
        pr1 = local_to_world(r_orig, r_u, r_n, dl_u + 0.22, fe_w + 0.05, z_rung)
        sm.add_cylinder(pr0, pr1, 0.012, mats["wrought_iron"], segments=8)
        z_rung += 0.30

    # Gooseneck Roof Access Ladder from Floor 5 Landing up and over the Parapet Coping onto Roof!
    rl_u = fe_u1 - 0.32
    z_top_land = landing_zs[-1]
    for rail_du in (-0.22, 0.22):
        pts_gn = [
            local_to_world(r_orig, r_u, r_n, rl_u + rail_du, 0.20, z_top_land),
            local_to_world(r_orig, r_u, r_n, rl_u + rail_du, 0.68, z_top_land + 0.45),
            local_to_world(r_orig, r_u, r_n, rl_u + rail_du, 0.68, Z_COPING_TOP + 0.85),
            local_to_world(r_orig, r_u, r_n, rl_u + rail_du, 0.25, Z_COPING_TOP + 1.05),
            local_to_world(r_orig, r_u, r_n, rl_u + rail_du, -0.45, Z_COPING_TOP + 0.85),
            local_to_world(r_orig, r_u, r_n, rl_u + rail_du, -0.45, Z_ROOF_DECK),
        ]
        sm.add_pipe_run(pts_gn, 0.019, mats["wrought_iron"], segments=8, elbow_collar=False)
    z_rg = z_top_land + 0.65
    while z_rg < Z_COPING_TOP + 0.70:
        pr0 = local_to_world(r_orig, r_u, r_n, rl_u - 0.22, 0.68, z_rg)
        pr1 = local_to_world(r_orig, r_u, r_n, rl_u + 0.22, 0.68, z_rg)
        sm.add_cylinder(pr0, pr1, 0.012, mats["wrought_iron"], segments=8)
        z_rg += 0.30

    return sm.build_object()


# ---------------------------------------------------------------------------
# 9. Monumental Classical Cornice, Perimeter Parapet Wall & Standing-Seam Coping
# ---------------------------------------------------------------------------
def build_09_cornice_and_parapet(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("09_Main_Cornice_And_Parapet_Crown")

    # Projecting Classical Main Cornice on Street Facades (Front -Y, Chamfer, Right +X) with Exact 135° & 90° Miters!
    cornice_prof = [
        (-0.38, Z_CORNICE_BOT),
        (0.12, Z_CORNICE_BOT),
        (0.16, Z_CORNICE_BOT + 0.14),
        (0.26, Z_CORNICE_BOT + 0.24),
        (0.54, Z_CORNICE_BOT + 0.44),
        (0.60, Z_CORNICE_TOP - 0.08),
        (0.56, Z_CORNICE_TOP),
        (-0.38, Z_CORNICE_TOP),
    ]
    mod_prof = [
        (0.08, Z_CORNICE_BOT + 0.06),
        (0.18, Z_CORNICE_BOT + 0.06),
        (0.32, Z_CORNICE_BOT + 0.22),
        (0.48, Z_CORNICE_BOT + 0.42),
        (0.08, Z_CORNICE_BOT + 0.42),
    ]

    sm.add_mitered_profile(cornice_prof, [V0, V1, V2, V3], mats["limestone_trim"], closed=False, uv_scale=2.0)
    for idx in (0, 1, 2):
        va, vb = WALL_VERTS[idx], WALL_VERTS[(idx + 1) % 5]
        orig, u_d, out_n, wlen = wall_frame(va, vb)
        # Closely spaced carved S-curve Modillion Brackets & Dentil Blocks
        mu = 0.22
        while mu < wlen - 0.22:
            sm.add_prism(mod_prof, orig + u_d * mu, out_n, Vector((0, 0, 1)), u_d, 0.13, mats["limestone_trim"], uv_scale=1.5)
            mu += 0.48

    # Stepped Brick Corbel Cornice on Rear (+Y) & Left (-X) Service Facades with Exact Corner Miters
    rear_prof = [
        (-0.38, Z_CORNICE_BOT),
        (0.08, Z_CORNICE_BOT + 0.18),
        (0.14, Z_CORNICE_TOP - 0.12),
        (0.14, Z_CORNICE_TOP),
        (-0.38, Z_CORNICE_TOP),
    ]
    sm.add_mitered_profile(rear_prof, [V3, V4, V0], mats["brick"], closed=False, uv_scale=1.6)

    # Full-Thickness Perimeter Masonry Parapet Wall (Z = 19.00m .. 20.22m, 380mm thick!)
    # Includes 2 through-parapet stormwater scupper openings on the Rear (+Y) wall!
    for idx in range(5):
        va, vb = WALL_VERTS[idx], WALL_VERTS[(idx + 1) % 5]
        orig, u_d, out_n, wlen = wall_frame(va, vb)
        scupper_ops = [(1.18, 1.52, Z_ROOF_DECK + 0.02, Z_ROOF_DECK + 0.22), (13.68, 14.02, Z_ROOF_DECK + 0.02, Z_ROOF_DECK + 0.22)] if idx == 3 else []
        sm.add_thick_wall_with_openings(va, vb, Z_CORNICE_TOP, Z_PARAPET_TOP, 0.38, scupper_ops, mats["brick"], mats["brick_dark"], mats["coping_zinc"], uv_scale=1.6)

        # Corner stitch post inside parapet wall thickness
        v_prev = WALL_VERTS[(idx - 1) % 5]
        _, _, n_prev, _ = wall_frame(v_prev, va)
        in_dir = -(n_prev + out_n).normalized()
        sm.add_oriented_box(
            Vector((va.x, va.y, 0.5 * (Z_CORNICE_TOP + Z_PARAPET_TOP))) + in_dir * 0.19,
            (0.36, 0.36, Z_PARAPET_TOP - Z_CORNICE_TOP),
            mats["brick"],
        )

        # Raised Standing-Seam Coping Ribs every 1.15m
        su = 0.42
        while su < wlen - 0.35:
            add_wall_box(sm, orig, u_d, out_n, su - 0.014, su + 0.014, -0.435, 0.055, Z_PARAPET_TOP - 0.02, Z_COPING_TOP + 0.022, mats["coping_zinc"])
            su += 1.15

    # Continuous Closed Mitered Preweathered Zinc Parapet Coping Cap (sloped 2% inward toward roof!)
    cop_prof = [
        (-0.43, Z_PARAPET_TOP - 0.05),
        (-0.43, Z_COPING_TOP - 0.015),
        (0.05, Z_COPING_TOP),
        (0.05, Z_PARAPET_TOP - 0.05),
        (0.02, Z_PARAPET_TOP - 0.05),
        (0.02, Z_PARAPET_TOP),
        (-0.40, Z_PARAPET_TOP),
        (-0.40, Z_PARAPET_TOP - 0.05),
    ]
    sm.add_mitered_profile(cop_prof, WALL_VERTS, mats["coping_zinc"], closed=True, uv_scale=1.5)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 10. Engineered SBS Roof Deck, Cant Strips, Walkways & Stair/Elevator Penthouse
# ---------------------------------------------------------------------------
def build_10_roof_and_penthouse(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("10_Roof_Deck_And_Penthouse")

    # Recessed SBS Modified-Bitumen Roof Deck at Z = 19.00m (inset inside parapet walls)
    roof_poly_2d = [
        (-7.24, -6.04),
        (4.86, -6.04),
        (7.24, -3.66),
        (7.24, 6.04),
        (-7.24, 6.04),
    ]
    sm.add_prism(roof_poly_2d, Vector((0, 0, Z_CORNICE_BOT)), Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)), Z_ROOF_DECK - Z_CORNICE_BOT, mats["roof_sbs"], uv_scale=2.0)

    # 45° Perimeter Cant Strips & Galvanized Metal Counter-Flashing along inner parapet walls
    cant_prof = [
        (-0.38, Z_ROOF_DECK),
        (-0.56, Z_ROOF_DECK),
        (-0.38, Z_ROOF_DECK + 0.18),
    ]
    for idx in range(5):
        va, vb = WALL_VERTS[idx], WALL_VERTS[(idx + 1) % 5]
        orig, u_d, out_n, wlen = wall_frame(va, vb)
        sm.add_prism(cant_prof, orig + u_d * 0.38, out_n, Vector((0, 0, 1)), u_d, wlen - 0.76, mats["roof_sbs"], uv_scale=2.0)
        add_wall_box(sm, orig, u_d, out_n, 0.38, wlen - 0.38, -0.40, -0.375, Z_ROOF_DECK + 0.17, Z_ROOF_DECK + 0.28, mats["galv_steel"])

    # Non-Slip Rubber Maintenance Walkway Paver Pads (from Penthouse Door -> RTU-1, RTU-2 & Solar)
    walkway_tiles = []
    for wx in [1.3, 0.5, -0.3, -1.1, -1.9, -2.7, -3.5]:
        walkway_tiles.append((wx, 3.10))
    for wy in [2.3, 1.5, 0.7, -0.1, -0.9, -1.7]:
        walkway_tiles.append((-1.1, wy))
        walkway_tiles.append((1.3, wy))
    for wx, wy in walkway_tiles:
        sm.add_box((wx - 0.36, wy - 0.36, Z_ROOF_DECK), (wx + 0.36, wy + 0.36, Z_ROOF_DECK + 0.026), mats["walkway_pad"], bevel=0.005)

    # Stairwell & Elevator Overrun Penthouse Bulkhead (Aligned over +X Residential Lobby & Core!)
    px0, px1 = 2.15, 6.25
    py0, py1 = 1.55, 5.25
    pz_top = 22.38
    # Brick lower wainscot + Charcoal Standing-Seam Upper Architectural Cladding
    sm.add_box((px0, py0, Z_ROOF_DECK), (px1, py1, Z_ROOF_DECK + 1.05), mats["brick"], bevel=0.012, uv_scale=1.6)
    sm.add_box((px0 + 0.03, py0 + 0.03, Z_ROOF_DECK + 1.05), (px1 - 0.03, py1 - 0.03, pz_top), mats["standing_seam_dark"], bevel=0.010, uv_scale=1.5)

    # Vertical standing-seam batten ribs around penthouse cladding
    rx = px0 + 0.25
    while rx < px1 - 0.15:
        for ry in (py0 + 0.02, py1 - 0.02):
            sm.add_box((rx - 0.012, ry - 0.02, Z_ROOF_DECK + 1.05), (rx + 0.012, ry + 0.02, pz_top), mats["standing_seam_dark"])
        rx += 0.42
    ry = py0 + 0.25
    while ry < py1 - 0.15:
        for rx_s in (px0 + 0.02, px1 - 0.02):
            sm.add_box((rx_s - 0.02, ry - 0.012, Z_ROOF_DECK + 1.05), (rx_s + 0.02, ry + 0.012, pz_top), mats["standing_seam_dark"])
        ry += 0.42

    # Sloped Overhanging Standing-Seam Penthouse Roof + Charcoal Fascia Edge + Standing-Seam Roof Ribs
    roof_prof = [
        (py0 - 0.22, pz_top),
        (py1 + 0.22, pz_top + 0.26),
        (py1 + 0.22, pz_top + 0.40),
        (py0 - 0.22, pz_top + 0.14),
    ]
    sm.add_prism(roof_prof, Vector((px0 - 0.22, 0.0, 0.0)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((1, 0, 0)), (px1 - px0) + 0.44, mats["standing_seam_dark"], uv_scale=1.5)
    # Standing-seam roof ridge ribs on penthouse roof
    prx = px0 - 0.12
    while prx <= px1 + 0.14:
        sm.add_cylinder((prx, py0 - 0.20, pz_top + 0.15), (prx, py1 + 0.20, pz_top + 0.41), 0.014, mats["coping_zinc"], segments=6)
        prx += 0.46
    # Steel maintenance access ladder on +Y side of penthouse bulkhead
    for lx_r in (5.35, 5.75):
        sm.add_cylinder((lx_r, py1 + 0.14, Z_ROOF_DECK), (lx_r, py1 + 0.14, pz_top + 0.72), 0.016, mats["galv_steel"], segments=8)
    lz_r = Z_ROOF_DECK + 0.30
    while lz_r < pz_top + 0.42:
        sm.add_cylinder((5.35, py1 + 0.14, lz_r), (5.75, py1 + 0.14, lz_r), 0.011, mats["galv_steel"], segments=6)
        lz_r += 0.30

    # Hollow-Metal Roof Access Door (on -X face of Penthouse) + Raised Concrete Threshold Step + Vapor Lamp
    dy0, dy1 = 2.65, 3.60
    sm.add_box((px0 - 0.52, dy0 - 0.12, Z_ROOF_DECK), (px0, dy1 + 0.12, Z_ROOF_DECK + 0.18), mats["concrete"], bevel=0.01)
    sm.add_box((px0 - 0.05, dy0, Z_ROOF_DECK + 0.18), (px0 + 0.04, dy1, Z_ROOF_DECK + 2.26), mats["galv_steel"], bevel=0.008)
    sm.add_box((px0 - 0.07, dy0 + 0.06, Z_ROOF_DECK + 0.22), (px0 - 0.03, dy1 - 0.06, Z_ROOF_DECK + 2.20), mats["hvac_cabinet"], bevel=0.006)
    # Lever handle & overhead bulkhead light
    sm.add_cylinder((px0 - 0.11, dy1 - 0.14, Z_ROOF_DECK + 1.12), (px0 - 0.05, dy1 - 0.14, Z_ROOF_DECK + 1.12), 0.016, mats["stainless"], segments=8)
    sm.add_box((px0 - 0.16, 3.12 - 0.10, Z_ROOF_DECK + 2.42), (px0 - 0.02, 3.12 + 0.10, Z_ROOF_DECK + 2.62), mats["warm_light"], bevel=0.008)

    # OSHA Safety Yellow Pipe Guardrail near Fire-Escape Roof Landing (+X edge)
    gx = 6.72
    for gy in (0.60, 1.80, 3.00):
        sm.add_cylinder((gx, gy, Z_ROOF_DECK), (gx, gy, Z_ROOF_DECK + 1.08), 0.024, mats["safety_yellow"], segments=8)
    for gz in (Z_ROOF_DECK + 0.54, Z_ROOF_DECK + 1.06):
        sm.add_cylinder((gx, 0.60, gz), (gx, 3.00, gz), 0.022, mats["safety_yellow"], segments=8)

    # Copper Lightning Arrestor Air Terminals (Lightning Rods) on Penthouse Corners
    for lx, ly in [(px0 - 0.10, py1 + 0.10), (px1 + 0.10, py1 + 0.10)]:
        sm.add_cylinder((lx, ly, pz_top + 0.36), (lx, ly, pz_top + 1.05), 0.012, mats["copper"], segments=8)
        sm.add_cylinder((lx, ly, pz_top + 0.34), (lx, ly, pz_top + 0.44), 0.045, mats["brass"], segments=10)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 11. Rooftop MEP Ecosystem: Packaged RTU HVACs, Ductwork, Exhaust, Vents & Solar
# ---------------------------------------------------------------------------
def build_11_rooftop_mep(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("11_Rooftop_MEP_HVAC_And_Solar")

    def add_packaged_rtu(cx: float, cy: float, sx: float, sy: float, sz: float, n_fans: int, duct_dir_y: float) -> None:
        curb_h = 0.34
        z_cab = Z_ROOF_DECK + curb_h
        # 1) Insulated Galvanized Steel Roof Curb + Counter-flashing skirt
        sm.add_box((cx - sx * 0.47, cy - sy * 0.47, Z_ROOF_DECK), (cx + sx * 0.47, cy + sy * 0.47, z_cab), mats["galv_steel"], bevel=0.008)
        # 2) Ribbed RTU Sheet-Metal Cabinet + Service Access Doors & Piano Hinges
        sm.add_box((cx - sx * 0.50, cy - sy * 0.50, z_cab), (cx + sx * 0.50, cy + sy * 0.50, z_cab + sz), mats["hvac_cabinet"], bevel=0.016)
        # Service panel reliefs & black latches on -Y/+Y faces
        for side_s in (-1.0, 1.0):
            wy = cy + side_s * (sy * 0.50 + 0.012)
            for px_f in (-0.26, 0.18):
                sm.add_box((cx + px_f * sx - 0.24, wy - 0.015, z_cab + 0.14), (cx + px_f * sx + 0.24, wy + 0.015, z_cab + sz - 0.14), mats["galv_steel"], bevel=0.004)
                sm.add_box((cx + px_f * sx + 0.16, wy - 0.025, z_cab + 0.55), (cx + px_f * sx + 0.20, wy + 0.025, z_cab + 0.68), mats["wrought_iron"])

        # Louvered Condenser Coil Intake Grille on -X end
        zl = z_cab + 0.18
        while zl < z_cab + sz - 0.16:
            sm.add_box((cx - sx * 0.515, cy - sy * 0.38, zl), (cx - sx * 0.49, cy + sy * 0.38, zl + 0.035), mats["wrought_iron"])
            zl += 0.075

        # 3) Top Discharge Fan Shrouds + 3D 5-Blade Swept Axial Fans + Concentric Wire Fan Guards!
        fan_r = min(sy * 0.34, (sx / max(n_fans, 1)) * 0.36)
        for fi in range(n_fans):
            fx = cx + ((fi + 0.5) / n_fans - 0.5) * sx * 0.76
            fz = z_cab + sz
            # Shroud ring + dark fan well
            sm.add_cylinder((fx, cy, fz - 0.02), (fx, cy, fz + 0.13), fan_r * 1.06, mats["hvac_cabinet"], segments=18)
            sm.add_cylinder((fx, cy, fz - 0.01), (fx, cy, fz + 0.06), fan_r * 0.94, mats["wrought_iron"], segments=18)
            # Central motor hub + 5 pitched fan blades
            sm.add_cylinder((fx, cy, fz + 0.03), (fx, cy, fz + 0.11), fan_r * 0.22, mats["galv_steel"], segments=12)
            for bi in range(5):
                ang = math.radians(bi * 72.0 + 18.0)
                rot_b = Matrix.Rotation(ang, 3, "Z") @ Matrix.Rotation(math.radians(24.0), 3, "X")
                bc = Vector((fx + math.cos(ang) * fan_r * 0.54, cy + math.sin(ang) * fan_r * 0.54, fz + 0.085))
                sm.add_oriented_box(bc, (fan_r * 0.62, fan_r * 0.22, 0.014), mats["galv_steel"], rot_matrix=rot_b)
            # Wire fan guard crossbars & outer ring
            for ga in (0, 45, 90, 135):
                rad = math.radians(ga)
                dx, dy = math.cos(rad) * fan_r, math.sin(rad) * fan_r
                sm.add_cylinder((fx - dx, cy - dy, fz + 0.135), (fx + dx, cy + dy, fz + 0.135), 0.008, mats["wrought_iron"], segments=6)

        # 4) Local NEMA Electrical Disconnect Switch Box + Conduit Whip
        sm.add_box((cx + sx * 0.50, cy - 0.14, z_cab + 0.42), (cx + sx * 0.58, cy + 0.14, z_cab + 0.78), mats["galv_steel"], bevel=0.005)
        sm.add_pipe_run(
            [(cx + sx * 0.54, cy, z_cab + 0.42), (cx + sx * 0.54, cy, Z_ROOF_DECK + 0.08), (cx + sx * 0.72, cy, Z_ROOF_DECK + 0.08), (cx + sx * 0.72, cy, Z_ROOF_DECK)],
            0.018,
            mats["galv_steel"],
            segments=8,
        )

        # 5) External Insulated Supply & Return Sheet-Metal Rectangular Ductwork + TDC Flanges!
        for d_off_x, dw, dh in [(-0.24 * sx, 0.52, 0.44), (0.24 * sx, 0.46, 0.40)]:
            dx_c = cx + d_off_x
            dy_start = cy + duct_dir_y * (sy * 0.50)
            dy_elbow = cy + duct_dir_y * (sy * 0.50 + 0.95)
            dz_mid = z_cab + sz * 0.58
            y0, y1 = min(dy_start, dy_elbow), max(dy_start, dy_elbow)
            # Horizontal run
            sm.add_box((dx_c - dw * 0.5, y0, dz_mid - dh * 0.5), (dx_c + dw * 0.5, y1 + dw * 0.35, dz_mid + dh * 0.5), mats["galv_steel"], bevel=0.008)
            # Vertical drop into curbed roof penetration
            sm.add_box((dx_c - dw * 0.5, dy_elbow - dw * 0.45, Z_ROOF_DECK + 0.22), (dx_c + dw * 0.5, dy_elbow + dw * 0.45, dz_mid + dh * 0.5), mats["galv_steel"], bevel=0.008)
            # Roof duct curb
            sm.add_box((dx_c - dw * 0.58, dy_elbow - dw * 0.55, Z_ROOF_DECK), (dx_c + dw * 0.58, dy_elbow + dw * 0.55, Z_ROOF_DECK + 0.24), mats["coping_zinc"], bevel=0.006)
            # Standing TDC duct joint flanges
            for fz_j in (Z_ROOF_DECK + 0.52, dz_mid - dh * 0.5):
                sm.add_box((dx_c - dw * 0.54, dy_elbow - dw * 0.49, fz_j - 0.018), (dx_c + dw * 0.54, dy_elbow + dw * 0.49, fz_j + 0.018), mats["galv_steel"])

    # Build RTU-1 (Main Commercial Unit) & RTU-2 (Residential Corridor Make-Up Air Unit)
    add_packaged_rtu(cx=-3.65, cy=1.45, sx=2.65, sy=1.68, sz=1.32, n_fans=2, duct_dir_y=1.0)
    add_packaged_rtu(cx=0.15, cy=-1.85, sx=2.05, sy=1.44, sz=1.16, n_fans=1, duct_dir_y=1.0)

    # Commercial Bistro Kitchen Spun-Aluminum Upblast Mushroom Exhaust Fan
    kx, ky = -5.45, -1.65
    sm.add_box((kx - 0.42, ky - 0.42, Z_ROOF_DECK), (kx + 0.42, ky + 0.42, Z_ROOF_DECK + 0.44), mats["galv_steel"], bevel=0.008)
    sm.add_cylinder((kx, ky, Z_ROOF_DECK + 0.44), (kx, ky, Z_ROOF_DECK + 0.92), 0.48, mats["stainless"], segments=18)
    sm.add_cylinder((kx, ky, Z_ROOF_DECK + 0.88), (kx, ky, Z_ROOF_DECK + 1.04), 0.54, mats["galv_steel"], segments=18)

    # Cast-Iron Plumbing Soil Vent Stacks (with stepped EPDM rubber boots!) & Cast-Iron Dome Roof Drains
    for vx, vy in [(-6.10, 4.40), (-1.95, 4.65), (0.85, 4.75), (5.20, -2.40)]:
        sm.add_cylinder((vx, vy, Z_ROOF_DECK), (vx, vy, Z_ROOF_DECK + 0.14), 0.14, mats["walkway_pad"], segments=12)
        sm.add_cylinder((vx, vy, Z_ROOF_DECK + 0.10), (vx, vy, Z_ROOF_DECK + 0.92), 0.058, mats["wrought_iron"], segments=12)

    for dx, dy in [(-5.80, 5.20), (0.0, 5.20), (6.10, -2.90)]:
        sm.add_cylinder((dx, dy, Z_ROOF_DECK), (dx, dy, Z_ROOF_DECK + 0.04), 0.24, mats["wrought_iron"], segments=14)
        sm.add_cylinder((dx, dy, Z_ROOF_DECK + 0.04), (dx, dy, Z_ROOF_DECK + 0.14), 0.15, mats["cast_iron_tactile"], segments=12)

    # Tilted Rooftop Solar PV Array (6 Monocrystalline Panels facing South -Y at +22° tilt!)
    tilt_m = Matrix.Rotation(math.radians(22.0), 3, "X")
    for row_y in (-4.55, -3.25):
        # Aluminum ballast racking rails & rear legs
        sm.add_box((-5.95, row_y - 0.52, Z_ROOF_DECK), (-0.85, row_y + 0.52, Z_ROOF_DECK + 0.06), mats["walkway_pad"])
        for lx in (-5.65, -3.40, -1.15):
            sm.add_cylinder((lx, row_y - 0.42, Z_ROOF_DECK + 0.05), (lx, row_y - 0.42, Z_ROOF_DECK + 0.22), 0.022, mats["galv_steel"], segments=8)
            sm.add_cylinder((lx, row_y + 0.42, Z_ROOF_DECK + 0.05), (lx, row_y + 0.42, Z_ROOF_DECK + 0.56), 0.022, mats["galv_steel"], segments=8)
        for pi, px in enumerate([-5.08, -3.40, -1.72]):
            pc = Vector((px, row_y, Z_ROOF_DECK + 0.39))
            sm.add_oriented_box(pc, (1.58, 0.98, 0.042), mats["stainless"], rot_matrix=tilt_m, bevel=0.004)
            sm.add_oriented_box(pc + tilt_m @ Vector((0, 0, 0.014)), (1.51, 0.91, 0.024), mats["solar_pv"], rot_matrix=tilt_m, fit_uv_top=True)

    # Non-Penetrating Ballasted Telecom / Cellular Sector Sled (-X/+Y roof zone)
    tx, ty = -5.55, 3.85
    sm.add_box((tx - 0.85, ty - 0.85, Z_ROOF_DECK), (tx + 0.85, ty + 0.85, Z_ROOF_DECK + 0.12), mats["concrete"], bevel=0.01)
    sm.add_cylinder((tx, ty, Z_ROOF_DECK + 0.12), (tx, ty, Z_ROOF_DECK + 2.85), 0.065, mats["galv_steel"], segments=12)
    # 3 RF sector panel antennas + 1 microwave backhaul drum
    for sa_deg in (30, 150, 270):
        ang = math.radians(sa_deg)
        ac = Vector((tx + 0.34 * math.cos(ang), ty + 0.34 * math.sin(ang), Z_ROOF_DECK + 2.25))
        sm.add_cylinder((tx, ty, Z_ROOF_DECK + 2.25), ac, 0.022, mats["galv_steel"], segments=8)
        sm.add_oriented_box(ac, (0.26, 0.12, 1.18), mats["window_sash_cream"], yaw=ang + math.pi * 0.5, bevel=0.01)
    sm.add_cylinder((tx + 0.12, ty - 0.28, Z_ROOF_DECK + 1.45), (tx + 0.36, ty - 0.52, Z_ROOF_DECK + 1.45), 0.28, mats["window_sash_cream"], segments=16)

    return sm.build_object()


# ---------------------------------------------------------------------------
# 12. Rear & Side Alley Utilities: Downspouts, FDC, Meters, Mini-Splits & Dumpsters
# ---------------------------------------------------------------------------
def build_12_rear_utilities(mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    sm = SubsystemMesh("12_Rear_Alley_Utilities_And_Drainage")

    b_orig, b_u, b_n, b_len = wall_frame(V3, V4)  # Rear (+Y)
    l_orig, l_u, l_n, l_len = wall_frame(V4, V0)  # Left (-X)

    # 1) Stormwater Scuppers -> Collector Leader Heads -> Full-Height Strapped Downspouts -> Cast-Iron Boots!
    def add_rainwater_downspout(orig: Vector, u_d: Vector, out_n: Vector, u_pos: float, has_scupper: bool) -> None:
        if has_scupper:
            # Sheet-metal scupper chute protruding through parapet
            add_wall_box(sm, orig, u_d, out_n, u_pos - 0.16, u_pos + 0.16, -0.40, 0.16, Z_ROOF_DECK + 0.01, Z_ROOF_DECK + 0.18, mats["galv_steel"], bevel=0.005)
        # Tapered Collector Leader Head (Box Hopper)
        lh_z0, lh_z1 = Z_CORNICE_BOT - 0.08, Z_ROOF_DECK - 0.02
        add_wall_box(sm, orig, u_d, out_n, u_pos - 0.22, u_pos + 0.22, 0.02, 0.28, lh_z0 + 0.16, lh_z1, mats["galv_steel"], bevel=0.008)
        add_wall_box(sm, orig, u_d, out_n, u_pos - 0.13, u_pos + 0.13, 0.02, 0.19, lh_z0, lh_z0 + 0.16, mats["galv_steel"], bevel=0.006)

        # Full-height 120mm downspout with swan-neck S-offsets over stringcourses
        pts_ds = [
            local_to_world(orig, u_d, out_n, u_pos, 0.11, lh_z0),
            local_to_world(orig, u_d, out_n, u_pos, 0.11, Z_F5_BAND_TOP + 0.14),
            local_to_world(orig, u_d, out_n, u_pos, 0.21, Z_F5_BAND_TOP + 0.02),
            local_to_world(orig, u_d, out_n, u_pos, 0.21, Z_F5_BAND_BOT - 0.02),
            local_to_world(orig, u_d, out_n, u_pos, 0.11, Z_F5_BAND_BOT - 0.14),
            local_to_world(orig, u_d, out_n, u_pos, 0.11, Z_BELT_TOP + 0.14),
            local_to_world(orig, u_d, out_n, u_pos, 0.16, Z_BELT_TOP + 0.02),
            local_to_world(orig, u_d, out_n, u_pos, 0.16, 4.50),
            local_to_world(orig, u_d, out_n, u_pos, 0.11, 4.35),
            local_to_world(orig, u_d, out_n, u_pos, 0.11, 1.35),
        ]
        sm.add_pipe_run(pts_ds, 0.058, mats["galv_steel"], segments=12)

        # Heavy Cast-Iron Base Boot + Concrete Splash Block at Sidewalk
        p_boot_top = local_to_world(orig, u_d, out_n, u_pos, 0.11, 1.38)
        p_boot_bot = local_to_world(orig, u_d, out_n, u_pos, 0.11, SIDEWALK_Z + 0.12)
        p_spout = local_to_world(orig, u_d, out_n, u_pos, 0.28, SIDEWALK_Z + 0.06)
        sm.add_cylinder(p_boot_bot, p_boot_top, 0.072, mats["wrought_iron"], segments=12)
        sm.add_cylinder(p_boot_bot, p_spout, 0.066, mats["wrought_iron"], segments=12)
        add_wall_box(sm, orig, u_d, out_n, u_pos - 0.18, u_pos + 0.18, 0.06, 0.56, SIDEWALK_Z, SIDEWALK_Z + 0.055, mats["concrete"], bevel=0.008)

        # Wall-mounted steel pipe straps every ~2.4m
        z_st = 2.20
        while z_st < Z_CORNICE_BOT - 0.50:
            if not (4.30 <= z_st <= 5.20 or 15.00 <= z_st <= 15.50):
                add_wall_box(sm, orig, u_d, out_n, u_pos - 0.14, u_pos + 0.14, 0.0, 0.18, z_st - 0.022, z_st + 0.022, mats["wrought_iron"])
            z_st += 2.40

    add_rainwater_downspout(b_orig, b_u, b_n, 1.35, has_scupper=True)
    add_rainwater_downspout(b_orig, b_u, b_n, 13.85, has_scupper=True)
    add_rainwater_downspout(l_orig, l_u, l_n, 11.40, has_scupper=False)

    # 2) Fire Protection Cluster on Rear (+Y): Brass Siamese FDC Y-Valve + Red Sign + Fire Alarm Bell
    fu = 2.55
    p_fdc_wall = local_to_world(b_orig, b_u, b_n, fu, 0.0, 1.02)
    p_fdc_mid = local_to_world(b_orig, b_u, b_n, fu, 0.22, 1.02)
    sm.add_cylinder(p_fdc_wall, p_fdc_wall + b_n * 0.04, 0.14, mats["brass"], segments=14)
    sm.add_cylinder(p_fdc_wall, p_fdc_mid, 0.062, mats["brass"], segments=12)
    for du_inlet in (-0.11, 0.11):
        p_in = local_to_world(b_orig, b_u, b_n, fu + du_inlet, 0.34, 0.98)
        sm.add_cylinder(p_fdc_mid, p_in, 0.048, mats["brass"], segments=12)
        sm.add_cylinder(p_in, p_in + b_n * 0.035, 0.060, mats["fire_red"], segments=12)
    # Enameled red "AUTO SPKR / FIRE DEPT CONNECTION" sign + Red Fire Alarm Gong Bell
    add_wall_box(sm, b_orig, b_u, b_n, fu - 0.26, fu + 0.26, 0.01, 0.035, 1.32, 1.58, mats["sign_fdc"], fit_uv_front=True)
    p_bell = local_to_world(b_orig, b_u, b_n, fu, 0.06, 2.35)
    sm.add_cylinder(p_bell - b_n * 0.04, p_bell + b_n * 0.04, 0.13, mats["fire_red"], segments=14)

    # 3) Rear Hollow-Metal Service Exit Door + Concrete Stoop + Handrail + Cage Light + CCTV Camera
    du0, du1 = 3.85, 5.05
    add_wall_box(sm, b_orig, b_u, b_n, du0 - 0.18, du1 + 0.18, 0.0, 0.92, SIDEWALK_Z, SIDEWALK_Z + 0.16, mats["concrete"], bevel=0.01)
    # Pipe handrail on stoop
    sm.add_pipe_run(
        [
            local_to_world(b_orig, b_u, b_n, du0 - 0.12, 0.86, SIDEWALK_Z + 0.16),
            local_to_world(b_orig, b_u, b_n, du0 - 0.12, 0.86, SIDEWALK_Z + 1.04),
            local_to_world(b_orig, b_u, b_n, du0 - 0.12, 0.04, SIDEWALK_Z + 1.04),
        ],
        0.020,
        mats["galv_steel"],
        segments=8,
    )
    add_wall_box(sm, b_orig, b_u, b_n, du0, du1, -0.18, -0.10, SIDEWALK_Z + 0.16, 2.58, mats["galv_steel"], bevel=0.006)
    add_wall_box(sm, b_orig, b_u, b_n, du0 + 0.05, du1 - 0.05, -0.14, -0.09, SIDEWALK_Z + 0.18, 2.53, mats["hvac_cabinet"], bevel=0.005)
    # Exhaust louver in lower door + panic handle + overhead security lamp + CCTV camera
    add_wall_box(sm, b_orig, b_u, b_n, du0 + 0.22, du1 - 0.22, -0.095, -0.075, SIDEWALK_Z + 0.34, SIDEWALK_Z + 0.78, mats["wrought_iron"])
    add_wall_box(sm, b_orig, b_u, b_n, 4.30, 4.60, 0.01, 0.16, 2.74, 2.94, mats["warm_light"], bevel=0.008)
    # CCTV Bullet Camera aimed down the alley
    p_cam0 = local_to_world(b_orig, b_u, b_n, 5.38, 0.04, 3.25)
    p_cam1 = local_to_world(b_orig, b_u, b_n, 5.56, 0.28, 3.12)
    sm.add_cylinder(p_cam0, p_cam1, 0.042, mats["window_sash_cream"], segments=10)
    sm.add_cylinder(p_cam1 - (p_cam1 - p_cam0).normalized() * 0.03, p_cam1 + (p_cam1 - p_cam0).normalized() * 0.01, 0.036, mats["wrought_iron"], segments=10)

    # 4) Electric 3-Gang Smart Meter Bank + Service Conduit Mast + Gas Meter + Yellow Steel Bollards!
    eu = 8.10
    add_wall_box(sm, b_orig, b_u, b_n, eu - 0.72, eu + 0.72, 0.01, 0.18, 1.18, 1.78, mats["galv_steel"], bevel=0.008)
    for mi in (-0.44, 0.0, 0.44):
        pm = local_to_world(b_orig, b_u, b_n, eu + mi, 0.18, 1.50)
        sm.add_cylinder(pm, pm + b_n * 0.09, 0.105, mats["glass_frosted"], segments=14)
        sm.add_cylinder(pm - b_n * 0.01, pm + b_n * 0.02, 0.12, mats["wrought_iron"], segments=14)
    # Main electrical disconnect box & rigid galvanized riser mast up to Z = 6.2m weatherhead
    add_wall_box(sm, b_orig, b_u, b_n, eu + 0.80, eu + 1.32, 0.01, 0.24, 0.95, 1.88, mats["galv_steel"], bevel=0.008)
    sm.add_pipe_run(
        [
            local_to_world(b_orig, b_u, b_n, eu + 1.06, 0.14, 1.88),
            local_to_world(b_orig, b_u, b_n, eu + 1.06, 0.22, 5.15),
            local_to_world(b_orig, b_u, b_n, eu + 1.06, 0.22, 6.45),
            local_to_world(b_orig, b_u, b_n, eu + 1.06, 0.34, 6.32),
        ],
        0.034,
        mats["galv_steel"],
        segments=10,
    )

    # Natural Gas Diaphragm Meter + Pressure Regulator + Yellow Concrete-Filled Bollards
    gu_m = 10.25
    add_wall_box(sm, b_orig, b_u, b_n, gu_m - 0.24, gu_m + 0.24, 0.12, 0.42, 0.55, 1.02, mats["galv_steel"], bevel=0.012)
    sm.add_pipe_run(
        [
            local_to_world(b_orig, b_u, b_n, gu_m - 0.15, 0.26, SIDEWALK_Z),
            local_to_world(b_orig, b_u, b_n, gu_m - 0.15, 0.26, 1.24),
            local_to_world(b_orig, b_u, b_n, gu_m, 0.26, 1.24),
            local_to_world(b_orig, b_u, b_n, gu_m, 0.26, 1.02),
        ],
        0.024,
        mats["galv_steel"],
        segments=8,
    )
    sm.add_cylinder(
        local_to_world(b_orig, b_u, b_n, gu_m - 0.15, 0.22, 0.88),
        local_to_world(b_orig, b_u, b_n, gu_m - 0.15, 0.34, 0.88),
        0.075,
        mats["fire_red"],
        segments=12,
    )
    for bol_u in (9.72, 10.78):
        pb = local_to_world(b_orig, b_u, b_n, bol_u, 0.68, SIDEWALK_Z)
        sm.add_cylinder(pb, pb + Vector((0, 0, 1.05)), 0.082, mats["safety_yellow"], segments=12)

    # 5) Staggered Wall-Mounted Mini-Split AC Outdoor Condenser Units + Refrigerant Line-Set Covers
    for ms_u, ms_z in [(3.75, 6.20), (7.60, 9.60), (11.30, 13.00)]:
        # Galvanized steel L-brackets
        for bu in (ms_u - 0.34, ms_u + 0.34):
            add_wall_box(sm, b_orig, b_u, b_n, bu - 0.02, bu + 0.02, 0.0, 0.44, ms_z - 0.04, ms_z, mats["galv_steel"])
            add_wall_box(sm, b_orig, b_u, b_n, bu - 0.02, bu + 0.02, 0.0, 0.04, ms_z - 0.38, ms_z, mats["galv_steel"])
        # White/cream condenser body + dark fan grille + PVC refrigerant line-hide cover
        add_wall_box(sm, b_orig, b_u, b_n, ms_u - 0.44, ms_u + 0.44, 0.08, 0.42, ms_z, ms_z + 0.62, mats["window_sash_cream"], bevel=0.012)
        pf = local_to_world(b_orig, b_u, b_n, ms_u - 0.12, 0.42, ms_z + 0.31)
        sm.add_cylinder(pf - b_n * 0.01, pf + b_n * 0.02, 0.22, mats["wrought_iron"], segments=14)
        add_wall_box(sm, b_orig, b_u, b_n, ms_u + 0.44, ms_u + 0.52, 0.01, 0.075, ms_z + 0.12, ms_z + 1.15, mats["window_sash_cream"], bevel=0.005)

    # 6) Commercial Wheeled Refuse & Recycling Dumpsters in Rear Alley Bay
    for d_u, body_mat in [(11.95, mats["hdpe_green"]), (13.05, mats["hdpe_blue"])]:
        add_wall_box(sm, b_orig, b_u, b_n, d_u - 0.46, d_u + 0.46, 0.18, 0.96, SIDEWALK_Z + 0.10, SIDEWALK_Z + 1.12, body_mat, bevel=0.015)
        add_wall_box(sm, b_orig, b_u, b_n, d_u - 0.49, d_u + 0.49, 0.15, 0.99, SIDEWALK_Z + 1.10, SIDEWALK_Z + 1.22, mats["wrought_iron"], bevel=0.012)
        for wu in (d_u - 0.36, d_u + 0.36):
            for ww in (0.28, 0.86):
                pw = local_to_world(b_orig, b_u, b_n, wu, ww, SIDEWALK_Z)
                sm.add_cylinder(pw, pw + Vector((0, 0, 0.11)), 0.055, mats["wrought_iron"], segments=10)

    # 7) Rear Ground-Floor Service & Kitchen Windows with Frosted Wired Glass, Stone Sills & Security Bars!
    for su0, su1, sz0, sz1 in [(5.85, 7.15, 1.55, 3.15), (11.80, 13.40, 1.85, 3.15)]:
        add_wall_box(sm, b_orig, b_u, b_n, su0 - 0.05, su1 + 0.05, -0.22, 0.08, sz0 - 0.08, sz0 + 0.01, mats["limestone_trim"], bevel=0.008)
        add_wall_box(sm, b_orig, b_u, b_n, su0, su1, -0.20, -0.13, sz0, sz1, mats["wrought_iron"], bevel=0.004)
        add_wall_box(sm, b_orig, b_u, b_n, su0 + 0.05, su1 - 0.05, -0.175, -0.155, sz0 + 0.05, sz1 - 0.05, mats["glass_frosted"])
        # Horizontal & vertical wrought-iron security grille bars
        bu = su0 + 0.18
        while bu < su1 - 0.12:
            p0 = local_to_world(b_orig, b_u, b_n, bu, -0.05, sz0 + 0.02)
            p1 = local_to_world(b_orig, b_u, b_n, bu, -0.05, sz1 - 0.02)
            sm.add_cylinder(p0, p1, 0.009, mats["wrought_iron"], segments=6)
            bu += 0.18
        for bz in (sz0 + 0.35, sz1 - 0.35):
            add_wall_box(sm, b_orig, b_u, b_n, su0 + 0.02, su1 - 0.02, -0.065, -0.035, bz - 0.012, bz + 0.012, mats["wrought_iron"])

    # 8) Mechanical Intake & Exhaust Anodized Louvers on Left (-X) Side Elevation
    for lu0, lu1 in [(2.40, 4.10), (8.20, 9.70)]:
        add_wall_box(sm, l_orig, l_u, l_n, lu0 - 0.04, lu1 + 0.04, -0.22, 0.03, 2.26, 3.49, mats["bronze_anodized"], bevel=0.006)
        zl = 2.34
        while zl < 3.42:
            add_wall_box(sm, l_orig, l_u, l_n, lu0 + 0.04, lu1 - 0.04, -0.14, 0.01, zl, zl + 0.035, mats["galv_steel"])
            zl += 0.085

    return sm.build_object()


# ---------------------------------------------------------------------------
# Optional Scene Sun + Sky Lighting (When Rendered in `--mode scene` or Opened in Blender)
# ---------------------------------------------------------------------------
def build_architectural_lighting() -> None:
    scene = bpy.context.scene

    # Calibrated Physical Nishita Sky for natural sky fill/reflections + clean architectural studio backdrop
    world = bpy.data.worlds.new("Mercer_Architectural_Sky")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")

    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(32.0)
    sky.sun_rotation = math.radians(52.0)
    sky.air_density = 1.25
    sky.dust_density = 1.15

    bg_sky = nt.nodes.new("ShaderNodeBackground")
    bg_sky.inputs["Strength"].default_value = 0.105  # Calibrated for EV 0 Filmic exposure!

    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.105, 0.118, 0.138, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")

    nt.links.new(sky.outputs["Color"], bg_sky.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_sky.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    scene.world = world

    # Crisp Golden-Afternoon Directional Sun Key Light casting raking shadows across cornices & reveals
    sun_data = bpy.data.lights.new("Arch_Sun_Key", type="SUN")
    sun_data.energy = 2.45
    sun_data.color = (1.0, 0.92, 0.80)
    sun_data.angle = math.radians(1.2)
    sun_obj = bpy.data.objects.new("Arch_Sun_Key", sun_data)
    sun_obj.location = (20.0, -18.0, 26.0)
    sun_obj.rotation_euler = (math.radians(56.0), math.radians(16.0), math.radians(48.0))
    scene.collection.objects.link(sun_obj)

    # Direct-Sampled Warm Interior Area Lights for Ground-Floor Retail & Corner Vestibule
    interior_lights = [
        ("Light_Bistro_West", (-3.8, -3.8, 4.10), 220.0, 5.5, 3.0),
        ("Light_Bistro_East", (2.2, -3.8, 4.10), 220.0, 4.8, 3.0),
        ("Light_Atelier_Books", (5.4, 0.8, 4.10), 200.0, 3.0, 5.5),
        ("Light_Lobby_142", (5.6, 4.8, 3.95), 140.0, 2.2, 2.2),
    ]
    for lname, loc, watts, sx_l, sy_l in interior_lights:
        ldata = bpy.data.lights.new(lname, type="AREA")
        ldata.energy = watts
        ldata.color = (1.0, 0.84, 0.58)
        ldata.shape = "RECTANGLE"
        ldata.size = sx_l
        ldata.size_y = sy_l
        lobj = bpy.data.objects.new(lname, ldata)
        lobj.location = loc
        scene.collection.objects.link(lobj)


def build_mercer_exchange() -> list[bpy.types.Object]:
    clear_scene()
    tex_dir = ensure_all_textures(THIS_DIR / "textures")
    mats = build_materials(tex_dir)
    win_specs = get_upper_facade_openings()

    built_objs = [
        build_01_site_streetscape(mats),
        build_02_ground_plinth(mats),
        build_03_storefronts_and_entries(mats),
        build_04_upper_brick_shaft(mats, win_specs),
        build_05_window_assemblies(mats, win_specs),
        build_06_interior_rooms(mats),
        build_07_balconies_and_planters(mats),
        build_08_fire_escape(mats),
        build_09_cornice_and_parapet(mats),
        build_10_roof_and_penthouse(mats),
        build_11_rooftop_mep(mats),
        build_12_rear_utilities(mats),
    ]

    # Ensure positive applied scales across all objects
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
    build_mercer_exchange()

    # Optional standalone CLI export flags:
    # blender -b -P buildings/bldg_01_mercer_exchange.py -- --export-blend exports/bldg_01.blend --export-glb exports/bldg_01.glb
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
