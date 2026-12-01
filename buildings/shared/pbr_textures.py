"""Procedural Physically-Based (PBR) Architectural Texture & Signage Generator.

Generates seamless metric-calibrated BaseColor, Tangent-Space OpenGL Normal, and
Roughness maps + high-DPI architectural signage plates using NumPy and Pillow.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _fbm_tileable(h: int, w: int, octaves: list[tuple[int, int, float]], seed: int) -> np.ndarray:
    """Fast tileable multi-octave frequency-domain value/bandlimited noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]

    for fy, fx, amp in octaves:
        grid = rng.uniform(-1.0, 1.0, size=(fy, fx)).astype(np.float32)
        gy = yy * fy
        gx = xx * fx
        iy0 = np.floor(gy).astype(np.int32) % fy
        ix0 = np.floor(gx).astype(np.int32) % fx
        iy1 = (iy0 + 1) % fy
        ix1 = (ix0 + 1) % fx
        ty = gy - np.floor(gy)
        tx = gx - np.floor(gx)
        # Quintic smoothstep
        uy = ty * ty * ty * (ty * (ty * 6.0 - 15.0) + 10.0)
        ux = tx * tx * tx * (tx * (tx * 6.0 - 15.0) + 10.0)

        c00 = grid[iy0, ix0]
        c10 = grid[iy0, ix1]
        c01 = grid[iy1, ix0]
        c11 = grid[iy1, ix1]
        val = (c00 * (1.0 - ux) + c10 * ux) * (1.0 - uy) + (c01 * (1.0 - ux) + c11 * ux) * uy
        acc += val * amp

    mn, mx = float(acc.min()), float(acc.max())
    if mx - mn > 1e-6:
        acc = (acc - mn) / (mx - mn)
    return acc


def _height_to_normal(height: np.ndarray, strength: float = 3.0) -> np.ndarray:
    """Convert a [0, 1] tileable heightfield into an 8-bit RGB OpenGL tangent-space normal map."""
    dy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    dx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    nx = -dx * strength
    ny = dy * strength  # OpenGL +Y up in UV space (row 0 is top, so +V is -row)
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack(
        [
            (nx * inv_len * 0.5 + 0.5) * 255.0,
            (ny * inv_len * 0.5 + 0.5) * 255.0,
            (nz * inv_len * 0.5 + 0.5) * 255.0,
        ],
        axis=-1,
    )
    return np.clip(rgb, 0, 255).astype(np.uint8)


def _save_rgb(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(path, optimize=False)


def _save_gray(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="L").save(path, optimize=False)


def generate_brick_pbr(out_dir: Path) -> None:
    """1024x1024 heritage running/Flemish-accent red-terracotta brick (1 UV = 1.60m x 1.60m)."""
    h, w = 1024, 1024
    courses = 21        # 1.60m / 21 = 76.2mm per brick course
    cols = 7            # 1.60m / 7 = 228.5mm per stretcher + mortar

    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]

    macro = _fbm_tileable(h, w, [(4, 4, 0.55), (9, 9, 0.30), (20, 20, 0.15)], seed=101)
    grain = _fbm_tileable(h, w, [(48, 48, 0.5), (112, 112, 0.35), (240, 240, 0.15)], seed=102)
    warp = (_fbm_tileable(h, w, [(16, 16, 0.7), (40, 40, 0.3)], seed=103) - 0.5) * 0.0035

    cy = (yy + warp * 0.5) * courses
    row_idx = np.floor(cy).astype(np.int32) % courses
    fy = cy - np.floor(cy)

    # Every 6th course uses double-density header bricks (classic American/Flemish bond tie course)
    is_header_row = (row_idx % 6) == 0
    eff_cols = np.where(is_header_row, cols * 2, cols)
    row_shift = np.where((row_idx % 2) == 1, 0.5, 0.0)

    cx = (xx + warp) * eff_cols + row_shift
    col_idx = np.floor(cx).astype(np.int32) % (cols * 2)
    fx = cx - np.floor(cx)

    # Mortar thickness: ~10mm vertical/horizontal
    my = 0.13 / 2.0  # 13% of 76mm = 10mm mortar bed
    mx = np.where(is_header_row, 0.09 / 2.0, 0.045 / 2.0)

    dist_y = np.minimum(fy, 1.0 - fy)
    dist_x = np.minimum(fx, 1.0 - fx)

    # Smooth beveled brick edge into concave mortar joint
    edge_y = np.clip((dist_y - my) / 0.032, 0.0, 1.0)
    edge_x = np.clip((dist_x - mx) / 0.022, 0.0, 1.0)
    brick_mask = edge_y * edge_x
    brick_mask = brick_mask * brick_mask * (3.0 - 2.0 * brick_mask)

    # Deterministic per-brick hash
    rng = np.random.default_rng(2026)
    brick_lut_val = rng.uniform(0.0, 1.0, size=(courses, cols * 2)).astype(np.float32)
    brick_lut_hue = rng.uniform(-1.0, 1.0, size=(courses, cols * 2)).astype(np.float32)
    brick_lut_tilt = rng.uniform(-0.08, 0.08, size=(courses, cols * 2)).astype(np.float32)

    b_val = brick_lut_val[row_idx, col_idx]
    b_hue = brick_lut_hue[row_idx, col_idx]
    b_tilt = brick_lut_tilt[row_idx, col_idx]

    # Occasional kiln-darkened clinker bricks (~9% of bricks)
    clinker = (b_val > 0.90).astype(np.float32)

    # Base terracotta palette (linear-friendly sRGB values)
    r_brick = 152.0 + b_hue * 18.0 + (b_val - 0.5) * 34.0 - clinker * 52.0
    g_brick = 74.0 + b_hue * 7.0 + (b_val - 0.5) * 22.0 - clinker * 28.0
    b_brick = 56.0 + b_hue * 5.0 + (b_val - 0.5) * 16.0 - clinker * 18.0

    # Add fine clay pitting, subtle soot/weathering & lime efflorescence
    weather = (macro - 0.5) * 24.0 + (grain - 0.5) * 18.0
    r_brick += weather
    g_brick += weather * 0.72
    b_brick += weather * 0.62

    # Sandy warm lime mortar
    mortar_noise = (grain - 0.5) * 26.0 + (macro - 0.5) * 18.0
    r_mort = 186.0 + mortar_noise
    g_mort = 176.0 + mortar_noise * 0.95
    b_mort = 160.0 + mortar_noise * 0.90

    albedo = np.stack(
        [
            r_mort * (1.0 - brick_mask) + r_brick * brick_mask,
            g_mort * (1.0 - brick_mask) + g_brick * brick_mask,
            b_mort * (1.0 - brick_mask) + b_brick * brick_mask,
        ],
        axis=-1,
    )

    # Physical heightfield: concave mortar + raised brick + slight brick tilt + clay pitting
    concave_mortar = -0.35 * (1.0 - brick_mask)
    brick_relief = brick_mask * (0.62 + b_tilt * (fy - 0.5) + (grain - 0.5) * 0.16)
    height = np.clip(0.35 + concave_mortar + brick_relief, 0.0, 1.0)
    normal = _height_to_normal(height, strength=5.5)

    rough = (0.93 * (1.0 - brick_mask) + (0.76 + (1.0 - b_val) * 0.09 - clinker * 0.10) * brick_mask)
    rough += (grain - 0.5) * 0.07

    _save_rgb(albedo, out_dir / "brick_heritage_albedo.png")
    _save_rgb(normal, out_dir / "brick_heritage_normal.png")
    _save_gray(rough, out_dir / "brick_heritage_roughness.png")


def generate_limestone_pbr(out_dir: Path) -> None:
    """1024x1024 dressed Indiana limestone ashlar (1 UV = 2.40m x 2.40m)."""
    h, w = 1024, 1024
    courses = 6   # 400mm course height
    cols = 4      # 600mm block length

    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]

    bedding = _fbm_tileable(h, w, [(24, 4, 0.55), (60, 8, 0.30), (120, 16, 0.15)], seed=201)
    fleck = _fbm_tileable(h, w, [(80, 80, 0.5), (200, 200, 0.5)], seed=202)
    macro = _fbm_tileable(h, w, [(4, 4, 0.6), (10, 10, 0.4)], seed=203)

    cy = yy * courses
    r_idx = np.floor(cy).astype(np.int32) % courses
    fy = cy - np.floor(cy)

    cx = xx * cols + np.where((r_idx % 2) == 1, 0.5, 0.0)
    c_idx = np.floor(cx).astype(np.int32) % cols
    fx = cx - np.floor(cx)

    dist_y = np.minimum(fy, 1.0 - fy)
    dist_x = np.minimum(fx, 1.0 - fx)
    joint = np.clip((dist_y - 0.008) / 0.010, 0.0, 1.0) * np.clip((dist_x - 0.006) / 0.008, 0.0, 1.0)

    rng = np.random.default_rng(303)
    lut = rng.uniform(-1.0, 1.0, size=(courses, cols)).astype(np.float32)
    b_shift = lut[r_idx, c_idx]

    tone = (bedding - 0.5) * 14.0 + (fleck - 0.5) * 11.0 + (macro - 0.5) * 12.0 + b_shift * 7.5
    r = (214.0 + tone) * joint + 168.0 * (1.0 - joint)
    g = (204.0 + tone * 0.96) * joint + 160.0 * (1.0 - joint)
    b = (184.0 + tone * 0.88) * joint + 144.0 * (1.0 - joint)

    albedo = np.stack([r, g, b], axis=-1)
    height = joint * (0.75 + (bedding - 0.5) * 0.08 + (fleck - 0.5) * 0.06) + (1.0 - joint) * 0.25
    normal = _height_to_normal(height, strength=4.2)
    rough = 0.62 * joint + 0.88 * (1.0 - joint) + (fleck - 0.5) * 0.08

    _save_rgb(albedo, out_dir / "limestone_ashlar_albedo.png")
    _save_rgb(normal, out_dir / "limestone_ashlar_normal.png")
    _save_gray(rough, out_dir / "limestone_ashlar_roughness.png")


def generate_granite_pbr(out_dir: Path) -> None:
    """512x512 flamed dark charcoal plinth granite with crystalline mineral speckle."""
    h, w = 512, 512
    c1 = _fbm_tileable(h, w, [(64, 64, 0.5), (128, 128, 0.35), (256, 256, 0.15)], seed=401)
    c2 = _fbm_tileable(h, w, [(96, 96, 0.6), (192, 192, 0.4)], seed=402)
    macro = _fbm_tileable(h, w, [(6, 6, 0.6), (16, 16, 0.4)], seed=403)

    quartz = (c1 > 0.74).astype(np.float32) * 32.0
    biotite = (c2 < 0.28).astype(np.float32) * (-18.0)
    base = 58.0 + (c1 - 0.5) * 24.0 + (macro - 0.5) * 10.0 + quartz + biotite

    albedo = np.stack([base, base * 1.01 + 1.5, base * 1.04 + 3.0], axis=-1)
    height = 0.5 + (c1 - 0.5) * 0.22 + (c2 - 0.5) * 0.15
    normal = _height_to_normal(height, strength=2.6)
    rough = 0.44 - (quartz / 32.0) * 0.12 + (c2 - 0.5) * 0.10

    _save_rgb(albedo, out_dir / "granite_plinth_albedo.png")
    _save_rgb(normal, out_dir / "granite_plinth_normal.png")
    _save_gray(rough, out_dir / "granite_plinth_roughness.png")


def generate_concrete_sidewalk_pbr(out_dir: Path) -> None:
    """1024x1024 broom-finished sidewalk concrete (1 UV = 3.0m x 3.0m -> 1.5m slab grid)."""
    h, w = 1024, 1024
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]

    macro = _fbm_tileable(h, w, [(4, 4, 0.5), (12, 12, 0.3), (32, 32, 0.2)], seed=501)
    broom = _fbm_tileable(h, w, [(180, 16, 0.6), (90, 90, 0.4)], seed=502)

    fy = (yy * 2.0) % 1.0
    fx = (xx * 2.0) % 1.0
    dy = np.minimum(fy, 1.0 - fy)
    dx = np.minimum(fx, 1.0 - fx)
    groove = np.clip((dy - 0.004) / 0.006, 0.0, 1.0) * np.clip((dx - 0.004) / 0.006, 0.0, 1.0)

    val = (166.0 + (macro - 0.5) * 22.0 + (broom - 0.5) * 14.0) * groove + 108.0 * (1.0 - groove)
    albedo = np.stack([val, val * 0.99, val * 0.96], axis=-1)
    height = groove * (0.75 + (broom - 0.5) * 0.12) + (1.0 - groove) * 0.20
    normal = _height_to_normal(height, strength=3.4)
    rough = 0.80 + (macro - 0.5) * 0.08 + (1.0 - groove) * 0.12

    _save_rgb(albedo, out_dir / "concrete_sidewalk_albedo.png")
    _save_rgb(normal, out_dir / "concrete_sidewalk_normal.png")
    _save_gray(rough, out_dir / "concrete_sidewalk_roughness.png")


def generate_roof_membrane_pbr(out_dir: Path) -> None:
    """512x512 SBS modified-bitumen granule roof membrane with 1.0m roll lap seams."""
    h, w = 512, 512
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    gran = _fbm_tileable(h, w, [(96, 96, 0.55), (220, 220, 0.45)], seed=601)
    pond = _fbm_tileable(h, w, [(4, 4, 0.65), (10, 10, 0.35)], seed=602)

    fy = (yy * 2.0) % 1.0
    seam = np.exp(-((fy - 0.03) ** 2) / (2.0 * 0.008 ** 2))

    base = 76.0 + (gran - 0.5) * 20.0 + (pond - 0.5) * 16.0 - seam * 24.0
    albedo = np.stack([base, base * 1.01, base * 1.03], axis=-1)
    height = 0.5 + (gran - 0.5) * 0.25 + seam * 0.28
    normal = _height_to_normal(height, strength=3.0)
    rough = 0.86 - seam * 0.22 + (pond - 0.5) * 0.08

    _save_rgb(albedo, out_dir / "roof_sbs_albedo.png")
    _save_rgb(normal, out_dir / "roof_sbs_normal.png")
    _save_gray(rough, out_dir / "roof_sbs_roughness.png")


def generate_awning_fabrics(out_dir: Path) -> None:
    """Striped woven canvas awnings (Bordeaux/Cream for Bistro, Forest-Green/Cream for Bookshop)."""
    h, w = 512, 512
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]

    # Woven canvas warp & weft micro-grid
    weave = 0.5 + 0.25 * np.sin(xx * w * math.pi * 0.5) + 0.25 * np.sin(yy * h * math.pi * 0.5)
    macro = _fbm_tileable(h, w, [(8, 8, 0.6), (24, 24, 0.4)], seed=701)

    stripe_pos = np.broadcast_to((xx * 8.0) % 1.0, (h, w))
    stripe_mask = np.clip((stripe_pos - 0.48) / 0.02, 0.0, 1.0) * np.clip((0.98 - stripe_pos) / 0.02, 0.0, 1.0)

    # 1. Bordeaux & Cream
    c_dark = np.array([104.0, 26.0, 36.0], dtype=np.float32)
    c_cream = np.array([236.0, 228.0, 210.0], dtype=np.float32)
    alb1 = c_dark[None, None, :] * (1.0 - stripe_mask[:, :, None]) + c_cream[None, None, :] * stripe_mask[:, :, None]
    alb1 += ((weave - 0.5) * 10.0 + (macro - 0.5) * 8.0)[:, :, None]
    _save_rgb(alb1, out_dir / "awning_bistro_albedo.png")

    # 2. Heritage Forest Green & Cream
    c_green = np.array([28.0, 66.0, 48.0], dtype=np.float32)
    alb2 = c_green[None, None, :] * (1.0 - stripe_mask[:, :, None]) + c_cream[None, None, :] * stripe_mask[:, :, None]
    alb2 += ((weave - 0.5) * 10.0 + (macro - 0.5) * 8.0)[:, :, None]
    _save_rgb(alb2, out_dir / "awning_books_albedo.png")

    normal = _height_to_normal(weave * 0.6 + macro * 0.4, strength=2.2)
    _save_rgb(normal, out_dir / "awning_canvas_normal.png")
    _save_gray(np.full((h, w), 0.88, dtype=np.float32), out_dir / "awning_canvas_roughness.png")


def generate_solar_pv_pbr(out_dir: Path) -> None:
    """512x512 monocrystalline solar PV module cell grid (6x10 cells + silver busbars)."""
    h, w = 512, 512
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]

    fy = (yy * 10.0) % 1.0
    fx = (xx * 6.0) % 1.0
    gap = (fy < 0.035) | (fy > 0.965) | (fx < 0.04) | (fx > 0.96)
    corner_cut = ((np.minimum(fy, 1.0 - fy) + np.minimum(fx, 1.0 - fx)) < 0.11)
    backsheet = gap | corner_cut
    busbar = (~backsheet) & ((np.abs(fx - 0.25) < 0.012) | (np.abs(fx - 0.50) < 0.012) | (np.abs(fx - 0.75) < 0.012))

    rgb = np.zeros((h, w, 3), dtype=np.float32)
    # Deep anti-reflective monocrystalline silicon blue-black
    rgb[:, :] = [18.0, 28.0, 52.0]
    rgb[backsheet] = [215.0, 220.0, 224.0]
    rgb[busbar] = [185.0, 192.0, 200.0]
    _save_rgb(rgb, out_dir / "solar_pv_albedo.png")


def _load_best_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def generate_signage_plates(out_dir: Path) -> None:
    """High-DPI enameled architectural fascia signs, address plaque & FDC life-safety sign."""
    # 1. Mercer Bistro & Bakery
    w, h = 1024, 220
    img = Image.new("RGB", (w, h), (22, 26, 34))
    dr = ImageDraw.Draw(img)
    dr.rectangle([10, 10, w - 11, h - 11], outline=(198, 164, 96), width=4)
    dr.rectangle([18, 18, w - 19, h - 19], outline=(140, 114, 66), width=2)
    f_main = _load_best_font(54, bold=True)
    f_sub = _load_best_font(24, bold=False)
    dr.text((w // 2, 82), "MERCER BISTRO & BAKERY", fill=(238, 214, 158), font=f_main, anchor="mm")
    dr.text((w // 2, 154), "ARTISAN ROASTERY  ·  PATISSERIE  ·  EST. 1924", fill=(204, 186, 144), font=f_sub, anchor="mm")
    img.save(out_dir / "sign_mercer_bistro.png")

    # 2. Atelier Books & Prints
    img2 = Image.new("RGB", (w, h), (20, 44, 34))
    dr2 = ImageDraw.Draw(img2)
    dr2.rectangle([10, 10, w - 11, h - 11], outline=(202, 172, 108), width=4)
    dr2.rectangle([18, 18, w - 19, h - 19], outline=(142, 120, 74), width=2)
    dr2.text((w // 2, 82), "ATELIER BOOKS & PRINTS", fill=(240, 224, 176), font=f_main, anchor="mm")
    dr2.text((w // 2, 154), "ARCHITECTURE  ·  RARE EDITIONS  ·  STATIONERY", fill=(205, 194, 160), font=f_sub, anchor="mm")
    img2.save(out_dir / "sign_atelier_books.png")

    # 3. FDC Life-Safety Plaque
    img3 = Image.new("RGB", (512, 256), (176, 24, 24))
    dr3 = ImageDraw.Draw(img3)
    dr3.rectangle([8, 8, 503, 247], outline=(242, 242, 242), width=6)
    f_fdc1 = _load_best_font(56, bold=True)
    f_fdc2 = _load_best_font(30, bold=True)
    dr3.text((256, 92), "AUTO SPKR", fill=(246, 246, 246), font=f_fdc1, anchor="mm")
    dr3.text((256, 174), "FIRE DEPT CONNECTION", fill=(246, 246, 246), font=f_fdc2, anchor="mm")
    img3.save(out_dir / "sign_fdc_plate.png")

    # 4. Residential Brass Plaque "142 MERCER"
    img4 = Image.new("RGB", (512, 256), (34, 30, 26))
    dr4 = ImageDraw.Draw(img4)
    dr4.rectangle([10, 10, 501, 245], outline=(208, 174, 98), width=6)
    f_num = _load_best_font(96, bold=True)
    f_st = _load_best_font(32, bold=True)
    dr4.text((256, 102), "142", fill=(232, 198, 118), font=f_num, anchor="mm")
    dr4.text((256, 192), "THE MERCER EXCHANGE", fill=(208, 178, 108), font=f_st, anchor="mm")
    img4.save(out_dir / "sign_address_142.png")


def _load_sans_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def generate_travertine_pbr(out_dir: Path) -> None:
    """Honed Roman Travertine architectural cladding panels (3.0m x 3.0m tile, 3x6 slabs)."""
    s = 768
    yy = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[None, :]

    # Sedimentary horizontal travertine bedding veins + fine mineral pores
    n_macro = _fbm_tileable(s, s, [(18, 4, 1.0), (36, 8, 0.55), (72, 14, 0.28)], seed=201)
    n_micro = _fbm_tileable(s, s, [(48, 48, 0.5), (120, 64, 0.45)], seed=202)

    # 6 horizontal courses x 3 wide slabs (staggered half-bond) with crisp 12mm architectural reveal joints
    rows, cols = 6, 3
    ry = yy * rows
    row_idx = np.floor(ry).astype(np.int32)
    fy = ry - row_idx
    stag = (row_idx % 2) * 0.5
    rx = xx * cols + stag
    col_idx = np.floor(rx).astype(np.int32) % cols
    fx = rx - np.floor(rx)

    joint_y = np.minimum(fy, 1.0 - fy) < 0.022
    joint_x = np.minimum(fx, 1.0 - fx) < 0.012
    is_joint = joint_y | joint_x

    rng = np.random.default_rng(203)
    slab_tone = rng.uniform(-0.045, 0.045, size=(rows, cols)).astype(np.float32)[row_idx % rows, col_idx]
    vein = 0.5 + 0.5 * np.sin((yy * 26.0 + n_macro * 2.2) * math.pi)
    shade = np.clip(0.76 + slab_tone + 0.12 * (n_macro - 0.5) - 0.07 * vein + 0.04 * (n_micro - 0.5), 0.45, 0.96)

    r = shade * 238.0
    g = shade * 224.0
    b = shade * 198.0
    rgb = np.stack([r, g, b], axis=-1)
    rgb[is_joint] = np.array([62.0, 58.0, 53.0], dtype=np.float32)

    h_map = np.where(is_joint, 0.08, 0.78 + 0.14 * n_macro - 0.08 * (n_micro < 0.22).astype(np.float32))
    rough = np.where(is_joint, 0.88, np.clip(0.32 + 0.16 * (1.0 - vein) + 0.10 * n_micro, 0.22, 0.62))

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "travertine_roman_albedo.png")
    Image.fromarray(np.clip(_height_to_normal(h_map, strength=3.4), 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "travertine_roman_normal.png")
    Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), mode="L").save(out_dir / "travertine_roman_rough.png")


def generate_plaza_slate_pbr(out_dir: Path) -> None:
    """Large-format flamed charcoal-gray plaza granite/slate pavers (3.0m x 3.0m, 4x4 grid)."""
    s = 768
    yy = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[None, :]

    n_grain = _fbm_tileable(s, s, [(24, 24, 0.8), (64, 64, 0.55), (144, 144, 0.4)], seed=211)
    rows, cols = 4, 4
    ry = yy * rows
    r_idx = np.floor(ry).astype(np.int32)
    fy = ry - r_idx
    rx = xx * cols + (r_idx % 2) * 0.25
    c_idx = np.floor(rx).astype(np.int32) % cols
    fx = rx - np.floor(rx)

    is_joint = (np.minimum(fy, 1.0 - fy) < 0.016) | (np.minimum(fx, 1.0 - fx) < 0.016)
    rng = np.random.default_rng(212)
    tile_var = rng.uniform(-0.04, 0.04, size=(rows, cols)).astype(np.float32)[r_idx % rows, c_idx]

    val = np.clip(0.34 + tile_var + 0.10 * (n_grain - 0.5), 0.18, 0.55)
    rgb = np.stack([val * 212.0, val * 218.0, val * 226.0], axis=-1)
    rgb[is_joint] = np.array([44.0, 47.0, 52.0], dtype=np.float32)

    h_map = np.where(is_joint, 0.12, 0.75 + 0.20 * n_grain)
    rough = np.where(is_joint, 0.90, np.clip(0.56 + 0.18 * n_grain, 0.40, 0.82))

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "paver_plaza_slate_albedo.png")
    Image.fromarray(np.clip(_height_to_normal(h_map, strength=3.0), 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "paver_plaza_slate_normal.png")
    Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), mode="L").save(out_dir / "paver_plaza_slate_rough.png")


def generate_tpo_coolroof_pbr(out_dir: Path) -> None:
    """Heat-welded commercial Cool-Roof light-gray TPO membrane with 1.5m lap seams."""
    s = 512
    yy = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[None, :]
    n_weath = _fbm_tileable(s, s, [(8, 8, 1.0), (24, 24, 0.5), (64, 64, 0.25)], seed=221)

    seam = (np.abs((yy * 2.0) % 1.0 - 0.5) < 0.016) | (np.abs((xx * 1.0) % 1.0 - 0.5) < 0.010)
    val = np.clip(0.74 - 0.12 * n_weath, 0.52, 0.86)
    rgb = np.stack([val * 236.0, val * 239.0, val * 242.0], axis=-1)
    rgb[seam] *= 0.88

    h_map = np.where(seam, 0.92, 0.55 + 0.12 * n_weath)
    rough = np.clip(0.62 + 0.22 * n_weath, 0.48, 0.88)

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "tpo_coolroof_albedo.png")
    Image.fromarray(np.clip(_height_to_normal(h_map, strength=2.4), 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "tpo_coolroof_normal.png")
    Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), mode="L").save(out_dir / "tpo_coolroof_rough.png")


def generate_mech_louver_pbr(out_dir: Path) -> None:
    """Extruded anodized storm-proof architectural HVAC Z-blade louver normal/albedo/roughness."""
    s = 512
    yy = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[None, :]
    blades = 18.0
    by = (yy * blades) % 1.0
    # Angled louver blade profile with deep dark acoustic shadow slot underneath
    blade_lit = np.clip(0.32 + 0.42 * by, 0.10, 0.76)
    shadow_slot = by < 0.24
    stiffener = np.minimum((xx * 2.0) % 1.0, 1.0 - ((xx * 2.0) % 1.0)) < 0.025

    val = np.where(shadow_slot & (~stiffener), 0.08, blade_lit * 0.55)
    rgb = np.stack([val * 195.0, val * 202.0, val * 212.0], axis=-1)
    h_map = np.where(stiffener, 0.90, by * 0.82)
    rough = np.where(shadow_slot, 0.85, 0.36)

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "louver_mech_albedo.png")
    Image.fromarray(np.clip(_height_to_normal(h_map, strength=4.2), 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "louver_mech_normal.png")
    Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), mode="L").save(out_dir / "louver_mech_rough.png")


def generate_meridian_signage(out_dir: Path) -> None:
    """Corporate monument & fascia plaques for Building 02: The Meridian Financial Center."""
    # 1. Main Corporate Fascia & Monument Plaque
    w, h = 1024, 256
    img = Image.new("RGB", (w, h), (22, 25, 31))
    dr = ImageDraw.Draw(img)
    dr.rectangle([8, 8, w - 9, h - 9], outline=(196, 170, 122), width=4)
    dr.line([(48, 152), (w - 48, 152)], fill=(172, 148, 104), width=2)
    f_big = _load_sans_font(52, bold=True)
    f_sub = _load_sans_font(25, bold=False)
    dr.text((w // 2, 92), "MERIDIAN FINANCIAL CENTER", fill=(240, 234, 220), font=f_big, anchor="mm")
    dr.text((w // 2, 194), "200 MERIDIAN PLAZA   ·   GLOBAL MARKETS & EXCHANGE", fill=(206, 184, 140), font=f_sub, anchor="mm")
    img.save(out_dir / "sign_meridian_tower.png")

    # 2. Ground-Floor Retail Banking Branch Fascia
    img2 = Image.new("RGB", (w, h), (18, 28, 40))
    dr2 = ImageDraw.Draw(img2)
    dr2.rectangle([8, 8, w - 9, h - 9], outline=(186, 198, 214), width=4)
    dr2.text((w // 2, 94), "MERIDIAN PRIVATE BANK", fill=(238, 243, 248), font=f_big, anchor="mm")
    dr2.text((w // 2, 188), "PRIVATE WEALTH   ·   TREASURY   ·   24H ATM VESTIBULE", fill=(182, 198, 218), font=f_sub, anchor="mm")
    img2.save(out_dir / "sign_meridian_bank.png")

    # 3. High-Rise Standpipe & Sprinkler FDC Sign
    img3 = Image.new("RGB", (512, 256), (178, 22, 24))
    dr3 = ImageDraw.Draw(img3)
    dr3.rectangle([8, 8, 503, 247], outline=(245, 245, 245), width=6)
    f1 = _load_sans_font(44, bold=True)
    f2 = _load_sans_font(26, bold=True)
    dr3.text((256, 86), "STANDPIPE & SPKR", fill=(248, 248, 248), font=f1, anchor="mm")
    dr3.text((256, 172), "HIGH-RISE FIRE DEPT CONNECTION", fill=(248, 248, 248), font=f2, anchor="mm")
    img3.save(out_dir / "sign_standpipe_fdc.png")


def ensure_all_textures(tex_dir: str | Path) -> Path:
    """Generate all PBR architectural textures if missing and return resolved directory."""
    out = Path(tex_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    required_b1 = [
        "brick_heritage_albedo.png",
        "limestone_ashlar_albedo.png",
        "granite_plinth_albedo.png",
        "concrete_sidewalk_albedo.png",
        "roof_sbs_albedo.png",
        "awning_bistro_albedo.png",
        "solar_pv_albedo.png",
        "sign_mercer_bistro.png",
    ]
    if not all((out / r).exists() for r in required_b1):
        generate_brick_pbr(out)
        generate_limestone_pbr(out)
        generate_granite_pbr(out)
        generate_concrete_sidewalk_pbr(out)
        generate_roof_membrane_pbr(out)
        generate_awning_fabrics(out)
        generate_solar_pv_pbr(out)
        generate_signage_plates(out)

    required_b2 = [
        "travertine_roman_albedo.png",
        "paver_plaza_slate_albedo.png",
        "tpo_coolroof_albedo.png",
        "louver_mech_albedo.png",
        "sign_meridian_tower.png",
        "sign_meridian_bank.png",
        "sign_standpipe_fdc.png",
    ]
    if not all((out / r).exists() for r in required_b2):
        generate_travertine_pbr(out)
        generate_plaza_slate_pbr(out)
        generate_tpo_coolroof_pbr(out)
        generate_mech_louver_pbr(out)
        generate_meridian_signage(out)

    return out


if __name__ == "__main__":
    target = Path(__file__).resolve().parent.parent / "textures"
    ensure_all_textures(target)
    print(f"Generated {len(list(target.glob('*.png')))} PBR textures in {target}")
