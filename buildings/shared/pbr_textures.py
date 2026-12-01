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


def generate_terracotta_rainscreen_pbr(out_dir: Path) -> None:
    """Kiln-fired fluted terracotta architectural rainscreen panels (2.4m x 2.4m tile: 4 cols x 8 courses)."""
    s = 768
    yy = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[None, :]

    n_clay = _fbm_tileable(s, s, [(16, 16, 0.7), (48, 48, 0.45), (128, 128, 0.3)], seed=301)
    rows, cols = 8, 4
    ry = yy * rows
    r_idx = np.floor(ry).astype(np.int32)
    fy = ry - r_idx
    rx = xx * cols + (r_idx % 2) * 0.5
    c_idx = np.floor(rx).astype(np.int32) % cols
    fx = rx - np.floor(rx)

    # Open 12mm rainscreen shadow joints + 4 horizontal architectural flutes per terracotta panel
    joint_y = np.minimum(fy, 1.0 - fy) < 0.032
    joint_x = np.minimum(fx, 1.0 - fx) < 0.016
    is_joint = joint_y | joint_x

    flute_wave = 0.5 + 0.5 * np.cos(fy * 4.0 * 2.0 * math.pi)
    rng = np.random.default_rng(302)
    kiln_var = rng.uniform(-0.065, 0.065, size=(rows, cols)).astype(np.float32)[r_idx % rows, c_idx]

    shade = np.clip(0.76 + kiln_var + 0.08 * (flute_wave - 0.5) + 0.07 * (n_clay - 0.5), 0.45, 0.96)
    rgb = np.stack([shade * 206.0, shade * 108.0, shade * 76.0], axis=-1)
    # Dark anodized aluminum rainscreen sub-framing visible in open joints
    rgb[is_joint] = np.array([32.0, 34.0, 38.0], dtype=np.float32)

    h_map = np.where(is_joint, 0.05, 0.62 + 0.24 * flute_wave + 0.10 * n_clay)
    rough = np.where(is_joint, 0.72, np.clip(0.54 + 0.14 * (1.0 - flute_wave) + 0.12 * n_clay, 0.38, 0.78))

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "terracotta_rainscreen_albedo.png")
    Image.fromarray(np.clip(_height_to_normal(h_map, strength=3.8), 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "terracotta_rainscreen_normal.png")
    Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), mode="L").save(out_dir / "terracotta_rainscreen_rough.png")


def generate_board_concrete_pbr(out_dir: Path) -> None:
    """Architectural board-formed concrete (3.0m x 3.0m tile: horizontal timber plank impressions + tie cones)."""
    s = 768
    yy = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[None, :]

    planks = 18
    py = yy * planks
    p_idx = np.floor(py).astype(np.int32)
    fpy = py - p_idx

    # Elongated horizontal wood-grain impression from rough-sawn formwork boards
    n_grain = _fbm_tileable(s, s, [(48, 6, 0.85), (96, 10, 0.5), (32, 32, 0.35)], seed=311)
    rng = np.random.default_rng(312)
    plank_shift = rng.uniform(-0.04, 0.04, size=(planks,)).astype(np.float32)[p_idx % planks]

    plank_seam = np.minimum(fpy, 1.0 - fpy) < 0.035
    lift_seam = np.minimum((xx * 2.0) % 1.0, 1.0 - ((xx * 2.0) % 1.0)) < 0.008

    # Formwork snap-tie recessed cone holes (2x3 grid per 1.5m pour panel)
    tx = ((xx * 4.0) % 1.0) - 0.5
    ty = ((yy * 3.0) % 1.0) - 0.5
    tie_dist = np.sqrt(tx * tx + ty * ty * (4.0 / 3.0) ** 2)
    is_tie = tie_dist < 0.032

    val = np.clip(0.58 + plank_shift + 0.11 * (n_grain - 0.5), 0.38, 0.78)
    rgb = np.stack([val * 212.0, val * 209.0, val * 202.0], axis=-1)
    rgb[plank_seam | lift_seam] *= 0.84
    rgb[is_tie] = np.array([76.0, 75.0, 72.0], dtype=np.float32)

    h_map = np.where(is_tie, 0.08, np.where(plank_seam | lift_seam, 0.32, 0.72 + 0.18 * n_grain + plank_shift))
    rough = np.clip(0.74 + 0.16 * n_grain, 0.58, 0.92)

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "board_concrete_albedo.png")
    Image.fromarray(np.clip(_height_to_normal(h_map, strength=3.2), 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "board_concrete_normal.png")
    Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), mode="L").save(out_dir / "board_concrete_rough.png")


def generate_cedar_planks_pbr(out_dir: Path) -> None:
    """Warm oiled Western Red Cedar tongue-and-groove architectural planks (2.0m x 2.0m tile)."""
    s = 512
    yy = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, s, endpoint=False, dtype=np.float32)[None, :]

    planks = 14
    py = yy * planks
    p_idx = np.floor(py).astype(np.int32)
    fpy = py - p_idx
    butt_seam = np.minimum(((xx * 2.0 + (p_idx % 3) * 0.37) % 1.0), 1.0 - ((xx * 2.0 + (p_idx % 3) * 0.37) % 1.0)) < 0.008
    v_groove = (np.minimum(fpy, 1.0 - fpy) < 0.04) | butt_seam

    n_wood = _fbm_tileable(s, s, [(64, 4, 0.9), (128, 8, 0.55), (24, 24, 0.25)], seed=321)
    rng = np.random.default_rng(322)
    p_var = rng.uniform(-0.075, 0.075, size=(planks,)).astype(np.float32)[p_idx % planks]

    tone = np.clip(0.72 + p_var + 0.14 * (n_wood - 0.5), 0.42, 0.95)
    rgb = np.stack([tone * 194.0, tone * 122.0, tone * 68.0], axis=-1)
    rgb[v_groove] = np.array([48.0, 28.0, 16.0], dtype=np.float32)

    h_map = np.where(v_groove, 0.10, 0.76 + 0.16 * n_wood)
    rough = np.where(v_groove, 0.85, np.clip(0.42 + 0.18 * n_wood, 0.28, 0.68))

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "cedar_planks_albedo.png")
    Image.fromarray(np.clip(_height_to_normal(h_map, strength=3.0), 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "cedar_planks_normal.png")
    Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), mode="L").save(out_dir / "cedar_planks_rough.png")


def generate_greenroof_sedum_pbr(out_dir: Path) -> None:
    """Multi-species sedum & moss intensive green-roof mat (olive, sage, emerald & autumn russet clusters)."""
    s = 512
    n_cluster = _fbm_tileable(s, s, [(6, 6, 1.0), (14, 14, 0.6)], seed=331)
    n_tuft = _fbm_tileable(s, s, [(36, 36, 0.8), (96, 96, 0.6), (180, 180, 0.4)], seed=332)

    # Blend sage/emerald sedum with warm russet-bronze sedum accents
    russet_mask = np.clip((n_cluster - 0.62) / 0.18, 0.0, 1.0)
    sage_mask = np.clip((0.40 - n_cluster) / 0.18, 0.0, 1.0)

    c_green = np.array([72.0, 112.0, 52.0], dtype=np.float32)
    c_sage = np.array([96.0, 128.0, 82.0], dtype=np.float32)
    c_russet = np.array([128.0, 78.0, 48.0], dtype=np.float32)

    base = (
        c_green[None, None, :] * (1.0 - russet_mask - sage_mask)[:, :, None]
        + c_sage[None, None, :] * sage_mask[:, :, None]
        + c_russet[None, None, :] * russet_mask[:, :, None]
    )
    rgb = base * (0.72 + 0.52 * n_tuft[:, :, None])
    h_map = 0.35 + 0.60 * n_tuft
    rough = np.clip(0.76 + 0.18 * (1.0 - n_tuft), 0.62, 0.95)

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "greenroof_sedum_albedo.png")
    Image.fromarray(np.clip(_height_to_normal(h_map, strength=4.2), 0, 255).astype(np.uint8), mode="RGB").save(out_dir / "greenroof_sedum_normal.png")
    Image.fromarray(np.clip(rough * 255.0, 0, 255).astype(np.uint8), mode="L").save(out_dir / "greenroof_sedum_rough.png")


def generate_linden_signage(out_dir: Path) -> None:
    """Architectural plaques & garage clearance bar for Building 03: The Linden Courtyard Flats."""
    # 1. Courtyard Monument & Canopy Plaque
    w, h = 1024, 256
    img = Image.new("RGB", (w, h), (28, 31, 34))
    dr = ImageDraw.Draw(img)
    dr.rectangle([8, 8, w - 9, h - 9], outline=(198, 134, 92), width=4)
    dr.line([(56, 150), (w - 56, 150)], fill=(164, 112, 78), width=2)
    f_big = _load_sans_font(48, bold=True)
    f_sub = _load_sans_font(24, bold=False)
    dr.text((w // 2, 92), "THE LINDEN COURTYARD FLATS", fill=(242, 236, 226), font=f_big, anchor="mm")
    dr.text((w // 2, 194), "310 LINDEN ROW   ·   COURTYARD RESIDENCES & GARDEN LOFTS", fill=(214, 154, 112), font=f_sub, anchor="mm")
    img.save(out_dir / "sign_linden_flats.png")

    # 2. Ground-Floor Corner Roastery & Resident Co-Work Cafe
    img2 = Image.new("RGB", (w, h), (34, 26, 22))
    dr2 = ImageDraw.Draw(img2)
    dr2.rectangle([8, 8, w - 9, h - 9], outline=(208, 166, 112), width=4)
    dr2.text((w // 2, 92), "LINDEN COFFEE & CO-WORK", fill=(244, 234, 214), font=f_big, anchor="mm")
    dr2.text((w // 2, 190), "SMALL-BATCH ESPRESSO   ·   BAKERY   ·   RESIDENT LOUNGE", fill=(210, 178, 132), font=f_sub, anchor="mm")
    img2.save(out_dir / "sign_linden_cafe.png")

    # 3. Underground Garage Height Clearance Bar (Yellow/Black Chevron + Text)
    gw, gh = 1024, 160
    img3 = Image.new("RGB", (gw, gh), (228, 184, 28))
    dr3 = ImageDraw.Draw(img3)
    # Hazard diagonal black stripes on left and right ends
    for sx in range(-gh, 180, 36):
        dr3.polygon([(sx, gh), (sx + 20, gh), (sx + gh + 20, 0), (sx + gh, 0)], fill=(24, 24, 26))
    for sx in range(gw - 220, gw + gh, 36):
        dr3.polygon([(sx, gh), (sx + 20, gh), (sx + gh + 20, 0), (sx + gh, 0)], fill=(24, 24, 26))
    dr3.rectangle([185, 14, gw - 185, gh - 14], fill=(232, 188, 30), outline=(24, 24, 26), width=4)
    f_clr = _load_sans_font(42, bold=True)
    dr3.text((gw // 2, gh // 2), "MAX CLEARANCE 2.10 M", fill=(20, 20, 22), font=f_clr, anchor="mm")
    img3.save(out_dir / "sign_garage_clearance.png")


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

    required_b3 = [
        "terracotta_rainscreen_albedo.png",
        "board_concrete_albedo.png",
        "cedar_planks_albedo.png",
        "greenroof_sedum_albedo.png",
        "sign_linden_flats.png",
        "sign_linden_cafe.png",
        "sign_garage_clearance.png",
    ]
    if not all((out / r).exists() for r in required_b3):
        generate_terracotta_rainscreen_pbr(out)
        generate_board_concrete_pbr(out)
        generate_cedar_planks_pbr(out)
        generate_greenroof_sedum_pbr(out)
        generate_linden_signage(out)

    required_b4 = [
        "copper_patina_albedo.png",
        "limestone_fluted_albedo.png",
        "terrazzo_civic_albedo.png",
        "sign_athenaeum_frieze.png",
        "sign_metro_portal.png",
        "sign_clock_face.png",
        "sign_departure_board.png",
    ]
    if not all((out / r).exists() for r in required_b4):
        generate_copper_patina_pbr(out)
        generate_limestone_fluted_pbr(out)
        generate_terrazzo_civic_pbr(out)
        generate_athenaeum_signage(out)

    required_b5 = [
        "foundry_brick_albedo.png",
        "corrugated_steel_albedo.png",
        "cedar_stave_albedo.png",
        "sign_foundry_painted.png",
        "sign_loading_dock.png",
    ]
    if not all((out / r).exists() for r in required_b5):
        generate_foundry_brick_pbr(out)
        generate_corrugated_steel_pbr(out)
        generate_cedar_stave_pbr(out)
        generate_foundry_signage(out)

    required_b6 = [
        "ceramic_tile_albedo.png",
        "precast_panel_albedo.png",
        "sign_precinct_ems.png",
        "sign_urgent_care.png",
        "sign_bay_numbers.png",
    ]
    if not all((out / r).exists() for r in required_b6):
        generate_ceramic_tile_pbr(out)
        generate_precast_panel_pbr(out)
        generate_precinct7_signage(out)

    if not (out / "sign_grand_astoria.png").exists():
        generate_astoria_signage(out)

    if not (out / "sign_orpheum_marquee.png").exists():
        generate_orpheum_signage(out)

    return out


# ---------------------------------------------------------------------------
# Building 04: Central Civic Athenaeum & Metro Hub PBR Maps
# ---------------------------------------------------------------------------


def generate_copper_patina_pbr(out_dir: Path, size: int = 512) -> None:
    """Verdigris patinated standing-seam architectural copper roof/coping."""
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x_idx / size

    # Vertical standing seams every 1/8 of tile
    seam_phase = (u * 8.0) % 1.0
    seam_rib = np.exp(-((seam_phase - 0.5) ** 2) / (0.022 ** 2))
    seam_groove = np.exp(-((seam_phase - 0.45) ** 2) / (0.012 ** 2)) + np.exp(
        -((seam_phase - 0.55) ** 2) / (0.012 ** 2)
    )

    noise_low = _fbm_tileable(size, size, [(4, 4, 0.6), (8, 8, 0.4)], seed=401)
    noise_med = _fbm_tileable(size, size, [(16, 16, 0.6), (36, 36, 0.4)], seed=402)
    streak = _fbm_tileable(size, size, [(3, 14, 0.65), (6, 28, 0.35)], seed=403)
    patina = np.clip(0.50 * noise_low + 0.35 * streak + 0.15 * noise_med, 0.0, 1.0)

    r = 0.24 + 0.14 * patina - 0.08 * seam_groove + 0.06 * seam_rib
    g = 0.46 + 0.18 * patina - 0.09 * seam_groove + 0.05 * seam_rib
    b = 0.41 + 0.15 * patina - 0.08 * seam_groove + 0.04 * seam_rib
    albedo = np.stack([np.clip(r, 0, 1), np.clip(g, 0, 1), np.clip(b, 0, 1)], axis=-1) * 255.0

    height = np.clip(0.35 + 0.52 * seam_rib - 0.18 * seam_groove + 0.08 * noise_med, 0.0, 1.0)
    rough = np.clip(0.48 + 0.22 * patina - 0.14 * seam_rib + 0.06 * noise_med, 0.22, 0.85)

    _save_rgb(albedo, out_dir / "copper_patina_albedo.png")
    _save_rgb(_height_to_normal(height, strength=3.4), out_dir / "copper_patina_normal.png")
    _save_gray(rough, out_dir / "copper_patina_rough.png")


def generate_limestone_fluted_pbr(out_dir: Path, size: int = 512) -> None:
    """Warm honey-cream monumental civic limestone ashlar with subtle coursing."""
    rng = np.random.default_rng(404)
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x_idx / size
    v = y_idx / size

    course = np.floor(v * 4.0)
    v_in = (v * 4.0) % 1.0
    u_shift = (u * 2.0 + 0.5 * (course % 2)) % 1.0

    h_joint = (v_in < 0.022) | (v_in > 0.978)
    v_joint = (u_shift < 0.014) | (u_shift > 0.986)
    joint = (h_joint | v_joint).astype(np.float32)

    block_id = (course * 7 + np.floor((u * 2.0 + 0.5 * (course % 2)) % 2.0)).astype(int)
    block_lut = rng.uniform(-0.035, 0.035, size=32)
    block_var = block_lut[block_id % 32]

    grain = _fbm_tileable(size, size, [(28, 28, 0.6), (64, 64, 0.4)], seed=405)
    vein = _fbm_tileable(size, size, [(6, 6, 0.6), (14, 14, 0.4)], seed=406)

    base_r = 0.82 + block_var + 0.05 * (vein - 0.5) + 0.03 * (grain - 0.5) - 0.14 * joint
    base_g = 0.77 + block_var + 0.04 * (vein - 0.5) + 0.03 * (grain - 0.5) - 0.14 * joint
    base_b = 0.67 + block_var + 0.04 * (vein - 0.5) + 0.02 * (grain - 0.5) - 0.13 * joint
    albedo = np.stack([np.clip(base_r, 0, 1), np.clip(base_g, 0, 1), np.clip(base_b, 0, 1)], axis=-1) * 255.0

    height = np.clip(0.75 - 0.55 * joint + 0.08 * grain + 0.05 * vein, 0.0, 1.0)
    rough = np.clip(0.62 + 0.14 * joint + 0.10 * (grain - 0.5), 0.42, 0.90)

    _save_rgb(albedo, out_dir / "limestone_fluted_albedo.png")
    _save_rgb(_height_to_normal(height, strength=2.2), out_dir / "limestone_fluted_normal.png")
    _save_gray(rough, out_dir / "limestone_fluted_rough.png")


def generate_terrazzo_civic_pbr(out_dir: Path, size: int = 512) -> None:
    """Polished civic terrazzo floor with brass divider grid & marble aggregate."""
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x_idx / size
    v = y_idx / size

    brass_u = np.abs(((u * 2.0) % 1.0) - 0.5) > 0.492
    brass_v = np.abs(((v * 2.0) % 1.0) - 0.5) > 0.492
    brass = (brass_u | brass_v).astype(np.float32)

    speck1 = _fbm_tileable(size, size, [(48, 48, 0.6), (96, 96, 0.4)], seed=407)
    speck2 = _fbm_tileable(size, size, [(64, 64, 0.6), (128, 128, 0.4)], seed=408)
    chip_dark = (speck1 > 0.78).astype(np.float32)
    chip_warm = (speck2 > 0.80).astype(np.float32)

    r = 0.84 - 0.24 * chip_dark + 0.06 * chip_warm
    g = 0.81 - 0.24 * chip_dark + 0.02 * chip_warm
    b = 0.75 - 0.22 * chip_dark - 0.04 * chip_warm

    r = r * (1.0 - brass) + 0.76 * brass
    g = g * (1.0 - brass) + 0.60 * brass
    b = b * (1.0 - brass) + 0.28 * brass

    albedo = np.stack([np.clip(r, 0, 1), np.clip(g, 0, 1), np.clip(b, 0, 1)], axis=-1) * 255.0
    height = np.clip(0.55 + 0.04 * chip_dark + 0.08 * brass, 0.0, 1.0)
    rough = np.clip(0.18 + 0.08 * speck1 - 0.06 * brass, 0.10, 0.35)

    _save_rgb(albedo, out_dir / "terrazzo_civic_albedo.png")
    _save_rgb(_height_to_normal(height, strength=0.8), out_dir / "terrazzo_civic_normal.png")
    _save_gray(rough, out_dir / "terrazzo_civic_rough.png")


def generate_athenaeum_signage(out_dir: Path) -> None:
    """High-DPI civic frieze inscription, Metro portal sign, clock face & departure board."""
    # 1. Carved Civic Frieze Sign
    w, h = 1024, 192
    img = Image.new("RGB", (w, h), (206, 194, 168))
    dr = ImageDraw.Draw(img)
    dr.rectangle([10, 10, w - 11, h - 11], outline=(115, 95, 62), width=4)
    dr.rectangle([18, 18, w - 19, h - 19], outline=(156, 134, 92), width=2)
    font_big = _load_best_font(52, bold=True)
    font_sub = _load_best_font(22, bold=False)
    dr.text((w // 2, 74), "CENTRAL CIVIC ATHENAEUM", fill=(68, 52, 32), anchor="mm", font=font_big)
    dr.text((w // 2, 136), "PUBLIC LIBRARY  ·  ARCHIVE  ·  EST. MCMXXVIII", fill=(104, 82, 48), anchor="mm", font=font_sub)
    img.save(out_dir / "sign_athenaeum_frieze.png")

    # 2. Metro Portal Fascia Sign
    mw, mh = 1024, 224
    mimg = Image.new("RGB", (mw, mh), (20, 26, 36))
    mdr = ImageDraw.Draw(mimg)
    mdr.rectangle([0, 0, mw, 10], fill=(214, 162, 54))
    mdr.rectangle([0, mh - 10, mw, mh], fill=(214, 162, 54))
    # Metro M roundel
    mdr.ellipse([40, 36, 192, 188], fill=(32, 92, 178), outline=(238, 242, 248), width=6)
    font_m = _load_best_font(96, bold=True)
    mdr.text((116, 114), "M", fill=(250, 250, 252), anchor="mm", font=font_m)
    font_title = _load_best_font(54, bold=True)
    font_lines = _load_best_font(28, bold=True)
    mdr.text((232, 86), "CIVIC CENTER METRO", fill=(246, 244, 238), anchor="lm", font=font_title)
    # Line badges A, B, C
    badges = [("A", (212, 56, 48)), ("B", (38, 146, 86)), ("C", (224, 148, 32))]
    bx = 236
    for code, col in badges:
        mdr.ellipse([bx, 132, bx + 44, 176], fill=col)
        mdr.text((bx + 22, 155), code, fill=(255, 255, 255), anchor="mm", font=font_lines)
        bx += 58
    mdr.text((bx + 14, 155), "DOWNTOWN  ·  HARBOR  ·  AIRPORT", fill=(182, 196, 214), anchor="lm", font=font_lines)
    mimg.save(out_dir / "sign_metro_portal.png")

    # 3. Monumental Civic Clock Face
    cw = 512
    cimg = Image.new("RGB", (cw, cw), (242, 236, 222))
    cdr = ImageDraw.Draw(cimg)
    cx, cy = cw // 2, cw // 2
    cdr.ellipse([12, 12, cw - 12, cw - 12], outline=(58, 46, 30), width=14)
    cdr.ellipse([30, 30, cw - 30, cw - 30], outline=(168, 134, 66), width=4)
    for i in range(60):
        ang = math.radians(i * 6.0 - 90.0)
        r_out = 212
        r_in = 192 if i % 5 == 0 else 202
        w_tick = 6 if i % 5 == 0 else 2
        cdr.line(
            [
                (cx + r_in * math.cos(ang), cy + r_in * math.sin(ang)),
                (cx + r_out * math.cos(ang), cy + r_out * math.sin(ang)),
            ],
            fill=(44, 36, 26),
            width=w_tick,
        )
    romans = ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    font_rom = _load_best_font(34, bold=True)
    for i, rom in enumerate(romans):
        ang = math.radians(i * 30.0 - 90.0)
        rx = cx + 158 * math.cos(ang)
        ry = cy + 158 * math.sin(ang)
        cdr.text((rx, ry), rom, fill=(42, 34, 24), anchor="mm", font=font_rom)
    # Clock hands set to 10:10
    ang_hr = math.radians((10 + 10 / 60.0) * 30.0 - 90.0)
    ang_mn = math.radians(10 * 6.0 - 90.0)
    cdr.line([(cx, cy), (cx + 108 * math.cos(ang_hr), cy + 108 * math.sin(ang_hr))], fill=(32, 26, 20), width=12)
    cdr.line([(cx, cy), (cx + 154 * math.cos(ang_mn), cy + 154 * math.sin(ang_mn))], fill=(32, 26, 20), width=8)
    cdr.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=(168, 134, 66))
    cimg.save(out_dir / "sign_clock_face.png")

    # 4. Illuminated Digital Metro Departure Board
    dw, dh = 768, 320
    dimg = Image.new("RGB", (dw, dh), (14, 18, 24))
    ddr = ImageDraw.Draw(dimg)
    ddr.rectangle([0, 0, dw, 54], fill=(26, 48, 86))
    font_dh = _load_best_font(28, bold=True)
    font_row = _load_best_font(30, bold=True)
    ddr.text((24, 28), "NEXT DEPARTURES  ·  CIVIC CENTER", fill=(240, 244, 250), anchor="lm", font=font_dh)
    rows = [
        ("A", (212, 56, 48), "CENTRAL EXPRESS", "2 MIN"),
        ("B", (38, 146, 86), "HARBOR WATERFRONT", "5 MIN"),
        ("C", (224, 148, 32), "INTL AIRPORT", "8 MIN"),
        ("A", (212, 56, 48), "NORTHGATE LOOP", "11 MIN"),
    ]
    ry = 86
    for code, col, dest, eta in rows:
        ddr.ellipse([24, ry - 18, 60, ry + 18], fill=col)
        ddr.text((42, ry), code, fill=(255, 255, 255), anchor="mm", font=font_dh)
        ddr.text((84, ry), dest, fill=(246, 204, 88), anchor="lm", font=font_row)
        ddr.text((dw - 28, ry), eta, fill=(134, 242, 168), anchor="rm", font=font_row)
        ry += 60
    dimg.save(out_dir / "sign_departure_board.png")


# ---------------------------------------------------------------------------
# Building 05: Foundry Works No. 4 (Industrial Loft) PBR Maps
# ---------------------------------------------------------------------------


def generate_foundry_brick_pbr(out_dir: Path, size: int = 512) -> None:
    """Soot-weathered dark industrial kiln-fired red/umber brick."""
    rng = np.random.default_rng(501)
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x_idx / size
    v = y_idx / size

    courses = 16.0
    cols = 6.0
    row = np.floor(v * courses)
    v_in = (v * courses) % 1.0
    u_shift = (u * cols + 0.5 * (row % 2)) % 1.0
    col = np.floor((u * cols + 0.5 * (row % 2)) % cols)

    mortar = ((v_in < 0.11) | (v_in > 0.94) | (u_shift < 0.045) | (u_shift > 0.965)).astype(np.float32)
    brick_id = (row * 13 + col).astype(int)
    lut = rng.uniform(-0.06, 0.06, size=64)
    bvar = lut[brick_id % 64]

    soot = _fbm_tileable(size, size, [(4, 4, 0.55), (10, 10, 0.45)], seed=502)
    grain = _fbm_tileable(size, size, [(36, 36, 0.6), (80, 80, 0.4)], seed=503)

    # Dark umber-red kiln brick with coal-soot darkening
    r = (0.38 + bvar - 0.12 * soot + 0.04 * (grain - 0.5)) * (1.0 - mortar) + 0.34 * mortar
    g = (0.17 + bvar * 0.5 - 0.08 * soot + 0.03 * (grain - 0.5)) * (1.0 - mortar) + 0.32 * mortar
    b = (0.13 + bvar * 0.4 - 0.06 * soot + 0.02 * (grain - 0.5)) * (1.0 - mortar) + 0.29 * mortar
    albedo = np.stack([np.clip(r, 0, 1), np.clip(g, 0, 1), np.clip(b, 0, 1)], axis=-1) * 255.0

    height = np.clip(0.78 - 0.58 * mortar + 0.10 * grain, 0.0, 1.0)
    rough = np.clip(0.72 + 0.16 * mortar + 0.08 * soot, 0.45, 0.95)

    _save_rgb(albedo, out_dir / "foundry_brick_albedo.png")
    _save_rgb(_height_to_normal(height, strength=3.2), out_dir / "foundry_brick_normal.png")
    _save_gray(rough, out_dir / "foundry_brick_rough.png")


def generate_corrugated_steel_pbr(out_dir: Path, size: int = 512) -> None:
    """Galvanized corrugated industrial steel sheeting."""
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x_idx / size
    wave = 0.5 + 0.5 * np.sin(u * 2.0 * math.pi * 16.0)
    wear = _fbm_tileable(size, size, [(8, 8, 0.55), (24, 24, 0.45)], seed=504)

    base = 0.48 + 0.14 * wave - 0.10 * wear
    albedo = np.stack([np.clip(base, 0, 1), np.clip(base * 1.01, 0, 1), np.clip(base * 1.03, 0, 1)], axis=-1) * 255.0
    height = np.clip(0.2 + 0.72 * wave + 0.06 * wear, 0.0, 1.0)
    rough = np.clip(0.36 + 0.24 * wear - 0.08 * wave, 0.20, 0.75)

    _save_rgb(albedo, out_dir / "corrugated_steel_albedo.png")
    _save_rgb(_height_to_normal(height, strength=3.8), out_dir / "corrugated_steel_normal.png")
    _save_gray(rough, out_dir / "corrugated_steel_rough.png")


def generate_cedar_stave_pbr(out_dir: Path, size: int = 512) -> None:
    """Weathered vertical cedar barrel staves for rooftop industrial water tank."""
    rng = np.random.default_rng(505)
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x_idx / size
    staves = 14.0
    stave_id = np.floor(u * staves).astype(int)
    u_in = (u * staves) % 1.0
    seam = ((u_in < 0.06) | (u_in > 0.94)).astype(np.float32)
    lut = rng.uniform(-0.05, 0.05, size=32)
    svar = lut[stave_id % 32]
    grain = _fbm_tileable(size, size, [(6, 48, 0.65), (14, 96, 0.35)], seed=506)

    r = 0.44 + svar + 0.08 * (grain - 0.5) - 0.18 * seam
    g = 0.31 + svar * 0.7 + 0.06 * (grain - 0.5) - 0.14 * seam
    b = 0.22 + svar * 0.5 + 0.04 * (grain - 0.5) - 0.10 * seam
    albedo = np.stack([np.clip(r, 0, 1), np.clip(g, 0, 1), np.clip(b, 0, 1)], axis=-1) * 255.0

    height = np.clip(0.75 - 0.55 * seam + 0.12 * grain, 0.0, 1.0)
    rough = np.clip(0.74 + 0.14 * seam + 0.08 * (grain - 0.5), 0.52, 0.94)

    _save_rgb(albedo, out_dir / "cedar_stave_albedo.png")
    _save_rgb(_height_to_normal(height, strength=2.6), out_dir / "cedar_stave_normal.png")
    _save_gray(rough, out_dir / "cedar_stave_rough.png")


def generate_foundry_signage(out_dir: Path) -> None:
    """Weathered brick ghost-sign & industrial loading dock stencil."""
    # 1. Vintage Painted Brick Ghost Sign
    w, h = 1024, 224
    img = Image.new("RGB", (w, h), (78, 38, 30))
    dr = ImageDraw.Draw(img)
    dr.rectangle([12, 12, w - 13, h - 13], outline=(218, 198, 152), width=5)
    f_big = _load_best_font(58, bold=True)
    f_sub = _load_best_font(26, bold=True)
    dr.text((w // 2, 82), "FOUNDRY WORKS NO. 4", fill=(236, 220, 178), anchor="mm", font=f_big)
    dr.text((w // 2, 156), "IRON & TIMBER LOFTS  ·  TAPROOM  ·  EST. 1898", fill=(208, 184, 134), anchor="mm", font=f_sub)
    img.save(out_dir / "sign_foundry_painted.png")

    # 2. Industrial Loading Dock Sign
    dw, dh = 768, 160
    dimg = Image.new("RGB", (dw, dh), (226, 176, 24))
    ddr = ImageDraw.Draw(dimg)
    ddr.rectangle([8, 8, dw - 9, dh - 9], outline=(24, 24, 24), width=8)
    f_d1 = _load_best_font(44, bold=True)
    f_d2 = _load_best_font(24, bold=True)
    ddr.text((dw // 2, 60), "LOADING DOCK BAYS 1–2", fill=(20, 20, 20), anchor="mm", font=f_d1)
    ddr.text((dw // 2, 114), "FREIGHT & DELIVERIES ONLY  ·  CLEARANCE 4.2M", fill=(32, 32, 32), anchor="mm", font=f_d2)
    dimg.save(out_dir / "sign_loading_dock.png")


# ---------------------------------------------------------------------------
# Building 06: Precinct 7 Urgent Care & Fire-EMS Station PBR Maps
# ---------------------------------------------------------------------------


def generate_ceramic_tile_pbr(out_dir: Path, size: int = 512) -> None:
    """Architectural glazed ivory-white ceramic rainscreen tile with dark reveals."""
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x_idx / size
    v = y_idx / size
    u_in = (u * 4.0) % 1.0
    v_in = (v * 6.0) % 1.0
    reveal = ((u_in < 0.025) | (u_in > 0.975) | (v_in < 0.030) | (v_in > 0.970)).astype(np.float32)
    subtle = _fbm_tileable(size, size, [(12, 12, 0.6), (32, 32, 0.4)], seed=601)

    r = (0.91 + 0.03 * (subtle - 0.5)) * (1.0 - reveal) + 0.22 * reveal
    g = (0.91 + 0.03 * (subtle - 0.5)) * (1.0 - reveal) + 0.23 * reveal
    b = (0.89 + 0.03 * (subtle - 0.5)) * (1.0 - reveal) + 0.25 * reveal
    albedo = np.stack([np.clip(r, 0, 1), np.clip(g, 0, 1), np.clip(b, 0, 1)], axis=-1) * 255.0

    height = np.clip(0.85 - 0.65 * reveal + 0.04 * subtle, 0.0, 1.0)
    rough = np.clip(0.22 + 0.45 * reveal + 0.06 * subtle, 0.14, 0.78)

    _save_rgb(albedo, out_dir / "ceramic_tile_albedo.png")
    _save_rgb(_height_to_normal(height, strength=2.4), out_dir / "ceramic_tile_normal.png")
    _save_gray(rough, out_dir / "ceramic_tile_rough.png")


def generate_precast_panel_pbr(out_dir: Path, size: int = 512) -> None:
    """Smooth architectural precast concrete panels with subtle joint seams."""
    y_idx, x_idx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x_idx / size
    v = y_idx / size
    u_in = (u * 2.0) % 1.0
    v_in = (v * 2.0) % 1.0
    seam = ((u_in < 0.015) | (u_in > 0.985) | (v_in < 0.015) | (v_in > 0.985)).astype(np.float32)
    grain = _fbm_tileable(size, size, [(16, 16, 0.55), (48, 48, 0.45)], seed=602)

    base = (0.68 + 0.06 * (grain - 0.5)) * (1.0 - seam) + 0.35 * seam
    albedo = np.stack([np.clip(base, 0, 1), np.clip(base * 0.99, 0, 1), np.clip(base * 0.96, 0, 1)], axis=-1) * 255.0
    height = np.clip(0.75 - 0.45 * seam + 0.08 * grain, 0.0, 1.0)
    rough = np.clip(0.64 + 0.14 * seam + 0.08 * (grain - 0.5), 0.45, 0.88)

    _save_rgb(albedo, out_dir / "precast_panel_albedo.png")
    _save_rgb(_height_to_normal(height, strength=1.8), out_dir / "precast_panel_normal.png")
    _save_gray(rough, out_dir / "precast_panel_rough.png")


def generate_precinct7_signage(out_dir: Path) -> None:
    """High-visibility Fire-EMS & Urgent Care civic signage plates."""
    # 1. Main Precinct 7 Fascia
    w, h = 1024, 192
    img = Image.new("RGB", (w, h), (186, 26, 26))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, w, 12], fill=(242, 244, 248))
    dr.rectangle([0, h - 12, w, h], fill=(242, 244, 248))
    f1 = _load_best_font(54, bold=True)
    f2 = _load_best_font(26, bold=True)
    dr.text((w // 2, 74), "PRECINCT 7  ·  FIRE-EMS", fill=(252, 252, 254), anchor="mm", font=f1)
    dr.text((w // 2, 138), "MUNICIPAL EMERGENCY RESPONSE & URGENT CARE", fill=(248, 224, 198), anchor="mm", font=f2)
    img.save(out_dir / "sign_precinct_ems.png")

    # 2. Urgent Care 24/7 Canopy Sign
    uw, uh = 768, 192
    uimg = Image.new("RGB", (uw, uh), (244, 246, 250))
    udr = ImageDraw.Draw(uimg)
    udr.rectangle([0, 0, uw, 10], fill=(196, 24, 28))
    udr.rectangle([0, uh - 10, uw, uh], fill=(196, 24, 28))
    # Red Medical Cross
    udr.rectangle([54, 42, 94, 150], fill=(196, 24, 28))
    udr.rectangle([20, 76, 128, 116], fill=(196, 24, 28))
    fu1 = _load_best_font(52, bold=True)
    fu2 = _load_best_font(26, bold=True)
    udr.text((160, 74), "URGENT CARE  24/7", fill=(24, 34, 52), anchor="lm", font=fu1)
    udr.text((160, 134), "AMBULANCE & WALK-IN EMERGENCY", fill=(196, 24, 28), anchor="lm", font=fu2)
    uimg.save(out_dir / "sign_urgent_care.png")

    # 3. Apparatus Bay Header Sign
    bw, bh = 768, 128
    bimg = Image.new("RGB", (bw, bh), (26, 30, 36))
    bdr = ImageDraw.Draw(bimg)
    fb = _load_best_font(40, bold=True)
    bdr.text((bw // 2, bh // 2), "ENGINE 7   |   MEDIC 7   ·   KEEP CLEAR", fill=(248, 204, 54), anchor="mm", font=fb)
    bimg.save(out_dir / "sign_bay_numbers.png")


def generate_astoria_signage(out_dir: Path) -> None:
    """Art-Deco Grand Astoria Hotel marquee & vertical blade sign."""
    w, h = 1024, 224
    img = Image.new("RGB", (w, h), (18, 22, 30))
    dr = ImageDraw.Draw(img)
    dr.rectangle([10, 10, w - 11, h - 11], outline=(218, 178, 84), width=6)
    dr.rectangle([22, 22, w - 23, h - 23], outline=(168, 134, 58), width=2)
    f1 = _load_best_font(58, bold=True)
    f2 = _load_best_font(26, bold=False)
    dr.text((w // 2, 82), "THE GRAND ASTORIA", fill=(246, 222, 148), anchor="mm", font=f1)
    dr.text((w // 2, 154), "HOTEL  ·  ROOFTOP CONSERVATORY  ·  EST. 1929", fill=(208, 186, 128), anchor="mm", font=f2)
    img.save(out_dir / "sign_grand_astoria.png")


def generate_orpheum_signage(out_dir: Path) -> None:
    """Art-Deco Orpheum Theater marquee (1024x256 -> 4:1) & vertical blade sign (256x1024 -> 1:4)."""
    # 1. Marquee Readerboard (4:1)
    w, h = 1024, 256
    img = Image.new("RGB", (w, h), (250, 244, 224))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, w, 24], fill=(168, 24, 28))
    dr.rectangle([0, h - 24, w, h], fill=(168, 24, 28))
    dr.rectangle([16, 30, w - 17, h - 31], outline=(196, 152, 48), width=4)
    f1 = _load_best_font(56, bold=True)
    f2 = _load_best_font(34, bold=True)
    dr.text((w // 2, 92), "NOW PLAYING  ·  METROPOLIS", fill=(26, 22, 20), anchor="mm", font=f1)
    dr.text((w // 2, 174), "LIVE JAZZ ORCHESTRA  ·  8:00 PM NIGHTLY", fill=(168, 24, 28), anchor="mm", font=f2)
    img.save(out_dir / "sign_orpheum_marquee.png")

    # 2. Vertical Blade Tower Sign (1:4)
    bw, bh = 256, 1024
    bimg = Image.new("RGB", (bw, bh), (146, 18, 24))
    bdr = ImageDraw.Draw(bimg)
    bdr.rectangle([12, 12, bw - 13, bh - 13], outline=(244, 208, 96), width=10)
    f_let = _load_best_font(104, bold=True)
    letters = list("ORPHEUM")
    for idx, ch in enumerate(letters):
        ly = 110 + idx * 134
        bdr.text((bw // 2, ly), ch, fill=(252, 236, 162), anchor="mm", font=f_let)
    bimg.save(out_dir / "sign_orpheum_blade.png")


if __name__ == "__main__":
    target = Path(__file__).resolve().parent.parent / "textures"
    ensure_all_textures(target)
    print(f"Generated {len(list(target.glob('*.png')))} PBR textures in {target}")
