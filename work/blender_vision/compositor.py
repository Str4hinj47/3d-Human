"""Visual Inspection Contact Sheet & Before/After Diff Compositor (Pillow)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFont


_FONT_PATHS_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_FONT_PATHS_REG = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
_FONT_PATHS_MONO = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]


def _load_font(size: int, style: str = "regular") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = _FONT_PATHS_BOLD if style == "bold" else (_FONT_PATHS_MONO if style == "mono" else _FONT_PATHS_REG)
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _grid_dims(n: int) -> tuple[int, int]:
    """Choose clean (cols, rows) layout for n view panels."""
    if n <= 1:
        return (1, 1)
    if n == 2:
        return (2, 1)
    if n == 3:
        return (3, 1)
    if n == 4:
        return (2, 2)
    if n <= 6:
        return (3, 2)
    if n <= 9:
        return (3, 3)
    cols = math.ceil(math.sqrt(n))
    rows = math.ceil(n / cols)
    return (cols, rows)


def _draw_rounded_pill(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int, int, int],
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
    radius: int = 6,
) -> None:
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=1 if outline else 0)


def _draw_axis_triad(
    img: Image.Image,
    axes_2d: dict[str, dict[str, float]],
    origin: tuple[int, int],
    arm_len: int = 24,
) -> None:
    """Draw a crisp depth-sorted RGB XYZ orientation triad onto `img` (RGBA)."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    ox, oy = origin

    # Subtle dark circular backing disk for legibility over any background
    r_bg = arm_len + 13
    draw.ellipse((ox - r_bg, oy - r_bg, ox + r_bg, oy + r_bg), fill=(16, 20, 28, 175), outline=(72, 82, 102, 190), width=1)

    axis_colors = {
        "x": (239, 68, 68, 255),   # Red = +X
        "y": (34, 197, 94, 255),   # Green = +Y
        "z": (59, 130, 246, 255),  # Blue = +Z
    }
    font = _load_font(11, style="mono")

    # Sort back-to-front by camera depth (higher depth = further from camera = draw first)
    items = []
    for k in ("x", "y", "z"):
        a = axes_2d.get(k, {"sx": 0.0, "sy": 0.0, "depth": 0.0})
        items.append((float(a.get("depth", 0.0)), k, float(a.get("sx", 0.0)), float(a.get("sy", 0.0))))
    items.sort(key=lambda t: t[0], reverse=True)

    for depth, k, sx, sy in items:
        col = axis_colors[k]
        # Screen Y grows downward while camera up (+sy) grows upward
        ex = ox + sx * arm_len
        ey = oy - sy * arm_len
        mag = math.hypot(sx, sy)
        if mag > 0.06:
            draw.line((ox, oy, ex, ey), fill=col, width=3)
            # Small dot at axis tip
            draw.ellipse((ex - 2.5, ey - 2.5, ex + 2.5, ey + 2.5), fill=col)
            # Label slightly past tip
            lx = ox + (sx / mag) * (mag * arm_len + 9)
            ly = oy - (sy / mag) * (mag * arm_len + 9)
            bbox = draw.textbbox((0, 0), k.upper(), font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text((lx - tw / 2, ly - th / 2 - 1), k.upper(), fill=col, font=font)
        else:
            # Axis pointing directly toward/away from camera: draw center ring
            draw.ellipse((ox - 4, oy - 4, ox + 4, oy + 4), outline=col, width=2)

    draw.ellipse((ox - 2.5, oy - 2.5, ox + 2.5, oy + 2.5), fill=(230, 235, 245, 255))
    img.alpha_composite(overlay)


def _annotate_view_panel(
    panel: Image.Image,
    view_meta: dict[str, Any],
    focus_label: str | None = None,
) -> Image.Image:
    """Add clean HUD view badge + 3D RGB axis triad onto a rendered view tile."""
    rgba = panel.convert("RGBA")
    w, h = rgba.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    font_title = _load_font(max(12, min(15, w // 34)), style="bold")
    font_sub = _load_font(max(10, min(12, w // 42)), style="mono")

    label = str(view_meta.get("label", view_meta.get("name", "VIEW")))
    cam = view_meta.get("camera", {})
    proj = "ORTHO" if cam.get("ortho") else f"{cam.get('lens_mm', 52):.0f}mm"
    style = str(view_meta.get("style", "")).upper()
    sub = f"az {view_meta.get('az', 0):.0f}° · el {view_meta.get('el', 0):.0f}° · {proj}"
    if style in ("CLAY", "WIREFRAME"):
        sub += f" · {style}"

    t_box = draw.textbbox((0, 0), label, font=font_title)
    s_box = draw.textbbox((0, 0), sub, font=font_sub)
    bw = max(t_box[2] - t_box[0], s_box[2] - s_box[0]) + 18
    bh = (t_box[3] - t_box[1]) + (s_box[3] - s_box[1]) + 15

    _draw_rounded_pill(draw, (10, 10, 10 + bw, 10 + bh), fill=(15, 19, 27, 200), outline=(66, 77, 98, 210), radius=7)
    draw.text((19, 15), label, fill=(242, 246, 252, 255), font=font_title)
    draw.text((19, 18 + (t_box[3] - t_box[1])), sub, fill=(164, 178, 202, 255), font=font_sub)

    if focus_label:
        ftxt = f"FOCUS: {focus_label}"
        fb = draw.textbbox((0, 0), ftxt, font=font_sub)
        fw = (fb[2] - fb[0]) + 16
        fh = (fb[3] - fb[1]) + 10
        _draw_rounded_pill(
            draw,
            (w - fw - 10, h - fh - 10, w - 10, h - 10),
            fill=(30, 58, 138, 215),
            outline=(96, 165, 250, 220),
            radius=6,
        )
        draw.text((w - fw - 2, h - fh - 6), ftxt, fill=(239, 246, 255, 255), font=font_sub)

    rgba.alpha_composite(overlay)

    axes_2d = cam.get("axes_2d")
    if axes_2d:
        arm = max(18, min(26, w // 20))
        _draw_axis_triad(rgba, axes_2d, origin=(arm + 22, h - arm - 22), arm_len=arm)

    return rgba


def build_contact_sheet(
    report: dict[str, Any],
    output_path: str | Path,
    annotate_individual: bool = False,
) -> str:
    """Compose all rendered view PNGs into a single annotated inspection contact sheet."""
    views = report.get("views", [])
    if not views:
        raise ValueError("Cannot build contact sheet: no views were rendered.")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    focus_label = None
    if report.get("focus_matched"):
        matched = report["focus_matched"]
        focus_label = matched[0] if len(matched) == 1 else f"{len(matched)} objs"

    tiles: list[Image.Image] = []
    for v in views:
        im = Image.open(v["path"]).convert("RGBA")
        annotated = _annotate_view_panel(im, v, focus_label=focus_label)
        if annotate_individual:
            annotated.convert("RGB").save(v["path"])
        tiles.append(annotated)

    tile_w, tile_h = tiles[0].size
    cols, rows = _grid_dims(len(tiles))

    gap = 8
    margin = 12
    header_h = 64

    diag = report.get("diagnostics", {})
    warn_issues = [i for i in diag.get("issues", []) if i["severity"] in ("error", "warning")]
    footer_h = 38 if warn_issues else 0

    canvas_w = margin * 2 + cols * tile_w + (cols - 1) * gap
    canvas_h = header_h + margin + rows * tile_h + (rows - 1) * gap + margin + footer_h

    canvas = Image.new("RGBA", (canvas_w, canvas_h), (18, 22, 30, 255))
    draw = ImageDraw.Draw(canvas)

    # Header bar
    draw.rectangle((0, 0, canvas_w, header_h), fill=(24, 29, 40, 255))
    draw.line((0, header_h - 1, canvas_w, header_h - 1), fill=(52, 62, 82, 255), width=1)

    font_h1 = _load_font(18, style="bold")
    font_meta = _load_font(13, style="mono")
    font_pill = _load_font(13, style="bold")
    font_foot = _load_font(12, style="mono")

    src_name = Path(report.get("load", {}).get("source", "Blender Scene")).name
    scene = report.get("scene", {})
    dims = scene.get("dimensions", [0.0, 0.0, 0.0])
    objs_n = scene.get("object_count", 0)
    tris_n = scene.get("total_triangles", 0)
    grid_step = report.get("grid_step")

    title_text = f"BLENDER VISION  ·  {src_name}"
    draw.text((16, 11), title_text, fill=(244, 247, 254, 255), font=font_h1)

    meta_parts = [
        f"DIM {dims[0]:.2f}×{dims[1]:.2f}×{dims[2]:.2f}m",
        f"OBJS {objs_n}",
        f"TRIS {tris_n:,}",
    ]
    if grid_step:
        meta_parts.append(f"GRID {grid_step:g}m (Z={report.get('grid_z', 0.0):g})")
    meta_parts.append(f"ENGINE {report.get('engine_used', 'CYCLES')}")
    draw.text((16, 37), "   |   ".join(meta_parts), fill=(156, 170, 196, 255), font=font_meta)

    # Status pill on top-right
    status = diag.get("status", "ok")
    if status == "error":
        pill_text = f"✕ {diag.get('error_count', 1)} ERROR(S)"
        pill_fill = (153, 27, 27, 255)
        pill_outline = (248, 113, 113, 255)
        pill_fg = (254, 226, 226, 255)
    elif status == "warning":
        pill_text = f"▲ {diag.get('warning_count', 1)} WARNING(S)"
        pill_fill = (146, 64, 14, 255)
        pill_outline = (251, 191, 36, 255)
        pill_fg = (254, 243, 199, 255)
    else:
        pill_text = "✓ GEOMETRY OK"
        pill_fill = (20, 83, 45, 255)
        pill_outline = (74, 222, 128, 255)
        pill_fg = (220, 252, 231, 255)

    pb = draw.textbbox((0, 0), pill_text, font=font_pill)
    pw = (pb[2] - pb[0]) + 22
    ph = 28
    px2 = canvas_w - 16
    px1 = px2 - pw
    py1 = (header_h - ph) // 2
    _draw_rounded_pill(draw, (px1, py1, px2, py1 + ph), fill=pill_fill, outline=pill_outline, radius=7)
    draw.text((px1 + 11, py1 + 6), pill_text, fill=pill_fg, font=font_pill)

    # Paste tiles into grid
    for idx, tile in enumerate(tiles):
        r = idx // cols
        c = idx % cols
        x = margin + c * (tile_w + gap)
        y = header_h + margin + r * (tile_h + gap)
        if tile.size != (tile_w, tile_h):
            tile = tile.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        canvas.alpha_composite(tile, (x, y))
        draw.rectangle((x, y, x + tile_w - 1, y + tile_h - 1), outline=(52, 62, 82, 255), width=1)

    # Optional warning footer
    if warn_issues:
        fy = canvas_h - footer_h
        draw.rectangle((0, fy, canvas_w, canvas_h), fill=(36, 24, 20, 255))
        draw.line((0, fy, canvas_w, fy), fill=(180, 83, 9, 255), width=1)
        summary_msgs = [f"[{i['code']}] {i['message']}" for i in warn_issues[:3]]
        foot_text = "  ·  ".join(summary_msgs)
        # Truncate gracefully if too wide
        while len(foot_text) > 20 and draw.textbbox((0, 0), foot_text, font=font_foot)[2] > canvas_w - 32:
            foot_text = foot_text[:-4] + "..."
        draw.text((16, fy + 11), foot_text, fill=(253, 214, 138, 255), font=font_foot)

    canvas.convert("RGB").save(out, format="PNG", optimize=True)
    return str(out)


def compose_comparison(
    before_path: str | Path,
    after_path: str | Path,
    output_path: str | Path,
    label_before: str = "BEFORE",
    label_after: str = "AFTER",
    show_diff: bool = True,
) -> dict[str, Any]:
    """Create a side-by-side BEFORE vs AFTER visual comparison PNG (+ optional diff map)."""
    im_a = Image.open(before_path).convert("RGB")
    im_b = Image.open(after_path).convert("RGB")

    # Pad cleanly (preserving exact 1:1 pixel alignment without stretching!) when heights differ
    # e.g. when one contact sheet has a warning footer bar and the fixed one does not.
    target_w = max(im_a.width, im_b.width)
    target_h = max(im_a.height, im_b.height)

    def _pad(im: Image.Image) -> Image.Image:
        if im.width == target_w and im.height == target_h:
            return im
        out_im = Image.new("RGB", (target_w, target_h), (18, 22, 30))
        out_im.paste(im, (0, 0))
        return out_im

    im_a_p = _pad(im_a)
    im_b_p = _pad(im_b)

    diff_rgb = ImageChops.difference(im_a_p, im_b_p)
    diff_gray = diff_rgb.convert("L")
    hist = diff_gray.histogram()
    total_px = max(sum(hist), 1)
    changed_px = sum(hist[12:])  # pixels differing by >= 12/255
    changed_pct = round(100.0 * changed_px / total_px, 2)

    panels = [
        (label_before, (180, 83, 9), im_a_p),
        (label_after, (22, 163, 74), im_b_p),
    ]
    if show_diff:
        lut_r = [min(255, int(v * 5.0)) for v in range(256)]
        lut_g = [min(255, int(max(0, v - 25) * 3.5)) for v in range(256)]
        lut_b = [min(255, int(v * 2.5)) for v in range(256)]
        heat = Image.merge("RGB", (
            diff_gray.point(lut_r),
            diff_gray.point(lut_g),
            diff_gray.point(lut_b),
        ))
        panels.append((f"PIXEL DIFF ({changed_pct:.1f}% changed)", (147, 51, 234), heat))

    gap = 12
    margin = 14
    header_h = 48
    sub_h = 32
    total_w = margin * 2 + sum(p[2].width for p in panels) + gap * (len(panels) - 1)
    total_h = header_h + margin + sub_h + target_h + margin

    canvas = Image.new("RGB", (total_w, total_h), (18, 22, 30))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, total_w, header_h), fill=(24, 29, 40))
    draw.line((0, header_h - 1, total_w, header_h - 1), fill=(52, 62, 82), width=1)

    font_h = _load_font(16, style="bold")
    font_b = _load_font(14, style="bold")
    draw.text(
        (16, 14),
        f"BLENDER VISION COMPARE  ·  {Path(before_path).name}  →  {Path(after_path).name}  ({changed_pct:.2f}% pixels changed)",
        fill=(242, 246, 252),
        font=font_h,
    )

    x = margin
    y_sub = header_h + margin
    y_img = y_sub + sub_h
    for title, accent, pim in panels:
        # Dedicated non-overlapping label bar above each panel
        draw.rectangle((x, y_sub, x + pim.width - 1, y_img - 1), fill=(28, 34, 46), outline=(56, 68, 90))
        draw.rectangle((x, y_sub, x + 6, y_img - 1), fill=accent)
        draw.text((x + 14, y_sub + 7), title, fill=(242, 246, 252), font=font_b)
        canvas.paste(pim, (x, y_img))
        draw.rectangle((x, y_img, x + pim.width - 1, y_img + pim.height - 1), outline=(56, 68, 90), width=1)
        x += pim.width + gap

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, format="PNG", optimize=True)
    return {
        "output_path": str(out),
        "before_path": str(before_path),
        "after_path": str(after_path),
        "changed_percent": changed_pct,
    }
