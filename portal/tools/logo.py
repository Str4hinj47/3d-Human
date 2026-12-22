#!/usr/bin/env python3
"""Generates the Open Late logo files from the Bungee outlines (so the sign renders without the webfont):
   portal/logo.svg       the lit sign: bulb board, OPEN / LATE, the coin
   portal/logo-mark.svg  the coin with the crescent (favicon, avatar)
   python3 portal/tools/logo.py   (needs: pip install fonttools brotli; reads portal/fonts/bungee-latin-400-normal.woff2)
"""
import os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
PORTAL = os.path.dirname(HERE)
INK, AMBER, AMBER_HI, PANEL, PAPER, LINE = "#0D0F16", "#FFB224", "#FFE3A0", "#141722", "#F2EADB", "#2A2F42"

font = TTFont(os.path.join(PORTAL, "fonts", "bungee-latin-400-normal.woff2"))
glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
CAP = font["OS/2"].sCapHeight / font["head"].unitsPerEm  # 0.72


def word(text, scale, x, baseline):
    """Glyph outlines as one SVG path (y flipped), advance width in px."""
    out, cx = [], x
    for ch in text:
        g = glyphs[cmap[ord(ch)]]
        pen = SVGPathPen(glyphs)
        g.draw(TransformPen(pen, (scale, 0, 0, -scale, cx, baseline)))
        d = pen.getCommands()
        if d:
            out.append(d)
        cx += g.width * scale
    return " ".join(out), cx - x


def bulbs(w, h, inset, step, r):
    top, bottom = [], []
    n = int((w - 2 * inset) // step)
    x0 = inset + ((w - 2 * inset) - n * step) / 2
    for i in range(n + 1):
        x = round(x0 + i * step, 1)
        for y, row in ((inset, top), (h - inset, bottom)):
            k = i + (0 if row is top else 1)
            if k % 2 == 0:
                row.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{AMBER}"/><circle cx="{round(x - r * 0.3, 1)}" cy="{round(y - r * 0.3, 1)}" r="{round(r * 0.32, 1)}" fill="{AMBER_HI}"/>')
            else:
                row.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{PANEL}" stroke="{LINE}" stroke-width="1.5"/>')
    return "\n    ".join(top + bottom)


# ---- the sign
W, H = 560, 220
open_d, open_w = word("OPEN", 64 / (CAP * 1000), 40, 104)
late_d, late_w = word("LATE", 64 / (CAP * 1000), 40, 184)
sign = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Open Late">
  <title>Open Late</title>
  <rect x="4" y="4" width="{W - 8}" height="{H - 8}" rx="14" fill="{INK}" stroke="{AMBER}" stroke-width="4"/>
  <g>
    {bulbs(W, H, 22, 32, 5)}
  </g>
  <path d="{open_d}" fill="{AMBER}"/>
  <path d="{late_d}" fill="{PAPER}"/>
  <g transform="translate(468 110)">
    <circle r="62" fill="{AMBER}"/>
    <circle r="52" fill="none" stroke="{INK}" stroke-width="5"/>
    <mask id="crescent"><rect x="-70" y="-70" width="140" height="140" fill="#fff"/><circle cx="14" cy="-10" r="32" fill="#000"/></mask>
    <circle r="34" fill="{INK}" mask="url(#crescent)"/>
  </g>
</svg>
'''
open(os.path.join(PORTAL, "logo.svg"), "w").write(sign)

# ---- the mark
mark = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img" aria-label="Open Late">
  <title>Open Late</title>
  <rect width="100" height="100" rx="18" fill="{INK}"/>
  <circle cx="50" cy="50" r="40" fill="{AMBER}"/>
  <circle cx="50" cy="50" r="33" fill="none" stroke="{INK}" stroke-width="4"/>
  <mask id="c"><rect width="100" height="100" fill="#fff"/><circle cx="64" cy="40" r="21" fill="#000"/></mask>
  <circle cx="50" cy="50" r="22" fill="{INK}" mask="url(#c)"/>
</svg>
'''
open(os.path.join(PORTAL, "logo-mark.svg"), "w").write(mark)
print("logo.svg: OPEN", round(open_w), "px, LATE", round(late_w), "px; logo-mark.svg written")
